import os
import logging
import secrets
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/nmims")

# JWT — refuse to start with a weak or missing secret in production;
# in dev, generate a random key per startup so sessions reset but the
# key is never a publicly known hardcoded string.
_jwt_secret_env = os.getenv("JWT_SECRET", "")
_is_dev = os.getenv("ENVIRONMENT", "development").lower() in ("development", "dev", "local")
if not _jwt_secret_env or len(_jwt_secret_env) < 32:
    if _is_dev:
        _jwt_secret_env = secrets.token_urlsafe(32)
        logger.warning(
            "JWT_SECRET is missing or weak — generated a random key for this process. "
            "All sessions will reset on restart. "
            "Set a persistent JWT_SECRET in .env to avoid this."
        )
    else:
        raise RuntimeError(
            "JWT_SECRET must be set to a strong value (>=32 characters) in production. "
            "Set JWT_SECRET in your environment or .env file."
        )
JWT_SECRET = _jwt_secret_env
IS_DEV = _is_dev  # exported for cookie Secure flag in auth routes
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
JWT_EXPIRATION_HOURS = int(os.getenv("JWT_EXPIRATION_HOURS", "24"))
UPLOAD_DIR = os.getenv("UPLOAD_DIR", "./uploads")
MAX_FILE_SIZE = int(os.getenv("MAX_FILE_SIZE", "10485760"))
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:8080,http://localhost:5173").split(",")

# Frontend URL used for email links (no trailing slash)
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:8080").rstrip("/")

# Email / SMTP configuration
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM_NAME = os.getenv("SMTP_FROM_NAME", "NMIMS Verification Portal")
SMTP_FROM_EMAIL = os.getenv("SMTP_FROM_EMAIL", SMTP_USER)
SMTP_ENABLED = os.getenv("SMTP_ENABLED", "false").lower() == "true"

# ── GrayQuest Payment Gateway ──
GQ_BASE_URL = os.getenv("GQ_BASE_URL", "https://erp-api-stage.graydev.tech")
GQ_API_KEY = os.getenv("GQ_API_KEY", "")
GQ_AUTH_HEADER = os.getenv("GQ_AUTH_HEADER", "")  # "Basic <b64>"
GQ_SLUG = os.getenv("GQ_SLUG", "svkm-nmims-all-vile-parle")
GQ_WEBHOOK_URL = os.getenv("GQ_WEBHOOK_URL", "")  # production webhook URL registered with GrayQuest
GQ_WEBHOOK_SECRET = os.getenv("GQ_WEBHOOK_SECRET", "")  # shared secret for HMAC signature verification
GQ_WEBHOOK_ALLOWED_IPS = [
    ip.strip()
    for ip in os.getenv("GQ_WEBHOOK_ALLOWED_IPS", "").split(",")
    if ip.strip()
]

# Parse DB URL components
_db = DATABASE_URL.replace("postgresql://", "")
_userpass, _hostdb = _db.split("@")
DB_USER, DB_PASSWORD = _userpass.split(":")
_hostport, DB_NAME = _hostdb.split("/")
DB_HOST, DB_PORT = _hostport.split(":") if ":" in _hostport else (_hostport, "5432")
