from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import httpx


ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "test_data" / "fixtures"


DEMO_FILES = [
    FIXTURES / "existing" / "NoteLink知脉图谱_项目申报研究与材料总案.docx",
    FIXTURES / "existing" / "NoteLink知脉图谱_网站开发Spec文档.docx",
    FIXTURES / "generated" / "05_text_pdf_semantic_search.pdf",
    FIXTURES / "generated" / "06_scanned_pdf_from_image.pdf",
    FIXTURES / "generated" / "07_asr_meeting_note.wav",
]

LEGACY_DOC = FIXTURES / "existing" / "河南省高等学校大学生创新训练项目申报表.doc"
UNSUPPORTED = FIXTURES / "negative" / "unsupported_dataset.csv"


def main() -> int:
    parser = argparse.ArgumentParser(description="Run NoteLink MVP acceptance smoke against a running backend.")
    parser.add_argument("--base-url", default="http://localhost:8001/api")
    parser.add_argument("--username", default="acceptance_smoke")
    parser.add_argument("--wait-seconds", type=int, default=180)
    args = parser.parse_args()
    result: dict = {"base_url": args.base_url, "mode": "black-box-api"}
    with httpx.Client(timeout=180) as client:
        username = args.username
        client.post(
            f"{args.base_url}/auth/register",
            json={"username": username, "name": "Acceptance Smoke", "password": "password123"},
        )
        login = client.post(f"{args.base_url}/auth/login", json={"username": username, "password": "password123"})
        login.raise_for_status()
        csrf = client.cookies.get("csrf_token")
        headers = {"X-CSRF-Token": csrf or ""}
        kb = client.post(f"{args.base_url}/kb", json={"title": "Acceptance Smoke"}, headers=headers).json()["data"]
        kb_id = kb["id"]

        result["unsupported"] = upload_one(client, args.base_url, kb_id, headers, UNSUPPORTED)["status_code"]
        demo_upload = upload_many(client, args.base_url, kb_id, headers, DEMO_FILES)
        result["demo_upload_status"] = demo_upload.status_code
        docs = wait_for_documents(client, args.base_url, kb_id, args.wait_seconds, expected_count=5)
        result["documents"] = {"total": len(docs), "ready": sum(1 for item in docs if item["status"] == "ready")}
        wiki = client.get(f"{args.base_url}/kb/{kb_id}/wiki").json()["data"]
        graph = client.get(f"{args.base_url}/kb/{kb_id}/graph?q=RAG").json()["data"]
        qa = client.post(
            f"{args.base_url}/kb/{kb_id}/qa",
            json={"question": "RAG 和知识图谱分别起什么作用？"},
            headers=headers,
        ).json()["data"]
        outside = client.post(
            f"{args.base_url}/kb/{kb_id}/qa",
            json={"question": "这个项目能诊断疾病吗？"},
            headers=headers,
        ).json()["data"]
        share = client.post(
            f"{args.base_url}/kb/{kb_id}/share",
            json={"share_scope": "wiki_graph", "theme": "academic", "password": "share-pass"},
            headers=headers,
        ).json()["data"]
        locked = client.get(f"{args.base_url}/share/{share['share_token']}").json()
        nonce = locked["error"]["details"]["share_nonce"]
        verified = client.post(
            f"{args.base_url}/share/{share['share_token']}/verify-password",
            json={"password": "share-pass", "share_nonce": nonce},
        ).json()["data"]
        public = client.get(f"{args.base_url}/share/{share['share_token']}").json()["data"]

        legacy_kb = client.post(f"{args.base_url}/kb", json={"title": "Legacy DOC"}, headers=headers).json()["data"]
        legacy = upload_one(client, args.base_url, legacy_kb["id"], headers, LEGACY_DOC)
        legacy_docs = wait_for_documents(client, args.base_url, legacy_kb["id"], args.wait_seconds, expected_count=1)

        result.update(
            {
                "wiki_pages": len(wiki["pages"]),
                "graph": graph["stats"],
                "qa_citations": len(qa["citations"]),
                "outside_insufficient": outside["insufficient"],
                "share_password_verified": verified["verified"],
                "share_nodes": len(public["graph"]["nodes"]),
                "legacy_doc": {
                    "upload_status": legacy["status_code"],
                    "final_status": legacy_docs[0]["status"],
                    "chunks": legacy_docs[0]["chunk_count"],
                    "error": legacy_docs[0]["error_message"],
                },
            }
        )

    checks = [
        result["unsupported"] == 400,
        result["demo_upload_status"] == 200,
        result["documents"]["total"] == 5,
        result["documents"]["ready"] >= 5,
        result["wiki_pages"] >= 20,
        result["graph"]["node_count"] >= 20,
        result["graph"]["edge_count"] >= 20,
        result["qa_citations"] >= 1,
        result["outside_insufficient"] is True,
        result["share_password_verified"] is True,
        result["share_nodes"] >= 20,
        result["legacy_doc"]["final_status"] in {"ready", "failed"},
        result["legacy_doc"]["final_status"] != "failed" or bool(result["legacy_doc"]["error"]),
    ]
    result["ok"] = all(checks)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


def upload_many(client: httpx.Client, base_url: str, kb_id: str, headers: dict[str, str], paths: list[Path]) -> httpx.Response:
    handles = []
    files = []
    try:
        for path in paths:
            handle = path.open("rb")
            handles.append(handle)
            files.append(("files", (path.name, handle, "application/octet-stream")))
        return client.post(f"{base_url}/kb/{kb_id}/documents", files=files, headers=headers)
    finally:
        for handle in handles:
            handle.close()


def upload_one(client: httpx.Client, base_url: str, kb_id: str, headers: dict[str, str], path: Path) -> dict:
    with path.open("rb") as handle:
        response = client.post(
            f"{base_url}/kb/{kb_id}/documents",
            files={"files": (path.name, handle, "application/octet-stream")},
            headers=headers,
        )
    try:
        payload = response.json()
    except Exception:
        payload = {"text": response.text[:500]}
    return {"status_code": response.status_code, "payload": payload}


def wait_for_documents(client: httpx.Client, base_url: str, kb_id: str, wait_seconds: int, expected_count: int) -> list[dict]:
    deadline = time.monotonic() + wait_seconds
    docs: list[dict] = []
    while time.monotonic() <= deadline:
        docs = client.get(f"{base_url}/kb/{kb_id}/documents").json()["data"]
        if len(docs) >= expected_count and all(item["status"] in {"ready", "failed"} for item in docs[:expected_count]):
            return docs
        time.sleep(2)
    return docs


if __name__ == "__main__":
    sys.exit(main())
