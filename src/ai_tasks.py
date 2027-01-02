"""Kelime Öğren - yüksek seviye AI görevleri (mixin)."""

import random
import re

from .common import WORDFREQ_AVAILABLE, logger, zipf_frequency
from .prompts_v99 import (
    PARAGRAPH_CONTEXT_SYSTEM_PROMPT,
    SYSTEM_PROMPT,
    build_paragraph_context_prompt,
)


class AITaskMixin:
    def generate_example_sentences(self, word, count=3) -> str:
        prompt = (
            f"'{word}' kelimesi için {count} farklı örnek İngilizce cümle oluştur. "
            "Her cümleyi ayrı satırda ver. Structured format kullanma, sadece cümleleri yaz."
        )
        response = self.make_request(prompt, max_tokens=300, system=SYSTEM_PROMPT, cancel_event=getattr(self, "_cancel_event", None))
        if response:
            sentences = [s.strip() for s in response.split("\n") if s.strip() and len(s.strip()) > 10]
            return sentences[:count]
        return []

    def explain_word_usage(self, word, sentence=None) -> str:
        if sentence:
            prompt = (
                f"Aşağıdaki cümlede '{word}' kelimesinin kullanımını detaylı açıkla:\n"
                f"'{sentence}'\nYanıtını TÜRKÇE ver."
            )
        else:
            prompt = f"'{word}' kelimesinin kullanımını detaylı açıkla. Yanıtını TÜRKÇE ver."
        response = self.make_request(prompt, max_tokens=1024, system=SYSTEM_PROMPT, cancel_event=getattr(self, "_cancel_event", None))
        return response or "AI açıklaması şu anda mevcut değil."

    def get_synonyms_antonyms(self, word) -> dict:
        prompt = (
            f"'{word}' kelimesinin İngilizce eş anlamlılarını ve zıt anlamlarını bul. Format:\n"
            "Eş anlamlılar: kelime1, kelime2, kelime3\n"
            "Zıt anlamlılar: kelime4, kelime5"
        )
        response = self.make_request(prompt, max_tokens=512, temperature=0.3, system=SYSTEM_PROMPT, cancel_event=getattr(self, "_cancel_event", None))
        return response or "Eş/zıt anlamlılar bulunamadı."

    def generate_quiz_questions(self, words_list, difficulty="medium") -> str:
        sample_size = min(10, len(words_list))
        if sample_size < 3:
            return "En az 3 kelime gerekir."
        word_sample = ", ".join(random.sample(words_list, sample_size))

        prompt = (
            f"Aşağıdaki İngilizce kelimelerle {difficulty} seviyesinde 3 farklı türde soru oluştur: "
            "boşluk doldurma, tanım eşleştirme ve bağlam kullanımı.\n"
            f"Kelimeler: {word_sample}\n\n"
            "KURALLAR:\n"
            "— Sorular ve seçenekler İNGİLİZCE; kısa açıklamalar TÜRKÇE\n"
            "— Her sorunun doğru cevabı gramer açısından hatasız olmalı\n"
            "— Yanlış seçenekler (distractors) makul ama açıkça yanlış olmalı\n"
            "— Çıktıdan önce her soruyu kendi kendine kontrol et\n\n"
            "ÇIKTI FORMATI (TOML veya markdown kullanma, düz metin):\n\n"
            "[soru]\n"
            "1. Complete the sentence: 'The ___ nature of the problem made it difficult to solve.'\n"
            "A- rare\n"
            "B- ubiquitous\n"
            "C- hidden\n"
            "D- unique\n"
            "Cevap: B\n"
            "Kısa açıklama: 'Ubiquitous' her yerde bulunan anlamına gelir.\n\n"
            "[soru]\n"
            "2. Which word means 'found everywhere'?\n"
            "A- rare\n"
            "B- ubiquitous\n"
            "C- hidden\n"
            "D- unique\n"
            "Cevap: B\n"
            "Kısa açıklama: 'Ubiquitous' 'found everywhere' için doğru eş anlamlıdır.\n\n"
            "Tam olarak 3 soru oluştur.\n"
            "Her sorunun cevabını ve açıklamasını eksiksiz yaz.\n"
            "Çıktıyı yarım bırakma."
        )

        response = self.make_request(prompt, max_tokens=2048, system=SYSTEM_PROMPT, cancel_event=getattr(self, "_cancel_event", None))
        return response or "Quiz soruları oluşturulamadı."

    def create_story_with_words(self, word_list) -> str:
        sample = random.sample(word_list, min(8, len(word_list)))
        words = ", ".join(sample)
        prompt = f"""Write a short English story (100-150 words) that naturally incorporates ALL of these words: {words}

CRITICAL RULES:
- Story must be in ENGLISH only
- ALL provided words must appear at least once in the story
- Use words naturally - do not force them; the story should read fluently
- Bold ONLY the provided vocabulary words (from the list above) like **word** when they first appear
- NEVER bold common words like "the", "a", "an", "to", "of", "in", "on", "at", "is", "are", "was", "were", "and", "but", "or"
- Include a short Turkish summary (2-3 sentences) at the end titled 'Özet:'
- Write exactly ONE story, not multiple
- Story should have a clear beginning, middle, and end
- Grammar and spelling must be correct

Example: If "exemplify" is provided → "This case will **exemplify** the problem." (only "exemplify" is bold, NOT "will" or "the")

Output format (plain text, no markdown code blocks):

Title: [Story Title]

[Story text with **bold** vocabulary words]

Özet:
[Turkish summary]"""
        response = self.make_request(prompt, max_tokens=2048, system=SYSTEM_PROMPT, cancel_event=getattr(self, "_cancel_event", None))
        return response or "Hikaye oluşturulamadı."

    def check_story_word_coverage(self, story_text, toml_words) -> dict:
        """Hikayedeki bold kelimelerin TOML dosyasından gelme oranını hesapla"""
        bold_words = re.findall(r"\*\*([^*]+)\*\*", story_text)
        toml_words_lower = {w.lower() for w in toml_words}
        matched = [w for w in bold_words if w.lower() in toml_words_lower]
        unmatched = [w for w in bold_words if w.lower() not in toml_words_lower]
        coverage = len(matched) / len(bold_words) * 100 if bold_words else 0
        return {
            "total_bold_words": len(bold_words),
            "matched_from_toml": len(matched),
            "coverage_percent": round(coverage, 1),
            "matched_words": matched,
            "unmatched_words": unmatched,
        }

    def suggest_learning_path(self, user_level, weak_areas, known_words_count=0) -> str:
        prompt = f"""Create a 1-week English vocabulary learning plan.

Student Profile:
- Level: {user_level}
- Weak areas: {', '.join(weak_areas)}
- Known vocabulary size: approximately {known_words_count} words

CRITICAL RULES:
- Response must be in TURKISH
- Plan must be realistic and actionable (30-45 minutes per day)
- Each day must include: specific activities, recommended word count, and review strategy
- Include 1 rest day
- Suggest specific techniques for the weak areas mentioned

Output format (plain text, no markdown code blocks):

Haftalık Kelime Öğrenme Planı
================================

Gün 1 - [Theme/Focus]
- Aktivite: [detailed description]
- Hedef: [X new words]
- Teknik: [specific technique]
- Tekrar: [review method]

Gün 2 - [Theme/Focus]
...

[Continue through Day 7]

Genel Tavsiyeler:
[3-4 bullet points with learning tips]"""
        response = self.make_request(prompt, max_tokens=2048, system=SYSTEM_PROMPT, cancel_event=getattr(self, "_cancel_event", None))
        return response or "Öğrenme planı oluşturulamadı."

    def analyze_pronunciation_difficulty(self, word) -> str:
        # Basit heuristic bazlı zorluk hesaplaması (AI yerine)
        word_lower = word.lower().strip()
        length = len(word)

        # Karmaşık harf kombinasyonları
        complex_patterns = sum(
            pattern in word_lower
            for pattern in ("ch", "sh", "th", "ph", "gh", "tion", "sion", "ough", "augh", "eigh")
        )

        # wordfreq Zipf skoru (varsa)
        zipf = 0
        if WORDFREQ_AVAILABLE:
            try:
                zipf = zipf_frequency(word_lower, "en")
            except Exception as e:
                logger.debug(f"wordfreq ZIPF hesaplama hatası ({word_lower}): {e}")

        # Basit zorluk hesaplaması (1-10)
        difficulty = 3
        if length > 8:
            difficulty += 2
        elif length > 5:
            difficulty += 1
        difficulty += complex_patterns
        if zipf > 4:
            difficulty -= 1
        elif zipf < 2:
            difficulty += 1

        return str(max(1, min(10, difficulty)))

    def translate_paragraph_with_context(self, paragraph: str) -> str:
        """Paragraftaki kelimelerin cümle bağlamına göre Türkçe anlamlarını parantez içinde yazar.

        Sözlük anlamı değil, kelimenin geçtiği cümledeki kullanımına uygun
        bağlamsal Türkçe anlam üretilir. İngilizce metin yapısı korunur.
        """
        if not paragraph or not paragraph.strip():
            return "Analiz edilecek paragraf boş."

        prompt = build_paragraph_context_prompt(paragraph)
        response = self.make_request(
            prompt,
            max_tokens=3000,
            temperature=0.2,
            system=PARAGRAPH_CONTEXT_SYSTEM_PROMPT,
        )
        return response or "Paragraf bağlam analizi şu anda mevcut değil."
