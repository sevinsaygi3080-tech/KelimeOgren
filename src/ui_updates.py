"""Kelime Öğren - uygulama içi güncelleme denetimi arayüzü (mixin)."""

import subprocess  # nosec B404
import sys
import tkinter as tk
from tkinter import messagebox, ttk

from .update_checker import (
    UpdateChecker,
    appimage_path,
    current_version,
    installed_package_type,
)


class UiUpdatesMixin:
    def check_for_updates(self):
        """En son sürümü denetler; varsa delta güncelleme önerir."""
        checker = UpdateChecker(self.root)

        def on_result(result):
            if not result.get("ok"):
                messagebox.showerror(
                    "Güncelleme",
                    "Güncelleme denetimi başarısız:\n%s" % result.get("error", "bilinmeyen hata"),
                )
                return
            info = result.get("info") or {}
            if not result.get("available"):
                messagebox.showinfo("Güncelleme", "Uygulama güncel (v%s)." % current_version())
                return

            tag = info.get("tag") or "yeni sürüm"
            notes = (info.get("body") or "").strip()
            if not notes:
                notes = "Sürüm notu bulunamadı."
            if not messagebox.askyesno(
                "Güncelleme",
                "Yeni sürüm %s mevcut (şu an v%s).\n\nSürüm notları:\n%s\n\nİndirmek ve güncellemek ister misiniz?"
                % (tag, current_version(), notes),
            ):
                return

            if installed_package_type() in ("deb", "generic"):
                UpdateChecker.open_download_page(info)
                messagebox.showinfo("Güncelleme", "Yeni sürüm tarayıcıda açıldı. İndirip kurun.")
                return

            progress_win = tk.Toplevel(self.root)
            progress_win.title("Güncelleme")
            progress_win.transient(self.root)
            progress_win.resizable(False, False)
            tk.Label(
                progress_win,
                text="Delta güncelleme indiriliyor...",
                font=("Arial", 10),
                padx=20,
                pady=10,
                wraplength=420,
                justify="left",
            ).pack()

            progress_var = tk.DoubleVar(value=0.0)
            progress_bar = ttk.Progressbar(
                progress_win,
                variable=progress_var,
                maximum=100,
                length=320,
                mode="determinate",
            )
            progress_bar.pack(padx=20, pady=10)

            status_var = tk.StringVar(value="")
            tk.Label(
                progress_win,
                textvariable=status_var,
                font=("Arial", 9),
                padx=20,
                pady=5,
            ).pack()

            cancelled = False

            def should_cancel():
                return cancelled

            def do_cancel():
                nonlocal cancelled
                cancelled = True
                cancel_button.config(state="disabled")

            cancel_button = tk.Button(progress_win, text="İptal", command=do_cancel)
            cancel_button.pack(pady=5)

            indeterminate = False

            def on_progress(downloaded, total):
                nonlocal indeterminate
                try:
                    mb = downloaded / (1024 * 1024)
                    if total and total > 0:
                        if indeterminate:
                            progress_bar.stop()
                            progress_bar.config(mode="determinate", maximum=100)
                            indeterminate = False
                        progress_var.set(downloaded * 100.0 / total)
                        status_var.set("%.1f MB / %.1f MB" % (mb, total / (1024 * 1024)))
                    else:
                        if not indeterminate:
                            progress_bar.config(mode="indeterminate")
                            progress_bar.start(10)
                            indeterminate = True
                        status_var.set("%.1f MB indirildi" % mb)
                    progress_win.update_idletasks()
                except tk.TclError:
                    pass  # ignore intentionally

            def on_done(success, message):
                self._handle_update_done(progress_win, info, success, message)

            checker.apply_update(info, on_done=on_done, on_progress=on_progress, should_cancel=should_cancel)

        checker.check_async(on_result)

    def _handle_update_done(self, progress_win, info, success, message):
        try:
            if progress_win is not None:
                progress_win.destroy()
        except tk.TclError:
            pass  # ignore intentionally
        if message == "Güncelleme iptal edildi.":
            messagebox.showinfo("Güncelleme", message)
            return
        if success:
            in_place = message.startswith("Güncelleme kuruldu:")
            if in_place and messagebox.askyesno(
                "Güncelleme",
                message + "\nYeni sürümü hemen etkinleştirmek için yeniden başlatılsın mı?",
            ):
                self._restart_after_update()
                return
            if in_place:
                messagebox.showinfo("Güncelleme", message)
            else:
                self._finish_staged_update(message)
        else:
            UpdateChecker.open_release_page(info)
            messagebox.showwarning("Güncelleme", "%s\nTarayıcıdan indirme sayfası açıldı." % message)

    def _finish_staged_update(self, message):
        """İndirilen .new dosyasını kurar; Windows'ta yardımcı süreçle değiştirir."""
        new_file = message.split(": ", 1)[-1]
        if sys.platform.startswith("win"):
            if messagebox.askyesno(
                "Güncelleme",
                "Yeni sürüm kurulacak. Uygulama kapanıp yeniden başlatılacak. Devam edilsin mi?",
            ):
                try:
                    subprocess.Popen(  # nosec B603
                        [new_file, "--finish-update", sys.executable], close_fds=True
                    )
                except OSError:
                    pass  # ignore intentionally
                else:
                    try:
                        self.root.destroy()
                    except tk.TclError:
                        pass  # ignore intentionally
                    return
        messagebox.showinfo(
            "Güncelleme",
            message
            + "\n\nKurulum için uygulamayı kapatın, bu dosyayı mevcut uygulama "
            "dosyasının üzerine taşıyın (.new ekini kaldırın) ve çalıştırın.",
        )

    def _restart_after_update(self):
        """Güncelleme sonrası uygulamayı yeniden başlatır."""
        target = appimage_path() or sys.executable
        if not target:
            return
        try:
            subprocess.Popen([target], close_fds=True)  # nosec B603
        except Exception as exc:
            from .common import logger

            logger.warning("Yeniden başlatma başarısız: %s", exc)
            messagebox.showwarning(
                "Güncelleme", "Yeniden başlatma başarısız oldu. Lütfen uygulamayı manuel kapatıp açın."
            )
            return
        try:
            self.root.destroy()
        except tk.TclError:
            pass  # ignore intentionally
