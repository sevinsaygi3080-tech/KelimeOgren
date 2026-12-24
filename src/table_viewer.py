"""Kelime Öğren - sözlük, açıklama ve tablo görüntüleyicileri."""

import os
import re
import tempfile
import threading
import tkinter as tk
from tkinter import messagebox, scrolledtext, ttk

from .analysis import extract_sentence_elements_from_analysis
from .common import (
    ZEYREK_AVAILABLE,
    _make_scoped_scroll,
    _validate_chunks_language_impl,
    build_analysis_html,
    logger,
)

class TableViewer:
    def __init__(self, parent, table_html, sentence, data_loader=None):
        self.window = tk.Toplevel(parent)
        self.window.title("Cümle Analizi Tablosu")
        self.window.geometry("1000x700")
        self.window.configure(bg="#f8f9fa")
        self.data_loader = data_loader
        
        main_frame = tk.Frame(self.window, bg="#f8f9fa", padx=20, pady=20)
        main_frame.pack(fill=tk.BOTH, expand=True)
        title_label = tk.Label(main_frame, text="Cümle Analizi ve Kelime Tablosu",font=("Arial", 16, "bold"), bg="#f8f9fa", fg="#2c3e50")
        title_label.pack(pady=(0, 15))
        sentence_frame = tk.LabelFrame(main_frame, text="Analiz Edilen Cümle",font=("Arial", 12, "bold"), bg="#f8f9fa", fg="#34495e")
        sentence_frame.pack(fill="x", pady=(0, 20))
        # Cümle gösterim mantığını iyileştir
        display_sentence = sentence
        ai_result = None
        
        # Eğer sentence bir analiz içeriyorsa, oradan cümleyi çıkar
        if isinstance(sentence, str) and len(sentence) > 100:
            ai_result = sentence
            sentence_match = re.search(r'Cümle:\s*"([^"]+)"', ai_result)
            if sentence_match:
                display_sentence = sentence_match.group(1)
            else:
                    # İlk tırnak içindeki uzun metni dene
                    all_quotes = re.findall(r'"([^"]{20,})"', ai_result)
                    if all_quotes:
                        display_sentence = all_quotes[0]
                    else:
                        # Cümle çok uzunsa kısalt
                        if len(str(sentence)) > 200:
                            display_sentence = str(sentence)[:200] + "..."
                        else:
                            display_sentence = sentence
        elif isinstance(sentence, str) and len(sentence) > 200:
            # Çok uzun cümleleri kısalt
            display_sentence = sentence[:200] + "..."
        sentence_label = tk.Label(sentence_frame, text=display_sentence,
                                font=("Arial", 11), bg="#f8f9fa", fg="#2c3e50",
                                wraplength=850, justify="left")
        sentence_label.pack(padx=15, pady=10)

        # Scrollable container for content and button
        scroll_container = tk.Canvas(main_frame, bg="#f8f9fa", highlightthickness=0)
        scrollbar = ttk.Scrollbar(main_frame, orient="vertical", command=scroll_container.yview)
        scrollable_frame = tk.Frame(scroll_container, bg="#f8f9fa")

        scrollable_frame.bind(
            "<Configure>",
            lambda e: scroll_container.configure(scrollregion=scroll_container.bbox("all"))
        )

        # Scoped mousewheel binding
        _bind_scroll, _unbind_scroll = _make_scoped_scroll(scroll_container)
        _bind_scroll()
        self.window.bind("<Destroy>", lambda e: _unbind_scroll())

        scroll_container.create_window((0, 0), window=scrollable_frame, anchor="nw")
        scroll_container.configure(yscrollcommand=scrollbar.set)

        scroll_container.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        content_frame = tk.LabelFrame(scrollable_frame, text="Analiz Sonuçları",
                                    font=("Arial", 12, "bold"), bg="#f8f9fa", fg="#34495e")
        content_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        if ai_result:
            self.display_ai_analysis(content_frame, ai_result)
        elif table_html:
            self.display_table_data(content_frame, table_html)
        else:
            no_table_label = tk.Label(content_frame, text="Bu kelime için tablo verisi bulunamadı.",
                                    font=("Arial", 11), bg="#f8f9fa", fg="#7f8c8d")
            no_table_label.pack(pady=20)
        self.create_close_button(scrollable_frame)
        self.center_window()
    
    def create_close_button(self, parent_frame):
        """Kapat butonu oluştur - override edilebilir"""
        close_button = tk.Button(parent_frame, text="Kapat", command=self.window.destroy,
                               font=("Arial", 11), bg="#e74c3c", fg="white",
                               padx=20, pady=5, cursor="hand2")
        close_button.pack(pady=(10, 10))
    
    def display_ai_analysis(self, parent_frame, ai_result):
        notebook = ttk.Notebook(parent_frame)
        notebook.pack(fill="both", expand=True, padx=10, pady=10)
        raw_frame = ttk.Frame(notebook, padding=10)
        notebook.add(raw_frame, text="Tam Analiz")
        text_widget = scrolledtext.ScrolledText(raw_frame, font=("Arial", 10), wrap="word", height=25)
        text_widget.pack(fill="both", expand=True)
        # Format işaretleyicilerini temizle
        cleaned_result = ai_result or "AI analizi alınamadı."
        format_markers = [
            r'\[SENTENCE_ANALYSIS_START\]', r'\[SENTENCE_ANALYSIS_END\]',
            r'\[WORD_TABLE_START\]', r'\[WORD_TABLE_END\]',
            r'\[CHUNK_START\]', r'\[CHUNK_END\]',
            r'\[TRANSLATION_START\]', r'\[TRANSLATION_END\]'
        ]
        for marker in format_markers:
            cleaned_result = re.sub(marker, '', cleaned_result)
        text_widget.insert("1.0", cleaned_result.strip())
        text_widget.config(state="disabled")
        table_data = self.extract_table_from_ai_result(ai_result)
        if table_data:
            table_frame = ttk.Frame(notebook, padding=10)
            notebook.add(table_frame, text="Kelime Tablosu")
            self.create_table_view(table_frame, table_data)
        translation = self.extract_translation_from_ai_result(ai_result)
        if translation:
            translation_frame = ttk.Frame(notebook, padding=10)
            notebook.add(translation_frame, text="Türkçe Çeviri")
            translation_label = tk.Label(translation_frame, text="Türkçe Çeviri:",
                                        font=("Arial", 12, "bold"), fg="#2c3e50")
            translation_label.pack(anchor="w", pady=(10, 5))
            translation_text = tk.Label(translation_frame, text=translation,
                                      font=("Arial", 11), fg="#27ae60",
                                      wraplength=800, justify="left")
            translation_text.pack(anchor="w", padx=20, pady=10)
    
    def extract_table_from_ai_result(self, ai_result) -> str:
        """AI sonucundan KELİME tablosunu çıkar - SADECE TOML format"""
        if not ai_result:
            return None

        data_rows = []

        # SADECE TOML format - Markdown YOK
        # Hem [words] section hem de words = [ formatını destekle
        if '[words]' in ai_result:
            words_match = re.search(r'\[words\].*?(?=\[grammar\]|\[translation\]|\[chunks\]|\Z)', ai_result, re.DOTALL | re.IGNORECASE)
            if words_match:
                words_section = words_match.group(0)
            else:
                words_section = ai_result
        elif 'words = [' in ai_result:
            # words = [ formatı - section header yok
            words_match = re.search(r'words\s*=\s*\[.*?\](?=\s*(?:grammar|translation|chunks|\[|$))', ai_result, re.DOTALL | re.IGNORECASE)
            if words_match:
                words_section = words_match.group(0)
            else:
                # Son çare: words = [ ile başlayan kısmı al
                words_start = ai_result.find('words = [')
                if words_start != -1:
                    # Array'in sonunu bul
                    bracket_count = 0
                    in_array = False
                    array_end = words_start
                    for i, char in enumerate(ai_result[words_start:], words_start):
                        if char == '[':
                            bracket_count += 1
                            in_array = True
                        elif char == ']':
                            bracket_count -= 1
                            if bracket_count == 0 and in_array:
                                array_end = i + 1
                                break
                    words_section = ai_result[words_start:array_end]
                else:
                    words_section = ai_result
        elif 'word = "' in ai_result:
            words_section = ai_result
        else:
            return None

        # HATA-O6: Blok bazlı parse - alan sırası bağımsız
        obj_blocks = re.findall(r'\{([^}]+)\}', words_section, re.DOTALL)
        for block in obj_blocks:
            w = re.search(r'word\s*=\s*"([^"]*)"', block)
            m = re.search(r'meaning\s*=\s*"([^"]*)"', block)
            e = re.search(r'element\s*=\s*"([^"]*)"', block)
            if w and m:
                data_rows.append({'word': w.group(1), 'meaning': m.group(1), 'element': e.group(1) if e else ''})
        # Fallback: satır bazlı parse (blok parse başarısız olursa)
        if not data_rows:
            for line in words_section.split('\n'):
                line = line.strip()
                if 'word = "' in line and 'meaning = "' in line:
                    w = re.search(r'word\s*=\s*"([^"]+)"', line)
                    m = re.search(r'meaning\s*=\s*"([^"]+)"', line)
                    e = re.search(r'element\s*=\s*"([^"]+)"', line)
                    if w and m:
                        data_rows.append({'word': w.group(1), 'meaning': m.group(1), 'element': e.group(1) if e else ''})
        if data_rows:
            return data_rows

        return data_rows if data_rows else None
    
    def extract_translation_from_ai_result(self, ai_result) -> str:
        """Türkçe çeviriyi TOML formatindan çıkar - SADECE TOML"""
        if not ai_result:
            return None

        # SADECE TOML format - Markdown YOK
        # [translation] section'ını bul
        translation_match = re.search(
            r'\[translation\].*?turkish\s*=\s*"([^"]+)"',
            ai_result, re.IGNORECASE | re.DOTALL
        )
        
        if translation_match:
            translation = translation_match.group(1).strip()
            if translation and len(translation) > 5:
                if not self.looks_like_english(translation):
                    logger.info(f"✅ TOML Türkçe çeviri bulundu: {translation[:50]}...")
                    return translation
                else:
                    logger.warning(f"⚠️ TOML çeviri Türkçe değil: {translation[:50]}...")
        
        logger.warning("❌ TOML Türkçe çeviri bulunamadı")
        return "Çeviri bulunamadı"
    

    def looks_like_english(self, text: str) -> bool:
        """True → İngilizce, False → Türkçe.

        Karar sırası:
        1. Türkçe özel karakter → kesin Türkçe
        2. İki+ İngilizce işlev kelimesi → kesin İngilizce
        3. ZEYREK analiz sonucu VAR + Türkçe ek VAR → Türkçe
        4. Yalnızca Türkçe ek → Türkçe (ZEYREK yoksa)
        5. Varsayılan → İngilizce
        """
        if not text or len(text.strip()) < 2:
            return True

        clean = re.sub(r'[^\w\s]', '', text).strip()
        if not clean:
            return True

        # 1. Türkçeye özgü karakterler — hızlı karar, ZEYREK gereksiz
        if any(ch in 'çğışöüÇĞİŞÖÜ' for ch in clean):
            return False

        words = clean.lower().split()

        # 2. İngilizce işlev kelimeleri — iki veya daha fazlası → İngilizce
        EN_MARKERS = {
            'the','and','is','are','was','were','with','from',
            'this','that','for','have','has','been','will','would',
            'could','should','may','might','must',
        }
        if sum(1 for w in words if w in EN_MARKERS) >= 2:
            return True

        # Türkçe ek seti — morfolojik kanıt
        TR_SUFFIXES = {
            'lık','lik','luk','lük','lar','ler','dan','den','tan','ten',
            'da','de','ta','te','ın','in','un','ün','yor','mak','mek',
            'dı','di','du','dü','tı','ti','tu','tü',
            'mış','miş','muş','müş','acak','ecek','arak','erek',
            'ince','unca','ünce','nca','nce',
        }

        def _has_tr_suffix(word: str) -> bool:
            """Kelimenin Türkçe ek ile bitip bitmediğini kontrol eder."""
            w = word.lower()
            return any(
                w.endswith(suf) and len(w) > len(suf) + 1
                for suf in TR_SUFFIXES
            )

        turkish_count = 0

        # 3. ZEYREK destekli kontrol — analiz var VE Türkçe ek var → güvenilir kanıt
        if ZEYREK_AVAILABLE and hasattr(self, '_zeyrek_analyzer') and self._zeyrek_analyzer:
            for word in words:
                if len(word) < 3:
                    continue
                try:
                    results = self._zeyrek_analyzer.analyze(word)
                    # ✅ Düzeltme: salt "analiz döndü" Türkçe kanıtı değil.
                    #    Her iki koşul birlikte → güvenilir Türkçe tespiti.
                    if results and _has_tr_suffix(word):
                        turkish_count += 1
                        if turkish_count >= 2:
                            return False
                except Exception as e:
                    logger.debug(f"_looks_like_english Zeyrek hatası: {e}")

        else:
            # 4. ZEYREK yoksa yalnızca ek kontrolü
            for word in words:
                if len(word) >= 3 and _has_tr_suffix(word):
                    turkish_count += 1
                    if turkish_count >= 2:
                        return False

        # 5. Yeterli Türkçe kanıt yok → İngilizce kabul et
        return True
    
    def create_table_view(self, parent_frame, table_data) -> None:
        columns = ("Kelime", "Bağlamdaki Anlamı", "Cümle Öğesi")
        tree = ttk.Treeview(parent_frame, columns=columns, show="headings", height=15)
        for col in columns:
            tree.heading(col, text=col)
            tree.column(col, width=250, anchor="w")
        for row in table_data:
            tree.insert("", "end", values=(
                row['word'], 
                row['meaning'], 
                row['element']
            ))
        scrollbar = ttk.Scrollbar(parent_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
    
    def display_table_data(self, parent_frame, table_html) -> None:
        matches = []
        # HATA-O7: TOML format desteği ekle
        if 'word = "' in table_html or '[words]' in table_html:
            words_match = re.search(r'\[words\].*?(?=\[grammar\]|\[translation\]|\[chunks\]|\Z)', table_html, re.DOTALL | re.IGNORECASE)
            if words_match:
                words_section = words_match.group(0)
                obj_blocks = re.findall(r'\{([^}]+)\}', words_section, re.DOTALL)
                for block in obj_blocks:
                    w = re.search(r'word\s*=\s*"([^"]*)"', block)
                    m = re.search(r'meaning\s*=\s*"([^"]*)"', block)
                    e = re.search(r'element\s*=\s*"([^"]*)"', block)
                    if w and m:
                        matches.append((w.group(1), m.group(1), e.group(1) if e else ''))
        # HTML tablosunu dene (Cohere formatı)
        if not matches:
            row_pattern = r'<tr>\s*<td class="english-word">([^<]+)</td>\s*<td class="turkish-meaning">([^<]+)</td>\s*<td class="sentence-element">([^<]+)</td>\s*</tr>'
            html_matches = re.findall(row_pattern, table_html, re.DOTALL)
            matches = html_matches
        
        if matches:
            tree_frame = tk.Frame(parent_frame, bg="#f8f9fa")
            tree_frame.pack(fill="both", expand=True, padx=10, pady=10)
            columns = ("Kelime", "Bağlamdaki Anlamı", "Cümle Öğesi")
            tree = ttk.Treeview(tree_frame, columns=columns, show="headings", height=15)
            for col in columns:
                tree.heading(col, text=col)
                tree.column(col, width=250, anchor="w")
            for match in matches:
                english_word = match[0].strip()
                meaning = match[1].strip()
                element = match[2].strip()
                
                # Boş satırları ve separator satırlarını atla
                if english_word and meaning and len(english_word) > 1 and not all(c in '-|' for c in english_word):
                    tree.insert("", "end", values=(english_word, meaning, element))
            scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=tree.yview)
            tree.configure(yscrollcommand=scrollbar.set)
            tree.pack(side="left", fill="both", expand=True)
            scrollbar.pack(side="right", fill="y")
        else:
            text_widget = scrolledtext.ScrolledText(parent_frame, wrap="word", font=("Arial", 10),
                                                  bg="white", height=20)
            text_widget.insert("1.0", "Tablo verisi formatlanamadı. Ham veri:\n" + table_html)
            text_widget.config(state="disabled")
            text_widget.pack(fill="both", expand=True, padx=10, pady=10)
    
    def center_window(self):
        try:
            if not self.window.winfo_exists(): return
        except tk.TclError: return
        self.window.update_idletasks()
        width = self.window.winfo_width()
        height = self.window.winfo_height()
        x = (self.window.winfo_screenwidth() // 2) - (width // 2)
        y = (self.window.winfo_screenheight() // 2) - (height // 2)
        self.window.geometry(f"{width}x{height}+{x}+{y}")

class EnhancedTableViewer(TableViewer):
    """Gelişmiş cümle analizi görüntüleyici"""
    
    def __init__(self, parent, table_html, sentence, data_loader=None, save_on_confirm=False, parent_app=None):
        super().__init__(parent, table_html, sentence, data_loader)
        self.save_on_confirm = save_on_confirm
        self.sentence = sentence
        self.parent_app = parent_app
        # Pencere kapatma protocol handler'ı - onay dialogunu önle
        self.window.protocol("WM_DELETE_WINDOW", self.on_close)
    
    def create_close_button(self, parent_frame):
        """'Tamam' butonu oluştur - override"""
        close_button = tk.Button(parent_frame, text="Tamam", command=self.on_confirm,
                               font=("Arial", 11), bg="#27ae60", fg="white",
                               padx=20, pady=5, cursor="hand2")
        close_button.pack(pady=(10, 10))
    
    def on_confirm(self):
        """Tamam butonuna basıldığında - pencereyi kapat ve arka planda kaydet"""
        # Pencereyi hemen kapat
        self.window.destroy()
        
        # Kayıt işlemini arka planda yap
        if self.save_on_confirm and self.sentence and self.data_loader:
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
                        original_sentence = self.sentence[:100]  # Fallback: ilk 100 karakter
                    saved = self.data_loader.save_sentence_analysis_to_toml(original_sentence, self.sentence, provider=provider)
                    
                    if not saved:
                        # UI güncellemesi için ana thread'e geri dön
                        if self.parent_app and hasattr(self.parent_app, 'root'):
                            self.parent_app.root.after(0, lambda: messagebox.showinfo("Bilgi", "Bu cümle zaten daha önce analiz edilmiş ve kaydedilmiş."))
                    else:
                        # Cümle analizi sonrası kelime listesini güncelle
                        if self.parent_app and hasattr(self.parent_app, 'last_file_path'):
                            if self.parent_app.last_file_path and os.path.exists(self.parent_app.last_file_path):
                                self.parent_app.entries = self.data_loader.parse_kelimeler_toml_native(self.parent_app.last_file_path)
                                if self.parent_app and hasattr(self.parent_app, 'root') and hasattr(self.parent_app, 'file_status_label'):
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
    
    def get_sentence_from_ai_result(self, ai_result) -> str:
        """✅ GELİŞTİRİLMİŞ: AI sonucundan orijinal cümleyi çıkar - DÜZELTİLDİ"""
        if not ai_result:
            return "Cümle bulunamadı"

        # Öncelikle daha spesifik pattern'lerle dene
        sentence_patterns = [
            r'Cümle:\s*\*\*"([^"]+)"\*\*',
            r'Cümle:\s*"([^"]+)"',
            r'İngilizce Cümle[:\s]*"([^"]+)"',
            r'Orijinal Cümle[:\s]*"([^"]+)"',
            r'Sentence[:\s]*"([^"]+)"',
            r'\[words\].*?original_sentence\s*=\s*"([^"]+)"',
            r'Analiz Edilen Cümle[:\s]*"([^"]+)"',
            # TOML format: original_sentence comes before [words]
            r'original_sentence\s*=\s*"([^"]+)"',
        ]
        
        for pattern in sentence_patterns:
            match = re.search(pattern, ai_result, re.IGNORECASE)
            if match:
                sentence = match.group(1).strip()
                if len(sentence) > 10:  # Anlamlı bir cümle uzunluğu kontrolü
                    return sentence
        
        # Ollama formatı için ek kontrol - [SENTENCE_ANALYSIS_START] ile başlayan format
        if "[SENTENCE_ANALYSIS_START]" in ai_result:
            # İlk cümleyi bulmaya çalış
            lines = ai_result.split('\n')
            for line in lines:
                line = line.strip()
                if line and not line.startswith('[') and not line.startswith('-') and len(line) > 10:
                    # Cümle olabilecek bir satır bulundu
                    if not any(keyword in line.lower() for keyword in ['yapı:', 'anlam:', 'dilbilgisi:', 'structure:', 'meaning:', 'grammar:']):
                        return line[:200]  # İlk 200 karakteri al
        
        # Eğer spesifik pattern'lerle bulamazsak, bölüm başlığından sonraki ilk tırnak içini ara
        section_match = re.search(r'\[words\](.*?)(?=\[|\Z)', ai_result, re.IGNORECASE | re.DOTALL)
        if section_match:
            section_content = section_match.group(1)
            # Bölüm içindeki ilk tırnak içi metni ara
            quote_match = re.search(r'"([^"]{15,})"', section_content)
            if quote_match:
                potential_sentence = quote_match.group(1).strip()
                # Basit bir İngilizce cümle kontrolü
                if (len(potential_sentence.split()) >= 3 and 
                    any(word in potential_sentence.lower() for word in ['the', 'is', 'are', 'was', 'were', 'and', 'but', 'for'])):
                    return potential_sentence
        
        # Son çare: tüm metindeki en uzun tırnak içi İngilizce metni bul
        all_quotes = re.findall(r'"([^"]{20,})"', ai_result)
        if all_quotes:
            # En uzun tırnak içi metni al ve İngilizce olup olmadığını kontrol et
            longest_quote = max(all_quotes, key=len)
            # Basit İngilizce kelime varlığı kontrolü
            english_indicators = ['the', 'is', 'are', 'was', 'were', 'and', 'but', 'for', 'with', 'that', 'this']
            if any(indicator in longest_quote.lower() for indicator in english_indicators):
                return longest_quote.strip()
        
        return "Cümle bulunamadı"
    
    def display_ai_analysis(self, parent_frame, ai_result):
        """✅ GÜNCELLENDİ: Gelişmiş cümle analizi görüntüleme - CÜMLE BULMA İYİLEŞTİRİLDİ"""
        notebook = ttk.Notebook(parent_frame)
        notebook.pack(fill="both", expand=True, padx=10, pady=10)
        
        # 1. Tam Analiz Sekmesi - Format işaretleyicilerini temizle
        raw_frame = ttk.Frame(notebook, padding=10)
        notebook.add(raw_frame, text="📋 Tam Analiz")
        text_widget = scrolledtext.ScrolledText(raw_frame, font=("Arial", 10), wrap="word", height=20)
        text_widget.pack(fill="both", expand=True)
        
        # Format işaretleyicilerini temizle
        cleaned_result = ai_result or "AI analizi alınamadı."
        format_markers = [
            r'\[SENTENCE_ANALYSIS_START\]', r'\[SENTENCE_ANALYSIS_END\]',
            r'\[WORD_TABLE_START\]', r'\[WORD_TABLE_END\]',
            r'\[CHUNK_START\]', r'\[CHUNK_END\]',
            r'\[TRANSLATION_START\]', r'\[TRANSLATION_END\]'
        ]
        for marker in format_markers:
            cleaned_result = re.sub(marker, '', cleaned_result)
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
            # Cümle öğesi verisi yoksa bilgi mesajı göster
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
            # Chunk verisi yoksa bilgi mesajı göster
            no_chunk_label = tk.Label(chunks_new_frame,
                                     text="⚠️ Bu cümle için chunk analizi bulunamadı.\n\n"
                                          "AI'dan gelen yanıtta '[chunk]' bölümü olmayabilir veya\n"
                                          "format farklı olabilir.\n\n"
                                          "Tam Analiz sekmesinden ham veriyi kontrol edebilirsiniz.",
                                     font=("Arial", 11), fg="#7f8c8d", bg="#f8f9fa",
                                     justify="center")
            no_chunk_label.pack(expand=True, pady=50)
            logger.warning(f"⚠️ Chunk analizi bulunamadı. AI sonucu: {ai_result[:200] if ai_result else 'None'}...")

        # 6. Türkçe Çeviri Sekmesi - ✅ GÜNCELLENDİ: DAHA GÜVENLİ ÇEVİRİ GÖSTERİMİ
        translation = self.extract_translation_from_ai_result(ai_result)
        translation_frame = ttk.Frame(notebook, padding=10)
        notebook.add(translation_frame, text="🔤 Çeviri")
        
        # Ana çerçeve
        main_trans_frame = tk.Frame(translation_frame)
        main_trans_frame.pack(fill="both", expand=True, padx=10, pady=10)
        
        # ✅ İYİLEŞTİRİLDİ: Cümle bulma algoritması güçlendirildi
        original_label = tk.Label(main_trans_frame, text="İngilizce Cümle:", 
                                font=("Arial", 12, "bold"), fg="#2c3e50")
        original_label.pack(anchor="w", pady=(0, 5))
        
        original_sentence = self.get_sentence_from_ai_result(ai_result)
        original_text = tk.Text(main_trans_frame, font=("Arial", 11), wrap="word", 
                              height=3, bg="#f8f9fa", relief="flat")
        original_text.pack(fill="x", pady=(0, 15))
        
        if original_sentence != "Cümle bulunamadı":
            original_text.insert("1.0", original_sentence)
            sentence_status = "✅ Bulundu"
            sentence_color = "#27ae60"
        else:
            # Cümle bulunamazsa yardımcı bilgi göster
            original_text.insert("1.0", "Orijinal cümle AI yanıtında tespit edilemedi.\n\n"
                                   "AI yanıtının 'Cümle:' başlığı altında cümleyi vermesi gerekiyor.\n"
                                   "Tam analiz sekmesinden ham AI yanıtını inceleyebilirsiniz.")
            sentence_status = "⚠️ Bulunamadı"
            sentence_color = "#e74c3c"
        
        original_text.config(state="disabled")
        
        # Cümle durumu göstergesi
        sentence_status_frame = tk.Frame(main_trans_frame)
        sentence_status_frame.pack(fill="x", pady=5)
        tk.Label(sentence_status_frame, text="Cümle Durumu:", 
               font=("Arial", 10, "bold"), fg="#7f8c8d").pack(side=tk.LEFT)
        tk.Label(sentence_status_frame, text=sentence_status, 
               font=("Arial", 10), fg=sentence_color).pack(side=tk.LEFT, padx=10)
        
        # Türkçe çeviri
        trans_label = tk.Label(main_trans_frame, text="Türkçe Çeviri:", 
                             font=("Arial", 12, "bold"), fg="#27ae60")
        trans_label.pack(anchor="w", pady=(15, 5))
        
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
        
        # Çeviri kalitesi değerlendirmesi
        quality_frame = tk.Frame(main_trans_frame)
        quality_frame.pack(fill="x", pady=10)
        quality_label = tk.Label(quality_frame, text="Çeviri Durumu:", 
                               font=("Arial", 10, "bold"), fg="#7f8c8d")
        quality_label.pack(side=tk.LEFT)
        quality_value = tk.Label(quality_frame, text=trans_status, 
                               font=("Arial", 10), fg=status_color)
        quality_value.pack(side=tk.LEFT, padx=10)
        
        # Yardımcı bilgiler
        if original_sentence == "Cümle bulunamadı" or translation == "Çeviri bulunamadı":
            help_label = tk.Label(main_trans_frame, 
                                text="💡 İpucu: AI'dan '[words]' ve '[translation]' başlıkları altında veri istediğinizden emin olun.",
                                font=("Arial", 9), fg="#e67e22", justify="left")
            help_label.pack(anchor="w", pady=5)
        
        # Tablo sekmesini varsayılan olarak göster (varsa)
        if table_tab_index is not None:
            notebook.select(table_tab_index)
            logger.info(f"📊 Tablo sekmesi aktif yapıldı (index: {table_tab_index})")
        
        # HTML Export butonu
        export_frame = tk.Frame(main_trans_frame, bg="#f8f9fa")
        export_frame.pack(fill="x", pady=(15, 5))
        tk.Button(export_frame, text="🌐 HTML Olarak Görüntüle", 
                 command=lambda: self.export_analysis_to_html(ai_result, original_sentence),
                 font=("Arial", 10), bg="#3498db", fg="white", padx=15).pack(side=tk.LEFT, padx=5)
    
    def export_analysis_to_html(self, ai_result, sentence) -> str:
        """Cümle analizini HTML olarak dışa aktar ve tarayıcıda aç"""
        if not ai_result:
            messagebox.showwarning("Uyarı", "Görüntülenecek analiz bulunamadı.")
            return

        # AI yanıtından parçaları çıkar; bulunan her şey HTML'e eklenir
        words = self.extract_table_from_ai_result(ai_result) or []
        translation = self.extract_translation_from_ai_result(ai_result) or ""
        if translation == "Çeviri bulunamadı":
            translation = ""
        try:
            grammar = self.extract_grammar_analysis(ai_result) if hasattr(self, "extract_grammar_analysis") else {}
        except Exception:
            grammar = {}

        original = sentence
        if hasattr(self, "get_sentence_from_ai_result"):
            extracted = self.get_sentence_from_ai_result(ai_result)
            if extracted and extracted != "Cümle bulunamadı":
                original = extracted

        try:
            import webbrowser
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
    
    def extract_grammar_analysis(self, ai_result) -> dict:
        """Dilbilgisi analizini çaikar - DÜZELTÍLDÍ"""
        if not ai_result:
            return {}
        section = re.search(r'\[grammar\](.*?)(?=\[|\Z)', ai_result, re.DOTALL | re.IGNORECASE)
        if not section:
            return {}
        content = section.group(1)
        out = {}
        for key, label in (("structure", "Yapı"), ("tense", "Zaman"), ("voice", "Çatı")):
            m = re.search(rf'{key}\s*=\s*"([^"]+)"', content, re.IGNORECASE)
            if m:
                out[label] = re.sub(r'\s+', ' ', m.group(1).strip())
        return out
    
    def extract_sentence_elements(self, ai_result) -> dict:
        """Cümle öğelerini çıkarır - cümle_öğeleri için"""
        elements = []
        if not ai_result:
            logger.warning("⚠️ extract_sentence_elements: ai_result boş!")
            return elements

        # Modül fonksiyonunu kullan - cümle_öğeleri parser
        return extract_sentence_elements_from_analysis(ai_result)

    def validate_chunks_language(self, chunks, original_sentence):
        """
        Modül seviyesi merkezi implementasyona delege et.
        Zeyrek analyzer: merkezi singleton (_get_zeyrek_analyzer) kullanır.
        """
        return _validate_chunks_language_impl(
            chunks,
            original_sentence=original_sentence,
        )

    def extract_chunks_from_analysis(self, ai_result) -> list:
        """Yeni chunk analizi formatını çıkarır - chunk için"""
        chunks = []
        if not ai_result:
            logger.warning("⚠️ extract_chunks_from_analysis: ai_result boş!")
            return chunks

        # Modül fonksiyonunu kullan - chunk parser (yeni format)
        import sys
        module = sys.modules[__name__]
        return module.extract_chunks_from_analysis(ai_result)
    
    
    def create_grammar_view(self, parent_frame, grammar_data) -> None:
        """Dilbilgisi görünümü oluştur"""
        for section, content in grammar_data.items():
            section_frame = tk.Frame(parent_frame)
            section_frame.pack(fill="x", pady=5)
            tk.Label(section_frame, text=f"{section}:", 
                    font=("Arial", 11, "bold"), fg="#2c3e50").pack(anchor="w")
            tk.Label(section_frame, text=content,
                    font=("Arial", 10), fg="#34495e", wraplength=600, justify="left").pack(anchor="w")
    
    def create_enhanced_table_view(self, parent_frame, table_data) -> None:
        """Gelişmiş tablo görünümü - düzeltilmiş"""
        # Ana container frame
        container = tk.Frame(parent_frame, bg="#f8f9fa")
        container.pack(fill="both", expand=True, padx=5, pady=5)
        
        columns = ("Kelime", "Bağlamdaki Anlamı", "Cümle Öğesi", "Türkçe Karşılığı")
        tree = ttk.Treeview(container, columns=columns, show="headings", height=12)
        
        # Sütun genişlikleri
        tree.column("Kelime", width=100, anchor="w", minwidth=80)
        tree.column("Bağlamdaki Anlamı", width=300, anchor="w", minwidth=200)
        tree.column("Cümle Öğesi", width=150, anchor="w", minwidth=100)
        tree.column("Türkçe Karşılığı", width=120, anchor="w", minwidth=80)
        
        for col in columns:
            tree.heading(col, text=col)
        
        # Verileri ekle
        for row in table_data:
            turkish_meaning = self.simple_translate(row['word'])
            tree.insert("", "end", values=(
                row['word'], 
                row['meaning'], 
                row['element'],
                turkish_meaning
            ))
        
        # Scrollbar
        scrollbar = ttk.Scrollbar(container, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        
        # Pack
        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # Bilgi label
        info_label = tk.Label(parent_frame, 
                             text=f"Toplam {len(table_data)} kelime",
                             font=("Arial", 9), fg="#7f8c8d", bg="#f8f9fa")
        info_label.pack(anchor="e", padx=5, pady=(0, 5))
    
    def simple_translate(self, word) -> str:
        """Basit kelime çevirisi"""
        simple_dict = {
            "the": "belirli tanımlık",
            "a": "belirsiz tanımlık", 
            "an": "belirsiz tanımlık",
            "is": "olmak",
            "are": "olmak",
            "was": "olmak",
            "were": "olmak",
            "have": "sahip olmak",
            "has": "sahip olmak",
            "had": "sahip olmak",
            "do": "yapmak",
            "does": "yapmak",
            "did": "yapmak",
            "will": "gelecek zaman",
            "would": "koşul",
            "could": "yetenek",
            "should": "gereklilik",
            "may": "olasılık",
            "might": "olasılık",
            "must": "zorunluluk"
        }
        return simple_dict.get(word.lower(), "")

    def create_chunks_view(self, parent_frame, chunks_data) -> None:
        """Cümle öğeleri görünümü — NP/VP/PP dilbilgisi yapısı."""
        if not chunks_data:
            tk.Label(
                parent_frame,
                text="Cümle analizi bulunamadı.",
                font=("Arial", 11), fg="#7f8c8d", bg="#f8f9fa",
            ).pack(pady=20)
            return

        tk.Label(
            parent_frame,
            text="🔍 Dilbilgisi Yapısı (Cümle Öğeleri)",
            font=("Arial", 14, "bold"), fg="#2c3e50", bg="#f8f9fa",
        ).pack(pady=(0, 15))

        # Scrollable alan
        canvas    = tk.Canvas(parent_frame, bg="#f8f9fa", highlightthickness=0)
        scrollbar = ttk.Scrollbar(parent_frame, orient="vertical", command=canvas.yview)
        inner     = tk.Frame(canvas, bg="#f8f9fa")

        inner.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all")),
        )
        canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        # HATA-O13: _make_scoped_scroll kullan (manuel binding yerine)
        _bind_scroll, _unbind_scroll = _make_scoped_scroll(canvas)
        _bind_scroll()
        # Not: _unbind_scroll otomatik olarak canvas destroy edildiğinde çağrılır

        canvas.pack(side="left",  fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        TYPE_COLORS = {
            "NP":   "#3498db",
            "VP":   "#e74c3c",
            "PP":   "#27ae60",
            "ADJP": "#9b59b6",
            "ADVP": "#f39c12",
            "CP":   "#1abc9c",
        }

        for element in chunks_data:
            chunk_text = element.get('chunk', element.get('text', ''))
            elem_type  = element.get('type', '')
            elem_func  = element.get('function', '')
            elem_trans = element.get('translation', '')

            color = TYPE_COLORS.get(elem_type.upper(), "#7f8c8d")

            card = tk.Frame(inner, bg="white", relief="ridge", borderwidth=2)
            card.pack(fill="x", padx=10, pady=5)

            # Tür rozeti + metin
            top = tk.Frame(card, bg="white")
            top.pack(fill="x", padx=10, pady=(8, 2))

            tk.Label(
                top, text=elem_type,
                font=("Arial", 10, "bold"), fg="white", bg=color,
                padx=8, pady=2,
            ).pack(side="left", padx=(0, 10))

            tk.Label(
                top, text=chunk_text,
                font=("Arial", 12, "bold"), fg="#2c3e50", bg="white",
            ).pack(side="left")

            if elem_func:
                tk.Label(
                    card, text=f"Görev: {elem_func}",
                    font=("Arial", 10), fg="#7f8c8d", bg="white",
                ).pack(anchor="w", padx=10, pady=(0, 2))

            if elem_trans:
                row = tk.Frame(card, bg="#ecf0f1")
                row.pack(fill="x", padx=10, pady=(0, 8))
                tk.Label(
                    row, text=f"Türkçe: {elem_trans}",
                    font=("Arial", 11), fg="#27ae60", bg="#ecf0f1",
                    wraplength=680,
                ).pack(anchor="w", padx=10, pady=5)

        tk.Label(
            parent_frame,
            text=f"Toplam {len(chunks_data)} cümle öğesi",
            font=("Arial", 9), fg="#7f8c8d", bg="#f8f9fa",
        ).pack(anchor="e", padx=5, pady=5)

    def create_new_chunks_view(self, parent_frame, chunks_data) -> None:
        """Yeni chunk analizi görünümü oluştur (Chunk N – metin, Anlamı: açıklama)"""
        if not chunks_data:
            tk.Label(parent_frame, text="Chunk analizi bulunamadı.",
                    font=("Arial", 11), fg="#7f8c8d", bg="#f8f9fa").pack(pady=20)
            return

        # Başlık
        header = tk.Label(parent_frame, text="🧩 Anlamlı Kelime Grupları (Chunks)",
                         font=("Arial", 14, "bold"), fg="#2c3e50", bg="#f8f9fa")
        header.pack(pady=(0, 15))

        # Scrollable frame
        canvas = tk.Canvas(parent_frame, bg="#f8f9fa", highlightthickness=0)
        scrollbar = ttk.Scrollbar(parent_frame, orient="vertical", command=canvas.yview)
        scrollable_frame = tk.Frame(canvas, bg="#f8f9fa")

        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )

        # Scoped mousewheel binding
        _bind_scroll, _unbind_scroll = _make_scoped_scroll(canvas)
        _bind_scroll()
        # HATA-O12: info_win üzerinde bind et (parent_frame değil)
        info_win = parent_frame.winfo_toplevel()
        info_win.bind("<Destroy>", lambda e: _unbind_scroll(), add=True)

        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # Chunk kartları
        # HATA-O19: enumerate kullanarak O(n²)'den O(n)'e düşür
        for idx, chunk in enumerate(chunks_data, 1):
            chunk_frame = tk.Frame(scrollable_frame, bg="white", relief="ridge", borderwidth=2)
            chunk_frame.pack(fill="x", padx=10, pady=8)

            # Chunk numarası ve metin
            chunk_num = chunk.get('number', idx)
            chunk_text = chunk.get('chunk', '')
            chunk_meaning = chunk.get('meaning', '')

            num_label = tk.Label(chunk_frame, text=f"Chunk {chunk_num}",
                               font=("Arial", 11, "bold"), fg="#3498db", bg="white")
            num_label.pack(anchor="w", padx=10, pady=(8, 2))

            text_label = tk.Label(chunk_frame, text=chunk_text,
                                 font=("Arial", 12), fg="#2c3e50", bg="white", wraplength=700)
            text_label.pack(anchor="w", padx=10, pady=(2, 5))

            # Anlamı
            meaning_frame = tk.Frame(chunk_frame, bg="#ecf0f1")
            meaning_frame.pack(fill="x", padx=10, pady=(0, 8))

            meaning_label = tk.Label(meaning_frame, text=f"Anlamı: {chunk_meaning}",
                                     font=("Arial", 11), fg="#27ae60", bg="#ecf0f1", wraplength=680)
            meaning_label.pack(anchor="w", padx=10, pady=5)

        # Bilgi label
        info_label = tk.Label(parent_frame,
                             text=f"Toplam {len(chunks_data)} kelime grubu",
                             font=("Arial", 9), fg="#7f8c8d", bg="#f8f9fa")
        info_label.pack(anchor="e", padx=5, pady=(5, 5))
