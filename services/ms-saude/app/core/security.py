import os
from enum import Enum
from typing import Optional
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from pydantic import BaseModel

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "super-secret-pet-saude-digital-key")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")

bearer_scheme = HTTPBearer()


class RoleGestao(str, Enum):
    ADMIN = "ADMIN"
    FUNCIONARIO_UBS = "FUNCIONARIO_UBS"


class CurrentUser(BaseModel):
    user_id: UUID
    email: str
    role: RoleGestao
    ubs_id: Optional[UUID] = None


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> CurrentUser:
    token = credentials.credentials
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
        user_id = payload.get("sub")
        email = payload.get("email")
        role = payload.get("role")
        ubs_id = payload.get("ubs_id")
        if not user_id or not role:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token JWT inválido: campos obrigatórios ausentes.",
            )
        return CurrentUser(
            user_id=UUID(user_id),
            email=email,
            role=RoleGestao(role),
            ubs_id=UUID(ubs_id) if ubs_id else None,
        )
    except (JWTError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciais inválidas ou expiradas.",
        ) from exc


def require_funcionario_ubs(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    """Garante vínculo obrigatório a uma unidade (RN01/RNF08) ou perfil Administrador."""
    if user.role == RoleGestao.FUNCIONARIO_UBS and not user.ubs_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Violação RN01: Funcionário não possui vínculo ativo com uma UBS.",
        )
    return user
