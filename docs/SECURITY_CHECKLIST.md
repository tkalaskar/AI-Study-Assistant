# Security Checklist

Use this checklist before deploying the PDF RAG Study Assistant outside your
local machine.

## Secrets

- Do not commit `.env`.
- Do not hardcode API keys in source code, Dockerfiles, Compose, or README files.
- Use a strong unique `POSTGRES_PASSWORD`.
- Let Docker Compose build `DATABASE_URL` from `POSTGRES_PASSWORD`, or keep a
  manually configured external database URL in sync with the real database
  password.
- Set `OPENAI_API_KEY` only on the server or in a managed secrets store.
- Rotate keys immediately if they are pasted into logs, commits, screenshots, or tickets.

## Network Exposure

- Expose only the frontend or reverse proxy publicly.
- Keep PostgreSQL on private Docker networking unless a local-only debug port is explicitly needed.
- Keep Chroma on private Docker networking unless a local-only debug port is explicitly needed.
- Keep the backend behind the frontend proxy or a TLS reverse proxy.
- Use HTTPS for public traffic.
- Restrict SSH to known IPs when possible.

## Application Safety

- Keep the 10 MB PDF upload limit enforced.
- Reject non-PDF uploads.
- Do not log full PDF text into analytics tables.
- Keep chat logs redacted and bounded.
- Avoid storing sensitive user content unless there is a clear product need.
- Review CORS origins before production; do not use broad wildcards.

## Containers

- Run the backend as a non-root user.
- Pin important base images and Chroma image versions.
- Rebuild images after dependency security updates.
- Do not mount source code into production containers.
- Use persistent named volumes for PostgreSQL and Chroma.
- Back up volumes before upgrades.

## Operations

- Run database migrations during deployment.
- Check `docker compose ps` after each deploy.
- Monitor backend, frontend, PostgreSQL, and Chroma logs.
- Add host-level backups for `postgres-data` and `chroma-data`.
- Add alerting for container restarts, high latency, disk usage, and failed health checks.
- Test restore from backup before relying on backups.
