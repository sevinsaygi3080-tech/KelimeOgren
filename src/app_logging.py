"""Kelime Öğren - günlükleme (logger) yapılandırması."""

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

    # Windows konsolunda emoji gibi karakterler hata vermesin.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except Exception:
            pass  # ignore intentionally
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    # Log dosyasının yazılabilir olduğunu test et
    try:
        logger.info("Logger başlatıldı - log dosyası test")
    except OSError as e:
        logger.warning(f"Log dosyasi yazilamiyor: {e}")

    return logger


# Global logger oluştur - setup_logger'dan sonra tanımlanmalı!
logger = setup_logger()
