# Production Deployment

This deployment uses Docker Compose with four services:

- `frontend`: React app built as static files and served by Nginx
- `backend`: FastAPI app served by Uvicorn
- `postgres`: PostgreSQL analytics database
- `chroma`: Chroma vector database service

Secrets are read from environment variables. Do not commit `.env`.

## Local Production Run

Create a local environment file:

```bash
cp .env.example .env
```

Edit `.env` before starting:

- Replace `POSTGRES_PASSWORD`
- Set `OPENAI_API_KEY` only if using OpenAI providers
- Keep `EMBEDDING_PROVIDER=mock` and `LLM_PROVIDER=mock` for local smoke tests
- Keep `CHROMA_IMAGE` aligned with the pinned `chromadb` version in
  `backend/requirements.txt`

Build and start:

```bash
docker compose up --build -d
```

Run the analytics migration after PostgreSQL is healthy:

```bash
docker compose exec backend python scripts/run_migrations.py
```

Check service health:

```bash
docker compose ps
curl http://localhost:5173/health
curl http://localhost:8000/api/health
```

PostgreSQL and Chroma are intentionally not published to host ports by default.
The backend reaches them through the private Docker network at `postgres:5432`
and `chroma:8000`, so local services already using ports such as `5431` or
`5432` will not block the stack.

Open the app:

```text
http://localhost:5173
```

Stop services:

```bash
docker compose down
```

Keep persisted PostgreSQL and Chroma data:

```bash
docker compose down
```

Delete persisted data only when you intentionally want a reset:

```bash
docker compose down -v
```

## Cloud VPS Deployment

Provision a VPS with Docker and the Docker Compose plugin installed.

Clone or copy the project to the server:

```bash
git clone <your-repo-url> pdf-rag-study-assistant
cd pdf-rag-study-assistant
```

Create the production env file:

```bash
cp .env.example .env
```

Edit `.env` for the VPS:

```text
APP_ENV=production
FRONTEND_PORT=80
CORS_ORIGINS=https://your-domain.com
POSTGRES_PASSWORD=<strong-random-password>
EMBEDDING_PROVIDER=openai
LLM_PROVIDER=openai
OPENAI_API_KEY=<set-on-server-only>
```

Start the stack:

```bash
docker compose up --build -d
docker compose exec backend python scripts/run_migrations.py
docker compose ps
```

Docker Compose builds the backend `DATABASE_URL` from `POSTGRES_USER`,
`POSTGRES_PASSWORD`, and `POSTGRES_DB`. Do not add a separate `DATABASE_URL`
for the Compose deployment unless you are intentionally pointing at an external
database.

If you changed `POSTGRES_PASSWORD` after the `postgres-data` volume was already
created, PostgreSQL will still use the original password stored in the volume.
Either change `.env` back to the original password, or reset local data with:

```bash
docker compose down -v
docker compose up --build -d
docker compose exec backend python scripts/run_migrations.py
```

Point your DNS A record to the VPS public IP. For HTTPS, place a reverse proxy
such as Caddy, Traefik, or Nginx on the host and terminate TLS there. Keep this
Compose app on the private Docker network and expose only the frontend port to
the internet.

Recommended firewall rules:

- Allow SSH from your IP
- Allow HTTP/HTTPS to the frontend or reverse proxy
- Do not expose PostgreSQL publicly
- Do not expose Chroma publicly
- Do not expose the backend publicly unless it is behind TLS and access controls

If you need to inspect PostgreSQL from the host, prefer:

```bash
docker compose exec postgres psql -U postgres -d pdf_rag
```

If you truly need a host port for a desktop SQL client, create a local
`docker-compose.override.yml` that is not committed:

```yaml
services:
  postgres:
    ports:
      - "127.0.0.1:5433:5432"
```

## Volumes

The Compose file creates named volumes:

- `postgres-data`: PostgreSQL analytics tables
- `chroma-data`: Chroma vector index data

Back these up before upgrading or migrating servers.

## Useful Commands

View logs:

```bash
docker compose logs -f backend
docker compose logs -f frontend
docker compose logs -f postgres
docker compose logs -f chroma
```

Restart after changing `.env`:

```bash
docker compose up -d
```

Rebuild after code changes:

```bash
docker compose up --build -d
```

Rebuild after dependency changes, such as Chroma client/server version alignment:

```bash
docker compose build --no-cache backend
docker compose up -d
```

If Chroma still returns a collection configuration error after the rebuild, the
local Chroma volume may have been created by an incompatible version. This keeps
PostgreSQL data but resets the vector index:

```bash
docker compose down
docker volume rm ragwithanalytics_chroma-data
docker compose up --build -d
```

Run tests before deployment:

```bash
.venv/bin/python -m pytest backend evals
npm --prefix frontend run typecheck
npm --prefix frontend run build
docker compose --env-file .env.example config
```
