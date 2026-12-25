"""Kelime Öğren - kelime açıklaması metin temizleme ve batch ayrıştırma (mixin)."""

import re

from .common import logger
from .prompts_v99 import build_batch_prompt


class ExplanationParsingMixin:
    def clean_explanation_text(self, text) -> str:
        if not text:
            return text
        text = text.replace('\r\n', '\n').replace('\r', '\n').strip()

        # TOML formatını doğal metne çevir
        lines = []
        for line in text.split('\n'):
            stripped = line.strip()
            if re.match(r'^[A-Za-z_][A-Za-z0-9_]*\s*=\s*["\']', stripped):
                # key = value formatı → sadece value
                parts = stripped.split('=', 1)
                if len(parts) == 2:
                    value = parts[1].strip().strip('"').strip("'")
                    if value:
                        lines.append(value)
                continue
            # Köşeli parantez placeholder'ları temizle
            if '[' in stripped and ']' in stripped:
                continue
            if stripped:
                lines.append(stripped)

        text = '\n'.join(lines)

        # Tekrarlanan satırları temizle
        paragraphs = re.split(r'\n\s*\n+', text)
        seen = set()
        new_pars = []
        for p in paragraphs:
            p_norm = '\n'.join([line.strip() for line in p.split('\n')]).strip()
            if not p_norm:
                continue
            if p_norm not in seen:
                seen.add(p_norm)
                new_pars.append(p_norm)
        cleaned = '\n'.join(new_pars)
        lines = []
        prev = None
        for line in cleaned.split('\n'):
            cur = line.strip()
            if cur == prev:
                continue
            lines.append(line)
            prev = cur
        return '\n'.join(lines).strip()

    def create_batch_prompt(self, word_list) -> str:
        """Batch açıklama istemi üretir."""
        return build_batch_prompt(word_list)

    def parse_batch_response(self, response, word_list) -> dict:
        """✅ GÜNCELLENDİ v99: TOML formatı parsing - tomllib kullanılıyor"""
        # If using v99 prompts, parse TOML format
        if response.strip().startswith('['):
            try:
                # Remove possible markdown fence
                clean = re.sub(r"```[a-z]*\n?", "", response).strip()
                try:
                    import tomllib
                except ImportError:
                    import tomli as tomllib
                data = tomllib.loads(clean)
                results = {}
                word_list_lower = [w.lower() for w in word_list]
                for key, value in data.items():
                    if key.lower() in word_list_lower:
                        # Map TOML fields to internal format
                        explanation = {
                            "visual_hint": value.get("gorsel_ipucu", ""),
                            "explanation": value.get("aciklama", ""),
                            "synonyms": value.get("es_anlamlilar", []),
                            "antonyms": value.get("zit_anlamlilar", []),
                            "examples": value.get("ornek_cumleler", [])
                        }
                        results[key.lower()] = explanation
                return results
            except (tomllib.TOMLDecodeError, ValueError, TypeError) as e:
                logger.warning(f"Batch TOML parse hatası: {e}")
                # Fallback to old format parsing

        # Fallback: old text format parsing
        results = {}
        sections = response.split("---")
        for section in sections:
            lines = section.strip().split('\n')
            if len(lines) < 2:
                continue
            word_line = lines[0].strip()
            if not word_line.startswith("Kelime:"):
                continue
            word = word_line.replace("Kelime:", "").strip().lower()
            if word not in [w.lower() for w in word_list]:
                continue
            explanation = {
                "visual_hint": "",
                "explanation": "",
                "synonyms": "",
                "antonyms": "",
                "examples": []
            }
            for line in lines[1:]:
                if line.startswith("Görsel İpucu:"):
                    explanation["visual_hint"] = line.replace("Görsel İpucu:", "").strip()
                elif line.startswith("Açıklama:"):
                    explanation["explanation"] = line.replace("Açıklama:", "").strip()
                elif line.startswith("Eş Anlamlılar:"):
                    explanation["synonyms"] = line.replace("Eş Anlamlılar:", "").strip()
                elif line.startswith("Zıt Anlamlılar:"):
                    explanation["antonyms"] = line.replace("Zıt Anlamlılar:", "").strip()
                elif line.startswith("- "):
                    explanation["examples"].append(line.strip())
            results[word] = explanation
        return results
