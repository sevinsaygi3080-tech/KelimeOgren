"""Kelime Öğren - gelişmiş AI özellikleri ve paragraf bağlam arayüzü."""

import json
import os
import queue
import re
import threading
import time
import tkinter as tk
import tomllib
from tkinter import messagebox, scrolledtext, ttk

from .ai_providers import provider_fallback_notice, with_provider_notice
from .common import data_path, fit_window_to_screen, logger

_SAVED_CONTENT_FILES = {
    "quiz": "ai_quiz_icerikleri.toml",
    "story": "ai_story_icerikleri.toml",
    "plan": "ai_plan_icerikleri.toml",
}
_SAVED_CONTENT_LABELS = {
    "quiz": "Quiz",
    "story": "Hikaye",
    "plan": "Plan",
}


def load_saved_ai_content(content_type):
    """Kayıtlı AI içeriklerini TOML dosyasından okur. En yeni kayıt başta gelir."""
    filename = data_path(_SAVED_CONTENT_FILES[content_type])
    if not os.path.exists(filename):
        return []
    try:
        with open(filename, "rb") as f:
            data = tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError) as e:
        logger.error(f"Kayıtlı AI içerikleri okunamadı ({content_type}): {e}")
        return []
    entries = []
    for key, value in data.items():
        if not isinstance(value, dict):
            continue
        content = value.get("content")
        if isinstance(content, str) and content.strip():
            entries.append((str(value.get("timestamp") or key), content))
    entries.sort(key=lambda item: item[0], reverse=True)
    return entries


def _run_ai_task(window, button, error_prefix, action, on_success, on_error):
    """AI görevini arka planda çalıştırır, düğmeyi kilitler, sonucu ana iş parçacığında iletir."""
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
            if not window.winfo_exists():
                return
        except tk.TclError:
            return
        try:
            ok, value = results.get_nowait()
        except queue.Empty:
            window.after(100, poll)
            return
        if ok:
            on_success(value)
        else:
            on_error(value)
        button.config(state="normal")

    threading.Thread(target=worker, daemon=True).start()
    window.after(100, poll)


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
        status_var.set("AI çalışıyor...")
        status_label.config(fg="#27ae60")

        def action():
            ai_assistant.reset_provider_status()
            return ai_assistant.translate_paragraph_with_context(paragraph)

        def on_success(result):
            result_text.delete("1.0", tk.END)
            result_text.insert("1.0", result)
            used_label = ai_assistant.provider_model_label()
            notice = provider_fallback_notice(ai_assistant)
            provider_var.set(
                f"Kullanılan model: {used_label}"
                + (f"  {notice}" if notice else "")
            )
            status_var.set("✅ Tamamlandı")
            status_label.config(fg="#27ae60")

        def on_error(message):
            result_text.delete("1.0", tk.END)
            result_text.insert("1.0", f"❌ Paragraf analizi başarısız: {message}")
            status_var.set("❌ Hata oluştu (ayrıntılar logda)")
            status_label.config(fg="#e74c3c")

        _run_ai_task(
            window, analyze_button, "Paragraf analizi başarısız", action, on_success, on_error
        )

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
        self.notebook = notebook
        quiz_frame = ttk.Frame(notebook, padding=10)
        notebook.add(quiz_frame, text="Quiz Oluştur")
        self.quiz_tab = quiz_frame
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
        self.story_tab = story_frame
        self.story_btn = tk.Button(story_frame, text="Kelimelerle Hikaye Oluştur",
                 command=self.create_story,
                 font=("Arial", 11), bg="#27ae60", fg="white")
        self.story_btn.pack(pady=5)
        self.story_text = scrolledtext.ScrolledText(story_frame, height=15)
        self.story_text.pack(fill="both", expand=True, pady=5)
        plan_frame = ttk.Frame(notebook, padding=10)
        notebook.add(plan_frame, text="Öğrenme Planı")
        self.plan_tab = plan_frame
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

        saved_frame = ttk.Frame(notebook, padding=10)
        notebook.add(saved_frame, text="📂 Kayıtlı İçerikler")
        self._build_saved_content_ui(saved_frame)

    def _build_saved_content_ui(self, frame):
        tk.Label(frame, text="Kayıtlı AI İçerikleri", font=("Arial", 11, "bold")).pack(anchor="w")
        self.saved_type_var = tk.StringVar(value=_SAVED_CONTENT_LABELS["quiz"])
        type_combo = ttk.Combobox(
            frame, textvariable=self.saved_type_var, state="readonly", width=12,
            values=[_SAVED_CONTENT_LABELS[key] for key in _SAVED_CONTENT_FILES],
        )
        type_combo.pack(anchor="w", pady=(4, 6))
        type_combo.bind("<<ComboboxSelected>>", lambda _e: self.refresh_saved_content())

        list_frame = tk.Frame(frame)
        list_frame.pack(fill="both", expand=True)
        self.saved_listbox = tk.Listbox(list_frame, font=("Arial", 11))
        self.saved_listbox.pack(side=tk.LEFT, fill="both", expand=True)
        scrollbar = tk.Scrollbar(list_frame, command=self.saved_listbox.yview)
        scrollbar.pack(side=tk.RIGHT, fill="y")
        self.saved_listbox.config(yscrollcommand=scrollbar.set)
        self.saved_listbox.bind(
            "<Double-Button-1>", lambda _e: self.open_selected_saved_content()
        )

        self.open_saved_btn = tk.Button(
            frame, text="Seçileni Aç", command=self.open_selected_saved_content,
            font=("Arial", 10), bg="#3498db", fg="white", padx=10
        )
        self.open_saved_btn.pack(pady=(8, 0))
        self.saved_status_var = tk.StringVar(value="")
        tk.Label(frame, textvariable=self.saved_status_var, font=("Arial", 9),
                 fg="#7f8c8d").pack(anchor="w", pady=(4, 0))

        self._saved_entries = []
        self.refresh_saved_content()

    def _saved_content_type(self):
        label = self.saved_type_var.get()
        for key, name in _SAVED_CONTENT_LABELS.items():
            if name == label:
                return key
        return "quiz"

    def refresh_saved_content(self):
        """Seçili türdeki kayıtlı AI içeriklerini listeler."""
        content_type = self._saved_content_type()
        self._saved_entries = load_saved_ai_content(content_type)
        self.saved_listbox.delete(0, tk.END)
        for timestamp, _content in self._saved_entries:
            self.saved_listbox.insert(tk.END, timestamp)
        if self._saved_entries:
            self.saved_listbox.selection_set(0)
            self.saved_status_var.set(f"{len(self._saved_entries)} kayıt bulundu")
        else:
            self.saved_status_var.set("Bu tür için kayıt yok")

    def open_selected_saved_content(self):
        """Seçili kaydı ilgili sekmeye yükler."""
        selection = self.saved_listbox.curselection()
        if not selection:
            self.saved_status_var.set("Açmak için bir kayıt seçin")
            return
        content_type = self._saved_content_type()
        _timestamp, content = self._saved_entries[selection[0]]
        text_widget, tab = {
            "quiz": (self.quiz_text, self.quiz_tab),
            "story": (self.story_text, self.story_tab),
            "plan": (self.plan_text, self.plan_tab),
        }[content_type]
        # Kayıtlı içerik yeniden kaydedilmesin
        self.generated_content_type = None
        self.update_text(text_widget, content)
        self.notebook.select(tab)
    
    def _run_ai_task(self, text_widget, button, loading_text, error_prefix, action):
        """AI görevini ortak yardımcı ile çalıştırır ve sonucu metin alanına yazar."""
        if getattr(self, "quiz_text", None) is text_widget:
            self._quiz_raw = loading_text
        text_widget.delete("1.0", tk.END)
        text_widget.insert("1.0", loading_text)

        def on_error(message):
            error_text = f"❌ {error_prefix}: {message}"
            if getattr(self, "quiz_text", None) is text_widget:
                self._quiz_raw = error_text
            text_widget.delete("1.0", tk.END)
            text_widget.insert("1.0", error_text)

        _run_ai_task(
            self.window, button, error_prefix, action,
            lambda value: self.update_text(text_widget, value), on_error,
        )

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
    
    @staticmethod
    def _is_quiz_answer_line(line):
        normalized = line.strip()
        while normalized[:1] in ("*", "#", ">", "-", " "):
            normalized = normalized[1:]
        normalized = normalized.replace("**", "").strip().lower()
        return normalized.startswith(("cevap:", "doğru cevap:", "kısa açıklama:"))

    def _quiz_visible_text(self, content):
        if getattr(self, "quiz_show_answers_var", None) and self.quiz_show_answers_var.get():
            return content
        lines = [line for line in content.splitlines() if not self._is_quiz_answer_line(line)]
        return "\n".join(lines)

    def _render_text(self, text_widget, content):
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

    def _refresh_quiz_view(self):
        if getattr(self, "quiz_text", None) is None:
            return
        self._render_text(self.quiz_text, self._quiz_visible_text(getattr(self, "_quiz_raw", "")))

    def update_text(self, text_widget, content) -> None:
        if getattr(self, "quiz_text", None) is text_widget:
            self._quiz_raw = content
            visible_content = self._quiz_visible_text(content)
        else:
            visible_content = content
        self._render_text(text_widget, visible_content)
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
