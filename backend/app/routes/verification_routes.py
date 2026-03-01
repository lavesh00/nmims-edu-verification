"""Verification request routes."""
import os
import uuid
import string
import random
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query
from fastapi.responses import FileResponse
from typing import Optional
from app.database import get_db, execute_query
from app.auth import get_current_user_or_agency
from app.services.fee_service import calculate_fee
from app.config import UPLOAD_DIR


def _generate_tracking_number() -> str:
    """Generate a random tracking number in format VER-XXXXXXXX (8 uppercase alphanumeric)."""
    chars = string.ascii_uppercase + string.digits
    random_part = "".join(random.choices(chars, k=8))
    return f"VER-{random_part}"

router = APIRouter(prefix="/api/verification-requests", tags=["verification"])


def _save_file(file: UploadFile, category: str) -> dict:
    """Save uploaded file to disk and return metadata."""
    ext = os.path.splitext(file.filename or "file")[1]
    stored_name = f"{uuid.uuid4().hex}{ext}"
    dir_path = os.path.join(UPLOAD_DIR, category)
    os.makedirs(dir_path, exist_ok=True)
    file_path = os.path.join(dir_path, stored_name)

    contents = file.file.read()
    with open(file_path, "wb") as f:
        f.write(contents)

    return {
        "original_name": file.filename,
        "stored_name": stored_name,
        "mime_type": file.content_type or "application/octet-stream",
        "file_size": len(contents),
        "file_path": f"{category}/{stored_name}",
    }


def _build_request_out(conn, req: dict) -> dict:
    """Build full verification request response with related data."""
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
            approved_doc = att
        elif a["file_category"] == "rejection_document":
            rejection_doc = att
        else:
            att_list.append(att)

    pay_out = None
    if payment:
        pay_out = {
            "id": str(payment["id"]),
            "amount": float(payment["amount"]),
            "paymentMethod": payment["payment_method"],
            "transactionId": payment["transaction_id"],
            "bankDetails": payment["bank_details"],
            "paymentStatus": payment["payment_status"],
            "paidAt": str(payment["paid_at"]) if payment["paid_at"] else None,
        }

    return {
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
        "createdAt": str(req["created_at"]) if req.get("created_at") else None,
        "updatedAt": str(req["updated_at"]) if req.get("updated_at") else None,
        "attachments": att_list,
        "payment": pay_out,
        "approvedDocument": approved_doc,
        "rejectionDocument": rejection_doc,
    }


@router.post("/public")
def create_public_verification_request(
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
    # Calculate fee
    fee = calculate_fee(conn, year_of_passing, request_type)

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
def track_verification_request(
    tracking_number: str = Query(...),
    email: str = Query(...),
    conn=Depends(get_db),
):
    """Track a verification request by tracking number and email. No authentication required."""
    req = execute_query(
        conn,
        "SELECT * FROM verification_requests WHERE tracking_number = %s AND receiver_email = %s",
        (tracking_number, email),
        fetch_one=True,
    )
    if not req:
        raise HTTPException(status_code=404, detail="No verification request found with that tracking number and email")

    return _build_request_out(conn, req)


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
    # Calculate fee
    fee = calculate_fee(conn, year_of_passing, request_type)

    # Determine user/agency IDs
    user_id = str(current_user["id"]) if current_user["type"] == "student" else None
    agency_id = str(current_user["id"]) if current_user["type"] == "agency" else None

    # Insert request
    req = execute_query(
        conn,
        """INSERT INTO verification_requests (
               requester_type, user_id, agency_id,
               first_name, last_name, student_number,
               school_id, campus_id, programme_id,
               stream, semester, year_of_passing, cgpa,
               contact_number, receiver_email,
               request_type, base_amount, gst_amount, amount_payable,
               application_status, status
           ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'Pending','PENDING_PAYMENT')
           RETURNING *""",
        (
            requester_type, user_id, agency_id,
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
            "SELECT * FROM verification_requests WHERE user_id = %s ORDER BY created_at DESC",
            (current_user["id"],),
            fetch_all=True,
        )
    else:
        rows = execute_query(
            conn,
            "SELECT * FROM verification_requests WHERE agency_id = %s ORDER BY created_at DESC",
            (current_user["id"],),
            fetch_all=True,
        )

    return {"requests": [_build_request_out(conn, r) for r in (rows or [])]}


@router.get("/{request_id}")
def get_request(request_id: str, current_user=Depends(get_current_user_or_agency), conn=Depends(get_db)):
    """Get a single verification request by ID."""
    req = execute_query(conn, "SELECT * FROM verification_requests WHERE id = %s", (request_id,), fetch_one=True)
    if not req:
        raise HTTPException(status_code=404, detail="Request not found")

    # Check ownership
    if current_user["type"] == "student" and str(req.get("user_id")) != current_user["id"]:
        raise HTTPException(status_code=403, detail="Not authorized")
    if current_user["type"] == "agency" and str(req.get("agency_id")) != current_user["id"]:
        raise HTTPException(status_code=403, detail="Not authorized")

    return _build_request_out(conn, req)


@router.get("/{request_id}/attachments/{attachment_id}")
def download_attachment(request_id: str, attachment_id: str, conn=Depends(get_db)):
    """Download an attachment file."""
    att = execute_query(
        conn,
        "SELECT * FROM attachments WHERE id = %s AND verification_id = %s",
        (attachment_id, request_id),
        fetch_one=True,
    )
    if not att:
        # Also check agency attachments
        att = execute_query(conn, "SELECT * FROM attachments WHERE id = %s", (attachment_id,), fetch_one=True)
    if not att:
        raise HTTPException(status_code=404, detail="Attachment not found")

    file_path = os.path.join(UPLOAD_DIR, att["file_path"])
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="File not found on disk")

    return FileResponse(
        file_path,
        media_type=att["mime_type"],
        filename=att["original_name"],
    )
