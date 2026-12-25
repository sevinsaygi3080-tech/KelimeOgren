"""Kelime Öğren - API anahtarı ve sağlayıcı ayarları (mixin)."""

import os
import re
import tkinter as tk
from tkinter import messagebox

from .common import data_path, logger


class UiProviderSettingsMixin:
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
