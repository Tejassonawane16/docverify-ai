# Runs the Phase 4 evaluation on Windows with a real local model (Ollama), without Docker.
#
#   powershell -ExecutionPolicy Bypass -File scripts\run_evaluation.ps1            # all 27 documents
#   powershell -ExecutionPolicy Bypass -File scripts\run_evaluation.ps1 -Quick     # first 12 documents
#
# What it does: checks Python 3.12, Ollama and Tesseract (installs them with winget if missing),
# downloads the model, installs the AI service's packages in a virtual environment and runs
# ai-service\evaluation\run_eval.py for the configurations A, B and C.
# LLM answers are cached, so you can stop with Ctrl+C and run the script again to continue.

param(
    [switch]$Quick,
    [string]$Model = "llama3.2:3b",
    [string]$Configs = "A,B,C"
)

$ErrorActionPreference = "Continue"  # native tools write progress to stderr; exit codes are checked
$Root = Split-Path -Parent $PSScriptRoot
$Ai = Join-Path $Root "ai-service"
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"

function Step($text) { Write-Host "`n==> $text" -ForegroundColor Magenta }
function Have($cmd) { return [bool](Get-Command $cmd -ErrorAction SilentlyContinue) }
function Install-WithWinget($id) {
    winget.exe install -e --id $id --accept-package-agreements --accept-source-agreements --silent
}

Step "Python 3.12"
$py = $null
if (Have "py") {
    & py -3.12 --version *> $null
    if ($LASTEXITCODE -eq 0) { $py = @("py", "-3.12") }
}
if (-not $py) {
    Write-Host "Python 3.12 not found - installing it with winget ..."
    Install-WithWinget "Python.Python.3.12"
    Write-Host "Python installed. Close this terminal, open a new one and run the script again." -ForegroundColor Yellow
    exit 1
}
& $py[0] $py[1] --version

Step "Ollama"
if (-not (Have "ollama")) {
    Write-Host "Ollama not found - installing it with winget ..."
    Install-WithWinget "Ollama.Ollama"
    Write-Host "Ollama installed. Close this terminal, open a new one and run the script again." -ForegroundColor Yellow
    exit 1
}
try { Invoke-RestMethod "http://localhost:11434/api/tags" -TimeoutSec 5 | Out-Null }
catch {
    Write-Host "Starting the Ollama server ..."
    Start-Process "ollama" -ArgumentList "serve" -WindowStyle Hidden
    Start-Sleep -Seconds 5
}
ollama pull $Model
if ($LASTEXITCODE -ne 0) { throw "Could not download the model $Model" }

Step "Tesseract OCR (for the 3 scanned documents)"
$tess = "C:\Program Files\Tesseract-OCR\tesseract.exe"
if (-not (Test-Path $tess) -and -not (Have "tesseract")) {
    Write-Host "Tesseract not found - installing it with winget ..."
    try { Install-WithWinget "UB-Mannheim.TesseractOCR" } catch { Write-Host "Could not install Tesseract; scans will be skipped." -ForegroundColor Yellow }
}
if (Test-Path $tess) { $env:TESSERACT_CMD = $tess }

Step "Python packages (virtual environment ai-service\.venv-eval)"
$venv = Join-Path $Ai ".venv-eval"
if (-not (Test-Path (Join-Path $venv "Scripts\python.exe"))) { & $py[0] $py[1] -m venv $venv }
$vpy = Join-Path $venv "Scripts\python.exe"
& $vpy -m pip install -q --upgrade pip
& $vpy -m pip install -q -r (Join-Path $Ai "requirements.txt")
if ($LASTEXITCODE -ne 0) { throw "pip install failed" }

Step "Evaluation ($Configs, model $Model)"
$evalArgs = @("-m", "evaluation.run_eval", "--provider", "ollama", "--model", $Model,
          "--ollama-url", "http://localhost:11434", "--embedding", "fastembed", "--configs", $Configs)
if ($Quick) { $evalArgs += @("--limit", "12") }
Push-Location $Ai
try { & $vpy @evalArgs; if ($LASTEXITCODE -ne 0) { throw "Evaluation failed (exit code $LASTEXITCODE)" } }
finally { Pop-Location }

$name = "ollama-" + ($Model -replace ":", "-")
$results = Join-Path $Ai "evaluation\results\$name"
$copy = Join-Path $HOME "Downloads\docverify_eval_results"
New-Item -ItemType Directory -Force -Path $copy | Out-Null
Copy-Item -Path (Join-Path $results "*") -Destination $copy -Recurse -Force
Write-Host "`nDone. Results: $results" -ForegroundColor Green
Write-Host "A copy is in $copy" -ForegroundColor Green
