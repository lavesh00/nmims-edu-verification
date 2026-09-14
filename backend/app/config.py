import os
import logging
import secrets
from urllib.parse import parse_qsl, unquote, urlsplit
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/nmims")

# JWT — refuse to start with a weak or missing secret in production;
# in dev, generate a random key per startup so sessions reset but the
# key is never a publicly known hardcoded string.
_jwt_secret_env = os.getenv("JWT_SECRET", "")

# Environment detection fails CLOSED: anything that is not an explicitly
# recognised development value is treated as production. A typo in ENVIRONMENT
# ("developement") must never silently relax cookie Secure flags, JWT secret
# enforcement, or the payment-webhook IP allowlist.
_DEV_ENV_VALUES = ("development", "dev", "local")
_PROD_ENV_VALUES = ("production", "prod", "staging", "stage")
_env_raw = os.getenv("ENVIRONMENT", "development").strip().lower()
_is_dev = _env_raw in _DEV_ENV_VALUES
if _env_raw not in _DEV_ENV_VALUES + _PROD_ENV_VALUES:
    logger.warning(
        "ENVIRONMENT=%r is not a recognised value; treating this deployment as "
        "PRODUCTION (strict security defaults). Set it to one of: %s",
        _env_raw, ", ".join(_DEV_ENV_VALUES + _PROD_ENV_VALUES),
    )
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
# The value in .env.example is public and long enough to pass the length check,
# so refuse it by name rather than let a copied example sign sessions.
if not _is_dev and "change-me" in _jwt_secret_env.lower():
    raise RuntimeError(
        "JWT_SECRET is still the placeholder from .env.example. Generate a real one with: "
        "python -c \"import secrets; print(secrets.token_urlsafe(48))\""
    )
JWT_SECRET = _jwt_secret_env
IS_DEV = _is_dev  # exported for cookie Secure flag in auth routes
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
JWT_EXPIRATION_HOURS = int(os.getenv("JWT_EXPIRATION_HOURS", "24"))
UPLOAD_DIR = os.getenv("UPLOAD_DIR", "./uploads")
MAX_FILE_SIZE = int(os.getenv("MAX_FILE_SIZE", "10485760"))


def _parse_origins(raw: str) -> list:
    """Parse CORS_ORIGINS into a validated allowlist of concrete origins.

    Rejects "*" outright: combined with allow_credentials=True, Starlette
    reflects the caller's Origin back, which turns every authenticated endpoint
    into a cross-origin data-theft primitive. Entries that are not absolute
    http(s) origins (e.g. a leftover "Change with frontend url" placeholder)
    are dropped rather than being handed to the middleware as a bogus origin.
    """
    origins = []
    for item in (raw or "").split(","):
        candidate = item.strip().rstrip("/")
        if not candidate:
            continue
        if candidate == "*":
            logger.error(
                "CORS_ORIGINS contains '*', which is unsafe with credentialed "
                "requests. Ignoring it — list the exact frontend origins instead."
            )
            continue
        if not candidate.startswith(("http://", "https://")):
            logger.error(
                "Ignoring invalid CORS origin %r — expected an absolute "
                "http(s):// origin.", candidate,
            )
            continue
        origins.append(candidate)
    return origins


CORS_ORIGINS = _parse_origins(
    os.getenv("CORS_ORIGINS", "http://localhost:8080,http://localhost:5173")
)
if not CORS_ORIGINS:
    logger.warning(
        "No valid CORS_ORIGINS configured — cross-origin browser requests will "
        "be rejected. This is safe, but set CORS_ORIGINS if the frontend is "
        "served from a different origin than the API."
    )

# Frontend URL used for email links and payment-gateway redirects (no trailing slash)
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:8080").strip().rstrip("/")
if not FRONTEND_URL.startswith(("http://", "https://")):
    # Password-reset, tracking and payment-redirect links are built from this
    # value. A placeholder here produces unusable (and confusing) links, so make
    # the misconfiguration loud instead of silent.
    raise RuntimeError(
        f"FRONTEND_URL must be an absolute http(s):// URL. Got: {FRONTEND_URL!r}"
    )

# Expose interactive API docs only outside production — they enumerate every
# endpoint, parameter and schema for an unauthenticated caller.
ENABLE_API_DOCS = os.getenv("ENABLE_API_DOCS", "true" if _is_dev else "false").lower() == "true"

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
def _parse_database_url(url):
    """Split DATABASE_URL into connection parts.

    Accepts postgresql:// and postgres:// URLs, an omitted port, query options
    such as ?sslmode=require, and a percent-encoded user or password. A
    password containing / # or ? must be encoded (/ as %2F); @ and : work
    either way.
    """
    parts = urlsplit((url or "").strip())
    if parts.scheme not in ("postgresql", "postgres") or not parts.hostname or not parts.path.strip("/"):
        raise RuntimeError(
            "DATABASE_URL must look like postgresql://USER:PASSWORD@HOST:PORT/DBNAME "
            "(percent-encode / # ? in the password)."
        )
    options = dict(parse_qsl(parts.query))
    return {
        "user": unquote(parts.username or ""),
        "password": unquote(parts.password or ""),
        "host": parts.hostname,
        "port": str(parts.port or 5432),
        "dbname": unquote(parts.path.strip("/")),
        "sslmode": options.get("sslmode"),
    }


_db = _parse_database_url(DATABASE_URL)
DB_USER, DB_PASSWORD = _db["user"], _db["password"]
DB_HOST, DB_PORT, DB_NAME = _db["host"], _db["port"], _db["dbname"]
if _db["sslmode"]:
    # libpq reads PGSSLMODE for every connection this process opens.
    os.environ.setdefault("PGSSLMODE", _db["sslmode"])
