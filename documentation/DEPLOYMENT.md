# Deployment Guide — Teknara Training Hub

## Prerequisites
- PostgreSQL 16+
- Python 3.11+
- Node.js 18+ (for building the frontend bundle)
- Reverse proxy (Nginx / Caddy / Cloud Load Balancer) terminating TLS/HTTPS

## Environment Variables
Copy `.env.example` to `.env` and configure:
- `FLASK_ENV=production`
- `SECRET_KEY`: 64-character cryptographically random hex string
- `DATABASE_URL`: PostgreSQL connection string (`postgresql+psycopg2://...`)
- `SESSION_COOKIE_SECURE=true` (requires HTTPS)
- `APP_BASE_URL` and `CORS_ORIGINS`: Your production domain (e.g., `https://hub.teknara.in`)
- `UPLOAD_STORAGE_DIR`: Persistent volume outside the web root (e.g., `/var/lib/teknara/private_storage`)
- `BOOTSTRAP_ADMIN_PASSWORD`: Strong initial HR Admin password (remove or rotate after bootstrap)

## Docker Compose Deployment
```bash
cp .env.example .env
# Edit .env with production secrets
docker compose up -d --build
docker compose exec backend flask --app wsgi:app seed-admin
```

## Bare-Metal / VM Deployment
1. Run Alembic migrations: `alembic upgrade head`
2. Bootstrap admin & core programmes: `flask --app wsgi:app seed-admin`
3. Start backend with Gunicorn: `gunicorn -w 4 -b 127.0.0.1:5000 wsgi:app`
4. Build frontend: `cd frontend && npm ci && npm run build`
5. Serve `frontend/dist` via Nginx and proxy `/api/` to `127.0.0.1:5000`.
