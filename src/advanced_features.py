"""Kelime Öğren - gelişmiş AI özellikleri ve paragraf bağlam arayüzü."""

import json
import os
import queue
import re
import threading
import time
import tkinter as tk
from tkinter import messagebox, scrolledtext, ttk

from .ai_providers import provider_fallback_notice, with_provider_notice
from .common import data_path, fit_window_to_screen, logger


def build_paragraph_context_ui(parent, ai_assistant, window):
    """Paragraf bağlam analizi arayüzünü verilen kapsayıcı içine kurar.

    Args:
        parent:      Widget'ların yerleştirileceği frame
        ai_assistant: AIAssistant örneği
        window:      Toplevel pencere (after/winfo_exists ve parent için)
    """
    frame = tk.Frame(parent, bg="#f8f9fa", padx=10, pady=10)
    frame.pack(fill="both", expand=True)

    tk.Label(
        frame,
        text="📝 Paragraf Bağlam Analizi",
        font=("Arial", 14, "bold"), bg="#f8f9fa", fg="#2c3e50"
    ).pack(pady=(0, 5))
    tk.Label(
        frame,
        text=("İngilizce paragrafı girin. Her kelimenin sözlük anlamı değil, "
              "cümledeki bağlamsal Türkçe anlamı parantez içinde yazılır."),
        font=("Arial", 9), bg="#f8f9fa", fg="#7f8c8d", wraplength=620, justify="left"
    ).pack(anchor="w", pady=(0, 8))

    initial_provider_text = (
        ai_assistant.provider_model_label() if ai_assistant is not None else "Bilinmiyor"
    )
    provider_var = tk.StringVar(value=f"Aktif model: {initial_provider_text}")
    tk.Label(
        frame, textvariable=provider_var,
        font=("Arial", 9), bg="#f8f9fa", fg="#2980b9"
    ).pack(anchor="w", pady=(0, 6))

    tk.Label(frame, text="İngilizce Paragraf:", font=("Arial", 10, "bold"),
             bg="#f8f9fa").pack(anchor="w")
    input_text = scrolledtext.ScrolledText(
        frame, height=8, font=("Arial", 11), wrap="word"
    )
    input_text.pack(fill="both", expand=True, pady=(2, 8))

    button_frame = tk.Frame(frame, bg="#f8f9fa")
    button_frame.pack(fill="x", pady=(0, 8))

    status_var = tk.StringVar(value="")
    status_label = tk.Label(button_frame, textvariable=status_var,
                            font=("Arial", 9), bg="#f8f9fa", fg="#27ae60")
    status_label.pack(side=tk.RIGHT, padx=8)

    tk.Label(frame, text="Bağlamsal Anlamlandırılmış Paragraf:",
             font=("Arial", 10, "bold"), bg="#f8f9fa").pack(anchor="w")
    result_text = scrolledtext.ScrolledText(
        frame, height=12, font=("Arial", 11), wrap="word"
    )
    result_text.pack(fill="both", expand=True, pady=(2, 0))

    def _copy_result():
        content = result_text.get("1.0", tk.END).strip()
        if not content:
            messagebox.showwarning("Uyarı", "Kopyalanacak sonuç yok.", parent=window)
            return
        try:
            window.clipboard_clear()
            window.clipboard_append(content)
            status_var.set("📋 Panoya kopyalandı")
        except tk.TclError as e:
            logger.error(f"Panoya kopyalama hatası: {e}", exc_info=True)
            messagebox.showerror("Hata", "Sonuç panoya kopyalanamadı.", parent=window)

    def _clear_all():
        input_text.delete("1.0", tk.END)
        result_text.delete("1.0", tk.END)
        status_var.set("")

    def _analyze():
        paragraph = input_text.get("1.0", tk.END).strip()
        if not paragraph:
            messagebox.showwarning("Uyarı", "Lütfen bir paragraf girin!", parent=window)
            return
        if not ai_assistant:
            messagebox.showwarning("Uyarı", "AI asistanı başlatılamadı!", parent=window)
            return

        result_text.delete("1.0", tk.END)
        result_text.insert("1.0", "⏳ AI paragrafı bağlamına göre analiz ediyor...")
        analyze_button.config(state="disabled")
        status_var.set("AI çalışıyor...")
        status_label.config(fg="#27ae60")

        result_queue = queue.Queue()

        def _worker():
            ai_assistant.reset_provider_status()
            try:
                result = ai_assistant.translate_paragraph_with_context(paragraph)
            except Exception as e:
                logger.error(f"Paragraf bağlam analizi hatası: {e}", exc_info=True)
                result = f"❌ Paragraf analizi başarısız: {e}"
            result_queue.put(result)

        def _poll_result():
            try:
                if not window.winfo_exists():
                    return
            except tk.TclError:
                return

            try:
                result = result_queue.get_nowait()
            except queue.Empty:
                window.after(100, _poll_result)
                return

            result_text.delete("1.0", tk.END)
            result_text.insert("1.0", result)
            analyze_button.config(state="normal")
            if result.startswith("❌"):
                status_var.set("❌ Hata oluştu (ayrıntılar logda)")
                status_label.config(fg="#e74c3c")
            else:
                used_label = ai_assistant.provider_model_label()
                notice = provider_fallback_notice(ai_assistant)
                provider_var.set(
                    f"Kullanılan model: {used_label}"
                    + (f"  {notice}" if notice else "")
                )
                status_var.set("✅ Tamamlandı")
                status_label.config(fg="#27ae60")

        threading.Thread(target=_worker, daemon=True).start()
        window.after(100, _poll_result)

    analyze_button = tk.Button(
        button_frame, text="🔍 Bağlamsal Anlamları Yaz", command=_analyze,
        font=("Arial", 10), bg="#e67e22", fg="white", padx=10
    )
    analyze_button.pack(side=tk.LEFT, padx=(0, 5))
    tk.Button(
        button_frame, text="📋 Kopyala", command=_copy_result,
        font=("Arial", 10), bg="#3498db", fg="white", padx=10
    ).pack(side=tk.LEFT, padx=5)
    tk.Button(
        button_frame, text="🗑 Temizle", command=_clear_all,
        font=("Arial", 10), bg="#95a5a6", fg="white", padx=10
    ).pack(side=tk.LEFT, padx=5)

    return input_text, result_text

class AdvancedFeaturesWindow:
    def __init__(self, parent, ai_assistant, current_words):
        self.window = tk.Toplevel(parent)
        self.window.title("Gelişmiş AI Özellikleri")
        fit_window_to_screen(self.window, 700, 500)
        self.ai_assistant = ai_assistant
        self.current_words = current_words
        self.generated_content_type = None
        self.create_interface()
    
    def create_interface(self) -> None:
        notebook = ttk.Notebook(self.window)
        notebook.pack(fill="both", expand=True, padx=10, pady=10)
        quiz_frame = ttk.Frame(notebook, padding=10)
        notebook.add(quiz_frame, text="Quiz Oluştur")
        self.quiz_btn = tk.Button(quiz_frame, text="Quiz Soruları Oluştur", 
                 command=self.generate_quiz,
                 font=("Arial", 11), bg="#3498db", fg="white")
        self.quiz_btn.pack(pady=5)
        self.quiz_text = scrolledtext.ScrolledText(quiz_frame, height=15)
        self.quiz_text.pack(fill="both", expand=True, pady=5)
        self.quiz_show_answers_var = tk.BooleanVar(value=False)
        tk.Checkbutton(
            quiz_frame, text="Cevapları göster", variable=self.quiz_show_answers_var,
            command=self._refresh_quiz_view, bg="#f8f9fa"
        ).pack(anchor="w")
        self._quiz_raw = ""
        story_frame = ttk.Frame(notebook, padding=10)
        notebook.add(story_frame, text="Hikaye Oluştur")
        self.story_btn = tk.Button(story_frame, text="Kelimelerle Hikaye Oluştur",
                 command=self.create_story,
                 font=("Arial", 11), bg="#27ae60", fg="white")
        self.story_btn.pack(pady=5)
        self.story_text = scrolledtext.ScrolledText(story_frame, height=15)
        self.story_text.pack(fill="both", expand=True, pady=5)
        plan_frame = ttk.Frame(notebook, padding=10)
        notebook.add(plan_frame, text="Öğrenme Planı")
        level_frame = tk.Frame(plan_frame)
        level_frame.pack(pady=5)
        tk.Label(level_frame, text="Seviye:", font=("Arial", 10)).pack(side=tk.LEFT, padx=5)
        self.level_var = tk.StringVar(value="intermediate")
        level_combo = ttk.Combobox(level_frame, textvariable=self.level_var, 
                                  values=["beginner", "intermediate", "advanced"], width=12)
        level_combo.pack(side=tk.LEFT, padx=5)
        self.plan_btn = tk.Button(level_frame, text="Plan Oluştur", command=self.create_plan,
                 font=("Arial", 11), bg="#9b59b6", fg="white")
        self.plan_btn.pack(side=tk.LEFT, padx=10)
        self.plan_text = scrolledtext.ScrolledText(plan_frame, height=15)
        self.plan_text.pack(fill="both", expand=True, pady=5)

        paragraph_frame = ttk.Frame(notebook, padding=10)
        notebook.add(paragraph_frame, text="📝 Paragraf Bağlam")
        build_paragraph_context_ui(paragraph_frame, self.ai_assistant, self.window)
    
    def _run_ai_task(self, text_widget, button, loading_text, error_prefix, action):
        """AI görevini arka planda çalıştırır, düğmeyi kilitler ve sonucu gösterir."""
        text_widget.delete("1.0", tk.END)
        text_widget.insert("1.0", loading_text)
        button.config(state="disabled")
        results = queue.Queue()

        def worker():
            try:
                results.put((True, action()))
            except Exception as e:
                logger.error(f"{error_prefix}: {e}", exc_info=True)
                results.put((False, str(e)))

        def poll():
            try:
                if not self.window.winfo_exists():
                    return
            except tk.TclError:
                return
            try:
                ok, value = results.get_nowait()
            except queue.Empty:
                self.window.after(100, poll)
                return
            if ok:
                self.update_text(text_widget, value)
            else:
                text_widget.delete("1.0", tk.END)
                text_widget.insert("1.0", f"❌ {error_prefix}: {value}")
            button.config(state="normal")

        threading.Thread(target=worker, daemon=True).start()
        self.window.after(100, poll)

    def generate_quiz(self) -> None:
        self.generated_content_type = "quiz"

        def action():
            self.ai_assistant.reset_provider_status()
            quiz = self.ai_assistant.generate_quiz_questions(self.current_words, difficulty="medium")
            return with_provider_notice(quiz, self.ai_assistant)

        self._run_ai_task(
            self.quiz_text, self.quiz_btn, "Quiz oluşturuluyor...", "Quiz oluşturulamadı", action
        )

    def create_story(self):
        self.generated_content_type = "story"

        def action():
            self.ai_assistant.reset_provider_status()
            story = self.ai_assistant.create_story_with_words(self.current_words)
            story = with_provider_notice(story, self.ai_assistant)
            # Kapsam kontrolü
            coverage = self.ai_assistant.check_story_word_coverage(story, self.current_words)
            coverage_info = f"\n\n📊 Kelime Kapsamı Analizi:\n" \
                          f"Toplam bold kelime: {coverage['total_bold_words']}\n" \
                          f"TOML'dan gelen: {coverage['matched_from_toml']}\n" \
                          f"Kapsam oranı: %{coverage['coverage_percent']}\n"
            if coverage['unmatched_words']:
                coverage_info += f"TOML'da olmayanlar: {', '.join(coverage['unmatched_words'])}\n"
            return story + coverage_info

        self._run_ai_task(
            self.story_text, self.story_btn, "Hikaye oluşturuluyor...", "Hikaye oluşturulamadı", action
        )

    def create_plan(self):
        self.generated_content_type = "plan"
        level = self.level_var.get()

        def action():
            known_count = len(self.current_words) if self.current_words else 0
            # Seviyeye göre zayıf alanları özelleştir
            level_lower = level.lower() if level else ""
            if "beginner" in level_lower or "a1" in level_lower or "a2" in level_lower:
                weak_areas = ["temel kelime haznesi", "basit gramer", "telaffuz"]
            elif "intermediate" in level_lower or "b1" in level_lower or "b2" in level_lower:
                weak_areas = ["orta seviye kelimeler", "karmaşık gramer", "collocations"]
            elif "advanced" in level_lower or "c1" in level_lower or "c2" in level_lower:
                weak_areas = ["ileri seviye kelimeler", "deyimler", "nuanced grammar"]
            else:
                weak_areas = ["kelime haznesi", "gramer"]
            self.ai_assistant.reset_provider_status()
            plan = self.ai_assistant.suggest_learning_path(level, weak_areas, known_count)
            return with_provider_notice(plan, self.ai_assistant)

        self._run_ai_task(
            self.plan_text, self.plan_btn, "Plan oluşturuluyor...", "Plan oluşturulamadı", action
        )
    
    def _quiz_visible_text(self, content):
        if getattr(self, "quiz_show_answers_var", None) and self.quiz_show_answers_var.get():
            return content
        lines = []
        for line in content.splitlines():
            low = line.lower()
            if low.startswith("cevap:") or low.startswith("kısa açıklama:") or low.startswith("kisa aciklama:"):
                continue
            lines.append(line)
        return "\n".join(lines)

    def _refresh_quiz_view(self):
        if getattr(self, "quiz_text", None) is None:
            return
        self.quiz_text.delete("1.0", tk.END)
        self.quiz_text.insert("1.0", self._quiz_visible_text(getattr(self, "_quiz_raw", "")))
        self.quiz_text.see(tk.END)

    def update_text(self, text_widget, content) -> None:
        if getattr(self, "quiz_text", None) is text_widget:
            self._quiz_raw = content
            content = self._quiz_visible_text(content)
        text_widget.delete("1.0", tk.END)
        # **markdown bold** → Tkinter bold tag render
        text_widget.tag_configure("bold", font=("Arial", 11, "bold"))
        parts = re.split(r'(\*\*.*?\*\*)', content)
        for part in parts:
            if part.startswith('**') and part.endswith('**') and len(part) > 4:
                text_widget.insert(tk.END, part[2:-2], ("bold",))
            else:
                text_widget.insert(tk.END, part)
        text_widget.see(tk.END)
        # İçeriği otomatik kaydet - GÜVENLİ SÜRÜM
        if self.generated_content_type and content.strip():
            content_type = self.generated_content_type
            # İçerik türüne göre başlık oluştur
            title_map = {
                "quiz": "AI Üretilmiş Quiz Soruları",
                "story": "AI Üretilmiş Hikaye", 
                "plan": "AI Üretilmiş Öğrenme Planı"
            }
            title = title_map.get(content_type, "AI Üretilmiş İçerik")
            try:
                filename = data_path(f"ai_{content_type}_icerikleri.toml")
                timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
                # Benzersiz section key: tür + unix timestamp → duplicate key imkansız
                section_key = f"{content_type.upper()}_{int(time.time())}"
                # Dosya var mı ve boş mu kontrol et
                file_exists = os.path.exists(filename)
                file_is_empty = file_exists and os.path.getsize(filename) == 0
                
                # json.dumps: triple-quote, ters eğik çizgi, kontrol karakteri
                # sorunlarını tek seferde çözer. tomllib bu formatı doğru okur.
                safe_content = json.dumps(content, ensure_ascii=False)
                
                with open(filename, 'a', encoding='utf-8') as f:
                    if not file_exists or file_is_empty:
                        # Dosya yoksa veya boşsa başlık ekle
                        f.write(f"# {title}\n")
                        f.write(f"# Format: TOML\n")
                        f.write(f"#\n")
                    # TOML formatında güvenli string olarak ekle
                    f.write(f"\n[{section_key}]\n")
                    f.write(f'timestamp = "{timestamp}"\n')
                    # json.dumps zaten tırnak içeriyor: "..." → doğrudan yaz
                    f.write(f'content = {safe_content}\n')
                logger.info(f"✅ AI {content_type} kaydedildi → {filename} [{section_key}]")
            except Exception as e:
                logger.error(f"❌ AI içeriği kaydedilemedi: {e}")
