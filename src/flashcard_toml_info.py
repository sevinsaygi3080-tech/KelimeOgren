"""Kelime Öğren - TOML bilgi ve cümle/kelime işlemleri (mixin)."""

import hashlib
import os
import re
import threading
import tkinter as tk
from tkinter import messagebox, scrolledtext, ttk

from .common import (
    _make_scoped_scroll,
    _sentence_key,
    data_path,
    fit_window_to_screen,
    logger,
    screen_wraplength,
)


class FlashcardTomlInfoMixin:
    def show_inline_toml_info(self, parent_frame, entry) -> None:
        """kelimeler.toml'den kelime tablosu ve chunk analizini popup'ta göster"""
        sentence = entry.sentence if hasattr(entry, 'sentence') else ""
        word = entry.english if hasattr(entry, 'english') else ""
        
        info_win = tk.Toplevel(self.window)
        info_win.title(f"📋 Kelime Tablosu & Chunk Analizi — {word}")
        fit_window_to_screen(info_win, 780, 600)
        info_win.configure(bg="#f0f4f8")
        
        header = tk.Label(info_win, text=f"📋 {word.upper()} — Kelime Tablosu & Chunk Analizi",
                          font=("Arial", 13, "bold"), bg="#2c3e50", fg="white", pady=8)
        header.pack(fill="x")
        
        # Cümle göster
        if sentence:
            sent_frame = tk.Frame(info_win, bg="#d6eaf8", pady=6, padx=10)
            sent_frame.pack(fill="x", padx=10, pady=(8, 0))
            tk.Label(sent_frame, text="📝 İngilizce Cümle:", font=("Arial", 10, "bold"), bg="#d6eaf8").pack(anchor="w")
            tk.Label(sent_frame, text=sentence, font=("Arial", 11), bg="#d6eaf8",
                     wraplength=screen_wraplength(info_win, 740), justify="left").pack(anchor="w", pady=(2, 0))
        
        notebook = ttk.Notebook(info_win)
        notebook.pack(fill="both", expand=True, padx=10, pady=8)

        loading_lbl = tk.Label(info_win, text="Yükleniyor...", font=("Arial", 11), bg="#f0f4f8")
        loading_lbl.pack()

        def _io_worker():
            """Sadece disk IO — UI yok."""
            result = {
                'words_list': [],
                'chunks_list': [],
                'sentence_elements_list': [],
                'turkish_sentence': '',
                'error': None
            }
            try:
                import re
                
                toml_data = {}
                entry_data = None
                
                logger.info(f"🔍 TOML arama başlıyor: sentence={sentence[:50] if sentence else 'YOK'}...")
                
                if sentence:
                    # Hata 7 düzeltmesi: Önce kullanıcının açtığı dosyayı dene
                    filepath = (
                        getattr(self.data_loader, 'last_file_path', None)
                        or data_path("kelimeler.toml")
                    )
                    if os.path.exists(filepath):
                        try:
                            import tomllib
                            with open(filepath, 'rb') as f:
                                toml_data = tomllib.load(f)
                        except ImportError:
                            try:
                                import tomli as tomllib
                                with open(filepath, 'rb') as f:
                                    toml_data = tomllib.load(f)
                            except ImportError:
                                import toml
                                with open(filepath, 'r', encoding='utf-8') as f:
                                    toml_data = toml.load(f)
                        
                        logger.info(f"📊 TOML yapısı: {type(toml_data)}, keys: {list(toml_data.keys())[:5]}")
                        
                        # Cümle eşleştirme - flat yapıyı destekle
                        search_normalized = re.sub(r'\s+', ' ', sentence.strip().lower())
                        
                        # Flat yapı: toml_data direkt olarak entry'dir
                        if 'original_sentence' in toml_data:
                            stored = toml_data.get('original_sentence', '').strip()
                            stored_normalized = re.sub(r'\s+', ' ', stored.lower())
                            logger.info(f"🔍 Flat yapı - Stored: {repr(stored[:50])}")
                            logger.info(f"🔍 Flat yapı - Search: {repr(search_normalized[:50])}")
                            if stored_normalized == search_normalized:
                                entry_data = toml_data
                                logger.info(f"✅ Cümle eşleşti (flat yapı)")
                        else:
                            # Nested yapı: dict of dicts
                            for key, value in toml_data.items():
                                if isinstance(value, dict) and value.get('original_sentence'):
                                    stored = value.get('original_sentence', '').strip()
                                    stored_normalized = re.sub(r'\s+', ' ', stored.lower())
                                    if stored_normalized == search_normalized:
                                        entry_data = value
                                        logger.info(f"✅ Cümle eşleşti: key={key}")
                                        break
                        
                        # Verileri çek — [[s_xxx.words]] ve [[s_xxx.chunks]] → liste formatı
                        if entry_data:
                            # Words verisini çek
                            w_val = entry_data.get('words')
                            if isinstance(w_val, list):
                                result['words_list'] = w_val
                            elif isinstance(w_val, dict):
                                result['words_list'] = w_val.get('words', [])
                            # Chunks verisi çek
                            c_val = entry_data.get('chunk')
                            if isinstance(c_val, list):
                                result['chunks_list'] = c_val
                            elif isinstance(c_val, dict):
                                result['chunks_list'] = c_val.get('chunk', [])
                            # cumle_ogeleri verisi çek
                            if 'cumle_ogeleri' in entry_data:
                                result['sentence_elements_list'] = entry_data.get('cumle_ogeleri', [])
                            elif 'chunks' in entry_data:
                                result['sentence_elements_list'] = entry_data.get('chunks', [])
                            # Türkçe çeviri
                            translation_data = entry_data.get('translation', {})
                            if isinstance(translation_data, dict):
                                result['turkish_sentence'] = translation_data.get('turkish', '')
                
                # Entry'den de çeviri al (TOML yoksa)
                if not result['turkish_sentence'] and hasattr(entry, 'turkish_sentence'):
                    result['turkish_sentence'] = entry.turkish_sentence
                
                logger.info(f"📊 words_list: {len(result['words_list'])} items, chunks_list: {len(result['chunks_list'])} items")
                
            except Exception as e:
                result['error'] = str(e)
                logger.error(f"_io_worker hatası: {e}", exc_info=True)

            # UI oluşturmayı ANA THREAD'E yönlendir
            info_win.after(0, lambda r=result: _build_ui(r))

        def _build_ui(result) -> None:
            """Sadece UI oluşturma — ana thread'de çalışır."""
            try:
                if loading_lbl.winfo_exists():
                    loading_lbl.destroy()
            except tk.TclError:
                pass

            if result['error']:
                tk.Label(info_win, text=f"Hata: {result['error']}", 
                         font=("Arial", 11), fg="red", bg="#f0f4f8").pack(expand=True)
                return

            words_list = result['words_list']
            chunks_list = result['chunks_list']
            sentence_elements_list = result['sentence_elements_list']
            turkish_sentence = result['turkish_sentence']

            # --- Kelime Tablosu sekmesi ---
            table_tab = ttk.Frame(notebook, padding=8)
            notebook.add(table_tab, text="📊 Kelime Tablosu")
            
            if words_list:
                cols = ("Kelime", "Türkçe Anlam", "Cümle Öğesi")
                tree_frame = tk.Frame(table_tab)
                tree_frame.pack(fill="both", expand=True)
                tree = ttk.Treeview(tree_frame, columns=cols, show="headings", height=12)
                for col in cols:
                    tree.heading(col, text=col)
                    tree.column(col, width=240, anchor="w")
                for w_data in words_list:
                    if isinstance(w_data, dict):
                        w = w_data.get('word', '')
                        m = w_data.get('meaning', '')
                        e = w_data.get('element', '')
                        tree.insert("", "end", values=(w, m, e))
                yscroll = ttk.Scrollbar(tree_frame, orient="vertical", command=tree.yview)
                tree.configure(yscrollcommand=yscroll.set)
                tree.pack(side="left", fill="both", expand=True)
                yscroll.pack(side="right", fill="y")
                # Seçili kelimeyi vurgula
                for item in tree.get_children():
                    vals = tree.item(item, 'values')
                    if vals and word.lower() in vals[0].lower():
                        tree.selection_set(item)
                        tree.see(item)
                        break
            else:
                tk.Label(table_tab,
                         text="Bu kelime için kayıtlı tablo verisi yok.\n\n"
                              "kelimeler.toml dosyasına tablo verisi ekleyin.",
                         font=("Arial", 11), fg="#7f8c8d", justify="center").pack(expand=True)
            
            # --- Cümle Analizi sekmesi (eski chunk) ---
            sentence_elements_tab = ttk.Frame(notebook, padding=8)
            notebook.add(sentence_elements_tab, text="🔍 Cümle Analizi")

            if sentence_elements_list:
                elem_cols = ("Kelime Grubu", "Tür", "İşlev", "Türkçe Çeviri")
                elem_frame = tk.Frame(sentence_elements_tab)
                elem_frame.pack(fill="both", expand=True)
                etree = ttk.Treeview(elem_frame, columns=elem_cols, show="headings", height=12)
                etree.column("Kelime Grubu", width=200)
                etree.column("Tür", width=80)
                etree.column("İşlev", width=130)
                etree.column("Türkçe Çeviri", width=200)
                for col in elem_cols:
                    etree.heading(col, text=col)
                for ch in sentence_elements_list:
                    elem_text = ch.get('text', ch.get('chunk', ''))
                    elem_type = ch.get('type', '')
                    elem_func = ch.get('function', '')
                    elem_trans = ch.get('translation', '')
                    etree.insert("", "end", values=(elem_text, elem_type, elem_func, elem_trans))
                escroll = ttk.Scrollbar(elem_frame, orient="vertical", command=etree.yview)
                etree.configure(yscrollcommand=escroll.set)
                etree.pack(side="left", fill="both", expand=True)
                escroll.pack(side="right", fill="y")
            else:
                msg = ("Bu cümle için cümle analizi bulunamadı.\n\n"
                       "kelimeler.toml dosyasında [cümle_öğeleri] bölümü olmayabilir.")
                tk.Label(sentence_elements_tab, text=msg, font=("Arial", 11),
                         fg="#7f8c8d", justify="center").pack(expand=True)

            # --- Chunk Analizi sekmesi (yeni format) ---
            chunk_tab = ttk.Frame(notebook, padding=8)
            notebook.add(chunk_tab, text="🧩 Chunk Analizi")

            # Scrollable canvas
            canvas = tk.Canvas(chunk_tab, bg="#f8f9fa", highlightthickness=0)
            scrollbar = ttk.Scrollbar(chunk_tab, orient="vertical", command=canvas.yview)
            scrollable_frame = tk.Frame(canvas, bg="#f8f9fa")

            scrollable_frame.bind(
                "<Configure>",
                lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
            )

            canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
            canvas.configure(yscrollcommand=scrollbar.set)

            canvas.pack(side="left", fill="both", expand=True)
            scrollbar.pack(side="right", fill="y")

            # Mouse wheel scroll
            def _on_mousewheel(event):
                try:
                    if event.num == 5 or getattr(event, 'delta', 0) < 0:
                        canvas.yview_scroll(1, "units")
                    elif event.num == 4 or getattr(event, 'delta', 0) > 0:
                        canvas.yview_scroll(-1, "units")
                except tk.TclError:
                    pass

            # Scoped mousewheel binding
            _bind_scroll, _unbind_scroll = _make_scoped_scroll(canvas)
            _bind_scroll()
            chunk_tab.bind("<Destroy>", lambda e: _unbind_scroll())

            logger.info(f"📊 chunk_new_list: {len(chunks_list)} items")

            if chunks_list:
                for idx, ch in enumerate(chunks_list, 1):
                    chunk_frame = tk.Frame(scrollable_frame, bg="white", relief="ridge", borderwidth=2)
                    chunk_frame.pack(fill="x", padx=10, pady=8)

                    chunk_text = ch.get('text', ch.get('chunk', ''))
                    chunk_meaning = ch.get('meaning', '')

                    tk.Label(chunk_frame, text=f"Chunk {idx}",
                            font=("Arial", 11, "bold"), fg="#3498db", bg="white").pack(anchor="w", padx=10, pady=(8, 2))
                    tk.Label(chunk_frame, text=chunk_text,
                            font=("Arial", 12), fg="#2c3e50", bg="white", wraplength=600).pack(anchor="w", padx=10, pady=(2, 5))

                    meaning_frame = tk.Frame(chunk_frame, bg="#ecf0f1")
                    meaning_frame.pack(fill="x", padx=10, pady=(0, 8))
                    tk.Label(meaning_frame, text=f"Anlamı: {chunk_meaning}",
                            font=("Arial", 11), fg="#27ae60", bg="#ecf0f1", wraplength=580).pack(anchor="w", padx=10, pady=5)
            else:
                msg = ("Bu cümle için chunk analizi bulunamadı.\n\n"
                       "kelimeler.toml dosyasında [chunk] bölümü olmayabilir.")
                tk.Label(chunk_tab, text=msg, font=("Arial", 11),
                         fg="#7f8c8d", justify="center").pack(expand=True)
            
            # --- Türkçe Çeviri sekmesi ---
            trans_tab = ttk.Frame(notebook, padding=8)
            notebook.add(trans_tab, text="🇹🇷 Türkçe Çeviri")
            
            if turkish_sentence:
                tk.Label(trans_tab, text="Türkçe Cümle Çevirisi:",
                         font=("Arial", 11, "bold"), fg="#2c3e50").pack(anchor="w", pady=(0, 5))
                trans_text = scrolledtext.ScrolledText(trans_tab, font=("Arial", 12), 
                                                        wrap="word", height=4, bg="#eafaf1")
                trans_text.insert("1.0", turkish_sentence)
                trans_text.config(state="disabled")
                trans_text.pack(fill="x", pady=(0, 10))
            else:
                tk.Label(trans_tab, text="Türkçe çeviri bulunamadı.",
                         font=("Arial", 11), fg="#7f8c8d").pack(expand=True)
            
            tk.Label(info_win, text="✅ kelimeler.toml'den yüklendi", 
                     font=("Arial", 9), fg="#27ae60", bg="#f0f4f8").pack(pady=(0, 5))

        threading.Thread(target=_io_worker, daemon=True).start()
        
        tk.Button(info_win, text="Kapat", command=info_win.destroy,
                  font=("Arial", 10), bg="#e74c3c", fg="white").pack(pady=5)

    def make_highlight(self, text_widget, word):
        def highlight(event):
            text_widget.config(state='normal')
            text_widget.tag_remove('highlight', '1.0', 'end')
            text_widget.tag_remove('highlight2', '1.0', 'end')
            start = '1.0'
            position = 0
            while True:
                pos = text_widget.search(rf'\m{re.escape(word)}\M', start, 'end', nocase=True, regexp=True)
                if not pos:
                    break
                end = f"{pos}+{len(word)}c"
                position += 1
                # İlk geçiş için kırmızı, ikinci geçiş için mavi renk
                if position == 1:
                    text_widget.tag_add('highlight', pos, end)
                else:
                    text_widget.tag_add('highlight2', pos, end)
                start = end
            text_widget.tag_config('highlight', foreground='red', font=("Arial", 13, "bold"), background='yellow')
            text_widget.tag_config('highlight2', foreground='blue', font=("Arial", 13, "bold"), background='lightblue')
            text_widget.config(state='disabled')
        return highlight

    def filter_current_word(self, word, sentence):
        if not hasattr(self, 'data_loader') or not self.data_loader:
            messagebox.showwarning("Uyarı", "Filtreleme sistemi şu anda kullanılamıyor.")
            return
        self.stop_timer()
        decision = self.data_loader.ask_user_during_study(word, sentence)
        # HATA 23 DÜZELTMESİ: True=filtrele (Evet), False=dahil et (Hayır)
        if decision:  # Kullanıcı "Evet" dediğinde filtrele (çıkar)
            # ask_user_during_study() içinde zaten TOML'a kaydediliyor
            messagebox.showinfo("✅ Filtrelendi", f"'{word}' kelimesi bir sonraki oturumlarda otomatik olarak filtrelenecek.")
            word_lower = word.lower().strip()
            self.entries = [e for e in self.entries if (hasattr(e, 'english') and e.english.lower().strip() != word_lower)]
            if hasattr(self, 'all_entries'):
                self.all_entries = [e for e in self.all_entries if (hasattr(e, 'english') and e.english.lower().strip() != word_lower)]
            if len(self.entries) == 0:
                messagebox.showinfo("Bitti", "Tüm kelimeler filtrelenerek çıkarıldı!")
                self.close_flashcard()
                return
            if self.current_index >= len(self.entries):
                self.current_index = len(self.entries) - 1
            self.show_card()

    def delete_current_sentence(self, sentence):
        """Cümleyi ve analizini TOML'dan siler"""
        if not sentence:
            messagebox.showwarning("Uyarı", "Cümle bilgisi bulunamadı!")
            return

        if not hasattr(self, 'data_loader') or not self.data_loader:
            messagebox.showwarning("Uyarı", "Veri yükleyici şu anda kullanılamıyor.")
            return

        # Onay dialog'u
        confirm = messagebox.askyesno(
            "Cümleyi Sil",
            f"Bu cümleyi ve analizini kalıcı olarak silmek istediğinizden emin misiniz?\n\nCümle: \"{sentence[:100]}...\"\n\nBu işlem geri alınamaz.",
            parent=self.window
        )

        if not confirm:
            return

                # Silme işlemi (eski MD5 anahtarlı kayıtlar için yedek anahtar da denenir)
        self.stop_timer()
        success = self.data_loader.delete_sentence_analysis(_sentence_key(sentence))
        if not success:
            legacy_key = "s_" + hashlib.md5(
                sentence.strip().encode("utf-8")
            ).hexdigest()[:12]
            success = self.data_loader.delete_sentence_analysis(legacy_key)

        if success:
            messagebox.showinfo("✅ Silindi", "Cümle analizi başarıyla silindi.")

            # Bu cümleye ait kelimeleri entries'den kaldır
            sentence_lower = sentence.lower().strip()
            original_count = len(self.entries)
            self.entries = [e for e in self.entries if (hasattr(e, 'sentence') and e.sentence.lower().strip() != sentence_lower)]
            if hasattr(self, 'all_entries'):
                self.all_entries = [e for e in self.all_entries if (hasattr(e, 'sentence') and e.sentence.lower().strip() != sentence_lower)]

            removed_count = original_count - len(self.entries)
            if removed_count > 0:
                messagebox.showinfo("Bilgi", f"{removed_count} kelime çalışma listesinden kaldırıldı.")

            # Boş kontrol
            if len(self.entries) == 0:
                messagebox.showinfo("Bitti", "Tüm kelimeler silindi!")
                self.close_flashcard()
                return

            # Index güncelle
            if self.current_index >= len(self.entries):
                self.current_index = len(self.entries) - 1

            self.show_card()
        else:
            messagebox.showerror("Hata", "Cümle analizi silinemedi. Log dosyasını kontrol edin.")
