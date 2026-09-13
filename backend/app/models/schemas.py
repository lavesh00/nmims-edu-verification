from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List
from datetime import datetime
from uuid import UUID


# ============================================================
# AUTH SCHEMAS
# ============================================================

class UserSignup(BaseModel):
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    phone: Optional[str] = None
    password: str = Field(..., min_length=8, max_length=128)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class AdminLogin(BaseModel):
    username: str
    password: str


class AgencyRegister(BaseModel):
    legal_name: str = Field(..., min_length=1, max_length=300)
    agency_type: Optional[str] = None
    year_of_establishment: Optional[int] = None
    registration_license_number: Optional[str] = None
    country_of_registration: Optional[str] = "India"
    registered_address: Optional[str] = None
    operational_address: Optional[str] = None
    website_url: Optional[str] = None
    gst_number: Optional[str] = None
    pan_number: Optional[str] = None
    contact_first_name: str = Field(..., min_length=1, max_length=100)
    contact_last_name: str = Field(..., min_length=1, max_length=100)
    contact_designation: Optional[str] = None
    contact_email: EmailStr
    contact_mobile: str = Field(..., min_length=10, max_length=20)
    contact_alternate_phone: Optional[str] = None
    password: str = Field(..., min_length=8, max_length=128)


class AgencyLogin(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_type: str
    user: dict


# ============================================================
# MASTER DATA SCHEMAS
# ============================================================

class SchoolOut(BaseModel):
    id: int
    code: str
    full_name: str


class CampusOut(BaseModel):
    id: int
    name: str


class ProgrammeOut(BaseModel):
    id: int
    name: str
    school_id: int
    campus_id: int


class FeeRuleOut(BaseModel):
    id: int
    request_type: str
    min_years_ago: Optional[int]
    max_years_ago: Optional[int]
    base_amount: float
    gst_percentage: float


class FeeCalculation(BaseModel):
    base_amount: float
    gst_amount: float
    amount_payable: float


# ============================================================
# VERIFICATION REQUEST SCHEMAS
# ============================================================

class VerificationRequestCreate(BaseModel):
    first_name: str
    last_name: str
    student_number: str
    school_id: int
    campus_id: int
    programme_id: int
    stream: Optional[str] = None
    semester: Optional[str] = None
    year_of_passing: str
    cgpa: Optional[str] = None
    contact_number: str
    receiver_email: EmailStr
    request_type: str = "Regular"
    requester_type: str = "student"


class AttachmentOut(BaseModel):
    id: str
    file_category: str
    original_name: str
    mime_type: str
    file_size: Optional[int]
    created_at: Optional[str]


class PaymentOut(BaseModel):
    id: Optional[str] = None
    amount: Optional[float] = None
    payment_method: Optional[str] = None
    transaction_id: Optional[str] = None
    bank_details: Optional[str] = None
    payment_status: Optional[str] = None
    paid_at: Optional[str] = None


class VerificationRequestOut(BaseModel):
    id: str
    requester_type: str
    first_name: str
    last_name: str
    student_number: str
    school_id: Optional[int] = None
    campus_id: Optional[int] = None
    programme_id: Optional[int] = None
    school_name: Optional[str] = None
    campus_name: Optional[str] = None
    programme_name: Optional[str] = None
    stream: Optional[str] = None
    semester: Optional[str] = None
    year_of_passing: Optional[str] = None
    cgpa: Optional[str] = None
    contact_number: Optional[str] = None
    receiver_email: Optional[str] = None
    request_type: str
    base_amount: float
    gst_amount: float
    amount_payable: float
    application_status: str
    status: str
    rejection_reason: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    attachments: List[AttachmentOut] = []
    payment: Optional[PaymentOut] = None
    approved_document: Optional[AttachmentOut] = None
    rejection_document: Optional[AttachmentOut] = None


# ============================================================
# PAYMENT SCHEMAS
# ============================================================

class PaymentInitiate(BaseModel):
    verification_id: str
    payment_method: str = "Card"


class PaymentCallback(BaseModel):
    verification_id: str
    transaction_id: str
    status: str = "completed"
    bank_details: Optional[str] = "Payment Gateway"


# ============================================================
# ADMIN SCHEMAS
# ============================================================

class RejectRequest(BaseModel):
    rejection_reason: str = Field(..., min_length=1)


class ForwardRequest(BaseModel):
    emails: List[str]
    remark: str = Field(..., min_length=1)


class AgencyReject(BaseModel):
    remarks: str = Field(..., min_length=1)


class AgencyFeeExemption(BaseModel):
    """Grant/revoke the zero-fee entitlement. Super admin only."""
    fee_exempt: bool
    reason: Optional[str] = Field(default=None, max_length=500)


class ReportParams(BaseModel):
    status: Optional[str] = None
    from_date: Optional[str] = None
    to_date: Optional[str] = None
    school_id: Optional[int] = None
    campus_id: Optional[int] = None


class AgencyOut(BaseModel):
    id: str
    legal_name: str
    agency_type: Optional[str]
    contact_first_name: str
    contact_last_name: str
    contact_email: str
    contact_mobile: str
    registration_status: str
    is_active: bool
    created_at: Optional[str]
    gst_number: Optional[str]
    pan_number: Optional[str]
    website_url: Optional[str]
    year_of_establishment: Optional[int]


class AdminCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=100)
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=1, max_length=200)
    email: Optional[EmailStr] = None
    role: str = "admin"
