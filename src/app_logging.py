"""Kelime Öğren - günlükleme (logger) yapılandırması."""

import io
import logging
import os
import sys

from .data_paths import data_path


def setup_logger(name: str = "KelimeOgren", log_file: str = None, level=logging.INFO) -> logging.Logger:
    """Uygulama için merkezi logger'ı ayarlar."""
    log_file = log_file or data_path("logs/app.log")
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    log_dir = os.path.dirname(log_file)
    os.makedirs(log_dir, exist_ok=True)

    logger = logging.getLogger(name)
    logger.setLevel(level)

    # Handler birikimini önle - zaten varsa temizle ve yeniden ekle
    logger.handlers.clear()

    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    file_handler.setFormatter(formatter)

    console_stream = sys.stderr
    try:
        # Windows konsol kodlaması emoji içeren mesajlarda hata vermesin.
        console_stream = io.TextIOWrapper(
            sys.stderr.buffer,
            encoding=getattr(sys.stderr, "encoding", None) or "utf-8",
            errors="replace",
            line_buffering=True,
        )
    except Exception:
        console_stream = sys.stderr

    console_handler = logging.StreamHandler(console_stream)
    console_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    # Log dosyasının yazılabilir olduğunu test et
    try:
        logger.info("Logger başlatıldı - log dosyası test")
    except OSError as e:
        logger.warning(f"⚠️ Log dosyası yazılamıyor: {e}")

    return logger


# Global logger oluştur - setup_logger'dan sonra tanımlanmalı!
logger = setup_logger()
