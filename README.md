# EduGraph

EduGraph maps student evidence to a canonical skill graph, evaluates career gaps, and produces prerequisite-aware learning paths.

## Run the full application with Docker
cd edugraph

```bash
cp .env.example .env
# Set a private JWT_SECRET and a strong POSTGRES_PASSWORD in .env
docker compose up --build
# In another terminal, migrate and seed the initial catalogue
docker compose exec backend alembic upgrade head
docker compose exec backend python -m scripts.seed_database
```

Or run `./scripts/setup.sh` to start the services, migrate, and seed in one command. Open the React app at <http://localhost:5173>, the API at <http://localhost:8000>, and interactive API documentation at <http://localhost:8000/docs>. The frontend proxies API requests through the backend container.

The demo accounts (all with password `demo-password`) are `rahul@example.com` (student),
`teacher@example.com` (teacher, assigned the seeded "Demo Classroom" with Rahul enrolled), and
`admin@example.com` (`placement_admin`). Change or remove these demo accounts before exposing the
deployment publicly.

## Run services separately

Run PostgreSQL and the backend with `docker compose up --build postgres backend`, then start the frontend from another terminal:

```bash
cd frontend
npm ci
npm run dev
```

For a local Python backend, install `backend/requirements.txt`, set `DATABASE_URL`, `JWT_SECRET`, and `UPLOAD_DIR`, then run from `backend/`:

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

## Run the tests

```bash
cd backend
python -m pytest
```

`tests/conftest.py` points the suite at a disposable SQLite database and upload directory, so a test
run never touches `backend/edugraph.db` or `backend/uploads/`.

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

Student registration always creates a student account. Assign `teacher` or `placement_admin` roles through a trusted operator workflow; the registration API cannot grant elevated access. To provision a teacher, update that trusted account’s `users.role` to `teacher`, create a `classrooms` row with its `teacher_user_id`, then assign the intended student profiles to that classroom through `student_profiles.classroom_id`. Teachers see students only through classrooms they own. Placement administrator endpoints return career-level aggregates without student identifiers or individual evidence. See [the API specification](docs/api/api-specification.md), [access boundary](docs/architecture/access-control.md), and [SRS](docs/SRS.md).

## Career score scale

Evidence-derived proficiency is stored as a percentage from 0 to 100. Career targets and gap-analysis values use the normalized 0 to 1 scale. Readiness and recommendation calculations normalize at that boundary.
