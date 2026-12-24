import os
import tempfile

os.environ.setdefault(
    "KELIMEOGREN_DATA_DIR",
    tempfile.mkdtemp(prefix="kelimeogren-test-data-"),
)
