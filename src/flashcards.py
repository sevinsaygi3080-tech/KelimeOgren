"""Kelime Öğren - kelime kartı ve tekrar modları."""

import tkinter as tk
from tkinter import messagebox, ttk

from .common import _make_scoped_scroll, logger
from .learning_stats import LearningStats
from .data_loader import WordDataLoader
from .explanation_viewer import WordExplanationViewer
from .difficulty_selection import DifficultySelection
from .flashcard_actions import FlashcardActionsMixin
from .flashcard_ai import FlashcardAIMixin
from .flashcard_pronunciation import FlashcardPronunciationMixin
from .flashcard_selection import FlashcardSelectionMixin
from .flashcard_toml_info import FlashcardTomlInfoMixin


class FlashcardMode(
    FlashcardSelectionMixin,
    FlashcardPronunciationMixin,
    FlashcardTomlInfoMixin,
    FlashcardActionsMixin,
    FlashcardAIMixin,
):
    def __init__(self, root, entries, explanation_viewer=None, difficulty=None, manual_time=None, data_loader=None, mode=None):
        self.window = tk.Toplevel(root)
        self.mode = mode
        if mode == 'review':
            self.window.title("Tekrar Zamanı (Aralıklı Tekrar)")
        elif mode == 'weak':
            self.window.title("Zayıf Kelimeler")
        else:
            self.window.title("Flashcard Modu")
        self.window.geometry("1000x800")
        # #1 DÜZELTMESİ: CEFR seviyesine göre filtrele (Zipf skoru kullanarak)
        # Orijinal entries'i sakla (çoktan seçmeli seçenekler için)
        self.all_entries = entries
        self.learning_stats = root.learning_stats if hasattr(root, 'learning_stats') else LearningStats()
        filtered_entries = self._filter_by_cefr_level(entries, difficulty)
        if self.mode in ('review', 'weak'):
            filtered_entries = self._filter_entries_by_mode(filtered_entries, self.mode)

        # Boş entries kontrolü - yetersiz kelime varsa uyarı göster ve çık
        if not filtered_entries:
            if self.mode == 'review':
                messagebox.showinfo(
                    "Tekrar Zamanı",
                    "Şu an tekrar zamanı gelmiş kelime yok.\n\n"
                    "Kelimeleri çalıştıkça aralıklı tekrar planı oluşur."
                )
            elif self.mode == 'weak':
                messagebox.showinfo(
                    "Zayıf Kelimeler",
                    "Henüz zayıf kelime yok.\n\nÖnce birkaç kelime çalışın."
                )
            else:
                from collections import Counter
                dist = Counter(
                    getattr(e, 'cefr_level', '?')
                    for e in entries
                    if hasattr(e, 'cefr_level') and e.cefr_level
                )
                dist_text = "\n".join(
                    f"  {lv}: {cnt} kelime"
                    for lv, cnt in sorted(dist.items())
                ) or "  (seviye bilgisi yok)"

                difficulty_display = (difficulty or "Tümü").upper()
                messagebox.showwarning(
                    "Seviye Uyarısı",
                    f"'{difficulty_display}' seviyesinde uygun kelime bulunamadı.\n\n"
                    f"Mevcut CEFR dağılımı:\n{dist_text}\n\n"
                    f"Daha fazla cümle analiz ederek bu seviyede kelime ekleyin\n"
                    f"veya farklı bir zorluk seviyesi deneyin."
                )
            self.window.destroy()
            return

        if self.mode in ('review', 'weak'):
            self.entries = filtered_entries
        else:
            # Cümle bazlı gruplama ve rastgele kelime seçimi
            self.entries = self._select_words_by_session(filtered_entries, difficulty)

        # Boş kontrol — _select_words_by_session boş dönebilir
        if not self.entries:
            messagebox.showwarning(
                "Uyarı",
                "Seçilen kriterlere uygun kelime bulunamadı.\n\n"
                "Farklı bir zorluk seviyesi deneyin veya\n"
                "önce daha fazla cümle analizi yapın."
            )
            self.window.destroy()
            return  # __init__'ten çık, show_card çağrılmaz

        self.current_index = 0
        self.correct_count = 0
        self.timer_id = None
        self._auto_next_id = None
        self.canvas = None
        self.selected_choice = None
        self.card_history = []
        if manual_time:
            self.time_per_card = manual_time
        elif difficulty == 'easy':
            self.time_per_card = 40
        elif difficulty == 'medium':
            self.time_per_card = 30
        elif difficulty == 'hard':
            self.time_per_card = 20
        else:
            self.time_per_card = 30
        self.window.protocol("WM_DELETE_WINDOW", self.close_flashcard)
        self.data_loader = data_loader if data_loader else WordDataLoader()
        if explanation_viewer:
            self.explanation_viewer = explanation_viewer
        else:
            self.explanation_viewer = WordExplanationViewer(self.window, data_loader=self.data_loader)
        self.center_window()
        self.show_card()
    
    


    
    
    def center_window(self):
        """Pencereyi ekranın ortasına konumlandır"""
        try:
            if not self.window.winfo_exists(): return
        except tk.TclError: return
        self.window.update_idletasks()
        w = self.window.winfo_width()
        h = self.window.winfo_height()
        x = (self.window.winfo_screenwidth() // 2) - (w // 2)
        y = (self.window.winfo_screenheight() // 2) - (h // 2)
        self.window.geometry(f"{w}x{h}+{x}+{y}")
    
    def show_card(self) -> None:
        # v90-DUZELTME: Kelime tablosu/chunk otomatik render KALDIRILDI
        if self.current_index >= len(self.entries):
            self.show_final_results()
            return
        if hasattr(self, 'canvas_unbind') and self.canvas_unbind:
            try:
                self.canvas_unbind()
            except Exception as e:
                logger.debug(f"canvas_unbind hatası: {e}")
            self.canvas_unbind = None
        entry = self.entries[self.current_index]
        self.window.title(f"Flashcard Modu — Kart {self.current_index+1}/{len(self.entries)}")
        word = entry.english if hasattr(entry, 'english') else ""
        if len(self.card_history) == self.current_index:
            self.card_history.append({
                'index': self.current_index,
                'answered': False,
                'answer_shown': False
            })
        # HATA-O18: winfo_children race condition guard
        try:
            if self.window.winfo_exists():
                for widget in self.window.winfo_children():
                    widget.destroy()
        except tk.TclError:
            return
        self.time_left = self.time_per_card
        self.selected_choice = None
        if self.timer_id:
            try:
                self.window.after_cancel(self.timer_id)
            except tk.TclError:
                pass
        main_frame = tk.Frame(self.window)
        main_frame.pack(fill=tk.BOTH, expand=True)
        canvas = tk.Canvas(main_frame)
        scrollbar = ttk.Scrollbar(main_frame, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollable_frame = tk.Frame(canvas)
        scrollable_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        frame = tk.Frame(scrollable_frame, padx=15, pady=15)
        frame.pack(fill=tk.BOTH, expand=True)
        top_frame = tk.Frame(frame)
        top_frame.pack(fill='x', pady=(0, 10))
        card_info = tk.Label(top_frame, text=f"Kart: {self.current_index + 1}/{len(self.entries)}",
                            font=("Arial", 12, "bold"), fg="navy")
        card_info.pack(side=tk.LEFT)
        # ✅ YENİ: Kelime öğrenme durumu (mastery level)
        if hasattr(self, 'learning_stats'):
            mastery = self.learning_stats.get_mastery_level(word)
            if mastery > 0:
                difficulty_color = "#27ae60" if mastery > 70 else "#f39c12" if mastery > 40 else "#e74c3c"
                difficulty_text = "Öğrenildi" if mastery > 70 else "Orta" if mastery > 40 else "Zor"
                tk.Label(top_frame, text=f"Durum: {difficulty_text} ({int(mastery)}%)",
                        font=("Arial", 10), fg=difficulty_color).pack(side=tk.LEFT, padx=10)
        right_info_frame = tk.Frame(top_frame)
        right_info_frame.pack(side=tk.RIGHT)
        score_label = tk.Label(right_info_frame, text=f"Skor: {self.correct_count}", font=("Arial", 12, "bold"))
        score_label.pack(side=tk.LEFT, padx=10)
        timer_label = tk.Label(right_info_frame, text=f"Kalan Süre: {self.time_left}s",
                              font=("Arial", 12, "bold"), fg="purple")
        timer_label.pack(side=tk.LEFT, padx=10)
        # ✅ GÜNCELLENDİ: Gelişmiş telaffuz gösterimi
        eng_label = tk.Label(frame, text=f"{word.capitalize()} ({self.show_enhanced_pronunciation_display(word)})",
                             font=("Arial", 16, "bold"), cursor="hand2", fg="darkblue")
        eng_label.pack(anchor='w', pady=5)
        
        # İngilizce cümle göster
        sentence = entry.sentence if hasattr(entry, 'sentence') else ""
        if sentence:
            sent_text = tk.Text(frame, font=("Arial", 13), fg="blue", wrap='word', height=4, width=90, bg="#f0f8ff")
            sent_text.insert('end', sentence)
            sent_text.config(state='disabled')
            sent_text.pack(anchor='w', pady=5)
            eng_label.bind('<Button-1>', self.make_highlight(sent_text, word))
        else:
            logger.warning(f"Cümle bulunamadı: {word}")
        
        # Türkçe anlam göster (başlangıçta gizli, "Cevabı Göster" ile açılır)
        turkish = entry.turkish if hasattr(entry, 'turkish') else ""
        turkish_sentence = entry.turkish_sentence if hasattr(entry, 'turkish_sentence') else ""
        
        # Cevap çerçevesi — cümlenin hemen altında sabit, içerik gizli başlar
        self.answer_frame = tk.Frame(frame, bg="#e8f5e9", padx=10, pady=5)
        self.answer_frame.pack(fill="x", pady=5)  # Sabit konum — cümlenin hemen altı

        self.answer_var = tk.StringVar(value="")  # Başlangıçta boş
        self.answer_label = tk.Label(self.answer_frame, textvariable=self.answer_var,
                                     font=("Arial", 12), bg="#e8f5e9", fg="#2e7d32",
                                     wraplength=700, justify="left")
        self.answer_label.pack(anchor="w")

        # Gösterilecek metni hazırla ama StringVar'ı boş bırak (buton ile doldurulacak)
        if turkish or turkish_sentence:
            self._pending_answer = f"🇹🇷 {turkish}"
            if turkish_sentence:
                self._pending_answer += f"\n📝 {turkish_sentence}"
        else:
            logger.warning(f"Türkçe anlam bulunamadı: {word}")
            self._pending_answer = "Türkçe anlam bulunamadı"
        
        # Kelime tablosu ve chunk analizi yalnızca buton ile popup'ta gösterilir
        # (show_inline_toml_info metodu ile — aşağıdaki button_frame'de buton mevcut)

        button_frame = tk.Frame(frame)
        button_frame.pack(fill='x', pady=5)
        tk.Button(button_frame, text="Detaylı Açıklama",
                 command=lambda: self.explanation_viewer.show_explanation_window(word, entry.sentence if hasattr(entry, 'sentence') else ""),
                 font=("Arial", 10), bg="#0984e3", fg="white").pack(side=tk.LEFT, padx=5)
        tk.Button(button_frame, text="📋 Kelime Tablosu & Chunk",
                 command=lambda: self.show_inline_toml_info(frame, entry),
                 font=("Arial", 10), bg="#8e44ad", fg="white").pack(side=tk.LEFT, padx=5)
        tk.Button(button_frame, text="Cevabı Göster",
                 command=self.show_answer,
                 font=("Arial", 10), bg="#27ae60", fg="white").pack(side=tk.LEFT, padx=5)
        # ✅ YENİ: Telaffuz detayları butonu
        tk.Button(button_frame, text="🔊 Telaffuz Detayları",
                 command=lambda: self.show_pronunciation_details(word, entry.sentence if hasattr(entry, 'sentence') else ""),
                 font=("Arial", 9), bg="#16a085", fg="white").pack(side=tk.LEFT, padx=5)
        # Çoktan seçmeli için tüm kelime havuzunu kullan (filtrelenmiş olsa bile)
        if len(self.all_entries) >= 4:
            self.setup_multiple_choice(frame, entry)
        self.setup_guess_input(frame, entry)
        self.setup_navigation_buttons(frame, entry)
        self.canvas = canvas
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # HATA 25 DÜZELTMESİ: Hem Windows/Mac (MouseWheel) hem Linux (Button-4/5) scroll desteği
        def _on_mousewheel(event):
            try:
                if event.num == 5 or getattr(event, 'delta', 0) < 0:
                    canvas.yview_scroll(1, "units")
                elif event.num == 4 or getattr(event, 'delta', 0) > 0:
                    canvas.yview_scroll(-1, "units")
            except tk.TclError:
                pass  # Canvas yok edildi, sessizce yoksay
        
        # Scoped mousewheel binding
        _bind_scroll, _unbind_scroll = _make_scoped_scroll(canvas)
        _bind_scroll()
        self.canvas_unbind = _unbind_scroll  # stop_timer'da çağır
        self.setup_timer(timer_label, entry)


__all__ = ["DifficultySelection", "FlashcardMode"]
