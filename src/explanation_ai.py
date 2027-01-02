"""Kelime Öğren - kelime açıklaması AI içerik ve popup işlemleri (mixin)."""

import hashlib
import re
import threading
import tkinter as tk
from tkinter import messagebox, scrolledtext

from .ai_errors import sanitize_ai_error
from .ai_providers import with_provider_notice
from .common import fit_window_to_screen, logger
from .prompts_v99 import SYSTEM_PROMPT, build_visual_hint_prompt


def format_ai_content(content) -> str:
    """AI zenginleştirme içeriğini görüntülenecek metne çevirir."""
    parts = []
    if content.get("visual_hint"):
        parts.append(f"Görsel İpucu: {content['visual_hint']}\n")
    if content.get("explanation"):
        parts.append(f"Açıklama:\n{content['explanation']}\n")
    if content.get("synonyms"):
        parts.append(f"Eş/Zıt Anlamlılar:\n{content['synonyms']}\n")
    examples = content.get("examples")
    if examples:
        parts.append("Örnek Cümleler:\n" + "".join(f"- {ex}\n" for ex in examples))
    return "\n".join(parts)


def format_general_ai_content(explanation, synonyms, examples) -> str:
    """Genel AI açıklamasını görüntülenecek metne çevirir."""
    text = f"🤖 Genel Açıklama:\n{explanation}\n"
    if synonyms:
        text += f"🔗 Eş/Zıt Anlamlılar:\n{synonyms}\n"
    if examples:
        text += "🔤 Örnek Cümleler:\n" + "".join(f"• {ex}\n" for ex in examples)
    return text


class ExplanationAIMixin:
    def _provider_model_label(self) -> str:
        if not self.ai_assistant:
            return "AI yok"
        return self.ai_assistant.provider_model_label()

    def _schedule_ui(self, widget, callback) -> None:
        try:
            if widget.winfo_exists():
                widget.after(0, callback)
        except tk.TclError:
            pass  # ignore intentionally

    @staticmethod
    def _destroy_if_exists(widget) -> None:
        try:
            if widget.winfo_exists():
                widget.destroy()
        except tk.TclError:
            pass  # ignore intentionally

    def get_ai_explanation_for_word_in_context(self, word, sentence) -> str:
        word_lower = word.lower().strip()
        sentence_key = hashlib.sha1((sentence or "").strip().encode("utf-8")).hexdigest()[:12]
        safe_word = re.sub(r'[^\w]', '_', word_lower)
        cache_key = f"ctx_{safe_word}_{sentence_key}"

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

    def generate_visual_hint_from_ai(self, word, sentence) -> str:
        """✅ GÜNCELLENDİ v99: prompts_v99 modülü kullanılıyor - optimize edilmiş görsel ipucu"""
        prompt = build_visual_hint_prompt(word, sentence or "")
        if self.ai_assistant and self.ai_assistant.has_available_provider():
            response = self.ai_assistant.make_request(prompt, max_tokens=200, system=SYSTEM_PROMPT)
            if response:
                return response.strip()
        return ""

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
            self.ai_assistant.reset_provider_status()
            content = self.load_ai_enrichment(word, sentence)
            # UI güncellemesi ana thread'e
            self._schedule_ui(loading, lambda c=content: _show_popup(c))

        def _show_popup(content):
            self._destroy_if_exists(loading)

            content_text = format_ai_content(content) if content else ""
            if content_text:
                self.save_ai_content_auto(word, content_text, "explanation")
            display_text = with_provider_notice(
                content_text or "AI içeriği alınamadı.", self.ai_assistant
            )

            popup = tk.Toplevel(self.parent)
            popup.title(f"AI: {word.capitalize()}")
            fit_window_to_screen(popup, 600, 500)
            popup.configure(bg="#f8f9fa")
            popup.rowconfigure(0, weight=1)
            popup.rowconfigure(1, weight=0)
            popup.columnconfigure(0, weight=1)

            text_frame = tk.Frame(popup, bg="#f8f9fa")
            text_frame.grid(row=0, column=0, sticky="nsew", padx=10, pady=(10, 5))

            content_display = scrolledtext.ScrolledText(text_frame, wrap=tk.WORD, font=("Arial", 11),
                                                         bg="white", fg="#2c3e50", padx=10, pady=10)
            content_display.pack(fill="both", expand=True)
            content_display.insert(tk.END, display_text)
            content_display.config(state="disabled")

            button_frame = tk.Frame(popup, bg="#f8f9fa")
            button_frame.grid(row=1, column=0, sticky="ew", padx=10, pady=(5, 10))

            close_btn = tk.Button(button_frame, text="Kapat", command=popup.destroy,
                               font=("Arial", 11), bg="#e74c3c", fg="white", padx=20, pady=5)
            close_btn.pack(side=tk.RIGHT)

        threading.Thread(target=_load_in_background, daemon=True).start()

    def show_core_meaning(self, word):
        """AI'dan kelimenin temel anlamını ister ve popup pencerede gösterir."""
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
            self.ai_assistant.reset_provider_status()
            try:
                core_meaning = self.ai_assistant.get_core_meaning(word)
                self._schedule_ui(
                    loading, lambda: self._show_core_meaning_result(loading, word, core_meaning))
            except Exception as e:
                provider = getattr(self.ai_assistant, "client_preference", "")
                friendly = sanitize_ai_error(e, provider)
                self._schedule_ui(
                    loading, lambda err=friendly: self._show_core_meaning_error(loading, err))

        threading.Thread(target=fetch_and_display, daemon=True).start()

    def _show_core_meaning_result(self, loading, word, core_meaning) -> None:
        """Ana thread'de çalışır - UI güncellemeleri"""
        self._destroy_if_exists(loading)

        # İçeriği otomatik kaydet (sessizce)
        self.save_ai_content_auto(word, core_meaning, "core_meaning")

        popup = tk.Toplevel(self.parent)
        popup.title(f"AI: {word.capitalize()}'in Temel Anlamı")
        fit_window_to_screen(popup, 600, 500)
        popup.configure(bg="#f8f9fa")

        main_frame = tk.Frame(popup, bg="#f8f9fa", padx=20, pady=20)
        main_frame.pack(fill="both", expand=True)

        title = tk.Label(main_frame, text=f"{word.capitalize()}'in Temel Anlamı",
                        font=("Arial", 16, "bold"), bg="#f8f9fa", fg="#2c3e50")
        title.pack(pady=(0, 10))

        model_label = tk.Label(main_frame, text=self._provider_model_label(),
                              font=("Arial", 9), bg="#f8f9fa", fg="#7f8c8d")
        model_label.pack(pady=(0, 15))

        content = scrolledtext.ScrolledText(main_frame, wrap=tk.WORD, font=("Arial", 11),
                                           bg="white", fg="#2c3e50", padx=10, pady=10)
        content.pack(fill="both", expand=True, pady=(0, 15))
        content.insert("1.0", with_provider_notice(core_meaning, self.ai_assistant))
        content.config(state="disabled")

        close_btn = tk.Button(main_frame, text="Kapat", command=popup.destroy,
                             font=("Arial", 11), bg="#3498db", fg="white",
                             padx=30, pady=8, cursor="hand2")
        close_btn.pack()

    def _show_core_meaning_error(self, loading, error_msg) -> None:
        """Ana thread'de hata göster"""
        self._destroy_if_exists(loading)
        messagebox.showerror("Hata", error_msg)
