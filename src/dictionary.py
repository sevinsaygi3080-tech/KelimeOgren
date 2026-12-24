"""Kelime Öğren - sözlük, açıklama ve tablo görüntüleyicileri."""

import difflib
import json
import os
import re
import tempfile
import threading
import time
import tkinter as tk
from tkinter import messagebox, scrolledtext, ttk
from typing import Optional

try:
    import tomllib as tomli
except ImportError:
    import tomli

from .analysis import extract_sentence_elements_from_analysis
from .common import (
    ZEYREK_AVAILABLE,
    _make_scoped_scroll,
    _validate_chunks_language_impl,
    build_analysis_html,
    data_path,
    logger,
)
from .data_loader import CacheManager
from .prompts_v99 import SYSTEM_PROMPT, build_batch_prompt, build_visual_hint_prompt

class TTSManager:
    """Sistem TTS komutunu kullanır (espeak Linux, say macOS). Bulunamazsa sessizce döner."""

    def speak(self, text: str) -> bool:
        if not text or not text.strip():
            return False
        import shutil
        import subprocess

        candidates = (
            ["espeak", "-v", "tr", "-s", "150"],
            ["say", "-v", "tr-TR"],
        )
        for command in candidates:
            if shutil.which(command[0]):
                try:
                    subprocess.run(command + [text], check=False, capture_output=True, timeout=30)
                    return True
                except Exception:
                    continue
        return False

class WordExplanationViewer:
    def __init__(self, parent, data_loader=None):
        self.parent = parent
        self.explanations = {}
        self.ai_assistant = None
        self.cache_manager = CacheManager()
        self.data_loader = data_loader

    def set_ai_assistant(self, ai_assistant) -> None:
        self.ai_assistant = ai_assistant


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

    def get_ai_explanation_for_word_in_context(self, word, sentence) -> str:
        word_lower = word.lower().strip()
        cache_key = "ctx_" + re.sub(r'[^\w]', '_', word_lower)

        # 1) Önce önbelleğe bak: AI kapalıyken veya çevrimdışıyken kayıtlı açıklama gösterilir
        try:
            cache = self.load_explanations_cache(self.EXPLANATION_CACHE_FILE)
            cached = cache.get(cache_key)
            if isinstance(cached, dict) and cached.get("explanation"):
                return f"{cached['explanation']}\n\n📦 Önbellekten gösteriliyor (çevrimdışı)."
        except Exception as e:
            logger.warning(f"Bağlam önbelleği okunamadı ({word}): {e}")

        prompt = f"""
        Aşağıdaki cümlede geçen '{word}' kelimesini şu formatta açıkla:
        Görsel İlişkilendirme: [Kelimeyi hatırlamak için Türk öğrencilerin anlayacağı bir görsel ipucu ver. Metafor veya hayal gücü kullan.]
        Açıklama: [Kelimenin bu cümledeki anlamı, bağlamı ve önemi hakkında 2-3 cümlelik bir açıklama yap. Dini, tarihsel veya duygusal bağlam varsa ekle.]
        Cümle: "{sentence}"
        """
        if self.ai_assistant and self.ai_assistant.has_available_provider():
            response = self.ai_assistant.make_request(prompt, max_tokens=512, system=SYSTEM_PROMPT)
            if response:
                try:
                    cache = self.load_explanations_cache(self.EXPLANATION_CACHE_FILE)
                    cache[cache_key] = {
                        "sentence": sentence or "",
                        "explanation": response,
                    }
                    self.save_explanations_cache(cache, self.EXPLANATION_CACHE_FILE)
                except Exception as e:
                    logger.warning(f"Bağlam önbelleğe kaydedilemedi ({word}): {e}")
                return response
        return "AI açıklaması alınamadı."

    def save_ai_content_auto(self, word, content, content_type="general") -> None:
        """AI içeriğini TOML dosyasına güvenle ekler.

        Triple-quote ve özel karakter sorunları json.dumps ile engellenir.
        Benzersiz section key ile duplicate section hatası önlenir.
        """
        type_to_file = {
            "core_meaning": "zaman_gezgini_analizleri.toml",
            "explanation": "ai_aciklamalar.toml",
            "quiz": "ai_quiz_icerikleri.toml",
            "story": "ai_hikaye_icerikleri.toml",
            "plan": "ai_ogrenme_planlari.toml",
            "sentence_analysis": "kelimeler.toml",
        }
        filename = data_path(type_to_file.get(content_type, "ai_uretilen_icerikler.toml"))
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        # Benzersiz section key: KELIME_unixts → duplicate imkansız
        safe_word = re.sub(r'[^A-Za-z0-9_]', '_', word.upper())
        section_key = f"{safe_word}_{int(time.time())}"
        # json.dumps: """ / \\ / \n / \t / kontrol karakterleri hepsini kaçışlar
        safe_content = json.dumps(content, ensure_ascii=False)
        try:
            file_exists = os.path.exists(filename)
            file_is_empty = file_exists and os.path.getsize(filename) == 0
            with open(filename, 'a', encoding='utf-8') as f:
                if not file_exists or file_is_empty:
                    title_map = {
                        "core_meaning": "Zaman Gezgini Analizleri",
                        "explanation": "AI Kelime Açıklamaları",
                        "quiz": "AI Quiz İçerikleri",
                        "story": "AI Hikaye İçerikleri",
                        "plan": "AI Öğrenme Planları",
                        "sentence_analysis": "AI Cümle Analizleri",
                    }
                    title = title_map.get(content_type, "AI Üretilmiş İçerikler")
                    f.write(f"# {title}\n")
                    f.write(f"# Format: TOML\n")
                    f.write(f"#\n")
                f.write(f"\n[{section_key}]\n")
                f.write(f'timestamp = "{timestamp}"\n')
                f.write(f'content = {safe_content}\n')
            logger.info(f"✅ AI içeriği kaydedildi: {filename} [{section_key}]")
            return True
        except (OSError, PermissionError) as e:
            logger.error(f"❌ AI içeriği kaydedilemedi ({content_type}): {e}")
            return False

    def save_combined_explanations(self, word, local_content, ai_content) -> bool:
        """Yerel ve AI açıklamalarını birleşik TOML dosyasına ekler."""
        invalid = {
            "Yükleniyor...",
            "Bu kelime için yerel açıklama bulunamadı.",
            "AI açıklamaları yükleniyor...",
            "AI kullanılamıyor. API key ayarlayın.",
        }
        local_valid = bool(local_content and local_content.strip()
                           and local_content not in invalid)
        ai_valid = bool(ai_content and ai_content.strip()
                           and ai_content not in invalid)
        if not local_valid and not ai_valid:
            return False
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        filename = data_path("birlesik_aciklamalar.toml")
        safe_word = re.sub(r'[^A-Za-z0-9_]', '_', word.upper())
        section_key = f"{safe_word}_{int(time.time())}"
        try:
            file_exists = os.path.exists(filename)
            file_is_empty = file_exists and os.path.getsize(filename) == 0
            with open(filename, 'a', encoding='utf-8') as f:
                if not file_exists or file_is_empty:
                    f.write("# Birleşik Açıklamalar\n")
                    f.write("# Format: TOML\n")
                    f.write("#\n")
                f.write(f"\n[{section_key}]\n")
                f.write(f'timestamp = "{timestamp}"\n')
                if local_valid:
                    f.write(f'local_content = {json.dumps(local_content, ensure_ascii=False)}\n')
                if ai_valid:
                    f.write(f'ai_content = {json.dumps(ai_content, ensure_ascii=False)}\n')
            logger.info(f"✅ Birleşik açıklama kaydedildi: {filename} [{section_key}]")
            return True
        except (OSError, PermissionError) as e:
            logger.error(f"❌ Birleşik açıklama kaydedilemedi: {e}")
            return False


    def show_ai_content_popup(self, word, sentence):
        """AI içeriğini popup pencerede göster"""
        if not self.ai_assistant:
            messagebox.showerror("Hata", "AI asistanı başlatılamadı!")
            return

        loading = tk.Toplevel(self.parent)
        loading.title("AI Yükleniyor...")
        loading.geometry("300x80")
        loading.configure(bg="#f8f9fa")
        tk.Label(loading, text="AI içeriği yükleniyor...",
                 font=("Arial", 11), bg="#f8f9fa").pack(expand=True, pady=20)
        loading.update()

        def _load_in_background():
            content = self.load_ai_enrichment(word, sentence)
            # UI güncellemesi ana thread'e
            loading.after(0, lambda c=content: _show_popup(c))

        def _show_popup(content):
            try:
                if loading.winfo_exists():
                    loading.destroy()
            except tk.TclError:
                pass

            if content:
                content_text = ""
                if content.get("visual_hint"):
                    content_text += f"Görsel İpucu: {content['visual_hint']}\n"
                if content.get("explanation"):
                    content_text += f"Açıklama:\n{content['explanation']}\n"
                if content.get("synonyms"):
                    content_text += f"Eş/Zıt Anlamlılar:\n{content['synonyms']}\n"
                if content.get("examples"):
                    content_text += "Örnek Cümleler:\n"
                    for ex in content["examples"]:
                        content_text += f"- {ex}\n"
                self.save_ai_content_auto(word, content_text, "explanation")

            popup = tk.Toplevel(self.parent)
            popup.title(f"AI: {word.capitalize()}")
            popup.geometry("600x500")
            popup.configure(bg="#f8f9fa")
            popup.rowconfigure(0, weight=1)
            popup.rowconfigure(1, weight=0)
            popup.columnconfigure(0, weight=1)

            text_frame = tk.Frame(popup, bg="#f8f9fa")
            text_frame.grid(row=0, column=0, sticky="nsew", padx=10, pady=(10, 5))

            content_display = scrolledtext.ScrolledText(text_frame, wrap=tk.WORD, font=("Arial", 11),
                                                         bg="white", fg="#2c3e50", padx=10, pady=10)
            content_display.pack(fill="both", expand=True)

            if content:
                if content.get("visual_hint"):
                    content_display.insert(tk.END, f"Görsel İpucu: {content['visual_hint']}\n\n", "bold")
                if content.get("explanation"):
                    content_display.insert(tk.END, f"Açıklama:\n{content['explanation']}\n\n")
                if content.get("synonyms"):
                    content_display.insert(tk.END, f"Eş/Zıt Anlamlılar:\n{content['synonyms']}\n\n")
                if content.get("examples"):
                    content_display.insert(tk.END, "Örnek Cümleler:\n")
                    for ex in content["examples"]:
                        content_display.insert(tk.END, f"- {ex}\n")
            else:
                content_display.insert(tk.END, "AI içeriği alınamadı.")

            content_display.config(state="disabled")

            button_frame = tk.Frame(popup, bg="#f8f9fa")
            button_frame.grid(row=1, column=0, sticky="ew", padx=10, pady=(5, 10))

            close_btn = tk.Button(button_frame, text="Kapat", command=popup.destroy,
                               font=("Arial", 11), bg="#e74c3c", fg="white", padx=20, pady=5)
            close_btn.pack(side=tk.RIGHT)

        threading.Thread(target=_load_in_background, daemon=True).start()

    def load_ai_enrichment(self, word, sentence):
        """AI'dan zenginleştirilmiş içerik yükler"""
        if not self.ai_assistant:
            return {}
        try:
            explanation = self.ai_assistant.explain_word_usage(word, sentence)
            synonyms = self.ai_assistant.get_synonyms_antonyms(word)
            examples = self.ai_assistant.generate_example_sentences(word, count=2)
            visual_hint = self.generate_visual_hint_from_ai(word, sentence)
            return {
                "explanation": explanation,
                "synonyms": synonyms,
                "examples": examples,
                "visual_hint": visual_hint
            }
        except (ConnectionError, TimeoutError, ValueError) as e:
            logger.error(f"AI zenginleştirme hatası: {e}", exc_info=True)
            return {}

    def generate_visual_hint_from_ai(self, word, sentence) -> str:
        """✅ GÜNCELLENDİ v99: prompts_v99 modülü kullanılıyor - optimize edilmiş görsel ipucu"""
        prompt = build_visual_hint_prompt(word, sentence or "")
        if self.ai_assistant and self.ai_assistant.has_available_provider():
            response = self.ai_assistant.make_request(prompt, max_tokens=200, system=SYSTEM_PROMPT)
            if response:
                return response.strip()
        return ""

    def show_explanation_window(self, word, sentence=None) -> None:
        word_lower = word.lower().strip()
        word_lower = re.sub(r'[^\w\s]', '', word_lower)
        explanation_window = tk.Toplevel(self.parent)
        explanation_window.title(f"Kelime Açıklaması: {word_lower.capitalize()}")
        explanation_window.geometry("800x600")
        explanation_window.configure(bg="#f8f9fa")
        main_frame = tk.Frame(explanation_window, bg="#f8f9fa", padx=20, pady=20)
        main_frame.pack(fill=tk.BOTH, expand=True)

        title_label = tk.Label(main_frame, text=f"{word_lower.capitalize()} - Detaylı Açıklama",
                              font=("Arial", 16, "bold"), bg="#f8f9fa", fg="#2c3e50")
        title_label.pack(pady=(0, 15))
        notebook = ttk.Notebook(main_frame)
        notebook.pack(fill="both", expand=True, pady=(0, 15))
        local_frame = ttk.Frame(notebook, padding=10)
        notebook.add(local_frame, text="Yerel Açıklamalar")
        ai_frame = ttk.Frame(notebook, padding=10)
        notebook.add(ai_frame, text="AI Açıklamalar")
        zaman_frame = ttk.Frame(notebook, padding=10)
        notebook.add(zaman_frame, text="🚀 Zaman Gezgini")
        ai_content_frame = ttk.Frame(notebook, padding=10)
        notebook.add(ai_content_frame, text="AI İçeriği Göster")

        local_text = scrolledtext.ScrolledText(local_frame, font=("Arial", 11), wrap="word")
        local_text.pack(fill="both", expand=True)
        local_text.insert("1.0", "Yükleniyor...")
        local_text.config(state="disabled")
        ai_text = scrolledtext.ScrolledText(ai_frame, font=("Arial", 11), wrap="word")
        ai_text.pack(fill="both", expand=True)
        ai_text.insert("1.0", "AI açıklamaları yükleniyor...")
        ai_text.config(state="disabled")
        zaman_text = scrolledtext.ScrolledText(zaman_frame, font=("Arial", 11), wrap="word")
        zaman_text.pack(fill="both", expand=True)
        zaman_text.insert("1.0", "Zaman Gezgini yükleniyor...")
        zaman_text.config(state="disabled")
        ai_content_text = scrolledtext.ScrolledText(ai_content_frame, font=("Arial", 11), wrap="word")
        ai_content_text.pack(fill="both", expand=True)
        ai_content_text.insert("1.0", "AI içeriği yükleniyor...")
        ai_content_text.config(state="disabled")

        # Butonlar için sabit alt frame (scrollbar dışında)
        button_frame = tk.Frame(main_frame, bg="#f8f9fa")
        button_frame.pack(fill="x", pady=10)
        save_button = tk.Button(button_frame, text="💾 Tüm Açıklamaları Kaydet",
                               command=lambda: self.save_all_explanations_manual(word, local_text, ai_text, zaman_text, ai_content_text),
                               font=("Arial", 11), bg="#27ae60", fg="white", padx=20, pady=5)
        save_button.pack(side=tk.LEFT, padx=5)
        close_button = tk.Button(button_frame, text="Kapat", command=explanation_window.destroy,
                               font=("Arial", 11), bg="#e74c3c", fg="white", padx=20, pady=5)
        close_button.pack(side=tk.RIGHT, padx=20)
        self.center_window(explanation_window)
        def load_contents():
            final_local_content = ""
            ai_content = ""
            # YEREL AÇIKLAMALARI YÜKLE
            if sentence:
                ai_contextual_explanation = self.get_ai_explanation_for_word_in_context(word, sentence)
                if "AI açıklaması alınamadı" not in ai_contextual_explanation:
                    final_local_content = ai_contextual_explanation
                else:
                    explanation_text = ""
                    if word_lower in self.explanations:
                        explanation_text = self.clean_explanation_text(self.explanations.get(word_lower, ""))
                    if explanation_text:
                        final_local_content = explanation_text
                    else:
                        final_local_content = ai_contextual_explanation
            else:
                explanation_text = ""
                if word_lower in self.explanations:
                    explanation_text = self.clean_explanation_text(self.explanations.get(word_lower, ""))
                else:
                    candidates = difflib.get_close_matches(word_lower, list(self.explanations.keys()), n=3, cutoff=0.7)
                    if candidates:
                        explanation_text = f"Tam eşleşme bulunamadı. Benzer kelimeler:\n"
                        for cand in candidates:
                            explanation_text += f"{cand}: {self.explanations.get(cand, '')[:100]}...\n"
                    else:
                        explanation_text = "Bu kelime için yerel açıklama bulunamadı."
                final_local_content = explanation_text
            try:
                if explanation_window.winfo_exists():
                    explanation_window.after(0, lambda: self.update_text_widget(local_text, final_local_content))
            except tk.TclError:
                pass
            # AI AÇIKLAMALARINI YÜKLE
            if self.ai_assistant and self.ai_assistant.has_available_provider():
                general_ai_explanation = self.ai_assistant.explain_word_usage(word, sentence)
                synonyms = self.ai_assistant.get_synonyms_antonyms(word)
                examples = self.ai_assistant.generate_example_sentences(word, 2)
                ai_content = f"🤖 Genel Açıklama:\n{general_ai_explanation}\n"
                ai_content += f"🔗 Eş/Zıt Anlamlılar:\n{synonyms}\n"
                ai_content += "🔤 Örnek Cümleler:\n"
                for ex in examples:
                    ai_content += f"• {ex}\n"
                # Çevrimdışı kullanım için önbelleğe kaydet
                self._save_word_to_cache(word_lower, {
                    "explanation": general_ai_explanation or "",
                    "synonyms": synonyms if isinstance(synonyms, str) else "\n".join(synonyms or []),
                    "examples": list(examples or []),
                })
                try:
                    if explanation_window.winfo_exists():
                        # HATA-O16: Early binding ile değeri yakala
                        explanation_window.after(0, lambda c=ai_content: self.update_text_widget(ai_text, c))
                except tk.TclError:
                    pass
            else:
                cached = self.get_cached_explanation(word_lower)
                if isinstance(cached, dict) and cached.get("explanation"):
                    ai_content = "📦 Çevrimdışı mod: önbellekteki kayıtlı açıklama\n\n"
                    ai_content += f"🤖 Genel Açıklama:\n{cached.get('explanation')}\n"
                    if cached.get("synonyms"):
                        ai_content += f"🔗 Eş/Zıt Anlamlılar:\n{cached.get('synonyms')}\n"
                    cached_examples = cached.get("examples") or []
                    if cached_examples:
                        ai_content += "🔤 Örnek Cümleler:\n"
                        for ex in cached_examples:
                            ai_content += f"• {ex}\n"
                else:
                    ai_content = "AI kullanılamıyor (çevrimdışı) ve bu kelime için önbellekte kayıt yok."
                try:
                    if explanation_window.winfo_exists():
                        # HATA-O16: Early binding ile değeri yakala
                        explanation_window.after(0, lambda c=ai_content: self.update_text_widget(ai_text, c))
                except tk.TclError:
                    pass
            # ZAMAN GEZGİNİ İÇERİĞİNİ YÜKLE
            if self.ai_assistant and self.ai_assistant.has_available_provider():
                try:
                    core_meaning = self.ai_assistant.get_core_meaning(word)
                    
                    provider_name = self.ai_assistant.client_preference.upper()
                    if provider_name == "OLLAMA":
                        model_name = self.ai_assistant.ollama_model
                    elif provider_name == "COHERE":
                        model_name = self.ai_assistant.cohere_model
                    else:
                        model_name = "Bilinmeyen"
                    
                    zaman_content = f"📊 Model: {provider_name} | {model_name}\n\n{core_meaning}"
                    self.save_ai_content_auto(word, core_meaning, "core_meaning")
                    
                    try:
                        if explanation_window.winfo_exists():
                            explanation_window.after(0, lambda c=zaman_content: self.update_text_widget(zaman_text, c))
                    except tk.TclError:
                        pass
                except (ConnectionError, TimeoutError, ValueError) as e:
                    zaman_content = f"Zaman Gezgini içeriği alınamadı: {str(e)}"
                    try:
                        if explanation_window.winfo_exists():
                            explanation_window.after(0, lambda c=zaman_content: self.update_text_widget(zaman_text, c))
                    except tk.TclError:
                        pass
            else:
                zaman_content = self.get_cached_core_meaning(word)
                if zaman_content:
                    zaman_content = "📦 Çevrimdışı mod: kayıtlı Zaman Gezgini analizi\n\n" + zaman_content
                else:
                    zaman_content = "AI kullanılamıyor (çevrimdışı) ve bu kelime için kayıtlı Zaman Gezgini analizi yok."
                try:
                    if explanation_window.winfo_exists():
                        explanation_window.after(0, lambda c=zaman_content: self.update_text_widget(zaman_text, c))
                except tk.TclError:
                    pass
            # AI İÇERİĞİNİ YÜKLE (AI İçeriği Göster sekmesi için)
            ai_enrichment_content = self.load_ai_enrichment(word, sentence)
            if ai_enrichment_content:
                content_text = ""
                if ai_enrichment_content.get("visual_hint"):
                    content_text += f"Görsel İpucu: {ai_enrichment_content['visual_hint']}\n\n"
                if ai_enrichment_content.get("explanation"):
                    content_text += f"Açıklama:\n{ai_enrichment_content['explanation']}\n\n"
                if ai_enrichment_content.get("synonyms"):
                    content_text += f"Eş/Zıt Anlamlılar:\n{ai_enrichment_content['synonyms']}\n\n"
                if ai_enrichment_content.get("examples"):
                    content_text += "Örnek Cümleler:\n"
                    for ex in ai_enrichment_content["examples"]:
                        content_text += f"- {ex}\n"
                try:
                    if explanation_window.winfo_exists():
                        explanation_window.after(0, lambda c=content_text: self.update_text_widget(ai_content_text, c))
                except tk.TclError:
                    pass
            else:
                try:
                    if explanation_window.winfo_exists():
                        explanation_window.after(0, lambda: self.update_text_widget(ai_content_text, "AI içeriği alınamadı."))
                except tk.TclError:
                    pass
            # OTOMATIK BIRLESIK KAYDETME
            try:
                if explanation_window.winfo_exists():
                    # HATA-O16: Early binding ile değerleri yakala
                    explanation_window.after(100, lambda flc=final_local_content, ac=ai_content: self.save_combined_explanations(word, flc, ac))
            except tk.TclError:
                pass
        threading.Thread(target=load_contents, daemon=True).start()

    def save_all_explanations_manual(self, word, local_text_widget, ai_text_widget, zaman_text_widget, ai_content_text_widget) -> None:
        """Manuel kaydetme butonu için - tüm 4 sekme içeriklerini kaydeder"""
        try:
            local_text_widget.config(state="normal")
            local_content = local_text_widget.get("1.0", tk.END).strip()
            local_text_widget.config(state="disabled")
            ai_text_widget.config(state="normal")
            ai_content = ai_text_widget.get("1.0", tk.END).strip()
            ai_text_widget.config(state="disabled")
            zaman_text_widget.config(state="normal")
            zaman_content = zaman_text_widget.get("1.0", tk.END).strip()
            zaman_text_widget.config(state="disabled")
            ai_content_text_widget.config(state="normal")
            ai_enrichment_content = ai_content_text_widget.get("1.0", tk.END).strip()
            ai_content_text_widget.config(state="disabled")
            
            success = self.save_all_four_sections(word, local_content, ai_content, zaman_content, ai_enrichment_content)
            if success:
                messagebox.showinfo("Başarılı", "Tüm açıklamalar data/birlesik_aciklamalar.toml dosyasına kaydedildi!")
            else:
                messagebox.showwarning("Uyarı", "Kaydedilecek geçerli içerik bulunamadı!")
        except (OSError, PermissionError) as e:
            messagebox.showerror("Hata", f"Açıklamalar kaydedilemedi: {str(e)}")

    def save_all_four_sections(self, word, local_content, ai_content, zaman_content, ai_enrichment_content) -> bool:
        """Tüm 4 sekme içeriğini ayrı ayrı kaydeder"""
        invalid = {
            "Yükleniyor...",
            "Bu kelime için yerel açıklama bulunamadı.",
            "AI açıklamaları yükleniyor...",
            "AI kullanılamıyor.",
            "Zaman Gezgini yükleniyor...",
            "AI içeriği yükleniyor...",
        }
        
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        safe_word = re.sub(r'[^A-Za-z0-9_]', '_', word.upper())
        
        # Yerel açıklamaları kaydet
        if local_content and local_content.strip() and local_content not in invalid:
            filename = data_path("birlesik_aciklamalar.toml")
            section_key = f"{safe_word}_LOCAL_{int(time.time())}"
            try:
                with open(filename, 'a', encoding='utf-8') as f:
                    f.write(f"\n[{section_key}]\n")
                    f.write(f'timestamp = "{timestamp}"\n')
                    f.write(f'type = "local"\n')
                    f.write(f'content = {json.dumps(local_content, ensure_ascii=False)}\n')
            except (OSError, PermissionError) as e:
                logger.error(f"Yerel açıklama kaydedilemedi: {e}")

        # AI açıklamalarını kaydet
        if ai_content and ai_content.strip() and ai_content not in invalid:
            filename = data_path("birlesik_aciklamalar.toml")
            section_key = f"{safe_word}_AI_{int(time.time())}"
            try:
                with open(filename, 'a', encoding='utf-8') as f:
                    f.write(f"\n[{section_key}]\n")
                    f.write(f'timestamp = "{timestamp}"\n')
                    f.write(f'type = "ai"\n')
                    f.write(f'content = {json.dumps(ai_content, ensure_ascii=False)}\n')
            except (OSError, PermissionError) as e:
                logger.error(f"AI açıklama kaydedilemedi: {e}")

        # Zaman gezgini içeriğini kaydet
        if zaman_content and zaman_content.strip() and zaman_content not in invalid:
            filename = data_path("birlesik_aciklamalar.toml")
            section_key = f"{safe_word}_ZAMAN_{int(time.time())}"
            try:
                with open(filename, 'a', encoding='utf-8') as f:
                    f.write(f"\n[{section_key}]\n")
                    f.write(f'timestamp = "{timestamp}"\n')
                    f.write(f'type = "zaman"\n')
                    f.write(f'content = {json.dumps(zaman_content, ensure_ascii=False)}\n')
            except (OSError, PermissionError) as e:
                logger.error(f"Zaman gezgini kaydedilemedi: {e}")

        # AI enrichment içeriğini kaydet
        if ai_enrichment_content and ai_enrichment_content.strip() and ai_enrichment_content not in invalid:
            filename = data_path("birlesik_aciklamalar.toml")
            section_key = f"{safe_word}_ENRICHMENT_{int(time.time())}"
            try:
                with open(filename, 'a', encoding='utf-8') as f:
                    f.write(f"\n[{section_key}]\n")
                    f.write(f'timestamp = "{timestamp}"\n')
                    f.write(f'type = "enrichment"\n')
                    f.write(f'content = {json.dumps(ai_enrichment_content, ensure_ascii=False)}\n')
            except (OSError, PermissionError) as e:
                logger.error(f"AI enrichment kaydedilemedi: {e}")

        # En az biri kaydedildiyse true döndür
        return bool((local_content and local_content.strip() and local_content not in invalid) or
                   (ai_content and ai_content.strip() and ai_content not in invalid) or
                   (zaman_content and zaman_content.strip() and zaman_content not in invalid) or
                   (ai_enrichment_content and ai_enrichment_content.strip() and ai_enrichment_content not in invalid))

    def update_text_widget(self, text_widget, content) -> None:
        """Text widget'ını güncelle"""
        text_widget.config(state="normal")
        text_widget.delete("1.0", tk.END)
        text_widget.insert("1.0", content)
        text_widget.config(state="disabled")

    def center_window(self, window) -> None:
        try:
            if not window.winfo_exists():
                return
        except tk.TclError:
            return
        window.update_idletasks()
        width = window.winfo_width()
        height = window.winfo_height()
        x = (window.winfo_screenwidth() // 2) - (width // 2)
        y = (window.winfo_screenheight() // 2) - (height // 2)
        window.geometry(f"{width}x{height}+{x}+{y}")

    EXPLANATION_CACHE_FILE = "ai_explanations_cache.toml"

    def get_cached_explanation(self, word) -> Optional[str]:
        cache = self.load_explanations_cache(self.EXPLANATION_CACHE_FILE)
        return cache.get(word.lower().strip(), None)

    def _save_word_to_cache(self, word_lower, entry) -> None:
        """Kelime açıklamasını çevrimdışı kullanım için önbelleğe kaydet."""
        try:
            cache = self.load_explanations_cache(self.EXPLANATION_CACHE_FILE)
            cache[word_lower] = entry
            self.save_explanations_cache(cache, self.EXPLANATION_CACHE_FILE)
        except Exception as e:
            logger.warning(f"Kelime önbelleğe kaydedilemedi ({word_lower}): {e}")

    def get_cached_core_meaning(self, word) -> Optional[str]:
        """zaman_gezgini_analizleri.toml içindeki kelimeye ait son kaydı döndür."""
        try:
            path = data_path("zaman_gezgini_analizleri.toml")
            if not os.path.exists(path):
                return None
            try:
                import tomllib
            except ImportError:
                import tomli as tomllib
            with open(path, "rb") as f:
                data = tomllib.load(f)
            prefix = re.sub(r'[^A-Za-z0-9_]', '_', word.upper()) + "_"
            matches = [
                (key, val.get("content"))
                for key, val in data.items()
                if isinstance(val, dict) and key.startswith(prefix) and val.get("content")
            ]
            if not matches:
                return None
            matches.sort(key=lambda item: item[0])
            return matches[-1][1]
        except Exception as e:
            logger.warning(f"Kayıtlı Zaman Gezgini analizi okunamadı ({word}): {e}")
            return None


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
            except (tomli.TOMLDecodeError, ValueError, TypeError) as e:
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

    def load_explanations_cache(self, cache_file) -> dict:
        """Önbelleği data/user klasöründen yükle"""
        # cache_file sadece dosya adıysa data/user yoluna ekle
        if not os.path.dirname(cache_file):
            cache_file = data_path(cache_file)
        
        if os.path.exists(cache_file) and cache_file.lower().endswith('.toml'):
            try:
                try:
                    import tomllib
                except ImportError:
                    import tomli as tomllib
                with open(cache_file, 'rb') as f:
                    data = tomllib.load(f)
                return data if isinstance(data, dict) else {}
            except (OSError, PermissionError, tomli.TOMLDecodeError, ValueError) as e:
                logger.error(f"Önbellek yüklenemedi: {e}")
                return {}

        return {}

    def save_explanations_cache(self, cache, cache_file) -> None:
        """Önbelleği data/user klasörüne kaydet"""
        try:
            # cache_file sadece dosya adıysa data/user yoluna ekle
            if not os.path.dirname(cache_file):
                cache_file = data_path(cache_file)
            if cache_file.lower().endswith('.toml'):
                try:
                    import tomli_w
                    with open(cache_file, 'wb') as f:
                        tomli_w.dump(cache, f)
                except ImportError:
                    with open(cache_file, 'w', encoding='utf-8') as f:
                        json.dump(cache, f, ensure_ascii=False, indent=2)
            else:
                with open(cache_file, 'w', encoding='utf-8') as f:
                    json.dump(cache, f, ensure_ascii=False, indent=2)
            logger.info(f"Önbellek kaydedildi: {cache_file}")
        except (OSError, PermissionError) as e:
            logger.error(f"Önbellek kaydedilemedi: {e}")


    # ✅ GÜNCELLENDİ: show_core_meaning metodunda model bilgisi gösterimi
    def show_core_meaning(self, word):
        """✅ GÜNCELLENDİ: Model bilgisi de gösteriliyor"""
        if not self.ai_assistant:
            messagebox.showerror("Hata", "AI asistanı başlatılamadı!")
            return

        loading = tk.Toplevel(self.parent)
        loading.title("AI Düşünüyor...")
        loading.geometry("350x120")
        loading.configure(bg="#f8f9fa")
        tk.Label(loading, text="Zaman Gezgini cevap bekliyor...", 
                font=("Arial", 11), bg="#f8f9fa").pack(expand=True, pady=20)
        loading.update()

        def fetch_and_display():
            try:
                core_meaning = self.ai_assistant.get_core_meaning(word)
                
                # UI güncellemelerini ana thread'e yönlendir
                try:
                    if loading.winfo_exists():
                        loading.after(0, lambda: self._show_core_meaning_result(loading, word, core_meaning))
                except tk.TclError:
                    pass
            except (ConnectionError, TimeoutError, ValueError) as e:
                try:
                    if loading.winfo_exists():
                        loading.after(0, lambda err=str(e): self._show_core_meaning_error(loading, err))
                except tk.TclError:
                    pass

        threading.Thread(target=fetch_and_display, daemon=True).start()
    
    def _show_core_meaning_result(self, loading, word, core_meaning) -> None:
        """Ana thread'de çalışır - UI güncellemeleri"""
        try:
            if loading.winfo_exists():
                loading.destroy()
        except tk.TclError:
            pass
        
        provider_name = self.ai_assistant.client_preference.upper()
        if provider_name == "OLLAMA":
            model_name = self.ai_assistant.ollama_model
        elif provider_name == "COHERE":
            model_name = self.ai_assistant.cohere_model
        else:
            model_name = "Bilinmeyen"
        
        # İçeriği otomatik kaydet (sessizce)
        self.save_ai_content_auto(word, core_meaning, "core_meaning")
        
        popup = tk.Toplevel(self.parent)
        popup.title(f"AI: {word.capitalize()}'in Temel Anlamı")
        popup.geometry("600x500")
        popup.configure(bg="#f8f9fa")
        
        main_frame = tk.Frame(popup, bg="#f8f9fa", padx=20, pady=20)
        main_frame.pack(fill="both", expand=True)
        
        title = tk.Label(main_frame, text=f"{word.capitalize()}'in Temel Anlamı",
                        font=("Arial", 16, "bold"), bg="#f8f9fa", fg="#2c3e50")
        title.pack(pady=(0, 10))
        
        model_label = tk.Label(main_frame, text=f"{provider_name} | {model_name}",
                              font=("Arial", 9), bg="#f8f9fa", fg="#7f8c8d")
        model_label.pack(pady=(0, 15))
        
        content = scrolledtext.ScrolledText(main_frame, wrap=tk.WORD, font=("Arial", 11),
                                           bg="white", fg="#2c3e50", padx=10, pady=10)
        content.pack(fill="both", expand=True, pady=(0, 15))
        content.insert("1.0", core_meaning)
        content.config(state="disabled")
        
        close_btn = tk.Button(main_frame, text="Kapat", command=popup.destroy,
                             font=("Arial", 11), bg="#3498db", fg="white",
                             padx=30, pady=8, cursor="hand2")
        close_btn.pack()
        self.center_window(popup)
    
    def _show_core_meaning_error(self, loading, error_msg) -> None:
        """Ana thread'de hata göster"""
        try:
            if loading.winfo_exists():
                loading.destroy()
        except tk.TclError:
            pass
        messagebox.showerror("Hata", f"AI yanıtı alınırken hata oluştu: {error_msg}")

class TableViewer:
    def __init__(self, parent, table_html, sentence, data_loader=None):
        self.window = tk.Toplevel(parent)
        self.window.title("Cümle Analizi Tablosu")
        self.window.geometry("1000x700")
        self.window.configure(bg="#f8f9fa")
        self.data_loader = data_loader
        
        main_frame = tk.Frame(self.window, bg="#f8f9fa", padx=20, pady=20)
        main_frame.pack(fill=tk.BOTH, expand=True)
        title_label = tk.Label(main_frame, text="Cümle Analizi ve Kelime Tablosu",font=("Arial", 16, "bold"), bg="#f8f9fa", fg="#2c3e50")
        title_label.pack(pady=(0, 15))
        sentence_frame = tk.LabelFrame(main_frame, text="Analiz Edilen Cümle",font=("Arial", 12, "bold"), bg="#f8f9fa", fg="#34495e")
        sentence_frame.pack(fill="x", pady=(0, 20))
        # Cümle gösterim mantığını iyileştir
        display_sentence = sentence
        ai_result = None
        
        # Eğer sentence bir analiz içeriyorsa, oradan cümleyi çıkar
        if isinstance(sentence, str) and len(sentence) > 100:
            ai_result = sentence
            sentence_match = re.search(r'Cümle:\s*"([^"]+)"', ai_result)
            if sentence_match:
                display_sentence = sentence_match.group(1)
            else:
                    # İlk tırnak içindeki uzun metni dene
                    all_quotes = re.findall(r'"([^"]{20,})"', ai_result)
                    if all_quotes:
                        display_sentence = all_quotes[0]
                    else:
                        # Cümle çok uzunsa kısalt
                        if len(str(sentence)) > 200:
                            display_sentence = str(sentence)[:200] + "..."
                        else:
                            display_sentence = sentence
        elif isinstance(sentence, str) and len(sentence) > 200:
            # Çok uzun cümleleri kısalt
            display_sentence = sentence[:200] + "..."
        sentence_label = tk.Label(sentence_frame, text=display_sentence,
                                font=("Arial", 11), bg="#f8f9fa", fg="#2c3e50",
                                wraplength=850, justify="left")
        sentence_label.pack(padx=15, pady=10)

        # Scrollable container for content and button
        scroll_container = tk.Canvas(main_frame, bg="#f8f9fa", highlightthickness=0)
        scrollbar = ttk.Scrollbar(main_frame, orient="vertical", command=scroll_container.yview)
        scrollable_frame = tk.Frame(scroll_container, bg="#f8f9fa")

        scrollable_frame.bind(
            "<Configure>",
            lambda e: scroll_container.configure(scrollregion=scroll_container.bbox("all"))
        )

        # Scoped mousewheel binding
        _bind_scroll, _unbind_scroll = _make_scoped_scroll(scroll_container)
        _bind_scroll()
        self.window.bind("<Destroy>", lambda e: _unbind_scroll())

        scroll_container.create_window((0, 0), window=scrollable_frame, anchor="nw")
        scroll_container.configure(yscrollcommand=scrollbar.set)

        scroll_container.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        content_frame = tk.LabelFrame(scrollable_frame, text="Analiz Sonuçları",
                                    font=("Arial", 12, "bold"), bg="#f8f9fa", fg="#34495e")
        content_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        if ai_result:
            self.display_ai_analysis(content_frame, ai_result)
        elif table_html:
            self.display_table_data(content_frame, table_html)
        else:
            no_table_label = tk.Label(content_frame, text="Bu kelime için tablo verisi bulunamadı.",
                                    font=("Arial", 11), bg="#f8f9fa", fg="#7f8c8d")
            no_table_label.pack(pady=20)
        self.create_close_button(scrollable_frame)
        self.center_window()
    
    def create_close_button(self, parent_frame):
        """Kapat butonu oluştur - override edilebilir"""
        close_button = tk.Button(parent_frame, text="Kapat", command=self.window.destroy,
                               font=("Arial", 11), bg="#e74c3c", fg="white",
                               padx=20, pady=5, cursor="hand2")
        close_button.pack(pady=(10, 10))
    
    def display_ai_analysis(self, parent_frame, ai_result):
        notebook = ttk.Notebook(parent_frame)
        notebook.pack(fill="both", expand=True, padx=10, pady=10)
        raw_frame = ttk.Frame(notebook, padding=10)
        notebook.add(raw_frame, text="Tam Analiz")
        text_widget = scrolledtext.ScrolledText(raw_frame, font=("Arial", 10), wrap="word", height=25)
        text_widget.pack(fill="both", expand=True)
        # Format işaretleyicilerini temizle
        cleaned_result = ai_result or "AI analizi alınamadı."
        format_markers = [
            r'\[SENTENCE_ANALYSIS_START\]', r'\[SENTENCE_ANALYSIS_END\]',
            r'\[WORD_TABLE_START\]', r'\[WORD_TABLE_END\]',
            r'\[CHUNK_START\]', r'\[CHUNK_END\]',
            r'\[TRANSLATION_START\]', r'\[TRANSLATION_END\]'
        ]
        for marker in format_markers:
            cleaned_result = re.sub(marker, '', cleaned_result)
        text_widget.insert("1.0", cleaned_result.strip())
        text_widget.config(state="disabled")
        table_data = self.extract_table_from_ai_result(ai_result)
        if table_data:
            table_frame = ttk.Frame(notebook, padding=10)
            notebook.add(table_frame, text="Kelime Tablosu")
            self.create_table_view(table_frame, table_data)
        translation = self.extract_translation_from_ai_result(ai_result)
        if translation:
            translation_frame = ttk.Frame(notebook, padding=10)
            notebook.add(translation_frame, text="Türkçe Çeviri")
            translation_label = tk.Label(translation_frame, text="Türkçe Çeviri:",
                                        font=("Arial", 12, "bold"), fg="#2c3e50")
            translation_label.pack(anchor="w", pady=(10, 5))
            translation_text = tk.Label(translation_frame, text=translation,
                                      font=("Arial", 11), fg="#27ae60",
                                      wraplength=800, justify="left")
            translation_text.pack(anchor="w", padx=20, pady=10)
    
    def extract_table_from_ai_result(self, ai_result) -> str:
        """AI sonucundan KELİME tablosunu çıkar - SADECE TOML format"""
        if not ai_result:
            return None

        data_rows = []

        # SADECE TOML format - Markdown YOK
        # Hem [words] section hem de words = [ formatını destekle
        if '[words]' in ai_result:
            words_match = re.search(r'\[words\].*?(?=\[grammar\]|\[translation\]|\[chunks\]|\Z)', ai_result, re.DOTALL | re.IGNORECASE)
            if words_match:
                words_section = words_match.group(0)
            else:
                words_section = ai_result
        elif 'words = [' in ai_result:
            # words = [ formatı - section header yok
            words_match = re.search(r'words\s*=\s*\[.*?\](?=\s*(?:grammar|translation|chunks|\[|$))', ai_result, re.DOTALL | re.IGNORECASE)
            if words_match:
                words_section = words_match.group(0)
            else:
                # Son çare: words = [ ile başlayan kısmı al
                words_start = ai_result.find('words = [')
                if words_start != -1:
                    # Array'in sonunu bul
                    bracket_count = 0
                    in_array = False
                    array_end = words_start
                    for i, char in enumerate(ai_result[words_start:], words_start):
                        if char == '[':
                            bracket_count += 1
                            in_array = True
                        elif char == ']':
                            bracket_count -= 1
                            if bracket_count == 0 and in_array:
                                array_end = i + 1
                                break
                    words_section = ai_result[words_start:array_end]
                else:
                    words_section = ai_result
        elif 'word = "' in ai_result:
            words_section = ai_result
        else:
            return None

        # HATA-O6: Blok bazlı parse - alan sırası bağımsız
        obj_blocks = re.findall(r'\{([^}]+)\}', words_section, re.DOTALL)
        for block in obj_blocks:
            w = re.search(r'word\s*=\s*"([^"]*)"', block)
            m = re.search(r'meaning\s*=\s*"([^"]*)"', block)
            e = re.search(r'element\s*=\s*"([^"]*)"', block)
            if w and m:
                data_rows.append({'word': w.group(1), 'meaning': m.group(1), 'element': e.group(1) if e else ''})
        # Fallback: satır bazlı parse (blok parse başarısız olursa)
        if not data_rows:
            for line in words_section.split('\n'):
                line = line.strip()
                if 'word = "' in line and 'meaning = "' in line:
                    w = re.search(r'word\s*=\s*"([^"]+)"', line)
                    m = re.search(r'meaning\s*=\s*"([^"]+)"', line)
                    e = re.search(r'element\s*=\s*"([^"]+)"', line)
                    if w and m:
                        data_rows.append({'word': w.group(1), 'meaning': m.group(1), 'element': e.group(1) if e else ''})
        if data_rows:
            return data_rows

        return data_rows if data_rows else None
    
    def extract_translation_from_ai_result(self, ai_result) -> str:
        """Türkçe çeviriyi TOML formatindan çıkar - SADECE TOML"""
        if not ai_result:
            return None

        # SADECE TOML format - Markdown YOK
        # [translation] section'ını bul
        translation_match = re.search(
            r'\[translation\].*?turkish\s*=\s*"([^"]+)"',
            ai_result, re.IGNORECASE | re.DOTALL
        )
        
        if translation_match:
            translation = translation_match.group(1).strip()
            if translation and len(translation) > 5:
                if not self.looks_like_english(translation):
                    logger.info(f"✅ TOML Türkçe çeviri bulundu: {translation[:50]}...")
                    return translation
                else:
                    logger.warning(f"⚠️ TOML çeviri Türkçe değil: {translation[:50]}...")
        
        logger.warning("❌ TOML Türkçe çeviri bulunamadı")
        return "Çeviri bulunamadı"
    

    def looks_like_english(self, text: str) -> bool:
        """True → İngilizce, False → Türkçe.

        Karar sırası:
        1. Türkçe özel karakter → kesin Türkçe
        2. İki+ İngilizce işlev kelimesi → kesin İngilizce
        3. ZEYREK analiz sonucu VAR + Türkçe ek VAR → Türkçe
        4. Yalnızca Türkçe ek → Türkçe (ZEYREK yoksa)
        5. Varsayılan → İngilizce
        """
        if not text or len(text.strip()) < 2:
            return True

        clean = re.sub(r'[^\w\s]', '', text).strip()
        if not clean:
            return True

        # 1. Türkçeye özgü karakterler — hızlı karar, ZEYREK gereksiz
        if any(ch in 'çğışöüÇĞİŞÖÜ' for ch in clean):
            return False

        words = clean.lower().split()

        # 2. İngilizce işlev kelimeleri — iki veya daha fazlası → İngilizce
        EN_MARKERS = {
            'the','and','is','are','was','were','with','from',
            'this','that','for','have','has','been','will','would',
            'could','should','may','might','must',
        }
        if sum(1 for w in words if w in EN_MARKERS) >= 2:
            return True

        # Türkçe ek seti — morfolojik kanıt
        TR_SUFFIXES = {
            'lık','lik','luk','lük','lar','ler','dan','den','tan','ten',
            'da','de','ta','te','ın','in','un','ün','yor','mak','mek',
            'dı','di','du','dü','tı','ti','tu','tü',
            'mış','miş','muş','müş','acak','ecek','arak','erek',
            'ince','unca','ünce','nca','nce',
        }

        def _has_tr_suffix(word: str) -> bool:
            """Kelimenin Türkçe ek ile bitip bitmediğini kontrol eder."""
            w = word.lower()
            return any(
                w.endswith(suf) and len(w) > len(suf) + 1
                for suf in TR_SUFFIXES
            )

        turkish_count = 0

        # 3. ZEYREK destekli kontrol — analiz var VE Türkçe ek var → güvenilir kanıt
        if ZEYREK_AVAILABLE and hasattr(self, '_zeyrek_analyzer') and self._zeyrek_analyzer:
            for word in words:
                if len(word) < 3:
                    continue
                try:
                    results = self._zeyrek_analyzer.analyze(word)
                    # ✅ Düzeltme: salt "analiz döndü" Türkçe kanıtı değil.
                    #    Her iki koşul birlikte → güvenilir Türkçe tespiti.
                    if results and _has_tr_suffix(word):
                        turkish_count += 1
                        if turkish_count >= 2:
                            return False
                except Exception as e:
                    logger.debug(f"_looks_like_english Zeyrek hatası: {e}")

        else:
            # 4. ZEYREK yoksa yalnızca ek kontrolü
            for word in words:
                if len(word) >= 3 and _has_tr_suffix(word):
                    turkish_count += 1
                    if turkish_count >= 2:
                        return False

        # 5. Yeterli Türkçe kanıt yok → İngilizce kabul et
        return True
    
    def create_table_view(self, parent_frame, table_data) -> None:
        columns = ("Kelime", "Bağlamdaki Anlamı", "Cümle Öğesi")
        tree = ttk.Treeview(parent_frame, columns=columns, show="headings", height=15)
        for col in columns:
            tree.heading(col, text=col)
            tree.column(col, width=250, anchor="w")
        for row in table_data:
            tree.insert("", "end", values=(
                row['word'], 
                row['meaning'], 
                row['element']
            ))
        scrollbar = ttk.Scrollbar(parent_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
    
    def display_table_data(self, parent_frame, table_html) -> None:
        matches = []
        # HATA-O7: TOML format desteği ekle
        if 'word = "' in table_html or '[words]' in table_html:
            words_match = re.search(r'\[words\].*?(?=\[grammar\]|\[translation\]|\[chunks\]|\Z)', table_html, re.DOTALL | re.IGNORECASE)
            if words_match:
                words_section = words_match.group(0)
                obj_blocks = re.findall(r'\{([^}]+)\}', words_section, re.DOTALL)
                for block in obj_blocks:
                    w = re.search(r'word\s*=\s*"([^"]*)"', block)
                    m = re.search(r'meaning\s*=\s*"([^"]*)"', block)
                    e = re.search(r'element\s*=\s*"([^"]*)"', block)
                    if w and m:
                        matches.append((w.group(1), m.group(1), e.group(1) if e else ''))
        # HTML tablosunu dene (Cohere formatı)
        if not matches:
            row_pattern = r'<tr>\s*<td class="english-word">([^<]+)</td>\s*<td class="turkish-meaning">([^<]+)</td>\s*<td class="sentence-element">([^<]+)</td>\s*</tr>'
            html_matches = re.findall(row_pattern, table_html, re.DOTALL)
            matches = html_matches
        
        if matches:
            tree_frame = tk.Frame(parent_frame, bg="#f8f9fa")
            tree_frame.pack(fill="both", expand=True, padx=10, pady=10)
            columns = ("Kelime", "Bağlamdaki Anlamı", "Cümle Öğesi")
            tree = ttk.Treeview(tree_frame, columns=columns, show="headings", height=15)
            for col in columns:
                tree.heading(col, text=col)
                tree.column(col, width=250, anchor="w")
            for match in matches:
                english_word = match[0].strip()
                meaning = match[1].strip()
                element = match[2].strip()
                
                # Boş satırları ve separator satırlarını atla
                if english_word and meaning and len(english_word) > 1 and not all(c in '-|' for c in english_word):
                    tree.insert("", "end", values=(english_word, meaning, element))
            scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=tree.yview)
            tree.configure(yscrollcommand=scrollbar.set)
            tree.pack(side="left", fill="both", expand=True)
            scrollbar.pack(side="right", fill="y")
        else:
            text_widget = scrolledtext.ScrolledText(parent_frame, wrap="word", font=("Arial", 10),
                                                  bg="white", height=20)
            text_widget.insert("1.0", "Tablo verisi formatlanamadı. Ham veri:\n" + table_html)
            text_widget.config(state="disabled")
            text_widget.pack(fill="both", expand=True, padx=10, pady=10)
    
    def center_window(self):
        try:
            if not self.window.winfo_exists(): return
        except tk.TclError: return
        self.window.update_idletasks()
        width = self.window.winfo_width()
        height = self.window.winfo_height()
        x = (self.window.winfo_screenwidth() // 2) - (width // 2)
        y = (self.window.winfo_screenheight() // 2) - (height // 2)
        self.window.geometry(f"{width}x{height}+{x}+{y}")

class EnhancedTableViewer(TableViewer):
    """Gelişmiş cümle analizi görüntüleyici"""
    
    def __init__(self, parent, table_html, sentence, data_loader=None, save_on_confirm=False, parent_app=None):
        super().__init__(parent, table_html, sentence, data_loader)
        self.save_on_confirm = save_on_confirm
        self.sentence = sentence
        self.parent_app = parent_app
        # Pencere kapatma protocol handler'ı - onay dialogunu önle
        self.window.protocol("WM_DELETE_WINDOW", self.on_close)
    
    def create_close_button(self, parent_frame):
        """'Tamam' butonu oluştur - override"""
        close_button = tk.Button(parent_frame, text="Tamam", command=self.on_confirm,
                               font=("Arial", 11), bg="#27ae60", fg="white",
                               padx=20, pady=5, cursor="hand2")
        close_button.pack(pady=(10, 10))
    
    def on_confirm(self):
        """Tamam butonuna basıldığında - pencereyi kapat ve arka planda kaydet"""
        # Pencereyi hemen kapat
        self.window.destroy()
        
        # Kayıt işlemini arka planda yap
        if self.save_on_confirm and self.sentence and self.data_loader:
            def save_in_background():
                try:
                    # BAŞARISIZ analiz kontrolü - kaydetme
                    if self.sentence is None or "Cümle analizi başarısız" in self.sentence or "words = []" in self.sentence:
                        if self.parent_app and hasattr(self.parent_app, 'root'):
                            self.parent_app.root.after(0, lambda: messagebox.showwarning(
                                "Analiz Başarısız", 
                                "Cümle analizi başarısız oldu ve kaydedilemez.\n\nLütfen tekrar deneyin veya farklı bir cümle deneyin."
                            ))
                        return
                    
                    provider = self.data_loader.ai_assistant.client_preference if self.data_loader.ai_assistant else "unknown"
                    # self.sentence AI yanıtı (TOML formatında) - orijinal cümleyi çıkar
                    original_sentence = self.get_sentence_from_ai_result(self.sentence)
                    if original_sentence == "Cümle bulunamadı":
                        original_sentence = self.sentence[:100]  # Fallback: ilk 100 karakter
                    saved = self.data_loader.save_sentence_analysis_to_toml(original_sentence, self.sentence, provider=provider)
                    
                    if not saved:
                        # UI güncellemesi için ana thread'e geri dön
                        if self.parent_app and hasattr(self.parent_app, 'root'):
                            self.parent_app.root.after(0, lambda: messagebox.showinfo("Bilgi", "Bu cümle zaten daha önce analiz edilmiş ve kaydedilmiş."))
                    else:
                        # Cümle analizi sonrası kelime listesini güncelle
                        if self.parent_app and hasattr(self.parent_app, 'last_file_path'):
                            if self.parent_app.last_file_path and os.path.exists(self.parent_app.last_file_path):
                                self.parent_app.entries = self.data_loader.parse_kelimeler_toml_native(self.parent_app.last_file_path)
                                if self.parent_app and hasattr(self.parent_app, 'root') and hasattr(self.parent_app, 'file_status_label'):
                                    self.parent_app.root.after(0, lambda: self.parent_app.file_status_label.config(
                                        text=f"✅ {len(self.parent_app.entries)} kelime yüklendi: {os.path.basename(self.parent_app.last_file_path)}",
                                        fg="#27ae60"
                                    ))
                except Exception as e:
                    error_text = str(e)
                    if self.parent_app and hasattr(self.parent_app, 'root'):
                        self.parent_app.root.after(0, lambda: messagebox.showerror("Hata", f"Analiz kaydedilemedi: {error_text}"))
            
            threading.Thread(target=save_in_background, daemon=True).start()
    
    def on_close(self):
        """Pencere X butonu ile kapatıldığında - kaydetmeden kapat"""
        self.window.destroy()
    
    def get_sentence_from_ai_result(self, ai_result) -> str:
        """✅ GELİŞTİRİLMİŞ: AI sonucundan orijinal cümleyi çıkar - DÜZELTİLDİ"""
        if not ai_result:
            return "Cümle bulunamadı"

        # Öncelikle daha spesifik pattern'lerle dene
        sentence_patterns = [
            r'Cümle:\s*\*\*"([^"]+)"\*\*',
            r'Cümle:\s*"([^"]+)"',
            r'İngilizce Cümle[:\s]*"([^"]+)"',
            r'Orijinal Cümle[:\s]*"([^"]+)"',
            r'Sentence[:\s]*"([^"]+)"',
            r'\[words\].*?original_sentence\s*=\s*"([^"]+)"',
            r'Analiz Edilen Cümle[:\s]*"([^"]+)"',
            # TOML format: original_sentence comes before [words]
            r'original_sentence\s*=\s*"([^"]+)"',
        ]
        
        for pattern in sentence_patterns:
            match = re.search(pattern, ai_result, re.IGNORECASE)
            if match:
                sentence = match.group(1).strip()
                if len(sentence) > 10:  # Anlamlı bir cümle uzunluğu kontrolü
                    return sentence
        
        # Ollama formatı için ek kontrol - [SENTENCE_ANALYSIS_START] ile başlayan format
        if "[SENTENCE_ANALYSIS_START]" in ai_result:
            # İlk cümleyi bulmaya çalış
            lines = ai_result.split('\n')
            for line in lines:
                line = line.strip()
                if line and not line.startswith('[') and not line.startswith('-') and len(line) > 10:
                    # Cümle olabilecek bir satır bulundu
                    if not any(keyword in line.lower() for keyword in ['yapı:', 'anlam:', 'dilbilgisi:', 'structure:', 'meaning:', 'grammar:']):
                        return line[:200]  # İlk 200 karakteri al
        
        # Eğer spesifik pattern'lerle bulamazsak, bölüm başlığından sonraki ilk tırnak içini ara
        section_match = re.search(r'\[words\](.*?)(?=\[|\Z)', ai_result, re.IGNORECASE | re.DOTALL)
        if section_match:
            section_content = section_match.group(1)
            # Bölüm içindeki ilk tırnak içi metni ara
            quote_match = re.search(r'"([^"]{15,})"', section_content)
            if quote_match:
                potential_sentence = quote_match.group(1).strip()
                # Basit bir İngilizce cümle kontrolü
                if (len(potential_sentence.split()) >= 3 and 
                    any(word in potential_sentence.lower() for word in ['the', 'is', 'are', 'was', 'were', 'and', 'but', 'for'])):
                    return potential_sentence
        
        # Son çare: tüm metindeki en uzun tırnak içi İngilizce metni bul
        all_quotes = re.findall(r'"([^"]{20,})"', ai_result)
        if all_quotes:
            # En uzun tırnak içi metni al ve İngilizce olup olmadığını kontrol et
            longest_quote = max(all_quotes, key=len)
            # Basit İngilizce kelime varlığı kontrolü
            english_indicators = ['the', 'is', 'are', 'was', 'were', 'and', 'but', 'for', 'with', 'that', 'this']
            if any(indicator in longest_quote.lower() for indicator in english_indicators):
                return longest_quote.strip()
        
        return "Cümle bulunamadı"
    
    def display_ai_analysis(self, parent_frame, ai_result):
        """✅ GÜNCELLENDİ: Gelişmiş cümle analizi görüntüleme - CÜMLE BULMA İYİLEŞTİRİLDİ"""
        notebook = ttk.Notebook(parent_frame)
        notebook.pack(fill="both", expand=True, padx=10, pady=10)
        
        # 1. Tam Analiz Sekmesi - Format işaretleyicilerini temizle
        raw_frame = ttk.Frame(notebook, padding=10)
        notebook.add(raw_frame, text="📋 Tam Analiz")
        text_widget = scrolledtext.ScrolledText(raw_frame, font=("Arial", 10), wrap="word", height=20)
        text_widget.pack(fill="both", expand=True)
        
        # Format işaretleyicilerini temizle
        cleaned_result = ai_result or "AI analizi alınamadı."
        format_markers = [
            r'\[SENTENCE_ANALYSIS_START\]', r'\[SENTENCE_ANALYSIS_END\]',
            r'\[WORD_TABLE_START\]', r'\[WORD_TABLE_END\]',
            r'\[CHUNK_START\]', r'\[CHUNK_END\]',
            r'\[TRANSLATION_START\]', r'\[TRANSLATION_END\]'
        ]
        for marker in format_markers:
            cleaned_result = re.sub(marker, '', cleaned_result)
        text_widget.insert("1.0", cleaned_result.strip())
        text_widget.config(state="disabled")
        
        # 2. Kelime Tablosu Sekmesi
        table_data = self.extract_table_from_ai_result(ai_result)
        logger.info(f"📊 Tablo verisi: {len(table_data) if table_data else 0} satır bulundu")
        table_tab_index = None
        if table_data:
            table_frame = ttk.Frame(notebook, padding=10)
            notebook.add(table_frame, text="📊 Kelime Tablosu")
            self.create_enhanced_table_view(table_frame, table_data)
            table_tab_index = notebook.index("end") - 1
        else:
            logger.warning("⚠️ Tablo verisi bulunamadı - ham AI yanıtı:")
            logger.warning(ai_result[:500] if ai_result else "None")
        
        # 3. Dilbilgisi Analizi Sekmesi
        grammar_data = self.extract_grammar_analysis(ai_result)
        if grammar_data:
            grammar_frame = ttk.Frame(notebook, padding=10)
            notebook.add(grammar_frame, text="📚 Dilbilgisi")
            self.create_grammar_view(grammar_frame, grammar_data)
        
        # 4. Cümle Analizi Sekmesi (cümle öğeleri)
        sentence_elements_data = self.extract_sentence_elements(ai_result)
        sentence_elements_frame = ttk.Frame(notebook, padding=10)
        notebook.add(sentence_elements_frame, text="🔍 Cümle Analizi")
        if sentence_elements_data:
            self.create_chunks_view(sentence_elements_frame, sentence_elements_data)
            logger.info(f"🔍 {len(sentence_elements_data)} cümle öğesi bulundu ve gösteriliyor")
        else:
            # Cümle öğesi verisi yoksa bilgi mesajı göster
            no_elements_label = tk.Label(sentence_elements_frame,
                                     text="⚠️ Bu cümle için cümle analizi bulunamadı.\n\n"
                                          "AI'dan gelen yanıtta '[cümle_öğeleri]' bölümü olmayabilir veya\n"
                                          "format farklı olabilir.\n\n"
                                          "Tam Analiz sekmesinden ham veriyi kontrol edebilirsiniz.",
                                     font=("Arial", 11), fg="#7f8c8d", bg="#f8f9fa",
                                     justify="center")
            no_elements_label.pack(expand=True, pady=50)
            logger.warning(f"⚠️ Cümle analizi bulunamadı. AI sonucu: {ai_result[:200] if ai_result else 'None'}...")

        # 5. Chunk Analizi Sekmesi (anlamlı kelime grupları: Chunk N – metin, Anlamı: açıklama)
        chunks_data = self.extract_chunks_from_analysis(ai_result)
        chunks_new_frame = ttk.Frame(notebook, padding=10)
        notebook.add(chunks_new_frame, text="🧩 Chunk Analizi")
        if chunks_data:
            self.create_new_chunks_view(chunks_new_frame, chunks_data)
            logger.info(f"🧩 {len(chunks_data)} chunk bulundu ve gösteriliyor")
        else:
            # Chunk verisi yoksa bilgi mesajı göster
            no_chunk_label = tk.Label(chunks_new_frame,
                                     text="⚠️ Bu cümle için chunk analizi bulunamadı.\n\n"
                                          "AI'dan gelen yanıtta '[chunk]' bölümü olmayabilir veya\n"
                                          "format farklı olabilir.\n\n"
                                          "Tam Analiz sekmesinden ham veriyi kontrol edebilirsiniz.",
                                     font=("Arial", 11), fg="#7f8c8d", bg="#f8f9fa",
                                     justify="center")
            no_chunk_label.pack(expand=True, pady=50)
            logger.warning(f"⚠️ Chunk analizi bulunamadı. AI sonucu: {ai_result[:200] if ai_result else 'None'}...")

        # 6. Türkçe Çeviri Sekmesi - ✅ GÜNCELLENDİ: DAHA GÜVENLİ ÇEVİRİ GÖSTERİMİ
        translation = self.extract_translation_from_ai_result(ai_result)
        translation_frame = ttk.Frame(notebook, padding=10)
        notebook.add(translation_frame, text="🔤 Çeviri")
        
        # Ana çerçeve
        main_trans_frame = tk.Frame(translation_frame)
        main_trans_frame.pack(fill="both", expand=True, padx=10, pady=10)
        
        # ✅ İYİLEŞTİRİLDİ: Cümle bulma algoritması güçlendirildi
        original_label = tk.Label(main_trans_frame, text="İngilizce Cümle:", 
                                font=("Arial", 12, "bold"), fg="#2c3e50")
        original_label.pack(anchor="w", pady=(0, 5))
        
        original_sentence = self.get_sentence_from_ai_result(ai_result)
        original_text = tk.Text(main_trans_frame, font=("Arial", 11), wrap="word", 
                              height=3, bg="#f8f9fa", relief="flat")
        original_text.pack(fill="x", pady=(0, 15))
        
        if original_sentence != "Cümle bulunamadı":
            original_text.insert("1.0", original_sentence)
            sentence_status = "✅ Bulundu"
            sentence_color = "#27ae60"
        else:
            # Cümle bulunamazsa yardımcı bilgi göster
            original_text.insert("1.0", "Orijinal cümle AI yanıtında tespit edilemedi.\n\n"
                                   "AI yanıtının 'Cümle:' başlığı altında cümleyi vermesi gerekiyor.\n"
                                   "Tam analiz sekmesinden ham AI yanıtını inceleyebilirsiniz.")
            sentence_status = "⚠️ Bulunamadı"
            sentence_color = "#e74c3c"
        
        original_text.config(state="disabled")
        
        # Cümle durumu göstergesi
        sentence_status_frame = tk.Frame(main_trans_frame)
        sentence_status_frame.pack(fill="x", pady=5)
        tk.Label(sentence_status_frame, text="Cümle Durumu:", 
               font=("Arial", 10, "bold"), fg="#7f8c8d").pack(side=tk.LEFT)
        tk.Label(sentence_status_frame, text=sentence_status, 
               font=("Arial", 10), fg=sentence_color).pack(side=tk.LEFT, padx=10)
        
        # Türkçe çeviri
        trans_label = tk.Label(main_trans_frame, text="Türkçe Çeviri:", 
                             font=("Arial", 12, "bold"), fg="#27ae60")
        trans_label.pack(anchor="w", pady=(15, 5))
        
        trans_text = tk.Text(main_trans_frame, font=("Arial", 11), wrap="word", 
                           height=4, bg="#e8f6f3", relief="flat")
        trans_text.pack(fill="x", pady=(0, 10))
        
        if translation and translation != "Çeviri bulunamadı":
            trans_text.insert("1.0", translation)
            trans_status = "✅ İyi"
            status_color = "#27ae60"
        else:
            trans_text.insert("1.0", "Türkçe çeviri bulunamadı.\nAI yanıtında Türkçe çeviri tespit edilemedi.\nTam analiz sekmesinden detayları inceleyebilirsiniz.")
            trans_status = "⚠️ Bulunamadı"
            status_color = "#e74c3c"
        
        trans_text.config(state="disabled")
        
        # Çeviri kalitesi değerlendirmesi
        quality_frame = tk.Frame(main_trans_frame)
        quality_frame.pack(fill="x", pady=10)
        quality_label = tk.Label(quality_frame, text="Çeviri Durumu:", 
                               font=("Arial", 10, "bold"), fg="#7f8c8d")
        quality_label.pack(side=tk.LEFT)
        quality_value = tk.Label(quality_frame, text=trans_status, 
                               font=("Arial", 10), fg=status_color)
        quality_value.pack(side=tk.LEFT, padx=10)
        
        # Yardımcı bilgiler
        if original_sentence == "Cümle bulunamadı" or translation == "Çeviri bulunamadı":
            help_label = tk.Label(main_trans_frame, 
                                text="💡 İpucu: AI'dan '[words]' ve '[translation]' başlıkları altında veri istediğinizden emin olun.",
                                font=("Arial", 9), fg="#e67e22", justify="left")
            help_label.pack(anchor="w", pady=5)
        
        # Tablo sekmesini varsayılan olarak göster (varsa)
        if table_tab_index is not None:
            notebook.select(table_tab_index)
            logger.info(f"📊 Tablo sekmesi aktif yapıldı (index: {table_tab_index})")
        
        # HTML Export butonu
        export_frame = tk.Frame(main_trans_frame, bg="#f8f9fa")
        export_frame.pack(fill="x", pady=(15, 5))
        tk.Button(export_frame, text="🌐 HTML Olarak Görüntüle", 
                 command=lambda: self.export_analysis_to_html(ai_result, original_sentence),
                 font=("Arial", 10), bg="#3498db", fg="white", padx=15).pack(side=tk.LEFT, padx=5)
    
    def export_analysis_to_html(self, ai_result, sentence) -> str:
        """Cümle analizini HTML olarak dışa aktar ve tarayıcıda aç"""
        if not ai_result:
            messagebox.showwarning("Uyarı", "Görüntülenecek analiz bulunamadı.")
            return

        # AI yanıtından parçaları çıkar; bulunan her şey HTML'e eklenir
        words = self.extract_table_from_ai_result(ai_result) or []
        translation = self.extract_translation_from_ai_result(ai_result) or ""
        if translation == "Çeviri bulunamadı":
            translation = ""
        try:
            grammar = self.extract_grammar_analysis(ai_result) if hasattr(self, "extract_grammar_analysis") else {}
        except Exception:
            grammar = {}

        original = sentence
        if hasattr(self, "get_sentence_from_ai_result"):
            extracted = self.get_sentence_from_ai_result(ai_result)
            if extracted and extracted != "Cümle bulunamadı":
                original = extracted

        try:
            import webbrowser
            out_dir = tempfile.mkdtemp(prefix="kelimeogren-html-")
            out_path = os.path.join(out_dir, "cumle_analizi.html")
            with open(out_path, "w", encoding="utf-8") as f:
                f.write(build_analysis_html(original, translation, grammar, words))
            webbrowser.open("file://" + out_path)
            messagebox.showinfo("HTML Hazır", f"Analiz HTML olarak oluşturuldu ve tarayıcıda açıldı:\n{out_path}")
            return out_path
        except OSError as e:
            logger.error(f"HTML dışa aktarma hatası: {e}")
            messagebox.showerror("Hata", f"HTML dosyası oluşturulamadı: {e}")
            return None
    
    def extract_grammar_analysis(self, ai_result) -> dict:
        """Dilbilgisi analizini çaikar - DÜZELTÍLDÍ"""
        if not ai_result:
            return {}
        section = re.search(r'\[grammar\](.*?)(?=\[|\Z)', ai_result, re.DOTALL | re.IGNORECASE)
        if not section:
            return {}
        content = section.group(1)
        out = {}
        for key, label in (("structure", "Yapı"), ("tense", "Zaman"), ("voice", "Çatı")):
            m = re.search(rf'{key}\s*=\s*"([^"]+)"', content, re.IGNORECASE)
            if m:
                out[label] = re.sub(r'\s+', ' ', m.group(1).strip())
        return out
    
    def extract_sentence_elements(self, ai_result) -> dict:
        """Cümle öğelerini çıkarır - cümle_öğeleri için"""
        elements = []
        if not ai_result:
            logger.warning("⚠️ extract_sentence_elements: ai_result boş!")
            return elements

        # Modül fonksiyonunu kullan - cümle_öğeleri parser
        return extract_sentence_elements_from_analysis(ai_result)

    def validate_chunks_language(self, chunks, original_sentence):
        """
        Modül seviyesi merkezi implementasyona delege et.
        Zeyrek analyzer: merkezi singleton (_get_zeyrek_analyzer) kullanır.
        """
        return _validate_chunks_language_impl(
            chunks,
            original_sentence=original_sentence,
        )

    def extract_chunks_from_analysis(self, ai_result) -> list:
        """Yeni chunk analizi formatını çıkarır - chunk için"""
        chunks = []
        if not ai_result:
            logger.warning("⚠️ extract_chunks_from_analysis: ai_result boş!")
            return chunks

        # Modül fonksiyonunu kullan - chunk parser (yeni format)
        import sys
        module = sys.modules[__name__]
        return module.extract_chunks_from_analysis(ai_result)
    
    
    def create_grammar_view(self, parent_frame, grammar_data) -> None:
        """Dilbilgisi görünümü oluştur"""
        for section, content in grammar_data.items():
            section_frame = tk.Frame(parent_frame)
            section_frame.pack(fill="x", pady=5)
            tk.Label(section_frame, text=f"{section}:", 
                    font=("Arial", 11, "bold"), fg="#2c3e50").pack(anchor="w")
            tk.Label(section_frame, text=content,
                    font=("Arial", 10), fg="#34495e", wraplength=600, justify="left").pack(anchor="w")
    
    def create_enhanced_table_view(self, parent_frame, table_data) -> None:
        """Gelişmiş tablo görünümü - düzeltilmiş"""
        # Ana container frame
        container = tk.Frame(parent_frame, bg="#f8f9fa")
        container.pack(fill="both", expand=True, padx=5, pady=5)
        
        columns = ("Kelime", "Bağlamdaki Anlamı", "Cümle Öğesi", "Türkçe Karşılığı")
        tree = ttk.Treeview(container, columns=columns, show="headings", height=12)
        
        # Sütun genişlikleri
        tree.column("Kelime", width=100, anchor="w", minwidth=80)
        tree.column("Bağlamdaki Anlamı", width=300, anchor="w", minwidth=200)
        tree.column("Cümle Öğesi", width=150, anchor="w", minwidth=100)
        tree.column("Türkçe Karşılığı", width=120, anchor="w", minwidth=80)
        
        for col in columns:
            tree.heading(col, text=col)
        
        # Verileri ekle
        for row in table_data:
            turkish_meaning = self.simple_translate(row['word'])
            tree.insert("", "end", values=(
                row['word'], 
                row['meaning'], 
                row['element'],
                turkish_meaning
            ))
        
        # Scrollbar
        scrollbar = ttk.Scrollbar(container, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        
        # Pack
        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # Bilgi label
        info_label = tk.Label(parent_frame, 
                             text=f"Toplam {len(table_data)} kelime",
                             font=("Arial", 9), fg="#7f8c8d", bg="#f8f9fa")
        info_label.pack(anchor="e", padx=5, pady=(0, 5))
    
    def simple_translate(self, word) -> str:
        """Basit kelime çevirisi"""
        simple_dict = {
            "the": "belirli tanımlık",
            "a": "belirsiz tanımlık", 
            "an": "belirsiz tanımlık",
            "is": "olmak",
            "are": "olmak",
            "was": "olmak",
            "were": "olmak",
            "have": "sahip olmak",
            "has": "sahip olmak",
            "had": "sahip olmak",
            "do": "yapmak",
            "does": "yapmak",
            "did": "yapmak",
            "will": "gelecek zaman",
            "would": "koşul",
            "could": "yetenek",
            "should": "gereklilik",
            "may": "olasılık",
            "might": "olasılık",
            "must": "zorunluluk"
        }
        return simple_dict.get(word.lower(), "")

    def create_chunks_view(self, parent_frame, chunks_data) -> None:
        """Cümle öğeleri görünümü — NP/VP/PP dilbilgisi yapısı."""
        if not chunks_data:
            tk.Label(
                parent_frame,
                text="Cümle analizi bulunamadı.",
                font=("Arial", 11), fg="#7f8c8d", bg="#f8f9fa",
            ).pack(pady=20)
            return

        tk.Label(
            parent_frame,
            text="🔍 Dilbilgisi Yapısı (Cümle Öğeleri)",
            font=("Arial", 14, "bold"), fg="#2c3e50", bg="#f8f9fa",
        ).pack(pady=(0, 15))

        # Scrollable alan
        canvas    = tk.Canvas(parent_frame, bg="#f8f9fa", highlightthickness=0)
        scrollbar = ttk.Scrollbar(parent_frame, orient="vertical", command=canvas.yview)
        inner     = tk.Frame(canvas, bg="#f8f9fa")

        inner.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all")),
        )
        canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        # HATA-O13: _make_scoped_scroll kullan (manuel binding yerine)
        _bind_scroll, _unbind_scroll = _make_scoped_scroll(canvas)
        _bind_scroll()
        # Not: _unbind_scroll otomatik olarak canvas destroy edildiğinde çağrılır

        canvas.pack(side="left",  fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        TYPE_COLORS = {
            "NP":   "#3498db",
            "VP":   "#e74c3c",
            "PP":   "#27ae60",
            "ADJP": "#9b59b6",
            "ADVP": "#f39c12",
            "CP":   "#1abc9c",
        }

        for element in chunks_data:
            chunk_text = element.get('chunk', element.get('text', ''))
            elem_type  = element.get('type', '')
            elem_func  = element.get('function', '')
            elem_trans = element.get('translation', '')

            color = TYPE_COLORS.get(elem_type.upper(), "#7f8c8d")

            card = tk.Frame(inner, bg="white", relief="ridge", borderwidth=2)
            card.pack(fill="x", padx=10, pady=5)

            # Tür rozeti + metin
            top = tk.Frame(card, bg="white")
            top.pack(fill="x", padx=10, pady=(8, 2))

            tk.Label(
                top, text=elem_type,
                font=("Arial", 10, "bold"), fg="white", bg=color,
                padx=8, pady=2,
            ).pack(side="left", padx=(0, 10))

            tk.Label(
                top, text=chunk_text,
                font=("Arial", 12, "bold"), fg="#2c3e50", bg="white",
            ).pack(side="left")

            if elem_func:
                tk.Label(
                    card, text=f"Görev: {elem_func}",
                    font=("Arial", 10), fg="#7f8c8d", bg="white",
                ).pack(anchor="w", padx=10, pady=(0, 2))

            if elem_trans:
                row = tk.Frame(card, bg="#ecf0f1")
                row.pack(fill="x", padx=10, pady=(0, 8))
                tk.Label(
                    row, text=f"Türkçe: {elem_trans}",
                    font=("Arial", 11), fg="#27ae60", bg="#ecf0f1",
                    wraplength=680,
                ).pack(anchor="w", padx=10, pady=5)

        tk.Label(
            parent_frame,
            text=f"Toplam {len(chunks_data)} cümle öğesi",
            font=("Arial", 9), fg="#7f8c8d", bg="#f8f9fa",
        ).pack(anchor="e", padx=5, pady=5)

    def create_new_chunks_view(self, parent_frame, chunks_data) -> None:
        """Yeni chunk analizi görünümü oluştur (Chunk N – metin, Anlamı: açıklama)"""
        if not chunks_data:
            tk.Label(parent_frame, text="Chunk analizi bulunamadı.",
                    font=("Arial", 11), fg="#7f8c8d", bg="#f8f9fa").pack(pady=20)
            return

        # Başlık
        header = tk.Label(parent_frame, text="🧩 Anlamlı Kelime Grupları (Chunks)",
                         font=("Arial", 14, "bold"), fg="#2c3e50", bg="#f8f9fa")
        header.pack(pady=(0, 15))

        # Scrollable frame
        canvas = tk.Canvas(parent_frame, bg="#f8f9fa", highlightthickness=0)
        scrollbar = ttk.Scrollbar(parent_frame, orient="vertical", command=canvas.yview)
        scrollable_frame = tk.Frame(canvas, bg="#f8f9fa")

        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )

        # Scoped mousewheel binding
        _bind_scroll, _unbind_scroll = _make_scoped_scroll(canvas)
        _bind_scroll()
        # HATA-O12: info_win üzerinde bind et (parent_frame değil)
        info_win = parent_frame.winfo_toplevel()
        info_win.bind("<Destroy>", lambda e: _unbind_scroll(), add=True)

        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # Chunk kartları
        # HATA-O19: enumerate kullanarak O(n²)'den O(n)'e düşür
        for idx, chunk in enumerate(chunks_data, 1):
            chunk_frame = tk.Frame(scrollable_frame, bg="white", relief="ridge", borderwidth=2)
            chunk_frame.pack(fill="x", padx=10, pady=8)

            # Chunk numarası ve metin
            chunk_num = chunk.get('number', idx)
            chunk_text = chunk.get('chunk', '')
            chunk_meaning = chunk.get('meaning', '')

            num_label = tk.Label(chunk_frame, text=f"Chunk {chunk_num}",
                               font=("Arial", 11, "bold"), fg="#3498db", bg="white")
            num_label.pack(anchor="w", padx=10, pady=(8, 2))

            text_label = tk.Label(chunk_frame, text=chunk_text,
                                 font=("Arial", 12), fg="#2c3e50", bg="white", wraplength=700)
            text_label.pack(anchor="w", padx=10, pady=(2, 5))

            # Anlamı
            meaning_frame = tk.Frame(chunk_frame, bg="#ecf0f1")
            meaning_frame.pack(fill="x", padx=10, pady=(0, 8))

            meaning_label = tk.Label(meaning_frame, text=f"Anlamı: {chunk_meaning}",
                                     font=("Arial", 11), fg="#27ae60", bg="#ecf0f1", wraplength=680)
            meaning_label.pack(anchor="w", padx=10, pady=5)

        # Bilgi label
        info_label = tk.Label(parent_frame,
                             text=f"Toplam {len(chunks_data)} kelime grubu",
                             font=("Arial", 9), fg="#7f8c8d", bg="#f8f9fa")
        info_label.pack(anchor="e", padx=5, pady=(5, 5))

class DictionaryGenerator:
    def __init__(self, parent, data_loader):
        self.parent = parent
        self.data_loader = data_loader
        self.word_pairs = []
    
    def setup_search(self, word_frame) -> None:
        search_frame = tk.Frame(word_frame, bg="#f8f9fa")
        search_frame.pack(fill="x", pady=5)
        # ✅ GELİŞMİŞ: Gelişmiş arama çubuğu
        tk.Label(search_frame, text="Gelişmiş Ara:", font=("Arial", 11), bg="#f8f9fa").pack(side=tk.LEFT, padx=5)
        self.search_entry = tk.Entry(search_frame, font=("Arial", 11), width=25)
        self.search_entry.pack(side=tk.LEFT, padx=5)
        self.search_entry.bind("<KeyRelease>", self.on_advanced_search)
        tk.Button(search_frame, text="Temizle", command=self.clear_search,
                 font=("Arial", 9), bg="#95a5a6", fg="white").pack(side=tk.LEFT, padx=5)
    
    def on_advanced_search(self, event=None) -> None:
        # HATA-O15: text_widget guard - henüz oluşturulmamışsa dön
        if not hasattr(self, 'text_widget') or self.text_widget is None:
            return
        query = self.search_entry.get().strip().lower()
        if not query:
            self.refresh_text_display(self.word_pairs)
            return
        filtered = []
        for pair in self.word_pairs:
            # İngilizce, Türkçe ve cümlede ara
            if (query in pair['english'].lower() or 
                query in pair['turkish'].lower() or 
                query in pair.get('sentence', '').lower()):
                filtered.append(pair)
        self.refresh_text_display(filtered)
    
    def refresh_text_display(self, pairs) -> None:
        self.text_widget.config(state="normal")
        self.text_widget.delete("1.0", tk.END)
        self.text_widget.insert(tk.END, f"Toplam {len(pairs)} eşleşme bulundu:\n")
        for i, pair in enumerate(pairs, 1):
            self.text_widget.insert(tk.END, f"{i}. {pair['english']} = {pair['turkish']}\n")
            self.text_widget.insert(tk.END, f"   Örnek: {pair['sentence']}\n")
            if pair.get("hint"):
                self.text_widget.insert(tk.END, f"   İpucu: {pair['hint']}\n")
            self.text_widget.insert(tk.END, "\n")
        self.text_widget.config(state="disabled")
    
    def clear_search(self) -> None:
        self.search_entry.delete(0, tk.END)
        self.refresh_text_display(self.word_pairs)
    
    def show_dictionary_window(self) -> None:
        self.window = tk.Toplevel(self.parent)
        self.window.title("Yerel Sözlük Oluşturucu")
        self.window.geometry("900x700")
        self.window.configure(bg="#f8f9fa")
        title_label = tk.Label(self.window, text="Yerel Sözlük Oluşturucu",
                              font=("Arial", 16, "bold"), bg="#f8f9fa", fg="#2c3e50")
        title_label.pack(pady=15)
        notebook = ttk.Notebook(self.window)
        notebook.pack(fill="both", expand=True, padx=20, pady=10)
        word_frame = ttk.Frame(notebook, padding=10)
        notebook.add(word_frame, text="Kelime Listesi")
        stats_frame = ttk.Frame(notebook, padding=10)
        notebook.add(stats_frame, text="İstatistikler")
        self.setup_search(word_frame)
        self.text_widget = scrolledtext.ScrolledText(word_frame, font=("Arial", 11), wrap="word")
        self.text_widget.pack(fill="both", expand=True)
        self.stats_text = scrolledtext.ScrolledText(stats_frame, font=("Arial", 11), wrap="word")
        self.stats_text.pack(fill="both", expand=True)
        button_frame = tk.Frame(self.window, bg="#f8f9fa")
        button_frame.pack(pady=10)
        generate_btn = tk.Button(button_frame, text="Sözlük Oluştur", command=self.generate_dictionary,
                               font=("Arial", 11), bg="#3498db", fg="white", width=20, height=2)
        generate_btn.pack(side=tk.LEFT, padx=5)
        save_btn = tk.Button(button_frame, text="TOML Olarak Kaydet", command=self.save_as_toml,
                           font=("Arial", 11), bg="#27ae60", fg="white", width=20, height=2)
        save_btn.pack(side=tk.LEFT, padx=5)
        close_btn = tk.Button(button_frame, text="Kapat", command=self.window.destroy,
                            font=("Arial", 11), bg="#e74c3c", fg="white", width=20, height=2)
        close_btn.pack(side=tk.LEFT, padx=5)
        self.stats_text.insert("1.0", "Sözlük oluşturulduktan sonra istatistikler burada görünecek...")
        self.stats_text.config(state="disabled")
    
    def generate_dictionary(self) -> None:
        """sozluk.toml dosyasindan kelime ciftlerini yukler, kelimeler.toml'dan guncel ise yeniden olusturur"""
        self.word_pairs = []
        sozluk_path = data_path("sozluk.toml")
        kelimeler_path = data_path("kelimeler.toml")

        # Tarih karsilastirmasi icin yardimci fonksiyon
        def parse_datetime(dt_str):
            if not dt_str:
                return None
            try:
                return time.mktime(time.strptime(dt_str, "%Y-%m-%d %H:%M:%S"))
            except (ValueError, TypeError):
                try:
                    return time.mktime(time.strptime(dt_str.split('.')[0], "%Y-%m-%d %H:%M:%S"))
                except (ValueError, TypeError) as e2:
                    logger.debug(f"Datetime parsing hatası: {dt_str} -> {e2}")
                    return None

        # Kelimeler.toml dosyasinin degisiklik zamani
        kelimeler_mtime = os.path.getmtime(kelimeler_path) if os.path.exists(kelimeler_path) else 0

        # 1. Oncelikle sozluk.toml dosyasindan kelime ciftlerini oku
        sozluk_needs_update = False
        if os.path.exists(sozluk_path):
            try:
                import tomllib
                with open(sozluk_path, 'rb') as f:
                    data = tomllib.load(f)

                # Tarih karsilastirmasi
                sozluk_created = None
                if 'metadata' in data and 'created' in data['metadata']:
                    sozluk_created = parse_datetime(data['metadata']['created'])

                # Eger kelimeler.toml sozluk.toml'dan daha yeni ise guncelleme gerekli
                if sozluk_created and kelimeler_mtime > sozluk_created:
                    sozluk_needs_update = True
                    logger.info(f"kelimeler.toml ({time.ctime(kelimeler_mtime)}) sozluk.toml'dan ({time.ctime(sozluk_created)}) daha yeni - guncelleme gerekli")

                if not sozluk_needs_update and 'word_pairs' in data and data['word_pairs']:
                    for pair in data['word_pairs']:
                        self.word_pairs.append({
                            "english": pair.get('english', ''),
                            "turkish": pair.get('turkish', ''),
                            "sentence": pair.get('sentence', ''),
                            "hint": pair.get('hint', '')
                        })
                    self.refresh_text_display(self.word_pairs)
                    self.update_statistics()
                    messagebox.showinfo("Bilgi", f"sozluk.toml dosyasindan {len(self.word_pairs)} kelime cifti yuklendi.")
                    return
                elif sozluk_needs_update:
                    messagebox.showinfo("Bilgi", f"kelimeler.toml dosyasinda yeni kelimeler var. sozluk.toml guncelleniyor...")
                else:
                    messagebox.showwarning("Uyari", f"sozluk.toml dosyasinda 'word_pairs' bolumu bulunamadi veya bos.\nYol: {sozluk_path}")
            except Exception as e:
                logger.warning(f"sozluk.toml okunamadi: {e}")
                messagebox.showerror("Hata", f"sozluk.toml okunamadi:\n{e}\n\nKelimeler.toml'dan olusturulacak.")

        # 2. sozluk.toml yoksa, bos ise veya guncel degilse kelimeler.toml'dan olustur
        if not self.data_loader.entries:
            messagebox.showwarning("Uyari", "Önce bir kelimeler dosyasi yükleyin.")
            return

        for entry in self.data_loader.entries:
            base_word = entry.english if hasattr(entry, 'english') else ""
            original_word = entry.english_raw if hasattr(entry, 'english_raw') else base_word
            hint = entry.hint if hasattr(entry, 'hint') else ""
            if original_word != base_word:
                hint = f"[Orijinal: {original_word}] {hint}"
            self.word_pairs.append({
                "english": original_word,
                "turkish": entry.turkish if hasattr(entry, 'turkish') else "",
                "sentence": entry.sentence if hasattr(entry, 'sentence') else "",
                "hint": hint.strip()
            })
        self.refresh_text_display(self.word_pairs)
        self.update_statistics()
    
    def update_statistics(self) -> None:
        self.stats_text.config(state="normal")
        self.stats_text.delete("1.0", tk.END)
        self.stats_text.insert(tk.END, "📊 Kelime İstatistikleri\n")
        self.stats_text.insert(tk.END, f"Toplam Kelime: {len(self.word_pairs)}\n")
        word_lengths = [len(pair['english']) for pair in self.word_pairs]
        avg_length = sum(word_lengths) / len(word_lengths) if word_lengths else 0
        self.stats_text.insert(tk.END, f"Ortalama Kelime Uzunluğu: {avg_length:.2f}\n")
        if self.word_pairs:
            longest = max(self.word_pairs, key=lambda x: len(x['english']))
            shortest = min(self.word_pairs, key=lambda x: len(x['english']))
            self.stats_text.insert(tk.END, f"En Uzun Kelime: {longest['english']} ({len(longest['english'])} harf)\n")
            self.stats_text.insert(tk.END, f"En Kısa Kelime: {shortest['english']} ({len(shortest['english'])} harf)\n")
        self.stats_text.insert(tk.END, "🔤 Kelime Türleri (yaklaşık):\n")
        suffixes = {}
        for pair in self.word_pairs:
            word = pair['english']
            if len(word) > 3:
                suffix = word[-3:]
                suffixes[suffix] = suffixes.get(suffix, 0) + 1
        common_suffixes = sorted(suffixes.items(), key=lambda x: x[1], reverse=True)[:5]
        self.stats_text.insert(tk.END, "Yaygın Son Ekler:\n")
        for suffix, count in common_suffixes:
            self.stats_text.insert(tk.END, f"  -{suffix}: {count} kelime\n")
        self.stats_text.config(state="disabled")
    
    def save_as_toml(self) -> None:
        if not self.word_pairs:
            messagebox.showwarning("Uyarı", "Önce sözlük oluşturun.")
            return
        file_path = data_path("sozluk.toml")
        try:
            import tomli_w
            # Listeyi TOML uyumlu dict formatına çevir
            toml_data = {
                "word_pairs": self.word_pairs,
                "metadata": {
                    "total_words": len(self.word_pairs),
                    "created": time.strftime("%Y-%m-%d %H:%M:%S")
                }
            }
            with open(file_path, 'wb') as f:
                tomli_w.dump(toml_data, f)
            messagebox.showinfo("Başarılı", f"Sözlük başarıyla kaydedildi: {file_path}")
        except Exception as e:
            messagebox.showerror("Hata", f"Dosya kaydedilemedi: {str(e)}")
