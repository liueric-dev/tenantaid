.PHONY: setup db dev test lint

setup:        ## install dependencies
	uv sync

db:           ## build var/tenant.db from data/ (safe to re-run; it replaces the file)
	uv run python scripts/build_db.py

dev:          ## run the API on port 8000
	uv run uvicorn app.main:app --reload --port 8000

test:
	uv run pytest -q

lint:
	uv run ruff check .
