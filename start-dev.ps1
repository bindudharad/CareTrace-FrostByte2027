<#
.SYNOPSIS
    Starts both the CareTrace FastAPI backend (port 8000) and Next.js frontend (port 3000).
#>

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$apiDir = Join-Path $root "services\api"
$webDir = Join-Path $root "apps\web"
$pythonExe = Join-Path $apiDir ".venv\Scripts\python.exe"

if (-not (Test-Path $pythonExe)) {
    Write-Host "Creating Python virtual environment and installing backend dependencies..." -ForegroundColor Cyan
    py -3.13 -m venv (Join-Path $apiDir ".venv")
    & $pythonExe -m pip install -r (Join-Path $apiDir "requirements.txt")
}

if (-not (Test-Path (Join-Path $webDir "node_modules"))) {
    Write-Host "Installing Next.js frontend dependencies..." -ForegroundColor Cyan
    Push-Location $webDir
    npm install
    Pop-Location
}

Write-Host "Starting CareTrace FastAPI backend on http://127.0.0.1:8000 ..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$apiDir'; & '$pythonExe' -m uvicorn app.main:app --reload --port 8000"

Write-Host "Starting CareTrace Next.js frontend on http://localhost:3000 ..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$webDir'; npm run dev"

Write-Host ""
Write-Host "CareTrace is launching!" -ForegroundColor Cyan
Write-Host "  Frontend : http://localhost:3000"
Write-Host "  API Docs : http://127.0.0.1:8000/docs"
Write-Host "  Eval Lab : http://localhost:3000/eval"
