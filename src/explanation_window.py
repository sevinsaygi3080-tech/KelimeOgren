"""Kelime Öğren - kelime açıklaması penceresi (mixin)."""

import difflib
import re
import threading
import tkinter as tk
from tkinter import messagebox, scrolledtext, ttk

from .ai_errors import is_credit_or_quota_error, sanitize_ai_error
from .ai_providers import with_provider_notice
from .common import fit_window_to_screen
from .explanation_ai import format_ai_content, format_general_ai_content
from .offline_fallback import format_local_word_content, is_ai_error_response


class ExplanationWindowMixin:
    def update_text_widget(self, text_widget, content) -> None:
        """Text widget'ını güncelle"""
        text_widget.config(state="normal")
        text_widget.delete("1.0", tk.END)
        text_widget.insert("1.0", content)
        text_widget.config(state="disabled")

    def save_all_explanations_manual(self, word, local_text_widget, ai_text_widget, zaman_text_widget, ai_content_text_widget) -> None:
        """Manuel kaydetme butonu için - tüm 4 sekme içeriklerini kaydeder"""
        try:
            contents = []
            for widget in (local_text_widget, ai_text_widget, zaman_text_widget, ai_content_text_widget):
                widget.config(state="normal")
                contents.append(widget.get("1.0", tk.END).strip())
                widget.config(state="disabled")

            if self.save_all_four_sections(word, *contents):
                messagebox.showinfo("Başarılı", "Tüm açıklamalar data/birlesik_aciklamalar.toml dosyasına kaydedildi!")
            else:
                messagebox.showwarning("Uyarı", "Kaydedilecek geçerli içerik bulunamadı!")
        except (OSError, PermissionError) as e:
            messagebox.showerror("Hata", f"Açıklamalar kaydedilemedi: {str(e)}")

    def _local_explanation_content(self, word, word_lower, sentence) -> str:
        if sentence:
            ai_contextual_explanation = self.get_ai_explanation_for_word_in_context(word, sentence)
            if "AI açıklaması alınamadı" not in ai_contextual_explanation:
                return ai_contextual_explanation
            if word_lower in self.explanations:
                explanation_text = self.clean_explanation_text(self.explanations[word_lower])
                if explanation_text:
                    return explanation_text
            return ai_contextual_explanation

        if word_lower in self.explanations:
            return self.clean_explanation_text(self.explanations[word_lower])
        candidates = difflib.get_close_matches(word_lower, list(self.explanations.keys()), n=3, cutoff=0.7)
        if not candidates:
            return "Bu kelime için yerel açıklama bulunamadı."
        lines = ["Tam eşleşme bulunamadı. Benzer kelimeler:"]
        for cand in candidates:
            lines.append(f"{cand}: {self.explanations.get(cand, '')[:100]}...")
        return "\n".join(lines)

    def _online_ai_content(self, word, word_lower, sentence) -> str:
        general_ai_explanation = self.ai_assistant.explain_word_usage(word, sentence)
        if is_ai_error_response(general_ai_explanation):
            offline = self._offline_ai_content(word_lower)
            if is_credit_or_quota_error(text=str(general_ai_explanation)):
                provider = getattr(self.ai_assistant, "client_preference", "")
                message = sanitize_ai_error(general_ai_explanation, provider)
                return f"{message}\n\n{offline}"
            return offline
        synonyms = self.ai_assistant.get_synonyms_antonyms(word)
        examples = self.ai_assistant.generate_example_sentences(word, 2)
        # Çevrimdışı kullanım için önbelleğe kaydet
        self._save_word_to_cache(word_lower, {
            "explanation": general_ai_explanation or "",
            "synonyms": synonyms if isinstance(synonyms, str) else "\n".join(synonyms or []),
            "examples": list(examples or []),
        })
        return format_general_ai_content(general_ai_explanation, synonyms, examples)

    def _offline_ai_content(self, word_lower) -> str:
        cached = self.get_cached_explanation(word_lower)
        if isinstance(cached, dict) and cached.get("explanation"):
            return (
                "📦 Çevrimdışı mod: önbellekteki kayıtlı açıklama\n\n"
                + format_general_ai_content(
                    cached.get("explanation"),
                    cached.get("synonyms"),
                    cached.get("examples") or [],
                )
            )
        local = format_local_word_content(word_lower, getattr(self, "data_loader", None))
        if local:
            return local
        return "AI kullanılamıyor (çevrimdışı) ve bu kelime için önbellekte kayıt yok."

    def show_explanation_window(self, word, sentence=None) -> None:
        word_lower = word.lower().strip()
        word_lower = re.sub(r'[^\w\s]', '', word_lower)
        explanation_window = tk.Toplevel(self.parent)
        explanation_window.title(f"Kelime Açıklaması: {word_lower.capitalize()}")
        fit_window_to_screen(explanation_window, 800, 600)
        explanation_window.configure(bg="#f8f9fa")
        main_frame = tk.Frame(explanation_window, bg="#f8f9fa", padx=20, pady=20)
        main_frame.pack(fill=tk.BOTH, expand=True)

        title_label = tk.Label(main_frame, text=f"{word_lower.capitalize()} - Detaylı Açıklama",
                              font=("Arial", 16, "bold"), bg="#f8f9fa", fg="#2c3e50")
        title_label.pack(pady=(0, 15))
        notebook = ttk.Notebook(main_frame)
        notebook.pack(fill="both", expand=True, pady=(0, 15))
        tabs = [
            ("Yerel Açıklamalar", "Yükleniyor..."),
            ("AI Açıklamalar", "AI açıklamaları yükleniyor..."),
            ("🚀 Zaman Gezgini", "Zaman Gezgini yükleniyor..."),
            ("AI İçeriği Göster", "AI içeriği yükleniyor..."),
        ]
        text_widgets = []
        for tab_title, placeholder in tabs:
            frame = ttk.Frame(notebook, padding=10)
            notebook.add(frame, text=tab_title)
            text_widget = scrolledtext.ScrolledText(frame, font=("Arial", 11), wrap="word")
            text_widget.pack(fill="both", expand=True)
            text_widget.insert("1.0", placeholder)
            text_widget.config(state="disabled")
            text_widgets.append(text_widget)
        local_text, ai_text, zaman_text, ai_content_text = text_widgets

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

        def schedule(callback, delay=0):
            try:
                if explanation_window.winfo_exists():
                    explanation_window.after(delay, callback)
            except tk.TclError:
                pass  # ignore intentionally

        def load_contents():
            self.ai_assistant.reset_provider_status()
            final_local_content = with_provider_notice(
                self._local_explanation_content(word, word_lower, sentence), self.ai_assistant
            )
            schedule(lambda c=final_local_content: self.update_text_widget(local_text, c))

            self.ai_assistant.reset_provider_status()
            if self.ai_assistant.has_available_provider():
                ai_content = with_provider_notice(
                    self._online_ai_content(word, word_lower, sentence), self.ai_assistant
                )
            else:
                ai_content = self._offline_ai_content(word_lower)
            schedule(lambda c=ai_content: self.update_text_widget(ai_text, c))

            self.ai_assistant.reset_provider_status()
            if self.ai_assistant.has_available_provider():
                try:
                    core_meaning = self.ai_assistant.get_core_meaning(word)
                    zaman_content = with_provider_notice(
                        f"📊 Model: {self._provider_model_label()}\n\n{core_meaning}",
                        self.ai_assistant,
                    )
                    self.save_ai_content_auto(word, core_meaning, "core_meaning")
                except Exception as e:
                    provider = getattr(self.ai_assistant, "client_preference", "")
                    zaman_content = sanitize_ai_error(e, provider)
            else:
                zaman_content = self.get_cached_core_meaning(word)
                if zaman_content:
                    zaman_content = "📦 Çevrimdışı mod: kayıtlı Zaman Gezgini analizi\n\n" + zaman_content
                else:
                    zaman_content = "AI kullanılamıyor (çevrimdışı) ve bu kelime için kayıtlı Zaman Gezgini analizi yok."
            schedule(lambda c=zaman_content: self.update_text_widget(zaman_text, c))

            self.ai_assistant.reset_provider_status()
            ai_enrichment = self.load_ai_enrichment(word, sentence)
            enrichment_text = with_provider_notice(
                format_ai_content(ai_enrichment) if ai_enrichment else "AI içeriği alınamadı.",
                self.ai_assistant,
            )
            schedule(lambda c=enrichment_text: self.update_text_widget(ai_content_text, c))

            # Otomatik birleşik kaydetme
            schedule(
                lambda flc=final_local_content, ac=ai_content: self.save_combined_explanations(word, flc, ac),
                delay=100,
            )

        threading.Thread(target=load_contents, daemon=True).start()
