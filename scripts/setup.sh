#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root"
if [[ ! -f .env ]]; then
  echo "Create .env from .env.example and set Neon DATABASE_URL and private credentials first." >&2
  exit 1
fi
if ! grep -qx 'APP_ENV=development' .env; then
  echo "Refusing development setup: set APP_ENV=development in .env first." >&2
  exit 1
fi
if ! grep -qx 'ALLOW_DEMO_ACCOUNTS=true' .env; then
  echo "Demo seeding is opt-in. Set ALLOW_DEMO_ACCOUNTS=true only for an isolated local database." >&2
  exit 1
fi
if ! grep -qE '^DATABASE_URL=postgres(ql)?(\+psycopg)?://' .env; then
  echo "Set DATABASE_URL to your Neon PostgreSQL URL in .env first." >&2
  exit 1
fi
docker compose up -d --build backend frontend
docker compose exec backend alembic upgrade head
docker compose exec backend python -m scripts.seed_database
echo "EduGraph is available at http://localhost:5173 (API: http://localhost:8000)."
