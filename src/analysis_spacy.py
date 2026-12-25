"""Kelime Öğren - spaCy çözümleme yardımcısı."""

import threading

try:
    import spacy
    SPACY_AVAILABLE = True
except ImportError:
    spacy = None
    SPACY_AVAILABLE = False

from .common import logger

if SPACY_AVAILABLE:
    logger.info("✅ spaCy kütüphanesi yüklendi")


class SpacyHelper:
    """
    spaCy işlemlerini merkezi yönetir.
    Lazy loading: ilk kullanımda model yüklenir.
    Model yoksa tüm metodlar güvenli fallback döndürür.
    """

    _instance = None  # Singleton — model bir kez yüklenir
    _lock = threading.Lock()  # Class-level lock for thread-safe singleton

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._nlp = None
                    cls._instance._load_attempted = False
        return cls._instance

    def _ensure_loaded(self) -> bool:
        """Model yüklü değilse yükle. Başarı durumunu döndür."""
        if self._nlp is not None:
            return True
        # HATA-O17: Thread-safe double-checked locking
        with self._lock:
            if self._nlp is not None:
                return True
            if self._load_attempted:
                return False

            self._load_attempted = True

            if not SPACY_AVAILABLE:
                return False

            # Model öncelik sırası: küçükten büyüğe
            models = [
                'en_core_web_sm',
                'en_core_web_md',
                'en_core_web_lg',
            ]
            for model_name in models:
                try:
                    self._nlp = spacy.load(model_name)
                    logger.info(f"✅ spaCy model yüklendi: {model_name}")
                    return True
                except OSError:
                    continue

            logger.warning(
                "⚠️ spaCy modeli bulunamadı.\n"
                "  Yüklemek için: "
                "python -m spacy download en_core_web_sm"
            )
            return False

    @property
    def available(self) -> bool:
        return self._ensure_loaded()

    def get_lemma(self, word: str) -> str:
        """
        Kelimenin lemma (sözlük) formunu döndürür.
        Örnekler: "running" → "run", "achieved" → "achieve"
        """
        if not self._ensure_loaded() or not word:
            return word.lower().strip()

        try:
            doc = self._nlp(word.lower().strip())
            if doc and len(doc) > 0:
                lemma = doc[0].lemma_
                if lemma and lemma != '-PRON-':
                    return lemma
        except (AttributeError, IndexError, TypeError) as e:
            logger.debug(f"spaCy lemma hatası '{word}': {e}")

        return word.lower().strip()

    def get_pos(self, word: str, context: str = "") -> str:
        """
        Kelimenin sözcük türünü (POS) döndürür.
        context verilirse cümle içinde daha doğru sonuç alınır.
        """
        if not self._ensure_loaded():
            return "UNKNOWN"

        try:
            text = context if context else word
            doc = self._nlp(text)

            if context:
                for token in doc:
                    if token.text.lower() == word.lower():
                        pos = token.pos_
                        # POS etiketini temizle (sadece standart POS tag'leri)
                        # spaCy: VERB, NOUN, ADJ, ADV, PROPN, DET, etc.
                        return pos
            else:
                if len(doc) > 0:
                    return doc[0].pos_
        except (AttributeError, IndexError, TypeError) as e:
            logger.debug(f"spaCy POS hatası '{word}': {e}")

        return "UNKNOWN"

    def get_content_words(self, sentence: str) -> list:
        """
        Cümleden anlamlı kelimeleri çıkarır.
        Dahil edilenler: NOUN, VERB, ADJ, ADV
        Hariç tutulanlar: stopword, noktalama, zamir, edat, bağlaç
        """
        if not self._ensure_loaded():
            return self._fallback_content_words(sentence)

        try:
            doc = self._nlp(sentence)
            content_pos = {'NOUN', 'VERB', 'ADJ', 'ADV'}
            results = []

            for token in doc:
                if token.is_punct:
                    continue
                if token.is_stop:
                    continue
                if not token.is_alpha:
                    continue
                if token.pos_ not in content_pos:
                    continue
                if len(token.text) < 2:
                    continue

                results.append({
                    'original': token.text,
                    'lemma': token.lemma_,
                    'pos': token.pos_,
                })

            return results

        except (AttributeError, IndexError, TypeError) as e:
            logger.error(f"spaCy content words hatası: {e}")
            return self._fallback_content_words(sentence)

    def get_entities(self, sentence: str) -> list:
        """
        Cümledeki isimli varlıkları (NER) döndürür.
        Özel isim tespiti için kullanılır.
        """
        if not self._ensure_loaded():
            return []

        try:
            doc = self._nlp(sentence)
            return [
                {'text': ent.text, 'label': ent.label_}
                for ent in doc.ents
            ]
        except (AttributeError, IndexError, TypeError) as e:
            logger.debug(f"spaCy NER hatası: {e}")
            return []

    def lemmas_match(self, word1: str, word2: str) -> bool:
        """
        İki kelimenin aynı lemma'ya sahip olup olmadığını kontrol eder.
        Örnek: "raising", "raise" → True
        """
        lemma1 = self.get_lemma(word1)
        lemma2 = self.get_lemma(word2)
        return lemma1 == lemma2 and bool(lemma1)

    def _fallback_content_words(self, sentence: str) -> list:
        """spaCy yoksa basit stopword filtresi."""
        STOP = frozenset({
            'the','a','an','of','in','on','at','for','and','but','or',
            'to','as','if','by','with','from','that','this','is','are',
            'was','were','be','been','have','has','had','not','its',
            'his','her','their','our','your','my','will','would',
            'could','should','may','might','must','just','also',
        })
        results = []
        for word in sentence.split():
            clean = word.strip('.,!?;:"\'()[]{}').lower()
            if clean and clean not in STOP and len(clean) >= 2 and clean.isalpha():
                results.append({
                    'original': word.strip('.,!?;:"\'()[]{}'),
                    'lemma': clean,
                    'pos': 'UNKNOWN',
                })
        return results


_spacy_helper = SpacyHelper()
