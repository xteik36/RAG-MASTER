"""
Dịch vụ gọi Power Automate Flow API an toàn.
"""

import requests

from app.core.config import (
    POWER_AUTOMATE_URL,
    POWER_AUTOMATE_TIMEOUT,
    logger,
)


def call_power_automate(prompt: str) -> str:
    """
    Gửi prompt tới Power Automate Flow với đầy đủ kiểm tra lỗi an toàn.
    Không bao giờ để lộ URL webhook hoặc secret trong exception.
    """
    if not POWER_AUTOMATE_URL:
        raise ValueError("Chưa cấu hình POWER_AUTOMATE_URL (hoặc API_KEY) trong .env.")

    payload = {"prompt": prompt}
    logger.info("Đang gọi Power Automate Flow (timeout=%ds)...", POWER_AUTOMATE_TIMEOUT)

    try:
        response = requests.post(
            POWER_AUTOMATE_URL,
            json=payload,
            timeout=POWER_AUTOMATE_TIMEOUT,
        )

        if response.status_code != 200:
            logger.error("Power Automate trả về mã lỗi HTTP: %d", response.status_code)
            raise RuntimeError(f"Lỗi dịch vụ Power Automate (Mã phản hồi: {response.status_code}). Vui lòng thử lại.")

        try:
            data = response.json()
            if isinstance(data, dict):
                # Format chuẩn từ flow: {'msg': '...'}
                if "msg" in data:
                    return str(data["msg"])
                if "answer" in data:
                    return str(data["answer"])
                if "output" in data:
                    return str(data["output"])
                if "text" in data:
                    return str(data["text"])
            return str(data)
        except (ValueError, TypeError):
            # Fallback plain text nếu response không phải JSON
            return response.text.strip()

    except requests.exceptions.Timeout:
        logger.error("Power Automate timeout sau %ds.", POWER_AUTOMATE_TIMEOUT)
        raise TimeoutError("Power Automate không phản hồi. Vui lòng thử lại sau.")

    except requests.exceptions.RequestException as e:
        logger.error("Lỗi kết nối tới Power Automate: %s", type(e).__name__)
        raise ConnectionError("Không thể kết nối đến dịch vụ xử lý câu trả lời. Vui lòng kiểm tra đường truyền mạng hoặc cấu hình API.")
