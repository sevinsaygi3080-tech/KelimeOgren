"""Kelime Öğren - son dosya, oturum ve yedekleme işlemleri (mixin)."""

import json
import os
import time
import tkinter as tk
from tkinter import messagebox

import tomllib

from .common import data_path, fit_window_to_screen, logger
from .recent_files import _atomic_text_write


class UiBackupMixin:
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
            _atomic_text_write(data_path("last_opened_file.txt"), file_path)
        except Exception as e:
            logger.error(f"Son dosya kaydedilemedi: {e}")

    def load_ui_settings(self):
        """Tema ve pencere ayarlarını yükler."""
        settings = {}
        try:
            path = data_path("ui_settings.toml")
            if os.path.exists(path):
                with open(path, "rb") as f:
                    settings = tomllib.load(f) or {}
        except Exception as e:
            logger.error(f"UI ayarları yüklenemedi: {e}")
        if "dark_mode" not in settings:
            try:
                with open(os.path.join(os.path.expanduser("~"), ".kelimeogren_theme"), encoding="utf-8") as f:
                    settings["dark_mode"] = f.read().strip() == "dark"
            except OSError:
                pass  # ignore intentionally
        return settings

    def save_ui_settings(self):
        """Tema ve pencere ayarlarını kaydeder."""
        try:
            settings = {
                "dark_mode": bool(getattr(self, "dark_mode", False)),
                "window_state": self.root.state(),
                "window_geometry": self.root.geometry(),
            }
            path = data_path("ui_settings.toml")
            import tempfile
            fd, tmp_path = tempfile.mkstemp(
                dir=os.path.dirname(path) or ".", suffix=".tmp"
            )
            try:
                try:
                    import tomli_w
                    with os.fdopen(fd, "wb") as f:
                        tomli_w.dump(settings, f)
                        f.flush()
                        os.fsync(f.fileno())
                except ImportError:
                    with os.fdopen(fd, "w", encoding="utf-8") as f:
                        for key, value in settings.items():
                            f.write(f"{key} = {json.dumps(value, ensure_ascii=False)}\n")
                        f.flush()
                        os.fsync(f.fileno())
                os.replace(tmp_path, path)
            except Exception:
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
                raise
        except Exception as e:
            logger.error(f"UI ayarları kaydedilemedi: {e}")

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
        fit_window_to_screen(win, 480, 380)
        win.configure(bg="#f8f9fa")
        tk.Label(win, text="Geri Yüklenecek Yedeği Seçin",
                 font=("Arial", 13, "bold"), bg="#f8f9fa").pack(pady=12)
        tk.Label(
            win,
            text="Mevcut kelime ve istatistik dosyalarının üzerine yazılır.\nAPI anahtarları korunur.",
            font=("Arial", 9), bg="#f8f9fa", fg="#7f8c8d", justify="center",
        ).pack()
        listbox = tk.Listbox(win, font=("Arial", 10), height=10)
        backup_infos = [self.backup_manager.get_backup_info(name) for name in backups]
        for info in backup_infos:
            label = info["name"]
            details = []
            if info["backup_time"]:
                details.append(info["backup_time"])
            if info["file_count"] is not None:
                details.append(f"{info['file_count']} dosya")
            if info["size_bytes"]:
                details.append(f"{info['size_bytes'] // 1024} KB")
            if details:
                label += "  (" + ", ".join(details) + ")"
            listbox.insert(tk.END, label)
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
                # Geri yükleme öncesi mevcut durumu güvenli yedeğe al
                try:
                    self.auto_backup(reschedule=False)
                except Exception as backup_error:
                    logger.warning(f"Geri yükleme öncesi güvenlik yedeği alınamadı: {backup_error}")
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

