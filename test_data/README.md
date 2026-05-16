# NoteLink Test Data Fixtures

这套测试数据根据 `docs/NoteLink网站开发Spec细化版.md` 反向整理，覆盖正向 Demo、格式兼容、边界条件、失败路径、权限隔离、分享只读、删除清理和 AI 结果验收。

## 目录

| 路径 | 用途 |
| --- | --- |
| `fixtures/generated/` | 合成的正向上传样本，覆盖 PDF、DOCX、MD、Markdown、TXT、图片、音频等 MVP 支持格式；`.doc` 正向样本在 `fixtures/existing/` |
| `fixtures/existing/` | 从电脑 `Downloads/2026大创_知脉图谱_NoteLink_全套材料包/` 复制的真实 NoteLink 大创资料 |
| `fixtures/edge/` | 边界样本：重复内容、别名归一、长段落、短碎片、中文空格文件名、大小写扩展名、低质 OCR、单次 6 文件、单库 21 文件 |
| `fixtures/negative/` | 负向样本：空文件、损坏 PDF、超大文件、超长音频、不支持格式、噪声音频 |
| `fixtures/expected/` | 结构化 seed 数据和验收用例 JSON |
| `fixtures/manifest.json` | 全部文件清单、大小、hash、预期处理结果 |

## 快速使用

1. 正向上传链路：上传 `fixtures/generated/` 中任意 3 到 5 个文件，必须至少包含一个文本型文档、一个 OCR 文件、一个音频文件。
2. 真实 Demo 链路：上传 `fixtures/existing/` 中的 NoteLink 大创资料，再补一个 OCR 图片和一个音频文件。
3. 上传校验：使用 `fixtures/negative/` 验证错误码和错误提示。
4. 边界验证：使用 `fixtures/edge/` 验证去重、chunk、OCR 低置信度、批量上限、文档数量上限。
5. Mock/seed：使用 `fixtures/expected/notelink_seed_dataset.json` 给前后端联调或接口 mock 提供完整对象。

机器可读验收清单在 `fixtures/expected/acceptance_cases.json`。
