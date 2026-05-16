# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

**Backend (from `backend/`):**
```bash
source .venv/bin/activate
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000   # dev server (port 8000)
pytest                     # all tests
pytest -k test_name        # single test
ruff check .               # lint
alembic upgrade head       # apply migrations
alembic revision --autogenerate -m "description"  # generate migration
```

**Frontend (from `frontend/`):**
```bash
npm run dev    # dev server (port 5173)
npm test       # tests
npm run build  # type-check + build
```

**Infrastructure:**
```bash
docker-compose up -d   # PostgreSQL + Redis (only needed for production mode)
```

## Local Development Without Docker

The backend defaults to SQLite (`sqlite+aiosqlite:///./notelink-dev.db`) when `DATABASE_URL` is not set. You can run the backend and all tests without Docker. PostgreSQL with pgvector is only required for production or pgvector-specific features.

Set `NOTELINK_MOCK_MODEL=1` in `.env.local` to bypass all LLM/embedding API calls.

## Architecture

### Document Processing Pipeline

Upload → `create_document_record()` → `ProcessingTask` → background worker → `process_document_pipeline()` → parse → chunk → embed → `rebuild_kb_assets()` (concepts, relations, wiki, graph).

Background task mode is controlled by settings:
- **Default dev mode** (`notelink_local_background_tasks=true`): spawns a local subprocess worker; no Celery required.
- **Test mode** (`APP_ENV=test` + `NOTELINK_CELERY_EAGER=1` + `NOTELINK_MOCK_MODEL=1`): runs synchronously inline.
- **Production**: Celery + Redis worker handles all processing.

### API Conventions

All routes wrap successes with `ok(data)` → `{"data": ..., "request_id": "req_..."}`. Errors raise `ApiError(code, message, http_status)` which the global handler converts to `{"error": {"code", "message", "details"}, "request_id": ...}`.

Auth uses an HTTP-only `notelink_access` JWT cookie. All mutating endpoints additionally require an `X-CSRF-Token` header matching the `csrf_token` cookie (double-submit CSRF protection). This is enforced by the `csrf_protect` dependency in `app/api/deps.py`.

All model IDs are generated with `new_id("prefix")` from `app/core/security.py`.

### Model Gateway

`config/model-router.yaml` defines named profiles (provider, model, API key env var) and roles (which profiles to use for `wiki_compile`, `qa_answer`, `json_extract`, etc.). The `ModelRouter` in `app/model_gateway/router.py` selects a profile per role using `priority` or `weighted_round_robin` strategy. Setting `NOTELINK_MOCK_MODEL=1` makes the router return mock responses without calling any API.

### Hermes Agent

`HermesRunner` in `app/agents/hermes_runner.py` wraps an external `hermes` CLI binary (discovered via `HERMES_BIN` env var or PATH). It runs Hermes with a scoped `WIKI_PATH` pointing to `data/kbs/<kb_id>/` and injects the selected model profile as env vars. If the binary is absent or no real API key is configured, it raises `ApiError`.

### Frontend Routing

The frontend has no React Router. `App.tsx` manages all view state (auth, selected KB, share mode) directly. Public share pages are detected from `window.location.pathname` matching `/share/<token>`. The `src/figma/` directory contains Figma design-spec components that are not wired into the production UI.

### Testing

`backend/app/tests/conftest.py` sets all environment variables (including `DATABASE_URL=sqlite+aiosqlite:///./notelink-test.db`) before any app imports. The `reset_db` fixture (autouse) drops and recreates all tables before each test, providing full isolation. Use the `client` fixture for HTTPX async requests and `register_login()` to get a CSRF header dict.

## Configuration

Settings are loaded from `.env.local` by `app/core/config.py` (Pydantic `BaseSettings`, cached with `@lru_cache`). Key non-obvious settings:

| Setting | Default | Purpose |
|---|---|---|
| `NOTELINK_MOCK_MODEL` | `0` | Skip all LLM/embedding calls |
| `NOTELINK_LOCAL_BACKGROUND_TASKS` | `1` | Use local subprocess worker instead of Celery |
| `NOTELINK_CELERY_EAGER` | `0` | Run Celery tasks synchronously (test use only) |
| `NOTELINK_HERMES_TIMEOUT_SECONDS` | `240` | Max wall time for a Hermes agent run |
| `GRAPH_MIN_CONFIDENCE` | `0.45` | Minimum confidence to include a relation in the graph |
| `KB_DATA_DIR` | `data/kbs/` | Root for per-KB file storage and Hermes wiki directories |

## Adding a Feature

**New API endpoint:** schema in `app/schemas.py` → DB model in `app/db/models.py` → service in `app/services/` → route in `app/api/routes_*.py` → register in `app/main.py`.

**New model migration:** modify `app/db/models.py` → `alembic revision --autogenerate -m "..."` → review generated SQL → `alembic upgrade head`.

**New frontend data fetch:** add function to `src/api/notelink.ts` using `unwrap<Type>(api.get(...))`, then use `useQuery`/`useMutation` from React Query.
