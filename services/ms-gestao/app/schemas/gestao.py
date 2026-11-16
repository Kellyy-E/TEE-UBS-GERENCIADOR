from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.core.security import RoleGestao


class LoginRequest(BaseModel):
    email: EmailStr
    senha: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: UUID
    role: RoleGestao
    ubs_id: Optional[UUID] = None


class FuncionarioUBSCreate(BaseModel):
    """Schema para Fase 2 (RF37): Delegação Administrativa com vínculo obrigatório à UBS (RN01 / RF39)."""
    nome: str = Field(..., min_length=3, max_length=150)
    email: EmailStr
    cpf: str = Field(..., min_length=11, max_length=14)
    senha: str = Field(..., min_length=6)
    ubs_id: UUID = Field(..., description="Identificador único da UBS criada na Fase 1 (RN01)")


class FuncionarioUBSUpdate(BaseModel):
    """Schema para gerenciamento de privilégios e acessos dos Funcionários da UBS pelo Administrador (RF38)."""
    nome: Optional[str] = Field(default=None, min_length=3, max_length=150)
    email: Optional[EmailStr] = None
    senha: Optional[str] = Field(default=None, min_length=6)
    role: Optional[RoleGestao] = Field(
        default=None,
        description="RF38: Permite gerenciar o perfil/privilégio administrativo",
    )
    ubs_id: Optional[UUID] = Field(
        default=None,
        description="RN01 / RF38: Permite atualizar a unidade de saúde vinculada",
    )
    ativo: Optional[bool] = Field(
        default=None,
        description="RF38: Permite habilitar ou revogar o acesso do funcionário ao sistema",
    )


class ProfissionalGestaoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    nome: str
    email: EmailStr
    cpf: str
    role: RoleGestao
    ubs_id: Optional[UUID]
    ativo: bool
    created_at: datetime
    updated_at: datetime
