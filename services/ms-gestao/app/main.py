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
    """Cria/atualiza o administrador configurado sem depender de outro ADMIN existente."""
    admin_email = os.getenv("ADMIN_INITIAL_EMAIL", "admin@ufpi.edu.br").strip().lower()
    admin_password = os.getenv("ADMIN_INITIAL_PASSWORD", "admin123")

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(ProfissionalGestao).where(ProfissionalGestao.email == admin_email)
        )
        admin = result.scalar_one_or_none()
        if admin is None:
            cpf_seed = "00000000000"
            while True:
                cpf_result = await session.execute(
                    select(ProfissionalGestao.id).where(ProfissionalGestao.cpf == cpf_seed)
                )
                if cpf_result.scalar_one_or_none() is None:
                    break
                cpf_seed = str(int(cpf_seed) + 1).zfill(11)
            admin = ProfissionalGestao(
                nome="Administrador Raiz do Sistema",
                email=admin_email,
                cpf=cpf_seed,
                senha_hash=hash_password(admin_password),
                role=RoleGestao.ADMIN,
                ubs_id=None,
                ativo=True,
            )
            session.add(admin)
        else:
            # Corrige apenas o perfil/vínculo; não sobrescreve senha ou bloqueio manual.
            admin.role = RoleGestao.ADMIN
            admin.ubs_id = None
        await session.commit()
        logger.info("Usuário raiz ADMIN garantido (%s).", admin_email)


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

