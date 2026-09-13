"""Verification request routes."""
import io
import os
import uuid
import string
import secrets
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File, Form, Query
from fastapi.responses import FileResponse, StreamingResponse
from typing import Optional
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.colors import HexColor, black, white
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from app.database import get_db, execute_query
from fastapi.security import HTTPAuthorizationCredentials
from app.auth import (
    assert_token_fresh, assert_token_not_revoked, decode_token, get_current_principal,
    get_current_user_or_agency, security,
)
from app.services.fee_service import calculate_fee
from app.config import UPLOAD_DIR, MAX_FILE_SIZE
from app.rate_limit import limiter
from app.security import (
    ALLOWED_DOC_EXTENSIONS,
    read_upload_limited,
    resolve_upload_path,
    safe_mime_for,
    sanitize_download_filename,
    strip_control_chars,
    valid_uuid_or_404,
    validate_email_address,
    validated_extension,
)

# request_type values that non-admin callers may supply. "Government" is the
# fee-exempt type and is never client-supplied.
_ALLOWED_PUBLIC_REQUEST_TYPES = {"Regular", "Urgent"}

# A rejected application can be corrected and re-reviewed without paying again.
# Bounded so the free path cannot be used for unlimited reprocessing.
_MAX_RESUBMISSIONS = 3


def _resolve_request_type(current_user: dict, request_type: str) -> str:
    """Validate a client-supplied request_type, overriding it with the
    fee-exempt "Government" type only for agencies a super admin has explicitly
    granted an exemption.

    This used to key off ``agency_type`` — a free-text field the applicant fills
    in on the PUBLIC registration form. Typing "Government Body" there therefore
    bought a permanent 100%% fee waiver, since nothing downstream re-checked the
    claim. Entitlement now comes from ``agencies.fee_exempt``, which only
    ``PATCH /api/admin/agencies/{id}/fee-exemption`` can set.
    """
    if current_user.get("type") == "agency":
        if bool(current_user.get("data", {}).get("fee_exempt")):
            return "Government"
    if request_type not in _ALLOWED_PUBLIC_REQUEST_TYPES:
        raise HTTPException(status_code=400, detail="Invalid request_type. Allowed: Regular, Urgent")
    return request_type


def _generate_tracking_number() -> str:
    """Generate a random tracking number in format VER-XXXXXXXX (8 uppercase alphanumeric).

    Uses ``secrets`` rather than ``random``: combined with the applicant email
    this value authenticates the public tracking, invoice, attachment-download
    and resubmission flows, so a predictable sequence would be a credential leak.
    """
    chars = string.ascii_uppercase + string.digits
    random_part = "".join(secrets.choice(chars) for _ in range(8))
    return f"VER-{random_part}"

router = APIRouter(prefix="/api/verification-requests", tags=["verification"])


def _save_file(file: UploadFile, category: str) -> dict:
    """Save uploaded file to disk and return metadata."""
    ext = validated_extension(file.filename, ALLOWED_DOC_EXTENSIONS)
    contents = read_upload_limited(file)
    stored_name = f"{uuid.uuid4().hex}{ext}"
    dir_path = os.path.join(UPLOAD_DIR, category)
    os.makedirs(dir_path, exist_ok=True)
    file_path = os.path.join(dir_path, stored_name)

    with open(file_path, "wb") as f:
        f.write(contents)

    return {
        # Never trust the client's Content-Type: it is echoed back on download,
        # so it is derived from the validated extension instead.
        "original_name": sanitize_download_filename(file.filename, "document"),
        "stored_name": stored_name,
        "mime_type": safe_mime_for(ext),
        "file_size": len(contents),
        "file_path": f"{category}/{stored_name}",
    }


def _build_request_out(conn, req: dict, include_internal: bool = False) -> dict:
    """Build a verification request response.

    ``include_internal`` gates the internal review-workflow fields (the reviewer
    email addresses a request was forwarded to, the admin's forwarding remark,
    and the reviewer's comment). Those describe internal staff and internal
    handling and must never reach the external applicant, who reaches this
    through the public tracking flow. Default is the external (minimal) view;
    admins and the forwarded reviewer opt in. The applicant's UI already hid
    these, but the API sent them anyway — client-side hiding is not a boundary.
    """
    req_id = str(req["id"])

    # Get school/campus/programme names
    school_name = campus_name = programme_name = None
    if req.get("school_id"):
        s = execute_query(conn, "SELECT full_name FROM schools WHERE id = %s", (req["school_id"],), fetch_one=True)
        if s:
            school_name = s["full_name"]
    if req.get("campus_id"):
        c = execute_query(conn, "SELECT name FROM campuses WHERE id = %s", (req["campus_id"],), fetch_one=True)
        if c:
            campus_name = c["name"]
    if req.get("programme_id"):
        p = execute_query(conn, "SELECT name FROM programmes WHERE id = %s", (req["programme_id"],), fetch_one=True)
        if p:
            programme_name = p["name"]

    # Get attachments
    attachments = execute_query(
        conn,
        "SELECT * FROM attachments WHERE verification_id = %s ORDER BY created_at",
        (req_id,),
        fetch_all=True,
    )

    # Get payment
    payment = execute_query(
        conn,
        "SELECT * FROM payments WHERE verification_id = %s ORDER BY created_at DESC LIMIT 1",
        (req_id,),
        fetch_one=True,
    )

    att_list = []
    approved_doc = None
    approved_docs = []
    rejection_doc = None
    for a in (attachments or []):
        att = {
            "id": str(a["id"]),
            "fileCategory": a["file_category"],
            "originalName": a["original_name"],
            "mimeType": a["mime_type"],
            "fileSize": a["file_size"],
            "createdAt": str(a["created_at"]) if a["created_at"] else None,
        }
        if a["file_category"] == "approved_document":
            approved_doc = att  # last one for backward compat
            approved_docs.append(att)
        elif a["file_category"] == "rejection_document":
            rejection_doc = att
        else:
            att_list.append(att)

    pay_out = None
    if payment:
        # Amount and status are the requester's own and harmless. The rest
        # identifies the transaction inside the payment gateway and the bank;
        # no applicant or agency screen reads it, only the admin review page,
        # which opts into the internal view.
        pay_out = {
            "amount": float(payment["amount"]),
            "paymentStatus": payment["payment_status"],
        }
        if include_internal:
            pay_out.update({
                "id": str(payment["id"]),
                "transactionId": payment.get("transaction_id") or "",
                "bankDetails": payment.get("bank_details") or "",
                "gqApplicationCode": payment.get("gq_application_code") or "",
                "gqOrderCode": payment.get("gq_order_code") or "",
                "gqReferenceId": payment.get("gq_reference_id") or "",
                "gqBankReferenceId": payment.get("gq_bank_reference_id") or "",
                "gqPaymentMethod": payment.get("gq_payment_method") or "",
                "gqPaymentCode": payment.get("gq_payment_code") or "",
                "invoiceNumber": payment.get("invoice_number") or "",
            })

    out = {
        "id": req_id,
        "trackingNumber": req.get("tracking_number"),
        "requesterType": req["requester_type"],
        "firstName": req["first_name"],
        "lastName": req["last_name"],
        "studentNumber": req["student_number"],
        "schoolId": req.get("school_id"),
        "campusId": req.get("campus_id"),
        "programmeId": req.get("programme_id"),
        "schoolName": school_name,
        "campusName": campus_name,
        "programmeName": programme_name,
        "stream": req.get("stream"),
        "semester": req.get("semester"),
        "yearOfPassing": req.get("year_of_passing"),
        "cgpa": req.get("cgpa"),
        "contactNumber": req.get("contact_number"),
        "receiverEmail": req.get("receiver_email"),
        "requestType": req["request_type"],
        "baseAmount": float(req["base_amount"]),
        "gstAmount": float(req["gst_amount"]),
        "amountPayable": float(req["amount_payable"]),
        "applicationStatus": req["application_status"],
        "status": req["status"],
        "rejectionReason": req.get("rejection_reason"),
        "isResubmission": req.get("is_resubmission") or False,
        "resubmissionCount": req.get("resubmission_count") or 0,
        "resubmissionReason": req.get("resubmission_reason"),
        "previousRejectionReason": req.get("previous_rejection_reason"),
        "agencyId": str(req["agency_id"]) if req.get("agency_id") else None,
        "createdAt": str(req["created_at"]) if req.get("created_at") else None,
        "updatedAt": str(req["updated_at"]) if req.get("updated_at") else None,
        "attachments": att_list,
        "payment": pay_out,
        "approvedDocument": approved_doc,
        "approvedDocuments": approved_docs,
        "rejectionDocument": rejection_doc,
        "draftName": req.get("draft_name"),
    }

    if include_internal:
        # Internal review workflow — admins and the forwarded reviewer only.
        out.update({
            "forwardedTo": req.get("forwarded_to"),
            "forwardedDate": str(req["forwarded_date"]) if req.get("forwarded_date") else None,
            "forwardReason": req.get("forward_reason"),
            "reviewerComment": req.get("reviewer_comment"),
            "reviewerCommentBy": req.get("reviewer_comment_by"),
            "reviewerCommentDate": str(req["reviewer_comment_date"]) if req.get("reviewer_comment_date") else None,
        })

    return out


@router.post("/public")
@limiter.limit("10/minute")
def create_public_verification_request(
    request: Request,
    first_name: str = Form(...),
    last_name: str = Form(...),
    student_number: str = Form(...),
    school_id: int = Form(...),
    campus_id: int = Form(...),
    programme_id: int = Form(...),
    stream: Optional[str] = Form(None),
    semester: Optional[str] = Form(None),
    year_of_passing: str = Form(...),
    cgpa: Optional[str] = Form(None),
    contact_number: str = Form(...),
    receiver_email: str = Form(...),
    request_type: str = Form("Regular"),
    requester_type: str = Form("student"),
    degree_certificate: Optional[UploadFile] = File(None),
    marksheet: Optional[UploadFile] = File(None),
    conn=Depends(get_db),
):
    """Create a verification request without authentication (anonymous student submission)."""
    if request_type not in _ALLOWED_PUBLIC_REQUEST_TYPES:
        raise HTTPException(status_code=400, detail="Invalid request_type. Allowed: Regular, Urgent")
    # receiver_email becomes an SMTP recipient and one half of the tracking
    # credential, so it has to be a real address with no header-injection payload.
    receiver_email = validate_email_address(receiver_email, "receiver email")
    contact_number = strip_control_chars(contact_number)
    # Calculate fee — always a direct student submission on this endpoint
    fee = calculate_fee(conn, year_of_passing, request_type, requester_type="student")

    # Generate unique tracking number
    tracking_number = _generate_tracking_number()
    # Ensure uniqueness
    for _ in range(10):
        existing = execute_query(
            conn,
            "SELECT id FROM verification_requests WHERE tracking_number = %s",
            (tracking_number,),
            fetch_one=True,
        )
        if not existing:
            break
        tracking_number = _generate_tracking_number()

    # Insert request with user_id = NULL
    req = execute_query(
        conn,
        """INSERT INTO verification_requests (
               tracking_number, requester_type, user_id, agency_id,
               first_name, last_name, student_number,
               school_id, campus_id, programme_id,
               stream, semester, year_of_passing, cgpa,
               contact_number, receiver_email,
               request_type, base_amount, gst_amount, amount_payable,
               application_status, status
           ) VALUES (%s,%s,NULL,NULL,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'Pending','PENDING_PAYMENT')
           RETURNING *""",
        (
            tracking_number, requester_type,
            first_name, last_name, student_number,
            school_id, campus_id, programme_id,
            stream, semester, year_of_passing, cgpa,
            contact_number, receiver_email,
            request_type, fee["base_amount"], fee["gst_amount"], fee["amount_payable"],
        ),
        fetch_one=True,
    )
    req_id = str(req["id"])

    # Save files
    if degree_certificate and degree_certificate.filename:
        meta = _save_file(degree_certificate, "degree_certificates")
        execute_query(
            conn,
            """INSERT INTO attachments (verification_id, file_category, original_name, stored_name, mime_type, file_size, file_path, uploaded_by_type, uploaded_by_id)
               VALUES (%s, 'degree_certificate', %s, %s, %s, %s, %s, 'anonymous', NULL)""",
            (req_id, meta["original_name"], meta["stored_name"], meta["mime_type"], meta["file_size"], meta["file_path"]),
        )

    if marksheet and marksheet.filename:
        meta = _save_file(marksheet, "marksheets")
        execute_query(
            conn,
            """INSERT INTO attachments (verification_id, file_category, original_name, stored_name, mime_type, file_size, file_path, uploaded_by_type, uploaded_by_id)
               VALUES (%s, 'marksheet', %s, %s, %s, %s, %s, 'anonymous', NULL)""",
            (req_id, meta["original_name"], meta["stored_name"], meta["mime_type"], meta["file_size"], meta["file_path"]),
        )

    conn.commit()

    # Reload and return
    req = execute_query(conn, "SELECT * FROM verification_requests WHERE id = %s", (req_id,), fetch_one=True)
    result = _build_request_out(conn, req)
    result["trackingNumber"] = tracking_number
    return result


@router.get("/track")
@limiter.limit("20/minute")
def track_verification_request(
    request: Request,
    tracking_number: str = Query(...),
    email: str = Query(...),
    forward_token: Optional[str] = Query(default=None),
    conn=Depends(get_db),
):
    """Track a verification request by tracking number and email. No authentication required.

    Matches either:
      - receiver_email (the student/applicant email), OR
      - forwarded_to (reviewer) — requires forward_token when one was issued (proof of possession).
    """
    # Applicant path: tracking_number + receiver_email — no forward_token needed
    req = execute_query(
        conn,
        "SELECT * FROM verification_requests WHERE tracking_number = %s AND receiver_email = %s",
        (tracking_number, email),
        fetch_one=True,
    )
    if req:
        return _build_request_out(conn, req)

    # Reviewer path: email must be in forwarded_to AND forward_token must be valid when issued
    req = execute_query(
        conn,
        "SELECT * FROM verification_requests WHERE tracking_number = %s AND %s = ANY(forwarded_to)",
        (tracking_number, email),
        fetch_one=True,
    )
    if not req:
        # Fallback: old forwarded emails used UUID as tracking param
        req = execute_query(
            conn,
            "SELECT * FROM verification_requests WHERE id::text = %s AND %s = ANY(forwarded_to)",
            (tracking_number, email),
            fetch_one=True,
        )
    if req and _reviewer_token_ok(conn, str(req["id"]), email, forward_token):
        # Authenticated reviewer — gets the internal view (their comment box etc.)
        return _build_request_out(conn, req, include_internal=True)

    raise HTTPException(status_code=404, detail="No verification request found with that tracking number and email")


@router.post("/reviewer-comment")
@limiter.limit("20/minute")
def submit_reviewer_comment(
    request: Request,
    tracking_number: str = Form(...),
    email: str = Form(...),
    comment: str = Form(...),
    forward_token: Optional[str] = Form(default=None),
    conn=Depends(get_db),
):
    """Submit a reviewer comment. Authenticated via tracking_number + email + forward_token."""
    req = execute_query(
        conn,
        "SELECT * FROM verification_requests WHERE tracking_number = %s AND %s = ANY(forwarded_to)",
        (tracking_number, email),
        fetch_one=True,
    )
    if not req:
        req = execute_query(
            conn,
            "SELECT * FROM verification_requests WHERE id::text = %s AND %s = ANY(forwarded_to)",
            (tracking_number, email),
            fetch_one=True,
        )
    if not req or not _reviewer_token_ok(conn, str(req["id"]), email, forward_token):
        raise HTTPException(status_code=403, detail="Not authorized: email not in reviewer list for this request")

    now = datetime.now(timezone.utc)
    execute_query(
        conn,
        """UPDATE verification_requests
           SET reviewer_comment = %s, reviewer_comment_by = %s, reviewer_comment_date = %s, updated_at = %s
           WHERE id = %s""",
        (comment.strip(), email, now, now, str(req["id"])),
    )
    conn.commit()

    req = execute_query(conn, "SELECT * FROM verification_requests WHERE id = %s", (str(req["id"]),), fetch_one=True)
    return _build_request_out(conn, req, include_internal=True)


@router.post("")
def create_verification_request(
    first_name: str = Form(...),
    last_name: str = Form(...),
    student_number: str = Form(...),
    school_id: int = Form(...),
    campus_id: int = Form(...),
    programme_id: int = Form(...),
    stream: Optional[str] = Form(None),
    semester: Optional[str] = Form(None),
    year_of_passing: str = Form(...),
    cgpa: Optional[str] = Form(None),
    contact_number: str = Form(...),
    receiver_email: str = Form(...),
    request_type: str = Form("Regular"),
    requester_type: str = Form("student"),
    degree_certificate: Optional[UploadFile] = File(None),
    marksheet: Optional[UploadFile] = File(None),
    current_user=Depends(get_current_user_or_agency),
    conn=Depends(get_db),
):
    """Create a new verification request with file uploads."""
    request_type = _resolve_request_type(current_user, request_type)
    receiver_email = validate_email_address(receiver_email, "receiver email")
    contact_number = strip_control_chars(contact_number)
    # Calculate fee — the "Pursuing" GST exemption applies only when a
    # student is submitting for themselves, never for agency submissions.
    fee = calculate_fee(conn, year_of_passing, request_type, requester_type=current_user["type"])

    # Determine user/agency IDs
    user_id = str(current_user["id"]) if current_user["type"] == "student" else None
    agency_id = str(current_user["id"]) if current_user["type"] == "agency" else None

    # Generate unique tracking number
    tracking_number = _generate_tracking_number()
    for _ in range(10):
        existing = execute_query(conn, "SELECT id FROM verification_requests WHERE tracking_number = %s", (tracking_number,), fetch_one=True)
        if not existing:
            break
        tracking_number = _generate_tracking_number()

    # Insert request
    req = execute_query(
        conn,
        """INSERT INTO verification_requests (
               tracking_number, requester_type, user_id, agency_id,
               first_name, last_name, student_number,
               school_id, campus_id, programme_id,
               stream, semester, year_of_passing, cgpa,
               contact_number, receiver_email,
               request_type, base_amount, gst_amount, amount_payable,
               application_status, status
           ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'Pending','PENDING_PAYMENT')
           RETURNING *""",
        (
            tracking_number, requester_type, user_id, agency_id,
            first_name, last_name, student_number,
            school_id, campus_id, programme_id,
            stream, semester, year_of_passing, cgpa,
            contact_number, receiver_email,
            request_type, fee["base_amount"], fee["gst_amount"], fee["amount_payable"],
        ),
        fetch_one=True,
    )
    req_id = str(req["id"])

    # Save files
    if degree_certificate and degree_certificate.filename:
        meta = _save_file(degree_certificate, "degree_certificates")
        execute_query(
            conn,
            """INSERT INTO attachments (verification_id, file_category, original_name, stored_name, mime_type, file_size, file_path, uploaded_by_type, uploaded_by_id)
               VALUES (%s, 'degree_certificate', %s, %s, %s, %s, %s, %s, %s)""",
            (req_id, meta["original_name"], meta["stored_name"], meta["mime_type"], meta["file_size"], meta["file_path"], current_user["type"], current_user["id"]),
        )

    if marksheet and marksheet.filename:
        meta = _save_file(marksheet, "marksheets")
        execute_query(
            conn,
            """INSERT INTO attachments (verification_id, file_category, original_name, stored_name, mime_type, file_size, file_path, uploaded_by_type, uploaded_by_id)
               VALUES (%s, 'marksheet', %s, %s, %s, %s, %s, %s, %s)""",
            (req_id, meta["original_name"], meta["stored_name"], meta["mime_type"], meta["file_size"], meta["file_path"], current_user["type"], current_user["id"]),
        )

    conn.commit()

    # Reload and return
    req = execute_query(conn, "SELECT * FROM verification_requests WHERE id = %s", (req_id,), fetch_one=True)
    return _build_request_out(conn, req)


@router.get("/mine")
def get_my_requests(current_user=Depends(get_current_user_or_agency), conn=Depends(get_db)):
    """Get all verification requests for current user/agency."""
    if current_user["type"] == "student":
        rows = execute_query(
            conn,
            "SELECT * FROM verification_requests WHERE user_id = %s AND status != 'PENDING_PAYMENT' ORDER BY created_at DESC",
            (current_user["id"],),
            fetch_all=True,
        )
    else:
        rows = execute_query(
            conn,
            "SELECT * FROM verification_requests WHERE agency_id = %s AND status NOT IN ('PENDING_PAYMENT', 'DRAFT') ORDER BY created_at DESC",
            (current_user["id"],),
            fetch_all=True,
        )

    return {"requests": [_build_request_out(conn, r) for r in (rows or [])]}


@router.post("/draft")
def save_draft(
    first_name: Optional[str] = Form(None),
    last_name: Optional[str] = Form(None),
    student_number: Optional[str] = Form(None),
    school_id: Optional[int] = Form(None),
    campus_id: Optional[int] = Form(None),
    programme_id: Optional[int] = Form(None),
    stream: Optional[str] = Form(None),
    semester: Optional[str] = Form(None),
    year_of_passing: Optional[str] = Form(None),
    cgpa: Optional[str] = Form(None),
    contact_number: Optional[str] = Form(None),
    receiver_email: Optional[str] = Form(None),
    request_type: str = Form("Regular"),
    draft_name: Optional[str] = Form(None),
    degree_certificate: Optional[UploadFile] = File(None),
    marksheet: Optional[UploadFile] = File(None),
    current_user=Depends(get_current_user_or_agency),
    conn=Depends(get_db),
):
    """Save a new draft verification request (agency only)."""
    from fastapi import HTTPException as _HTTPException
    if current_user["type"] != "agency":
        raise _HTTPException(status_code=403, detail="Only agencies can save drafts")

    agency_id = str(current_user["id"])
    tracking_number = _generate_tracking_number()

    request_type = _resolve_request_type(current_user, request_type)
    base_amount = gst_amount = amount_payable = 0.0
    if year_of_passing:
        try:
            fee = calculate_fee(conn, year_of_passing, request_type, requester_type="agency")
            base_amount, gst_amount, amount_payable = fee["base_amount"], fee["gst_amount"], fee["amount_payable"]
        except Exception:
            pass

    req = execute_query(
        conn,
        """INSERT INTO verification_requests (
               tracking_number, requester_type, user_id, agency_id,
               first_name, last_name, student_number,
               school_id, campus_id, programme_id,
               stream, semester, year_of_passing, cgpa,
               contact_number, receiver_email,
               request_type, base_amount, gst_amount, amount_payable,
               application_status, status, draft_name
           ) VALUES (%s,'third_party',NULL,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'Draft','DRAFT',%s)
           RETURNING *""",
        (tracking_number, agency_id,
         first_name or "", last_name or "", student_number or "",
         school_id, campus_id, programme_id,
         stream, semester, year_of_passing, cgpa,
         contact_number, receiver_email,
         request_type, base_amount, gst_amount, amount_payable, draft_name),
        fetch_one=True,
    )
    req_id = str(req["id"])

    if degree_certificate and degree_certificate.filename:
        meta = _save_file(degree_certificate, "degree_certificates")
        execute_query(conn, """INSERT INTO attachments (verification_id, file_category, original_name, stored_name, mime_type, file_size, file_path, uploaded_by_type, uploaded_by_id)
           VALUES (%s,'degree_certificate',%s,%s,%s,%s,%s,'agency',%s)""",
            (req_id, meta["original_name"], meta["stored_name"], meta["mime_type"], meta["file_size"], meta["file_path"], agency_id))

    if marksheet and marksheet.filename:
        meta = _save_file(marksheet, "marksheets")
        execute_query(conn, """INSERT INTO attachments (verification_id, file_category, original_name, stored_name, mime_type, file_size, file_path, uploaded_by_type, uploaded_by_id)
           VALUES (%s,'marksheet',%s,%s,%s,%s,%s,'agency',%s)""",
            (req_id, meta["original_name"], meta["stored_name"], meta["mime_type"], meta["file_size"], meta["file_path"], agency_id))

    conn.commit()
    req = execute_query(conn, "SELECT * FROM verification_requests WHERE id = %s", (req_id,), fetch_one=True)
    return _build_request_out(conn, req)


@router.get("/drafts")
def get_drafts(current_user=Depends(get_current_user_or_agency), conn=Depends(get_db)):
    """Get all draft verification requests for the current agency."""
    from fastapi import HTTPException as _HTTPException
    if current_user["type"] != "agency":
        raise _HTTPException(status_code=403, detail="Only agencies can access drafts")
    rows = execute_query(
        conn,
        "SELECT * FROM verification_requests WHERE agency_id = %s AND status = 'DRAFT' ORDER BY updated_at DESC",
        (current_user["id"],),
        fetch_all=True,
    )
    return {"drafts": [_build_request_out(conn, r) for r in (rows or [])]}


@router.patch("/{request_id}/draft")
def update_draft(
    request_id: str,
    first_name: Optional[str] = Form(None),
    last_name: Optional[str] = Form(None),
    student_number: Optional[str] = Form(None),
    school_id: Optional[int] = Form(None),
    campus_id: Optional[int] = Form(None),
    programme_id: Optional[int] = Form(None),
    stream: Optional[str] = Form(None),
    semester: Optional[str] = Form(None),
    year_of_passing: Optional[str] = Form(None),
    cgpa: Optional[str] = Form(None),
    contact_number: Optional[str] = Form(None),
    receiver_email: Optional[str] = Form(None),
    request_type: str = Form("Regular"),
    draft_name: Optional[str] = Form(None),
    degree_certificate: Optional[UploadFile] = File(None),
    marksheet: Optional[UploadFile] = File(None),
    current_user=Depends(get_current_user_or_agency),
    conn=Depends(get_db),
):
    """Update an existing draft."""
    from fastapi import HTTPException as _HTTPException
    if current_user["type"] != "agency":
        raise _HTTPException(status_code=403, detail="Only agencies can update drafts")

    existing = execute_query(conn, "SELECT * FROM verification_requests WHERE id = %s AND agency_id = %s AND status = 'DRAFT'",
        (request_id, str(current_user["id"])), fetch_one=True)
    if not existing:
        raise _HTTPException(status_code=404, detail="Draft not found")

    request_type = _resolve_request_type(current_user, request_type)
    now = datetime.now(timezone.utc)
    base_amount = gst_amount = amount_payable = float(existing.get("base_amount") or 0)
    if year_of_passing:
        try:
            fee = calculate_fee(conn, year_of_passing, request_type, requester_type="agency")
            base_amount, gst_amount, amount_payable = fee["base_amount"], fee["gst_amount"], fee["amount_payable"]
        except Exception:
            pass

    execute_query(conn, """
        UPDATE verification_requests SET
            first_name=%s, last_name=%s, student_number=%s,
            school_id=%s, campus_id=%s, programme_id=%s,
            stream=%s, semester=%s, year_of_passing=%s, cgpa=%s,
            contact_number=%s, receiver_email=%s,
            request_type=%s, base_amount=%s, gst_amount=%s, amount_payable=%s,
            draft_name=%s, updated_at=%s
        WHERE id=%s""",
        (first_name or "", last_name or "", student_number or "",
         school_id, campus_id, programme_id,
         stream, semester, year_of_passing, cgpa,
         contact_number, receiver_email,
         request_type, base_amount, gst_amount, amount_payable,
         draft_name, now, request_id))

    agency_id = str(current_user["id"])
    if degree_certificate and degree_certificate.filename:
        meta = _save_file(degree_certificate, "degree_certificates")
        execute_query(conn, """INSERT INTO attachments (verification_id, file_category, original_name, stored_name, mime_type, file_size, file_path, uploaded_by_type, uploaded_by_id)
           VALUES (%s,'degree_certificate',%s,%s,%s,%s,%s,'agency',%s)""",
            (request_id, meta["original_name"], meta["stored_name"], meta["mime_type"], meta["file_size"], meta["file_path"], agency_id))

    if marksheet and marksheet.filename:
        meta = _save_file(marksheet, "marksheets")
        execute_query(conn, """INSERT INTO attachments (verification_id, file_category, original_name, stored_name, mime_type, file_size, file_path, uploaded_by_type, uploaded_by_id)
           VALUES (%s,'marksheet',%s,%s,%s,%s,%s,'agency',%s)""",
            (request_id, meta["original_name"], meta["stored_name"], meta["mime_type"], meta["file_size"], meta["file_path"], agency_id))

    conn.commit()
    req = execute_query(conn, "SELECT * FROM verification_requests WHERE id = %s", (request_id,), fetch_one=True)
    return _build_request_out(conn, req)


@router.patch("/{request_id}/submit-draft")
def submit_draft(
    request_id: str,
    first_name: Optional[str] = Form(None),
    last_name: Optional[str] = Form(None),
    student_number: Optional[str] = Form(None),
    school_id: Optional[int] = Form(None),
    campus_id: Optional[int] = Form(None),
    programme_id: Optional[int] = Form(None),
    stream: Optional[str] = Form(None),
    semester: Optional[str] = Form(None),
    year_of_passing: Optional[str] = Form(None),
    cgpa: Optional[str] = Form(None),
    contact_number: Optional[str] = Form(None),
    receiver_email: Optional[str] = Form(None),
    request_type: str = Form("Regular"),
    degree_certificate: Optional[UploadFile] = File(None),
    marksheet: Optional[UploadFile] = File(None),
    current_user=Depends(get_current_user_or_agency),
    conn=Depends(get_db),
):
    """Convert a DRAFT into a PENDING_PAYMENT request (agency submits for payment)."""
    from fastapi import HTTPException as _HTTPException
    if current_user["type"] != "agency":
        raise _HTTPException(status_code=403, detail="Only agencies can submit drafts")

    existing = execute_query(conn, "SELECT * FROM verification_requests WHERE id = %s AND agency_id = %s AND status = 'DRAFT'",
        (request_id, str(current_user["id"])), fetch_one=True)
    if not existing:
        raise _HTTPException(status_code=404, detail="Draft not found")

    now = datetime.now(timezone.utc)
    yr = year_of_passing or existing.get("year_of_passing")
    rt = _resolve_request_type(current_user, request_type or existing.get("request_type", "Regular"))
    fee = {"base_amount": float(existing.get("base_amount") or 0),
           "gst_amount": float(existing.get("gst_amount") or 0),
           "amount_payable": float(existing.get("amount_payable") or 0)}
    if yr:
        try:
            fee = calculate_fee(conn, yr, rt, requester_type="agency")
        except Exception:
            pass

    execute_query(conn, """
        UPDATE verification_requests SET
            first_name=%s, last_name=%s, student_number=%s,
            school_id=%s, campus_id=%s, programme_id=%s,
            stream=%s, semester=%s, year_of_passing=%s, cgpa=%s,
            contact_number=%s, receiver_email=%s,
            request_type=%s, base_amount=%s, gst_amount=%s, amount_payable=%s,
            status='PENDING_PAYMENT', application_status='Pending', updated_at=%s
        WHERE id=%s""",
        (first_name or existing["first_name"], last_name or existing["last_name"],
         student_number or existing["student_number"],
         school_id if school_id is not None else existing.get("school_id"),
         campus_id if campus_id is not None else existing.get("campus_id"),
         programme_id if programme_id is not None else existing.get("programme_id"),
         stream if stream is not None else existing.get("stream"),
         semester if semester is not None else existing.get("semester"),
         yr, cgpa if cgpa is not None else existing.get("cgpa"),
         contact_number or existing.get("contact_number"),
         receiver_email or existing.get("receiver_email"),
         rt, fee["base_amount"], fee["gst_amount"], fee["amount_payable"],
         now, request_id))

    agency_id = str(current_user["id"])
    if degree_certificate and degree_certificate.filename:
        meta = _save_file(degree_certificate, "degree_certificates")
        execute_query(conn, """INSERT INTO attachments (verification_id, file_category, original_name, stored_name, mime_type, file_size, file_path, uploaded_by_type, uploaded_by_id)
           VALUES (%s,'degree_certificate',%s,%s,%s,%s,%s,'agency',%s)""",
            (request_id, meta["original_name"], meta["stored_name"], meta["mime_type"], meta["file_size"], meta["file_path"], agency_id))
    if marksheet and marksheet.filename:
        meta = _save_file(marksheet, "marksheets")
        execute_query(conn, """INSERT INTO attachments (verification_id, file_category, original_name, stored_name, mime_type, file_size, file_path, uploaded_by_type, uploaded_by_id)
           VALUES (%s,'marksheet',%s,%s,%s,%s,%s,'agency',%s)""",
            (request_id, meta["original_name"], meta["stored_name"], meta["mime_type"], meta["file_size"], meta["file_path"], agency_id))

    conn.commit()
    req = execute_query(conn, "SELECT * FROM verification_requests WHERE id = %s", (request_id,), fetch_one=True)
    return _build_request_out(conn, req)


@router.delete("/{request_id}/draft")
def delete_draft(request_id: str, current_user=Depends(get_current_user_or_agency), conn=Depends(get_db)):
    """Delete a draft verification request."""
    from fastapi import HTTPException as _HTTPException
    if current_user["type"] != "agency":
        raise _HTTPException(status_code=403, detail="Only agencies can delete drafts")
    existing = execute_query(conn, "SELECT id FROM verification_requests WHERE id = %s AND agency_id = %s AND status = 'DRAFT'",
        (request_id, str(current_user["id"])), fetch_one=True)
    if not existing:
        raise _HTTPException(status_code=404, detail="Draft not found")
    execute_query(conn, "DELETE FROM verification_requests WHERE id = %s", (request_id,))
    conn.commit()
    return {"message": "Draft deleted successfully"}


@router.get("/{request_id}")
def get_request(request_id: str, current_user=Depends(get_current_user_or_agency), conn=Depends(get_db)):
    """Get a single verification request by ID."""
    request_id = valid_uuid_or_404(request_id, "request")
    req = execute_query(conn, "SELECT * FROM verification_requests WHERE id = %s", (request_id,), fetch_one=True)
    if not req:
        raise HTTPException(status_code=404, detail="Request not found")

    # Check ownership
    if current_user["type"] == "student" and str(req.get("user_id")) != current_user["id"]:
        raise HTTPException(status_code=403, detail="Not authorized")
    if current_user["type"] == "agency" and str(req.get("agency_id")) != current_user["id"]:
        raise HTTPException(status_code=403, detail="Not authorized")

    return _build_request_out(conn, req)


def _reviewer_token_ok(conn, verification_id: str, email: str, forward_token: Optional[str]) -> bool:
    """Return True only if the caller holds a valid, unexpired forward token.

    Reviewer access is proof-of-possession: being listed in ``forwarded_to`` is
    not sufficient, because that list is visible to anyone who can already read
    the request. There is deliberately no email-only fallback — an admin who
    needs to restore access for a reviewer re-forwards the request, which issues
    a fresh token.
    """
    # Fetch every token ever issued for this (request, reviewer), expired
    # included. Filtering expired rows out in SQL would make an expired link
    # fall through to the legacy email-only branch below and fail OPEN.
    rows = execute_query(
        conn,
        """SELECT token, (expires_at IS NULL OR expires_at > NOW()) AS is_valid
           FROM forward_tokens
           WHERE verification_id = %s AND LOWER(email) = LOWER(%s)
           ORDER BY created_at DESC""",
        (verification_id, email),
        fetch_all=True,
    )
    if not rows or not forward_token:
        return False
    # Any *unexpired* token issued for this pair is accepted — re-forwarding
    # must not invalidate a link already emailed to the same reviewer.
    return any(
        r["is_valid"] and secrets.compare_digest(r["token"], forward_token)
        for r in rows
    )


def _authorize_request_access(
    conn,
    request_id: str,
    *,
    token: Optional[str],
    tracking_number: Optional[str],
    email: Optional[str],
    forward_token: Optional[str] = None,
):
    """Authorize access to a verification request. Allowed if any of:
      - Token belongs to an admin.
      - Token belongs to the owning student or agency.
      - tracking_number + email match the request (the public tracking flow).
    Raises HTTPException 401/403/404 on failure. Returns the request row.
    """
    request_id = valid_uuid_or_404(request_id, "request")
    req = execute_query(
        conn,
        "SELECT * FROM verification_requests WHERE id = %s",
        (request_id,),
        fetch_one=True,
    )
    if not req:
        raise HTTPException(status_code=404, detail="Request not found")

    # Path 1: bearer token auth (header preferred, ?token= query as fallback for download links)
    if token:
        try:
            payload = decode_token(token)
        except HTTPException:
            payload = None
        if payload:
            user_type = payload.get("type")
            uid = payload.get("sub")
            if user_type == "admin":
                admin = execute_query(
                    conn,
                    "SELECT id, password_changed_at FROM admin_users WHERE id = %s AND is_active = TRUE",
                    (uid,),
                    fetch_one=True,
                )
                if admin:
                    assert_token_not_revoked(conn, payload)
                    assert_token_fresh(payload, admin)
                    return req
            elif user_type == "student" and str(req.get("user_id") or "") == str(uid):
                owner = execute_query(
                    conn,
                    "SELECT id, password_changed_at FROM users WHERE id = %s AND is_active = TRUE",
                    (uid,),
                    fetch_one=True,
                )
                if owner:
                    assert_token_not_revoked(conn, payload)
                    assert_token_fresh(payload, owner)
                    return req
            elif user_type == "agency" and str(req.get("agency_id") or "") == str(uid):
                owner = execute_query(
                    conn,
                    "SELECT id, password_changed_at FROM agencies WHERE id = %s AND is_active = TRUE",
                    (uid,),
                    fetch_one=True,
                )
                if owner:
                    assert_token_not_revoked(conn, payload)
                    assert_token_fresh(payload, owner)
                    return req

    # Path 2: tracking_number + email (matches the public /track endpoint)
    if tracking_number and email:
        # Match by tracking_number or by UUID (old forwarded emails used UUID)
        tn_match = req.get("tracking_number") and req["tracking_number"] == tracking_number
        id_match = str(req.get("id") or "") == tracking_number
        if tn_match or id_match:
            email_lower = email.strip().lower()
            # Match receiver_email (student/applicant)
            if (req.get("receiver_email") or "").lower() == email_lower:
                return req
            # Match forwarded_to (reviewer) — require forward_token when one was issued
            forwarded = req.get("forwarded_to") or []
            if any((e or "").lower() == email_lower for e in forwarded):
                if _reviewer_token_ok(conn, str(req["id"]), email_lower, forward_token):
                    return req

    raise HTTPException(status_code=401, detail="Not authorized to access this request")


@router.get("/{request_id}/attachments/{attachment_id}")
def download_attachment(
    request_id: str,
    attachment_id: str,
    request: Request,
    tracking_number: Optional[str] = Query(default=None),
    email: Optional[str] = Query(default=None),
    forward_token: Optional[str] = Query(default=None),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    conn=Depends(get_db),
):
    """Download an attachment. Authorized via JWT (header or cookie) or tracking creds."""
    request_id = valid_uuid_or_404(request_id, "request")
    attachment_id = valid_uuid_or_404(attachment_id, "attachment")
    # Strict binding — no fallback that drops verification_id.
    att = execute_query(
        conn,
        "SELECT * FROM attachments WHERE id = %s AND verification_id = %s",
        (attachment_id, request_id),
        fetch_one=True,
    )
    if not att:
        raise HTTPException(status_code=404, detail="Attachment not found")

    bearer_token = credentials.credentials if credentials else request.cookies.get("auth_token")
    _authorize_request_access(
        conn,
        request_id,
        token=bearer_token,
        tracking_number=tracking_number,
        email=email,
        forward_token=forward_token,
    )

    # Stored paths are server-generated; resolving through the upload root is
    # defence in depth so a tampered row can never become an arbitrary file read.
    file_path = resolve_upload_path(UPLOAD_DIR, att["file_path"])
    if not os.path.isfile(file_path):
        raise HTTPException(status_code=404, detail="File not found on disk")

    ext = os.path.splitext(att.get("stored_name") or att["file_path"])[1]
    download_name = sanitize_download_filename(att.get("original_name"), "document")
    # FileResponse's filename= yields Content-Disposition: attachment, which
    # together with nosniff keeps any legacy mis-typed upload from rendering.
    return FileResponse(
        file_path,
        media_type=safe_mime_for(ext),
        filename=download_name,
    )


@router.get("/{request_id}/invoice")
def generate_invoice(
    request_id: str,
    request: Request,
    tracking_number: Optional[str] = Query(default=None),
    email: Optional[str] = Query(default=None),
    forward_token: Optional[str] = Query(default=None),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    conn=Depends(get_db),
):
    """Generate a formal PDF invoice for a verification request. Requires ownership proof."""
    bearer_token = credentials.credentials if credentials else request.cookies.get("auth_token")
    _authorize_request_access(
        conn,
        request_id,
        token=bearer_token,
        tracking_number=tracking_number,
        email=email,
        forward_token=forward_token,
    )
    req = execute_query(conn, "SELECT * FROM verification_requests WHERE id = %s", (request_id,), fetch_one=True)
    if not req:
        raise HTTPException(status_code=404, detail="Request not found")

    # Get school/campus/programme names
    school_name = campus_name = programme_name = ""
    if req.get("school_id"):
        s = execute_query(conn, "SELECT full_name FROM schools WHERE id = %s", (req["school_id"],), fetch_one=True)
        school_name = s["full_name"] if s else ""
    if req.get("campus_id"):
        c = execute_query(conn, "SELECT name FROM campuses WHERE id = %s", (req["campus_id"],), fetch_one=True)
        campus_name = c["name"] if c else ""
    if req.get("programme_id"):
        p = execute_query(conn, "SELECT name FROM programmes WHERE id = %s", (req["programme_id"],), fetch_one=True)
        programme_name = p["name"] if p else ""

    # Get payment
    payment = execute_query(
        conn,
        "SELECT * FROM payments WHERE verification_id = %s ORDER BY created_at DESC LIMIT 1",
        (request_id,),
        fetch_one=True,
    )

    # Get agency info if agency request
    agency = None
    if req.get("agency_id"):
        agency = execute_query(conn, "SELECT * FROM agencies WHERE id = %s", (str(req["agency_id"]),), fetch_one=True)

    # Build PDF
    pdf_buffer = io.BytesIO()
    doc = SimpleDocTemplate(pdf_buffer, pagesize=letter, rightMargin=0.5*inch, leftMargin=0.5*inch, topMargin=0.5*inch, bottomMargin=0.5*inch)
    elements = []
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle('InvTitle', parent=styles['Heading1'], fontSize=16, textColor=HexColor('#8B0000'), spaceAfter=6, alignment=TA_CENTER, fontName='Helvetica-Bold')
    subtitle_style = ParagraphStyle('InvSubtitle', parent=styles['Normal'], fontSize=10, textColor=black, alignment=TA_CENTER, spaceAfter=4)
    section_style = ParagraphStyle('Section', parent=styles['Heading2'], fontSize=11, textColor=HexColor('#8B0000'), spaceAfter=6, fontName='Helvetica-Bold')
    normal_style = ParagraphStyle('NormalText', parent=styles['Normal'], fontSize=9, textColor=black)
    footer_style = ParagraphStyle('Footer', parent=styles['Normal'], fontSize=7, textColor=HexColor('#666666'), alignment=TA_CENTER, spaceAfter=2)

    # Logo
    logo_path = os.path.join(os.path.dirname(__file__), "../../frontend/public/nmims-logo1.jpeg")
    if os.path.exists(logo_path):
        try:
            logo = Image(logo_path, width=1.0*inch, height=1.0*inch)
            logo_table = Table([[logo]], colWidths=[7.5*inch])
            logo_table.setStyle(TableStyle([('ALIGN', (0, 0), (-1, -1), 'CENTER')]))
            elements.append(logo_table)
            elements.append(Spacer(1, 0.1*inch))
        except Exception:
            pass

    # Header
    elements.append(Paragraph("SVKM's Narsee Monjee Institute of Management Studies", title_style))
    elements.append(Paragraph("Deemed-to-be University | Online Education Verification Portal", subtitle_style))
    elements.append(Spacer(1, 0.05*inch))

    # Divider
    div_table = Table([[""]],colWidths=[7.5*inch])
    div_table.setStyle(TableStyle([('LINEBELOW', (0, 0), (-1, -1), 2, HexColor('#8B0000'))]))
    elements.append(div_table)
    elements.append(Spacer(1, 0.15*inch))

    # Invoice title
    elements.append(Paragraph("TAX INVOICE", ParagraphStyle('InvBig', parent=styles['Heading1'], fontSize=14, alignment=TA_CENTER, fontName='Helvetica-Bold', spaceAfter=10)))

    # Invoice info
    inv_number = payment.get("invoice_number", f"INV-{request_id[:8].upper()}") if payment else f"INV-{request_id[:8].upper()}"
    created_date = str(req["created_at"])[:10] if req.get("created_at") else "N/A"
    paid_date = str(payment["paid_at"])[:10] if payment and payment.get("paid_at") else "N/A"

    ref_left = ParagraphStyle('RefL', parent=normal_style, alignment=TA_LEFT)
    ref_right = ParagraphStyle('RefR', parent=normal_style, alignment=TA_RIGHT)
    info_data = [
        [Paragraph(f"<b>Invoice No:</b> {inv_number}", ref_left), Paragraph(f"<b>Date:</b> {created_date}", ref_right)],
        [Paragraph(f"<b>Request Type:</b> {req['request_type']}", ref_left), Paragraph(f"<b>Payment Date:</b> {paid_date}", ref_right)],
    ]
    info_table = Table(info_data, colWidths=[3.75*inch, 3.75*inch])
    info_table.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP')]))
    elements.append(info_table)
    elements.append(Spacer(1, 0.15*inch))

    # Bill To section
    elements.append(Paragraph("BILL TO", section_style))
    if agency:
        bill_name = agency["legal_name"]
        bill_contact = f"{agency['contact_first_name']} {agency['contact_last_name']}"
        bill_data = [
            ["Agency Name", bill_name],
            ["Contact Person", bill_contact],
            ["Email", agency["contact_email"]],
            ["GST Number", agency.get("gst_number") or "N/A"],
            ["PAN Number", agency.get("pan_number") or "N/A"],
        ]
    else:
        bill_name = f"{req['first_name']} {req['last_name']}"
        bill_data = [
            ["Name", bill_name],
            ["Email", req.get("receiver_email") or "N/A"],
            ["Contact", req.get("contact_number") or "N/A"],
        ]
    bill_table = Table(bill_data, colWidths=[2.0*inch, 5.5*inch])
    bill_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BACKGROUND', (0, 0), (-1, -1), HexColor('#f9f9f9')),
        ('GRID', (0, 0), (-1, -1), 0.5, HexColor('#dddddd')),
    ]))
    elements.append(bill_table)
    elements.append(Spacer(1, 0.15*inch))

    # Student Details
    elements.append(Paragraph("VERIFICATION DETAILS", section_style))
    student_data = [
        ["Student Name", f"{req['first_name']} {req['last_name']}"],
        ["SAP/Registration No.", req.get("student_number") or "N/A"],
        ["School", school_name or "N/A"],
        ["Campus", campus_name or "N/A"],
        ["Programme", programme_name or "N/A"],
        ["Year of Passing", req.get("year_of_passing") or "N/A"],
        ["CGPA", req.get("cgpa") or "N/A"],
    ]
    st_table = Table(student_data, colWidths=[2.0*inch, 5.5*inch])
    st_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('GRID', (0, 0), (-1, -1), 0.5, HexColor('#dddddd')),
        ('ROWBACKGROUNDS', (0, 0), (-1, -1), [white, HexColor('#f5f5f5')]),
    ]))
    elements.append(st_table)
    elements.append(Spacer(1, 0.15*inch))

    # Payment Details
    elements.append(Paragraph("PAYMENT DETAILS", section_style))
    base = float(req['base_amount'])
    gst = float(req['gst_amount'])
    total = float(req['amount_payable'])
    pay_data = [
        [Paragraph("<b>Description</b>", normal_style), Paragraph("<b>Amount (INR)</b>", ParagraphStyle('R', parent=normal_style, alignment=TA_RIGHT))],
        [f"Education Verification Fee ({req['request_type']})", f"Rs. {base:,.2f}"],
        ["GST @ 18%", f"Rs. {gst:,.2f}"],
    ]
    pay_table = Table(pay_data, colWidths=[5.5*inch, 2.0*inch])
    pay_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), HexColor('#8B0000')),
        ('TEXTCOLOR', (0, 0), (-1, 0), white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
        ('GRID', (0, 0), (-1, -1), 0.5, HexColor('#dddddd')),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(pay_table)

    # Total row
    total_data = [["Total Amount Payable", f"Rs. {total:,.2f}"]]
    total_table = Table(total_data, colWidths=[5.5*inch, 2.0*inch])
    total_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), HexColor('#f5f5f5')),
        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
        ('GRID', (0, 0), (-1, -1), 0.5, HexColor('#dddddd')),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
    ]))
    elements.append(total_table)
    elements.append(Spacer(1, 0.15*inch))

    # Transaction Info
    if payment:
        elements.append(Paragraph("TRANSACTION INFORMATION", section_style))
        txn_data = [
            ["Transaction ID", payment.get("transaction_id") or payment.get("gq_payment_code") or "N/A"],
            ["Payment Method", payment.get("gq_payment_method") or payment.get("payment_method") or "N/A"],
            ["GQ Application Code", payment.get("gq_application_code") or "N/A"],
            ["GQ Reference ID", payment.get("gq_reference_id") or "N/A"],
            ["Bank Reference ID", payment.get("gq_bank_reference_id") or "N/A"],
            ["Invoice Number", payment.get("invoice_number") or "N/A"],
        ]
        txn_table = Table(txn_data, colWidths=[2.0*inch, 5.5*inch])
        txn_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('GRID', (0, 0), (-1, -1), 0.5, HexColor('#dddddd')),
            ('ROWBACKGROUNDS', (0, 0), (-1, -1), [white, HexColor('#f5f5f5')]),
        ]))
        elements.append(txn_table)
        elements.append(Spacer(1, 0.2*inch))

    # Footer
    elements.append(Spacer(1, 0.2*inch))
    footer_lines = [
        "This is a computer-generated invoice and does not require a signature.",
        "SVKM's Narsee Monjee Institute of Management Studies (NMIMS) - Deemed-to-be University",
        "Mumbai - 400 056, India | Tel: (91-22) 42355555 | Email: enquiry@nmims.edu | Web: www.nmims.edu",
    ]
    for line in footer_lines:
        elements.append(Paragraph(line, footer_style))

    doc.build(elements)
    pdf_buffer.seek(0)

    return StreamingResponse(
        pdf_buffer,
        media_type="application/pdf",
        headers={"Content-Disposition": f"inline; filename=invoice-{request_id[:8]}.pdf"},
    )


@router.post("/resubmit")
@limiter.limit("10/minute")
def resubmit_rejected_request(
    request: Request,
    tracking_number: str = Form(...),
    email: str = Form(...),
    first_name: Optional[str] = Form(None),
    last_name: Optional[str] = Form(None),
    student_number: Optional[str] = Form(None),
    school_id: Optional[int] = Form(None),
    campus_id: Optional[int] = Form(None),
    programme_id: Optional[int] = Form(None),
    stream: Optional[str] = Form(None),
    semester: Optional[str] = Form(None),
    year_of_passing: Optional[str] = Form(None),
    cgpa: Optional[str] = Form(None),
    contact_number: Optional[str] = Form(None),
    resubmission_reason: Optional[str] = Form(None),
    degree_certificate: Optional[UploadFile] = File(None),
    marksheet: Optional[UploadFile] = File(None),
    conn=Depends(get_db),
):
    """Resubmit a rejected verification request. No payment required.

    Authenticated by tracking_number + email (same as tracking).
    Only works if the request status is REJECTED.
    """
    req = execute_query(
        conn,
        "SELECT * FROM verification_requests WHERE tracking_number = %s AND receiver_email = %s",
        (tracking_number, email),
        fetch_one=True,
    )
    if not req:
        raise HTTPException(status_code=404, detail="No application found with that tracking number and email")

    if req["status"] != "REJECTED":
        raise HTTPException(status_code=400, detail="Only rejected applications can be resubmitted")

    # A resubmission corrects a rejected application; it does not buy a second
    # candidate. The SAP/registration number identifies who is being verified,
    # so changing it would let one paid request be re-pointed at an unlimited
    # series of different people, with the invoice still naming the first.
    if student_number is not None and student_number.strip() and             student_number.strip() != (req.get("student_number") or "").strip():
        raise HTTPException(
            status_code=400,
            detail=(
                "The SAP/Registration number cannot be changed on a resubmission. "
                "Please submit a new application for a different candidate."
            ),
        )

    if (req.get("resubmission_count") or 0) >= _MAX_RESUBMISSIONS:
        raise HTTPException(
            status_code=400,
            detail=(
                f"This application has already been resubmitted {_MAX_RESUBMISSIONS} times. "
                "Please contact the Examination Department."
            ),
        )

    req_id = str(req["id"])
    now = datetime.now(timezone.utc)

    # Build dynamic UPDATE for provided fields
    updates = []
    values = []
    field_map = {
        "first_name": first_name,
        "last_name": last_name,
        "student_number": student_number,
        "school_id": school_id,
        "campus_id": campus_id,
        "programme_id": programme_id,
        "stream": stream,
        "semester": semester,
        "year_of_passing": year_of_passing,
        "cgpa": cgpa,
        "contact_number": contact_number,
    }
    for col, val in field_map.items():
        if val is not None:
            updates.append(f"{col} = %s")
            values.append(val)

    # Preserve old rejection reason and set resubmission metadata
    old_rejection = req.get("rejection_reason") or ""
    current_count = req.get("resubmission_count") or 0

    # Recalculate fee when year_of_passing changes so higher-tier requests aren't processed for free
    effective_year = year_of_passing if year_of_passing is not None else req.get("year_of_passing", "")
    new_fee = calculate_fee(conn, effective_year, req.get("request_type", "Regular"))
    paid_amount = float(req.get("amount_payable") or 0)
    needs_repayment = year_of_passing is not None and float(new_fee["amount_payable"]) > paid_amount

    if needs_repayment:
        updates.append("base_amount = %s")
        values.append(new_fee["base_amount"])
        updates.append("gst_amount = %s")
        values.append(new_fee["gst_amount"])
        updates.append("amount_payable = %s")
        values.append(new_fee["amount_payable"])
        updates.append("status = %s")
        values.append("PENDING_PAYMENT")
        updates.append("application_status = %s")
        values.append("Pending")
    else:
        updates.append("status = %s")
        values.append("PAYMENT_APPROVED")
        updates.append("application_status = %s")
        values.append("Payment Approved")
    updates.append("previous_rejection_reason = %s")
    values.append(old_rejection)
    updates.append("rejection_reason = %s")
    values.append(None)
    updates.append("is_resubmission = %s")
    values.append(True)
    updates.append("resubmission_count = %s")
    values.append(current_count + 1)
    updates.append("resubmission_reason = %s")
    values.append(resubmission_reason)
    updates.append("updated_at = %s")
    values.append(now)

    values.append(req_id)  # WHERE clause

    execute_query(
        conn,
        f"UPDATE verification_requests SET {', '.join(updates)} WHERE id = %s",
        tuple(values),
    )

    # Remove old rejection document
    execute_query(
        conn,
        "DELETE FROM attachments WHERE verification_id = %s AND file_category = 'rejection_document'",
        (req_id,),
    )

    # Handle new document uploads (replace old ones)
    if degree_certificate and degree_certificate.filename:
        # Delete old degree certificate
        execute_query(
            conn,
            "DELETE FROM attachments WHERE verification_id = %s AND file_category = 'degree_certificate'",
            (req_id,),
        )
        meta = _save_file(degree_certificate, "degree_certificates")
        execute_query(
            conn,
            """INSERT INTO attachments (verification_id, file_category, original_name, stored_name, mime_type, file_size, file_path, uploaded_by_type, uploaded_by_id)
               VALUES (%s, 'degree_certificate', %s, %s, %s, %s, %s, 'anonymous', NULL)""",
            (req_id, meta["original_name"], meta["stored_name"], meta["mime_type"], meta["file_size"], meta["file_path"]),
        )

    if marksheet and marksheet.filename:
        # Delete old marksheet
        execute_query(
            conn,
            "DELETE FROM attachments WHERE verification_id = %s AND file_category = 'marksheet'",
            (req_id,),
        )
        meta = _save_file(marksheet, "marksheets")
        execute_query(
            conn,
            """INSERT INTO attachments (verification_id, file_category, original_name, stored_name, mime_type, file_size, file_path, uploaded_by_type, uploaded_by_id)
               VALUES (%s, 'marksheet', %s, %s, %s, %s, %s, 'anonymous', NULL)""",
            (req_id, meta["original_name"], meta["stored_name"], meta["mime_type"], meta["file_size"], meta["file_path"]),
        )

    conn.commit()

    req = execute_query(conn, "SELECT * FROM verification_requests WHERE id = %s", (req_id,), fetch_one=True)
    return _build_request_out(conn, req)
