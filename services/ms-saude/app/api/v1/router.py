import os
from typing import List, Optional
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.messaging import publish_event
from app.core.security import CurrentUser, RoleGestao, require_funcionario_ubs
from app.database import get_db
from app.models.saude import (
    MAPA_MODULO_POR_ESPECIALIDADE,
    EspecialidadeSaude,
    ModuloAPS,
    ProfissionalSaude,
)
from app.schemas.saude import (
    ProfissionalSaudeCreate,
    ProfissionalSaudeResponse,
    ProfissionalSaudeUpdate,
)

MS_UBS_URL = os.getenv("MS_UBS_URL", "http://localhost:8002")

router = APIRouter(prefix="/api/v1/saude", tags=["Profissionais da Saúde (Corpo Clínico)"])

# Rotas internas (service-to-service)
internal_router = APIRouter(prefix="/internal/v1/profissionais", tags=["Interno"])


async def _buscar_profissional(db: AsyncSession, profissional_id: UUID) -> ProfissionalSaude:
    result = await db.execute(
        select(ProfissionalSaude).where(ProfissionalSaude.id == profissional_id)
    )
    profissional = result.scalar_one_or_none()
    if not profissional:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profissional da saúde não encontrado.",
        )
    return profissional


async def validar_ubs_ativa(ubs_id: UUID) -> None:
    async with httpx.AsyncClient(timeout=5.0) as client:
        try:
            resp = await client.get(f"{MS_UBS_URL}/api/v1/ubs/{ubs_id}")
        except httpx.RequestError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"Falha ao comunicar com o Microsserviço de UBS: {exc}",
            ) from exc

        if resp.status_code == status.HTTP_404_NOT_FOUND:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"UBS '{ubs_id}' não encontrada (RF39).",
            )
        resp.raise_for_status()
        if not resp.json().get("ativa", False):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"A UBS '{ubs_id}' encontra-se inativa.",
            )


@router.post(
    "/profissionais",
    response_model=ProfissionalSaudeResponse,
    status_code=status.HTTP_201_CREATED,
)
async def cadastrar_profissional_saude(
    payload: ProfissionalSaudeCreate,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_funcionario_ubs),
):
    """
    Fase 3 (Estruturação Médica - RF44, RN01, RF39): Os funcionários da gestão iniciam o cadastro
    dos Profissionais da Saúde vinculados à sua UBS e à sua especialidade/módulo.
    """
    target_ubs_id = (
        current_user.ubs_id
        if current_user.role == RoleGestao.FUNCIONARIO_UBS
        else payload.ubs_id
    )
    if not target_ubs_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O identificador da UBS (ubs_id) é obrigatório (RN01 / RF39).",
        )

    await validar_ubs_ativa(target_ubs_id)

    dup = await db.execute(
        select(ProfissionalSaude).where(ProfissionalSaude.cpf == payload.cpf)
    )
    if dup.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Já existe um profissional de saúde cadastrado com este CPF.",
        )

    modulo_aps = MAPA_MODULO_POR_ESPECIALIDADE[payload.especialidade]

    profissional = ProfissionalSaude(
        ubs_id=target_ubs_id,
        nome=payload.nome,
        cpf=payload.cpf,
        registro_conselho=payload.registro_conselho,
        modulo=modulo_aps,
        especialidade=payload.especialidade,
        ativo=True,
        cadastrado_por_id=current_user.user_id,
    )
    db.add(profissional)
    await db.commit()
    await db.refresh(profissional)

    await publish_event(
        "saude.profissional_cadastrado",
        {
            "profissional_id": str(profissional.id),
            "ubs_id": str(profissional.ubs_id),
            "modulo": profissional.modulo.value,
            "especialidade": profissional.especialidade.value,
            "cadastrado_por": str(current_user.user_id),
        },
    )
    return profissional


@router.get("/profissionais", response_model=List[ProfissionalSaudeResponse])
async def listar_profissionais_saude(
    ubs_id: Optional[UUID] = None,
    modulo: Optional[ModuloAPS] = None,
    especialidade: Optional[EspecialidadeSaude] = None,
    apenas_ativos: bool = True,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_funcionario_ubs),
):
    stmt = select(ProfissionalSaude)

    # Isolamento RNF08 por unidade de saúde
    if current_user.role == RoleGestao.FUNCIONARIO_UBS:
        stmt = stmt.where(ProfissionalSaude.ubs_id == current_user.ubs_id)
    elif ubs_id:
        stmt = stmt.where(ProfissionalSaude.ubs_id == ubs_id)

    if modulo:
        stmt = stmt.where(ProfissionalSaude.modulo == modulo)
    if especialidade:
        stmt = stmt.where(ProfissionalSaude.especialidade == especialidade)
    if apenas_ativos:
        stmt = stmt.where(ProfissionalSaude.ativo.is_(True))

    result = await db.execute(stmt.order_by(ProfissionalSaude.nome))
    return list(result.scalars().all())


@router.get("/profissionais/{profissional_id}", response_model=ProfissionalSaudeResponse)
async def obter_profissional_saude(
    profissional_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_funcionario_ubs),
):
    profissional = await _buscar_profissional(db, profissional_id)
    if (
        current_user.role == RoleGestao.FUNCIONARIO_UBS
        and profissional.ubs_id != current_user.ubs_id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Violação de isolamento (RNF08): Profissional pertence a outra UBS.",
        )
    return profissional


@internal_router.get("/{profissional_id}", response_model=ProfissionalSaudeResponse)
async def obter_profissional_saude_interno(
    profissional_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """
    Consumido pelo ms-agenda (HTTP síncrono) para verificar se o profissional existe,
    está ativo e pertence à UBS antes de abrir a agenda (Fase 3).
    """
    return await _buscar_profissional(db, profissional_id)


@router.patch("/profissionais/{profissional_id}", response_model=ProfissionalSaudeResponse)
async def atualizar_profissional_saude(
    profissional_id: UUID,
    payload: ProfissionalSaudeUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_funcionario_ubs),
):
    profissional = await _buscar_profissional(db, profissional_id)

    if (
        current_user.role == RoleGestao.FUNCIONARIO_UBS
        and profissional.ubs_id != current_user.ubs_id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Violação de isolamento (RNF08): Profissional pertence a outra UBS.",
        )

    estava_ativo = profissional.ativo
    dados = payload.model_dump(exclude_unset=True)

    if "especialidade" in dados and dados["especialidade"] is not None:
        profissional.modulo = MAPA_MODULO_POR_ESPECIALIDADE[dados["especialidade"]]

    for field, value in dados.items():
        setattr(profissional, field, value)

    await db.commit()
    await db.refresh(profissional)

    if estava_ativo and not profissional.ativo:
        await publish_event(
            "saude.profissional_desativado",
            {
                "profissional_id": str(profissional.id),
                "ubs_id": str(profissional.ubs_id),
                "motivo": "Profissional desativado pela gestão",
            },
        )
    return profissional
