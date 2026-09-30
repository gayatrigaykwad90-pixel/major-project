#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root"
if [[ ! -f .env ]]; then
  echo "Create .env from .env.example first: cp .env.example .env" >&2
  exit 1
fi
docker compose up --build
