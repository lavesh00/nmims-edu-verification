"""Admin routes - verification management, agency management, reports."""
import os
import io
import csv
import uuid
import secrets
import logging
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, Body
from fastapi.responses import StreamingResponse
from typing import Optional, Dict, Any
import bcrypt as _bcrypt

# PDF Generation imports
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.colors import HexColor, black, white
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY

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
from app.models.schemas import (
    AdminCreate, AgencyFeeExemption, AgencyReject, ForwardRequest, RejectRequest,
)
from app.services.email_service import (
    send_rejection_email, send_approval_email, send_forward_email,
    send_agency_approval_email, send_agency_rejection_email,
)
from app.config import UPLOAD_DIR, FRONTEND_URL, MAX_FILE_SIZE
from app.security import (
    ALLOWED_DOC_EXTENSIONS as _ALLOWED_ADMIN_DOC_EXTENSIONS,
    read_upload_limited,
    read_upload_limited_async,
    resolve_upload_path,
    safe_mime_for,
    sanitize_download_filename,
    validate_email_address,
    validate_password,
    validated_extension,
)

_ALLOWED_ADMIN_ROLES = {"admin", "super_admin"}

# Forwarding e-mails a request to a reviewer grants that address read access via
# a bearer token, so bound both the fan-out and the token lifetime.
_MAX_FORWARD_RECIPIENTS = 10
_FORWARD_TOKEN_TTL_DAYS = 30

# Workflow states the app actually understands. Admin edits are constrained to
# these so a request cannot be parked in a status no code path handles.
_ALLOWED_REQUEST_STATUSES = {
    "DRAFT", "PENDING_PAYMENT", "PAYMENT_FAILED", "PAYMENT_REJECTED",
    "PAYMENT_APPROVED", "IN_PROCESS", "COMPLETED", "REJECTED",
}
_ALLOWED_APPLICATION_STATUSES = {
    "Draft", "Pending", "Payment Failed", "Payment Rejected", "Payment Approved",
    "In Review", "Completed", "Rejected",
}


def _require_super_admin(admin: dict) -> None:
    """Gate irreversible, tenant-wide operations to super admins.

    The React dashboard only renders these controls for super admins, but the
    UI is not a security boundary — the same check has to exist server-side.
    """
    if admin.get("role") != "super_admin":
        raise HTTPException(status_code=403, detail="Only super admins can perform this action")

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/admin", tags=["admin"])


def _build_request_out(conn, req: dict) -> dict:
    """Build full request response - reuses verification_routes logic."""
    from app.routes.verification_routes import _build_request_out as build
    # Admins see the internal review workflow (reviewer emails, remarks, comments).
    return build(conn, req, include_internal=True)


# ============================================================
# VERIFICATION REQUESTS
# ============================================================

@router.get("/verification-requests")
def get_all_requests(
    status: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    from_date: Optional[str] = Query(None),
    to_date: Optional[str] = Query(None),
    school_id: Optional[int] = Query(None),
    student_number: Optional[str] = Query(None),
    name: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=200),
    admin=Depends(get_current_admin),
    conn=Depends(get_db),
):
    """Get all verification requests with filters and pagination."""
    where_clauses = ["vr.status NOT IN ('PENDING_PAYMENT', 'DRAFT')"]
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

    if from_date:
        where_clauses.append("(vr.created_at AT TIME ZONE 'Asia/Kolkata')::date >= %s::date")
        params.append(from_date)
    if to_date:
        where_clauses.append("(vr.created_at AT TIME ZONE 'Asia/Kolkata')::date <= %s::date")
        params.append(to_date)
    if school_id:
        where_clauses.append("vr.school_id = %s")
        params.append(school_id)
    if student_number:
        where_clauses.append("vr.student_number ILIKE %s")
        params.append(f"%{student_number}%")
    if name:
        where_clauses.append("(vr.first_name ILIKE %s OR vr.last_name ILIKE %s)")
        params.extend([f"%{name}%", f"%{name}%"])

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


def _generate_approval_pdf(request_id: str, req: dict, admin: dict, conn) -> tuple:
    """Generate approval PDF document. Returns (file_path, file_size)."""
    now = datetime.now(timezone.utc)
    
    # Get school, campus, programme names
    school_name = ""
    campus_name = ""
    programme_name = ""
    specialization = ""
    
    if req.get("school_id"):
        s = execute_query(conn, "SELECT full_name FROM schools WHERE id = %s", (req["school_id"],), fetch_one=True)
        school_name = s["full_name"] if s else "N/A"
    if req.get("campus_id"):
        c = execute_query(conn, "SELECT name FROM campuses WHERE id = %s", (req["campus_id"],), fetch_one=True)
        campus_name = c["name"] if c else "N/A"
    if req.get("programme_id"):
        p = execute_query(conn, "SELECT name FROM programmes WHERE id = %s", (req["programme_id"],), fetch_one=True)
        programme_name = p["name"] if p else "N/A"
    
    specialization = req.get("stream") or "N/A"
    
    # Prepare PDF
    doc_dir = os.path.join(UPLOAD_DIR, "approved_documents")
    os.makedirs(doc_dir, exist_ok=True)
    
    doc_name = f"verification_{request_id}.pdf"
    doc_path = os.path.join(doc_dir, doc_name)

    # Create PDF document
    pdf_buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        pdf_buffer,
        pagesize=letter,
        rightMargin=0.5*inch,
        leftMargin=0.5*inch,
        topMargin=0.5*inch,
        bottomMargin=0.5*inch,
    )
    
    # Container for elements
    elements = []
    
    # Styles
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=14,
        textColor=black,
        spaceAfter=12,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold',
    )
    
    header_style = ParagraphStyle(
        'HeaderText',
        parent=styles['Normal'],
        fontSize=9,
        textColor=black,
        alignment=TA_CENTER,
        spaceAfter=4,
    )
    
    reference_style = ParagraphStyle(
        'RefText',
        parent=styles['Normal'],
        fontSize=9,
        textColor=black,
        alignment=TA_LEFT,
    )
    
    date_style = ParagraphStyle(
        'DateText',
        parent=styles['Normal'],
        fontSize=9,
        textColor=black,
        alignment=TA_RIGHT,
    )
    
    footer_style = ParagraphStyle(
        'FooterText',
        parent=styles['Normal'],
        fontSize=8,
        textColor=black,
        alignment=TA_CENTER,
        spaceAfter=2,
    )
    
    # Logo
    logo_path = os.path.join(os.path.dirname(__file__), "../../frontend/public/nmims-logo1.jpeg")
    if os.path.exists(logo_path):
        try:
            logo = Image(logo_path, width=1.2*inch, height=1.2*inch)
            logo_table = Table([[logo]], colWidths=[7.5*inch])
            logo_table.setStyle(TableStyle([
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ]))
            elements.append(logo_table)
            elements.append(Spacer(1, 0.15*inch))
        except Exception as e:
            logging.warning(f"Logo error: {e}")
    
    # Header with reference and date
    ref_number = f"F-SBM-NM-M/EV-{request_id[:8].upper()}"
    date_formatted = now.strftime('%d %B, %Y')
    
    header_data = [
        [Paragraph(ref_number, reference_style), "", Paragraph(date_formatted, date_style)]
    ]
    header_table = Table(header_data, colWidths=[2.5*inch, 2.5*inch, 2.5*inch])
    header_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (0, 0), 'LEFT'),
        ('ALIGN', (2, 0), (2, 0), 'RIGHT'),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ]))
    elements.append(header_table)
    elements.append(Spacer(1, 0.2*inch))
    
    # Title
    elements.append(Paragraph("EDUCATIONAL VERIFICATION CONFIRMATION", title_style))
    elements.append(Spacer(1, 0.15*inch))
    
    # Data table
    candidate_name = f"{req['first_name']} {req['last_name']}"
    degree = programme_name
    student_number = req.get('student_number', 'N/A')
    cgpa = req.get('cgpa', 'N/A')
    year_passing = req.get('year_of_passing', 'N/A')
    study_period = req.get('semester', 'N/A')
    
    table_data = [
        ['Sr. No.', 'Details', 'Information / Remarks'],
        ['1', 'Candidate\'s Name', candidate_name],
        ['2', 'Degree / Qualification Obtained', degree],
        ['3', 'Student Number', str(student_number)],
        ['4', 'CGPA', str(cgpa)],
        ['5', 'Passing Year', str(year_passing)],
        ['6', 'Specialization', specialization],
        ['7', 'Study Period', str(study_period)],
    ]
    
    # Create table with styling
    data_table = Table(table_data, colWidths=[1.0*inch, 2.5*inch, 3.5*inch])
    data_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), HexColor('#8B0000')),
        ('TEXTCOLOR', (0, 0), (-1, 0), white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 10),
        ('TOPPADDING', (0, 0), (-1, 0), 10),
        ('GRID', (0, 0), (-1, -1), 1, black),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [white, HexColor('#f5f5f5')]),
    ]))
    elements.append(data_table)
    elements.append(Spacer(1, 0.3*inch))
    
    # Signature section
    signature_data = [
        ['', '', ''],
        ['', '', Paragraph('_' * 30, header_style)],
        ['', '', Paragraph('Controller of Examinations', header_style)],
    ]
    sig_table = Table(signature_data, colWidths=[2.0*inch, 2.5*inch, 2.5*inch])
    sig_table.setStyle(TableStyle([
        ('ALIGN', (2, 0), (2, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ]))
    elements.append(sig_table)
    elements.append(Spacer(1, 0.4*inch))
    
    # Footer
    footer_lines = [
        "SVKM's",
        "Narsee Monjee Institute of Management Studies",
        "Deemed-to-be University",
        "Mumbai – 400 056, India",
        "Tel: (91-22) 42355555 / 26144577 | Fax: (91-22) 26114512 | Email: enquiry@nmims.edu | Web: www.nmims.edu",
    ]
    
    for line in footer_lines:
        elements.append(Paragraph(line, footer_style))
    
    # Build PDF
    doc.build(elements)
    pdf_buffer.seek(0)
    
    # Write to file
    file_content = pdf_buffer.getvalue()
    with open(doc_path, 'wb') as f:
        f.write(file_content)
    
    return doc_path, len(file_content)


@router.patch("/verification-requests/{request_id}/approve")
async def approve_verification(request_id: str, document: UploadFile = File(None), admin=Depends(get_current_admin), conn=Depends(get_db)):
    """Approve a verification request. Accepts an optional uploaded document; falls back to auto-generated PDF."""
    now = datetime.now(timezone.utc)
    req = execute_query(conn, "SELECT * FROM verification_requests WHERE id = %s", (request_id,), fetch_one=True)
    if not req:
        raise HTTPException(status_code=404, detail="Request not found")

    try:
        if document and document.filename:
            # Admin uploaded a verification document manually
            ext = validated_extension(document.filename, _ALLOWED_ADMIN_DOC_EXTENSIONS)
            # Bounded streaming read: never buffer an oversized body in full
            # and only then measure it.
            contents = await read_upload_limited_async(document)
            stored_name = f"{uuid.uuid4().hex}{ext}"
            doc_dir = os.path.join(UPLOAD_DIR, "approved_documents")
            os.makedirs(doc_dir, exist_ok=True)
            file_path = os.path.join(doc_dir, stored_name)

            with open(file_path, "wb") as f:
                f.write(contents)

            # Insert attachment for uploaded document
            execute_query(
                conn,
                """INSERT INTO attachments (verification_id, file_category, original_name, stored_name, mime_type, file_size, file_path, uploaded_by_type, uploaded_by_id)
                   VALUES (%s, 'approved_document', %s, %s, %s, %s, %s, 'admin', %s)""",
                (request_id, sanitize_download_filename(document.filename, "document"), stored_name,
                 safe_mime_for(ext),
                 len(contents), f"approved_documents/{stored_name}", str(admin["id"])),
            )
        else:
            # Fallback: auto-generate approval PDF document
            doc_path, file_size = _generate_approval_pdf(request_id, req, admin, conn)
            doc_name = f"verification_{request_id}.pdf"

            # Insert attachment for generated PDF
            execute_query(
                conn,
                """INSERT INTO attachments (verification_id, file_category, original_name, stored_name, mime_type, file_size, file_path, uploaded_by_type, uploaded_by_id)
                   VALUES (%s, 'approved_document', %s, %s, 'application/pdf', %s, %s, 'admin', %s)""",
                (request_id, doc_name, doc_name, file_size, f"approved_documents/{doc_name}", str(admin["id"])),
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
        # Send email notification before commit so rollback works if email fails
        send_approval_email(
            req.get("receiver_email") or "",
            f"{req['first_name']} {req['last_name']}",
            request_id,
            tracking_number=req.get("tracking_number") or "",
        )
        conn.commit()
    except HTTPException:
        conn.rollback()
        raise
    except Exception as e:
        conn.rollback()
        # Full detail goes to the server log; the client gets a generic message
        # so database/filesystem internals are never echoed back.
        logger.exception("Approval operation failed for request_id=%s", request_id)
        raise HTTPException(status_code=500, detail="Approval operation failed. Please try again or contact support.")

    req = execute_query(conn, "SELECT * FROM verification_requests WHERE id = %s", (request_id,), fetch_one=True)
    return _build_request_out(conn, req)


def _generate_rejection_pdf(request_id: str, req: dict, rejection_reason: str, now: datetime) -> tuple:
    """Generate rejection PDF document. Returns (file_path, file_size)."""
    
    # Prepare PDF
    doc_dir = os.path.join(UPLOAD_DIR, "rejection_documents")
    os.makedirs(doc_dir, exist_ok=True)
    
    doc_name = f"rejection_{request_id}.pdf"
    doc_path = os.path.join(doc_dir, doc_name)

    # Create PDF document
    pdf_buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        pdf_buffer,
        pagesize=letter,
        rightMargin=0.5*inch,
        leftMargin=0.5*inch,
        topMargin=0.5*inch,
        bottomMargin=0.5*inch,
    )
    
    # Container for elements
    elements = []
    
    # Styles
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=14,
        textColor=black,
        spaceAfter=12,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold',
    )
    
    header_style = ParagraphStyle(
        'HeaderText',
        parent=styles['Normal'],
        fontSize=9,
        textColor=black,
        alignment=TA_CENTER,
        spaceAfter=4,
    )
    
    reference_style = ParagraphStyle(
        'RefText',
        parent=styles['Normal'],
        fontSize=9,
        textColor=black,
        alignment=TA_LEFT,
    )
    
    date_style = ParagraphStyle(
        'DateText',
        parent=styles['Normal'],
        fontSize=9,
        textColor=black,
        alignment=TA_RIGHT,
    )
    
    body_style = ParagraphStyle(
        'BodyText',
        parent=styles['Normal'],
        fontSize=10,
        textColor=black,
        alignment=TA_JUSTIFY,
        spaceAfter=12,
    )
    
    footer_style = ParagraphStyle(
        'FooterText',
        parent=styles['Normal'],
        fontSize=8,
        textColor=black,
        alignment=TA_CENTER,
        spaceAfter=2,
    )
    
    # Logo
    logo_path = os.path.join(
        os.path.dirname(__file__),
        "../../frontend/public/nmims-logo1.jpeg"
    )
    if os.path.exists(logo_path):
        try:
            logo = Image(logo_path, width=1.2*inch, height=1.2*inch)
            logo_table = Table([[logo]], colWidths=[7.5*inch])
            logo_table.setStyle(TableStyle([
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ]))
            elements.append(logo_table)
            elements.append(Spacer(1, 0.15*inch))
        except Exception as e:
            logging.warning(f"Logo error: {e}")
    
    # Header with reference and date
    ref_number = f"F-SBM-NM-M/EV-{request_id[:8].upper()}"
    date_formatted = now.strftime('%d %B, %Y')
    
    header_data = [
        [Paragraph(ref_number, reference_style), "", Paragraph(date_formatted, date_style)]
    ]
    header_table = Table(header_data, colWidths=[2.5*inch, 2.5*inch, 2.5*inch])
    header_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (0, 0), 'LEFT'),
        ('ALIGN', (2, 0), (2, 0), 'RIGHT'),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ]))
    elements.append(header_table)
    elements.append(Spacer(1, 0.2*inch))
    
    # Title
    elements.append(Paragraph("VERIFICATION APPLICATION - REJECTED", title_style))
    elements.append(Spacer(1, 0.2*inch))
    
    # Greeting
    candidate_name = f"{req['first_name']} {req['last_name']}"
    greeting = Paragraph(f"Dear {candidate_name},", body_style)
    elements.append(greeting)
    elements.append(Spacer(1, 0.1*inch))
    
    # Body text
    body_text = Paragraph(
        "Your education verification application has been reviewed and unfortunately has been <b>REJECTED</b>. "
        "The reason for rejection is detailed below:",
        body_style
    )
    elements.append(body_text)
    elements.append(Spacer(1, 0.15*inch))
    
    # Rejection reason - highlighted box
    reason_style = ParagraphStyle(
        'ReasonText',
        parent=styles['Normal'],
        fontSize=10,
        textColor=HexColor('#8B0000'),
        alignment=TA_JUSTIFY,
        fontName='Helvetica-Bold',
        spaceAfter=10,
    )
    
    reason_data = [
        [Paragraph(f"<b>Reason for Rejection:</b><br/>{rejection_reason}", reason_style)]
    ]
    reason_table = Table(reason_data, colWidths=[7.0*inch])
    reason_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), HexColor('#ffebee')),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (-1, -1), 10),
        ('RIGHTPADDING', (0, 0), (-1, -1), 10),
        ('TOPPADDING', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
        ('BORDER', (0, 0), (-1, -1), 2, HexColor('#f44336')),
    ]))
    elements.append(reason_table)
    elements.append(Spacer(1, 0.2*inch))
    
    # Resubmission info
    resubmit_text = Paragraph(
        "You may resubmit your application with the correct and complete documents. "
        "Please ensure all required documents are attached before resubmitting.",
        body_style
    )
    elements.append(resubmit_text)
    elements.append(Spacer(1, 0.1*inch))
    
    # Closing
    closing = Paragraph("For any clarifications, please contact the Admissions Office.", body_style)
    elements.append(closing)
    elements.append(Spacer(1, 0.3*inch))
    
    # Signature section
    signature_data = [
        ['', '', ''],
        ['', '', Paragraph('_' * 30, header_style)],
        ['', '', Paragraph('Controller of Examinations', header_style)],
    ]
    sig_table = Table(signature_data, colWidths=[2.0*inch, 2.5*inch, 2.5*inch])
    sig_table.setStyle(TableStyle([
        ('ALIGN', (2, 0), (2, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ]))
    elements.append(sig_table)
    elements.append(Spacer(1, 0.3*inch))
    
    # Footer
    footer_lines = [
        "SVKM's",
        "Narsee Monjee Institute of Management Studies",
        "Deemed-to-be University",
        "Mumbai – 400 056, India",
        "Tel: (91-22) 42355555 / 26144577 | Fax: (91-22) 26114512 | Email: enquiry@nmims.edu | Web: www.nmims.edu",
    ]
    
    for line in footer_lines:
        elements.append(Paragraph(line, footer_style))
    
    # Build PDF
    doc.build(elements)
    pdf_buffer.seek(0)
    
    # Write to file
    file_content = pdf_buffer.getvalue()
    with open(doc_path, 'wb') as f:
        f.write(file_content)
    
    return doc_path, len(file_content)


@router.patch("/verification-requests/{request_id}/reject")
def reject_verification(
    request_id: str,
    data: RejectRequest,
    admin=Depends(get_current_admin),
    conn=Depends(get_db),
):
    """Reject a verification request with reason and generate rejection PDF."""
    now = datetime.now(timezone.utc)
    req = execute_query(conn, "SELECT * FROM verification_requests WHERE id = %s", (request_id,), fetch_one=True)
    if not req:
        raise HTTPException(status_code=404, detail="Request not found")

    try:
        # Generate rejection PDF document
        doc_path, file_size = _generate_rejection_pdf(request_id, req, data.rejection_reason, now)
        doc_name = f"rejection_{request_id}.pdf"

        # Insert attachment
        execute_query(
            conn,
            """INSERT INTO attachments (verification_id, file_category, original_name, stored_name, mime_type, file_size, file_path, uploaded_by_type, uploaded_by_id)
               VALUES (%s, 'rejection_document', %s, %s, 'application/pdf', %s, %s, 'admin', %s)""",
            (request_id, doc_name, doc_name, file_size, f"rejection_documents/{doc_name}", str(admin["id"])),
        )

        # Update status
        execute_query(
            conn,
            """UPDATE verification_requests
               SET status = 'REJECTED', application_status = 'Rejected',
                   rejection_reason = %s, verified_by = %s, verification_date = %s, updated_at = %s
               WHERE id = %s""",
            (data.rejection_reason, str(admin["id"]), now, now, request_id),
        )
        # Send rejection email with resubmit link (no new payment needed)
        send_rejection_email(
            req.get("receiver_email") or "",
            f"{req['first_name']} {req['last_name']}",
            data.rejection_reason,
            tracking_number=req.get("tracking_number") or "",
        )
        conn.commit()
    except HTTPException:
        conn.rollback()
        raise
    except Exception as e:
        conn.rollback()
        # Full detail goes to the server log; the client gets a generic message
        # so database/filesystem internals are never echoed back.
        logger.exception("Rejection operation failed for request_id=%s", request_id)
        raise HTTPException(status_code=500, detail="Rejection operation failed. Please try again or contact support.")

    req = execute_query(conn, "SELECT * FROM verification_requests WHERE id = %s", (request_id,), fetch_one=True)
    return _build_request_out(conn, req)


@router.patch("/verification-requests/{request_id}/forward")
def forward_for_review(
    request_id: str,
    data: ForwardRequest,
    admin=Depends(get_current_admin),
    conn=Depends(get_db),
):
    """Forward verification request to another admin for review."""
    now = datetime.now(timezone.utc)
    req = execute_query(conn, "SELECT * FROM verification_requests WHERE id = %s", (request_id,), fetch_one=True)
    if not req:
        raise HTTPException(status_code=404, detail="Request not found")

    # data.emails can be admin IDs (UUIDs) or email addresses
    # If they look like UUIDs, resolve the first one as admin_id
    admin_id_to_forward = None
    email_list = data.emails
    if not email_list:
        raise HTTPException(status_code=400, detail="At least one reviewer is required")
    if len(email_list) > _MAX_FORWARD_RECIPIENTS:
        raise HTTPException(
            status_code=400,
            detail=f"At most {_MAX_FORWARD_RECIPIENTS} reviewers can be notified at once",
        )

    if email_list and len(email_list) == 1:
        # Check if it's a UUID (admin ID)
        try:
            import uuid as _uuid
            _uuid.UUID(email_list[0])
            admin_id_to_forward = email_list[0]
            # Get admin email for notification
            target_admin = execute_query(conn, "SELECT email, full_name FROM admin_users WHERE id = %s", (admin_id_to_forward,), fetch_one=True)
            if target_admin and target_admin.get("email"):
                email_list = [target_admin["email"]]
        except ValueError:
            # Not a UUID — try to resolve email to an admin ID
            target_admin = execute_query(
                conn,
                "SELECT id FROM admin_users WHERE LOWER(email) = LOWER(%s) AND is_active = TRUE",
                (email_list[0],),
                fetch_one=True,
            )
            if target_admin:
                admin_id_to_forward = str(target_admin["id"])

    # Whatever survived UUID resolution must be a real address: it is used as an
    # SMTP recipient and stored in forwarded_to, which authorises reviewer access.
    email_list = [validate_email_address(e, "reviewer email") for e in email_list]

    execute_query(
        conn,
        """UPDATE verification_requests
           SET status = 'IN_PROCESS', application_status = 'In Review',
               forwarded_to = %s, forwarded_to_admin_id = %s, forwarded_date = %s,
               forward_reason = %s, updated_at = %s
           WHERE id = %s""",
        (email_list, admin_id_to_forward, now, data.remark, now, request_id),
    )
    conn.commit()

    # Generate a unique proof-of-possession token per reviewer email and store it.
    # Only the person who actually received the forwarding email will know this token.
    token_map: dict = {}
    for email in email_list:
        fwd_token = secrets.token_urlsafe(32)
        execute_query(
            conn,
            """INSERT INTO forward_tokens (token, verification_id, email, created_at, expires_at)
               VALUES (%s, %s, %s, %s, %s)
               ON CONFLICT DO NOTHING""",
            (fwd_token, request_id, email.lower(), now, now + timedelta(days=_FORWARD_TOKEN_TTL_DAYS)),
        )
        token_map[email] = fwd_token
    conn.commit()

    send_forward_email(
        email_list,
        f"{req['first_name']} {req['last_name']}",
        req.get("tracking_number") or request_id,
        admin.get("full_name") or admin.get("username"),
        token_map=token_map,
        remark=data.remark,
    )

    req = execute_query(conn, "SELECT * FROM verification_requests WHERE id = %s", (request_id,), fetch_one=True)
    return _build_request_out(conn, req)


@router.get("/forwarded-requests")
def get_forwarded_requests(admin=Depends(get_current_admin), conn=Depends(get_db)):
    """Get all forwarded requests visible to this admin.

    Shows every request that has been forwarded (forwarded_date IS NOT NULL),
    so the admin who did the forwarding can monitor status and reviewer comments.
    """
    rows = execute_query(
        conn,
        """SELECT * FROM verification_requests
           WHERE forwarded_date IS NOT NULL
             AND forwarded_to IS NOT NULL
             AND array_length(forwarded_to, 1) > 0
           ORDER BY forwarded_date DESC""",
        fetch_all=True,
    )
    return {"requests": [_build_request_out(conn, r) for r in (rows or [])]}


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

    # Same validation as the approve endpoint: extension allowlist, streaming
    # size cap, and a server-determined MIME type (never the client's header).
    ext = validated_extension(document.filename, _ALLOWED_ADMIN_DOC_EXTENSIONS)
    contents = read_upload_limited(document)
    stored_name = f"{uuid.uuid4().hex}{ext}"
    doc_dir = os.path.join(UPLOAD_DIR, "approved_documents")
    os.makedirs(doc_dir, exist_ok=True)
    file_path = os.path.join(doc_dir, stored_name)

    with open(file_path, "wb") as f:
        f.write(contents)

    execute_query(
        conn,
        """INSERT INTO attachments (verification_id, file_category, original_name, stored_name, mime_type, file_size, file_path, uploaded_by_type, uploaded_by_id)
           VALUES (%s, 'approved_document', %s, %s, %s, %s, %s, 'admin', %s)""",
        (request_id, sanitize_download_filename(document.filename, "document"), stored_name,
         safe_mime_for(ext),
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
        tracking_number=req.get("tracking_number") or "",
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
    where = ["vr.status NOT IN ('PENDING_PAYMENT', 'DRAFT')"]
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
            COUNT(*) FILTER (WHERE vr.status = 'PAYMENT_APPROVED') as total_pending,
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
            "gqApplicationCode": pay.get("gq_application_code", "") if pay else "",
            "gqReferenceId": pay.get("gq_reference_id", "") if pay else "",
            "gqBankReferenceId": pay.get("gq_bank_reference_id", "") if pay else "",
            "invoiceNumber": pay.get("invoice_number", "") if pay else "",
            "gqPaymentMethod": pay.get("gq_payment_method", "") if pay else "",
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

    def _csv_safe(value) -> str:
        """Prevent CSV/formula injection by prefixing formula-trigger chars with a tab."""
        s = str(value) if value is not None else ""
        return ("\t" + s) if s and s[0] in ("=", "+", "-", "@") else s

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Date", "First Name", "Last Name", "SAP/Reg No", "School", "Campus",
        "Programme", "Year of Passing", "CGPA", "Request Type",
        "Amount Payable", "Status", "Application Status",
        "GQ Application Code", "GQ Reference ID", "Invoice Number",
        "GQ Bank Reference", "Transaction ID", "Payment Method",
    ])

    for r in (rows or []):
        pay = execute_query(
            conn,
            "SELECT * FROM payments WHERE verification_id = %s ORDER BY created_at DESC LIMIT 1",
            (str(r["id"]),),
            fetch_one=True,
        )
        writer.writerow([
            str(r["created_at"])[:10] if r["created_at"] else "",
            _csv_safe(r["first_name"]), _csv_safe(r["last_name"]), _csv_safe(r["student_number"]),
            _csv_safe(r.get("school_name") or ""), _csv_safe(r.get("campus_name") or ""),
            _csv_safe(r.get("programme_name") or ""), _csv_safe(r.get("year_of_passing") or ""),
            _csv_safe(r.get("cgpa") or ""), _csv_safe(r["request_type"]),
            float(r["amount_payable"]), r["status"], r["application_status"],
            _csv_safe(pay.get("gq_application_code", "") if pay else ""),
            _csv_safe(pay.get("gq_reference_id", "") if pay else ""),
            _csv_safe(pay.get("invoice_number", "") if pay else ""),
            _csv_safe(pay.get("gq_bank_reference_id", "") if pay else ""),
            _csv_safe(pay.get("transaction_id", "") if pay else ""),
            _csv_safe(pay.get("gq_payment_method", "") if pay else ""),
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
    """List agency registrations with request counts.

    Identity documents (PAN, GST), phone numbers and the website are not
    part of the list — no column shows them. The detail view, fetched when
    an admin opens a single agency, carries the full record.
    """
    rows = execute_query(
        conn,
        """SELECT a.*,
            COUNT(vr.id) FILTER (WHERE vr.status NOT IN ('PENDING_PAYMENT', 'DRAFT')) AS total_requests,
            COUNT(vr.id) FILTER (WHERE vr.status = 'COMPLETED') AS approved_requests
        FROM agencies a
        LEFT JOIN verification_requests vr ON vr.agency_id = a.id
        GROUP BY a.id
        ORDER BY a.created_at DESC""",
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
                "registrationStatus": r["registration_status"],
                "isActive": r["is_active"],
                "feeExempt": bool(r.get("fee_exempt")),
                "createdAt": str(r["created_at"]) if r["created_at"] else None,
                "totalRequests": r["total_requests"],
                "approvedRequests": r["approved_requests"],
            }
            for r in (rows or [])
        ]
    }


def _get_agency_for_decision(conn, agency_id: str):
    """Fetch the fields an approve/reject decision needs, or 404."""
    agency = execute_query(
        conn,
        """SELECT id, legal_name, contact_first_name, contact_last_name, contact_email, registration_status
           FROM agencies WHERE id = %s""",
        (agency_id,),
        fetch_one=True,
    )
    if not agency:
        raise HTTPException(status_code=404, detail="Agency not found")
    return agency


@router.patch("/agencies/{agency_id}/approve")
def approve_agency(agency_id: str, admin=Depends(get_current_admin), conn=Depends(get_db)):
    """Approve an agency registration and email the agency."""
    agency = _get_agency_for_decision(conn, agency_id)
    now = datetime.now(timezone.utc)
    execute_query(
        conn,
        """UPDATE agencies SET registration_status = 'Approved', is_active = TRUE,
           approved_by = %s, approval_date = %s, updated_at = %s WHERE id = %s""",
        (str(admin["id"]), now, now, agency_id),
    )
    conn.commit()
    # Re-approving an already approved agency does not email it again.
    if agency["registration_status"] != "Approved":
        send_agency_approval_email(
            agency["contact_email"],
            f"{agency['contact_first_name']} {agency['contact_last_name']}",
            agency["legal_name"],
        )
    return {"message": "Agency approved successfully"}


@router.patch("/agencies/{agency_id}/reject")
def reject_agency(agency_id: str, data: AgencyReject, admin=Depends(get_current_admin), conn=Depends(get_db)):
    """Reject an agency registration with remarks and email the agency."""
    agency = _get_agency_for_decision(conn, agency_id)
    now = datetime.now(timezone.utc)
    execute_query(
        conn,
        """UPDATE agencies SET registration_status = 'Rejected', is_active = FALSE,
           approved_by = %s, approval_date = %s, rejection_remarks = %s, updated_at = %s WHERE id = %s""",
        (str(admin["id"]), now, data.remarks, now, agency_id),
    )
    conn.commit()
    # Remarks may be revised on a repeat rejection, so the email is always sent.
    send_agency_rejection_email(
        agency["contact_email"],
        f"{agency['contact_first_name']} {agency['contact_last_name']}",
        agency["legal_name"],
        data.remarks,
    )
    return {"message": "Agency rejected", "remarks": data.remarks}


@router.delete("/agencies/{agency_id}")
def delete_agency(agency_id: str, admin=Depends(get_current_admin), conn=Depends(get_db)):
    """Delete an agency and all their verification requests. Super admin only."""
    _require_super_admin(admin)
    agency = execute_query(conn, "SELECT id FROM agencies WHERE id = %s", (agency_id,), fetch_one=True)
    if not agency:
        raise HTTPException(status_code=404, detail="Agency not found")
    execute_query(conn, "DELETE FROM verification_requests WHERE agency_id = %s", (agency_id,))
    execute_query(conn, "DELETE FROM agencies WHERE id = %s", (agency_id,))
    conn.commit()
    return {"message": "Agency deleted successfully"}


@router.get("/agencies/{agency_id}")
def get_agency_detail(agency_id: str, admin=Depends(get_current_admin), conn=Depends(get_db)):
    """Get full agency details including ID proof attachment."""
    agency = execute_query(conn, "SELECT * FROM agencies WHERE id = %s", (agency_id,), fetch_one=True)
    if not agency:
        raise HTTPException(status_code=404, detail="Agency not found")

    # Get ID proof attachment
    id_proof = execute_query(
        conn,
        "SELECT * FROM attachments WHERE agency_id = %s AND file_category = 'id_proof' ORDER BY created_at DESC LIMIT 1",
        (agency_id,),
        fetch_one=True,
    )

    # Get verification request stats for this agency
    stats = execute_query(
        conn,
        """SELECT
            COUNT(*) FILTER (WHERE status NOT IN ('PENDING_PAYMENT', 'DRAFT')) AS total_requests,
            COUNT(*) FILTER (WHERE status = 'COMPLETED') AS approved,
            COUNT(*) FILTER (WHERE status = 'REJECTED') AS rejected,
            COUNT(*) FILTER (WHERE status = 'IN_PROCESS') AS in_process,
            COUNT(*) FILTER (WHERE status = 'PAYMENT_APPROVED') AS pending_review
        FROM verification_requests WHERE agency_id = %s""",
        (agency_id,),
        fetch_one=True,
    )

    return {
        "id": str(agency["id"]),
        "legalName": agency["legal_name"],
        "agencyType": agency["agency_type"],
        "yearOfEstablishment": agency.get("year_of_establishment"),
        "registrationLicenseNumber": agency.get("registration_license_number"),
        "countryOfRegistration": agency.get("country_of_registration"),
        "registeredAddress": agency.get("registered_address"),
        "operationalAddress": agency.get("operational_address"),
        "websiteUrl": agency.get("website_url"),
        "gstNumber": agency.get("gst_number"),
        "panNumber": agency.get("pan_number"),
        "contactFirstName": agency["contact_first_name"],
        "contactLastName": agency["contact_last_name"],
        "contactDesignation": agency.get("contact_designation"),
        "contactEmail": agency["contact_email"],
        "contactMobile": agency["contact_mobile"],
        "contactAlternatePhone": agency.get("contact_alternate_phone"),
        "registrationStatus": agency["registration_status"],
        "isActive": agency["is_active"],
        "feeExempt": bool(agency.get("fee_exempt")),
        "feeExemptReason": agency.get("fee_exempt_reason"),
        "feeExemptGrantedAt": str(agency["fee_exempt_granted_at"]) if agency.get("fee_exempt_granted_at") else None,
        "rejectionRemarks": agency.get("rejection_remarks"),
        "createdAt": str(agency["created_at"]) if agency.get("created_at") else None,
        "idProof": {
            "id": str(id_proof["id"]),
            "originalName": id_proof["original_name"],
            "mimeType": id_proof["mime_type"],
            "fileSize": id_proof["file_size"],
        } if id_proof else None,
        "requestStats": {
            "totalRequests": stats["total_requests"] if stats else 0,
            "approved": stats["approved"] if stats else 0,
            "rejected": stats["rejected"] if stats else 0,
            "inProcess": stats["in_process"] if stats else 0,
            "pendingReview": stats["pending_review"] if stats else 0,
        },
    }


@router.get("/agencies/{agency_id}/id-proof/{attachment_id}")
def get_agency_id_proof(
    agency_id: str,
    attachment_id: str,
    admin=Depends(get_current_admin),
    conn=Depends(get_db),
):
    """Serve an agency's ID proof attachment file. Admin-only."""
    attachment = execute_query(
        conn,
        "SELECT * FROM attachments WHERE id = %s AND agency_id = %s AND file_category = 'id_proof'",
        (attachment_id, agency_id),
        fetch_one=True,
    )
    if not attachment:
        raise HTTPException(status_code=404, detail="Attachment not found")

    file_path = resolve_upload_path(UPLOAD_DIR, attachment["file_path"])
    if not os.path.isfile(file_path):
        raise HTTPException(status_code=404, detail="File not found on disk")

    def _iter_file():
        with open(file_path, "rb") as f:
            while chunk := f.read(8192):
                yield chunk

    # Content type is derived from the stored file's own extension, never from
    # the uploader's header. safe_mime_for() maps only the allowlisted document
    # types, so a legacy .svg/.html id proof still comes back as
    # application/octet-stream and can never render as markup.
    ext = os.path.splitext(attachment.get("stored_name") or attachment["file_path"])[1]
    # Disposition stays "attachment": the portal previews the file by fetching
    # the bytes and rendering them itself, so nothing is ever served as a
    # top-level document the browser would navigate to and execute.
    return StreamingResponse(
        _iter_file(),
        media_type=safe_mime_for(ext),
        headers={
            # The stored name came from a client-supplied multipart filename;
            # sanitize before it goes back out in a response header.
            "Content-Disposition": (
                f'attachment; filename="{sanitize_download_filename(attachment.get("original_name"), "id_proof")}"'
            ),
        },
    )


@router.patch("/agencies/{agency_id}/fee-exemption")
def set_agency_fee_exemption(
    agency_id: str,
    data: AgencyFeeExemption,
    admin=Depends(get_current_admin),
    conn=Depends(get_db),
):
    """Grant or revoke an agency's fee exemption. Super admin only.

    This is the sole source of the "Government" (zero-fee) request type. It is a
    deliberate, attributed grant precisely because the previous behaviour —
    inferring it from the agency_type the applicant typed on the public
    registration form — let anyone award themselves a permanent 100% waiver.
    """
    _require_super_admin(admin)

    agency = execute_query(
        conn, "SELECT id, legal_name, fee_exempt FROM agencies WHERE id = %s", (agency_id,), fetch_one=True
    )
    if not agency:
        raise HTTPException(status_code=404, detail="Agency not found")

    if data.fee_exempt and not (data.reason or "").strip():
        raise HTTPException(status_code=400, detail="A reason is required when granting a fee exemption")

    now = datetime.now(timezone.utc)
    execute_query(
        conn,
        """UPDATE agencies SET
             fee_exempt = %s,
             fee_exempt_reason = %s,
             fee_exempt_granted_by = %s,
             fee_exempt_granted_at = %s,
             updated_at = %s
           WHERE id = %s""",
        (data.fee_exempt, (data.reason or "").strip() or None,
         str(admin["id"]) if data.fee_exempt else None,
         now if data.fee_exempt else None, now, agency_id),
    )
    conn.commit()

    # Fee entitlement changes are exactly the kind of privileged action that
    # needs to be reconstructable from the logs later.
    logger.info(
        "Fee exemption %s for agency %s (%s) by admin %s (%s). Reason: %s",
        "GRANTED" if data.fee_exempt else "REVOKED",
        agency_id, agency["legal_name"], admin.get("username"), admin["id"],
        (data.reason or "").strip() or "-",
    )
    return {
        "message": "Fee exemption %s" % ("granted" if data.fee_exempt else "revoked"),
        "feeExempt": data.fee_exempt,
    }


@router.patch("/agencies/{agency_id}/update")
def update_agency(agency_id: str, data: Dict[str, Any] = Body(...), admin=Depends(get_current_admin), conn=Depends(get_db)):
    """Admin can modify agency details before approval."""
    agency = execute_query(conn, "SELECT id FROM agencies WHERE id = %s", (agency_id,), fetch_one=True)
    if not agency:
        raise HTTPException(status_code=404, detail="Agency not found")

    allowed_fields = {
        "legal_name", "agency_type", "year_of_establishment", "registration_license_number",
        "country_of_registration", "registered_address", "operational_address", "website_url",
        "gst_number", "pan_number", "contact_first_name", "contact_last_name",
        "contact_designation", "contact_email", "contact_mobile", "contact_alternate_phone",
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
    params.append(agency_id)

    execute_query(
        conn,
        f"UPDATE agencies SET {', '.join(updates)} WHERE id = %s",
        params,
    )
    conn.commit()
    return {"message": "Agency updated successfully"}


# ============================================================
# ADMIN USER MANAGEMENT
# ============================================================

@router.get("/admins")
def list_admins(admin=Depends(get_current_admin), conn=Depends(get_db)):
    """List all admin users. Restricted to super_admin only."""
    _require_super_admin(admin)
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
                # Lets the UI hide "delete" on your own row without the
                # client needing to know its own account id.
                "isSelf": str(r["id"]) == str(admin["id"]),
                "isActive": r["is_active"],
                "createdAt": str(r["created_at"]) if r["created_at"] else None,
            }
            for r in (rows or [])
        ]
    }


@router.post("/admins")
def create_admin(data: AdminCreate, admin=Depends(get_current_admin), conn=Depends(get_db)):
    """Create a new admin user. Only super_admin can create admins."""
    _require_super_admin(admin)

    # Role is client-supplied; restrict it to the two roles the app implements
    # so a typo (or a crafted value) cannot mint an account with an unknown role.
    if data.role not in _ALLOWED_ADMIN_ROLES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid role. Allowed: {', '.join(sorted(_ALLOWED_ADMIN_ROLES))}",
        )
    validate_password(data.password)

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
    _require_super_admin(admin)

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
    """Delete a student user and their verification requests. Super admin only."""
    _require_super_admin(admin)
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

    if "status" in data and data["status"] not in _ALLOWED_REQUEST_STATUSES:
        raise HTTPException(status_code=400, detail="Invalid status value")
    if "application_status" in data and data["application_status"] not in _ALLOWED_APPLICATION_STATUSES:
        raise HTTPException(status_code=400, detail="Invalid application_status value")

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


# ============================================================
# ANALYTICS & DASHBOARD METRICS
# ============================================================

@router.get("/analytics/dashboard")
def get_dashboard_analytics(
    from_date: Optional[str] = Query(None),
    to_date: Optional[str] = Query(None),
    admin=Depends(get_current_admin),
    conn=Depends(get_db),
):
    """Dashboard analytics with optional date range filter."""
    date_clause = "AND vr.status NOT IN ('PENDING_PAYMENT', 'DRAFT')"
    params: list = []
    if from_date:
        date_clause += " AND vr.created_at >= %s"
        params.append(from_date)
    if to_date:
        date_clause += " AND vr.created_at <= %s::date + interval '1 day'"
        params.append(to_date)

    kpi = execute_query(
        conn,
        f"""SELECT
            COUNT(*) AS total_requests,
            COUNT(*) FILTER (WHERE vr.status = 'PAYMENT_APPROVED') AS pending_requests,
            COUNT(*) FILTER (WHERE vr.status = 'COMPLETED') AS approved_requests,
            COUNT(*) FILTER (WHERE vr.status = 'REJECTED') AS rejected_requests,
            COUNT(*) FILTER (WHERE vr.status = 'IN_PROCESS') AS in_process_requests,
            COALESCE(SUM(vr.amount_payable) FILTER (WHERE vr.status NOT IN ('PENDING_PAYMENT', 'DRAFT')), 0) AS total_revenue
        FROM verification_requests vr
        WHERE 1=1 {date_clause}""",
        tuple(params),
        fetch_one=True,
    )

    status_dist = execute_query(
        conn,
        f"""SELECT vr.status, COUNT(*) AS count
        FROM verification_requests vr
        WHERE 1=1 {date_clause}
        GROUP BY vr.status ORDER BY count DESC""",
        tuple(params),
        fetch_all=True,
    )

    trend_clause = "AND vr.status NOT IN ('PENDING_PAYMENT', 'DRAFT')"
    trend_params: list = []
    if from_date and to_date:
        trend_clause += " AND vr.created_at >= %s AND vr.created_at <= %s::date + interval '1 day'"
        trend_params = [from_date, to_date]
    else:
        trend_clause += " AND vr.created_at >= CURRENT_DATE - interval '30 days'"

    daily_trend = execute_query(
        conn,
        f"""SELECT DATE(vr.created_at) AS date, COUNT(*) AS count
        FROM verification_requests vr
        WHERE 1=1 {trend_clause}
        GROUP BY DATE(vr.created_at) ORDER BY date""",
        tuple(trend_params),
        fetch_all=True,
    )

    return {
        "kpi": {
            "totalRequests": kpi["total_requests"] if kpi else 0,
            "pendingRequests": kpi["pending_requests"] if kpi else 0,
            "approvedRequests": kpi["approved_requests"] if kpi else 0,
            "rejectedRequests": kpi["rejected_requests"] if kpi else 0,
            "inProcessRequests": kpi["in_process_requests"] if kpi else 0,
            "totalRevenue": float(kpi["total_revenue"]) if kpi else 0,
        },
        "statusDistribution": [
            {"status": r["status"], "count": r["count"]}
            for r in (status_dist or [])
        ],
        "dailyTrend": [
            {"date": str(r["date"]), "count": r["count"]}
            for r in (daily_trend or [])
        ],
    }


@router.get("/analytics/pending-by-days")
def get_pending_by_days(admin=Depends(get_current_admin), conn=Depends(get_db)):
    """Pending requests bucketed by age (discrete, not cumulative)."""
    buckets = execute_query(
        conn,
        """SELECT
            COUNT(*) FILTER (WHERE created_at >= CURRENT_DATE - interval '7 days') AS last_7,
            COUNT(*) FILTER (WHERE created_at >= CURRENT_DATE - interval '14 days'
                             AND created_at < CURRENT_DATE - interval '7 days') AS days_8_14,
            COUNT(*) FILTER (WHERE created_at >= CURRENT_DATE - interval '30 days'
                             AND created_at < CURRENT_DATE - interval '14 days') AS days_15_30,
            COUNT(*) FILTER (WHERE created_at < CURRENT_DATE - interval '30 days') AS older_30
        FROM verification_requests
        WHERE status IN ('PAYMENT_APPROVED', 'IN_PROCESS')""",
        fetch_one=True,
    )
    return {
        "last7Days": buckets["last_7"] if buckets else 0,
        "days8to14": buckets["days_8_14"] if buckets else 0,
        "days15to30": buckets["days_15_30"] if buckets else 0,
        "olderThan30": buckets["older_30"] if buckets else 0,
    }
