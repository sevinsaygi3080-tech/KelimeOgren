"""Kelime Öğren - sözlük, açıklama ve tablo görüntüleyicileri."""

import os
import time
import tkinter as tk
from tkinter import messagebox, scrolledtext, ttk

from .common import (
    data_path,
    fit_window_to_screen,
    logger,
)

class DictionaryGenerator:
    def __init__(self, parent, data_loader):
        self.parent = parent
        self.data_loader = data_loader
        self.word_pairs = []
    
    def setup_search(self, word_frame) -> None:
        search_frame = tk.Frame(word_frame, bg="#f8f9fa")
        search_frame.pack(fill="x", pady=5)
        # ✅ GELİŞMİŞ: Gelişmiş arama çubuğu
        tk.Label(search_frame, text="Gelişmiş Ara:", font=("Arial", 11), bg="#f8f9fa").pack(side=tk.LEFT, padx=5)
        self.search_entry = tk.Entry(search_frame, font=("Arial", 11), width=25)
        self.search_entry.pack(side=tk.LEFT, padx=5)
        self.search_entry.bind("<KeyRelease>", self.on_advanced_search)
        tk.Button(search_frame, text="Temizle", command=self.clear_search,
                 font=("Arial", 9), bg="#95a5a6", fg="white").pack(side=tk.LEFT, padx=5)
    
    def on_advanced_search(self, event=None) -> None:
        # HATA-O15: text_widget guard - henüz oluşturulmamışsa dön
        if not hasattr(self, 'text_widget') or self.text_widget is None:
            return
        query = self.search_entry.get().strip().lower()
        if not query:
            self.refresh_text_display(self.word_pairs)
            return
        filtered = []
        for pair in self.word_pairs:
            # İngilizce, Türkçe ve cümlede ara
            if (query in pair['english'].lower() or 
                query in pair['turkish'].lower() or 
                query in pair.get('sentence', '').lower()):
                filtered.append(pair)
        self.refresh_text_display(filtered)
    
    def refresh_text_display(self, pairs) -> None:
        self.text_widget.config(state="normal")
        self.text_widget.delete("1.0", tk.END)
        self.text_widget.insert(tk.END, f"Toplam {len(pairs)} eşleşme bulundu:\n")
        for i, pair in enumerate(pairs, 1):
            self.text_widget.insert(tk.END, f"{i}. {pair['english']} = {pair['turkish']}\n")
            self.text_widget.insert(tk.END, f"   Örnek: {pair['sentence']}\n")
            if pair.get("hint"):
                self.text_widget.insert(tk.END, f"   İpucu: {pair['hint']}\n")
            self.text_widget.insert(tk.END, "\n")
        self.text_widget.config(state="disabled")
    
    def clear_search(self) -> None:
        self.search_entry.delete(0, tk.END)
        self.refresh_text_display(self.word_pairs)
    
    def show_dictionary_window(self) -> None:
        self.window = tk.Toplevel(self.parent)
        self.window.title("Yerel Sözlük Oluşturucu")
        fit_window_to_screen(self.window, 900, 700)
        self.window.configure(bg="#f8f9fa")
        title_label = tk.Label(self.window, text="Yerel Sözlük Oluşturucu",
                              font=("Arial", 16, "bold"), bg="#f8f9fa", fg="#2c3e50")
        title_label.pack(pady=15)
        notebook = ttk.Notebook(self.window)
        notebook.pack(fill="both", expand=True, padx=20, pady=10)
        word_frame = ttk.Frame(notebook, padding=10)
        notebook.add(word_frame, text="Kelime Listesi")
        stats_frame = ttk.Frame(notebook, padding=10)
        notebook.add(stats_frame, text="İstatistikler")
        self.setup_search(word_frame)
        self.text_widget = scrolledtext.ScrolledText(word_frame, font=("Arial", 11), wrap="word")
        self.text_widget.pack(fill="both", expand=True)
        self.stats_text = scrolledtext.ScrolledText(stats_frame, font=("Arial", 11), wrap="word")
        self.stats_text.pack(fill="both", expand=True)
        button_frame = tk.Frame(self.window, bg="#f8f9fa")
        button_frame.pack(pady=10)
        generate_btn = tk.Button(button_frame, text="Sözlük Oluştur", command=self.generate_dictionary,
                               font=("Arial", 11), bg="#3498db", fg="white", width=20, height=2)
        generate_btn.pack(side=tk.LEFT, padx=5)
        save_btn = tk.Button(button_frame, text="TOML Olarak Kaydet", command=self.save_as_toml,
                           font=("Arial", 11), bg="#27ae60", fg="white", width=20, height=2)
        save_btn.pack(side=tk.LEFT, padx=5)
        close_btn = tk.Button(button_frame, text="Kapat", command=self.window.destroy,
                            font=("Arial", 11), bg="#e74c3c", fg="white", width=20, height=2)
        close_btn.pack(side=tk.LEFT, padx=5)
        self.stats_text.insert("1.0", "Sözlük oluşturulduktan sonra istatistikler burada görünecek...")
        self.stats_text.config(state="disabled")
    
    def generate_dictionary(self) -> None:
        """sozluk.toml dosyasindan kelime ciftlerini yukler, kelimeler.toml'dan guncel ise yeniden olusturur"""
        self.word_pairs = []
        sozluk_path = data_path("sozluk.toml")
        kelimeler_path = data_path("kelimeler.toml")

        # Tarih karsilastirmasi icin yardimci fonksiyon
        def parse_datetime(dt_str):
            if not dt_str:
                return None
            try:
                return time.mktime(time.strptime(dt_str, "%Y-%m-%d %H:%M:%S"))
            except (ValueError, TypeError):
                try:
                    return time.mktime(time.strptime(dt_str.split('.')[0], "%Y-%m-%d %H:%M:%S"))
                except (ValueError, TypeError) as e2:
                    logger.debug(f"Datetime parsing hatası: {dt_str} -> {e2}")
                    return None

        # Kelimeler.toml dosyasinin degisiklik zamani
        kelimeler_mtime = os.path.getmtime(kelimeler_path) if os.path.exists(kelimeler_path) else 0

        # 1. Oncelikle sozluk.toml dosyasindan kelime ciftlerini oku
        sozluk_needs_update = False
        if os.path.exists(sozluk_path):
            try:
                import tomllib
                with open(sozluk_path, 'rb') as f:
                    data = tomllib.load(f)

                # Tarih karsilastirmasi
                sozluk_created = None
                if 'metadata' in data and 'created' in data['metadata']:
                    sozluk_created = parse_datetime(data['metadata']['created'])

                # Eger kelimeler.toml sozluk.toml'dan daha yeni ise guncelleme gerekli
                if sozluk_created and kelimeler_mtime > sozluk_created:
                    sozluk_needs_update = True
                    logger.info(f"kelimeler.toml ({time.ctime(kelimeler_mtime)}) sozluk.toml'dan ({time.ctime(sozluk_created)}) daha yeni - guncelleme gerekli")

                if not sozluk_needs_update and 'word_pairs' in data and data['word_pairs']:
                    for pair in data['word_pairs']:
                        self.word_pairs.append({
                            "english": pair.get('english', ''),
                            "turkish": pair.get('turkish', ''),
                            "sentence": pair.get('sentence', ''),
                            "hint": pair.get('hint', '')
                        })
                    self.refresh_text_display(self.word_pairs)
                    self.update_statistics()
                    messagebox.showinfo("Bilgi", f"sozluk.toml dosyasindan {len(self.word_pairs)} kelime cifti yuklendi.")
                    return
                elif sozluk_needs_update:
                    messagebox.showinfo("Bilgi", f"kelimeler.toml dosyasinda yeni kelimeler var. sozluk.toml guncelleniyor...")
                else:
                    messagebox.showwarning("Uyari", f"sozluk.toml dosyasinda 'word_pairs' bolumu bulunamadi veya bos.\nYol: {sozluk_path}")
            except Exception as e:
                logger.warning(f"sozluk.toml okunamadi: {e}")
                messagebox.showerror("Hata", f"sozluk.toml okunamadi:\n{e}\n\nKelimeler.toml'dan olusturulacak.")

        # 2. sozluk.toml yoksa, bos ise veya guncel degilse kelimeler.toml'dan olustur
        if not self.data_loader.entries:
            messagebox.showwarning("Uyari", "Önce bir kelimeler dosyasi yükleyin.")
            return

        for entry in self.data_loader.entries:
            base_word = entry.english if hasattr(entry, 'english') else ""
            original_word = entry.english_raw if hasattr(entry, 'english_raw') else base_word
            hint = entry.hint if hasattr(entry, 'hint') else ""
            if original_word != base_word:
                hint = f"[Orijinal: {original_word}] {hint}"
            self.word_pairs.append({
                "english": original_word,
                "turkish": entry.turkish if hasattr(entry, 'turkish') else "",
                "sentence": entry.sentence if hasattr(entry, 'sentence') else "",
                "hint": hint.strip()
            })
        self.refresh_text_display(self.word_pairs)
        self.update_statistics()
    
    def update_statistics(self) -> None:
        self.stats_text.config(state="normal")
        self.stats_text.delete("1.0", tk.END)
        self.stats_text.insert(tk.END, "📊 Kelime İstatistikleri\n")
        self.stats_text.insert(tk.END, f"Toplam Kelime: {len(self.word_pairs)}\n")
        word_lengths = [len(pair['english']) for pair in self.word_pairs]
        avg_length = sum(word_lengths) / len(word_lengths) if word_lengths else 0
        self.stats_text.insert(tk.END, f"Ortalama Kelime Uzunluğu: {avg_length:.2f}\n")
        if self.word_pairs:
            longest = max(self.word_pairs, key=lambda x: len(x['english']))
            shortest = min(self.word_pairs, key=lambda x: len(x['english']))
            self.stats_text.insert(tk.END, f"En Uzun Kelime: {longest['english']} ({len(longest['english'])} harf)\n")
            self.stats_text.insert(tk.END, f"En Kısa Kelime: {shortest['english']} ({len(shortest['english'])} harf)\n")
        self.stats_text.insert(tk.END, "🔤 Kelime Türleri (yaklaşık):\n")
        suffixes = {}
        for pair in self.word_pairs:
            word = pair['english']
            if len(word) > 3:
                suffix = word[-3:]
                suffixes[suffix] = suffixes.get(suffix, 0) + 1
        common_suffixes = sorted(suffixes.items(), key=lambda x: x[1], reverse=True)[:5]
        self.stats_text.insert(tk.END, "Yaygın Son Ekler:\n")
        for suffix, count in common_suffixes:
            self.stats_text.insert(tk.END, f"  -{suffix}: {count} kelime\n")
        self.stats_text.config(state="disabled")
    
    def save_as_toml(self) -> None:
        if not self.word_pairs:
            messagebox.showwarning("Uyarı", "Önce sözlük oluşturun.")
            return
        file_path = data_path("sozluk.toml")
        try:
            import tomli_w
            # Listeyi TOML uyumlu dict formatına çevir
            toml_data = {
                "word_pairs": self.word_pairs,
                "metadata": {
                    "total_words": len(self.word_pairs),
                    "created": time.strftime("%Y-%m-%d %H:%M:%S")
                }
            }
            with open(file_path, 'wb') as f:
                tomli_w.dump(toml_data, f)
            messagebox.showinfo("Başarılı", f"Sözlük başarıyla kaydedildi: {file_path}")
        except Exception as e:
            messagebox.showerror("Hata", f"Dosya kaydedilemedi: {str(e)}")
