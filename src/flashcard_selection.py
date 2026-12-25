"""Kelime Öğren - kelime seçimi ve filtreleme yardımcıları (mixin)."""

import random
import time

from .common import logger


class FlashcardSelectionMixin:
    def _filter_by_cefr_level(self, entries, difficulty):
        """CEFR seviyesine göre entry'leri filtrele (Sadece TOML seviye alanı, wordfreq yok)"""
        logger.info(f"🔍 CEFR filtreleme: difficulty={difficulty}, toplam={len(entries)}")

        if not difficulty:
            return entries

        LEVEL_MAP = {
            'easy': {'A1', 'A2'},
            'medium': {'B1', 'B2'},
            'hard': {'C1', 'C2'},
        }
        target_levels = LEVEL_MAP.get(difficulty)
        if not target_levels:
            return entries

        def get_level(e):
            lv = getattr(e, 'cefr_level', None)
            return lv.strip().upper() if lv and lv.strip() else None

        toml_entries = [e for e in entries if get_level(e) is not None]
        target_entries = [e for e in toml_entries if get_level(e) in target_levels]

        # Mevcut dağılımı logla
        from collections import Counter
        dist = Counter(get_level(e) for e in toml_entries if get_level(e))
        logger.info(f"  CEFR dağılımı: {dict(sorted(dist.items()))}")
        logger.info(f"  Hedef {target_levels}: {len(target_entries)}/{len(toml_entries)}")

        # Fallback kaldırıldı - yetersiz kelime varsa boş liste döndür
        return target_entries

    def _select_words_by_session(self, filtered_entries, difficulty):
        """Cümle bazlı gruplama ve rastgele kelime seçimi"""
        logger.info(f"🎯 Oturum bazlı kelime seçimi: difficulty={difficulty}, entries={len(filtered_entries)}")

        # Boş entries kontrolü
        if not filtered_entries:
            logger.warning("⚠️ Filtrelenmiş entries boş, geri dönülüyor")
            return []

        # Hata 11 (Option A): session_words feature kaldırıldı - önceki oturum hariç tutma yapılmıyor
        available_entries = filtered_entries

        logger.info(f"📊 Mevcut kelimeler: {len(available_entries)}/{len(filtered_entries)}")
        
        # Cümle bazlı gruplama
        sentence_groups = {}
        for entry in available_entries:
            sentence = getattr(entry, 'sentence', '')
            if not sentence:
                sentence = 'no_sentence'
            if sentence not in sentence_groups:
                sentence_groups[sentence] = []
            sentence_groups[sentence].append(entry)
        
        logger.info(f"📊 Cümle grupları: {len(sentence_groups)} farklı cümle")

        # Bilinemeyen kelimeleri önceliklendir (mastery < 50)
        weak_ids = set()
        strong_ids = set()
        for entry in available_entries:
            word = getattr(entry, 'english', '').lower()
            mastery = self.learning_stats.get_mastery_level(word)
            if mastery < 50:
                weak_ids.add(id(entry))
            else:
                strong_ids.add(id(entry))

        logger.info(f"📈 Bilinemeyen kelimeler: {len(weak_ids)}, Bilinen kelimeler: {len(strong_ids)}")

        # Her cümleden rastgele kelime seç
        selected_words = []
        # HATA-K2: sentence_groups boşsa erken dön
        if not sentence_groups:
            logger.warning("⚠️ Cümle grubu bulunamadı, mevcut tüm kelimeler seçiliyor")
            return available_entries
        words_per_sentence = max(1, min(3, len(available_entries) // len(sentence_groups)))

        for sentence, words in sentence_groups.items():
            # Önce bu cümleden bilinemeyen kelimeleri seç (O(1) lookup with sets)
            weak_in_sentence = [w for w in words if id(w) in weak_ids]
            strong_in_sentence = [w for w in words if id(w) in strong_ids]
            
            # Bilinemeyen kelimeleri öncelikli seç
            if weak_in_sentence:
                selected = random.sample(weak_in_sentence, min(words_per_sentence, len(weak_in_sentence)))
                selected_words.extend(selected)
            # Yeterli bilinemeyen yoksa bilinenlerden seç
            elif strong_in_sentence:
                selected = random.sample(strong_in_sentence, min(words_per_sentence, len(strong_in_sentence)))
                selected_words.extend(selected)
        
        # Yeterli kelime yoksa geriye kalanlardan rastgele seç
        if len(selected_words) < len(available_entries):
            remaining = [e for e in available_entries if e not in selected_words]
            needed = min(len(available_entries) - len(selected_words), len(remaining))
            if needed > 0:
                selected_words.extend(random.sample(remaining, needed))

        # Hata 11 (Option A): session tracking kaldırıldı

        # Karıştır, sonra tekrar zamanı gelmiş/zayıf kelimeleri öne al
        random.shuffle(selected_words)
        selected_words.sort(key=self._review_priority_key)
        
        logger.info(f"✅ Seçilen kelimeler: {len(selected_words)}/{len(available_entries)}")
        return selected_words

    def _review_priority_key(self, entry):
        """Kart sırası: önce tekrar zamanı gelmiş, sonra en yakın vadeli, sonra zayıf."""
        word = (getattr(entry, 'english', '') or '').strip().lower()
        now = time.time()
        due_at = self.learning_stats.get_due_timestamp(word)
        mastery = self.learning_stats.get_mastery_level(word)
        return (0 if due_at <= now else 1, due_at, mastery)

    def _filter_entries_by_mode(self, entries, mode):
        """Tekrar veya zayıf kelime modu için entry'leri seç ve sırala."""
        valid = [
            e for e in entries
            if (getattr(e, 'english', '') or '').strip() and len(e.english.strip()) >= 2
        ]
        if mode == 'weak':
            weak_words = set(self.learning_stats.get_weak_words())
            selected = [e for e in valid if e.english.strip().lower() in weak_words]
            selected.sort(key=lambda e: (
                self.learning_stats.get_mastery_level(e.english.strip().lower()),
                self.learning_stats.get_due_timestamp(e.english.strip().lower()),
            ))
            return selected
        if mode == 'review':
            now = time.time()
            studied = self.learning_stats.stats
            selected = [
                e for e in valid
                if e.english.strip().lower() in studied
                and self.learning_stats.is_word_due(e.english.strip().lower(), now)
            ]
            selected.sort(key=lambda e: self.learning_stats.get_due_timestamp(e.english.strip().lower()))
            return selected
        return valid
