# Docker startup fixes (Windows / Docker Desktop)

## Issues identified from the supplied logs

1. PostgreSQL rejects the backend password. A healthy `pg_isready` check only proves that PostgreSQL accepts connections; it does not prove that the application credentials match. Existing named volumes retain the password set at first initialization.
2. Celery worker and scheduler crash while importing `app.workers.tasks.scoring`: `_generate_ranking_reason(video: Video, ...)` evaluates `Video` at module import time, but the module had not imported that model. The model is now imported at module scope.
3. The Product Hunt Playwright navigation waited for `networkidle` and timed out. The provider now navigates at `domcontentloaded` with the configured timeout; individual provider failures remain isolated.
4. Removed the obsolete Compose `version` field.

## Important database configuration change

Compose passes `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, and `POSTGRES_SERVER` to backend/worker/scheduler. The backend settings construct `DATABASE_URL` from those values and URL-encode credentials. Do not add a second hard-coded `DATABASE_URL` in `docker-compose.yml`.

## Preserve the existing database volume

1. Edit `.env` and replace all placeholders. Set one actual password in `POSTGRES_PASSWORD`. Do not paste it into chat.
2. Try entering PostgreSQL using the local socket inside the container:

```powershell
docker compose exec db psql -U postgres -d postgres
```

3. At the `postgres=#` prompt, set the password to exactly the value in `.env`:

```sql
ALTER USER postgres WITH PASSWORD 'YOUR_ACTUAL_PASSWORD';
\q
```

If the role is not `postgres`, use the configured `POSTGRES_USER`. If local socket access is rejected, inspect the actual initialization user and authentication configuration; do not delete the volume as a first step.

4. Recreate application containers so they receive the updated environment:

```powershell
docker compose up -d --build --force-recreate backend worker scheduler
```

5. Check readiness and logs:

```powershell
docker compose ps -a
docker compose logs --tail=100 backend worker scheduler
docker compose exec backend python -c "from sqlalchemy import create_engine, text; from app.core.config import settings; e=create_engine(settings.DATABASE_URL); c=e.connect(); print(c.execute(text('select 1')).scalar()); c.close()"
```

Do not run `docker compose down -v` unless you explicitly intend to delete PostgreSQL and Redis data.

## Expected service startup

```powershell
docker compose up -d --build db redis backend worker scheduler
```

The frontend service can remain stopped if you run it manually with `cd frontend; npm run dev`. In that mode set `NEXT_PUBLIC_API_URL=http://localhost:8000` in the frontend environment.

The health endpoint returns HTTP 200 even when dependencies are degraded; Docker's healthcheck additionally checks for `"database":"up"`. Therefore inspect the JSON body and database connectivity, not just the HTTP status.
