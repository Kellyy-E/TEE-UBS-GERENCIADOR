import uuid

import httpx
import pytest
import respx
from pydantic import ValidationError

from app.models.saude import MAPA_MODULO_POR_ESPECIALIDADE, EspecialidadeSaude, ModuloAPS
from app.schemas.saude import ProfissionalSaudeCreate
from conftest import UBS_A, UBS_B, auth

URL = "/api/v1/saude/profissionais"
INTERNAL = "/internal/v1/profissionais"
MS_UBS = "http://ms-ubs.test"

_cpf_seq = iter(range(10_000_000_000, 99_999_999_999))
_reg_seq = iter(range(1, 1_000_000))


def payload(**kw):
    base = {
        "nome": "Dr. João Souza",
        "cpf": str(next(_cpf_seq)),
        "registro_conselho": f"CRM-PI {next(_reg_seq)}",
        "especialidade": "MEDICINA",
    }
    base.update(kw)
    return base


@pytest.fixture
def ubs_ativa():
    with respx.mock(assert_all_called=False) as router:
        router.get(url__regex=rf"{MS_UBS}/api/v1/ubs/.+").mock(
            return_value=httpx.Response(200, json={"ativa": True})
        )
        yield router


async def cadastrar(client, headers, **kw):
    return await client.post(URL, json=payload(**kw), headers=headers)


# ---------- schema (Seção 3.1) ----------

@pytest.mark.parametrize("esp,modulo", list(MAPA_MODULO_POR_ESPECIALIDADE.items()))
def test_schema_infere_modulo_da_especialidade(esp, modulo):
    p = ProfissionalSaudeCreate(nome="Fulano", cpf="12345678901", registro_conselho="REG-1", especialidade=esp)
    assert p.modulo == modulo


def test_mapa_modulo_por_especialidade():
    assert {e for e, m in MAPA_MODULO_POR_ESPECIALIDADE.items() if m == ModuloAPS.ESF} == {
        EspecialidadeSaude.MEDICINA, EspecialidadeSaude.ENFERMAGEM, EspecialidadeSaude.ODONTOLOGIA,
    }
    assert {e for e, m in MAPA_MODULO_POR_ESPECIALIDADE.items() if m == ModuloAPS.EMULTI} == {
        EspecialidadeSaude.PSICOLOGIA, EspecialidadeSaude.NUTRICAO,
    }


def test_schema_rejeita_modulo_incompativel_com_especialidade():
    with pytest.raises(ValidationError, match="Seção 3.1"):
        ProfissionalSaudeCreate(
            nome="Fulano", cpf="12345678901", registro_conselho="REG-1",
            especialidade="PSICOLOGIA", modulo="ESF",
        )


def test_schema_aceita_modulo_compativel():
    p = ProfissionalSaudeCreate(
        nome="Fulano", cpf="12345678901", registro_conselho="REG-1",
        especialidade="NUTRICAO", modulo="EMULTI",
    )
    assert p.modulo == ModuloAPS.EMULTI


# ---------- POST (Fase 3 / RF44 / RN01) ----------

async def test_health(client):
    assert (await client.get("/health")).json() == {"service": "ms-saude", "status": "ok"}


@pytest.mark.parametrize("esp,modulo", [(e.value, m.value) for e, m in MAPA_MODULO_POR_ESPECIALIDADE.items()])
async def test_funcionario_cadastra_profissional_na_propria_ubs(client, func_a_headers, ubs_ativa, eventos, esp, modulo):
    resp = await cadastrar(client, func_a_headers, especialidade=esp)
    assert resp.status_code == 201
    body = resp.json()
    assert body["ubs_id"] == str(UBS_A)
    assert body["modulo"] == modulo
    assert body["especialidade"] == esp
    assert body["ativo"] is True
    assert uuid.UUID(body["cadastrado_por_id"])  # auditoria RNF07
    assert [e[0] for e in eventos] == ["saude.profissional_cadastrado"]
    assert eventos[0][1]["modulo"] == modulo


async def test_funcionario_nao_consegue_cadastrar_em_outra_ubs(client, func_a_headers, ubs_ativa):
    resp = await cadastrar(client, func_a_headers, ubs_id=str(UBS_B))
    assert resp.status_code == 201
    assert resp.json()["ubs_id"] == str(UBS_A)  # ubs_id do payload é ignorado para FUNCIONARIO_UBS


async def test_admin_pode_cadastrar_profissional_sem_ubs(client, admin_headers, ubs_ativa, eventos):
    resp = await cadastrar(client, admin_headers)
    assert resp.status_code == 201
    assert resp.json()["ubs_id"] is None
    assert ubs_ativa.calls.call_count == 0  # sem UBS, não há o que validar no ms-ubs
    assert eventos[0][0] == "saude.profissional_cadastrado"
    assert eventos[0][1]["ubs_id"] is None


async def test_admin_cadastra_informando_ubs_id(client, admin_headers, ubs_ativa):
    resp = await cadastrar(client, admin_headers, ubs_id=str(UBS_B))
    assert resp.status_code == 201
    assert resp.json()["ubs_id"] == str(UBS_B)


async def test_funcionario_sem_vinculo_com_ubs_e_barrado(client):
    resp = await cadastrar(client, auth("FUNCIONARIO_UBS", None))
    assert resp.status_code == 403
    assert "RN01" in resp.json()["detail"]


async def test_cadastro_sem_token(client):
    resp = await client.post(URL, json=payload())
    assert resp.status_code in (401, 403)


async def test_modulo_incompativel_retorna_422(client, func_a_headers, ubs_ativa):
    resp = await cadastrar(client, func_a_headers, especialidade="NUTRICAO", modulo="ESF")
    assert resp.status_code == 422


async def test_cpf_duplicado_409(client, func_a_headers, ubs_ativa):
    assert (await cadastrar(client, func_a_headers, cpf="12345678901")).status_code == 201
    resp = await cadastrar(client, func_a_headers, cpf="12345678901")
    assert resp.status_code == 409


async def test_registro_conselho_duplicado_409_sem_diferenciar_maiusculas_e_espacos(client, func_a_headers, ubs_ativa):
    assert (await cadastrar(client, func_a_headers, registro_conselho="CRM-PI 777")).status_code == 201
    resp = await cadastrar(client, func_a_headers, registro_conselho="  crm-pi 777 ")
    assert resp.status_code == 409
    assert "registro" in resp.json()["detail"]


async def test_registro_conselho_e_unico_mesmo_entre_ubs_diferentes(client, func_a_headers, func_b_headers, ubs_ativa):
    assert (await cadastrar(client, func_a_headers, registro_conselho="CRM-PI 888")).status_code == 201
    assert (await cadastrar(client, func_b_headers, registro_conselho="CRM-PI 888")).status_code == 409


@pytest.mark.parametrize("campo,valor", [("nome", "ab"), ("cpf", "123"), ("registro_conselho", "x"), ("especialidade", "FISIOTERAPIA")])
async def test_validacoes(client, func_a_headers, ubs_ativa, campo, valor):
    resp = await cadastrar(client, func_a_headers, **{campo: valor})
    assert resp.status_code == 422


async def test_ubs_inexistente_400(client, func_a_headers, eventos):
    with respx.mock() as r:
        r.get(url__regex=rf"{MS_UBS}/api/v1/ubs/.+").mock(return_value=httpx.Response(404))
        resp = await cadastrar(client, func_a_headers)
    assert resp.status_code == 400 and "RF39" in resp.json()["detail"]
    assert eventos == []


async def test_ubs_inativa_400(client, func_a_headers):
    with respx.mock() as r:
        r.get(url__regex=rf"{MS_UBS}/api/v1/ubs/.+").mock(return_value=httpx.Response(200, json={"ativa": False}))
        resp = await cadastrar(client, func_a_headers)
    assert resp.status_code == 400 and "inativa" in resp.json()["detail"]


async def test_ms_ubs_fora_do_ar_503(client, func_a_headers):
    with respx.mock() as r:
        r.get(url__regex=rf"{MS_UBS}/api/v1/ubs/.+").mock(side_effect=httpx.ConnectError("recusada"))
        resp = await cadastrar(client, func_a_headers)
    assert resp.status_code == 503


# ---------- GET (RNF08) ----------

async def _popular(client, admin_headers):
    ids = {}
    for nome, esp, ubs in [
        ("Ana Médica", "MEDICINA", UBS_A),
        ("Beto Psicólogo", "PSICOLOGIA", UBS_A),
        ("Caio Nutri", "NUTRICAO", UBS_B),
    ]:
        r = await cadastrar(client, admin_headers, nome=nome, especialidade=esp, ubs_id=str(ubs))
        assert r.status_code == 201, r.text
        ids[nome] = r.json()["id"]
    return ids


async def test_funcionario_consulta_todos_os_profissionais_e_pode_filtrar_por_ubs(client, admin_headers, func_a_headers, ubs_ativa):
    await _popular(client, admin_headers)
    todos = [p["nome"] for p in (await client.get(URL, headers=func_a_headers)).json()]
    assert todos == ["Ana Médica", "Beto Psicólogo", "Caio Nutri"]  # profissionais de outras UBS ficam visíveis p/ consulta
    so_b = [p["nome"] for p in (await client.get(URL, params={"ubs_id": str(UBS_B)}, headers=func_a_headers)).json()]
    assert so_b == ["Caio Nutri"]


async def test_filtro_apenas_sem_ubs(client, admin_headers, ubs_ativa):
    await _popular(client, admin_headers)
    await cadastrar(client, admin_headers, nome="Dani Livre", especialidade="ENFERMAGEM")  # admin, sem UBS
    sem_ubs = (await client.get(URL, params={"apenas_sem_ubs": "true"}, headers=admin_headers)).json()
    assert [p["nome"] for p in sem_ubs] == ["Dani Livre"]
    assert sem_ubs[0]["ubs_id"] is None


async def test_admin_lista_tudo_e_filtra(client, admin_headers, ubs_ativa):
    await _popular(client, admin_headers)
    assert len((await client.get(URL, headers=admin_headers)).json()) == 3
    por_ubs = (await client.get(URL, params={"ubs_id": str(UBS_B)}, headers=admin_headers)).json()
    assert [p["nome"] for p in por_ubs] == ["Caio Nutri"]
    por_modulo = (await client.get(URL, params={"modulo": "EMULTI"}, headers=admin_headers)).json()
    assert [p["nome"] for p in por_modulo] == ["Beto Psicólogo", "Caio Nutri"]
    por_esp = (await client.get(URL, params={"especialidade": "MEDICINA"}, headers=admin_headers)).json()
    assert [p["nome"] for p in por_esp] == ["Ana Médica"]


async def test_listagem_oculta_inativos_por_padrao(client, admin_headers, ubs_ativa):
    ids = await _popular(client, admin_headers)
    await client.patch(f"{URL}/{ids['Ana Médica']}", json={"ativo": False}, headers=admin_headers)
    padrao = [p["nome"] for p in (await client.get(URL, headers=admin_headers)).json()]
    assert "Ana Médica" not in padrao
    todos = [p["nome"] for p in (await client.get(URL, params={"apenas_ativos": "false"}, headers=admin_headers)).json()]
    assert "Ana Médica" in todos


async def test_obter_profissional_de_outra_ubs_e_permitido_para_consulta(client, admin_headers, func_a_headers, ubs_ativa):
    ids = await _popular(client, admin_headers)
    assert (await client.get(f"{URL}/{ids['Ana Médica']}", headers=func_a_headers)).status_code == 200
    r = await client.get(f"{URL}/{ids['Caio Nutri']}", headers=func_a_headers)
    assert r.status_code == 200 and r.json()["ubs_id"] == str(UBS_B)


async def test_obter_profissional_inexistente_404(client, admin_headers):
    assert (await client.get(f"{URL}/{uuid.uuid4()}", headers=admin_headers)).status_code == 404


# ---------- rota interna (consumida pelo ms-agenda) ----------

async def test_rota_interna_nao_exige_token_e_retorna_inclusive_inativos(client, admin_headers, ubs_ativa):
    ids = await _popular(client, admin_headers)
    await client.patch(f"{URL}/{ids['Ana Médica']}", json={"ativo": False}, headers=admin_headers)
    resp = await client.get(f"{INTERNAL}/{ids['Ana Médica']}")
    assert resp.status_code == 200
    assert resp.json()["ativo"] is False
    assert resp.json()["ubs_id"] == str(UBS_A)


async def test_rota_interna_404(client):
    assert (await client.get(f"{INTERNAL}/{uuid.uuid4()}")).status_code == 404


# ---------- PATCH ----------

async def test_trocar_especialidade_recalcula_modulo(client, func_a_headers, ubs_ativa):
    p = (await cadastrar(client, func_a_headers, especialidade="MEDICINA")).json()
    assert p["modulo"] == "ESF"
    resp = await client.patch(f"{URL}/{p['id']}", json={"especialidade": "PSICOLOGIA"}, headers=func_a_headers)
    assert resp.status_code == 200
    assert resp.json()["especialidade"] == "PSICOLOGIA"
    assert resp.json()["modulo"] == "EMULTI"


async def test_desativar_publica_evento_uma_unica_vez(client, func_a_headers, ubs_ativa, eventos):
    p = (await cadastrar(client, func_a_headers)).json()
    eventos.clear()

    r = await client.patch(f"{URL}/{p['id']}", json={"ativo": False}, headers=func_a_headers)
    assert r.status_code == 200 and r.json()["ativo"] is False
    assert [e[0] for e in eventos] == ["saude.profissional_desativado"]
    assert eventos[0][1]["profissional_id"] == p["id"]
    assert eventos[0][1]["ubs_id"] == str(UBS_A)

    # desativar de novo não republica
    eventos.clear()
    await client.patch(f"{URL}/{p['id']}", json={"ativo": False}, headers=func_a_headers)
    assert eventos == []


async def test_atualizar_sem_desativar_nao_publica(client, func_a_headers, ubs_ativa, eventos):
    p = (await cadastrar(client, func_a_headers)).json()
    eventos.clear()
    r = await client.patch(f"{URL}/{p['id']}", json={"nome": "Novo Nome"}, headers=func_a_headers)
    assert r.json()["nome"] == "Novo Nome"
    assert eventos == []


async def test_reativar_nao_publica_desativacao(client, func_a_headers, ubs_ativa, eventos):
    p = (await cadastrar(client, func_a_headers)).json()
    await client.patch(f"{URL}/{p['id']}", json={"ativo": False}, headers=func_a_headers)
    eventos.clear()
    r = await client.patch(f"{URL}/{p['id']}", json={"ativo": True}, headers=func_a_headers)
    assert r.json()["ativo"] is True
    assert eventos == []


async def test_patch_de_profissional_de_outra_ubs_403(client, admin_headers, func_a_headers, ubs_ativa):
    ids = await _popular(client, admin_headers)
    r = await client.patch(f"{URL}/{ids['Caio Nutri']}", json={"nome": "Invasor"}, headers=func_a_headers)
    assert r.status_code == 403


async def test_patch_inexistente_404(client, admin_headers):
    r = await client.patch(f"{URL}/{uuid.uuid4()}", json={"nome": "Qualquer"}, headers=admin_headers)
    assert r.status_code == 404


# ---------- POST /{id}/vincular ----------

async def _profissional_sem_ubs(client, admin_headers, **kw):
    r = await cadastrar(client, admin_headers, **kw)
    assert r.status_code == 201 and r.json()["ubs_id"] is None
    return r.json()


async def test_funcionario_vincula_profissional_sem_ubs_a_propria_ubs(client, admin_headers, func_a_headers, ubs_ativa):
    p = await _profissional_sem_ubs(client, admin_headers)
    r = await client.post(f"{URL}/{p['id']}/vincular", headers=func_a_headers)
    assert r.status_code == 200
    assert r.json()["ubs_id"] == str(UBS_A)
    assert (await client.get(f"{URL}/{p['id']}", headers=func_a_headers)).json()["ubs_id"] == str(UBS_A)


async def test_funcionario_ignora_ubs_id_informado_ao_vincular(client, admin_headers, func_a_headers, ubs_ativa):
    p = await _profissional_sem_ubs(client, admin_headers)
    r = await client.post(f"{URL}/{p['id']}/vincular", params={"ubs_id": str(UBS_B)}, headers=func_a_headers)
    assert r.json()["ubs_id"] == str(UBS_A)


async def test_admin_vincula_informando_ubs_id(client, admin_headers, ubs_ativa):
    p = await _profissional_sem_ubs(client, admin_headers)
    r = await client.post(f"{URL}/{p['id']}/vincular", params={"ubs_id": str(UBS_B)}, headers=admin_headers)
    assert r.status_code == 200 and r.json()["ubs_id"] == str(UBS_B)


async def test_admin_sem_ubs_id_ao_vincular_400(client, admin_headers, ubs_ativa):
    p = await _profissional_sem_ubs(client, admin_headers)
    r = await client.post(f"{URL}/{p['id']}/vincular", headers=admin_headers)
    assert r.status_code == 400 and "Informe a UBS" in r.json()["detail"]


async def test_vincular_profissional_ja_vinculado_a_mesma_ubs_400(client, func_a_headers, ubs_ativa):
    p = (await cadastrar(client, func_a_headers)).json()
    r = await client.post(f"{URL}/{p['id']}/vincular", headers=func_a_headers)
    assert r.status_code == 400 and "já está vinculado a esta UBS" in r.json()["detail"]


async def test_profissional_de_outra_ubs_fica_bloqueado_para_vinculo_409(client, func_a_headers, func_b_headers, ubs_ativa):
    p = (await cadastrar(client, func_a_headers)).json()
    r = await client.post(f"{URL}/{p['id']}/vincular", headers=func_b_headers)
    assert r.status_code == 409 and "bloqueado" in r.json()["detail"]
    assert (await client.get(f"{URL}/{p['id']}", headers=func_a_headers)).json()["ubs_id"] == str(UBS_A)


async def test_vincular_a_ubs_inativa_400_e_nao_altera(client, admin_headers, func_a_headers):
    with respx.mock(assert_all_called=False) as r:
        r.get(url__regex=rf"{MS_UBS}/api/v1/ubs/.+").mock(return_value=httpx.Response(200, json={"ativa": False}))
        p = await _profissional_sem_ubs(client, admin_headers)
        resp = await client.post(f"{URL}/{p['id']}/vincular", headers=func_a_headers)
    assert resp.status_code == 400 and "inativa" in resp.json()["detail"]
    assert (await client.get(f"{URL}/{p['id']}", headers=admin_headers)).json()["ubs_id"] is None


async def test_vincular_com_ms_ubs_fora_do_ar_503(client, admin_headers, func_a_headers):
    p = await _profissional_sem_ubs(client, admin_headers)
    with respx.mock() as r:
        r.get(url__regex=rf"{MS_UBS}/api/v1/ubs/.+").mock(side_effect=httpx.ConnectError("recusada"))
        resp = await client.post(f"{URL}/{p['id']}/vincular", headers=func_a_headers)
    assert resp.status_code == 503


async def test_vincular_inexistente_404(client, func_a_headers):
    assert (await client.post(f"{URL}/{uuid.uuid4()}/vincular", headers=func_a_headers)).status_code == 404


async def test_vincular_exige_autenticacao(client):
    assert (await client.post(f"{URL}/{uuid.uuid4()}/vincular")).status_code in (401, 403)


# ---------- PATCH: regras novas ----------

async def test_funcionario_nao_edita_profissional_sem_ubs_403(client, admin_headers, func_a_headers, ubs_ativa):
    p = await _profissional_sem_ubs(client, admin_headers)
    r = await client.patch(f"{URL}/{p['id']}", json={"nome": "Invasor"}, headers=func_a_headers)
    assert r.status_code == 403


async def test_admin_move_profissional_de_ubs_validando_a_nova_ubs(client, admin_headers, ubs_ativa):
    p = await _profissional_sem_ubs(client, admin_headers)
    r = await client.patch(f"{URL}/{p['id']}", json={"ubs_id": str(UBS_B)}, headers=admin_headers)
    assert r.status_code == 200 and r.json()["ubs_id"] == str(UBS_B)
    assert ubs_ativa.calls.call_count == 1


async def test_funcionario_nao_consegue_trocar_ubs_do_profissional_via_patch(client, func_a_headers, ubs_ativa):
    p = (await cadastrar(client, func_a_headers)).json()
    r = await client.patch(f"{URL}/{p['id']}", json={"ubs_id": str(UBS_B), "nome": "Novo Nome"}, headers=func_a_headers)
    assert r.status_code == 200
    assert r.json()["ubs_id"] == str(UBS_A)  # ubs_id é ignorado para FUNCIONARIO_UBS
    assert r.json()["nome"] == "Novo Nome"


async def test_patch_registro_duplicado_409_e_proprio_registro_permitido(client, func_a_headers, ubs_ativa):
    a = (await cadastrar(client, func_a_headers, registro_conselho="CRM-PI 111")).json()
    b = (await cadastrar(client, func_a_headers, registro_conselho="CRM-PI 222")).json()
    r = await client.patch(f"{URL}/{b['id']}", json={"registro_conselho": "crm-pi 111"}, headers=func_a_headers)
    assert r.status_code == 409
    ok = await client.patch(f"{URL}/{a['id']}", json={"registro_conselho": "CRM-PI 111", "nome": "Mesmo Registro"}, headers=func_a_headers)
    assert ok.status_code == 200


async def test_desativar_profissional_sem_ubs_publica_evento_com_ubs_nula(client, admin_headers, ubs_ativa, eventos):
    p = await _profissional_sem_ubs(client, admin_headers)
    eventos.clear()
    r = await client.patch(f"{URL}/{p['id']}", json={"ativo": False}, headers=admin_headers)
    assert r.status_code == 200
    assert eventos[0][0] == "saude.profissional_desativado"
    assert eventos[0][1]["ubs_id"] is None
