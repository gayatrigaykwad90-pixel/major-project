#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root"
if [[ ! -f .env ]]; then
  echo "Create .env from .env.example and set private credentials first." >&2
  exit 1
fi
docker compose up -d --build postgres backend frontend
docker compose exec backend alembic upgrade head
docker compose exec backend python -m scripts.seed_database
echo "EduGraph is available at http://localhost:5173 (API: http://localhost:8000)."
