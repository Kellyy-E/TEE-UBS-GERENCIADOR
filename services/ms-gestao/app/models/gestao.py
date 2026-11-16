import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Boolean, DateTime, Enum, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.security import RoleGestao
from app.database import Base


class ProfissionalGestao(Base):
    """
    Controla os perfis e acessos dos funcionários administrativos (Seção 8.1):
    - ADMIN: responsável pela configuração inicial (Fase 1 e 2)
    - FUNCIONARIO_UBS: responsável pela operação e triagem de agendamentos (vinculado a uma UBS - RN01)
    """
    __tablename__ = "profissionais_gestao"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    nome: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(150), unique=True, nullable=False, index=True)
    cpf: Mapped[str] = mapped_column(String(14), unique=True, nullable=False)
    senha_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[RoleGestao] = mapped_column(
        Enum(RoleGestao, name="role_gestao_enum"),
        nullable=False,
        default=RoleGestao.FUNCIONARIO_UBS,
    )
    ubs_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), nullable=True, index=True
    )
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

