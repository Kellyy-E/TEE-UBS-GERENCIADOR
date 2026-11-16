import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Enum, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class ModuloAPS(str, enum.Enum):
    """
    Módulos de atendimento da Atenção Primária à Saúde (APS) (Seção 3.1):
    - ESF: Estratégia Saúde da Família (inclui Equipe de Saúde Bucal - eSB)
    - EMULTI: Equipes Multiprofissionais na Atenção Primária à Saúde
    """
    ESF = "ESF"
    EMULTI = "EMULTI"


class EspecialidadeSaude(str, enum.Enum):
    """
    Especialidades da APS organizadas por módulo (Seção 3.1):
    - Módulo ESF: MEDICINA (Médico), ENFERMAGEM (Enfermeiro), ODONTOLOGIA (Cirurgião-Dentista - eSB)
    - Módulo eMulti: PSICOLOGIA (Psicólogo), NUTRICAO (Nutricionista)
    """
    MEDICINA = "MEDICINA"
    ENFERMAGEM = "ENFERMAGEM"
    ODONTOLOGIA = "ODONTOLOGIA"
    PSICOLOGIA = "PSICOLOGIA"
    NUTRICAO = "NUTRICAO"


MAPA_MODULO_POR_ESPECIALIDADE = {
    EspecialidadeSaude.MEDICINA: ModuloAPS.ESF,
    EspecialidadeSaude.ENFERMAGEM: ModuloAPS.ESF,
    EspecialidadeSaude.ODONTOLOGIA: ModuloAPS.ESF,
    EspecialidadeSaude.PSICOLOGIA: ModuloAPS.EMULTI,
    EspecialidadeSaude.NUTRICAO: ModuloAPS.EMULTI,
}


class ProfissionalSaude(Base):
    """
    Mantém o registro do corpo clínico (médicos, enfermeiros, cirurgiões-dentistas,
    psicólogos e nutricionistas), vincula às especialidades, módulos e UBS, e gerencia
    o acesso (autenticação) à página web (Seção 8.1, RF44 e RF45).
    """
    __tablename__ = "profissionais_saude"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    ubs_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False, index=True
    )
    nome: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(150), unique=True, nullable=False, index=True)
    cpf: Mapped[str] = mapped_column(String(14), unique=True, nullable=False)
    senha_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    registro_conselho: Mapped[str] = mapped_column(
        String(40), nullable=False, comment="Ex: CRM-PI 1234, COREN-PI, CRO-PI, CRP, CRN"
    )
    modulo: Mapped[ModuloAPS] = mapped_column(
        Enum(ModuloAPS, name="modulo_aps_saude_enum"),
        nullable=False,
        index=True,
    )
    especialidade: Mapped[EspecialidadeSaude] = mapped_column(
        Enum(EspecialidadeSaude, name="especialidade_saude_enum"),
        nullable=False,
        index=True,
    )
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    cadastrado_por_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False, comment="Auditoria RNF07"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
