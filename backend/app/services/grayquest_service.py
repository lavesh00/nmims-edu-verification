"""GrayQuest Payment Gateway integration service.

Handles:
 - Creating payment applications (redirect-based flow)
 - Fetching payment status
 - Webhook IP verification
"""

import ipaddress as _ipaddress
import logging
import re
import uuid
import httpx
from typing import Optional

from app.config import (
    GQ_BASE_URL,
    GQ_API_KEY,
    GQ_AUTH_HEADER,
    GQ_SLUG,
    GQ_WEBHOOK_URL,
    GQ_WEBHOOK_ALLOWED_IPS,
    GQ_WEBHOOK_SECRET,
    FRONTEND_URL,
    IS_DEV as _is_dev,
)

logger = logging.getLogger(__name__)

# ── Timeouts ────────────────────────────────────────────────
_TIMEOUT = httpx.Timeout(30.0, connect=10.0)


def _headers() -> dict:
    return {
        "GQ-API-Key": GQ_API_KEY,
        "Authorization": GQ_AUTH_HEADER,
        "Content-Type": "application/json",
    }


def _sanitize_name(name: str) -> str:
    """Strip non-alphabetic characters from names for GQ validation."""
    cleaned = re.sub(r"[^a-zA-Z\s]", "", name).strip()
    return cleaned if cleaned else "NA"


def _sanitize_mobile(mobile: str) -> str:
    """Clean mobile number to digits only, ensure a valid 10-digit Indian number.

    Raises ValueError if no valid number can be derived — callers must surface
    this as a clear validation error rather than silently sending a fake
    number to the gateway (which GrayQuest rejects anyway).
    """
    digits = re.sub(r"\D", "", mobile)
    # Remove leading country code (91) if present and number is > 10 digits
    if len(digits) > 10 and digits.startswith("91"):
        digits = digits[2:]
    if len(digits) > 10:
        digits = digits[-10:]
    if len(digits) != 10 or digits[0] not in "6789":
        raise ValueError(f"Invalid mobile number: {mobile!r}")
    return digits


def generate_reference_id(verification_id: str) -> str:
    """Deterministic but unique reference ID for GQ.
    Format: NMIMS-<short-uuid>-<verification_id_prefix>
    """
    short = uuid.uuid4().hex[:8].upper()
    return f"NMIMS-{short}-{verification_id[:8].upper()}"


def create_payment_order(
    *,
    verification_id: str,
    reference_id: str,
    amount_rupees: float,
    student_id: str,
    student_first_name: str,
    student_last_name: str,
    customer_first_name: str,
    customer_last_name: str,
    customer_email: str,
    customer_mobile: str,
    programme_name: str = "",
    school_name: str = "",
    campus_name: str = "",
    year_of_passing: str = "",
    request_type: str = "Regular",
) -> dict:
    """Call GrayQuest API to create a payment application.

    Returns the full GQ response dict on success.
    Raises RuntimeError on failure.
    """
    url = f"{GQ_BASE_URL}/v1/pp/redirect/{GQ_SLUG}"

    # Amount in rupees (whole number) — GQ expects integer or float in rupees
    amount = round(amount_rupees)

    # Sanitize names (alphabets only) and mobile (digits only) for GQ validation
    student_first_name = _sanitize_name(student_first_name)
    student_last_name = _sanitize_name(student_last_name)
    customer_first_name = _sanitize_name(customer_first_name)
    customer_last_name = _sanitize_name(customer_last_name)
    try:
        customer_mobile = _sanitize_mobile(customer_mobile)
    except ValueError:
        raise RuntimeError(
            "A valid 10-digit mobile number is required to proceed with payment. "
            "Please update the contact number on the request and try again."
        )

    payload = {
        "student_id": student_id,
        "reference_id": reference_id,
        "customer_mobile": customer_mobile,
        "fee_headers": {
            "emi": 0,
            "pg": amount,
        },
        "student_details": {
            "student_first_name": student_first_name,
            "student_last_name": student_last_name,
        },
        "customer_details": {
            "customer_first_name": customer_first_name,
            "customer_last_name": customer_last_name,
            "customer_email": customer_email,
        },
        "notes": {
            "app_description": f"NMIMS Verification Fee - {request_type}",
            "notes_type": "Verification Fee",
            "platform": "Web",
        },
        "udf_details": {
            "udf_1": school_name,
            "udf_2": campus_name,
            "udf_3": programme_name,
            "udf_4": f"Amount - {amount_rupees}",
            "udf_5": year_of_passing,
            "udf_6": request_type,
            "udf_7": verification_id,
        },
        "redirection": {
            "success_url": f"{FRONTEND_URL}/payment-success?ref={reference_id}&vid={verification_id}",
            "error_url": f"{FRONTEND_URL}/payment-failure?ref={reference_id}&vid={verification_id}",
        },
    }

    # Include webhook URL so GQ knows where to POST payment events
    if GQ_WEBHOOK_URL:
        webhook_endpoint = GQ_WEBHOOK_URL.rstrip("/")
        if not webhook_endpoint.endswith("/api/payments/webhook"):
            webhook_endpoint += "/api/payments/webhook"
        payload["webhook_url"] = webhook_endpoint
        logger.info("GQ webhook_url set to: %s", webhook_endpoint)

    logger.info("Creating GQ payment order ref=%s amount=%s", reference_id, amount)

    try:
        with httpx.Client(timeout=_TIMEOUT) as client:
            resp = client.post(url, json=payload, headers=_headers())
            data = resp.json()
    except httpx.HTTPError as exc:
        logger.error("GQ API request failed: %s", exc)
        raise RuntimeError(f"Payment gateway request failed: {exc}") from exc

    if not data.get("success"):
        msg = data.get("message", "Unknown GrayQuest error")
        logger.error("GQ API returned error: %s | payload: %s", msg, data)
        raise RuntimeError(f"Payment gateway error: {msg}")

    logger.info("GQ order created: %s", data)
    return data


def fetch_payment_status(
    *,
    student_id: str,
    order_code: str = "",
    reference_id: str = "",
) -> dict:
    """Fetch payment status from GQ Status Fetch API.

    At least student_id is required. Provide order_code or reference_id
    for more specific results.
    """
    url = f"{GQ_BASE_URL}/v1/payments/fetch"

    params = {"student_id": student_id}
    if order_code:
        params["order_code"] = order_code
    if reference_id:
        params["reference_id"] = reference_id

    try:
        with httpx.Client(timeout=_TIMEOUT) as client:
            resp = client.get(url, params=params, headers=_headers())
            data = resp.json()
    except httpx.HTTPError as exc:
        logger.error("GQ status fetch failed: %s", exc)
        raise RuntimeError(f"Status fetch failed: {exc}") from exc

    return data


def verify_webhook_ip(source_ip: str) -> bool:
    """Check whether the incoming webhook peer address is allowed.

    Entries may be single addresses ("203.0.113.10") or CIDR ranges
    ("203.0.113.0/24") — payment gateways publish ranges, not single hosts.

    In production (ENVIRONMENT != development/dev/local) an unset allowlist
    rejects every webhook; open-to-all on an endpoint that marks payments
    complete is not an acceptable default. Development allows all, with a warning.
    """
    if not GQ_WEBHOOK_ALLOWED_IPS:
        if _is_dev:
            logger.warning("No GQ_WEBHOOK_ALLOWED_IPS configured — allowing all (dev mode only)")
            return True
        logger.error("GQ_WEBHOOK_ALLOWED_IPS is not set — rejecting webhook in production")
        return False

    try:
        peer = _ipaddress.ip_address(source_ip)
    except ValueError:
        logger.warning("Blocked GQ webhook from unparseable source address: %r", source_ip)
        return False

    for entry in GQ_WEBHOOK_ALLOWED_IPS:
        try:
            if peer in _ipaddress.ip_network(entry, strict=False):
                return True
        except ValueError:
            logger.error("Ignoring malformed GQ_WEBHOOK_ALLOWED_IPS entry: %r", entry)
    logger.warning("Blocked GQ webhook from unauthorized IP: %s", source_ip)
    return False


def verify_webhook_signature(body_bytes: bytes, signature_header: str) -> bool:
    """Verify the HMAC-SHA256 signature on a GrayQuest webhook.

    In production a shared secret is mandatory: the IP allowlist alone is a
    network-level control, and a webhook that flips a payment to "completed"
    must be authenticated by something the sender actually proves it knows.
    In development an unset secret skips the check, with a warning.
    """
    if not GQ_WEBHOOK_SECRET:
        if _is_dev:
            logger.warning(
                "GQ_WEBHOOK_SECRET is not set — skipping webhook signature "
                "verification (dev mode only)."
            )
            return True
        logger.error("GQ_WEBHOOK_SECRET is not set — rejecting webhook in production")
        return False
    import hmac as _hmac
    import hashlib as _hashlib
    expected = _hmac.new(
        GQ_WEBHOOK_SECRET.encode(),
        body_bytes,
        _hashlib.sha256,
    ).hexdigest()
    return _hmac.compare_digest(expected, signature_header or "")
