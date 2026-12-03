.PHONY: install test lint simulate run-api up down demo ui-install ui-test ui-dev

install:            ## Python venv with pinned dependencies
	python3 -m venv .venv
	.venv/bin/pip install -r requirements-dev.txt
	.venv/bin/pip install --no-deps -e .

test:               ## Python tests (in-memory exporters, no Docker)
	.venv/bin/pytest -v

lint:
	.venv/bin/ruff check src tests
	.venv/bin/ruff format --check src tests

simulate:           ## One-command demo: scenario + printed traces/metrics, no Docker
	.venv/bin/otel-starter simulate

run-api:            ## API on :8000 exporting to a collector on localhost:4317
	.venv/bin/uvicorn otel_starter.api.app:create_app --factory --reload --port 8000

up:                 ## Full stack in Docker
	docker compose up -d --build

down:
	docker compose down

demo:               ## Send the scenario to the API started by `make up`
	.venv/bin/otel-starter demo

ui-install:
	cd ui && npm ci

ui-test:
	cd ui && npm test

ui-dev:
	cd ui && npm run dev
