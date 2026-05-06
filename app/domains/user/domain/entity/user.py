from dataclasses import dataclass
from datetime import datetime


@dataclass
class User:
    id: str | None
    provider: str
    provider_user_id: str
    email: str | None
    nickname: str | None
    created_at: datetime
