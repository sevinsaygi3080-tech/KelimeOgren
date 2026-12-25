"""Kelime Öğren - kelime doğrulama, CEFR ve sık kelimeler (mixin)."""

import os

try:
    from wordfreq import zipf_frequency
    WORDFREQ_AVAILABLE = True
except ImportError:
    zipf_frequency = None
    WORDFREQ_AVAILABLE = False
    print("⚠️ wordfreq kütüphanesi bulunamadı. CEFR seviyesi belirleme devre dışı.")

from .common import (
    data_path,
    logger,
)


class WordValidationMixin:
    # Noktalama işaretleri ve Türkçe karşılıkları
    PUNCTUATION_MEANINGS = {
        '.': 'nokta (cümle sonu)',
        ',': 'virgül (ara ifade)',
        '!': 'ünlem işareti',
        '?': 'soru işareti',
        ';': 'noktalı virgül',
        ':': 'iki nokta üst üste',
        "'": 'kesme işareti / apostrof',
        '"': 'tırnak işareti',
        '-': 'tire / kısa çizgi',
        '_': 'alt tire / alt çizgi',
        '/': 'bölü işareti / slash',
        '\\': 'ters bölü / backslash',
        '(': 'sol parantez / açma',
        ')': 'sağ parantez / kapama',
        '[': 'sol köşeli parantez',
        ']': 'sağ köşeli parantez',
        '{': 'süslü parantez açma',
        '}': 'süslü parantez kapama',
        '<': 'küçüktür işareti',
        '>': 'büyüktür işareti',
        '@': 'et işareti / kuyruklu a',
        '#': 'diyez / kare işareti',
        '$': 'dolar işareti',
        '%': 'yüzde işareti',
        '&': 've işareti / ampersand',
        '*': 'yıldız işareti',
        '+': 'artı işareti',
        '=': 'eşittir işareti',
        '|': 'dikey çizgi / pipe',
        '~': 'tilde işareti',
        '`': 'ters kesme işareti',
        '^': 'düzeltme işareti / caret',
    }

    def load_common_words_from_file(self) -> None:
        """Sık kullanılan kelimeleri dosyadan yükle"""
        file_path = data_path("common_words.txt")
        if os.path.exists(file_path):
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    words = {line.strip().lower() for line in f if line.strip() and not line.startswith('#')}
                logger.info(f"Sık kelimeler yüklendi: {len(words)} adet")
                return words
            except (OSError, PermissionError, FileNotFoundError) as e:
                logger.error(f"Sık kelimeler yüklenemedi: {e}")
        return set()

    def _is_valid_word_entry(self, word_text: str) -> bool:
        """
        Kelime tablosuna eklenebilecek geçerli bir kelime mi?

        Reddedilenler:
        - Boş string
        - Sadece rakamdan oluşan stringler
        - 1 karakter (a, I ve noktalama işaretleri hariç)
        """
        if not word_text or not word_text.strip():
            return False

        w = word_text.strip()

        # Noktalama işaretleri ARTIK kabul ediliyor - tabloda gösterilecek
        import string
        if all(c in string.punctuation for c in w):
            if w in self.PUNCTUATION_MEANINGS:
                return True  # Noktalama işaretleri geçerli
            return False  # Bilinmeyen noktalama kombinasyonları reddedilir

        # Sadece rakam
        if w.isdigit():
            return False

        # Tek karakter — "a", "I" ve bilinen noktalama işaretleri geçerli
        if len(w) == 1:
            if w.lower() in {'a', 'i'}:
                return True
            if w in self.PUNCTUATION_MEANINGS:
                return True  # Tek karakter noktalama işaretleri geçerli
            return False

        return True

    def get_punctuation_meaning(self, punct: str) -> str:
        """Noktalama işaretinin Türkçe karşılığını döndür"""
        return self.PUNCTUATION_MEANINGS.get(punct.strip(), f"noktalama işareti ({punct})")

    def _is_turkish_word(self, word_text: str) -> bool:
        """
        Kelimenin Türkçe olup olmadığını belirler.

        İngilizce kelimeler Zeyrek'te analiz bulabilir ama
        Türkçe karakteri olmayan kelimeler Türkçe sayılmaz.

        Karar sırası:
        1. Türkçe karakter varsa → True (kesin)
        2. Türkçe karakter yoksa → False (İngilizce kabul et)
        Zeyrek analizi tek başına yeterli değil — İngilizce kelimeleri
        de analiz edebildiği için karakter kontrolü öncelikli.
        """
        if not word_text:
            return False

        # Türkçe'ye özgü karakterler — varsa kesinlikle Türkçe
        TR_CHARS = set('çğışöüÇĞİŞÖÜ')
        if any(c in TR_CHARS for c in word_text):
            return True

        # Türkçe karakter yoksa İngilizce kabul et
        # (Zeyrek İngilizce kelimeleri de analiz edebilir — güvenilmez)
        return False

    def _calculate_cefr(self, word_text: str) -> str:
        """
        Kelime için CEFR seviyesi hesaplar.
        Noktalama, rakam ve geçersiz kelimeler için '?' döner.
        """
        if not self._is_valid_word_entry(word_text):
            return "?"

        # Yalnızca alfabetik karakterler için Zipf hesapla
        clean = word_text.strip()
        if not clean.replace('-', '').replace("'", '').isalpha():
            return "?"

        if not WORDFREQ_AVAILABLE:
            return "?"

        try:
            score = zipf_frequency(clean.lower(), 'en')
            if score >= 5.5: return "A1"
            elif score >= 4.5: return "A2"
            elif score >= 3.5: return "B1"
            elif score >= 2.5: return "B2"
            elif score >= 1.5: return "C1"
            elif score > 0:    return "C2"
            else:              return "?"  # Zipf 0 → kelime bulunamadı
        except (ImportError, ValueError, TypeError) as e:
            logger.debug(f"CEFR Zipf hesaplama hatası: {e}")
            return "?"
