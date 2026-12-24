#!/usr/bin/env python3
"""Kelime Öğren - uygulama başlatıcısı.

Asıl uygulama kodu `src/main.py` içindedir. Bu dosya geriye dönük uyumluluk
ve doğrudan çalıştırma için ince bir başlatıcıdır.
"""

import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
# Kaynak ağacında src/ bu dosyanın yanındadır; AppImage'da iki seviye yukarıdadır.
if os.path.isfile(os.path.join(_HERE, "src", "__init__.py")):
    _ROOT = _HERE
else:
    _ROOT = os.path.dirname(os.path.dirname(_HERE))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

# Doğrudan çalıştırıldığında kullanıcı verisi proje kökündeki data/user altında kalsın
if not os.environ.get("KELIMEOGREN_DATA_DIR"):
    os.environ["KELIMEOGREN_DATA_DIR"] = os.path.join(_ROOT, "data", "user")

from src.main import *
from src.main import MainApp

if __name__ == "__main__":
    app = MainApp()
    app.run()
