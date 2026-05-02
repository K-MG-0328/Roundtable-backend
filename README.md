# fastapi-ddd-starter

Python 3.13 + FastAPI + SQLAlchemy(async) + PostgreSQL + Redis + Alembic 기반의 4-layer(Hexagonal/DDD) 백엔드 스타터.

## 포함된 것

- **FastAPI** + uvicorn[standard] · ASGI lifespan + CORS + 글로벌 예외 핸들러
- **SQLAlchemy 2.0 async** + asyncpg · `get_db()` 패턴, 풀링/헬스체크 내장
- **Redis (asyncio)** singleton + `get_redis()`
- **Alembic** async 마이그레이션 (`alembic/env.py`)
- **Pydantic BaseSettings** + `@lru_cache` 싱글톤 (`infrastructure/config/settings.py`)
- **JWT 토큰** 의존성 (`python-jose[cryptography]`) — JWT env까지 셋업되어 있음
- **공통 응답 스키마** `BaseResponse[T]` (`.ok()` / `.fail()` 헬퍼)
- **커스텀 예외** `AppException` + 글로벌 핸들러
- **로깅** 콘솔 + 일일 로테이션 파일 + extra fields formatter + httpx 로그 마스킹
- **4-layer 디렉토리 구조** — domain / application / adapter / infrastructure
- Ruff (lint+format) · mypy (strict) · pytest (asyncio) · pre-commit
- Dockerfile (uv multi-stage) · docker-compose (postgres + redis)
- GitHub Actions CI (ruff + mypy + pytest + alembic smoke)

## 시작하기

### 옵션 A — GitHub Template

1. GitHub repo 페이지에서 **Use this template** 클릭
2. 새로 만든 repo를 clone

### 옵션 B — 직접 clone / 폴더 복사

```bash
git clone <this-repo-url> my-project
cd my-project
rm -rf .git && git init -b main
```

또는 단순 폴더 복사:

```bash
cp -r /path/to/fastapi-ddd-starter ./my-project
cd ./my-project
rm -rf .git && git init -b main
```

### 공통 설정

```bash
uv sync                              # 의존성 설치
cp .env.example .env                 # 비밀 값 채워넣기
docker compose up -d postgres redis  # 인프라 기동
make migrate                         # alembic upgrade head
make dev                             # http://localhost:8000
```

헬스체크:

```bash
curl http://localhost:8000/api/v1/health
# → {"success":true,"message":"success","data":{"status":"ok"}}
```

## 새 프로젝트로 시작할 때 갈아끼울 것

| 위치 | 현재 | → 바꿀 것 |
|---|---|---|
| `pyproject.toml` `name` | `backend_starter` | 프로젝트 패키지 이름 |
| `pyproject.toml` `description` | `FastAPI + Hexagonal + DDD backend` | 프로젝트 설명 |
| `main.py` `FastAPI(title=...)` | `Backend Starter` | 서비스 이름 |
| `main.py` `root()` 메시지 | `Backend Starter` | 동일 |
| `alembic.ini:1` 코멘트 | `for Backend Starter.` | `for <프로젝트>.` |
| `docker-compose.yml` `container_name` | `backend_starter_*` | `<slug>_*` (3개: backend/postgres/redis) |
| `docker-compose.yml` `networks` | `backend-starter-net` | `<slug>-net` |
| `docker-compose.yml` `POSTGRES_DB` | `backend_starter` | `<db_name>` |
| `.env.example` 헤더 + `POSTGRES_DB` | `Backend Starter`, `backend_starter` | 동일하게 |
| `.github/workflows/ci.yml` `POSTGRES_DB` | `backend_starter_test` | `<db_name>_test` |
| `LICENSE` | `Backend Starter contributors` | 본인/팀 명의 |
| `README.md` | (이 파일 자체) | 프로젝트 설명으로 교체 |

한 번에 일괄 치환:

```bash
# 프로젝트 slug가 my-project, DB 이름이 my_project 라면
grep -rl --exclude-dir=.git --exclude-dir=.venv "backend_starter" . | xargs sed -i '' 's/backend_starter/my_project/g'
grep -rl --exclude-dir=.git --exclude-dir=.venv "Backend Starter" . | xargs sed -i '' 's/Backend Starter/MyProject/g'
```

> macOS는 `sed -i ''`, Linux는 `sed -i`.

## 디렉토리 구조

```
.
├── main.py                      # FastAPI 부트스트랩 (lifespan / CORS / 예외 핸들러)
├── pyproject.toml               # 의존성 + ruff/mypy/pytest 설정
├── alembic/                     # DB 마이그레이션 (async)
├── docker-compose.yml           # postgres + redis (+ fastapi)
├── Dockerfile                   # uv multi-stage build
├── Makefile                     # dev/test/lint/migrate/up/down 단축 명령
├── CLAUDE.md                    # 아키텍처 규칙 (도메인 추가 시 반드시 읽기)
├── tests/                       # pytest + AsyncClient
└── app/
    ├── adapter/inbound/api/     # 공통 라우터 (health, v1_router)
    ├── common/                  # exception, response (BaseResponse)
    ├── domains/                 # 도메인별 4계층 코드 (사용자가 채움)
    │   └── <domain>/
    │       ├── domain/          # Entity, Value Object, Domain Service
    │       ├── application/     # UseCase, Port, Request/Response DTO
    │       ├── adapter/         # Inbound (api), Outbound (persistence/external)
    │       └── infrastructure/  # ORM, Mapper
    └── infrastructure/
        ├── config/              # Settings (BaseSettings) + logging
        ├── database/            # async engine, get_db()
        └── cache/               # Redis singleton
```

새 도메인 작성 단계는 [`CLAUDE.md`의 "새 도메인 만들기"](./CLAUDE.md#새-도메인-만들기--단계별-가이드) 참고.

## 옵션 모듈 추가하기

스타터에는 **포함되지 않은** 모듈들. 필요하면 직접 추가.

### LLM (OpenAI 등)

`uv add openai` 후 `app/infrastructure/external/`에 Port/Adapter 추가:

```python
# app/infrastructure/external/llm_client_port.py
from abc import ABC, abstractmethod
from typing import Sequence

class LlmClientPort(ABC):
    @abstractmethod
    async def generate(self, prompt: str) -> str: ...

    @abstractmethod
    async def embed(self, texts: Sequence[str]) -> list[list[float]]: ...
```

```python
# app/infrastructure/external/openai_llm_client.py
from openai import AsyncOpenAI
from app.infrastructure.config.settings import get_settings
from app.infrastructure.external.llm_client_port import LlmClientPort

class OpenAILlmClient(LlmClientPort):
    def __init__(self, client: AsyncOpenAI, default_model: str, embedding_model: str):
        self._client = client
        self._default_model = default_model
        self._embedding_model = embedding_model

    async def generate(self, prompt: str) -> str:
        resp = await self._client.responses.create(model=self._default_model, input=prompt)
        return resp.output_text

    async def embed(self, texts):
        resp = await self._client.embeddings.create(model=self._embedding_model, input=list(texts))
        return [e.embedding for e in resp.data]
```

`Settings`에 `openai_api_key`, `openai_default_model`, `openai_embedding_model` 필드 추가, `.env.example`에도 `OPENAI_*` env 추가.

### pgvector (벡터 DB)

```bash
uv add pgvector
# docker-compose.yml: image: postgres:17-alpine → pgvector/pgvector:pg17
```

`app/infrastructure/database/vector_database.py`를 추가 (기존 `database.py`를 복사하고 별도 engine/session_local로 분리).

### JWT를 안 쓰고 싶다면 (제거)

```bash
# 1) 의존성 제거
uv remove python-jose cryptography

# 2) settings.py 에서 JWT 4줄 제거 (jwt_secret_key, jwt_algorithm, session_ttl_seconds)

# 3) .env.example의 JWT 섹션 + ci.yml의 JWT env 섹션 제거
```

## 스크립트 (`make help`)

```bash
make install         # uv sync
make dev             # uvicorn 개발 서버 (--reload)
make test            # pytest
make lint            # ruff check + format check
make fmt             # ruff format + autofix
make typecheck       # mypy app
make migrate         # alembic upgrade head
make migration MSG="..." # alembic revision --autogenerate
make up / make down  # docker compose postgres+redis
make logs            # docker compose logs -f
```

## 아키텍처

- **Hexagonal (Ports & Adapters) + DDD** 4계층
- 의존성 방향: Adapter → Application → Domain. Infrastructure는 Adapter/Application에서만 사용
- **Domain 레이어는 외부(FastAPI/SQLAlchemy/Redis/Pydantic 등) import 금지** — 순수 Python

전체 규칙은 [`CLAUDE.md`](./CLAUDE.md) 참고.
