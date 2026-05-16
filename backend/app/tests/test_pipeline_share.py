from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.api.routes_documents import should_process_inline
from app.tests.conftest import register_login

ROOT = Path(__file__).resolve().parents[3]


def test_real_model_processing_is_never_inline_even_if_eager_flag_is_set():
    settings = SimpleNamespace(
        inline_processing_enabled=False,
        notelink_celery_eager=True,
        notelink_mock_model=False,
        notelink_mock_external_services=False,
    )
    assert should_process_inline(settings) is False


def test_mock_processing_can_stay_inline_for_fast_local_smoke():
    settings = SimpleNamespace(
        inline_processing_enabled=True,
        notelink_celery_eager=True,
        notelink_mock_model=True,
        notelink_mock_external_services=True,
    )
    assert should_process_inline(settings) is True


@pytest.mark.asyncio
async def test_upload_pipeline_graph_qa_and_share(client):
    headers = await register_login(client)
    kb_resp = await client.post("/api/kb", json={"title": "NoteLink Demo"}, headers=headers)
    kb_id = kb_resp.json()["data"]["id"]
    fixture = ROOT / "test_data" / "fixtures" / "generated" / "01_project_overview.md"
    with fixture.open("rb") as fh:
        upload = await client.post(
            f"/api/kb/{kb_id}/documents",
            files={"files": ("01_project_overview.md", fh, "text/markdown")},
            headers=headers,
        )
    assert upload.status_code == 200, upload.text
    doc = upload.json()["data"]["documents"][0]
    assert doc["status"] in {"uploaded", "ready"}

    docs = await client.get(f"/api/kb/{kb_id}/documents")
    assert docs.status_code == 200
    assert docs.json()["data"][0]["status"] == "ready"

    wiki = await client.get(f"/api/kb/{kb_id}/wiki")
    assert wiki.status_code == 200
    pages = wiki.json()["data"]["pages"]
    assert len(pages) >= 20
    assert all(page["page_type"] != "source" for page in pages)
    vkey_pages = [page for page in pages if page["page_role"] == "vkey"]
    assert vkey_pages
    assert len(vkey_pages) != 1
    assert any(doc["id"] in (page.get("source_document_ids") or []) for page in vkey_pages)
    assert any(page["out_link_count"] > 0 for page in vkey_pages)
    assert any(page["in_link_count"] > 0 and page["out_link_count"] > 0 for page in pages)

    preview = await client.get(f"/api/documents/{doc['id']}/preview")
    assert preview.status_code == 200, preview.text
    preview_payload = preview.json()["data"]
    assert preview_payload["chunks"]
    assert preview_payload["raw_extract_path"].startswith("raw/extracted/")
    assert preview_payload["related_vkeys"]

    vkey_page = await client.get(f"/api/wiki/pages/{vkey_pages[0]['id']}")
    assert vkey_page.status_code == 200
    assert vkey_page.json()["data"]["page_role"] == "vkey"
    assert "[[" in vkey_page.json()["data"]["markdown"]

    lint = await client.post(f"/api/kb/{kb_id}/wiki/lint", headers=headers)
    assert lint.status_code == 200, lint.text
    assert lint.json()["data"]["broken_links"] == 0

    graph = await client.get(f"/api/kb/{kb_id}/graph?q=RAG")
    assert graph.status_code == 200
    payload = graph.json()["data"]
    assert payload["nodes"]
    assert payload["edges"]
    assert payload["focused_node_id"]

    center_page = next(page for page in vkey_pages if page["concept_id"])
    centered_graph = await client.get(
        f"/api/kb/{kb_id}/graph",
        params={"mode": "local", "center_wiki_page_id": center_page["id"], "depth": 2},
    )
    assert centered_graph.status_code == 200, centered_graph.text
    centered_payload = centered_graph.json()["data"]
    assert centered_payload["focused_node_id"] == center_page["concept_id"]
    assert centered_payload["stats"]["depth"] == 2
    assert centered_payload["stats"]["edge_count"] <= max(32, centered_payload["stats"]["node_count"] * 2)
    assert all(node["type"] not in {"source", "query"} for node in centered_payload["nodes"])
    assert any(node["wiki_page_id"] == center_page["id"] for node in centered_payload["nodes"])

    qa = await client.post(
        f"/api/kb/{kb_id}/qa",
        json={"question": "RAG 和知识图谱分别起什么作用？"},
        headers=headers,
    )
    assert qa.status_code == 200, qa.text
    qa_task_id = qa.json()["data"]["task_id"]
    qa_result = None
    for _ in range(20):
        runs = await client.get(f"/api/kb/{kb_id}/qa/runs", headers=headers)
        assert runs.status_code == 200, runs.text
        run = next((item for item in runs.json()["data"] if item["task_id"] == qa_task_id), None)
        if run and run["status"] == "succeeded":
            qa_result = run["result"]
            break
        await asyncio.sleep(0.05)
    assert qa_result is not None
    assert qa_result["insufficient"] is False
    assert qa_result["citations"]
    assert qa_result["wiki_references"]
    assert [item["tool"] for item in qa_result["tool_trace"]] == [
        "read_index",
        "search_vkeys",
        "search_raw_chunks",
        "read_vkeys",
        "write_query_page",
    ]

    outside = await client.post(
        f"/api/kb/{kb_id}/qa",
        json={"question": "这个项目能诊断疾病吗？"},
        headers=headers,
    )
    assert outside.status_code == 200
    outside_task_id = outside.json()["data"]["task_id"]
    outside_result = None
    for _ in range(20):
        runs = await client.get(f"/api/kb/{kb_id}/qa/runs", headers=headers)
        run = next((item for item in runs.json()["data"] if item["task_id"] == outside_task_id), None)
        if run and run["status"] == "succeeded":
            outside_result = run["result"]
            break
        await asyncio.sleep(0.05)
    assert outside_result["insufficient"] is True

    share = await client.post(
        f"/api/kb/{kb_id}/share",
        json={"share_scope": "wiki_graph", "theme": "academic", "password": "share-pass"},
        headers=headers,
    )
    assert share.status_code == 200, share.text
    token = share.json()["data"]["share_token"]
    locked = await client.get(f"/api/share/{token}")
    assert locked.status_code == 403
    assert locked.json()["error"]["code"] == "PASSWORD_REQUIRED"
    nonce = locked.json()["error"]["details"]["share_nonce"]

    bad_nonce = await client.post(f"/api/share/{token}/verify-password", json={"password": "share-pass", "share_nonce": "bad"})
    assert bad_nonce.status_code == 403
    assert bad_nonce.json()["error"]["code"] == "SHARE_NONCE_INVALID"

    verified = await client.post(
        f"/api/share/{token}/verify-password",
        json={"password": "share-pass", "share_nonce": nonce},
    )
    assert verified.status_code == 200, verified.text
    public = await client.get(f"/api/share/{token}")
    assert public.status_code == 200, public.text
    assert public.json()["data"]["graph"]["nodes"]


@pytest.mark.asyncio
async def test_upload_validation(client):
    headers = await register_login(client)
    kb_resp = await client.post("/api/kb", json={"title": "Validation"}, headers=headers)
    kb_id = kb_resp.json()["data"]["id"]
    bad = ROOT / "test_data" / "fixtures" / "negative" / "unsupported_dataset.csv"
    with bad.open("rb") as fh:
        response = await client.post(
            f"/api/kb/{kb_id}/documents",
            files={"files": ("unsupported_dataset.csv", fh, "text/csv")},
            headers=headers,
        )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "UNSUPPORTED_FILE_TYPE"


@pytest.mark.asyncio
async def test_share_password_rate_limit(client):
    headers = await register_login(client)
    kb_resp = await client.post("/api/kb", json={"title": "Rate Limit"}, headers=headers)
    kb_id = kb_resp.json()["data"]["id"]
    fixture = ROOT / "test_data" / "fixtures" / "generated" / "01_project_overview.md"
    with fixture.open("rb") as fh:
        await client.post(
            f"/api/kb/{kb_id}/documents",
            files={"files": ("01_project_overview.md", fh, "text/markdown")},
            headers=headers,
        )
    share = await client.post(
        f"/api/kb/{kb_id}/share",
        json={"share_scope": "wiki_graph", "theme": "academic", "password": "share-pass"},
        headers=headers,
    )
    token = share.json()["data"]["share_token"]
    for _ in range(5):
        locked = await client.get(f"/api/share/{token}")
        nonce = locked.json()["error"]["details"]["share_nonce"]
        wrong = await client.post(
            f"/api/share/{token}/verify-password",
            json={"password": "wrong-pass", "share_nonce": nonce},
        )
        assert wrong.status_code in {401, 429}
    locked = await client.get(f"/api/share/{token}")
    nonce = locked.json()["error"]["details"]["share_nonce"]
    limited = await client.post(
        f"/api/share/{token}/verify-password",
        json={"password": "share-pass", "share_nonce": nonce},
    )
    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "RATE_LIMITED"
