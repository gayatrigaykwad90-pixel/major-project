# EduGraph

EduGraph maps student evidence to a canonical skill graph, evaluates career gaps, and produces prerequisite-aware learning paths.

## Architecture

```
frontend/   React + Vite SPA — landing, auth, role-aware dashboards
   │        fetch /api/* with JWT bearer; any 401 ends the session (auto-logout)
backend/    FastAPI + SQLAlchemy + Alembic (Python 3.12)
   ├─ Neon           managed PostgreSQL system of record (users, skills, careers, evidence, progress)
   ├─ Neo4j          OPTIONAL derived skill graph — API stays up when Neo4j is down
   ├─ app/ai/        ML layer: MiniLM semantic skill matching (+ optional LLM)
   └─ scripts/       idempotent seeders (database, skills, careers, courses, prerequisites)
ml/         notebooks + evaluation metrics (ranking, extraction) — offline analysis
docs/       SRS, architecture, API specification, evaluation reports
```

Design rules that hold across the stack:

- **Authorization re-runs per request** against the role stored in the database
  (RBAC: `student`, `teacher`, `placement_admin`) — never against the JWT's role claim.
- **Graceful degradation:** Neo4j down → empty graph payloads; `sentence-transformers`
  absent or model download failing → deterministic skill extraction; LLM key unset →
  LLM assistance skipped. Core features never require the ML extras.
- **Optional ML:** embeddings (`all-MiniLM-L6-v2`) only refine skill matching
  (canonical → alias → cosine ≥ 0.78); scores, gaps, and learning paths are deterministic.

## Run the full application with Docker
cd edugraph

```bash
cp .env.example .env
# Set DATABASE_URL from Neon and a private JWT_SECRET in .env
docker compose up --build
# In another terminal, migrate and seed the initial catalogue
docker compose exec backend alembic upgrade head
# Optional local-only demo users: set APP_ENV=development and
# ALLOW_DEMO_ACCOUNTS=true plus a private DEMO_SEED_PASSWORD in the project-root .env.
docker compose exec backend python -m scripts.seed_database
```

Or run `./scripts/setup.sh` to start the services, migrate, and seed in one command. Open the React app at <http://localhost:5173>, the API at <http://localhost:8000>, and interactive API documentation at <http://localhost:8000/docs>. The frontend proxies API requests through the backend container.

The combined seed command creates fixed student, teacher, and placement-admin demo accounts only
when `APP_ENV=development`, `ALLOW_DEMO_ACCOUNTS=true`, and a non-empty `DEMO_SEED_PASSWORD` are
configured. It fails before seeding any data when the password is missing. Choose a unique password
for an isolated local database; never reuse it in a public or production deployment. Remove or reset
demo accounts created by earlier seed runs before exposing an existing database publicly.
Production mode refuses the combined seed command even if the demo opt-in and password are set.

### Docker notes and caveats

- The supported path is `docker-compose.yml` + `backend/Dockerfile` +
  `frontend/Dockerfile`. Placeholder `deployment/nginx/nginx.conf` and an empty
  `neo4j/seed.cypher` were removed instead of documented — do not expect them.
- Neo4j only starts with the overlay file
  (`-f docker-compose.yml -f docker-compose.neo4j.yml`); without it everything
  else runs normally and graph endpoints return empty payloads.
- The backend image includes `sentence-transformers` (large). The MiniLM model
  downloads lazily on the **first** semantic skill match — pre-cache it or rely on
  deterministic extraction when running offline.
- Ports: API `8000`, frontend `5173`, Neo4j browser `7474` /
  bolt `7687`. The SPA talks to the API same-origin via the dev proxy
  (`VITE_PROXY_TARGET`), so no CORS setup is needed in dev.
- `.env` (copied from `.env.example`) holds secrets and is git-ignored — never
  commit it. Set your Neon `DATABASE_URL` and a real `JWT_SECRET` before use.

## Run services separately

Run the backend with `docker compose up --build backend`, then start the frontend from another terminal:

```bash
cd frontend
npm ci
npm run dev
```

For a local Python backend, install `backend/requirements.txt`, set `DATABASE_URL`, `JWT_SECRET`, and `UPLOAD_DIR`, then run from `backend/`. To create demo users, also set `APP_ENV=development`, `ALLOW_DEMO_ACCOUNTS=true`, and a private `DEMO_SEED_PASSWORD` in `backend/.env`; demo seeding is disabled by default:

```bash
alembic upgrade head
python -m scripts.seed_database
uvicorn app.main:app --reload
```

## JWT secret configuration

The API signs session tokens with `JWT_SECRET`. The application validates it at startup:

- **Development / test (default `APP_ENV=development`):** a missing, placeholder, or short
  (under 32 characters) secret still starts the server but logs a one-time
  `INSECURE JWT SECRET` warning. Placeholders such as `change-me-in-production` are never
  accepted silently.
- **Production (`APP_ENV=production`):** startup **fails** with `Refusing to start: ...`
  if `JWT_SECRET` is empty, a known placeholder (`change-me-in-production`,
  `replace-with-a-long-random-secret`, ...), or shorter than 32 characters.

Generate a strong secret and configure it per environment (never commit it — `.env` files
are git-ignored):

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
# then set JWT_SECRET=<value> in backend/.env (local dev) or the deployment environment
```

Rotating `JWT_SECRET` invalidates all issued tokens, so users must log in again after a
rotation. See `.env.example` for all environment variables.

## Environment variables

`.env.example` (project root) documents the Docker values; local dev reads
`backend/.env` through pydantic-settings (names are case-insensitive).

| Variable | Default | Purpose |
| --- | --- | --- |
| `JWT_SECRET` | `change-me-in-production` | JWT signing key — must be ≥32 chars and non-placeholder in production |
| `APP_ENV` | `development` | `production` enables strict startup validation of `JWT_SECRET` |
| `ALLOW_DEMO_ACCOUNTS` | `false` | Enables the fixed demo accounts only when `APP_ENV=development`; production always refuses them |
| `DEMO_SEED_PASSWORD` | unset | Required with `ALLOW_DEMO_ACCOUNTS=true`; password for local demo accounts only, never production |
| `DATABASE_URL` | `sqlite:///./edugraph.db` (fallback) / Neon `postgresql+psycopg://…` | SQLAlchemy database URL; configure this for Neon |
| `ACCESS_TOKEN_MINUTES` | `60` | Access-token lifetime |
| `NEO4J_URI` / `NEO4J_USER` / `NEO4J_PASSWORD` | `bolt://localhost:7687` / `neo4j` / `change-me` | Optional graph projection |
| `UPLOAD_DIR` | `./uploads` | Document-upload directory |
| `MAX_UPLOAD_BYTES` | `10485760` (10 MB) | Upload size cap |
| `MAX_STORAGE_BYTES_PER_OWNER` | `104857600` (100 MB) | Cumulative per-student upload quota (exceeding returns HTTP 413 `STORAGE_QUOTA_EXCEEDED`) |
| `UPLOAD_RATE_LIMIT_ATTEMPTS` | `20` | Upload attempts allowed per student per window (then HTTP 429 `RATE_LIMITED`) |
| `UPLOAD_RATE_LIMIT_WINDOW_SECONDS` | `60` | Sliding upload throttle window |
| `LOGIN_RATE_LIMIT_ATTEMPTS` | `5` | Failed logins allowed per IP per window (then HTTP 429) |
| `LOGIN_RATE_LIMIT_WINDOW_SECONDS` | `900` | Sliding throttle window |
| `LLM_API_KEY` (or `OPENAI_API_KEY`) | unset | Enables the student AI Coach using an OpenAI-compatible chat API |
| `LLM_BASE_URL` | `https://api.openai.com/v1` | Any OpenAI-compatible endpoint |
| `LLM_MODEL` | `gpt-4o-mini` | Chat model name |
| `VITE_API_URL` (frontend) | empty (same-origin) | API base URL baked into the SPA build |
| `VITE_PROXY_TARGET` | `http://localhost:8000` | Vite dev-server proxy target for `/api` |

## AI Coach

The student-only `POST /api/ai/coach` endpoint accepts `{"message":"What should I learn first?"}` and returns an answer, referenced skills, suggested actions, and EduGraph's authoritative `learn_first` item. The backend derives the student from the authenticated account; clients cannot select another student.

The existing OpenAI-compatible `LLMClient` reads `LLM_API_KEY` (or `OPENAI_API_KEY`), `LLM_MODEL` (default `gpt-4o-mini`), and `LLM_BASE_URL` (default `https://api.openai.com/v1`). Configure the real key only in the ignored project-root `.env`; Compose passes it to the backend. Never use a `VITE_*` variable for provider credentials.

The provider receives a minimized summary of the caller's career, skills, gaps, deterministic learning sequence, recommendations, and supported evidence-source types. It does not receive account IDs, evidence row IDs, raw source records, JWTs, or API keys. EduGraph calculates skill scores, readiness, prerequisites, and learning order; the LLM only explains that data. If the provider is not configured or unavailable, the endpoint returns a controlled `503`; ordinary skill analysis, recommendations, and learning paths remain available.

## Commands quick reference

```bash
# Backend (run from backend/, inside a virtualenv)
pip install -r requirements.txt -r requirements-dev.txt
alembic upgrade head                  # migrations
python -m scripts.seed_database       # catalogue + demo accounts; requires local opt-in and DEMO_SEED_PASSWORD
uvicorn app.main:app --reload         # API on :8000, docs at /docs
ruff check .                          # lint
python -m pytest                      # unit + integration (+ browser; see below)

# Frontend (run from frontend/)
npm ci
npm run dev                           # SPA on :5173
npm run lint                          # ESLint
npm run build                         # production build to dist/

# Extra seeders / tools
python -m scripts.seed_skills         # skill vocabulary + aliases (idempotent)
python -m scripts.seed_careers        # career roles (idempotent)
python -m scripts.seed_neo4j          # project Postgres → Neo4j (needs overlay)
python -m scripts.export_catalogue    # refresh data/ snapshots for notebooks
```

Continuous integration runs the same gates on every push
(`.github/workflows/ci.yml`): backend `ruff` + `pytest`, frontend `eslint` +
`build`.

## Run the tests

```bash
cd backend
python -m pytest
```

`tests/conftest.py` points the suite at a disposable SQLite database and upload directory, so a test
run never touches `backend/edugraph.db` or `backend/uploads/`.

**Browser journeys** (`tests/browser/`) drive the real stack through Firefox/geckodriver
(sign-in, dashboards, refresh, RBAC probes, 401 auto-logout). They need the full stack up —
geckodriver on `:4444`, the app on `:5173`, the API on `:8000` — and **skip automatically**
when any of those is unreachable, so the rest of the suite still runs anywhere:

```bash
pytest tests/browser -v          # skipped unless the stack is live
```

Overrides: `EDUGRAPH_WEBDRIVER_URL`, `EDUGRAPH_APP_URL`, `EDUGRAPH_API_URL`,
`EDUGRAPH_SHOTS_DIR` (failure screenshots).

## Refresh the data snapshots and run the notebooks

`data/processed` and `data/synthetic` hold derived snapshots of the seeded catalogue for offline
analysis. PostgreSQL is still the system of record; regenerate the snapshots after seeding:

```bash
cd backend
python -m scripts.export_catalogue
cd ../ml/notebooks && jupyter notebook
```

`evaluation.ipynb` reproduces every figure in [the evaluation report](docs/reports/evaluation-results.md);
`skill_extraction_analysis.ipynb` and `recommendation_analysis.ipynb` drill into the extractor and the
resource ranking.

## Graph projection

PostgreSQL is the system of record. Neo4j is an optional derived graph projection; a Neo4j outage does not disable the relational API. Start Neo4j with the overlay and synchronize after the relational seed data exists:

```bash
docker compose -f docker-compose.yml -f docker-compose.neo4j.yml up --build
# In another terminal
docker compose exec backend python -m scripts.seed_neo4j
```

## Roles and privacy

| Role | How it is granted | Access |
| --- | --- | --- |
| `student` | Self-registration (always) | Own profile, documents, skills, graph, analysis, progress, curriculum |
| `teacher` | Operator-assigned | `/api/teacher/*` — only students in classrooms the teacher owns |
| `placement_admin` | Operator-assigned | `/api/admin/analytics/*` — career-level aggregates, no student identifiers |

Student registration always creates a student account. Teacher applicants use the dedicated teacher-registration endpoint; they must verify their institutional email and receive placement-administrator approval before teacher APIs are available. Administrators remain provisioned only through a trusted operator workflow; public registration cannot grant the `placement_admin` role. To assign an approved teacher to a classroom, create a `classrooms` row with its `teacher_user_id`, then assign the intended student profiles to that classroom through `student_profiles.classroom_id`. Teachers see students only through classrooms they own. Placement administrator endpoints return career-level aggregates without student identifiers or individual evidence. See [the API specification](docs/api/api-specification.md), [access boundary](docs/architecture/access-control.md), and [SRS](docs/SRS.md).

## Career score scale

Evidence-derived proficiency is stored as a percentage from 0 to 100. Career targets and gap-analysis values use the normalized 0 to 1 scale. Readiness and recommendation calculations normalize at that boundary.
