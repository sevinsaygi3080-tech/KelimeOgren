"""Kelime Öğren - kayıtlı cümle analizi dışa aktarma (mixin)."""

import csv

from .common import (
    build_analysis_html,
    logger,
)


class SentenceAnalysisExportMixin:
    def export_saved_analysis_to_html(self, saved, file_path) -> bool:
        """Kayıtlı cümle analizini tek dosyalık HTML olarak yazar."""
        try:
            content = build_analysis_html(
                saved.get("sentence", ""),
                saved.get("translation", ""),
                saved.get("grammar") or {},
                saved.get("words") or [],
            )
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(content)
            logger.info(f"🌐 Cümle analizi HTML olarak dışa aktarıldı: {file_path}")
            return True
        except (OSError, PermissionError, AttributeError, TypeError) as e:
            logger.error(f"Cümle analizi HTML dışa aktarma hatası: {e}")
            return False

    def export_saved_analysis_to_anki_csv(self, saved, file_path) -> bool:
        """Kayıtlı cümle analizindeki kelimeleri Anki CSV olarak yazar."""
        try:
            sentence = saved.get("sentence", "")
            with open(file_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f, delimiter=";")
                writer.writerow(["Front", "Back", "Example"])
                for item in saved.get("words") or []:
                    if not isinstance(item, dict):
                        continue
                    word = item.get("word", "")
                    if not word:
                        continue
                    writer.writerow([word, item.get("meaning", ""), sentence])
            logger.info(f"🃏 Cümle analizi Anki CSV olarak dışa aktarıldı: {file_path}")
            return True
        except (OSError, PermissionError, AttributeError, TypeError) as e:
            logger.error(f"Cümle analizi Anki dışa aktarma hatası: {e}")
            return False
