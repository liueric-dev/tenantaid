.PHONY: setup db dev demo-api web test lint

setup:        ## install dependencies
	uv sync

db:           ## build var/tenant.db from data/ (safe to re-run; it replaces the file)
	uv run python scripts/build_db.py

dev:          ## run the API on port 8000
	uv run uvicorn app.main:app --reload --port 8000

demo-api:     ## run the API on port 8000 with the model and city records stubbed (no keys needed; needs make db)
	uv run python scripts/demo_server.py

web:          ## run the frontend dev server on port 5173 (proxies /api to port 8000)
	cd web && npm run dev

test:
	uv run pytest -q

lint:
	uv run ruff check .
