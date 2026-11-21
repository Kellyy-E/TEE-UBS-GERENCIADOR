# Script de inicialização local (sem Docker para app/banco e sem Nginx)
# Mantém apenas o RabbitMQ em container e sobe os 4 microsserviços + Frontend Vite localmente.

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Python = Join-Path $Root ".venv\Scripts\python.exe"

if (-not (Test-Path $Python)) {
    Write-Host "Ambiente virtual .venv não encontrado. Crie com:" -ForegroundColor Red
    Write-Host "  python -m venv .venv"
    Write-Host "  .\.venv\Scripts\pip install -r services/ms-gestao/requirements.txt -r services/ms-ubs/requirements.txt -r services/ms-saude/requirements.txt -r services/ms-agenda/requirements.txt"
    exit 1
}

Write-Host "[1/3] Subindo RabbitMQ em container..." -ForegroundColor Cyan
Push-Location $Root
docker compose up -d rabbitmq
Pop-Location

Write-Host "[2/3] Iniciando os 4 microsserviços FastAPI..." -ForegroundColor Cyan
$services = @(
    @{ Name = "ms-gestao"; Port = 8001 },
    @{ Name = "ms-ubs";    Port = 8002 },
    @{ Name = "ms-saude";  Port = 8003 },
    @{ Name = "ms-agenda"; Port = 8004 }
)

foreach ($svc in $services) {
    $svcDir = Join-Path $Root "services\$($svc.Name)"
    Start-Process powershell -ArgumentList @(
        "-NoExit",
        "-Command",
        "`$Host.UI.RawUI.WindowTitle = '$($svc.Name) (:$($svc.Port))'; Set-Location '$svcDir'; & '$Python' -m uvicorn app.main:app --host 0.0.0.0 --port $($svc.Port) --reload"
    )
}

Write-Host "[3/3] Iniciando Frontend Web (Vite na porta 5173)..." -ForegroundColor Cyan
$frontDir = Join-Path $Root "frontend"
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "`$Host.UI.RawUI.WindowTitle = 'Frontend Vite (:5173)'; Set-Location '$frontDir'; npm run dev"
)

Write-Host ""
Write-Host "Tudo iniciado!" -ForegroundColor Green
Write-Host "  Frontend:  http://localhost:5173"
Write-Host "  ms-gestao: http://localhost:8001/docs"
Write-Host "  ms-ubs:    http://localhost:8002/docs"
Write-Host "  ms-saude:  http://localhost:8003/docs"
Write-Host "  ms-agenda: http://localhost:8004/docs"
Write-Host "  RabbitMQ:  http://localhost:15672 (guest / guest)"
