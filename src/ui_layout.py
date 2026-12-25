"""Kelime Öğren - ana pencere yerleşimi ve kısayollar (mixin)."""

import tkinter as tk
from tkinter import messagebox, scrolledtext, ttk

from .common import _make_scoped_scroll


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
        scrollable_frame = tk.Frame(canvas, bg="#e8f4fd")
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
        # ✅ YENİ: Hızlı Erişim Butonları
        self.create_quick_access_buttons(scrollable_frame)
        api_frame = tk.Frame(scrollable_frame, bg="#e8f4fd")
        api_frame.pack(pady=10)
        
        # ✅ GELİŞTİRİLDİ: Model bilgisi de gösteriliyor
        provider_key = self.data_loader.ai_assistant.client_preference.lower()
        if provider_key == "ollama":
            provider_display = "Ollama Cloud"
        elif provider_key == "cohere":
            provider_display = "Cohere"
        elif provider_key == "groq":
            provider_display = "Groq"
        elif provider_key == "nim":
            provider_display = "NVIDIA NIM"
        else:
            provider_display = "Bilinmeyen"
        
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
        
        self.root.after(100, self.auto_load_last_file)


    def create_quick_access_buttons(self, parent_frame):
        quick_frame = tk.LabelFrame(parent_frame, text="Hızlı Erişim", 
                               font=("Arial", 12, "bold"), bg="#e8f4fd")
        quick_frame.pack(pady=10, padx=30, fill="x")
        
        # 1. Satır
        btn_frame1 = tk.Frame(quick_frame, bg="#e8f4fd")
        btn_frame1.pack(pady=5)
        buttons1 = [
            ("📚 Son Dosya", self.load_last_file, "#3498db"),
            ("🔄 Tekrar Testi", self.quick_review, "#9b59b6"),
            ("📊 İstatistik", self.show_stats, "#27ae60"),
            ("⚡ Hızlı Analiz", self.quick_analysis, "#e67e22")
        ]
        for text, command, color in buttons1:
            tk.Button(btn_frame1, text=text, command=command,
                     font=("Arial", 10), bg=color, fg="white", 
                     width=12, height=1).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame1, text="🔊 Sesli Okuma", command=self.speak_first_entry,
                 font=("Arial", 10), bg="#8e44ad", fg="white", width=12, height=1).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame1, text="🎯 ML Kişiselleştirme", command=self.show_personalization,
                 font=("Arial", 10), bg="#16a085", fg="white", width=18, height=1).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame1, text="🔀 Çevrimdışı Çeviri", command=self.open_offline_translation,
                 font=("Arial", 10), bg="#2c3e50", fg="white", width=20, height=1).pack(side=tk.LEFT, padx=5)

        # 2. Satır
        btn_frame2 = tk.Frame(quick_frame, bg="#e8f4fd")
        btn_frame2.pack(pady=5)
        tk.Button(btn_frame2, text="🔧 Bakım Modu", command=self.show_maintenance_mode,
                 font=("Arial", 10), bg="#e67e22", fg="white", width=12, height=1).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame2, text="⚙️ Dev Mod", command=self.show_dev_mode,
                 font=("Arial", 10), bg="#34495e", fg="white", width=12, height=1).pack(side=tk.LEFT, padx=5)
        self.dict_button = tk.Button(btn_frame2, text="📖 Yerel Sözlük Oluştur",
                                    command=self.open_dictionary_generator, font=("Arial", 10),
                                    bg="#8e44ad", fg="white", width=18, height=1, state="disabled")
        self.dict_button.pack(side=tk.LEFT, padx=5)
        self.ai_features_button = tk.Button(btn_frame2, text="🤖 AI Özellikleri",
                                           command=self.open_ai_features, font=("Arial", 10),
                                           bg="#8e44ad", fg="white", width=18, height=1, state="disabled")
        self.ai_features_button.pack(side=tk.LEFT, padx=5)

        # 3. Satır
        btn_frame3 = tk.Frame(quick_frame, bg="#e8f4fd")
        btn_frame3.pack(pady=5)
        tk.Button(btn_frame3, text="📝 Paragraf Bağlam", command=self.open_paragraph_analysis,
                 font=("Arial", 10), bg="#16a085", fg="white", width=20, height=1).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame3, text="📜 Analiz Geçmişi", command=self.open_analysis_history,
                 font=("Arial", 10), bg="#2980b9", fg="white", width=18, height=1).pack(side=tk.LEFT, padx=5)

        # 4. Satır - Yedekleme
        btn_frame4 = tk.Frame(quick_frame, bg="#e8f4fd")
        btn_frame4.pack(pady=5)
        tk.Button(btn_frame4, text="💾 Yedek Al", command=self.manual_backup,
                 font=("Arial", 10), bg="#27ae60", fg="white", width=14, height=1).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame4, text="♻️ Yedekten Geri Yükle", command=self.show_restore_dialog,
                 font=("Arial", 10), bg="#2980b9", fg="white", width=22, height=1).pack(side=tk.LEFT, padx=5)


    def show_debug(self):
        if not self.entries:
            messagebox.showinfo("Debug", "Henüz dosya yüklenmedi!")
            return
        
        debug_window = tk.Toplevel(self.root)
        debug_window.title("Debug: Dosya İçeriği")
        debug_window.geometry("800x600")
        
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

