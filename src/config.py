#!/usr/bin/env python3
"""
Sentence Analysis Configuration Manager
Cümle Analizi Konfigürasyon Yöneticisi
"""

import re
import toml
import logging
from functools import cached_property
from typing import Dict, List, Any
from pathlib import Path

logger = logging.getLogger(__name__)

class SentenceAnalysisConfig:
    """Cümle analizi konfigürasyon yöneticisi"""
    
    def __init__(self, config_file: str = "data/system/sentence_analysis_config.toml"):
        self.config_file = Path(config_file)
        self.config = {}
        self.load_config()
    
    def load_config(self) -> None:
        """Konfigürasyon dosyasını yükle"""
        self._clear_compiled_cache()
        try:
            if self.config_file.exists():
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    self.config = toml.load(f)
                logger.info(f"Konfigürasyon yüklendi: {self.config_file}")
            else:
                logger.warning(f"Konfigürasyon dosyası bulunamadı: {self.config_file}")
                self.config = self.get_default_config()
        except Exception as e:
            logger.error(f"Konfigürasyon yüklenirken hata: {e}")
            self.config = self.get_default_config()

    def _clear_compiled_cache(self) -> None:
        """Önbelleğe alınmış derlenmiş regex'leri temizle."""
        for name in (
            "compiled_grammar_patterns",
            "compiled_sentence_patterns",
            "compiled_translation_patterns",
        ):
            self.__dict__.pop(name, None)
    
    def get_default_config(self) -> Dict[str, Any]:
        """Varsayılan konfigürasyon"""
        return {
            "general": {
                "language": "tr",
                "encoding": "utf-8",
                "max_sentence_length": 200,
                "enable_auto_save": True
            },
            "format_markers": {
                "sentence_analysis_start": "[SENTENCE_ANALYSIS_START]",
                "sentence_analysis_end": "[SENTENCE_ANALYSIS_END]",
                "word_table_start": "[KELIME_TABLOSU_START]",
                "word_table_end": "[KELIME_TABLOSU_END]",
                "chunk_start": "[CHUNK_START]",
                "chunk_end": "[CHUNK_END]",
                "translation_start": "[TRANSLATION_START]",
                "translation_end": "[TRANSLATION_END]",
                "analysis_start": "[ANALIZ_START]",
                "analysis_end": "[ANALIZ_END]"
            },
            "section_headers": {
                "sentence_analysis": "### Cümle Analizi ve Tablo",
                "word_table": "### 1. KELIME TABLOSU (Bağlamsal Analiz)",
                "grammar_analysis": "### 2. CÜMLE ANALİZİ",
                "sentence_elements": "### 3. CÜMLE ÖĞELERİ",
                "chunk_analysis": "### 4. CHUNK ANALİZİ",
                "turkish_translation": "### Türkçe Çeviri"
            },
            "grammar_patterns": {
                "structure": {
                    "yapi": r'Yap[iı]:\s*\*\*(.*?)\*\*',
                    "zaman": r'Zaman:\s*\*\*(.*?)\*\*',
                    "cati": r'Çat[iı]:\s*\*\*(.*?)\*\*',
                    "cumle_turu": r'C[uü]mle T[uü]r[uü]:\s*\*\*(.*?)\*\*'
                }
            },
            "sentence_extraction": {
                "patterns": [
                    r'Cümle:\s*\*\*"([^"]+)"\*\*',
                    r'Cümle:\s*"([^"]+)"',
                    r'İngilizce Cümle[:\s]*"([^"]+)"',
                    r'Sentence[:\s]*"([^"]+)"',
                    r'Cümle\s*:\s*\*\*([^*]+)\*\*',
                    r'Sentence\s*:\s*\*\*([^*]+)\*\*',
                    r'Orijinal Cümle:\s*\*\*"([^"]+)"\*\*',
                    r'Cümle:\s*\*\*([^*]+?)\*\*',
                    r'Sentence:\s*\*\*([^*]+?)\*\*'
                ]
            },
            "chunk_analysis": {
                "extraction": {
                    "section_pattern": r'###\s*Chunk.*?Anal[iı]z[iı].*?(?=###|\Z)',
                    "enable_auto_generation": True,
                    "min_chunk_length": 1
                },
                "skip_patterns": {
                    "headers": ["chunk (grup)", "kelime grubu", "chunk|tür|işlev", "chunk | tür | işlev"],
                    "min_columns": 3,
                    "separator_chars": 5
                }
            },
            "table_extraction": {
                "patterns": {
                    "table_row": r'\|\s*([^|\n]+?)\s*\|\s*([^|\n]+?)\s*\|\s*([^|\n]+?)\s*\|'
                },
                "filters": {
                    "skip_words": {
                        "common_words": ["us", "its", "me", "he", "to", "as", "am", "is", "was", "and", "the", "a", "an", "of", "in", "on", "at", "for", "we", "this", "that", "but", "these", "their", "will", "not", "were", "if", "can", "are", "you", "going", "my", "they", "his", "i", "it", "kelime", "word"]
                    },
                    "skip_punctuation": {
                        "chars": ["**", ")", "(", "**Allah**", "Allah", "|", "-", "---"]
                    },
                    "validation": {
                        "min_word_length": 2,
                        "max_word_length": 50,
                        "min_meaning_length": 2
                    }
                }
            }
        }
    
    def get(self, key: str, default: Any = None) -> Any:
        """Konfigürasyon değeri al"""
        keys = key.split('.')
        value = self.config
        
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        
        return value
    
    def get_format_markers(self) -> Dict[str, str]:
        """Format işaretleyicilerini al"""
        return self.get('format_markers', {})
    
    def get_grammar_patterns(self) -> Dict[str, str]:
        """Dilbilgisi pattern'lerini al"""
        return self.get('grammar_patterns.structure', {})
    
    def get_sentence_patterns(self) -> List[str]:
        """Cümle çıkarım pattern'lerini al"""
        return self.get('sentence_extraction.patterns', [])
    
    def get_translation_patterns(self) -> List[str]:
        """Çeviri pattern'lerini al"""
        # TOML'de hem 'patterns' (ana list) hem de 'simple_patterns' (alt liste) olabilir
        patterns = self.get('translation.patterns', [])
        
        # patterns dict ise simple_patterns'a bak
        if isinstance(patterns, dict):
            patterns = patterns.get('simple_patterns', [])
        
        if not patterns:
            # Fallback default patterns
            patterns = [
                r'### Türkçe Çeviri\s*\*\*"([^"]+)"\*\*',
                r'### Türkçe Çeviri\s*"([^"]+)"',
                r'Türkçe Çeviri[:\s]*"([^"]+)"',
                r'Türkçe:\s*"([^"]+)"',
                r'\*\*Türkçe:\*\*\s*"([^"]+)"',
                r'Türkçe Çeviri:\s*\*\*"([^"]+)"\*\*'
            ]
        
        return patterns

    @cached_property
    def compiled_grammar_patterns(self) -> Dict[str, "re.Pattern"]:
        """Dilbilgisi pattern'lerinin derlenmiş halleri."""
        return {
            key: re.compile(value)
            for key, value in self.get_grammar_patterns().items()
            if isinstance(value, str)
        }

    @cached_property
    def compiled_sentence_patterns(self) -> List["re.Pattern"]:
        """Cümle çıkarım pattern'lerinin derlenmiş halleri."""
        return [
            re.compile(pattern)
            for pattern in self.get_sentence_patterns()
            if isinstance(pattern, str)
        ]

    @cached_property
    def compiled_translation_patterns(self) -> List["re.Pattern"]:
        """Çeviri pattern'lerinin derlenmiş halleri."""
        return [
            re.compile(pattern)
            for pattern in self.get_translation_patterns()
            if isinstance(pattern, str)
        ]
    
    def validate_config(self) -> List[str]:
        """Konfigürasyonu doğrula ve hataları listele"""
        errors = []
        
        # Gerekli bölümleri kontrol et
        required_sections = ['format_markers', 'section_headers', 'grammar_patterns']
        for section in required_sections:
            if section not in self.config:
                errors.append(f"Eksik bölüm: {section}")
        
        # Pattern'leri kontrol et
        grammar_patterns = self.get_grammar_patterns()
        if not grammar_patterns:
            errors.append("Dilbilgisi pattern'leri bulunamadı")
        
        sentence_patterns = self.get_sentence_patterns()
        if not sentence_patterns:
            errors.append("Cümle pattern'leri bulunamadı")
        
        return errors
    
    def __str__(self) -> str:
        """Konfigürasyon özetini döndür"""
        return f"SentenceAnalysisConfig(file={self.config_file}, sections={len(self.config)})"


# Global instance
_config_instance = None

def get_config(config_file: str = "data/system/sentence_analysis_config.toml") -> SentenceAnalysisConfig:
    """Global konfigürasyon örneğini al"""
    global _config_instance
    requested = Path(config_file)
    if _config_instance is None or _config_instance.config_file != requested:
        _config_instance = SentenceAnalysisConfig(config_file)
        return _config_instance

if __name__ == "__main__":
    # Test the configuration
    config = get_config()
    print(f"Konfigurasyon yuklendi: {config}")
    
    # Validate configuration
    errors = config.validate_config()
    if errors:
        print("Konfigurasyon hatalari:")
        for error in errors:
            print(f"  - {error}")
    else:
        print("Konfigurasyon gecerli!")
    
    # Test some values
    print(f"Format isaretleyicileri: {config.get_format_markers()}")
    print(f"Dilbilgisi pattern'leri: {config.get_grammar_patterns()}")
    print(f"Cumle pattern'leri: {len(config.get_sentence_patterns())} adet")
