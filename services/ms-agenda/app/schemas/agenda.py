from datetime import date, datetime, time
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.agenda import (
    ClassificacaoAgenda,
    EspecialidadeSaude,
    ModuloAPS,
    RecorrenciaAgenda,
    StatusAgenda,
    StatusTurno,
)

DIAS_VALIDOS = {"SEG", "TER", "QUA", "QUI", "SEX", "SAB", "DOM"}


class AgendaCreate(BaseModel):
    """
    Schema para abertura e configuração de Agenda (RN02, RF01, RF02, RF03).
    """
    modulo: Optional[ModuloAPS] = Field(
        default=None,
        description="RF02 / RN02: Módulo ESF ou EMULTI. Se omitido, é inferido da especialidade do profissional.",
    )
    profissional_saude_id: UUID
    classificacao: ClassificacaoAgenda = Field(
        ...,
        description="RF03: Classificação obrigatória (LIVRE, GESTANTE, DOENCA_CRONICA, CRIANCA ou PUERPERA)",
    )
    data_inicio: date
    data_fim: date
    dias_atendimento: List[str] = Field(
        ...,
        min_length=1,
        description="Lista de dias da semana: SEG, TER, QUA, QUI, SEX, SAB, DOM",
    )
    horario_inicio: time
    horario_fim: time
    duracao_agenda_minutos: int = Field(default=30, ge=5, le=240)
    recorrencia: RecorrenciaAgenda = RecorrenciaAgenda.SEMANAL
    quantidade_vagas: int = Field(..., ge=1, le=200)
    abrir_imediatamente: bool = Field(
        default=True,
        description="RF01: Quando True, já abre a agenda com status 'AGENDA_ABERTA'",
    )
    ubs_id: Optional[UUID] = Field(
        default=None,
        description="Opcional para Funcionário da UBS (extraído do token JWT).",
    )

    @model_validator(mode="after")
    def validar_periodo_e_dias(self) -> "AgendaCreate":
        if self.data_fim < self.data_inicio:
            raise ValueError("A data_fim deve ser maior ou igual à data_inicio.")
        if self.horario_fim <= self.horario_inicio:
            raise ValueError("O horario_fim deve ser posterior ao horario_inicio.")
        dias_upper = [d.upper() for d in self.dias_atendimento]
        invalidos = set(dias_upper) - DIAS_VALIDOS
        if invalidos:
            raise ValueError(f"Dias de atendimento inválidos: {invalidos}. Use {DIAS_VALIDOS}.")
        self.dias_atendimento = dias_upper
        return self


class CancelamentoAgendaRequest(BaseModel):
    """
    Schema para cancelamento total ou parcial de uma agenda já criada (RF04, RN10, RNF07).
    """
    cancelamento_total: bool = Field(
        default=True,
        description="Se True, cancela toda a agenda. Se False, cancela apenas os turnos_ids informados (cancelamento parcial).",
    )
    turnos_ids: Optional[List[UUID]] = Field(
        default=None,
        description="Obrigatório quando cancelamento_total=False para cancelar parcialmente turnos específicos.",
    )
    motivo: str = Field(..., min_length=5, max_length=255)

    @model_validator(mode="after")
    def validar_cancelamento_parcial(self) -> "CancelamentoAgendaRequest":
        if not self.cancelamento_total and not self.turnos_ids:
            raise ValueError(
                "Para cancelamento parcial (cancelamento_total=False), informe ao menos um ID em 'turnos_ids'."
            )
        return self


class TurnoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    data_turno: date
    horario_inicio: time
    horario_fim: time
    vagas_totais: int
    vagas_disponiveis: int
    status: StatusTurno
    motivo_cancelamento: Optional[str]


class ReaberturaVagaResponse(BaseModel):
    turno_id: UUID
    agenda_id: UUID
    data_turno: date
    horario_inicio: time
    horario_fim: time
    vagas_totais: int
    vagas_disponiveis: int
    orientacao_pec: str


class AgendaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    ubs_id: UUID
    profissional_saude_id: UUID
    modulo: ModuloAPS
    especialidade: EspecialidadeSaude
    classificacao: ClassificacaoAgenda
    status: StatusAgenda
    data_inicio: date
    data_fim: date
    dias_atendimento: List[str]
    horario_inicio: time
    horario_fim: time
    duracao_agenda_minutos: int
    recorrencia: RecorrenciaAgenda
    quantidade_vagas: int
    criado_por_funcionario_id: UUID
    cancelado_por_funcionario_id: Optional[UUID]
    motivo_cancelamento: Optional[str]
    orientacao_pec: Optional[str] = None
    created_at: datetime
    turnos: List[TurnoResponse] = []
