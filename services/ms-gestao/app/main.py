import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import select

from app.api.v1.router import auth_router, gestao_router, hash_password
from app.core.security import RoleGestao
from app.database import AsyncSessionLocal, Base, engine
from app.models.gestao import ProfissionalGestao

logger = logging.getLogger("ms-gestao")


async def seed_admin_raiz() -> None:
    """
    Fase 1 - Início (Administrador e UBS):
    O sistema é inicializado com um usuário raiz (Administrador) no serviço de Gestão.
    """
    admin_email = os.getenv("ADMIN_INITIAL_EMAIL", "admin@ufpi.edu.br")
    admin_password = os.getenv("ADMIN_INITIAL_PASSWORD", "admin123")

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(ProfissionalGestao).where(ProfissionalGestao.role == RoleGestao.ADMIN)
        )
        if not result.scalar_one_or_none():
            admin = ProfissionalGestao(
                nome="Administrador Raiz do Sistema",
                email=admin_email,
                cpf="00000000000",
                senha_hash=hash_password(admin_password),
                role=RoleGestao.ADMIN,
                ubs_id=None,
                ativo=True,
            )
            session.add(admin)
            await session.commit()
            logger.info("Usuário raiz ADMIN inicializado com sucesso (%s).", admin_email)


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await seed_admin_raiz()
    yield


app = FastAPI(
    title="Microsserviço de Profissionais da Gestão (PET-Saúde Digital)",
    description="Autenticação administrativa, inicialização do Administrador raiz (Fase 1) e delegação de Funcionários da UBS (Fase 2).",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(auth_router)
app.include_router(gestao_router)


@app.get("/health", tags=["Health"])
async def health_check():
    return {"service": "ms-gestao", "status": "ok"}

