# Roundtable — Backend

[![CI](https://github.com/K-MG-0328/Roundtable-backend/actions/workflows/ci.yml/badge.svg)](https://github.com/K-MG-0328/Roundtable-backend/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](./LICENSE)
[![Python 3.13](https://img.shields.io/badge/python-3.13-blue.svg)](https://www.python.org/)

질문 하나를 던지면 여러 역할의 LLM이 각자의 관점으로 답하고 마지막에 종합자가 정리해주는 멀티-LLM 브레인스토밍 백엔드.

## Roundtable이 뭐야

기획·제품 의사결정처럼 한 사람의 머리로는 다 못 보는 주제에 쓰라고 만든 도구. 사용자가 질문을 던지면 백엔드가 4-stage 파이프라인을 백그라운드로 돌린다:

1. 여러 역할(제안자 / 사용자 옹호자 / 리스크 헌터 / 종합자 등)이 각자의 시각으로 의견을 작성
2. 서로의 의견에 반박·보완을 추가
3. 종합자가 모든 흐름을 묶어 결론을 정리
4. 결과를 프론트엔드([`K-MG-0328/Roundtable-frontend`](https://github.com/K-MG-0328/Roundtable-frontend))에서 그리드 + PDF 인쇄 + 공유 링크로 노출

각 역할은 Anthropic / OpenAI / Google 중 임의의 모델에 라우팅 가능 — 한 세션에서 여러 프로바이더가 섞여 돌아간다.

## 주요 기능

- 4-stage 브레인스토밍 파이프라인 (FastAPI BackgroundTasks 기반 비동기 진행)
- 멀티-프로바이더 LLM 라우팅 — Anthropic / OpenAI / Google
- 역할별 페르소나 시스템 (`/personas` 엔드포인트로 조회)
- 카카오 OAuth 2.0 + JWT 인증 (서버 주도 Authorization Code 흐름)
- 익명 사용 가능 — 비로그인 유저도 세션 생성·조회 풀 기능
- 로그인 시 **My Crew**: 사용자별 세션 목록 (커서 기반 페이지네이션)

## 스택

- **Python 3.13** · FastAPI 0.115 · uvicorn[standard]
- **SQLAlchemy 2.0 async** + asyncpg · Alembic
- **Redis** (asyncio)
- **JWT** (`python-jose[cryptography]`)
- LLM SDK: `anthropic`, `openai`, `google-genai`
- 검사: Ruff (lint+format) · mypy (strict, `disallow_any_explicit`) · pytest (asyncio)

## 아키텍처

DDD / Hexagonal 4-layer:

```
Adapter        (FastAPI router, persistence, external clients)
   ↓
Application    (usecase, port)
   ↓
Domain         (entity, value object)  ← 외부 import 0개
   ↑
Infrastructure (ORM, mapper, settings, db, redis)
```

- 도메인 레이어는 FastAPI / SQLAlchemy / Pydantic 등 어떤 외부 라이브러리도 import 하지 않는 순수 Python
- mypy strict + `disallow_any_explicit` 전체 적용
- 도메인은 `app/domains/{brainstorm,user}/` 두 개

전체 규칙은 [`CLAUDE.md`](./CLAUDE.md) 참고.

## 빠른 시작

### 사전 요구

- Python 3.13
- [uv](https://docs.astral.sh/uv/)
- Docker (Postgres + Redis 컨테이너용)
- (선택) 카카오 개발자 콘솔 앱 — REST API Key, Redirect URI 등록 필요
- (선택) Anthropic / OpenAI / Google API 키 — 실제 사용할 프로바이더 것만

### 실행

```sh
git clone https://github.com/K-MG-0328/Roundtable-backend.git
cd Roundtable-backend

uv sync                                # 의존성 설치
cp .env.example .env                   # 키/시크릿 채우기
docker compose up -d postgres redis    # 인프라 기동
make migrate                           # 스키마 적용
make dev                               # http://localhost:8004
```

헬스체크:

```sh
curl http://localhost:8004/api/v1/health
# → {"success":true,"message":"success","data":{"status":"ok"}}
```

## 개발

| 명령 | 설명 |
| --- | --- |
| `make dev` | uvicorn 개발 서버 (`--reload`, port 8004) |
| `make test` | pytest |
| `make lint` | ruff check + format check |
| `make fmt` | ruff format + autofix |
| `make typecheck` | mypy app |
| `make migrate` | alembic upgrade head |
| `make migration MSG="..."` | 마이그레이션 자동 생성 |
| `make up` / `make down` | docker compose postgres+redis |

## API 개요

모두 `/api/v1` 프리픽스. 전체 스키마는 서버 기동 후 `http://localhost:8004/docs` 에서 확인.

| Method | Path | 설명 |
| --- | --- | --- |
| `GET` | `/health` | 헬스체크 |
| `GET` | `/brainstorm/personas` | 사용 가능한 역할 목록 |
| `POST` | `/brainstorm/sessions` | 세션 생성 (백그라운드 파이프라인 트리거) |
| `GET` | `/brainstorm/sessions/{id}` | 세션 상세 — 역할별 응답 + Synthesis |
| `GET` | `/brainstorm/sessions?cursor=...` | 내 세션 목록 (인증 필요, 커서 페이징) |
| `GET` | `/auth/kakao/login` → `/kakao/callback` | 카카오 OAuth 흐름 |
| `GET` | `/auth/me` | 현재 인증 유저 |
| `POST` | `/auth/logout` | 로그아웃 (JWT는 stateless) |

## 프로젝트 구조

```
app/
├── adapter/         # 공통 인바운드 (v1_router, health_router)
├── common/          # auth deps, exception, logging
├── domains/
│   ├── brainstorm/  # 4-layer (domain/application/adapter/infrastructure)
│   └── user/        # 4-layer
└── infrastructure/  # 공통 (config, db, redis, http)
alembic/             # 마이그레이션
tests/               # pytest
```

## 형제 레포

프론트엔드는 [`K-MG-0328/Roundtable-frontend`](https://github.com/K-MG-0328/Roundtable-frontend).

## 라이선스

[MIT](./LICENSE)
