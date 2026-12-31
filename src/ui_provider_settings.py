"""Kelime Öğren - API anahtarı, sağlayıcı ve model ayarları (mixin)."""

import re
import tkinter as tk
from tkinter import messagebox, ttk

from .common import logger


class UiProviderSettingsMixin:
    PROVIDER_DISPLAY = {
        "ollama": "Ollama Cloud",
        "cohere": "Cohere",
        "groq": "Groq",
        "nim": "NVIDIA NIM",
    }
    PROVIDER_DEFAULT_MODELS = {
        "ollama": "glm-5.3-flash:cloud",
        "cohere": "command-a-03-2025",
        "groq": "llama-3.1-8b-instruct",
        "nim": "meta/llama-3.1-8b-instruct",
    }
    PROVIDER_LINKS = {
        "ollama": "🔗 API key: https://ollama.com/settings  |  Kurulum: pip install ollama",
        "cohere": "🔗 API key: https://dashboard.cohere.com/api-keys",
        "groq": "🔗 API key: https://console.groq.com/keys",
        "nim": "🔗 API key: https://build.nvidia.com/  (OpenAI uyumlu endpoint)",
    }

    def _refresh_ai_status_label(self) -> None:
        assistant = getattr(self.data_loader, "ai_assistant", None)
        if not assistant or not hasattr(self, "api_status_label"):
            return
        check = getattr(self, "_has_ai_client", None)
        if callable(check) and not check():
            return
        self.api_status_label.config(
            text=f"✓ {assistant.provider_model_label(assistant.client_preference)}",
            fg="#27ae60",
        )

    def set_api_key(self):
        """API key, sağlayıcı ve model ayarlarını yöneten dialog."""
        dialog = tk.Toplevel(self.root)
        dialog.title("🔑 AI Ayarları")
        dialog.configure(bg="#f8f9fa")
        dialog.transient(self.root)
        dialog.grab_set()

        tk.Label(dialog, text="🔑 AI Sağlayıcı ve Model Ayarları",
                 font=("Arial", 14, "bold"), bg="#f8f9fa", fg="#2c3e50").pack(pady=(15, 5))
        tk.Label(dialog, text="API key girin, kullanmak istediğiniz sağlayıcıyı ve modeli seçin.",
                 font=("Arial", 10), bg="#f8f9fa", fg="#7f8c8d").pack(pady=(0, 10))

        # Alt kısım (durum + butonlar) her ekran yüksekliğinde görünür kalsın
        status_var = tk.StringVar(value="")
        status_label = tk.Label(dialog, textvariable=status_var,
                                font=("Arial", 10), bg="#f8f9fa", fg="#27ae60")
        status_label.pack(side=tk.BOTTOM, pady=5)
        btn_frame = tk.Frame(dialog, bg="#f8f9fa")
        btn_frame.pack(side=tk.BOTTOM, pady=10)

        # Sağlayıcı alanları kayan bir gövdede; küçük ekranlarda kırpılmaz
        body = tk.Frame(dialog, bg="#f8f9fa")
        body.pack(fill="both", expand=True)
        canvas = tk.Canvas(body, bg="#f8f9fa", highlightthickness=0, bd=0)
        scrollbar = ttk.Scrollbar(body, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill="y")
        canvas.pack(side=tk.LEFT, fill="both", expand=True)
        content = tk.Frame(canvas, bg="#f8f9fa")
        canvas_window = canvas.create_window((0, 0), window=content, anchor="nw")
        content.bind(
            "<Configure>",
            lambda _e: canvas.configure(scrollregion=canvas.bbox("all")),
        )
        canvas.bind(
            "<Configure>",
            lambda e: canvas.itemconfigure(canvas_window, width=e.width),
        )

        assistant = self.data_loader.ai_assistant
        current_provider = (getattr(assistant, "client_preference", "") or "ollama").lower()
        if current_provider not in self.PROVIDER_DISPLAY:
            current_provider = "ollama"

        active_frame = tk.LabelFrame(content, text="Aktif Sağlayıcı",
                                     font=("Arial", 10, "bold"), bg="#f8f9fa", padx=10, pady=6)
        active_frame.pack(fill="x", padx=20, pady=5)
        active_provider_var = tk.StringVar(value=current_provider)
        for key in self.PROVIDER_DISPLAY:
            tk.Radiobutton(
                active_frame, text=self.PROVIDER_DISPLAY[key],
                variable=active_provider_var, value=key,
                font=("Arial", 9), bg="#f8f9fa"
            ).pack(side=tk.LEFT, padx=4)

        key_vars = {}
        model_vars = {}
        current_keys = {
            key: getattr(assistant, f"{key}_api_key", "") for key in self.PROVIDER_DISPLAY
        }
        for key in self.PROVIDER_DISPLAY:
            frame = tk.LabelFrame(
                content, text=self.PROVIDER_DISPLAY[key],
                font=("Arial", 10, "bold"), bg="#f8f9fa", padx=10, pady=6
            )
            frame.pack(fill="x", padx=20, pady=4)

            tk.Label(frame, text="API Key:", font=("Arial", 10), bg="#f8f9fa").pack(anchor="w")
            key_var = tk.StringVar()
            if current_keys[key]:
                key_var.set("*" * min(len(current_keys[key]), 20) + "...")
            tk.Entry(frame, textvariable=key_var, font=("Arial", 10),
                     show="*", width=55).pack(fill="x", pady=(2, 4))

            tk.Label(frame, text="Model:", font=("Arial", 10), bg="#f8f9fa").pack(anchor="w")
            current_model = (
                getattr(assistant, f"{key}_model", "")
                or self.PROVIDER_DEFAULT_MODELS[key]
            )
            model_var = tk.StringVar(value=current_model)
            tk.Entry(frame, textvariable=model_var, font=("Arial", 10),
                     width=55).pack(fill="x", pady=(2, 4))

            tk.Label(frame, text=self.PROVIDER_LINKS[key],
                     font=("Arial", 8), bg="#f8f9fa", fg="#3498db").pack(anchor="w")

            key_vars[key] = key_var
            model_vars[key] = model_var

        dialog.update_idletasks()
        canvas.configure(height=content.winfo_reqheight())
        dialog.update_idletasks()
        screen_w = dialog.winfo_screenwidth()
        screen_h = dialog.winfo_screenheight()
        width = min(max(dialog.winfo_reqwidth(), 580), max(320, screen_w - 40))
        height = min(dialog.winfo_reqheight(), max(360, screen_h - 80))
        x = max(0, (screen_w - width) // 2)
        y = max(0, (screen_h - height) // 2)
        dialog.geometry(f"{width}x{height}+{x}+{y}")

        def _is_masked_placeholder(value: str) -> bool:
            if not value or not value.strip():
                return True
            return bool(re.fullmatch(r"\*{5,}(?:\.\.\.)?", value.strip()))

        def save_keys():
            new_keys = {}
            for key in self.PROVIDER_DISPLAY:
                value = key_vars[key].get().strip()
                if _is_masked_placeholder(value):
                    value = current_keys[key]
                new_keys[key] = value

            if not any(new_keys.values()):
                messagebox.showwarning("Uyarı", "En az bir API key girmelisiniz!", parent=dialog)
                return

            new_models = {
                key: model_vars[key].get().strip() or self.PROVIDER_DEFAULT_MODELS[key]
                for key in self.PROVIDER_DISPLAY
            }
            selected_provider = active_provider_var.get().strip().lower()
            if selected_provider not in self.PROVIDER_DISPLAY:
                selected_provider = "ollama"

            if not new_keys.get(selected_provider):
                messagebox.showwarning(
                    "Uyarı",
                    f"Seçili sağlayıcı ({self.PROVIDER_DISPLAY[selected_provider]}) için API key girin.",
                    parent=dialog,
                )
                return

            api_keys = assistant.load_api_keys()
            for key in self.PROVIDER_DISPLAY:
                api_keys[key] = new_keys[key]
                api_keys[f"{key}_model"] = new_models[key]
            api_keys["provider"] = selected_provider
            if not assistant.save_api_keys(api_keys):
                messagebox.showerror(
                    "Hata", "Ayarlar kaydedilemedi. Log dosyasını kontrol edin.", parent=dialog
                )
                return

            for key in self.PROVIDER_DISPLAY:
                setattr(assistant, f"{key}_api_key", new_keys[key])
                setattr(assistant, f"{key}_model", new_models[key])
            assistant.select_provider(selected_provider)

            for key in self.PROVIDER_DISPLAY:
                getattr(assistant, f"_init_{key}_client")()
            assistant._validate_provider_model_compatibility()
            self.explanation_viewer.set_ai_assistant(assistant)

            parts = [
                self.PROVIDER_DISPLAY[key]
                for key in self.PROVIDER_DISPLAY
                if getattr(assistant, f"{key}_client", None)
            ]
            if parts:
                self._refresh_ai_status_label()
                active_text = assistant.provider_model_label(assistant.client_preference)
                status_var.set(f"✅ Kaydedildi: {', '.join(parts)}")
                messagebox.showinfo(
                    "Başarılı",
                    f"API key ve model ayarları kaydedildi!\nAktif: {active_text}",
                    parent=dialog,
                )
                try:
                    dialog.grab_release()
                except tk.TclError:
                    pass  # ignore intentionally
                dialog.destroy()
            else:
                if hasattr(self, "api_status_label"):
                    self.api_status_label.config(text="API Hatası", fg="#e74c3c")
                status_var.set("❌ Hiçbir sağlayıcı başlatılamadı")

        tk.Button(btn_frame, text="💾 Kaydet", command=save_keys,
                  font=("Arial", 11), bg="#27ae60", fg="white", padx=20).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="İptal", command=dialog.destroy,
                  font=("Arial", 11), bg="#e74c3c", fg="white", padx=20).pack(side=tk.LEFT, padx=5)

    def switch_ai_provider(self):
        """Kayıtlı sağlayıcılar arasında sırayla geçiş yapar."""
        if not hasattr(self.data_loader, "ai_assistant"):
            messagebox.showwarning("Uyarı", "AI asistanı başlatılamadı!")
            return

        assistant = self.data_loader.ai_assistant
        fresh_keys = assistant.load_api_keys()
        assistant.api_keys = fresh_keys

        order = assistant.PROVIDER_FALLBACK_ORDER
        current = (assistant.client_preference or "ollama").lower()
        start = order.index(current) + 1 if current in order else 0
        for new_pref in order[start:] + order[:start]:
            if getattr(assistant, f"{new_pref}_client", None):
                break
        else:
            messagebox.showinfo("Bilgi", "Kullanılabilecek başka sağlayıcı yok.")
            return

        model_attr = f"{new_pref}_model"
        new_model = (
            (fresh_keys.get(model_attr, "") or "").strip()
            or self.PROVIDER_DEFAULT_MODELS[new_pref]
        )
        setattr(assistant, model_attr, new_model)
        assistant.select_provider(new_pref)

        fresh_keys["provider"] = new_pref
        if not assistant.save_api_keys(fresh_keys):
            logger.error("Sağlayıcı tercihi kaydedilemedi")

        self._refresh_ai_status_label()
