# Backend API image.
# Build context is the repository root (see docker-compose.yml): verification
# letters embed the NMIMS logo from frontend/public.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY backend/requirements.txt ./requirements.txt
RUN pip install -r requirements.txt

COPY backend/ ./
# app/routes/admin_routes.py loads the logo from ../../frontend/public/.
COPY frontend/public/nmims-logo1.jpeg ./frontend/public/nmims-logo1.jpeg

# Run as an unprivileged user. Uploaded and generated documents live in
# /app/uploads, which docker-compose.yml mounts as a persistent volume.
RUN useradd --system --uid 10001 --no-create-home --home-dir /app appuser \
    && mkdir -p /app/uploads \
    && chown -R appuser /app/uploads
USER appuser

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-server-header"]
