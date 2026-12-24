"""Kelime Öğren - Tkinter arayüzü ve ana uygulama."""

import json
import os
import queue
import re
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk

import tomli_w

try:
    import tomllib as tomli
except ImportError:
    import tomli

from .ai_providers import ErrorAnalyzer
from .common import _make_scoped_scroll, data_path, logger
from .data_loader import (
    BackupManager,
    LearningStats,
    PersonalizationEngine,
    WordDataLoader,
)
from .dictionary import (
    DictionaryGenerator,
    EnhancedTableViewer,
    TTSManager,
    WordExplanationViewer,
)
from .flashcards import DifficultySelection
from .offline_translator import OfflineTranslator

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
        self.window.geometry("700x500")
        self.ai_assistant = ai_assistant
        self.current_words = current_words
        self.generated_content_type = None
        self.create_interface()
    
    def create_interface(self) -> None:
        notebook = ttk.Notebook(self.window)
        notebook.pack(fill="both", expand=True, padx=10, pady=10)
        quiz_frame = ttk.Frame(notebook, padding=10)
        notebook.add(quiz_frame, text="Quiz Oluştur")
        tk.Button(quiz_frame, text="Quiz Soruları Oluştur", 
                 command=self.generate_quiz,
                 font=("Arial", 11), bg="#3498db", fg="white").pack(pady=5)
        self.quiz_text = scrolledtext.ScrolledText(quiz_frame, height=15)
        self.quiz_text.pack(fill="both", expand=True, pady=5)
        story_frame = ttk.Frame(notebook, padding=10)
        notebook.add(story_frame, text="Hikaye Oluştur")
        tk.Button(story_frame, text="Kelimelerle Hikaye Oluştur",
                 command=self.create_story,
                 font=("Arial", 11), bg="#27ae60", fg="white").pack(pady=5)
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
        tk.Button(level_frame, text="Plan Oluştur", command=self.create_plan,
                 font=("Arial", 11), bg="#9b59b6", fg="white").pack(side=tk.LEFT, padx=10)
        self.plan_text = scrolledtext.ScrolledText(plan_frame, height=15)
        self.plan_text.pack(fill="both", expand=True, pady=5)

        paragraph_frame = ttk.Frame(notebook, padding=10)
        notebook.add(paragraph_frame, text="📝 Paragraf Bağlam")
        build_paragraph_context_ui(paragraph_frame, self.ai_assistant, self.window)
    
    def generate_quiz(self) -> None:
        self.quiz_text.delete("1.0", tk.END)
        self.quiz_text.insert("1.0", "Quiz oluşturuluyor...")
        self.generated_content_type = "quiz"
        def create_quiz():
            quiz = self.ai_assistant.generate_quiz_questions(self.current_words, difficulty="medium")
            self.window.after(0, lambda: self.update_text(self.quiz_text, quiz))
        threading.Thread(target=create_quiz, daemon=True).start()
    
    def create_story(self):
        self.story_text.delete("1.0", tk.END)
        self.story_text.insert("1.0", "Hikaye oluşturuluyor...")
        self.generated_content_type = "story"
        def make_story():
            story = self.ai_assistant.create_story_with_words(self.current_words)
            # Kapsam kontrolü
            coverage = self.ai_assistant.check_story_word_coverage(story, self.current_words)
            coverage_info = f"\n\n📊 Kelime Kapsamı Analizi:\n" \
                          f"Toplam bold kelime: {coverage['total_bold_words']}\n" \
                          f"TOML'dan gelen: {coverage['matched_from_toml']}\n" \
                          f"Kapsam oranı: %{coverage['coverage_percent']}\n"
            if coverage['unmatched_words']:
                coverage_info += f"TOML'da olmayanlar: {', '.join(coverage['unmatched_words'])}\n"
            self.window.after(0, lambda: self.update_text(self.story_text, story + coverage_info))
        threading.Thread(target=make_story, daemon=True).start()
    
    def create_plan(self):
        self.plan_text.delete("1.0", tk.END)
        self.plan_text.insert("1.0", "Plan oluşturuluyor...")
        self.generated_content_type = "plan"
        def make_plan():
            level = self.level_var.get()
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
            plan = self.ai_assistant.suggest_learning_path(level, weak_areas, known_count)
            self.window.after(0, lambda: self.update_text(self.plan_text, plan))
        threading.Thread(target=make_plan, daemon=True).start()
    
    def update_text(self, text_widget, content) -> None:
        text_widget.delete("1.0", tk.END)
        # **markdown bold** → Tkinter bold tag render
        text_widget.tag_configure("bold", font=("Arial", 11, "bold"))
        parts = re.split(r'(\*\*.*?\*\*)', content)
        for part in parts:
            if part.startswith('**') and part.endswith('**') and len(part) > 4:
                text_widget.insert(tk.END, part[2:-2], ("bold",))
            else:
                text_widget.insert(tk.END, part)
        # İçeriği otomatik kaydet - GÜVENLİ SÜRÜM
        if hasattr(self, 'generated_content_type') and content.strip():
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

class MainApp:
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
        self.root.geometry("600x700")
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

    def load_last_file_path(self):
        try:
            last_file_path = data_path("last_opened_file.txt")
            if os.path.exists(last_file_path):
                with open(last_file_path, 'r', encoding='utf-8') as f:
                    path = f.read().strip()
                    if os.path.isfile(path):
                        return path
        except Exception as e:
            logger.error(f"Son dosya yüklenemedi: {e}")
        return None

    def save_last_file_path(self, file_path):
        try:
            last_file_path = data_path("last_opened_file.txt")
            with open(last_file_path, 'w', encoding='utf-8') as f:
                f.write(file_path)
        except Exception as e:
            logger.error(f"Son dosya kaydedilemedi: {e}")

    def refresh_recent_files(self):
        """Son Dosyalar bölümünü yeniden çizer."""
        frame = getattr(self, "recent_files_frame", None)
        if frame is None or not frame.winfo_exists():
            return

        for child in frame.winfo_children():
            child.destroy()

        recent_files = self.data_loader.get_recent_files()
        if not recent_files:
            tk.Label(
                frame, text="Henüz son dosya yok",
                font=("Arial", 9, "italic"), bg="#e8f4fd", fg="#95a5a6"
            ).pack(pady=4)
            return

        for file_path in recent_files:
            row = tk.Frame(frame, bg="#e8f4fd")
            row.pack(pady=2, padx=10, fill="x")

            tk.Button(
                row, text=f"📄 {os.path.basename(file_path)}",
                command=lambda fp=file_path: self.load_specific_file(fp),
                font=("Arial", 9), bg="#bdc3c7", fg="black", anchor="w"
            ).pack(side=tk.LEFT, fill="x", expand=True)

            tk.Button(
                row, text="✕",
                command=lambda fp=file_path: self.remove_recent_file(fp),
                font=("Arial", 9, "bold"), bg="#e74c3c", fg="white",
                width=3, relief="flat", cursor="hand2"
            ).pack(side=tk.RIGHT, padx=(6, 0))

    def remove_recent_file(self, file_path):
        """Bir dosyayı Son Dosyalar listesinden kaldırır."""
        self.data_loader.remove_recent_file(file_path)

        # Kaldırılan dosya son açılan dosyaysa otomatik yüklemeyi de kapat
        if getattr(self, "last_file_path", None) == file_path:
            self.last_file_path = None
            try:
                last_path = data_path("last_opened_file.txt")
                if os.path.exists(last_path):
                    os.remove(last_path)
            except OSError as e:
                logger.warning(f"Son dosya kaydı silinemedi: {e}")

        self.refresh_recent_files()
        logger.info(f"📄 Son dosyalardan kaldırıldı: {file_path}")

    def save_current_session(self):
        """Mevcut oturumu kaydet"""
        try:
            session_file = data_path("last_session.toml")
            session_data = {
                'last_file': self.last_file_path or "",
                'entries_count': len(self.entries),
                'save_time': int(time.time()),
                'stats_summary': self.learning_stats.get_stats_summary(),
            }
            import tempfile
            fd, tmp_path = tempfile.mkstemp(dir=os.path.dirname(session_file), suffix='.tmp')
            try:
                import tomli_w
                with os.fdopen(fd, 'wb') as f:
                    tomli_w.dump(session_data, f)
                    f.flush()
                    os.fsync(f.fileno())
            except ImportError:
                with os.fdopen(fd, 'w', encoding='utf-8') as f:
                    for k, v in session_data.items():
                        f.write(f'{k} = {json.dumps(v, ensure_ascii=False)}\n')
            os.replace(tmp_path, session_file)
            messagebox.showinfo("Başarılı", "Oturum kaydedildi!")
        except Exception as e:
            messagebox.showerror("Hata", f"Oturum kaydedilemedi: {e}")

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

    def setup_auto_backup(self):
        """Oturum bazlı yedekleme sistemi - zamanlayıcı kaldırıldı (BACKUP-1)"""
        self.backup_timer = None  # Zamanlayıcı artık kullanılmıyor
        # BACKUP-1: Zamanlayıcı tabanlı yedekleme kaldırıldı - sadece oturum sonu/manuel

    def start_auto_backup(self):
        """BACKUP-1: Zamanlayıcı tabanlı yedekleme devre dışı - sadece oturum sonunda yedekle"""
        # Artık otomatik zamanlayıcı yok - sadece manuel çağrılabilir
        pass

    def auto_backup(self, reschedule: bool = False):
        """Oturum sonu / manuel gerçek yedek: kelime ve istatistik dosyalarını zip'ler."""
        try:
            if not self.entries:
                return
            backup_file = self.backup_manager.create_backup(
                last_file=self.last_file_path,
                stats_summary=self.learning_stats.get_stats_summary(),
            )
            deleted = self.backup_manager.cleanup_old_backups(keep=10)
            if deleted:
                logger.info(f"Yedek temizliği: {deleted} eski yedek silindi, son 10 korundu")
            logger.info(f"Oturum yedeklemesi oluşturuldu: {backup_file}")
        except Exception as e:
            logger.error(f"Yedekleme hatası: {e}")

    def manual_backup(self):
        """Kullanıcının istediği anda gerçek yedek alır."""
        try:
            backup_file = self.backup_manager.create_backup(
                last_file=self.last_file_path,
                stats_summary=self.learning_stats.get_stats_summary(),
            )
            self.backup_manager.cleanup_old_backups(keep=10)
            messagebox.showinfo(
                "Yedek Alındı",
                f"Kelime ve istatistik dosyaları yedeklendi:\n{backup_file}",
            )
        except Exception as e:
            logger.error(f"Manuel yedek hatası: {e}")
            messagebox.showerror("Hata", f"Yedek oluşturulamadı: {e}")

    def show_restore_dialog(self):
        """Yedek listesini gösterir ve seçilen yedeği geri yükler."""
        backups = self.backup_manager.list_backups()
        if not backups:
            messagebox.showinfo(
                "Yedek Yok",
                "Henüz yedek bulunmuyor.\n\nÖnce 'Yedek Al' butonunu kullanın.",
            )
            return

        win = tk.Toplevel(self.root)
        win.title("Yedekten Geri Yükle")
        win.geometry("480x380")
        win.configure(bg="#f8f9fa")
        tk.Label(win, text="Geri Yüklenecek Yedeği Seçin",
                 font=("Arial", 13, "bold"), bg="#f8f9fa").pack(pady=12)
        tk.Label(
            win,
            text="Mevcut kelime ve istatistik dosyalarının üzerine yazılır.\nAPI anahtarları korunur.",
            font=("Arial", 9), bg="#f8f9fa", fg="#7f8c8d", justify="center",
        ).pack()
        listbox = tk.Listbox(win, font=("Arial", 10), height=10)
        for name in backups:
            listbox.insert(tk.END, name)
        listbox.pack(fill="both", expand=True, padx=20, pady=10)
        listbox.selection_set(0)

        def do_restore():
            sel = listbox.curselection()
            if not sel:
                messagebox.showwarning("Uyarı", "Bir yedek seçin.", parent=win)
                return
            name = backups[sel[0]]
            if name.endswith('.toml'):
                messagebox.showwarning(
                    "Uyarı",
                    "Eski özet yedeği (.toml) kelime verisi içermez.\nBu yedek geri yüklenemez.",
                    parent=win,
                )
                return
            if not messagebox.askyesno("Onay", f"'{name}' yedeği geri yüklensin mi?", parent=win):
                return
            try:
                result = self.backup_manager.restore_backup(name)
                self.learning_stats.stats = self.learning_stats.load_stats()
                word_file = result.get('word_file')
                win.destroy()
                msg = f"{result['files']} dosya geri yüklendi."
                if word_file and os.path.exists(word_file):
                    messagebox.showinfo(
                        "Başarılı",
                        msg + f"\nKelime dosyası açılıyor: {os.path.basename(word_file)}",
                    )
                    self.load_specific_file(word_file)
                else:
                    messagebox.showinfo(
                        "Başarılı",
                        msg + "\nKelime dosyanızı 'Son Dosya' ile açabilirsiniz.",
                    )
            except Exception as e:
                logger.error(f"Geri yükleme hatası: {e}")
                messagebox.showerror("Hata", f"Yedek geri yüklenemedi: {e}", parent=win)

        tk.Button(win, text="♻️ Bu Yedeği Geri Yükle", command=do_restore,
                 font=("Arial", 11), bg="#27ae60", fg="white", padx=15, pady=5).pack(pady=6)
        tk.Button(win, text="Kapat", command=win.destroy,
                 font=("Arial", 10), bg="#e74c3c", fg="white", padx=15, pady=4).pack(pady=5)

    def _cleanup_old_backups(self, backup_dir: str, keep: int = 10):
        """Eski yedekleri temizler (zip yedekleri ve eski toml özetleri)."""
        try:
            manager = BackupManager(user_dir=os.path.dirname(os.path.abspath(backup_dir)))
            deleted = manager.cleanup_old_backups(keep=keep)
            if deleted:
                logger.info(f"Yedek temizliği: {deleted} eski yedek silindi, son {keep} korundu")
        except Exception as e:
            logger.error(f"Yedek temizliği beklenmeyen hata: {type(e).__name__}: {e}")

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


    def show_maintenance_mode(self):
        toml_path = data_path("kelimeler.toml")
        if not os.path.exists(toml_path):
            messagebox.showwarning("Uyarı", "kelimeler.toml bulunamadı!")
            return
        
        maintenance_window = tk.Toplevel(self.root)
        maintenance_window.title("Bakım Modu")
        maintenance_window.geometry("900x600")
        maintenance_window.configure(bg="#f8f9fa")
        
        main_frame = tk.Frame(maintenance_window, bg="#f8f9fa", padx=20, pady=20)
        main_frame.pack(fill="both", expand=True)
        
        tk.Label(main_frame, text="🔧 Bakım Modu", font=("Arial", 16, "bold"), bg="#f8f9fa", fg="#2c3e50").pack(pady=(0, 10))
        tk.Label(main_frame, text="TOML: kelimeler.toml",
                 font=("Arial", 11), bg="#f8f9fa", fg="#7f8c8d").pack(pady=(0, 15))
        
        columns = ("select", "section_id", "toml_name", "sentence", "error_type", "details")
        tree = ttk.Treeview(main_frame, columns=columns, show="headings", height=15)
        tree.heading("select", text="✓")
        tree.heading("section_id", text="Section ID")
        tree.heading("toml_name", text="TOML")
        tree.heading("sentence", text="Cümle")
        tree.heading("error_type", text="Hata")
        tree.heading("details", text="Detay")
        tree.column("select", width=40)
        tree.column("section_id", width=130)
        tree.column("toml_name", width=80)
        tree.column("sentence", width=220)
        tree.column("error_type", width=100)
        tree.column("details", width=180)
        
        scrollbar = ttk.Scrollbar(main_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y", pady=(0, 15))
        tree.pack(fill="both", expand=True, pady=(0, 15))
        
        button_frame = tk.Frame(main_frame, bg="#f8f9fa")
        button_frame.pack(fill="x", pady=10)
        
        def start_analysis():
            error_analyzer = ErrorAnalyzer()
            errors = error_analyzer.scan_toml_file(toml_path)
            
            for item in tree.get_children():
                tree.delete(item)
            
            if not errors:
                tk.Label(main_frame, text="Hatalı analiz bulunamadı!", font=("Arial", 12), bg="#f8f9fa", fg="#27ae60").pack(pady=20)
                # Log kaydet - hata yok
                self._log_maintenance_action("scan", [], "Hata taraması: 0 hata bulundu")
                return
            
            # Hata raporunu log dosyasına kaydet
            error_summary = {}
            for err in errors:
                error_type = err['error_type']
                if error_type not in error_summary:
                    error_summary[error_type] = 0
                error_summary[error_type] += 1
            
            summary_str = ", ".join([f"{k}:{v}" for k, v in error_summary.items()])
            self._log_maintenance_action("scan", [e['section_id'] for e in errors], f"Hata taraması: {len(errors)} hata bulundu ({summary_str})")
            
            for error in errors:
                tree.insert("", "end", values=(
                    "☐", error['section_id'], error['toml_name'],
                    error['sentence'], error['error_type'], error['details']
                ))
        
        def get_selected_section_ids():
            selected_ids = []
            for item in tree.get_children():
                values = tree.item(item)['values']
                if values[0] == "☑":
                    selected_ids.append(values[1])
            return selected_ids
        
        def toggle_selection(event):
            item = tree.identify_row(event.y)
            if item:
                values = list(tree.item(item)['values'])
                values[0] = "☑" if values[0] == "☐" else "☐"
                tree.item(item, values=values)
        
        tree.bind("<Button-1>", toggle_selection)
        
        def delete_selected():
            selected_ids = get_selected_section_ids()
            if not selected_ids:
                messagebox.showwarning("Uyarı", "Seçim yok!")
                return
            if messagebox.askyesno("Onay", f"{len(selected_ids)} kayıt silinsin mi?"):
                self._delete_sections_from_toml(selected_ids, toml_path)
                maintenance_window.destroy()
                self.show_maintenance_mode()
        
        def fix_selected():
            selected_ids = get_selected_section_ids()
            if not selected_ids:
                messagebox.showwarning("Uyarı", "Seçim yok!")
                return
            
            success_count = 0
            for section_id in selected_ids:
                try:
                    data = self.data_loader._load_toml_safe(toml_path)
                    if not data or section_id not in data:
                        continue
                    sentence = data[section_id].get('original_sentence', '')
                    if not sentence:
                        continue
                    
                    response = self.data_loader.ai_assistant.generate_enhanced_sentence_analysis(sentence)
                    if not response:
                        logger.error(f"Section {section_id}: AI yanıt alınamadı")
                        continue
                    
                    try:
                        import tomli as tomllib
                        parsed_response = tomllib.loads(response)
                    except (tomllib.TOMLDecodeError, ValueError, TypeError) as e:
                        logger.error(f"Section {section_id}: TOML parse hatası: {e}")
                        continue
                    
                    if not parsed_response:
                        logger.error(f"Section {section_id}: Boş TOML yanıtı")
                        continue
                    
                    del data[section_id]
                    data.update(parsed_response)
                    
                    with open(toml_path, 'wb') as f:
                        tomli_w.dump(data, f)
                    success_count += 1
                    logger.info(f"Section {section_id} başarıyla düzeltildi")
                except Exception as e:
                    logger.error(f"Section {section_id} düzeltme hatası: {e}", exc_info=True)
            
            # Log kaydet
            if success_count > 0:
                self._log_maintenance_action("fix", selected_ids[:success_count], f"Bakım modu: {success_count} kayıt yeniden analiz edildi")
            messagebox.showinfo("Sonuç", f"{success_count}/{len(selected_ids)} kayıt başarıyla düzeltildi.")
            maintenance_window.destroy()
            self.show_maintenance_mode()
        
        tk.Button(button_frame, text="Analize Başla", command=start_analysis, bg="#27ae60", fg="white").pack(side=tk.LEFT, padx=5)
        tk.Button(button_frame, text="Seçilenleri Düzel", command=fix_selected, bg="#3498db", fg="white").pack(side=tk.LEFT, padx=5)
        tk.Button(button_frame, text="Seçilenleri Sil", command=delete_selected, bg="#e74c3c", fg="white").pack(side=tk.LEFT, padx=5)
        tk.Button(button_frame, text="Kapat", command=maintenance_window.destroy, bg="#95a5a6", fg="white").pack(side=tk.RIGHT, padx=5)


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
            with open(__file__, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Potansiyel API key pattern'leri
            patterns = [
                r'gsk_[a-zA-Z0-9]{32,}',  # Groq
                r'co-[a-zA-Z0-9]{32,}',   # Cohere
                r'sk-[a-zA-Z0-9]{32,}',   # OpenAI
                r'Bearer\s+[a-zA-Z0-9]{32,}',
            ]
            
            import re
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
            with open(__file__, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            # CacheManager sınıfını bul
            in_cache_manager = False
            in_lock_block = False
            lock_usage = []
            cache_access_unsafe = []
            
            for i, line in enumerate(lines, 1):
                if 'class CacheManager' in line:
                    in_cache_manager = True
                elif in_cache_manager and line.strip().startswith('class '):
                    in_cache_manager = False
                    in_lock_block = False
                
                if in_cache_manager:
                    # Lock bloğu başlangıcı/sonu
                    if 'with self._lock' in line:
                        in_lock_block = True
                        lock_usage.append((i, line.strip()))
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
                            cache_access_unsafe.append((i, line.strip()))
            
            if lock_usage:
                self._append_result(window, f"✅ Lock kullanımı: {len(lock_usage)} yerde", "success")
                for line_num, line in lock_usage[:5]:
                    self._append_result(window, f"   Satır {line_num}: {line[:60]}...", "info")
            else:
                self._append_result(window, "❌ Lock kullanımı bulunamadı!", "error")
            
            if cache_access_unsafe:
                self._append_result(window, f"\n❌ Lock dışı cache erişimi: {len(cache_access_unsafe)} yerde", "error")
                for line_num, line in cache_access_unsafe[:5]:
                    self._append_result(window, f"   Satır {line_num}: {line[:60]}...", "error")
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
            with open(__file__, 'r', encoding='utf-8') as f:
                content = f.read()
            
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
            with open(__file__, 'r', encoding='utf-8') as f:
                content = f.read()
            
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
            with open(__file__, 'r', encoding='utf-8') as f:
                content = f.read()
            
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
            with open(__file__, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            daemon_threads = []
            after_calls = []
            
            for i, line in enumerate(lines, 1):
                if 'daemon=True' in line:
                    daemon_threads.append((i, line.strip()))
                if '.after(0' in line or '.after(' in line:
                    after_calls.append((i, line.strip()))
            
            self._append_result(window, f"Daemon thread sayısı: {len(daemon_threads)}", "info")
            self._append_result(window, f".after() çağrısı sayısı: {len(after_calls)}", "info")
            
            if len(daemon_threads) > 0:
                self._append_result(window, "\nDaemon thread'ler:", "info")
                for line_num, line in daemon_threads[:5]:
                    self._append_result(window, f"   Satır {line_num}: {line[:60]}...", "info")
            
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
            with open(__file__, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            no_encoding = []
            for i, line in enumerate(lines, 1):
                # open() çağrılarını kontrol et (binary mod hariç)
                if 'open(' in line and 'encoding' not in line:
                    # Binary mod kontrolü
                    if "'rb'" not in line and '"rb"' not in line and "'wb'" not in line and '"wb"' not in line:
                        # Yorum satırı kontrolü
                        if not line.strip().startswith('#'):
                            no_encoding.append((i, line.strip()))
            
            if no_encoding:
                self._append_result(window, f"❌ {len(no_encoding)} adet encoding'siz open() bulundu", "error")
                for line_num, line in no_encoding[:5]:
                    self._append_result(window, f"   Satır {line_num}: {line[:60]}...", "error")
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

    def _log_maintenance_action(self, action: str, section_ids: list, details: str = ""):
        """Bakım modu işlemlerini log dosyasına kaydet"""
        try:
            import time
            log_path = data_path("maintenance_log.toml")
            
            # Mevcut logu oku veya yeni oluştur
            log_data = {}
            if os.path.exists(log_path):
                try:
                    with open(log_path, 'rb') as f:
                        log_data = tomli.load(f)
                except (tomli.TOMLDecodeError, OSError, FileNotFoundError):
                    log_data = {}
            
            # Yeni log entry oluştur
            timestamp = time.strftime("%Y-%m-%d_%H-%M-%S")
            log_key = f"log_{timestamp}"
            log_data[log_key] = {
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "action": action,
                "section_ids": section_ids,
                "count": len(section_ids),
                "details": details
            }
            
            # Kaydet
            with open(log_path, 'wb') as f:
                tomli_w.dump(log_data, f)
            
            logger.info(f"📝 Bakım logu kaydedildi: {action} - {len(section_ids)} kayıt")
        except Exception as e:
            logger.error(f"Bakım logu kaydetme hatası: {e}")

    def _delete_sections_from_toml(self, section_ids: list, toml_path: str):
        try:
            data = self.data_loader._load_toml_safe(toml_path)
            if not data:
                return
            for sid in section_ids:
                if sid in data:
                    del data[sid]
            import tempfile
            fd, tmp_path = tempfile.mkstemp(dir=os.path.dirname(toml_path), suffix='.tmp')
            try:
                with os.fdopen(fd, 'wb') as f:
                    tomli_w.dump(data, f)
                os.replace(tmp_path, toml_path)
                self._log_maintenance_action("delete", section_ids, "Bakım modu: hatalı kayıtlar silindi")
                messagebox.showinfo("Başarılı", f"{len(section_ids)} kayıt silindi.")
            except (OSError, PermissionError, IOError) as e:
                import contextlib
                with contextlib.suppress(OSError):
                    os.unlink(tmp_path)
                logger.error(f"Kayıt silme hatası: {e}")
                messagebox.showerror("Hata", f"Kayıt silinirken hata: {e}")
        except (OSError, tomli.TOMLDecodeError) as e:
            logger.error(f"TOML silme hatası: {e}")

    def set_api_key(self):
        """Ollama Cloud ve Cohere API key'lerini ayarla - gelişmiş dialog"""
        dialog = tk.Toplevel(self.root)
        dialog.title("🔑 API Key Ayarları")
        dialog.geometry("520x700")
        dialog.configure(bg="#f8f9fa")
        dialog.transient(self.root)
        dialog.grab_set()
        
        tk.Label(dialog, text="🔑 AI API Key Ayarları",
                 font=("Arial", 14, "bold"), bg="#f8f9fa", fg="#2c3e50").pack(pady=(15, 5))
        tk.Label(dialog, text="Kullanmak istediğiniz sağlayıcının API key'ini girin.",
                 font=("Arial", 10), bg="#f8f9fa", fg="#7f8c8d").pack(pady=(0, 15))
        
        # --- Groq ---
        groq_frame = tk.LabelFrame(dialog, text="⚡ Groq (llama-3.1-8b-instant)",
                                   font=("Arial", 10, "bold"), bg="#f8f9fa", padx=10, pady=8)
        groq_frame.pack(fill="x", padx=20, pady=5)
        
        tk.Label(groq_frame, text="API Key:", font=("Arial", 10), bg="#f8f9fa").pack(anchor="w")
        groq_key_var = tk.StringVar()
        current_groq = getattr(self.data_loader.ai_assistant, 'groq_api_key', '')
        if current_groq:
            groq_key_var.set('*' * min(len(current_groq), 20) + '...')
        groq_entry = tk.Entry(groq_frame, textvariable=groq_key_var, font=("Arial", 10),
                              show='*', width=55)
        groq_entry.pack(fill="x", pady=(2, 4))
        tk.Label(groq_frame,
                 text="🔗 API key: https://console.groq.com/keys",
                 font=("Arial", 8), bg="#f8f9fa", fg="#3498db").pack(anchor="w")
        
        # --- Ollama Cloud ---
        ollama_frame = tk.LabelFrame(dialog, text="☁️ Ollama Cloud",
                                     font=("Arial", 10, "bold"), bg="#f8f9fa", padx=10, pady=8)
        ollama_frame.pack(fill="x", padx=20, pady=5)
        
        tk.Label(ollama_frame, text="API Key:", font=("Arial", 10), bg="#f8f9fa").pack(anchor="w")
        ollama_key_var = tk.StringVar()
        # Mevcut key varsa göster
        current_ollama = getattr(self.data_loader.ai_assistant, 'ollama_api_key', '')
        if current_ollama:
            ollama_key_var.set('*' * min(len(current_ollama), 20) + '...')
        ollama_entry = tk.Entry(ollama_frame, textvariable=ollama_key_var, font=("Arial", 10),
                                show='*', width=55)
        ollama_entry.pack(fill="x", pady=(2, 4))
        tk.Label(ollama_frame,
                 text="🔗 API key: https://ollama.com/settings  |  Kurulum: pip install ollama",
                 font=("Arial", 8), bg="#f8f9fa", fg="#3498db").pack(anchor="w")
        
        # --- Cohere ---
        cohere_frame = tk.LabelFrame(dialog, text="🤖 Cohere (command-a-03-2025)",
                                     font=("Arial", 10, "bold"), bg="#f8f9fa", padx=10, pady=8)
        cohere_frame.pack(fill="x", padx=20, pady=5)
        
        tk.Label(cohere_frame, text="API Key:", font=("Arial", 10), bg="#f8f9fa").pack(anchor="w")
        cohere_key_var = tk.StringVar()
        current_cohere = getattr(self.data_loader.ai_assistant, 'cohere_api_key', '')
        if current_cohere:
            cohere_key_var.set('*' * min(len(current_cohere), 20) + '...')
        cohere_entry = tk.Entry(cohere_frame, textvariable=cohere_key_var, font=("Arial", 10),
                                show='*', width=55)
        cohere_entry.pack(fill="x", pady=(2, 4))
        tk.Label(cohere_frame,
                 text="🔗 API key: https://dashboard.cohere.com/api-keys",
                 font=("Arial", 8), bg="#f8f9fa", fg="#3498db").pack(anchor="w")
        
        # --- NVIDIA NIM ---
        nim_frame = tk.LabelFrame(dialog, text="🟢 NVIDIA NIM (meta/llama-3.1-8b-instruct)",
                                  font=("Arial", 10, "bold"), bg="#f8f9fa", padx=10, pady=8)
        nim_frame.pack(fill="x", padx=20, pady=5)
        
        tk.Label(nim_frame, text="API Key:", font=("Arial", 10), bg="#f8f9fa").pack(anchor="w")
        nim_key_var = tk.StringVar()
        current_nim = getattr(self.data_loader.ai_assistant, 'nim_api_key', '')
        if current_nim:
            nim_key_var.set('*' * min(len(current_nim), 20) + '...')
        nim_entry = tk.Entry(nim_frame, textvariable=nim_key_var, font=("Arial", 10),
                             show='*', width=55)
        nim_entry.pack(fill="x", pady=(2, 4))
        tk.Label(nim_frame,
                 text="🔗 API key: https://build.nvidia.com/  (OpenAI uyumlu endpoint)",
                 font=("Arial", 8), bg="#f8f9fa", fg="#3498db").pack(anchor="w")
        
        status_var = tk.StringVar(value="")
        status_label = tk.Label(dialog, textvariable=status_var,
                                font=("Arial", 10), bg="#f8f9fa", fg="#27ae60")
        status_label.pack(pady=5)
        
        def save_keys():
            def _is_masked_placeholder(key: str) -> bool:
                if not key or not key.strip():
                    return True
                return bool(re.fullmatch(r'\*{5,}(?:\.\.\.)?', key.strip()))

            groq_key = groq_entry.get().strip()
            ollama_key = ollama_entry.get().strip()
            cohere_key = cohere_entry.get().strip()
            nim_key = nim_entry.get().strip()

            if _is_masked_placeholder(groq_key):
                groq_key = getattr(self.data_loader.ai_assistant, 'groq_api_key', '')
            if _is_masked_placeholder(ollama_key):
                ollama_key = getattr(self.data_loader.ai_assistant, 'ollama_api_key', '')
            if _is_masked_placeholder(cohere_key):
                cohere_key = getattr(self.data_loader.ai_assistant, 'cohere_api_key', '')
            if _is_masked_placeholder(nim_key):
                nim_key = getattr(self.data_loader.ai_assistant, 'nim_api_key', '')

            if not groq_key and not ollama_key and not cohere_key and not nim_key:
                messagebox.showwarning("Uyarı", "En az bir API key girmelisiniz!", parent=dialog)
                return
            
            # data/user/api_keys.toml'a kaydet — mevcut dosyayı oku, güncelle, yaz
            keys_file = data_path("api_keys.toml")
            try:
                import tomli_w
            except ImportError:
                messagebox.showerror(
                    "Eksik Kütüphane",
                    "tomli_w kütüphanesi bulunamadı.\n\n"
                    "Terminalde şu komutu çalıştırın:\n"
                    "  pip install tomli-w\n\n"
                    "Ardından uygulamayı yeniden başlatın.",
                    parent=dialog
                )
                return

            # tomli_w başarıyla import edildi, devam et
            existing = {}
            try:
                if os.path.exists(keys_file):
                    try:
                        import tomllib
                    except ImportError:
                        import tomli as tomllib
                    with open(keys_file, 'rb') as f:
                        existing = tomllib.load(f)
                # Key'leri güncelle (boş olmayanları)
                if groq_key:
                    existing.setdefault('groq', {})['api_key'] = groq_key
                if ollama_key:
                    existing.setdefault('ollama', {})['api_key'] = ollama_key
                if cohere_key:
                    existing.setdefault('cohere', {})['api_key'] = cohere_key
                if nim_key:
                    existing.setdefault('nim', {})['api_key'] = nim_key
                # Model/parametre defaults (varsa dokunma)
                existing.setdefault('groq', {})['model'] = (
                    existing.get('groq', {}).get('model')
                    or 'llama-3.1-8b-instant'
                )
                existing.setdefault('cohere', {})['model'] = existing.get('cohere', {}).get('model', 'command-a-03-2025')
                existing.setdefault('ollama', {})['model'] = existing.get('ollama', {}).get('model', '')
                existing.setdefault('nim', {})['model'] = (
                    existing.get('nim', {}).get('model')
                    or 'meta/llama-3.1-8b-instruct'
                )
                existing.setdefault('settings', {})['max_tokens'] = existing.get('settings', {}).get('max_tokens', 2048)
                existing.setdefault('settings', {})['temperature'] = existing.get('settings', {}).get('temperature', 0.3)
                os.makedirs(os.path.dirname(keys_file), exist_ok=True)
                with open(keys_file, 'wb') as f:
                    tomli_w.dump(existing, f)
                logger.info(f"✅ API key'ler kaydedildi (TOML): {keys_file}")
            except Exception as e:
                messagebox.showerror("Hata", f"Key kaydedilemedi: {e}", parent=dialog)
                return
            
            # AI assistant'ı yeniden başlat
            self.data_loader.ai_assistant.groq_api_key = groq_key
            self.data_loader.ai_assistant.ollama_api_key = ollama_key
            self.data_loader.ai_assistant.cohere_api_key = cohere_key
            self.data_loader.ai_assistant.nim_api_key = nim_key
            self.data_loader.ai_assistant._init_groq_client()
            self.data_loader.ai_assistant._init_cohere_client()
            self.data_loader.ai_assistant._init_ollama_client()
            self.data_loader.ai_assistant._init_nim_client()
            self.data_loader.ai_assistant._validate_provider_model_compatibility()
            self.explanation_viewer.set_ai_assistant(self.data_loader.ai_assistant)
            
            # Durum güncelle
            parts = []
            if self.data_loader.ai_assistant.groq_client:
                parts.append("Groq ✅")
            if self.data_loader.ai_assistant.ollama_client:
                parts.append("Ollama ✅")
            if self.data_loader.ai_assistant.cohere_client:
                parts.append("Cohere ✅")
            if self.data_loader.ai_assistant.nim_client:
                parts.append("NVIDIA NIM ✅")
            
            if parts:
                active_key = self.data_loader.ai_assistant.client_preference.lower()
                if active_key == "ollama":
                    active_display = "Ollama Cloud"
                elif active_key == "cohere":
                    active_display = "Cohere"
                elif active_key == "groq":
                    active_display = "Groq"
                elif active_key == "nim":
                    active_display = "NVIDIA NIM"
                else:
                    active_display = "Unknown"
                self.api_status_label.config(
                    text=f"✓ {active_display}", fg="#27ae60")
                status_var.set(f"✅ Kaydedildi: {', '.join(parts)}")
                messagebox.showinfo("Başarılı",
                    "API key'ler ayarlandı!\nAktif: " + ", ".join(parts), parent=dialog)
                try:
                    dialog.grab_release()
                except tk.TclError:
                    pass
                dialog.destroy()
            else:
                self.api_status_label.config(text="API Hatası", fg="#e74c3c")
                status_var.set("❌ Hiçbir sağlayıcı başlatılamadı")
        
        btn_frame = tk.Frame(dialog, bg="#f8f9fa")
        btn_frame.pack(pady=10)
        tk.Button(btn_frame, text="💾 Kaydet", command=save_keys,
                  font=("Arial", 11), bg="#27ae60", fg="white", padx=20).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="İptal", command=dialog.destroy,
                  font=("Arial", 11), bg="#e74c3c", fg="white", padx=20).pack(side=tk.LEFT, padx=5)

    def switch_ai_provider(self):
        """Ollama Cloud, Cohere, Groq ve NVIDIA NIM arasında geçiş - diskten model okuma"""
        if not hasattr(self.data_loader, 'ai_assistant'):
            messagebox.showwarning("Uyarı", "AI asistanı başlatılamadı!")
            return

        current = self.data_loader.ai_assistant.client_preference

        # Her iki yönde de diskten taze oku
        fresh_keys = self.data_loader.ai_assistant.load_api_keys()
        self.data_loader.ai_assistant.api_keys = fresh_keys

        # Üç seçenek: Ollama Cloud -> Cohere -> Groq -> Ollama
        if current == "ollama":
            # Ollama'dan Cohere'ye geç
            if not self.data_loader.ai_assistant.cohere_client:
                messagebox.showinfo("Bilgi", "Cohere sağlayıcısı kullanılamıyor.")
                return
            new_pref = "cohere"
            new_provider = "Cohere"
            new_model = fresh_keys.get("cohere_model", "command-a-03-2025").strip()
            self.data_loader.ai_assistant.cohere_model = new_model
        elif current == "cohere":
            # Cohere'den Groq'a geç
            if not self.data_loader.ai_assistant.groq_client:
                messagebox.showinfo("Bilgi", "Groq sağlayıcısı kullanılamıyor.")
                return
            new_pref = "groq"
            new_provider = "Groq"
            new_model = fresh_keys.get("groq_model", "llama-3.1-8b-instant").strip()
            self.data_loader.ai_assistant.groq_model = new_model
        elif current == "groq":
            # Groq'tan NVIDIA NIM'e geç
            if not self.data_loader.ai_assistant.nim_client:
                messagebox.showinfo("Bilgi", "NVIDIA NIM sağlayıcısı kullanılamıyor.")
                return
            new_pref = "nim"
            new_provider = "NVIDIA NIM"
            new_model = fresh_keys.get("nim_model", "").strip() or "meta/llama-3.1-8b-instruct"
            self.data_loader.ai_assistant.nim_model = new_model
        elif current == "nim":
            # NVIDIA NIM'den Ollama'ya geç
            if not self.data_loader.ai_assistant.ollama_client:
                messagebox.showinfo("Bilgi", "Ollama Cloud sağlayıcısı kullanılamıyor.")
                return
            new_pref = "ollama"
            new_provider = "Ollama Cloud"
            new_model = fresh_keys.get("ollama_model", "").strip()
            self.data_loader.ai_assistant.ollama_model = new_model
        else:
            messagebox.showinfo("Bilgi", "Geçersiz sağlayıcı.")
            return

        self.data_loader.ai_assistant.client_preference = new_pref

        # SAĞLAYICI BİLGİSİ GÜNCELLE
        self.api_status_label.config(
            text=f"✓ {new_provider}",
            fg="#27ae60"
        )

    def show_personalization(self):
        """Mevcut öğrenme istatistiklerinden kelime başarı oranlarıyla sıralama gösterir."""
        if not self.entries:
            messagebox.showwarning("Uyarı", "Önce bir dosya yükleyin.")
            return
        stats = getattr(getattr(self, "learning_stats", None), "stats", None) or {}
        engine = PersonalizationEngine(stats)
        words = [entry.english for entry in self.entries if hasattr(entry, "english")]
        ranked = engine.rank(words)
        lines = ["🎯 ML Kişiselleştirme (offline, öğrenme istatistiklerinden)"]
        if not ranked:
            lines.append("İstatistik bulunamadı; sıralama yok.")
        for word in ranked:
            score = engine.score(word)
            if score is None:
                lines.append(f"- {word} (veri yok)")
            else:
                lines.append(f"- {word} (başarı: {score:.0%})")
        messagebox.showinfo("ML Kişiselleştirme", "\n".join(lines))

    def speak_first_entry(self):
        """İlk yüklenen kelimenin anlamını sistem TTS ile okur."""
        if not self.entries:
            messagebox.showwarning("Uyarı", "Önce bir dosya yükleyin.")
            return
        entry = self.entries[0]
        text = getattr(entry, "turkish", "") or ""
        if not text:
            text = getattr(entry, "english", "") or ""
        if not text:
            return
        tts = TTSManager()
        if not tts.speak(text):
            messagebox.showwarning(
                "Uyarı",
                "Sesli okuma için sistem TTS komutu bulunamadı (espeak veya say gerekir).",
            )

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
                pass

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
                pass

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
                pass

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

    def load_file(self):
        file_path = filedialog.askopenfilename(
            title="Kelime dosyasını seçin",
            filetypes=[("TOML files", "*.toml"), ("Anki CSV", "*.csv"), ("Quizlet TXT", "*.txt")]
        )
        if not file_path:
            return
        lower = file_path.lower()
        if lower.endswith(".csv"):
            self.load_anki_csv_file(file_path)
            return
        if lower.endswith(".txt"):
            self.load_quizlet_txt_file(file_path)
            return
        if not self._is_valid_kelime_toml_format(file_path):
            messagebox.showerror(
                "Hata",
                "Seçilen dosya kelimeler.toml formatında değil.\n\n"
                "Lütfen sadece kelimeler.toml formatındaki dosyaları seçin."
            )
            return
        self.load_specific_file(file_path)

    def load_anki_csv_file(self, file_path):
        """Anki CSV dosyasını kelime listesine yükler."""
        try:
            entries = self.data_loader.load_entries_from_anki_csv(file_path)
        except (OSError, ValueError) as e:
            messagebox.showerror("Hata", f"Anki CSV dosyasından kelime yüklenemedi:\n{e}")
            return
        if not entries:
            messagebox.showwarning("Uyarı", "Anki CSV dosyasında geçerli kelime bulunamadı.")
            return
        self.entries = entries
        self.last_file_path = file_path
        self.save_recent_file(file_path)
        self.on_file_loaded_success()

    def load_quizlet_txt_file(self, file_path):
        """Quizlet TXT dosyasını kelime listesine yükler."""
        try:
            entries = self.data_loader.load_entries_from_quizlet_txt(file_path)
        except (OSError, ValueError) as e:
            messagebox.showerror("Hata", f"Quizlet TXT dosyasından kelime yüklenemedi:\n{e}")
            return
        if not entries:
            messagebox.showwarning("Uyarı", "Quizlet TXT dosyasında geçerli kelime bulunamadı.")
            return
        self.entries = entries
        self.last_file_path = file_path
        self.save_recent_file(file_path)
        self.on_file_loaded_success()

    def load_specific_file(self, file_path: str) -> None:
        """Belirtilen dosya yolundan kelime dosyasını yükler"""
        if file_path and os.path.exists(file_path):
            def on_file_loaded(success):
                if success:
                    # WordDataLoader'dan MainApp'e veri aktar
                    self.entries = self.data_loader.entries
                    self.last_file_path = file_path
                    self.on_file_loaded_success()
            
            self.data_loader.load_from_toml_file(file_path, parent_window=self.root, on_complete=on_file_loaded)

    def on_file_loaded_success(self):
        file_name = os.path.basename(self.last_file_path) if self.last_file_path else "Bilinmeyen dosya"
        self.file_status_label.config(
            text=f"✅ {len(self.entries)} kelime yüklendi: {file_name}",
            fg="#27ae60"
        )
        self.dict_button.config(state="normal")
        self.ai_features_button.config(state="normal")
        # STATS-FIX: Dosya bazlı istatistik takibi - yeni dosya için istatistik dosyasını güncelle
        self.learning_stats.set_current_toml_file(self.last_file_path)
        messagebox.showinfo("Başarılı", f"{len(self.entries)} kelime başarıyla yüklendi!")


    def auto_load_last_file(self):
        if self.last_file_path and os.path.exists(self.last_file_path):
            self.load_specific_file(self.last_file_path)
        else:
            # Son dosya yoksa otomatik olarak kelimeler.toml yüklemeyi dene
            logger.info("Son dosya bulunamadı, otomatik yükleniyor...")
            if self.data_loader.load_file_automatically():
                self.entries = self.data_loader.entries
                # Otomatik yüklenen dosyayı last_file_path olarak kaydet
                filepath = data_path("kelimeler.toml")
                self.last_file_path = filepath
                self.save_last_file_path(filepath)
                # STATS-FIX: Dosya bazlı istatistik takibi - otomatik yüklenen dosya için stats güncelle
                self.learning_stats.set_current_toml_file(filepath)
                self.on_file_loaded_success()
                logger.info(f"✅ Otomatik yükleme: {len(self.entries)} kelime")
            else:
                logger.info("ℹ️ Otomatik yüklemek için dosya bulunamadı")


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
        if not ai:
            return False
        has_provider = getattr(ai, "has_available_provider", None)
        if callable(has_provider):
            return has_provider()
        return bool(ai.cohere_client or ai.ollama_client or ai.groq_client or ai.nim_client)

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
