"""Kelime Öğren - cümle analizi çıkarımı ve doğrulama."""

import re
import threading

try:
    import spacy
    SPACY_AVAILABLE = True
except ImportError:
    spacy = None
    SPACY_AVAILABLE = False

from .common import _validate_chunks_language_impl, _zeyrek_analyze_word, logger

if SPACY_AVAILABLE:
    logger.info("✅ spaCy kütüphanesi yüklendi")

def extract_sentence_elements_from_analysis(analysis_text) -> dict:
    """
    Cümle öğelerini (eski chunk analizi) analiz metninden çıkarır.
    Dilbilgisi yapısı (özne, nesne, yüklem, tür, zaman) için kullanılır.
    TOML'da "cumle_ogeleri" olarak kaydedilir.

    Args:
        analysis_text: AI analiz metni (TOML formatında)

    Returns:
        List[Dict]: Cümle öğeleri bilgilerini içeren sözlük listesi
    """
    elements = []
    if not analysis_text:
        logger.warning("⚠️ extract_sentence_elements_from_analysis: analysis_text boş!")
        return elements

    import re

    # --- CÜMLE ÖĞELERİ TOML PARSER ---
    # DÜZELTME 5: AI bazen "cumle_ogeleri" bazen "cümle_öğeleri" yazar — her ikisini dene
    toml_array_match = re.search(
        r'(?:c[uü]mle_[oö][gğ]eleri)\s*=\s*\[(.*?)\]',
        analysis_text, re.DOTALL | re.IGNORECASE
    )
    if toml_array_match:
        array_content = toml_array_match.group(1)

        # Her { ... } bloğunu ayrı yakala — alan sırası bağımsız
        obj_blocks = re.findall(r'\{([^}]+)\}', array_content, re.DOTALL)
        for block in obj_blocks:
            t_m  = re.search(r'text\s*=\s*"([^"]*)"', block)
            ty_m = re.search(r'type\s*=\s*"([^"]*)"', block)
            f_m  = re.search(r'function\s*=\s*"([^"]*)"', block)
            tr_m = re.search(r'translation\s*=\s*"([^"]*)"', block)
            if t_m and ty_m and f_m:
                elements.append({
                    'text':        t_m.group(1).strip(),
                    'type':        ty_m.group(1).strip(),
                    'function':    f_m.group(1).strip(),
                    'translation': tr_m.group(1).strip() if tr_m else ''
                })

        if elements:
            logger.info(f"✅ TOML formatından {len(elements)} cümle öğesi ayrıştırıldı.")
            return elements
    
    # AI Format Motoru - [CUMLE_OGELERI_START]...[CUMLE_OGELERI_END]
    new_format_match = re.search(
        r'\[CUMLE_OGELERI_START\](.+?)\[CUMLE_OGELERI_END\]',
        analysis_text, re.DOTALL | re.IGNORECASE
    )
    if new_format_match:
        section = new_format_match.group(1)
        logger.info(f"✅ Yeni CÜMLE ÖĞELERİ formatı bulundu")
        lines = section.split('\n')
        for line in lines:
            line = line.strip()
            if not line.startswith('|'):
                continue
            cols = [c.strip() for c in line.split('|') if c.strip()]
            if len(cols) >= 3 and not any(skip in cols[0].lower() for skip in ['chunk', 'kelime grubu', '---']):
                elements.append({
                    'text': cols[0],
                    'type': cols[1],
                    'function': cols[2] if len(cols) > 2 else "",
                    'translation': cols[3] if len(cols) >= 4 else ""
                })
        if elements:
            logger.info(f"🧩 Yeni formattan {len(elements)} cümle öğesi bulundu")
            return elements
    
    return elements

def extract_chunks_from_analysis(analysis_text) -> list:
    """
    Chunk analizi (yeni format) analiz metninden çıkarır.
    Anlamlı kelime grupları ve Türkçe açıklamalar için kullanılır.
    TOML'da "chunk" olarak kaydedilir.
    Format: Chunk N – metin\nAnlamı: "açıklama"
    
    Args:
        analysis_text: AI analiz metni (TOML formatında)
        
    Returns:
        List[Dict]: Chunk bilgilerini içeren sözlük listesi
    """
    chunks = []
    if not analysis_text:
        logger.warning("⚠️ extract_chunks_from_analysis: analysis_text boş!")
        return chunks
        
    import re
    
    # --- YENİ CHUNK FORMAT PARSER ---
    # Format: Chunk N – metin\nAnlamı: "açıklama"
    new_format_pattern = r'Chunk\s*(\d+)\s*–\s*([^\n]+)\s*\n\s*Anlam[ıi]s[ıi]:\s*"([^"]+)"'
    new_matches = re.findall(new_format_pattern, analysis_text, re.IGNORECASE)
    if new_matches:
        for num, chunk_text, meaning in new_matches:
            chunks.append({
                'chunk': chunk_text.strip(),
                'meaning': meaning.strip(),
                'number': int(num)
            })
        if chunks:
            logger.info(f"✅ Yeni chunk formatından {len(chunks)} chunk ayrıştırıldı.")
            return chunks
    
    # --- CHUNK TOML PARSER ---
    # chunk = [ { text="...", meaning="..." }, ... ]
    toml_array_match = re.search(r'chunk\s*=\s*\[(.*?)\]', analysis_text, re.DOTALL)
    if toml_array_match:
        array_content = toml_array_match.group(1)

        # DÜZELTME 6: Alan sırası bağımsız — her bloğu ayrı parse et
        obj_blocks = re.findall(r'\{([^}]+)\}', array_content, re.DOTALL)
        for block in obj_blocks:
            t_m = re.search(r'text\s*=\s*"([^"]*)"', block)
            m_m = re.search(r'meaning\s*=\s*"([^"]*)"', block)
            if t_m and m_m:
                chunks.append({
                    'chunk': t_m.group(1).strip(),
                    'meaning': m_m.group(1).strip()
                })

        if chunks:
            logger.info(f"✅ TOML formatından {len(chunks)} chunk ayrıştırıldı.")
            return chunks
    
    # AI Format Motoru - [CHUNK_START]...[CHUNK_END] (geriye dönük uyumluluk)
    new_format_match = re.search(
        r'\[CHUNK_START\](.+?)\[CHUNK_END\]',
        analysis_text, re.DOTALL | re.IGNORECASE
    )
    if new_format_match:
        section = new_format_match.group(1)
        logger.info(f"✅ Yeni CHUNK formatı bulundu")
        lines = section.split('\n')
        for line in lines:
            line = line.strip()
            if not line.startswith('|'):
                continue
            cols = [c.strip() for c in line.split('|') if c.strip()]
            if len(cols) >= 3 and not any(skip in cols[0].lower() for skip in ['chunk', 'kelime grubu', '---']):
                chunks.append({
                    'chunk': cols[0],
                    'type': cols[1],
                    'function': cols[2] if len(cols) > 2 else "",
                    'translation': cols[3] if len(cols) >= 4 else ""
                })
        if chunks:
            logger.info(f"🧩 Yeni formattan {len(chunks)} chunk bulundu")
            return chunks
    
    # --- GÜNCELLENMİŞ TOML PARSER ---
    # TOML formatını kontrol et: chunks = [ { number=1, text="...", meaning="..." }, ... ]
    toml_array_match = re.search(r'chunks\s*=\s*\[(.*?)\]', analysis_text, re.DOTALL)
    if toml_array_match:
        array_content = toml_array_match.group(1)

        # DÜZELTME 7: Alan sırası bağımsız — her bloğu ayrı parse et
        obj_blocks = re.findall(r'\{([^}]+)\}', array_content, re.DOTALL)
        for block in obj_blocks:
            n_m = re.search(r'number\s*=\s*(\d+)', block)
            t_m = re.search(r'text\s*=\s*"([^"]*)"', block)
            m_m = re.search(r'meaning\s*=\s*"([^"]*)"', block)
            type_m = re.search(r'type\s*=\s*"([^"]*)"', block)  # YENİ: type alanı
            if t_m and m_m:
                chunk_data = {
                    'chunk':   t_m.group(1).strip(),
                    'meaning': m_m.group(1).strip(),
                    'number':  int(n_m.group(1)) if n_m else len(chunks) + 1
                }
                if type_m:
                    chunk_data['type'] = type_m.group(1).strip()  # YENİ: type ekle
                chunks.append(chunk_data)

        if chunks:
            logger.info(f"✅ TOML formatından {len(chunks)} chunk ayrıştırıldı (type dahil).")
            return chunks
        
    # Eski format desteği (backward compatibility)
    chunk_section_match = re.search(
        r'\[chunks\].*?(?=\[|\Z)',
        analysis_text, re.DOTALL | re.IGNORECASE
    )
    if chunk_section_match:
        section = chunk_section_match.group(0)
        logger.info(f"✅ Chunk section bulundu, uzunluk: {len(section)}")
        lines = section.split('\n')
        for line in lines:
            line = line.strip()
            if not line.startswith('|'):
                continue
                
            # Başlık ve separator satırlarını esnek şekilde atla
            # CHUNK-SORUN-2 DÜZELTMESİ: Sadece tam başlık ifadelerini kontrol et, kısa kelimeleri değil
            line_lower = line.lower()
            if any(skip in line_lower for skip in ['chunk (grup)', 'kelime grubu']):
                continue
                
            cols = [c.strip() for c in line.split('|') if c.strip()]
            if len(cols) < 3:  # En az 3 sütun şartı
                continue
                
            # Separator kontrolü
            if cols[0].replace('-', '').replace(':', '').strip() == '' or cols[0].count('-') >= 3:
                continue
                
            # 3 veya 4 sütunlu yapıları destekle
            translation = cols[3] if len(cols) >= 4 else "Belirtilmemiş"
            chunks.append({
                'chunk': cols[0],
                'type': cols[1],
                'function': cols[2],
                'translation': translation
            })
        logger.info(f"🧩 Toplam {len(chunks)} chunk bulundu")
    else:
        logger.warning("⚠️ '[chunks]' section bulunamadı!")
    
    return chunks

class AnalysisValidator:
    """AI yanıtını doğrulayan validator sınıfı"""
    
    def __init__(
        self,
        original_sentence: str,
        expected_words: list = None,
        root_map: dict = None,
    ):
        self.sentence = original_sentence
        self.sentence_lower = original_sentence.lower()
        self.expected_words = [w.lower() for w in (expected_words or [])]
        self.root_map = root_map or {}
        
        # root_map'in tersini oluştur: {orijinal: kökler}
        self.word_to_roots = {}
        for root, originals in self.root_map.items():
            for orig in originals:
                self.word_to_roots.setdefault(orig, set()).add(root)
    
    def validate(self, response: str) -> object:
        """Yanıtı doğrula ve sonuç döndür"""
        errors = []

        # ZORUNLU: [translation] bölümü kontrolü
        if '[translation]' not in response:
            errors.append("[translation] bölümü eksik")
        else:
            translation_match = re.search(r'\[translation\](.*?)(?=\[|\Z)', response, re.DOTALL)
            if translation_match:
                tr_text = translation_match.group(1)
                turkish_match = re.search(r'(turkish|tr)\s*=\s*"([^"]+)"', tr_text)
                if not turkish_match:
                    errors.append("[translation] bölümünde turkish alanı eksik")
                else:
                    turkish_value = turkish_match.group(2)
                    # İçerik kalite kontrolü - fallback/hata mesajlarını reddet
                    if turkish_value in ("Analiz başarısız", "Analysis failed", "", "Unknown"):
                        errors.append(f"[translation] turkish değeri geçersiz: '{turkish_value}'")

        # ZORUNLU: [grammar] bölümü kontrolü
        if '[grammar]' not in response:
            errors.append("[grammar] bölümü eksik")
        else:
            grammar_match = re.search(r'\[grammar\](.*?)(?=\[|\Z)', response, re.DOTALL)
            if grammar_match:
                gr_text = grammar_match.group(1)
                structure_match = re.search(r'structure\s*=\s*"([^"]+)"', gr_text)
                if not structure_match:
                    errors.append("[grammar] bölümünde structure alanı eksik")
                else:
                    structure_value = structure_match.group(1)
                    if structure_value in ("Unknown", "", "Bilinmiyor"):
                        errors.append(f"[grammar] structure değeri geçersiz: '{structure_value}'")
                
                tense_match = re.search(r'tense\s*=\s*"([^"]+)"', gr_text)
                if not tense_match:
                    errors.append("[grammar] bölümünde tense alanı eksik")
                else:
                    tense_value = tense_match.group(1)
                    if tense_value in ("Unknown", "", "Bilinmiyor"):
                        errors.append(f"[grammar] tense değeri geçersiz: '{tense_value}'")
                
                voice_match = re.search(r'voice\s*=\s*"([^"]+)"', gr_text)
                if not voice_match:
                    errors.append("[grammar] bölümünde voice alanı eksik")
                else:
                    voice_value = voice_match.group(1)
                    if voice_value in ("Unknown", "", "Bilinmiyor"):
                        errors.append(f"[grammar] voice değeri geçersiz: '{voice_value}'")

        # Words doğrulama
        words_errors, missing_words = self._validate_words_complete(response)
        errors.extend(words_errors)

        # Chunk dil doğrulama
        chunks = extract_chunks_from_analysis(response)
        if chunks:
            is_valid, chunk_errors = self._validate_chunks_language(chunks, self.sentence)
            if not is_valid:
                errors.extend(chunk_errors)
        
        # Türkçe kelime denetimi (Zeyrek ile word ve meaning alanları kontrolü - Tek Merkezi Yaklaşım)
        detection_results = self._detect_english_words_in_turkish_translation(response)
        
        # word alanlarında Türkçe kelime tespit edildi (HATA: İngilizce olmalı)
        if detection_results['turkish_in_words']:
            unique_words = list(set(w[0] for w in detection_results['turkish_in_words']))
            errors.append(
                f"word alanlarında Türkçe kelimeler tespit edildi: {', '.join(unique_words)}"
            )
            logger.warning(f"⚠️ word alanlarında Türkçe kelimeler: {unique_words}")
        
        # word meaning alanlarında İngilizce kelime tespit edildi (HATA: Türkçe olmalı)
        if detection_results['english_in_word_meanings']:
            unique_words = list(set(w[0] for w in detection_results['english_in_word_meanings']))
            errors.append(
                f"word meaning alanlarında İngilizce kelimeler tespit edildi: {', '.join(unique_words)}"
            )
            logger.warning(f"⚠️ word meaning alanlarında İngilizce kelimeler: {unique_words}")
        
        # chunk meaning alanlarında İngilizce kelime tespit edildi (HATA: Türkçe olmalı)
        if detection_results['english_in_chunk_meanings']:
            unique_words = list(set(w[0] for w in detection_results['english_in_chunk_meanings']))
            errors.append(
                f"chunk meaning alanlarında İngilizce kelimeler tespit edildi: {', '.join(unique_words)}"
            )
            logger.warning(f"⚠️ chunk meaning alanlarında İngilizce kelimeler: {unique_words}")
        
        from collections import namedtuple
        ValidationResult = namedtuple('ValidationResult', ['is_valid', 'errors', 'missing_words'])
        
        return ValidationResult(
            is_valid=len(errors) == 0,
            errors=errors,
            missing_words=missing_words
        )
    
    def _validate_words_complete(self, response: str) -> tuple:
        """Words dizisinin tam olup olmadığını kontrol et"""
        errors = []
        missing = []
        
        found_words = set(
            m.lower()
            for m in re.findall(r'word\s*=\s*"([^"]+)"', response, re.IGNORECASE)
        )
        
        if not found_words:
            errors.append("words[] listesi tamamen boş")
            return errors, self.expected_words
        
        for expected in self.expected_words:
            if self._is_word_covered(expected, found_words):
                continue
            missing.append(expected)
        
        if missing:
            errors.append(
                f"words[] eksik kelimeler ({len(missing)}): "
                + ", ".join(f'"{w}"' for w in missing[:6])
                + (" ..." if len(missing) > 6 else "")
            )
        
        # Dil kontrolü
        for word in found_words:
            if any(c in 'çğışöüÇĞİŞÖÜ' for c in word):
                errors.append(f"words[].word Türkçe: '{word}'")
        
        # GRAMMER KELIMELERI anlam kontrolü - word ve meaning aynıysa HATA
        GRAMMER_WORDS_CHECK = {'the', 'of', 'as', 'a', 'an', 'in', 'on', 'at', 'to', 'for', 'with', 'and', 'but', 'or', 'from', 'into'}
        # word = "...", meaning = "..." çiftlerini bul
        word_meaning_pairs = re.findall(
            r'\{\s*word\s*=\s*"([^"]+)"[^}]*meaning\s*=\s*"([^"]+)"[^}]*\}',
            response, re.IGNORECASE | re.DOTALL
        )
        for word_val, meaning_val in word_meaning_pairs:
            word_lower = word_val.lower().strip()
            meaning_lower = meaning_val.lower().strip()
            
            # Boş meaning kontrolü
            if not meaning_val or meaning_val.strip() == "":
                errors.append(
                    f"BOŞ meaning hatası: word='{word_val}' meaning='' (Anlam alanı boş bırakılmış!)"
                )
            # Gramer kelimesi kontrolü
            elif word_lower in GRAMMER_WORDS_CHECK and word_lower == meaning_lower:
                errors.append(
                    f"GRAMMER KELIMESI hatasi: word='{word_val}' meaning='{meaning_val}' (BAGLAMDAKI anlami yaz, kelimenin kendisi degil!)"
                )
        
        return errors, missing
    
    def _is_word_covered(self, expected: str, found_words: set) -> bool:
        """Beklenen kelimenin yanıtta karşılığı var mı?"""
        # 1. Tam eşleşme
        if expected in found_words:
            return True

        # 1.5. Bileşik kelime kontrolü (örn: "endowed" → "well-endowed")
        for found in found_words:
            if f"well-{expected}" in found or f"better-{expected}" in found:
                logger.debug(f"  Bileşik kelime eşleşti: '{expected}' ↔ '{found}'")
                return True
            if expected in found and "-" in found:
                logger.debug(f"  Bileşik kelime parçası eşleşti: '{expected}' ↔ '{found}'")
                return True

        # 2. Kök eşleşmesi
        expected_roots = self.word_to_roots.get(expected, {expected})
        for found in found_words:
            found_roots = self.word_to_roots.get(found, {found})
            if expected_roots & found_roots:
                return True

        # 3. Prefix eşleşmesi
        for found in found_words:
            if self._words_match(expected, found):
                return True

        return False
    
    def _words_match(self, expected: str, found: str) -> bool:
        """
        İki kelimenin aynı kökten gelip gelmediğini kontrol eder.
        Kontrol sırası (en güvenilirden en az güvenilire):
        1. Tam eşleşme
        2. spaCy lemma eşleşmesi
        3. root_map üzerinden lemma eşleşmesi
        4. Prefix eşleşmesi (son çare)
        """
        if expected == found:
            return True

        # spaCy lemma karşılaştırması
        if _spacy_helper.available:
            if _spacy_helper.lemmas_match(expected, found):
                logger.debug(
                    f"  spaCy lemma eşleşti: '{expected}' ↔ '{found}' "
                    f"(lemma: '{_spacy_helper.get_lemma(expected)}')"
                )
                return True

        # root_map lemma eşleşmesi
        exp_roots   = self.word_to_roots.get(expected, {expected})
        found_roots = self.word_to_roots.get(found, {found})
        if exp_roots & found_roots:
            return True

        # Prefix eşleşmesi (son çare)
        if len(expected) < 5 or len(found) < 5:
            return False

        prefix_len = 0
        for a, b in zip(expected, found):
            if a == b:
                prefix_len += 1
            else:
                break

        if prefix_len < 5:
            return False

        return (prefix_len / len(expected) >= 0.7 or
                prefix_len / len(found)    >= 0.7)
    
    def _validate_chunks_language(self, chunks, original_sentence):
        """Modül seviyesi merkezi implementasyona delege et."""
        return _validate_chunks_language_impl(
            chunks,
            original_sentence=original_sentence,
        )
    
    def _detect_english_words_in_turkish_translation(self, response: str) -> dict:
        """
        Tüm Türkçe alanları tek bir metodla kontrol et (Tek Merkezi Yaklaşım).
        
        Returns:
            {
                'turkish_in_words': [(word, field)],  # word alanında Türkçe kelime (HATA: İngilizce olmalı)
                'english_in_word_meanings': [(word, field)],  # word meaning alanında İngilizce kelime (HATA: Türkçe olmalı)
                'english_in_chunk_meanings': [(word, field)]  # chunk meaning alanında İngilizce kelime (HATA: Türkçe olmalı)
            }
        """
        results = {
            'turkish_in_words': [],
            'english_in_word_meanings': [],
            'english_in_chunk_meanings': []
        }
        
        # word alanlarında Türkçe kelime tespiti (HATA: İngilizce olmalı)
        word_fields = re.findall(r'word\s*=\s*"([^"]+)"', response, re.IGNORECASE)
        for word in word_fields:
            # Zeyrek ile kontrol et (YN-01: merkezi singleton)
            try:
                zeyrek_results = _zeyrek_analyze_word(word)
                if zeyrek_results and zeyrek_results[0] and hasattr(zeyrek_results[0][0], 'lemma'):
                    lemma = zeyrek_results[0][0].lemma
                    # Lemma Türkçe karakter içeriyorsa Türkçe kabul et
                    if lemma and any(c in 'çğışöüÇĞİŞÖÜ' for c in lemma):
                        results['turkish_in_words'].append((word, 'word'))
            except (AttributeError, TypeError, IndexError) as e:
                logger.debug(f"Zeyrek turkish_in_words hatası ({word}): {e}")

        # Tüm meaning alanlarını bul
        all_meanings = re.findall(r'meaning\s*=\s*"([^"]+)"', response, re.IGNORECASE)
        
        # words dizisindeki meaning sayısını bul
        word_meaning_count = len(re.findall(r'word\s*=\s*"[^"]+"\s+meaning\s*=\s*"', response, re.IGNORECASE))
        
        # İlk word_meaning_count tanesi word meaning, geri kalanı chunk meaning
        chunk_meanings = all_meanings[word_meaning_count:]

        # chunk meaning alanlarında İngilizce kelime tespiti
        for meaning_text in chunk_meanings:
            words = re.findall(r'\b[a-zA-Z]+\b', meaning_text)
            for word in words:
                # Türkçe karakter varsa, kesinlikle Türkçe
                if any(c in 'çğışöüÇĞİŞÖÜ' for c in word):
                    continue
                
                # Zeyrek ile kontrol et (YN-01: merkezi singleton)
                try:
                    zeyrek_results = _zeyrek_analyze_word(word)
                    if zeyrek_results:
                        continue  # Türkçe, geç
                    else:
                        results['english_in_chunk_meanings'].append((word, 'chunk_meaning'))
                except (AttributeError, TypeError) as e:
                    logger.debug(f"Zeyrek chunk_meaning hatası ({word}): {e}")

        return results
    
    def _apply_post_processing(self, response: str) -> str:
        """
        Post-processing rules uygula:
        - Cümle başındaki kelimelerin büyük harfi korunmalı (AI karışmasın diye)
        """
        # Lowercase zorlaması kaldırıldı - AI'nın verdiği orijinal hali korunacak
        return response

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
