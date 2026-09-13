"""Payment routes — GrayQuest integration.

Flow:
  1. Frontend calls POST /api/payments/initiate-public (student) or /initiate (agency)
  2. Backend creates a local payment record + calls GQ API → returns redirect URL
  3. User pays on GQ hosted page
  4. GQ redirects user to /payment-success or /payment-failure (frontend pages)
  5. GQ also sends webhook POST to /api/payments/webhook (server-to-server)
  6. We trust the webhook for final status (redirect is just UX)
"""

import json
import logging
from datetime import datetime, timezone
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Query
from pydantic import BaseModel
from typing import Optional

from app.database import get_db, execute_query
from app.auth import get_current_user_or_agency
from app.config import FRONTEND_URL
from app.services.grayquest_service import (
    create_payment_order,
    generate_reference_id,
    fetch_payment_status,
    verify_webhook_ip,
    verify_webhook_signature,
)
from app.services.email_service import send_tracking_email
from app.rate_limit import limiter

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/payments", tags=["payments"])


# ── Schemas ─────────────────────────────────────────────────

class InitiatePayment(BaseModel):
    verification_id: str


class InitiatePaymentResponse(BaseModel):
    payment_id: str
    redirect_url: str
    reference_id: str


# ── Helpers ─────────────────────────────────────────────────

def _assert_payment_ownership(conn, verification_id: str, current_user: dict):
    """Raise 403 if the current user does not own the verification request."""
    req = execute_query(
        conn,
        "SELECT user_id, agency_id, receiver_email FROM verification_requests WHERE id = %s",
        (verification_id,),
        fetch_one=True,
    )
    if not req:
        raise HTTPException(status_code=404, detail="Verification request not found")
    if current_user["type"] == "agency":
        if str(req.get("agency_id") or "") != current_user["id"]:
            raise HTTPException(status_code=403, detail="Access denied")
    elif current_user["type"] == "student":
        # Ownership is the owning row, full stop.
        #
        # This used to also accept "the account's email equals the request's
        # receiver_email". Signup never verifies an address, so anyone could
        # register using a victim's receiver_email and read that request's
        # payment record — amount, transaction id, invoice number — with only
        # the verification id, which leaks through the payment-redirect URL.
        # Anonymous requests (user_id IS NULL) are reached through the public
        # endpoints, which are authenticated by tracking number + email, so
        # nothing legitimate needs the weaker factor.
        if str(req.get("user_id") or "") != current_user["id"]:
            raise HTTPException(status_code=403, detail="Access denied")
    else:
        raise HTTPException(status_code=403, detail="Access denied")


def _send_tracking_email_if_success(verification_id: str, amount: float, conn):
    """Send tracking email (with invoice link) after successful payment. Best-effort."""
    try:
        req = execute_query(
            conn,
            "SELECT first_name, last_name, receiver_email, tracking_number FROM verification_requests WHERE id = %s",
            (verification_id,),
            fetch_one=True,
        )
        if req and req.get("receiver_email") and req.get("tracking_number"):
            send_tracking_email(
                to_email=req["receiver_email"],
                student_name=f"{req['first_name']} {req['last_name']}",
                tracking_number=req["tracking_number"],
                amount_paid=amount,
                request_id=verification_id,
            )
    except Exception as e:
        logger.warning("Could not send tracking email for %s: %s", verification_id, e)


def _get_verification_with_details(conn, verification_id: str) -> dict:
    """Fetch verification request with school/campus/programme names."""
    req = execute_query(
        conn,
        """SELECT vr.*,
                  s.full_name AS school_name,
                  c.name      AS campus_name,
                  p.name      AS programme_name
           FROM verification_requests vr
           LEFT JOIN schools    s ON s.id = vr.school_id
           LEFT JOIN campuses   c ON c.id = vr.campus_id
           LEFT JOIN programmes p ON p.id = vr.programme_id
           WHERE vr.id = %s""",
        (verification_id,),
        fetch_one=True,
    )
    if not req:
        raise HTTPException(status_code=404, detail="Verification request not found")
    return req


def _create_gq_payment(conn, req: dict, customer_first: str, customer_last: str,
                        customer_email: str, customer_mobile: str) -> dict:
    """Shared logic: create GQ order + local payment row. Returns response dict."""
    verification_id = str(req["id"])
    amount = float(req["amount_payable"])

    # Block duplicate completed payments
    existing = execute_query(
        conn,
        "SELECT id FROM payments WHERE verification_id = %s AND payment_status = 'completed'",
        (verification_id,),
        fetch_one=True,
    )
    if existing:
        raise HTTPException(status_code=400, detail="Payment already completed for this request")

    ref_id = generate_reference_id(verification_id)
    student_id = req.get("student_number") or verification_id[:16]

    # Government-exempt requests (amount_payable = 0) skip the payment
    # gateway entirely — mark as paid locally and move straight to review.
    if amount <= 0:
        now = datetime.now(timezone.utc)
        payment = execute_query(
            conn,
            """INSERT INTO payments
               (verification_id, amount, payment_method, payment_status,
                gq_reference_id, paid_at)
               VALUES (%s, 0, 'Government Exemption', 'completed', %s, %s)
               RETURNING *""",
            (verification_id, ref_id, now),
            fetch_one=True,
        )
        execute_query(
            conn,
            """UPDATE verification_requests SET
                status = 'PAYMENT_APPROVED', application_status = 'Payment Approved',
                updated_at = %s WHERE id = %s""",
            (now, verification_id),
        )
        conn.commit()
        _send_tracking_email_if_success(verification_id, 0.0, conn)
        return {
            "payment_id": str(payment["id"]),
            "redirect_url": f"{FRONTEND_URL}/payment-success?ref={ref_id}&vid={verification_id}",
            "reference_id": ref_id,
        }

    # Call GrayQuest API
    try:
        gq_resp = create_payment_order(
            verification_id=verification_id,
            reference_id=ref_id,
            amount_rupees=amount,
            student_id=student_id,
            student_first_name=req["first_name"],
            student_last_name=req["last_name"],
            customer_first_name=customer_first,
            customer_last_name=customer_last,
            customer_email=customer_email,
            customer_mobile=customer_mobile,
            programme_name=req.get("programme_name") or "",
            school_name=req.get("school_name") or "",
            campus_name=req.get("campus_name") or "",
            year_of_passing=req.get("year_of_passing") or "",
            request_type=req.get("request_type") or "Regular",
        )
    except RuntimeError as e:
        # grayquest_service raises RuntimeError with gateway/transport detail
        # that may name internal hosts — log it, return a safe message.
        logger.error("Payment order creation failed for verification %s: %s", verification_id, e)
        raise HTTPException(
            status_code=400,
            detail="Could not start the payment. Please check the contact details on the request and try again.",
        )

    redirect_url = gq_resp.get("data", {}).get("redirection_url", "")
    if not redirect_url:
        raise HTTPException(status_code=502, detail="Payment gateway did not return a redirect URL")

    # Insert local payment record
    payment = execute_query(
        conn,
        """INSERT INTO payments
           (verification_id, amount, payment_method, payment_status,
            gq_reference_id, gq_redirection_url)
           VALUES (%s, %s, 'GrayQuest', 'pending', %s, %s)
           RETURNING *""",
        (verification_id, amount, ref_id, redirect_url),
        fetch_one=True,
    )
    conn.commit()

    return {
        "payment_id": str(payment["id"]),
        "redirect_url": redirect_url,
        "reference_id": ref_id,
    }


# ── Public (Student) Initiate ───────────────────────────────

@router.post("/initiate-public", response_model=InitiatePaymentResponse)
@limiter.limit("10/minute")
def initiate_payment_public(request: Request, data: InitiatePayment, conn=Depends(get_db)):
    """Create GQ payment for anonymous student submissions.
    Returns redirect_url to send the user to GrayQuest hosted payment page.
    """
    req = _get_verification_with_details(conn, data.verification_id)

    # Only allow anonymous submissions
    if req.get("user_id") is not None or req.get("agency_id") is not None:
        raise HTTPException(status_code=403, detail="Use the authenticated payment endpoint")

    # For students: customer = student themselves
    return _create_gq_payment(
        conn, req,
        customer_first=req["first_name"],
        customer_last=req["last_name"],
        customer_email=req.get("receiver_email") or "",
        customer_mobile=req.get("contact_number") or "",
    )


# ── Authenticated (Agency) Initiate ────────────────────────

@router.post("/initiate", response_model=InitiatePaymentResponse)
def initiate_payment(data: InitiatePayment, current_user=Depends(get_current_user_or_agency), conn=Depends(get_db)):
    """Create GQ payment for agency-submitted requests.
    Customer details = agency employee details.
    """
    # Broken object-level authorization otherwise: any authenticated agency or
    # student could initiate a payment against *any* verification_id, pushing a
    # stranger's PII into a gateway order and — for zero-amount (government
    # exempt) requests — advancing their application straight to
    # PAYMENT_APPROVED. Every other payment endpoint already asserts ownership.
    _assert_payment_ownership(conn, data.verification_id, current_user)
    req = _get_verification_with_details(conn, data.verification_id)

    # For agencies: customer = agency employee who submitted. The principal
    # dependency returns the account row under "data" (not "user").
    user_info = current_user.get("data") or {}
    customer_first = user_info.get("contact_first_name") or user_info.get("first_name") or req["first_name"]
    customer_last = user_info.get("contact_last_name") or user_info.get("last_name") or req["last_name"]
    customer_email = user_info.get("contact_email") or user_info.get("email") or req.get("receiver_email") or ""
    customer_mobile = user_info.get("contact_mobile") or user_info.get("phone") or req.get("contact_number") or ""

    return _create_gq_payment(
        conn, req,
        customer_first=customer_first,
        customer_last=customer_last,
        customer_email=customer_email,
        customer_mobile=customer_mobile,
    )


# ── Payment Status Verification ─────────────────────────────

@router.get("/verify-status")
@limiter.limit("30/minute")
def verify_payment_status(
    request: Request,
    ref: str = Query(...),
    vid: str = Query(...),
    conn=Depends(get_db),
):
    """Called by frontend on success/failure pages to get the current payment state.
    If the local status is still 'pending', actively polls GrayQuest Status Fetch API
    to check the real status (handles cases where webhook can't reach us, e.g. localhost).
    """
    payment = execute_query(
        conn,
        """SELECT p.*, vr.tracking_number, vr.first_name, vr.last_name,
                  vr.receiver_email, vr.student_number, vr.status AS vr_status
           FROM payments p
           JOIN verification_requests vr ON vr.id = p.verification_id
           WHERE p.gq_reference_id = %s AND p.verification_id = %s
           ORDER BY p.created_at DESC LIMIT 1""",
        (ref, vid),
        fetch_one=True,
    )
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")

    # If still pending, actively check with GrayQuest Status Fetch API
    if payment["payment_status"] == "pending":
        try:
            student_id = payment.get("student_number") or vid[:16]
            gq_data = fetch_payment_status(
                student_id=student_id,
                reference_id=ref,
            )
            # GQ returns `data` as a list (no ref filter) or a single object (with ref filter)
            raw_data = gq_data.get("data")
            if isinstance(raw_data, dict):
                payments_list = [raw_data]
            elif isinstance(raw_data, list):
                payments_list = raw_data
            else:
                payments_list = []
            paid_entry = next((p for p in payments_list if p.get("payment_status") == "PAID"), None)
            failed_entry = next((p for p in payments_list if p.get("payment_status") == "FAILED"), None)

            if paid_entry:
                # Payment confirmed by GQ — update local DB
                now = datetime.now(timezone.utc)
                verification_id = str(payment["verification_id"])
                app_code = paid_entry.get("application_code", "")
                order_code = paid_entry.get("order_code", "")
                pay_method = paid_entry.get("payment_group", "")
                pay_code = paid_entry.get("payment_id", "")
                bank_ref = paid_entry.get("bank_reference_id", "")

                execute_query(
                    conn,
                    """UPDATE payments SET
                        payment_status = 'completed',
                        gq_application_code = %s, gq_order_code = %s,
                        gq_payment_method = %s, gq_payment_code = %s,
                        gq_bank_reference_id = %s, transaction_id = %s,
                        bank_details = %s, paid_at = %s, updated_at = %s
                       WHERE id = %s""",
                    (app_code, order_code, pay_method, pay_code,
                     bank_ref, pay_code or app_code,
                     f"GrayQuest {pay_method.upper()}" if pay_method else "GrayQuest",
                     now, now, str(payment["id"])),
                )
                execute_query(
                    conn,
                    """UPDATE verification_requests SET
                        status = 'PAYMENT_APPROVED', application_status = 'Payment Approved',
                        updated_at = %s WHERE id = %s AND status NOT IN ('PAYMENT_APPROVED', 'COMPLETED', 'IN_PROCESS')""",
                    (now, verification_id),
                )
                conn.commit()
                _generate_invoice_number(conn, str(payment["id"]))
                _send_tracking_email_if_success(verification_id, float(payment["amount"]), conn)

                # Re-fetch the updated payment record
                payment = execute_query(
                    conn,
                    """SELECT p.*, vr.tracking_number, vr.first_name, vr.last_name,
                              vr.receiver_email, vr.student_number, vr.status AS vr_status
                       FROM payments p
                       JOIN verification_requests vr ON vr.id = p.verification_id
                       WHERE p.id = %s""",
                    (str(payment["id"]),),
                    fetch_one=True,
                )
                logger.info("verify-status: Synced payment %s as completed via GQ Status API", str(payment["id"]))

            elif failed_entry:
                now = datetime.now(timezone.utc)
                execute_query(
                    conn,
                    """UPDATE payments SET payment_status = 'failed', updated_at = %s WHERE id = %s""",
                    (now, str(payment["id"])),
                )
                conn.commit()
                payment = {**payment, "payment_status": "failed"}
                logger.info("verify-status: Synced payment %s as failed via GQ Status API", str(payment["id"]))

        except Exception as e:
            logger.warning("verify-status: Could not check GQ Status API for ref=%s: %s", ref, e)

    # Note: studentName and email are intentionally omitted — this endpoint is
    # unauthenticated and the ref+vid params can leak via browser history/referrer.
    return {
        "paymentId": str(payment["id"]),
        "verificationId": str(payment["verification_id"]),
        "amount": float(payment["amount"]),
        "paymentStatus": payment["payment_status"],
        "trackingNumber": payment.get("tracking_number") or "",
        "gqPaymentMethod": payment.get("gq_payment_method") or "",
        "invoiceNumber": payment.get("invoice_number") or "",
        "paidAt": str(payment["paid_at"]) if payment.get("paid_at") else None,
    }


# ── Resolve Payment by GQ Application Code ────────────────

@router.get("/resolve-gq")
@limiter.limit("30/minute")
def resolve_gq_payment(
    request: Request,
    mihpayid: str = Query(..., description="GQ application code from redirect URL"),
    vid: Optional[str] = Query(default=None, description="Verification ID (from sessionStorage)"),
    conn=Depends(get_db),
):
    """Resolve payment using GrayQuest redirect params (mihpayid = application_code).
    GQ overwrites our query params on redirect, so the frontend uses this
    to find the payment when ref/vid are not available.

    If vid is provided, the backend can scope the GQ Status API lookup to a single
    payment instead of enumerating all pending payments.
    """
    # Fast path: check if any payment already has this application code stored
    payment = execute_query(
        conn,
        """SELECT p.*, vr.tracking_number, vr.first_name, vr.last_name,
                  vr.receiver_email, vr.student_number, vr.status AS vr_status
           FROM payments p
           JOIN verification_requests vr ON vr.id = p.verification_id
           WHERE p.gq_application_code = %s
           ORDER BY p.created_at DESC LIMIT 1""",
        (mihpayid,),
        fetch_one=True,
    )

    # If not found locally, use vid to look up the specific pending payment
    # and call GQ Status API for just that one (no blind enumeration).
    if not payment and vid:
        pending = execute_query(
            conn,
            """SELECT p.*, vr.tracking_number, vr.first_name, vr.last_name,
                      vr.receiver_email, vr.student_number, vr.status AS vr_status
               FROM payments p
               JOIN verification_requests vr ON vr.id = p.verification_id
               WHERE p.verification_id = %s AND p.payment_status = 'pending'
               ORDER BY p.created_at DESC LIMIT 1""",
            (vid,),
            fetch_one=True,
        )
        if pending:
            try:
                gq_data = fetch_payment_status(
                    student_id=pending["student_number"] or vid[:16],
                    reference_id=pending["gq_reference_id"] or "",
                )
                raw_data = gq_data.get("data")
                entries = [raw_data] if isinstance(raw_data, dict) else (raw_data if isinstance(raw_data, list) else [])
                match = next((e for e in entries if e.get("application_code") == mihpayid), None)
                if match:
                    payment = pending
                    now = datetime.now(timezone.utc)
                    verification_id = str(payment["verification_id"])
                    gq_status = match.get("payment_status", "")

                    if gq_status == "PAID":
                        execute_query(
                            conn,
                            """UPDATE payments SET
                                payment_status = 'completed',
                                gq_application_code = %s, gq_order_code = %s,
                                gq_payment_method = %s, gq_payment_code = %s,
                                gq_bank_reference_id = %s, transaction_id = %s,
                                bank_details = %s, paid_at = %s, updated_at = %s
                               WHERE id = %s""",
                            (mihpayid, match.get("order_code", ""),
                             match.get("payment_group", ""), match.get("payment_id", ""),
                             match.get("bank_reference_id", ""),
                             match.get("payment_id", "") or mihpayid,
                             f"GrayQuest {match.get('payment_group', '').upper()}" if match.get("payment_group") else "GrayQuest",
                             now, now, str(payment["id"])),
                        )
                        execute_query(
                            conn,
                            """UPDATE verification_requests SET
                                status = 'PAYMENT_APPROVED', application_status = 'Payment Approved',
                                updated_at = %s WHERE id = %s AND status NOT IN ('PAYMENT_APPROVED', 'COMPLETED', 'IN_PROCESS')""",
                            (now, verification_id),
                        )
                        conn.commit()
                        _generate_invoice_number(conn, str(payment["id"]))
                        _send_tracking_email_if_success(verification_id, float(payment["amount"]), conn)
                    elif gq_status == "FAILED":
                        execute_query(
                            conn,
                            """UPDATE payments SET payment_status = 'failed',
                                gq_application_code = %s, updated_at = %s WHERE id = %s""",
                            (mihpayid, now, str(payment["id"])),
                        )
                        conn.commit()

                    # Re-fetch updated payment
                    payment = execute_query(
                        conn,
                        """SELECT p.*, vr.tracking_number, vr.first_name, vr.last_name,
                                  vr.receiver_email, vr.student_number, vr.status AS vr_status
                           FROM payments p
                           JOIN verification_requests vr ON vr.id = p.verification_id
                           WHERE p.id = %s""",
                        (str(pending["id"]),),
                        fetch_one=True,
                    )
            except Exception as e:
                logger.warning("resolve-gq: Error checking GQ for vid=%s: %s", vid, e)

    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found for this application code")

    # Note: studentName and email are intentionally omitted — this endpoint is
    # unauthenticated and the mihpayid/vid params can leak via browser history/referrer.
    return {
        "paymentId": str(payment["id"]),
        "verificationId": str(payment["verification_id"]),
        "amount": float(payment["amount"]),
        "paymentStatus": payment["payment_status"],
        "trackingNumber": payment.get("tracking_number") or "",
        "gqPaymentMethod": payment.get("gq_payment_method") or "",
        "invoiceNumber": payment.get("invoice_number") or "",
        "paidAt": str(payment["paid_at"]) if payment.get("paid_at") else None,
    }


# ── GrayQuest Webhook ──────────────────────────────────────

@router.post("/webhook")
async def grayquest_webhook(request: Request, background_tasks: BackgroundTasks, conn=Depends(get_db)):
    """Receive real-time payment updates from GrayQuest.
    Security: IP allowlist + optional HMAC signature verification.
    Idempotent: duplicate events logged but not re-processed.
    """
    source_ip = request.client.host if request.client else "unknown"
    if not verify_webhook_ip(source_ip):
        raise HTTPException(status_code=403, detail="Forbidden: IP not whitelisted")

    # Read raw bytes first so we can verify HMAC before parsing
    raw_body = await request.body()
    sig_header = request.headers.get("X-GQ-Signature", "")
    if not verify_webhook_signature(raw_body, sig_header):
        logger.warning("GQ webhook HMAC mismatch from IP %s", source_ip)
        raise HTTPException(status_code=403, detail="Forbidden: invalid webhook signature")

    try:
        import json as _json
        body = _json.loads(raw_body)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON payload")

    event = body.get("event", "")
    reference_id = body.get("reference_id", "")
    app_code = body.get("application_details", {}).get("code", "")
    order_code = body.get("order_details", {}).get("code", "")
    order_amount = body.get("order_details", {}).get("amount")
    payment_details = body.get("payment_details", {})
    payment_status_gq = payment_details.get("status", "")
    payment_amount = payment_details.get("amount") or order_amount
    payment_method = payment_details.get("method", "")
    payment_code = payment_details.get("code", "")
    bank_ref = payment_details.get("bank_reference_id", "")

    logger.info(
        "GQ webhook: event=%s ref=%s app=%s status=%s amount=%s ip=%s",
        event, reference_id, app_code, payment_status_gq, payment_amount, source_ip,
    )

    # Log every webhook
    execute_query(
        conn,
        """INSERT INTO payment_webhook_logs
           (event, reference_id, application_code, order_code,
            payment_status, amount, raw_payload, source_ip)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
        (event, reference_id, app_code, order_code,
         payment_status_gq, payment_amount, json.dumps(body), source_ip),
    )
    conn.commit()

    # Only process payment events
    if event not in ("dt.payment.captured", "dt.payment.failed", "dt.payment.authorized"):
        return {"status": "ok", "message": f"Event {event} logged"}

    payment = execute_query(
        conn,
        "SELECT * FROM payments WHERE gq_reference_id = %s ORDER BY created_at DESC LIMIT 1",
        (reference_id,),
        fetch_one=True,
    )
    if not payment:
        logger.warning("Webhook ref %s not matched", reference_id)
        return {"status": "ok", "message": "Reference not matched — logged"}

    if payment["payment_status"] == "completed" and event == "dt.payment.captured":
        return {"status": "ok", "message": "Already processed"}

    now = datetime.now(timezone.utc)
    verification_id = str(payment["verification_id"])

    if event == "dt.payment.captured":
        # Never let a capture event mark a request paid for less than it owes.
        # The amount is decided server-side at order creation; the webhook only
        # confirms it. A short-pay would otherwise unlock the full service.
        expected = float(payment["amount"])
        try:
            received = float(payment_amount)
        except (TypeError, ValueError):
            received = None
        if received is None or received + 0.01 < expected:
            logger.error(
                "GQ webhook amount mismatch for ref=%s: expected %s, received %r — not marking paid",
                reference_id, expected, payment_amount,
            )
            return {"status": "ok", "message": "Amount mismatch — logged, not processed"}
        execute_query(
            conn,
            """UPDATE payments SET
                payment_status = 'completed',
                gq_application_code = %s, gq_order_code = %s,
                gq_payment_method = %s, gq_payment_code = %s,
                gq_bank_reference_id = %s, transaction_id = %s,
                bank_details = %s, paid_at = %s, updated_at = %s
               WHERE id = %s""",
            (app_code, order_code, payment_method, payment_code,
             bank_ref, payment_code or app_code,
             f"GrayQuest {payment_method.upper()}" if payment_method else "GrayQuest",
             now, now, str(payment["id"])),
        )
        execute_query(
            conn,
            """UPDATE verification_requests SET
                status = 'PAYMENT_APPROVED', application_status = 'Payment Approved',
                updated_at = %s WHERE id = %s AND status NOT IN ('PAYMENT_APPROVED', 'COMPLETED', 'IN_PROCESS')""",
            (now, verification_id),
        )
        conn.commit()
        _generate_invoice_number(conn, str(payment["id"]))

        # Pre-fetch email data while conn is still valid, then schedule
        # email delivery as a background task so the webhook responds to
        # GrayQuest immediately without blocking on SMTP.
        try:
            email_req = execute_query(
                conn,
                "SELECT first_name, last_name, receiver_email, tracking_number FROM verification_requests WHERE id = %s",
                (verification_id,),
                fetch_one=True,
            )
            if email_req and email_req.get("receiver_email") and email_req.get("tracking_number"):
                background_tasks.add_task(
                    send_tracking_email,
                    to_email=email_req["receiver_email"],
                    student_name=f"{email_req['first_name']} {email_req['last_name']}".strip(),
                    tracking_number=email_req["tracking_number"],
                    amount_paid=float(payment["amount"]),
                    request_id=verification_id,
                )
        except Exception as e:
            logger.warning("Could not schedule tracking email for %s: %s", verification_id, e)

    elif event == "dt.payment.failed":
        execute_query(
            conn,
            """UPDATE payments SET
                payment_status = 'failed',
                gq_application_code = %s, gq_order_code = %s,
                gq_payment_method = %s, gq_payment_code = %s,
                gq_bank_reference_id = %s, updated_at = %s
               WHERE id = %s""",
            (app_code, order_code, payment_method, payment_code, bank_ref, now, str(payment["id"])),
        )
        execute_query(
            conn,
            """UPDATE verification_requests SET
                status = 'PAYMENT_FAILED', application_status = 'Payment Failed',
                updated_at = %s WHERE id = %s AND status = 'PENDING_PAYMENT'""",
            (now, verification_id),
        )
        conn.commit()

    elif event == "dt.payment.authorized":
        execute_query(
            conn,
            "UPDATE payments SET gq_application_code = %s, gq_order_code = %s, updated_at = %s WHERE id = %s",
            (app_code, order_code, now, str(payment["id"])),
        )
        conn.commit()

    execute_query(
        conn,
        "UPDATE payment_webhook_logs SET processed = TRUE WHERE reference_id = %s AND event = %s AND processed = FALSE",
        (reference_id, event),
    )
    conn.commit()

    return {"status": "ok", "message": f"Event {event} processed"}


def _generate_invoice_number(conn, payment_id: str):
    """Generate sequential invoice: NMIMS-INV-YYYYMM-NNNN."""
    try:
        now = datetime.now(timezone.utc)
        prefix = f"NMIMS-INV-{now.strftime('%Y%m')}-"
        last = execute_query(
            conn,
            "SELECT invoice_number FROM payments WHERE invoice_number LIKE %s ORDER BY invoice_number DESC LIMIT 1",
            (prefix + "%",),
            fetch_one=True,
        )
        seq = 1
        if last and last.get("invoice_number"):
            try:
                seq = int(last["invoice_number"].split("-")[-1]) + 1
            except ValueError:
                seq = 1
        inv_num = f"{prefix}{seq:04d}"
        execute_query(
            conn,
            "UPDATE payments SET invoice_number = %s, invoice_generated_at = %s WHERE id = %s",
            (inv_num, now, payment_id),
        )
        conn.commit()
    except Exception as e:
        logger.warning("Invoice generation failed for %s: %s", payment_id, e)


# ── Status Check Fallback ──────────────────────────────────

@router.get("/check-status/{verification_id}")
def check_payment_status_from_gq(verification_id: str, current_user=Depends(get_current_user_or_agency), conn=Depends(get_db)):
    """Poll GQ Status Fetch API and sync local DB. Fallback if webhook missed."""
    _assert_payment_ownership(conn, verification_id, current_user)
    payment = execute_query(
        conn,
        "SELECT * FROM payments WHERE verification_id = %s ORDER BY created_at DESC LIMIT 1",
        (verification_id,),
        fetch_one=True,
    )
    if not payment:
        raise HTTPException(status_code=404, detail="No payment found")

    req = execute_query(
        conn,
        "SELECT student_number FROM verification_requests WHERE id = %s",
        (verification_id,),
        fetch_one=True,
    )
    student_id = req.get("student_number") if req else verification_id[:16]

    try:
        gq_data = fetch_payment_status(
            student_id=student_id,
            reference_id=payment.get("gq_reference_id") or "",
        )
    except RuntimeError as e:
        logger.error("GQ status fetch failed for verification %s: %s", verification_id, e)
        raise HTTPException(status_code=502, detail="Payment gateway is unavailable. Please try again shortly.")

    # GQ returns `data` as a list (no ref filter) or a single object (with ref filter)
    raw_data = gq_data.get("data")
    if isinstance(raw_data, dict):
        payments_list = [raw_data]
    elif isinstance(raw_data, list):
        payments_list = raw_data
    else:
        payments_list = []
    paid = any(p.get("payment_status") == "PAID" for p in payments_list)

    if paid and payment["payment_status"] != "completed":
        now = datetime.now(timezone.utc)
        paid_entry = next(p for p in payments_list if p.get("payment_status") == "PAID")
        execute_query(
            conn,
            """UPDATE payments SET payment_status = 'completed',
                gq_application_code = %s, gq_order_code = %s,
                gq_payment_method = %s, transaction_id = %s,
                gq_bank_reference_id = %s, paid_at = %s, updated_at = %s
               WHERE id = %s""",
            (paid_entry.get("application_code", ""), paid_entry.get("order_code", ""),
             paid_entry.get("payment_group", ""), paid_entry.get("payment_id", ""),
             paid_entry.get("bank_reference_id", ""), now, now, str(payment["id"])),
        )
        execute_query(
            conn,
            """UPDATE verification_requests SET
                status = 'PAYMENT_APPROVED', application_status = 'Payment Approved',
                updated_at = %s WHERE id = %s AND status NOT IN ('PAYMENT_APPROVED', 'COMPLETED', 'IN_PROCESS')""",
            (now, verification_id),
        )
        conn.commit()
        _generate_invoice_number(conn, str(payment["id"]))
        _send_tracking_email_if_success(verification_id, float(payment["amount"]), conn)

    # Response minimisation: the raw gateway payload carried gateway-internal
    # fields the browser has no use for. Return only the resolved status.
    return {
        "localStatus": "completed" if paid else payment["payment_status"],
        "gatewayStatus": "PAID" if paid else "PENDING",
    }


# ── Payment History ─────────────────────────────────────────

@router.get("/history/{verification_id}")
def get_payment_history(verification_id: str, current_user=Depends(get_current_user_or_agency), conn=Depends(get_db)):
    """All payment attempts for a verification request."""
    _assert_payment_ownership(conn, verification_id, current_user)
    rows = execute_query(
        conn,
        "SELECT * FROM payments WHERE verification_id = %s ORDER BY created_at DESC",
        (verification_id,),
        fetch_all=True,
    )
    if not rows:
        raise HTTPException(status_code=404, detail="No payments found")

    return {
        "payments": [
            {
                "id": str(p["id"]),
                "amount": float(p["amount"]),
                "paymentStatus": p["payment_status"],
                "paymentMethod": p.get("gq_payment_method") or p.get("payment_method") or "",
                "transactionId": p.get("transaction_id") or "",
                "referenceId": p.get("gq_reference_id") or "",
                "invoiceNumber": p.get("invoice_number") or "",
                "paidAt": str(p["paid_at"]) if p.get("paid_at") else None,
                "createdAt": str(p["created_at"]) if p.get("created_at") else None,
            }
            for p in (rows if isinstance(rows, list) else [rows])
        ]
    }


# ── Legacy Get Payment ──────────────────────────────────────

@router.get("/{verification_id}")
def get_payment(verification_id: str, current_user=Depends(get_current_user_or_agency), conn=Depends(get_db)):
    """Get latest payment info (backward compat)."""
    _assert_payment_ownership(conn, verification_id, current_user)
    payment = execute_query(
        conn,
        "SELECT * FROM payments WHERE verification_id = %s ORDER BY created_at DESC LIMIT 1",
        (verification_id,),
        fetch_one=True,
    )
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")

    return {
        "id": str(payment["id"]),
        "verificationId": str(payment["verification_id"]),
        "amount": float(payment["amount"]),
        "paymentMethod": payment.get("gq_payment_method") or payment.get("payment_method") or "",
        "transactionId": payment.get("transaction_id") or "",
        "bankDetails": payment.get("bank_details") or "",
        "paymentStatus": payment["payment_status"],
        "invoiceNumber": payment.get("invoice_number") or "",
        "paidAt": str(payment["paid_at"]) if payment.get("paid_at") else None,
    }
