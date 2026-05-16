---
        document_id: doc_generated_md_001
        ingested: 2026-05-14
        sha256: synthetic
        ---

        # NoteLink 项目总览

        NoteLink 是面向个人资料的可信知识资产化系统。它把上传资料转化为 LLM Wiki、知识图谱、资料问答和引用溯源。

        ## MVP 链路

        用户上传 DOCX、PDF、Markdown、TXT、图片和音频。系统会执行内容解析、OCR、ASR、chunk 切分、embedding、概念抽取、wiki 编译、link lint 和图谱构建。

        ## 关键关系

        - 向量检索是 RAG 的前置能力。
        - RAG 应用于资料问答。
        - 引用溯源约束回答不能编造。
        - LLM Wiki 是知识图谱的主要事实源。
