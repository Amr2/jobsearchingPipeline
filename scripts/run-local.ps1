<#
.SYNOPSIS
Starts Docker PostgreSQL, ensures frontend build exists, and launches the local FastAPI UI server.
#>
param(
    [switch]$DevFrontend
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example. Add your GEMINI_API_KEY in .env or via the UI Gemini Settings modal." -ForegroundColor Yellow
}

Write-Host "Ensuring PostgreSQL container is running and healthy..." -ForegroundColor Cyan
docker compose up -d --wait

if (-not (Test-Path "backend/.venv")) {
    Write-Host "Installing backend Python dependencies with uv..." -ForegroundColor Cyan
    Push-Location backend
    uv sync
    Pop-Location
}

if (-not (Test-Path "frontend/node_modules")) {
    Write-Host "Installing frontend npm dependencies..." -ForegroundColor Cyan
    Push-Location frontend
    npm install
    Pop-Location
}

if (-not $DevFrontend -and -not (Test-Path "frontend/dist/index.html")) {
    Write-Host "Building frontend static bundle..." -ForegroundColor Cyan
    Push-Location frontend
    npm run build
    Pop-Location
}

Write-Host ""
Write-Host "Starting JobSearchingPipeline local server at http://127.0.0.1:8000 ..." -ForegroundColor Green
if ($DevFrontend) {
    Write-Host "In a second terminal, run: cd frontend; npm run dev (http://localhost:5173)" -ForegroundColor Cyan
}

Set-Location (Join-Path $RepoRoot "backend")
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
