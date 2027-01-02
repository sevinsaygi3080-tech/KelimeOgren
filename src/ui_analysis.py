"""Kelime Öğren - cümle analizi pencereleri (mixin)."""

import threading
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk

from .ai_errors import is_credit_or_quota_error, sanitize_ai_error
from .common import fit_window_to_screen, logger
from .offline_fallback import (
    OFFLINE_MODE_NOTICE,
    build_offline_sentence_analysis,
    is_ai_error_response,
)
from .table_viewer import EnhancedTableViewer


class UiAnalysisMixin:
    def open_analysis_history(self):
        """Kayıtlı cümle analizlerinin listesi ve detay ekranı."""
        window = tk.Toplevel(self.root)
        window.title("📜 Cümle Analizi Geçmişi")
        fit_window_to_screen(window, 920, 640)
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


    def show_saved_sentence_analysis(self, saved, notice=None):
        """Çevrimdışı modda kayıtlı veya yerel cümle analizini pencerede gösterir."""
        window = tk.Toplevel(self.root)
        window.title("Cümle Analizi (Çevrimdışı)")
        fit_window_to_screen(window, 760, 600)
        window.configure(bg="#f8f9fa")
        frame = tk.Frame(window, bg="#f8f9fa", padx=15, pady=15)
        frame.pack(fill="both", expand=True)
        tk.Label(
            frame,
            text=notice or "📦 Çevrimdışı mod: kayıtlı analiz gösteriliyor",
            font=("Arial", 12, "bold"), bg="#f8f9fa", fg="#e67e22",
            wraplength=700, justify="left",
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


    def show_offline_sentence_analysis(self, analysis, error_message=""):
        """Yerel araçlarla üretilen çevrimdışı cümle analizini gösterir."""
        notice = OFFLINE_MODE_NOTICE
        if error_message:
            notice = f"{error_message}\n{notice}"
        self.show_saved_sentence_analysis(analysis, notice=notice)

    def open_sentence_analysis(self):
        """Cümle analizi penceresi - AI'ye gönderir"""
        sentence_window = tk.Toplevel(self.root)
        sentence_window.title("Cümle Analizi")
        fit_window_to_screen(sentence_window, 600, 400)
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
                    # Kayıtlı analiz yoksa yerel sözlük, spaCy ve çeviriyle analiz et
                    sentence_window.destroy()
                    self.show_offline_sentence_analysis(
                        build_offline_sentence_analysis(sentence)
                    )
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
                offline_analysis = None
                credit_message = ""
                provider = getattr(
                    getattr(self.data_loader, "ai_assistant", None),
                    "client_preference", "",
                )
                
                def _finish():
                    # Loading'i her koşulda kapat
                    try:
                        if loading.winfo_exists():
                            loading.destroy()
                    except tk.TclError:
                        pass  # ignore intentionally

                    if offline_analysis is not None:
                        self.show_offline_sentence_analysis(
                            offline_analysis, error_message=credit_message
                        )
                        return
                    if error_msg:
                        messagebox.showerror("Hata", sanitize_ai_error(error_msg, provider))
                        return

                    try:
                        EnhancedTableViewer(self.root, table_html="", sentence=result, data_loader=self.data_loader, save_on_confirm=True, parent_app=self)
                    except Exception:
                        logger.error("Analiz sonucu gösterilemedi", exc_info=True)
                        messagebox.showerror("Hata", "Analiz sonucu gösterilemedi. Log dosyasını kontrol edin.")
                
                try:
                    self.data_loader.ai_assistant.reset_provider_status()
                    result = self.data_loader.ai_assistant.generate_enhanced_sentence_analysis(sentence)
                    if result is None or "Hata:" in result or is_ai_error_response(result):
                        logger.error("Cümle analizi başarısız: AI'dan geçerli yanıt alınamadı (cümle: %r)", sentence)
                        if result and is_credit_or_quota_error(text=str(result)):
                            credit_message = sanitize_ai_error(result, provider)
                        offline_analysis = build_offline_sentence_analysis(sentence)
                        result = None
                except Exception as e:
                    logger.error("Cümle analizi sırasında istisna: %s", e, exc_info=True)
                    if is_credit_or_quota_error(e):
                        credit_message = sanitize_ai_error(e, provider)
                    offline_analysis = build_offline_sentence_analysis(sentence)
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

