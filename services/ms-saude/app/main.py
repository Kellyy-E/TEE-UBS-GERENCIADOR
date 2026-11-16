import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.v1.router import internal_router, router as saude_router
from app.consumers import BINDING_KEYS, QUEUE_NAME, tratar_evento
from app.core.messaging import consume_events
from app.database import Base, engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    consumer = asyncio.create_task(consume_events(QUEUE_NAME, BINDING_KEYS, tratar_evento))
    yield
    consumer.cancel()


app = FastAPI(
    title="Microsserviço de Profissionais da Saúde (PET-Saúde Digital)",
    description="Gerenciamento do corpo clínico por módulo (ESF/eMulti), especialidade e UBS, autenticação web e histórico permanente de atendimentos validados por digital (RF44 a RF47, RN13).",
    version="2.0.0",
    lifespan=lifespan,
)

app.include_router(saude_router)
app.include_router(internal_router)


@app.get("/health", tags=["Health"])
async def health_check():
    return {"service": "ms-saude", "status": "ok"}
