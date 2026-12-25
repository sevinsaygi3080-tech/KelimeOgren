"""Kelime Öğren - kelime açıklaması penceresi (mixin)."""

import difflib
import re
import threading
import tkinter as tk
from tkinter import messagebox, scrolledtext, ttk


class ExplanationWindowMixin:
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
