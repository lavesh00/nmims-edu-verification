"""FastAPI Application - NMIMS Education Verification Portal Backend."""
import os
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import CORS_ORIGINS, UPLOAD_DIR
from app.database import init_pool, close_pool
from app.routes.auth_routes import router as auth_router
from app.routes.master_routes import router as master_router
from app.routes.verification_routes import router as verification_router
from app.routes.payment_routes import router as payment_router
from app.routes.admin_routes import router as admin_router

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

app = FastAPI(
    title="NMIMS Education Verification Portal API",
    description="Backend API for the NMIMS Online Education Verification Portal",
    version="1.0.0",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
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


@app.on_event("startup")
def startup():
    logger.info("Starting up - initializing database pool...")
    init_pool()
    logger.info("Database pool initialized.")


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
