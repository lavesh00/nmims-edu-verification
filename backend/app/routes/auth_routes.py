"""Authentication routes."""
from fastapi import APIRouter, Depends, HTTPException, status, Request, Form, UploadFile, File
from typing import Optional
import bcrypt as _bcrypt
from slowapi import Limiter
from slowapi.util import get_remote_address

class _BcryptHelper:
    @staticmethod
    def hash(password: str) -> str:
        return _bcrypt.hashpw(password.encode("utf-8"), _bcrypt.gensalt()).decode("utf-8")
    @staticmethod
    def verify(password: str, hashed: str) -> bool:
        return _bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))

bcrypt = _BcryptHelper()
from app.database import get_db, execute_query
from app.auth import create_access_token, get_current_user, get_current_agency, get_current_admin, decode_token
from app.models.schemas import UserSignup, UserLogin, AdminLogin, AgencyRegister, AgencyLogin, TokenResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

limiter = Limiter(key_func=get_remote_address)

router = APIRouter(prefix="/api/auth", tags=["auth"])
security = HTTPBearer(auto_error=False)


@router.post("/signup")
@limiter.limit("10/minute")
def signup(request: Request, data: UserSignup, conn=Depends(get_db)):
    """Register a new student user."""
    existing = execute_query(conn, "SELECT id FROM users WHERE email = %s", (data.email,), fetch_one=True)
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    password_hash = bcrypt.hash(data.password)
    user = execute_query(
        conn,
        """INSERT INTO users (first_name, last_name, email, phone, password_hash, email_verified)
           VALUES (%s, %s, %s, %s, %s, TRUE) RETURNING id, first_name, last_name, email, phone, user_type""",
        (data.first_name, data.last_name, data.email, data.phone, password_hash),
        fetch_one=True,
    )
    conn.commit()

    token = create_access_token({"sub": str(user["id"]), "type": "student", "email": user["email"]})

    return {
        "access_token": token,
        "token_type": "bearer",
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
def login(request: Request, data: UserLogin, conn=Depends(get_db)):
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

    return {
        "access_token": token,
        "token_type": "bearer",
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
def admin_login(request: Request, data: AdminLogin, conn=Depends(get_db)):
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

    return {
        "access_token": token,
        "token_type": "bearer",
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
def agency_register(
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
    id_proof: Optional[UploadFile] = File(None),
    conn=Depends(get_db),
):
    """Register a new third-party agency with optional ID proof upload."""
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

    # Save ID proof if provided
    if id_proof and id_proof.filename:
        import os, uuid as _uuid
        from app.config import UPLOAD_DIR
        ext = os.path.splitext(id_proof.filename or "file")[1]
        stored_name = f"{_uuid.uuid4().hex}{ext}"
        doc_dir = os.path.join(UPLOAD_DIR, "id_proofs")
        os.makedirs(doc_dir, exist_ok=True)
        file_path = os.path.join(doc_dir, stored_name)
        contents = id_proof.file.read()
        with open(file_path, "wb") as f:
            f.write(contents)
        execute_query(
            conn,
            """INSERT INTO attachments (agency_id, file_category, original_name, stored_name, mime_type, file_size, file_path, uploaded_by_type)
               VALUES (%s, 'id_proof', %s, %s, %s, %s, %s, 'agency')""",
            (str(agency["id"]), id_proof.filename, stored_name,
             id_proof.content_type or "application/octet-stream",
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
def agency_login(request: Request, data: AgencyLogin, conn=Depends(get_db)):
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

    return {
        "access_token": token,
        "token_type": "bearer",
        "user_type": "agency",
        "user": {
            "id": str(agency["id"]),
            "legalName": agency["legal_name"],
            "contactFirstName": agency["contact_first_name"],
            "contactLastName": agency["contact_last_name"],
            "contactEmail": agency["contact_email"],
            "userType": "agency",
            "companyName": agency["legal_name"],
        },
    }


@router.get("/me")
def get_me(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    conn=Depends(get_db),
):
    """Get current user profile based on token type."""
    if credentials is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    payload = decode_token(credentials.credentials)
    user_type = payload.get("type")
    uid = payload.get("sub")

    if user_type == "student":
        user = execute_query(conn, "SELECT * FROM users WHERE id = %s", (uid,), fetch_one=True)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        return {
            "userType": "student",
            "id": str(user["id"]),
            "firstName": user["first_name"],
            "lastName": user["last_name"],
            "email": user["email"],
            "phone": user["phone"],
        }
    elif user_type == "admin":
        admin = execute_query(conn, "SELECT * FROM admin_users WHERE id = %s", (uid,), fetch_one=True)
        if not admin:
            raise HTTPException(status_code=404, detail="Admin not found")
        return {
            "userType": "admin",
            "id": str(admin["id"]),
            "username": admin["username"],
            "fullName": admin["full_name"],
            "email": admin["email"],
            "role": admin["role"],
        }
    elif user_type == "agency":
        agency = execute_query(conn, "SELECT * FROM agencies WHERE id = %s", (uid,), fetch_one=True)
        if not agency:
            raise HTTPException(status_code=404, detail="Agency not found")
        return {
            "userType": "agency",
            "id": str(agency["id"]),
            "legalName": agency["legal_name"],
            "contactFirstName": agency["contact_first_name"],
            "contactLastName": agency["contact_last_name"],
            "contactEmail": agency["contact_email"],
            "companyName": agency["legal_name"],
        }
    else:
        raise HTTPException(status_code=401, detail="Invalid token")
