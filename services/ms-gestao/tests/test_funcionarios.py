import uuid

import httpx
import pytest
import respx
from sqlalchemy import select

from app.api.v1.router import verify_password
from app.database import AsyncSessionLocal
from app.models.gestao import ProfissionalGestao
from conftest import UBS_A, UBS_B, auth

URL = "/api/v1/gestao/funcionarios"
LOGIN = "/api/v1/auth/login"
MS_UBS = "http://ms-ubs.test"


def payload(**kw):
    base = {
        "nome": "Maria Silva",
        "email": "maria@example.com",
        "cpf": "12345678901",
        "senha": "senha123",
        "ubs_id": str(UBS_A),
    }
    base.update(kw)
    return base


@pytest.fixture
def ubs_ativa():
    """ms-ubs simulado: qualquer UBS consultada existe e está ativa."""
    with respx.mock(assert_all_called=False) as router:
        router.get(url__regex=rf"{MS_UBS}/api/v1/ubs/.+").mock(
            return_value=httpx.Response(200, json={"ativa": True})
        )
        yield router


async def cadastrar(client, headers, **kw):
    return await client.post(URL, json=payload(**kw), headers=headers)


# ---------- POST (Fase 2 / RF37 / RF39 / RN01) ----------

async def test_admin_cadastra_funcionario_vinculado_a_ubs(client, admin_headers, ubs_ativa, eventos):
    resp = await cadastrar(client, admin_headers)
    assert resp.status_code == 201
    body = resp.json()
    assert body["role"] == "FUNCIONARIO_UBS"
    assert body["ubs_id"] == str(UBS_A)
    assert body["ativo"] is True
    assert "senha" not in body and "senha_hash" not in body

    assert ubs_ativa.calls.call_count == 1
    assert [e[0] for e in eventos] == ["gestao.funcionario_criado"]
    assert eventos[0][1]["funcionario_id"] == body["id"]


async def test_senha_e_armazenada_com_hash_e_permite_login(client, admin_headers, ubs_ativa):
    await cadastrar(client, admin_headers)
    async with AsyncSessionLocal() as s:
        u = (await s.execute(select(ProfissionalGestao).where(ProfissionalGestao.email == "maria@example.com"))).scalar_one()
    assert u.senha_hash != "senha123"
    assert verify_password("senha123", u.senha_hash)

    resp = await client.post(LOGIN, json={"email": "maria@example.com", "senha": "senha123"})
    assert resp.status_code == 200
    assert resp.json()["ubs_id"] == str(UBS_A)


async def test_nao_admin_nao_cadastra(client, func_a_headers, ubs_ativa):
    resp = await cadastrar(client, func_a_headers)
    assert resp.status_code == 403
    assert ubs_ativa.calls.call_count == 0


async def test_cadastro_sem_token(client, ubs_ativa):
    resp = await client.post(URL, json=payload())
    assert resp.status_code in (401, 403)


async def test_ubs_inexistente_retorna_400(client, admin_headers, eventos):
    with respx.mock() as router:
        router.get(url__regex=rf"{MS_UBS}/api/v1/ubs/.+").mock(return_value=httpx.Response(404))
        resp = await cadastrar(client, admin_headers)
    assert resp.status_code == 400
    assert "RF39" in resp.json()["detail"]
    assert eventos == []


async def test_ubs_inativa_retorna_400(client, admin_headers):
    with respx.mock() as router:
        router.get(url__regex=rf"{MS_UBS}/api/v1/ubs/.+").mock(
            return_value=httpx.Response(200, json={"ativa": False})
        )
        resp = await cadastrar(client, admin_headers)
    assert resp.status_code == 400
    assert "inativa" in resp.json()["detail"]


async def test_ms_ubs_fora_do_ar_retorna_503(client, admin_headers):
    with respx.mock() as router:
        router.get(url__regex=rf"{MS_UBS}/api/v1/ubs/.+").mock(side_effect=httpx.ConnectError("recusada"))
        resp = await cadastrar(client, admin_headers)
    assert resp.status_code == 503


async def test_email_duplicado_409(client, admin_headers, ubs_ativa):
    assert (await cadastrar(client, admin_headers)).status_code == 201
    resp = await cadastrar(client, admin_headers, cpf="99999999999")
    assert resp.status_code == 409


async def test_cpf_duplicado_409(client, admin_headers, ubs_ativa):
    assert (await cadastrar(client, admin_headers)).status_code == 201
    resp = await cadastrar(client, admin_headers, email="outro@example.com")
    assert resp.status_code == 409


@pytest.mark.parametrize(
    "campo,valor",
    [
        ("email", "invalido"),
        ("senha", "123"),          # min_length=6
        ("nome", "ab"),            # min_length=3
        ("cpf", "123"),            # min_length=11
        ("ubs_id", "nao-uuid"),
    ],
)
async def test_validacoes_do_cadastro(client, admin_headers, ubs_ativa, campo, valor):
    resp = await cadastrar(client, admin_headers, **{campo: valor})
    assert resp.status_code == 422


async def test_ubs_id_e_obrigatorio(client, admin_headers, ubs_ativa):
    dados = payload()
    del dados["ubs_id"]
    resp = await client.post(URL, json=dados, headers=admin_headers)
    assert resp.status_code == 422


async def test_role_enviada_no_cadastro_e_ignorada(client, admin_headers, ubs_ativa):
    resp = await cadastrar(client, admin_headers, role="ADMIN")
    assert resp.status_code == 201
    assert resp.json()["role"] == "FUNCIONARIO_UBS"


# ---------- GET (RNF08) ----------

async def _seed_dois_funcionarios(client, admin_headers):
    a = (await cadastrar(client, admin_headers, nome="Ana A", email="a@example.com", cpf="11111111111", ubs_id=str(UBS_A))).json()
    b = (await cadastrar(client, admin_headers, nome="Bia B", email="b@example.com", cpf="22222222222", ubs_id=str(UBS_B))).json()
    return a, b


async def test_admin_lista_todos_e_filtra_por_ubs(client, admin_headers, ubs_ativa):
    await _seed_dois_funcionarios(client, admin_headers)

    todos = (await client.get(URL, headers=admin_headers)).json()
    assert [f["nome"] for f in todos] == ["Ana A", "Bia B"]

    so_b = (await client.get(URL, params={"ubs_id": str(UBS_B)}, headers=admin_headers)).json()
    assert [f["nome"] for f in so_b] == ["Bia B"]


async def test_funcionario_so_ve_colegas_da_propria_ubs(client, admin_headers, func_a_headers, ubs_ativa):
    await _seed_dois_funcionarios(client, admin_headers)
    resp = await client.get(URL, headers=func_a_headers)
    assert [f["nome"] for f in resp.json()] == ["Ana A"]

    # tentar filtrar por outra UBS não vaza dados
    resp = await client.get(URL, params={"ubs_id": str(UBS_B)}, headers=func_a_headers)
    assert [f["nome"] for f in resp.json()] == ["Ana A"]


async def test_filtro_apenas_ativos(client, admin_headers, ubs_ativa):
    a, _ = await _seed_dois_funcionarios(client, admin_headers)
    await client.patch(f"{URL}/{a['id']}", json={"ativo": False}, headers=admin_headers)

    ativos = (await client.get(URL, params={"apenas_ativos": "true"}, headers=admin_headers)).json()
    inativos = (await client.get(URL, params={"apenas_ativos": "false"}, headers=admin_headers)).json()
    assert [f["nome"] for f in ativos] == ["Bia B"]
    assert [f["nome"] for f in inativos] == ["Ana A"]


async def test_obter_funcionario_proprio_e_de_outra_ubs(client, admin_headers, func_a_headers, ubs_ativa):
    a, b = await _seed_dois_funcionarios(client, admin_headers)
    assert (await client.get(f"{URL}/{a['id']}", headers=func_a_headers)).status_code == 200
    resp = await client.get(f"{URL}/{b['id']}", headers=func_a_headers)
    assert resp.status_code == 403
    assert "RNF08" in resp.json()["detail"]
    assert (await client.get(f"{URL}/{b['id']}", headers=admin_headers)).status_code == 200


async def test_obter_funcionario_inexistente_404(client, admin_headers):
    assert (await client.get(f"{URL}/{uuid.uuid4()}", headers=admin_headers)).status_code == 404


async def test_listagem_exige_autenticacao(client):
    assert (await client.get(URL)).status_code in (401, 403)


# ---------- PATCH (RF38 / RN01 / RF39) ----------

async def test_admin_revoga_acesso_e_login_passa_a_ser_negado(client, admin_headers, ubs_ativa, eventos):
    f = (await cadastrar(client, admin_headers)).json()
    eventos.clear()
    resp = await client.patch(f"{URL}/{f['id']}", json={"ativo": False}, headers=admin_headers)
    assert resp.status_code == 200 and resp.json()["ativo"] is False
    assert eventos[0][0] == "gestao.funcionario_atualizado"
    assert eventos[0][1]["ativo"] is False

    login = await client.post(LOGIN, json={"email": "maria@example.com", "senha": "senha123"})
    assert login.status_code == 403


async def test_troca_de_senha_rehasheia(client, admin_headers, ubs_ativa):
    f = (await cadastrar(client, admin_headers)).json()
    resp = await client.patch(f"{URL}/{f['id']}", json={"senha": "nova-senha"}, headers=admin_headers)
    assert resp.status_code == 200
    assert "senha" not in resp.json()

    antiga = await client.post(LOGIN, json={"email": "maria@example.com", "senha": "senha123"})
    nova = await client.post(LOGIN, json={"email": "maria@example.com", "senha": "nova-senha"})
    assert antiga.status_code == 401
    assert nova.status_code == 200


async def test_mudanca_de_ubs_valida_ubs_no_ms_ubs(client, admin_headers, ubs_ativa):
    f = (await cadastrar(client, admin_headers)).json()
    chamadas_antes = ubs_ativa.calls.call_count
    resp = await client.patch(f"{URL}/{f['id']}", json={"ubs_id": str(UBS_B)}, headers=admin_headers)
    assert resp.status_code == 200
    assert resp.json()["ubs_id"] == str(UBS_B)
    assert ubs_ativa.calls.call_count == chamadas_antes + 1


async def test_mudanca_para_ubs_inexistente_400(client, admin_headers, ubs_ativa):
    f = (await cadastrar(client, admin_headers)).json()
    ubs_ativa.routes[0].mock(return_value=httpx.Response(404))  # a partir daqui o ms-ubs responde 404
    resp = await client.patch(f"{URL}/{f['id']}", json={"ubs_id": str(uuid.uuid4())}, headers=admin_headers)
    assert resp.status_code == 400


async def test_funcionario_ubs_nao_pode_ficar_sem_vinculo(client, admin_headers, ubs_ativa):
    f = (await cadastrar(client, admin_headers)).json()
    resp = await client.patch(f"{URL}/{f['id']}", json={"ubs_id": None}, headers=admin_headers)
    assert resp.status_code == 400
    assert "RN01" in resp.json()["detail"]
    # continua vinculado
    assert (await client.get(f"{URL}/{f['id']}", headers=admin_headers)).json()["ubs_id"] == str(UBS_A)


async def test_promover_a_admin_sem_ubs_e_permitido(client, admin_headers, ubs_ativa):
    f = (await cadastrar(client, admin_headers)).json()
    resp = await client.patch(f"{URL}/{f['id']}", json={"role": "ADMIN", "ubs_id": None}, headers=admin_headers)
    assert resp.status_code == 200
    assert resp.json()["role"] == "ADMIN"
    assert resp.json()["ubs_id"] is None


async def test_patch_funcionario_inexistente_404(client, admin_headers):
    resp = await client.patch(f"{URL}/{uuid.uuid4()}", json={"nome": "Qualquer"}, headers=admin_headers)
    assert resp.status_code == 404


async def test_patch_por_nao_admin_403(client, admin_headers, func_a_headers, ubs_ativa):
    f = (await cadastrar(client, admin_headers)).json()
    resp = await client.patch(f"{URL}/{f['id']}", json={"role": "ADMIN"}, headers=func_a_headers)
    assert resp.status_code == 403
    assert (await client.get(f"{URL}/{f['id']}", headers=admin_headers)).json()["role"] == "FUNCIONARIO_UBS"


async def test_patch_email_ja_utilizado_por_outro_funcionario(client, admin_headers, ubs_ativa):
    """Atualizar o e-mail para um já existente deve resultar em erro tratado (409), não em exceção não tratada."""
    a, b = await _seed_dois_funcionarios(client, admin_headers)
    resp = await client.patch(f"{URL}/{b['id']}", json={"email": "a@example.com"}, headers=admin_headers)
    assert resp.status_code == 409


async def test_patch_mantendo_o_proprio_email_nao_conflita(client, admin_headers, ubs_ativa):
    a, _ = await _seed_dois_funcionarios(client, admin_headers)
    resp = await client.patch(f"{URL}/{a['id']}", json={"email": "a@example.com", "nome": "Ana Atualizada"}, headers=admin_headers)
    assert resp.status_code == 200
    assert resp.json()["nome"] == "Ana Atualizada"


async def test_patch_para_email_livre_e_permitido(client, admin_headers, ubs_ativa):
    a, _ = await _seed_dois_funcionarios(client, admin_headers)
    resp = await client.patch(f"{URL}/{a['id']}", json={"email": "novo@example.com"}, headers=admin_headers)
    assert resp.status_code == 200 and resp.json()["email"] == "novo@example.com"
