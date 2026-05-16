# NoteLink 项目启动信息与 Goal 模式提示词

> 工作目录：`/Users/mychanging/Desktop/notelink`  
> 核心 Spec：`docs/NoteLink网站开发Spec细化版.md`  
> 测试数据：`test_data/fixtures/`  
> 测试标准：`docs/NoteLink测试数据与验收标准.md`

## 1. 当前仓库状态

当前仓库已经具备：

- 详细产品技术 Spec：`docs/NoteLink网站开发Spec细化版.md`
- 测试数据说明与验收标准：`docs/NoteLink测试数据与验收标准.md`
- 测试数据目录：`test_data/fixtures/`
- 测试数据生成脚本：`scripts/generate_test_data.py`

当前仓库尚未具备：

- `backend/`
- `frontend/`
- `docker-compose.yml`
- Alembic 迁移
- FastAPI / React 工程代码

因此启动项目时，第一步不是修已有代码，而是按 Spec 搭建可运行的 MVP 工程骨架。

## 2. 核心技术决策

| 模块 | 方案 |
| --- | --- |
| 后端 | FastAPI + Python 3.11+ |
| ORM/迁移 | SQLAlchemy 2.x + Alembic |
| 数据库 | PostgreSQL 16 + pgvector |
| 异步任务 | Celery + Redis |
| 前端 | React + TypeScript + Vite |
| UI | shadcn/ui + Tailwind CSS + lucide-react |
| 图谱 | Sigma.js + Graphology + ForceAtlas2 |
| Agent | Hermes Agent + `llm-wiki` skill + NoteLink 自定义工具 |
| 模型路由 | NoteLink `ModelRouter`，Hermes 单次 run 只接收一个 `model_profile` |
| LLM 默认 | SiliconFlow `deepseek-ai/DeepSeek-V4-Pro` |
| Embedding | `Qwen/Qwen3-Embedding-8B`，4096 维，禁止 fallback |
| Rerank | `Qwen/Qwen3-Reranker-8B` |
| OCR/ASR | 云端服务，MVP 不做本地模型 |

## 3. MVP 必须坚持的边界

- 支持上传：PDF、DOC、DOCX、MD、Markdown、TXT、PNG、JPG、JPEG、WEBP、WAV、MP3、M4A、AAC。
- `.doc` 必须支持：使用 LibreOffice headless 转为 `.docx` 或纯文本后解析。
- 做扫描版 PDF OCR、图片 OCR、音频 ASR。
- 不做视频解析。
- 不做团队知识库、成员邀请、权限分级、评论。
- 做分享功能：主题、二维码、访问统计、有效期、密码访问、只读分享页。
- 不把 API Key 写入 Spec、README、Git 可跟踪文件、日志或前端响应。
- 真实 Key 放 `.env.local` 或系统环境变量，`.env.local` 必须进入 `.gitignore`。
- `.env.example` 只做模板，不参与运行时加载。
- 公开分享密码校验必须有 `share_nonce`、失败限速和 `SHARE_NONCE_INVALID`。

## 4. 测试数据入口

| 路径 | 用途 |
| --- | --- |
| `test_data/fixtures/generated/` | 合成正向样本，覆盖 MD、Markdown、TXT、DOCX、文本 PDF、图片 OCR、扫描 PDF、音频 |
| `test_data/fixtures/existing/` | 真实 NoteLink 大创资料，包含 DOCX、PDF、DOC |
| `test_data/fixtures/edge/` | 边界样本：重复内容、别名归一、长段落、短碎片、中文文件名、低质量 OCR |
| `test_data/fixtures/negative/` | 负向样本：空文件、损坏 PDF、超大文件、超长音频、不支持格式、视频、PPTX |
| `test_data/fixtures/expected/notelink_seed_dataset.json` | 前后端 mock / seed 数据 |
| `test_data/fixtures/expected/acceptance_cases.json` | 机器可读验收用例，共 48 条 |
| `test_data/fixtures/manifest.json` | 文件清单、hash、预期处理结果 |

推荐 Demo 最小上传组合：

1. `test_data/fixtures/existing/NoteLink知脉图谱_项目申报研究与材料总案.docx`
2. `test_data/fixtures/existing/NoteLink知脉图谱_网站开发Spec文档.docx`
3. `test_data/fixtures/generated/05_text_pdf_semantic_search.pdf`
4. `test_data/fixtures/generated/06_scanned_pdf_from_image.pdf`
5. `test_data/fixtures/generated/07_asr_meeting_note.wav`

必须额外验证 `.doc`：

- `test_data/fixtures/existing/河南省高等学校大学生创新训练项目申报表.doc`
- `test_data/fixtures/existing/河南省高等学校大学生创业项目申报表.doc`

## 5. 一把跑通目标

最终本地必须能完成：

1. 启动 PostgreSQL + Redis。
2. 初始化后端环境，运行 Alembic。
3. 运行 `scripts/check_env.py`，拒绝缺失 Key、占位 Key、误加载 `.env.example`。
4. 跑通 ModelRouter smoke test：chat、embedding、rerank。
5. 跑通 Hermes runtime smoke test：版本、`llm-wiki` skill、`WIKI_PATH` 隔离、sticky model profile。
6. 启动 Celery worker。
7. 启动 FastAPI。
8. 启动 React 前端。
9. 上传测试数据并看到文档状态到 `ready` 或明确 `failed`。
10. 生成 chunks、embedding、wiki pages、wiki links、relations、graph。
11. 图谱页可搜索、缩放、点击节点/边并溯源。
12. 问答返回引用；资料外问题明确资料不足。
13. 分享页只读访问，密码、二维码、有效期、统计可用。
14. 运行后端/前端测试和关键验收用例。

## 6. Goal 模式启动提示词

下面这段可以直接复制到 Goal 模式：

```text
你现在接手 /Users/mychanging/Desktop/notelink 项目。目标是按 docs/NoteLink网站开发Spec细化版.md 从零实现 NoteLink MVP，并使用 test_data/fixtures/ 和 docs/NoteLink测试数据与验收标准.md 做一把跑通验收。

你必须先读：
1. /Users/mychanging/Desktop/notelink/docs/NoteLink网站开发Spec细化版.md
2. /Users/mychanging/Desktop/notelink/docs/NoteLink测试数据与验收标准.md
3. /Users/mychanging/Desktop/notelink/test_data/README.md
4. /Users/mychanging/Desktop/notelink/test_data/fixtures/manifest.json
5. /Users/mychanging/Desktop/notelink/test_data/fixtures/expected/acceptance_cases.json

当前仓库还没有 backend/frontend/docker-compose 工程骨架。请从工程初始化开始实现，而不是假设已有代码。

硬性技术方案：
- Backend: FastAPI + SQLAlchemy 2.x + Alembic + PostgreSQL 16 + pgvector + Celery + Redis。
- Frontend: React + TypeScript + Vite + Tailwind + shadcn/ui + lucide-react + TanStack Query + Zustand。
- Graph: Sigma.js + Graphology + graphology-layout-forceatlas2。
- Agent: Hermes Agent + Hermes llm-wiki skill + NoteLink 自定义 Hermes 工具。
- 模型由 NoteLink ModelRouter 负责多 profile、多 provider、轮询、熔断和 fallback；Hermes 单次 run 只接收一个 model_profile，run 内不切模型。
- 默认 LLM: SiliconFlow deepseek-ai/DeepSeek-V4-Pro。
- Embedding: Qwen/Qwen3-Embedding-8B，4096 维，禁止 fallback；pgvector schema 使用 vector(4096)。
- Rerank: Qwen/Qwen3-Reranker-8B。
- OCR/ASR 使用云端服务接口抽象；MVP 不做本地模型。

硬性产品范围：
- 支持 PDF、DOC、DOCX、MD、Markdown、TXT、PNG、JPG、JPEG、WEBP、WAV、MP3、M4A、AAC。
- DOC 必须支持，使用 LibreOffice headless 转 DOCX 或纯文本；转换失败时状态 failed 且原因明确。
- 做文本型 PDF、扫描 PDF OCR、图片 OCR、音频 ASR。
- 不做视频解析，不做 PPT/PPTX，不做网页剪藏，不做团队协作/成员邀请/权限分级/评论。
- 做注册登录、知识库管理、上传解析、chunk、embedding、概念抽取、LLM Wiki、link builder、图谱、问答、统计、分享。
- 分享必须支持主题、二维码、访问统计、有效期、密码访问；分享页只读，不能调用私有 /api/kb/*。
- 分享密码 POST 必须使用 share_nonce 或等价机制；同 share_token + ip_hash 连续 5 次失败锁 15 分钟；同 share_token 全局每小时失败超过 100 次锁 15 分钟。

安全要求：
- 不要把真实 API Key 写入 spec、README、Git 可跟踪文件、日志、数据库明文字段或前端响应。
- 真实 Key 只从系统环境变量或 /Users/mychanging/Desktop/notelink/.env.local 读取。
- .env.local 必须加入 .gitignore。
- .env.example 只能是模板，运行时不得加载。
- scripts/check_env.py 必须拒绝缺失变量、replace_me、optional_replace_me、xxx、空字符串，并掩码输出所有 *_KEY、*_SECRET、*_TOKEN。

请按下面阶段推进，尽量每阶段都可运行可测：

阶段 0：工程骨架与配置
- 创建 docker-compose.yml，包含 PostgreSQL 16 + pgvector、Redis。
- 创建 backend/、frontend/、config/model-router.yaml、.env.example、.gitignore。
- 创建 backend requirements、FastAPI app、Celery app、Alembic。
- 创建 scripts/check_env.py、scripts/check_model_router.py、scripts/check_hermes_runtime.py。
- 跑通环境检查、数据库连接、pgvector extension、最小 health API。

阶段 1：认证与知识库基础
- 实现用户名注册、用户名密码登录、HttpOnly access cookie、auth_sessions、/api/auth/me、logout、CSRF。
- 实现知识库 CRUD、私有资源 owner 校验、基础前端登录/仪表盘/知识库页。
- 加单元测试和 API 测试。

阶段 2：文件上传、解析与 chunk
- 实现支持格式和大小/数量校验。
- 实现 PDF、DOC、DOCX、MD、Markdown、TXT、图片 OCR 抽象、音频 ASR 抽象。
- DOC 用 LibreOffice headless 转换。
- 实现 chunks 表、来源字段、status 流转、任务轮询。
- 用 test_data/fixtures/generated、existing、negative、edge 验证上传、失败路径和边界。

阶段 3：ModelRouter、embedding、rerank
- 实现 ModelRouter profile 选择、sticky_weighted_round_robin、priority、pinned、熔断、token/latency 日志。
- embedding 固定 Qwen/Qwen3-Embedding-8B 4096 维，禁止 fallback。
- 实现 pgvector 检索、rerank。
- 跑通 check_model_router.py 的 chat、embedding、rerank smoke test。

阶段 4：Hermes LLM Wiki
- 实现 HermesRunner，通过隔离进程/profile 注入 WIKI_PATH、model_profile、provider、model。
- 只暴露 NoteLink 受控工具，不给 Hermes 任意 shell/联网/无边界文件写入。
- 实现 sources、wiki pages、wiki links、link lint、frontmatter 校验、DB mirror 同步。
- 跑通 check_hermes_runtime.py。

阶段 5：图谱、问答、统计
- 从 wiki pages/wiki links/relations 派生图谱。
- 实现 Sigma.js 图谱页，支持全局/局部图、搜索聚焦、节点/边详情和引用溯源。
- 实现资料问答，必须带 citations；资料不足时 insufficient=true。
- 实现统计指标。

阶段 6：分享与验收
- 实现分享创建、更新、关闭、删除、二维码、访问统计、有效期、密码访问。
- 分享页只读，匿名接口只走 /api/share/{share_token} 前缀。
- 实现 share_nonce、密码失败限速和 SHARE_NONCE_INVALID。
- 用 acceptance_cases.json 和 test_data/fixtures 做验收。

一把跑通命令必须最终成立：
cd /Users/mychanging/Desktop/notelink
cp .env.example .env.local
# 手动填入真实 API Key 到 .env.local，不要提交
set -a && source .env.local && set +a
docker compose up -d postgres redis
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/check_env.py
alembic upgrade head
pytest
python scripts/check_model_router.py --profile chat.deepseek_v4_pro --prompt "ping"
python scripts/check_model_router.py --profile embedding.qwen3_8b_4096 --text "NoteLink smoke test"
python scripts/check_model_router.py --profile rerank.qwen3_8b --query "NoteLink" --documents "NoteLink is a knowledge graph app" "unrelated text"
python scripts/check_hermes_runtime.py --print-version
python scripts/check_hermes_runtime.py --check-skill llm-wiki
python scripts/check_hermes_runtime.py --profile chat.deepseek_v4_pro --wiki-path /tmp/notelink-hermes-smoke
python scripts/check_model_router.py --role wiki_compile --expect-sticky
celery -A app.workers.celery_app worker --loglevel=info
# 新终端启动 FastAPI
cd /Users/mychanging/Desktop/notelink/backend && source .venv/bin/activate && uvicorn app.main:app --reload --port 8000
# 新终端启动前端
cd /Users/mychanging/Desktop/notelink/frontend && npm install && npm test && npm run dev

最终验收标准：
- 后端 pytest 通过，前端 npm test 通过。
- 上传推荐 Demo 最小组合后，文档进入 ready 或明确 failed。
- DOC legacy 样本能进入 Word 解析流程。
- 至少生成 20 个 wiki pages、20 个 concepts、20 条 relations。
- 图谱页可显示、搜索、点击、溯源。
- 问答对“RAG 和知识图谱分别起什么作用？”返回引用。
- 资料外问题“这个项目能诊断疾病吗？”返回资料不足。
- 分享链接可匿名只读访问；密码、二维码、有效期、统计、nonce/rate limit 可用。

工作方式：
- 不要停在方案，请直接实现、测试、修复，直到一把跑通。
- 每次修改前读相关 spec 小节，遵循现有文档，不要擅自扩大范围。
- 遇到真实 API Key 不存在时，只创建 .env.local 占位和明确错误提示，不把 Key 写进仓库。
- 如果某个外部云服务暂时不可用，可以提供 mock provider，但 smoke test 要明确区分 real/mock，不能伪装成真实通过。
- 完成后给出运行命令、测试结果、已实现范围、未完成/风险清单。
```

