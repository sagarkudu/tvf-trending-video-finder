# PostgreSQL password mismatch recovery

The error `FATAL: password authentication failed for user "postgres"` is usually caused by a persisted Docker volume initialized with a different password than the current `.env` file. Changing `POSTGRES_PASSWORD` in `.env` does **not** change the password of a database that has already been initialized.

The application configuration now builds the PostgreSQL connection URL from `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_SERVER`, `POSTGRES_PORT`, and `POSTGRES_DB` when `DATABASE_URL` is not explicitly set. Password characters such as `@`, `:`, `/`, `#`, and `%` are URL-encoded safely.

## Option A — local development, database contents can be deleted

This removes the PostgreSQL and Redis volumes, including all stored videos and insights. Use it only if you do not need the existing data.

```bash
docker compose down -v
docker compose up --build -d
docker compose ps
docker compose logs -f backend
```

## Option B — preserve existing PostgreSQL data

1. Ensure `.env` contains the password you want the application to use:

   ```env
   POSTGRES_USER=postgres
   POSTGRES_PASSWORD=your-new-password
   POSTGRES_DB=viral_video_db
   ```

2. Open a local PostgreSQL shell inside the database container. The local socket normally permits the container's database superuser to connect without using the network password:

   ```bash
   docker compose exec db psql -U postgres -d postgres
   ```

3. At the `psql` prompt, set the password to exactly the value in `.env`:

   ```sql
   ALTER USER postgres WITH PASSWORD 'your-new-password';
   \q
   ```

   Use a SQL-quoted literal; if the password contains a single quote, escape it by doubling it (`''`).

4. Restart application processes so they reconnect using the current environment:

   ```bash
   docker compose up -d --force-recreate backend worker scheduler
   docker compose ps
   docker compose logs --tail=100 backend
   ```

## Verify

```bash
curl -i http://localhost:8000/api/v1/health
```

A healthy response must include `"status":"healthy"`, `"database":"up"`, and `"cache":"up"`. Then open `http://localhost:3000` (or your host-run Next.js dev server) and run a live discovery request.

## Frontend running with `npm run dev` on the host

The browser must call the backend through a host-accessible URL, not Docker's internal service name `http://backend:8000`. Set this before starting Next.js:

```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

Restart `npm run dev` after changing the variable; Next.js embeds `NEXT_PUBLIC_*` values into the client bundle.

## Important

Do not use `docker compose down -v` on production or on a machine with data you need. Back up the database before changing credentials or resetting volumes. Keep `.env` private and never commit real API keys or passwords.
