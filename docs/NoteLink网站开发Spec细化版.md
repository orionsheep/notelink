# NoteLink 知脉图谱网站开发详细 Spec

> 版本：v0.4 Hermes 收敛版  
> 状态：用于原型 Demo 与后续开发拆解  
> 来源：基于《NoteLink知脉图谱_网站开发Spec文档.docx》扩展  
> 当前结论：NoteLink 的长期定位是面向个人的通用知识资产化平台；大学生学习和大创资料管理是首个高频、低门槛、易验证的 MVP 场景。MVP 采用单用户知识库 + 只读分享，不做团队工作区。

## 1. 项目定位

### 1.1 一句话定义

NoteLink 是一个面向个人的可信知识资产化系统。用户上传 PDF、Word、Markdown、TXT、图片和音频等资料后，系统自动解析内容；其中扫描版 PDF 和图片通过 OCR 转成可引用文本，音频通过 ASR 转写成可引用文本。随后系统按 Karpathy 提到的 LLM Wiki 思路，把原始资料编译成可读、可追溯、可互链的 Markdown wiki；系统再基于这些 wiki 页面和原始证据生成知识图谱、资料问答和引用溯源。

大学生学习资料是 MVP 的首个切入场景，但产品不应被限定为“学生工具”。NoteLink 要解决的是更普遍的信息社会痛点：现代人不是缺资料，而是资料太多、太散、真假难辨、关系不清、用到时找不到依据。

### 1.2 要解决的问题

个人资料通常分散在网盘、聊天记录、会议纪要、课程笔记、报告、论文、网页收藏、健康科普、计划表和项目文档中。传统文件夹和网盘只能保存文件，不能回答以下问题：

- 这些资料中到底有哪些核心概念和关键事实？
- 不同概念之间有什么前置、因果、包含、对比、应用或风险关系？
- 某个结论来自哪份资料、哪一页或哪一段，是否可追溯？
- 我问一个问题时，答案是否真的来自我上传的资料，而不是模型编造？
- 哪些知识点或关键事项很重要但我还没有系统理解？
- 当资料之间观点冲突时，系统能否提醒我回看来源和判断依据？

NoteLink 的核心价值是把“资料存储”升级为“可信知识资产”。系统不仅保存文件，还要把文件中的概念、关系、证据片段和问答引用组织起来，形成可检索、可视化、可复盘的知识库。

### 1.3 产品定位分层

| 层级 | 定位 | 说明 |
| --- | --- | --- |
| 长期愿景 | 通用个人知识资产平台 | 面向学习、工作、健康管理、项目资料整理等场景，把碎片资料转为可信知识结构 |
| 大创叙事 | 社会信息过载问题的解决方案 | 抓住资料碎片化、AI 编造、知识难复用、项目资料难沉淀等社会痛点 |
| MVP 切口 | 学习/大创资料知识库 | 资料容易准备、用户容易理解、演示链路清楚，适合作为首个验证场景 |
| 后续扩展 | 知识库模板市场 | 通过“岗位知识库”“减脂知识库”“考证知识库”等模板扩展人群 |

### 1.4 MVP 成功标准

在答辩或 Demo 场景中，系统需要完成以下闭环：

1. 用户创建一个知识库，例如“考研专业课复习”“岗位入门资料”“减脂知识整理”。
2. 用户上传 3 到 5 份资料，必须覆盖文本型文档、扫描版 PDF 或图片 OCR、音频 ASR 三类能力。
3. 系统展示资料处理状态，从上传、解析、向量化、LLM Wiki 编译、链接构建到图谱生成。
4. 用户进入 Wiki/图谱页面，能看到由 Markdown wiki 页面、双向链接、概念节点和关系边组成的知识网络。
5. 用户点击一个概念或 wiki 页面，能看到概念解释、互链页面、来源文件、页码或段落、原文片段。
6. 用户在问答页面提问，系统返回基于资料的回答，并展示引用来源。
7. 仪表盘展示知识库的资料数、文本块数、概念数、关系数、主题分布和重点概念。

只要以上链路稳定可演示，MVP 即算达成。

## 2. 范围边界

### 2.1 MVP 必做范围

| 模块 | MVP 要求 |
| --- | --- |
| 知识库管理 | 创建、查看、删除知识库；每个知识库包含多个文档 |
| 文件上传 | 支持 PDF、DOC、DOCX、MD、TXT、图片、音频；文档/图片单文件建议 20MB 内，音频单文件建议 100MB 或 60 分钟内 |
| 内容解析与文本化 | 文本型文档直接解析；扫描版 PDF/图片做 OCR；音频做 ASR 转写；统一生成可检索 chunk |
| 文本向量化 | 为文本块生成 embedding，支持语义检索 |
| 概念抽取 | 从文本块中抽取概念、关键词、实体，生成概念节点 |
| LLM Wiki 链接构建 | 使用 Karpathy LLM Wiki 方案，把资料编译为 Markdown wiki 页面，并生成可维护的双向链接 |
| 关系识别 | 基于 wiki links 和证据 chunk 生成概念之间的类型化关系边 |
| 知识图谱 | 图谱可视化，支持缩放、拖拽、点击节点和基础筛选 |
| 溯源查看 | 概念和关系都能回到原文片段 |
| 资料问答 | 基于检索片段生成回答，回答必须带引用 |
| 资产统计 | 展示文档数、文本块数、概念数、关系数和重点概念 |
| 分享发布 | 用户可生成只读分享链接，把自己的笔记库、LLM Wiki 和知识图谱分享出去 |
| 分享增强 | 分享页主题定制、二维码、访问统计、有效期、密码访问 |
| 用户注册登录 | 支持用户名注册、用户名密码登录、退出登录、登录态保持 |

### 2.2 MVP 暂不做范围

- 不做移动端 App。
- 不做支付、会员、订单、商业化管理。
- 不做团队空间、成员邀请、权限分级、多人协作编辑和评论系统。
- 不做视频内容解析和视频转写。
- 不做 PPT/PPTX、网页剪藏、代码仓库、数据集等外部资料导入；MVP 只支持用户上传的 PDF、DOC、DOCX、MD、TXT、图片和音频。
- 不做复杂手写体 OCR、低清图像修复、表格结构完美还原；MVP OCR 重点支持印刷体扫描 PDF 和图片文字识别。
- 不做通用图片视觉理解、图片摘要或图表语义解析；MVP 图片内容解析仅指图片文字 OCR 和来源定位。
- 不做自动脱敏、隐私信息识别、匿名化或敏感字段打码。
- 不做 Wiki 输出回写、报告生成、幻灯片生成、图表生成和完整 Wiki Health Check；MVP 只做 link lint 与必要的一致性校验。
- 不做面向学校、企业或社区的大规模真实生产运营。
- 不做医疗诊断、治疗建议、法律建议、金融投资建议等高风险决策。
- 不做营养师、医生、律师、投资顾问等专业角色替代。
- 不承诺替代 Notion、Obsidian、NotebookLM 等完整产品。
- 不做复杂知识图谱算法研究，MVP 以可解释、可演示、可维护为主。

### 2.3 后续增强范围

| 方向 | 可扩展能力 |
| --- | --- |
| 场景模板 | 岗位入门、减脂知识、考证复习、项目申报、行业研究等模板 |
| 学习/行动计划 | 复习日历、遗忘曲线、错题关联、工作待办、健康习惯复盘 |
| LLM Wiki 增强 | 输出回写、报告生成、幻灯片生成、完整 Wiki Health Check、source drift |
| OCR/ASR 增强 | 手写体 OCR、复杂表格还原、多说话人分离、长音频章节切分 |
| 高级图谱 | 社区发现、路径推荐、课程知识结构分析 |
| 高级检索 | 混合检索、重排序、跨知识库检索 |
| 多模型评估 | 对比不同模型在抽取、问答、引用准确率上的效果 |

## 3. 用户与场景

### 3.1 核心用户

| 用户类型 | 资料来源 | 现实痛点 | 为什么需要知识图谱 |
| --- | --- | --- | --- |
| 大学生/考研学生 | 课件、教材摘录、课堂笔记、真题解析、论文 | 资料多但体系弱，复习时不知道知识点之间的关系 | 建立概念网络、前置关系和重点复习路径 |
| 大创/科研/竞赛项目负责人 | 申报书、论文、竞品资料、实验记录、技术方案 | 项目资料分散，答辩依据难统一，技术路线难讲清 | 把研究依据、竞品差异、技术路线和证据片段结构化，并通过只读分享给成员查看 |
| 上班族/职场新人 | 会议纪要、岗位 SOP、产品文档、行业报告、培训材料 | 信息分散在多个文档里，新人上手慢，组织知识难沉淀 | 生成岗位知识地图，快速理解业务概念、流程和依赖关系 |
| 自我提升/考证人群 | 课程讲义、题库、政策文件、学习笔记 | 知识碎片化，难以形成长期复习体系 | 建立考试大纲、知识点、错题和资料来源之间的连接 |
| 健康管理/减脂人群 | 饮食记录、运动计划、体检建议、公开科普文章 | 信息来源复杂且常互相冲突，用户难判断哪些建议适合自己 | 梳理热量、营养、运动、睡眠、习惯之间的关系，并提示回看依据 |
| 家庭/个人事务管理者 | 育儿资料、装修攻略、保险条款、旅行计划、合同说明 | 资料多、决策周期长、容易遗忘关键限制条件 | 把关键概念、风险点、行动项和来源证据整理成可查询知识库 |

### 3.2 核心使用场景

#### 场景 A：课程复习与考研备考

学生上传课程讲义 PDF、教材摘录和课堂笔记。系统生成课程核心概念图谱。学生点击某个概念，例如“检索增强生成”，查看它在不同资料中的解释，并通过问答确认该概念和其他概念的关系。

#### 场景 B：大创申报答辩

项目负责人上传申报书、技术方案、相关论文摘要。系统生成项目知识图谱，用于展示项目关键词、技术路线、研究依据和引用来源。答辩时可以现场提问，例如“我们的项目和 NotebookLM 的区别是什么”，系统基于上传资料回答并显示引用，并可把只读分享链接发给成员或老师查看。

#### 场景 C：职场岗位知识沉淀

上班族或职场新人上传岗位 SOP、会议纪要、产品文档和行业报告。系统自动生成业务概念、流程节点、角色职责、上下游依赖和常见问题图谱。新人可以提问“这个指标为什么重要”“这个流程前置条件是什么”，系统基于已上传资料回答并显示来源。

#### 场景 D：健康管理与减脂知识整理

用户上传饮食记录、运动计划、公开科普文章和体检建议。系统生成“热量缺口、蛋白质、力量训练、睡眠、平台期、饮食结构”等概念之间的关系，帮助用户识别信息冲突和行动重点。系统只做资料整理和知识解释，不做医疗诊断或个性化治疗建议。

#### 场景 E：自我提升和长期学习

用户上传网课笔记、书摘、文章摘录和复盘记录。系统把长期积累的碎片资料编译为 LLM Wiki，并通过知识图谱展示主题之间的连接，帮助用户把短期阅读变成可复用的个人知识资产。

## 4. 术语定义

| 术语 | 定义 |
| --- | --- |
| 知识库 | 用户围绕一个主题创建的资料集合，例如“英语六级复习” |
| 文档/资料 | 用户上传的一个文件，例如 PDF、DOC、DOCX、MD、TXT、图片、音频 |
| OCR | Optical Character Recognition，把扫描版 PDF 或图片中的文字识别为可检索文本 |
| ASR | Automatic Speech Recognition，把音频内容转写为可检索文本 |
| 文本块 Chunk | 资料解析、OCR 或 ASR 后按段落、页码、时间戳或 token 长度切分出的最小检索单元 |
| 概念 Concept | 从文本中抽取出的知识点、术语、实体、关键词 |
| 关系 Relation | 两个概念之间的语义关系，例如前置知识、因果、包含、应用 |
| 证据 Evidence | 支撑某个概念、关系或回答的原文片段 |
| 引用 Citation | 问答回答中展示的来源信息，包含文件名、页码/段落、chunk_id |
| 图谱 Graph | 由概念节点和关系边组成的知识网络 |
| 分享链接 Share Link | 用户把自己的知识库、LLM Wiki 或知识图谱发布为只读页面的访问链接 |
| LLM Wiki | 由 LLM 维护的 Markdown 知识库层；原始资料不直接改写，系统把资料编译成可读页面、索引和链接 |
| Wiki Page | 一个概念、主题、方法、人物或资料综述对应的 Markdown 页面 |
| Wiki Link | 页面之间的链接，MVP 同时保存 `[[wikilink]]` 和标准 Markdown 链接；实际查看和图谱探索由 NoteLink Web 前端完成 |
| Link Builder | 按 LLM Wiki 思路自动生成、修复、验证 wiki 页面互链的工具模块 |
| RAG | Retrieval-Augmented Generation，先检索资料片段，再让大模型基于片段回答 |

## 5. 产品信息架构

### 5.1 路由结构

| 路由 | 页面 | 说明 |
| --- | --- | --- |
| `/` | 首页/仪表盘 | 展示知识库列表、资产统计、最近处理动态 |
| `/login` | 登录页 | 用户名密码登录 |
| `/register` | 注册页 | 创建新账号 |
| `/kb/new` | 创建知识库 | 创建知识库表单 |
| `/kb/:kbId` | 知识库详情 | 文件列表、上传入口、处理状态 |
| `/kb/:kbId/wiki` | LLM Wiki | 查看编译后的 Markdown wiki 页面、索引、双向链接和来源 |
| `/kb/:kbId/graph` | 知识图谱 | 图谱画布、筛选器、节点/关系详情 |
| `/kb/:kbId/qa` | 资料问答 | 提问输入、回答、引用列表、历史记录 |
| `/kb/:kbId/settings` | 知识库设置 | 知识库名称、描述、删除操作 |
| `/settings` | 全局设置 | 后端模型服务配置状态、系统信息 |
| `/share/:shareToken` | 公开分享页 | 只读查看被分享的知识库、Wiki 和知识图谱 |
| `/share/:shareToken/password` | 分享密码页 | 需要密码的分享链接先进入密码校验 |

### 5.2 导航结构

MVP 推荐采用管理后台式布局：

- 顶部栏：产品名、当前知识库切换、设置入口。
- 左侧栏：仪表盘、知识库详情、LLM Wiki、图谱、问答。
- 主内容区：当前页面核心操作。
- 右侧详情栏：在图谱页面用于展示节点、关系、引用片段。

### 5.3 首屏优先级

用户进入系统后，必须快速理解三件事：

1. 我当前有哪些知识库。
2. 每个知识库已经积累了多少资料、概念和关系。
3. 我下一步应该上传资料还是查看图谱/问答。

因此首页不做营销落地页，直接进入可操作的仪表盘。

## 6. 功能详细规格

### 6.1 用户注册登录

#### 目标

提供最简单可用的用户身份系统，让用户的知识库、上传资料、分享链接和问答历史都绑定到明确账号。MVP 不做第三方登录、组织账号、邮箱验证、手机号验证或复杂权限，只支持用户名注册、用户名密码登录、退出登录和登录态保持。

#### MVP 实现

- 注册：
  - 用户输入用户名、昵称、密码。
  - 用户名只允许字母、数字、下划线和短横线。
  - 用户名长度 3 到 32 位。
  - 密码最少 8 位。
  - 用户名唯一，不允许重复注册。
- 登录：
  - 用户使用用户名和密码登录。
  - 密码使用 Argon2 哈希存储，不保存明文。
  - 登录成功后签发 JWT access token，写入 HttpOnly Cookie，并记录 session。
- 登录态：
  - access token 只通过 HttpOnly Cookie 携带，不在 JSON 响应体返回，也不存入 localStorage。
  - 前端刷新页面后通过 `/api/auth/me` 恢复当前用户。
- 退出登录：
  - 清除登录 Cookie。
  - 后端将当前 session 标记为 revoked。
- 演示场景：
  - 可以预置一个演示账号，但不能绕过登录直接进入系统。

#### 验收标准

- 用户可以注册新账号。
- 用户可以登录和退出登录。
- 未登录用户不能创建知识库、上传资料、访问私有知识库 API。
- 数据库中所有知识库都能关联到一个真实用户 ID。
- 页面刷新后能恢复登录态。
- 分享页可匿名访问，但只能查看已发布的只读分享内容。

### 6.2 知识库管理

#### 用户故事

作为用户，我希望按照学习、工作、项目、健康管理等主题创建知识库，以便把相关资料集中管理。

#### 功能要求

- 创建知识库：
  - 必填：名称。
  - 选填：描述、标签、颜色。
  - 名称长度：1 到 60 个字符。
  - 描述长度：0 到 300 个字符。
- 查看知识库列表：
  - 展示名称、描述、文档数、概念数、关系数、最近更新时间。
  - 支持按最近更新排序。
- 删除知识库：
  - 删除前弹窗确认。
  - 删除后同时删除该知识库下的文档、文本块、概念、关系、问答记录和向量数据。
  - MVP 采用硬删除，不保留软删除记录；文件清理失败必须记录补偿任务。
- 编辑知识库：
  - MVP 支持名称、描述、标签和颜色修改。

#### 页面状态

| 状态 | 展示 |
| --- | --- |
| 空列表 | 显示创建知识库引导和示例知识库名 |
| 加载中 | 骨架屏或加载提示 |
| 有数据 | 知识库卡片列表 |
| 删除中 | 禁用删除按钮，显示处理中 |
| 删除失败 | 弹出错误信息，不移除卡片 |

#### 验收标准

- 能创建至少 1 个知识库。
- 新知识库能在首页列表展示。
- 删除知识库后，刷新页面不再出现该知识库。
- 知识库统计指标与数据库实际数据一致。

### 6.3 文件上传

#### 用户故事

作为用户，我希望把已有文档、扫描资料、图片和音频上传到知识库，让系统自动解析、识别或转写，并生成可追溯的知识结构。

#### 支持格式

| 格式 | 后缀 | MVP 支持说明 |
| --- | --- | --- |
| PDF | `.pdf` | 支持文本型 PDF；扫描版 PDF 必须进入 OCR 流程 |
| Word | `.doc`, `.docx` | `.docx` 直接解析；老式 `.doc` 先用 LibreOffice headless 转为 `.docx` 或纯文本，再进入同一解析流程 |
| Markdown | `.md`, `.markdown` | 保留标题层级作为元数据 |
| 纯文本 | `.txt` | 按段落和长度切分 |
| 图片 | `.png`, `.jpg`, `.jpeg`, `.webp` | 支持印刷体文字 OCR，保留图片页/区域来源 |
| 音频 | `.mp3`, `.m4a`, `.wav`, `.aac` | 支持 ASR 转写，保留时间戳 |

#### 限制

- 文档/图片单文件大小：建议 20MB 以内。
- 音频单文件大小：建议 100MB 以内，或时长 60 分钟以内。
- 单个知识库 MVP 建议最多 20 个文档。
- 单次上传 MVP 建议最多 5 个文件。
- 空文件、损坏文件、不支持格式需要明确提示。

#### 上传流程

1. 用户在知识库详情页点击“上传资料”。
2. 前端校验文件类型和大小。
3. 前端提交 `multipart/form-data` 到后端。
4. 后端创建 document 记录，状态为 `uploaded`。
5. 后端保存原始文件到本地存储目录。
6. 后端启动异步处理任务。
7. 前端轮询文档处理状态，展示进度。

#### 文档状态枚举

| 状态 | 含义 |
| --- | --- |
| `uploaded` | 文件已上传，等待解析 |
| `parsing` | 正在解析文本型文档 |
| `ocr_processing` | 正在识别扫描版 PDF 或图片文字 |
| `transcribing` | 正在转写音频 |
| `parsed` | 文本解析、OCR 或 ASR 完成 |
| `embedding` | 正在生成向量 |
| `embedded` | 向量生成完成 |
| `extracting` | 正在抽取候选概念 |
| `wiki_compiling` | 正在按 LLM Wiki 方案编译 Markdown 页面 |
| `link_building` | 正在生成、校验和修复 wiki links |
| `graph_building` | 正在从 wiki 页面和链接派生图谱 |
| `ready` | 文档处理完成，可用于图谱和问答 |
| `failed` | 处理失败 |
| `deleted` | 已删除，通常不在前端展示 |

#### 错误提示

| 错误 | 前端提示 |
| --- | --- |
| 文件过大 | 文档/图片不能超过 20MB，音频不能超过 100MB 或 60 分钟 |
| 格式不支持 | 当前仅支持 PDF、DOC、DOCX、MD、TXT、PNG、JPG、WEBP、MP3、M4A、WAV、AAC |
| 文本为空 | 未能从文件中提取、识别或转写到可用文本 |
| OCR 失败 | 扫描版 PDF 或图片文字识别失败，请检查清晰度后重试 |
| ASR 失败 | 音频转写失败，请检查音频格式、时长和清晰度 |
| 解析失败 | 文件解析失败，可删除后重新上传 |
| 模型调用失败 | AI 处理暂时失败，请稍后重试 |

#### 验收标准

- 上传成功后文件列表展示文件名、类型、大小、状态和上传时间。
- 不支持格式无法上传，并有明确提示。
- 扫描版 PDF 和图片能进入 OCR 流程并生成 chunk。
- 音频能进入 ASR 流程并生成带时间戳 chunk。
- 处理失败时可以查看失败原因。
- 文档状态会随后台处理更新，不需要用户刷新页面。

### 6.4 内容解析、OCR、ASR 与切块

#### 目标

把不同格式资料统一转为可检索、可溯源、可抽取的文本块。文本型文档走直接解析，扫描版 PDF 和图片走 OCR，音频走 ASR 转写；视频不进入 MVP 范围。

#### Chunk 设计原则

- 一个 chunk 应尽量语义完整，不应把一句话从中间切断。
- 每个 chunk 必须保留来源信息。
- chunk 长度适合 embedding 和 RAG 检索。
- 对标题、页码、段落号、图片页码/区域、音频时间戳等结构信息尽量保存。

#### 推荐切块策略

| 资料类型 | 文本化方式 | 切块方式 |
| --- | --- | --- |
| 文本型 PDF | PyMuPDF/pdfplumber 提取文本 | 按页提取文本，再按段落或长度切分 |
| 扫描版 PDF | OCR 逐页识别 | 按页和 OCR 段落切分，保留页码 |
| DOC | LibreOffice headless 转换为 DOCX 或纯文本；转换失败则标记解析失败 | 转换后按标题、段落、表格文本切分 |
| DOCX | python-docx 提取正文和表格文本 | 按标题、段落、表格文本切分 |
| Markdown | Markdown parser 解析标题层级 | 按标题层级切分，标题作为 section_path |
| TXT | 直接读取文本 | 按空行分段，过长段落再按长度切分 |
| 图片 | OCR 识别图片中文字 | 按 OCR 段落或区域切分，保留图片文件名和区域信息 |
| 音频 | ASR 转写 | 按语义段落或时间窗口切分，保留 start_time/end_time |

#### OCR 要求

- 必须支持扫描版 PDF 和图片文字识别。
- MVP 优先支持中文/英文印刷体。
- 需要保存 OCR 置信度，低置信度片段在前端标记。
- 扫描版 PDF 按页生成 OCR 文本，引用时显示文件名和页码。
- 图片 OCR 引用时显示文件名；如 OCR 引擎支持区域坐标，则保存 bbox。
- OCR 失败时文档进入 `failed`，并保留失败原因。

#### ASR 要求

- 必须支持音频转写，MVP 优先支持普通话和英语。
- 转写结果需要保存时间戳，引用时显示音频文件名和时间范围。
- 长音频可按固定窗口或语义停顿切分。
- ASR 失败时文档进入 `failed`，并保留失败原因。

#### Chunk 参数

| 参数 | MVP 建议值 |
| --- | --- |
| 目标长度 | 500 到 900 中文字，或约 300 到 600 tokens |
| 最大长度 | 1200 中文字，超过则强制切分 |
| 重叠长度 | 80 到 150 中文字 |
| 最小长度 | 少于 30 字的碎片可合并到相邻 chunk |

#### Chunk 字段

每个 chunk 至少包含：

- `id`
- `knowledge_base_id`
- `document_id`
- `chunk_index`
- `text`
- `page_start`
- `page_end`
- `paragraph_start`
- `paragraph_end`
- `section_path`
- `source_type`
- `ocr_confidence`
- `time_start`
- `time_end`
- `bbox`
- `char_start`
- `char_end`
- `token_count`
- `content_hash`

#### 验收标准

- 任意一个 chunk 都能追溯到文档、页码或段落。
- 文本型 PDF 能保留页码。
- 扫描版 PDF 能通过 OCR 生成可检索 chunk，并保留页码。
- 图片能通过 OCR 生成可检索 chunk。
- 音频能通过 ASR 生成可检索 chunk，并保留时间戳。
- DOC 和 DOCX 至少能提取正文段落。
- Markdown 标题能进入 `section_path`。
- 后台或调试页面能查看解析后的 chunk 列表。

### 6.5 Embedding 与语义检索

#### 目标

让系统能根据用户问题或概念名称，从资料中找到相关文本块。

#### 功能要求

- 对每个 chunk 生成 embedding。
- embedding 结果写入 PostgreSQL + pgvector。
- `chunks` 表保存 `embedding_id`、`embedding_model`、`embedded_at`。
- 支持根据 query embedding 检索 Top-K chunk。
- 检索结果返回相似度分数和来源信息。
- 相同 `content_hash` 的 chunk 不重复生成 embedding。

#### MVP 检索参数

| 参数 | 默认值 |
| --- | --- |
| `top_k` | 8 |
| `min_score` | 0.25，可按模型效果调整 |
| `rerank` | MVP 必做，使用 `Qwen/Qwen3-Reranker-8B` 对 Top-K 候选证据精排 |
| `filter` | 必须支持 `knowledge_base_id` |

#### 返回字段

每个检索结果需要包含：

- `chunk_id`
- `document_id`
- `filename`
- `page_start`
- `page_end`
- `section_path`
- `text`
- `score`

#### 验收标准

- 输入一个和资料相关的问题，后端能返回 Top-K 相关片段。
- 检索结果不会跨知识库串数据。
- 删除文档后，该文档对应向量不再被检索到。

### 6.6 概念抽取

#### 目标

从资料中抽取可作为知识图谱节点的概念、实体、术语和主题词。

#### 概念类型枚举

| 类型 | 说明 | 示例 |
| --- | --- | --- |
| `term` | 专业术语 | RAG、向量数据库 |
| `person` | 人名 | Lewis、某研究者 |
| `organization` | 组织机构 | OpenAI、教育部 |
| `method` | 方法/技术路线 | 检索增强生成、知识图谱构建 |
| `theory` | 理论/原理 | 建构主义学习理论 |
| `tool` | 工具/平台 | PostgreSQL、Sigma.js |
| `metric` | 指标 | Top-3 命中率、节点度 |
| `topic` | 主题 | 教育数字化、英语复习 |
| `other` | 其他无法归类的概念 | 自定义 |

#### 抽取要求

- 每个 chunk 可以抽取 0 到 12 个概念。
- 概念名称应简洁，不超过 30 个字符。
- 同义概念需要归一化，例如“RAG”和“检索增强生成”合并。
- 概念必须保存来源 chunk。
- 概念需要包含简短解释，解释必须来自资料或基于资料概括。

#### 概念去重规则

概念去重按以下顺序进行：

1. 完全相同名称。
2. 去除空格、大小写、全角半角后相同。
3. 同义词映射表命中。
4. 大模型归一化判断为同一概念。

#### 概念权重

节点权重用于图谱大小和重点概念排序，计算公式可先采用：

```text
concept_weight =
  frequency * 0.4
  + source_document_count * 0.25
  + degree * 0.25
  + title_boost * 0.1
```

其中：

- `frequency`：概念出现次数归一化分数。
- `source_document_count`：概念出现于多少份文档。
- `degree`：图谱中与该概念相连的边数量。
- `title_boost`：概念是否出现在标题或小节标题中。

#### 验收标准

- 每个知识库能生成概念列表。
- 概念详情能显示名称、类型、解释、出现次数、来源片段。
- 同一概念不会因为大小写或中英文别名大量重复。

### 6.7 LLM Wiki 链接构建

#### 目标

链接构建工具采用 Karpathy LLM Wiki 方案：不把知识库只做成一堆向量 chunk，也不让模型每次临时从碎片中猜关系，而是让 LLM 把原始资料编译为一层可读、可版本管理、可互链的 Markdown wiki。图谱和问答优先基于这层 wiki，再回到 raw chunks 做证据校验。

具体实现基于 Hermes Agent 内置插件 `llm-wiki`：官方路径为 `skills/research/llm-wiki/SKILL.md`，插件版本 `2.1.0`，定位是 build/query interlinked markdown knowledge base。NoteLink 直接使用 Hermes Agent 作为核心 agent runtime，并在其上增加 NoteLink 自定义 skill/plugin。

#### 设计原则

- Raw sources 不可变：上传文件和解析 chunk 作为证据层保存，不被 LLM 改写。
- Wiki 是编译层：LLM 根据 raw chunks 生成主题页、概念页、索引页和链接。
- 采用 Hermes Agent 的 `llm-wiki` 插件规则作为具体化参考：`SCHEMA.md` 约束结构，`index.md` 做内容目录，`log.md` 记录动作，核心操作分为 Ingest、Query、Lint。
- 增量编译：新增资料、问答输出或健康检查建议进入知识库后，只更新受影响的 wiki 页面、索引和链接，不每次全量重写。
- LLM 维护 wiki：用户通常不直接编辑 wiki 正文，LLM 负责写作、重构、补链、生成索引和保持一致性。
- Links 是一等对象：链接不仅是 Markdown 文本，也要入库，带来源、置信度和关系类型。
- Markdown-first：wiki 页面必须能作为普通 `.md` 文件阅读和版本管理，但产品不依赖 Obsidian。
- 双链接格式：页面正文中同时保留 `[[wikilink]]` 和标准 Markdown 链接，便于 NoteLink Web 前端解析互链，同时保持开放 Markdown 格式。
- 可审计：每个 wiki 页面必须列出 sources，每条关键链接必须能追溯到至少一个 chunk。
- 查询可追溯：用户的问答结果必须保留引用来源；MVP 不把模型输出自动回写为 wiki 事实来源。

#### Knowledge Base 目录结构

每个知识库在文件系统中对应一个知识库目录：

```text
data/kbs/{kb_id}/
  SCHEMA.md
  index.md
  log.md
  raw/
    documents/
    images/
    audio/
    assets/
  derived/
    chunks.jsonl
    ocr.json
    transcript.json
  entities/
  concepts/
    rag.md
    knowledge-graph.md
  topics/
    ai-learning-assistant.md
  methods/
    semantic-search.md
  sources/
    doc_001.md
```

目录说明：

| 路径 | 用途 |
| --- | --- |
| `SCHEMA.md` | 知识库结构规则、标签体系、页面阈值、命名约定和更新策略 |
| `index.md` | 当前知识库 wiki 总索引，每个页面一行摘要，供用户和 agent 快速定位 |
| `log.md` | 摄入、更新、查询、lint、归档等动作日志，采用追加式记录 |
| `raw/` | 原始资料层，保存上传文档、图片、音频和附件资产，不由 LLM 改写 |
| `derived/` | 解析产物层，保存 chunk、OCR、ASR、元数据等机器生成中间结果 |
| `entities/` | 实体页，例如人物、组织、产品、模型、项目 |
| `concepts/` | 概念页，一个核心概念一页 |
| `topics/` | 主题页，用于聚合多个概念 |
| `methods/` | 方法、流程、技术路线类页面 |
| `sources/` | 原始资料摘要页，引用 raw chunk |

后续增强可增加 `comparisons/`、`queries/`、`outputs/`、`health/` 和 `_archive/`。MVP 不实现输出回写、报告/幻灯片生成和完整 health check。

与 Hermes 插件默认使用方式不同，NoteLink 不要求用户用 Obsidian 打开这个目录；它采用兼容的 Markdown/wiki 组织规则，但展示、搜索、图谱和分享都由 NoteLink Web 前端实现。

#### Wiki 事实源与数据库镜像

MVP 以文件系统中的 Markdown wiki 为主事实源：`SCHEMA.md`、`index.md`、`log.md` 和各页面文件是 Hermes 读写的对象。PostgreSQL 中的 `wiki_pages.markdown`、`frontmatter_json`、`wiki_links` 和 `relations` 是便于查询、分享、图谱渲染和鉴权的同步镜像。

同步规则：

- Hermes 完成文件写入后，后端解析变更文件并更新数据库镜像。
- 前端读取 Wiki 页面和图谱时只通过后端 API 访问数据库镜像，不直接读文件系统。
- 如果文件和数据库不一致，以文件系统为准，后台任务重新同步数据库镜像。
- 删除文档时，后端需要更新文件系统中的 sources/frontmatter，再同步数据库镜像。

#### SCHEMA.md 要求

每个知识库初始化时必须生成 `SCHEMA.md`，并在每次编译、查询、lint 前读取。`SCHEMA.md` 至少包含：

- Domain：这个知识库覆盖的主题边界，例如“大创项目资料”“减脂知识库”“工作项目复盘”。
- Conventions：文件名使用小写 kebab-case；每个页面必须有 YAML frontmatter；每个页面至少 2 个有效出链；新增页面必须写入 `index.md`；所有动作必须写入 `log.md`。
- Tag Taxonomy：10 到 20 个顶层标签，新增标签必须先写入 taxonomy，再用于页面。
- Page Thresholds：何时创建新页面、何时合并到已有页面、何时拆分。
- Update Policy：遇到冲突资料时不直接覆盖旧结论，而是保留双方来源、日期和置信度，并在 frontmatter 标记。

#### Wiki Page Frontmatter

每个 wiki 页面必须包含 YAML frontmatter：

```yaml
---
id: wiki_page_001
title: RAG
slug: rag
type: concept
knowledge_base_id: kb_001
tags:
  - retrieval
  - qa
aliases:
  - 检索增强生成
sources:
  - raw/documents/project-spec.pdf
source_chunk_ids:
  - chk_001
  - chk_014
confidence: medium
confidence_score: 0.82
contested: false
contradictions: []
created: 2026-05-13
updated: 2026-05-13
---
```

说明：

- `confidence` 采用 Hermes 插件式质量信号：`high | medium | low`。
- `confidence_score` 是 NoteLink 后端和图谱算法使用的数值置信度，范围 0 到 1。
- `contested` 和 `contradictions` 用于标记未解决冲突，避免旧结论被静默覆盖。
- `sources` 必须指向 raw 资料路径，`source_chunk_ids` 必须能回到数据库中的 chunk。

#### Raw Source Metadata

MVP 的 raw source 全部来自用户上传文件，不做 URL 抓取、网页剪藏、repo 或数据集导入。文本型 raw source 可以在文件头保存元数据：

```yaml
---
document_id: doc_001
ingested: 2026-05-13
sha256: "<body_sha256>"
---
```

对 PDF、图片、音频等二进制资料，不直接改写原文件；`sha256`、`ingested` 写入 `documents` 表和同名 `.meta.json`。再次上传同一文件时，系统重算 hash：

- hash 相同：跳过重复摄入，只记录日志。
- hash 不同：作为新版本资料处理，触发受影响页面的增量编译。
- raw 原文件不得被 LLM 覆盖；修正和总结只能写入 wiki 页面或 derived 产物。

#### Wiki 页面正文模板

```md
# RAG

## 简述

RAG 是一种把检索结果作为上下文提供给生成模型的方法，用于让回答更贴近指定资料来源。

## 在本知识库中的作用

- [[向量检索|向量检索]] ([向量检索](../methods/semantic-search.md)) 是 RAG 的前置步骤。
- RAG 用于 [[资料问答|资料问答]] ([资料问答](../topics/source-grounded-qa.md))。

## 相关链接

- [[知识图谱|知识图谱]] ([知识图谱](knowledge-graph.md))
- [[引用溯源|引用溯源]] ([引用溯源](citation-grounding.md))

## 来源

- [项目方案.docx · 第 3 页 · chunk chk_001]
- [网站开发 Spec.docx · 第 8 页 · chunk chk_014]
```

#### Link Builder 流程

```text
raw sources
  -> chunks
  -> source summaries
  -> concept candidates
  -> wiki page plan
  -> incremental compile markdown pages
  -> update index.md and local index files
  -> extract wiki links from pages
  -> validate links and sources
  -> repair broken/orphan links
  -> run link lint
  -> persist wiki_pages and wiki_links
  -> derive graph nodes and typed edges
```

#### 增量编译策略

- 新上传资料先进入 `raw/`，解析结果进入 `derived/`。
- 每次任务开始前必须先读取 `SCHEMA.md`、`index.md` 和最近 20 到 30 条 `log.md`，避免重复建页、漏链或违反当前知识库约定。
- LLM 先为每个 source 生成 `sources/{source_id}.md` 摘要页。
- 系统根据新 chunk 和 source summary 判断需要新增或更新哪些 concept/topic/method 页面。
- 每次编译必须更新相关 `index.md`，确保大知识库可以被 LLM 快速导航。
- 编译时尽量局部更新，不重写无关页面。
- 页面改动要写入 `log.md`，记录新增页面、更新页面和修复链接。
- 单个 source 如果会更新 10 个以上既有页面，后台任务先生成变更计划，前端提示用户确认后再批量写入。

#### 页面创建阈值

采用 Hermes 插件的页面阈值思想，并产品化为可配置规则：

- 创建新页：实体或概念出现在 2 份以上资料中，或虽然只出现 1 次但属于该资料的核心对象。
- 更新已有页：新资料提到的对象已存在于 wiki 中时，优先更新已有页面，不创建近义重复页。
- 不建页：脚注、偶然提及、与当前知识库主题无关的对象不单独建页。
- 拆分页：页面超过约 200 行，或包含明显独立子主题时，拆成子页并保留互链。
#### MVP Link Lint

- 断链：`[[wikilink]]` 或 Markdown link 指向不存在的页面。
- 孤立页：没有入链或没有出链的页面。
- index 完整性：所有 wiki 页面必须出现在 `index.md` 中。
- frontmatter 校验：必填字段、标签 taxonomy、sources、updated 日期必须合规。
- page size：超过约 200 行的页面建议拆分。
- tag audit：检查是否出现未登记在 `SCHEMA.md` 的自由标签。

完整 Wiki Health Check、候选文章、source drift、输出回写和自动归档属于后续增强，不进入 MVP。

#### 链接类型

| link_type | 含义 | 图谱映射 |
| --- | --- | --- |
| `mentions` | 页面提到另一个概念 | 弱相关边 |
| `explains` | 当前页面解释另一个页面 | 说明边 |
| `prerequisite` | 被链接页面是前置知识 | 前置知识边 |
| `applies_to` | 当前概念应用到另一个主题 | 应用边 |
| `contrasts` | 两个页面形成对比 | 对比边 |
| `contains` | 当前页面包含子概念 | 包含边 |
| `source_summary` | 来源摘要页链接概念页 | 来源支撑 |

#### 链接构建规则

- 每个 wiki 页面至少有 2 个出链，除非资料不足。
- 每个核心概念页至少有 1 个入链。
- 页面中出现其他已知概念时，优先生成 wiki link。
- 不为泛词生成页面，例如“系统”“功能”“资料”，除非其在该知识库中有明确专门含义。
- 生成链接时必须保存 `source_chunk_ids`，表示链接关系来自哪些原文证据。
- 编译后运行 link lint：检查断链、孤立页面、无来源页面、重复 slug。

#### Canonical Link 抽取规则

页面正文可以同时保留 `[[wikilink]]` 和标准 Markdown 链接，但数据库只保存一条 canonical link：

- 如果同一段落中 `[[目标|锚文本]]` 和 `[锚文本](target.md)` 指向同一页面，只写入一条 `wiki_links`。
- canonical key 为 `source_page_id + target_slug + anchor_text + paragraph_hash`。
- Markdown link 用于开放兼容，wikilink 用于可读编辑；图谱和关系抽取只消费 canonical link。

#### link_type 到 relation_type 映射

`wiki_links.link_type` 是页面互链语义，`relations.relation_type` 是图谱边语义。MVP 映射如下：

| link_type | 默认 relation_type | 说明 |
| --- | --- | --- |
| `mentions` | `related_to` | 普通提及，不强行推断因果 |
| `explains` | `defines` | 当前页面解释目标概念 |
| `prerequisite` | `prerequisite` | 目标页面是前置知识；生成 relation 时必须反转方向，即 `target_concept -> source_concept` |
| `applies_to` | `applies_to` | 当前概念应用到目标主题 |
| `contrasts` | `contrasts` | 两者形成对比 |
| `contains` | `contains` | 当前页面包含目标子概念，source/target 不反转 |
| `source_summary` | 不生成 relation | 只作为来源支撑边，不进入概念关系图谱 |

#### Wiki 与图谱的关系

MVP 不再把图谱直接建立在“单次 chunk 关系抽取”上，而是采用两层结构：

1. LLM Wiki 层：面向人和 agent 的可读 Markdown 知识库，负责稳定概念页、主题页和互链。
2. Graph 层：从 `wiki_pages` 和 `wiki_links` 派生节点和边，用于前端图谱可视化。

这样做的好处是：wiki 页面能承载更完整的解释和来源，图谱则作为 wiki 网络的视觉入口，而不是一张难以维护的临时关系表。

#### 验收标准

- 每个知识库生成一个 `data/kbs/{kb_id}/index.md`。
- 至少 20 个核心概念能生成对应 wiki 页面。
- 每个 wiki 页面都有 frontmatter 和来源 chunk。
- 页面之间的链接能入库，并可在前端展示入链、出链。
- link lint 能发现断链和孤立页面。
- link lint 能生成断链、孤立页、frontmatter 和索引完整性检查结果。
- 图谱节点和边主要从 wiki pages/wiki links 派生，而不是只依赖临时抽取结果。

### 6.8 关系识别

#### 目标

在 LLM Wiki 链接构建完成后，把 wiki links 进一步归类为可视化图谱所需的类型化关系边。关系识别不再是孤立地从 chunk 中抽边，而是“chunk 证据 -> wiki 页面互链 -> graph typed edge”的派生过程。

#### 关系类型枚举

| 类型 | 中文名 | 说明 | 示例 |
| --- | --- | --- | --- |
| `contains` | 包含 | A 包含 B 或 B 属于 A | 知识图谱包含节点和边 |
| `defines` | 定义/解释 | A 定义或解释 B | RAG 页面解释检索增强生成 |
| `prerequisite` | 前置知识 | 理解 B 需要先理解 A | 向量检索是 RAG 的前置能力 |
| `causes` | 因果 | A 导致或影响 B | 检索质量影响回答准确性 |
| `contrasts` | 对比 | A 与 B 有差异或对照 | pgvector 与普通关键词索引的差异 |
| `applies_to` | 应用 | A 应用于 B | RAG 应用于资料问答 |
| `synonym` | 同义/近义 | A 与 B 表达相近 | RAG 与检索增强生成 |
| `example_of` | 例证 | A 是 B 的例子 | pgvector 是向量检索能力示例 |
| `part_of` | 组成 | A 是 B 的组成部分 | citation 是 QA 结果的一部分 |
| `step_of` | 流程步骤 | A 是 B 流程中的步骤 | 文本切块是解析流程步骤 |
| `evaluates` | 评价指标 | A 用于评价 B | Top-K 命中率评价检索效果 |
| `related_to` | 相关 | 相关但类型不明确 | MVP 允许少量兜底 |

#### 关系字段

每条关系至少包含：

- `id`
- `knowledge_base_id`
- `source_concept_id`
- `target_concept_id`
- `relation_type`
- `description`
- `evidence_chunk_id`
- `confidence`
- `weight`
- `created_at`

#### 关系质量控制

- 禁止生成没有来源 chunk 的关系。
- 优先从 `wiki_links` 派生关系；只有链接类型不足时，才补充 chunk 级关系抽取。
- `confidence` 范围为 0 到 1。
- 同一对概念、同一关系类型、同一证据 chunk 不重复写入。
- 图谱展示默认隐藏低置信度边，例如 `confidence < 0.45`。
- `related_to` 只能作为兜底，比例不应超过全部关系的 30%。

#### 验收标准

- 至少能为一个包含 3 到 5 份资料的知识库生成 20 个以上概念和 20 条以上关系。
- 点击关系边能查看关系类型、解释和证据片段。
- 前端能按关系类型筛选显示。

### 6.9 知识图谱可视化

#### 目标

让用户在 NoteLink 自己的 Web 前端中探索深色、全屏、节点连接密集的知识网络。图谱不是静态示意图，而是一个可缩放、可拖拽、可搜索、可聚焦的关系图谱视图；用户可以从全局知识网络进入某个局部概念网络，再回到 LLM Wiki 页面和原文证据。

MVP 图谱必须以 `wiki_pages` 和 `wiki_links` 为主要数据来源，表现为“页面/概念之间的互链网络”。实现和查看都在 NoteLink Web 前端中完成，不依赖 Obsidian 运行时或插件。

#### 图谱模式

| 模式 | 说明 |
| --- | --- |
| 全局图谱 | 展示当前知识库全部 wiki 页面、概念节点和关系边，适合看整体结构 |
| 局部图谱 | 以选中节点为中心，展示一跳或两跳邻居，适合深入理解一个概念 |
| 搜索聚焦 | 用户搜索概念后，画布平滑缩放并居中到目标节点，高亮邻居关系 |
| 分享只读图谱 | 分享页中可查看、缩放、搜索，但不能重建、编辑或删除 |

#### 图谱节点展示

节点需要包含：

- 节点名称，来自 wiki page title 或概念 display_name。
- 节点类型，例如概念页、主题页、方法页、来源页。
- 节点大小：按 `weight`、degree、被引用次数或页面重要性映射。
- 节点颜色：按页面类型、主题社区或关系聚类映射。
- 标签显示：高权重节点常驻显示；低权重节点在 zoom in、hover 或搜索命中时显示。
- hover tooltip：名称、类型、出现次数、入链数、出链数。
- 选中态：节点外圈高亮，邻居节点和边增强显示，其余元素降低透明度。

#### 图谱边展示

边需要包含：

- wiki link 或关系类型。
- 方向箭头，默认弱显示，hover/选中时增强。
- 线宽：按 `weight`、链接次数或 `confidence` 映射。
- 颜色或线型：按关系类型区分。
- 默认低透明度，避免全局图谱过密；选中节点时只突出相关边。

#### 视觉风格

- 深色全屏画布，背景色建议 `#0b0f14` 到 `#111827`，图谱组件铺满主内容区域。
- 节点使用圆点或发光圆点，重要节点更大、更亮。
- 边使用细线、低透明度，降低视觉噪音。
- 标签使用浅色文字，带轻微描边或背景阴影，保证深色背景可读。
- 选中节点显示明显光环；搜索命中节点显示强调色。
- 画布上不放装饰性卡片，图谱本身是第一视觉主体。

#### 可测视觉标准

- 全局图谱默认背景为深色，节点和边对比度足够，主要文字在 100% 缩放下可读。
- 默认边透明度在 `0.08` 到 `0.25` 之间，选中相关边提升到 `0.6` 以上。
- 高权重节点标签常驻；普通节点标签只在 hover、搜索命中或 zoom in 后显示。
- 选中节点必须有外圈高亮，邻居节点和边高亮，无关元素透明度降低。
- 图谱页面截图中不得出现文本重叠遮挡主操作区、空白画布或图谱被卡片包裹的问题。

#### 布局算法

- MVP 固定使用 ForceAtlas2 力导向布局。
- 初次加载可以使用后端预计算布局，也可以前端首次计算后缓存坐标。
- 用户拖拽节点后应临时固定节点位置。
- 支持“重新布局”按钮，重新运行布局算法。
- 支持隐藏孤立节点、限制 Top-N 节点、按最小 degree 过滤，避免画面过密。

#### 图谱规模策略

- 全局图谱默认返回 Top 500 节点和最多 2000 条边，按节点权重、degree、搜索命中和最近访问综合排序。
- API 支持 `q`、`limit_nodes`、`limit_edges`、`mode=global|local`、`center_node_id`、`depth=1|2`、`min_confidence`、`min_degree` 参数。
- 局部图谱以 `center_node_id` 为中心，默认 `depth=1`，最多返回 120 节点和 500 条边。
- 如果知识库超过默认规模，前端显示“已抽样展示核心节点”，并允许用户通过搜索或局部图谱继续探索。
- 如果传入 `q` 且命中节点不在默认 Top-N 中，后端必须把命中节点、其一跳邻居和相关边加入返回结果，并设置 `focused_node_id`。

#### 交互要求

- 缩放。
- 拖拽画布。
- 拖拽节点。
- 鼠标 hover 节点时高亮一阶邻居。
- 点击节点打开详情侧栏。
- 点击边打开关系详情侧栏。
- 按概念类型筛选。
- 按 wiki 页面类型筛选。
- 按关系类型筛选。
- 按最小置信度筛选。
- 按最小连接度筛选。
- 搜索概念名称并定位节点。
- 在全局图谱和局部图谱之间切换。
- 控制标签密度、边透明度、节点大小缩放。

#### 详情侧栏

节点详情侧栏展示：

- 概念名称。
- 类型。
- 简短解释。
- 出现次数。
- 关联文档数量。
- 相关概念列表。
- 来源片段列表。
- 打开对应 Wiki 页面。
- 在局部图谱中聚焦该节点。

关系详情侧栏展示：

- 起点概念。
- 终点概念。
- 关系类型。
- 关系解释。
- 置信度。
- 证据片段。

#### 图谱空状态

| 状态 | 展示 |
| --- | --- |
| 无文档 | 提示先上传资料 |
| 文档处理中 | 显示处理进度，不展示空图 |
| 无概念 | 提示资料内容过少或抽取失败 |
| 图谱生成失败 | 提供重试按钮 |

#### 验收标准

- 图谱页面能加载节点和边，满足上方可测视觉标准，且不依赖 Obsidian。
- 500 个节点、2000 条边以内操作基本流畅。
- 点击节点能看到至少 1 条来源片段。
- 筛选器不会导致页面崩溃。
- 搜索概念后能高亮并居中对应节点。
- hover 节点时能突出一阶邻居并弱化无关节点。
- 支持全局图谱和局部图谱两种视图。

### 6.10 引用溯源

#### 目标

所有 AI 生成内容都要能回到资料来源，避免“看似合理但不可验证”的回答。

#### 溯源对象

| 对象 | 必须保存的来源 |
| --- | --- |
| 概念 | 至少一个 `source_chunk_id` |
| 关系 | 一个 `evidence_chunk_id` |
| 问答回答 | 多个 `cited_chunk_ids` |

#### 引用展示格式

推荐格式：

```text
[文件名 · 第 3 页 · 段落 5]
```

如果没有页码：

```text
[文件名 · section_path · chunk #12]
```

#### 引用片段展示

- 默认展示 200 到 400 字。
- 关键词或概念名称可高亮。
- 提供“查看上下文”按钮，展开相邻 chunk。
- 如果原文件可预览，后续可支持跳转文件预览位置；MVP 可先只展示文本片段。

#### 验收标准

- 问答回答下方必须有引用列表。
- 图谱节点和边必须能看到证据片段。
- 删除文档后，对应概念、关系、问答引用需要同步处理或标记失效。

### 6.11 资料问答

#### 用户故事

作为用户，我希望直接向资料提问，并得到带来源的回答，这样我能快速理解、复盘和确认关键知识。

#### 问答流程

1. 用户在问答页输入问题。
2. 后端校验问题长度。
3. 系统对问题生成 embedding。
4. 在当前知识库中检索 Top-K chunk。
5. 同时检索相关 wiki pages，并沿 wiki links 取一跳邻居页面摘要。
6. 使用 reranker 对 chunk 证据和 wiki 摘要候选做精排，保留最相关证据进入上下文。
7. 对精排后的 chunk 证据、wiki 页面摘要和链接上下文做去重与排序。
8. 调用 Hermes QA Research skill，输入检索片段和 wiki 页面上下文，要求模型只依据这些材料回答。
9. 大模型生成回答。
10. 系统返回回答、引用、检索片段、wiki 页面引用、是否资料不足。
11. 写入问答历史。

#### 问题限制

- 问题长度：1 到 500 字。
- 空问题不提交。
- MVP 不支持连续多轮上下文；后续可加入会话。

#### 回答策略

系统必须遵守：

- 只能基于给定片段回答。
- 如果片段不足以回答，必须明确说“资料中没有足够信息判断”。
- 不输出无法对应引用的关键结论。
- 回答尽量结构化，适合学习复习。

#### QA 返回结构

```json
{
  "question": "RAG 和知识图谱在本项目中分别起什么作用？",
  "answer": "RAG 用于基于资料片段生成带引用回答，知识图谱用于展示概念及关系结构...",
  "citations": [
    {
      "chunk_id": "chk_001",
      "document_id": "doc_001",
      "filename": "项目方案.docx",
      "page_start": 2,
      "page_end": 2,
      "snippet": "系统检索相关片段并生成带引用回答..."
    }
  ],
  "insufficient": false
}
```

#### 验收标准

- 对资料内问题能生成回答并展示引用。
- 对资料外问题能明确说明资料不足。
- 回答引用中的 chunk 必须来自当前知识库。
- 问答历史刷新后仍能查看。

### 6.12 知识资产统计

#### 目标

让用户看到资料被转化成知识资产后的规模和结构。

#### 指标

| 指标 | 说明 |
| --- | --- |
| 文档数 | 当前知识库上传文档数量 |
| 文本块数 | 解析后的 chunk 数量 |
| 概念数 | 去重后的概念数量 |
| Wiki 页面数 | LLM Wiki 编译出的页面数量 |
| Wiki 链接数 | 页面之间的互链数量 |
| 关系数 | 关系边数量 |
| 图谱密度 | `edge_count / concept_count`，用于粗略衡量连接程度 |
| 主题分布 | 按 wiki topic 或聚类社区统计页面/概念数量 |
| 高频概念 | 按出现次数排序 |
| 高连接概念 | 按图谱 degree 排序 |
| 低连接概念 | 连接较少、后续可补充资料的孤立概念 |
| 文档贡献 | 每份文档贡献的概念数和 chunk 数 |

#### 展示方式

- 首页卡片展示全局统计。
- 知识库详情页展示当前知识库统计。
- 图谱页侧边栏展示节点、边、密度和筛选后数量。
- 仪表盘和图谱侧边栏展示重点概念和低连接概念。

#### 验收标准

- 指标能随上传、删除、重新构建图谱而更新。
- 指标计算逻辑可追溯，不写死假数据。
- Demo 数据中至少展示文档数、概念数、关系数、文本块数。

### 6.13 分享功能

#### 目标

用户可以把自己整理好的笔记库、LLM Wiki 和知识图谱生成只读分享链接，发给同学、同事、答辩老师、社群成员或朋友查看。分享功能用于传播和展示知识成果，不做团队协作、成员管理、权限分级或评论。

#### 分享对象

| 分享对象 | MVP 展示内容 |
| --- | --- |
| 整个知识库 | 知识库标题、描述、统计指标、Wiki 索引、图谱入口 |
| LLM Wiki | `index.md`、概念页、主题页、来源列表 |
| 知识图谱 | 图谱画布、节点详情、关系详情、来源片段 |

#### 分享方式

- 用户在知识库详情页、LLM Wiki 页或图谱页点击“分享”。
- 系统生成不可猜测的 `share_token`。
- 分享链接格式为 `/share/:shareToken`。
- 拿到链接的人无需登录即可只读访问。
- 用户可以随时关闭分享链接。
- 用户可以设置分享有效期。
- 用户可以设置访问密码。
- 系统为分享链接生成二维码。
- 系统记录基础访问统计。
- 用户可以选择分享页主题样式。
- MVP 不做成员邀请、协作者列表、评论、编辑权限、按人授权。

#### 分享范围

MVP 推荐提供 3 个简单选项：

| 范围 | 说明 |
| --- | --- |
| `kb_overview` | 分享知识库概览、统计指标和入口 |
| `wiki_graph` | 分享 Wiki 页面和知识图谱 |
| `graph_only` | 只分享知识图谱和节点/关系详情 |

#### 分享页限制

- 分享页只读，不能上传、删除、重新编译、提问或修改资料。
- 默认不提供原文件下载。
- 引用片段只展示必要上下文，避免把整份资料变相公开。
- 分享页需要显示“内容来自分享者上传资料，AI 整理结果请回看来源”的提示。
- 涉及健康、法律、金融等场景时，分享页必须显示“仅供资料整理和学习参考，不构成专业建议”。

#### 分享增强配置

| 能力 | MVP 要求 |
| --- | --- |
| 主题定制 | 至少支持默认、学术、深色、简洁 4 种主题 |
| 二维码 | 后端或前端生成分享 URL 二维码，可在弹窗中展示 |
| 访问统计 | 记录访问次数、首次访问时间、最近访问时间；MVP 不做复杂用户画像 |
| 有效期 | 支持永久、7 天、30 天、自定义截止日期 |
| 密码访问 | 可选设置访问密码，密码需要哈希存储，不明文保存 |

#### 验收标准

- 用户可以为一个知识库生成分享链接。
- 访问分享链接无需登录，能看到只读 Wiki/图谱内容。
- 关闭分享后，原链接无法继续访问。
- 设置密码后，访问者必须输入正确密码才能查看。
- 设置有效期后，过期链接无法访问。
- 分享弹窗能展示二维码。
- 分享管理区能展示访问次数和最近访问时间。
- 分享页不能执行上传、删除、重建图谱、编辑 Wiki 等操作。
- 分享页中的节点、关系和引用来源与原知识库保持一致。

## 7. 页面详细规格

### 7.1 首页/仪表盘 `/`

#### 组件

- 顶部统计栏：
  - 知识库数。
  - 文档总数。
  - 概念总数。
  - 关系总数。
- 知识库卡片列表：
  - 名称。
  - 描述。
  - 文档数、概念数、关系数。
  - 最近更新时间。
  - 进入按钮。
- 最近动态：
  - 最近上传文档。
  - 最近完成处理任务。
- 创建知识库按钮。

#### 用户操作

- 创建知识库。
- 进入知识库详情。
- 删除知识库。

#### 空状态

没有知识库时展示：

```text
还没有知识库。创建一个主题，把分散资料变成可检索、可视化的知识资产。
```

### 7.2 知识库详情 `/kb/:kbId`

#### 组件

- 知识库标题和描述。
- 上传资料按钮。
- 文件列表。
- 处理进度区域。
- 当前知识库统计卡片。
- 快捷入口：查看图谱、开始问答、打开分享管理。

#### 文件列表字段

| 字段 | 说明 |
| --- | --- |
| 文件名 | 原始文件名 |
| 类型 | PDF/DOC/DOCX/MD/TXT/图片/音频 |
| 大小 | 格式化展示 |
| 状态 | 文档处理状态 |
| chunk 数 | 解析后文本块数 |
| 概念数 | 当前文档贡献概念数 |
| 上传时间 | 创建时间 |
| 操作 | 查看片段、重试、删除 |

#### 操作

- 上传文件。
- 删除文件。
- 对失败文件重试处理。
- 查看解析片段。
- 进入图谱。

### 7.3 LLM Wiki 页 `/kb/:kbId/wiki`

#### 布局

- 左侧：wiki 页面目录树，包含 `index.md`、entities、concepts、topics、methods、sources。
- 中间：Markdown 页面阅读区。
- 右侧：页面元数据、入链、出链、来源 chunk。
- 顶部：搜索、重新编译、link lint 按钮。

#### 页面目录

目录节点展示：

- 页面标题。
- 页面类型。
- 出链数量。
- 入链数量。
- 是否存在断链或无来源风险。

#### Markdown 阅读区

- 渲染 wiki 页面正文。
- `[[wikilink]]` 可点击跳转。
- 标准 Markdown link 也可点击跳转。
- 来源条目可展开原文片段。

#### 右侧详情

展示：

- page id、slug、type、confidence。
- aliases。
- source chunks。
- backlinks。
- outgoing links。
- link lint 结果。

#### 用户操作

- 搜索 wiki 页面。
- 点击链接跳转页面。
- 从 wiki 页面跳转到图谱并定位节点。
- 重新编译当前页面。
- 运行 link lint 并查看断链、孤立页。

#### 验收标准

- 能打开 `index.md`。
- 能打开至少一个概念页。
- 页面链接可点击并跳转。
- 入链、出链和来源 chunk 与数据库一致。

### 7.4 图谱页 `/kb/:kbId/graph`

#### 布局

- 左侧：知识库文件/页面导航，可折叠，使用 NoteLink 自己的目录树组件实现。
- 中间：全屏深色 WebGL 图谱画布，作为页面主体。
- 顶部：当前图谱模式、搜索框、全局/局部切换、重布局、分享按钮。
- 右侧：节点/关系详情与图谱显示设置，可折叠。
- 右下角：缩放、居中、重置视图、全屏按钮。
- 底部角落：节点数、边数、当前筛选状态、布局运行状态。

#### 筛选器

- 搜索概念。
- 概念类型多选。
- Wiki 页面类型多选。
- 关系类型多选。
- 最小置信度 slider。
- 显示 Top-N 节点。
- 是否隐藏孤立节点。
- 最小 degree。
- 标签密度。
- 边透明度。
- 节点大小缩放。
- 只显示当前节点一跳/两跳邻居。

#### 交互结果

- 点击节点：打开节点详情，图中高亮一阶邻居。
- 点击边：打开关系详情，高亮起点和终点。
- 搜索概念：高亮匹配节点并居中。
- 修改筛选：图谱实时更新。
- hover 节点：显示 tooltip，并临时增强邻居节点和边。
- 双击节点：进入局部图谱模式。
- 拖拽节点：临时固定节点位置。
- 点击空白画布：取消选中，回到全局弱高亮状态。
- 分享图谱：打开分享弹窗，可设置主题、密码、有效期并生成二维码。

#### Web 实现要求

- 图谱使用 Sigma.js + Graphology 实现，优先使用 WebGL 渲染。
- 布局使用 `graphology-layout-forceatlas2` 或同类 ForceAtlas2 实现。
- 图谱坐标可缓存到前端状态或后端字段，避免每次打开都完全随机。
- 500 个节点、2000 条边以内应基本流畅。
- 标签不允许全部常驻显示；必须根据 zoom、weight、hover、search 动态显示，避免遮挡。
- 分享页复用同一个图谱组件，但关闭编辑、重建、上传和删除入口。

### 7.5 问答页 `/kb/:kbId/qa`

#### 组件

- 问题输入框。
- 提交按钮。
- 回答卡片。
- 引用列表。
- 检索片段展开区。
- 历史问答列表。

#### 回答卡片

必须包含：

- 用户问题。
- AI 回答。
- 资料不足标识。
- 引用数量。
- 生成时间。

#### 引用列表

每条引用展示：

- 文件名。
- 页码/段落。
- 片段摘要。
- 相似度分数，MVP 可在调试模式展示。

### 7.6 创建知识库页 `/kb/new`

#### 组件

- 名称输入框。
- 描述输入框。
- 标签输入框，MVP 保存为逗号分隔文本。
- 颜色选择器。
- 创建按钮和取消按钮。

#### 验收标准

- 名称为空时不能提交。
- 创建成功后跳转知识库详情页。
- 创建失败时显示后端错误信息。

### 7.7 知识库设置页 `/kb/:kbId/settings`

#### MVP 内容

- 修改知识库名称、描述、标签和颜色。
- 删除知识库入口，必须二次确认。
- 显示知识库数据目录路径和占用统计。

### 7.8 全局设置页 `/settings`

#### MVP 内容

- 当前后端模型服务配置状态，只显示是否已配置，不显示 API Key。
- OCR/ASR 服务配置状态。
- PostgreSQL、Redis、Hermes Agent 连接状态。
- 数据存储说明。

#### 后续内容

- 模型供应商切换。
- embedding 模型选择。
- 抽取模型选择。

### 7.9 分享页与分享管理

#### 分享管理弹窗

- 可在知识库详情页、Wiki 页和图谱页打开。
- 显示已有分享链接列表：范围、主题、状态、有效期、访问次数、最近访问时间。
- 支持创建分享链接、更新主题、更新有效期、设置或清除密码、关闭分享、删除分享记录。
- 创建或更新后展示分享 URL 和二维码。

#### 分享密码页 `/share/:shareToken/password`

- 显示分享标题和密码输入框。
- 密码错误时显示错误提示。
- 密码正确后写入 HttpOnly `share_access` Cookie 并跳转公开分享页。
- 链接过期或关闭时展示独立错误状态。

#### 公开分享页 `/share/:shareToken`

- 只读展示知识库概览、Wiki 索引和图谱入口。
- 如果分享范围为 `graph_only`，默认进入图谱画布，并隐藏 Wiki 正文编辑入口。
- 匿名访问者可以缩放、拖拽、搜索和点击节点查看详情，但不能上传、删除、重新编译、提问或编辑 Wiki。
- 主题样式由分享配置控制，至少支持默认、学术、深色、简洁。

## 8. 数据模型

### 8.1 数据库选择

MVP 确定：

- PostgreSQL：保存结构化业务数据。
- PostgreSQL + pgvector：保存云端 embedding 生成后的向量数据，用于语义检索。
- 文件系统：保存上传原文件。

后续正式版可扩展到：

- 对象存储。
- 读写分离、备份恢复、连接池和监控。

不规划本地模型部署路线；embedding、OCR、ASR 和大模型生成统一使用云端模型服务。

#### 图谱数据架构结论

MVP 不使用 Neo4j。原因是 NoteLink 的核心图谱来自 LLM Wiki 的页面互链和概念关系，规模在个人知识库范围内，PostgreSQL 的关系表已经足够表达和查询；真正决定 Web 端图谱效果的是前端 WebGL 渲染、ForceAtlas2 布局、标签策略和交互体验，而不是图数据库本身。

最终采用：

- PostgreSQL 保存业务表、wiki pages、wiki links、concepts、relations。
- pgvector 保存云端 embedding 结果并执行语义检索。
- pgvector 是服务端 PostgreSQL 扩展，不是 Chroma/FAISS 这类本地向量库；MVP 不部署本地 embedding 模型，也不使用独立本地向量数据库。
- 数据库初始化必须启用 `CREATE EXTENSION IF NOT EXISTS vector;`。
- `graph_layouts` 和 `graph_layout_nodes` 保存图谱布局快照和节点坐标。
- 后端 API 输出 Sigma.js/Graphology 可直接消费的 nodes/edges JSON。
- 前端负责 WebGL 渲染、交互高亮、局部图谱、搜索聚焦和布局微调。

### 8.2 核心表

#### users

```sql
CREATE TABLE users (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  username TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  last_login_at TEXT
);
```

#### auth_sessions

```sql
CREATE TABLE auth_sessions (
  id TEXT PRIMARY KEY,
  user_id TEXT NOT NULL,
  access_token_jti TEXT,
  user_agent TEXT,
  ip_address TEXT,
  expires_at TEXT NOT NULL,
  revoked_at TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  FOREIGN KEY (user_id) REFERENCES users(id)
);
```

#### knowledge_bases

```sql
CREATE TABLE knowledge_bases (
  id TEXT PRIMARY KEY,
  user_id TEXT NOT NULL,
  title TEXT NOT NULL,
  description TEXT,
  tags TEXT,
  color TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  FOREIGN KEY (user_id) REFERENCES users(id)
);
```

#### documents

```sql
CREATE TABLE documents (
  id TEXT PRIMARY KEY,
  knowledge_base_id TEXT NOT NULL,
  filename TEXT NOT NULL,
  original_filename TEXT NOT NULL,
  file_ext TEXT NOT NULL,
  mime_type TEXT,
  source_type TEXT NOT NULL,
  size_bytes INTEGER NOT NULL,
  duration_seconds REAL,
  storage_path TEXT NOT NULL,
  metadata_path TEXT,
  status TEXT NOT NULL,
  error_message TEXT,
  page_count INTEGER,
  chunk_count INTEGER NOT NULL DEFAULT 0,
  concept_count INTEGER NOT NULL DEFAULT 0,
  relation_count INTEGER NOT NULL DEFAULT 0,
  content_hash TEXT,
  source_sha256 TEXT,
  ingested_at TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  FOREIGN KEY (knowledge_base_id) REFERENCES knowledge_bases(id)
);
```

#### chunks

```sql
CREATE TABLE chunks (
  id TEXT PRIMARY KEY,
  knowledge_base_id TEXT NOT NULL,
  document_id TEXT NOT NULL,
  chunk_index INTEGER NOT NULL,
  text TEXT NOT NULL,
  page_start INTEGER,
  page_end INTEGER,
  paragraph_start INTEGER,
  paragraph_end INTEGER,
  section_path TEXT,
  source_type TEXT,
  ocr_confidence REAL,
  time_start REAL,
  time_end REAL,
  bbox TEXT,
  char_start INTEGER,
  char_end INTEGER,
  token_count INTEGER,
  content_hash TEXT NOT NULL,
  embedding_id TEXT,
  embedding_model TEXT,
  embedded_at TEXT,
  created_at TEXT NOT NULL,
  FOREIGN KEY (knowledge_base_id) REFERENCES knowledge_bases(id),
  FOREIGN KEY (document_id) REFERENCES documents(id)
);
```

#### chunk_embeddings

```sql
CREATE TABLE chunk_embeddings (
  id TEXT PRIMARY KEY,
  knowledge_base_id TEXT NOT NULL,
  source_chunk_id TEXT,
  content_hash TEXT NOT NULL,
  embedding_model TEXT NOT NULL,
  embedding_version TEXT NOT NULL DEFAULT 'v1',
  dimensions INTEGER NOT NULL DEFAULT 4096,
  embedding vector(4096),
  created_at TEXT NOT NULL,
  FOREIGN KEY (knowledge_base_id) REFERENCES knowledge_bases(id)
);
```

说明：

- `embedding` 使用 pgvector 类型，MVP 固定为 `vector(4096)`，对应 SiliconFlow `Qwen/Qwen3-Embedding-8B` 与 `EMBEDDING_DIMENSIONS=4096`。
- `content_hash + embedding_model + embedding_version` 必须建立唯一约束，用于相同文本复用 embedding。
- `chunk_embeddings` 是独立 embedding cache，不依赖某个 chunk 的生命周期。`source_chunk_id` 仅用于调试记录首次来源，不设外键。
- 后续相同 `content_hash` 的 chunk 通过 `chunks.embedding_id` 指向已有 embedding，不重复生成向量。
- 删除文档时只删除无任何 chunk 引用的 embedding，避免其他文档复用的向量被误删。
- 如果模型或维度后续变化，需要新增 embedding 版本或新表，不直接覆盖旧向量。
- MVP 严禁 embedding 自动 fallback 或轮询。`embedding.qwen3_8b_4096` 是唯一生产向量空间；如果该模型不可用，文档处理任务必须失败并提示重试，而不是切到其他 embedding 模型。
- 若后续更换为不同维度的 embedding 模型，必须新增物理表或向量列，例如 `chunk_embeddings_v2` / `chunks.embedding_v2_id`，并新增对应 HNSW 索引；只改 `embedding_version` 不能解决 pgvector 固定维度问题。

#### concepts

```sql
CREATE TABLE concepts (
  id TEXT PRIMARY KEY,
  knowledge_base_id TEXT NOT NULL,
  canonical_name TEXT NOT NULL,
  display_name TEXT NOT NULL,
  type TEXT NOT NULL,
  summary TEXT,
  frequency INTEGER NOT NULL DEFAULT 1,
  source_document_count INTEGER NOT NULL DEFAULT 1,
  degree INTEGER NOT NULL DEFAULT 0,
  weight REAL NOT NULL DEFAULT 0,
  aliases TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  FOREIGN KEY (knowledge_base_id) REFERENCES knowledge_bases(id)
);
```

#### concept_sources

```sql
CREATE TABLE concept_sources (
  id TEXT PRIMARY KEY,
  concept_id TEXT NOT NULL,
  chunk_id TEXT NOT NULL,
  mention_text TEXT,
  confidence REAL,
  created_at TEXT NOT NULL,
  FOREIGN KEY (concept_id) REFERENCES concepts(id),
  FOREIGN KEY (chunk_id) REFERENCES chunks(id)
);
```

#### wiki_pages

```sql
CREATE TABLE wiki_pages (
  id TEXT PRIMARY KEY,
  knowledge_base_id TEXT NOT NULL,
  concept_id TEXT,
  title TEXT NOT NULL,
  slug TEXT NOT NULL,
  page_type TEXT NOT NULL,
  relative_path TEXT NOT NULL,
  markdown TEXT NOT NULL,
  frontmatter_json TEXT,
  aliases TEXT,
  source_chunk_ids TEXT NOT NULL,
  confidence REAL NOT NULL DEFAULT 0,
  confidence_level TEXT NOT NULL DEFAULT 'medium',
  contested INTEGER NOT NULL DEFAULT 0,
  contradictions TEXT,
  in_link_count INTEGER NOT NULL DEFAULT 0,
  out_link_count INTEGER NOT NULL DEFAULT 0,
  lint_status TEXT NOT NULL DEFAULT 'unchecked',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  FOREIGN KEY (knowledge_base_id) REFERENCES knowledge_bases(id),
  FOREIGN KEY (concept_id) REFERENCES concepts(id)
);
```

#### wiki_links

```sql
CREATE TABLE wiki_links (
  id TEXT PRIMARY KEY,
  knowledge_base_id TEXT NOT NULL,
  source_page_id TEXT NOT NULL,
  target_page_id TEXT,
  target_slug TEXT NOT NULL,
  anchor_text TEXT NOT NULL,
  link_type TEXT NOT NULL,
  markdown_link TEXT NOT NULL,
  wikilink TEXT NOT NULL,
  paragraph_hash TEXT NOT NULL,
  canonical_key TEXT NOT NULL,
  source_chunk_ids TEXT NOT NULL,
  confidence REAL NOT NULL DEFAULT 0,
  is_broken INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  FOREIGN KEY (knowledge_base_id) REFERENCES knowledge_bases(id),
  FOREIGN KEY (source_page_id) REFERENCES wiki_pages(id),
  FOREIGN KEY (target_page_id) REFERENCES wiki_pages(id)
);
```

#### relations

```sql
CREATE TABLE relations (
  id TEXT PRIMARY KEY,
  knowledge_base_id TEXT NOT NULL,
  wiki_link_id TEXT,
  source_concept_id TEXT NOT NULL,
  target_concept_id TEXT NOT NULL,
  relation_type TEXT NOT NULL,
  description TEXT,
  evidence_chunk_id TEXT NOT NULL,
  confidence REAL NOT NULL,
  weight REAL NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  FOREIGN KEY (knowledge_base_id) REFERENCES knowledge_bases(id),
  FOREIGN KEY (wiki_link_id) REFERENCES wiki_links(id),
  FOREIGN KEY (source_concept_id) REFERENCES concepts(id),
  FOREIGN KEY (target_concept_id) REFERENCES concepts(id),
  FOREIGN KEY (evidence_chunk_id) REFERENCES chunks(id)
);
```

#### graph_layouts

```sql
CREATE TABLE graph_layouts (
  id TEXT PRIMARY KEY,
  knowledge_base_id TEXT NOT NULL,
  layout_scope TEXT NOT NULL DEFAULT 'global',
  algorithm TEXT NOT NULL DEFAULT 'forceatlas2',
  version INTEGER NOT NULL DEFAULT 1,
  settings_json TEXT,
  node_count INTEGER NOT NULL DEFAULT 0,
  edge_count INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'ready',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  FOREIGN KEY (knowledge_base_id) REFERENCES knowledge_bases(id)
);
```

#### graph_layout_nodes

```sql
CREATE TABLE graph_layout_nodes (
  id TEXT PRIMARY KEY,
  layout_id TEXT NOT NULL,
  node_id TEXT NOT NULL,
  node_kind TEXT NOT NULL,
  x REAL NOT NULL,
  y REAL NOT NULL,
  cluster_id TEXT,
  pinned INTEGER NOT NULL DEFAULT 0,
  degree INTEGER NOT NULL DEFAULT 0,
  weight REAL NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  FOREIGN KEY (layout_id) REFERENCES graph_layouts(id)
);
```

#### qa_logs

```sql
CREATE TABLE qa_logs (
  id TEXT PRIMARY KEY,
  knowledge_base_id TEXT NOT NULL,
  question TEXT NOT NULL,
  answer TEXT NOT NULL,
  cited_chunk_ids TEXT NOT NULL,
  retrieved_chunk_ids TEXT,
  insufficient INTEGER NOT NULL DEFAULT 0,
  model_name TEXT,
  latency_ms INTEGER,
  created_at TEXT NOT NULL,
  FOREIGN KEY (knowledge_base_id) REFERENCES knowledge_bases(id)
);
```

#### share_links

```sql
CREATE TABLE share_links (
  id TEXT PRIMARY KEY,
  knowledge_base_id TEXT NOT NULL,
  share_token TEXT NOT NULL UNIQUE,
  share_scope TEXT NOT NULL,
  title TEXT,
  theme TEXT NOT NULL DEFAULT 'default',
  password_hash TEXT,
  expires_at TEXT,
  status TEXT NOT NULL DEFAULT 'active',
  view_count INTEGER NOT NULL DEFAULT 0,
  first_viewed_at TEXT,
  last_viewed_at TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  disabled_at TEXT,
  FOREIGN KEY (knowledge_base_id) REFERENCES knowledge_bases(id)
);
```

#### agent_runs

```sql
CREATE TABLE agent_runs (
  id TEXT PRIMARY KEY,
  knowledge_base_id TEXT NOT NULL,
  user_id TEXT NOT NULL,
  task_id TEXT,
  agent_name TEXT NOT NULL,
  hermes_session_id TEXT,
  hermes_skill TEXT,
  hermes_model TEXT,
  toolset_profile TEXT,
  status TEXT NOT NULL,
  input_json TEXT,
  output_json TEXT,
  started_at TEXT,
  finished_at TEXT,
  created_at TEXT NOT NULL,
  FOREIGN KEY (knowledge_base_id) REFERENCES knowledge_bases(id),
  FOREIGN KEY (user_id) REFERENCES users(id)
);
```

#### agent_steps

```sql
CREATE TABLE agent_steps (
  id TEXT PRIMARY KEY,
  run_id TEXT NOT NULL,
  step_name TEXT NOT NULL,
  status TEXT NOT NULL,
  input_json TEXT,
  output_json TEXT,
  tool_calls_json TEXT,
  hermes_event_json TEXT,
  error_message TEXT,
  created_at TEXT NOT NULL,
  finished_at TEXT,
  FOREIGN KEY (run_id) REFERENCES agent_runs(id)
);
```

#### processing_tasks

```sql
CREATE TABLE processing_tasks (
  id TEXT PRIMARY KEY,
  knowledge_base_id TEXT NOT NULL,
  user_id TEXT NOT NULL,
  document_id TEXT,
  celery_task_id TEXT,
  idempotency_key TEXT,
  task_type TEXT NOT NULL,
  status TEXT NOT NULL,
  progress INTEGER NOT NULL DEFAULT 0,
  retry_count INTEGER NOT NULL DEFAULT 0,
  message TEXT,
  error_message TEXT,
  started_at TEXT,
  finished_at TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  FOREIGN KEY (knowledge_base_id) REFERENCES knowledge_bases(id),
  FOREIGN KEY (user_id) REFERENCES users(id),
  FOREIGN KEY (document_id) REFERENCES documents(id)
);
```

#### cleanup_jobs

用于知识库或文档硬删除后的文件系统补偿清理，不依赖已删除的 `knowledge_bases` 外键。

```sql
CREATE TABLE cleanup_jobs (
  id TEXT PRIMARY KEY,
  user_id TEXT NOT NULL,
  knowledge_base_id TEXT,
  document_id TEXT,
  job_type TEXT NOT NULL,
  target_paths_json TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending',
  retry_count INTEGER NOT NULL DEFAULT 0,
  error_message TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  finished_at TEXT,
  FOREIGN KEY (user_id) REFERENCES users(id)
);
```

### 8.3 建议索引

```sql
CREATE INDEX idx_documents_kb ON documents(knowledge_base_id);
CREATE INDEX idx_documents_status ON documents(status);
CREATE INDEX idx_auth_sessions_user ON auth_sessions(user_id);
CREATE INDEX idx_chunks_kb ON chunks(knowledge_base_id);
CREATE INDEX idx_chunks_doc ON chunks(document_id);
CREATE INDEX idx_chunk_embeddings_source_chunk ON chunk_embeddings(source_chunk_id);
CREATE INDEX idx_chunk_embeddings_kb ON chunk_embeddings(knowledge_base_id);
CREATE UNIQUE INDEX idx_chunk_embeddings_unique_text ON chunk_embeddings(knowledge_base_id, content_hash, embedding_model, embedding_version);
CREATE INDEX idx_chunk_embeddings_vector ON chunk_embeddings USING hnsw (embedding vector_cosine_ops);
CREATE INDEX idx_concepts_kb ON concepts(knowledge_base_id);
CREATE INDEX idx_concepts_name ON concepts(knowledge_base_id, canonical_name);
CREATE INDEX idx_wiki_pages_kb ON wiki_pages(knowledge_base_id);
CREATE INDEX idx_wiki_pages_slug ON wiki_pages(knowledge_base_id, slug);
CREATE INDEX idx_wiki_links_kb ON wiki_links(knowledge_base_id);
CREATE INDEX idx_wiki_links_source ON wiki_links(source_page_id);
CREATE INDEX idx_wiki_links_target ON wiki_links(target_page_id);
CREATE UNIQUE INDEX idx_wiki_links_canonical ON wiki_links(knowledge_base_id, canonical_key);
CREATE INDEX idx_relations_kb ON relations(knowledge_base_id);
CREATE INDEX idx_relations_source ON relations(source_concept_id);
CREATE INDEX idx_relations_target ON relations(target_concept_id);
CREATE INDEX idx_graph_layouts_kb ON graph_layouts(knowledge_base_id);
CREATE INDEX idx_graph_layout_nodes_layout ON graph_layout_nodes(layout_id);
CREATE INDEX idx_graph_layout_nodes_node ON graph_layout_nodes(node_id);
CREATE INDEX idx_qa_logs_kb ON qa_logs(knowledge_base_id);
CREATE INDEX idx_share_links_kb ON share_links(knowledge_base_id);
CREATE INDEX idx_share_links_token ON share_links(share_token);
CREATE INDEX idx_agent_runs_kb ON agent_runs(knowledge_base_id);
CREATE INDEX idx_agent_runs_user ON agent_runs(user_id);
CREATE INDEX idx_agent_steps_run ON agent_steps(run_id);
CREATE INDEX idx_cleanup_jobs_user ON cleanup_jobs(user_id);
CREATE INDEX idx_cleanup_jobs_status ON cleanup_jobs(status);
```

## 9. API 详细规格

### 9.1 通用约定

#### Base URL

```text
/api
```

#### 通用响应

成功：

```json
{
  "data": {},
  "request_id": "req_xxx"
}
```

失败：

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "知识库名称不能为空",
    "details": {}
  },
  "request_id": "req_xxx"
}
```

#### 常见错误码

| code | HTTP | 说明 |
| --- | --- | --- |
| `VALIDATION_ERROR` | 400 | 参数校验失败 |
| `UNAUTHORIZED` | 401 | 未登录或登录态失效 |
| `FORBIDDEN` | 403 | 当前用户无权访问该资源 |
| `NOT_FOUND` | 404 | 资源不存在 |
| `UNSUPPORTED_FILE_TYPE` | 400 | 文件类型不支持 |
| `FILE_TOO_LARGE` | 400 | 文件过大 |
| `PROCESSING_FAILED` | 500 | 后台处理失败 |
| `MODEL_ERROR` | 502 | 模型服务调用失败 |
| `RATE_LIMITED` | 429 | 请求过于频繁 |
| `SHARE_NONCE_INVALID` | 403 | 分享密码校验凭证无效或已过期 |
| `PASSWORD_REQUIRED` | 403 | 分享链接需要密码验证 |
| `SHARE_EXPIRED` | 410 | 分享链接已过期 |
| `SHARE_DISABLED` | 410 | 分享链接已关闭 |

#### 私有资源鉴权规则

除 `/api/auth/*` 和 `/api/share/{share_token}*` 外，所有 API 必须要求登录。任何带 `kb_id`、`document_id`、`page_id`、`concept_id`、`relation_id`、`share_id`、`task_id` 的接口，都必须反查所属 `knowledge_base_id`，并校验该知识库的 `user_id` 等于当前登录用户。鉴权失败返回 `FORBIDDEN`，不要用“资源不存在”掩盖实现错误。

### 9.2 认证 API

#### 注册

```http
POST /api/auth/register
```

请求：

```json
{
  "username": "notelink_user",
  "name": "用户昵称",
  "password": "password123"
}
```

响应：

```json
{
  "data": {
    "id": "user_001",
    "username": "notelink_user",
    "name": "用户昵称"
  }
}
```

#### 登录

```http
POST /api/auth/login
```

请求：

```json
{
  "username": "notelink_user",
  "password": "password123"
}
```

响应：

```json
{
  "data": {
    "user": {
      "id": "user_001",
      "username": "notelink_user",
      "name": "用户昵称"
    }
  }
}
```

说明：登录成功后，后端通过 `Set-Cookie` 写入 HttpOnly access cookie；前端不读取 token 字符串。

Cookie 安全策略：

- Cookie 名称建议 `notelink_access`。
- 属性：`HttpOnly; SameSite=Lax; Path=/; Max-Age=1800`。
- 生产环境必须启用 `Secure`。
- 所有 `POST/PATCH/DELETE` 私有 API 必须校验 CSRF token：后端下发非 HttpOnly `csrf_token` Cookie，前端在 `X-CSRF-Token` 请求头回传。
- `/api/share/{token}` 匿名只读 GET 不需要 CSRF；分享密码校验写入 `share_access` Cookie 时也使用 `SameSite=Lax`，生产环境启用 `Secure`。

#### 获取当前用户

```http
GET /api/auth/me
```

#### 退出登录

```http
POST /api/auth/logout
```

### 9.3 知识库 API

#### 创建知识库

```http
POST /api/kb
```

请求：

```json
{
  "title": "考研专业课复习",
  "description": "专业课教材、真题和笔记",
  "tags": ["考研", "专业课"],
  "color": "#2563eb"
}
```

响应：

```json
{
  "data": {
    "id": "kb_001",
    "title": "考研专业课复习",
    "description": "专业课教材、真题和笔记",
    "tags": ["考研", "专业课"],
    "stats": {
      "document_count": 0,
      "chunk_count": 0,
      "concept_count": 0,
      "wiki_page_count": 0,
      "wiki_link_count": 0,
      "relation_count": 0
    }
  }
}
```

#### 获取知识库列表

```http
GET /api/kb
```

响应：

```json
{
  "data": [
    {
      "id": "kb_001",
      "title": "考研专业课复习",
      "description": "专业课教材、真题和笔记",
      "updated_at": "2026-05-13T12:00:00+08:00",
      "stats": {
        "document_count": 4,
        "chunk_count": 182,
        "concept_count": 96,
        "wiki_page_count": 42,
        "wiki_link_count": 118,
        "relation_count": 138
      }
    }
  ]
}
```

#### 获取知识库详情

```http
GET /api/kb/{kb_id}
```

#### 更新知识库

```http
PATCH /api/kb/{kb_id}
```

#### 删除知识库

```http
DELETE /api/kb/{kb_id}
```

### 9.4 文档 API

#### 上传文档

```http
POST /api/kb/{kb_id}/documents
Content-Type: multipart/form-data
```

字段：

- `files`: 文件数组。

响应：

```json
{
  "data": {
    "documents": [
      {
        "id": "doc_001",
        "filename": "项目方案.docx",
        "status": "uploaded",
        "size_bytes": 102400,
        "task_id": "task_001"
      }
    ]
  }
}
```

#### 获取文档列表

```http
GET /api/kb/{kb_id}/documents
```

#### 获取文档详情

```http
GET /api/documents/{document_id}
```

#### 删除文档

```http
DELETE /api/documents/{document_id}
```

#### 重试处理文档

```http
POST /api/documents/{document_id}/retry
```

### 9.5 Chunk API

#### 获取文档文本块

```http
GET /api/documents/{document_id}/chunks?page=1&page_size=20
```

响应：

```json
{
  "data": {
    "items": [
      {
        "id": "chk_001",
        "chunk_index": 0,
        "text": "项目目标是让用户把分散资料导入系统后...",
        "page_start": 1,
        "page_end": 1,
        "section_path": "1. 产品目标与边界",
        "source_type": "pdf_text",
        "time_start": null,
        "time_end": null,
        "ocr_confidence": null
      }
    ],
    "total": 182
  }
}
```

#### 获取单个 Chunk

```http
GET /api/chunks/{chunk_id}
```

### 9.6 LLM Wiki API

#### 编译或重建 Wiki

```http
POST /api/kb/{kb_id}/wiki/compile
```

请求：

```json
{
  "mode": "incremental",
  "repair_links": true
}
```

响应：

```json
{
  "data": {
    "task_id": "task_wiki_001",
    "status": "queued"
  }
}
```

#### 获取 Wiki 索引

```http
GET /api/kb/{kb_id}/wiki
```

响应：

```json
{
  "data": {
    "root_path": "data/kbs/kb_001",
    "pages": [
      {
        "id": "wiki_page_001",
        "title": "RAG",
        "slug": "rag",
        "page_type": "concept",
        "relative_path": "concepts/rag.md",
        "in_link_count": 3,
        "out_link_count": 5,
        "lint_status": "ok"
      }
    ]
  }
}
```

#### 获取 Wiki 页面

```http
GET /api/wiki/pages/{page_id}
```

响应：

```json
{
  "data": {
    "id": "wiki_page_001",
    "title": "RAG",
    "slug": "rag",
    "page_type": "concept",
    "markdown": "# RAG\n\n## 简述\n...",
    "frontmatter": {
      "aliases": ["检索增强生成"],
      "source_chunk_ids": ["chk_001", "chk_014"]
    },
    "incoming_links": [],
    "outgoing_links": [],
    "sources": []
  }
}
```

#### 运行 Link Lint

```http
POST /api/kb/{kb_id}/wiki/lint
```

响应：

```json
{
  "data": {
    "broken_links": 0,
    "orphan_pages": 2,
    "pages_without_sources": 0,
    "duplicate_slugs": 0
  }
}
```

### 9.7 图谱 API

#### 构建或刷新图谱

```http
POST /api/kb/{kb_id}/graph/build
```

响应：

```json
{
  "data": {
    "task_id": "task_graph_001",
    "status": "queued"
  }
}
```

#### 获取图谱

```http
GET /api/kb/{kb_id}/graph?mode=global&q=RAG&limit_nodes=500&limit_edges=2000&min_confidence=0.45
```

响应：

```json
{
  "data": {
    "layout": {
      "layout_id": "layout_001",
      "algorithm": "forceatlas2",
      "version": 3,
      "scope": "global"
    },
    "focused_node_id": "concept_001",
    "nodes": [
      {
        "id": "concept_001",
        "wiki_page_id": "wiki_page_001",
        "label": "RAG",
        "type": "method",
        "summary": "检索增强生成，用于基于资料片段生成回答。",
        "frequency": 6,
        "degree": 8,
        "weight": 0.82,
        "x": 128.4,
        "y": -42.7,
        "pinned": false,
        "cluster_id": "cluster_retrieval",
        "label_priority": 0.91
      }
    ],
    "edges": [
      {
        "id": "rel_001",
        "wiki_link_id": "wiki_link_001",
        "source": "concept_001",
        "target": "concept_002",
        "type": "applies_to",
        "label": "应用于",
        "confidence": 0.78,
        "weight": 2
      }
    ],
    "stats": {
      "node_count": 96,
      "edge_count": 138,
      "is_sampled": false,
      "query": "RAG"
    }
  }
}
```

局部图谱示例：

```http
GET /api/kb/{kb_id}/graph?mode=local&center_node_id=concept_001&depth=1&limit_nodes=120&limit_edges=500
```

#### 获取概念详情

```http
GET /api/concepts/{concept_id}
```

响应：

```json
{
  "data": {
    "id": "concept_001",
    "display_name": "RAG",
    "type": "method",
    "summary": "检索增强生成，用于基于资料片段生成回答。",
    "frequency": 6,
    "aliases": ["检索增强生成"],
    "sources": [
      {
        "chunk_id": "chk_001",
        "filename": "项目方案.docx",
        "page_start": 3,
        "snippet": "RAG问答流程包括问题向量化、检索Top-K片段..."
      }
    ],
    "neighbors": [
      {
        "concept_id": "concept_002",
        "display_name": "向量检索",
        "relation_type": "prerequisite"
      }
    ]
  }
}
```

#### 获取关系详情

```http
GET /api/relations/{relation_id}
```

### 9.8 问答 API

#### 发起资料问答

```http
POST /api/kb/{kb_id}/qa
```

请求：

```json
{
  "question": "本项目为什么需要知识图谱？",
  "top_k": 8
}
```

响应：

```json
{
  "data": {
    "id": "qa_001",
    "question": "本项目为什么需要知识图谱？",
    "answer": "本项目使用知识图谱来展示资料中的概念及其关系...",
    "insufficient": false,
    "citations": [
      {
        "chunk_id": "chk_012",
        "filename": "项目方案.docx",
        "page_start": 4,
        "page_end": 4,
        "time_start": null,
        "time_end": null,
        "section_path": "知识图谱生成流程",
        "snippet": "每个chunk输入大模型，要求输出JSON：concepts与relations..."
      }
    ],
    "wiki_references": [
      {
        "page_id": "wiki_page_001",
        "title": "知识图谱",
        "slug": "knowledge-graph",
        "excerpt": "知识图谱用于展示资料中的概念及关系结构。"
      }
    ]
  }
}
```

#### 获取问答历史

```http
GET /api/kb/{kb_id}/qa?page=1&page_size=20
```

### 9.9 统计 API

#### 获取知识库统计

```http
GET /api/kb/{kb_id}/metrics
```

响应：

```json
{
  "data": {
    "document_count": 4,
    "chunk_count": 182,
    "concept_count": 96,
    "wiki_page_count": 42,
    "wiki_link_count": 118,
    "relation_count": 138,
    "graph_density": 1.44,
    "topic_distribution": [
      {
        "topic": "检索与问答",
        "count": 12
      }
    ],
    "top_concepts": [
      {
        "concept_id": "concept_001",
        "display_name": "RAG",
        "weight": 0.82
      }
    ],
    "document_contributions": [
      {
        "document_id": "doc_001",
        "filename": "项目方案.docx",
        "chunk_count": 52,
        "concept_count": 31
      }
    ]
  }
}
```

### 9.10 分享 API

#### 创建分享链接

```http
POST /api/kb/{kb_id}/share
```

请求：

```json
{
  "share_scope": "wiki_graph",
  "title": "NoteLink 大创项目知识图谱",
  "theme": "academic",
  "expires_at": "2026-06-13T23:59:59+08:00",
  "password": "optional-password"
}
```

响应：

```json
{
  "data": {
    "id": "share_001",
    "share_token": "sh_xxx",
    "share_url": "/share/sh_xxx",
    "qr_code_url": "/api/share/sh_xxx/qrcode",
    "status": "active",
    "theme": "academic",
    "expires_at": "2026-06-13T23:59:59+08:00"
  }
}
```

#### 获取分享内容

```http
GET /api/share/{share_token}
```

说明：

- 无密码分享直接返回只读内容。
- 有密码分享未验证时返回 `PASSWORD_REQUIRED`，前端跳转 `/share/{shareToken}/password`。
- 密码验证成功后，后端写入短期 HttpOnly `share_access` Cookie，后续 `GET /api/share/{share_token}` 通过该 Cookie 判断已授权。
- 过期或关闭的分享返回 `SHARE_EXPIRED` 或 `SHARE_DISABLED`。

响应结构：

```json
{
  "data": {
    "share": {
      "id": "share_001",
      "share_scope": "wiki_graph",
      "title": "NoteLink 大创项目知识图谱",
      "theme": "academic",
      "expires_at": "2026-06-13T23:59:59+08:00"
    },
    "knowledge_base": {
      "id": "kb_001",
      "title": "NoteLink 大创项目资料",
      "description": "只读分享知识库",
      "stats": {
        "document_count": 5,
        "wiki_page_count": 28,
        "relation_count": 46
      }
    },
    "wiki_index": {
      "root_path": "data/kbs/kb_001",
      "pages": [
        {
          "id": "wiki_page_001",
          "title": "RAG",
          "slug": "rag",
          "page_type": "concept",
          "relative_path": "concepts/rag.md"
        }
      ]
    },
    "graph": {
      "layout": {
        "layout_id": "layout_001",
        "algorithm": "forceatlas2",
        "version": 3,
        "scope": "share"
      },
      "nodes": [],
      "edges": [],
      "stats": {
        "node_count": 96,
        "edge_count": 138,
        "is_sampled": false
      }
    }
  }
}
```

公开分享页不得调用私有 `/api/kb/{kb_id}/*` 接口。所有匿名可见数据必须通过 `/api/share/{share_token}` 返回，或通过后续同前缀的 share-scoped 只读接口扩展。

#### 获取分享图谱

```http
GET /api/share/{share_token}/graph?mode=global&q=RAG&limit_nodes=500&limit_edges=2000&min_confidence=0.45
```

说明：

- 该接口只返回分享范围允许访问的只读图谱数据。
- 参数与私有 `GET /api/kb/{kb_id}/graph` 保持一致：`q`、`mode`、`center_node_id`、`depth`、`limit_nodes`、`limit_edges`、`min_confidence`、`min_degree`。
- 如果 `q` 命中默认 Top-N 之外的节点，后端同样必须补回命中节点、一跳邻居和相关边，并返回 `focused_node_id`。
- 有密码分享必须先通过 `share_access` Cookie 验证。

#### 校验分享密码

```http
POST /api/share/{share_token}/verify-password
```

请求：

```json
{
  "password": "optional-password"
}
```

响应：

```json
{
  "data": {
    "verified": true,
    "expires_in": 86400
  }
}
```

说明：校验成功后通过 `Set-Cookie` 写入只对该 share token 有效的 HttpOnly Cookie，不返回明文 token。

安全要求：

- 该匿名 POST 接口不使用普通登录 CSRF token，但必须使用分享页首屏下发的一次性 `share_nonce` 或等价机制，避免跨站表单直接爆破。
- 同一 `share_token + ip_hash` 连续 5 次密码失败后锁定 15 分钟，返回 `RATE_LIMITED`。
- 同一 `share_token` 全局每小时失败次数超过 100 次时锁定 15 分钟，防止换 IP 爆破。
- 密码校验失败不区分“分享不存在、密码错误、已锁定”的详细原因，避免枚举。
- 失败次数、锁定时间和最近失败时间需要记录到 share 访问统计或独立 rate-limit 存储中。

#### 获取知识库分享列表

```http
GET /api/kb/{kb_id}/share
```

#### 更新分享配置

```http
PATCH /api/kb/{kb_id}/share/{share_id}
```

请求：

```json
{
  "theme": "dark",
  "expires_at": "2026-06-30T23:59:59+08:00",
  "password": "new-optional-password"
}
```

#### 获取分享二维码

```http
GET /api/share/{share_token}/qrcode
```

#### 获取分享统计

```http
GET /api/kb/{kb_id}/share/{share_id}/stats
```

响应：

```json
{
  "data": {
    "view_count": 128,
    "first_viewed_at": "2026-05-14T09:00:00+08:00",
    "last_viewed_at": "2026-05-15T21:30:00+08:00"
  }
}
```

#### 关闭分享

```http
POST /api/kb/{kb_id}/share/{share_id}/disable
```

#### 删除分享记录

```http
DELETE /api/kb/{kb_id}/share/{share_id}
```

### 9.11 任务 API

#### 获取任务状态

```http
GET /api/tasks/{task_id}
```

响应：

```json
{
  "data": {
    "id": "task_001",
    "task_type": "document_pipeline",
    "status": "running",
    "progress": 65,
    "message": "正在编译 LLM Wiki 并构建页面链接",
    "error_message": null
  }
}
```

## 10. 后端处理流程

### 10.1 文档处理主流程

```text
上传文件
  -> 创建 document 记录
  -> 保存原始文件
  -> 判断资料类型
  -> 文本型 PDF/DOCX/MD/TXT 直接解析
  -> 老式 DOC 先用 LibreOffice headless 转为 DOCX 或纯文本，再进入文本解析
  -> 扫描版 PDF/图片执行 OCR
  -> 音频执行 ASR 转写
  -> 切分 chunks
  -> 写入 chunks 表
  -> 生成 embeddings
  -> 写入 PostgreSQL + pgvector
  -> 抽取 concept candidates
  -> 归一化概念
  -> 编译 LLM Wiki 页面
  -> 构建 wiki links
  -> 运行 link lint 和断链修复
  -> 从 wiki pages/wiki links 派生 graph nodes/relations
  -> 更新统计指标
  -> 文档状态 ready
```

### 10.2 状态流转

```text
uploaded
  -> parsing
  -> ocr_processing 或 transcribing
  -> parsed
  -> embedding
  -> embedded
  -> extracting
  -> wiki_compiling
  -> link_building
  -> graph_building
  -> ready
```

任意阶段失败：

```text
current_status -> failed
```

重试：

```text
failed -> parsing
```

### 10.3 异步任务策略

MVP 固定使用 Celery + Redis 处理耗时任务：

- 文档解析。
- OCR。
- ASR。
- 云端 embedding 批处理。
- LLM Wiki 编译。
- Link Builder。
- 图谱布局预计算。

任务状态必须写入 `processing_tasks` 表，前端通过任务 API 轮询进度。FastAPI `BackgroundTasks` 仅用于极短的非核心后台操作，不承载文档处理主链路。

### 10.4 幂等要求

- 同一文档重复重试解析时，应先删除旧 chunks、concept_sources、wiki_pages/wiki_links、relations、向量数据，再写入新结果。
- `content_hash` 相同的 chunk 可以复用 embedding。
- Wiki 编译和图谱重建可以重复执行，不应产生大量重复页面、链接、概念和关系。

## 11. AI 模型与 Hermes 网关

### 11.1 目标

统一封装云端模型供应商和 Hermes 调用方式，避免业务代码散落直接调用模型 API。

Embedding 模型统一使用云端模型 API，不做本地 embedding 模型、本地大模型或本地推理部署。MVP 使用 PostgreSQL + pgvector 保存云端 embedding 结果；上传文件和 OCR/ASR 派生文本可保存在服务器文件系统中。向量生成、OCR/ASR 所需模型能力和大模型生成能力均通过云端服务完成。

其中，LLM agent 类任务由 Hermes Agent 执行；后端模型网关主要负责 embedding、供应商配置、少量非 agent 的结构化模型调用，以及给 Hermes 注入模型供应商配置。

### 11.2 网关接口

后端内部建议拆成三个边界：`ModelRouter`、`BackendModelGateway` 和 `HermesRunner`。

```python
class ModelRouter:
    def select_chat_profile(self, role: str, kb_id: str | None = None) -> dict:
        ...

    def select_embedding_profile(self) -> dict:
        ...

    def select_rerank_profile(self) -> dict:
        ...

    def report_result(self, profile_id: str, ok: bool, latency_ms: int, error: str | None = None) -> None:
        ...

class BackendModelGateway:
    def embed_texts(self, texts: list[str], profile_id: str | None = None) -> list[list[float]]:
        ...

    def rerank_chunks(self, query: str, chunks: list[dict], profile_id: str | None = None) -> list[dict]:
        ...

class HermesRunner:
    def run_skill(self, skill_name: str, kb_id: str, payload: dict, model_role: str) -> dict:
        ...

    def run_llm_wiki_ingest(self, kb_id: str, document_id: str) -> dict:
        ...

    def run_llm_wiki_query(self, kb_id: str, question: str) -> dict:
        ...

    def run_llm_wiki_lint(self, kb_id: str) -> dict:
        ...
```

#### 模型路由原则

NoteLink 需要从一开始就支持多模型、多供应商，不把 Hermes 写死到单个厂商或单个模型。业务代码只声明“能力角色”，例如 `wiki_compile`、`qa_answer`、`json_extract`、`link_lint`、`fast_retry`、`embedding`、`rerank`；具体调用哪个厂商、哪个模型由 `ModelRouter` 决定。

核心约束：

- Hermes Agent 不直接读取全局模型配置；每次运行由 `HermesRunner` 注入本次选中的 `model_profile`。
- 同一次 Hermes run 内必须使用同一个 chat model profile，除非整次 run 失败并由 Celery 重试；不要在一次 wiki 编译中途切换模型，避免页面风格、链接策略和结构化输出不一致。
- 不同角色可以使用不同模型池：例如 `wiki_compile` 默认强模型，`qa_answer` 可强模型优先，`json_extract` 可用更快模型，`fast_retry` 可用低成本模型。
- Embedding 不能像 chat model 一样自由轮询。只有在模型、维度、距离度量和归一化策略完全一致时才能共用索引；否则必须通过 `embedding_version` 和新向量列/新表隔离。
- Rerank 可以按 profile 切换，但每次问答必须记录使用的 rerank model，便于排查引用质量。
- 所有模型调用必须记录 provider、model、profile、latency、token usage、错误码和重试次数。
- 多供应商轮询、熔断和 fallback 是 NoteLink `ModelRouter` 的职责，不假设 Hermes 原生支持多 provider 调度。Hermes 每次只接收一个已选定的 model profile。

### 11.3 配置项

环境变量建议：

```bash
MODEL_ROUTER_CONFIG=/Users/mychanging/Desktop/notelink/config/model-router.yaml
DEFAULT_CHAT_PROFILE=chat.deepseek_v4_pro
DEFAULT_EXTRACT_PROFILE=chat.deepseek_v4_pro
DEFAULT_FAST_PROFILE=chat.deepseek_v4_flash
DEFAULT_EMBEDDING_PROFILE=embedding.qwen3_8b_4096
DEFAULT_RERANK_PROFILE=rerank.qwen3_8b

SILICONFLOW_BASE_URL=https://api.siliconflow.cn/v1
SILICONFLOW_API_KEY=xxx

DEEPSEEK_BASE_URL=https://api.deepseek.com/v1
DEEPSEEK_API_KEY=xxx

ZHIPU_BASE_URL=https://open.bigmodel.cn/api/paas/v4
ZHIPU_API_KEY=xxx

CHAT_MODEL=deepseek-ai/DeepSeek-V4-Pro
EXTRACT_MODEL=deepseek-ai/DeepSeek-V4-Pro
FALLBACK_CHAT_MODEL=deepseek-ai/DeepSeek-V4-Flash
EMBEDDING_MODEL=Qwen/Qwen3-Embedding-8B
EMBEDDING_DIMENSIONS=4096
RERANK_MODEL=Qwen/Qwen3-Reranker-8B
OCR_PROVIDER=aliyun
OCR_MODEL=aliyun-ocr
OCR_REGION=cn-hangzhou
OCR_API_KEY=xxx
ASR_PROVIDER=aliyun
ASR_MODEL=aliyun-asr
ASR_REGION=cn-hangzhou
ASR_API_KEY=xxx
HERMES_BIN=hermes
HERMES_DEFAULT_SKILLS=llm-wiki,notelink
```

`CHAT_MODEL`、`EXTRACT_MODEL`、`EMBEDDING_MODEL` 等变量保留为单模型 MVP 快速启动方式；正式实现以 `MODEL_ROUTER_CONFIG` 为准。API Key 只放在环境变量或密钥管理服务中，不能写入 YAML、日志、数据库明文字段或前端响应。

`config/model-router.yaml` 建议结构：

```yaml
profiles:
  chat.deepseek_v4_pro:
    provider: siliconflow
    base_url_env: SILICONFLOW_BASE_URL
    api_key_env: SILICONFLOW_API_KEY
    model: deepseek-ai/DeepSeek-V4-Pro
    capabilities: [chat, json_mode, tools, long_context]
    weight: 80
    enabled: true

  chat.deepseek_v4_flash:
    provider: siliconflow
    base_url_env: SILICONFLOW_BASE_URL
    api_key_env: SILICONFLOW_API_KEY
    model: deepseek-ai/DeepSeek-V4-Flash
    capabilities: [chat, json_mode, tools, long_context]
    weight: 20
    enabled: true

  chat.glm5_1:
    provider: siliconflow
    base_url_env: SILICONFLOW_BASE_URL
    api_key_env: SILICONFLOW_API_KEY
    model: zai-org/GLM-5.1
    capabilities: [chat, tools, long_context]
    weight: 0
    enabled: false

  embedding.qwen3_8b_4096:
    provider: siliconflow
    base_url_env: SILICONFLOW_BASE_URL
    api_key_env: SILICONFLOW_API_KEY
    model: Qwen/Qwen3-Embedding-8B
    dimensions: 4096
    metric: cosine
    enabled: true

  rerank.qwen3_8b:
    provider: siliconflow
    base_url_env: SILICONFLOW_BASE_URL
    api_key_env: SILICONFLOW_API_KEY
    model: Qwen/Qwen3-Reranker-8B
    enabled: true

roles:
  wiki_compile:
    strategy: sticky_weighted_round_robin
    candidates: [chat.deepseek_v4_pro, chat.glm5_1]
    fallback: [chat.deepseek_v4_flash]

  qa_answer:
    strategy: sticky_weighted_round_robin
    candidates: [chat.deepseek_v4_pro, chat.glm5_1]
    fallback: [chat.deepseek_v4_flash]

  json_extract:
    strategy: priority
    candidates: [chat.deepseek_v4_pro]
    fallback: [chat.deepseek_v4_flash]

  fast_retry:
    strategy: priority
    candidates: [chat.deepseek_v4_flash]

  model_shadow_eval:
    strategy: weighted_round_robin
    candidates: [chat.deepseek_v4_pro, chat.glm5_1]

  embedding:
    strategy: pinned
    candidates: [embedding.qwen3_8b_4096]
    allow_fallback: false

  rerank:
    strategy: priority
    candidates: [rerank.qwen3_8b]
```

策略含义：

| 策略 | 用途 | 说明 |
| --- | --- | --- |
| `pinned` | embedding、固定生产模型 | 永远使用指定 profile，避免向量空间混乱；embedding 不允许 fallback |
| `priority` | 默认稳定生产链路 | 按候选顺序调用，失败后降级 |
| `weighted_round_robin` | 可并发的短任务 | 按权重分配不同模型，适合评测或低风险任务 |
| `sticky_weighted_round_robin` | Hermes 长任务 | run 开始时轮询选择一次，整次 run 内保持不变 |

#### MVP 模型清单

| 能力 | 模型 | 调用方 | 用途 |
| --- | --- | --- | --- |
| 主力 LLM | `deepseek-ai/DeepSeek-V4-Pro` | Hermes Agent | LLM Wiki 编译、Link Builder、概念归一化、关系解释、资料问答、Link Lint |
| 快速/降级 LLM | `deepseek-ai/DeepSeek-V4-Flash` | Hermes Agent | 开发调试、低风险重试、预算受限场景的降级生成 |
| Embedding | `Qwen/Qwen3-Embedding-8B` | BackendModelGateway | chunk 向量化、query 向量化、语义检索 |
| Rerank | `Qwen/Qwen3-Reranker-8B` | BackendModelGateway | 问答证据精排、wiki 摘要候选精排 |
| OCR | `aliyun-ocr` | 后端解析任务 | 扫描版 PDF 和图片文字识别 |
| ASR | `aliyun-asr` | 后端解析任务 | 音频转写和时间戳生成 |

#### 模型可用性与备选

Day 0 smoke test 必须验证模型真实可用。若默认模型不可用：

| 能力 | 默认模型 | 备选处理 |
| --- | --- | --- |
| 主力 LLM | `deepseek-ai/DeepSeek-V4-Pro` | 临时切到 `zai-org/GLM-5.1` 或 DeepSeek 官方 API profile，但必须先通过 JSON/tool/wiki 测试集 |
| 快速 LLM | `deepseek-ai/DeepSeek-V4-Flash` | 可切到其他低成本 chat profile，只用于调试和降级 |
| Embedding | `Qwen/Qwen3-Embedding-8B` | 无自动备选；不可用则 embedding 任务失败，避免污染 4096 维向量空间 |
| Rerank | `Qwen/Qwen3-Reranker-8B` | 可短期关闭 rerank 并降低 QA 质量标记，但 MVP 演示前必须恢复或替换为已验证 rerank profile |

MVP 默认方案：

- 主力 LLM：Chat、概念抽取、Wiki 编译、Link Builder、Q&A、Link Lint 由 Hermes Agent 调用 SiliconFlow OpenAI-compatible API，默认模型 `deepseek-ai/DeepSeek-V4-Pro`。
- 快速/降级 LLM：开发调试、低风险重试或预算受限场景可使用 `deepseek-ai/DeepSeek-V4-Flash`，但 MVP 演示链路默认使用 Pro。
- 可选候选 LLM：后续可把 `zai-org/GLM-5.1`、DeepSeek 官方 API 或其他 OpenAI-compatible provider 加入 `chat.*` profile，并通过 `sticky_weighted_round_robin` 做灰度轮询。
- Embedding：SiliconFlow OpenAI-compatible API，默认模型 `Qwen/Qwen3-Embedding-8B`，维度固定为 4096，结果写入 PostgreSQL + pgvector。
- Rerank：资料问答和证据召回使用 SiliconFlow `Qwen/Qwen3-Reranker-8B` 对候选 chunks/wiki 摘要做精排。
- OCR：阿里云 OCR 云服务，用于扫描版 PDF 和图片文字识别。
- ASR：阿里云 ASR 云服务，用于音频转写。

MVP 后端必须具备多 profile 路由能力，但前端不做模型切换功能；前端设置页只显示模型服务是否配置、当前默认 profile、最近调用是否健康，不展示 API Key。

#### 多供应商接入要求

供应商适配层统一按 OpenAI-compatible chat/embedding/rerank API 抽象，但每个 provider 仍需要独立 adapter 处理差异：

| Provider | 接入方式 | MVP/后续定位 |
| --- | --- | --- |
| SiliconFlow | OpenAI-compatible API | MVP 默认 provider，承载 DeepSeek、Qwen embedding、Qwen rerank，也可接 GLM-5.1 |
| DeepSeek 官方 API | OpenAI-compatible API | 后续可作为 DeepSeek 模型的直连备选，降低单一平台依赖 |
| 智谱/Zhipu GLM | OpenAI-compatible 或官方兼容接口 | 后续可作为 GLM-5/GLM-5.1 候选 provider |
| 其他 provider | OpenAI-compatible API | 必须先声明 capability、上下文长度、工具调用和 JSON 能力，再加入路由 |

模型准入检查：

- Chat model 必须支持足够长上下文、稳定中文、可控 JSON 输出和工具调用；不满足者不能进入 Hermes wiki 编译角色。
- 用于 `wiki_compile` 和 `link_lint` 的模型必须通过固定测试集：frontmatter 格式、wikilink 生成、引用 chunk id、断链修复。
- 用于 `qa_answer` 的模型必须通过引用准确率测试，回答中不能编造未检索到的资料。
- 用于 embedding 的模型必须固定维度、固定距离度量、固定归一化策略，并通过 4096 维 smoke test；不进入轮询池。
- 新模型先以 `weight: 0` 加入配置，只做手动/影子评测；通过后再提升权重。
- 模型降级只能降低生成质量，不能绕过引用、权限、schema 校验和审计日志。

#### Hermes 模型注入方式

`HermesRunner` 在每次执行前调用 `ModelRouter`，得到 `model_profile` 后，以环境变量或 Hermes profile 文件形式注入给隔离进程：

```bash
HERMES_MODEL_PROFILE=chat.deepseek_v4_pro
HERMES_MODEL_PROVIDER=siliconflow
HERMES_MODEL_BASE_URL=https://api.siliconflow.cn/v1
HERMES_MODEL_NAME=deepseek-ai/DeepSeek-V4-Pro
HERMES_MODEL_ROLE=wiki_compile
```

注意：

- `HERMES_MODEL_API_KEY` 只从服务端环境变量读取，不落盘到 wiki 目录。
- 每个 `agent_runs` 记录实际使用的 `model_profile`、`model_provider`、`hermes_model` 和路由决策。
- 如果 provider 发生 429、5xx、超时或 JSON 连续失败，`ModelRouter` 进入短期熔断，把后续请求转给 fallback profile。
- 如果 Hermes run 已经创建了 wiki 页面但中途失败，重试时优先使用同一 profile；只有整次 run 回滚或标记失败后，才允许换 fallback profile 重新执行。

#### Hermes 能力假设与 Day 0 验证

Spec 对 Hermes 的使用边界必须按以下事实实现：

- Hermes 负责执行单次 agent run、skill、toolset 和 `llm-wiki` 规则。
- 多 provider 轮询、权重、熔断和 fallback 不依赖 Hermes 原生能力，由 NoteLink `ModelRouter` 在调用 Hermes 前完成。
- Hermes 每次 run 只接收一个 `model_profile`，并在该 run 内保持不变。
- `WIKI_PATH` 隔离、NoteLink 自定义 toolset 加载、模型 base URL / model name 注入，需要在 Day 0 做真实 CLI smoke test；如果 Hermes 官方 CLI 不直接支持这些环境变量，则由 `hermes_runner.py` 生成临时 Hermes profile 或 wrapper 配置文件实现。
- Hermes `llm-wiki` skill 路径和版本需要在开发环境中验证存在；若路径变更，以实际安装版本为准更新 NoteLink wrapper，不把路径硬编码进业务逻辑。

Day 0 必须完成以下验证后再进入 Day 1：

```bash
cd /Users/mychanging/Desktop/notelink/backend
source .venv/bin/activate

python scripts/check_hermes_runtime.py --print-version
python scripts/check_hermes_runtime.py --check-skill llm-wiki
python scripts/check_hermes_runtime.py --profile chat.deepseek_v4_pro --wiki-path /tmp/notelink-hermes-smoke
python scripts/check_model_router.py --role wiki_compile --expect-sticky
```

通过标准：

- 能读取 Hermes 版本和 `llm-wiki` skill。
- 能以指定 `WIKI_PATH` 创建最小 wiki 文件，不写出目录外文件。
- Hermes run 记录的 `model_profile` 与 `ModelRouter` 选择一致。
- 同一次 Hermes run 内不会切换模型；重试才允许重新选择 profile。

### 11.4 失败处理

- 模型超时：任务状态写入失败原因，前端提供重试。
- JSON 解析失败：尝试一次修复提示词或 JSON repair。
- 返回空概念：允许该 chunk 无概念，但记录日志。
- embedding 失败：不进入图谱和问答 ready 状态。
- provider 429/5xx：`ModelRouter` 记录失败并短期熔断该 profile，Celery 根据任务类型选择重试或 fallback。
- 轮询模型输出质量异常：降低该 profile 权重到 0，保留日志用于评测，不影响已生成的 wiki 页面。

### 11.5 Hermes Agent Runtime 与工作流编排

#### 架构结论

NoteLink 是重 AI 项目，核心 agent 框架确定使用 **Hermes Agent**。NoteLink 借鉴 Karpathy 的 LLM Knowledge Base 工作方式：raw sources 进入文件系统，LLM 通过工具和脚本增量编译 Markdown wiki，再通过 link lint、资料问答和引用校验持续维护知识库；Hermes Agent 已经把这套模式实现为内置 `llm-wiki` skill，因此 NoteLink 直接以 Hermes 作为 Agent Runtime。

MVP 不使用 LangGraph、CrewAI、AutoGen 或 PydanticAI 作为核心 agent 框架。最终确定方案是：

- **Hermes Agent**：核心 agent runtime，负责 skills、toolsets、LLM Wiki skill、工具调用、会话执行和 agent 行为约束。
- **Hermes `llm-wiki` skill**：作为 LLM Wiki 构建流程的基础规则，覆盖 `SCHEMA.md`、`index.md`、`log.md`、Ingest、Query、Lint、页面阈值和健康检查。
- **NoteLink Hermes Skill/Plugin**：在 Hermes 上封装 NoteLink 专用工具，例如读取知识库资料、写 wiki 页面、查询 pgvector、写入 wiki links、运行 link lint、保存输出和查询图谱。
- **Celery + Redis**：负责 Web 产品中的长任务排队、重试、超时控制和异步执行；Celery 任务调用 Hermes 执行具体 agent 工作。
- **PostgreSQL + pgvector**：保存业务数据、agent runs、agent steps、wiki pages、wiki links、relations、向量和图谱布局。
- **FastAPI**：负责用户注册登录、文件上传、任务状态、图谱 API、分享 API 和前端权限边界。

这样可以把“AI agent 怎么做事”交给 Hermes，把“产品数据和 Web 体验怎么稳定交付”留在 NoteLink 后端。

#### 为什么选择 Hermes 而不是 LangGraph

| 判断 | 说明 |
| --- | --- |
| 与 LLM Wiki 更贴合 | Hermes 已内置 `llm-wiki` skill，直接覆盖 Karpathy-style raw/wiki/schema/query/lint 工作流 |
| Skill 机制适合产品化沉淀 | NoteLink 可以把 wiki 编译、link lint、问答等流程沉淀为稳定 skill，而不是散落在 prompt 中 |
| Toolsets 适合权限控制 | 可以只暴露 NoteLink 允许的文件、数据库、检索和图谱工具，不给 agent 无边界系统权限 |
| 更容易解释和演示 | 答辩时可以清楚展示 Hermes skill、工具调用日志、wiki 文件变化和图谱变化 |
| 避免复杂状态图负担 | MVP 的任务以 ingest、compile、query、lint 为主，不需要 LangGraph 式状态图作为主框架 |

#### Agent 与 Workflow 划分

MVP 采用“产品工作流 + Hermes agent 节点”的方式。确定性处理由后端服务执行，涉及 LLM 决策、写作、链接维护和 link lint 的节点由 Hermes 执行。

| Agent/Workflow | 职责 | 主要输入 | 主要输出 |
| --- | --- | --- | --- |
| Source Ingest Workflow | 判断资料类型，触发解析、OCR、ASR、chunk | raw source | chunks、OCR/ASR 结果、source metadata |
| Embedding Workflow | 调云端 embedding，写入 pgvector | chunks | chunk_embeddings |
| Hermes Source Summarizer | 为每份 raw source 生成摘要页 | chunks、source metadata | `sources/{source_id}.md` |
| Hermes Wiki Compiler | 生成页面计划，增量编译 entity/concept/topic/method 页面 | source summaries、chunks、已有 wiki | wiki pages、index files |
| Hermes Link Builder | 生成/修复 wikilink、Markdown link、backlinks | wiki pages、concepts | wiki_links、relations |
| Graph Curator Workflow | 计算节点权重、聚类、布局快照 | wiki_pages、wiki_links、relations | graph_layouts、graph JSON |
| Hermes QA Research | 基于 wiki、索引和 chunk 回答复杂问题 | question、wiki index、search results | answer、citations |
| Hermes Link Lint | 找断链、孤立页、frontmatter 缺失和索引缺失 | wiki pages、links、sources | lint result |

#### Hermes 集成方式

Celery task 不直接拼接大 prompt，而是调用 Hermes 执行受控 skill。MVP 可先通过 `hermes_runner.py` 封装 Hermes CLI/服务调用，后续如 Hermes 提供更稳定的 SDK 或服务接口，再替换内部实现，外部 API 不变。

每次 Hermes 运行必须带上：

- `knowledge_base_id`、`user_id`、`task_id`。
- `model_role`、`model_profile`、`model_provider`、`model_name`。
- 当前知识库根目录：`data/kbs/{kb_id}`。
- 隔离运行配置：每个 Celery task 使用独立 Hermes 进程或独立 profile，通过环境变量 `WIKI_PATH=/abs/path/data/kbs/{kb_id}` 指定 wiki 根目录；不要在并发任务中修改共享全局 Hermes config，避免串库。
- 模型隔离配置：每个 Hermes 进程只接收本次 run 的模型 profile 和 API base URL，不读取或修改共享全局模型配置。
- 启用 skills：Hermes 内置 `llm-wiki` 规则 + NoteLink 自定义 skill/plugin。
- Toolset 替换：MVP 禁用官方 skill 中可能联网、任意 shell、任意文件写入或交互式取舍的工具，只暴露 NoteLink 自定义工具集。
- 输出要求：必须返回结构化 JSON 摘要，并把所有文件改动、工具调用和错误写入 `agent_runs` / `agent_steps`。

说明：NoteLink “使用 Hermes”指使用 Hermes Agent Runtime、skill 机制和 `llm-wiki` 的结构规则；实际文件读写、数据库写入、检索和图谱查询必须通过 NoteLink 受控工具完成。

#### NoteLink Hermes 工具集

每个 Hermes agent 只能使用被授权的 NoteLink 工具，避免无边界读写。

| 工具 | 用途 |
| --- | --- |
| `read_raw_source` | 读取 raw/ 中的原始资料或解析文本 |
| `read_chunks` | 读取 chunk 和来源元数据 |
| `pgvector_search` | 在 PostgreSQL + pgvector 中做语义检索 |
| `wiki_search` | 搜索 wiki 页面标题、摘要、别名和正文 |
| `read_wiki_page` | 读取单个 wiki 页面 |
| `write_wiki_page` | 写入或更新 wiki 页面 |
| `update_wiki_index` | 更新 `index.md` 和局部索引 |
| `create_wiki_link` | 创建 wiki link 并写入数据库 |
| `run_link_lint` | 检查断链、孤立页、无来源页 |
| `graph_query` | 查询当前节点、边、邻居和布局信息 |

MVP 不开放 agent 直接联网搜索，也不做网页、仓库或数据集导入。外部资料必须由用户以受支持文件格式上传进入 `raw/`，再进入编译流程。

#### 结构化输出与工具调用设计

Hermes 负责 agent 执行，但 NoteLink 后端仍必须对每个关键 step 的输入输出做 schema 校验。示例：

```python
class WikiCompileInput(BaseModel):
    knowledge_base_id: str
    source_page_ids: list[str]
    affected_page_ids: list[str]
    compile_mode: Literal['incremental', 'repair']

class WikiCompileOutput(BaseModel):
    created_pages: list[str]
    updated_pages: list[str]
    created_links: list[str]
    cited_chunk_ids: list[str]
    warnings: list[str]
```

执行原则：

- LLM 输出必须先通过 Pydantic schema 校验。
- 校验失败时允许一次 repair prompt。
- 仍失败则 task 标记为 failed，并保存 agent step 日志。
- Hermes agent 不直接写数据库，必须通过 NoteLink 工具函数写入，保证权限和审计。

#### 与 Celery / PostgreSQL 的关系

- Celery 负责执行耗时任务和调度重试。
- Hermes Agent 负责 LLM agent 节点的模型调用、skill 规则、工具调用和结构化输出。
- PostgreSQL 保存业务数据、agent run 元数据、wiki pages、wiki links、relations、pgvector 向量和图谱布局。
- 文件系统保存 raw/、derived/、entities/、concepts/、topics/、methods/、sources/。
- 前端只看到任务状态、输出结果和可解释日志，不直接暴露 agent 内部思考。

#### Agent 运行日志

需要新增 `agent_runs` 和 `agent_steps`，用于调试和答辩展示 AI 工作流。

```sql
CREATE TABLE agent_runs (
  id TEXT PRIMARY KEY,
  knowledge_base_id TEXT NOT NULL,
  user_id TEXT NOT NULL,
  task_id TEXT,
  agent_name TEXT NOT NULL,
  hermes_session_id TEXT,
  hermes_skill TEXT,
  hermes_model TEXT,
  model_role TEXT,
  model_profile TEXT,
  model_provider TEXT,
  model_base_url TEXT,
  routing_strategy TEXT,
  routing_decision_json TEXT,
  toolset_profile TEXT,
  status TEXT NOT NULL,
  input_json TEXT,
  output_json TEXT,
  token_usage_json TEXT,
  latency_ms INTEGER,
  started_at TEXT,
  finished_at TEXT,
  created_at TEXT NOT NULL
);

CREATE TABLE agent_steps (
  id TEXT PRIMARY KEY,
  run_id TEXT NOT NULL,
  step_name TEXT NOT NULL,
  status TEXT NOT NULL,
  input_json TEXT,
  output_json TEXT,
  tool_calls_json TEXT,
  hermes_event_json TEXT,
  error_message TEXT,
  created_at TEXT NOT NULL,
  finished_at TEXT,
  FOREIGN KEY (run_id) REFERENCES agent_runs(id)
);
```

## 12. Hermes Skill 输入输出契约

本章不是要求 FastAPI 后端直接拼接 prompt，而是定义 NoteLink 自定义 Hermes skill 的输入、输出和校验契约。Celery 任务通过 `HermesRunner` 调用对应 skill，后端只负责检索上下文、权限校验、schema 校验和结果落库。

### 12.1 候选概念抽取契约

输入：

- chunk 文本。
- 文档标题。
- section_path。
- 已定义的概念类型。

输出必须是 JSON：

```json
{
  "concepts": [
    {
      "name": "RAG",
      "type": "method",
      "summary": "基于检索片段增强生成回答的方法",
      "aliases": ["检索增强生成"],
      "confidence": 0.86
    }
  ]
}
```

约束：

- 不要抽取过于泛化的词，例如“系统”“项目”“功能”，除非上下文中有明确专业含义。
- 概念数量控制在 12 个以内。
- 概念必须能在当前 chunk 中找到证据。

### 12.2 LLM Wiki 编译与链接契约

输入：

- 页面计划，例如要生成哪些 concept/topic/source 页面。
- 候选概念列表。
- 当前页面相关 chunks。
- 已存在 wiki 页面标题、slug、aliases。
- 可用 link_type 枚举。

输出必须是 JSON。真正的文件写入由 Hermes 调用 NoteLink `write_wiki_page` 工具完成；后端随后解析文件变更并同步数据库镜像，避免 Hermes 和后端重复写同一页面。

```json
{
  "pages": [
    {
      "title": "RAG",
      "slug": "rag",
      "page_type": "concept",
      "aliases": ["检索增强生成"],
      "source_chunk_ids": ["chk_001", "chk_014"],
      "markdown": "# RAG\n\n## 简述\n...\n\n## 相关链接\n- [[向量检索|向量检索]] ([向量检索](../methods/semantic-search.md))\n\n## 来源\n- [项目方案.docx · chunk chk_001]",
      "links": [
        {
          "target_slug": "semantic-search",
          "anchor_text": "向量检索",
          "link_type": "prerequisite",
          "source_chunk_ids": ["chk_001"],
          "confidence": 0.78
        }
      ],
      "confidence": 0.82
    }
  ]
}
```

约束：

- Markdown 页面必须可独立阅读。
- 每个关键结论必须能对应 `source_chunk_ids`。
- 链接必须指向已存在页面，或在本次输出中同时创建目标页面。
- 链接正文必须使用双格式：`[[wikilink]]` 和标准 Markdown link。
- 不允许为了凑数量制造无意义链接。

### 12.3 问答契约

Hermes QA Research skill 的核心规则：

```text
你是一个可信资料问答助手。你只能依据用户提供的资料片段回答问题。
如果资料片段不足以回答，请明确说明“资料中没有足够信息判断”。
回答中的关键结论必须能对应到至少一个引用片段。
不要编造文件、页码、作者、数据或结论。
```

用户上下文格式：

```text
问题：{question}

资料片段和 Wiki 页面：
[S1] 文件：{filename} 页码：{page}
{chunk_text}

[S2] 文件：{audio_filename} 时间：{start_time}-{end_time}
{transcript_text}

[W1] Wiki 页面：{wiki_page_title}
{wiki_page_excerpt}
```

模型输出建议：

```json
{
  "answer": "……",
  "used_sources": ["S1", "S2"],
  "insufficient": false
}
```

## 13. 前端技术建议

### 13.1 MVP 确定技术栈

| 层 | 确定方案 |
| --- | --- |
| 框架 | React + TypeScript + Vite |
| UI | shadcn/ui + Tailwind CSS + lucide-react |
| 图谱 | Sigma.js + Graphology + graphology-layout-forceatlas2 |
| 状态 | TanStack Query + Zustand |
| 路由 | React Router |
| 请求 | axios |
| 表单校验 | React Hook Form + Zod |
| 文件上传 | react-dropzone |
| Markdown 渲染 | react-markdown + remark-gfm + rehype-sanitize |
| 二维码 | qrcode |
| 样式 | Tailwind CSS，统一暗色图谱视觉系统 |

### 13.2 前端目录建议

```text
frontend/
  src/
    app/
      router.tsx
      providers.tsx
    pages/
      LoginPage.tsx
      RegisterPage.tsx
      DashboardPage.tsx
      KnowledgeBasePage.tsx
      WikiPage.tsx
      GraphPage.tsx
      QaPage.tsx
      SettingsPage.tsx
      SharePage.tsx
      SharePasswordPage.tsx
    components/
      layout/
      auth/
      kb/
      upload/
      wiki/
      graph/
      qa/
      share/
      metrics/
    api/
      client.ts
      auth.ts
      kb.ts
      documents.ts
      wiki.ts
      graph.ts
      qa.ts
      share.ts
      tasks.ts
    types/
      api.ts
      wiki.ts
      graph.ts
```

### 13.3 前端验收

- 页面刷新后状态可恢复。
- 上传处理进度能轮询更新。
- API 错误会显示用户可理解的提示。
- 图谱节点、边数量较多时页面不崩溃。
- 所有核心页面都有空状态、加载状态、错误状态。

## 14. 后端技术建议

### 14.1 MVP 确定技术栈

| 层 | 确定方案 |
| --- | --- |
| Web 框架 | FastAPI |
| Python 版本 | Python 3.11+ |
| ORM/迁移 | SQLAlchemy 2.x + Alembic |
| 数据库 | PostgreSQL 16 |
| 向量存储 | pgvector；保存云端 embedding 结果 |
| PostgreSQL 驱动 | asyncpg |
| 文件解析 | PyMuPDF、pdfplumber、python-docx、markdown-it-py、LibreOffice headless |
| OCR | 阿里云 OCR 云服务，MVP 不做本地 OCR 模型 |
| ASR | 阿里云 ASR 云服务，MVP 不做本地语音模型 |
| LLM/Embedding/Rerank | `ModelRouter` + OpenAI-compatible adapters；MVP 默认 SiliconFlow `deepseek-ai/DeepSeek-V4-Pro`、`Qwen/Qwen3-Embedding-8B`、`Qwen/Qwen3-Reranker-8B`，后续可接 GLM/DeepSeek 官方等 provider |
| Agent Runtime | Hermes Agent + Hermes `llm-wiki` skill + NoteLink 自定义 Hermes skill/plugin |
| 密码哈希 | argon2-cffi |
| Token | python-jose JWT + HttpOnly access cookie |
| 后台任务 | Celery + Redis |
| 配置 | pydantic-settings |
| 测试 | pytest |

### 14.2 后端目录建议

```text
backend/
  app/
    main.py
    core/
      config.py
      errors.py
      logging.py
    db/
      session.py
      models.py
      migrations/
    api/
      routes_auth.py
      routes_kb.py
      routes_documents.py
      routes_wiki.py
      routes_graph.py
      routes_qa.py
      routes_share.py
      routes_tasks.py
    services/
      auth_service.py
      document_parser.py
      ocr_service.py
      asr_service.py
      chunker.py
      embedding_service.py
      vector_store.py
      graph_layout_service.py
      graph_extractor.py
      wiki_compiler.py
      link_builder.py
      link_linter.py
      wiki_search_service.py
      concept_normalizer.py
      qa_service.py
      metrics_service.py
      share_service.py
    model_gateway/
      base.py
      openai_compatible.py
    agents/
      hermes_runner.py
      hermes_config.py
      notelink_skill/
        SKILL.md
        tools.py
    storage/
      file_storage.py
    workers/
      celery_app.py
      tasks.py
    tests/
```

### 14.3 本地存储目录

```text
data/
  kbs/
    {kb_id}/
      SCHEMA.md
      index.md
      log.md
      raw/
        documents/
        images/
        audio/
        assets/
      derived/
        chunks.jsonl
        ocr.json
        transcript.json
      entities/
      concepts/
      topics/
      methods/
      sources/
  logs/
```

## 15. 安全、隐私与合规

### 15.1 数据删除

- MVP 使用硬删除策略，不使用 `deleted_at` 软删除字段。
- 删除操作必须先校验当前用户拥有知识库，再在数据库事务中删除关系数据、向量、chunks、文档记录和分享记录。
- 外键不依赖数据库级级联删除，MVP 由后端服务按固定顺序显式删除，便于同步清理文件系统和任务状态。
- 删除前先把需要清理的文件路径写入 `cleanup_jobs`；数据库删除成功后执行文件清理。若原始文件、OCR/ASR 结果或 wiki 文件删除失败，`cleanup_jobs` 保持 `pending/failed` 并由后台重试。
- 删除文档必须删除：
  - 原始文件。
  - OCR 结果和 ASR 转写结果。
  - chunks。
  - 向量数据。
  - 概念来源。
  - 由该文档生成或支撑的 wiki 页面来源引用。
  - 只由该文档支撑的 wiki links。
  - 只由该文档支撑的关系。
  - 失效问答引用标记。
- 删除知识库必须删除其全部数据。

删除顺序建议：

```text
share_links / qa_logs / agent_steps / agent_runs
  -> graph_layout_nodes / graph_layouts
  -> relations / wiki_links / wiki_pages
  -> concept_sources / concepts
  -> chunk_embeddings / chunks
  -> processing_tasks
  -> documents
  -> knowledge_bases
  -> cleanup_jobs 执行文件系统清理
```

### 15.2 API Key

- API Key 不写入前端代码。
- API Key 只从后端环境变量读取。
- API Key 不写入 Spec、README、测试报告、截图、数据库明文字段或 Git 可跟踪文件。
- 为了让后续 AI 和开发者能“一把跑通”，真实 Key 放在项目根目录 `.env.local` 或部署环境变量中；该文件必须加入 `.gitignore`，由启动脚本自动加载。
- 前端设置页只显示是否已配置，不显示完整 Key。

## 16. 测试计划

### 16.1 单元测试

| 模块 | 测试点 |
| --- | --- |
| 认证 | 注册、登录、登录态保持、退出登录、未登录拦截 |
| 文件校验 | 格式、大小、空文件 |
| 内容解析 | PDF、DOC、DOCX、MD、TXT 提取结果 |
| OCR | 扫描版 PDF、图片文字识别、置信度、页码/区域来源 |
| ASR | 音频转写、时间戳、长音频切分 |
| Chunker | 长度、重叠、来源字段、时间戳字段 |
| 概念去重 | 大小写、别名、重复概念 |
| Wiki 编译 | frontmatter、Markdown 正文、来源 chunk |
| Link Builder | wikilink、Markdown link、断链、孤立页 |
| 关系合并 | 重复边、低置信度过滤 |
| QA | 资料不足、引用来源、知识库隔离 |
| 分享 | 密码、有效期、二维码、访问统计、只读权限 |
| ModelRouter | profile 选择、sticky 轮询、provider 熔断、fallback、token usage 记录 |
| Embedding 路由 | 固定 `embedding.qwen3_8b_4096`、禁止 fallback、维度校验为 4096 |
| HermesRunner | `WIKI_PATH` 隔离、model profile 注入、同 run 模型粘滞、agent run 日志 |
| check_env.py | 必填变量缺失、占位值拒绝、Key 掩码输出、误加载 `.env.example` 报错 |

### 16.2 集成测试

准备 3 组知识库样本：

| 样本 | 文件 | 验证目标 |
| --- | --- | --- |
| 大创项目资料 | 申报书、技术方案、竞品说明、扫描版材料 | 图谱、OCR 和问答演示 |
| 考研资料 | 真题解析、教材摘录、复习笔记 | 高频概念和前置关系 |
| 健康/减脂资料 | 图片饮食记录、科普文章、音频笔记 | OCR、ASR、主题关系和引用溯源 |

### 16.3 验收测试用例

| 编号 | 测试 | 预期 |
| --- | --- | --- |
| A1 | 创建知识库 | 首页出现新知识库 |
| A2 | 上传 DOC/DOCX | 文件进入处理队列并最终 ready |
| A3 | 上传扫描版 PDF | 进入 OCR 流程并最终生成 chunk |
| A4 | 上传图片 | 进入 OCR 流程并保留图片来源 |
| A5 | 上传音频 | 进入 ASR 流程并生成带时间戳 chunk |
| A6 | 上传超大文件 | 前端拦截或后端返回明确错误 |
| A7 | 查看 chunk | 能看到文本、页码/段落/时间戳、来源文件 |
| A8 | 编译 Wiki | 生成 `index.md` 和概念页 |
| A9 | 运行 link lint | 能发现断链、孤立页、无来源页 |
| A10 | 构建图谱 | 图谱从 wiki pages/wiki links 返回节点和边 |
| A11 | 点击概念 | 展示 wiki 页面、解释和来源片段 |
| A12 | 点击关系 | 展示关系类型、wiki link 和证据 |
| A13 | 资料内提问 | 返回带引用回答 |
| A14 | 资料外提问 | 明确说明资料不足 |
| A15 | 创建分享链接 | 能生成分享 URL 和二维码 |
| A16 | 分享密码访问 | 未输入密码不能查看，密码正确后可查看 |
| A17 | 分享有效期 | 过期分享链接无法访问 |
| A18 | 分享访问统计 | 访问后 view_count 和 last_viewed_at 更新 |
| A19 | 删除文档 | Wiki、图谱和检索结果不再包含该文档内容 |

### 16.4 Demo 前检查清单

- 至少准备 3 份稳定可解析资料，包含文本型文档、扫描版 PDF/图片、音频各至少 1 个样本。
- 确认模型 API Key 可用。
- 确认云端 embedding、OCR、ASR API 可用。
- 确认 LLM Wiki 已成功编译，`index.md` 和核心概念页可打开。
- 确认 link lint 无严重断链。
- 确认图谱页面加载速度可接受。
- 确认问答引用不为空。
- 确认资料外问题不会编造。
- 确认分享链接、二维码、密码和有效期可用。
- 确认删除和重试不会导致页面崩溃。
- 准备一份固定演示脚本和 3 个示例问题。

## 17. 里程碑计划

### 17.1 10 天 Demo 计划

| 天数 | 目标 | 交付 |
| --- | --- | --- |
| Day 1 | 项目脚手架、PostgreSQL 和认证 | 前后端项目、PostgreSQL/pgvector、注册登录、基础路由 |
| Day 2 | 知识库和文档上传 | 创建知识库、上传文件、文件列表 |
| Day 3 | 内容解析、OCR/ASR 和 chunk | PDF/DOC/DOCX/MD/TXT 解析，扫描 PDF/图片 OCR，音频 ASR，chunk 入库 |
| Day 4 | 云端 embedding 和检索 | 云端 embedding 接入，Top-K 检索 API |
| Day 5 | 概念抽取与归一化 | 概念抽取、去重、概念详情 |
| Day 6 | LLM Wiki 编译 | `index.md`、概念页、来源页 |
| Day 7 | Link Builder 和 Link Lint | wikilink、Markdown link、link lint、断链修复 |
| Day 8 | RAG 问答与图谱 | 问答带引用，图谱从 wiki links 派生 |
| Day 9 | 分享和统计 | 分享链接、二维码、密码/有效期、指标卡片 |
| Day 10 | 联调和演示数据 | 修复问题、准备演示脚本 |

### 17.2 开发优先级

P0：必须有，否则 Demo 不成立。

- 用户注册登录。
- 知识库创建。
- 文件上传。
- 内容解析、OCR、ASR。
- chunk 入库。
- 云端 embedding 检索。
- LLM Wiki 编译。
- Link Builder 和 link lint。
- RAG 问答带引用。
- 概念抽取和从 wiki links 派生关系。
- 图谱可视化。
- 分享链接、二维码、密码、有效期、访问统计。
- 文档处理进度。
- LLM Wiki 页面浏览。
- 图谱筛选。
- 概念详情侧栏。
- 问答历史。
- 资产统计。

P1：强烈建议有，提升完成度。

- 高级图谱筛选组合。
- 分享页主题预览。
- 更丰富的统计趋势。

P2：后续增强。

- 多轮问答。
- 高级图算法。
- 在线文件预览。
- 完整 Wiki Health Check。
- Q&A 输出保存和归档回 wiki。

## 18. 开发验收定义

### 18.1 功能完成定义

一个功能只有同时满足以下条件才算完成：

- 后端 API 可用。
- 前端页面或组件接入 API。
- 有加载、空、错误状态。
- 有最小测试或手动验收记录。
- 不依赖写死假数据，除非明确处于 mock 阶段。

### 18.2 AI 功能完成定义

AI 功能只有同时满足以下条件才算完成：

- 输入输出结构稳定。
- 有失败重试或错误提示。
- 有来源 chunk。
- 有日志可排查。
- 对资料不足的情况有明确行为。

### 18.3 Demo 完成定义

Demo 完成需要满足：

- 本地一条命令或清晰步骤能启动前后端。
- 准备好的演示知识库可在 3 分钟内完成核心展示。
- LLM Wiki、图谱、问答、引用、统计五个卖点都能看到。
- 不出现明显空白页、控制台报错或接口 500。

## 19. 推荐演示脚本

### 19.1 演示流程

1. 打开首页，展示“知识库是把分散资料转化为可信知识资产的容器”。
2. 创建知识库“NoteLink 大创项目资料”。
3. 上传 3 到 5 份资料：项目方案、竞品说明、扫描版材料、图片或音频笔记。
4. 展示文件处理状态从上传到 ready。
5. 打开 LLM Wiki 页，展示 `index.md`、概念页和页面互链。
6. 搜索“RAG”，点击 wiki link 跳转到相关概念页。
7. 打开图谱页，说明图谱由 wiki pages/wiki links 派生。
8. 点击一条关系边，展示关系证据和对应 wiki link。
9. 打开问答页，提问：“本项目为什么需要知识图谱？”
10. 展示回答和引用来源。
11. 打开分享管理弹窗，展示分享链接、二维码、密码、有效期和访问统计。

### 19.2 示例问题

- 本项目的核心目标是什么？
- RAG 和知识图谱分别起什么作用？
- 当前 MVP 不做哪些功能？
- 为什么问答必须显示引用来源？
- 知识资产统计包含哪些指标？

## 20. 风险与应对

| 风险 | 表现 | 应对 |
| --- | --- | --- |
| 文档解析不稳定 | PDF 乱码、DOC 转换失败、DOCX 表格丢失 | Demo 资料提前筛选，解析失败进入可重试状态 |
| OCR 质量不稳定 | 扫描件模糊、图片倾斜、识别错误 | 前端提示清晰度要求，保存 OCR 置信度并标记低置信度片段 |
| ASR 质量不稳定 | 背景噪声、多人说话、口音导致转写错误 | 限制音频时长，保存时间戳，低置信度转写提示回听原音频 |
| 模型输出 JSON 不稳定 | 抽取结果解析失败 | 使用严格 schema、JSON repair、失败重试 |
| 概念重复过多 | 图谱混乱 | 增加 canonical_name、别名表和归一化步骤 |
| Wiki 页面质量不稳定 | 页面冗长、重复或没有来源 | 固定页面模板、frontmatter、source_chunk_ids 和 link lint |
| 链接质量差 | 断链、孤立页、无意义链接 | 双格式链接校验、孤立页检测、低置信度链接隐藏 |
| 关系质量低 | 边太多或不可信 | 关系类型枚举、置信度阈值、默认隐藏低置信度 |
| 图谱过密 | 用户看不清 | Top-N、筛选、隐藏低权重边 |
| 问答编造 | 回答没有依据 | 强制引用、资料不足策略、只基于检索片段 |
| 模型成本超预期 | 多次重复抽取和 embedding | 缓存、限制文件数量、重试次数、控制 chunk 数 |
| 分享链接误公开 | 用户把含隐私资料的知识库公开 | 分享前二次确认，默认不下载原文件，支持密码、有效期和关闭分享 |
| 演示现场网络问题 | API 调用失败 | 准备已处理好的演示数据和缓存结果 |

## 21. 待确认问题

这些问题不阻塞 MVP，但进入正式开发前需要确认：

1. 模型服务预算上限和 API Key 归属。
2. LLM Wiki 页面是否允许用户手动编辑，还是只由系统编译生成。
3. 演示资料是否全部可公开展示。
4. 后续是否要部署到公网。
5. 是否需要保留上传原文件，还是只保留解析文本。
6. 是否需要对问答效果做量化评估。

## 22. 附录：MVP 配置建议

### 22.1 `.env.example` 示例

下面内容是可提交的 `.env.example`，只能放占位值，不能放真实 API Key。

```bash
APP_ENV=development
DATABASE_URL=postgresql+asyncpg://notelink:notelink@localhost:5432/notelink
REDIS_URL=redis://localhost:6379/0
JWT_SECRET=replace_me
ACCESS_TOKEN_EXPIRE_MINUTES=30
PROJECT_ROOT=/Users/mychanging/Desktop/notelink
KB_DATA_DIR=/Users/mychanging/Desktop/notelink/data/kbs

MODEL_ROUTER_CONFIG=/Users/mychanging/Desktop/notelink/config/model-router.yaml
DEFAULT_CHAT_PROFILE=chat.deepseek_v4_pro
DEFAULT_EXTRACT_PROFILE=chat.deepseek_v4_pro
DEFAULT_FAST_PROFILE=chat.deepseek_v4_flash
DEFAULT_EMBEDDING_PROFILE=embedding.qwen3_8b_4096
DEFAULT_RERANK_PROFILE=rerank.qwen3_8b

SILICONFLOW_BASE_URL=https://api.siliconflow.cn/v1
SILICONFLOW_API_KEY=replace_me
DEEPSEEK_BASE_URL=https://api.deepseek.com/v1
DEEPSEEK_API_KEY=optional_replace_me
ZHIPU_BASE_URL=https://open.bigmodel.cn/api/paas/v4
ZHIPU_API_KEY=optional_replace_me

CHAT_MODEL=deepseek-ai/DeepSeek-V4-Pro
EXTRACT_MODEL=deepseek-ai/DeepSeek-V4-Pro
FALLBACK_CHAT_MODEL=deepseek-ai/DeepSeek-V4-Flash
EMBEDDING_MODEL=Qwen/Qwen3-Embedding-8B
EMBEDDING_DIMENSIONS=4096
RERANK_MODEL=Qwen/Qwen3-Reranker-8B
OCR_PROVIDER=aliyun
OCR_MODEL=aliyun-ocr
ASR_PROVIDER=aliyun
ASR_MODEL=aliyun-asr

MAX_FILE_SIZE_MB=20
MAX_AUDIO_SIZE_MB=100
MAX_AUDIO_DURATION_MINUTES=60
MAX_FILES_PER_UPLOAD=5
DEFAULT_TOP_K=8
GRAPH_MIN_CONFIDENCE=0.45
WIKI_LINK_MIN_CONFIDENCE=0.45
SHARE_BASE_URL=https://example.com
SHARE_DEFAULT_THEME=default
```

本地真正运行时使用项目根目录 `.env.local`。`.env.local` 不提交 Git，但后续 AI、Celery、FastAPI 和测试脚本都必须优先加载它：

```bash
# /Users/mychanging/Desktop/notelink/.env.local
SILICONFLOW_API_KEY=<real_siliconflow_key>
DEEPSEEK_API_KEY=<optional_real_deepseek_key>
ZHIPU_API_KEY=<optional_real_zhipu_key>
ALIYUN_OCR_API_KEY=<optional_real_aliyun_ocr_key>
ALIYUN_ASR_API_KEY=<optional_real_aliyun_asr_key>
```

密钥加载规则：

- 启动脚本加载顺序：系统环境变量 > `.env.local` > `.env`。
- `.env` 仅用于 CI 或默认非密配置；敏感 Key 必须放在 `.env.local` 或部署环境变量中。
- `.env.example` 只作为模板，不参与运行时加载，避免 `replace_me` 被当成真实配置。
- `.env.local` 必须加入 `.gitignore`。
- 任何日志、异常、agent step、测试报告都必须对 Key 做掩码，只允许显示前后 4 位。
- 测试脚本如果发现 `SILICONFLOW_API_KEY` 缺失，需要直接失败并提示补齐 `.env.local`，不能静默跳过模型 smoke test。

`scripts/check_env.py` 最小契约：

- 必填：`DATABASE_URL`、`REDIS_URL`、`JWT_SECRET`、`MODEL_ROUTER_CONFIG`、`SILICONFLOW_API_KEY`、`DEFAULT_CHAT_PROFILE`、`DEFAULT_EMBEDDING_PROFILE`、`DEFAULT_RERANK_PROFILE`。
- 拒绝占位值：`replace_me`、`optional_replace_me`、`xxx`、空字符串。
- 输出时对所有 `*_KEY`、`*_SECRET`、`*_TOKEN` 掩码，只显示前后 4 位。
- 如果 `.env.example` 被运行时加载，直接报错。

### 22.2 一把跑通命令

```bash
# 0. 在项目根目录准备本地密钥
cd /Users/mychanging/Desktop/notelink
cp .env.example .env.local
# 手动把真实 API Key 填入 .env.local；不要写入 spec 或提交 Git

# 1. 加载本地环境变量
set -a
source .env.local
set +a

# 2. infra
docker compose up -d postgres redis

# 3. backend
cd /Users/mychanging/Desktop/notelink/backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/check_env.py
alembic upgrade head
pytest

# 4. 模型连通性 smoke test
python scripts/check_model_router.py --profile chat.deepseek_v4_pro --prompt "ping"
python scripts/check_model_router.py --profile embedding.qwen3_8b_4096 --text "NoteLink smoke test"
python scripts/check_model_router.py --profile rerank.qwen3_8b --query "NoteLink" --documents "NoteLink is a knowledge graph app" "unrelated text"
python scripts/check_hermes_runtime.py --print-version
python scripts/check_hermes_runtime.py --check-skill llm-wiki
python scripts/check_hermes_runtime.py --profile chat.deepseek_v4_pro --wiki-path /tmp/notelink-hermes-smoke
python scripts/check_model_router.py --role wiki_compile --expect-sticky

# 5. celery worker, keep this terminal running
celery -A app.workers.celery_app worker --loglevel=info

# 6. backend api, in another terminal
cd /Users/mychanging/Desktop/notelink/backend
source .venv/bin/activate
uvicorn app.main:app --reload --port 8000

# 7. frontend, in another terminal
cd /Users/mychanging/Desktop/notelink/frontend
npm install
npm test
npm run dev
```

### 22.3 一把跑通测试验收

一把跑通不只是启动成功，还必须完成以下检查：

| 测试 | 命令或方式 | 通过标准 |
| --- | --- | --- |
| 环境变量检查 | `python scripts/check_env.py` | 必需变量存在，Key 被掩码输出 |
| 数据库迁移 | `alembic upgrade head` | PostgreSQL schema 和 pgvector 初始化成功 |
| 后端单元测试 | `pytest` | 全部通过 |
| 前端测试 | `npm test` | 全部通过 |
| Chat smoke test | `check_model_router.py --profile chat.deepseek_v4_pro` | 返回短文本，记录 provider/model/profile |
| Embedding smoke test | `check_model_router.py --profile embedding.qwen3_8b_4096` | 返回 4096 维向量 |
| Rerank smoke test | `check_model_router.py --profile rerank.qwen3_8b` | 返回排序结果和 relevance score |
| 上传链路 | 上传文本型 PDF/扫描件/音频样本 | 文档状态能到 `ready` |
| Wiki 链路 | 触发 LLM Wiki 编译 | `index.md`、来源页、概念页生成 |
| 图谱链路 | 打开图谱页 | 节点边可见，可搜索，可点击溯源 |
| 问答链路 | 提一个资料内问题 | 回答带引用，不编造 |
| 分享链路 | 创建分享链接 | 分享页可只读访问，二维码/密码/有效期可用 |
| 分享安全 | 密码错误连续尝试、无 `share_nonce` POST | 触发 `RATE_LIMITED` 或 `SHARE_NONCE_INVALID` |

### 22.4 最小演示数据要求

为了保证 Demo 效果，建议准备：

- 3 到 5 份资料。
- 至少包含 1 份文本型文档、1 份扫描版 PDF 或图片、1 段音频。
- 总文本量 1 万到 5 万字。
- 每份资料主题相关，但角度不同。
- 至少包含 30 个可识别概念。
- 至少包含 20 条可解释关系。
- 提前准备 5 个资料内问题和 2 个资料外问题。

## 23. 附录：核心对象 TypeScript 类型

```ts
export type DocumentStatus =
  | 'uploaded'
  | 'parsing'
  | 'ocr_processing'
  | 'transcribing'
  | 'parsed'
  | 'embedding'
  | 'embedded'
  | 'extracting'
  | 'wiki_compiling'
  | 'link_building'
  | 'graph_building'
  | 'ready'
  | 'failed'
  | 'deleted';

export type SourceType =
  | 'pdf_text'
  | 'pdf_ocr'
  | 'doc'
  | 'docx'
  | 'markdown'
  | 'txt'
  | 'image_ocr'
  | 'audio_transcript';

export interface KnowledgeBase {
  id: string;
  title: string;
  description?: string;
  tags?: string[];
  color?: string;
  updated_at: string;
  stats: KnowledgeBaseStats;
}

export interface KnowledgeBaseStats {
  document_count: number;
  chunk_count: number;
  concept_count: number;
  wiki_page_count?: number;
  wiki_link_count?: number;
  relation_count: number;
  graph_density?: number;
  topic_distribution?: Array<{ topic: string; count: number }>;
}

export interface DocumentItem {
  id: string;
  knowledge_base_id: string;
  filename: string;
  file_ext: string;
  source_type: SourceType;
  size_bytes: number;
  duration_seconds?: number;
  status: DocumentStatus;
  error_message?: string;
  chunk_count: number;
  concept_count: number;
  wiki_page_count?: number;
  wiki_link_count?: number;
  relation_count: number;
  created_at: string;
}

export interface GraphNode {
  id: string;
  wiki_page_id?: string;
  label: string;
  type: string;
  summary?: string;
  frequency: number;
  degree: number;
  weight: number;
  x: number;
  y: number;
  pinned: boolean;
  cluster_id?: string;
  label_priority: number;
}

export interface GraphEdge {
  id: string;
  wiki_link_id?: string;
  source: string;
  target: string;
  type: string;
  label: string;
  confidence: number;
  weight: number;
}

export interface WikiPage {
  id: string;
  knowledge_base_id: string;
  concept_id?: string;
  title: string;
  slug: string;
  page_type: 'index' | 'entity' | 'concept' | 'topic' | 'method' | 'source';
  relative_path: string;
  markdown: string;
  aliases?: string[];
  source_chunk_ids: string[];
  confidence: number;
  in_link_count: number;
  out_link_count: number;
  lint_status: 'unchecked' | 'ok' | 'warning' | 'error';
  updated_at: string;
}

export interface WikiLink {
  id: string;
  source_page_id: string;
  target_page_id?: string;
  target_slug: string;
  anchor_text: string;
  link_type:
    | 'mentions'
    | 'explains'
    | 'prerequisite'
    | 'applies_to'
    | 'contrasts'
    | 'contains'
    | 'source_summary';
  wikilink: string;
  markdown_link: string;
  source_chunk_ids: string[];
  confidence: number;
  is_broken: boolean;
}

export interface Citation {
  chunk_id: string;
  document_id: string;
  filename: string;
  page_start?: number;
  page_end?: number;
  time_start?: number;
  time_end?: number;
  ocr_confidence?: number;
  section_path?: string;
  snippet: string;
}

export interface ShareLink {
  id: string;
  knowledge_base_id: string;
  share_token: string;
  share_url: string;
  share_scope: 'kb_overview' | 'wiki_graph' | 'graph_only';
  theme: 'default' | 'academic' | 'dark' | 'minimal';
  has_password: boolean;
  expires_at?: string;
  status: 'active' | 'disabled' | 'expired';
  view_count: number;
  first_viewed_at?: string;
  last_viewed_at?: string;
}

export interface QaResult {
  id: string;
  question: string;
  answer: string;
  insufficient: boolean;
  citations: Citation[];
  wiki_references?: Pick<WikiPage, 'id' | 'title' | 'slug'>[];
  created_at: string;
}
```

## 24. 附录：LLM Wiki 方案参考

本 Spec 中“链接构建工具”采用 Karpathy LLM Wiki 思路，并做了适合 NoteLink 的产品化改造：

- Andrej Karpathy 的 LLM Wiki gist：强调 wiki 是 Markdown 文件、互链结构清晰、可以用 git 获得版本历史；NoteLink 借鉴这种知识库构建方式，但图谱查看由自己的 Web 前端实现。
- Hermes Agent 官方文档：作为 NoteLink 的核心 agent 框架参考，使用其 skills、toolsets、plugins 和 skill config 能力承载 LLM Wiki 工作流。
- Hermes Agent `llm-wiki` 插件：把 LLM Wiki 具体化为内置 skill/plugin，强调 `SCHEMA.md`、`index.md`、`log.md`、raw 不可变、YAML frontmatter、Ingest/Query/Lint、页面阈值、source drift 和健康检查。
- Hermes PR #5100 / #5635：#5100 是早期讨论，#5635 是合并实现；插件路径为 `skills/research/llm-wiki/SKILL.md`。NoteLink MVP 使用隔离进程环境变量 `WIKI_PATH` 指向单个知识库根目录，避免并发任务共享全局配置。
- NoteLink 的取舍：保留 RAG 和向量检索作为证据召回层，但把“可维护的知识结构”放在 LLM Wiki 编译层中；图谱从 wiki pages/wiki links 派生，避免一次性抽取出的关系边难以维护。

参考链接：

- https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f
- https://hermes-agent.nousresearch.com/docs/
- https://hermes-agent.nousresearch.com/docs/user-guide/features/overview/
- https://hermes-agent.nousresearch.com/docs/user-guide/features/tools/
- https://hermes-agent.nousresearch.com/docs/zh-Hans/user-guide/skills/bundled/research/research-llm-wiki
- https://github.com/NousResearch/hermes-agent/tree/main/skills/research/llm-wiki
- https://github.com/NousResearch/hermes-agent/pull/5635
