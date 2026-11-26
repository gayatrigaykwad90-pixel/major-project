# Implementation decisions

This log records implementation choices for the end-to-end completion pass.

## 2026-11-26

- **Keep classroom teacher reassignment admin-only.** Placement admins can
  reassign teachers on existing classrooms, but classroom creation and career
  role configuration remain outside this workflow. Assignment targets must be
  approved, active, email-verified teacher accounts.
- **Keep career-scoped enrollment tied to the student's saved goal.** When a
  student has selected a career goal, only classrooms configured for that
  career role appear in the classroom catalog; a student without a saved goal
  must select one before browsing classrooms.

## 2026-10-14

- **Restore Neon PostgreSQL as the managed PostgreSQL system of record.** Cloud
  PostgreSQL is provided by Neon. The backend connects to Neon PostgreSQL over TLS/SSL
  (`sslmode=require`) using the psycopg 3 driver (`postgresql+psycopg://`).
  Database engine configuration enables `pool_pre_ping` for resilience against Neon
  compute autosuspension. Connection strings prefixed with `postgres://` or
  `postgresql://` are normalized automatically to `postgresql+psycopg://`.
  Local SQLite remains the explicit application fallback for tests and offline
  development.

## 2026-10-12

- **Use managed PostgreSQL as the system of record.** The backend keeps
  SQLAlchemy, Alembic, and psycopg; Compose no longer starts a local PostgreSQL
  container. Each environment supplies its managed `DATABASE_URL` privately.
  Local SQLite remains the explicit application fallback for tests and offline
  development.

## 2026-09-28

- **Complete the application flow across API and UI.** The earlier scope left populated route files untouched; the follow-up asked for the whole project to work, so placeholder routes and the health-only screen were wired/replaced.
- **Keep PostgreSQL as the system of record.** Neo4j remains an optional derived projection. API behavior and career analytics use relational data and remain available when Neo4j is offline.
- **Normalize evidence scores at the career-analysis boundary.** Existing evidence scoring deliberately stores proficiency from 0–100, while career targets are 0–1. Gap, readiness, recommendation, simulation, and learning path values use 0–1 so target comparisons are meaningful; skill summaries continue displaying stored percentages.
- **Decay freshness by evidence age.** The newest evidence timestamp feeds an exponential decay score with a one-year default half-life; no schema change or new dependency is needed.
- **Include missing prerequisite skills in learning paths.** A prerequisite outside the selected career's direct requirements still blocks learning, so the planner expands missing prerequisites and uses the existing 0.7 default career target as its completion threshold.
- **Keep recommendations deterministic.** Catalogued resources rank by weighted coverage of unmet skill requirements, with stable tie-breaking. Seed scripts create matching resources from the existing sample courses.
- **Make progress student-owned and idempotent per resource.** Reads, starts, and updates are filtered through the authenticated student's profile; a repeated start returns that student's existing progress row.
- **Keep what-if simulations transient.** A hypothetical score never writes evidence or skill records, and unknown/non-career skill IDs are rejected.
- **Enforce roles from the database.** JWTs carry the account role for clients, but server authorization reads the persisted role so a stale or altered claim cannot grant access. Student endpoints reject teacher/admin accounts.
- **Enforce teacher classroom scope in every student query.** Teacher detail and notes first prove classroom ownership. Placement analytics use SQL aggregates and return career-level rows only, never student identifiers.
- **Add an additive migration for role/classroom data.** The new migration upgrades older databases and checks existing metadata so fresh installs that already created the latest tables do not attempt duplicate columns.
- **Use direct bcrypt for password storage.** This preserves the existing bcrypt hash format and removes a Passlib/bcrypt version warning. Passwords are bounded to bcrypt's 72-byte input limit.
- **Keep SQLite useful for local development.** Connections allow FastAPI's worker threads and enable foreign keys, matching PostgreSQL constraint behavior more closely.
- **Keep uploads bounded and clean up failed writes.** The HTTP layer reads at most the configured size plus one byte; database failures remove the newly written file.
- **Run the frontend and API together in Compose.** The frontend proxies to the backend service by container name, and health checks gate startup order. Setup scripts apply migrations and seed the sample data.

## Verification notes

- Existing backend tests passed: 10 passed.
- Fresh SQLite migrations completed through revision `0002`, and the sample seed script populated a disposable database.
- Disposable API smoke checks passed for student analysis, recommendations, progress, teacher classroom access/notes, role denial, and admin aggregates.
- The Vite 8.3.1 production build passed using a temporary Node runtime; `npm audit` reported zero vulnerabilities after upgrading the Vite toolchain.
- Docker is unavailable in this environment, so the Compose launch itself could not be executed here.

## 2026-09-28 — full-project repair pass

- **Isolate the test suite from the developer database.** `backend/tests/conftest.py` points
  `DATABASE_URL`, `UPLOAD_DIR`, `JWT_SECRET`, and the Neo4j settings at a temporary directory before
  `app.config` is imported. The previous run depended on whatever schema `backend/edugraph.db`
  happened to contain, so a stale file made 7 of 16 tests fail with `no such column: users.role` even
  though the code was correct.
- **Replace the stale development database.** The committed `backend/edugraph.db` was a test byproduct
  (21 UUID test accounts, no catalogue rows, no `alembic_version`, missing `users.role` and
  `student_profiles.classroom_id`). It was rebuilt with `alembic upgrade head` and
  `python -m scripts.seed_database`, so the documented demo account and catalogue now exist locally.
  `*.db` and `backend/uploads/` are gitignored because both are regenerated, never committed.
- **Delete the broken frontend screens.** `frontend/src/pages/*.jsx` were unreferenced duplicates of the
  sections rendered by `App.jsx`, and every one of them referenced identifiers that do not exist
  (`gaps`, `skills`, `steps`, `readiness`, `careers`, `onSelect`, …), so importing one raised a
  `ReferenceError`. `App.jsx` remains the single workspace shell; `src/components`, `src/hooks`, and
  `src/utils` keep the reusable primitives. The dead `tailwind.config.js` went with them: the styles in
  `src/styles/index.css` are hand-written CSS and Tailwind is not a dependency.
- **Make the placeholder artifacts valid.** The three notebooks were 1-byte files that Jupyter cannot
  open; they now run against the derived snapshots and call the same algorithms the API serves. The
  empty `data/processed/*.json` and `data/synthetic/*.json` files are now real snapshots produced by the
  new `python -m scripts.export_catalogue`, which keeps PostgreSQL the system of record.
- **Do not ship duplicate or untestable deployment config.** `deployment/docker/*.Dockerfile` were empty
  copies of the working root Dockerfiles, `deployment/nginx/nginx.conf` was empty, and `neo4j/seed.cypher`
  was empty while `python -m scripts.seed_neo4j` already performs the projection. Those placeholders were
  removed rather than duplicated; `docker-compose.yml` with `backend/Dockerfile` and
  `frontend/Dockerfile` remains the documented and tested path.
- **Fix the dead skill alias.** `backend/scripts/seed_skills.py` mapped
  `"Natural Language Processing": ["NLP"]`, a key that matches no canonical skill name, so the alias was
  silently dropped. It now maps `"NLP": ["Natural Language Processing"]`, and the vocabulary gained the
  aliases the resume path actually needs (`Python 3`, `Structured Query Language`, `Postgres`,
  `statistical analysis`). `seed_skills` is idempotent and updates aliases on re-run.
- **Correct documentation drift.** The API specification claimed role-protected endpoints trust the JWT
  `role` claim; authorization reads the persisted role instead. The specification also now lists
  `GET /profile/ping`, and the README documents the test, snapshot, and notebook commands.

## Verification notes for the repair pass

- Full backend suite: 16 passed (`python -m pytest`), against a disposable database.
- Every documented route exercised on a throwaway copy of the seeded database: 73/73 checks passed,
  covering auth, profile subresources, upload → extract → commit, gap analysis, readiness,
  recommendations, learning path, curriculum gap, what-if, progress idempotency, graph degradation
  without Neo4j, teacher classroom scope, admin aggregates, and cross-role denials.
- Live run of the documented stack (`uvicorn app.main:app` + `npm run dev`) through the Vite proxy:
  23/23 checks passed signing in as the demo student account.
- Every frontend module served and transformed by Vite: 38/38; `npm run build` succeeded.
- All three notebooks executed cell by cell with no failures; their figures are recorded in
  `docs/reports/evaluation-results.md`.
- Docker and Neo4j remain unavailable in this environment, so Compose startup and the graph projection
  were not executed here.

## 2026-10-04 — role dashboards, verification, and demo seed

- **Admin scope stays aggregate/department-level.** The admin dashboard renders organisation
  totals (students, teachers, classrooms, career fields) and class sizes from
  `GET /admin/analytics/overview` and `GET /admin/analytics/classrooms`. It was deliberately not
  turned into a personalized or student-identifying view: the access-control contract keeps admin
  responses free of student names and individual evidence.
- **Frontend role allowlisting is a UX/navigation guard only.** `App.jsx` maps each role to its own
  sections, nav items, home section, and footer links (`SECTIONS_FOR_ROLE`, `NAV_FOR_ROLE`,
  `HOME_FOR_ROLE`, and the `go()` allowlist). These guards only stop accidental navigation; every
  protected request is re-authorized by the backend, which is the actual boundary.
- **Backend authorization re-authorizes every protected request.** `require_role()` depends on
  `get_current_user` for each request and reads the persisted account role, so a token minted before
  a role change (or a forged token with a `role` claim) cannot grant access. Cross-role calls return
  403 and unauthenticated calls return 401, as verified live below.
- **`GET /auth/me` reads the role from `users.role`.** The endpoint returns `id`, `email`,
  `full_name`, and the database role — never the JWT claim — and the TopNav shows `full_name` for
  all three roles (students previously displayed `profile.degree` in the nav; the real name from
  `/auth/me` is now used, per the acceptance criteria).
- **The seed provisions demo data for every role.** `python -m scripts.seed_database` now
  idempotently creates `rahul@example.com` (student), `teacher@example.com` (teacher),
  `admin@example.com` (`placement_admin`), a `Demo Classroom` assigned via
  `classrooms.teacher_user_id`, and Rahul's enrollment through `student_profiles.classroom_id` —
  the same tables and relationships the README's operator workflow documents. Re-running never
  duplicates users, classrooms, enrollments, or teacher assignments. No frontend-only or hardcoded
  demo data was introduced.
- **Footer links degrade to static text outside the role's scope.** `Footer`'s `allowLink` prop
  renders out-of-role destinations as plain text instead of dead buttons, for staff roles only.

## Verification notes for the role dashboard pass

- Backend suite before this work: **45 passed**. Final suite: **46 passed**
  (`python -m pytest`), including a new `tests/integration/test_seed_database.py` that proves the
  seed provisions all three roles, enrolls Rahul, and is idempotent. No existing test was removed
  or weakened.
- `npm run build` passed (49 modules, no warnings).
- **Browser verification completed** in real Firefox (headless, driven through geckodriver's
  WebDriver API with an ad-hoc harness kept outside the repository): **43/43 checks passed** across
  all three roles — sign-in for each seeded account, TopNav names matching in-page
  `GET /auth/me` (`Rahul Sharma`, `Priya Menon`, `Suresh Rao`), role-correct nav sets
  (student 5 items, teacher Dashboard+Students, admin Dashboard+Analytics), workspace eyebrows,
  backend-sourced dashboard data (Python/Statistics skills; Demo Classroom + "1 student";
  Students 2 / Teachers 1 / Classrooms 1 / Career fields 5), student blocked from staff nav and
  from teacher/admin endpoints (403) inside the browser, footer active-vs-static behavior per
  role, staff Refresh settling back to "API connected" with no error banner, and admin views
  containing no student names. Screenshots: `/tmp/edugraph_{student_dashboard,teacher_dashboard,
  teacher_students,admin_dashboard,admin_analytics}.png`.
- **Live API smoke tests passed** with real tokens from the running uvicorn server: `/auth/me`
  returns the correct identity + DB role for all three accounts; `GET /teacher/classrooms`
  returns `Demo Classroom` with `student_count: 1`; `GET /teacher/students` returns Rahul;
  `GET /admin/analytics/classrooms` returns class sizes without names;
  `GET /admin/analytics/overview` returns `total_students`, `total_teachers`, `total_classrooms`,
  `career_distribution` — exactly the keys the frontend consumes. Cross-role requests returned
  403, missing/garbage tokens 401.
- **Limitations / NOT VERIFIED (role-dashboard pass):** Docker/Compose startup and the
  Neo4j graph projection were not executed (unavailable in this environment; seed runs log
  "Student graph sync skipped"). There is still no admin UI for provisioning
  roles/classrooms — the seed script and operator/SQL workflow remain the intended mechanism.
  The browser harness lives in `/tmp` and is not part of the repository. The Refresh
  button's transient "Updating…" frame was not captured (the refetch resolves too fast), but
  the settled state was verified for both staff roles.

## 2026-10-04 — audit remediation (JWT, lint, CI, browser-in-repo, careers)

- **JWT secret fails closed in production, warns in development.** `app/config.py` now rejects
  empty/placeholder/short secrets; `validate_jwt_secret()` (called from the FastAPI lifespan in
  `app/main.py`) raises `RuntimeError` when `APP_ENV=production` and logs a one-time warning
  otherwise, so local SQLite development keeps working. No replacement secret is committed:
  `backend/.env` stays gitignored, `.env.example` documents generation via
  `secrets.token_urlsafe(48)`. Covered by `tests/unit/test_jwt_secret_guard.py` (6 tests).
- **Lint is enforced, not cosmetic.** Backend: Ruff (`ruff.toml`, E4/E7/E9/F/I/B;
  `requirements-dev.txt` pins `ruff>=0.9,<1.0` with no stray entries). Frontend: ESLint 9 flat
  config + `react` + `react-hooks` plugins, `npm run lint` clean. Fixes stayed minimal (unused
  imports, missing newlines, `useCallback`/`useEffect` deps in `App.jsx`); no unrelated rewrites.
- **CI runs the full gate.** `.github/workflows/ci.yml`: backend job (pip install → best-effort
  browser-stack boot → `ruff check` → `pytest`) plus frontend job (`npm ci` → `eslint` →
  `vite build`). Docker/Neo4j are not required in CI (SQLite + graceful graph degradation).
- **Browser journeys live in the repo.** `tests/browser/test_browser.py` ports the 43-check
  audit harness into four pytest tests (student 13, teacher 15, admin 15, plus a 401 auto-logout
  journey): stdlib-only WebDriver client, skip-guards when geckodriver/frontend/backend are
  absent, screenshots to `$EDUGRAPH_SHOTS_DIR`. The career/skill detail helpers
  (`careerApi.getCareer`, `skillApi.getSkill`) remain exported and the contract-test allowlist
  treats the detail routes as referenced — matching the committed HEAD state, which the suite
  validates green. Genuinely dead files (`SkillGapAnalysisView.jsx`,
  `common/{Button,ErrorMessage,Loading}.jsx`, `hooks/useCareer.js`) remain removed.
- **401 ends the session.** `services/api.js` fires a registered handler on 401 for any
  non-credential call; `AuthContext` wires it to `endSession`, clearing localStorage and
  returning to the landing page. Login/register 401s never trigger logout. Covered by the new
  in-repo `test_stale_token_auto_logout` browser journey plus backend expired-token tests.
- **Login is throttled in-process.** `app/core/rate_limit.py` (stdlib sliding window per client
  IP, 5 failures/15 min) gates `POST /api/auth/login` with `429 RATE_LIMITED` + `Retry-After`;
  success resets the key. The in-memory scope is documented in the module docstring and README —
  multi-worker deployments need shared storage. Covered by unit (fake clock, 6 tests) and
  integration (HTTP 429 flow, 3 tests) suites.
- **Expired tokens are covered.** `tests/integration/test_expired_token.py` mints past-`exp`
  JWTs and asserts `401 INVALID_TOKEN` on protected routes, with a fresh-token control.
- **API docs match the code.** `docs/api/api-specification.md` is a complete reference (~50
  endpoints): auth/rate-limit semantics, role matrix, status-code table, full method/path/schema
  table, and per-group notes. Claims verified: `POST /progress` exists and is idempotent,
  `careers`/`graph` accept `limit`/`offset`.
- **Career catalogue is 18 roles.** `scripts/seed_careers.py` grew from 5 to 18 careers with
  weighted `CareerSkill` edges (same idempotent `get_or_create` pattern); `seed_database.py`
  aims Rahul at "Data Analyst" with course+project evidence so readiness reports a real
  "developing" score instead of `not_enough_evidence`. Verified: re-seed is duplicate-free.
- **Docker config is internally consistent but still unexecuted here.** `docker-compose.yml`,
  both Dockerfiles, `.env` wiring, and new `.dockerignore` files were reviewed; the runtime
  (Compose up, Postgres migrations, image builds) remains NOT VERIFIED in this environment and
  is stated as such in the README.

## Verification notes for the audit-remediation pass

- Full backend suite: **70 passed** (`python -m pytest -p no:cacheprovider`), up from 46 —
  +6 JWT-guard, +6 rate-limiter unit, +4 expired-token, +3 rate-limit integration, +4 browser
  journeys (skipped without a live stack), +1 seed test refresh.
- `ruff check .` clean; `npm run lint` clean; `npm run build` clean (49 modules).
- Live browser suite against `uvicorn` + `npm run dev` + geckodriver: **4 passed in ~67s**.
- `git status` was audited file-by-file: working tree holds only the remediation changes above
  (functional seeds/tests/docs/CI/lint fixes); unrelated formatting-only churn in
  `backend/app/**` was reverted to HEAD. Nothing committed — awaiting explicit instruction.
