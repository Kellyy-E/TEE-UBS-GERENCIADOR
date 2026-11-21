from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.saude import (
    MAPA_MODULO_POR_ESPECIALIDADE,
    EspecialidadeSaude,
    ModuloAPS,
)


class ProfissionalSaudeCreate(BaseModel):
    """
    RF44 / RN01 / Seção 3.1: Cadastro de Profissional da Saúde pelo Funcionário da UBS,
    vinculando à UBS e à especialidade/módulo.
    """
    nome: str = Field(..., min_length=3, max_length=150)
    cpf: str = Field(..., min_length=11, max_length=14)
    registro_conselho: str = Field(
        ...,
        min_length=3,
        max_length=40,
        description="Ex: CRM-PI 12345, COREN-PI, CRO-PI, CRP, CRN",
    )
    especialidade: EspecialidadeSaude = Field(
        ...,
        description="MEDICINA, ENFERMAGEM ou ODONTOLOGIA (Módulo ESF) | PSICOLOGIA ou NUTRICAO (Módulo eMulti)",
    )
    modulo: Optional[ModuloAPS] = Field(
        default=None,
        description="Opcional: se informado, deve corresponder à especialidade segundo a Seção 3.1.",
    )
    ubs_id: Optional[UUID] = Field(
        default=None,
        description="Para Funcionário da UBS usa automaticamente o vínculo do token. Para ADMIN é opcional (pode cadastrar sem UBS).",
    )

    @model_validator(mode="after")
    def validar_modulo_especialidade(self) -> "ProfissionalSaudeCreate":
        modulo_esperado = MAPA_MODULO_POR_ESPECIALIDADE[self.especialidade]
        if self.modulo is not None and self.modulo != modulo_esperado:
            raise ValueError(
                f"A especialidade '{self.especialidade.value}' pertence obrigatoriamente ao módulo '{modulo_esperado.value}' (Seção 3.1)."
            )
        self.modulo = modulo_esperado
        return self


class ProfissionalSaudeUpdate(BaseModel):
    nome: Optional[str] = None
    registro_conselho: Optional[str] = None
    especialidade: Optional[EspecialidadeSaude] = None
    ubs_id: Optional[UUID] = None
    ativo: Optional[bool] = None


class ProfissionalSaudeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    ubs_id: Optional[UUID] = None
    nome: str
    cpf: str
    registro_conselho: str
    modulo: ModuloAPS
    especialidade: EspecialidadeSaude
    ativo: bool
    cadastrado_por_id: UUID
    created_at: datetime
    updated_at: datetime
