#!/usr/bin/env python3
"""Kelime Öğren - uygulama başlatıcısı.

Asıl uygulama kodu `src/main.py` içindedir. Bu dosya geriye dönük uyumluluk
ve doğrudan çalıştırma için ince bir başlatıcıdır.
"""

import os
import sys

_ROOT = os.path.dirname(os.path.abspath(__file__))
_SRC = os.path.join(_ROOT, "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

# Doğrudan çalıştırıldığında kullanıcı verisi proje kökündeki data/user altında kalsın
if not os.environ.get("KELIMEOGREN_DATA_DIR"):
    os.environ["KELIMEOGREN_DATA_DIR"] = os.path.join(_ROOT, "data", "user")

from main import *  # noqa: E402,F401,F403
from main import MainApp  # noqa: E402

if __name__ == "__main__":
    app = MainApp()
    app.run()
