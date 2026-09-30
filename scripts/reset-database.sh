#!/usr/bin/env bash
set -euo pipefail

if [[ "${CONFIRM_RESET:-}" != "YES" ]]; then
  echo "This deletes the local PostgreSQL volume and all EduGraph data." >&2
  echo "Re-run with CONFIRM_RESET=YES to proceed." >&2
  exit 2
fi
repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root"
docker compose down --volumes
docker compose up -d postgres
until docker compose exec -T postgres sh -c 'pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"'; do sleep 2; done
docker compose up -d backend frontend
docker compose exec backend alembic upgrade head
docker compose exec backend python -m scripts.seed_database
