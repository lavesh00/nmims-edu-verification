"""Payment routes."""
import uuid
import logging
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from app.database import get_db, execute_query
from app.auth import get_current_user_or_agency
from app.models.schemas import PaymentInitiate, PaymentCallback
from app.services.email_service import send_tracking_email

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/payments", tags=["payments"])


def _send_tracking_email_if_success(data_status: str, verification_id: str, amount: float, conn):
    """Send tracking email after successful payment. Best-effort — never blocks the response."""
    if data_status != "completed":
        return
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
            )
    except Exception as e:
        logger.warning(f"Could not send tracking email for {verification_id}: {e}")


@router.post("/initiate")
def initiate_payment(data: PaymentInitiate, current_user=Depends(get_current_user_or_agency), conn=Depends(get_db)):
    """Create a pending payment record for a verification request (authenticated)."""
    req = execute_query(
        conn,
        "SELECT * FROM verification_requests WHERE id = %s",
        (data.verification_id,),
        fetch_one=True,
    )
    if not req:
        raise HTTPException(status_code=404, detail="Verification request not found")

    existing = execute_query(
        conn,
        "SELECT * FROM payments WHERE verification_id = %s AND payment_status = 'completed'",
        (data.verification_id,),
        fetch_one=True,
    )
    if existing:
        raise HTTPException(status_code=400, detail="Payment already completed for this request")

    payment = execute_query(
        conn,
        """INSERT INTO payments (verification_id, amount, payment_method, payment_status)
           VALUES (%s, %s, %s, 'pending') RETURNING *""",
        (data.verification_id, float(req["amount_payable"]), data.payment_method),
        fetch_one=True,
    )
    conn.commit()

    return {
        "id": str(payment["id"]),
        "verificationId": str(payment["verification_id"]),
        "amount": float(payment["amount"]),
        "paymentMethod": payment["payment_method"],
        "paymentStatus": payment["payment_status"],
    }


@router.post("/initiate-public")
def initiate_payment_public(data: PaymentInitiate, conn=Depends(get_db)):
    """Create a pending payment for anonymous (student) verification requests."""
    req = execute_query(
        conn,
        "SELECT * FROM verification_requests WHERE id = %s",
        (data.verification_id,),
        fetch_one=True,
    )
    if not req:
        raise HTTPException(status_code=404, detail="Verification request not found")

    # Only allow for anonymous submissions (no user_id or agency_id)
    if req.get("user_id") is not None or req.get("agency_id") is not None:
        raise HTTPException(status_code=403, detail="Use the authenticated payment endpoint")

    existing = execute_query(
        conn,
        "SELECT * FROM payments WHERE verification_id = %s AND payment_status = 'completed'",
        (data.verification_id,),
        fetch_one=True,
    )
    if existing:
        raise HTTPException(status_code=400, detail="Payment already completed for this request")

    payment = execute_query(
        conn,
        """INSERT INTO payments (verification_id, amount, payment_method, payment_status)
           VALUES (%s, %s, %s, 'pending') RETURNING *""",
        (data.verification_id, float(req["amount_payable"]), data.payment_method),
        fetch_one=True,
    )
    conn.commit()

    return {
        "id": str(payment["id"]),
        "verificationId": str(payment["verification_id"]),
        "amount": float(payment["amount"]),
        "paymentMethod": payment["payment_method"],
        "paymentStatus": payment["payment_status"],
    }


@router.post("/callback")
def payment_callback(data: PaymentCallback, current_user=Depends(get_current_user_or_agency), conn=Depends(get_db)):
    """Payment callback - requires auth. Marks payment as completed."""
    payment = execute_query(
        conn,
        "SELECT * FROM payments WHERE verification_id = %s ORDER BY created_at DESC LIMIT 1",
        (data.verification_id,),
        fetch_one=True,
    )
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")

    now = datetime.now(timezone.utc)

    execute_query(
        conn,
        """UPDATE payments SET payment_status = %s, transaction_id = %s,
           bank_details = %s, paid_at = %s, updated_at = %s WHERE id = %s""",
        (data.status, data.transaction_id, data.bank_details or "Payment Gateway", now, now, str(payment["id"])),
    )

    new_status = "PENDING_PAYMENT_APPROVAL" if data.status == "completed" else "PAYMENT_FAILED"
    new_app_status = "Payment Received" if data.status == "completed" else "Payment Failed"

    execute_query(
        conn,
        """UPDATE verification_requests SET status = %s, application_status = %s, updated_at = %s
           WHERE id = %s""",
        (new_status, new_app_status, now, data.verification_id),
    )
    conn.commit()

    # Send tracking email (best-effort, non-blocking)
    _send_tracking_email_if_success(data.status, data.verification_id, float(payment["amount"]), conn)

    return {
        "id": str(payment["id"]),
        "verificationId": data.verification_id,
        "transactionId": data.transaction_id,
        "paymentStatus": data.status,
        "message": "Payment processed successfully",
    }


@router.post("/callback-public")
def payment_callback_public(data: PaymentCallback, conn=Depends(get_db)):
    """Public payment callback for anonymous student submissions only."""
    req = execute_query(
        conn,
        "SELECT * FROM verification_requests WHERE id = %s",
        (data.verification_id,),
        fetch_one=True,
    )
    if not req:
        raise HTTPException(status_code=404, detail="Verification request not found")

    # Only allow for anonymous submissions
    if req.get("user_id") is not None or req.get("agency_id") is not None:
        raise HTTPException(status_code=403, detail="Use the authenticated payment callback")

    payment = execute_query(
        conn,
        "SELECT * FROM payments WHERE verification_id = %s ORDER BY created_at DESC LIMIT 1",
        (data.verification_id,),
        fetch_one=True,
    )
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")

    now = datetime.now(timezone.utc)

    execute_query(
        conn,
        """UPDATE payments SET payment_status = %s, transaction_id = %s,
           bank_details = %s, paid_at = %s, updated_at = %s WHERE id = %s""",
        (data.status, data.transaction_id, data.bank_details or "Payment Gateway", now, now, str(payment["id"])),
    )

    new_status = "PENDING_PAYMENT_APPROVAL" if data.status == "completed" else "PAYMENT_FAILED"
    new_app_status = "Payment Received" if data.status == "completed" else "Payment Failed"

    execute_query(
        conn,
        """UPDATE verification_requests SET status = %s, application_status = %s, updated_at = %s
           WHERE id = %s""",
        (new_status, new_app_status, now, data.verification_id),
    )
    conn.commit()

    # Send tracking email (best-effort, non-blocking)
    _send_tracking_email_if_success(data.status, data.verification_id, float(payment["amount"]), conn)

    return {
        "id": str(payment["id"]),
        "verificationId": data.verification_id,
        "transactionId": data.transaction_id,
        "paymentStatus": data.status,
        "message": "Payment processed successfully",
    }


@router.get("/{verification_id}")
def get_payment(verification_id: str, current_user=Depends(get_current_user_or_agency), conn=Depends(get_db)):
    """Get payment info for a verification request. Requires auth."""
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
        "paymentMethod": payment["payment_method"],
        "transactionId": payment["transaction_id"],
        "bankDetails": payment["bank_details"],
        "paymentStatus": payment["payment_status"],
        "paidAt": str(payment["paid_at"]) if payment["paid_at"] else None,
    }
