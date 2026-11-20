#!/usr/bin/env bash
# Executa a suíte de testes automáticos dos 4 microsserviços (sem PostgreSQL e sem RabbitMQ).
# Cada serviço roda em um processo separado porque todos possuem um pacote chamado "app".
# Uso: ./run-tests.sh [ms-agenda ...]      PYTHON=.venv/bin/python ./run-tests.sh      COV=1 ./run-tests.sh
set -u
ROOT="$(cd "$(dirname "$0")" && pwd)"
PYTHON="${PYTHON:-python3}"
SERVICOS=("$@"); [ ${#SERVICOS[@]} -eq 0 ] && SERVICOS=(ms-gestao ms-ubs ms-saude ms-agenda)
FALHAS=()
for svc in "${SERVICOS[@]}"; do
  echo; echo "=== $svc ==="
  ARGS=(-m pytest -q); [ "${COV:-0}" = "1" ] && ARGS+=(--cov=app --cov-report=term-missing)
  (cd "$ROOT/services/$svc" && "$PYTHON" "${ARGS[@]}") || FALHAS+=("$svc")
done
if [ ${#FALHAS[@]} -gt 0 ]; then echo; echo "Falhas em: ${FALHAS[*]}"; exit 1; fi
echo; echo "Todos os testes passaram."
