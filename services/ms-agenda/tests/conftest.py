"""Fixtures de teste do ms-agenda.

Os testes rodam sem PostgreSQL e sem RabbitMQ:
- o banco é um SQLite (aiosqlite) em arquivo temporário, configurado via DATABASE_URL
  ANTES de importar a aplicação;
- os eventos publicados no RabbitMQ são capturados em memória (fixture `eventos`);
- chamadas HTTP entre microsserviços são simuladas com respx.
"""
import os
import sys
import tempfile
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

SERVICE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SERVICE_ROOT))

_TMP_DIR = tempfile.mkdtemp(prefix="ms-agenda-tests-")
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{Path(_TMP_DIR, 'test.db').as_posix()}"
os.environ["RABBITMQ_URL"] = "amqp://guest:guest@rabbitmq.invalid:5672/"
os.environ["JWT_SECRET_KEY"] = "chave-de-teste"
os.environ["JWT_ALGORITHM"] = "HS256"
os.environ["MS_UBS_URL"] = "http://ms-ubs.test"
os.environ["MS_SAUDE_URL"] = "http://ms-saude.test"
os.environ["ADMIN_INITIAL_EMAIL"] = "admin@example.com"
os.environ["ADMIN_INITIAL_PASSWORD"] = "admin-teste"

import httpx  # noqa: E402
import pytest  # noqa: E402
import pytest_asyncio  # noqa: E402
from jose import jwt  # noqa: E402

from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models.agenda import Agenda  # noqa: E402
from sqlalchemy import JSON  # noqa: E402

# O modelo usa ARRAY do PostgreSQL, que o SQLite não suporta: nos testes a coluna vira JSON.
Agenda.__table__.c.dias_atendimento.type = JSON()

PUBLISH_PATCH_TARGETS = ["app.api.v1.router", "app.consumers"]

JWT_SECRET = os.environ["JWT_SECRET_KEY"]
JWT_ALG = os.environ["JWT_ALGORITHM"]

UBS_A = uuid.UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
UBS_B = uuid.UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")


def make_token(role="ADMIN", ubs_id=None, user_id=None, email="user@example.com", expires_in=60, secret=None, **overrides):
    """Gera um JWT no mesmo formato emitido pelo ms-gestao."""
    payload = {
        "sub": str(user_id or uuid.uuid4()),
        "email": email,
        "role": role,
        "ubs_id": str(ubs_id) if ubs_id else None,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=expires_in),
    }
    payload.update(overrides)
    return jwt.encode(payload, secret or JWT_SECRET, algorithm=JWT_ALG)


def auth(role="ADMIN", ubs_id=None, **kwargs):
    return {"Authorization": f"Bearer {make_token(role, ubs_id, **kwargs)}"}


@pytest.fixture
def admin_headers():
    return auth("ADMIN")


@pytest.fixture
def func_a_headers():
    return auth("FUNCIONARIO_UBS", UBS_A)


@pytest.fixture
def func_b_headers():
    return auth("FUNCIONARIO_UBS", UBS_B)


@pytest_asyncio.fixture(autouse=True)
async def banco_limpo():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield


@pytest_asyncio.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.fixture(autouse=True)
def eventos(monkeypatch):
    """Captura os eventos que seriam publicados no RabbitMQ: lista de (routing_key, payload).

    É autouse para que nenhum teste tente abrir conexão real com o broker.
    """
    capturados = []

    async def fake_publish(routing_key, payload):
        capturados.append((routing_key, payload))

    for modulo in PUBLISH_PATCH_TARGETS:
        monkeypatch.setattr(modulo + ".publish_event", fake_publish)
    return capturados
