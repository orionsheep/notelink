# NoteLink MVP Implementation Audit

更新时间：2026-05-14

## Objective

按 `docs/NoteLink网站开发Spec细化版.md` 从空仓库实现 NoteLink MVP，并使用 `test_data/fixtures/` 与 `docs/NoteLink测试数据与验收标准.md` 做可运行验收。不得提交真实 API Key；真实密钥只允许来自系统环境或 `.env.local`。

## Prompt-To-Artifact Checklist

| Requirement | Evidence | Status |
| --- | --- | --- |
| 先读 5 个指定文件 | 已读取 `docs/NoteLink网站开发Spec细化版.md`、`docs/NoteLink测试数据与验收标准.md`、`test_data/README.md`、`test_data/fixtures/manifest.json`、`test_data/fixtures/expected/acceptance_cases.json` | done |
| 空仓库工程初始化 | `docker-compose.yml`、`backend/`、`frontend/`、`config/model-router.yaml`、`.env.example`、`.gitignore` 已创建 | done |
| PostgreSQL 16 + pgvector + Redis Compose | `docker-compose.yml` 使用 `pgvector/pgvector:pg16` 与 `redis:7-alpine`; `docker compose up -d postgres redis` 后两者 healthy | verified |
| FastAPI + SQLAlchemy 2.x + Alembic | `backend/app/main.py`、`backend/app/db/models.py`、`backend/alembic/versions/0001_initial_schema.py` | done |
| Celery + Redis | `backend/app/workers/celery_app.py`、`backend/app/workers/tasks.py`; Redis container healthy | done |
| Auth + sessions + HttpOnly cookie + CSRF | `routes_auth.py`、`api/deps.py`; backend tests cover auth, unauthorized, CSRF | done |
| Knowledge base CRUD | `routes_kb.py`; backend tests cover create/list | done |
| Upload validation | `routes_documents.py` and `document_service.py`; tests cover unsupported file; smoke covers Demo upload | done |
| Supported formats | Parser supports PDF, DOC, DOCX, MD, Markdown, TXT, PNG/JPG/JPEG/WEBP, WAV/MP3/M4A/AAC via extension routing | implemented |
| DOC legacy support | `document_parser.py` uses LibreOffice headless, falls back to `textutil`; smoke uploaded legacy `.doc` and reached `ready` with 9 chunks | verified on this Mac |
| Text PDF, scanned PDF OCR, image OCR, audio ASR | Text PDF via PyMuPDF; scanned/image/audio route to cloud abstraction or explicit mock | implemented; real cloud provider not verified |
| OCR/ASR cloud abstraction | `external_text_services.py` supports mock and configurable HTTP endpoints `ALIYUN_OCR_ENDPOINT` / `ALIYUN_ASR_ENDPOINT` with Bearer key | implemented; real endpoint not configured |
| Chunk fields and source traceability | `chunks` table includes page/paragraph/section/OCR/time/bbox/hash fields; smoke verifies citations from chunks | implemented |
| ModelRouter profiles and strategies | `config/model-router.yaml` plus `model_gateway/router.py`; smoke covers chat, embedding, rerank, sticky | verified; default Pro profile is blocked by provider account permission |
| Embedding Qwen 4096, no fallback | `embedding.qwen3_8b_4096` pinned; router rejects non-4096 embedding profile | done |
| pgvector schema vector(4096) | `Vector4096` maps to pgvector `Vector(4096)` on PostgreSQL; `format_type` verified `vector(4096)`; retrieval uses pgvector `<=>` exact cosine ordering | verified |
| Rerank profile | `rerank.qwen3_8b` in router and QA service; real smoke returned ranked scores | verified |
| Hermes Runner and controlled toolset | `agents/hermes_runner.py` and `agents/notelink_skill/` inject one selected profile and `WIKI_PATH`; `requirements.txt` pins Hermes Agent commit `08671d877108769e99ce649bd9ea93a861a0b19b` | done |
| Hermes llm-wiki check | `scripts/check_hermes_runtime.py` verifies Hermes CLI and caches the pinned Hermes source tree only for `skills/research/llm-wiki` when needed | verified |
| Wiki pages, links, relations, lint | `knowledge_builder.py`, `routes_wiki.py`; smoke produced 30 pages and 60 graph edges | mock/deterministic MVP done |
| Graph page with Sigma/Graphology/ForceAtlas2 | `frontend/src/components/graph/GraphCanvas.tsx`, `GraphPage.tsx` | done |
| QA with citations and insufficient response | `routes_qa.py`; tests and smoke cover in-scope and medical out-of-scope question | done |
| Statistics | `metrics_service.py`; KB and share payloads include stats | done |
| Sharing with theme, QR, stats, expiry, password, nonce/rate limit | `routes_share.py`; tests cover nonce and per-IP rate limit; smoke covers password share and anonymous read | done |
| Share APIs scoped to `/api/share/{token}` | `SharePage.tsx` calls only share-scoped public endpoints; private share management remains authenticated | done |
| No real secrets in tracked files | `.env.local` ignored; `.env.example` placeholders only; tests use fake `*_not_real` values | done |
| `scripts/check_env.py` rejects placeholders and masks keys | Script rejects placeholder `.env.local`; smoke with fake non-placeholder values shows masking | done |
| Backend pytest | `pytest -q` currently passes: 5 tests | verified |
| Frontend npm test | `npm test -- --run` currently passes: 3 tests | verified |
| Frontend build | `npm run build` passes; chunk-size warning only | verified |
| Acceptance fixtures smoke | `backend/scripts/run_acceptance_smoke.py` produced `ok: true` against local mock/SQLite backend and PostgreSQL backend with real SiliconFlow embedding/rerank plus mock OCR/ASR | verified |

## Latest Local Smoke Result

Command:

```bash
cd /Users/mychanging/Desktop/notelink/backend
source .venv/bin/activate
python scripts/run_acceptance_smoke.py --base-url http://localhost:8001/api --username acceptance_smoke_pgvector
```

Result summary:

```json
{
  "demo_upload_status": 200,
  "documents": {"total": 5, "ready": 5},
  "wiki_pages": 30,
  "graph": {"node_count": 30, "edge_count": 60},
  "qa_citations": 4,
  "outside_insufficient": true,
  "share_password_verified": true,
  "share_nodes": 30,
  "legacy_doc": {"final_status": "ready", "chunks": 9},
  "ok": true
}
```

## Latest PostgreSQL Acceptance Result

Command:

```bash
cd /Users/mychanging/Desktop/notelink/backend
set -a && source ../.env.local && set +a
export NOTELINK_MOCK_EXTERNAL_SERVICES=1
python scripts/run_acceptance_smoke.py --base-url http://localhost:8004/api --username acc<timestamp> --wait-seconds 240
```

Result summary:

```json
{
  "documents": {"total": 5, "ready": 5},
  "wiki_pages": 30,
  "graph": {"node_count": 30, "edge_count": 60},
  "qa_citations": 4,
  "outside_insufficient": true,
  "share_password_verified": true,
  "share_nodes": 30,
  "legacy_doc": {"final_status": "ready", "chunks": 9},
  "ok": true
}
```

This run used PostgreSQL/Redis/Celery, real SiliconFlow Qwen embedding and rerank, and explicit mock OCR/ASR because real OCR/ASR credentials are still placeholders.

## Real ModelRouter Evidence

```bash
python scripts/check_model_router.py --profile embedding.qwen3_8b_4096 --text "NoteLink smoke test"
python scripts/check_model_router.py --profile rerank.qwen3_8b --query "NoteLink" --documents "NoteLink is a knowledge graph app" "unrelated text"
python scripts/check_model_router.py --profile chat.deepseek_v4_flash --prompt "ping"
python scripts/check_model_router.py --profile chat.deepseek_v4_pro --prompt "ping"
```

Results: embedding returned `mode: real`, `dimensions: 4096`, `vector_length: 4096`; rerank returned `mode: real` and ranked the NoteLink document first; `chat.deepseek_v4_flash` returned a real completion. `chat.deepseek_v4_pro` is rejected by SiliconFlow for the provided key with `Model is private. You can not access it`.

## PostgreSQL Runtime Evidence

```bash
docker compose up -d postgres redis
alembic upgrade head
docker compose exec -T postgres psql -U notelink -d notelink -c "select extname, extversion from pg_extension where extname='vector';"
docker compose exec -T postgres psql -U notelink -d notelink -c "select format_type(a.atttypid, a.atttypmod) as embedding_type from pg_attribute a join pg_class c on c.oid=a.attrelid where c.relname='chunk_embeddings' and a.attname='embedding';"
```

Results: Postgres and Redis are healthy; Alembic revision `0001_initial_schema` is applied; pgvector extension is `0.8.2`; `chunk_embeddings.embedding` is `vector(4096)`; a one-off PostgreSQL smoke inserted a 4096-dimensional vector and retrieved it with `<=>` cosine distance, returning score `1.0`.

Note: pgvector rejected HNSW on `vector(4096)` with “column cannot have more than 2000 dimensions for hnsw index”, so the MVP keeps the required `vector(4096)` schema and uses exact pgvector distance ordering. This is correct for the spec and the fixture scale; production scale would need a separate indexing strategy.

## Known Gaps / Blockers

| Blocker | Evidence | Next Action |
| --- | --- | --- |
| DeepSeek-V4-Pro account access | SiliconFlow returns `code: 30004`, `Model is private. You can not access it` for `deepseek-ai/DeepSeek-V4-Pro`; `DeepSeek-V4-Flash`, Qwen embedding, and Qwen rerank work with the same key | Enable access to `deepseek-ai/DeepSeek-V4-Pro` on the SiliconFlow account, or explicitly choose an accessible chat fallback profile |
| Real OCR/ASR not verified | `.env.local` still has placeholder Aliyun OCR/ASR keys/endpoints; real run marks scanned PDF/audio failed with clear reasons | Fill real `ALIYUN_OCR_API_KEY`, `ALIYUN_OCR_ENDPOINT`, `ALIYUN_ASR_API_KEY`, `ALIYUN_ASR_ENDPOINT`, then rerun without `NOTELINK_MOCK_EXTERNAL_SERVICES=1` |

## Hermes Runtime Evidence

```bash
python scripts/check_hermes_runtime.py --print-version
python scripts/check_hermes_runtime.py --check-skill llm-wiki
python scripts/check_hermes_runtime.py --profile chat.deepseek_v4_pro --wiki-path /tmp/notelink-hermes-smoke
```

Results: Hermes Agent v0.13.0 is available from the backend virtualenv; `llm-wiki` resolves to `/tmp/notelink-hermes-agent-08671d877108/skills/research/llm-wiki/SKILL.md`; the profile smoke reports `mode: hermes-wrapper` and keeps `model_profile: chat.deepseek_v4_pro` for the whole run.
