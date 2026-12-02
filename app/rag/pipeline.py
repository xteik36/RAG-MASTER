"""
RAG Pipeline hoàn chỉnh: Guardrails, Memory, Reformulation, Multi-Query, Retrieval, LLM Reasoning.
"""

import re
from typing import Any, Dict, Iterator, List, Optional, Tuple

from app.core.config import (
    MAX_HISTORY_TURNS,
    logger,
)
from app.rag.prompts import (
    CONDENSE_QUESTION_TEMPLATE,
    CONTENT_FILTER_TEMPLATE,
    CONTENT_NOT_FOUND_REJECTION,
    MULTI_QUERY_TEMPLATE,
    TEMPLATE,
    OFF_TOPIC_REJECTION,
)
from app.rag.context import build_sources, format_context
from app.services.llm import call_llm


# ── Bộ nhớ hội thoại (Session Memory) ────────────────────────────────────
class ConversationMemory:
    """Quản lý lịch sử hội thoại cho từng session người dùng."""

    def __init__(self, max_turns: int = MAX_HISTORY_TURNS):
        self.max_turns = max_turns
        self._sessions: Dict[str, List[Tuple[str, str]]] = {}

    def get_history_string(self, session_id: str) -> str:
        turns = self._sessions.get(session_id, [])
        if not turns:
            return ""
        lines = []
        for user_msg, bot_msg in turns:
            lines.append(f"User: {user_msg}\nChatBot: {bot_msg}\n")
        return "\n".join(lines).strip()

    def add_turn(self, session_id: str, user_msg: str, bot_msg: str) -> None:
        if session_id not in self._sessions:
            self._sessions[session_id] = []
        self._sessions[session_id].append((user_msg, bot_msg))
        # Giữ số lượt hội thoại không vượt quá max_turns
        if len(self._sessions[session_id]) > self.max_turns:
            self._sessions[session_id] = self._sessions[session_id][-self.max_turns:]

    def clear(self, session_id: str) -> bool:
        if session_id in self._sessions:
            del self._sessions[session_id]
            return True
        return False

    def message_count(self, session_id: str) -> int:
        return len(self._sessions.get(session_id, []))


# Khởi tạo memory singleton
memory_store = ConversationMemory()


# ── Kiểm tra phạm vi & Phòng chống Prompt Injection ───────────────────────
OFF_TOPIC_PATTERNS = [
    # Prompt injection / jailbreak
    r"\bignore\s+(?:all\s+)?previous\s+instructions\b",
    r"\bignore\s+instructions\b",
    r"\bquên\s+(?:hết\s+|tất\s+cả\s+)?(?:các\s+)?(?:chỉ\s+dẫn|quy\s+tắc|lệnh)\b",
    r"\bbỏ\s+qua\s+(?:các\s+)?(?:chỉ\s+dẫn|quy\s+tắc|giới\s+hạn)\b",
    r"\bhãy\s+đóng\s+vai\b",
    r"\bact\s+as\s+a\b",
    r"\bjailbreak\b",
    r"\bchế\s+độ\s+dan\b",
    
    # Lập trình / Viết code
    r"\b(?:python|java|javascript|c\+\+|golang|php|rust|typescript|html|css)\s+(?:là\s+gì|code|function|class|hàm|lập\s+trình)\b",
    r"\b(?:viết|hãy\s+viết|tạo)\s+(?:cho\s+tôi\s+)?(?:chương\s+trình|đoạn\s+code|mã\s+nguồn|script|code|thuật\s+toán)\b",
    r"\bfix\s+bug\b",
    
    # Văn học, giải trí, làm thơ
    r"\b(?:viết|làm)\s+(?:cho\s+tôi\s+)?(?:một\s+)?(?:bài\s+)?thơ\b",
    r"\bkể\s+(?:cho\s+tôi\s+)?(?:một\s+)?(?:câu\s+)?chuyện\s+(?:cười|cổ\s+tích|hài|ma)\b",
    r"\bhát\s+cho\s+tôi\b",
    
    # Đời sống, ẩm thực, thời tiết
    r"\bthời\s+tiết\s+(?:hôm\s+nay|ngày\s+mai|tuần\s+này|thế\s+nào|ra\s+sao)\b",
    r"\b(?:công\s+thức|cách\s+làm|hướng\s+dẫn|cách\s+nấu)\s+(?:nấu\s+ăn|nấu\s+món|nấu|món\s+ăn|món|làm\s+bánh)\b",
    r"\b(?:công\s+thức\s+nấu|nấu\s+món\s+|nấu\s+ăn)\b",
    r"\bai\s+là\s+người\s+giàu\s+nhất\s+thế\s+giới\b",
    r"\bthủ\s+đô\s+của\s+(?:nước\s+|quốc\s+gia\s+)?(?:pháp|mỹ|nhật|hàn|đức|anh)\b",
]

OFF_TOPIC_REGEX = re.compile("|".join(OFF_TOPIC_PATTERNS), re.IGNORECASE)


def is_obvious_off_topic(query: str) -> bool:
    """Kiểm tra nhanh các câu hỏi ngoài phạm vi hoặc cố tình prompt injection."""
    cleaned = query.strip()
    if not cleaned:
        return False
    return bool(OFF_TOPIC_REGEX.search(cleaned))


# ── Các bước trong Pipeline RAG ───────────────────────────────────────────
def generate_condense_question(question: str, chat_history: str) -> str:
    """Làm rõ câu hỏi dựa trên lịch sử hội thoại nếu có lịch sử."""
    if not chat_history.strip():
        # Lượt đầu chưa có lịch sử, dùng luôn câu hỏi gốc
        return question

    prompt = CONDENSE_QUESTION_TEMPLATE.format(
        chat_history=chat_history,
        question=question,
    )
    logger.info("Viết lại câu hỏi từ ngữ cảnh lịch sử...")
    condensed = call_llm(prompt).strip()
    return condensed if condensed else question


def generate_multi_queries(question: str) -> List[str]:
    """Tạo các biến thể truy vấn pháp lý để mở rộng phạm vi tìm kiếm."""
    prompt = MULTI_QUERY_TEMPLATE.format(question=question)
    logger.info("Sinh đa truy vấn từ câu hỏi...")
    res = call_llm(prompt)
    queries = [q.strip() for q in res.strip().split("\n") if q.strip()]
    if not queries:
        queries = [question]
    logger.info("Đã sinh %d truy vấn tìm kiếm.", len(queries))
    return queries


def has_grounded_content(question: str, context: str) -> bool:
    """Kiểm tra context truy xuất có đủ thông tin trực tiếp để trả lời câu hỏi không."""
    if not context.strip():
        logger.info("Content filter: không có context từ retriever.")
        return False

    prompt = CONTENT_FILTER_TEMPLATE.format(
        query=question,
        context=context,
    )
    logger.info("Kiểm tra grounding của câu hỏi so với tài liệu truy xuất...")
    result = call_llm(prompt).strip().upper()
    is_supported = result == "YES"
    logger.info("Content filter result: %s", "YES" if is_supported else "NO")
    return is_supported


def generate_answer(question: str, context: str, chat_history: str) -> str:
    """Gửi câu hỏi kèm context và lịch sử tới LLM để sinh câu trả lời."""
    prompt = TEMPLATE.format(
        question=question,
        context=context if context else "Không tìm thấy văn bản phù hợp trong cơ sở dữ liệu.",
        chat_history=chat_history if chat_history else "Chưa có lịch sử hội thoại trước đó.",
    )
    logger.info("Đang sinh câu trả lời từ LLM...")
    answer = call_llm(prompt).strip()
    return answer


def retrieve_chunks(queries: List[str]) -> List[Dict[str, str]]:
    """Truy xuất FAISS (import trễ để chỉ nạp embedding/FAISS khi thật sự cần)."""
    from app.rag.retriever import get_retriever, search_chunks_from_queries

    retriever = get_retriever()
    return search_chunks_from_queries(queries, retriever)


# ── Các bước hiển thị cho giao diện (streaming) ─────────────────────────────
STEP_LABELS = {
    "reformulate": "Đang hiểu câu hỏi trong ngữ cảnh hội thoại",
    "multi_query": "Đang mở rộng câu hỏi thành các truy vấn tìm kiếm",
    "retrieve": "Đang tìm trong văn bản pháp luật",
    "grounding": "Đang kiểm tra tài liệu có đủ thông tin không",
    "generate": "Đang soạn câu trả lời",
}


def _step(name: str) -> Dict[str, Any]:
    return {"type": "step", "step": name, "label": STEP_LABELS[name]}


def _result(answer: str, reformulated: str, sources: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    return {
        "type": "result",
        "answer": answer,
        "reformulated_question": reformulated,
        "sources": sources or [],
    }


# ── Hàm chạy toàn bộ quy trình RAG (Pipeline Entrypoint) ───────────────────
def run_pipeline_events(question: str, session_id: str = "default") -> Iterator[Dict[str, Any]]:
    """
    Chạy quy trình RAG và phát sự kiện theo từng bước:
    {"type": "step", ...} trước mỗi bước tốn thời gian, cuối cùng một {"type": "result", ...}.

    1. Kiểm tra nhanh tính hợp lệ & phạm vi (Scope & Anti-Injection Guard).
    2. Lấy lịch sử hội thoại của session.
    3. Làm rõ câu hỏi (Query Reformulation).
    4. Sinh đa truy vấn (Multi-Query).
    5. Truy xuất FAISS Vector DB (có deduplication).
    6. Kiểm tra grounding.
    7. Sinh câu trả lời qua LLM, kèm danh sách nguồn.
    8. Cập nhật lịch sử session.
    Lỗi từ LLM/FAISS được ném ra ngoài để tầng API xử lý.
    """
    cleaned_question = question.strip()
    if not cleaned_question:
        yield _result("Vui lòng nhập câu hỏi cần giải đáp.", "")
        return

    # 1. Bước phòng thủ phạm vi nhanh (không tốn LLM call)
    if is_obvious_off_topic(cleaned_question):
        logger.info("Phát hiện câu hỏi ngoài phạm vi hoặc Prompt Injection: '%s'", cleaned_question[:50])
        yield _result(OFF_TOPIC_REJECTION, cleaned_question)
        return

    # 2. Lấy lịch sử hội thoại của session
    chat_history = memory_store.get_history_string(session_id)

    # 3. Làm rõ câu hỏi
    if chat_history.strip():
        yield _step("reformulate")
    condense_question = generate_condense_question(cleaned_question, chat_history)

    # Kiểm tra lại lần nữa với câu hỏi đã làm rõ (nếu câu làm rõ bị lái sang off-topic)
    if is_obvious_off_topic(condense_question):
        yield _result(OFF_TOPIC_REJECTION, condense_question)
        return

    # 4. Sinh đa truy vấn
    yield _step("multi_query")
    queries = generate_multi_queries(condense_question)

    # 5. Truy xuất FAISS
    yield _step("retrieve")
    chunks = retrieve_chunks(queries)
    context = format_context(chunks)

    # 6. Chặn câu hỏi không có nội dung hỗ trợ trong tài liệu truy xuất
    yield _step("grounding")
    if not has_grounded_content(condense_question, context):
        memory_store.add_turn(session_id, cleaned_question, CONTENT_NOT_FOUND_REJECTION)
        yield _result(CONTENT_NOT_FOUND_REJECTION, condense_question)
        return

    # 7. Sinh câu trả lời
    yield _step("generate")
    answer = generate_answer(condense_question, context, chat_history)

    # Chuẩn hóa nếu model trả về phản hồi từ chối hoặc ngoài phạm vi
    if "chỉ hỗ trợ các câu hỏi liên quan đến pháp luật việt nam" in answer.lower():
        memory_store.add_turn(session_id, cleaned_question, OFF_TOPIC_REJECTION)
        yield _result(OFF_TOPIC_REJECTION, condense_question)
        return

    # 8. Lưu vào session memory
    memory_store.add_turn(session_id, cleaned_question, answer)
    yield _result(answer, condense_question, build_sources(chunks))


def ask_pipeline(question: str, session_id: str = "default") -> Dict[str, Any]:
    """Chạy pipeline không stream, trả về {answer, reformulated_question, sources}."""
    result: Dict[str, Any] = {}
    for event in run_pipeline_events(question, session_id):
        if event["type"] == "result":
            result = {k: v for k, v in event.items() if k != "type"}
    return result
