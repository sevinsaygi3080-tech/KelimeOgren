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

from .ai_errors import is_credit_or_quota_error, sanitize_ai_error
from .ai_providers import provider_fallback_notice, with_provider_notice
from .common import data_path, fit_window_to_screen, logger
from .offline_fallback import (
    OFFLINE_MODE_NOTICE,
    build_offline_paragraph,
    build_offline_plan,
    build_offline_quiz,
    build_offline_story,
    is_ai_error_response,
    load_local_dictionary,
    with_offline_notice,
)


from .quiz_learning import (
    infer_quiz_word,
    load_quiz_wrong_questions,
    parse_quiz_questions,
    remove_quiz_wrong_question,
    save_quiz_wrong_answers,
)


def validate_ai_output(kind, content) -> bool:
    """AI çıktısının beklenen yapıda olup olmadığını kontrol eder."""
    if not isinstance(content, str) or not content.strip():
        return False
    if is_ai_error_response(content):
        return False
    lowered = content.casefold()
    if kind == "quiz":
        return bool(parse_quiz_questions(content))
    if kind == "story":
        return "özet:" in lowered and len(content.strip()) >= 50
    if kind == "plan":
        return (
            ("gün 1" in lowered or "gun 1" in lowered or "day 1" in lowered)
            and len(content.strip()) >= 50
        )
    if kind == "paragraph":
        return "(" in content and ")" in content and len(content.strip()) >= 10
    return True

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


def _set_button_state(button, state):
    if button is None:
        return
    try:
        button.config(state=state)
    except tk.TclError:
        pass


def _clear_ai_cache(ai_assistant):
    cache = getattr(ai_assistant, "_response_cache", None)
    if isinstance(cache, dict):
        cache.clear()


def _run_ai_task(window, button, error_prefix, action, on_success, on_error, offline_fallback=None,
                 provider_getter=None, validator=None, cancel_button=None,
                 timeout_seconds=60, prepare_retry=None):
    """AI görevini arka planda çalıştırır ve sonucu ana iş parçacığında iletir.

    Hata, geçersiz çıktı veya iptal/zaman aşımı durumunda offline_fallback varsa
    yerel çıktı kullanılır. Geçersiz AI çıktısında bir kez yeniden denenir.
    """
    _set_button_state(button, "disabled")
    _set_button_state(cancel_button, "normal")

    request_id = getattr(window, "_ai_request_seq", 0) + 1
    try:
        window._ai_request_seq = request_id
    except (AttributeError, tk.TclError):
        request_id = 0

    results = queue.Queue()
    cancelled = threading.Event()
    started = time.monotonic()
    done = False

    def _is_current():
        return getattr(window, "_ai_request_seq", 0) == request_id

    def _provider():
        return provider_getter() if callable(provider_getter) else ""

    def _offline_result(error_text=None):
        offline_text = with_offline_notice(offline_fallback())
        if not error_text:
            return offline_text
        if is_credit_or_quota_error(text=str(error_text)):
            message = sanitize_ai_error(error_text, _provider())
        else:
            message = str(error_text)
        return f"{message}\n\n{offline_text}"

    def _is_invalid(value):
        return is_ai_error_response(value) or (validator is not None and not validator(value))

    def _finish(ok, value):
        nonlocal done
        if done:
            return
        done = True
        try:
            if ok:
                on_success(value)
            else:
                on_error(value)
        finally:
            _set_button_state(button, "normal")
            _set_button_state(cancel_button, "disabled")

    def _cancelled_result(reason="İstek iptal edildi veya zaman aşımına uğradı."):
        if offline_fallback is not None:
            try:
                return True, _offline_result(reason)
            except Exception as e:
                logger.error(f"{error_prefix} çevrimdışı yedek başarısız: {e}", exc_info=True)
        return False, reason

    if cancel_button is not None:
        try:
            cancel_button.config(command=cancelled.set)
        except tk.TclError:
            pass

    def worker():
        assistant = getattr(window, "ai_assistant", None)
        if assistant is not None:
            assistant._cancel_event = cancelled
        try:
            value = action()
            if not cancelled.is_set() and _is_invalid(value):
                logger.warning(f"{error_prefix}: AI yanıtı geçersiz, bir kez yeniden deneniyor")
                if callable(prepare_retry):
                    prepare_retry()
                if not cancelled.is_set():
                    value = action()
            if cancelled.is_set() or not _is_current():
                return
            if _is_invalid(value):
                if offline_fallback is not None:
                    logger.warning(f"{error_prefix}: AI yanıtı geçersiz, çevrimdışı moda geçildi")
                    value = _offline_result(value)
                else:
                    logger.warning(f"{error_prefix}: AI yanıtı geçersiz, çevrimdışı yedek yok")
            results.put((True, value))
        except Exception as e:
            if cancelled.is_set():
                return
            logger.error(f"{error_prefix}: {e}", exc_info=True)
            if not _is_current():
                return
            if offline_fallback is not None:
                try:
                    results.put((True, _offline_result()))
                    return
                except Exception as fallback_error:
                    logger.error(f"{error_prefix} çevrimdışı yedek de başarısız: {fallback_error}", exc_info=True)
            if not _is_current():
                return
            results.put((False, sanitize_ai_error(e, _provider())))

    def poll():
        try:
            if not window.winfo_exists() or done:
                return
        except tk.TclError:
            return
        timed_out = (time.monotonic() - started) > timeout_seconds and not cancelled.is_set()
        if not _is_current():
            return
        if cancelled.is_set() or timed_out:
            cancelled.set()
            reason = "Zaman aşımı" if timed_out else "iptal edildi"
            ok, value = _cancelled_result(reason)
            _finish(ok, value)
            return
        try:
            ok, value = results.get_nowait()
        except queue.Empty:
            if _is_current():
                window.after(100, poll)
            return
        if not _is_current():
            return
        if cancelled.is_set():
            ok, value = _cancelled_result()
        _finish(ok, value)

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

        def prepare_retry():
            _clear_ai_cache(ai_assistant)

        def offline_fallback():
            return build_offline_paragraph(paragraph)

        def on_success(result):
            result_text.delete("1.0", tk.END)
            result_text.insert("1.0", result)
            if str(result).startswith(OFFLINE_MODE_NOTICE):
                provider_var.set("Kullanılan mod: 📦 Çevrimdışı (yerel araçlar)")
                status_var.set("✅ Çevrimdışı tamamlandı")
            else:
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
            window, analyze_button, "Paragraf analizi başarısız", action, on_success, on_error,
            offline_fallback=offline_fallback,
            provider_getter=lambda: getattr(ai_assistant, "client_preference", ""),
            validator=lambda value: validate_ai_output("paragraph", value),
            cancel_button=cancel_button,
            prepare_retry=prepare_retry,
        )

    analyze_button = tk.Button(
        button_frame, text="🔍 Bağlamsal Anlamları Yaz", command=_analyze,
        font=("Arial", 10), bg="#e67e22", fg="white", padx=10
    )
    analyze_button.pack(side=tk.LEFT, padx=(0, 5))
    cancel_button = tk.Button(
        button_frame, text="⏹ İptal", font=("Arial", 10), bg="#95a5a6", fg="white",
        padx=10, state="disabled"
    )
    cancel_button.pack(side=tk.LEFT, padx=(0, 5))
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
        self.data_loader = getattr(parent, "data_loader", None)
        self.learning_stats = getattr(parent, "learning_stats", None)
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
        self.quiz_cancel_btn = tk.Button(
            quiz_frame, text="⏹ İptal", font=("Arial", 10), bg="#95a5a6", fg="white",
            state="disabled"
        )
        self.quiz_cancel_btn.pack(pady=(0, 5))
        self.quiz_text = scrolledtext.ScrolledText(quiz_frame, height=15)
        self.quiz_text.pack(fill="both", expand=True, pady=5)
        self.quiz_show_answers_var = tk.BooleanVar(value=False)
        self.quiz_answers_check = tk.Checkbutton(
            quiz_frame, text="Cevapları göster", variable=self.quiz_show_answers_var,
            command=self._refresh_quiz_view, bg="#f8f9fa"
        )
        self.quiz_answers_check.pack(anchor="w")
        self._quiz_raw = ""
        self.study_btn = tk.Button(
            quiz_frame, text="🎯 Çalışma Modunu Başlat", command=self.start_quiz_study,
            font=("Arial", 10), bg="#27ae60", fg="white"
        )
        self.study_btn.pack(pady=5)
        self.wrong_review_btn = tk.Button(
            quiz_frame, text="🔁 Yanlışları Tekrar Çöz", command=self.start_wrong_review,
            font=("Arial", 10), bg="#e67e22", fg="white"
        )
        self.wrong_review_btn.pack(pady=(0, 5))
        self.study_message_var = tk.StringVar(value="")
        self.study_message_label = tk.Label(
            quiz_frame, textvariable=self.study_message_var, font=("Arial", 9),
            fg="#e74c3c", wraplength=600, justify="left"
        )
        self.study_message_label.pack(anchor="w")
        self._build_quiz_study_ui(quiz_frame)
        story_frame = ttk.Frame(notebook, padding=10)
        notebook.add(story_frame, text="Hikaye Oluştur")
        self.story_tab = story_frame
        self.story_btn = tk.Button(story_frame, text="Kelimelerle Hikaye Oluştur",
                 command=self.create_story,
                 font=("Arial", 11), bg="#27ae60", fg="white")
        self.story_btn.pack(pady=5)
        self.story_cancel_btn = tk.Button(
            story_frame, text="⏹ İptal", font=("Arial", 10), bg="#95a5a6", fg="white",
            state="disabled"
        )
        self.story_cancel_btn.pack(pady=(0, 5))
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
        self.plan_cancel_btn = tk.Button(
            level_frame, text="⏹ İptal", font=("Arial", 10), bg="#95a5a6", fg="white",
            state="disabled"
        )
        self.plan_cancel_btn.pack(side=tk.LEFT, padx=5)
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
    
    def _offline_dictionary(self):
        return load_local_dictionary(self.data_loader)

    def _run_ai_task(self, text_widget, button, loading_text, error_prefix, action, offline_fallback=None,
                     validator=None, cancel_button=None, timeout_seconds=60, prepare_retry=None):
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
            offline_fallback=offline_fallback,
            provider_getter=lambda: getattr(self.ai_assistant, "client_preference", ""),
            validator=validator,
            cancel_button=cancel_button,
            timeout_seconds=timeout_seconds,
            prepare_retry=prepare_retry,
        )

    def generate_quiz(self) -> None:
        self.generated_content_type = "quiz"

        def action():
            self.ai_assistant.reset_provider_status()
            quiz = self.ai_assistant.generate_quiz_questions(self.current_words, difficulty="medium")
            return with_provider_notice(quiz, self.ai_assistant)

        self._run_ai_task(
            self.quiz_text, self.quiz_btn, "Quiz oluşturuluyor...", "Quiz oluşturulamadı", action,
            offline_fallback=lambda: build_offline_quiz(
                self.current_words, self._offline_dictionary()
            ),
            validator=lambda value: validate_ai_output("quiz", value),
            cancel_button=self.quiz_cancel_btn,
            timeout_seconds=60,
            prepare_retry=lambda: _clear_ai_cache(self.ai_assistant),
        )

    def create_story(self):
        self.generated_content_type = "story"

        def _generate_story():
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
            self.story_text, self.story_btn, "Hikaye oluşturuluyor...", "Hikaye oluşturulamadı", _generate_story,
            offline_fallback=lambda: build_offline_story(
                self.current_words, self._offline_dictionary()
            ),
            validator=lambda value: validate_ai_output("story", value),
            cancel_button=self.story_cancel_btn,
            timeout_seconds=90,
            prepare_retry=lambda: _clear_ai_cache(self.ai_assistant),
        )

    def create_plan(self):
        self.generated_content_type = "plan"
        level = self.level_var.get()

        def _generate_plan():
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
            self.plan_text, self.plan_btn, "Plan oluşturuluyor...", "Plan oluşturulamadı", _generate_plan,
            offline_fallback=lambda: build_offline_plan(
                level, self.current_words, self._offline_dictionary()
            ),
            validator=lambda value: validate_ai_output("plan", value),
            cancel_button=self.plan_cancel_btn,
            timeout_seconds=90,
            prepare_retry=lambda: _clear_ai_cache(self.ai_assistant),
        )
    
    @staticmethod
    def _is_quiz_answer_line(line):
        normalized = line.strip()
        while normalized[:1] in ("*", "#", ">", "-", " "):
            normalized = normalized[1:]
        normalized = normalized.replace("**", "").strip().lower()
        return normalized.startswith(("cevap:", "doğru cevap:", "kısa açıklama:"))

    def _build_quiz_study_ui(self, parent):
        self.study_frame = tk.Frame(parent, bg="#f8f9fa")
        header = tk.Frame(self.study_frame, bg="#f8f9fa")
        header.pack(fill="x")
        self.study_progress_var = tk.StringVar(value="")
        tk.Label(
            header, textvariable=self.study_progress_var, font=("Arial", 11, "bold"),
            bg="#f8f9fa", fg="#2c3e50"
        ).pack(side=tk.LEFT)
        self.study_exit_btn = tk.Button(
            header, text="⬅ Listeye Dön", command=self.exit_quiz_study,
            font=("Arial", 9), bg="#95a5a6", fg="white"
        )
        self.study_exit_btn.pack(side=tk.RIGHT)
        self.study_question_label = tk.Label(
            self.study_frame, text="", font=("Arial", 12), bg="#f8f9fa",
            fg="#2c3e50", wraplength=600, justify="left"
        )
        self.study_question_label.pack(anchor="w", pady=(8, 6))
        self.study_options_frame = tk.Frame(self.study_frame, bg="#f8f9fa")
        self.study_options_frame.pack(anchor="w", fill="x")
        self.study_answer_var = tk.StringVar(value="")
        self._study_option_buttons = []
        self.study_feedback_label = tk.Label(
            self.study_frame, text="", font=("Arial", 10), bg="#f8f9fa",
            fg="#2c3e50", wraplength=600, justify="left"
        )
        self.study_feedback_label.pack(anchor="w", pady=(8, 6))
        self.study_next_btn = tk.Button(
            self.study_frame, text="Cevapla", command=self._on_study_next,
            font=("Arial", 10), bg="#3498db", fg="white", padx=12
        )
        self.study_next_btn.pack(anchor="w")
        self._study_questions = []
        self._study_index = 0
        self._study_score = 0
        self._study_wrongs = []
        self._study_answered = False
        self._study_finished = False

    def _show_quiz_list(self):
        for widget in (
            self.quiz_btn, self.quiz_text, self.quiz_answers_check,
            self.study_btn, self.wrong_review_btn, self.study_message_label, self.study_frame,
        ):
            widget.pack_forget()
        self.quiz_btn.pack(pady=5)
        self.quiz_text.pack(fill="both", expand=True, pady=5)
        self.quiz_answers_check.pack(anchor="w")
        self.study_btn.pack(pady=5)
        self.wrong_review_btn.pack(pady=(0, 5))
        self.study_message_label.pack(anchor="w")

    def _start_study(self, questions, review_mode=False):
        self._study_questions = questions
        self._study_index = 0
        self._study_score = 0
        self._study_wrongs = []
        self._study_answered = False
        self._study_finished = False
        self._study_review_mode = review_mode
        for widget in (
            self.quiz_btn, self.quiz_text, self.quiz_answers_check,
            self.study_btn, self.wrong_review_btn, self.study_message_label, self.study_frame,
        ):
            widget.pack_forget()
        self.study_frame.pack(fill="both", expand=True, pady=5)
        self._show_study_question()

    def start_quiz_study(self):
        """Quiz metnini sorulara ayırıp etkileşimli çalışma modunu başlatır."""
        self.study_message_var.set("")
        questions = parse_quiz_questions(getattr(self, "_quiz_raw", ""))
        if not questions:
            self.study_message_var.set(
                "Çalışma modu için uygun soru bulunamadı. Önce quiz oluşturun."
            )
            return
        self._start_study(questions)

    def start_wrong_review(self):
        """Kaydedilmiş yanlış cevapları tekrar çözmek için çalışma modunu başlatır."""
        self.study_message_var.set("")
        questions = load_quiz_wrong_questions()
        if not questions:
            self.study_message_var.set("Tekrar çözülecek kayıtlı yanlış cevap yok.")
            return
        self._start_study(questions, review_mode=True)

    def exit_quiz_study(self):
        self._show_quiz_list()

    def _show_study_question(self):
        question = self._study_questions[self._study_index]
        self._study_answered = False
        self._study_finished = False
        self.study_progress_var.set(
            f"Soru {self._study_index + 1}/{len(self._study_questions)}  •  Puan: {self._study_score}"
        )
        self.study_question_label.config(text=question["question"])
        self.study_feedback_label.config(text="", fg="#2c3e50")
        self.study_answer_var.set("")
        for child in self.study_options_frame.winfo_children():
            child.destroy()
        self._study_option_buttons = []
        for letter, text in question["options"].items():
            button = tk.Radiobutton(
                self.study_options_frame, text=f"{letter}) {text}",
                variable=self.study_answer_var, value=letter, font=("Arial", 11),
                bg="#f8f9fa", anchor="w", justify="left"
            )
            button.pack(anchor="w", fill="x")
            self._study_option_buttons.append(button)
        self.study_next_btn.config(text="Cevapla", state="normal")

    def _update_quiz_review_schedule(self, word, is_correct):
        """Quiz cevabını aralıklı tekrar planına işler."""
        if not word or self.learning_stats is None:
            return
        try:
            self.learning_stats.update_word_progress(word, is_correct)
        except Exception as e:
            logger.error(f"Quiz tekrar planı güncellenemedi ({word}): {e}", exc_info=True)

    def _check_study_answer(self):
        question = self._study_questions[self._study_index]
        chosen = self.study_answer_var.get()
        if not chosen:
            self.study_feedback_label.config(text="Bir seçenek seçin.", fg="#e67e22")
            return
        self._study_answered = True
        for button in self._study_option_buttons:
            button.config(state="disabled")
        correct = question["answer"]
        correct_text = question["options"].get(correct, "")
        explanation = question.get("explanation", "")
        review_mode = getattr(self, "_study_review_mode", False)
        word = question.get("word") or infer_quiz_word(
            question["question"], correct_text, self.current_words
        )
        if chosen == correct:
            self._study_score += 1
            if review_mode:
                remove_quiz_wrong_question(question["question"])
                self._update_quiz_review_schedule(word, True)
            feedback = "✅ Doğru!"
            color = "#27ae60"
        else:
            entry = {
                "word": word,
                "question": question["question"],
                "options": [f"{key}) {value}" for key, value in question["options"].items()],
                "correct_answer": correct,
                "correct_text": correct_text,
                "user_answer": chosen,
                "user_text": question["options"].get(chosen, ""),
                "explanation": explanation,
            }
            self._study_wrongs.append(entry)
            save_quiz_wrong_answers([entry])
            self._update_quiz_review_schedule(word, False)
            feedback = f"❌ Yanlış. Doğru cevap: {correct}) {correct_text}"
            color = "#e74c3c"
        if explanation:
            feedback += f"\n{explanation}"
        self.study_feedback_label.config(text=feedback, fg=color)
        self.study_progress_var.set(
            f"Soru {self._study_index + 1}/{len(self._study_questions)}  •  Puan: {self._study_score}"
        )
        is_last = self._study_index + 1 >= len(self._study_questions)
        self.study_next_btn.config(text="Sonucu Gör" if is_last else "Sonraki Soru")

    def _finish_quiz_study(self):
        self._study_finished = True
        total = len(self._study_questions)
        self.study_progress_var.set(f"Çalışma tamamlandı  •  Puan: {self._study_score}/{total}")
        self.study_question_label.config(text="🎉 Quiz bitti!")
        for child in self.study_options_frame.winfo_children():
            child.destroy()
        self._study_option_buttons = []
        if self._study_wrongs:
            lines = ["Yanlış cevaplar tekrar için kaydedildi:"]
            for entry in self._study_wrongs:
                lines.append(f"• {entry['question']}  (Doğru: {entry['correct_answer']})")
            self.study_feedback_label.config(text="\n".join(lines), fg="#c0392b")
        else:
            self.study_feedback_label.config(text="Tüm cevaplar doğru! 🎉", fg="#27ae60")
        self.study_next_btn.config(text="Yeniden Başlat")

    def _on_study_next(self):
        if self._study_finished:
            self.start_quiz_study()
            return
        if not self._study_answered:
            self._check_study_answer()
            return
        self._study_index += 1
        if self._study_index >= len(self._study_questions):
            self._finish_quiz_study()
        else:
            self._show_study_question()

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
