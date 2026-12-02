"""
Script xây dựng / load Vector DB từ tài liệu PDF.
Chạy: python scripts/build_vector_db.py
"""

import os
import sys
from pathlib import Path

# Đảm bảo có thể import package app khi chạy trực tiếp từ thư mục bất kỳ
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from langchain_community.document_loaders import DirectoryLoader, UnstructuredFileLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import FAISS
from langchain_community.vectorstores.utils import DistanceStrategy

from app.core.config import PATH_FILE, PATH_VECTOR_DB, logger
from app.rag.embeddings import check_index_info, create_embedding_model, write_index_info


def chunkings(path_data: str):
    """Load tài liệu (PDF, DOCX...) trong thư mục và các folder chủ đề con, rồi chia nhỏ thành chunks."""
    path_data_str = str(path_data)
    logger.info("Đang load tài liệu từ '%s' ...", path_data_str)
    loader = DirectoryLoader(
        path=path_data_str,
        glob="**/*.*",  # gồm cả folder chủ đề con (data/hinh_su/, data/dan_su/...)
        loader_cls=UnstructuredFileLoader,
        show_progress=True,
        use_multithreading=True,
    )
    data = loader.load()
    base = Path(path_data_str).resolve()
    for doc in data:
        # Lưu đường dẫn tương đối (vd: hinh_su/bo_luat.pdf) để index không phụ thuộc máy
        # và giao diện mở đúng file qua /documents/<đường dẫn>.
        rel = Path(doc.metadata["source"]).resolve().relative_to(base)
        doc.metadata["source"] = rel.as_posix()
        doc.metadata["topic"] = rel.parts[0] if len(rel.parts) > 1 else ""
    logger.info("Đã load %d tài liệu.", len(data))

    separators = [
        "\nCHƯƠNG ",
        "\nMục ",
        "\nĐiều ",
        "\n\\d+\\. ",
        "\n[a-z]\\) ",
        "\n\n",
        "\n",
        " ",
        "",
    ]
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=1200,
        chunk_overlap=200,
        add_start_index=True,
        strip_whitespace=True,
        separators=separators,
    )
    chunks = text_splitter.split_documents(data)
    logger.info("Đã chia thành %d chunks.", len(chunks))
    return chunks


def load_vector_db(
    chunks=None,
    embeddings_model=None,
    path_vector_db=PATH_VECTOR_DB,
):
    """Load vector DB từ disk nếu có, nếu không thì tạo mới từ chunks."""
    path_db_str = str(path_vector_db)
    if os.path.exists(path_db_str):
        check_index_info(path_db_str)
        logger.info("Đang load Vector DB từ '%s' ...", path_db_str)
        vector_db = FAISS.load_local(
            path_db_str,
            embeddings_model,
            allow_dangerous_deserialization=True,
        )
    else:
        if chunks is None:
            raise ValueError("Không tìm thấy Vector DB và không có chunks để tạo mới.")
        logger.info("Đang tạo Vector DB mới ...")
        vector_db = FAISS.from_documents(
            documents=chunks,
            embedding=embeddings_model,
            distance_strategy=DistanceStrategy.COSINE,
        )
        vector_db.save_local(path_db_str)
        write_index_info(path_db_str, vector_db.index.d)
        logger.info("Đã lưu Vector DB tại '%s'.", path_db_str)
    return vector_db


def main():
    # Cùng một cấu hình embedding với lúc truy xuất (EMBEDDINGS_PROVIDER / EMBEDDINGS_MODEL)
    embedding_model = create_embedding_model()

    chunks = chunkings(path_data=PATH_FILE)

    vector_db = load_vector_db(
        chunks=chunks,
        embeddings_model=embedding_model,
        path_vector_db=PATH_VECTOR_DB,
    )

    logger.info("✅ Build Vector DB hoàn tất! Tổng số vectors: %d", vector_db.index.ntotal)


if __name__ == "__main__":
    main()
