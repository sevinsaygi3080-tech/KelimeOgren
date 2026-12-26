"""Kelime Öğren - gelişmiş tablo görüntüleyici işlemleri (mixin)."""

import os
import tempfile
import threading
import tkinter as tk
from tkinter import messagebox, scrolledtext, ttk
import webbrowser

from .ai_providers import provider_fallback_notice
from .common import build_analysis_html, logger
from .table_panels import strip_format_markers


class EnhancedTableMixin:
    def create_close_button(self, parent_frame):
        """'Tamam' butonu oluştur - override"""
        close_button = tk.Button(parent_frame, text="Tamam", command=self.on_confirm,
                               font=("Arial", 11), bg="#27ae60", fg="white",
                               padx=20, pady=5, cursor="hand2")
        close_button.pack(pady=(10, 10))

    def on_confirm(self):
        """Tamam butonuna basıldığında - pencereyi kapat ve arka planda kaydet"""
        self.window.destroy()

        if not (self.save_on_confirm and self.sentence and self.data_loader):
            return

        def save_in_background():
            try:
                # BAŞARISIZ analiz kontrolü - kaydetme
                if self.sentence is None or "Cümle analizi başarısız" in self.sentence or "words = []" in self.sentence:
                    if self.parent_app and hasattr(self.parent_app, 'root'):
                        self.parent_app.root.after(0, lambda: messagebox.showwarning(
                            "Analiz Başarısız",
                            "Cümle analizi başarısız oldu ve kaydedilemez.\n\nLütfen tekrar deneyin veya farklı bir cümle deneyin."
                        ))
                    return

                provider = self.data_loader.ai_assistant.client_preference if self.data_loader.ai_assistant else "unknown"
                # self.sentence AI yanıtı (TOML formatında) - orijinal cümleyi çıkar
                original_sentence = self.get_sentence_from_ai_result(self.sentence)
                if original_sentence == "Cümle bulunamadı":
                    original_sentence = self.sentence[:100]
                saved = self.data_loader.save_sentence_analysis_to_toml(original_sentence, self.sentence, provider=provider)

                if not saved:
                    if self.parent_app and hasattr(self.parent_app, 'root'):
                        self.parent_app.root.after(0, lambda: messagebox.showinfo("Bilgi", "Bu cümle zaten daha önce analiz edilmiş ve kaydedilmiş."))
                elif self.parent_app and hasattr(self.parent_app, 'last_file_path'):
                    # Cümle analizi sonrası kelime listesini güncelle
                    if self.parent_app.last_file_path and os.path.exists(self.parent_app.last_file_path):
                        self.parent_app.entries = self.data_loader.parse_kelimeler_toml_native(self.parent_app.last_file_path)
                        if hasattr(self.parent_app, 'root') and hasattr(self.parent_app, 'file_status_label'):
                            self.parent_app.root.after(0, lambda: self.parent_app.file_status_label.config(
                                text=f"✅ {len(self.parent_app.entries)} kelime yüklendi: {os.path.basename(self.parent_app.last_file_path)}",
                                fg="#27ae60"
                            ))
            except Exception as e:
                error_text = str(e)
                if self.parent_app and hasattr(self.parent_app, 'root'):
                    self.parent_app.root.after(0, lambda: messagebox.showerror("Hata", f"Analiz kaydedilemedi: {error_text}"))

        threading.Thread(target=save_in_background, daemon=True).start()

    def on_close(self):
        """Pencere X butonu ile kapatıldığında - kaydetmeden kapat"""
        self.window.destroy()

    def display_ai_analysis(self, parent_frame, ai_result):
        """Gelişmiş cümle analizi görüntüleme."""
        assistant = getattr(getattr(self, "data_loader", None), "ai_assistant", None)
        notice = provider_fallback_notice(assistant)
        if notice:
            tk.Label(parent_frame, text=notice, font=("Arial", 10, "bold"),
                     bg="#fff3cd", fg="#856404").pack(anchor="w", padx=10, pady=(6, 0))
        notebook = ttk.Notebook(parent_frame)
        notebook.pack(fill="both", expand=True, padx=10, pady=10)

        # 1. Tam Analiz Sekmesi - Format işaretleyicilerini temizle
        raw_frame = ttk.Frame(notebook, padding=10)
        notebook.add(raw_frame, text="📋 Tam Analiz")
        text_widget = scrolledtext.ScrolledText(raw_frame, font=("Arial", 10), wrap="word", height=20)
        text_widget.pack(fill="both", expand=True)
        cleaned_result = strip_format_markers(ai_result or "AI analizi alınamadı.")
        text_widget.insert("1.0", cleaned_result.strip())
        text_widget.config(state="disabled")

        # 2. Kelime Tablosu Sekmesi
        table_data = self.extract_table_from_ai_result(ai_result)
        logger.info(f"📊 Tablo verisi: {len(table_data) if table_data else 0} satır bulundu")
        table_tab_index = None
        if table_data:
            table_frame = ttk.Frame(notebook, padding=10)
            notebook.add(table_frame, text="📊 Kelime Tablosu")
            self.create_enhanced_table_view(table_frame, table_data)
            table_tab_index = notebook.index("end") - 1
        else:
            logger.warning("⚠️ Tablo verisi bulunamadı - ham AI yanıtı:")
            logger.warning(ai_result[:500] if ai_result else "None")

        # 3. Dilbilgisi Analizi Sekmesi
        grammar_data = self.extract_grammar_analysis(ai_result)
        if grammar_data:
            grammar_frame = ttk.Frame(notebook, padding=10)
            notebook.add(grammar_frame, text="📚 Dilbilgisi")
            self.create_grammar_view(grammar_frame, grammar_data)

        # 4. Cümle Analizi Sekmesi (cümle öğeleri)
        sentence_elements_data = self.extract_sentence_elements(ai_result)
        sentence_elements_frame = ttk.Frame(notebook, padding=10)
        notebook.add(sentence_elements_frame, text="🔍 Cümle Analizi")
        if sentence_elements_data:
            self.create_chunks_view(sentence_elements_frame, sentence_elements_data)
            logger.info(f"🔍 {len(sentence_elements_data)} cümle öğesi bulundu ve gösteriliyor")
        else:
            no_elements_label = tk.Label(sentence_elements_frame,
                                         text="⚠️ Bu cümle için cümle analizi bulunamadı.\n\n"
                                              "AI'dan gelen yanıtta '[cümle_öğeleri]' bölümü olmayabilir veya\n"
                                              "format farklı olabilir.\n\n"
                                              "Tam Analiz sekmesinden ham veriyi kontrol edebilirsiniz.",
                                         font=("Arial", 11), fg="#7f8c8d", bg="#f8f9fa",
                                         justify="center")
            no_elements_label.pack(expand=True, pady=50)
            logger.warning(f"⚠️ Cümle analizi bulunamadı. AI sonucu: {ai_result[:200] if ai_result else 'None'}...")

        # 5. Chunk Analizi Sekmesi (anlamlı kelime grupları: Chunk N – metin, Anlamı: açıklama)
        chunks_data = self.extract_chunks_from_analysis(ai_result)
        chunks_new_frame = ttk.Frame(notebook, padding=10)
        notebook.add(chunks_new_frame, text="🧩 Chunk Analizi")
        if chunks_data:
            self.create_new_chunks_view(chunks_new_frame, chunks_data)
            logger.info(f"🧩 {len(chunks_data)} chunk bulundu ve gösteriliyor")
        else:
            no_chunk_label = tk.Label(chunks_new_frame,
                                      text="⚠️ Bu cümle için chunk analizi bulunamadı.\n\n"
                                           "AI'dan gelen yanıtta '[chunk]' bölümü olmayabilir veya\n"
                                           "format farklı olabilir.\n\n"
                                           "Tam Analiz sekmesinden ham veriyi kontrol edebilirsiniz.",
                                      font=("Arial", 11), fg="#7f8c8d", bg="#f8f9fa",
                                      justify="center")
            no_chunk_label.pack(expand=True, pady=50)
            logger.warning(f"⚠️ Chunk analizi bulunamadı. AI sonucu: {ai_result[:200] if ai_result else 'None'}...")

        # 6. Türkçe Çeviri Sekmesi
        translation = self.extract_translation_from_ai_result(ai_result)
        translation_frame = ttk.Frame(notebook, padding=10)
        notebook.add(translation_frame, text="🔤 Çeviri")

        main_trans_frame = tk.Frame(translation_frame)
        main_trans_frame.pack(fill="both", expand=True, padx=10, pady=10)

        tk.Label(main_trans_frame, text="İngilizce Cümle:",
                 font=("Arial", 12, "bold"), fg="#2c3e50").pack(anchor="w", pady=(0, 5))

        original_sentence = self.get_sentence_from_ai_result(ai_result)
        original_text = tk.Text(main_trans_frame, font=("Arial", 11), wrap="word",
                                height=3, bg="#f8f9fa", relief="flat")
        original_text.pack(fill="x", pady=(0, 15))

        if original_sentence != "Cümle bulunamadı":
            original_text.insert("1.0", original_sentence)
            sentence_status = "✅ Bulundu"
            sentence_color = "#27ae60"
        else:
            original_text.insert("1.0", "Orijinal cümle AI yanıtında tespit edilemedi.\n\n"
                                        "AI yanıtının 'Cümle:' başlığı altında cümleyi vermesi gerekiyor.\n"
                                        "Tam analiz sekmesinden ham AI yanıtını inceleyebilirsiniz.")
            sentence_status = "⚠️ Bulunamadı"
            sentence_color = "#e74c3c"
        original_text.config(state="disabled")

        sentence_status_frame = tk.Frame(main_trans_frame)
        sentence_status_frame.pack(fill="x", pady=5)
        tk.Label(sentence_status_frame, text="Cümle Durumu:",
                 font=("Arial", 10, "bold"), fg="#7f8c8d").pack(side=tk.LEFT)
        tk.Label(sentence_status_frame, text=sentence_status,
                 font=("Arial", 10), fg=sentence_color).pack(side=tk.LEFT, padx=10)

        tk.Label(main_trans_frame, text="Türkçe Çeviri:",
                 font=("Arial", 12, "bold"), fg="#27ae60").pack(anchor="w", pady=(15, 5))

        trans_text = tk.Text(main_trans_frame, font=("Arial", 11), wrap="word",
                             height=4, bg="#e8f6f3", relief="flat")
        trans_text.pack(fill="x", pady=(0, 10))

        if translation and translation != "Çeviri bulunamadı":
            trans_text.insert("1.0", translation)
            trans_status = "✅ İyi"
            status_color = "#27ae60"
        else:
            trans_text.insert("1.0", "Türkçe çeviri bulunamadı.\nAI yanıtında Türkçe çeviri tespit edilemedi.\nTam analiz sekmesinden detayları inceleyebilirsiniz.")
            trans_status = "⚠️ Bulunamadı"
            status_color = "#e74c3c"
        trans_text.config(state="disabled")

        quality_frame = tk.Frame(main_trans_frame)
        quality_frame.pack(fill="x", pady=10)
        tk.Label(quality_frame, text="Çeviri Durumu:",
                 font=("Arial", 10, "bold"), fg="#7f8c8d").pack(side=tk.LEFT)
        tk.Label(quality_frame, text=trans_status,
                 font=("Arial", 10), fg=status_color).pack(side=tk.LEFT, padx=10)

        if original_sentence == "Cümle bulunamadı" or translation == "Çeviri bulunamadı":
            tk.Label(main_trans_frame,
                     text="💡 İpucu: AI'dan '[words]' ve '[translation]' başlıkları altında veri istediğinizden emin olun.",
                     font=("Arial", 9), fg="#e67e22", justify="left").pack(anchor="w", pady=5)

        if table_tab_index is not None:
            notebook.select(table_tab_index)
            logger.info(f"📊 Tablo sekmesi aktif yapıldı (index: {table_tab_index})")

        export_frame = tk.Frame(main_trans_frame, bg="#f8f9fa")
        export_frame.pack(fill="x", pady=(15, 5))
        tk.Button(export_frame, text="🌐 HTML Olarak Görüntüle",
                  command=lambda: self.export_analysis_to_html(ai_result, original_sentence),
                  font=("Arial", 10), bg="#3498db", fg="white", padx=15).pack(side=tk.LEFT, padx=5)

    def export_analysis_to_html(self, ai_result, sentence):
        """Cümle analizini HTML olarak dışa aktar ve tarayıcıda aç"""
        if not ai_result:
            messagebox.showwarning("Uyarı", "Görüntülenecek analiz bulunamadı.")
            return

        words = self.extract_table_from_ai_result(ai_result) or []
        translation = self.extract_translation_from_ai_result(ai_result) or ""
        if translation == "Çeviri bulunamadı":
            translation = ""
        grammar = self.extract_grammar_analysis(ai_result)

        original = sentence
        extracted = self.get_sentence_from_ai_result(ai_result)
        if extracted and extracted != "Cümle bulunamadı":
            original = extracted

        try:
            out_dir = tempfile.mkdtemp(prefix="kelimeogren-html-")
            out_path = os.path.join(out_dir, "cumle_analizi.html")
            with open(out_path, "w", encoding="utf-8") as f:
                f.write(build_analysis_html(original, translation, grammar, words))
            webbrowser.open("file://" + out_path)
            messagebox.showinfo("HTML Hazır", f"Analiz HTML olarak oluşturuldu ve tarayıcıda açıldı:\n{out_path}")
            return out_path
        except OSError as e:
            logger.error(f"HTML dışa aktarma hatası: {e}")
            messagebox.showerror("Hata", f"HTML dosyası oluşturulamadı: {e}")
            return None
