# Starts DocVerify AI on Windows WITHOUT Docker (for the usability test or a demo).
#
#   powershell -ExecutionPolicy Bypass -File scripts\run_local.ps1          # fast mock AI
#   powershell -ExecutionPolicy Bypass -File scripts\run_local.ps1 -Ollama  # real local model
#
# Opens three windows: AI service (port 8001), backend (port 8000) and frontend (port 5173).
# Then open http://localhost:5173 . Stop everything by closing the three windows.
# Data is kept in .local\ (SQLite database, uploads, knowledge base) and can be deleted.

param([switch]$Ollama, [string]$Model = "llama3.2:3b")

$ErrorActionPreference = "Continue"
$Root = Split-Path -Parent $PSScriptRoot
$Data = Join-Path $Root ".local"
New-Item -ItemType Directory -Force -Path $Data | Out-Null

function Have($cmd) { return [bool](Get-Command $cmd -ErrorAction SilentlyContinue) }
& py -3.12 --version *> $null
if ($LASTEXITCODE -ne 0) { Write-Host "Python 3.12 is needed: winget install -e --id Python.Python.3.12" -ForegroundColor Yellow; exit 1 }
if (-not (Have "npm")) { Write-Host "Node.js is needed: winget install -e --id OpenJS.NodeJS.LTS  (then open a new terminal)" -ForegroundColor Yellow; exit 1 }

function Venv($dir) {
    $venv = Join-Path $dir ".venv"
    if (-not (Test-Path (Join-Path $venv "Scripts\python.exe"))) {
        Write-Host "Creating $venv ..."
        & py -3.12 -m venv $venv
        & (Join-Path $venv "Scripts\python.exe") -m pip install -q -r (Join-Path $dir "requirements.txt")
    }
    return (Join-Path $venv "Scripts\python.exe")
}
$aiDir = Join-Path $Root "ai-service"
$beDir = Join-Path $Root "backend"
$feDir = Join-Path $Root "frontend"
$aiPy = Venv $aiDir
$bePy = Venv $beDir
if (-not (Test-Path (Join-Path $feDir "node_modules"))) { Push-Location $feDir; npm ci; Pop-Location }

$provider = if ($Ollama) { "ollama" } else { "mock" }
$embedding = if ($Ollama) { "fastembed" } else { "hash" }
$tess = "C:\Program Files\Tesseract-OCR\tesseract.exe"
$tessLine = if (Test-Path $tess) { "`$env:TESSERACT_CMD='$tess';" } else { "" }

$aiCmd = "cd '$aiDir'; `$env:LLM_PROVIDER='$provider'; `$env:LLM_MODEL='$Model'; " +
    "`$env:OLLAMA_URL='http://localhost:11434'; `$env:OLLAMA_PULL_ON_START='false'; " +
    "`$env:EMBEDDING_PROVIDER='$embedding'; `$env:EMBEDDING_CACHE_DIR='$Data\models'; " +
    "`$env:QDRANT_URL=':memory:'; `$env:KB_STORAGE_DIR='$Data\kb'; `$env:OCR_LANGUAGES='eng'; $tessLine " +
    "& '$aiPy' -m uvicorn app.main:app --port 8001"
$beCmd = "cd '$beDir'; `$env:DATABASE_URL='sqlite:///$($Data -replace '\\','/')/docverify.db'; " +
    "`$env:UPLOAD_DIR='$Data\uploads'; `$env:AI_SERVICE_URL='http://localhost:8001'; " +
    "& '$bePy' -m uvicorn app.main:app --port 8000"
$feCmd = "cd '$feDir'; npm run dev -- --port 5173"

Start-Process powershell -ArgumentList "-NoExit", "-Command", $aiCmd
Start-Sleep -Seconds 3
Start-Process powershell -ArgumentList "-NoExit", "-Command", $beCmd
Start-Process powershell -ArgumentList "-NoExit", "-Command", $feCmd
Write-Host "`nStarting ... open http://localhost:5173 in a few seconds." -ForegroundColor Green
Write-Host "Admin / reviewer login: admin@docverify.local / ChangeMe-Admin-123" -ForegroundColor Green
Write-Host "AI provider: $provider" -ForegroundColor Green
