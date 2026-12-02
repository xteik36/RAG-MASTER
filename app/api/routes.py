"""
FastAPI Router cho các endpoints của Legal ChatBot: /health, /ask, /session/{id}.
"""

import os
from typing import Optional
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from app.core.config import (
    LLM_MODEL,
    LLM_PROVIDER,
    POWER_AUTOMATE_URL,
    PATH_VECTOR_DB,
    logger,
)
from app.rag.pipeline import (
    ask_pipeline,
    memory_store,
)

router = APIRouter()


# ── Models ───────────────────────────────────────────────────────────────
class AskRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000, description="Nội dung câu hỏi của người dùng")
    session_id: Optional[str] = Field(default="default", description="ID phiên trò chuyện để ghi nhớ ngữ cảnh")


class AskResponse(BaseModel):
    answer: str
    reformulated_question: str
    session_id: str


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
        "service": "Pháp Luật Việt Nam ChatBot",
        "version": "2.0.0",
    }


@router.post("/ask", response_model=AskResponse, summary="Gửi câu hỏi và nhận giải đáp pháp luật")
async def ask_question(req: AskRequest):
    """
    Tiếp nhận câu hỏi từ người dùng, chạy qua RAG Pipeline:
    Kiểm tra phạm vi -> Làm rõ câu hỏi -> Đa truy vấn -> FAISS -> LLM.
    """
    user_msg = req.message.strip()
    if not user_msg:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Câu hỏi không được để trống.",
        )

    session_id = req.session_id or "default"

    try:
        result = ask_pipeline(user_msg, session_id=session_id)
        return AskResponse(
            answer=result["answer"],
            reformulated_question=result["reformulated_question"],
            session_id=session_id,
        )
    except TimeoutError as e:
        logger.error("Timeout khi xử lý câu hỏi: %s", str(e))
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="Power Automate không phản hồi. Vui lòng thử lại sau.",
        )
    except FileNotFoundError as e:
        logger.error("Không tìm thấy Vector DB: %s", str(e))
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Vector DB chưa tồn tại. Hãy chạy scripts/build_vector_db.py trước.",
        )
    except ConnectionError as e:
        logger.error("Lỗi kết nối API: %s", str(e))
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Không thể kết nối đến dịch vụ xử lý câu trả lời.",
        )
    except Exception as e:
        logger.error("Lỗi nội bộ khi xử lý pipeline: %s", str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Đã xảy ra lỗi khi xử lý yêu cầu. Vui lòng thử lại.",
        )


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
