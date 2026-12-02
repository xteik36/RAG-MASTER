"""
Quản lý cấu hình tập trung cho hệ thống Legal ChatBot.
Tự động giải quyết đường dẫn tương đối dựa trên PROJECT_ROOT (BASE_DIR).
"""

import os
from pathlib import Path
from dotenv import load_dotenv

from app.core.logging_config import logger

# ── Xác định thư mục gốc của project (PROJECT_ROOT / BASE_DIR) ────────────
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# Nạp file .env từ thư mục gốc
env_path = BASE_DIR / ".env"
load_dotenv(dotenv_path=env_path)

# ── Cấu hình Power Automate API ──────────────────────────────────────────
# Hỗ trợ cả POWER_AUTOMATE_URL và API_KEY (tương thích ngược)
POWER_AUTOMATE_URL = os.getenv("POWER_AUTOMATE_URL") or os.getenv("API_KEY")
API_KEY = POWER_AUTOMATE_URL

try:
    POWER_AUTOMATE_TIMEOUT = int(os.getenv("POWER_AUTOMATE_TIMEOUT", "120"))
except ValueError:
    POWER_AUTOMATE_TIMEOUT = 120

# ── Cấu hình Mô hình & Đường dẫn dữ liệu ─────────────────────────────────
EMBEDDINGS_MODEL = os.getenv(
    "EMBEDDINGS_MODEL",
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
)

# Đường dẫn thư mục dữ liệu PDF và FAISS index (luôn là absolute path an toàn)
_env_path_file = os.getenv("PATH_FILE")
if _env_path_file:
    p = Path(_env_path_file)
    PATH_FILE = p if p.is_absolute() else (BASE_DIR / p).resolve()
else:
    PATH_FILE = (BASE_DIR / "data").resolve()

_env_vector_db = os.getenv("PATH_VECTOR_DB")
if _env_vector_db:
    p = Path(_env_vector_db)
    PATH_VECTOR_DB = p if p.is_absolute() else (BASE_DIR / p).resolve()
else:
    PATH_VECTOR_DB = (BASE_DIR / "faiss_index").resolve()

STATIC_DIR = (BASE_DIR / "static").resolve()

# ── Tham số RAG & Memory ────────────────────────────────────────────────
try:
    TOP_K = int(os.getenv("TOP_K", "5"))
except ValueError:
    TOP_K = 5

try:
    MAX_HISTORY_TURNS = int(os.getenv("MAX_HISTORY_TURNS", "10"))
except ValueError:
    MAX_HISTORY_TURNS = 10

# ── Cấu hình LLM ─────────────────────────────────────────────────────────
# LLM_PROVIDER:
#   - "openai_compatible": mọi API theo chuẩn OpenAI Chat Completions
#     (OpenRouter, Ollama, Groq, Gemini OpenAI-compatible, OpenAI...).
#   - "power_automate": gửi prompt tới HTTP trigger của Power Automate Flow.
# Nếu không đặt, chọn power_automate khi đã có POWER_AUTOMATE_URL, ngược lại openai_compatible.
LLM_PROVIDER = (
    os.getenv("LLM_PROVIDER")
    or ("power_automate" if POWER_AUTOMATE_URL else "openai_compatible")
).strip().lower()

LLM_BASE_URL = os.getenv("LLM_BASE_URL", "http://localhost:11434/v1")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "qwen2.5:7b")

try:
    LLM_TIMEOUT = int(os.getenv("LLM_TIMEOUT", str(POWER_AUTOMATE_TIMEOUT)))
except ValueError:
    LLM_TIMEOUT = 120

try:
    LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.1"))
except ValueError:
    LLM_TEMPERATURE = 0.1

# ── Cấu hình Embedding ─────────────────────────────────────────────────
# EMBEDDINGS_PROVIDER:
#   - "huggingface": chạy model sentence-transformers trên máy (mặc định, không cần key).
#   - "openai_compatible": gọi API /v1/embeddings theo chuẩn OpenAI (OpenAI, Ollama, ...).
# Đổi provider hoặc model thì phải build lại faiss_index/ (vector của model khác không so sánh được).
EMBEDDINGS_PROVIDER = os.getenv("EMBEDDINGS_PROVIDER", "huggingface").strip().lower()
EMBEDDINGS_BASE_URL = os.getenv("EMBEDDINGS_BASE_URL", "http://localhost:11434/v1")
EMBEDDINGS_API_KEY = os.getenv("EMBEDDINGS_API_KEY", "")

try:
    EMBEDDINGS_BATCH_SIZE = max(1, int(os.getenv("EMBEDDINGS_BATCH_SIZE", "64")))
except ValueError:
    EMBEDDINGS_BATCH_SIZE = 64

# ── Validate cấu hình cơ bản ──────────────────────────────────────────
if EMBEDDINGS_PROVIDER not in {"huggingface", "openai_compatible"}:
    logger.warning("EMBEDDINGS_PROVIDER='%s' không hợp lệ, dùng 'huggingface'.", EMBEDDINGS_PROVIDER)
    EMBEDDINGS_PROVIDER = "huggingface"

if LLM_PROVIDER not in {"openai_compatible", "power_automate"}:
    logger.warning("LLM_PROVIDER='%s' không hợp lệ, dùng 'openai_compatible'.", LLM_PROVIDER)
    LLM_PROVIDER = "openai_compatible"

if LLM_PROVIDER == "power_automate" and not POWER_AUTOMATE_URL:
    logger.warning("CẢNH BÁO: LLM_PROVIDER=power_automate nhưng chưa cấu hình POWER_AUTOMATE_URL trong .env!")
