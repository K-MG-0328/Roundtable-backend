from abc import ABC, abstractmethod


class TokenIssuerPort(ABC):
    @abstractmethod
    def issue(self, user_id: str) -> str: ...

    @abstractmethod
    def decode(self, token: str) -> str:
        """Return user_id. Raise AppException(401, ...) on invalid/expired token."""
        ...
