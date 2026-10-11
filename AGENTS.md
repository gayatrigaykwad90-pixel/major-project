# Project-First Agent Workflow

This file is the canonical workflow for AI agents working in this repository. Read it before acting on a task. Do not start implementation until you have understood the request and the relevant project code.

## Before changing anything

1. Read the full request and any applicable skill or repository instructions. Identify the requested behavior and its acceptance criteria.
2. Check `git status --short --branch`. Preserve all existing user changes; do not overwrite, stage, revert, or clean unrelated work.
3. Read the relevant sections of `README.md`, `DECISIONS.md`, and project documentation. Check for more-specific `AGENTS.md` files and `.clinerules/ponytail.md` when present.
4. Find the concrete implementation that owns the behavior. Trace the relevant flow across callers, services, data models, UI/API boundaries, and nearby tests as needed. Prefer focused inspection over broad repository tours.
5. Before editing, form a local hypothesis about the behavior and identify one focused check that could disprove it. If the code path is still unclear, inspect the nearest relevant caller, abstraction, or test.
6. Make the smallest root-cause change that follows established project patterns. Avoid unrelated refactors and dependencies.

## After changing anything

- Run the focused behavior test or check immediately after the first edit. Repair the same slice and rerun that check if needed.
- Run broader tests, lint, or builds when the change's scope requires them. Report checks that could not be run.
- Preserve user work and keep changes within the requested scope. Do not commit or push unless explicitly asked.
- Never commit secrets, local environment files, databases, uploads, caches, virtual environments, or build output.

## Project context

- Read `DECISIONS.md` before changing architecture or behavior that may conflict with documented choices.
- Backend code is under `backend/`; frontend code is under `frontend/`. Follow the local conventions and tests in the affected area.
- `.clinerules/ponytail.md` contains additional efficiency and root-cause guidance when available; this file supplements those rules.
