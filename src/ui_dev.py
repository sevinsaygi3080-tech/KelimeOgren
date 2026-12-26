"""Kelime Öğren - geliştirici modu kod analizi paneli (mixin)."""

import os
import re
import tkinter as tk

from .common import fit_window_to_screen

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



class UiDevMixin:
    def show_dev_mode(self):
        w = tk.Toplevel(self.root)
        w.title("Dev Mod - Kod Analizi")
        fit_window_to_screen(w, 1200, 800)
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

