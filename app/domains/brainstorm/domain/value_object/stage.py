from enum import Enum


class Stage(str, Enum):
    GENERATION = "GENERATION"
    SELF_CRITIQUE = "SELF_CRITIQUE"
    REVISION = "REVISION"
    SYNTHESIS = "SYNTHESIS"


class SessionStatus(str, Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class ModelProvider(str, Enum):
    ANTHROPIC = "ANTHROPIC"
    OPENAI = "OPENAI"
    GOOGLE = "GOOGLE"
