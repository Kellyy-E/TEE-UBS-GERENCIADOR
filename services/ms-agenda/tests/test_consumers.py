"""Consumer de saude.profissional_desativado: cancela automaticamente as agendas em andamento."""
import uuid
from datetime import date, time

from sqlalchemy import select

from app.consumers import BINDING_KEYS, QUEUE_NAME, cancelar_agendas_do_profissional, tratar_evento
from app.database import AsyncSessionLocal
from app.models.agenda import (
    Agenda, ClassificacaoAgenda, EspecialidadeSaude, ModuloAPS, StatusAgenda, StatusTurno, TurnoAtendimento,
)
from conftest import UBS_A

PROF = uuid.uuid4()
OUTRO_PROF = uuid.uuid4()


async def criar_agenda(profissional_id, status=StatusAgenda.AGENDA_ABERTA, turnos=2, turno_cancelado=False):
    async with AsyncSessionLocal() as s:
        ag = Agenda(
            ubs_id=UBS_A, profissional_saude_id=profissional_id, modulo=ModuloAPS.ESF,
            especialidade=EspecialidadeSaude.MEDICINA, classificacao=ClassificacaoAgenda.LIVRE,
            status=status, data_inicio=date(2026, 12, 7), data_fim=date(2026, 12, 11),
            dias_atendimento=["SEG"], horario_inicio=time(8), horario_fim=time(12),
            quantidade_vagas=5, criado_por_funcionario_id=uuid.uuid4(),
            turnos=[
                TurnoAtendimento(
                    data_turno=date(2026, 12, 7 + i), horario_inicio=time(8), horario_fim=time(12),
                    vagas_totais=5, vagas_disponiveis=5,
                    status=StatusTurno.CANCELADO if (turno_cancelado and i == 0) else StatusTurno.ATIVO,
                )
                for i in range(turnos)
            ],
        )
        s.add(ag)
        await s.commit()
        return ag.id


async def carregar(agenda_id):
    async with AsyncSessionLocal() as s:
        return (await s.execute(select(Agenda).where(Agenda.id == agenda_id))).scalar_one()


def test_configuracao_do_consumer():
    assert QUEUE_NAME == "ms-agenda.saude-events"
    assert BINDING_KEYS == ["saude.profissional_desativado"]


async def test_cancela_agendas_em_andamento_e_seus_turnos():
    aberta = await criar_agenda(PROF, StatusAgenda.AGENDA_ABERTA)
    rascunho = await criar_agenda(PROF, StatusAgenda.RASCUNHO)
    parcial = await criar_agenda(PROF, StatusAgenda.CANCELADA_PARCIALMENTE)

    afetadas = await cancelar_agendas_do_profissional(PROF, "Cancelamento automático: teste")

    assert {a.id for a in afetadas} == {aberta, rascunho, parcial}
    for agenda_id in (aberta, rascunho, parcial):
        ag = await carregar(agenda_id)
        assert ag.status == StatusAgenda.CANCELADA_TOTALMENTE
        assert ag.motivo_cancelamento == "Cancelamento automático: teste"
        assert all(t.status == StatusTurno.CANCELADO and t.vagas_disponiveis == 0 for t in ag.turnos)


async def test_nao_toca_em_agendas_finalizadas_nem_de_outros_profissionais():
    cancelada = await criar_agenda(PROF, StatusAgenda.CANCELADA_TOTALMENTE)
    encerrada = await criar_agenda(PROF, StatusAgenda.ENCERRADA)
    de_outro = await criar_agenda(OUTRO_PROF, StatusAgenda.AGENDA_ABERTA)

    afetadas = await cancelar_agendas_do_profissional(PROF, "motivo")

    assert afetadas == []
    assert (await carregar(cancelada)).status == StatusAgenda.CANCELADA_TOTALMENTE
    assert (await carregar(encerrada)).status == StatusAgenda.ENCERRADA
    ag = await carregar(de_outro)
    assert ag.status == StatusAgenda.AGENDA_ABERTA
    assert all(t.status == StatusTurno.ATIVO and t.vagas_disponiveis == 5 for t in ag.turnos)


async def test_motivo_e_truncado_em_255_caracteres():
    agenda_id = await criar_agenda(PROF)
    await cancelar_agendas_do_profissional(PROF, "x" * 400)
    ag = await carregar(agenda_id)
    assert len(ag.motivo_cancelamento) == 255
    assert all(len(t.motivo_cancelamento) == 255 for t in ag.turnos)


async def test_evento_de_profissional_desativado_cancela_e_publica_agenda_cancelada(eventos):
    agenda_id = await criar_agenda(PROF)

    await tratar_evento(
        "saude.profissional_desativado",
        {"profissional_id": str(PROF), "ubs_id": str(UBS_A), "motivo": "UBS inativada"},
    )

    ag = await carregar(agenda_id)
    assert ag.status == StatusAgenda.CANCELADA_TOTALMENTE
    assert ag.motivo_cancelamento == "Cancelamento automático: UBS inativada"
    assert len(eventos) == 1
    nome, dados = eventos[0]
    assert nome == "agenda.cancelada"
    assert dados["agenda_id"] == str(agenda_id)
    assert dados["cancelamento_total"] is True
    assert dados["cancelado_por_funcionario_id"] is None      # cancelamento automático
    assert len(dados["turnos_cancelados_ids"]) == 2


async def test_evento_sem_motivo_usa_motivo_padrao(eventos):
    agenda_id = await criar_agenda(PROF)
    await tratar_evento("saude.profissional_desativado", {"profissional_id": str(PROF)})
    assert (await carregar(agenda_id)).motivo_cancelamento == "Cancelamento automático: profissional desativado"


async def test_profissional_sem_agendas_nao_publica(eventos):
    await tratar_evento("saude.profissional_desativado", {"profissional_id": str(uuid.uuid4())})
    assert eventos == []


async def test_outros_eventos_sao_ignorados(eventos):
    agenda_id = await criar_agenda(PROF)
    await tratar_evento("ubs.atualizada", {"profissional_id": str(PROF)})
    assert (await carregar(agenda_id)).status == StatusAgenda.AGENDA_ABERTA
    assert eventos == []
