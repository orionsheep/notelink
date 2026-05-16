from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sqlalchemy import select

from app.db.models import KnowledgeBase
from app.db.session import SessionLocal
from app.services.semantic_wiki_service import repair_kb_semantics, semantic_lint_payload


async def main() -> None:
    parser = argparse.ArgumentParser(description="Repair NoteLink LLM Wiki semantic structure.")
    parser.add_argument("--all", action="store_true", help="Repair every knowledge base.")
    parser.add_argument("--kb-id", action="append", default=[], help="Repair one knowledge base id. Can repeat.")
    parser.add_argument("--mode", choices=["rules", "hybrid"], default="hybrid")
    parser.add_argument("--lint-only", action="store_true")
    args = parser.parse_args()

    async with SessionLocal() as db:
        if args.all:
            kb_ids = (await db.execute(select(KnowledgeBase.id).order_by(KnowledgeBase.updated_at.desc()))).scalars().all()
        else:
            kb_ids = args.kb_id
        if not kb_ids:
            parser.error("provide --all or --kb-id")

        reports = []
        for kb_id in kb_ids:
            if args.lint_only:
                reports.append({"kb_id": kb_id, "semantic": await semantic_lint_payload(db, kb_id)})
            else:
                report = await repair_kb_semantics(db, kb_id, mode=args.mode)
                reports.append(report.as_dict())
        print(json.dumps({"reports": reports}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
