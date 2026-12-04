$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "1/3 Starting PostgreSQL + pgvector (Docker)..." -ForegroundColor Cyan
Push-Location $Root
docker compose up -d

Write-Host "2/3 Checking Alembic migrations..." -ForegroundColor Cyan
Push-Location "$Root\backend"
.\.venv\Scripts\python.exe -m alembic upgrade head
Pop-Location

Write-Host "3/3 Starting FastAPI (8000) & Vite (5173)..." -ForegroundColor Cyan
$backendJob = Start-Job -ScriptBlock {
    param($dir)
    Set-Location $dir
    & "$dir\.venv\Scripts\uvicorn.exe" app.main:app --reload --port 8000 2>&1
} -ArgumentList "$Root\backend"

$frontendJob = Start-Job -ScriptBlock {
    param($dir)
    Set-Location $dir
    npm run dev 2>&1
} -ArgumentList "$Root\frontend"

Write-Host ""
Write-Host "Study + CP Brain is running!" -ForegroundColor Green
Write-Host "  Frontend: http://localhost:5173"
Write-Host "  Backend:  http://localhost:8000/docs"
Write-Host "Press Ctrl+C to stop both servers." -ForegroundColor Yellow

$ErrorActionPreference = "Continue"
try {
    while ($true) {
        Receive-Job -Job $backendJob -ErrorAction SilentlyContinue
        Receive-Job -Job $frontendJob -ErrorAction SilentlyContinue
        Start-Sleep -Milliseconds 500
    }
} finally {
    Stop-Job -Job $backendJob, $frontendJob -ErrorAction SilentlyContinue
    Remove-Job -Job $backendJob, $frontendJob -ErrorAction SilentlyContinue
    Pop-Location
}
