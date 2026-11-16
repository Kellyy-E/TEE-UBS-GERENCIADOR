from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.messaging import publish_event
from app.core.security import CurrentUser, require_admin
from app.database import get_db
from app.models.ubs import UnidadeSaude
from app.schemas.ubs import UBSCreate, UBSResponse, UBSUpdate

router = APIRouter(prefix="/api/v1/ubs", tags=["Unidades Básicas de Saúde (UBS)"])


@router.post("", response_model=UBSResponse, status_code=status.HTTP_201_CREATED)
async def criar_ubs(
    payload: UBSCreate,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_admin),
):
    """
    Fase 1 (Fluxo de Gênese): O Administrador cria uma UBS gerando seu identificador único.
    Nada no sistema operacional existe sem estar vinculado a este identificador (RN01).
    """
    existing = await db.execute(
        select(UnidadeSaude).where(UnidadeSaude.cnes == payload.cnes)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Já existe uma UBS cadastrada com o CNES '{payload.cnes}'.",
        )

    nova_ubs = UnidadeSaude(**payload.model_dump())
    db.add(nova_ubs)
    await db.commit()
    await db.refresh(nova_ubs)

    await publish_event(
        "ubs.criada",
        {
            "ubs_id": str(nova_ubs.id),
            "cnes": nova_ubs.cnes,
            "nome": nova_ubs.nome,
            "criado_por": str(current_user.user_id),
        },
    )
    return nova_ubs


@router.get("", response_model=List[UBSResponse])
async def listar_ubs(
    apenas_ativas: bool = True,
    db: AsyncSession = Depends(get_db),
):
    stmt = select(UnidadeSaude)
    if apenas_ativas:
        stmt = stmt.where(UnidadeSaude.ativa.is_(True))
    result = await db.execute(stmt.order_by(UnidadeSaude.nome))
    return list(result.scalars().all())


@router.get("/{ubs_id}", response_model=UBSResponse)
async def obter_ubs(
    ubs_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """
    Endpoint utilizado tanto por clientes quanto internamente pelos outros microsserviços
    (ms-gestao, ms-saude, ms-agenda) para validar existência e status ativo da UBS (RN01).
    """
    result = await db.execute(select(UnidadeSaude).where(UnidadeSaude.id == ubs_id))
    ubs = result.scalar_one_or_none()
    if not ubs:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Unidade Básica de Saúde (UBS) não encontrada.",
        )
    return ubs


@router.patch("/{ubs_id}", response_model=UBSResponse)
async def atualizar_ubs(
    ubs_id: UUID,
    payload: UBSUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_admin),
):
    result = await db.execute(select(UnidadeSaude).where(UnidadeSaude.id == ubs_id))
    ubs = result.scalar_one_or_none()
    if not ubs:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Unidade Básica de Saúde (UBS) não encontrada.",
        )

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(ubs, field, value)

    await db.commit()
    await db.refresh(ubs)

    await publish_event(
        "ubs.atualizada",
        {
            "ubs_id": str(ubs.id),
            "ativa": ubs.ativa,
            "atualizado_por": str(current_user.user_id),
        },
    )
    return ubs

