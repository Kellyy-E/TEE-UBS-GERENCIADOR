import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.v1.router import router as agenda_router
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
    title="Microsserviço de Agenda (PET-Saúde Digital)",
    description="Gerenciamento de abertura, configuração de módulos (ESF/eMulti), classificação por perfil de paciente e cancelamento total/parcial de agendas e turnos (RF01 a RF04, RN02, RN05, RN10).",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(agenda_router)


@app.get("/health", tags=["Health"])
async def health_check():
    return {"service": "ms-agenda", "status": "ok"}
