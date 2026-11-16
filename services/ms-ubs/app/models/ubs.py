import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class UnidadeSaude(Base):
    """
    Entidade base estrutural para o vínculo obrigatório de todas as demais
    entidades do sistema (Fase 1 - Gênese, RN01 e RNF08).
    """
    __tablename__ = "unidades_saude"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    cnes: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    nome: Mapped[str] = mapped_column(String(150), nullable=False)
    endereco: Mapped[str] = mapped_column(String(255), nullable=False)
    bairro: Mapped[str] = mapped_column(String(100), nullable=False)
    cidade: Mapped[str] = mapped_column(String(100), nullable=False, default="Picos")
    uf: Mapped[str] = mapped_column(String(2), nullable=False, default="PI")
    telefone: Mapped[str] = mapped_column(String(30), nullable=True)
    horario_funcionamento: Mapped[str] = mapped_column(
        String(120), nullable=False, default="Seg-Sex 07:00 às 17:00"
    )
    ativa: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

