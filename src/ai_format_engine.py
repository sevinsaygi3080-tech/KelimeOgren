#!/usr/bin/env python3
"""
AI Format Engine - AI yanıtlarını işleyip standart veri yapılarına dönüştüren motor.

Bu sınıf, AI'dan gelen TOML, markdown ve metin formatındaki verileri
işleyerek uygulama içinde kullanılabilecek veri yapılarını oluşturur.
"""

import re
import logging
from typing import Dict, List, Any, Optional

logger = logging.getLogger(__name__)


class AIFormatEngine:
    """
    AI yanıtlarını işleyen format dönüşüm motoru.
    
    Desteklenen formatlar:
    - TOML blokları ([section] ve [[array.items]])
    - Markdown tablolar
    - Metin formatlı veriler
    """
    
    def __init__(self):
        """AI Format Engine'i başlatır."""
        self._tomllib = None
        self._tomllib_available = False
        self._init_tomllib()
    
    def _init_tomllib(self) -> None:
        """TOML okuyucusunu hazırlar."""
        try:
            import tomllib
            self._tomllib = tomllib
            self._tomllib_available = True
        except ImportError:
            try:
                import tomli
                self._tomllib = tomli
                self._tomllib_available = True
            except ImportError:
                logger.warning("TOML okuyucu yok - sadece regex bazlı parsing kullanılacak")
    
    def parse_toml(self, text: str) -> Dict[str, Any]:
        """
        Metni TOML olarak ayrıştırır.
        
        Args:
            text: TOML formatında metin
            
        Returns:
            Ayrıştırılmış veri sözlüğü
        """
        if not text or not self._tomllib_available:
            return {}
        
        try:
            # Markdown fence'leri temizle
            clean_text = re.sub(r"```[a-z]*\n?", "", text).strip()
            data = self._tomllib.loads(clean_text)
            return data
        except Exception as e:
            logger.debug(f"TOML ayrıştırma hatası: {e}")
            return {}
    
    def parse_words_from_analysis(self, analysis_text: str) -> List[Dict[str, Any]]:
        """
        Cümle analizi metninden words dizisini çıkarır.
        
        Args:
            analysis_text: AI'dan gelen analiz metni
            
        Returns:
            words listesi: [{'word': str, 'meaning': str, 'element': str}, ...]
        """
        words = []
        
        if not analysis_text:
            return words
        
        # TOML formatından words çıkar
        words_match = re.search(r'words\s*=\s*\[(.*?)\]', analysis_text, re.DOTALL)
        if words_match:
            array_content = words_match.group(1)
            
            # Her { } bloğunu ayrı yakala
            obj_blocks = re.findall(r'\{([^}]+)\}', array_content, re.DOTALL)
            for block in obj_blocks:
                try:
                    word_match = re.search(r'word\s*=\s*"([^"]+)"', block)
                    meaning_match = re.search(r'meaning\s*=\s*"([^"]+)"', block)
                    element_match = re.search(r'element\s*=\s*"([^"]+)"', block)
                    
                    if word_match and meaning_match:
                        words.append({
                            'word': word_match.group(1).strip(),
                            'meaning': meaning_match.group(1).strip(),
                            'element': element_match.group(1).strip() if element_match else ''
                        })
                except Exception:
                    continue
        
        # Eski format desteği (eğer gerekirse)
        if not words:
            words = self._parse_words_legacy(analysis_text)
        
        return words
    
    def _parse_words_legacy(self, text: str) -> List[Dict[str, Any]]:
        """Eski formatlardan words çıkarma (geriye dönük uyumluluk)."""
        words = []
        
        # Satır satır words arama
        lines = text.split('\n')
        for line in lines:
            if 'word' in line.lower() and 'meaning' in line.lower():
                word_match = re.search(r'word\s*=\s*"([^"]+)"', line)
                meaning_match = re.search(r'meaning\s*=\s*"([^"]+)"', line)
                if word_match and meaning_match:
                    words.append({
                        'word': word_match.group(1).strip(),
                        'meaning': meaning_match.group(1).strip(),
                        'element': ''
                    })
        
        return words
    
    def parse_chunks_from_analysis(self, analysis_text: str) -> List[Dict[str, Any]]:
        """
        Cümle analizi metninden chunks dizisini çıkarır.
        
        Args:
            analysis_text: AI'dan gelen analiz metni
            
        Returns:
            chunks listesi: [{'text': str, 'meaning': str, 'type': str}, ...]
        """
        chunks = []
        
        if not analysis_text:
            return chunks
        
        # TOML formatından chunks çıkar
        chunks_match = re.search(r'chunks\s*=\s*\[(.*?)\]', analysis_text, re.DOTALL)
        if chunks_match:
            array_content = chunks_match.group(1)
            
            obj_blocks = re.findall(r'\{([^}]+)\}', array_content, re.DOTALL)
            for block in obj_blocks:
                try:
                    text_match = re.search(r'text\s*=\s*"([^"]+)"', block)
                    meaning_match = re.search(r'meaning\s*=\s*"([^"]+)"', block)
                    type_match = re.search(r'type\s*=\s*"([^"]+)"', block)
                    
                    if text_match and meaning_match:
                        chunks.append({
                            'text': text_match.group(1).strip(),
                            'meaning': meaning_match.group(1).strip(),
                            'type': type_match.group(1).strip() if type_match else ''
                        })
                except Exception:
                    continue
        
        return chunks
    
    def parse_grammar_from_analysis(self, analysis_text: str) -> Dict[str, str]:
        """
        Grammar bölümünü çıkarır.
        
        Args:
            analysis_text: AI'dan gelen analiz metni
            
        Returns:
            {'structure': str, 'tense': str, 'voice': str}
        """
        grammar = {
            'structure': '',
            'tense': '',
            'voice': ''
        }
        
        if not analysis_text:
            return grammar
        
        # TOML formatından grammar çıkar
        grammar_match = re.search(r'\[grammar\](.*?)(?=\[|\Z)', analysis_text, re.DOTALL)
        if grammar_match:
            grammar_text = grammar_match.group(1)
            
            structure_match = re.search(r'structure\s*=\s*"([^"]+)"', grammar_text)
            tense_match = re.search(r'tense\s*=\s*"([^"]+)"', grammar_text)
            voice_match = re.search(r'voice\s*=\s*"([^"]+)"', grammar_text)
            
            if structure_match:
                grammar['structure'] = structure_match.group(1).strip()
            if tense_match:
                grammar['tense'] = tense_match.group(1).strip()
            if voice_match:
                grammar['voice'] = voice_match.group(1).strip()
        
        return grammar
    
    def parse_translation_from_analysis(self, analysis_text: str) -> str:
        """
        Türkçe çeviriyi çıkarır.
        
        Args:
            analysis_text: AI'dan gelen analiz metni
            
        Returns:
            Türkçe çeviri metni
        """
        if not analysis_text:
            return ""
        
        # TOML formatından turkish çeviri çıkar
        translation_match = re.search(
            r'\[translation\](.*?)(?=\[|\Z)', 
            analysis_text, re.DOTALL
        )
        if translation_match:
            tr_text = translation_match.group(1)
            turkish_match = re.search(r'turkish\s*=\s*"([^"]+)"', tr_text)
            if turkish_match:
                return turkish_match.group(1).strip()
        
        return ""
    
    def parse_sentence_elements(self, analysis_text: str) -> List[Dict[str, str]]:
        """
        Cümle öğelerini (NP, VP, PP vb.) çıkarır.
        
        Args:
            analysis_text: AI'dan gelen analiz metni
            
        Returns:
            List of sentence elements
        """
        elements = []
        
        if not analysis_text:
            return elements
        
        # cümle_ogeleri veya cumle_ogeleri arama
        elements_match = re.search(
            r'(?:c[uü]mle_[oö][gğ]eleri)\s*=\s*\[(.*?)\]', 
            analysis_text, re.DOTALL
        )
        if elements_match:
            array_content = elements_match.group(1)
            obj_blocks = re.findall(r'\{([^}]+)\}', array_content, re.DOTALL)
            
            for block in obj_blocks:
                text_match = re.search(r'text\s*=\s*"([^"]+)"', block)
                type_match = re.search(r'type\s*=\s*"([^"]+)"', block)
                func_match = re.search(r'function\s*=\s*"([^"]+)"', block)
                tr_match = re.search(r'translation\s*=\s*"([^"]+)"', block)
                
                if text_match:
                    elements.append({
                        'text': text_match.group(1).strip(),
                        'type': type_match.group(1).strip() if type_match else '',
                        'function': func_match.group(1).strip() if func_match else '',
                        'translation': tr_match.group(1).strip() if tr_match else ''
                    })
        
        return elements
    
    def validate_and_clean(self, text: str) -> bool:
        """
        AI yanıtını geçerlilik kontrolü yapar.
        
        Args:
            text: Kontrol edilecek metin
            
        Returns:
            True ise geçerli, False ise geçersiz
        """
        if not text:
            return False
        
        # Boşluk ve boş satırları temizle
        cleaned = text.strip()
        if not cleaned:
            return False
        
        # Minimum uzunluk kontrolü
        if len(cleaned) < 10:
            return False
        
        return True


# Modül düzeyinde örnek
_engine_instance = None
_engine_lock = None


def get_format_engine() -> AIFormatEngine:
    """Global AIFormatEngine örneğini döndürür (singleton)."""
    global _engine_instance
    if _engine_instance is None:
        _engine_instance = AIFormatEngine()
    return _engine_instance