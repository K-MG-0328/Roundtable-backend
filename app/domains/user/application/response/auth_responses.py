from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class UserDTO(BaseModel):
    id: str
    provider: str
    email: str | None
    nickname: str | None
    created_at: datetime


class AuthResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: UserDTO
