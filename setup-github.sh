#!/usr/bin/env bash
# setup-github.sh — init git and create the GitHub repo (Linux/macOS)
# Prerequisites: git + gh CLI installed and authenticated.
set -euo pipefail

REPO_NAME="${1:-otel-starter-kit}"
DESCRIPTION="Production-ready OpenTelemetry Starter Kit — Tracing, Metrics, Logs, Dashboards"
VISIBILITY="${2:-public}"  # public | private

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

echo ""
echo "==> [otel-starter-kit] Setting up GitHub repository..."
echo ""

# Check prerequisites
for cmd in git gh; do
  command -v "$cmd" >/dev/null 2>&1 || { echo "Error: '$cmd' not found. Install it first."; exit 1; }
done

# Init git if needed
if [ ! -d ".git" ]; then
  echo "  Initializing git (branch: main)..."
  git init -b main
else
  echo "  Git already initialized."
fi

# Commit if there are changes
git add .
if ! git diff --cached --quiet; then
  echo "  Creating initial commit..."
  git commit -m "feat: initial release of OpenTelemetry Starter Kit

- FastAPI backend with full OTEL SDK instrumentation (traces, metrics, logs)
- OTLP gRPC exporter for Jaeger, Prometheus and Loki
- Demo endpoints showing nested spans, exception recording, metric instruments
- Typer CLI: init / up / down / status / trace / metric / demo / logs
- Vue 3 + Vite UI: Dashboard, Traces, Metrics, Logs views
- Docker Compose stack: OTEL Collector, Jaeger, Prometheus, Loki, Grafana
- Grafana datasource provisioning (Prometheus, Loki, Jaeger)
- Detailed README with quick start, CLI reference, .env table, code examples"
else
  echo "  Nothing to commit (tree is clean)."
fi

# Create repo on GitHub and push
echo "  Creating GitHub repository '$REPO_NAME' ($VISIBILITY)..."
gh repo create "$REPO_NAME" \
  --description "$DESCRIPTION" \
  "--${VISIBILITY}" \
  --source . \
  --remote origin \
  --push

echo ""
echo "==> [DONE] Repository created and pushed!"
echo "    Remote: $(git remote get-url origin)"
echo ""
