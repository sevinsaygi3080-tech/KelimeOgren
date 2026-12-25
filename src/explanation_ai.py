"""Kelime Öğren - kelime açıklaması AI içerik ve popup işlemleri (mixin)."""

import re
import threading
import tkinter as tk
from tkinter import messagebox, scrolledtext

from .common import logger
from .prompts_v99 import SYSTEM_PROMPT, build_visual_hint_prompt


class ExplanationAIMixin:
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
