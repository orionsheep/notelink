from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.errors import ApiError
from app.model_gateway.openai_compatible import OpenAICompatibleGateway
from app.model_gateway.router import ModelRouter


async def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile")
    parser.add_argument("--role")
    parser.add_argument("--prompt", default="ping")
    parser.add_argument("--text")
    parser.add_argument("--query")
    parser.add_argument("--documents", nargs="*")
    parser.add_argument("--expect-sticky", action="store_true")
    args = parser.parse_args()
    try:
        router = ModelRouter()
        gateway = OpenAICompatibleGateway()
        if args.role:
            first = router.select_for_role(args.role, sticky_key="smoke-run")
            second = router.select_for_role(args.role, sticky_key="smoke-run")
            payload = {
                "role": args.role,
                "profile": first.profile_id,
                "provider": first.provider,
                "model": first.model,
                "sticky_ok": first.profile_id == second.profile_id,
                "mode": "mock" if first.mock else "real",
            }
            if args.expect_sticky and not payload["sticky_ok"]:
                raise ApiError("MODEL_ERROR", "sticky routing did not keep one profile", 500)
            print(json.dumps(payload, ensure_ascii=False, indent=2))
            return 0
        if not args.profile:
            parser.error("--profile or --role required")
        profile = router.get_profile(args.profile)
        if profile.capability == "chat":
            result = await gateway.chat(profile, args.prompt)
        elif profile.capability == "embedding":
            result = await gateway.embed(profile, [args.text or "NoteLink smoke test"])
            result = {k: v for k, v in result.items() if k != "embeddings"} | {"vector_length": 4096}
        elif profile.capability == "rerank":
            docs = args.documents or ["NoteLink is a knowledge graph app", "unrelated text"]
            result = await gateway.rerank(profile, args.query or "NoteLink", docs)
        else:
            raise ApiError("MODEL_ERROR", f"unsupported capability {profile.capability}", 500)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except ApiError as exc:
        print(json.dumps({"error": exc.code, "message": exc.message}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))

