# AGENTS.md

## Global Output Rule

- When generating an HTML report, save the `.html` file under `/Users/mychanging/Desktop/HTML报告/` by default.
- If that folder does not exist, create it first.
- Unless the user explicitly specifies another output path, do not place generated HTML reports on the desktop root or in the current working directory.

## Project Overview

NoteLink is a full-stack knowledge base app with a FastAPI backend and a React/Vite frontend.

- Backend: `backend/`, Python 3.11+, FastAPI, async SQLAlchemy, Alembic, PostgreSQL with pgvector, Redis/Celery.
- Frontend: `frontend/`, React 18, TypeScript, Vite, React Query, Zustand, TailwindCSS, Sigma/Graphology.
- Shared config and data: `config/`, `data/`, `.env.example`, `.env.local`, `docker-compose.yml`.
- Test fixtures and acceptance data: `test_data/`.

## Setup

Backend:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Frontend:

```bash
cd frontend
npm install
```

Database and cache:

```bash
docker-compose up -d
cd backend
alembic upgrade head
```

## Development Commands

Run the backend API:

```bash
cd backend
source .venv/bin/activate
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Run the frontend app:

```bash
cd frontend
npm run dev
```

Expected local URLs:

- API: `http://localhost:8000`
- Health check: `http://localhost:8000/api/health`
- Frontend: `http://localhost:5173`

## Testing and Quality

Backend:

```bash
cd backend
pytest
pytest -k test_name
pytest -v
```

Frontend:

```bash
cd frontend
npm test
npm run build
```

Backend lint configuration is in `backend/pyproject.toml`: ruff targets Python 3.11 with line length 100. Frontend TypeScript is strict and builds through `tsc -b && vite build`.

## Backend Notes

Important backend paths:

- `backend/app/main.py`: FastAPI app setup, middleware, error handlers, route registration.
- `backend/app/core/`: configuration, security, error handling, utilities.
- `backend/app/db/`: async database sessions, SQLAlchemy models, Alembic integration.
- `backend/app/api/routes_*.py`: API endpoints organized by domain.
- `backend/app/services/`: business logic.
- `backend/app/agents/`: AI agent orchestration.
- `backend/app/storage/`: file and knowledge base storage.
- `backend/app/model_gateway/`: model routing and provider integrations.
- `backend/alembic/versions/`: schema migrations.

When adding or changing a backend feature, keep route, schema, service, and model changes aligned. For schema updates, modify `app/db/models.py`, generate an Alembic migration, review it, then run `alembic upgrade head`.

## Frontend Notes

Important frontend paths:

- `frontend/src/main.tsx`: app entry point.
- `frontend/src/app/`: providers and router setup.
- `frontend/src/pages/`: full-page views.
- `frontend/src/components/`: reusable UI.
- `frontend/src/api/`: API client and query/mutation hooks.
- `frontend/src/stores/`: Zustand stores.
- `frontend/src/types/`: shared TypeScript types.

Use existing React Query hooks and API helpers from `src/api/` for server state. Keep UI consistent with the existing Tailwind and lucide-react patterns. Graph features use Sigma.js and Graphology.

## Configuration Notes

- Use `.env.example` as the public template; keep secrets in `.env.local`.
- Set `NOTELINK_MOCK_MODEL=1` in `.env.local` for local mock LLM responses.
- Model routing config lives in `config/model-router.yaml`.
- Knowledge base files default to `data/kbs/` unless `KB_DATA_DIR` overrides it.
- Default document upload limit is 20 MB; audio limit is 100 MB.
- The frontend dev origin is expected to be `http://localhost:5173` for CORS.

## Working Guidelines

- Prefer existing local patterns over introducing new abstractions.
- Keep edits scoped to the requested feature or fix.
- Do not commit generated caches, `node_modules`, virtual environments, local secrets, or local data artifacts unless explicitly requested.
- For substantial frontend changes, run or at least consider `npm run build`; for backend logic changes, run focused `pytest` tests.
