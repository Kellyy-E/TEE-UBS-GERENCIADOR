import logging
from typing import Any, Dict
from uuid import UUID

from sqlalchemy import select

from app.core.messaging import publish_event
from app.database import AsyncSessionLocal
from app.models.agenda import Agenda, StatusAgenda, StatusTurno

logger = logging.getLogger("ms-agenda.consumers")

QUEUE_NAME = "ms-agenda.saude-events"
BINDING_KEYS = ["saude.profissional_desativado"]

STATUS_CANCELAVEIS = (
    StatusAgenda.RASCUNHO,
    StatusAgenda.AGENDA_ABERTA,
    StatusAgenda.CANCELADA_PARCIALMENTE,
)


async def cancelar_agendas_do_profissional(profissional_id: UUID, motivo: str) -> list[Agenda]:
    """Cancela totalmente as agendas em andamento de um profissional desativado."""
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(Agenda).where(
                Agenda.profissional_saude_id == profissional_id,
                Agenda.status.in_(STATUS_CANCELAVEIS),
            )
        )
        agendas = list(result.scalars().all())
        for agenda in agendas:
            agenda.status = StatusAgenda.CANCELADA_TOTALMENTE
            agenda.motivo_cancelamento = motivo[:255]
            for turno in agenda.turnos:
                if turno.status == StatusTurno.ATIVO:
                    turno.status = StatusTurno.CANCELADO
                    turno.vagas_disponiveis = 0
                    turno.motivo_cancelamento = motivo[:255]
        await session.commit()
        return agendas


async def tratar_evento(event: str, data: Dict[str, Any]) -> None:
    if event != "saude.profissional_desativado":
        return
    profissional_id = UUID(data["profissional_id"])
    motivo = f"Cancelamento automático: {data.get('motivo', 'profissional desativado')}"
    agendas = await cancelar_agendas_do_profissional(profissional_id, motivo)
    logger.info(
        "Profissional %s desativado: %d agendas canceladas.", profissional_id, len(agendas)
    )
    for agenda in agendas:
        await publish_event(
            "agenda.cancelada",
            {
                "agenda_id": str(agenda.id),
                "ubs_id": str(agenda.ubs_id),
                "cancelamento_total": True,
                "turnos_cancelados_ids": [str(t.id) for t in agenda.turnos],
                "motivo": motivo,
                "cancelado_por_funcionario_id": None,
            },
        )
