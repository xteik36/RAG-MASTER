"""
Kiểm thử nguồn trích dẫn, sự kiện từng bước và các endpoint /ask, /ask/stream, /feedback.

LLM và FAISS được giả lập; chỉ dựng router API nên không cần langchain, torch hay vector DB.
"""

import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import routes
from app.rag import pipeline
from app.rag.context import EXCERPT_MAX_CHARS, build_sources, format_context
from app.rag.pipeline import ask_pipeline, memory_store, run_pipeline_events
from app.rag.prompts import CONTENT_NOT_FOUND_REJECTION, OFF_TOPIC_REJECTION
from tests.test_chat import LEGAL_CHUNKS, FakeLLM


@pytest.fixture(autouse=True)
def clear_memory():
    for sid in ("a1", "a2", "api"):
        memory_store.clear(sid)
    yield


@pytest.fixture
def fake_rag(monkeypatch):
    def install(llm: FakeLLM, chunks=None):
        monkeypatch.setattr(pipeline, "call_llm", llm)
        monkeypatch.setattr(pipeline, "retrieve_chunks", lambda queries: LEGAL_CHUNKS if chunks is None else chunks)
        return llm

    return install


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(routes.router)
    return TestClient(app)


def parse_sse(text: str):
    """Tách luồng SSE thành [(event, data_dict)]."""
    events = []
    for block in text.strip().split("\n\n"):
        name, data = None, None
        for line in block.splitlines():
            if line.startswith("event: "):
                name = line[len("event: "):]
            elif line.startswith("data: "):
                data = json.loads(line[len("data: "):])
        events.append((name, data))
    return events


# ── Nguồn trích dẫn ──────────────────────────────────────────────────────
def test_build_sources_groups_by_file_and_shortens_excerpts():
    long_text = "từ " * 300
    chunks = [
        {"source": "luat a.pdf", "content": "Điều 1."},
        {"source": "luat_b.pdf", "content": long_text},
        {"source": "luat a.pdf", "content": "Điều 2."},
        {"source": "", "content": "không rõ nguồn"},
    ]
    sources = build_sources(chunks)

    assert [s["file"] for s in sources] == ["luat a.pdf", "luat_b.pdf"]
    assert sources[0]["excerpts"] == ["Điều 1.", "Điều 2."]
    assert sources[0]["url"] == "/documents/luat%20a.pdf"
    excerpt = sources[1]["excerpts"][0]
    assert excerpt.endswith("…") and len(excerpt) <= EXCERPT_MAX_CHARS + 1


def test_sources_in_topic_folders_keep_path_in_url_but_show_file_name():
    chunks = [{"source": "hinh_su/bo luat hinh su.pdf", "content": "Điều 173. Tội trộm cắp tài sản."}]

    source = build_sources(chunks)[0]
    assert source["file"] == "bo luat hinh su.pdf"
    assert source["url"] == "/documents/hinh_su/bo%20luat%20hinh%20su.pdf"
    # LLM chỉ thấy tên file, không thấy folder
    assert format_context(chunks).startswith("[Nguồn: bo luat hinh su.pdf]")


def test_grounded_answer_includes_sources(fake_rag):
    fake_rag(FakeLLM(grounded="YES"))
    res = ask_pipeline("Những hành vi nào bị nghiêm cấm?", session_id="a1")
    assert res["sources"][0]["file"] == "phap_lenh_phong_chong_mai_dam_2003.pdf"
    assert "Điều 4" in res["sources"][0]["excerpts"][0]


@pytest.mark.parametrize(
    "question, grounded, expected",
    [
        ("Viết cho tôi một bài thơ", "YES", OFF_TOPIC_REJECTION),
        ("Thủ tục đăng ký kết hôn thế nào?", "NO", CONTENT_NOT_FOUND_REJECTION),
    ],
)
def test_rejections_have_no_sources(fake_rag, question, grounded, expected):
    fake_rag(FakeLLM(grounded=grounded))
    res = ask_pipeline(question, session_id="a1")
    assert res["answer"] == expected
    assert res["sources"] == []


# ── Sự kiện từng bước ────────────────────────────────────────────────────
def test_events_follow_pipeline_order(fake_rag):
    fake_rag(FakeLLM(grounded="YES", condensed="Mức phạt đối với hành vi mua dâm?"))

    first = list(run_pipeline_events("Những hành vi nào bị nghiêm cấm?", session_id="a2"))
    assert [e.get("step", e["type"]) for e in first] == ["multi_query", "retrieve", "grounding", "generate", "result"]
    assert all(e["label"] for e in first if e["type"] == "step")

    # Lượt sau có lịch sử nên có thêm bước viết lại câu hỏi
    follow = list(run_pipeline_events("Mức phạt là bao nhiêu?", session_id="a2"))
    assert follow[0]["step"] == "reformulate"
    assert follow[-1]["reformulated_question"] == "Mức phạt đối với hành vi mua dâm?"


# ── Endpoint ─────────────────────────────────────────────────────────────
def test_ask_endpoint_returns_sources(client, fake_rag):
    fake_rag(FakeLLM(grounded="YES"))
    resp = client.post("/ask", json={"message": "Những hành vi nào bị nghiêm cấm?", "session_id": "api"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["session_id"] == "api"
    assert body["sources"][0]["url"].startswith("/documents/")


def test_ask_stream_sends_steps_then_result(client, fake_rag):
    fake_rag(FakeLLM(grounded="YES"))
    resp = client.post("/ask/stream", json={"message": "Những hành vi nào bị nghiêm cấm?", "session_id": "api"})
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/event-stream")

    events = parse_sse(resp.text)
    assert [name for name, _ in events] == ["step", "step", "step", "step", "result"]
    result = events[-1][1]
    assert "Điều 4" in result["answer"]
    assert result["session_id"] == "api"
    assert result["sources"]


def test_ask_stream_reports_llm_error_as_event(client, monkeypatch):
    def broken_llm(prompt):
        raise ConnectionError("dịch vụ lỗi")

    monkeypatch.setattr(pipeline, "call_llm", broken_llm)
    resp = client.post("/ask/stream", json={"message": "Những hành vi nào bị nghiêm cấm?", "session_id": "api"})

    events = parse_sse(resp.text)
    assert events[-1][0] == "error"
    assert events[-1][1]["status"] == 502
    # Không lộ chi tiết lỗi nội bộ ra giao diện
    assert "dịch vụ lỗi" not in events[-1][1]["message"]


def test_ask_rejects_blank_message(client):
    assert client.post("/ask/stream", json={"message": "   "}).status_code == 422


def test_feedback_is_appended_as_json_line(client, tmp_path, monkeypatch):
    target = tmp_path / "logs" / "feedback.jsonl"
    monkeypatch.setattr(routes, "FEEDBACK_FILE", target)
    payload = {"session_id": "api", "question": "Câu hỏi?", "answer": "Trả lời.", "rating": "down"}

    assert client.post("/feedback", json=payload).json() == {"status": "ok"}
    assert client.post("/feedback", json={**payload, "rating": "up"}).status_code == 200

    lines = [json.loads(line) for line in target.read_text(encoding="utf-8").splitlines()]
    assert [r["rating"] for r in lines] == ["down", "up"]
    assert lines[0]["question"] == "Câu hỏi?" and "time" in lines[0]


def test_feedback_rejects_unknown_rating(client):
    payload = {"session_id": "api", "question": "Q", "answer": "A", "rating": "meh"}
    assert client.post("/feedback", json=payload).status_code == 422
