# Sobe o servidor local em http://localhost:8000 (usa .venv e .env, se existirem)
$raiz = Split-Path -Parent $PSScriptRoot
Set-Location $raiz
$py = Join-Path $raiz ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    Write-Host "Ambiente .venv não encontrado. Crie com: py -3.12 -m venv .venv ; .venv\Scripts\pip install -r requirements.txt" -ForegroundColor Red
    exit 1
}
if (-not $env:LLM_PROVIDER) { $env:LLM_PROVIDER = "fake" }
Write-Host "LLM_PROVIDER=$($env:LLM_PROVIDER)  ->  http://localhost:8000" -ForegroundColor Cyan
& $py -m uvicorn app.main:criar_app --factory --host 127.0.0.1 --port 8000
