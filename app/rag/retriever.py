"""
Quản lý truy xuất tài liệu từ FAISS Vector DB (Singleton Cache).
"""

import os
from typing import List, Optional
from langchain_community.vectorstores import FAISS

from app.core.config import PATH_VECTOR_DB, TOP_K, logger
from app.rag.embeddings import get_embedding_model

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


def search_document_from_queries(queries: List[str], retriever) -> str:
    """Tìm kiếm chunks tài liệu từ FAISS và loại bỏ trùng lặp nội dung."""
    seen_contents = set()
    collected_chunks = []

    for query in queries:
        retriever_result = retriever.invoke(query)
        for doc in retriever_result:
            content = doc.page_content.strip()
            # Deduplicate tránh lặp text gửi LLM
            if content and content not in seen_contents:
                seen_contents.add(content)
                source = doc.metadata.get("source", "")
                if source:
                    filename = os.path.basename(source)
                    collected_chunks.append(f"[Nguồn: {filename}]\n{content}")
                else:
                    collected_chunks.append(content)

    logger.info("Tìm thấy %d chunks tài liệu độc lập từ FAISS.", len(collected_chunks))
    return "\n\n---\n\n".join(collected_chunks)
