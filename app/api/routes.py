"""
FastAPI Router cho các endpoints của Legal ChatBot: /health, /ask, /ask/stream, /feedback, /session/{id}.
"""

import json
import os
import threading
from datetime import datetime, timezone
from typing import Any, Dict, Iterator, List, Literal, Optional, Tuple

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.core.config import (
    BASE_DIR,
    EMBEDDINGS_MODEL,
    EMBEDDINGS_PROVIDER,
    LLM_MODEL,
    LLM_PROVIDER,
    POWER_AUTOMATE_URL,
    PATH_VECTOR_DB,
    logger,
)
from app.rag.embeddings import IndexMismatchError
from app.rag.pipeline import (
    ask_pipeline,
    memory_store,
    run_pipeline_events,
)

router = APIRouter()

FEEDBACK_FILE = BASE_DIR / "logs" / "feedback.jsonl"
_feedback_lock = threading.Lock()


# ── Models ───────────────────────────────────────────────────────────────
class AskRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000, description="Nội dung câu hỏi của người dùng")
    session_id: Optional[str] = Field(default="default", description="ID phiên trò chuyện để ghi nhớ ngữ cảnh")


class Source(BaseModel):
    file: str
    url: str
    excerpts: List[str]


class AskResponse(BaseModel):
    answer: str
    reformulated_question: str
    session_id: str
    sources: List[Source] = Field(default_factory=list)


class FeedbackRequest(BaseModel):
    session_id: str = Field(..., max_length=100)
    question: str = Field(..., max_length=4000)
    answer: str = Field(..., max_length=20000)
    rating: Literal["up", "down"]


# ── Endpoints ────────────────────────────────────────────────────────────
@router.get("/health", summary="Kiểm tra trạng thái hệ thống")
async def health_check():
    """Kiểm tra sức khỏe hệ thống, trạng thái Vector DB và cấu hình LLM."""
    vector_db_exists = os.path.exists(str(PATH_VECTOR_DB))
    if LLM_PROVIDER == "power_automate":
        llm_configured = bool(POWER_AUTOMATE_URL)
        llm_model = "power-automate-flow"
    else:
        llm_configured = bool(LLM_MODEL)
        llm_model = LLM_MODEL
    return {
        "status": "ok",
        "vector_db_ready": vector_db_exists,
        "llm_provider": LLM_PROVIDER,
        "llm_model": llm_model,
        "llm_configured": llm_configured,
        "embeddings_provider": EMBEDDINGS_PROVIDER,
        "embeddings_model": EMBEDDINGS_MODEL,
        "service": "Pháp Luật Việt Nam ChatBot",
        "version": "2.0.0",
    }


def _error_for(exc: Exception) -> Tuple[int, str]:
    """Ánh xạ lỗi của pipeline sang (mã HTTP, thông báo cho người dùng)."""
    if isinstance(exc, TimeoutError):
        logger.error("Timeout khi xử lý câu hỏi: %s", str(exc))
        return status.HTTP_504_GATEWAY_TIMEOUT, "Dịch vụ LLM không phản hồi kịp. Vui lòng thử lại sau."
    if isinstance(exc, IndexMismatchError):
        logger.error("Index không khớp embedding: %s", str(exc))
        return status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)
    if isinstance(exc, FileNotFoundError):
        logger.error("Không tìm thấy Vector DB: %s", str(exc))
        return (
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Vector DB chưa tồn tại. Hãy chạy scripts/build_vector_db.py trước.",
        )
    if isinstance(exc, ConnectionError):
        logger.error("Lỗi kết nối API: %s", str(exc))
        return status.HTTP_502_BAD_GATEWAY, "Không thể kết nối đến dịch vụ xử lý câu trả lời."
    logger.error("Lỗi nội bộ khi xử lý pipeline: %s", str(exc))
    return status.HTTP_500_INTERNAL_SERVER_ERROR, "Đã xảy ra lỗi khi xử lý yêu cầu. Vui lòng thử lại."


def _validated(req: AskRequest) -> Tuple[str, str]:
    user_msg = req.message.strip()
    if not user_msg:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Câu hỏi không được để trống.",
        )
    return user_msg, req.session_id or "default"


# Hàm đồng bộ: FastAPI chạy trong threadpool nên lời gọi LLM không chặn event loop.
@router.post("/ask", response_model=AskResponse, summary="Gửi câu hỏi và nhận giải đáp pháp luật")
def ask_question(req: AskRequest):
    """
    Tiếp nhận câu hỏi từ người dùng, chạy qua RAG Pipeline:
    Kiểm tra phạm vi -> Làm rõ câu hỏi -> Đa truy vấn -> FAISS -> LLM.
    """
    user_msg, session_id = _validated(req)
    try:
        result = ask_pipeline(user_msg, session_id=session_id)
    except Exception as e:
        code, message = _error_for(e)
        raise HTTPException(status_code=code, detail=message)
    return AskResponse(session_id=session_id, **result)


def _sse(event: str, data: Dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post("/ask/stream", summary="Hỏi đáp có báo tiến trình từng bước (Server-Sent Events)")
def ask_question_stream(req: AskRequest):
    """
    Giống /ask nhưng trả về text/event-stream:
    `step` cho từng bước xử lý, rồi một `result` (cùng dữ liệu với /ask) hoặc một `error`.
    """
    user_msg, session_id = _validated(req)

    def events() -> Iterator[str]:
        try:
            for event in run_pipeline_events(user_msg, session_id=session_id):
                if event["type"] == "step":
                    yield _sse("step", {"step": event["step"], "label": event["label"]})
                else:
                    payload = {k: v for k, v in event.items() if k != "type"}
                    payload["session_id"] = session_id
                    yield _sse("result", payload)
        except Exception as e:
            code, message = _error_for(e)
            yield _sse("error", {"status": code, "message": message})

    # Generator đồng bộ được Starlette chạy trong threadpool.
    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/feedback", summary="Ghi nhận đánh giá 👍/👎 cho câu trả lời")
def submit_feedback(req: FeedbackRequest):
    """Ghi một dòng JSON vào logs/feedback.jsonl để dùng cho đánh giá sau này."""
    record = {
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        **req.model_dump(),
    }
    FEEDBACK_FILE.parent.mkdir(parents=True, exist_ok=True)
    with _feedback_lock, FEEDBACK_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    logger.info("Đã ghi feedback '%s' cho session '%s'.", req.rating, req.session_id)
    return {"status": "ok"}


@router.delete("/session/{session_id}", summary="Xóa phiên trò chuyện")
async def reset_session(session_id: str):
    """Xóa lịch sử hội thoại của một session cụ thể (Reset Chat)."""
    memory_store.clear(session_id)
    logger.info("Đã xóa lịch sử hội thoại cho session '%s'.", session_id)
    return {
        "status": "success",
        "message": f"Đã xóa lịch sử hội thoại cho phiên {session_id}",
        "session_id": session_id,
    }
