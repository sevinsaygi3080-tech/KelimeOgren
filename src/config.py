#!/usr/bin/env python3
"""
Sentence Analysis Configuration Manager
Cümle Analizi Konfigürasyon Yöneticisi
"""

import os
import toml
import logging
from typing import Dict, List, Any, Optional
from pathlib import Path

logger = logging.getLogger(__name__)

class SentenceAnalysisConfig:
    """Cümle analizi konfigürasyon yöneticisi"""
    
    def __init__(self, config_file: str = "data/system/sentence_analysis_config.toml"):
        self.config_file = Path(config_file)
        self.config = {}
        self.load_config()
    
    def load_config(self) -> None:
        """Konfigürasyon dosyasýný yükle"""
        try:
            if self.config_file.exists():
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    self.config = toml.load(f)
                logger.info(f"Konfigürasyon yüklendi: {self.config_file}")
            else:
                logger.warning(f"Konfigürasyon dosyasý bulunamadý: {self.config_file}")
                self.config = self.get_default_config()
        except Exception as e:
            logger.error(f"Konfigürasyon yüklenirken hata: {e}")
            self.config = self.get_default_config()
    
    def get_default_config(self) -> Dict[str, Any]:
        """Varsayýlan konfigürasyon"""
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
                "word_table": "### 1. KELIME TABLOSU (Baðlamsal Analiz)",
                "grammar_analysis": "### 2. CÜMLE ANALÝZÝ",
                "sentence_elements": "### 3. CÜMLE ÖĞELERİ",
                "chunk_analysis": "### 4. CHUNK ANALÝZÝ",
                "turkish_translation": "### Türkçe Çeviri"
            },
            "grammar_patterns": {
                "structure": {
                    "yapi": r'Yap[ií]:\s*\*\*(.*?)\*\*',
                    "zaman": r'Zaman:\s*\*\*(.*?)\*\*',
                    "cati": r'Çat[ií]:\s*\*\*(.*?)\*\*',
                    "cumle_turu": r'C[ií]mle T[üu]r[üu]:\s*\*\*(.*?)\*\*'
                }
            },
            "sentence_extraction": {
                "patterns": [
                    r'Cümle:\s*\*\*"([^"]+)"\*\*',
                    r'Cümle:\s*"([^"]+)"',
                    r'Ýngilizce Cümle[:\s]*"([^"]+)"',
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
                    "section_pattern": r'###\s*Chunk.*?Anal[ií]z[ií].*?(?=###|\Z)',
                    "enable_auto_generation": True,
                    "min_chunk_length": 1
                },
                "skip_patterns": {
                    "headers": ["chunk (grup)", "kelime grubu", "chunk|tür|iþlev", "chunk | tür | iþlev"],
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
        """Konfigürasyon deðeri al"""
        keys = key.split('.')
        value = self.config
        
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        
        return value
    
    def get_format_markers(self) -> Dict[str, str]:
        """Format iþaretleyicilerini al"""
        return self.get('format_markers', {})
    
    def get_section_headers(self) -> Dict[str, str]:
        """Bölüm baþlýklarýný al"""
        return self.get('section_headers', {})
    
    def get_grammar_patterns(self) -> Dict[str, str]:
        """Dilbilgisi pattern'lerini al"""
        return self.get('grammar_patterns.structure', {})
    
    def get_sentence_patterns(self) -> List[str]:
        """Cümle çýkarým pattern'lerini al"""
        return self.get('sentence_extraction.patterns', [])
    
    def get_chunk_pattern(self) -> str:
        """Chunk bölüm pattern'ini al"""
        return self.get('chunk_analysis.extraction.section_pattern', r'###\s*Chunk.*?Anal[ií]z[ií].*?(?=###|\Z)')
    
    def get_table_pattern(self) -> str:
        """Tablo pattern'ini al"""
        return self.get('table_extraction.patterns.table_row', r'\|\s*([^|\n]+?)\s*\|\s*([^|\n]+?)\s*\|\s*([^|\n]+?)\s*\|')
    
    def get_skip_words(self) -> List[str]:
        """Atlanacak kelimeleri al"""
        return self.get('table_extraction.filters.skip_words.common_words', [])
    
    def get_skip_punctuation(self) -> List[str]:
        """Atlanacak noktalama iþaretlerini al"""
        return self.get('table_extraction.filters.skip_punctuation.chars', [])
    
    def get_validation_rules(self) -> Dict[str, int]:
        """Doðrulama kurallarýný al"""
        return self.get('table_extraction.filters.validation', {})
    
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
        
        # Ensure we return a list
        if isinstance(patterns, dict):
            return patterns.get('simple_patterns', [])
        return patterns if isinstance(patterns, list) else []
    
    def get_ui_settings(self) -> Dict[str, Any]:
        """UI ayarlarýný al"""
        return self.get('ui_settings', {})
    
    def get_window_settings(self) -> Dict[str, Any]:
        """Pencere ayarlarýný al"""
        return self.get('ui_settings.window', {
            'title': 'Cümle Analizi ve Kelime Tablosu',
            'geometry': '1000x700',
            'bg_color': '#f8f9fa'
        })
    
    def get_table_settings(self) -> Dict[str, Any]:
        """Tablo ayarlarýný al"""
        return self.get('ui_settings.table', {
            'columns': ['Kelime', 'Baðlamdaki Anlamý', 'Cümle Öðesi', 'Türkçe Karþýlýðý'],
            'column_widths': [100, 300, 150, 120],
            'min_widths': [80, 200, 100, 80]
        })
    
    def get_display_settings(self) -> Dict[str, Any]:
        """Görüntüleme ayarlarýný al"""
        return self.get('display_settings', {})
    
    def get_ai_settings(self) -> Dict[str, Any]:
        """AI ayarlarýný al"""
        return self.get('ai_integration', {})
    
    def reload_config(self) -> None:
        """Konfigürasyonu yeniden yükle"""
        self.load_config()
    
    def save_config(self) -> bool:
        """Konfigürasyonu kaydet"""
        try:
            with open(self.config_file, 'w', encoding='utf-8') as f:
                toml.dump(self.config, f, indent=2)
            logger.info(f"Konfigürasyon kaydedildi: {self.config_file}")
            return True
        except Exception as e:
            logger.error(f"Konfigürasyon kaydedilirken hata: {e}")
            return False
    
    def update_config(self, key: str, value: Any) -> None:
        """Konfigürasyon deðerini güncelle"""
        keys = key.split('.')
        config = self.config
        
        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            config = config[k]
        
        config[keys[-1]] = value
    
    def validate_config(self) -> List[str]:
        """Konfigürasyonu doðrula ve hatalarý listele"""
        errors = []
        
        # Gerekli bölümleri kontrol et
        required_sections = ['format_markers', 'section_headers', 'grammar_patterns']
        for section in required_sections:
            if section not in self.config:
                errors.append(f"Eksik bölüm: {section}")
        
        # Pattern'leri kontrol et
        grammar_patterns = self.get_grammar_patterns()
        if not grammar_patterns:
            errors.append("Dilbilgisi pattern'leri bulunamadý")
        
        sentence_patterns = self.get_sentence_patterns()
        if not sentence_patterns:
            errors.append("Cümle pattern'leri bulunamadý")
        
        return errors
    
    def __str__(self) -> str:
        """Konfigürasyon özetini döndür"""
        return f"SentenceAnalysisConfig(file={self.config_file}, sections={len(self.config)})"


# Global instance
_config_instance = None

def get_config(config_file: str = "data/system/sentence_analysis_config.toml") -> SentenceAnalysisConfig:
    """Global konfigürasyon örneðini al"""
    global _config_instance
    if _config_instance is None or _config_instance.config_file.name != config_file:
        _config_instance = SentenceAnalysisConfig(config_file)
    return _config_instance

def reload_config() -> None:
    """Global konfigürasyonu yeniden yükle"""
    global _config_instance
    if _config_instance is not None:
        _config_instance.reload_config()

if __name__ == "__main__":
    # Test the configuration
    config = get_config()
    print(f"Konfigürasyon yüklendi: {config}")
    
    # Validate configuration
    errors = config.validate_config()
    if errors:
        print("Konfigürasyon hatalarý:")
        for error in errors:
            print(f"  - {error}")
    else:
        print("Konfigürasyon geçerli!")
    
    # Test some values
    print(f"Format iþaretleyicileri: {config.get_format_markers()}")
    print(f"Dilbilgisi pattern'leri: {config.get_grammar_patterns()}")
    print(f"Cümle pattern'leri: {len(config.get_sentence_patterns())} adet")
