TVF - Multi-source Video Discovery Platform

Services
- frontend: Next.js application
- backend: FastAPI REST API
- worker/scheduler: Celery background processing
- db: PostgreSQL
- redis: cache and Celery broker

Run locally with Docker Compose:
1. Configure .env using .env.example.
2. Run: docker compose up -d --build
3. Frontend: http://localhost:3000
4. Backend health: http://localhost:8000/api/v1/health

Backend tests:
  cd backend
  python -m pytest -q

This distribution contains application source, tests, Docker configuration,
database migration, and dependency lockfiles. Generated caches and redundant
Markdown project notes are intentionally excluded.


Historical trending archive
- Daily discovery runs at 08:30 Asia/Kolkata by default; the archive-pruning task runs at 09:00.
- Video records are retained for 365 days from first discovery by default (TRENDING_MAX_AGE_DAYS).
- Daily ranking snapshots are stored in trending_rankings and retained with their parent video records.
- UI date filters: last 7 days, 14 days, 30 days, 365 days, and custom inclusive dates.
- API: GET /api/v1/trending/archive?period=7d|14d|30d|365d|custom&start_date=YYYY-MM-DD&end_date=YYYY-MM-DD
- Optional archive filters: platform, category, limit (1-500). Custom dates are inclusive and limited to 365 days.
- Historical archive results represent videos captured by the scheduled ranking job; they are not retroactively reconstructed for dates before ranking snapshots existed.
