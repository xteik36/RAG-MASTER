"""
Xử lý chunks truy xuất: ghép context cho LLM và tạo danh sách nguồn trả về giao diện.

Module này không phụ thuộc langchain/FAISS để test đơn vị chạy nhẹ.
"""

from typing import Dict, List
from urllib.parse import quote

EXCERPT_MAX_CHARS = 400
DOCUMENTS_URL_PREFIX = "/documents"


def source_name(source: str) -> str:
    """Tên file từ đường dẫn tương đối, vd 'hinh_su/bo_luat.pdf' -> 'bo_luat.pdf'."""
    return source.replace("\\", "/").rsplit("/", 1)[-1]


def format_context(chunks: List[Dict[str, str]]) -> str:
    """Ghép chunks thành context gửi LLM, mỗi chunk có dòng [Nguồn: tên file] nếu biết file."""
    parts = []
    for chunk in chunks:
        if chunk.get("source"):
            parts.append(f"[Nguồn: {source_name(chunk['source'])}]\n{chunk['content']}")
        else:
            parts.append(chunk["content"])
    return "\n\n---\n\n".join(parts)


def _shorten(text: str, limit: int = EXCERPT_MAX_CHARS) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0]
    return cut + "…"


def build_sources(chunks: List[Dict[str, str]]) -> List[Dict[str, object]]:
    """Gom chunks theo file (giữ thứ tự xuất hiện) thành [{file, url, excerpts}].

    `source` là đường dẫn tương đối trong data/ (có thể gồm folder chủ đề); `file` chỉ là tên file.
    """
    by_file: Dict[str, Dict[str, object]] = {}
    for chunk in chunks:
        path = (chunk.get("source") or "").replace("\\", "/")
        if not path:
            continue
        if path not in by_file:
            by_file[path] = {
                "file": source_name(path),
                "url": f"{DOCUMENTS_URL_PREFIX}/{quote(path, safe='/')}",
                "excerpts": [],
            }
        by_file[path]["excerpts"].append(_shorten(chunk["content"]))
    return list(by_file.values())
