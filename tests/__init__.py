import os
import sys
import tempfile

# Testler proje verisini (data/user) değiştirmesin diye geçici veri dizini kullan.
os.environ.setdefault(
    "KELIMEOGREN_DATA_DIR",
    tempfile.mkdtemp(prefix="kelimeogren-test-data-"),
)

# Test modüllerinin src/ altındaki modülleri bulabilmesi için.
_SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)


# Tests package for Kelime Öğren v1.0.3
# Test paketi - uygulamanın birim ve entegrasyon testlerini içerir

__version__ = "1.0.0"
