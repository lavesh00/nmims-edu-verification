"""Admin routes - verification management, agency management, reports."""
import os
import io
import csv
import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, Body
from fastapi.responses import StreamingResponse
from typing import Optional, Dict, Any
import bcrypt as _bcrypt

class _BcryptHelper:
    @staticmethod
    def hash(password: str) -> str:
        return _bcrypt.hashpw(password.encode("utf-8"), _bcrypt.gensalt()).decode("utf-8")
    @staticmethod
    def verify(password: str, hashed: str) -> bool:
        return _bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))

bcrypt = _BcryptHelper()

from app.database import get_db, execute_query
from app.auth import get_current_admin
from app.models.schemas import RejectRequest, ForwardRequest, AgencyReject, AdminCreate
from app.services.email_service import (
    send_rejection_email, send_approval_email, send_forward_email
)
from app.config import UPLOAD_DIR

router = APIRouter(prefix="/api/admin", tags=["admin"])


def _build_request_out(conn, req: dict) -> dict:
    """Build full request response - reuses verification_routes logic."""
    from app.routes.verification_routes import _build_request_out as build
    return build(conn, req)


# ============================================================
# VERIFICATION REQUESTS
# ============================================================

@router.get("/verification-requests")
def get_all_requests(
    status: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=200),
    admin=Depends(get_current_admin),
    conn=Depends(get_db),
):
    """Get all verification requests with filters and pagination."""
    where_clauses = []
    params = []

    if status:
        where_clauses.append("vr.status = %s")
        params.append(status)

    if search:
        where_clauses.append(
            "(vr.first_name ILIKE %s OR vr.last_name ILIKE %s OR vr.student_number ILIKE %s)"
        )
        search_param = f"%{search}%"
        params.extend([search_param, search_param, search_param])

    where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"

    # Count total
    count_row = execute_query(
        conn,
        f"SELECT COUNT(*) as total FROM verification_requests vr WHERE {where_sql}",
        params if params else None,
        fetch_one=True,
    )
    total = count_row["total"] if count_row else 0

    # Fetch page
    offset = (page - 1) * limit
    rows = execute_query(
        conn,
        f"SELECT * FROM verification_requests vr WHERE {where_sql} ORDER BY vr.created_at DESC LIMIT %s OFFSET %s",
        (params + [limit, offset]) if params else [limit, offset],
        fetch_all=True,
    )

    requests = [_build_request_out(conn, r) for r in (rows or [])]

    return {"requests": requests, "total": total, "page": page, "limit": limit}


@router.get("/verification-requests/{request_id}")
def get_request_detail(request_id: str, admin=Depends(get_current_admin), conn=Depends(get_db)):
    """Get single verification request detail."""
    req = execute_query(conn, "SELECT * FROM verification_requests WHERE id = %s", (request_id,), fetch_one=True)
    if not req:
        raise HTTPException(status_code=404, detail="Request not found")
    return _build_request_out(conn, req)


@router.patch("/verification-requests/{request_id}/approve-payment")
def approve_payment(request_id: str, admin=Depends(get_current_admin), conn=Depends(get_db)):
    """Approve payment for a verification request."""
    now = datetime.now(timezone.utc)
    req = execute_query(conn, "SELECT * FROM verification_requests WHERE id = %s", (request_id,), fetch_one=True)
    if not req:
        raise HTTPException(status_code=404, detail="Request not found")

    execute_query(
        conn,
        """UPDATE verification_requests
           SET status = 'PAYMENT_APPROVED', application_status = 'Payment Approved', updated_at = %s
           WHERE id = %s""",
        (now, request_id),
    )
    conn.commit()

    req = execute_query(conn, "SELECT * FROM verification_requests WHERE id = %s", (request_id,), fetch_one=True)
    return _build_request_out(conn, req)


@router.patch("/verification-requests/{request_id}/reject-payment")
def reject_payment(request_id: str, admin=Depends(get_current_admin), conn=Depends(get_db)):
    """Reject payment for a verification request."""
    now = datetime.now(timezone.utc)
    execute_query(
        conn,
        """UPDATE verification_requests
           SET status = 'PAYMENT_REJECTED', application_status = 'Payment Rejected', updated_at = %s
           WHERE id = %s""",
        (now, request_id),
    )
    conn.commit()

    req = execute_query(conn, "SELECT * FROM verification_requests WHERE id = %s", (request_id,), fetch_one=True)
    return _build_request_out(conn, req)


@router.patch("/verification-requests/{request_id}/approve")
def approve_verification(request_id: str, admin=Depends(get_current_admin), conn=Depends(get_db)):
    """Approve a verification request and generate confirmation document."""
    now = datetime.now(timezone.utc)
    req = execute_query(conn, "SELECT * FROM verification_requests WHERE id = %s", (request_id,), fetch_one=True)
    if not req:
        raise HTTPException(status_code=404, detail="Request not found")

    # Get names
    school_name = ""
    campus_name = ""
    programme_name = ""
    if req.get("school_id"):
        s = execute_query(conn, "SELECT full_name FROM schools WHERE id = %s", (req["school_id"],), fetch_one=True)
        school_name = s["full_name"] if s else ""
    if req.get("campus_id"):
        c = execute_query(conn, "SELECT name FROM campuses WHERE id = %s", (req["campus_id"],), fetch_one=True)
        campus_name = c["name"] if c else ""
    if req.get("programme_id"):
        p = execute_query(conn, "SELECT name FROM programmes WHERE id = %s", (req["programme_id"],), fetch_one=True)
        programme_name = p["name"] if p else ""

    # Generate confirmation HTML document
    doc_html = f"""<!DOCTYPE html>
<html><head><title>Verification Confirmation</title>
<style>body{{font-family:Arial,sans-serif;margin:40px;}}
.header{{text-align:center;border-bottom:2px solid #8B0000;padding-bottom:10px;}}
.content{{margin:20px 0;}}
table{{width:100%;border-collapse:collapse;margin:20px 0;}}
th,td{{border:1px solid #ddd;padding:8px;text-align:left;}}
th{{background-color:#8B0000;color:white;}}
.status{{background-color:#e8f5e9;padding:10px;border-left:4px solid #4caf50;margin:20px 0;}}
.footer{{margin-top:40px;border-top:1px solid #ccc;padding-top:10px;font-size:12px;}}
</style></head><body>
<div class="header">
<h2>SVKM's NMIMS</h2>
<h3>Education Verification Confirmation</h3>
<p>Date: {now.strftime('%d-%m-%Y')}</p>
<p>Reference: {request_id[:8].upper()}</p>
</div>
<div class="content">
<p>This is to confirm the educational credentials of the following individual:</p>
<table>
<tr><th>Field</th><th>Details</th></tr>
<tr><td>Student Name</td><td>{req['first_name']} {req['last_name']}</td></tr>
<tr><td>SAP/Registration No.</td><td>{req['student_number']}</td></tr>
<tr><td>School</td><td>{school_name}</td></tr>
<tr><td>Campus</td><td>{campus_name}</td></tr>
<tr><td>Programme</td><td>{programme_name}</td></tr>
<tr><td>Year of Passing</td><td>{req.get('year_of_passing', 'N/A')}</td></tr>
<tr><td>CGPA</td><td>{req.get('cgpa', 'N/A')}</td></tr>
</table>
<div class="status"><strong>Status: VERIFIED</strong><br>
The above educational credentials have been verified and confirmed as authentic by NMIMS University.</div>
</div>
<div class="footer">
<p>This is a system-generated document from the NMIMS Online Education Verification Portal.</p>
<p>SVKM's Narsee Monjee Institute of Management Studies (NMIMS) Deemed-to-be University</p>
</div>
</body></html>"""

    # Save document as file
    doc_dir = os.path.join(UPLOAD_DIR, "approved_documents")
    os.makedirs(doc_dir, exist_ok=True)
    doc_name = f"verification_{request_id[:8]}.html"
    doc_path = os.path.join(doc_dir, doc_name)
    with open(doc_path, "w", encoding="utf-8") as f:
        f.write(doc_html)

    # Insert attachment
    execute_query(
        conn,
        """INSERT INTO attachments (verification_id, file_category, original_name, stored_name, mime_type, file_size, file_path, uploaded_by_type, uploaded_by_id)
           VALUES (%s, 'approved_document', %s, %s, 'text/html', %s, %s, 'admin', %s)""",
        (request_id, doc_name, doc_name, len(doc_html), f"approved_documents/{doc_name}", str(admin["id"])),
    )

    # Update status
    execute_query(
        conn,
        """UPDATE verification_requests
           SET status = 'COMPLETED', application_status = 'Completed',
               verified_by = %s, verification_date = %s, updated_at = %s
           WHERE id = %s""",
        (str(admin["id"]), now, now, request_id),
    )
    conn.commit()

    # Send email notification
    send_approval_email(
        req.get("receiver_email") or "",
        f"{req['first_name']} {req['last_name']}",
        request_id,
    )

    req = execute_query(conn, "SELECT * FROM verification_requests WHERE id = %s", (request_id,), fetch_one=True)
    return _build_request_out(conn, req)


@router.patch("/verification-requests/{request_id}/reject")
def reject_verification(
    request_id: str,
    data: RejectRequest,
    admin=Depends(get_current_admin),
    conn=Depends(get_db),
):
    """Reject a verification request with reason."""
    now = datetime.now(timezone.utc)
    req = execute_query(conn, "SELECT * FROM verification_requests WHERE id = %s", (request_id,), fetch_one=True)
    if not req:
        raise HTTPException(status_code=404, detail="Request not found")

    # Generate rejection document
    doc_html = f"""<!DOCTYPE html>
<html><head><title>Verification Rejection</title>
<style>body{{font-family:Arial,sans-serif;margin:40px;}}
.header{{text-align:center;border-bottom:2px solid #8B0000;padding-bottom:10px;}}
.status{{background-color:#ffebee;padding:10px;border-left:4px solid #f44336;margin:20px 0;}}
.footer{{margin-top:40px;border-top:1px solid #ccc;padding-top:10px;font-size:12px;}}
</style></head><body>
<div class="header">
<h2>SVKM's NMIMS</h2>
<h3>Verification Application - Rejected</h3>
<p>Date: {now.strftime('%d-%m-%Y')}</p>
<p>Reference: {request_id[:8].upper()}</p>
</div>
<p>Dear {req['first_name']} {req['last_name']},</p>
<p>Your education verification application has been reviewed and unfortunately has been rejected.</p>
<div class="status"><strong>Status: REJECTED</strong><br>
<strong>Reason:</strong> {data.rejection_reason}</div>
<p>You may resubmit your application with the correct documents.</p>
<div class="footer">
<p>SVKM's NMIMS Deemed-to-be University</p>
</div>
</body></html>"""

    doc_dir = os.path.join(UPLOAD_DIR, "rejection_documents")
    os.makedirs(doc_dir, exist_ok=True)
    doc_name = f"rejection_{request_id[:8]}.html"
    doc_path = os.path.join(doc_dir, doc_name)
    with open(doc_path, "w", encoding="utf-8") as f:
        f.write(doc_html)

    execute_query(
        conn,
        """INSERT INTO attachments (verification_id, file_category, original_name, stored_name, mime_type, file_size, file_path, uploaded_by_type, uploaded_by_id)
           VALUES (%s, 'rejection_document', %s, %s, 'text/html', %s, %s, 'admin', %s)""",
        (request_id, doc_name, doc_name, len(doc_html), f"rejection_documents/{doc_name}", str(admin["id"])),
    )

    execute_query(
        conn,
        """UPDATE verification_requests
           SET status = 'REJECTED', application_status = 'Rejected',
               rejection_reason = %s, verified_by = %s, verification_date = %s, updated_at = %s
           WHERE id = %s""",
        (data.rejection_reason, str(admin["id"]), now, now, request_id),
    )
    conn.commit()

    # Send rejection email
    send_rejection_email(
        req.get("receiver_email") or "",
        f"{req['first_name']} {req['last_name']}",
        data.rejection_reason,
        resubmit_link=f"http://localhost:8080/verify-document",
    )

    req = execute_query(conn, "SELECT * FROM verification_requests WHERE id = %s", (request_id,), fetch_one=True)
    return _build_request_out(conn, req)


@router.patch("/verification-requests/{request_id}/forward")
def forward_for_review(
    request_id: str,
    data: ForwardRequest,
    admin=Depends(get_current_admin),
    conn=Depends(get_db),
):
    """Forward verification request to reviewers."""
    now = datetime.now(timezone.utc)
    req = execute_query(conn, "SELECT * FROM verification_requests WHERE id = %s", (request_id,), fetch_one=True)
    if not req:
        raise HTTPException(status_code=404, detail="Request not found")

    execute_query(
        conn,
        """UPDATE verification_requests
           SET status = 'IN_PROCESS', application_status = 'In Review',
               forwarded_to = %s, forwarded_date = %s, updated_at = %s
           WHERE id = %s""",
        (data.emails, now, now, request_id),
    )
    conn.commit()

    send_forward_email(
        data.emails,
        f"{req['first_name']} {req['last_name']}",
        request_id,
        admin.get("full_name") or admin.get("username"),
    )

    req = execute_query(conn, "SELECT * FROM verification_requests WHERE id = %s", (request_id,), fetch_one=True)
    return _build_request_out(conn, req)


@router.post("/verification-requests/{request_id}/upload-document")
def upload_verified_document(
    request_id: str,
    document: UploadFile = File(...),
    admin=Depends(get_current_admin),
    conn=Depends(get_db),
):
    """Admin uploads a verified document for a request."""
    req = execute_query(conn, "SELECT * FROM verification_requests WHERE id = %s", (request_id,), fetch_one=True)
    if not req:
        raise HTTPException(status_code=404, detail="Request not found")

    # Save file
    ext = os.path.splitext(document.filename or "doc")[1]
    stored_name = f"{uuid.uuid4().hex}{ext}"
    doc_dir = os.path.join(UPLOAD_DIR, "approved_documents")
    os.makedirs(doc_dir, exist_ok=True)
    file_path = os.path.join(doc_dir, stored_name)

    contents = document.file.read()
    with open(file_path, "wb") as f:
        f.write(contents)

    execute_query(
        conn,
        """INSERT INTO attachments (verification_id, file_category, original_name, stored_name, mime_type, file_size, file_path, uploaded_by_type, uploaded_by_id)
           VALUES (%s, 'approved_document', %s, %s, %s, %s, %s, 'admin', %s)""",
        (request_id, document.filename, stored_name, document.content_type or "application/octet-stream",
         len(contents), f"approved_documents/{stored_name}", str(admin["id"])),
    )

    now = datetime.now(timezone.utc)
    execute_query(
        conn,
        """UPDATE verification_requests SET status = 'COMPLETED', application_status = 'Completed',
           verified_by = %s, verification_date = %s, updated_at = %s WHERE id = %s""",
        (str(admin["id"]), now, now, request_id),
    )
    conn.commit()

    send_approval_email(
        req.get("receiver_email") or "",
        f"{req['first_name']} {req['last_name']}",
        request_id,
    )

    req = execute_query(conn, "SELECT * FROM verification_requests WHERE id = %s", (request_id,), fetch_one=True)
    return _build_request_out(conn, req)


# ============================================================
# REPORTS
# ============================================================

@router.get("/reports")
def get_reports(
    status: Optional[str] = Query(None),
    from_date: Optional[str] = Query(None),
    to_date: Optional[str] = Query(None),
    school_id: Optional[int] = Query(None),
    admin=Depends(get_current_admin),
    conn=Depends(get_db),
):
    """Get report data with filters."""
    where = []
    params = []

    if status:
        where.append("vr.status = %s")
        params.append(status)
    if from_date:
        where.append("vr.created_at >= %s")
        params.append(from_date)
    if to_date:
        where.append("vr.created_at <= %s")
        params.append(to_date)
    if school_id:
        where.append("vr.school_id = %s")
        params.append(school_id)

    where_sql = " AND ".join(where) if where else "1=1"

    rows = execute_query(
        conn,
        f"""SELECT vr.*, s.full_name as school_name, c.name as campus_name, p.name as programme_name
            FROM verification_requests vr
            LEFT JOIN schools s ON s.id = vr.school_id
            LEFT JOIN campuses c ON c.id = vr.campus_id
            LEFT JOIN programmes p ON p.id = vr.programme_id
            WHERE {where_sql}
            ORDER BY vr.created_at DESC""",
        params if params else None,
        fetch_all=True,
    )

    # Summary
    summary_row = execute_query(
        conn,
        f"""SELECT
            COUNT(*) as total,
            COUNT(*) FILTER (WHERE vr.status = 'PENDING_PAYMENT' OR vr.status = 'PENDING_PAYMENT_APPROVAL') as total_pending,
            COUNT(*) FILTER (WHERE vr.status = 'COMPLETED') as total_completed,
            COUNT(*) FILTER (WHERE vr.status = 'REJECTED') as total_rejected,
            COALESCE(SUM(vr.amount_payable), 0) as total_payment
            FROM verification_requests vr WHERE {where_sql}""",
        params if params else None,
        fetch_one=True,
    )

    reports = []
    for r in (rows or []):
        # Get payment info
        pay = execute_query(
            conn,
            "SELECT * FROM payments WHERE verification_id = %s ORDER BY created_at DESC LIMIT 1",
            (str(r["id"]),),
            fetch_one=True,
        )
        reports.append({
            "id": str(r["id"]),
            "createdAt": str(r["created_at"]) if r["created_at"] else None,
            "firstName": r["first_name"],
            "lastName": r["last_name"],
            "studentNumber": r["student_number"],
            "schoolName": r.get("school_name") or "",
            "campusName": r.get("campus_name") or "",
            "programmeName": r.get("programme_name") or "",
            "yearOfPassing": r.get("year_of_passing") or "",
            "cgpa": r.get("cgpa") or "",
            "requestType": r["request_type"],
            "amountPayable": float(r["amount_payable"]),
            "status": r["status"],
            "applicationStatus": r["application_status"],
            "transactionId": pay["transaction_id"] if pay else "",
            "bankDetails": pay["bank_details"] if pay else "",
            "paymentStatus": pay["payment_status"] if pay else "pending",
        })

    return {
        "reports": reports,
        "total": summary_row["total"] if summary_row else 0,
        "summary": {
            "totalPending": summary_row["total_pending"] if summary_row else 0,
            "totalCompleted": summary_row["total_completed"] if summary_row else 0,
            "totalRejected": summary_row["total_rejected"] if summary_row else 0,
            "totalPayment": float(summary_row["total_payment"]) if summary_row else 0,
        },
    }


@router.get("/reports/export")
def export_reports(
    status: Optional[str] = Query(None),
    from_date: Optional[str] = Query(None),
    to_date: Optional[str] = Query(None),
    admin=Depends(get_current_admin),
    conn=Depends(get_db),
):
    """Export reports as CSV."""
    where = []
    params = []
    if status:
        where.append("vr.status = %s")
        params.append(status)
    if from_date:
        where.append("vr.created_at >= %s")
        params.append(from_date)
    if to_date:
        where.append("vr.created_at <= %s")
        params.append(to_date)
    where_sql = " AND ".join(where) if where else "1=1"

    rows = execute_query(
        conn,
        f"""SELECT vr.*, s.full_name as school_name, c.name as campus_name, p.name as programme_name
            FROM verification_requests vr
            LEFT JOIN schools s ON s.id = vr.school_id
            LEFT JOIN campuses c ON c.id = vr.campus_id
            LEFT JOIN programmes p ON p.id = vr.programme_id
            WHERE {where_sql}
            ORDER BY vr.created_at DESC""",
        params if params else None,
        fetch_all=True,
    )

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Date", "First Name", "Last Name", "SAP/Reg No", "School", "Campus",
        "Programme", "Year of Passing", "CGPA", "Request Type",
        "Amount Payable", "Status", "Application Status",
    ])

    for r in (rows or []):
        writer.writerow([
            str(r["created_at"])[:10] if r["created_at"] else "",
            r["first_name"], r["last_name"], r["student_number"],
            r.get("school_name") or "", r.get("campus_name") or "",
            r.get("programme_name") or "", r.get("year_of_passing") or "",
            r.get("cgpa") or "", r["request_type"],
            float(r["amount_payable"]), r["status"], r["application_status"],
        ])

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=verification_report.csv"},
    )


# ============================================================
# AGENCY MANAGEMENT
# ============================================================

@router.get("/agencies")
def get_agencies(admin=Depends(get_current_admin), conn=Depends(get_db)):
    """List all agency registrations."""
    rows = execute_query(
        conn,
        "SELECT * FROM agencies ORDER BY created_at DESC",
        fetch_all=True,
    )
    return {
        "agencies": [
            {
                "id": str(r["id"]),
                "legalName": r["legal_name"],
                "agencyType": r["agency_type"],
                "contactFirstName": r["contact_first_name"],
                "contactLastName": r["contact_last_name"],
                "contactEmail": r["contact_email"],
                "contactMobile": r["contact_mobile"],
                "registrationStatus": r["registration_status"],
                "isActive": r["is_active"],
                "createdAt": str(r["created_at"]) if r["created_at"] else None,
                "gstNumber": r.get("gst_number"),
                "panNumber": r.get("pan_number"),
                "websiteUrl": r.get("website_url"),
                "yearOfEstablishment": r.get("year_of_establishment"),
            }
            for r in (rows or [])
        ]
    }


@router.patch("/agencies/{agency_id}/approve")
def approve_agency(agency_id: str, admin=Depends(get_current_admin), conn=Depends(get_db)):
    """Approve an agency registration."""
    now = datetime.now(timezone.utc)
    execute_query(
        conn,
        """UPDATE agencies SET registration_status = 'Approved', is_active = TRUE,
           approved_by = %s, approval_date = %s, updated_at = %s WHERE id = %s""",
        (str(admin["id"]), now, now, agency_id),
    )
    conn.commit()
    return {"message": "Agency approved successfully"}


@router.patch("/agencies/{agency_id}/reject")
def reject_agency(agency_id: str, data: AgencyReject, admin=Depends(get_current_admin), conn=Depends(get_db)):
    """Reject an agency registration with remarks."""
    now = datetime.now(timezone.utc)
    execute_query(
        conn,
        """UPDATE agencies SET registration_status = 'Rejected', is_active = FALSE,
           approved_by = %s, approval_date = %s, rejection_remarks = %s, updated_at = %s WHERE id = %s""",
        (str(admin["id"]), now, data.remarks, now, agency_id),
    )
    conn.commit()
    return {"message": "Agency rejected", "remarks": data.remarks}


@router.delete("/agencies/{agency_id}")
def delete_agency(agency_id: str, admin=Depends(get_current_admin), conn=Depends(get_db)):
    """Delete an agency and all their verification requests."""
    agency = execute_query(conn, "SELECT id FROM agencies WHERE id = %s", (agency_id,), fetch_one=True)
    if not agency:
        raise HTTPException(status_code=404, detail="Agency not found")
    execute_query(conn, "DELETE FROM verification_requests WHERE agency_id = %s", (agency_id,))
    execute_query(conn, "DELETE FROM agencies WHERE id = %s", (agency_id,))
    conn.commit()
    return {"message": "Agency deleted successfully"}


# ============================================================
# ADMIN USER MANAGEMENT
# ============================================================

@router.get("/admins")
def list_admins(admin=Depends(get_current_admin), conn=Depends(get_db)):
    """List all admin users."""
    rows = execute_query(
        conn,
        "SELECT id, username, full_name, email, role, is_active, created_at FROM admin_users ORDER BY created_at DESC",
        fetch_all=True,
    )
    return {
        "admins": [
            {
                "id": str(r["id"]),
                "username": r["username"],
                "fullName": r["full_name"],
                "email": r.get("email"),
                "role": r["role"],
                "isActive": r["is_active"],
                "createdAt": str(r["created_at"]) if r["created_at"] else None,
            }
            for r in (rows or [])
        ]
    }


@router.post("/admins")
def create_admin(data: AdminCreate, admin=Depends(get_current_admin), conn=Depends(get_db)):
    """Create a new admin user. Only super_admin can create admins."""
    if admin.get("role") != "super_admin":
        raise HTTPException(status_code=403, detail="Only super admins can create new admin users")

    existing = execute_query(conn, "SELECT id FROM admin_users WHERE username = %s", (data.username,), fetch_one=True)
    if existing:
        raise HTTPException(status_code=400, detail="Username already exists")

    password_hash = bcrypt.hash(data.password)
    new_admin = execute_query(
        conn,
        """INSERT INTO admin_users (username, password_hash, full_name, email, role)
           VALUES (%s, %s, %s, %s, %s) RETURNING id, username, full_name, email, role, created_at""",
        (data.username, password_hash, data.full_name, data.email, data.role),
        fetch_one=True,
    )
    conn.commit()
    return {
        "message": "Admin created successfully",
        "admin": {
            "id": str(new_admin["id"]),
            "username": new_admin["username"],
            "fullName": new_admin["full_name"],
            "email": new_admin.get("email"),
            "role": new_admin["role"],
            "createdAt": str(new_admin["created_at"]) if new_admin["created_at"] else None,
        },
    }


@router.delete("/admins/{admin_id}")
def delete_admin(admin_id: str, admin=Depends(get_current_admin), conn=Depends(get_db)):
    """Delete an admin user. Cannot delete yourself or the last super_admin."""
    if admin.get("role") != "super_admin":
        raise HTTPException(status_code=403, detail="Only super admins can delete admin users")

    if str(admin["id"]) == admin_id:
        raise HTTPException(status_code=400, detail="Cannot delete yourself")

    target = execute_query(conn, "SELECT id, role FROM admin_users WHERE id = %s", (admin_id,), fetch_one=True)
    if not target:
        raise HTTPException(status_code=404, detail="Admin not found")

    if target["role"] == "super_admin":
        count = execute_query(conn, "SELECT COUNT(*) as cnt FROM admin_users WHERE role = 'super_admin'", fetch_one=True)
        if count and count["cnt"] <= 1:
            raise HTTPException(status_code=400, detail="Cannot delete the last super admin")

    execute_query(conn, "DELETE FROM admin_users WHERE id = %s", (admin_id,))
    conn.commit()
    return {"message": "Admin deleted successfully"}


# ============================================================
# STUDENT USER MANAGEMENT
# ============================================================

@router.get("/users")
def list_users(admin=Depends(get_current_admin), conn=Depends(get_db)):
    """List all student users."""
    rows = execute_query(
        conn,
        "SELECT id, first_name, last_name, email, phone, user_type, is_active, created_at FROM users ORDER BY created_at DESC",
        fetch_all=True,
    )
    return {
        "users": [
            {
                "id": str(r["id"]),
                "firstName": r["first_name"],
                "lastName": r["last_name"],
                "email": r["email"],
                "phone": r.get("phone"),
                "userType": r["user_type"],
                "isActive": r["is_active"],
                "createdAt": str(r["created_at"]) if r["created_at"] else None,
            }
            for r in (rows or [])
        ]
    }


@router.delete("/users/{user_id}")
def delete_user(user_id: str, admin=Depends(get_current_admin), conn=Depends(get_db)):
    """Delete a student user and their verification requests."""
    user = execute_query(conn, "SELECT id FROM users WHERE id = %s", (user_id,), fetch_one=True)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    execute_query(conn, "DELETE FROM verification_requests WHERE user_id = %s", (user_id,))
    execute_query(conn, "DELETE FROM users WHERE id = %s", (user_id,))
    conn.commit()
    return {"message": "User deleted successfully"}


# ============================================================
# VERIFICATION REQUEST UPDATE
# ============================================================

@router.patch("/verification-requests/{request_id}/update")
def update_verification_request(
    request_id: str,
    data: Dict[str, Any] = Body(...),
    admin=Depends(get_current_admin),
    conn=Depends(get_db),
):
    """Update any field on a verification request."""
    req = execute_query(conn, "SELECT id FROM verification_requests WHERE id = %s", (request_id,), fetch_one=True)
    if not req:
        raise HTTPException(status_code=404, detail="Request not found")

    allowed_fields = {
        "first_name", "last_name", "student_number", "school_id", "campus_id",
        "programme_id", "stream", "semester", "year_of_passing", "cgpa",
        "contact_number", "receiver_email", "request_type", "application_status",
        "status", "rejection_reason",
    }

    updates = []
    params = []
    for key, value in data.items():
        if key in allowed_fields:
            updates.append(f"{key} = %s")
            params.append(value)

    if not updates:
        raise HTTPException(status_code=400, detail="No valid fields to update")

    now = datetime.now(timezone.utc)
    updates.append("updated_at = %s")
    params.append(now)
    params.append(request_id)

    execute_query(
        conn,
        f"UPDATE verification_requests SET {', '.join(updates)} WHERE id = %s",
        params,
    )
    conn.commit()

    req = execute_query(conn, "SELECT * FROM verification_requests WHERE id = %s", (request_id,), fetch_one=True)
    return _build_request_out(conn, req)
