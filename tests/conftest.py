"""Cấu hình pytest: đảm bảo import được package `app` từ thư mục gốc."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
