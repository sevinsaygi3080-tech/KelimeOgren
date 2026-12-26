"""Kelime Öğren - API anahtarı, sağlayıcı ve model ayarları (mixin)."""

import os
import re
import tkinter as tk
from tkinter import messagebox

from .common import data_path, logger


class UiProviderSettingsMixin:
    PROVIDER_DISPLAY = {
        "ollama": "Ollama Cloud",
        "cohere": "Cohere",
        "groq": "Groq",
        "nim": "NVIDIA NIM",
    }
    PROVIDER_MODEL_ATTRS = {
        "ollama": "ollama_model",
        "cohere": "cohere_model",
        "groq": "groq_model",
        "nim": "nim_model",
    }
    PROVIDER_DEFAULT_MODELS = {
        "ollama": "glm-5.3-flash:cloud",
        "cohere": "command-a-03-2025",
        "groq": "llama-3.1-8b-instant",
        "nim": "meta/llama-3.1-8b-instruct",
    }
    PROVIDER_KEY_ATTRS = {
        "ollama": "ollama_api_key",
        "cohere": "cohere_api_key",
        "groq": "groq_api_key",
        "nim": "nim_api_key",
    }
    PROVIDER_LINKS = {
        "ollama": "🔗 API key: https://ollama.com/settings  |  Kurulum: pip install ollama",
        "cohere": "🔗 API key: https://dashboard.cohere.com/api-keys",
        "groq": "🔗 API key: https://console.groq.com/keys",
        "nim": "🔗 API key: https://build.nvidia.com/  (OpenAI uyumlu endpoint)",
    }

    def _provider_status_text(self, provider_key: str) -> str:
        assistant = getattr(self.data_loader, "ai_assistant", None)
        key = (provider_key or "").strip().lower()
        label = self.PROVIDER_DISPLAY.get(key, key.upper() or "Bilinmeyen")
        attr = self.PROVIDER_MODEL_ATTRS.get(key, "")
        model = getattr(assistant, attr, "") if assistant and attr else ""
        return f"{label} | {model}" if model else label

    def _refresh_ai_status_label(self) -> None:
        assistant = getattr(self.data_loader, "ai_assistant", None)
        if not assistant or not hasattr(self, "api_status_label"):
            return
        check = getattr(self, "_has_ai_client", None)
        if callable(check) and not check():
            return
        self.api_status_label.config(
            text=f"✓ {self._provider_status_text(assistant.client_preference)}",
            fg="#27ae60",
        )

    def set_api_key(self):
        """API key, sağlayıcı ve model ayarlarını yöneten dialog."""
        dialog = tk.Toplevel(self.root)
        dialog.title("🔑 AI Ayarları")
        dialog.geometry("580x860")
        dialog.configure(bg="#f8f9fa")
        dialog.transient(self.root)
        dialog.grab_set()

        tk.Label(dialog, text="🔑 AI Sağlayıcı ve Model Ayarları",
                 font=("Arial", 14, "bold"), bg="#f8f9fa", fg="#2c3e50").pack(pady=(15, 5))
        tk.Label(dialog, text="API key girin, kullanmak istediğiniz sağlayıcıyı ve modeli seçin.",
                 font=("Arial", 10), bg="#f8f9fa", fg="#7f8c8d").pack(pady=(0, 10))

        assistant = self.data_loader.ai_assistant
        current_provider = (getattr(assistant, "client_preference", "") or "ollama").lower()
        if current_provider not in self.PROVIDER_DISPLAY:
            current_provider = "ollama"

        active_frame = tk.LabelFrame(dialog, text="Aktif Sağlayıcı",
                                     font=("Arial", 10, "bold"), bg="#f8f9fa", padx=10, pady=6)
        active_frame.pack(fill="x", padx=20, pady=5)
        active_provider_var = tk.StringVar(value=current_provider)
        for key in ("ollama", "cohere", "groq", "nim"):
            tk.Radiobutton(
                active_frame, text=self.PROVIDER_DISPLAY[key],
                variable=active_provider_var, value=key,
                font=("Arial", 9), bg="#f8f9fa"
            ).pack(side=tk.LEFT, padx=4)

        key_vars = {}
        model_vars = {}
        current_keys = {
            key: getattr(assistant, attr, "") for key, attr in self.PROVIDER_KEY_ATTRS.items()
        }
        for key in ("groq", "ollama", "cohere", "nim"):
            frame = tk.LabelFrame(
                dialog, text=self.PROVIDER_DISPLAY[key],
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
                getattr(assistant, self.PROVIDER_MODEL_ATTRS[key], "")
                or self.PROVIDER_DEFAULT_MODELS[key]
            )
            model_var = tk.StringVar(value=current_model)
            tk.Entry(frame, textvariable=model_var, font=("Arial", 10),
                     width=55).pack(fill="x", pady=(2, 4))

            tk.Label(frame, text=self.PROVIDER_LINKS[key],
                     font=("Arial", 8), bg="#f8f9fa", fg="#3498db").pack(anchor="w")

            key_vars[key] = key_var
            model_vars[key] = model_var

        status_var = tk.StringVar(value="")
        status_label = tk.Label(dialog, textvariable=status_var,
                                font=("Arial", 10), bg="#f8f9fa", fg="#27ae60")
        status_label.pack(pady=5)

        def _is_masked_placeholder(value: str) -> bool:
            if not value or not value.strip():
                return True
            return bool(re.fullmatch(r"\*{5,}(?:\.\.\.)?", value.strip()))

        def save_keys():
            new_keys = {}
            for key in ("groq", "ollama", "cohere", "nim"):
                value = key_vars[key].get().strip()
                if _is_masked_placeholder(value):
                    value = current_keys[key]
                new_keys[key] = value

            if not any(new_keys.values()):
                messagebox.showwarning("Uyarı", "En az bir API key girmelisiniz!", parent=dialog)
                return

            new_models = {
                key: model_vars[key].get().strip() or self.PROVIDER_DEFAULT_MODELS[key]
                for key in ("groq", "ollama", "cohere", "nim")
            }
            selected_provider = active_provider_var.get().strip().lower()
            if selected_provider not in self.PROVIDER_DISPLAY:
                selected_provider = "ollama"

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
                    parent=dialog,
                )
                return

            existing = {}
            try:
                if os.path.exists(keys_file):
                    try:
                        import tomllib
                    except ImportError:
                        import tomli as tomllib
                    with open(keys_file, "rb") as f:
                        existing = tomllib.load(f)

                for key in ("groq", "ollama", "cohere", "nim"):
                    section = existing.setdefault(key, {})
                    section["api_key"] = new_keys[key]
                    section["model"] = new_models[key]

                settings = existing.setdefault("settings", {})
                settings.setdefault("max_tokens", 2048)
                settings.setdefault("temperature", 0.3)
                settings["provider"] = selected_provider

                os.makedirs(os.path.dirname(keys_file), exist_ok=True)
                with open(keys_file, "wb") as f:
                    tomli_w.dump(existing, f)
                logger.info(f"✅ API key ve model ayarları kaydedildi (TOML): {keys_file}")
            except Exception as e:
                messagebox.showerror("Hata", f"Ayarlar kaydedilemedi: {e}", parent=dialog)
                return

            for key, attr in self.PROVIDER_KEY_ATTRS.items():
                setattr(assistant, attr, new_keys[key])
            for key, attr in self.PROVIDER_MODEL_ATTRS.items():
                setattr(assistant, attr, new_models[key])
            assistant.client_preference = selected_provider
            assistant.provider = selected_provider

            assistant._init_groq_client()
            assistant._init_cohere_client()
            assistant._init_ollama_client()
            assistant._init_nim_client()
            assistant._validate_provider_model_compatibility()
            self.explanation_viewer.set_ai_assistant(assistant)

            parts = [
                self.PROVIDER_DISPLAY[key]
                for key in ("groq", "ollama", "cohere", "nim")
                if getattr(assistant, f"{key}_client", None)
            ]
            if parts:
                self._refresh_ai_status_label()
                active_text = self._provider_status_text(assistant.client_preference)
                status_var.set(f"✅ Kaydedildi: {', '.join(parts)}")
                messagebox.showinfo(
                    "Başarılı",
                    f"API key ve model ayarları kaydedildi!\nAktif: {active_text}",
                    parent=dialog,
                )
                try:
                    dialog.grab_release()
                except tk.TclError:
                    pass
                dialog.destroy()
            else:
                if hasattr(self, "api_status_label"):
                    self.api_status_label.config(text="API Hatası", fg="#e74c3c")
                status_var.set("❌ Hiçbir sağlayıcı başlatılamadı")

        btn_frame = tk.Frame(dialog, bg="#f8f9fa")
        btn_frame.pack(pady=10)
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

        order = ("ollama", "cohere", "groq", "nim")
        current = (assistant.client_preference or "ollama").lower()
        start = order.index(current) + 1 if current in order else 0
        for new_pref in order[start:] + order[:start]:
            if getattr(assistant, f"{new_pref}_client", None):
                break
        else:
            messagebox.showinfo("Bilgi", "Kullanılabilecek başka sağlayıcı yok.")
            return

        model_attr = self.PROVIDER_MODEL_ATTRS[new_pref]
        new_model = (
            (fresh_keys.get(model_attr, "") or "").strip()
            or self.PROVIDER_DEFAULT_MODELS[new_pref]
        )
        setattr(assistant, model_attr, new_model)
        assistant.client_preference = new_pref
        assistant.provider = new_pref

        try:
            assistant.api_keys = fresh_keys
            assistant.api_keys["provider"] = new_pref
            assistant.save_api_keys(assistant.api_keys)
        except (OSError, ValueError, TypeError) as e:
            logger.error(f"Sağlayıcı tercihi kaydedilemedi: {e}", exc_info=True)

        self._refresh_ai_status_label()
