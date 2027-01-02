"""Kelime Öğren - ana pencere yerleşimi ve kısayollar (mixin)."""

import os
import tkinter as tk
from tkinter import messagebox, scrolledtext, ttk

from .common import _make_scoped_scroll, fit_window_to_screen, logger


class UiLayoutMixin:
    def setup_keyboard_shortcuts(self):
        """Klavye kısayolları"""
        self.root.bind('<F1>', lambda e: self.load_file())
        self.root.bind('<F2>', lambda e: self.start_study() if self.entries else None)
        self.root.bind('<F3>', lambda e: self.open_sentence_analysis())
        self.root.bind('<F5>', lambda e: self.quick_review() if self.entries else None)
        self.root.bind('<Control-s>', lambda e: self.save_current_session())
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)


    def create_main_interface(self):
        self.root.resizable(True, True)
        self.root.minsize(550, 650)
        container = tk.Frame(self.root, bg="#e8f4fd")
        container.pack(fill="both", expand=True)
        canvas = tk.Canvas(container, bg="#e8f4fd", highlightthickness=0)
        v_scroll = ttk.Scrollbar(container, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=v_scroll.set)
        v_scroll.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        self.scrollable_frame = tk.Frame(canvas, bg="#e8f4fd")
        scrollable_frame = self.scrollable_frame
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        def on_frame_configure(event):
            canvas.configure(scrollregion=canvas.bbox("all"))
        scrollable_frame.bind("<Configure>", on_frame_configure)
        def _on_mousewheel(event):
            if event.num == 5 or getattr(event, 'delta', 0) < 0:
                canvas.yview_scroll(1, "units")
            elif event.num == 4 or getattr(event, 'delta', 0) > 0:
                canvas.yview_scroll(-1, "units")
        # Scoped mousewheel binding
        _bind_scroll, _ = _make_scoped_scroll(canvas)
        _bind_scroll()
        title_label = tk.Label(scrollable_frame, text="Kelime Öğrenme Uygulaması",
                              font=("Arial", 18, "bold"), bg="#e8f4fd", fg="#2c3e50")
        title_label.pack(pady=20)
        subtitle_label = tk.Label(scrollable_frame, text="TOML dosyanızdan kelimelerle öğrenin!",
                                 font=("Arial", 11), bg="#e8f4fd", fg="#7f8c8d")
        subtitle_label.pack(pady=5)
        # Menü çubuğu: ana sayfadaki hızlı erişim butonları Araçlar/Ayarlar menülerine taşındı
        self.create_menu_bar()
        api_frame = tk.Frame(scrollable_frame, bg="#e8f4fd")
        api_frame.pack(pady=10)
        
        # ✅ GELİŞTİRİLDİ: Model bilgisi de gösteriliyor
        provider_key = self.data_loader.ai_assistant.client_preference.lower()
        provider_display = self.data_loader.ai_assistant.provider_model_label(provider_key)

        ai_ready = self._has_ai_client()
        self.api_status_label = tk.Label(
            api_frame,
            text=f"✓ {provider_display}" if ai_ready else "⚠ Çevrimdışı mod: kayıtlı içeriklerle çalışılıyor (API key yok)",
            font=("Arial", 10),
            bg="#e8f4fd",
            fg="#27ae60" if ai_ready else "#e67e22"
        )
        self.api_status_label.pack(side=tk.LEFT, padx=5)
        
        self.set_api_key_btn = tk.Button(
            api_frame, 
            text="API Key Ayarla", 
            command=self.set_api_key,
            font=("Arial", 9),
            bg="#3498db",
            fg="white",
            padx=10
        )
        self.set_api_key_btn.pack(side=tk.RIGHT, padx=5)
        
        self.switch_provider_btn = tk.Button(
            api_frame, 
            text="🔄 Sağlayıcı Değiştir", 
            command=self.switch_ai_provider,
            font=("Arial", 9),
            bg="#f39c12", 
            fg="white",
            padx=10
        )
        self.switch_provider_btn.pack(side=tk.RIGHT, padx=5)
        
        file_frame = tk.LabelFrame(scrollable_frame, text="Dosya Yükleme", font=("Arial", 12, "bold"),
                                  bg="#e8f4fd", fg="#2c3e50", padx=20, pady=15)
        file_frame.pack(pady=15, padx=30, fill="x")
        tk.Button(file_frame, text="Kelimeler Dosyası Seç", command=self.load_file,
                 font=("Arial", 12), bg="#3498db", fg="white", width=20, height=2).pack(pady=10)
        self.file_status_label = tk.Label(file_frame, text="Henüz dosya seçilmedi",
                                         font=("Arial", 10), bg="#e8f4fd", fg="#e74c3c")
        self.file_status_label.pack()
        tk.Button(file_frame, text="Debug: Dosya İçeriğini Göster", command=self.show_debug,
                 font=("Arial", 9), bg="#9b59b6", fg="white").pack(pady=5)
        
        # Ana CTA: öğrenmeye başla
        study_frame = tk.Frame(scrollable_frame, bg="#e8f4fd")
        study_frame.pack(pady=10, padx=30, fill="x")
        self.study_button = tk.Button(
            study_frame,
            text="🚀 Öğrenmeye Başla",
            command=self.start_study,
            font=("Arial", 12, "bold"),
            bg="#27ae60",
            fg="white",
            width=24,
            height=2,
        )
        self.study_button.pack()

        # ✅ Son Dosyalar Menüsü (her satırda ✕ kaldırma butonu)
        self.recent_files_frame = tk.LabelFrame(
            scrollable_frame, text="Son Dosyalar",
            font=("Arial", 12, "bold"), bg="#e8f4fd"
        )
        self.recent_files_frame.pack(pady=10, padx=30, fill="x")
        self.refresh_recent_files()
        
        
        info_label = tk.Label(scrollable_frame, text="AI destekli öğrenme ile daha etkili kelime öğrenin!",
                             font=("Arial", 9), bg="#e8f4fd", fg="#95a5a6")
        info_label.pack(side="bottom", pady=10)


    def create_menu_bar(self):
        """Ana sayfadaki hızlı erişim butonlarını menü çubuğuna taşır."""
        menubar = tk.Menu(self.root)

        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Kelimeler Dosyası Seç", command=self.load_file, accelerator="F1")
        file_menu.add_command(label="Son Dosya", command=self.load_last_file)
        file_menu.add_command(label="Debug: Dosya İçeriğini Göster", command=self.show_debug)
        file_menu.add_separator()
        file_menu.add_command(label="Çıkış", command=self.on_closing)
        menubar.add_cascade(label="Dosya", menu=file_menu)

        learn_menu = tk.Menu(menubar, tearoff=0)
        learn_menu.add_command(label="Öğrenmeye Başla", command=self.start_study, accelerator="F2")
        learn_menu.add_command(label="Tekrar Testi", command=self.quick_review, accelerator="F5")
        learn_menu.add_command(label="İstatistik", command=self.show_stats)
        learn_menu.add_command(label="Hızlı Analiz", command=self.quick_analysis, accelerator="F3")
        learn_menu.add_command(label="Sesli Okuma", command=self.speak_first_entry)
        learn_menu.add_command(label="ML Kişiselleştirme", command=self.show_personalization)
        learn_menu.add_command(label="Paragraf Bağlam", command=self.open_paragraph_analysis)
        learn_menu.add_command(label="Analiz Geçmişi", command=self.open_analysis_history)
        menubar.add_cascade(label="Öğrenme", menu=learn_menu)

        tools_menu = tk.Menu(menubar, tearoff=0)
        tools_menu.add_command(label="Bakım Modu", command=self.show_maintenance_mode)
        tools_menu.add_command(label="Dev Mod", command=self.show_dev_mode)
        tools_menu.add_command(label="Yerel Sözlük Oluştur", command=self.open_dictionary_generator)
        tools_menu.add_command(label="AI Özellikleri", command=self.open_ai_features)
        tools_menu.add_command(label="Çevrimdışı Çeviri", command=self.open_offline_translation)
        tools_menu.add_separator()
        tools_menu.add_command(label="Güncelle", command=self.check_for_updates)
        tools_menu.add_command(label="Yedek Al", command=self.manual_backup)
        tools_menu.add_command(label="Yedekten Geri Yükle", command=self.show_restore_dialog)
        menubar.add_cascade(label="Araçlar", menu=tools_menu)

        settings_menu = tk.Menu(menubar, tearoff=0)
        settings_menu.add_command(label="API Key Ayarla", command=self.set_api_key)
        settings_menu.add_command(label="Sağlayıcı Değiştir", command=self.switch_ai_provider)
        settings_menu.add_command(label="Yüksek Kontrast", command=self.toggle_high_contrast)
        settings_menu.add_command(label="Tema: Açık/Koyu", command=self.toggle_theme)
        menubar.add_cascade(label="Ayarlar", menu=settings_menu)

        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="Kısayollar: F1 Dosya, F2 Öğren, F3 Analiz, F5 Tekrar, Ctrl+S Kaydet", command=lambda: None, state="disabled")
        menubar.add_cascade(label="Yardım", menu=help_menu)

        self.root.config(menu=menubar)


    def show_onboarding_if_needed(self):
        """İlk çalıştırmada adım adım kurulum rehberi gösterir."""
        flag_path = os.path.join(os.path.expanduser("~"), ".kelimeogren_onboarded")
        if os.path.exists(flag_path):
            return
        try:
            guide = tk.Toplevel(self.root)
            guide.title("Kurulum Sihirbazı")
            guide.configure(bg="#f8f9fa")
            guide.geometry("560x400")
            guide.transient(self.root)
            guide.grab_set()

            title = tk.Label(guide, text="Kelime Öğren - Kurulum Sihirbazı",
                             font=("Arial", 14, "bold"), bg="#f8f9fa", fg="#2c3e50")
            title.pack(pady=(15, 8))
            body = tk.Label(guide, text="", justify="left", bg="#f8f9fa",
                            font=("Arial", 10), wraplength=500)
            body.pack(padx=20, pady=10, anchor="w")

            steps = [
                ("Hoş geldiniz",
                 "Bu sihirbaz birkaç adımda uygulamayı kullanıma hazırlar.\n"
                 "İleri butonuyla devam edin."),
                ("API anahtarı",
                 "Yapay zeka özellikleri için Ayarlar menüsünden API anahtarınızı girin.\n"
                 "Anahtar yoksa bu adımı atlayabilirsiniz."),
                ("Kelime dosyası",
                 "Öğrenmeye başlamak için Dosya menüsünden bir kelime dosyası seçin.\n"
                 "Örnek: kelimeler.toml"),
                ("Tamamlandı",
                 "Kurulum tamamlandı. Kısayollar: F1 Dosya, F2 Öğren, F3 Analiz, F5 Tekrar, Ctrl+S Kaydet."),
            ]
            idx = {"i": 0}

            def render():
                t, msg = steps[idx["i"]]
                title.config(text=t)
                body.config(text=msg)
                back_btn.config(state="normal" if idx["i"] > 0 else "disabled")
                next_btn.config(text="Bitir" if idx["i"] == len(steps) - 1 else "İleri")

            def _close():
                tmp_path = flag_path + ".tmp"
                try:
                    with open(tmp_path, "w", encoding="utf-8") as f:
                        f.write("ok")
                        f.flush()
                        os.fsync(f.fileno())
                    os.replace(tmp_path, flag_path)
                except OSError as exc:
                    logger.warning("Onboarding marker yazılamadı: %s", exc)
                    try:
                        os.remove(tmp_path)
                    except OSError:
                        pass
                guide.destroy()

            guide.protocol("WM_DELETE_WINDOW", _close)

            def go_next():
                if idx["i"] < len(steps) - 1:
                    idx["i"] += 1
                    render()
                else:
                    _close()

            def go_back():
                if idx["i"] > 0:
                    idx["i"] -= 1
                    render()

            btn_row = tk.Frame(guide, bg="#f8f9fa")
            btn_row.pack(pady=15)
            back_btn = tk.Button(btn_row, text="Geri", command=go_back, width=10)
            back_btn.pack(side=tk.LEFT, padx=5)
            next_btn = tk.Button(btn_row, text="İleri", command=go_next,
                                 bg="#27ae60", fg="white", width=10)
            next_btn.pack(side=tk.LEFT, padx=5)
            tk.Button(btn_row, text="API Ayarları", command=self.set_api_key,
                      width=12).pack(side=tk.LEFT, padx=5)
            tk.Button(btn_row, text="Dosya Seç", command=self.load_file,
                      width=12).pack(side=tk.LEFT, padx=5)

            render()
        except tk.TclError:
            pass  # ignore intentionally

    _NEUTRAL_FG = {"#2c3e50", "#7f8c8d", "#95a5a6", "#555555", "black", "#000000"}
    _SEMANTIC_BG = {"#3498db", "#27ae60", "#e74c3c", "#f39c12", "#9b59b6", "#bdc3c7"}

    def _theme_colors(self):
        if getattr(self, "dark_mode", False):
            return "#1e1e1e", "#f0f0f0"
        return "#e8f4fd", "#2c3e50"

    def _theme_one(self, widget, bg, fg):
        """Tek bir widget'a tema renklerini uygular."""
        try:
            if isinstance(widget, (tk.Frame, tk.LabelFrame, tk.Canvas, tk.Toplevel)):
                widget.configure(bg=bg)
            elif isinstance(widget, tk.Label):
                widget.configure(bg=bg)
                if str(widget.cget("fg")).lower() in self._NEUTRAL_FG:
                    widget.configure(fg=fg)
            elif isinstance(widget, tk.Text):
                widget.configure(bg=bg, fg=fg, insertbackground=fg)
            elif isinstance(widget, tk.Button):
                if str(widget.cget("bg")).lower() not in self._SEMANTIC_BG:
                    widget.configure(bg=bg)
                if str(widget.cget("fg")).lower() in self._NEUTRAL_FG:
                    widget.configure(fg=fg)
            elif isinstance(widget, tk.Menu):
                self._theme_menu(widget, bg, fg)
            elif isinstance(widget, (tk.Entry, tk.Spinbox)):
                widget.configure(bg=bg, fg=fg, insertbackground=fg)
            elif isinstance(widget, tk.Listbox):
                widget.configure(bg=bg, fg=fg, selectbackground=fg, selectforeground=bg)
        except tk.TclError:
            pass  # ignore intentionally

    def apply_theme(self):
        """Ana pencere ve alt widget'lara açık/koyu temayı uygular."""
        bg, fg = self._theme_colors()
        self.root.configure(bg=bg)
        self._apply_ttk_style(bg, fg)

        def walk(widget):
            self._theme_one(widget, bg, fg)
            for child in widget.winfo_children():
                walk(child)

        for child in self.root.winfo_children():
            walk(child)

        # Menü çubuğunu temaya uygula (winfo_children içinde yer almaz)
        try:
            menu_name = self.root.cget("menu")
            if menu_name:
                self._theme_menu(self.root.nametowidget(menu_name), bg, fg)
        except tk.TclError:
            pass  # ignore intentionally

        if not getattr(self, "_theme_bound", False):
            self.root.bind_all("<Map>", self._on_widget_map, add="+")
            self._theme_bound = True

    def _theme_menu(self, menu, bg, fg):
        """tk.Menu widget'ına tema renklerini uygular."""
        try:
            menu.configure(
                bg=bg,
                fg=fg,
                activebackground=fg,
                activeforeground=bg,
            )
            # Alt menüler de tema alsın
            try:
                for child in menu.winfo_children():
                    if isinstance(child, tk.Menu):
                        self._theme_menu(child, bg, fg)
            except tk.TclError:
                pass  # ignore intentionally
        except tk.TclError:
            pass  # ignore intentionally

    def _apply_ttk_style(self, bg, fg):
        """ttk widget'larına açık/koyu tema uygular."""
        try:
            style = ttk.Style()
            for style_name, options in {
                "TFrame": {"background": bg},
                "TLabel": {"background": bg, "foreground": fg},
                "TButton": {"background": bg, "foreground": fg},
                "TEntry": {"fieldbackground": bg, "foreground": fg, "insertcolor": fg},
                "TCombobox": {"fieldbackground": bg, "foreground": fg, "arrowcolor": fg},
                "TScrollbar": {"background": bg, "troughcolor": bg, "arrowcolor": fg},
            }.items():
                style.configure(style_name, **options)
            style.map(
                "TCombobox",
                fieldbackground=[("readonly", bg)],
                foreground=[("readonly", fg)],
            )
        except tk.TclError:
            pass  # ignore intentionally

    def _on_widget_map(self, event):
        """Sonradan oluşturulan widget ve diyalogları temaya uygula."""
        bg, fg = self._theme_colors()
        widget = event.widget
        self._theme_one(widget, bg, fg)
        if isinstance(widget, tk.Toplevel):
            try:
                menu_name = widget.cget("menu")
                if menu_name:
                    self._theme_menu(widget.nametowidget(menu_name), bg, fg)
            except tk.TclError:
                pass  # ignore intentionally

    def toggle_theme(self):
        """Açık/koyu tema geçişi."""
        self.dark_mode = not getattr(self, "dark_mode", False)
        self.apply_theme()
        self.save_ui_settings()

    def toggle_high_contrast(self):
        """Yüksek kontrast modunu aç/kapat (ana pencere)."""
        enabled = not getattr(self, "high_contrast", False)
        self.high_contrast = enabled
        if enabled:
            bg = "#000000"
        else:
            bg = "#e8f4fd"
        self.root.configure(bg=bg)
        if hasattr(self, "scrollable_frame"):
            self.scrollable_frame.configure(bg=bg)
        try:
            with open(os.path.join(os.path.expanduser("~"), ".kelimeogren_contrast"), "w", encoding="utf-8") as f:
                f.write("1" if enabled else "0")
        except OSError:
            pass

    def show_debug(self):
        if not self.entries:
            messagebox.showinfo("Debug", "Henüz dosya yüklenmedi!")
            return
        
        debug_window = tk.Toplevel(self.root)
        debug_window.title("Debug: Dosya İçeriği")
        fit_window_to_screen(debug_window, 800, 600)
        
        text_widget = scrolledtext.ScrolledText(debug_window, wrap="word", font=("Arial", 10))
        text_widget.pack(fill="both", expand=True, padx=10, pady=10)
        
        debug_info = f"Toplam {len(self.entries)} kelime yüklendi:\n\n"
        for i, entry in enumerate(self.entries[:50], 1):  # İlk 50 kelime
            debug_info += f"{i}. {entry.english} = {entry.turkish}\n"
            debug_info += f"   Cümle: {entry.sentence}\n"
            if hasattr(entry, 'turkish_sentence') and entry.turkish_sentence:
                debug_info += f"   Türkçe: {entry.turkish_sentence}\n"
            debug_info += "\n"
        
        if len(self.entries) > 50:
            debug_info += f"... ve {len(self.entries) - 50} kelime daha\n"
        
        text_widget.insert("1.0", debug_info)
        text_widget.config(state="disabled")

