from datetime import datetime, timedelta, timezone
from typing import Any, cast

from jose import JWTError, jwt

from app.common.exception.app_exception import AppException
from app.domains.user.application.port.token_issuer_port import TokenIssuerPort

DEFAULT_EXPIRE_DAYS = 7


class JoseTokenIssuer(TokenIssuerPort):
    def __init__(
        self,
        secret_key: str,
        algorithm: str = "HS256",
        expire_days: int = DEFAULT_EXPIRE_DAYS,
    ) -> None:
        self._secret = secret_key
        self._algorithm = algorithm
        self._expire = timedelta(days=expire_days)

    def issue(self, user_id: str) -> str:
        now = datetime.now(timezone.utc)
        payload: dict[str, Any] = {
            "sub": user_id,
            "iat": int(now.timestamp()),
            "exp": int((now + self._expire).timestamp()),
        }
        token = jwt.encode(payload, self._secret, algorithm=self._algorithm)
        return cast(str, token)

    def decode(self, token: str) -> str:
        try:
            payload = jwt.decode(token, self._secret, algorithms=[self._algorithm])
        except JWTError as exc:
            raise AppException(401, "Invalid or expired token") from exc
        sub = payload.get("sub")
        if not isinstance(sub, str) or not sub:
            raise AppException(401, "Invalid token payload")
        return sub
