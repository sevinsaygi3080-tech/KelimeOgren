from dataclasses import dataclass
from typing import Optional


@dataclass
class WordEntry:
    english: str
    turkish: str
    sentence: str
    english_raw: Optional[str] = None
    turkish_sentence: str = ""
    hint: str = ""
    table_html: str = ""
    cefr_level: Optional[str] = None  # CEFR seviyesi (A1..C2)
    zeyrek_is_turkish: Optional[bool] = False  # Zeyrek dil tespiti
    language: str = "İngilizce→Türkçe"  # Dil etiketi
