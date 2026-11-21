import uuid

import pytest

from conftest import auth, make_token

URL = "/api/v1/ubs"

UBS_PAYLOAD = {
    "cnes": "1234567",
    "nome": "UBS Centro",
    "endereco": "Rua das Flores, 100",
    "bairro": "Centro",
}


async def criar(client, headers, **overrides):
    resp = await client.post(URL, json={**UBS_PAYLOAD, **overrides}, headers=headers)
    return resp


async def test_health(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"service": "ms-ubs", "status": "ok"}


# ---------- POST /api/v1/ubs ----------

async def test_admin_cria_ubs_com_defaults_e_publica_evento(client, admin_headers, eventos):
    resp = await criar(client, admin_headers)
    assert resp.status_code == 201
    body = resp.json()
    assert uuid.UUID(body["id"])
    assert body["cnes"] == "1234567"
    assert body["cidade"] == "Picos"
    assert body["uf"] == "PI"
    assert body["horario_funcionamento"] == "Seg-Sex 07:00 às 17:00"
    assert body["ativa"] is True
    assert body["telefone"] is None

    assert [e[0] for e in eventos] == ["ubs.criada"]
    assert eventos[0][1]["ubs_id"] == body["id"]
    assert eventos[0][1]["cnes"] == "1234567"


async def test_cnes_duplicado_retorna_409_e_nao_publica(client, admin_headers, eventos):
    assert (await criar(client, admin_headers)).status_code == 201
    eventos.clear()
    resp = await criar(client, admin_headers, nome="Outra UBS")
    assert resp.status_code == 409
    assert "1234567" in resp.json()["detail"]
    assert eventos == []


async def test_funcionario_nao_pode_criar_ubs(client, func_a_headers):
    resp = await criar(client, func_a_headers)
    assert resp.status_code == 403


async def test_criar_sem_token_e_rejeitado(client):
    resp = await client.post(URL, json=UBS_PAYLOAD)
    assert resp.status_code in (401, 403)


@pytest.mark.parametrize(
    "campo,valor",
    [
        ("cnes", "123"),            # min_length=4
        ("nome", "ab"),             # min_length=3
        ("uf", "PIA"),              # max_length=2
        ("uf", "P"),                # min_length=2
    ],
)
async def test_validacao_de_campos(client, admin_headers, campo, valor):
    resp = await criar(client, admin_headers, **{campo: valor})
    assert resp.status_code == 422


async def test_campos_obrigatorios(client, admin_headers):
    resp = await client.post(URL, json={"cnes": "1234567"}, headers=admin_headers)
    assert resp.status_code == 422


# ---------- autenticação JWT ----------

async def test_token_invalido(client):
    resp = await client.post(URL, json=UBS_PAYLOAD, headers={"Authorization": "Bearer lixo"})
    assert resp.status_code == 401


async def test_token_expirado(client):
    headers = auth("ADMIN", expires_in=-5)
    resp = await client.post(URL, json=UBS_PAYLOAD, headers=headers)
    assert resp.status_code == 401


async def test_token_assinado_com_outra_chave(client):
    headers = auth("ADMIN", secret="outra-chave")
    resp = await client.post(URL, json=UBS_PAYLOAD, headers=headers)
    assert resp.status_code == 401


async def test_token_sem_sub(client):
    token = make_token("ADMIN", sub=None)
    resp = await client.post(URL, json=UBS_PAYLOAD, headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 401


async def test_token_com_role_desconhecida(client):
    headers = auth("SUPERUSER")
    resp = await client.post(URL, json=UBS_PAYLOAD, headers=headers)
    assert resp.status_code == 401


# ---------- GET ----------

async def test_listar_retorna_apenas_ativas_por_padrao_ordenado_por_nome(client, admin_headers):
    await criar(client, admin_headers, cnes="0000001", nome="UBS Zeta")
    await criar(client, admin_headers, cnes="0000002", nome="UBS Alfa")
    inativa = (await criar(client, admin_headers, cnes="0000003", nome="UBS Inativa")).json()
    await client.patch(f"{URL}/{inativa['id']}", json={"ativa": False}, headers=admin_headers)

    resp = await client.get(URL)  # listagem é pública
    assert resp.status_code == 200
    assert [u["nome"] for u in resp.json()] == ["UBS Alfa", "UBS Zeta"]

    resp = await client.get(URL, params={"apenas_ativas": "false"})
    assert [u["nome"] for u in resp.json()] == ["UBS Alfa", "UBS Inativa", "UBS Zeta"]


async def test_listar_vazio(client):
    resp = await client.get(URL)
    assert resp.status_code == 200
    assert resp.json() == []


async def test_obter_ubs_existente(client, admin_headers):
    criada = (await criar(client, admin_headers)).json()
    resp = await client.get(f"{URL}/{criada['id']}")
    assert resp.status_code == 200
    assert resp.json()["id"] == criada["id"]


async def test_obter_ubs_inexistente_404(client):
    resp = await client.get(f"{URL}/{uuid.uuid4()}")
    assert resp.status_code == 404


async def test_obter_ubs_com_id_invalido_422(client):
    resp = await client.get(f"{URL}/nao-e-uuid")
    assert resp.status_code == 422


# ---------- PATCH ----------

async def test_patch_atualiza_somente_campos_informados(client, admin_headers, eventos):
    criada = (await criar(client, admin_headers)).json()
    eventos.clear()

    resp = await client.patch(
        f"{URL}/{criada['id']}",
        json={"nome": "UBS Centro Renovada", "telefone": "89 3422-0000"},
        headers=admin_headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["nome"] == "UBS Centro Renovada"
    assert body["telefone"] == "89 3422-0000"
    assert body["bairro"] == "Centro"       # inalterado
    assert body["ativa"] is True            # inalterado
    assert body["cnes"] == "1234567"        # CNES não é atualizável

    assert eventos[0][0] == "ubs.atualizada"
    assert eventos[0][1]["ativa"] is True


async def test_patch_inativar_publica_evento_com_ativa_false(client, admin_headers, eventos):
    criada = (await criar(client, admin_headers)).json()
    eventos.clear()

    resp = await client.patch(f"{URL}/{criada['id']}", json={"ativa": False}, headers=admin_headers)
    assert resp.status_code == 200
    assert resp.json()["ativa"] is False
    assert eventos == [
        (
            "ubs.atualizada",
            {
                "ubs_id": criada["id"],
                "ativa": False,
                "atualizado_por": eventos[0][1]["atualizado_por"],
            },
        )
    ]


async def test_patch_ignora_cnes_enviado(client, admin_headers):
    criada = (await criar(client, admin_headers)).json()
    resp = await client.patch(f"{URL}/{criada['id']}", json={"cnes": "9999999"}, headers=admin_headers)
    assert resp.status_code == 200
    assert resp.json()["cnes"] == "1234567"


async def test_patch_ubs_inexistente_404(client, admin_headers):
    resp = await client.patch(f"{URL}/{uuid.uuid4()}", json={"nome": "Qualquer"}, headers=admin_headers)
    assert resp.status_code == 404


async def test_patch_por_funcionario_403(client, admin_headers, func_a_headers):
    criada = (await criar(client, admin_headers)).json()
    resp = await client.patch(f"{URL}/{criada['id']}", json={"nome": "Hack"}, headers=func_a_headers)
    assert resp.status_code == 403
    assert (await client.get(f"{URL}/{criada['id']}")).json()["nome"] == "UBS Centro"
