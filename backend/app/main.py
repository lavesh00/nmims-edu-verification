"""FastAPI Application - NMIMS Education Verification Portal Backend."""
import os
import logging
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from app.config import CORS_ORIGINS, UPLOAD_DIR
from app.database import init_pool, close_pool, get_raw_conn, put_raw_conn
from app.routes.auth_routes import router as auth_router
from app.routes.master_routes import router as master_router
from app.routes.verification_routes import router as verification_router
from app.routes.payment_routes import router as payment_router
from app.routes.admin_routes import router as admin_router

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# Rate limiter — 60 requests/minute per IP by default
limiter = Limiter(key_func=get_remote_address, default_limits=["60/minute"])

app = FastAPI(
    title="NMIMS Education Verification Portal API",
    description="Backend API for the NMIMS Online Education Verification Portal",
    version="1.0.0",
)

app.state.limiter = limiter


@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(
        status_code=429,
        content={"detail": "Too many requests. Please try again later."},
    )


# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

# Mount routers
app.include_router(auth_router)
app.include_router(master_router)
app.include_router(verification_router)
app.include_router(payment_router)
app.include_router(admin_router)

# Create upload directories
os.makedirs(os.path.join(UPLOAD_DIR, "degree_certificates"), exist_ok=True)
os.makedirs(os.path.join(UPLOAD_DIR, "marksheets"), exist_ok=True)
os.makedirs(os.path.join(UPLOAD_DIR, "approved_documents"), exist_ok=True)
os.makedirs(os.path.join(UPLOAD_DIR, "rejection_documents"), exist_ok=True)
os.makedirs(os.path.join(UPLOAD_DIR, "incorporation_certificates"), exist_ok=True)


def _run_auto_migrations():
    """Run database migrations on startup to ensure schema is up-to-date."""
    try:
        conn = get_raw_conn()
        try:
            with conn.cursor() as cur:
                # Add tracking_number column if it doesn't exist
                cur.execute("""
                    DO $$
                    BEGIN
                        IF NOT EXISTS (
                            SELECT 1 FROM information_schema.columns
                            WHERE table_name = 'verification_requests' AND column_name = 'tracking_number'
                        ) THEN
                            ALTER TABLE verification_requests ADD COLUMN tracking_number VARCHAR(20) UNIQUE;
                            RAISE NOTICE 'Added tracking_number column';
                        END IF;
                    END $$;
                """)
            conn.commit()
            logger.info("Auto-migrations completed successfully.")
        except Exception as e:
            conn.rollback()
            logger.warning(f"Auto-migration warning: {e}")
        finally:
            put_raw_conn(conn)
    except Exception as e:
        logger.warning(f"Could not run auto-migrations: {e}")


@app.on_event("startup")
def startup():
    logger.info("Starting up - initializing database pool...")
    init_pool()
    logger.info("Database pool initialized.")
    _run_auto_migrations()


@app.on_event("shutdown")
def shutdown():
    logger.info("Shutting down - closing database pool...")
    close_pool()
    logger.info("Database pool closed.")


@app.get("/")
def root():
    return {"message": "NMIMS Education Verification Portal API", "version": "1.0.0", "docs": "/docs"}


@app.get("/api/health")
def health_check():
    return {"status": "healthy"}
