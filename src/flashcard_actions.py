"""Kelime Öğren - kart etkileşimi ve oturum akışı (mixin)."""

import random
import tkinter as tk
from tkinter import messagebox

from .common import logger, screen_wraplength
from .stuck_signal import evaluate_stuck_signal
from .decision_record import make_decision_record


class FlashcardActionsMixin:
    def generate_multiple_choice_options(self, correct_answer) -> list:
        # HATA-O27: correct_answer normalize et (case-insensitive karşılaştırma için)
        correct_answer_lower = correct_answer.lower().strip() if correct_answer else ""

        # Tüm kelime havuzundan yanlış cevapları seç
        # HATA-18: Geliştirilmiş filtre - geçerli Türkçe çevirileri kontrol et
        other_entries = []
        for entry in self.all_entries:
            # Türkçe çeviri var mı ve boş mu?
            if not (hasattr(entry, 'turkish') and entry.turkish):
                continue
            turkish_stripped = entry.turkish.strip()
            if not turkish_stripped:
                continue

            # Doğru cevapla aynı mı?
            if turkish_stripped.lower() == correct_answer_lower:
                continue

            # İngilizce kelime mi? (english == turkish)
            if hasattr(entry, 'english') and entry.english:
                english_stripped = entry.english.strip()
                if english_stripped.lower() == turkish_stripped.lower():
                    continue

            # Sadece noktalama veya tek karakter mi?
            if len(turkish_stripped) == 1 and turkish_stripped in '.,;:!?\'"-_()[]{}':
                continue

            # Sadece rakam mı?
            if turkish_stripped.isdigit():
                continue

            other_entries.append(entry)
        if len(other_entries) >= 3:
            # HATA-O27: Case-insensitive unique - "o" ve "O" aynı sayılır
            seen = set()
            unique_turkish = []
            for e in other_entries:
                if hasattr(e, 'turkish') and e.turkish:
                    turkish_lower = e.turkish.lower().strip()
                    if turkish_lower not in seen:
                        seen.add(turkish_lower)
                        unique_turkish.append(e.turkish)  # Orijinal case'i koru
            if len(unique_turkish) >= 3:
                wrong_answers = random.sample(unique_turkish, 3)
            else:
                # Yeterli benzersiz anlam yoksa, varsayılan seçeneklere dön
                # FORM #5 DÜZELTMESİ: Doğru cevabı fallback listesinden çıkar
                wrong_options = ["kitap", "araba", "masa", "pencere", "kapı", "telefon", "bilgisayar", "kalem"]
                wrong_options = [w for w in wrong_options if w != correct_answer]
                wrong_answers = random.sample(wrong_options, 3)
        else:
            # FORM #5 DÜZELTMESİ: Doğru cevabı fallback listesinden çıkar
            wrong_options = ["kitap", "araba", "masa", "pencere", "kapı", "telefon", "bilgisayar", "kalem"]
            wrong_options = [w for w in wrong_options if w != correct_answer]
            wrong_answers = random.sample(wrong_options, 3)
        options = [correct_answer] + wrong_answers
        random.shuffle(options)
        return options

    def setup_multiple_choice(self, parent_frame, entry) -> None:
        mc_frame = tk.LabelFrame(parent_frame, text="Çoktan Seçmeli", font=("Arial", 12, "bold"))
        mc_frame.pack(pady=15, fill="x")
        options = self.generate_multiple_choice_options(entry.turkish if hasattr(entry, 'turkish') else "")
        self.choice_var = tk.StringVar()
        for i, option in enumerate(options):
            radio = tk.Radiobutton(mc_frame, text=f"{chr(65+i)}) {option}",
                                 variable=self.choice_var, value=option,
                                 font=("Arial", 11), bg="white")
            radio.pack(anchor='w', padx=20, pady=2)
        tk.Button(mc_frame, text="Kontrol Et", command=lambda: self.check_multiple_choice(entry),
                 font=("Arial", 11), bg="#27ae60", fg="white").pack(pady=5)

    def setup_guess_input(self, parent_frame, entry) -> None:
        guess_frame = tk.Frame(parent_frame)
        guess_frame.pack(pady=15)
        tk.Label(guess_frame, text="Tahmininiz:", font=("Arial", 12)).pack(side=tk.LEFT, padx=5)
        self.guess_entry = tk.Entry(guess_frame, width=30, font=("Arial", 12))
        self.guess_entry.pack(side=tk.LEFT, padx=5)
        self.guess_entry.bind('<Return>', lambda e: self.check_guess(entry))
        tk.Button(guess_frame, text="Tahmin Et", command=lambda: self.check_guess(entry),
                 font=("Arial", 11), bg="#4CAF50", fg="white").pack(side=tk.LEFT, padx=5)
        self.result_label = tk.Label(parent_frame, text="", font=("Arial", 12), wraplength=screen_wraplength(self.window, 700))
        self.result_label.pack(anchor='w', pady=5)

    def setup_navigation_buttons(self, parent_frame, entry) -> None:
        nav_frame = tk.Frame(parent_frame)
        nav_frame.pack(pady=15, fill="x")

        # Scrollable container for buttons - SCROLL KALDIRILDI
        button_container = tk.Frame(nav_frame, bg="#f8f9fa")
        button_container.pack()

        prev_button = tk.Button(button_container, text="← Önceki Kart", command=self.previous_card,
                               font=("Arial", 12), bg="#ff9500", fg="white", padx=20, pady=5)
        if self.current_index == 0:
            prev_button.config(state="disabled", bg="#cccccc")
        prev_button.pack(side=tk.LEFT, padx=10)
        next_button = tk.Button(button_container, text="Sonraki Kart →", command=self.next_card,
                               font=("Arial", 12), bg="#2196F3", fg="white", padx=20, pady=5)
        next_button.pack(side=tk.LEFT, padx=10)
        tk.Button(button_container, text="❌ Bu Kelimeyi Filtrele",
                 command=lambda e=entry: self.filter_current_word(e.english if hasattr(e, 'english') else "", e.sentence if hasattr(e, 'sentence') else ""),
                 font=("Arial", 10), bg="#e74c3c", fg="white").pack(side=tk.LEFT, padx=5)
        tk.Button(button_container, text="🗑️ Cümleyi Sil",
                 command=lambda e=entry: self.delete_current_sentence(e.sentence if hasattr(e, 'sentence') else ""),
                 font=("Arial", 10), bg="#c0392b", fg="white").pack(side=tk.LEFT, padx=5)
        tk.Button(button_container, text="Çıkış", command=self.close_flashcard,
                 font=("Arial", 12), bg="#e74c3c", fg="white", padx=20, pady=5).pack(side=tk.LEFT, padx=10)

    def setup_timer(self, timer_label, entry):
        def update_timer():
            if self.time_left > 0:
                self.time_left -= 1
                try:
                    timer_label.config(text=f"Kalan Süre: {self.time_left}s")
                except tk.TclError:
                    return
                self.timer_id = self.window.after(1000, update_timer)
            else:
                try:
                    if hasattr(self, 'result_label') and self.result_label.winfo_exists():
                        self.result_label.config(text=f"Süre Doldu! Doğrusu: {entry.turkish if hasattr(entry, 'turkish') else ''}", fg="red", font=("Arial", 12))
                except tk.TclError:
                    pass  # ignore intentionally
                if hasattr(self, 'learning_stats'):
                    self.learning_stats.update_word_progress(entry.english if hasattr(entry, 'english') else "", False)
                self._auto_next_id = self.window.after(3000, self._safe_auto_next)
        self.timer_id = self.window.after(1000, update_timer)

    def show_answer(self) -> None:
        # Hazırlanmış metni göster — frame zaten doğru konumda
        if hasattr(self, '_pending_answer') and hasattr(self, 'answer_var'):
            self.answer_var.set(self._pending_answer)
        entry = getattr(self, 'current_entry', None)
        word = getattr(entry, 'english', '') if entry is not None else ''
        if word:
            self._new_info_shown = getattr(self, '_new_info_shown', {})
            self._new_info_shown[word] = True

    def check_multiple_choice(self, entry) -> bool:
        if self.time_left <= 0:
            return
        selected = self.choice_var.get()
        if not selected:
            messagebox.showwarning("Uyarı", "Lütfen bir seçenek seçin!")
            return
        # HATA-O27: Case-insensitive karşılaştırma ("O" == "o")
        turkish_answer = entry.turkish if hasattr(entry, 'turkish') else ""
        selected_norm = ' '.join(selected.strip().lower().split())
        turkish_norm = ' '.join(turkish_answer.strip().lower().split())
        is_correct = selected_norm == turkish_norm
        self.last_answer_record = make_decision_record(
            entity=f"word:{getattr(entry, 'english', '') or ''}",
            before_state="question_shown",
            event="answer_checked",
            after_state="correct" if is_correct else "wrong",
            status="yes" if is_correct else "no",
            reason_code="answered_correct" if is_correct else "answered_wrong",
            evidence="multiple_choice",
        )
        # ✅ İstatistik güncelleme
        if hasattr(self, 'learning_stats'):
            self.learning_stats.update_word_progress(entry.english if hasattr(entry, 'english') else "", is_correct)
        word = getattr(entry, 'english', '') or ''
        if is_correct:
            self.result_label.config(text="Doğru! 🎉", fg="green", font=("Arial", 14, "bold"))
            self.correct_count += 1
            self._recent_behaviors = getattr(self, '_recent_behaviors', {})
            self._new_info_shown = getattr(self, '_new_info_shown', {})
            self._recent_behaviors.pop(word, None)
            self._new_info_shown.pop(word, None)
        else:
            text_msg = f"Yanlış! Doğrusu: {entry.turkish if hasattr(entry, 'turkish') else ''}"
            self._recent_behaviors = getattr(self, '_recent_behaviors', {})
            self._new_info_shown = getattr(self, '_new_info_shown', {})
            recent = self._recent_behaviors.setdefault(word, [])
            recent.append("wrong")
            new_info = bool(self._new_info_shown.get(word, False))
            signal = evaluate_stuck_signal(recent, new_info, False)
            if signal.stuck_signal:
                text_msg = f"{text_msg}\n{signal.message}"
            self.result_label.config(text=text_msg, fg="red", font=("Arial", 12))
        self.stop_timer()
        if self.current_index < len(self.card_history):
            self.card_history[self.current_index]['answered'] = True

    def check_guess(self, entry):
        if self.time_left <= 0:
            return
        user_guess = ' '.join(self.guess_entry.get().strip().lower().split())
        turkish = getattr(entry, 'turkish', None) or ""
        correct_answer = ' '.join(turkish.strip().lower().split())
        is_correct = user_guess == correct_answer and correct_answer != ""
        self.last_answer_record = make_decision_record(
            entity=f"word:{getattr(entry, 'english', '') or ''}",
            before_state="question_shown",
            event="answer_checked",
            after_state="correct" if is_correct else "wrong",
            status="yes" if is_correct else "no",
            reason_code="answered_correct" if is_correct else "answered_wrong",
            evidence="guess",
        )
        # ✅ İstatistik güncelleme
        if hasattr(self, 'learning_stats'):
            self.learning_stats.update_word_progress(entry.english if hasattr(entry, 'english') else "", is_correct)
        word = getattr(entry, 'english', '') or ''
        if is_correct:
            self.result_label.config(text="Doğru! 🎉", fg="green", font=("Arial", 14, "bold"))
            self.correct_count += 1
            self._recent_behaviors = getattr(self, '_recent_behaviors', {})
            self._new_info_shown = getattr(self, '_new_info_shown', {})
            self._recent_behaviors.pop(word, None)
            self._new_info_shown.pop(word, None)
        else:
            text_msg = f"Yanlış! Doğrusu: {entry.turkish if hasattr(entry, 'turkish') else ''}"
            self._recent_behaviors = getattr(self, '_recent_behaviors', {})
            self._new_info_shown = getattr(self, '_new_info_shown', {})
            recent = self._recent_behaviors.setdefault(word, [])
            recent.append("wrong")
            new_info = bool(self._new_info_shown.get(word, False))
            signal = evaluate_stuck_signal(recent, new_info, False)
            if signal.stuck_signal:
                text_msg = f"{text_msg}\n{signal.message}"
            self.result_label.config(text=text_msg, fg="red", font=("Arial", 12))
        self.guess_entry.delete(0, tk.END)
        self.stop_timer()
        if self.current_index < len(self.card_history):
            self.card_history[self.current_index]['answered'] = True

    def show_final_results(self):
        if not self.entries:
            messagebox.showinfo("Bilgi", "Seçilen zorluk seviyesinde uygun kelime bulunamadı.")
            try:
                master = self.window.master
                self.window.destroy()
                master.deiconify()
            except (AttributeError, tk.TclError):
                self.window.destroy()
            return
            
        result_text = f"Tüm kartları tamamladınız!\n"
        result_text += f"Toplam doğru: {self.correct_count} / {len(self.entries)}\n"
        result_text += f"Başarı oranı: {(self.correct_count/len(self.entries)*100):.1f}%\n"
        # ✅ YENİ: İstatistik özeti
        if hasattr(self, 'learning_stats'):
            weak_words = self.learning_stats.get_weak_words()
            if weak_words:
                result_text += f"\n📈 Zorlandığınız kelimeler ({len(weak_words)}):\n"
                result_text += ", ".join(weak_words[:8])
                if len(weak_words) > 8:
                    result_text += f" ... ve {len(weak_words) - 8} kelime daha"
        record = getattr(self, 'last_answer_record', None)
        if record is not None and record.after_state == "wrong":
            result_text += "\nSon cevap: yanlış."
        messagebox.showinfo("Sonuç", result_text)
        
        # BACKUP-1: Oturum sonunda otomatik yedekleme
        try:
            master = self.window.master
            if hasattr(master, 'auto_backup'):
                master.auto_backup()
                logger.info("✅ Oturum sonu yedeklemesi tamamlandı")
        except Exception as e:
            logger.warning(f"⚠️ Oturum sonu yedekleme hatası: {e}")
        
        try:
            master = self.window.master
            self.window.destroy()
            master.deiconify()
        except (AttributeError, tk.TclError):
            pass  # Pencere zaten kapalı olabilir

    def stop_timer(self):
        if self.timer_id:
            try:
                self.window.after_cancel(self.timer_id)
            except tk.TclError:
                pass  # ignore intentionally
            self.timer_id = None
        if self._auto_next_id:
            try:
                self.window.after_cancel(self._auto_next_id)
            except tk.TclError:
                pass  # ignore intentionally
            self._auto_next_id = None

    def _safe_auto_next(self):
        self._auto_next_id = None
        self.next_card()

    def next_card(self):
        self.stop_timer()
        if self.current_index < len(self.entries) - 1:
            self.current_index += 1
            self.show_card()
        else:
            self.show_final_results()

    def previous_card(self):
        self.stop_timer()
        if self.current_index > 0:
            self.current_index -= 1
            self.show_card()

    def close_flashcard(self):
        try:
            # parent window olarak self.window vererek messagebox'ı öne getir
            result = messagebox.askyesno("Çıkış",
                                       f"Çalışmayı bitirmek istediğinizden emin misiniz?\nMevcut skorunuz: {self.correct_count}/{self.current_index + 1}",
                                       parent=self.window)
        except tk.TclError:
            # Pencere zaten kapatılmış, direkt çık
            result = True

        if result:
            self.stop_timer()
            try:
                master = self.window.master
                self.window.destroy()
                master.deiconify()
            except (AttributeError, tk.TclError):
                pass  # Pencere zaten kapalı olabilir
