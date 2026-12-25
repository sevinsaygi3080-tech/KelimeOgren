"""Kelime Öğren - özel isim (proper noun) yükleme ve tespit (mixin)."""

import os
import re

from tkinter import messagebox

from .analysis import _spacy_helper
from .common import (
    data_path,
    logger,
)


class ProperNounsMixin:
    def load_proper_nouns_from_file(self) -> None:
        file_path = data_path("proper_nouns.txt")
        if os.path.exists(file_path):
            with open(file_path, 'r', encoding='utf-8') as f:
                self.DEFAULT_PROPER_NOUNS = set(line.strip().lower() for line in f if line.strip())
            logger.info(f"Harici proper nouns yüklendi: {len(self.DEFAULT_PROPER_NOUNS)} adet")
        else:
            default_proper = {"tehran", "iran", "syria", "egypt", "iraq", "turkey",
                              "london", "paris", "new", "york", "pharaoh", "moscow",
                              "beijing", "rome", "spain", "germany", "united", "states",
                              "america", "usa", "uk", "iranian"}
            self.DEFAULT_PROPER_NOUNS = set(w.lower() for w in default_proper)
            self.save_proper_nouns_to_file()

    def save_proper_nouns_to_file(self) -> None:
        file_path = data_path("proper_nouns.txt")
        with open(file_path, 'w', encoding='utf-8') as f:
            for noun in sorted(self.DEFAULT_PROPER_NOUNS):
                f.write(noun + '\n')
        logger.info(f"Proper nouns kaydedildi: {file_path} ({len(self.DEFAULT_PROPER_NOUNS)} adet)")

    def is_probably_proper_noun(self, eng_raw, sentence) -> bool:
        """
        Kelimenin özel isim olup olmadığını belirler.
        spaCy NER varsa kullan — yoksa mevcut kural tabanlı sistem.
        """
        try:
            if not eng_raw:
                return False
            token = eng_raw.strip()
            token_lower = token.lower()

            # Cache kontrolü
            if token_lower in self.user_approved_nouns:
                return self.user_approved_nouns[token_lower]

            # Bilinen common words
            if token_lower in self.COMMON_WORDS:
                return False

            # spaCy NER ile özel isim tespiti
            if _spacy_helper.available and sentence:
                try:
                    entities = _spacy_helper.get_entities(sentence)
                    entity_texts = {
                        ent['text'].lower()
                        for ent in entities
                        if ent['label'] in {
                            'PERSON', 'ORG', 'GPE',    # Kişi, kurum, yer
                            'LOC', 'NORP', 'FAC',       # Konum, milliyet, tesis
                            'EVENT', 'WORK_OF_ART',     # Olay, eser
                            'LAW', 'LANGUAGE',           # Yasa, dil
                        }
                    }
                    if token_lower in entity_texts:
                        logger.debug(
                            f"spaCy NER: '{eng_raw}' özel isim olarak tespit edildi"
                        )
                        return True
                except (AttributeError, IndexError, TypeError) as e:
                    logger.debug(f"spaCy NER hatası: {e}")

            # Mevcut kural tabanlı kontroller
            if token_lower in self.DEFAULT_PROPER_NOUNS:
                return True

            if len(token) <= 2:
                return False

            if any(ch.isupper() for ch in token[1:]):
                return True

            if re.fullmatch(r'[A-ZÇĞİÖŞÜ]{2,}', token):
                return True

            if token[0].isupper() and token[1:].islower():
                return False

            return False
        except (AttributeError, TypeError, ValueError) as e:
            logger.error(f"is_probably_proper_noun hata: {e}", exc_info=True)
            return False

    def ask_user_during_study(self, word, sentence) -> bool:
        title = "Bu Kelimeyi Filtrele?"
        message = f"""Kelime: "{word}"
Cümle: "{sentence}"
Bu kelimeyi bir sonraki oturumlarda filtrelemek (çalışmaya dahil etmemek) istiyor musunuz?
Evet: Kelime kalıcı olarak filtrelenir.
Hayır: Kelime çalışmaya dahil edilmeye devam eder."""
        user_response = messagebox.askyesno(title, message)

        # Kullanıcı "Evet" dediğinde TOML'a kaydet
        if user_response:
            self.add_filtered_word_to_toml(word)

        return user_response

    def filter_proper_nouns(self, entries) -> list:
        filtered = []
        removed = []
        for i, e in enumerate(entries):
            if i % 50 == 0:
                logger.info(f"Filtreleme: {i}/{len(entries)}")
            eng_raw = e.english_raw if hasattr(e, 'english_raw') else e.english
            sentence = e.sentence if hasattr(e, 'sentence') else ''
            try:
                if self.is_probably_proper_noun(eng_raw, sentence):
                    removed.append((eng_raw, sentence))
                else:
                    filtered.append(e)
            except (AttributeError, TypeError, ValueError) as ex:
                logger.error(f"Filter hata: {ex} -- ekleniyor: {eng_raw}", exc_info=True)
                filtered.append(e)
        return filtered
