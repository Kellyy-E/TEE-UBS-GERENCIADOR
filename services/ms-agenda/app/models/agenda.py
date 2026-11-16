import enum
import uuid
from datetime import date, datetime, time, timezone
from typing import List, Optional

from sqlalchemy import Date, DateTime, Enum, ForeignKey, Integer, String, Time
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class ModuloAPS(str, enum.Enum):
    """Módulos da Atenção Primária à Saúde (Seção 3.1 / RN02 / RF02)"""
    ESF = "ESF"
    EMULTI = "EMULTI"


class EspecialidadeSaude(str, enum.Enum):
    """Especialidades oferecidas pela UBS por módulo (Seção 3.1)"""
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


class ClassificacaoAgenda(str, enum.Enum):
    """Classificação obrigatória da agenda por perfil de paciente (Seção 3.1, RN02 e RF03)"""
    LIVRE = "LIVRE"
    GESTANTE = "GESTANTE"
    DOENCA_CRONICA = "DOENCA_CRONICA"
    CRIANCA = "CRIANCA"
    PUERPERA = "PUERPERA"


class StatusAgenda(str, enum.Enum):
    RASCUNHO = "RASCUNHO"
    AGENDA_ABERTA = "AGENDA_ABERTA"
    CANCELADA_PARCIALMENTE = "CANCELADA_PARCIALMENTE"
    CANCELADA_TOTALMENTE = "CANCELADA_TOTALMENTE"
    ENCERRADA = "ENCERRADA"


class RecorrenciaAgenda(str, enum.Enum):
    UNICA = "UNICA"
    SEMANAL = "SEMANAL"
    QUINZENAL = "QUINZENAL"
    MENSAL = "MENSAL"


class StatusTurno(str, enum.Enum):
    ATIVO = "ATIVO"
    CANCELADO = "CANCELADO"


class Agenda(Base):
    """
    Entidade principal do Microsserviço de Agenda (RN02, RF01, RF02, RF03, RF04, RN10).
    """
    __tablename__ = "agendas"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    ubs_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False, index=True
    )
    profissional_saude_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False, index=True
    )
    modulo: Mapped[ModuloAPS] = mapped_column(
        Enum(ModuloAPS, name="modulo_agenda_enum"),
        nullable=False,
        index=True,
        comment="RN02 / RF02: Módulo ESF ou eMulti",
    )
    especialidade: Mapped[EspecialidadeSaude] = mapped_column(
        Enum(EspecialidadeSaude, name="especialidade_agenda_enum"),
        nullable=False,
        index=True,
    )
    classificacao: Mapped[ClassificacaoAgenda] = mapped_column(
        Enum(ClassificacaoAgenda, name="classificacao_agenda_enum"),
        nullable=False,
        index=True,
        comment="RF03: Livre, Gestante, Doença Crônica, Criança ou Puérpera",
    )
    status: Mapped[StatusAgenda] = mapped_column(
        Enum(StatusAgenda, name="status_agenda_enum"),
        nullable=False,
        default=StatusAgenda.AGENDA_ABERTA,
    )
    data_inicio: Mapped[date] = mapped_column(Date, nullable=False)
    data_fim: Mapped[date] = mapped_column(Date, nullable=False)
    dias_atendimento: Mapped[List[str]] = mapped_column(
        ARRAY(String(10)), nullable=False, comment="Ex: ['SEG', 'QUA', 'SEX']"
    )
    horario_inicio: Mapped[time] = mapped_column(Time, nullable=False)
    horario_fim: Mapped[time] = mapped_column(Time, nullable=False)
    duracao_agenda_minutos: Mapped[int] = mapped_column(
        Integer, nullable=False, default=30, comment="RN02: Duração do atendimento/agenda em minutos"
    )
    recorrencia: Mapped[RecorrenciaAgenda] = mapped_column(
        Enum(RecorrenciaAgenda, name="recorrencia_agenda_enum"),
        nullable=False,
        default=RecorrenciaAgenda.SEMANAL,
    )
    quantidade_vagas: Mapped[int] = mapped_column(
        Integer, nullable=False, comment="RN02 / RF02: Quantidade de vagas por turno"
    )
    # Rastreabilidade e Auditabilidade (RNF07)
    criado_por_funcionario_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False
    )
    cancelado_por_funcionario_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    motivo_cancelamento: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    turnos: Mapped[List["TurnoAtendimento"]] = relationship(
        "TurnoAtendimento",
        back_populates="agenda",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class TurnoAtendimento(Base):
    """
    Representa os turnos/períodos de atendimento gerados por uma agenda aberta,
    permitindo controle de vagas disponíveis (RF06), reabertura manual de vaga (RN05/RF19)
    e cancelamento parcial por turno (RF04/RN10).
    """
    __tablename__ = "turnos_atendimento"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    agenda_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("agendas.id", ondelete="CASCADE"), nullable=False, index=True
    )
    data_turno: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    horario_inicio: Mapped[time] = mapped_column(Time, nullable=False)
    horario_fim: Mapped[time] = mapped_column(Time, nullable=False)
    vagas_totais: Mapped[int] = mapped_column(Integer, nullable=False)
    vagas_disponiveis: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[StatusTurno] = mapped_column(
        Enum(StatusTurno, name="status_turno_enum"),
        nullable=False,
        default=StatusTurno.ATIVO,
    )
    motivo_cancelamento: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    agenda: Mapped["Agenda"] = relationship("Agenda", back_populates="turnos")
