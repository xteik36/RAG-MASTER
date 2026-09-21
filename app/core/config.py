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

LLM = os.getenv("LLM", "power-automate")
API_BASE_URL = os.getenv("API_BASE_URL", "")

# ── Validate cấu hình cơ bản ──────────────────────────────────────────
if not POWER_AUTOMATE_URL:
    logger.warning("CẢNH BÁO: Chưa cấu hình POWER_AUTOMATE_URL hoặc API_KEY trong .env!")
