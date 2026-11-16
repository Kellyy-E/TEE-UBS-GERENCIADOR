import logging
from typing import Any, Dict
from uuid import UUID

from sqlalchemy import select

from app.core.messaging import publish_event
from app.database import AsyncSessionLocal
from app.models.saude import ProfissionalSaude

logger = logging.getLogger("ms-saude.consumers")

QUEUE_NAME = "ms-saude.ubs-events"
BINDING_KEYS = ["ubs.atualizada"]


async def desativar_profissionais_da_ubs(ubs_id: UUID) -> list[UUID]:
    """Desativa todos os profissionais ativos de uma UBS e devolve os ids afetados."""
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(ProfissionalSaude).where(
                ProfissionalSaude.ubs_id == ubs_id,
                ProfissionalSaude.ativo.is_(True),
            )
        )
        profissionais = list(result.scalars().all())
        for profissional in profissionais:
            profissional.ativo = False
        await session.commit()
        return [p.id for p in profissionais]


async def tratar_evento(event: str, data: Dict[str, Any]) -> None:
    if event == "ubs.atualizada" and data.get("ativa") is False:
        ubs_id = UUID(data["ubs_id"])
        ids = await desativar_profissionais_da_ubs(ubs_id)
        logger.info("UBS %s inativada: %d profissionais desativados.", ubs_id, len(ids))
        for profissional_id in ids:
            await publish_event(
                "saude.profissional_desativado",
                {
                    "profissional_id": str(profissional_id),
                    "ubs_id": str(ubs_id),
                    "motivo": "UBS inativada",
                },
            )
