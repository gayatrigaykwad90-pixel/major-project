# Docker Production Deployment

This deployment is intended for a Linux VPS with Docker Compose. It keeps the
existing development stack unchanged. Caddy accepts public HTTP/HTTPS traffic,
serves automatic TLS certificates, and forwards requests to the static frontend.
The frontend serves the SPA and proxies `/api` to FastAPI. PostgreSQL and FastAPI
are not published directly to the internet.

## Before launch

- Point the domain's DNS A/AAAA records at the VPS and allow inbound TCP ports 80
  and 443 (plus UDP 443 for HTTP/3).
- Install Docker Engine and the Docker Compose plugin on the VPS.
- Copy `production.env.example` to `.env.production` and set `DOMAIN`, a unique
  PostgreSQL password, a URL-encoded matching `DATABASE_URL`, and a randomly
  generated `JWT_SECRET` of at least 32 characters. Keep `.env.production` out of
  source control. Use URL-safe characters for the database password, or
  percent-encode reserved characters in `DATABASE_URL`.
- Public signup creates student accounts only. The app has no production
  teacher/admin bootstrap command yet, so provision those roles through a
  controlled server-side process before relying on staff features.
- Do not run `scripts.seed_database` on a public deployment; it creates demo
  accounts with known credentials.

Generate secrets on the server with:

```bash
python3 -c 'import secrets; print(secrets.token_urlsafe(48))'
```

## Build and start

Run these commands from the repository root after creating `.env.production`:

```bash
docker compose --env-file .env.production -f docker-compose.production.yml build
docker compose --env-file .env.production -f docker-compose.production.yml run --rm backend alembic upgrade head
docker compose --env-file .env.production -f docker-compose.production.yml run --rm backend python -m scripts.seed_skills
docker compose --env-file .env.production -f docker-compose.production.yml run --rm backend python -m scripts.seed_prerequisites
docker compose --env-file .env.production -f docker-compose.production.yml run --rm backend python -m scripts.seed_careers
docker compose --env-file .env.production -f docker-compose.production.yml run --rm backend python -m scripts.seed_courses
docker compose --env-file .env.production -f docker-compose.production.yml up -d
```

The migration command creates or upgrades the relational tables. The four seed
commands load reference catalogue data without creating the demo accounts. They
do not copy data from a development database. The production image omits the
optional sentence-transformer package and uses deterministic skill matching;
install `requirements-ml.txt` only if you intentionally need semantic embeddings
and have sized the host for its model and memory requirements. Once DNS has
propagated and Caddy has obtained a certificate, open `https://<your-domain>`.

To deploy later changes, rebuild and replace the running containers:

```bash
docker compose --env-file .env.production -f docker-compose.production.yml build
docker compose --env-file .env.production -f docker-compose.production.yml run --rm backend alembic upgrade head
docker compose --env-file .env.production -f docker-compose.production.yml up -d
```

## Operations

- Back up the `postgres_data` volume regularly and test restoring it. Also back
  up `uploads_data` if uploaded documents must be retained. Docker volumes on a
  single VPS are not off-site backups.
- Monitor `docker compose ... ps` and `docker compose ... logs`; configure VPS
  monitoring and security updates. Restrict SSH and firewall access to the
  minimum required ports.
- The graph database is optional and is not included in this production stack.
  Add a secured, persistent Neo4j service or managed instance if graph features
  are required in production.
- This Compose deployment starts one FastAPI worker. Measure memory use before
  increasing worker count because ML model loading can multiply memory demand.
- Do not run `scripts.seed_database` on a public instance without first removing
  or changing its demo credentials.