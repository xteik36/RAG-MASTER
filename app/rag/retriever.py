"""
Quản lý truy xuất tài liệu từ FAISS Vector DB (Singleton Cache).
"""

import os
from pathlib import Path
from typing import Dict, List, Optional
from langchain_community.vectorstores import FAISS

from app.core.config import PATH_FILE, PATH_VECTOR_DB, TOP_K, logger
from app.rag.context import format_context
from app.rag.embeddings import check_index_info, get_embedding_model

_vector_db: Optional[FAISS] = None
_retriever = None


def get_retriever():
    """Nạp FAISS vector store một lần duy nhất (singleton) và trả về retriever."""
    global _vector_db, _retriever
    if _retriever is None:
        db_path_str = str(PATH_VECTOR_DB)
        if not os.path.exists(db_path_str):
            error_msg = f"Vector DB chưa tồn tại tại '{db_path_str}'. Hãy chạy scripts/build_vector_db.py trước."
            logger.error(error_msg)
            raise FileNotFoundError(error_msg)

        check_index_info(db_path_str)
        embedding_model = get_embedding_model()
        logger.info("Đang load FAISS index từ '%s' ...", db_path_str)
        _vector_db = FAISS.load_local(
            db_path_str,
            embedding_model,
            allow_dangerous_deserialization=True,
        )
        logger.info("FAISS index đã load thành công với %d vectors.", _vector_db.index.ntotal)

        _retriever = _vector_db.as_retriever(
            search_type="similarity",
            search_kwargs={"k": TOP_K},
        )
    return _retriever


def _relative_source(source: str) -> str:
    """Chuẩn hoá nguồn về đường dẫn tương đối trong thư mục data (index cũ lưu đường dẫn tuyệt đối)."""
    if not source:
        return ""
    if not os.path.isabs(source):
        return source.replace("\\", "/")
    try:
        return Path(source).resolve().relative_to(Path(PATH_FILE).resolve()).as_posix()
    except ValueError:
        return os.path.basename(source)


def search_chunks_from_queries(queries: List[str], retriever) -> List[Dict[str, str]]:
    """Tìm chunks tài liệu từ FAISS, bỏ trùng nội dung, trả về [{"source": đường dẫn tương đối trong data/, "content": ...}]."""
    seen_contents = set()
    chunks: List[Dict[str, str]] = []

    for query in queries:
        for doc in retriever.invoke(query):
            content = doc.page_content.strip()
            # Deduplicate tránh lặp text gửi LLM
            if content and content not in seen_contents:
                seen_contents.add(content)
                source = doc.metadata.get("source", "")
                chunks.append({
                    "source": _relative_source(source),
                    "content": content,
                })

    logger.info("Tìm thấy %d chunks tài liệu độc lập từ FAISS.", len(chunks))
    return chunks


def search_document_from_queries(queries: List[str], retriever) -> str:
    """Tìm kiếm chunks tài liệu từ FAISS và trả về context dạng chuỗi."""
    return format_context(search_chunks_from_queries(queries, retriever))
