import os
import logging
import secrets
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/nmims")

# JWT — warn if using default secret (production must set JWT_SECRET in .env)
_jwt_secret_env = os.getenv("JWT_SECRET", "")
if not _jwt_secret_env:
    _jwt_secret_env = "nmims-veriedu-secret-key-2024"
    logger.warning(
        "JWT_SECRET not set in environment — using weak default. "
        "Set a strong JWT_SECRET in .env for production!"
    )
JWT_SECRET = _jwt_secret_env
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
GQ_WEBHOOK_URL = os.getenv("GQ_WEBHOOK_URL", "")  # ngrok or production URL for webhook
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
