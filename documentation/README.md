# Teknara Training Hub

**Organisation:** TEKNARA IT SOLUTIONS  
**Purpose:** Independent, production-ready web platform for managing Teknara's three training programmes, batches, trainers, students, class sessions, attendance, assignments, submissions, evaluations, and capstone projects.

## Core Programmes
1. **AI & MACHINE LEARNING WITH PYTHON** (`ai-ml-python`)
2. **FULL STACK DEVELOPMENT WITH PYTHON** (`full-stack-python`)
3. **DATA SCIENCE** (`data-science`)

All programme data (batches, students, trainers, sessions, attendance, assignments, submissions, evaluations, and projects) is strictly isolated by `programme_id` and `batch_id`.

## Technology Stack
- **Frontend:** React 18, TypeScript, Tailwind CSS, Vite, React Router, Lucide Icons
- **Backend:** Python 3.11+, Flask 3, SQLAlchemy 2, Alembic
- **Database:** PostgreSQL 16
- **Security:** Argon2id password hashing, HTTP-only secure cookies, CSRF double-submit tokens, server-side RBAC, SHA-256 hashed enrolment/attendance/reset tokens, private file storage outside web root, sliding-window rate limiting, and structured audit logs.

## Quick Start (Local Development)
1. Copy `.env.example` to `.env` and configure `SECRET_KEY`, `DATABASE_URL`, and `BOOTSTRAP_ADMIN_PASSWORD`.
2. Backend setup:
   ```bash
   cd backend
   python3 -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   alembic upgrade head
   flask --app wsgi:app seed-admin
   flask --app wsgi:app run --port 5000
   ```
3. Frontend setup:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
4. Run backend tests:
   ```bash
   cd backend
   pytest
   ```
