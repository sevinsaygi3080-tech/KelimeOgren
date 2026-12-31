"""Kelime Öğren - çevrimdışı çeviri arayüzü (mixin)."""

import threading
import tkinter as tk

from .offline_translator import OfflineTranslator


class UiOfflineMixin:
    def _get_offline_translator(self):
        """Çevrimdışı çeviriciyi bir kez yükler ve önbellekten döndürür."""
        with self._offline_translator_lock:
            if self._offline_translator is None:
                self._offline_translator = OfflineTranslator()
            return self._offline_translator

    def open_offline_translation(self, initial_text=None):
        """Çevrimdışı OPUS-MT modeliyle İngilizce metni Türkçeye çevirir."""
        existing = getattr(self, "_offline_translation_window", None)
        if existing is not None:
            try:
                if existing.winfo_exists():
                    existing.lift()
                    existing.focus_set()
                    return
            except tk.TclError:
                pass  # ignore intentionally

        self._offline_translation_window = None
        win = tk.Toplevel(self.root)
        self._offline_translation_window = win
        win.title("Çevrimdışı Çeviri")
        win.configure(bg="#f8f9fa")
        win.protocol("WM_DELETE_WINDOW", lambda: (setattr(self, "_offline_translation_window", None), win.destroy()))

        def window_open():
            try:
                return bool(win.winfo_exists())
            except tk.TclError:
                return False

        def schedule(callback):
            try:
                win.after(0, callback)
            except tk.TclError:
                pass  # ignore intentionally

        tk.Label(win, text="İngilizce Metin:", font=("Arial", 12, "bold"), bg="#f8f9fa").pack(pady=10)
        input_frame = tk.Frame(win, bg="#f8f9fa")
        input_frame.pack(pady=5)
        input_text = tk.Text(input_frame, width=60, height=4, font=("Arial", 11), wrap="word")
        input_text.pack(side=tk.LEFT)
        input_scroll = tk.Scrollbar(input_frame, command=input_text.yview)
        input_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        input_text.config(yscrollcommand=input_scroll.set)
        if initial_text:
            input_text.insert("1.0", initial_text)

        output_text = tk.Text(win, width=60, height=5, font=("Arial", 11), wrap="word", bg="#f8f9fa", relief="flat")
        output_text.pack(pady=10, padx=10)

        def set_output(text):
            output_text.config(state=tk.NORMAL)
            output_text.delete("1.0", tk.END)
            output_text.insert("1.0", text)
            output_text.config(state=tk.DISABLED)

        ready_text = "Çeviri sonucu burada görünür."
        loading_text = "Model yükleniyor..."
        model_ready = self._offline_translator is not None
        set_output(ready_text if model_ready else loading_text)

        def do_translate():
            text = input_text.get("1.0", tk.END).strip()
            if not text or self._offline_translator is None:
                return
            translate_button.config(state=tk.DISABLED)
            set_output("Çeviriliyor...")

            def worker():
                try:
                    result = self._get_offline_translator().translate(text)
                except Exception as exc:
                    schedule(lambda m=str(exc): show_result(f"Hata: {m}"))
                    return
                schedule(lambda r=result: show_result(r))

            threading.Thread(target=worker, daemon=True).start()

        def show_result(text):
            if not window_open():
                return
            set_output(text)
            translate_button.config(state=tk.NORMAL)

        button_row = tk.Frame(win, bg="#f8f9fa")
        button_row.pack(pady=10)
        translate_button = tk.Button(
            button_row, text="Çevir", command=do_translate,
            font=("Arial", 11), bg="#3498db", fg="white",
            state=(tk.NORMAL if model_ready else tk.DISABLED),
        )
        translate_button.pack(side=tk.LEFT, padx=5)

        def copy_result():
            try:
                self.root.clipboard_clear()
                self.root.clipboard_append(output_text.get("1.0", tk.END).strip())
            except tk.TclError:
                pass  # ignore intentionally

        tk.Button(button_row, text="Kopyala", command=copy_result, font=("Arial", 11),
                  bg="#2980b9", fg="white", padx=10, pady=2).pack(side=tk.LEFT, padx=5)

        def auto_translate():
            if initial_text:
                win.after(100, do_translate)

        if model_ready:
            auto_translate()
            return

        def load_model():
            try:
                self._get_offline_translator()
            except Exception as exc:
                schedule(lambda msg=str(exc): on_load_error(msg))
                return
            schedule(on_loaded)

        def on_loaded():
            if not window_open():
                return
            translate_button.config(state=tk.NORMAL)
            set_output(ready_text)
            auto_translate()

        def on_load_error(msg):
            if not window_open():
                return
            set_output(f"Hata: {msg}")

        threading.Thread(target=load_model, daemon=True).start()
