# NMIMS VeriEdu - Education Verification Portal

A full-stack web application for SVKM's NMIMS University to manage education verification requests. Supports student applicants, third-party agencies, and university administrators.

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, Shadcn/UI |
| Backend | Python 3.11+, FastAPI, Uvicorn |
| Database | PostgreSQL 14+ |
| Auth | JWT (python-jose), bcrypt |
| File Storage | Local filesystem (server/uploads/) |

## Project Structure

```
nmims-veriedu/
  frontend/          # React + Vite SPA
  backend/           # Python FastAPI server
  README.md
  ARCHITECTURE.md
  MODULES.md
```

## Prerequisites

- **Node.js** 18+ and npm
- **Python** 3.11+
- **PostgreSQL** 14+

## Quick Start

### 1. Database Setup

```bash
# Create the PostgreSQL database
psql -U postgres -c "CREATE DATABASE nmims;"
```

### 2. Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv

# Activate (Windows)
venv\Scripts\activate
# Activate (Linux/Mac)
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
# Edit .env if needed (defaults: db=nmims, user=postgres, password=postgres)

# Run database migration and seed data
python -m app.db.seed

# Start the server
uvicorn app.main:app --reload --port 8000
```

The API will be available at `http://localhost:8000`. Docs at `http://localhost:8000/docs`.

### 3. Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Start dev server (proxies /api to backend)
npm run dev
```

The app will be available at `http://localhost:8080`.

### Default Credentials

| Role | Username/Email | Password |
|------|---------------|----------|
| Admin | admin | admin123 |

Students and agencies can register via the UI.

## Key Features

- **Student Verification Flow**: Apply for document verification, upload marksheets and degree certificates, pay fees, track status
- **Third-Party Agency Flow**: Register with full business details, admin approval required, submit verification requests on behalf of students
- **Admin Dashboard**: Review and approve/reject payment and verification requests, generate verification documents, manage agency registrations, download reports
- **Fee Calculation**: Dynamic fee based on passing year and request type (Regular/Urgent), 18% GST included
- **Master Data**: 24+ NMIMS schools, 8 campuses, 400+ programmes seeded from official course list

## Environment Variables

### Backend (`backend/.env`)
```
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/nmims
JWT_SECRET=nmims-veriedu-secret-key-2024
JWT_EXPIRATION_HOURS=24
UPLOAD_DIR=./uploads
CORS_ORIGINS=http://localhost:8080,http://localhost:5173
```

### Frontend (`frontend/.env`)
```
VITE_API_URL=/api
```

## API Documentation

Once the backend is running, visit `http://localhost:8000/docs` for interactive Swagger API documentation.

## Scripts

### Backend
- `uvicorn app.main:app --reload` - Start dev server
- `python -m app.db.seed` - Run migrations and seed data

### Frontend
- `npm run dev` - Start dev server
- `npm run build` - Production build
- `npm run lint` - Run ESLint
