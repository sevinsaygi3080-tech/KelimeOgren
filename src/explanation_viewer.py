"""Kelime Öğren - sözlük, açıklama ve tablo görüntüleyicileri."""

import difflib
import json
import os
import re
import threading
import time
import tkinter as tk
from tkinter import messagebox, scrolledtext, ttk
from typing import Optional

from .common import (
    data_path,
    logger,
)
from .cache_manager import CacheManager
from .prompts_v99 import SYSTEM_PROMPT, build_batch_prompt, build_visual_hint_prompt

class WordExplanationViewer:
    def __init__(self, parent, data_loader=None):
        self.parent = parent
        self.explanations = {}
        self.ai_assistant = None
        self.cache_manager = CacheManager()
        self.data_loader = data_loader

    def set_ai_assistant(self, ai_assistant) -> None:
        self.ai_assistant = ai_assistant


    def clean_explanation_text(self, text) -> str:
        if not text:
            return text
        text = text.replace('\r\n', '\n').replace('\r', '\n').strip()

        # TOML formatını doğal metne çevir
        lines = []
        for line in text.split('\n'):
            stripped = line.strip()
            if re.match(r'^[A-Za-z_][A-Za-z0-9_]*\s*=\s*["\']', stripped):
                # key = value formatı → sadece value
                parts = stripped.split('=', 1)
                if len(parts) == 2:
                    value = parts[1].strip().strip('"').strip("'")
                    if value:
                        lines.append(value)
                continue
            # Köşeli parantez placeholder'ları temizle
            if '[' in stripped and ']' in stripped:
                continue
            if stripped:
                lines.append(stripped)

        text = '\n'.join(lines)

        # Tekrarlanan satırları temizle
        paragraphs = re.split(r'\n\s*\n+', text)
        seen = set()
        new_pars = []
        for p in paragraphs:
            p_norm = '\n'.join([line.strip() for line in p.split('\n')]).strip()
            if not p_norm:
                continue
            if p_norm not in seen:
                seen.add(p_norm)
                new_pars.append(p_norm)
        cleaned = '\n'.join(new_pars)
        lines = []
        prev = None
        for line in cleaned.split('\n'):
            cur = line.strip()
            if cur == prev:
                continue
            lines.append(line)
            prev = cur
        return '\n'.join(lines).strip()

    def get_ai_explanation_for_word_in_context(self, word, sentence) -> str:
        word_lower = word.lower().strip()
        cache_key = "ctx_" + re.sub(r'[^\w]', '_', word_lower)

        # 1) Önce önbelleğe bak: AI kapalıyken veya çevrimdışıyken kayıtlı açıklama gösterilir
        try:
            cache = self.load_explanations_cache(self.EXPLANATION_CACHE_FILE)
            cached = cache.get(cache_key)
            if isinstance(cached, dict) and cached.get("explanation"):
                return f"{cached['explanation']}\n\n📦 Önbellekten gösteriliyor (çevrimdışı)."
        except Exception as e:
            logger.warning(f"Bağlam önbelleği okunamadı ({word}): {e}")

        prompt = f"""
        Aşağıdaki cümlede geçen '{word}' kelimesini şu formatta açıkla:
        Görsel İlişkilendirme: [Kelimeyi hatırlamak için Türk öğrencilerin anlayacağı bir görsel ipucu ver. Metafor veya hayal gücü kullan.]
        Açıklama: [Kelimenin bu cümledeki anlamı, bağlamı ve önemi hakkında 2-3 cümlelik bir açıklama yap. Dini, tarihsel veya duygusal bağlam varsa ekle.]
        Cümle: "{sentence}"
        """
        if self.ai_assistant and self.ai_assistant.has_available_provider():
            response = self.ai_assistant.make_request(prompt, max_tokens=512, system=SYSTEM_PROMPT)
            if response:
                try:
                    cache = self.load_explanations_cache(self.EXPLANATION_CACHE_FILE)
                    cache[cache_key] = {
                        "sentence": sentence or "",
                        "explanation": response,
                    }
                    self.save_explanations_cache(cache, self.EXPLANATION_CACHE_FILE)
                except Exception as e:
                    logger.warning(f"Bağlam önbelleğe kaydedilemedi ({word}): {e}")
                return response
        return "AI açıklaması alınamadı."

    def save_ai_content_auto(self, word, content, content_type="general") -> None:
        """AI içeriğini TOML dosyasına güvenle ekler.

        Triple-quote ve özel karakter sorunları json.dumps ile engellenir.
        Benzersiz section key ile duplicate section hatası önlenir.
        """
        type_to_file = {
            "core_meaning": "zaman_gezgini_analizleri.toml",
            "explanation": "ai_aciklamalar.toml",
            "quiz": "ai_quiz_icerikleri.toml",
            "story": "ai_hikaye_icerikleri.toml",
            "plan": "ai_ogrenme_planlari.toml",
            "sentence_analysis": "kelimeler.toml",
        }
        filename = data_path(type_to_file.get(content_type, "ai_uretilen_icerikler.toml"))
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        # Benzersiz section key: KELIME_unixts → duplicate imkansız
        safe_word = re.sub(r'[^A-Za-z0-9_]', '_', word.upper())
        section_key = f"{safe_word}_{int(time.time())}"
        # json.dumps: """ / \\ / \n / \t / kontrol karakterleri hepsini kaçışlar
        safe_content = json.dumps(content, ensure_ascii=False)
        try:
            file_exists = os.path.exists(filename)
            file_is_empty = file_exists and os.path.getsize(filename) == 0
            with open(filename, 'a', encoding='utf-8') as f:
                if not file_exists or file_is_empty:
                    title_map = {
                        "core_meaning": "Zaman Gezgini Analizleri",
                        "explanation": "AI Kelime Açıklamaları",
                        "quiz": "AI Quiz İçerikleri",
                        "story": "AI Hikaye İçerikleri",
                        "plan": "AI Öğrenme Planları",
                        "sentence_analysis": "AI Cümle Analizleri",
                    }
                    title = title_map.get(content_type, "AI Üretilmiş İçerikler")
                    f.write(f"# {title}\n")
                    f.write(f"# Format: TOML\n")
                    f.write(f"#\n")
                f.write(f"\n[{section_key}]\n")
                f.write(f'timestamp = "{timestamp}"\n')
                f.write(f'content = {safe_content}\n')
            logger.info(f"✅ AI içeriği kaydedildi: {filename} [{section_key}]")
            return True
        except (OSError, PermissionError) as e:
            logger.error(f"❌ AI içeriği kaydedilemedi ({content_type}): {e}")
            return False

    def save_combined_explanations(self, word, local_content, ai_content) -> bool:
        """Yerel ve AI açıklamalarını birleşik TOML dosyasına ekler."""
        invalid = {
            "Yükleniyor...",
            "Bu kelime için yerel açıklama bulunamadı.",
            "AI açıklamaları yükleniyor...",
            "AI kullanılamıyor. API key ayarlayın.",
        }
        local_valid = bool(local_content and local_content.strip()
                           and local_content not in invalid)
        ai_valid = bool(ai_content and ai_content.strip()
                           and ai_content not in invalid)
        if not local_valid and not ai_valid:
            return False
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        filename = data_path("birlesik_aciklamalar.toml")
        safe_word = re.sub(r'[^A-Za-z0-9_]', '_', word.upper())
        section_key = f"{safe_word}_{int(time.time())}"
        try:
            file_exists = os.path.exists(filename)
            file_is_empty = file_exists and os.path.getsize(filename) == 0
            with open(filename, 'a', encoding='utf-8') as f:
                if not file_exists or file_is_empty:
                    f.write("# Birleşik Açıklamalar\n")
                    f.write("# Format: TOML\n")
                    f.write("#\n")
                f.write(f"\n[{section_key}]\n")
                f.write(f'timestamp = "{timestamp}"\n')
                if local_valid:
                    f.write(f'local_content = {json.dumps(local_content, ensure_ascii=False)}\n')
                if ai_valid:
                    f.write(f'ai_content = {json.dumps(ai_content, ensure_ascii=False)}\n')
            logger.info(f"✅ Birleşik açıklama kaydedildi: {filename} [{section_key}]")
            return True
        except (OSError, PermissionError) as e:
            logger.error(f"❌ Birleşik açıklama kaydedilemedi: {e}")
            return False


    def show_ai_content_popup(self, word, sentence):
        """AI içeriğini popup pencerede göster"""
        if not self.ai_assistant:
            messagebox.showerror("Hata", "AI asistanı başlatılamadı!")
            return

        loading = tk.Toplevel(self.parent)
        loading.title("AI Yükleniyor...")
        loading.geometry("300x80")
        loading.configure(bg="#f8f9fa")
        tk.Label(loading, text="AI içeriği yükleniyor...",
                 font=("Arial", 11), bg="#f8f9fa").pack(expand=True, pady=20)
        loading.update()

        def _load_in_background():
            content = self.load_ai_enrichment(word, sentence)
            # UI güncellemesi ana thread'e
            loading.after(0, lambda c=content: _show_popup(c))

        def _show_popup(content):
            try:
                if loading.winfo_exists():
                    loading.destroy()
            except tk.TclError:
                pass

            if content:
                content_text = ""
                if content.get("visual_hint"):
                    content_text += f"Görsel İpucu: {content['visual_hint']}\n"
                if content.get("explanation"):
                    content_text += f"Açıklama:\n{content['explanation']}\n"
                if content.get("synonyms"):
                    content_text += f"Eş/Zıt Anlamlılar:\n{content['synonyms']}\n"
                if content.get("examples"):
                    content_text += "Örnek Cümleler:\n"
                    for ex in content["examples"]:
                        content_text += f"- {ex}\n"
                self.save_ai_content_auto(word, content_text, "explanation")

            popup = tk.Toplevel(self.parent)
            popup.title(f"AI: {word.capitalize()}")
            popup.geometry("600x500")
            popup.configure(bg="#f8f9fa")
            popup.rowconfigure(0, weight=1)
            popup.rowconfigure(1, weight=0)
            popup.columnconfigure(0, weight=1)

            text_frame = tk.Frame(popup, bg="#f8f9fa")
            text_frame.grid(row=0, column=0, sticky="nsew", padx=10, pady=(10, 5))

            content_display = scrolledtext.ScrolledText(text_frame, wrap=tk.WORD, font=("Arial", 11),
                                                         bg="white", fg="#2c3e50", padx=10, pady=10)
            content_display.pack(fill="both", expand=True)

            if content:
                if content.get("visual_hint"):
                    content_display.insert(tk.END, f"Görsel İpucu: {content['visual_hint']}\n\n", "bold")
                if content.get("explanation"):
                    content_display.insert(tk.END, f"Açıklama:\n{content['explanation']}\n\n")
                if content.get("synonyms"):
                    content_display.insert(tk.END, f"Eş/Zıt Anlamlılar:\n{content['synonyms']}\n\n")
                if content.get("examples"):
                    content_display.insert(tk.END, "Örnek Cümleler:\n")
                    for ex in content["examples"]:
                        content_display.insert(tk.END, f"- {ex}\n")
            else:
                content_display.insert(tk.END, "AI içeriği alınamadı.")

            content_display.config(state="disabled")

            button_frame = tk.Frame(popup, bg="#f8f9fa")
            button_frame.grid(row=1, column=0, sticky="ew", padx=10, pady=(5, 10))

            close_btn = tk.Button(button_frame, text="Kapat", command=popup.destroy,
                               font=("Arial", 11), bg="#e74c3c", fg="white", padx=20, pady=5)
            close_btn.pack(side=tk.RIGHT)

        threading.Thread(target=_load_in_background, daemon=True).start()

    def load_ai_enrichment(self, word, sentence):
        """AI'dan zenginleştirilmiş içerik yükler"""
        if not self.ai_assistant:
            return {}
        try:
            explanation = self.ai_assistant.explain_word_usage(word, sentence)
            synonyms = self.ai_assistant.get_synonyms_antonyms(word)
            examples = self.ai_assistant.generate_example_sentences(word, count=2)
            visual_hint = self.generate_visual_hint_from_ai(word, sentence)
            return {
                "explanation": explanation,
                "synonyms": synonyms,
                "examples": examples,
                "visual_hint": visual_hint
            }
        except (ConnectionError, TimeoutError, ValueError) as e:
            logger.error(f"AI zenginleştirme hatası: {e}", exc_info=True)
            return {}

    def generate_visual_hint_from_ai(self, word, sentence) -> str:
        """✅ GÜNCELLENDİ v99: prompts_v99 modülü kullanılıyor - optimize edilmiş görsel ipucu"""
        prompt = build_visual_hint_prompt(word, sentence or "")
        if self.ai_assistant and self.ai_assistant.has_available_provider():
            response = self.ai_assistant.make_request(prompt, max_tokens=200, system=SYSTEM_PROMPT)
            if response:
                return response.strip()
        return ""

    def show_explanation_window(self, word, sentence=None) -> None:
        word_lower = word.lower().strip()
        word_lower = re.sub(r'[^\w\s]', '', word_lower)
        explanation_window = tk.Toplevel(self.parent)
        explanation_window.title(f"Kelime Açıklaması: {word_lower.capitalize()}")
        explanation_window.geometry("800x600")
        explanation_window.configure(bg="#f8f9fa")
        main_frame = tk.Frame(explanation_window, bg="#f8f9fa", padx=20, pady=20)
        main_frame.pack(fill=tk.BOTH, expand=True)

        title_label = tk.Label(main_frame, text=f"{word_lower.capitalize()} - Detaylı Açıklama",
                              font=("Arial", 16, "bold"), bg="#f8f9fa", fg="#2c3e50")
        title_label.pack(pady=(0, 15))
        notebook = ttk.Notebook(main_frame)
        notebook.pack(fill="both", expand=True, pady=(0, 15))
        local_frame = ttk.Frame(notebook, padding=10)
        notebook.add(local_frame, text="Yerel Açıklamalar")
        ai_frame = ttk.Frame(notebook, padding=10)
        notebook.add(ai_frame, text="AI Açıklamalar")
        zaman_frame = ttk.Frame(notebook, padding=10)
        notebook.add(zaman_frame, text="🚀 Zaman Gezgini")
        ai_content_frame = ttk.Frame(notebook, padding=10)
        notebook.add(ai_content_frame, text="AI İçeriği Göster")

        local_text = scrolledtext.ScrolledText(local_frame, font=("Arial", 11), wrap="word")
        local_text.pack(fill="both", expand=True)
        local_text.insert("1.0", "Yükleniyor...")
        local_text.config(state="disabled")
        ai_text = scrolledtext.ScrolledText(ai_frame, font=("Arial", 11), wrap="word")
        ai_text.pack(fill="both", expand=True)
        ai_text.insert("1.0", "AI açıklamaları yükleniyor...")
        ai_text.config(state="disabled")
        zaman_text = scrolledtext.ScrolledText(zaman_frame, font=("Arial", 11), wrap="word")
        zaman_text.pack(fill="both", expand=True)
        zaman_text.insert("1.0", "Zaman Gezgini yükleniyor...")
        zaman_text.config(state="disabled")
        ai_content_text = scrolledtext.ScrolledText(ai_content_frame, font=("Arial", 11), wrap="word")
        ai_content_text.pack(fill="both", expand=True)
        ai_content_text.insert("1.0", "AI içeriği yükleniyor...")
        ai_content_text.config(state="disabled")

        # Butonlar için sabit alt frame (scrollbar dışında)
        button_frame = tk.Frame(main_frame, bg="#f8f9fa")
        button_frame.pack(fill="x", pady=10)
        save_button = tk.Button(button_frame, text="💾 Tüm Açıklamaları Kaydet",
                               command=lambda: self.save_all_explanations_manual(word, local_text, ai_text, zaman_text, ai_content_text),
                               font=("Arial", 11), bg="#27ae60", fg="white", padx=20, pady=5)
        save_button.pack(side=tk.LEFT, padx=5)
        close_button = tk.Button(button_frame, text="Kapat", command=explanation_window.destroy,
                               font=("Arial", 11), bg="#e74c3c", fg="white", padx=20, pady=5)
        close_button.pack(side=tk.RIGHT, padx=20)
        self.center_window(explanation_window)
        def load_contents():
            final_local_content = ""
            ai_content = ""
            # YEREL AÇIKLAMALARI YÜKLE
            if sentence:
                ai_contextual_explanation = self.get_ai_explanation_for_word_in_context(word, sentence)
                if "AI açıklaması alınamadı" not in ai_contextual_explanation:
                    final_local_content = ai_contextual_explanation
                else:
                    explanation_text = ""
                    if word_lower in self.explanations:
                        explanation_text = self.clean_explanation_text(self.explanations.get(word_lower, ""))
                    if explanation_text:
                        final_local_content = explanation_text
                    else:
                        final_local_content = ai_contextual_explanation
            else:
                explanation_text = ""
                if word_lower in self.explanations:
                    explanation_text = self.clean_explanation_text(self.explanations.get(word_lower, ""))
                else:
                    candidates = difflib.get_close_matches(word_lower, list(self.explanations.keys()), n=3, cutoff=0.7)
                    if candidates:
                        explanation_text = f"Tam eşleşme bulunamadı. Benzer kelimeler:\n"
                        for cand in candidates:
                            explanation_text += f"{cand}: {self.explanations.get(cand, '')[:100]}...\n"
                    else:
                        explanation_text = "Bu kelime için yerel açıklama bulunamadı."
                final_local_content = explanation_text
            try:
                if explanation_window.winfo_exists():
                    explanation_window.after(0, lambda: self.update_text_widget(local_text, final_local_content))
            except tk.TclError:
                pass
            # AI AÇIKLAMALARINI YÜKLE
            if self.ai_assistant and self.ai_assistant.has_available_provider():
                general_ai_explanation = self.ai_assistant.explain_word_usage(word, sentence)
                synonyms = self.ai_assistant.get_synonyms_antonyms(word)
                examples = self.ai_assistant.generate_example_sentences(word, 2)
                ai_content = f"🤖 Genel Açıklama:\n{general_ai_explanation}\n"
                ai_content += f"🔗 Eş/Zıt Anlamlılar:\n{synonyms}\n"
                ai_content += "🔤 Örnek Cümleler:\n"
                for ex in examples:
                    ai_content += f"• {ex}\n"
                # Çevrimdışı kullanım için önbelleğe kaydet
                self._save_word_to_cache(word_lower, {
                    "explanation": general_ai_explanation or "",
                    "synonyms": synonyms if isinstance(synonyms, str) else "\n".join(synonyms or []),
                    "examples": list(examples or []),
                })
                try:
                    if explanation_window.winfo_exists():
                        # HATA-O16: Early binding ile değeri yakala
                        explanation_window.after(0, lambda c=ai_content: self.update_text_widget(ai_text, c))
                except tk.TclError:
                    pass
            else:
                cached = self.get_cached_explanation(word_lower)
                if isinstance(cached, dict) and cached.get("explanation"):
                    ai_content = "📦 Çevrimdışı mod: önbellekteki kayıtlı açıklama\n\n"
                    ai_content += f"🤖 Genel Açıklama:\n{cached.get('explanation')}\n"
                    if cached.get("synonyms"):
                        ai_content += f"🔗 Eş/Zıt Anlamlılar:\n{cached.get('synonyms')}\n"
                    cached_examples = cached.get("examples") or []
                    if cached_examples:
                        ai_content += "🔤 Örnek Cümleler:\n"
                        for ex in cached_examples:
                            ai_content += f"• {ex}\n"
                else:
                    ai_content = "AI kullanılamıyor (çevrimdışı) ve bu kelime için önbellekte kayıt yok."
                try:
                    if explanation_window.winfo_exists():
                        # HATA-O16: Early binding ile değeri yakala
                        explanation_window.after(0, lambda c=ai_content: self.update_text_widget(ai_text, c))
                except tk.TclError:
                    pass
            # ZAMAN GEZGİNİ İÇERİĞİNİ YÜKLE
            if self.ai_assistant and self.ai_assistant.has_available_provider():
                try:
                    core_meaning = self.ai_assistant.get_core_meaning(word)
                    
                    provider_name = self.ai_assistant.client_preference.upper()
                    if provider_name == "OLLAMA":
                        model_name = self.ai_assistant.ollama_model
                    elif provider_name == "COHERE":
                        model_name = self.ai_assistant.cohere_model
                    else:
                        model_name = "Bilinmeyen"
                    
                    zaman_content = f"📊 Model: {provider_name} | {model_name}\n\n{core_meaning}"
                    self.save_ai_content_auto(word, core_meaning, "core_meaning")
                    
                    try:
                        if explanation_window.winfo_exists():
                            explanation_window.after(0, lambda c=zaman_content: self.update_text_widget(zaman_text, c))
                    except tk.TclError:
                        pass
                except (ConnectionError, TimeoutError, ValueError) as e:
                    zaman_content = f"Zaman Gezgini içeriği alınamadı: {str(e)}"
                    try:
                        if explanation_window.winfo_exists():
                            explanation_window.after(0, lambda c=zaman_content: self.update_text_widget(zaman_text, c))
                    except tk.TclError:
                        pass
            else:
                zaman_content = self.get_cached_core_meaning(word)
                if zaman_content:
                    zaman_content = "📦 Çevrimdışı mod: kayıtlı Zaman Gezgini analizi\n\n" + zaman_content
                else:
                    zaman_content = "AI kullanılamıyor (çevrimdışı) ve bu kelime için kayıtlı Zaman Gezgini analizi yok."
                try:
                    if explanation_window.winfo_exists():
                        explanation_window.after(0, lambda c=zaman_content: self.update_text_widget(zaman_text, c))
                except tk.TclError:
                    pass
            # AI İÇERİĞİNİ YÜKLE (AI İçeriği Göster sekmesi için)
            ai_enrichment_content = self.load_ai_enrichment(word, sentence)
            if ai_enrichment_content:
                content_text = ""
                if ai_enrichment_content.get("visual_hint"):
                    content_text += f"Görsel İpucu: {ai_enrichment_content['visual_hint']}\n\n"
                if ai_enrichment_content.get("explanation"):
                    content_text += f"Açıklama:\n{ai_enrichment_content['explanation']}\n\n"
                if ai_enrichment_content.get("synonyms"):
                    content_text += f"Eş/Zıt Anlamlılar:\n{ai_enrichment_content['synonyms']}\n\n"
                if ai_enrichment_content.get("examples"):
                    content_text += "Örnek Cümleler:\n"
                    for ex in ai_enrichment_content["examples"]:
                        content_text += f"- {ex}\n"
                try:
                    if explanation_window.winfo_exists():
                        explanation_window.after(0, lambda c=content_text: self.update_text_widget(ai_content_text, c))
                except tk.TclError:
                    pass
            else:
                try:
                    if explanation_window.winfo_exists():
                        explanation_window.after(0, lambda: self.update_text_widget(ai_content_text, "AI içeriği alınamadı."))
                except tk.TclError:
                    pass
            # OTOMATIK BIRLESIK KAYDETME
            try:
                if explanation_window.winfo_exists():
                    # HATA-O16: Early binding ile değerleri yakala
                    explanation_window.after(100, lambda flc=final_local_content, ac=ai_content: self.save_combined_explanations(word, flc, ac))
            except tk.TclError:
                pass
        threading.Thread(target=load_contents, daemon=True).start()

    def save_all_explanations_manual(self, word, local_text_widget, ai_text_widget, zaman_text_widget, ai_content_text_widget) -> None:
        """Manuel kaydetme butonu için - tüm 4 sekme içeriklerini kaydeder"""
        try:
            local_text_widget.config(state="normal")
            local_content = local_text_widget.get("1.0", tk.END).strip()
            local_text_widget.config(state="disabled")
            ai_text_widget.config(state="normal")
            ai_content = ai_text_widget.get("1.0", tk.END).strip()
            ai_text_widget.config(state="disabled")
            zaman_text_widget.config(state="normal")
            zaman_content = zaman_text_widget.get("1.0", tk.END).strip()
            zaman_text_widget.config(state="disabled")
            ai_content_text_widget.config(state="normal")
            ai_enrichment_content = ai_content_text_widget.get("1.0", tk.END).strip()
            ai_content_text_widget.config(state="disabled")
            
            success = self.save_all_four_sections(word, local_content, ai_content, zaman_content, ai_enrichment_content)
            if success:
                messagebox.showinfo("Başarılı", "Tüm açıklamalar data/birlesik_aciklamalar.toml dosyasına kaydedildi!")
            else:
                messagebox.showwarning("Uyarı", "Kaydedilecek geçerli içerik bulunamadı!")
        except (OSError, PermissionError) as e:
            messagebox.showerror("Hata", f"Açıklamalar kaydedilemedi: {str(e)}")

    def save_all_four_sections(self, word, local_content, ai_content, zaman_content, ai_enrichment_content) -> bool:
        """Tüm 4 sekme içeriğini ayrı ayrı kaydeder"""
        invalid = {
            "Yükleniyor...",
            "Bu kelime için yerel açıklama bulunamadı.",
            "AI açıklamaları yükleniyor...",
            "AI kullanılamıyor.",
            "Zaman Gezgini yükleniyor...",
            "AI içeriği yükleniyor...",
        }
        
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        safe_word = re.sub(r'[^A-Za-z0-9_]', '_', word.upper())
        
        # Yerel açıklamaları kaydet
        if local_content and local_content.strip() and local_content not in invalid:
            filename = data_path("birlesik_aciklamalar.toml")
            section_key = f"{safe_word}_LOCAL_{int(time.time())}"
            try:
                with open(filename, 'a', encoding='utf-8') as f:
                    f.write(f"\n[{section_key}]\n")
                    f.write(f'timestamp = "{timestamp}"\n')
                    f.write(f'type = "local"\n')
                    f.write(f'content = {json.dumps(local_content, ensure_ascii=False)}\n')
            except (OSError, PermissionError) as e:
                logger.error(f"Yerel açıklama kaydedilemedi: {e}")

        # AI açıklamalarını kaydet
        if ai_content and ai_content.strip() and ai_content not in invalid:
            filename = data_path("birlesik_aciklamalar.toml")
            section_key = f"{safe_word}_AI_{int(time.time())}"
            try:
                with open(filename, 'a', encoding='utf-8') as f:
                    f.write(f"\n[{section_key}]\n")
                    f.write(f'timestamp = "{timestamp}"\n')
                    f.write(f'type = "ai"\n')
                    f.write(f'content = {json.dumps(ai_content, ensure_ascii=False)}\n')
            except (OSError, PermissionError) as e:
                logger.error(f"AI açıklama kaydedilemedi: {e}")

        # Zaman gezgini içeriğini kaydet
        if zaman_content and zaman_content.strip() and zaman_content not in invalid:
            filename = data_path("birlesik_aciklamalar.toml")
            section_key = f"{safe_word}_ZAMAN_{int(time.time())}"
            try:
                with open(filename, 'a', encoding='utf-8') as f:
                    f.write(f"\n[{section_key}]\n")
                    f.write(f'timestamp = "{timestamp}"\n')
                    f.write(f'type = "zaman"\n')
                    f.write(f'content = {json.dumps(zaman_content, ensure_ascii=False)}\n')
            except (OSError, PermissionError) as e:
                logger.error(f"Zaman gezgini kaydedilemedi: {e}")

        # AI enrichment içeriğini kaydet
        if ai_enrichment_content and ai_enrichment_content.strip() and ai_enrichment_content not in invalid:
            filename = data_path("birlesik_aciklamalar.toml")
            section_key = f"{safe_word}_ENRICHMENT_{int(time.time())}"
            try:
                with open(filename, 'a', encoding='utf-8') as f:
                    f.write(f"\n[{section_key}]\n")
                    f.write(f'timestamp = "{timestamp}"\n')
                    f.write(f'type = "enrichment"\n')
                    f.write(f'content = {json.dumps(ai_enrichment_content, ensure_ascii=False)}\n')
            except (OSError, PermissionError) as e:
                logger.error(f"AI enrichment kaydedilemedi: {e}")

        # En az biri kaydedildiyse true döndür
        return bool((local_content and local_content.strip() and local_content not in invalid) or
                   (ai_content and ai_content.strip() and ai_content not in invalid) or
                   (zaman_content and zaman_content.strip() and zaman_content not in invalid) or
                   (ai_enrichment_content and ai_enrichment_content.strip() and ai_enrichment_content not in invalid))

    def update_text_widget(self, text_widget, content) -> None:
        """Text widget'ını güncelle"""
        text_widget.config(state="normal")
        text_widget.delete("1.0", tk.END)
        text_widget.insert("1.0", content)
        text_widget.config(state="disabled")

    def center_window(self, window) -> None:
        try:
            if not window.winfo_exists():
                return
        except tk.TclError:
            return
        window.update_idletasks()
        width = window.winfo_width()
        height = window.winfo_height()
        x = (window.winfo_screenwidth() // 2) - (width // 2)
        y = (window.winfo_screenheight() // 2) - (height // 2)
        window.geometry(f"{width}x{height}+{x}+{y}")

    EXPLANATION_CACHE_FILE = "ai_explanations_cache.toml"

    def get_cached_explanation(self, word) -> Optional[str]:
        cache = self.load_explanations_cache(self.EXPLANATION_CACHE_FILE)
        return cache.get(word.lower().strip(), None)

    def _save_word_to_cache(self, word_lower, entry) -> None:
        """Kelime açıklamasını çevrimdışı kullanım için önbelleğe kaydet."""
        try:
            cache = self.load_explanations_cache(self.EXPLANATION_CACHE_FILE)
            cache[word_lower] = entry
            self.save_explanations_cache(cache, self.EXPLANATION_CACHE_FILE)
        except Exception as e:
            logger.warning(f"Kelime önbelleğe kaydedilemedi ({word_lower}): {e}")

    def get_cached_core_meaning(self, word) -> Optional[str]:
        """zaman_gezgini_analizleri.toml içindeki kelimeye ait son kaydı döndür."""
        try:
            path = data_path("zaman_gezgini_analizleri.toml")
            if not os.path.exists(path):
                return None
            try:
                import tomllib
            except ImportError:
                import tomli as tomllib
            with open(path, "rb") as f:
                data = tomllib.load(f)
            prefix = re.sub(r'[^A-Za-z0-9_]', '_', word.upper()) + "_"
            matches = [
                (key, val.get("content"))
                for key, val in data.items()
                if isinstance(val, dict) and key.startswith(prefix) and val.get("content")
            ]
            if not matches:
                return None
            matches.sort(key=lambda item: item[0])
            return matches[-1][1]
        except Exception as e:
            logger.warning(f"Kayıtlı Zaman Gezgini analizi okunamadı ({word}): {e}")
            return None


    def create_batch_prompt(self, word_list) -> str:
        """Batch açıklama istemi üretir."""
        return build_batch_prompt(word_list)

    def parse_batch_response(self, response, word_list) -> dict:
        """✅ GÜNCELLENDİ v99: TOML formatı parsing - tomllib kullanılıyor"""
        # If using v99 prompts, parse TOML format
        if response.strip().startswith('['):
            try:
                # Remove possible markdown fence
                clean = re.sub(r"```[a-z]*\n?", "", response).strip()
                try:
                    import tomllib
                except ImportError:
                    import tomli as tomllib
                data = tomllib.loads(clean)
                results = {}
                word_list_lower = [w.lower() for w in word_list]
                for key, value in data.items():
                    if key.lower() in word_list_lower:
                        # Map TOML fields to internal format
                        explanation = {
                            "visual_hint": value.get("gorsel_ipucu", ""),
                            "explanation": value.get("aciklama", ""),
                            "synonyms": value.get("es_anlamlilar", []),
                            "antonyms": value.get("zit_anlamlilar", []),
                            "examples": value.get("ornek_cumleler", [])
                        }
                        results[key.lower()] = explanation
                return results
            except (tomllib.TOMLDecodeError, ValueError, TypeError) as e:
                logger.warning(f"Batch TOML parse hatası: {e}")
                # Fallback to old format parsing

        # Fallback: old text format parsing
        results = {}
        sections = response.split("---")
        for section in sections:
            lines = section.strip().split('\n')
            if len(lines) < 2:
                continue
            word_line = lines[0].strip()
            if not word_line.startswith("Kelime:"):
                continue
            word = word_line.replace("Kelime:", "").strip().lower()
            if word not in [w.lower() for w in word_list]:
                continue
            explanation = {
                "visual_hint": "",
                "explanation": "",
                "synonyms": "",
                "antonyms": "",
                "examples": []
            }
            for line in lines[1:]:
                if line.startswith("Görsel İpucu:"):
                    explanation["visual_hint"] = line.replace("Görsel İpucu:", "").strip()
                elif line.startswith("Açıklama:"):
                    explanation["explanation"] = line.replace("Açıklama:", "").strip()
                elif line.startswith("Eş Anlamlılar:"):
                    explanation["synonyms"] = line.replace("Eş Anlamlılar:", "").strip()
                elif line.startswith("Zıt Anlamlılar:"):
                    explanation["antonyms"] = line.replace("Zıt Anlamlılar:", "").strip()
                elif line.startswith("- "):
                    explanation["examples"].append(line.strip())
            results[word] = explanation
        return results

    def load_explanations_cache(self, cache_file) -> dict:
        """Önbelleği data/user klasöründen yükle"""
        # cache_file sadece dosya adıysa data/user yoluna ekle
        if not os.path.dirname(cache_file):
            cache_file = data_path(cache_file)
        
        if os.path.exists(cache_file) and cache_file.lower().endswith('.toml'):
            try:
                try:
                    import tomllib
                except ImportError:
                    import tomli as tomllib
                with open(cache_file, 'rb') as f:
                    data = tomllib.load(f)
                return data if isinstance(data, dict) else {}
            except (OSError, PermissionError, tomllib.TOMLDecodeError, ValueError) as e:
                logger.error(f"Önbellek yüklenemedi: {e}")
                return {}

        return {}

    def save_explanations_cache(self, cache, cache_file) -> None:
        """Önbelleği data/user klasörüne kaydet"""
        try:
            # cache_file sadece dosya adıysa data/user yoluna ekle
            if not os.path.dirname(cache_file):
                cache_file = data_path(cache_file)
            if cache_file.lower().endswith('.toml'):
                try:
                    import tomli_w
                    with open(cache_file, 'wb') as f:
                        tomli_w.dump(cache, f)
                except ImportError:
                    with open(cache_file, 'w', encoding='utf-8') as f:
                        json.dump(cache, f, ensure_ascii=False, indent=2)
            else:
                with open(cache_file, 'w', encoding='utf-8') as f:
                    json.dump(cache, f, ensure_ascii=False, indent=2)
            logger.info(f"Önbellek kaydedildi: {cache_file}")
        except (OSError, PermissionError) as e:
            logger.error(f"Önbellek kaydedilemedi: {e}")


    # ✅ GÜNCELLENDİ: show_core_meaning metodunda model bilgisi gösterimi
    def show_core_meaning(self, word):
        """✅ GÜNCELLENDİ: Model bilgisi de gösteriliyor"""
        if not self.ai_assistant:
            messagebox.showerror("Hata", "AI asistanı başlatılamadı!")
            return

        loading = tk.Toplevel(self.parent)
        loading.title("AI Düşünüyor...")
        loading.geometry("350x120")
        loading.configure(bg="#f8f9fa")
        tk.Label(loading, text="Zaman Gezgini cevap bekliyor...", 
                font=("Arial", 11), bg="#f8f9fa").pack(expand=True, pady=20)
        loading.update()

        def fetch_and_display():
            try:
                core_meaning = self.ai_assistant.get_core_meaning(word)
                
                # UI güncellemelerini ana thread'e yönlendir
                try:
                    if loading.winfo_exists():
                        loading.after(0, lambda: self._show_core_meaning_result(loading, word, core_meaning))
                except tk.TclError:
                    pass
            except (ConnectionError, TimeoutError, ValueError) as e:
                try:
                    if loading.winfo_exists():
                        loading.after(0, lambda err=str(e): self._show_core_meaning_error(loading, err))
                except tk.TclError:
                    pass

        threading.Thread(target=fetch_and_display, daemon=True).start()
    
    def _show_core_meaning_result(self, loading, word, core_meaning) -> None:
        """Ana thread'de çalışır - UI güncellemeleri"""
        try:
            if loading.winfo_exists():
                loading.destroy()
        except tk.TclError:
            pass
        
        provider_name = self.ai_assistant.client_preference.upper()
        if provider_name == "OLLAMA":
            model_name = self.ai_assistant.ollama_model
        elif provider_name == "COHERE":
            model_name = self.ai_assistant.cohere_model
        else:
            model_name = "Bilinmeyen"
        
        # İçeriği otomatik kaydet (sessizce)
        self.save_ai_content_auto(word, core_meaning, "core_meaning")
        
        popup = tk.Toplevel(self.parent)
        popup.title(f"AI: {word.capitalize()}'in Temel Anlamı")
        popup.geometry("600x500")
        popup.configure(bg="#f8f9fa")
        
        main_frame = tk.Frame(popup, bg="#f8f9fa", padx=20, pady=20)
        main_frame.pack(fill="both", expand=True)
        
        title = tk.Label(main_frame, text=f"{word.capitalize()}'in Temel Anlamı",
                        font=("Arial", 16, "bold"), bg="#f8f9fa", fg="#2c3e50")
        title.pack(pady=(0, 10))
        
        model_label = tk.Label(main_frame, text=f"{provider_name} | {model_name}",
                              font=("Arial", 9), bg="#f8f9fa", fg="#7f8c8d")
        model_label.pack(pady=(0, 15))
        
        content = scrolledtext.ScrolledText(main_frame, wrap=tk.WORD, font=("Arial", 11),
                                           bg="white", fg="#2c3e50", padx=10, pady=10)
        content.pack(fill="both", expand=True, pady=(0, 15))
        content.insert("1.0", core_meaning)
        content.config(state="disabled")
        
        close_btn = tk.Button(main_frame, text="Kapat", command=popup.destroy,
                             font=("Arial", 11), bg="#3498db", fg="white",
                             padx=30, pady=8, cursor="hand2")
        close_btn.pack()
        self.center_window(popup)
    
    def _show_core_meaning_error(self, loading, error_msg) -> None:
        """Ana thread'de hata göster"""
        try:
            if loading.winfo_exists():
                loading.destroy()
        except tk.TclError:
            pass
        messagebox.showerror("Hata", f"AI yanıtı alınırken hata oluştu: {error_msg}")
