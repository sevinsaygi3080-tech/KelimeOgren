"""Kelime Öğren - AI destekli kelime öğrenme uygulaması.

Bu paketin iç modülleri (`src.*`) iç kullanım içindir; genel (public) API
`src.main` modülünden (ve başlatıcı `kelime_ogren-v101.py` üzerinden)
sağlanır. Paket içe aktarımı ağır modülleri yüklememek için bilinçli olarak
hafif tutulmuştur.

Usage:
    python -m src  # Paket olarak çalıştır
    python kelime_ogren-v101.py  # Tek dosya olarak çalıştır (geriye dönük uyumluluk)
"""

__version__ = "1.0.16"
__author__ = "Kelime Öğren Geliştirme Ekibi"

# `src` iç modül ağacıdır; genel adlar `src.main` üzerinden sunulur.
__all__: list[str] = []
