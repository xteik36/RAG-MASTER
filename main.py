"""
FastAPI Server Entrypoint cho Hệ Thống Legal ChatBot (Pháp Luật Việt Nam).
Chạy: python main.py
"""

import os
import sys
from pathlib import Path
from contextlib import asynccontextmanager

# Đảm bảo import được package app khi chạy trực tiếp
_PROJECT_ROOT = Path(__file__).resolve().parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.core.config import (
    PATH_FILE,
    PATH_VECTOR_DB,
    STATIC_DIR,
    logger,
)
from app.rag.retriever import get_retriever
from app.api.routes import router as api_router


# ── Lifespan Context: Nạp sẵn model khi khởi động ─────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("🚀 Đang khởi động Legal ChatBot Server...")
    try:
        if os.path.exists(str(PATH_VECTOR_DB)):
            logger.info("Đang nạp trước mô hình Embedding và Vector DB FAISS...")
            get_retriever()
            logger.info("✅ Nạp Vector DB thành công.")
        else:
            logger.warning("⚠️ Chưa tìm thấy Vector DB tại '%s'. Cần chạy scripts/build_vector_db.py.", PATH_VECTOR_DB)
    except Exception as e:
        logger.error("Lỗi khi nạp tài nguyên ban đầu: %s", str(e))
    yield
    logger.info("🛑 Đang tắt Legal ChatBot Server...")


app = FastAPI(
    title="⚖️ Legal ChatBot API",
    description="Hệ thống hỏi đáp và suy luận Pháp luật Việt Nam sử dụng RAG",
    version="2.0.0",
    lifespan=lifespan,
)

# ── CORS ─────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Gắn Router API (/health, /ask, /session/{id}) ────────────────────────
app.include_router(api_router)

# ── Static Files & Frontend ──────────────────────────────────────────────
# ── Văn bản gốc (PDF) để giao diện mở từ thẻ nguồn trích dẫn ──────────────
if PATH_FILE.exists():
    app.mount("/documents", StaticFiles(directory=str(PATH_FILE)), name="documents")

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/", include_in_schema=False)
    async def serve_index():
        index_file = STATIC_DIR / "index.html"
        if index_file.exists():
            return FileResponse(str(index_file))
        return {"message": "Legal ChatBot API is running. static/index.html not found."}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=False)
