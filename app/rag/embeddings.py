"""
Mô hình Embedding dùng chung cho build index và truy xuất (Singleton Cache).

Chọn bằng EMBEDDINGS_PROVIDER:
- huggingface: sentence-transformers chạy trên máy (mặc định).
- openai_compatible: API /v1/embeddings theo chuẩn OpenAI (OpenAI, Ollama, ...).

Thông tin embedding đã dùng để build được ghi vào faiss_index/embeddings.json; khi nạp index
mà cấu hình khác thì báo lỗi để build lại, tránh so sánh vector của hai model khác nhau.
"""

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.core import config
from app.core.config import logger

try:  # Kế thừa interface của LangChain khi có (không bắt buộc cho test đơn vị)
    from langchain_core.embeddings import Embeddings as _EmbeddingsBase
except ImportError:  # pragma: no cover
    _EmbeddingsBase = object

INDEX_INFO_FILE = "embeddings.json"

_embedding_model: Optional[Any] = None


class IndexMismatchError(RuntimeError):
    """faiss_index/ được build bằng embedding khác với cấu hình hiện tại."""


class OpenAICompatibleEmbeddings(_EmbeddingsBase):
    """Gọi API /v1/embeddings theo chuẩn OpenAI, chia lô và chuẩn hoá vector (cosine)."""

    def __init__(self, model: str, base_url: str, api_key: str = "", batch_size: int = 64,
                 timeout: int = 120, client: Any = None):
        self.model = model
        self.batch_size = max(1, batch_size)
        if client is None:
            from openai import OpenAI

            # Ollama không cần key thật nhưng SDK yêu cầu một giá trị khác rỗng
            client = OpenAI(base_url=base_url, api_key=api_key or "not-needed", timeout=timeout, max_retries=2)
        self._client = client

    @staticmethod
    def _normalize(vector: List[float]) -> List[float]:
        norm = math.sqrt(sum(x * x for x in vector))
        return [x / norm for x in vector] if norm else list(vector)

    def _embed(self, texts: List[str]) -> List[List[float]]:
        try:
            from openai import APIError, APITimeoutError
        except ImportError:  # client được truyền vào (test) khi chưa cài SDK
            APIError = APITimeoutError = ()

        try:
            response = self._client.embeddings.create(model=self.model, input=texts)
        except APITimeoutError:
            raise TimeoutError("Dịch vụ embedding không phản hồi. Vui lòng thử lại sau.")
        except APIError as e:
            # Không log nội dung lỗi đầy đủ để tránh lộ thông tin nhạy cảm
            logger.error("Lỗi gọi embedding API: %s", type(e).__name__)
            raise ConnectionError("Không thể gọi dịch vụ embedding. Kiểm tra cấu hình EMBEDDINGS_* trong .env.")
        data = sorted(response.data, key=lambda d: d.index)
        return [self._normalize(list(d.embedding)) for d in data]

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        vectors: List[List[float]] = []
        for start in range(0, len(texts), self.batch_size):
            vectors.extend(self._embed(texts[start:start + self.batch_size]))
        return vectors

    def embed_query(self, text: str) -> List[float]:
        return self._embed([text])[0]


def create_embedding_model() -> Any:
    """Tạo embedding model theo EMBEDDINGS_PROVIDER (không cache)."""
    if config.EMBEDDINGS_PROVIDER == "openai_compatible":
        logger.info("Dùng embedding API '%s' (openai_compatible).", config.EMBEDDINGS_MODEL)
        return OpenAICompatibleEmbeddings(
            model=config.EMBEDDINGS_MODEL,
            base_url=config.EMBEDDINGS_BASE_URL,
            api_key=config.EMBEDDINGS_API_KEY,
            batch_size=config.EMBEDDINGS_BATCH_SIZE,
            timeout=config.LLM_TIMEOUT,
        )

    import torch
    from langchain_huggingface import HuggingFaceEmbeddings

    device = "cuda" if torch.cuda.is_available() else "cpu"
    logger.info("Đang khởi tạo HuggingFaceEmbeddings ('%s') trên thiết bị '%s'...", config.EMBEDDINGS_MODEL, device)
    model = HuggingFaceEmbeddings(
        model_name=config.EMBEDDINGS_MODEL,
        model_kwargs={"device": device},
        encode_kwargs={"normalize_embeddings": True},
    )
    logger.info("Khởi tạo HuggingFaceEmbeddings thành công.")
    return model


def get_embedding_model() -> Any:
    """Nạp embedding model một lần duy nhất (singleton)."""
    global _embedding_model
    if _embedding_model is None:
        _embedding_model = create_embedding_model()
    return _embedding_model


# ── Thông tin embedding của index ─────────────────────────────────────────
def current_embedding_info() -> Dict[str, str]:
    return {"provider": config.EMBEDDINGS_PROVIDER, "model": config.EMBEDDINGS_MODEL}


def write_index_info(index_dir: str, dimension: int) -> None:
    info = {**current_embedding_info(), "dimension": dimension}
    path = Path(index_dir) / INDEX_INFO_FILE
    path.write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")


def check_index_info(index_dir: str) -> None:
    """Báo lỗi nếu index được build bằng provider/model khác cấu hình hiện tại."""
    path = Path(index_dir) / INDEX_INFO_FILE
    if not path.exists():
        logger.warning(
            "Không có %s trong '%s' (index build bằng phiên bản cũ); không kiểm tra được embedding.",
            INDEX_INFO_FILE, index_dir,
        )
        return
    built = json.loads(path.read_text(encoding="utf-8"))
    current = current_embedding_info()
    if (built.get("provider"), built.get("model")) != (current["provider"], current["model"]):
        raise IndexMismatchError(
            f"faiss_index được build bằng embedding {built.get('provider')}/{built.get('model')} "
            f"nhưng cấu hình hiện tại là {current['provider']}/{current['model']}. "
            "Xoá faiss_index/ rồi chạy lại scripts/build_vector_db.py."
        )
