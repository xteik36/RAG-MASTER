"""
Lớp gọi LLM dùng chung cho pipeline.

Hỗ trợ hai nhà cung cấp, chọn bằng biến môi trường LLM_PROVIDER:
- openai_compatible: API theo chuẩn OpenAI Chat Completions (OpenRouter, Ollama, Groq, ...).
- power_automate: HTTP trigger của Power Automate Flow.
"""

from app.core import config
from app.core.config import logger
from app.services.power_automate import call_power_automate

_client = None


def _get_client():
    """Tạo OpenAI client một lần (import trễ để không bắt buộc cài openai khi dùng Power Automate)."""
    global _client
    if _client is None:
        from openai import OpenAI

        _client = OpenAI(
            base_url=config.LLM_BASE_URL,
            # Ollama không cần key thật nhưng SDK yêu cầu một giá trị khác rỗng
            api_key=config.LLM_API_KEY or "not-needed",
            timeout=config.LLM_TIMEOUT,
            max_retries=2,
        )
    return _client


def _call_openai_compatible(prompt: str) -> str:
    from openai import APIError, APITimeoutError

    client = _get_client()
    logger.info("Đang gọi LLM '%s' (timeout=%ds)...", config.LLM_MODEL, config.LLM_TIMEOUT)
    try:
        response = client.chat.completions.create(
            model=config.LLM_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=config.LLM_TEMPERATURE,
        )
    except APITimeoutError:
        logger.error("LLM timeout sau %ds.", config.LLM_TIMEOUT)
        raise TimeoutError("LLM không phản hồi. Vui lòng thử lại sau.")
    except APIError as e:
        # Không log nội dung lỗi đầy đủ để tránh lộ thông tin nhạy cảm
        logger.error("Lỗi gọi LLM: %s", type(e).__name__)
        raise ConnectionError("Không thể gọi dịch vụ LLM. Vui lòng kiểm tra cấu hình LLM_* trong .env.")

    usage = response.usage.total_tokens if response.usage else "?"
    logger.info("LLM trả lời xong (model=%s, tokens=%s).", response.model, usage)
    if not response.choices:
        return ""
    return (response.choices[0].message.content or "").strip()


def call_llm(prompt: str) -> str:
    """Gửi một prompt tới LLM đã cấu hình và trả về văn bản trả lời."""
    if config.LLM_PROVIDER == "power_automate":
        return call_power_automate(prompt)
    return _call_openai_compatible(prompt)
