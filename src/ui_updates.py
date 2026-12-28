"""Kelime Öğren - uygulama içi güncelleme denetimi arayüzü (mixin)."""

import tkinter as tk
from tkinter import messagebox

from .update_checker import (
    UpdateChecker,
    current_version,
    is_appimage,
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
                messagebox.showinfo(
                    "Güncelleme",
                    "Uygulama güncel (v%s)." % current_version(),
                )
                return

            tag = info.get("tag") or "yeni sürüm"
            wants = messagebox.askyesno(
                "Güncelleme",
                "Yeni sürüm %s mevcut (şu an v%s).\nGüncellemek ister misiniz?" % (tag, current_version()),
            )
            if not wants:
                return

            if not is_appimage():
                # AppImage değilse tarayıcıdan indirme öner
                UpdateChecker.open_release_page(info)
                messagebox.showinfo(
                    "Güncelleme",
                    "Yeni sürüm tarayıcıda açıldı. İndirip kurun.",
                )
                return

            # Delta güncelleme dene
            def on_done(success, message):
                if success:
                    messagebox.showinfo("Güncelleme", message + "\nUygulamayı kapatıp yeni dosyayı çalıştırın.")
                else:
                    # Delta başarısızsa tarayıcıya düş
                    UpdateChecker.open_release_page(info)
                    messagebox.showwarning(
                        "Güncelleme",
                        "%s\nTarayıcıdan indirme sayfası açıldı." % message,
                    )

            checker.apply_delta_update(info, on_done=on_done)
            messagebox.showinfo("Güncelleme", "Delta güncelleme indiriliyor, lütfen bekleyin...")
