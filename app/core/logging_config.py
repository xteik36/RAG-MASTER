"""
Cấu hình Logging an toàn với UTF-8 cho Windows và các hệ điều hành khác.
"""

import sys
import logging

# Thiết lập UTF-8 cho stdout/stderr trên Windows
if sys.platform.startswith("win"):
    try:
        if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
            sys.stdout.reconfigure(encoding="utf-8")
        if sys.stderr.encoding and sys.stderr.encoding.lower() != "utf-8":
            sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass


class SafeUtf8StreamHandler(logging.StreamHandler):
    """Handler ghi log an toàn với ký tự Unicode/Tiếng Việt trên mọi nền tảng."""
    def emit(self, record):
        try:
            msg = self.format(record)
            stream = self.stream
            stream.write(msg + self.terminator)
            self.flush()
        except UnicodeEncodeError:
            msg = record.getMessage().encode("utf-8", errors="replace").decode("utf-8")
            self.stream.write(msg + self.terminator)
            self.flush()
        except Exception:
            self.handleError(record)


def get_logger(name: str = "legal-chatbot") -> logging.Logger:
    """Khởi tạo hoặc lấy logger có gắn SafeUtf8StreamHandler."""
    logger_instance = logging.getLogger(name)
    if not logger_instance.handlers:
        logger_instance.setLevel(logging.INFO)
        handler = SafeUtf8StreamHandler(sys.stdout)
        handler.setFormatter(
            logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
        )
        logger_instance.addHandler(handler)
    return logger_instance


logger = get_logger("legal-chatbot")
