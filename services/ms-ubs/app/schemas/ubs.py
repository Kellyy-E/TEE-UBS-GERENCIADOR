from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class UBSCreate(BaseModel):
    cnes: str = Field(..., min_length=4, max_length=20, description="Código CNES da UBS")
    nome: str = Field(..., min_length=3, max_length=150)
    endereco: str
    bairro: str
    cidade: str = "Picos"
    uf: str = Field(default="PI", min_length=2, max_length=2)
    telefone: Optional[str] = None
    horario_funcionamento: str = "Seg-Sex 07:00 às 17:00"


class UBSUpdate(BaseModel):
    nome: Optional[str] = None
    endereco: Optional[str] = None
    bairro: Optional[str] = None
    telefone: Optional[str] = None
    horario_funcionamento: Optional[str] = None
    ativa: Optional[bool] = None


class UBSResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    cnes: str
    nome: str
    endereco: str
    bairro: str
    cidade: str
    uf: str
    telefone: Optional[str]
    horario_funcionamento: str
    ativa: bool
    created_at: datetime
    updated_at: datetime

