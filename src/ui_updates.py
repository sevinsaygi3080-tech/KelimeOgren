"""Kelime Öğren - uygulama içi güncelleme denetimi arayüzü (mixin)."""

import tkinter as tk
from tkinter import messagebox

from .update_checker import UpdateChecker, current_version, is_appimage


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
            if not messagebox.askyesno(
                "Güncelleme",
                "Yeni sürüm %s mevcut (şu an v%s).\nGüncellemek ister misiniz?" % (tag, current_version()),
            ):
                return

            if not is_appimage():
                UpdateChecker.open_release_page(info)
                messagebox.showinfo("Güncelleme", "Yeni sürüm tarayıcıda açıldı. İndirip kurun.")
                return

            progress_win = tk.Toplevel(self.root)
            progress_win.title("Güncelleme")
            progress_win.transient(self.root)
            progress_win.resizable(False, False)
            progress_label = tk.Label(
                progress_win,
                text="Delta güncelleme indiriliyor...",
                font=("Arial", 10),
                padx=20,
                pady=15,
                wraplength=420,
                justify="left",
            )
            progress_label.pack()

            def progress_cb(text):
                try:
                    progress_label.config(text=text[:200])
                except tk.TclError:
                    pass

            def on_done(success, message):
                try:
                    progress_win.destroy()
                except tk.TclError:
                    pass
                if success:
                    messagebox.showinfo("Güncelleme", message + "\nUygulamayı kapatıp yeni dosyayı çalıştırın.")
                else:
                    UpdateChecker.open_release_page(info)
                    messagebox.showwarning("Güncelleme", "%s\nTarayıcıdan indirme sayfası açıldı." % message)

            checker.apply_delta_update(info, on_done=on_done, progress_cb=progress_cb)
