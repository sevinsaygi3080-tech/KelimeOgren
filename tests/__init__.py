import os
import sys

# Test modüllerinin src/ altındaki modülleri bulabilmesi için.
_SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)
_PROJECT = os.path.dirname(_SRC)
if _PROJECT not in sys.path:
    sys.path.insert(0, _PROJECT)


# Tests package for Kelime Öğren v101
# Test paketi - uygulamanın birim ve entegrasyon testlerini içerir

__version__ = "1.0.0"
