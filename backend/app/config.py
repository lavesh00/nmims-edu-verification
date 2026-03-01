import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/nmims")
JWT_SECRET = os.getenv("JWT_SECRET", "nmims-veriedu-secret-key-2024")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
JWT_EXPIRATION_HOURS = int(os.getenv("JWT_EXPIRATION_HOURS", "24"))
UPLOAD_DIR = os.getenv("UPLOAD_DIR", "./uploads")
MAX_FILE_SIZE = int(os.getenv("MAX_FILE_SIZE", "10485760"))
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:8080,http://localhost:5173").split(",")

# Email / SMTP configuration
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM_NAME = os.getenv("SMTP_FROM_NAME", "NMIMS Verification Portal")
SMTP_FROM_EMAIL = os.getenv("SMTP_FROM_EMAIL", SMTP_USER)
SMTP_ENABLED = os.getenv("SMTP_ENABLED", "false").lower() == "true"

# Parse DB URL components
_db = DATABASE_URL.replace("postgresql://", "")
_userpass, _hostdb = _db.split("@")
DB_USER, DB_PASSWORD = _userpass.split(":")
_hostport, DB_NAME = _hostdb.split("/")
DB_HOST, DB_PORT = _hostport.split(":") if ":" in _hostport else (_hostport, "5432")
