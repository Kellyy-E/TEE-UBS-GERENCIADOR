import uuid
from datetime import datetime, timezone

import pytest
from jose import jwt
from sqlalchemy import select

from app.api.v1.router import hash_password, verify_password
from app.core.security import RoleGestao, create_access_token
from app.database import AsyncSessionLocal
from app.main import seed_admin_raiz
from app.models.gestao import ProfissionalGestao
from conftest import JWT_ALG, JWT_SECRET, UBS_A

LOGIN = "/api/v1/auth/login"


async def inserir_usuario(**kw):
    dados = dict(
        nome="Fulano de Tal",
        email="fulano@example.com",
        cpf="11122233344",
        senha_hash=hash_password("senha123"),
        role=RoleGestao.FUNCIONARIO_UBS,
        ubs_id=UBS_A,
        ativo=True,
    )
    dados.update(kw)
    async with AsyncSessionLocal() as s:
        u = ProfissionalGestao(**dados)
        s.add(u)
        await s.commit()
        await s.refresh(u)
        return u


# ---------- hash / token ----------

def test_hash_e_verificacao_de_senha():
    h = hash_password("segredo")
    assert h != "segredo"
    assert verify_password("segredo", h)
    assert not verify_password("outra", h)


def test_create_access_token_contem_claims_esperadas():
    uid = uuid.uuid4()
    token = create_access_token(uid, "a@b.com", RoleGestao.FUNCIONARIO_UBS, UBS_A)
    payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALG])
    assert payload["sub"] == str(uid)
    assert payload["email"] == "a@b.com"
    assert payload["role"] == "FUNCIONARIO_UBS"
    assert payload["ubs_id"] == str(UBS_A)
    assert payload["exp"] > datetime.now(timezone.utc).timestamp()


def test_token_do_admin_nao_tem_ubs():
    token = create_access_token(uuid.uuid4(), "a@b.com", RoleGestao.ADMIN, None)
    assert jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALG])["ubs_id"] is None


# ---------- login ----------

async def test_login_com_sucesso_devolve_token_utilizavel(client):
    u = await inserir_usuario()
    resp = await client.post(LOGIN, json={"email": u.email, "senha": "senha123"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["token_type"] == "bearer"
    assert body["role"] == "FUNCIONARIO_UBS"
    assert body["ubs_id"] == str(UBS_A)
    assert body["user_id"] == str(u.id)

    # o token emitido é aceito pelas rotas protegidas
    resp = await client.get(
        "/api/v1/gestao/funcionarios", headers={"Authorization": f"Bearer {body['access_token']}"}
    )
    assert resp.status_code == 200


async def test_login_senha_errada_401(client):
    u = await inserir_usuario()
    resp = await client.post(LOGIN, json={"email": u.email, "senha": "errada"})
    assert resp.status_code == 401


async def test_login_usuario_inexistente_401(client):
    resp = await client.post(LOGIN, json={"email": "nao@existe.com", "senha": "x"})
    assert resp.status_code == 401


async def test_login_conta_inativa_403(client):
    u = await inserir_usuario(ativo=False)
    resp = await client.post(LOGIN, json={"email": u.email, "senha": "senha123"})
    assert resp.status_code == 403


async def test_login_email_invalido_422(client):
    resp = await client.post(LOGIN, json={"email": "nao-e-email", "senha": "x"})
    assert resp.status_code == 422


# ---------- seed do administrador raiz (Fase 1 / RF34) ----------

async def _admins():
    async with AsyncSessionLocal() as s:
        return list((await s.execute(select(ProfissionalGestao))).scalars().all())


async def test_seed_cria_admin_com_credenciais_do_ambiente(client):
    await seed_admin_raiz()
    admins = await _admins()
    assert len(admins) == 1
    assert admins[0].email == "admin@example.com"
    assert admins[0].role == RoleGestao.ADMIN
    assert admins[0].ubs_id is None
    assert admins[0].ativo is True

    resp = await client.post(LOGIN, json={"email": "admin@example.com", "senha": "admin-teste"})
    assert resp.status_code == 200
    assert resp.json()["role"] == "ADMIN"


async def test_seed_e_idempotente():
    await seed_admin_raiz()
    await seed_admin_raiz()
    assert len(await _admins()) == 1


async def test_seed_normaliza_email_para_minusculo(monkeypatch):
    monkeypatch.setenv("ADMIN_INITIAL_EMAIL", "  Root@Example.COM ")
    await seed_admin_raiz()
    assert (await _admins())[0].email == "root@example.com"


async def test_seed_corrige_role_e_vinculo_sem_sobrescrever_senha_nem_bloqueio():
    u = await inserir_usuario(
        email="admin@example.com",
        cpf="99988877766",
        senha_hash=hash_password("senha-alterada"),
        role=RoleGestao.FUNCIONARIO_UBS,
        ubs_id=UBS_A,
        ativo=False,
    )
    await seed_admin_raiz()
    (admin,) = await _admins()
    assert admin.id == u.id
    assert admin.role == RoleGestao.ADMIN
    assert admin.ubs_id is None
    assert admin.ativo is False                              # bloqueio manual preservado
    assert verify_password("senha-alterada", admin.senha_hash)  # senha preservada


async def test_seed_escolhe_cpf_livre_quando_cpf_padrao_ja_existe():
    await inserir_usuario(cpf="00000000000")
    await seed_admin_raiz()
    cpfs = sorted(a.cpf for a in await _admins())
    assert cpfs == ["00000000000", "00000000001"]
