import os
from typing import List, Optional
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.messaging import publish_event
from app.core.security import (
    CurrentUser,
    RoleGestao,
    create_access_token,
    get_current_user,
    require_admin,
)
from app.database import get_db
from app.models.gestao import ProfissionalGestao
from app.schemas.gestao import (
    FuncionarioUBSCreate,
    FuncionarioUBSUpdate,
    LoginRequest,
    ProfissionalGestaoResponse,
    TokenResponse,
)

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
MS_UBS_URL = os.getenv("MS_UBS_URL", "http://localhost:8002")

auth_router = APIRouter(prefix="/api/v1/auth", tags=["Autenticação Administrativa"])
gestao_router = APIRouter(prefix="/api/v1/gestao", tags=["Profissionais da Gestão (UBS)"])


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


async def validar_ubs_existente(ubs_id: UUID) -> None:
    """Valida via HTTP síncrono no ms-ubs se a UBS existe e está ativa (Fase 2 / RN01 / RF39)."""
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
                detail=f"UBS '{ubs_id}' não encontrada no Microsserviço de UBS (Fase 1 necessária - RF39).",
            )
        resp.raise_for_status()
        data = resp.json()
        if not data.get("ativa", False):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"A UBS '{ubs_id}' encontra-se inativa.",
            )


@auth_router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(ProfissionalGestao).where(ProfissionalGestao.email == payload.email)
    )
    usuario = result.scalar_one_or_none()
    if not usuario or not verify_password(payload.senha, usuario.senha_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="E-mail ou senha inválidos.",
        )
    if not usuario.ativo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Conta de profissional da gestão inativa.",
        )

    token = create_access_token(
        user_id=usuario.id,
        email=usuario.email,
        role=usuario.role,
        ubs_id=usuario.ubs_id,
    )
    return TokenResponse(
        access_token=token,
        user_id=usuario.id,
        role=usuario.role,
        ubs_id=usuario.ubs_id,
    )


@gestao_router.post(
    "/funcionarios",
    response_model=ProfissionalGestaoResponse,
    status_code=status.HTTP_201_CREATED,
)
async def cadastrar_funcionario_ubs(
    payload: FuncionarioUBSCreate,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_admin),
):
    """
    Fase 2 (Delegação Administrativa - RF37, RF39): Com a UBS estabelecida na Fase 1,
    o Administrador cadastra os Funcionários da UBS exigindo o vínculo ao identificador único da UBS (RN01).
    """
    await validar_ubs_existente(payload.ubs_id)

    dup = await db.execute(
        select(ProfissionalGestao).where(
            (ProfissionalGestao.email == payload.email)
            | (ProfissionalGestao.cpf == payload.cpf)
        )
    )
    if dup.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Já existe um profissional de gestão com este e-mail ou CPF.",
        )

    novo_funcionario = ProfissionalGestao(
        nome=payload.nome,
        email=payload.email,
        cpf=payload.cpf,
        senha_hash=hash_password(payload.senha),
        role=RoleGestao.FUNCIONARIO_UBS,
        ubs_id=payload.ubs_id,
        ativo=True,
    )
    db.add(novo_funcionario)
    await db.commit()
    await db.refresh(novo_funcionario)

    await publish_event(
        "gestao.funcionario_criado",
        {
            "funcionario_id": str(novo_funcionario.id),
            "ubs_id": str(novo_funcionario.ubs_id),
            "email": novo_funcionario.email,
            "criado_por": str(current_user.user_id),
        },
    )
    return novo_funcionario


@gestao_router.get("/funcionarios", response_model=List[ProfissionalGestaoResponse])
async def listar_funcionarios(
    ubs_id: Optional[UUID] = None,
    apenas_ativos: Optional[bool] = None,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    stmt = select(ProfissionalGestao)
    # Isolamento RNF08: Funcionário da UBS só enxerga colegas da própria UBS
    if current_user.role == RoleGestao.FUNCIONARIO_UBS:
        stmt = stmt.where(ProfissionalGestao.ubs_id == current_user.ubs_id)
    elif ubs_id:
        stmt = stmt.where(ProfissionalGestao.ubs_id == ubs_id)

    if apenas_ativos is not None:
        stmt = stmt.where(ProfissionalGestao.ativo.is_(apenas_ativos))

    result = await db.execute(stmt.order_by(ProfissionalGestao.nome))
    return list(result.scalars().all())


@gestao_router.get(
    "/funcionarios/{funcionario_id}",
    response_model=ProfissionalGestaoResponse,
)
async def obter_funcionario(
    funcionario_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    result = await db.execute(
        select(ProfissionalGestao).where(ProfissionalGestao.id == funcionario_id)
    )
    funcionario = result.scalar_one_or_none()
    if not funcionario:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Funcionário não encontrado.",
        )
    if (
        current_user.role == RoleGestao.FUNCIONARIO_UBS
        and funcionario.ubs_id != current_user.ubs_id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Violação de isolamento (RNF08): Funcionário pertence a outra UBS.",
        )
    return funcionario


@gestao_router.patch(
    "/funcionarios/{funcionario_id}",
    response_model=ProfissionalGestaoResponse,
)
async def gerenciar_privilegios_e_acesso_funcionario(
    funcionario_id: UUID,
    payload: FuncionarioUBSUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_admin),
):
    """
    RF38 / RF39: Permite que o Administrador gerencie os privilégios e acessos
    dos Funcionários da UBS, garantindo que todo FUNCIONARIO_UBS mantenha vínculo com UBS existente.
    """
    result = await db.execute(
        select(ProfissionalGestao).where(ProfissionalGestao.id == funcionario_id)
    )
    funcionario = result.scalar_one_or_none()
    if not funcionario:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Funcionário não encontrado.",
        )

    dados = payload.model_dump(exclude_unset=True)

    novo_role = dados.get("role", funcionario.role)
    novo_ubs_id = dados.get("ubs_id", funcionario.ubs_id)

    if novo_role == RoleGestao.FUNCIONARIO_UBS and not novo_ubs_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Violação RN01/RF39: Funcionário da UBS deve possuir vínculo obrigatório a uma UBS existente.",
        )

    if dados.get("email"):
        email_em_uso = await db.execute(
            select(ProfissionalGestao.id).where(
                ProfissionalGestao.email == dados["email"],
                ProfissionalGestao.id != funcionario_id,
            )
        )
        if email_em_uso.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Já existe um profissional de gestão com este e-mail.",
            )

    if "ubs_id" in dados and dados["ubs_id"] is not None:
        await validar_ubs_existente(dados["ubs_id"])

    if "senha" in dados and dados["senha"]:
        funcionario.senha_hash = hash_password(dados.pop("senha"))

    for field, value in dados.items():
        setattr(funcionario, field, value)

    await db.commit()
    await db.refresh(funcionario)

    await publish_event(
        "gestao.funcionario_atualizado",
        {
            "funcionario_id": str(funcionario.id),
            "ubs_id": str(funcionario.ubs_id) if funcionario.ubs_id else None,
            "role": funcionario.role.value,
            "ativo": funcionario.ativo,
            "atualizado_por": str(current_user.user_id),
        },
    )
    return funcionario
