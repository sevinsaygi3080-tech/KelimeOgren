#!/usr/bin/env python3
"""
AI Format Engine - AI yanıtlarını işleyip standart veri yapılarına dönüştüren motor.

Bu sınıf, AI'dan gelen TOML, markdown ve metin formatındaki verileri
işleyerek uygulama içinde kullanılabilecek veri yapılarını oluşturur.
"""

import re
import logging
from typing import Dict, List, Any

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
        self._init_tomllib()

    def _init_tomllib(self) -> None:
        """TOML okuyucusunu hazırlar."""
        try:
            import tomllib
        except ImportError:
            try:
                import tomli as tomllib
            except ImportError:
                logger.warning("TOML okuyucu yok - sadece regex bazlı parsing kullanılacak")
                return
        self._tomllib = tomllib
    
    def parse_toml(self, text: str) -> Dict[str, Any]:
        """
        Metni TOML olarak ayrıştırır.
        
        Args:
            text: TOML formatında metin
            
        Returns:
            Ayrıştırılmış veri sözlüğü
        """
        if not text or self._tomllib is None:
            return {}
        
        try:
            # Markdown fence'leri temizle
            clean_text = re.sub(r"```[a-z]*\n?", "", text).strip()
            return self._tomllib.loads(clean_text)
        except Exception as e:
            logger.debug(f"TOML ayrıştırma hatası: {e}")
            return {}

    @staticmethod
    def _extract_field(block: str, field: str) -> str:
        """Bir { } bloğundaki alan değerini döndürür."""
        match = re.search(rf'{field}\s*=\s*"([^"]+)"', block)
        return match.group(1).strip() if match else ''

    def _parse_objects(self, analysis_text: str, array_pattern: str,
                       required: tuple, optional: tuple) -> List[Dict[str, str]]:
        """TOML'deki array içindeki { } bloklarını alan adlarıyla çıkarır."""
        if not analysis_text:
            return []
        match = re.search(rf'{array_pattern}\s*=\s*\[(.*?)\]', analysis_text, re.DOTALL)
        if not match:
            return []
        items = []
        for block in re.findall(r'\{([^}]+)\}', match.group(1), re.DOTALL):
            item = {field: self._extract_field(block, field) for field in required + optional}
            if all(item[field] for field in required):
                items.append(item)
        return items
    
    def parse_words_from_analysis(self, analysis_text: str) -> List[Dict[str, Any]]:
        """
        Cümle analizi metninden words dizisini çıkarır.
        
        Args:
            analysis_text: AI'dan gelen analiz metni
            
        Returns:
            words listesi: [{'word': str, 'meaning': str, 'element': str}, ...]
        """
        if not analysis_text:
            return []
        words = self._parse_objects(analysis_text, 'words', ('word', 'meaning'), ('element',))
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
        return self._parse_objects(analysis_text, 'chunks', ('text', 'meaning'), ('type',))
    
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
            for key in grammar:
                grammar[key] = self._extract_field(grammar_text, key)
        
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
            r'\[translation\](.*?)(?=\[|\Z)', analysis_text, re.DOTALL
        )
        if translation_match:
            return self._extract_field(translation_match.group(1), 'turkish')
        return ""
    
    def parse_sentence_elements(self, analysis_text: str) -> List[Dict[str, str]]:
        """
        Cümle öğelerini (NP, VP, PP vb.) çıkarır.
        
        Args:
            analysis_text: AI'dan gelen analiz metni
            
        Returns:
            List of sentence elements
        """
        return self._parse_objects(
            analysis_text,
            r'(?:c[uü]mle_[oö][gğ]eleri)',
            ('text',),
            ('type', 'function', 'translation'),
        )
    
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
        
        # Boşlukları temizle ve minimum uzunluğu kontrol et
        return len(text.strip()) >= 10


# Modül düzeyinde örnek
_engine_instance = None


def get_format_engine() -> AIFormatEngine:
    """Global AIFormatEngine örneğini döndürür (singleton)."""
    global _engine_instance
    if _engine_instance is None:
        _engine_instance = AIFormatEngine()
    return _engine_instance