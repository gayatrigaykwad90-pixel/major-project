# Docker Production Deployment

This deployment is intended for a Linux VPS with Docker Compose and a Neon
managed PostgreSQL database. Caddy accepts public HTTP/HTTPS traffic,
serves automatic TLS certificates, and forwards requests to the static frontend.
The frontend serves the SPA and proxies `/api` to FastAPI. PostgreSQL and FastAPI
are not published directly to the internet.

## Cross-origin access (CORS) and security headers

The production topology is same-origin: the browser loads the SPA from
`https://<your-domain>` and the bundled nginx proxies `/api/*` to FastAPI, so
no cross-origin requests occur and **no CORS allowlist is needed** — leave
`CORS_ALLOWED_ORIGINS` unset (deny-by-default).

Behind the proxy each API response — success and error alike — carries the
baseline headers from inside the app (`X-Content-Type-Options: nosniff`,
`X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`).
Caddy sets the same three baseline headers plus HSTS at the TLS-terminating
edge. Because Caddy uses `set` semantics and the app keeps
`SECURITY_HSTS_ENABLED=false` behind the proxy, each header arrives exactly
once with no conflicts or duplicates. Direct exposures without a proxy still
carry the app's baseline headers.

CORS is browser metadata, **not** authentication: allowing an origin only tells
browsers which sites may read responses. It does not replace the server-side
bearer-token and role-based authorization that every request still passes
through. The API uses bearer tokens in the `Authorization` header (not
cookies), so `CORS_ALLOW_CREDENTIALS` stays `false` unless cookie-based
cross-origin flows are deliberately introduced.

Set `CORS_ALLOWED_ORIGINS` **only** for a split-domain deployment (API on one
domain, SPA on another), as an exact comma-separated allowlist using
`scheme://host[:port]` with no path, wildcard, or trailing slash (e.g.
`CORS_ALLOWED_ORIGINS=https://app.example.com,https://admin.example.com`).
The app validates the value at startup and refuses to start on wildcards
(`*`), missing schemes, paths, or trailing slashes rather than silently
denying (or, worse, silently allowing) access. Allowed origins are restricted
to the methods and headers the SPA actually needs (`GET/POST/PUT/PATCH/DELETE`
plus `Authorization`/`Content-Type`); failed preflights are answered
`400 Disallowed CORS …`, which browsers enforce as a block.

Enable `SECURITY_HSTS_ENABLED=true` in the app **only** if FastAPI itself
terminates HTTPS. Behind Caddy (or any TLS-terminating proxy) keep it `false`
and let the edge own HSTS — a plain-HTTP backend must never emit it.

No Content-Security-Policy is set by the API or edge here, deliberately: the
API serves JSON, not documents a browser renders, and the SPA is a static Vite
bundle (same-origin assets and API calls plus a Google Fonts stylesheet — no
inline scripts, no `eval`, one inline SVG data-URI) that works with no CSP
permissions beyond its own origin. If a CSP is later wanted, set it where HTML
is served (nginx/Caddy) and validate it against the built bundle in staging;
do not paste a restrictive default that blocks the Fonts stylesheet or Vite's
module scripts. Swagger UI (`/docs`) loads CDN assets and is incompatible with
a strict CSP — disable or restrict `/docs` in production rather than weakening
a site-wide policy for it.

Pass-throughs already exist in `docker-compose.production.yml`; only
`.env.production` values are operator-controlled.

## Before launch

- Point the domain's DNS A/AAAA records at the VPS and allow inbound TCP ports 80
  and 443 (plus UDP 443 for HTTP/3).
- Install Docker Engine and the Docker Compose plugin on the VPS.
- Create a Neon project, then copy the PostgreSQL connection string
  from its Console **Connection Details** panel. Copy `production.env.example` to
  `.env.production` and set `DOMAIN`, `DATABASE_URL`, and a randomly
  generated `JWT_SECRET` of at least 32 characters. Keep `.env.production` out of
  source control. Ensure `sslmode=require` is present in the connection string.
  Prefix the URL with `postgresql+psycopg://` for SQLAlchemy (or let EduGraph's
  settings normalize `postgresql://`) and percent-encode reserved characters in
  the database password.
- Public signup creates student accounts only. The app has no production
  teacher/admin bootstrap command yet, so provision those roles through a
  controlled server-side process before relying on staff features.
- The combined `scripts.seed_database` command is development-only and refuses
  to run when `APP_ENV=production`, even if `ALLOW_DEMO_ACCOUNTS=true`. Production
  catalogue setup uses the individual seed commands below and creates no demo users.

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

- Configure and test Neon database backups / point-in-time restore. Also back up `uploads_data` if
  uploaded documents must be retained. Docker volumes on a single VPS are not
  off-site backups.
- Monitor `docker compose ... ps` and `docker compose ... logs`; configure VPS
  monitoring and security updates. Restrict SSH and firewall access to the
  minimum required ports.
- The graph database is optional and is not included in this production stack.
  Add a secured, persistent Neo4j service or managed instance if graph features
  are required in production.
- This Compose deployment starts one FastAPI worker. Measure memory use before
  increasing worker count because ML model loading can multiply memory demand.
- If an earlier version of the combined seed was run against a production
  database, identify and remove or reset its demo accounts before launch. The
  production guard prevents future demo seeding; it does not clean up existing
  accounts.
