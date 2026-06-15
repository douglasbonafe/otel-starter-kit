.PHONY: up down status demo test lint install ui-install ui-dev

# ── Stack ──────────────────────────────────────────────────────────────────
up:
	otel-starter up

down:
	otel-starter down

status:
	otel-starter status

demo:
	otel-starter demo --runs 20

# ── Development ────────────────────────────────────────────────────────────
install:
	pip install -e ".[dev]"

run-api:
	uvicorn otel_starter.api.app:app --reload --host 0.0.0.0 --port 8000

ui-install:
	cd ui && npm install

ui-dev:
	cd ui && npm run dev

# ── Quality ────────────────────────────────────────────────────────────────
lint:
	ruff check src/

test:
	pytest tests/ -v

# ── Helpers ────────────────────────────────────────────────────────────────
logs:
	docker compose logs -f api otel-collector

jaeger:
	@echo "Opening Jaeger UI..."
	open http://localhost:16686 || xdg-open http://localhost:16686

grafana:
	@echo "Opening Grafana..."
	open http://localhost:3000 || xdg-open http://localhost:3000
