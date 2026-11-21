import uuid
from datetime import date, time

import httpx
import pytest
import respx
from pydantic import ValidationError
from sqlalchemy import select

from app.api.v1.router import gerar_turnos_periodo
from app.database import AsyncSessionLocal
from app.models.agenda import StatusTurno, TurnoAtendimento
from app.schemas.agenda import AgendaCreate, CancelamentoAgendaRequest
from conftest import UBS_A, UBS_B, auth

URL = "/api/v1/agendas"
MS_SAUDE = "http://ms-saude.test"
PROF_ID = uuid.UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc")

# 07/12/2026 é uma segunda-feira; até 13/12 há uma segunda, uma quarta e uma sexta.
SEMANA = {"data_inicio": "2026-12-07", "data_fim": "2026-12-13"}


def agenda_payload(**kw):
    base = {
        "profissional_saude_id": str(PROF_ID),
        "classificacao": "LIVRE",
        **SEMANA,
        "dias_atendimento": ["SEG", "QUA", "SEX"],
        "horario_inicio": "08:00:00",
        "horario_fim": "12:00:00",
        "quantidade_vagas": 10,
    }
    base.update(kw)
    return base


def profissional(**kw):
    base = {"id": str(PROF_ID), "ubs_id": str(UBS_A), "especialidade": "MEDICINA", "ativo": True}
    base.update(kw)
    return base


@pytest.fixture
def saude():
    """ms-saude simulado: rota interna devolve um médico ativo da UBS A."""
    with respx.mock(assert_all_called=False) as router:
        router.get(url__regex=rf"{MS_SAUDE}/internal/v1/profissionais/.+").mock(
            return_value=httpx.Response(200, json=profissional())
        )
        yield router


async def criar(client, headers, **kw):
    return await client.post(URL, json=agenda_payload(**kw), headers=headers)


# ---------- geração de turnos / schema ----------

def _schema(**kw):
    return AgendaCreate(**agenda_payload(**kw))


def test_gerar_turnos_apenas_nos_dias_selecionados():
    turnos = gerar_turnos_periodo(_schema())
    assert [t.data_turno for t in turnos] == [date(2026, 12, 7), date(2026, 12, 9), date(2026, 12, 11)]
    assert all(t.vagas_totais == t.vagas_disponiveis == 10 for t in turnos)
    assert all(t.status == StatusTurno.ATIVO for t in turnos)
    assert turnos[0].horario_inicio == time(8, 0) and turnos[0].horario_fim == time(12, 0)


def test_gerar_turnos_periodo_de_um_dia():
    turnos = gerar_turnos_periodo(_schema(data_inicio="2026-12-07", data_fim="2026-12-07"))
    assert len(turnos) == 1


def test_gerar_turnos_sem_dia_correspondente_retorna_vazio():
    # 07/12 (seg) a 08/12 (ter) com apenas SAB/DOM
    assert gerar_turnos_periodo(_schema(data_fim="2026-12-08", dias_atendimento=["SAB", "DOM"])) == []


def test_gerar_turnos_periodo_de_um_mes():
    turnos = gerar_turnos_periodo(_schema(data_inicio="2026-12-01", data_fim="2026-12-31", dias_atendimento=["TER"]))
    assert [t.data_turno.weekday() for t in turnos] == [1] * 5  # terças: 1, 8, 15, 22, 29


def test_schema_normaliza_dias_para_maiusculo():
    assert _schema(dias_atendimento=["seg", "Qua"]).dias_atendimento == ["SEG", "QUA"]


@pytest.mark.parametrize(
    "kw,msg",
    [
        ({"data_inicio": "2026-12-10", "data_fim": "2026-12-09"}, "data_fim"),
        ({"horario_inicio": "12:00:00", "horario_fim": "08:00:00"}, "horario_fim"),
        ({"horario_inicio": "08:00:00", "horario_fim": "08:00:00"}, "horario_fim"),
        ({"dias_atendimento": ["SEG", "XYZ"]}, "inválidos"),
        ({"dias_atendimento": []}, None),
        ({"quantidade_vagas": 0}, None),
        ({"quantidade_vagas": 201}, None),
        ({"duracao_agenda_minutos": 4}, None),
        ({"duracao_agenda_minutos": 241}, None),
        ({"classificacao": "VIP"}, None),
    ],
)
def test_schema_rejeita_dados_invalidos(kw, msg):
    with pytest.raises(ValidationError) as exc:
        _schema(**kw)
    if msg:
        assert msg in str(exc.value)


def test_cancelamento_parcial_exige_turnos_ids():
    with pytest.raises(ValidationError):
        CancelamentoAgendaRequest(cancelamento_total=False, motivo="motivo válido")
    assert CancelamentoAgendaRequest(cancelamento_total=False, turnos_ids=[uuid.uuid4()], motivo="motivo válido")


def test_cancelamento_exige_motivo_com_5_a_255_caracteres():
    with pytest.raises(ValidationError):
        CancelamentoAgendaRequest(motivo="abc")
    with pytest.raises(ValidationError):
        CancelamentoAgendaRequest(motivo="x" * 256)


# ---------- POST /agendas (RF01-RF03, RN02) ----------

async def test_health(client):
    assert (await client.get("/health")).json() == {"service": "ms-agenda", "status": "ok"}


async def test_funcionario_abre_agenda_com_turnos_e_evento(client, func_a_headers, saude, eventos):
    resp = await criar(client, func_a_headers)
    assert resp.status_code == 201
    body = resp.json()
    assert body["status"] == "AGENDA_ABERTA"
    assert body["ubs_id"] == str(UBS_A)
    assert body["modulo"] == "ESF"                 # inferido da especialidade MEDICINA
    assert body["especialidade"] == "MEDICINA"
    assert body["classificacao"] == "LIVRE"
    assert body["dias_atendimento"] == ["SEG", "QUA", "SEX"]
    assert len(body["turnos"]) == 3
    assert {t["data_turno"] for t in body["turnos"]} == {"2026-12-07", "2026-12-09", "2026-12-11"}
    assert all(t["vagas_totais"] == 10 == t["vagas_disponiveis"] for t in body["turnos"])
    assert body["duracao"] == "SEMANAL" and body["duracao_agenda_minutos"] == 30  # defaults

    assert [e[0] for e in eventos] == ["agenda.aberta"]
    assert eventos[0][1]["total_turnos"] == 3
    assert eventos[0][1]["agenda_id"] == body["id"]

    # consultou o profissional na rota interna do ms-saude
    assert saude.calls.call_count == 1
    assert str(PROF_ID) in str(saude.calls.last.request.url)


async def test_abrir_imediatamente_false_cria_rascunho(client, func_a_headers, saude):
    resp = await criar(client, func_a_headers, abrir_imediatamente=False)
    assert resp.status_code == 201
    assert resp.json()["status"] == "RASCUNHO"


async def test_modulo_informado_compativel_e_aceito(client, func_a_headers, saude):
    assert (await criar(client, func_a_headers, modulo="ESF")).status_code == 201


async def test_modulo_incompativel_com_especialidade_400(client, func_a_headers, saude):
    resp = await criar(client, func_a_headers, modulo="EMULTI")
    assert resp.status_code == 400
    assert "Incompatibilidade de módulo" in resp.json()["detail"]


async def test_especialidade_emulti_gera_modulo_emulti(client, func_a_headers):
    with respx.mock() as r:
        r.get(url__regex=rf"{MS_SAUDE}/internal/.+").mock(
            return_value=httpx.Response(200, json=profissional(especialidade="NUTRICAO"))
        )
        resp = await criar(client, func_a_headers)
    assert resp.status_code == 201
    assert resp.json()["modulo"] == "EMULTI"


@pytest.mark.parametrize("classificacao", ["LIVRE", "GESTANTE", "DOENCA_CRONICA", "CRIANCA", "PUERPERA"])
async def test_todas_as_classificacoes_sao_aceitas(client, func_a_headers, saude, classificacao):
    resp = await criar(client, func_a_headers, classificacao=classificacao)
    assert resp.status_code == 201 and resp.json()["classificacao"] == classificacao


async def test_classificacao_e_obrigatoria(client, func_a_headers, saude):
    dados = agenda_payload()
    del dados["classificacao"]
    assert (await client.post(URL, json=dados, headers=func_a_headers)).status_code == 422


async def test_periodo_sem_nenhum_dia_correspondente_400(client, func_a_headers, saude):
    resp = await criar(client, func_a_headers, data_fim="2026-12-08", dias_atendimento=["SAB"])
    assert resp.status_code == 400
    assert "Nenhum turno" in resp.json()["detail"]


async def test_profissional_de_outra_ubs_403(client, func_b_headers, saude):
    resp = await criar(client, func_b_headers)  # profissional pertence à UBS A
    assert resp.status_code == 403
    assert "RN01" in resp.json()["detail"]


async def test_profissional_inativo_400(client, func_a_headers):
    with respx.mock() as r:
        r.get(url__regex=rf"{MS_SAUDE}/internal/.+").mock(
            return_value=httpx.Response(200, json=profissional(ativo=False))
        )
        resp = await criar(client, func_a_headers)
    assert resp.status_code == 400 and "inativo" in resp.json()["detail"]


async def test_profissional_inexistente_400(client, func_a_headers):
    with respx.mock() as r:
        r.get(url__regex=rf"{MS_SAUDE}/internal/.+").mock(return_value=httpx.Response(404))
        resp = await criar(client, func_a_headers)
    assert resp.status_code == 400


async def test_ms_saude_fora_do_ar_503(client, func_a_headers):
    with respx.mock() as r:
        r.get(url__regex=rf"{MS_SAUDE}/internal/.+").mock(side_effect=httpx.ConnectError("recusada"))
        resp = await criar(client, func_a_headers)
    assert resp.status_code == 503


async def test_admin_precisa_informar_ubs_id(client, admin_headers, saude):
    resp = await criar(client, admin_headers)
    assert resp.status_code == 400 and "ubs_id" in resp.json()["detail"]
    ok = await criar(client, admin_headers, ubs_id=str(UBS_A))
    assert ok.status_code == 201 and ok.json()["ubs_id"] == str(UBS_A)


async def test_criar_agenda_sem_token(client):
    assert (await client.post(URL, json=agenda_payload())).status_code in (401, 403)


# ---------- PATCH /{id}/abrir (RF01) ----------

async def test_abrir_rascunho(client, func_a_headers, saude):
    ag = (await criar(client, func_a_headers, abrir_imediatamente=False)).json()
    resp = await client.patch(f"{URL}/{ag['id']}/abrir", headers=func_a_headers)
    assert resp.status_code == 200 and resp.json()["status"] == "AGENDA_ABERTA"


async def test_abrir_agenda_ja_aberta_400(client, func_a_headers, saude):
    ag = (await criar(client, func_a_headers)).json()
    resp = await client.patch(f"{URL}/{ag['id']}/abrir", headers=func_a_headers)
    assert resp.status_code == 400 and "RASCUNHO" in resp.json()["detail"]


async def test_abrir_agenda_inexistente_404(client, func_a_headers):
    assert (await client.patch(f"{URL}/{uuid.uuid4()}/abrir", headers=func_a_headers)).status_code == 404


async def test_abrir_agenda_de_outra_ubs_403(client, func_a_headers, func_b_headers, saude):
    ag = (await criar(client, func_a_headers, abrir_imediatamente=False)).json()
    resp = await client.patch(f"{URL}/{ag['id']}/abrir", headers=func_b_headers)
    assert resp.status_code == 403


# ---------- POST /{id}/cancelar (RF04, RN10, RF21, RNF07) ----------

async def test_cancelamento_total(client, func_a_headers, saude, eventos):
    ag = (await criar(client, func_a_headers)).json()
    eventos.clear()
    resp = await client.post(
        f"{URL}/{ag['id']}/cancelar",
        json={"cancelamento_total": True, "motivo": "Profissional em férias"},
        headers=func_a_headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "CANCELADA_TOTALMENTE"
    assert body["motivo_cancelamento"] == "Profissional em férias"
    assert body["cancelado_por_funcionario_id"] is not None   # auditoria RNF07
    assert all(t["status"] == "CANCELADO" and t["vagas_disponiveis"] == 0 for t in body["turnos"])
    assert "PEC" in body["orientacao_pec"]                    # RF21

    assert [e[0] for e in eventos] == ["agenda.cancelada"]
    assert eventos[0][1]["cancelamento_total"] is True
    assert len(eventos[0][1]["turnos_cancelados_ids"]) == 3


async def test_cancelamento_parcial_cancela_apenas_turnos_indicados(client, func_a_headers, saude, eventos):
    ag = (await criar(client, func_a_headers)).json()
    alvo = ag["turnos"][0]["id"]
    eventos.clear()
    resp = await client.post(
        f"{URL}/{ag['id']}/cancelar",
        json={"cancelamento_total": False, "turnos_ids": [alvo], "motivo": "Feriado municipal"},
        headers=func_a_headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "CANCELADA_PARCIALMENTE"
    por_id = {t["id"]: t for t in body["turnos"]}
    assert por_id[alvo]["status"] == "CANCELADO" and por_id[alvo]["vagas_disponiveis"] == 0
    assert sum(t["status"] == "ATIVO" for t in body["turnos"]) == 2
    assert eventos[0][1]["turnos_cancelados_ids"] == [alvo]
    assert eventos[0][1]["cancelamento_total"] is False


async def test_cancelamento_parcial_de_todos_os_turnos_vira_total(client, func_a_headers, saude):
    ag = (await criar(client, func_a_headers)).json()
    resp = await client.post(
        f"{URL}/{ag['id']}/cancelar",
        json={"cancelamento_total": False, "turnos_ids": [t["id"] for t in ag["turnos"]], "motivo": "Unidade fechada"},
        headers=func_a_headers,
    )
    assert resp.status_code == 200 and resp.json()["status"] == "CANCELADA_TOTALMENTE"


async def test_cancelamentos_parciais_sucessivos(client, func_a_headers, saude):
    ag = (await criar(client, func_a_headers)).json()
    t = [x["id"] for x in ag["turnos"]]
    r1 = await client.post(f"{URL}/{ag['id']}/cancelar", json={"cancelamento_total": False, "turnos_ids": [t[0]], "motivo": "Primeiro motivo"}, headers=func_a_headers)
    assert r1.json()["status"] == "CANCELADA_PARCIALMENTE"
    r2 = await client.post(f"{URL}/{ag['id']}/cancelar", json={"cancelamento_total": False, "turnos_ids": [t[1]], "motivo": "Segundo motivo"}, headers=func_a_headers)
    assert r2.status_code == 200 and r2.json()["status"] == "CANCELADA_PARCIALMENTE"
    # turno já cancelado não pode ser cancelado de novo
    r3 = await client.post(f"{URL}/{ag['id']}/cancelar", json={"cancelamento_total": False, "turnos_ids": [t[0]], "motivo": "Terceiro motivo"}, headers=func_a_headers)
    assert r3.status_code == 400


async def test_cancelamento_parcial_com_turno_de_outra_agenda_400(client, func_a_headers, saude):
    ag = (await criar(client, func_a_headers)).json()
    resp = await client.post(
        f"{URL}/{ag['id']}/cancelar",
        json={"cancelamento_total": False, "turnos_ids": [str(uuid.uuid4())], "motivo": "Motivo qualquer"},
        headers=func_a_headers,
    )
    assert resp.status_code == 400
    # nada foi alterado
    atual = (await client.get(URL, headers=func_a_headers)).json()[0]
    assert atual["status"] == "AGENDA_ABERTA"


async def test_cancelamento_parcial_sem_turnos_ids_422(client, func_a_headers, saude):
    ag = (await criar(client, func_a_headers)).json()
    resp = await client.post(f"{URL}/{ag['id']}/cancelar", json={"cancelamento_total": False, "motivo": "Motivo qualquer"}, headers=func_a_headers)
    assert resp.status_code == 422


async def test_cancelamento_exige_motivo(client, func_a_headers, saude):
    ag = (await criar(client, func_a_headers)).json()
    assert (await client.post(f"{URL}/{ag['id']}/cancelar", json={}, headers=func_a_headers)).status_code == 422
    assert (await client.post(f"{URL}/{ag['id']}/cancelar", json={"motivo": "abc"}, headers=func_a_headers)).status_code == 422


async def test_nao_cancela_agenda_ja_cancelada(client, func_a_headers, saude):
    ag = (await criar(client, func_a_headers)).json()
    corpo = {"motivo": "Motivo válido"}
    assert (await client.post(f"{URL}/{ag['id']}/cancelar", json=corpo, headers=func_a_headers)).status_code == 200
    resp = await client.post(f"{URL}/{ag['id']}/cancelar", json=corpo, headers=func_a_headers)
    assert resp.status_code == 400


async def test_nao_cancela_rascunho(client, func_a_headers, saude):
    ag = (await criar(client, func_a_headers, abrir_imediatamente=False)).json()
    resp = await client.post(f"{URL}/{ag['id']}/cancelar", json={"motivo": "Motivo válido"}, headers=func_a_headers)
    assert resp.status_code == 400 and "abertas" in resp.json()["detail"]


async def test_cancelar_agenda_de_outra_ubs_403(client, func_a_headers, func_b_headers, saude):
    ag = (await criar(client, func_a_headers)).json()
    resp = await client.post(f"{URL}/{ag['id']}/cancelar", json={"motivo": "Motivo válido"}, headers=func_b_headers)
    assert resp.status_code == 403
    assert (await client.get(URL, headers=func_a_headers)).json()[0]["status"] == "AGENDA_ABERTA"


async def test_cancelar_agenda_inexistente_404(client, func_a_headers):
    resp = await client.post(f"{URL}/{uuid.uuid4()}/cancelar", json={"motivo": "Motivo válido"}, headers=func_a_headers)
    assert resp.status_code == 404


# ---------- POST /turnos/{id}/reabrir-vaga (RN05, RF19) ----------

async def _consumir_vagas(turno_id, quantas):
    """Simula agendamentos de pacientes (ainda não há endpoint para isso neste serviço)."""
    async with AsyncSessionLocal() as s:
        t = (await s.execute(select(TurnoAtendimento).where(TurnoAtendimento.id == uuid.UUID(turno_id)))).scalar_one()
        t.vagas_disponiveis -= quantas
        await s.commit()


async def test_reabrir_vaga_incrementa_e_orienta_cancelar_no_pec(client, func_a_headers, saude):
    ag = (await criar(client, func_a_headers, quantidade_vagas=3)).json()
    turno = ag["turnos"][0]["id"]
    await _consumir_vagas(turno, 2)  # 1 disponível

    resp = await client.post(f"{URL}/turnos/{turno}/reabrir-vaga", headers=func_a_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["vagas_disponiveis"] == 2 and body["vagas_totais"] == 3
    assert body["agenda_id"] == ag["id"]
    assert "PEC" in body["orientacao_pec"]


async def test_reabrir_nunca_excede_vagas_totais(client, func_a_headers, saude):
    ag = (await criar(client, func_a_headers, quantidade_vagas=2)).json()
    turno = ag["turnos"][0]["id"]
    await _consumir_vagas(turno, 1)
    assert (await client.post(f"{URL}/turnos/{turno}/reabrir-vaga", headers=func_a_headers)).status_code == 200
    resp = await client.post(f"{URL}/turnos/{turno}/reabrir-vaga", headers=func_a_headers)
    assert resp.status_code == 400 and "já estão disponíveis" in resp.json()["detail"]


async def test_reabrir_vaga_em_turno_cancelado_400(client, func_a_headers, saude):
    ag = (await criar(client, func_a_headers)).json()
    turno = ag["turnos"][0]["id"]
    await client.post(f"{URL}/{ag['id']}/cancelar", json={"cancelamento_total": False, "turnos_ids": [turno], "motivo": "Motivo válido"}, headers=func_a_headers)
    resp = await client.post(f"{URL}/turnos/{turno}/reabrir-vaga", headers=func_a_headers)
    assert resp.status_code == 400 and "cancelado" in resp.json()["detail"]


async def test_reabrir_vaga_de_outra_ubs_403(client, func_a_headers, func_b_headers, saude):
    ag = (await criar(client, func_a_headers)).json()
    turno = ag["turnos"][0]["id"]
    await _consumir_vagas(turno, 1)
    assert (await client.post(f"{URL}/turnos/{turno}/reabrir-vaga", headers=func_b_headers)).status_code == 403


async def test_reabrir_vaga_turno_inexistente_404(client, func_a_headers):
    assert (await client.post(f"{URL}/turnos/{uuid.uuid4()}/reabrir-vaga", headers=func_a_headers)).status_code == 404


# ---------- GET /agendas (RF06) ----------

async def test_listagem_publica_com_filtros(client, func_a_headers, func_b_headers, saude):
    a = (await criar(client, func_a_headers, classificacao="GESTANTE")).json()
    saude.routes[0].mock(  # a partir daqui o ms-saude devolve uma psicóloga da UBS B
        return_value=httpx.Response(200, json=profissional(ubs_id=str(UBS_B), especialidade="PSICOLOGIA"))
    )
    b = (await criar(client, func_b_headers, classificacao="LIVRE")).json()

    todas = (await client.get(URL)).json()  # sem autenticação
    assert {x["id"] for x in todas} == {a["id"], b["id"]}

    assert [x["id"] for x in (await client.get(URL, params={"ubs_id": str(UBS_A)})).json()] == [a["id"]]
    assert [x["id"] for x in (await client.get(URL, params={"modulo": "EMULTI"})).json()] == [b["id"]]
    assert [x["id"] for x in (await client.get(URL, params={"especialidade": "MEDICINA"})).json()] == [a["id"]]
    assert [x["id"] for x in (await client.get(URL, params={"classificacao": "GESTANTE"})).json()] == [a["id"]]
    assert (await client.get(URL, params={"modulo": "ESF", "classificacao": "LIVRE"})).json() == []


async def test_listagem_apenas_abertas_por_padrao(client, func_a_headers, saude):
    aberta = (await criar(client, func_a_headers)).json()
    rascunho = (await criar(client, func_a_headers, abrir_imediatamente=False)).json()
    cancelada = (await criar(client, func_a_headers)).json()
    await client.post(f"{URL}/{cancelada['id']}/cancelar", json={"motivo": "Motivo válido"}, headers=func_a_headers)
    parcial = (await criar(client, func_a_headers)).json()
    await client.post(f"{URL}/{parcial['id']}/cancelar", json={"cancelamento_total": False, "turnos_ids": [parcial["turnos"][0]["id"]], "motivo": "Motivo válido"}, headers=func_a_headers)

    padrao = {x["id"] for x in (await client.get(URL)).json()}
    assert padrao == {aberta["id"], parcial["id"]}

    todas = {x["id"] for x in (await client.get(URL, params={"apenas_abertas": "false"})).json()}
    assert todas == {aberta["id"], rascunho["id"], cancelada["id"], parcial["id"]}


@pytest.mark.parametrize("duracao", ["UNICA", "SEMANAL", "QUINZENAL", "MENSAL"])
async def test_duracao_da_agenda_e_persistida(client, func_a_headers, saude, duracao):
    resp = await criar(client, func_a_headers, duracao=duracao, duracao_agenda_minutos=45)
    assert resp.status_code == 201
    assert resp.json()["duracao"] == duracao
    assert resp.json()["duracao_agenda_minutos"] == 45


async def test_duracao_invalida_422(client, func_a_headers, saude):
    assert (await criar(client, func_a_headers, duracao="ANUAL")).status_code == 422
