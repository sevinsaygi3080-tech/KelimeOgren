"""Kelime Öğren - Tkinter arayüzü ve ana uygulama."""

import os
import re
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk

from .advanced_features import AdvancedFeaturesWindow, build_paragraph_context_ui
from .common import _make_scoped_scroll, logger
from .backup_manager import BackupManager
from .learning_stats import LearningStats
from .data_loader import WordDataLoader
from .dictionary import DictionaryGenerator
from .explanation_viewer import WordExplanationViewer
from .table_viewer import EnhancedTableViewer
from .flashcards import DifficultySelection
from .tts import TTSManager
from .logic import build_personalization_report, first_entry_text, has_ai_client
from .ui_backup import UiBackupMixin
from .ui_file_loading import UiFileLoadingMixin
from .ui_maintenance import UiMaintenanceMixin
from .ui_offline import UiOfflineMixin
from .ui_provider_settings import UiProviderSettingsMixin

# Geliştirici kontrolleri src/ altındaki tüm Python dosyalarını tarar.
_DEV_SCAN_DIR = os.path.dirname(os.path.abspath(__file__))
_OPEN_CALL_RE = re.compile(r'(?<![\w.])open\(')


def _dev_scan_files():
    """src/*.py dosyalarının tam yollarını döndürür."""
    return sorted(
        os.path.join(_DEV_SCAN_DIR, name)
        for name in os.listdir(_DEV_SCAN_DIR)
        if name.endswith(".py")
    )


def _dev_read_source():
    """src/*.py içeriklerini dosya adı başlıklarıyla birleştirir."""
    parts = []
    for path in _dev_scan_files():
        try:
            with open(path, 'r', encoding='utf-8') as f:
                parts.append(f"# {os.path.basename(path)}\n{f.read()}")
        except OSError as exc:
            parts.append(f"# {os.path.basename(path)} okunamadı: {exc}\n")
    return "\n".join(parts)


def _dev_read_lines():
    """src/*.py satırlarını (dosya adı, satır no, satır) olarak döndürür."""
    rows = []
    for path in _dev_scan_files():
        name = os.path.basename(path)
        try:
            with open(path, 'r', encoding='utf-8') as f:
                for i, line in enumerate(f, 1):
                    rows.append((name, i, line))
        except OSError:
            continue
    return rows


class MainApp(
    UiBackupMixin,
    UiMaintenanceMixin,
    UiProviderSettingsMixin,
    UiOfflineMixin,
    UiFileLoadingMixin,
):
    def __init__(self):
        self.root = tk.Tk()

        # Tkinter callback istisnaları varsayılan olarak sadece stderr'e yazılır.
        # Bunları da app.log'a kaydet ki pencerede görünen hatalar log'da bulunabilsin.
        def _tk_callback_exception(exc_type, exc_value, exc_tb):
            logger.error(
                "Tkinter callback istisnası: %s",
                exc_value,
                exc_info=(exc_type, exc_value, exc_tb),
            )

        self.root.report_callback_exception = _tk_callback_exception

        self.root.title("Kelime Öğrenme Uygulaması")
        # Açılışta pencere tam boyutta (maximize) açılsın; küçük pencerede bazı öğeler görünmüyor.
        try:
            self.root.state("zoomed")
        except tk.TclError:
            sw = self.root.winfo_screenwidth()
            sh = self.root.winfo_screenheight()
            self.root.geometry(f"{sw}x{sh}+0+0")
        self.root.configure(bg="#e8f4fd")
        self.data_loader = WordDataLoader()
        self.entries = []
        self._offline_translator = None
        self._offline_translation_window = None
        self._offline_translator_lock = threading.Lock()
        self.explanation_viewer = WordExplanationViewer(self.root, data_loader=self.data_loader)
        self.explanation_viewer.set_ai_assistant(self.data_loader.ai_assistant)
        self.last_file_path = self.load_last_file_path()
        # ✅ YENİ: Öğrenme İstatistikleri
        # STATS-FIX: Dosya bazlı istatistik takibi - son dosya varsa kullan
        self.learning_stats = LearningStats(current_toml_file=None)  # Başlangıçta None, set_current_toml_file ile ayarla
        self.root.learning_stats = self.learning_stats  # Assign to root for cross-session access
        self.backup_manager = BackupManager()
        # STATS-FIX: Başlangıçta doğru istatistik dosyasını yükle
        if self.last_file_path:
            self.learning_stats.set_current_toml_file(self.last_file_path)
        self.create_main_interface()
        self.setup_keyboard_shortcuts()  # ✅ YENİ: Kısayol tuşları
        self.setup_auto_backup()  # ✅ YENİ: Otomatik yedekleme

    def _is_valid_kelime_toml_format(self, file_path: str) -> bool:
        """
        Dosya kelimeler.toml formatında mı kontrol et.

        kelimeler.toml formatı:
        - [s_...] section başlığı
        - original_sentence alanı
        - [meta] section opsiyonel (ilk section olabilir)
        """
        try:
            # WordDataLoader'ın _load_toml_safe metodunu kullan
            data = self.data_loader._load_toml_safe(file_path)
            if data is None:
                return False

            # Boş dosya geçersiz
            if not data:
                return False

            # İlk section başlığını kontrol et
            first_key = list(data.keys())[0]

            # Eğer ilk section [meta] ise, ikinci section'ı kontrol et
            if first_key == 'meta':
                if len(data) < 2:
                    return False
                # İkinci section'ı al
                second_key = list(data.keys())[1]
                check_key = second_key
            else:
                check_key = first_key

            # kelimeler.toml formatı: [s_...] ile başlar
            if check_key.startswith('s_'):
                # original_sentence alanı var mı kontrol et
                if 'original_sentence' in data[check_key]:
                    return True
            elif check_key.startswith('KELIME_'):
                # AI açıklama formatını reddet
                return False

            # Diğer formatları reddet
            return False

        except Exception as e:
            logger.warning(f"Dosya format kontrol hatası: {e}")
            return False

    def setup_keyboard_shortcuts(self):
        """Klavye kısayolları"""
        self.root.bind('<F1>', lambda e: self.load_file())
        self.root.bind('<F2>', lambda e: self.start_study() if self.entries else None)
        self.root.bind('<F3>', lambda e: self.open_sentence_analysis())
        self.root.bind('<F5>', lambda e: self.quick_review() if self.entries else None)
        self.root.bind('<Control-s>', lambda e: self.save_current_session())
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

    def on_closing(self):
        """Uygulama kapanırken"""
        if hasattr(self, 'backup_timer') and self.backup_timer:
            try:
                self.root.after_cancel(self.backup_timer)
            except tk.TclError:
                pass
            self.backup_timer = None
        try:
            self.auto_backup(reschedule=False)
        except Exception as e:
            logger.error(f"Otomatik yedekleme hatası (shutdown): {e}")
        self.root.destroy()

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
 

    def load_last_file(self):
        """Son kullanılan dosyayı yükle"""
        if self.last_file_path and os.path.exists(self.last_file_path):
            self.load_specific_file(self.last_file_path)
        else:
            messagebox.showinfo("Bilgi", "Son kullanılan dosya bulunamadı. Lütfen manuel olarak dosya seçin.")
            self.load_file()

    def quick_review(self):
        """Tüm kelimelerden CEFR seviyesine göre filtreleme ile hızlı tekrar"""
        if not self.entries:
            messagebox.showwarning("Uyarı", "Önce kelimeler yükleyin!")
            return
        # Tüm kelimeleri kullan (sadece son 20 değil)
        self.root.withdraw()
        DifficultySelection(self.root, self.entries, explanation_viewer=self.explanation_viewer, data_loader=self.data_loader)

    def show_stats(self):
        """Detaylı istatistikleri göster"""
        stats_window = tk.Toplevel(self.root)
        stats_window.title("Öğrenme İstatistikleri")
        stats_window.geometry("500x400")
        tk.Label(stats_window, text="📊 Detaylı Öğrenme İstatistikleri", 
                font=("Arial", 16, "bold")).pack(pady=20)
        stats_text = self.learning_stats.get_stats_summary()
        tk.Label(stats_window, text=stats_text, 
                font=("Arial", 12)).pack(pady=10)
        weak_words = self.learning_stats.get_weak_words()
        if weak_words:
            weak_text = f"Zorlandığınız Kelimeler ({len(weak_words)}):\n" + "\n".join([f"• {word}" for word in weak_words])
            text_widget = scrolledtext.ScrolledText(stats_window, height=12, width=50)
            text_widget.pack(pady=10, padx=20, fill="both", expand=True)
            text_widget.insert("1.0", weak_text)
            text_widget.config(state="disabled")
        tk.Button(stats_window, text="Kapat", command=stats_window.destroy,
                 font=("Arial", 11), bg="#e74c3c", fg="white").pack(pady=10)


    def show_dev_mode(self):
        w = tk.Toplevel(self.root)
        w.title("Dev Mod - Kod Analizi")
        w.geometry("1200x800")
        w.configure(bg="#2c3e50")
        
        # Başlık
        tk.Label(w, text="⚙️ Dev Mod - Kod Analizi Paneli", font=("Arial", 18, "bold"), 
                bg="#2c3e50", fg="#ecf0f1").pack(pady=15)
        
        # Ana container
        main_frame = tk.Frame(w, bg="#2c3e50")
        main_frame.pack(fill="both", expand=True, padx=20, pady=10)
        
        # Sol panel - Test butonları
        left_panel = tk.Frame(main_frame, bg="#34495e", width=350)
        left_panel.pack(side=tk.LEFT, fill="y", padx=5, pady=5)
        left_panel.pack_propagate(False)
        
        tk.Label(left_panel, text="🔍 Kod Analizi Testleri", font=("Arial", 12, "bold"), 
                bg="#34495e", fg="#ecf0f1").pack(pady=10)
        
        # Test butonları
        tests = [
            ("API Key Kontrolü", self._check_api_keys, "#e74c3c"),
            ("CacheManager Lock Kontrolü", self._check_cache_locks, "#e67e22"),
            ("Generic Exception Sayısı", self._count_generic_exceptions, "#f39c12"),
            ("Cohere Rate Limit Kontrolü", self._check_cohere_rate_limit, "#d35400"),
            ("Type Hint Coverage", self._check_type_hints, "#9b59b6"),
            ("Background Thread UI Kontrolü", self._check_thread_ui, "#3498db"),
            ("Encoding Kontrolü", self._check_encoding, "#1abc9c"),
            ("Tüm Testleri Çalıştır", self._run_all_tests, "#27ae60"),
        ]
        
        for text, command, color in tests:
            btn = tk.Button(left_panel, text=text, command=lambda c=command: c(w), 
                          font=("Arial", 10), bg=color, fg="white", 
                          width=30, height=2)
            btn.pack(pady=5, padx=10)
        
        # Sağ panel - Sonuçlar
        right_panel = tk.Frame(main_frame, bg="#ecf0f1")
        right_panel.pack(side=tk.RIGHT, fill="both", expand=True, padx=5, pady=5)
        
        tk.Label(right_panel, text="📊 Analiz Sonuçları", font=("Arial", 12, "bold"), 
                bg="#ecf0f1", fg="#2c3e50").pack(pady=10)
        
        # Sonuç text alanı
        result_text = tk.Text(right_panel, font=("Consolas", 10), bg="white", 
                             wrap=tk.WORD, padx=10, pady=10)
        result_text.pack(fill="both", expand=True, padx=10, pady=10)
        
        # Renk tag'leri tanımla
        result_text.tag_config("header", foreground="#2c3e50", font=("Consolas", 11, "bold"))
        result_text.tag_config("error", foreground="#e74c3c")
        result_text.tag_config("warning", foreground="#f39c12")
        result_text.tag_config("success", foreground="#27ae60")
        result_text.tag_config("info", foreground="#3498db")
        
        # Scrollbar
        scrollbar = tk.Scrollbar(result_text)
        scrollbar.pack(side=tk.RIGHT, fill="y")
        result_text.config(yscrollcommand=scrollbar.set)
        scrollbar.config(command=result_text.yview)
        
        # Kapat butonu
        tk.Button(w, text="Kapat", command=w.destroy, bg="#e74c3c", fg="white",
                 font=("Arial", 11), width=15).pack(pady=15)
        
        # Text widget'ı global olarak sakla
        w.result_text = result_text
    
    def _append_result(self, window, text, color="black"):
        """Sonuç text alanına yazı ekle"""
        if hasattr(window, 'result_text'):
            window.result_text.insert(tk.END, text + "\n", color)
            window.result_text.see(tk.END)
            window.result_text.update()
    
    def _check_api_keys(self, window):
        """API key hard-coded kontrolü"""
        self._append_result(window, "=" * 60, "header")
        self._append_result(window, "🔍 API KEY KONTROLÜ", "header")
        self._append_result(window, "=" * 60, "header")
        
        try:
            content = _dev_read_source()
            
            # Potansiyel API key pattern'leri
            patterns = [
                r'gsk_[a-zA-Z0-9]{32,}',  # Groq
                r'co-[a-zA-Z0-9]{32,}',   # Cohere
                r'sk-[a-zA-Z0-9]{32,}',   # OpenAI
                r'Bearer\s+[a-zA-Z0-9]{32,}',
            ]
            
            found = []
            for pattern in patterns:
                matches = re.findall(pattern, content)
                if matches:
                    found.extend(matches)
            
            if found:
                self._append_result(window, f"❌ {len(found)} adet potansiyel API key bulundu:", "error")
                for key in found:
                    masked = key[:8] + "*" * (len(key) - 12) + key[-4:] if len(key) > 12 else "***"
                    self._append_result(window, f"   - {masked}", "error")
                self._append_result(window, "\n⚠️ ÇÖZÜM: API key'leri environment variable'a taşıyın", "warning")
            else:
                self._append_result(window, "✅ Hard-coded API key bulunamadı", "success")
                
        except Exception as e:
            self._append_result(window, f"❌ Hata: {e}", "error")
    
    def _check_cache_locks(self, window):
        """CacheManager lock kullanımı kontrolü"""
        self._append_result(window, "\n" + "=" * 60, "header")
        self._append_result(window, "🔍 CACHEMANAGER LOCK KONTROLÜ", "header")
        self._append_result(window, "=" * 60, "header")
        
        try:
            # CacheManager sınıfını bul
            in_cache_manager = False
            in_lock_block = False
            lock_usage = []
            cache_access_unsafe = []
            
            for name, i, line in _dev_read_lines():
                if 'class CacheManager' in line:
                    in_cache_manager = True
                elif in_cache_manager and line.strip().startswith('class '):
                    in_cache_manager = False
                    in_lock_block = False
                
                if in_cache_manager:
                    # Lock bloğu başlangıcı/sonu
                    if 'with self._lock' in line:
                        in_lock_block = True
                        lock_usage.append((name, i, line.strip()))
                    elif in_lock_block and line.strip() == '':
                        continue
                    elif in_lock_block and (line.strip().startswith('def ') or line.strip().startswith('return')):
                        in_lock_block = False
                    
                    # Cache erişimi kontrolü
                    if 'self.cache[' in line and 'save_cache' not in line:
                        if in_lock_block:
                            # Lock içinde - güvenli
                            pass
                        else:
                            # Lock dışı - güvensiz
                            cache_access_unsafe.append((name, i, line.strip()))
            
            if lock_usage:
                self._append_result(window, f"✅ Lock kullanımı: {len(lock_usage)} yerde", "success")
                for name, line_num, line in lock_usage[:5]:
                    self._append_result(window, f"   {name}:{line_num}: {line[:60]}...", "info")
            else:
                self._append_result(window, "❌ Lock kullanımı bulunamadı!", "error")
            
            if cache_access_unsafe:
                self._append_result(window, f"\n❌ Lock dışı cache erişimi: {len(cache_access_unsafe)} yerde", "error")
                for name, line_num, line in cache_access_unsafe[:5]:
                    self._append_result(window, f"   {name}:{line_num}: {line[:60]}...", "error")
                self._append_result(window, "\n⚠️ ÇÖZÜM: Bu erişimleri lock bloğu içine alın", "warning")
            else:
                self._append_result(window, "\n✅ Tüm cache erişimleri lock korumalı", "success")
                
        except Exception as e:
            self._append_result(window, f"❌ Hata: {e}", "error")
    
    def _count_generic_exceptions(self, window):
        """Generic exception sayısı"""
        self._append_result(window, "\n" + "=" * 60, "header")
        self._append_result(window, "🔍 GENERIC EXCEPTION SAYISI", "header")
        self._append_result(window, "=" * 60, "header")
        
        try:
            content = _dev_read_source()
            
            count = content.count('except Exception')
            self._append_result(window, f"Toplam 'except Exception' kullanımı: {count}", "info")
            
            if count > 50:
                self._append_result(window, f"❌ Yüksek sayıda generic exception ({count})", "error")
                self._append_result(window, "\n⚠️ ÇÖZÜM: Spesifik exceptionlar kullanın:", "warning")
                self._append_result(window, "   - tomllib.TOMLDecodeError", "info")
                self._append_result(window, "   - requests.exceptions.HTTPError", "info")
                self._append_result(window, "   - tk.TclError", "info")
                self._append_result(window, "   - OSError, ValueError vb.", "info")
            elif count > 20:
                self._append_result(window, f"⚠️ Orta seviye generic exception ({count})", "warning")
            else:
                self._append_result(window, f"✅ İyi seviye ({count})", "success")
                
        except Exception as e:
            self._append_result(window, f"❌ Hata: {e}", "error")
    
    def _check_cohere_rate_limit(self, window):
        """Cohere rate limit kontrolü"""
        self._append_result(window, "\n" + "=" * 60, "header")
        self._append_result(window, "🔍 COHERE RATE LIMIT KONTROLÜ", "header")
        self._append_result(window, "=" * 60, "header")
        
        try:
            content = _dev_read_source()
            
            # Rate limit error yakalama kontrolü
            has_too_many = 'TooManyRequestsError' in content or 'RateLimitError' in content
            has_retry = '@retry' in content or 'retry_if_exception_type' in content
            
            if has_too_many:
                self._append_result(window, "✅ Rate limit error yakalama mevcut", "success")
            else:
                self._append_result(window, "❌ Rate limit error (429) yakalama eksik", "error")
            
            if has_retry:
                self._append_result(window, "✅ Retry mekanizması mevcut", "success")
            else:
                self._append_result(window, "⚠️ Retry mekanizması kontrol edilmeli", "warning")
            
            if not has_too_many:
                self._append_result(window, "\n⚠️ ÇÖZÜM: Cohere.TooManyRequestsError'i retry listesine ekleyin", "warning")
                
        except Exception as e:
            self._append_result(window, f"❌ Hata: {e}", "error")
    
    def _check_type_hints(self, window):
        """Type hint coverage"""
        self._append_result(window, "\n" + "=" * 60, "header")
        self._append_result(window, "🔍 TYPE HINT COVERAGE", "header")
        self._append_result(window, "=" * 60, "header")
        
        try:
            content = _dev_read_source()
            
            def_count = content.count('def ')
            hint_count = content.count('-> ')
            
            coverage = (hint_count / def_count * 100) if def_count > 0 else 0
            
            self._append_result(window, f"Toplam fonksiyon: {def_count}", "info")
            self._append_result(window, f"Type hint'li: {hint_count}", "info")
            self._append_result(window, f"Coverage: %{coverage:.1f}", "info")
            
            if coverage < 20:
                self._append_result(window, f"❌ Düşük type hint coverage (%{coverage:.1f})", "error")
                self._append_result(window, "\n⚠️ ÇÖZÜM: Kritik sınıflara type hint ekleyin:", "warning")
                self._append_result(window, "   - AIAssistant metodları", "info")
                self._append_result(window, "   - WordDataLoader metodları", "info")
                self._append_result(window, "   - CacheManager metodları", "info")
            elif coverage < 50:
                self._append_result(window, f"⚠️ Orta seviye coverage (%{coverage:.1f})", "warning")
            else:
                self._append_result(window, f"✅ İyi coverage (%{coverage:.1f})", "success")
                
        except Exception as e:
            self._append_result(window, f"❌ Hata: {e}", "error")
    
    def _check_thread_ui(self, window):
        """Background thread UI kontrolü"""
        self._append_result(window, "\n" + "=" * 60, "header")
        self._append_result(window, "🔍 BACKGROUND THREAD UI KONTROLÜ", "header")
        self._append_result(window, "=" * 60, "header")
        
        try:
            daemon_threads = []
            after_calls = []
            
            for name, i, line in _dev_read_lines():
                if 'daemon=True' in line:
                    daemon_threads.append((name, i, line.strip()))
                if '.after(0' in line or '.after(' in line:
                    after_calls.append((name, i, line.strip()))
            
            self._append_result(window, f"Daemon thread sayısı: {len(daemon_threads)}", "info")
            self._append_result(window, f".after() çağrısı sayısı: {len(after_calls)}", "info")
            
            if len(daemon_threads) > 0:
                self._append_result(window, "\nDaemon thread'ler:", "info")
                for name, line_num, line in daemon_threads[:5]:
                    self._append_result(window, f"   {name}:{line_num}: {line[:60]}...", "info")
            
            if len(after_calls) >= len(daemon_threads):
                self._append_result(window, "\n✅ Thread'ler UI güncellemesi için .after() kullanıyor", "success")
            else:
                self._append_result(window, f"\n⚠️ Bazı thread'ler .after() kullanmıyor olabilir", "warning")
                self._append_result(window, "⚠️ ÇÖZÜM: Tüm background thread'lerde .after(0, callback) kullanın", "warning")
                
        except Exception as e:
            self._append_result(window, f"❌ Hata: {e}", "error")
    
    def _check_encoding(self, window):
        """Encoding kontrolü"""
        self._append_result(window, "\n" + "=" * 60, "header")
        self._append_result(window, "🔍 ENCODING KONTROLÜ", "header")
        self._append_result(window, "=" * 60, "header")
        
        try:
            no_encoding = []
            for name, i, line in _dev_read_lines():
                # open() çağrılarını kontrol et (binary mod hariç)
                if not _OPEN_CALL_RE.search(line) or 'encoding' in line:
                    continue
                # Binary mod kontrolü
                if "'rb'" in line or '"rb"' in line or "'wb'" in line or '"wb"' in line:
                    continue
                # Yorum satırı kontrolü
                if line.strip().startswith('#'):
                    continue
                no_encoding.append((name, i, line.strip()))
            
            if no_encoding:
                self._append_result(window, f"❌ {len(no_encoding)} adet encoding'siz open() bulundu", "error")
                for name, line_num, line in no_encoding[:5]:
                    self._append_result(window, f"   {name}:{line_num}: {line[:60]}...", "error")
                self._append_result(window, "\n⚠️ ÇÖZÜM: Tüm open() çağrılarına encoding='utf-8' ekleyin", "warning")
            else:
                self._append_result(window, "✅ Tüm open() çağrılarında encoding belirtilmiş", "success")
                
        except Exception as e:
            self._append_result(window, f"❌ Hata: {e}", "error")
    
    def _run_all_tests(self, window):
        """Tüm testleri çalıştır"""
        self._append_result(window, "\n" + "=" * 60, "header")
        self._append_result(window, "🚀 TÜM TESTLER ÇALIŞTIRILIYOR...", "header")
        self._append_result(window, "=" * 60, "header")
        
        tests = [
            self._check_api_keys,
            self._check_cache_locks,
            self._count_generic_exceptions,
            self._check_cohere_rate_limit,
            self._check_type_hints,
            self._check_thread_ui,
            self._check_encoding,
        ]
        
        for test in tests:
            test(window)
            self._append_result(window, "\n")
        
        self._append_result(window, "=" * 60, "header")
        self._append_result(window, "✅ TÜM TESTLER TAMAMLANDI", "header")
        self._append_result(window, "=" * 60, "header")

    def show_personalization(self):
        """Mevcut öğrenme istatistiklerinden kelime başarı oranlarıyla sıralama gösterir."""
        if not self.entries:
            messagebox.showwarning("Uyarı", "Önce bir dosya yükleyin.")
            return
        stats = getattr(getattr(self, "learning_stats", None), "stats", None) or {}
        report = build_personalization_report(self.entries, stats)
        messagebox.showinfo("ML Kişiselleştirme", report)

    def speak_first_entry(self):
        """İlk yüklenen kelimenin anlamını sistem TTS ile okur."""
        if not self.entries:
            messagebox.showwarning("Uyarı", "Önce bir dosya yükleyin.")
            return
        text = first_entry_text(self.entries)
        if not text:
            return
        tts = TTSManager()
        if not tts.speak(text):
            messagebox.showwarning(
                "Uyarı",
                "Sesli okuma için sistem TTS komutu bulunamadı (espeak veya say gerekir).",
            )

    def start_study(self):
        if not self.entries:
            messagebox.showwarning("Uyarı", "Önce bir dosya yükleyin!")
            return
        self.root.withdraw()
        DifficultySelection(self.root, self.entries, explanation_viewer=self.explanation_viewer, data_loader=self.data_loader)


    def open_dictionary_generator(self):
        if not self.entries:
            messagebox.showwarning("Uyarı", "Önce bir dosya yükleyin!")
            return
        DictionaryGenerator(self.root, self.data_loader).show_dictionary_window()


    def _has_ai_client(self) -> bool:
        """En az bir AI sağlayıcısı hazır mı?"""
        ai = getattr(self.data_loader, "ai_assistant", None)
        return has_ai_client(ai)

    def open_ai_features(self):
        if not self.entries:
            messagebox.showwarning("Uyarı", "Önce bir dosya yükleyin!")
            return
        
        if not self._has_ai_client():
            messagebox.showwarning("Uyarı", "AI özellikleri için API key ayarlayın!")
            return
        
        current_words = [entry.english for entry in self.entries if hasattr(entry, 'english')]
        AdvancedFeaturesWindow(self.root, self.data_loader.ai_assistant, current_words)

    def open_paragraph_analysis(self):
        """Paragraf bağlam analizi penceresi - dosya yüklemeden çalışır."""
        if not self._has_ai_client():
            messagebox.showwarning("Uyarı", "Paragraf analizi için API key ayarlayın!")
            return

        paragraph_window = tk.Toplevel(self.root)
        paragraph_window.title("Paragraf Bağlam Analizi")
        paragraph_window.geometry("760x700")
        paragraph_window.configure(bg="#f8f9fa")
        build_paragraph_context_ui(
            paragraph_window, self.data_loader.ai_assistant, paragraph_window
        )

    def quick_analysis(self):
        """Hızlı analiz - Cümle analizi penceresini aç"""
        self.open_sentence_analysis()

    def open_analysis_history(self):
        """Kayıtlı cümle analizlerinin listesi ve detay ekranı."""
        window = tk.Toplevel(self.root)
        window.title("📜 Cümle Analizi Geçmişi")
        window.geometry("920x640")
        window.configure(bg="#f8f9fa")

        main_frame = tk.Frame(window, bg="#f8f9fa", padx=15, pady=15)
        main_frame.pack(fill="both", expand=True)

        tk.Label(
            main_frame,
            text="📜 Cümle Analizi Geçmişi",
            font=("Arial", 15, "bold"), bg="#f8f9fa", fg="#2c3e50",
        ).pack(anchor="w")
        info_label = tk.Label(
            main_frame, text="", font=("Arial", 10), bg="#f8f9fa", fg="#7f8c8d",
        )
        info_label.pack(anchor="w", pady=(2, 10))

        content_frame = tk.Frame(main_frame, bg="#f8f9fa")
        content_frame.pack(fill="both", expand=True)

        list_frame = tk.Frame(content_frame, bg="#f8f9fa")
        list_frame.pack(side=tk.LEFT, fill="both", expand=False)
        list_scroll = ttk.Scrollbar(list_frame, orient="vertical")
        analysis_list = tk.Listbox(
            list_frame, width=46, font=("Arial", 10),
            yscrollcommand=list_scroll.set, selectmode=tk.SINGLE, exportselection=False,
        )
        list_scroll.config(command=analysis_list.yview)
        list_scroll.pack(side=tk.RIGHT, fill="y")
        analysis_list.pack(side=tk.LEFT, fill="both", expand=True)

        detail_frame = tk.Frame(content_frame, bg="#f8f9fa")
        detail_frame.pack(side=tk.LEFT, fill="both", expand=True, padx=(12, 0))
        detail_text = scrolledtext.ScrolledText(detail_frame, font=("Arial", 11), wrap="word")
        detail_text.pack(fill="both", expand=True)
        detail_text.insert("1.0", "Soldan bir analiz seçin.")
        detail_text.config(state="disabled")

        state = {"items": []}

        def show_details(index):
            items = state["items"]
            if not (0 <= index < len(items)):
                return
            detail_text.config(state="normal")
            detail_text.delete("1.0", tk.END)
            detail_text.insert("1.0", self.data_loader.format_saved_analysis(items[index]))
            detail_text.config(state="disabled")

        def refresh(select_sentence=None):
            get_all = getattr(self.data_loader, "list_saved_sentence_analyses", None)
            items = get_all() if callable(get_all) else []
            state["items"] = items
            analysis_list.delete(0, tk.END)
            for item in items:
                sentence = " ".join(str(item.get("sentence", "")).split())
                if len(sentence) > 55:
                    sentence = sentence[:55] + "…"
                date = item.get("timestamp") or "tarih yok"
                analysis_list.insert(tk.END, f"{sentence}  —  {date}")
            if items:
                info_label.config(text=f"{len(items)} kayıtlı analiz — birine tıklayınca detay sağda görünür")
            else:
                info_label.config(text="Henüz kayıtlı cümle analizi yok.")
            detail_text.config(state="normal")
            detail_text.delete("1.0", tk.END)
            detail_text.insert("1.0", "Soldan bir analiz seçin." if items else "Kayıtlı analiz yok. Cümle analizi yaptığınızda otomatik kaydedilir.")
            detail_text.config(state="disabled")
            if items:
                target = 0
                if select_sentence is not None:
                    for i, item in enumerate(items):
                        if item.get("sentence") == select_sentence:
                            target = i
                            break
                analysis_list.selection_clear(0, tk.END)
                analysis_list.selection_set(target)
                analysis_list.activate(target)
                show_details(target)

        def on_select(_event=None):
            selection = analysis_list.curselection()
            if selection:
                show_details(selection[0])

        def open_selected():
            selection = analysis_list.curselection()
            if not selection:
                messagebox.showinfo("Bilgi", "Önce listeden bir analiz seçin.", parent=window)
                return
            show_details(selection[0])

        def delete_selected():
            selection = analysis_list.curselection()
            if not selection:
                messagebox.showinfo("Bilgi", "Önce listeden bir analiz seçin.", parent=window)
                return
            item = state["items"][selection[0]]
            sentence = item.get("sentence", "")
            if not messagebox.askyesno(
                "Analizi Sil",
                f"Bu cümle analizini kalıcı olarak silmek istiyor musunuz?\n\nCümle: \"{sentence[:120]}\"",
                parent=window,
            ):
                return
            if self.data_loader.delete_sentence_analysis(item["key"]):
                logger.info(f"🗑️ Geçmişten cümle analizi silindi: {item['key']}")
                refresh()
            else:
                messagebox.showerror("Hata", "Analiz silinemedi. Log dosyasını kontrol edin.", parent=window)

        analysis_list.bind("<<ListboxSelect>>", on_select)
        analysis_list.bind("<Double-Button-1>", lambda _e: open_selected())

        def selected_item():
            selection = analysis_list.curselection()
            if not selection:
                messagebox.showinfo("Bilgi", "Önce listeden bir analiz seçin.", parent=window)
                return None
            return state["items"][selection[0]]

        def export_selected_html():
            item = selected_item()
            if not item:
                return
            file_path = filedialog.asksaveasfilename(
                parent=window,
                title="Analizi HTML olarak kaydet",
                defaultextension=".html",
                initialfile=f"analiz_{item.get('key', 'cumle')}.html",
                filetypes=[("HTML files", "*.html")],
            )
            if not file_path:
                return
            if self.data_loader.export_saved_analysis_to_html(item, file_path):
                messagebox.showinfo("Başarılı", f"HTML dosyası kaydedildi:\n{file_path}", parent=window)
            else:
                messagebox.showerror("Hata", "HTML dosyası kaydedilemedi. Log dosyasını kontrol edin.", parent=window)

        def export_selected_anki():
            item = selected_item()
            if not item:
                return
            file_path = filedialog.asksaveasfilename(
                parent=window,
                title="Kelimeleri Anki CSV olarak kaydet",
                defaultextension=".csv",
                initialfile=f"analiz_{item.get('key', 'cumle')}_anki.csv",
                filetypes=[("CSV files", "*.csv")],
            )
            if not file_path:
                return
            if self.data_loader.export_saved_analysis_to_anki_csv(item, file_path):
                messagebox.showinfo("Başarılı", f"Anki CSV dosyası kaydedildi:\n{file_path}", parent=window)
            else:
                messagebox.showerror("Hata", "Anki CSV dosyası kaydedilemedi. Log dosyasını kontrol edin.", parent=window)

        button_frame = tk.Frame(main_frame, bg="#f8f9fa")
        button_frame.pack(fill="x", pady=(12, 0))
        tk.Button(
            button_frame, text="🔄 Yenile", command=refresh,
            font=("Arial", 10), bg="#95a5a6", fg="white", padx=12, pady=4,
        ).pack(side=tk.LEFT, padx=4)
        tk.Button(
            button_frame, text="🌐 HTML Dışa Aktar", command=export_selected_html,
            font=("Arial", 10), bg="#3498db", fg="white", padx=12, pady=4,
        ).pack(side=tk.LEFT, padx=4)
        tk.Button(
            button_frame, text="🃏 Anki CSV", command=export_selected_anki,
            font=("Arial", 10), bg="#8e44ad", fg="white", padx=12, pady=4,
        ).pack(side=tk.LEFT, padx=4)
        tk.Button(
            button_frame, text="🗑️ Sil", command=delete_selected,
            font=("Arial", 10), bg="#e74c3c", fg="white", padx=12, pady=4,
        ).pack(side=tk.LEFT, padx=4)
        tk.Button(
            button_frame, text="Kapat", command=window.destroy,
            font=("Arial", 10), bg="#34495e", fg="white", padx=12, pady=4,
        ).pack(side=tk.RIGHT, padx=4)

        refresh()

    def show_saved_sentence_analysis(self, saved):
        """Çevrimdışı modda kayıtlı cümle analizini pencerede gösterir."""
        window = tk.Toplevel(self.root)
        window.title("Cümle Analizi (Çevrimdışı)")
        window.geometry("760x600")
        window.configure(bg="#f8f9fa")
        frame = tk.Frame(window, bg="#f8f9fa", padx=15, pady=15)
        frame.pack(fill="both", expand=True)
        tk.Label(
            frame,
            text="📦 Çevrimdışı mod: kayıtlı analiz gösteriliyor",
            font=("Arial", 12, "bold"), bg="#f8f9fa", fg="#e67e22",
        ).pack(anchor="w", pady=(0, 10))
        text = scrolledtext.ScrolledText(frame, font=("Arial", 11), wrap="word")
        text.pack(fill="both", expand=True)
        text.insert("1.0", self.data_loader.format_saved_analysis(saved))
        text.config(state="disabled")

        def export_html():
            file_path = filedialog.asksaveasfilename(
                parent=window,
                title="Analizi HTML olarak kaydet",
                defaultextension=".html",
                initialfile=f"analiz_{saved.get('key', 'cumle')}.html",
                filetypes=[("HTML files", "*.html")],
            )
            if not file_path:
                return
            if self.data_loader.export_saved_analysis_to_html(saved, file_path):
                messagebox.showinfo("Başarılı", f"HTML dosyası kaydedildi:\n{file_path}", parent=window)
            else:
                messagebox.showerror("Hata", "HTML dosyası kaydedilemedi. Log dosyasını kontrol edin.", parent=window)

        button_frame = tk.Frame(frame, bg="#f8f9fa")
        button_frame.pack(pady=(10, 0))
        tk.Button(
            button_frame, text="🌐 HTML Dışa Aktar", command=export_html,
            font=("Arial", 11), bg="#3498db", fg="white", padx=15, pady=5,
        ).pack(side=tk.LEFT, padx=5)
        tk.Button(
            button_frame, text="Kapat", command=window.destroy,
            font=("Arial", 11), bg="#e74c3c", fg="white", padx=20, pady=5,
        ).pack(side=tk.LEFT, padx=5)

    def open_sentence_analysis(self):
        """Cümle analizi penceresi - AI'ye gönderir"""
        sentence_window = tk.Toplevel(self.root)
        sentence_window.title("Cümle Analizi")
        sentence_window.geometry("600x400")
        sentence_window.configure(bg="#f8f9fa")
        
        main_frame = tk.Frame(sentence_window, bg="#f8f9fa", padx=20, pady=20)
        main_frame.pack(fill="both", expand=True)
        
        tk.Label(main_frame, text="İngilizce Cümle Analizi", 
                font=("Arial", 16, "bold"), bg="#f8f9fa", fg="#2c3e50").pack(pady=(0, 15))
        
        tk.Label(main_frame, text="Analiz edilecek İngilizce cümleyi yazın:", 
                font=("Arial", 11), bg="#f8f9fa").pack(anchor="w", pady=(0, 5))
        
        sentence_text = scrolledtext.ScrolledText(main_frame, height=6, font=("Arial", 11), wrap="word")
        sentence_text.pack(fill="both", expand=True, pady=(0, 15))
        
        button_frame = tk.Frame(main_frame, bg="#f8f9fa")
        button_frame.pack(fill="x", pady=10)
        
        def analyze_sentence():
            sentence = sentence_text.get("1.0", tk.END).strip()
            if not sentence:
                messagebox.showwarning("Uyarı", "Lütfen bir cümle girin!")
                return

            # Bitişik kelime şüphesi varsa kullanıcıya bildirim gösterilmez.
            # spaCy tespitleri otomatik olarak AI promptuna eklenir.
            
            if not self._has_ai_client():
                # Çevrimdışı: daha önce kaydedilmiş analiz varsa onu göster
                saved = None
                get_saved = getattr(self.data_loader, "get_saved_sentence_analysis", None)
                if callable(get_saved):
                    saved = get_saved(sentence)
                if saved:
                    sentence_window.destroy()
                    self.show_saved_sentence_analysis(saved)
                else:
                    # Kayıtlı analiz yoksa çevrimdışı model ile çevir
                    sentence_window.destroy()
                    self.open_offline_translation(sentence)
                return
            
            sentence_window.destroy()
            
            # Yükleme penceresi
            loading = tk.Toplevel(self.root)
            loading.title("AI Analiz Ediyor...")
            loading.geometry("350x120")
            loading.configure(bg="#f8f9fa")
            tk.Label(loading, text="AI cümleyi analiz ediyor...", 
                    font=("Arial", 11), bg="#f8f9fa").pack(expand=True, pady=20)
            loading.update()
            
            def perform_analysis():
                result = None
                error_msg = None
                
                def _finish():
                    # Loading'i her koşulda kapat
                    try:
                        if loading.winfo_exists():
                            loading.destroy()
                    except tk.TclError:
                        pass

                    if error_msg:
                        messagebox.showerror("Hata", f"Analiz sırasında hata oluştu: {error_msg}")
                        return

                    try:
                        EnhancedTableViewer(self.root, table_html="", sentence=result, data_loader=self.data_loader, save_on_confirm=True, parent_app=self)
                    except Exception as e:
                        messagebox.showerror("Hata", f"Analiz gösterilemedi: {e}")
                
                try:
                    result = self.data_loader.ai_assistant.generate_enhanced_sentence_analysis(sentence)
                    if result is None:
                        error_msg = "Cümle analizi başarısız oldu. AI'dan geçerli yanıt alınamadı. Lütfen tekrar deneyin veya farklı bir cümle deneyin."
                        logger.error("Cümle analizi başarısız: AI'dan geçerli yanıt alınamadı (cümle: %r)", sentence)
                    elif "Hata:" in result:
                        error_msg = "AI analizi alınamadı!"
                        logger.error("Cümle analizi AI hatası döndürdü: %s", result[:500])
                except Exception as e:
                    error_msg = str(e)
                    # Pencereye gösterilen hata mutlaka log dosyasına da yazılmalı
                    logger.error("Cümle analizi sırasında istisna: %s", e, exc_info=True)
                finally:
                    self.root.after(0, _finish)
            
            threading.Thread(target=perform_analysis, daemon=True).start()
        
        def clear_text():
            sentence_text.delete("1.0", tk.END)
        
        tk.Button(button_frame, text="Analiz Et", command=analyze_sentence,
                 font=("Arial", 11), bg="#27ae60", fg="white", padx=20).pack(side=tk.LEFT, padx=5)
        
        tk.Button(button_frame, text="Temizle", command=clear_text,
                 font=("Arial", 11), bg="#95a5a6", fg="white", padx=20).pack(side=tk.LEFT, padx=5)
        
        tk.Button(button_frame, text="İptal", command=sentence_window.destroy,
                 font=("Arial", 11), bg="#e74c3c", fg="white", padx=20).pack(side=tk.RIGHT, padx=5)
        
        # Örnek cümleler
        example_frame = tk.LabelFrame(main_frame, text="Örnek Cümleler", 
                                    font=("Arial", 10, "bold"), bg="#f8f9fa")
        example_frame.pack(fill="x", pady=(10, 0))
        
        examples = [
            "The students are studying hard for their final exams.",
            "She would have gone to the party if she had known about it.",
            "Despite the heavy rain, the hikers continued their journey."
        ]
        
        for example in examples:
            example_btn = tk.Button(example_frame, text=example, 
                                  font=("Arial", 9), bg="#e8f4fd", fg="#2c3e50",
                                  command=lambda e=example: (sentence_text.delete("1.0", tk.END), sentence_text.insert("1.0", e)),
                                  anchor="w", justify="left")
            example_btn.pack(fill="x", pady=2, padx=5)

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

    def run(self):
        self.root.mainloop()
