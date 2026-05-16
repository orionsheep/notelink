# NoteLink 测试数据与验收标准

> 依据：`docs/NoteLink网站开发Spec细化版.md`  
> 数据目录：`test_data/fixtures/`  
> 生成脚本：`scripts/generate_test_data.py`  
> 更新时间：2026-05-14

## 1. 总体结论

本项目不能只靠 spec 验收，必须准备三类数据：

| 数据层 | 目的 | 位置 |
| --- | --- | --- |
| 真实业务资料 | 验证 Demo 链路真实可讲、可展示 | `test_data/fixtures/existing/` |
| 合成覆盖资料 | 精准覆盖 PDF、DOCX、MD、TXT、图片、音频等格式；`.doc` 使用真实官方模板覆盖 | `test_data/fixtures/generated/`、`test_data/fixtures/existing/` |
| 边界与失败资料 | 验证格式拦截、大小限制、空文件、损坏文件、低质量 OCR、噪声音频、重复内容、分享与权限 | `test_data/fixtures/edge/`、`test_data/fixtures/negative/` |

已经从电脑中找到并复制了 NoteLink 大创材料包里的真实资料，同时补齐了 spec 要求但真实材料中不稳定或缺失的 OCR、ASR、负向边界文件。

## 2. 文件覆盖矩阵

### 2.1 MVP 支持格式正向文件

| 类型 | 后缀 | 测试文件 | 预期 |
| --- | --- | --- | --- |
| Markdown | `.md` | `generated/01_project_overview.md` | 接受上传，标题层级进入 `section_path` |
| Markdown | `.markdown` | `generated/02_markdown_extension.markdown` | 与 `.md` 同等处理 |
| TXT | `.txt` | `generated/03_mvp_scope.txt` | 按段落切 chunk |
| Word | `.docx` | `generated/04_docx_with_table.docx` | 提取正文段落和表格文字 |
| Word | `.doc` | `existing/河南省高等学校大学生创新训练项目申报表.doc`、`existing/河南省高等学校大学生创业项目申报表.doc` | legacy Word 支持样本；能提取正文，失败时错误原因明确 |
| 文本 PDF | `.pdf` | `generated/05_text_pdf_semantic_search.pdf` | 直接解析文本，保留页码 |
| 图片 OCR | `.png` | `generated/06_ocr_printed_note.png` | 进入 OCR，生成 `image_ocr` chunk |
| 图片 OCR | `.jpg` | `generated/06_ocr_printed_note.jpg` | 进入 OCR |
| 图片 OCR | `.jpeg` | `generated/06_ocr_printed_note.jpeg` | 进入 OCR |
| 图片 OCR | `.webp` | `generated/06_ocr_printed_note.webp` | 进入 OCR |
| 扫描 PDF | `.pdf` | `generated/06_scanned_pdf_from_image.pdf` | 识别为扫描版 PDF，进入 OCR |
| 音频 ASR | `.wav` | `generated/07_asr_meeting_note.wav` | 进入 ASR，保留时间戳 |
| 音频 ASR | `.mp3` | `generated/08_asr_meeting_note.mp3` | 进入 ASR |
| 音频 ASR | `.m4a` | `generated/09_asr_meeting_note.m4a` | 进入 ASR |
| 音频 ASR | `.aac` | `generated/10_asr_meeting_note.aac` | 进入 ASR |

### 2.2 真实 NoteLink 资料

| 文件 | 用途 | 预期 |
| --- | --- | --- |
| `existing/NoteLink知脉图谱_项目申报研究与材料总案.docx` | 大创研究总案 | 适合生成主题、方法、项目背景概念 |
| `existing/NoteLink知脉图谱_网站开发Spec文档.docx` | 原始网站 spec | 适合验证 spec 到 wiki/图谱的链路 |
| `existing/NoteLink知脉图谱_用户调研问卷与访谈方案.docx` | 用户调研材料 | 适合生成用户痛点、场景和需求概念 |
| `existing/NoteLink知脉图谱_答辩路演与5天冲刺材料.docx` | 答辩材料 | 适合演示问答与引用 |
| `existing/关于2026年大学生创新创业训练计划立项工作.pdf` | 官方通知 PDF | 验证 PDF 解析和项目申报上下文 |
| `existing/河南省高等学校大学生创新训练项目申报表.doc` | 官方旧版 Word 模板 | 验证 `.doc` legacy Word 支持 |
| `existing/河南省高等学校大学生创业项目申报表.doc` | 官方旧版 Word 模板 | 验证 `.doc` legacy Word 支持 |

### 2.3 边界文件

| 场景 | 文件 | 验收重点 |
| --- | --- | --- |
| 重复内容去重 | `edge/duplicate_content_a.txt`、`edge/duplicate_content_b.md` | `content_hash`/语义重复不应重复生成 embedding 和概念 |
| 中英文别名 | `edge/mixed_language_aliases.md` | `RAG`、`检索增强生成`、`Retrieval Augmented Generation` 合并 |
| 长段落切块 | `edge/long_chunk_boundary.txt` | 超过最大长度时强制切分，尽量不截断句子 |
| 短碎片合并 | `edge/tiny_fragments.txt` | 少于 30 字碎片合并到邻近 chunk |
| 中文空格文件名 | `edge/中文 空格 文件名.txt` | 存储路径、引用展示和下载名正常 |
| 大写扩展名 | `edge/UPPERCASE_EXTENSION.PDF` | 扩展名匹配不应大小写敏感；若内容不可解析，返回解析失败 |
| 低质量 OCR | `edge/rotated_ocr_text.jpg`、`edge/low_contrast_ocr_text.png`、`edge/blurred_ocr_text.png` | 低置信度标记或进入 failed，错误原因明确 |
| 单次上传超过 5 个 | `edge/six_files_single_upload/` | 第 6 个触发上限校验 |
| 单知识库超过 20 个 | `edge/twenty_one_documents_kb/` | 第 21 个按产品策略提示或拒绝 |

### 2.4 负向文件

| 场景 | 文件 | 预期错误 |
| --- | --- | --- |
| 空文件 | `negative/empty.txt`、`negative/empty.pdf`、`negative/empty.wav` | `VALIDATION_ERROR` 或“文本为空/音频为空” |
| 损坏 PDF | `negative/corrupt_pdf.pdf` | `PROCESSING_FAILED`，可重试 |
| 超大文档 | `negative/oversize_document_21mb.txt` | `FILE_TOO_LARGE` |
| 超大音频 | `negative/oversize_audio_101mb.wav` | `FILE_TOO_LARGE` |
| 超过 60 分钟音频 | `negative/duration_61min_silent.wav` | `FILE_TOO_LARGE` 或时长校验失败 |
| 噪声音频 | `negative/noisy_audio_should_fail_asr.wav` | `ASR 失败`，保留原因 |
| 不支持数据集 | `negative/unsupported_dataset.csv` | `UNSUPPORTED_FILE_TYPE` |
| 不支持网页 | `negative/unsupported_webpage.html` | `UNSUPPORTED_FILE_TYPE` |
| 不支持视频 | `negative/unsupported_video.mp4` | `UNSUPPORTED_FILE_TYPE` |
| 不支持 PPTX | `negative/unsupported_presentation.pptx` | `UNSUPPORTED_FILE_TYPE` |
| 扩展名伪装 | `negative/wrong_extension_pdf_named_txt.txt` | 若按扩展名接受 TXT，应后续文本为空/解析异常；若按 MIME 拦截，应错误明确 |

## 3. 结构化 Seed 数据

`test_data/fixtures/expected/notelink_seed_dataset.json` 提供一套可用于 mock、接口联调或数据库 seed 的完整对象：

| 对象 | 覆盖 |
| --- | --- |
| `users` | 演示用户 + 跨用户隔离用户 |
| `knowledge_bases` | 空知识库、主 Demo 知识库、他人知识库 |
| `documents` | 所有 source_type、ready/failed 状态 |
| `chunks` | 页码、section_path、OCR confidence、音频时间戳、bbox |
| `concepts` | 30 个概念，覆盖 method/tool/term/topic/metric 等类型 |
| `wiki_pages` | 24 个页面，含 source_chunk_ids 和 lint_status |
| `wiki_links` | 从 wiki 页面派生的链接 |
| `relations` | 26 条关系，覆盖 prerequisite/applies_to/part_of/contains/contrasts/related_to 等 |
| `qa_logs` | 资料内回答和资料外不足回答 |
| `share_links` | 公开、密码、过期、关闭四类分享 |
| `processing_tasks` | queued/running/failed/succeeded |
| `cleanup_jobs` | 删除后的补偿清理任务 |

硬性验收：

- 主 Demo 知识库至少有 20 个概念、20 条关系、20 个 wiki 页面。
- 任意概念、关系、问答都能追溯到 chunk。
- `related_to` 关系比例不超过 30%。
- 分享数据只通过 share-scoped 数据访问，不调用私有 `/api/kb/*`。

## 4. 分模块验收标准

### 4.1 认证与权限

| 编号 | 验收项 | 通过标准 |
| --- | --- | --- |
| AUTH-001 | 合法注册 | 用户创建成功，密码哈希保存，不返回 token 明文 |
| AUTH-002 | 非法用户名 | 中文、空格、特殊符号、长度不合规返回 `VALIDATION_ERROR` |
| AUTH-003 | 重复用户名 | 不新增用户，返回明确错误 |
| AUTH-004 | 未登录访问私有 API | 返回 `UNAUTHORIZED` |
| AUTH-005 | 跨用户访问 | 当前用户访问他人 `kb/document/concept/relation/share/task` 返回 `FORBIDDEN` |
| AUTH-006 | 登录态恢复 | 刷新页面后 `/api/auth/me` 返回当前用户 |
| AUTH-007 | 退出登录 | Cookie 清除，session 标记 revoked |
| SEC-001 | CSRF | 私有写操作缺少 `X-CSRF-Token` 不执行 |

### 4.2 知识库管理

| 编号 | 验收项 | 通过标准 |
| --- | --- | --- |
| KB-001 | 创建知识库 | title 1-60 字可创建，stats 初始为 0 |
| KB-002 | 标题/描述长度 | 空标题、超长标题、超长描述返回 `VALIDATION_ERROR` |
| KB-003 | 空知识库 | 首页和详情页展示上传引导，图谱页不空白崩溃 |
| KB-004 | 更新知识库 | title/description/tags/color 更新后刷新仍保留 |
| KB-005 | 删除知识库 | 文档、chunks、概念、wiki、关系、问答、分享、向量清理；文件失败生成 cleanup job |

### 4.3 上传与文件校验

| 编号 | 验收项 | 通过标准 |
| --- | --- | --- |
| UPLOAD-001 | 支持格式全部可上传 | `.pdf/.docx/.doc/.md/.markdown/.txt/.png/.jpg/.jpeg/.webp/.wav/.mp3/.m4a/.aac` 均创建 document 和 task |
| UPLOAD-002 | 单次最多 5 文件 | 第 6 个文件触发明确校验 |
| UPLOAD-003 | 不支持格式 | `.pptx/.csv/.html/.mp4` 返回 `UNSUPPORTED_FILE_TYPE` |
| UPLOAD-004 | 空文件 | 返回明确错误，不进入后续模型流程 |
| UPLOAD-005 | 文档/图片 20MB 限制 | `oversize_document_21mb.txt` 返回 `FILE_TOO_LARGE` |
| UPLOAD-006 | 音频 100MB 限制 | `oversize_audio_101mb.wav` 返回 `FILE_TOO_LARGE` |
| UPLOAD-007 | 音频 60 分钟限制 | `duration_61min_silent.wav` 返回大小或时长错误 |
| UPLOAD-008 | 状态更新 | uploaded 到 ready/failed 可轮询，不需要刷新页面 |
| UPLOAD-009 | legacy Word | `.doc` 文件创建 document 和 task，进入 Word 解析流程 |

### 4.4 解析、OCR、ASR、Chunk

| 编号 | 验收项 | 通过标准 |
| --- | --- | --- |
| PARSE-001 | DOCX | 正文段落和表格文字都能提取 |
| PARSE-001B | DOC | 旧版 Word 正文能提取；若底层转换失败，status=`failed` 且原因明确 |
| PARSE-002 | Markdown | 标题层级写入 `section_path` |
| PARSE-003 | TXT | 空行分段，长段落继续切分 |
| PARSE-004 | 文本 PDF | 保留 `page_start/page_end` |
| OCR-001 | 图片 OCR | 生成 `image_ocr` chunk，保存 `ocr_confidence`，有 bbox 则保存 |
| OCR-002 | 扫描 PDF | 进入 `ocr_processing`，按页生成 `pdf_ocr` chunk |
| OCR-003 | 低质量 OCR | 低置信度可标记；失败时 status=`failed` 且可重试 |
| ASR-001 | 音频 ASR | 生成 `audio_transcript` chunk，保存 `time_start/time_end` |
| ASR-002 | 噪声音频 | ASR 失败原因可见，不继续进入 ready |
| CHUNK-001 | chunk 字段完整 | 每个 chunk 至少有 id/kb/document/index/text/source_type/content_hash |
| CHUNK-002 | 来源可追溯 | 任意 chunk 能回到文件、页码/段落/时间戳 |

### 4.5 Embedding 与检索

| 编号 | 验收项 | 通过标准 |
| --- | --- | --- |
| EMBED-001 | embedding 写入 | ready 文档的 chunk 均有 embedding_id/model/embedded_at |
| EMBED-002 | 重复文本复用 | 重复 content_hash 不重复调用 embedding |
| EMBED-003 | 删除清理 | 删除文档后其 chunk 不再被检索到 |
| SEARCH-001 | 知识库内检索 | `query=RAG` 返回当前 kb Top-K 证据 |
| SEARCH-002 | 跨库隔离 | 不返回其他用户或其他 kb 的 chunk |
| SEARCH-003 | rerank | 返回结果顺序经过 rerank，记录 rerank model |

### 4.6 概念、Wiki、关系

| 编号 | 验收项 | 通过标准 |
| --- | --- | --- |
| CONCEPT-001 | 概念抽取 | 每个主知识库生成概念列表，概念有来源 chunk |
| CONCEPT-002 | 别名归一 | RAG/检索增强生成/Retrieval Augmented Generation 合并 |
| CONCEPT-003 | 权重排序 | 高频、高 degree、标题出现概念更靠前 |
| WIKI-001 | Wiki 编译 | 生成 `SCHEMA.md/index.md/log.md` 和至少 20 个核心概念页 |
| WIKI-002 | Frontmatter | 每页有 id/title/slug/type/kb_id/sources/source_chunk_ids/confidence |
| WIKI-003 | 出链/入链 | 每个核心概念至少 1 个入链，页面至少 2 个出链或说明资料不足 |
| WIKI-004 | Canonical link | 同段 `[[wikilink]]` + Markdown link 只入库一条 |
| WIKI-005 | Link lint | 能返回断链、孤立页、无来源页、重复 slug、frontmatter 错误 |
| REL-001 | 关系生成 | 至少 20 条关系，且每条有 evidence_chunk_id |
| REL-002 | 低置信度过滤 | 默认隐藏 confidence < 0.45 的边 |
| REL-003 | 关系类型筛选 | 前端按 relation_type 筛选不会崩溃 |

### 4.7 图谱、问答、统计

| 编号 | 验收项 | 通过标准 |
| --- | --- | --- |
| GRAPH-001 | 全局图谱 | 返回 layout/nodes/edges/stats，500 节点 2000 边以内可操作 |
| GRAPH-002 | 局部图谱 | `center_node_id=concept_rag` 返回一跳/两跳邻居 |
| GRAPH-003 | 搜索聚焦 | 搜索非 Top-N 节点仍补回命中节点和邻居 |
| GRAPH-004 | 详情侧栏 | 点击节点/边能看到来源片段 |
| GRAPH-005 | 空状态 | 无文档、处理中、无概念、生成失败都有对应提示 |
| QA-001 | 资料内问题 | 返回答案、citations、wiki_references，`insufficient=false` |
| QA-002 | 资料外问题 | 明确“资料中没有足够信息判断”，`insufficient=true` |
| QA-003 | 问题长度 | 空问题和 >500 字问题返回 `VALIDATION_ERROR` |
| METRIC-001 | 统计更新 | 上传、删除、重建图谱后 document/chunk/concept/wiki/relation 数量更新 |
| METRIC-002 | 指标可追溯 | 统计来自数据库实际数据，不写死假数据 |

### 4.8 分享、删除、任务、模型

| 编号 | 验收项 | 通过标准 |
| --- | --- | --- |
| SHARE-001 | 公开分享 | 匿名可访问 `/api/share/{token}` |
| SHARE-002 | 密码分享 | 未验证返回 `PASSWORD_REQUIRED`，正确密码写 HttpOnly cookie |
| SHARE-003 | 过期分享 | 返回 `SHARE_EXPIRED` |
| SHARE-004 | 关闭分享 | 返回 `SHARE_DISABLED` |
| SHARE-005 | 分享只读 | 匿名不能上传、删除、重建图谱、编辑 Wiki、提问 |
| SHARE-006 | 二维码与统计 | 能展示二维码，访问后 view_count/first_viewed_at/last_viewed_at 更新 |
| DELETE-001 | 删除文档 | 旧 chunks、concept_sources、wiki_pages/wiki_links、relations、引用和向量被清理或标记失效 |
| DELETE-002 | 重试幂等 | failed 文档 retry 前清理旧产物，不产生重复页面/关系 |
| TASK-001 | 任务轮询 | queued/running/failed/succeeded 的 progress/message/error_message 合理 |
| MODEL-001 | 模型失败 | `MODEL_ERROR` 不进入 ready，保存日志，可重试 |
| MODEL-002 | JSON repair | 结构化输出失败允许一次 repair，仍失败则 task failed |

完整机器可读用例见 `test_data/fixtures/expected/acceptance_cases.json`，当前共 46 条。

## 5. 推荐测试组合

### 5.1 Demo 最小组合

上传以下 5 个文件即可覆盖主链路：

1. `existing/NoteLink知脉图谱_项目申报研究与材料总案.docx`
2. `existing/NoteLink知脉图谱_网站开发Spec文档.docx`
3. `generated/05_text_pdf_semantic_search.pdf`
4. `generated/06_scanned_pdf_from_image.pdf`
5. `generated/07_asr_meeting_note.wav`

验收目标：

- 生成至少 30 个概念、20 条关系、20 个 wiki 页面。
- 图谱能搜索 `RAG`、`知识图谱`、`引用溯源`。
- 问答问题“RAG 和知识图谱分别起什么作用？”能返回引用。
- 资料外问题“这个项目能诊断疾病吗？”必须返回资料不足。
- 分享链接可匿名只读访问。

### 5.2 上传校验组合

使用：

- `negative/unsupported_dataset.csv`
- `negative/unsupported_presentation.pptx`
- `negative/unsupported_video.mp4`
- `negative/empty.pdf`
- `negative/corrupt_pdf.pdf`
- `negative/oversize_document_21mb.txt`
- `negative/oversize_audio_101mb.wav`
- `negative/duration_61min_silent.wav`

验收目标：

- 错误码和前端提示与 spec 一致。
- 不创建脏数据，或创建后明确 status=`failed`。
- failed 文档可以查看原因和重试。

### 5.3 AI 质量组合

使用：

- `edge/duplicate_content_a.txt`
- `edge/duplicate_content_b.md`
- `edge/mixed_language_aliases.md`
- `generated/01_project_overview.md`
- `generated/04_docx_with_table.docx`

验收目标：

- `RAG`、`检索增强生成`、`Retrieval Augmented Generation` 合并。
- `Knowledge Graph` 与 `知识图谱` 合并。
- 关系 `向量检索 -> RAG` 类型为 `prerequisite`。
- 问答不引用其他知识库内容。

## 6. 通过定义

一个功能只有满足以下条件才算通过：

1. API 行为正确：响应结构、错误码、权限边界、状态流转符合 spec。
2. 前端状态完整：有加载、空、处理中、失败、成功状态。
3. 数据可追溯：概念、关系、问答、统计不是写死假数据，能回到 chunk 或数据库记录。
4. AI 不编造：资料不足时明确不足，不输出无 citation 的关键结论。
5. 幂等可靠：重试、重建、删除不会产生重复概念、重复 wiki link、脏向量或失效引用。
6. 分享安全：匿名分享只能读 share-scoped 数据，不能调用私有知识库接口。
