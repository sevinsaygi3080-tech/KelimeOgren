"""Kelime Öğren - AI destekli açıklama ve ipucu işlemleri (mixin)."""

import threading
import tkinter as tk
from tkinter import messagebox, scrolledtext

from .ai_errors import sanitize_ai_error
from .ai_providers import provider_fallback_notice, with_provider_notice
from .common import fit_window_to_screen, logger
from .prompts_v99 import SYSTEM_PROMPT, build_visual_hint_prompt


class FlashcardAIMixin:
    def show_core_meaning(self, word):
        """✅ GÜNCELLENDİ: Model bilgisi de gösteriliyor"""
        # HATA 36 DÜZELTMESİ: ai_assistant None kontrolü
        if not self.explanation_viewer or not self.explanation_viewer.ai_assistant:
            messagebox.showwarning("Uyarı", "AI aktif değil. Önce API key ayarlayın.")
            return

        # Çevrimdışı: AI kapalıysa kayıtlı Zaman Gezgini analizini göster
        if not self.explanation_viewer.ai_assistant.has_available_provider():
            get_cached = getattr(self.explanation_viewer, "get_cached_core_meaning", None)
            cached = get_cached(word) if get_cached else None
            if cached:
                messagebox.showinfo(
                    f"Zaman Gezgini (çevrimdışı): {word}",
                    f"📦 Kayıtlı analiz gösteriliyor (çevrimdışı).\n\n{cached}",
                )
            else:
                messagebox.showwarning(
                    "Uyarı",
                    "AI kapalı (çevrimdışı) ve bu kelime için kayıtlı Zaman Gezgini analizi yok. "
                    "Yeni analiz için API key ayarlayın.",
                )
            return
            
        loading = tk.Toplevel(self.window)
        loading.title("AI Düşünüyor...")
        loading.geometry("350x120")
        loading.configure(bg="#f8f9fa")
        tk.Label(loading, text="Zaman Gezgini cevap bekliyor...", font=("Arial", 11), bg="#f8f9fa").pack(expand=True, pady=20)
        loading.update()

        def _show_result(core_meaning: str):
            try:
                if loading.winfo_exists():
                    loading.destroy()
            except tk.TclError:
                pass  # ignore intentionally
            self.explanation_viewer.save_ai_content_auto(word, core_meaning, "core_meaning")
            popup = tk.Toplevel(self.window)
            popup.title(f"AI: {word.capitalize()}'in Temel Anlamı")
            fit_window_to_screen(popup, 600, 500)
            popup.configure(bg="#f8f9fa")
            
            label = self.explanation_viewer.ai_assistant.provider_model_label()
            tk.Label(popup, text=f"🛸 ZAMAN GEZGİNİ'NDEN ({label}): '{word.upper()}'",
                    font=("Arial", 12, "bold"), bg="#f8f9fa", fg="#e74c3c").pack(pady=10)
            notice = provider_fallback_notice(self.explanation_viewer.ai_assistant)
            if notice:
                tk.Label(popup, text=notice, font=("Arial", 10, "bold"),
                         bg="#fff3cd", fg="#856404").pack(pady=(0, 5))
            
            text_widget = scrolledtext.ScrolledText(popup, font=("Arial", 11), wrap="word", padx=15, pady=15)
            text_widget.pack(fill="both", expand=True, padx=10, pady=10)
            text_widget.insert("1.0", core_meaning)
            text_widget.config(state="disabled")
            
            tk.Button(popup, text="Kapat", command=popup.destroy,
                     font=("Arial", 11), bg="#e74c3c", fg="white", padx=20, pady=5).pack(pady=10)

        def fetch_and_display():
            self.explanation_viewer.ai_assistant.reset_provider_status()
            try:
                core_meaning = self.explanation_viewer.ai_assistant.get_core_meaning(word)
            except Exception as e:
                provider = getattr(
                    self.explanation_viewer.ai_assistant, "client_preference", ""
                )
                core_meaning = sanitize_ai_error(e, provider)
            self.window.after(0, lambda cm=core_meaning: _show_result(cm))
        threading.Thread(target=fetch_and_display, daemon=True).start()

    def show_ai_content_popup(self, word, sentence):
        # Önce loading popup aç
        loading = tk.Toplevel(self.window)
        loading.title("AI Yükleniyor...")
        loading.geometry("300x80")
        loading.configure(bg="#f8f9fa")
        tk.Label(loading, text="AI içeriği yükleniyor...",
                 font=("Arial", 11), bg="#f8f9fa").pack(expand=True, pady=20)
        loading.update()

        def _load_in_background():
            self.explanation_viewer.ai_assistant.reset_provider_status()
            content = self.load_ai_enrichment(word, sentence)
            # UI güncellemesi ana thread'e
            self.window.after(0, lambda c=content: _show_popup(c))

        def _show_popup(content):
            # Loading penceresini kapat
            try:
                if loading.winfo_exists():
                    loading.destroy()
            except tk.TclError:
                pass  # ignore intentionally

            # İçeriği otomatik kaydet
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
                self.explanation_viewer.save_ai_content_auto(word, content_text, "explanation")

            # Popup oluştur
            popup = tk.Toplevel(self.window)
            popup.title(f"AI: {word.capitalize()}")
            fit_window_to_screen(popup, 600, 500)
            popup.configure(bg="#f8f9fa")
            popup.rowconfigure(0, weight=1)  # Text satırı genişlesin
            popup.rowconfigure(1, weight=0)  # Buton satırı sabit
            popup.columnconfigure(0, weight=1)
            
            # Text frame (satır 0 - üstte, tüm boşluğu kaplar)
            text_frame = tk.Frame(popup, bg="#f8f9fa")
            text_frame.grid(row=0, column=0, sticky="nsew", padx=10, pady=(10, 5))
            text_frame.columnconfigure(0, weight=1)  # Text sütunu genişlesin
            text_frame.columnconfigure(1, weight=0)  # Scrollbar sütunu sabit
            text_frame.rowconfigure(0, weight=1)
            
            # Text widget solda (genişleyen alan)
            text_widget = tk.Text(text_frame, font=("Arial", 11), wrap="word",
                                padx=10, pady=10, yscrollcommand=lambda f, l: None)
            text_widget.grid(row=0, column=0, sticky="nsew")
            
            # Scrollbar sağda (sabit genişlik)
            scrollbar = tk.Scrollbar(text_frame, command=text_widget.yview)
            scrollbar.grid(row=0, column=1, sticky="ns")
            
            # Scrollbar bağlantısını ayarla
            text_widget.config(yscrollcommand=scrollbar.set)
            
            # Buton frame (satır 1 - altta, sabit yükseklik)
            button_frame = tk.Frame(popup, bg="#f8f9fa")
            button_frame.grid(row=1, column=0, sticky="ew", padx=10, pady=(0, 10))
            close_btn = tk.Button(button_frame, text="Kapat", command=popup.destroy,
                                font=("Arial", 11), bg="#e74c3c", fg="white", padx=20, pady=5)
            close_btn.pack()
            
            output = ""
            if content:
                if content.get("visual_hint"):
                    output += f"🎨 Görsel İpucu: {content['visual_hint']}\n"
                if content.get("explanation"):
                    explanation = content["explanation"]
                    output += f"💡 Açıklama:\n{explanation}\n"
                if content.get("synonyms"):
                    output += f"🔗 Eş/Zıt Anlamlılar:\n{content['synonyms']}\n"
                if content.get("examples"):
                    output += "🔤 Örnek Cümleler:\n"
                    for ex in content["examples"]:
                        output += f"  • {ex}\n"
                    output += "\n"
            output = output.strip() or "AI içeriği alınamadı."
            text_widget.insert(
                "1.0", with_provider_notice(output, self.explanation_viewer.ai_assistant)
            )
            # Scroll region güncelle
            text_widget.update_idletasks()
            # Text widget disabled yapma (scroll çalışması için)

        threading.Thread(target=_load_in_background, daemon=True).start()

    def load_ai_enrichment(self, word, sentence):
        viewer = self.explanation_viewer
        if not viewer or not viewer.ai_assistant:
            return {}
        word_lower = word.lower().strip()
        if not viewer.ai_assistant.has_available_provider():
            # Çevrimdışı: önbellekte kayıtlı açıklama varsa onu göster
            get_cached = getattr(viewer, "get_cached_explanation", None)
            cached = get_cached(word_lower) if get_cached else None
            if isinstance(cached, dict) and cached.get("explanation"):
                return {
                    "explanation": cached.get("explanation", ""),
                    "synonyms": cached.get("synonyms", ""),
                    "examples": cached.get("examples", []),
                    "visual_hint": cached.get("visual_hint", ""),
                }
            return {}
        try:
            explanation = viewer.ai_assistant.explain_word_usage(word, sentence)
            synonyms = viewer.ai_assistant.get_synonyms_antonyms(word)
            examples = viewer.ai_assistant.generate_example_sentences(word, count=2)
            visual_hint = self.generate_visual_hint_from_ai(word, sentence)
            save_to_cache = getattr(viewer, "_save_word_to_cache", None)
            if save_to_cache:
                save_to_cache(word_lower, {
                    "explanation": explanation or "",
                    "synonyms": synonyms if isinstance(synonyms, str) else "\n".join(synonyms or []),
                    "examples": list(examples or []),
                    "visual_hint": visual_hint or "",
                })
            return {
                "explanation": explanation,
                "synonyms": synonyms,
                "examples": examples,
                "visual_hint": visual_hint
            }
        except Exception as e:
            logger.error(f"AI zenginleştirme hatası: {e}", exc_info=True)
            return {}

    def generate_visual_hint_from_ai(self, word, sentence) -> str:
        """✅ GÜNCELLENDİ v99: prompts_v99 modülü kullanılıyor - optimize edilmiş görsel ipucu"""
        if (not self.explanation_viewer or not self.explanation_viewer.ai_assistant
                or not self.explanation_viewer.ai_assistant.has_available_provider()):
            return ""
        prompt = build_visual_hint_prompt(word, sentence or "")
        response = self.explanation_viewer.ai_assistant.make_request(prompt, max_tokens=200, system=SYSTEM_PROMPT)
        return response or "Görsel ipucu üretilemedi."
