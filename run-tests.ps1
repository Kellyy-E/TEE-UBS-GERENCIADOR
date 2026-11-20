# Executa a suíte de testes automáticos dos 4 microsserviços (sem PostgreSQL e sem RabbitMQ).
# Cada serviço roda em um processo separado porque todos possuem um pacote chamado "app".
#
# Uso:  .\run-tests.ps1            (todos os serviços)
#       .\run-tests.ps1 ms-agenda  (apenas um)
#       .\run-tests.ps1 -Cobertura (com relatório de cobertura)

param(
    [string]$Servico,
    [switch]$Cobertura
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) { $Python = "python" }

$services = if ($Servico) { @($Servico) } else { @("ms-gestao", "ms-ubs", "ms-saude", "ms-agenda") }
$falhas = @()

foreach ($svc in $services) {
    Write-Host "`n=== $svc ===" -ForegroundColor Cyan
    Push-Location (Join-Path $Root "services\$svc")
    $args = @("-m", "pytest", "-q")
    if ($Cobertura) { $args += @("--cov=app", "--cov-report=term-missing") }
    & $Python @args
    if ($LASTEXITCODE -ne 0) { $falhas += $svc }
    Pop-Location
}

if ($falhas.Count -gt 0) {
    Write-Host "`nFalhas em: $($falhas -join ', ')" -ForegroundColor Red
    exit 1
}
Write-Host "`nTodos os testes passaram." -ForegroundColor Green
