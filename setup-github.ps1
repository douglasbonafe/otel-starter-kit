# setup-github.ps1
# Run this from inside the otel-starter-kit folder to initialize git and create the GitHub repo.
# Prerequisites: git + GitHub CLI (gh) installed and authenticated.
# Install gh if needed: winget install --id GitHub.cli

param(
    [string]$RepoName = "otel-starter-kit",
    [string]$Description = "Production-ready OpenTelemetry Starter Kit — Tracing, Metrics, Logs, Dashboards",
    [switch]$Private
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "`n[otel-starter-kit] Setting up GitHub repository...`n" -ForegroundColor Cyan

# ── 1. Check prerequisites ────────────────────────────────────────────────────
foreach ($cmd in @("git", "gh")) {
    if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) {
        Write-Error "'$cmd' not found. Install it and re-run."
        exit 1
    }
}

# ── 2. Init git repo ──────────────────────────────────────────────────────────
Set-Location $Root

if (-not (Test-Path ".git")) {
    Write-Host "  Initializing git..." -ForegroundColor Gray
    git init -b main
} else {
    Write-Host "  Git already initialized." -ForegroundColor Gray
}

# ── 3. Stage and commit ───────────────────────────────────────────────────────
git add .

$status = git status --short
if ($status) {
    Write-Host "  Creating initial commit..." -ForegroundColor Gray
    git commit -m "feat: initial release of OpenTelemetry Starter Kit

- FastAPI backend with full OTEL SDK instrumentation (traces, metrics, logs)
- OTLP gRPC exporter for Jaeger, Prometheus and Loki
- Demo endpoints showing nested spans, exception recording, metric instruments
- Typer CLI: init / up / down / status / trace / metric / demo / logs
- Vue 3 + Vite UI: Dashboard, Traces, Metrics, Logs views
- Docker Compose stack: OTEL Collector, Jaeger, Prometheus, Loki, Grafana
- Grafana datasource provisioning (Prometheus, Loki, Jaeger)
- Detailed README with quick start, CLI reference, .env table, code examples"
} else {
    Write-Host "  Nothing to commit (tree is clean)." -ForegroundColor Gray
}

# ── 4. Create GitHub repo ─────────────────────────────────────────────────────
Write-Host "  Creating GitHub repository '$RepoName'..." -ForegroundColor Gray
$visibility = if ($Private) { "--private" } else { "--public" }

gh repo create $RepoName `
    --description $Description `
    $visibility `
    --source . `
    --remote origin `
    --push

Write-Host "`n[DONE] Repository created and pushed!" -ForegroundColor Green

# Print remote URL
$remoteUrl = git remote get-url origin
Write-Host "  Remote: $remoteUrl`n" -ForegroundColor Cyan
