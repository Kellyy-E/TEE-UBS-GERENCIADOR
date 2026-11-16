from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from app.core.security import RoleGestao
from app.models.saude import (
    MAPA_MODULO_POR_ESPECIALIDADE,
    EspecialidadeSaude,
    ModuloAPS,
)


class LoginProfissionalRequest(BaseModel):
    email: EmailStr
    senha: str


class TokenProfissionalResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    profissional_id: UUID
    role: RoleGestao = RoleGestao.PROFISSIONAL_SAUDE
    ubs_id: UUID
    modulo: ModuloAPS
    especialidade: EspecialidadeSaude


class ProfissionalSaudeCreate(BaseModel):
    """
    RF44 / RN01 / Seção 3.1: Cadastro de Profissional da Saúde pelo Funcionário da UBS,
    vinculando à UBS e à especialidade/módulo e habilitando seu acesso ao sistema (email + senha).
    """
    nome: str = Field(..., min_length=3, max_length=150)
    email: EmailStr = Field(..., description="RF44/RF45: E-mail de login na página web do profissional")
    cpf: str = Field(..., min_length=11, max_length=14)
    senha: str = Field(..., min_length=6, description="RF44/RF45: Senha inicial para acesso web")
    registro_conselho: str = Field(..., min_length=3, max_length=40, description="Ex: CRM-PI 12345, COREN-PI, CRO-PI, CRP, CRN")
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
        description="Opcional para Funcionário da UBS (usa o vínculo do próprio token). Obrigatório se criado por ADMIN.",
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
    email: Optional[EmailStr] = None
    senha: Optional[str] = Field(default=None, min_length=6)
    registro_conselho: Optional[str] = None
    especialidade: Optional[EspecialidadeSaude] = None
    ativo: Optional[bool] = None


class ProfissionalSaudeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    ubs_id: UUID
    nome: str
    email: EmailStr
    cpf: str
    registro_conselho: str
    modulo: ModuloAPS
    especialidade: EspecialidadeSaude
    ativo: bool
    cadastrado_por_id: UUID
    created_at: datetime
    updated_at: datetime
