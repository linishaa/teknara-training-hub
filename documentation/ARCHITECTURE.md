# System Architecture — Teknara Training Hub

## Overview
Teknara Training Hub is organized as a decoupled **React + TypeScript SPA** communicating over HTTPS/REST with a **Python Flask** backend backed by **PostgreSQL**.

## Separation of Concerns
- **Frontend (`frontend/src/`):**
  - `types/`: Strongly typed domain models matching REST JSON contracts.
  - `services/api.ts`: Centralized Fetch wrapper attaching `credentials: "include"` and `X-CSRF-Token` on mutating requests.
  - `hooks/`: `AuthProvider` and `ToastProvider`.
  - `layouts/`: `AppShell` (responsive sidebar navigation) and `AuthLayout` (public token & auth card shell).
  - `components/programmes/`: 11 programme-scoped dashboard tabs.
- **Backend (`backend/app/`):**
  - `models/`: SQLAlchemy 2 ORM models with foreign-key isolation and unique constraints.
  - `security/`: Argon2id hashing (`passwords.py`), CSPRNG + SHA-256 token hashing (`tokens.py`), DB-backed cookie sessions & CSRF (`auth.py`), role & programme/batch enforcement (`rbac.py`), and sliding-window rate limiting (`rate_limit.py`).
  - `storage/files.py`: Private storage outside web root with extension, MIME, size, and magic-byte validation.
  - `services/`: Audit logging, live programme card aggregations, and HR performance/CSV reporting.
  - `routes/`: Blueprint-per-domain REST endpoints.

## Security Model
1. **Authentication:** DB-backed `user_sessions` referenced by an `HttpOnly`, `SameSite=Lax` cookie (`teknara_session`). Sessions can be revoked individually or per user.
2. **CSRF Protection:** Double-submit cookie (`teknara_csrf`) + `X-CSRF-Token` header verified in constant time against the active `UserSession.csrf_token`.
3. **RBAC & Programme Isolation:** Every endpoint validates `HR_ADMIN`, `TRAINER` (restricted to `TrainerBatchAssignment`), or `STUDENT` (restricted to active `StudentEnrolment`).
4. **No Public File URLs:** Task materials, student submissions, and project files are served exclusively through authenticated routes with `X-Content-Type-Options: nosniff`.
