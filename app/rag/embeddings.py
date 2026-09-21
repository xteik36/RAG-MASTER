"""
Quản lý nạp mô hình HuggingFace Embedding (Singleton Cache).
"""

from typing import Optional
import torch
from langchain_huggingface import HuggingFaceEmbeddings

from app.core.config import EMBEDDINGS_MODEL, logger

_embedding_model: Optional[HuggingFaceEmbeddings] = None


def get_embedding_model() -> HuggingFaceEmbeddings:
    """Nạp embedding model một lần duy nhất (singleton), fallback CPU an toàn."""
    global _embedding_model
    if _embedding_model is None:
        device = "cuda" if torch.cuda.is_available() else "cpu"
        logger.info("Đang khởi tạo HuggingFaceEmbeddings ('%s') trên thiết bị '%s'...", EMBEDDINGS_MODEL, device)
        _embedding_model = HuggingFaceEmbeddings(
            model_name=EMBEDDINGS_MODEL,
            model_kwargs={"device": device},
            encode_kwargs={"normalize_embeddings": True},
        )
        logger.info("Khởi tạo HuggingFaceEmbeddings thành công.")
    return _embedding_model
