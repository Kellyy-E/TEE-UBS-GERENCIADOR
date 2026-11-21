"""Carrega variáveis do arquivo .env do microsserviço (execução local sem Docker)."""
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False)