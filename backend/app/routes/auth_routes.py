"""Authentication routes."""
import uuid as _uuid
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException, status, Request, Response, Form, UploadFile, File
from pydantic import BaseModel, EmailStr
from typing import Optional
import bcrypt as _bcrypt
import secrets as _secrets

class _BcryptHelper:
    @staticmethod
    def hash(password: str) -> str:
        return _bcrypt.hashpw(password.encode("utf-8"), _bcrypt.gensalt()).decode("utf-8")
    @staticmethod
    def verify(password: str, hashed: str) -> bool:
        return _bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))

bcrypt = _BcryptHelper()
from app.database import get_db, execute_query
from app.auth import (
    assert_token_fresh, assert_token_not_revoked, create_access_token, decode_token,
    get_current_admin, get_current_agency, get_current_user, revoke_token,
)
from app.models.schemas import UserSignup, UserLogin, AdminLogin, AgencyRegister, AgencyLogin, TokenResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.config import MAX_FILE_SIZE, JWT_EXPIRATION_HOURS, IS_DEV

from app.rate_limit import limiter
from app.security import (
    ALLOWED_ID_PROOF_EXTENSIONS,
    read_upload_limited,
    safe_mime_for,
    validate_email_address,
    validate_password,
    validated_extension,
)

# agency_type is descriptive metadata only — it carries no entitlement (fee
# exemption lives on agencies.fee_exempt, which only a super admin can set).
# It is still constrained so the field cannot be used to smuggle arbitrary text
# into admin screens or to imply a status the account does not have.
# Must stay in step with `agencyTypes` in
# frontend/src/pages/ThirdPartyRegisterPage.tsx.
ALLOWED_AGENCY_TYPES = {
    "Background Verification Company",
    "Recruitment Agency",
    "HR Consulting Firm",
    "Government Body",
    "Educational Institution",
    "Corporate Employer",
    "Legal / Compliance Firm",
    "Other",
}

router = APIRouter(prefix="/api/auth", tags=["auth"])
security = HTTPBearer(auto_error=False)


def _set_auth_cookie(response: Response, token: str) -> None:
    """Set the httpOnly auth_token cookie on the response."""
    response.set_cookie(
        key="auth_token",
        value=token,
        httponly=True,
        samesite="lax",
        secure=not IS_DEV,  # HTTPS-only in production
        max_age=JWT_EXPIRATION_HOURS * 3600,
        path="/",
    )


@router.post("/signup")
@limiter.limit("10/minute")
def signup(request: Request, response: Response, data: UserSignup, conn=Depends(get_db)):
    """Register a new student user."""
    validate_password(data.password)
    existing = execute_query(conn, "SELECT id FROM users WHERE email = %s", (data.email,), fetch_one=True)
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    password_hash = bcrypt.hash(data.password)
    # NOTE: email_verified is set TRUE without any verification step existing.
    # Nothing in the app reads this column, and nothing may start treating it as
    # proof of address ownership until a real confirmation flow is built — an
    # unverified address must never be used as an authorization factor.
    user = execute_query(
        conn,
        """INSERT INTO users (first_name, last_name, email, phone, password_hash, email_verified)
           VALUES (%s, %s, %s, %s, %s, TRUE) RETURNING id, first_name, last_name, email, phone, user_type""",
        (data.first_name, data.last_name, data.email, data.phone, password_hash),
        fetch_one=True,
    )
    conn.commit()

    token = create_access_token({"sub": str(user["id"]), "type": "student", "email": user["email"]})
    _set_auth_cookie(response, token)

    # The session travels only in the httpOnly cookie set above. The token is
    # deliberately NOT echoed in the body — a JS-readable copy would undermine
    # httpOnly. The SPA authenticates via the cookie and reads only "user".
    return {
        "user_type": "student",
        "user": {
            "id": str(user["id"]),
            "firstName": user["first_name"],
            "lastName": user["last_name"],
            "email": user["email"],
            "phone": user["phone"],
            "userType": "student",
        },
    }


@router.post("/login")
@limiter.limit("10/minute")
def login(request: Request, response: Response, data: UserLogin, conn=Depends(get_db)):
    """Student login."""
    user = execute_query(
        conn,
        "SELECT * FROM users WHERE email = %s AND is_active = TRUE",
        (data.email,),
        fetch_one=True,
    )
    if not user or not bcrypt.verify(data.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    token = create_access_token({"sub": str(user["id"]), "type": "student", "email": user["email"]})
    _set_auth_cookie(response, token)

    # The session travels only in the httpOnly cookie set above. The token is
    # deliberately NOT echoed in the body — a JS-readable copy would undermine
    # httpOnly. The SPA authenticates via the cookie and reads only "user".
    return {
        "user_type": "student",
        "user": {
            "id": str(user["id"]),
            "firstName": user["first_name"],
            "lastName": user["last_name"],
            "email": user["email"],
            "phone": user["phone"],
            "userType": "student",
        },
    }


@router.post("/admin/login")
@limiter.limit("5/minute")
def admin_login(request: Request, response: Response, data: AdminLogin, conn=Depends(get_db)):
    """Admin login."""
    admin = execute_query(
        conn,
        "SELECT * FROM admin_users WHERE username = %s AND is_active = TRUE",
        (data.username,),
        fetch_one=True,
    )
    if not admin or not bcrypt.verify(data.password, admin["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid username or password")

    token = create_access_token({"sub": str(admin["id"]), "type": "admin", "username": admin["username"]})
    _set_auth_cookie(response, token)

    # Session is in the httpOnly cookie only; token is not echoed in the body.
    return {
        "user_type": "admin",
        "user": {
            "id": str(admin["id"]),
            "username": admin["username"],
            "fullName": admin["full_name"],
            "email": admin["email"],
            "role": admin["role"],
            "userType": "admin",
        },
    }


@router.post("/agency/register")
@limiter.limit("5/minute")
def agency_register(
    request: Request,
    legal_name: str = Form(...),
    contact_first_name: str = Form(...),
    contact_last_name: str = Form(...),
    contact_email: str = Form(...),
    contact_mobile: str = Form(...),
    password: str = Form(...),
    agency_type: Optional[str] = Form(None),
    year_of_establishment: Optional[int] = Form(None),
    registration_license_number: Optional[str] = Form(None),
    country_of_registration: Optional[str] = Form("India"),
    registered_address: Optional[str] = Form(None),
    operational_address: Optional[str] = Form(None),
    website_url: Optional[str] = Form(None),
    gst_number: Optional[str] = Form(None),
    pan_number: Optional[str] = Form(None),
    contact_designation: Optional[str] = Form(None),
    contact_alternate_phone: Optional[str] = Form(None),
    id_proof: UploadFile = File(...),
    conn=Depends(get_db),
):
    """Register a new third-party agency. ID proof upload is mandatory."""
    # contact_email is an SMTP recipient and a login identifier; validating it
    # here keeps CR/LF out of outbound mail headers and out of the credential.
    contact_email = validate_email_address(contact_email, "contact email")
    validate_password(password)
    if agency_type and agency_type not in ALLOWED_AGENCY_TYPES:
        raise HTTPException(
            status_code=400,
            detail="Invalid agency type. Allowed: " + ", ".join(sorted(ALLOWED_AGENCY_TYPES)),
        )
    # Validate and buffer the mandatory ID proof up front: nothing is written
    # until every precondition has passed.
    import os, uuid as _uuid
    from app.config import UPLOAD_DIR
    ext = validated_extension(id_proof.filename, ALLOWED_ID_PROOF_EXTENSIONS)
    contents = read_upload_limited(id_proof)
    existing = execute_query(conn, "SELECT id FROM agencies WHERE contact_email = %s", (contact_email,), fetch_one=True)
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    password_hash = bcrypt.hash(password)
    agency = execute_query(
        conn,
        """INSERT INTO agencies (
               legal_name, agency_type, year_of_establishment, registration_license_number,
               country_of_registration, registered_address, operational_address, website_url,
               gst_number, pan_number, contact_first_name, contact_last_name,
               contact_designation, contact_email, contact_mobile, contact_alternate_phone,
               password_hash, email_verified, registration_status, is_active
           ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,TRUE,'Pending',FALSE)
           RETURNING id, legal_name, contact_email, contact_first_name, contact_last_name, registration_status""",
        (
            legal_name, agency_type, year_of_establishment,
            registration_license_number, country_of_registration,
            registered_address, operational_address, website_url,
            gst_number, pan_number, contact_first_name,
            contact_last_name, contact_designation, contact_email,
            contact_mobile, contact_alternate_phone, password_hash,
        ),
        fetch_one=True,
    )

    # Persist the already-validated ID proof.
    stored_name = f"{_uuid.uuid4().hex}{ext}"
    doc_dir = os.path.join(UPLOAD_DIR, "id_proofs")
    os.makedirs(doc_dir, exist_ok=True)
    file_path = os.path.join(doc_dir, stored_name)
    with open(file_path, "wb") as f:
        f.write(contents)
    # Store a safe MIME type derived from the validated extension, not from the client-supplied header
    safe_mime = safe_mime_for(ext)
    execute_query(
        conn,
        """INSERT INTO attachments (agency_id, file_category, original_name, stored_name, mime_type, file_size, file_path, uploaded_by_type)
           VALUES (%s, 'id_proof', %s, %s, %s, %s, %s, 'agency')""",
        (str(agency["id"]), id_proof.filename, stored_name,
         safe_mime,
         len(contents), f"id_proofs/{stored_name}"),
    )

    conn.commit()

    return {
        "message": "Registration submitted. Please wait for admin approval before logging in.",
        "agency": {
            "id": str(agency["id"]),
            "legalName": agency["legal_name"],
            "contactEmail": agency["contact_email"],
            "registrationStatus": agency["registration_status"],
        },
    }


@router.post("/agency/login")
@limiter.limit("10/minute")
def agency_login(request: Request, response: Response, data: AgencyLogin, conn=Depends(get_db)):
    """Agency login - only works if admin has approved."""
    agency = execute_query(
        conn,
        "SELECT * FROM agencies WHERE contact_email = %s",
        (data.email,),
        fetch_one=True,
    )
    if not agency:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not bcrypt.verify(data.password, agency["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if agency["registration_status"] != "Approved":
        raise HTTPException(
            status_code=403,
            detail=f"Your registration is {agency['registration_status']}. Please wait for admin approval.",
        )
    if not agency["is_active"]:
        raise HTTPException(status_code=403, detail="Your account is deactivated.")

    token = create_access_token({
        "sub": str(agency["id"]),
        "type": "agency",
        "email": agency["contact_email"],
    })
    _set_auth_cookie(response, token)

    # Session is in the httpOnly cookie only; token is not echoed in the body.
    return {
        "user_type": "agency",
        "user": {
            "id": str(agency["id"]),
            "legalName": agency["legal_name"],
            "agencyType": agency.get("agency_type"),
            "contactFirstName": agency["contact_first_name"],
            "contactLastName": agency["contact_last_name"],
            "contactEmail": agency["contact_email"],
            "userType": "agency",
            "companyName": agency["legal_name"],
        },
    }


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    conn=Depends(get_db),
):
    """End the session: revoke the token server-side and clear the cookie.

    Clearing the cookie alone only disarms this browser. A token captured
    elsewhere — a shared machine, a proxy log, a copied Authorization header —
    would otherwise stay valid for the rest of its 24-hour lifetime.
    """
    token = credentials.credentials if credentials else request.cookies.get("auth_token")
    if token:
        try:
            revoke_token(conn, decode_token(token))
            conn.commit()
        except HTTPException:
            # Already invalid or expired: nothing to revoke, still clear the cookie.
            pass
    # Attributes must match the ones used when setting the cookie, otherwise
    # some browsers keep the original cookie and the session never ends.
    response.delete_cookie(
        key="auth_token",
        path="/",
        samesite="lax",
        httponly=True,
        secure=not IS_DEV,
    )
    return {"message": "Logged out"}


@router.get("/me")
def get_me(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    conn=Depends(get_db),
):
    """Get current user profile based on token type."""
    token = credentials.credentials if credentials else request.cookies.get("auth_token")
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    payload = decode_token(token)
    user_type = payload.get("type")
    uid = payload.get("sub")

    if user_type == "student":
        user = execute_query(conn, "SELECT * FROM users WHERE id = %s AND is_active = TRUE", (uid,), fetch_one=True)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        assert_token_not_revoked(conn, payload)
        assert_token_fresh(payload, user)
        return {
            "userType": "student",
            "id": str(user["id"]),
            "firstName": user["first_name"],
            "lastName": user["last_name"],
            "email": user["email"],
            "phone": user["phone"],
        }
    elif user_type == "admin":
        admin = execute_query(conn, "SELECT * FROM admin_users WHERE id = %s AND is_active = TRUE", (uid,), fetch_one=True)
        if not admin:
            raise HTTPException(status_code=404, detail="Admin not found")
        assert_token_not_revoked(conn, payload)
        assert_token_fresh(payload, admin)
        return {
            "userType": "admin",
            "id": str(admin["id"]),
            "username": admin["username"],
            "fullName": admin["full_name"],
            "email": admin["email"],
            "role": admin["role"],
        }
    elif user_type == "agency":
        agency = execute_query(conn, "SELECT * FROM agencies WHERE id = %s AND is_active = TRUE", (uid,), fetch_one=True)
        if not agency:
            raise HTTPException(status_code=404, detail="Agency not found")
        assert_token_not_revoked(conn, payload)
        assert_token_fresh(payload, agency)
        return {
            "userType": "agency",
            "id": str(agency["id"]),
            "legalName": agency["legal_name"],
            "companyName": agency["legal_name"],
            "agencyType": agency.get("agency_type"),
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
            "contactMobile": agency.get("contact_mobile"),
            "contactAlternatePhone": agency.get("contact_alternate_phone"),
            "registrationStatus": agency.get("registration_status"),
            "createdAt": str(agency["created_at"]) if agency.get("created_at") else None,
        }
    else:
        raise HTTPException(status_code=401, detail="Invalid token")


# ============================================================
# PASSWORD RESET FLOW
# ============================================================

class ForgotPasswordRequest(BaseModel):
    email: str

class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str


@router.post("/forgot-password")
@limiter.limit("5/minute")
def forgot_password(request: Request, data: ForgotPasswordRequest, conn=Depends(get_db)):
    """Send password reset email. Works for admin, agency, and student users."""
    from app.services.email_service import send_password_reset_email

    email = data.email.strip().lower()
    user_type = None
    user_name = ""

    # Check all user tables
    admin = execute_query(conn, "SELECT id, full_name, email FROM admin_users WHERE LOWER(email) = %s AND is_active = TRUE", (email,), fetch_one=True)
    if admin:
        user_type = "admin"
        user_name = admin.get("full_name") or "Admin"

    if not user_type:
        agency = execute_query(conn, "SELECT id, contact_first_name, contact_email FROM agencies WHERE LOWER(contact_email) = %s", (email,), fetch_one=True)
        if agency:
            user_type = "agency"
            user_name = agency.get("contact_first_name") or "User"

    if not user_type:
        student = execute_query(conn, "SELECT id, first_name, email FROM users WHERE LOWER(email) = %s AND is_active = TRUE", (email,), fetch_one=True)
        if student:
            user_type = "student"
            user_name = student.get("first_name") or "User"

    # Always return success to prevent email enumeration
    if not user_type:
        return {"message": "If an account with that email exists, a password reset link has been sent."}

    # Create reset token (CSPRNG — this value is a bearer credential)
    token = _secrets.token_urlsafe(32)
    expires_at = datetime.now(timezone.utc) + timedelta(hours=1)

    # Ensure password_reset_tokens table exists
    execute_query(conn, """
        CREATE TABLE IF NOT EXISTS password_reset_tokens (
            id SERIAL PRIMARY KEY,
            email VARCHAR(200) NOT NULL,
            token VARCHAR(100) NOT NULL UNIQUE,
            user_type VARCHAR(30) NOT NULL,
            expires_at TIMESTAMPTZ NOT NULL,
            used BOOLEAN NOT NULL DEFAULT FALSE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
    """)

    # Invalidate old tokens for this email
    execute_query(conn, "UPDATE password_reset_tokens SET used = TRUE WHERE email = %s AND used = FALSE", (email,))

    # Insert new token
    execute_query(conn,
        "INSERT INTO password_reset_tokens (email, token, user_type, expires_at) VALUES (%s, %s, %s, %s)",
        (email, token, user_type, expires_at),
    )
    conn.commit()

    # Send email
    send_password_reset_email(email, user_name, token)

    return {"message": "If an account with that email exists, a password reset link has been sent."}


@router.post("/reset-password")
@limiter.limit("5/minute")
def reset_password(request: Request, data: ResetPasswordRequest, conn=Depends(get_db)):
    """Reset password using token from email link."""
    # Find valid token
    token_row = execute_query(conn,
        """SELECT * FROM password_reset_tokens
           WHERE token = %s AND used = FALSE AND expires_at > NOW()""",
        (data.token,),
        fetch_one=True,
    )
    if not token_row:
        raise HTTPException(status_code=400, detail="Invalid or expired reset link. Please request a new one.")

    email = token_row["email"]
    user_type = token_row["user_type"]
    validate_password(data.new_password)
    new_hash = bcrypt.hash(data.new_password)

    # Update password in the correct table. password_changed_at invalidates every
    # JWT issued before this moment, so a reset actually ends existing sessions
    # instead of leaving a compromised one alive until it expires.
    if user_type == "admin":
        execute_query(conn, "UPDATE admin_users SET password_hash = %s, password_changed_at = NOW() WHERE LOWER(email) = %s", (new_hash, email.lower()))
    elif user_type == "agency":
        execute_query(conn, "UPDATE agencies SET password_hash = %s, password_changed_at = NOW() WHERE LOWER(contact_email) = %s", (new_hash, email.lower()))
    elif user_type == "student":
        execute_query(conn, "UPDATE users SET password_hash = %s, password_changed_at = NOW(), updated_at = NOW() WHERE LOWER(email) = %s", (new_hash, email.lower()))

    # Burn this token and any other outstanding token for the same account, so a
    # second reset link from an earlier request cannot still be redeemed.
    execute_query(conn, "UPDATE password_reset_tokens SET used = TRUE WHERE LOWER(email) = %s AND used = FALSE", (email.lower(),))
    conn.commit()

    return {"message": "Password has been reset successfully. You can now log in with your new password."}
