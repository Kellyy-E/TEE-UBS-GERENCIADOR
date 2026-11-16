from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.v1.router import router as ubs_router
from app.database import Base, engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield


app = FastAPI(
    title="Microsserviço de UBS (PET-Saúde Digital)",
    description="Gerenciamento cadastral das Unidades Básicas de Saúde e isolamento lógico por unidade (RN01 / RNF08).",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(ubs_router)


@app.get("/health", tags=["Health"])
async def health_check():
    return {"service": "ms-ubs", "status": "ok"}

