"""Kelime Öğren - kelime kartı ve tekrar modları."""

import hashlib
import os
import random
import re
import threading
import time
import tkinter as tk
from tkinter import messagebox, scrolledtext, ttk

from .common import _make_scoped_scroll, _sentence_key, data_path, logger
from .learning_stats import LearningStats
from .data_loader import WordDataLoader
from .explanation_viewer import WordExplanationViewer
from .prompts_v99 import SYSTEM_PROMPT, build_visual_hint_prompt

class DifficultySelection:
    def __init__(self, root, entries, explanation_viewer, data_loader):
        self.root = root
        self.entries = entries
        self.explanation_viewer = explanation_viewer
        self.data_loader = data_loader
        self.window = tk.Toplevel(root)
        self.window.title("Zorluk Seçimi / Süre Ayarı")
        self.window.geometry("460x660")
        self.window.configure(bg="#f0f0f0")
        self.center_window()
        title_label = tk.Label(self.window, text="Zorluk Seviyesini Seçin", font=("Arial", 14, "bold"), bg="#f0f0f0")
        title_label.pack(pady=20)
        tk.Button(self.window, text="Kolay (40s)", width=30, height=2, font=("Arial", 12),
                 bg="#4CAF50", fg="white", command=lambda: self.start_flashcard('easy')).pack(pady=10)
        tk.Button(self.window, text="Orta (30s)", width=30, height=2, font=("Arial", 12),
                 bg="#FF9800", fg="white", command=lambda: self.start_flashcard('medium')).pack(pady=10)
        tk.Button(self.window, text="Zor (20s)", width=30, height=2, font=("Arial", 12),
                 bg="#F44336", fg="white", command=lambda: self.start_flashcard('hard')).pack(pady=10)
        tk.Button(self.window, text="🔁 Tekrar Zamanı (Aralıklı)", width=30, height=2, font=("Arial", 12),
                 bg="#3F51B5", fg="white", command=self.start_smart_review).pack(pady=10)
        tk.Button(self.window, text="🎯 Zayıf Kelimeler", width=30, height=2, font=("Arial", 12),
                 bg="#9C27B0", fg="white", command=self.start_weak_words).pack(pady=10)
        manual_frame = tk.LabelFrame(self.window, text="Manuel Süre Ayarı", font=("Arial", 12, "bold"), bg="#f0f0f0")
        manual_frame.pack(pady=10, padx=40, fill="x")
        inner_frame = tk.Frame(manual_frame, bg="#f0f0f0")
        inner_frame.pack(pady=15)
        tk.Label(inner_frame, text="Süre (saniye):", font=("Arial", 12), bg="#f0f0f0").pack(side=tk.LEFT, padx=5)
        self.manual_entry = tk.Entry(inner_frame, width=10, font=("Arial", 12))
        self.manual_entry.insert(0, "30")
        self.manual_entry.pack(side=tk.LEFT, padx=10)
        tk.Button(inner_frame, text="Başlat", command=self.start_manual,
                 font=("Arial", 12), bg="#2196F3", fg="white", padx=15, pady=5).pack(side=tk.LEFT, padx=10)
        info_label = tk.Label(self.window, text="Manuel süre için 10-120 saniye arası değer girin",
                             font=("Arial", 10), bg="#f0f0f0", fg="#666666")
        info_label.pack(pady=10)
        
        # ✅ Pencere kapatma protocol handler'ı
        self.window.protocol("WM_DELETE_WINDOW", self.on_window_close)
    
    def on_window_close(self) -> None:
        """Zorluk seçimi penceresi kapatıldığında ana pencereyi geri göster"""
        self.window.destroy()
        self.root.deiconify()
    
    def center_window(self):
        try:
            if not self.window.winfo_exists():
                return
        except tk.TclError:
            return
        self.window.update_idletasks()
        width = self.window.winfo_width()
        height = self.window.winfo_height()
        x = (self.window.winfo_screenwidth() // 2) - (width // 2)
        y = (self.window.winfo_screenheight() // 2) - (height // 2)
        self.window.geometry(f"{width}x{height}+{x}+{y}")
    
    def start_flashcard(self, difficulty) -> None:
        LEVEL_MAP = {
            'easy': {'A1', 'A2'},
            'medium': {'B1', 'B2'},
            'hard': {'C1', 'C2'},
        }
        target_levels = LEVEL_MAP.get(difficulty, set())

        def _norm_cefr(value) -> str:
            if value is None:
                return ""
            return str(value)

        # Geçerli kelimeleri say (nokta/sembol hariç)
        available = [
            e for e in self.entries
            if self.data_loader._is_valid_word_entry(getattr(e, 'english', ''))
            and _norm_cefr(getattr(e, 'cefr_level', '')).strip().upper() in target_levels
        ]

        if not available:
            # Mevcut dağılımı göster
            from collections import Counter
            dist = Counter(
                _norm_cefr(getattr(e, 'cefr_level', '?'))
                for e in self.entries
                if self.data_loader._is_valid_word_entry(getattr(e, 'english', ''))
            )
            dist_text = "\n".join(
                f"  {lv}: {cnt} kelime"
                for lv, cnt in sorted(dist.items())
                if lv
            ) or "  (seviye bilgisi yok)"

            difficulty_display = (difficulty or "Tümü").upper()
            messagebox.showwarning(
                "Seviye Uyarısı",
                f"'{difficulty_display}' seviyesinde uygun kelime bulunamadı.\n\n"
                f"Mevcut CEFR dağılımı:\n{dist_text}\n\n"
                f"Bu cümledeki kelimeler ağırlıklı olarak A1-B2 seviyesinde.\n"
                f"Daha fazla cümle analiz ederek C1/C2 kelimeler ekleyin\n"
                f"veya 'Orta' seviyeyi deneyin."
            )
            return

        self.window.destroy()
        # ✅ self.root.deiconify() KALDIRILDI
        # FlashcardMode.show_final_results (satır 5232) ve
        # close_flashcard (satır 5245) zaten master.deiconify() çağırıyor.
        # Burada çağırmak ana pencereyi flashcard açılmadan önce gösterir.
        FlashcardMode(
            self.root,
            self.entries,
            explanation_viewer=self.explanation_viewer,
            difficulty=difficulty,
            data_loader=self.data_loader,
        )

    def start_smart_review(self) -> None:
        """Tekrar zamanı gelmiş kelimelerle aralıklı tekrar oturumu başlat."""
        self.window.destroy()
        FlashcardMode(
            self.root,
            self.entries,
            explanation_viewer=self.explanation_viewer,
            data_loader=self.data_loader,
            mode='review',
        )

    def start_weak_words(self) -> None:
        """Başarı oranı düşük kelimelerle hedefli çalışma oturumu başlat."""
        self.window.destroy()
        FlashcardMode(
            self.root,
            self.entries,
            explanation_viewer=self.explanation_viewer,
            data_loader=self.data_loader,
            mode='weak',
        )

    def start_manual(self) -> None:
        try:
            time_sec = int(self.manual_entry.get())
            if not (10 <= time_sec <= 120):
                raise ValueError
        except ValueError:
            messagebox.showerror(
                "Hata",
                "Lütfen 10-120 saniye arası geçerli bir sayı girin!",
            )
            return

        self.window.destroy()
        # ✅ self.root.deiconify() KALDIRILDI — aynı gerekçe
        FlashcardMode(
            self.root,
            self.entries,
            explanation_viewer=self.explanation_viewer,
            manual_time=time_sec,
            data_loader=self.data_loader,
        )

class FlashcardMode:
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
    
    def _filter_by_cefr_level(self, entries, difficulty):
        """CEFR seviyesine göre entry'leri filtrele (Sadece TOML seviye alanı, wordfreq yok)"""
        logger.info(f"🔍 CEFR filtreleme: difficulty={difficulty}, toplam={len(entries)}")

        if not difficulty:
            return entries

        LEVEL_MAP = {
            'easy': {'A1', 'A2'},
            'medium': {'B1', 'B2'},
            'hard': {'C1', 'C2'},
        }
        target_levels = LEVEL_MAP.get(difficulty)
        if not target_levels:
            return entries

        def get_level(e):
            lv = getattr(e, 'cefr_level', None)
            return lv.strip().upper() if lv and lv.strip() else None

        toml_entries = [e for e in entries if get_level(e) is not None]
        target_entries = [e for e in toml_entries if get_level(e) in target_levels]

        # Mevcut dağılımı logla
        from collections import Counter
        dist = Counter(get_level(e) for e in toml_entries if get_level(e))
        logger.info(f"  CEFR dağılımı: {dict(sorted(dist.items()))}")
        logger.info(f"  Hedef {target_levels}: {len(target_entries)}/{len(toml_entries)}")

        # Fallback kaldırıldı - yetersiz kelime varsa boş liste döndür
        return target_entries
    
    def _select_words_by_session(self, filtered_entries, difficulty):
        """Cümle bazlı gruplama ve rastgele kelime seçimi"""
        logger.info(f"🎯 Oturum bazlı kelime seçimi: difficulty={difficulty}, entries={len(filtered_entries)}")

        # Boş entries kontrolü
        if not filtered_entries:
            logger.warning("⚠️ Filtrelenmiş entries boş, geri dönülüyor")
            return []

        # Hata 11 (Option A): session_words feature kaldırıldı - önceki oturum hariç tutma yapılmıyor
        available_entries = filtered_entries

        logger.info(f"📊 Mevcut kelimeler: {len(available_entries)}/{len(filtered_entries)}")
        
        # Cümle bazlı gruplama
        sentence_groups = {}
        for entry in available_entries:
            sentence = getattr(entry, 'sentence', '')
            if not sentence:
                sentence = 'no_sentence'
            if sentence not in sentence_groups:
                sentence_groups[sentence] = []
            sentence_groups[sentence].append(entry)
        
        logger.info(f"📊 Cümle grupları: {len(sentence_groups)} farklı cümle")

        # Bilinemeyen kelimeleri önceliklendir (mastery < 50)
        weak_ids = set()
        strong_ids = set()
        for entry in available_entries:
            word = getattr(entry, 'english', '').lower()
            mastery = self.learning_stats.get_mastery_level(word)
            if mastery < 50:
                weak_ids.add(id(entry))
            else:
                strong_ids.add(id(entry))

        logger.info(f"📈 Bilinemeyen kelimeler: {len(weak_ids)}, Bilinen kelimeler: {len(strong_ids)}")

        # Her cümleden rastgele kelime seç
        selected_words = []
        # HATA-K2: sentence_groups boşsa erken dön
        if not sentence_groups:
            logger.warning("⚠️ Cümle grubu bulunamadı, mevcut tüm kelimeler seçiliyor")
            return available_entries
        words_per_sentence = max(1, min(3, len(available_entries) // len(sentence_groups)))

        for sentence, words in sentence_groups.items():
            # Önce bu cümleden bilinemeyen kelimeleri seç (O(1) lookup with sets)
            weak_in_sentence = [w for w in words if id(w) in weak_ids]
            strong_in_sentence = [w for w in words if id(w) in strong_ids]
            
            # Bilinemeyen kelimeleri öncelikli seç
            if weak_in_sentence:
                selected = random.sample(weak_in_sentence, min(words_per_sentence, len(weak_in_sentence)))
                selected_words.extend(selected)
            # Yeterli bilinemeyen yoksa bilinenlerden seç
            elif strong_in_sentence:
                selected = random.sample(strong_in_sentence, min(words_per_sentence, len(strong_in_sentence)))
                selected_words.extend(selected)
        
        # Yeterli kelime yoksa geriye kalanlardan rastgele seç
        if len(selected_words) < len(available_entries):
            remaining = [e for e in available_entries if e not in selected_words]
            needed = min(len(available_entries) - len(selected_words), len(remaining))
            if needed > 0:
                selected_words.extend(random.sample(remaining, needed))

        # Hata 11 (Option A): session tracking kaldırıldı

        # Karıştır, sonra tekrar zamanı gelmiş/zayıf kelimeleri öne al
        random.shuffle(selected_words)
        selected_words.sort(key=self._review_priority_key)
        
        logger.info(f"✅ Seçilen kelimeler: {len(selected_words)}/{len(available_entries)}")
        return selected_words

    def _review_priority_key(self, entry):
        """Kart sırası: önce tekrar zamanı gelmiş, sonra en yakın vadeli, sonra zayıf."""
        word = (getattr(entry, 'english', '') or '').strip().lower()
        now = time.time()
        due_at = self.learning_stats.get_due_timestamp(word)
        mastery = self.learning_stats.get_mastery_level(word)
        return (0 if due_at <= now else 1, due_at, mastery)

    def _filter_entries_by_mode(self, entries, mode):
        """Tekrar veya zayıf kelime modu için entry'leri seç ve sırala."""
        valid = [
            e for e in entries
            if (getattr(e, 'english', '') or '').strip() and len(e.english.strip()) >= 2
        ]
        if mode == 'weak':
            weak_words = set(self.learning_stats.get_weak_words())
            selected = [e for e in valid if e.english.strip().lower() in weak_words]
            selected.sort(key=lambda e: (
                self.learning_stats.get_mastery_level(e.english.strip().lower()),
                self.learning_stats.get_due_timestamp(e.english.strip().lower()),
            ))
            return selected
        if mode == 'review':
            now = time.time()
            studied = self.learning_stats.stats
            selected = [
                e for e in valid
                if e.english.strip().lower() in studied
                and self.learning_stats.is_word_due(e.english.strip().lower(), now)
            ]
            selected.sort(key=lambda e: self.learning_stats.get_due_timestamp(e.english.strip().lower()))
            return selected
        return valid
    
    def show_enhanced_pronunciation_display(self, word) -> None:
        """Gelişmiş telaffuz gösterimi"""
        # Mevcut telaffuz
        current_pron = self.get_pronunciation(word)
        # Gelişmiş telaffuz (yeni sistem)
        enhanced_pron = self.data_loader.get_phonetic_pronunciation(word)
        # Eğer gelişmiş sistem daha iyi sonuç veriyorsa onu kullan
        if enhanced_pron and len(enhanced_pron) > 3 and '/' in enhanced_pron:
            return enhanced_pron
        else:
            return current_pron
    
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
    
    def show_inline_toml_info(self, parent_frame, entry) -> None:
        """kelimeler.toml'den kelime tablosu ve chunk analizini popup'ta göster"""
        sentence = entry.sentence if hasattr(entry, 'sentence') else ""
        word = entry.english if hasattr(entry, 'english') else ""
        
        info_win = tk.Toplevel(self.window)
        info_win.title(f"📋 Kelime Tablosu & Chunk Analizi — {word}")
        info_win.geometry("780x600")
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
                     wraplength=740, justify="left").pack(anchor="w", pady=(2, 0))
        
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

    def show_pronunciation_details(self, word, context="") -> None:
        """Telaffuz detaylarını göster - tüm araçları içerir"""
        pron_details = self.data_loader.get_pronunciation_with_details(word, context)
        details_window = tk.Toplevel(self.window)
        details_window.title(f"Telaffuz Detayları: {word}")
        details_window.geometry("600x550")
        details_window.configure(bg="#f8f9fa")
        
        # Scrollable frame
        canvas = tk.Canvas(details_window, bg="#f8f9fa")
        scrollbar = tk.Scrollbar(details_window, orient="vertical", command=canvas.yview)
        scrollable_frame = tk.Frame(canvas, bg="#f8f9fa", padx=20, pady=20)
        
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # Başlık
        tk.Label(scrollable_frame, text=f"🔊 {word.upper()} - Telaffuz Analizi", 
                font=("Arial", 14, "bold"), bg="#f8f9fa", fg="#2c3e50").pack(pady=(0, 15))
        
        # === Temel Telaffuz ===
        basic_frame = tk.LabelFrame(scrollable_frame, text="📌 Temel Telaffuz", 
                                   font=("Arial", 11, "bold"), bg="#f8f9fa", fg="#3498db", padx=10, pady=10)
        basic_frame.pack(fill="x", pady=5)
        
        # IPA (context-aware gösterimi)
        ipa_frame = tk.Frame(basic_frame, bg="#f8f9fa")
        ipa_frame.pack(fill="x", pady=3)
        ipa_label = "IPA (Context-aware):" if pron_details['context'] else "IPA:"
        tk.Label(ipa_frame, text=ipa_label, font=("Arial", 10, "bold"), bg="#f8f9fa", width=18, anchor="w").pack(side=tk.LEFT)
        tk.Label(ipa_frame, text=pron_details['ipa'], font=("Arial", 10), bg="#f8f9fa", fg="#e74c3c").pack(side=tk.LEFT)
        if pron_details['context']:
            tk.Label(ipa_frame, text=f"[{pron_details['pos']}]", font=("Arial", 9, "italic"), bg="#f8f9fa", fg="#7f8c8d").pack(side=tk.LEFT, padx=5)
        
        # Türkçe yaklaşık
        turkish_frame = tk.Frame(basic_frame, bg="#f8f9fa")
        turkish_frame.pack(fill="x", pady=3)
        tk.Label(turkish_frame, text="Türkçe Yaklaşık:", font=("Arial", 10, "bold"), bg="#f8f9fa", width=15, anchor="w").pack(side=tk.LEFT)
        tk.Label(turkish_frame, text=pron_details['turkish_approx'], font=("Arial", 10), bg="#f8f9fa", fg="#27ae60").pack(side=tk.LEFT)
        
        # Kural tabanlı
        rule_frame = tk.Frame(basic_frame, bg="#f8f9fa")
        rule_frame.pack(fill="x", pady=3)
        tk.Label(rule_frame, text="Kural Tabanlı:", font=("Arial", 10, "bold"), bg="#f8f9fa", width=15, anchor="w").pack(side=tk.LEFT)
        tk.Label(rule_frame, text=pron_details['rule_based'], font=("Arial", 10), bg="#f8f9fa", fg="#9b59b6").pack(side=tk.LEFT)
        
        # Ses durumu
        audio_frame = tk.Frame(basic_frame, bg="#f8f9fa")
        audio_frame.pack(fill="x", pady=3)
        tk.Label(audio_frame, text="Ses Kaydı:", font=("Arial", 10, "bold"), bg="#f8f9fa", width=15, anchor="w").pack(side=tk.LEFT)
        audio_status = "✅ Mevcut" if pron_details['audio_available'] else "❌ Mevcut Değil"
        audio_color = "#27ae60" if pron_details['audio_available'] else "#e74c3c"
        tk.Label(audio_frame, text=audio_status, font=("Arial", 10), bg="#f8f9fa", fg=audio_color).pack(side=tk.LEFT)
        
        # === Dil Analizi (spaCy) ===
        spacy_frame = tk.LabelFrame(scrollable_frame, text="🧠 Dil Analizi (spaCy)", 
                                   font=("Arial", 11, "bold"), bg="#f8f9fa", fg="#e67e22", padx=10, pady=10)
        spacy_frame.pack(fill="x", pady=5)
        
        # POS (Türkçe map)
        pos_map = {
            'VERB': 'Fiil',
            'NOUN': 'İsim',
            'ADJ': 'Sıfat',
            'ADV': 'Zarf',
            'PROPN': 'Özel İsim',
            'DET': 'Belirteç',
            'PRON': 'Zamir',
            'ADP': 'Edat',
            'CONJ': 'Bağlaç',
            'NUM': 'Sayı',
            'AUX': 'Yardımcı Fiil',
            'PART': 'Parçacık',
            'INTJ': 'Ünlem',
            'X': 'Diğer',
            'UNKNOWN': 'Bilinmiyor'
        }
        pos_display = pos_map.get(pron_details['pos'], pron_details['pos'])
        pos_frame = tk.Frame(spacy_frame, bg="#f8f9fa")
        pos_frame.pack(fill="x", pady=3)
        tk.Label(pos_frame, text="Sözcük Türü:", font=("Arial", 10, "bold"), bg="#f8f9fa", width=15, anchor="w").pack(side=tk.LEFT)
        tk.Label(pos_frame, text=pos_display, font=("Arial", 10), bg="#f8f9fa", fg="#e67e22").pack(side=tk.LEFT)
        
        # Context (tüm cümle)
        if pron_details['context']:
            ctx_frame = tk.Frame(spacy_frame, bg="#f8f9fa")
            ctx_frame.pack(fill="x", pady=3)
            tk.Label(ctx_frame, text="Bağlam:", font=("Arial", 10, "bold"), bg="#f8f9fa", width=15, anchor="w").pack(side=tk.LEFT)
            # Bağlamı tüm cümle olarak göster (satır kaydırma ile)
            ctx_text_widget = tk.Text(ctx_frame, height=3, width=50, font=("Arial", 9), bg="#f8f9fa", fg="#7f8c8d", 
                                      wrap="word", relief="flat", bd=0, highlightthickness=0)
            ctx_text_widget.insert("1.0", pron_details['context'])
            ctx_text_widget.config(state="disabled")
            ctx_text_widget.pack(side=tk.LEFT, fill="x", expand=True)
        
        # === Zorluk Analizi (wordfreq) ===
        diff_frame = tk.LabelFrame(scrollable_frame, text="📊 Zorluk Analizi (wordfreq)", 
                                   font=("Arial", 11, "bold"), bg="#f8f9fa", fg="#9b59b6", padx=10, pady=10)
        diff_frame.pack(fill="x", pady=5)
        
        # Zipf skoru
        zipf_frame = tk.Frame(diff_frame, bg="#f8f9fa")
        zipf_frame.pack(fill="x", pady=3)
        tk.Label(zipf_frame, text="Zipf Skoru:", font=("Arial", 10, "bold"), bg="#f8f9fa", width=15, anchor="w").pack(side=tk.LEFT)
        tk.Label(zipf_frame, text=str(pron_details['zipf_score']), font=("Arial", 10), bg="#f8f9fa", fg="#9b59b6").pack(side=tk.LEFT)
        
        # CEFR seviyesi
        cefr_frame = tk.Frame(diff_frame, bg="#f8f9fa")
        cefr_frame.pack(fill="x", pady=3)
        tk.Label(cefr_frame, text="CEFR Seviyesi:", font=("Arial", 10, "bold"), bg="#f8f9fa", width=15, anchor="w").pack(side=tk.LEFT)
        cefr_color = {"A1": "#27ae60", "A2": "#2ecc71", "B1": "#f39c12", "B2": "#e67e22", "C1": "#e74c3c", "C2": "#c0392b"}.get(pron_details['cefr_level'], "#7f8c8d")
        tk.Label(cefr_frame, text=pron_details['cefr_level'], font=("Arial", 10, "bold"), bg="#f8f9fa", fg=cefr_color).pack(side=tk.LEFT)
        
        # === AI Analizi ===
        ai_frame = tk.LabelFrame(scrollable_frame, text="🤖 AI Telaffuz Analizi", 
                                font=("Arial", 11, "bold"), bg="#f8f9fa", fg="#8e44ad", padx=10, pady=10)
        ai_frame.pack(fill="x", pady=5)
        
        # AI zorluk
        ai_diff_frame = tk.Frame(ai_frame, bg="#f8f9fa")
        ai_diff_frame.pack(fill="x", pady=3)
        tk.Label(ai_diff_frame, text="Zorluk (1-10):", font=("Arial", 10, "bold"), bg="#f8f9fa", width=15, anchor="w").pack(side=tk.LEFT)
        tk.Label(ai_diff_frame, text=str(pron_details['ai_difficulty']), font=("Arial", 10), bg="#f8f9fa", fg="#8e44ad").pack(side=tk.LEFT)
        
        # Kapat butonu
        tk.Button(scrollable_frame, text="Kapat", command=details_window.destroy,
                 font=("Arial", 11), bg="#e74c3c", fg="white", padx=20, pady=8).pack(pady=15)
    
    def get_pronunciation(self, word) -> str:
        """Kelimenin telaffuzunu getir"""
        try:
            return self.data_loader.get_phonetic_pronunciation(word)
        except Exception as e:
            logger.error(f"Telaffuz alınamadı: {e}")
            return self.data_loader.generate_approximate_pronunciation(word)
    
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
        self.result_label = tk.Label(parent_frame, text="", font=("Arial", 12), wraplength=700)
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
                    pass
                if hasattr(self, 'learning_stats'):
                    self.learning_stats.update_word_progress(entry.english if hasattr(entry, 'english') else "", False)
                self._auto_next_id = self.window.after(3000, self._safe_auto_next)
        self.timer_id = self.window.after(1000, update_timer)
    
    def show_answer(self) -> None:
        # Hazırlanmış metni göster — frame zaten doğru konumda
        if hasattr(self, '_pending_answer') and hasattr(self, 'answer_var'):
            self.answer_var.set(self._pending_answer)
    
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
        # ✅ İstatistik güncelleme
        if hasattr(self, 'learning_stats'):
            self.learning_stats.update_word_progress(entry.english if hasattr(entry, 'english') else "", is_correct)
        if is_correct:
            self.result_label.config(text="Doğru! 🎉", fg="green", font=("Arial", 14, "bold"))
            self.correct_count += 1
        else:
            self.result_label.config(text=f"Yanlış! Doğrusu: {entry.turkish if hasattr(entry, 'turkish') else ''}", fg="red", font=("Arial", 12))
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
        # ✅ İstatistik güncelleme
        if hasattr(self, 'learning_stats'):
            self.learning_stats.update_word_progress(entry.english if hasattr(entry, 'english') else "", is_correct)
        if is_correct:
            self.result_label.config(text="Doğru! 🎉", fg="green", font=("Arial", 14, "bold"))
            self.correct_count += 1
        else:
            self.result_label.config(text=f"Yanlış! Doğrusu: {entry.turkish if hasattr(entry, 'turkish') else ''}", fg="red", font=("Arial", 12))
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
                pass
            self.timer_id = None
        if self._auto_next_id:
            try:
                self.window.after_cancel(self._auto_next_id)
            except tk.TclError:
                pass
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

    def show_core_meaning(self, word):
        """✅ GÜNCELLENDİ: Model bilgisi de gösteriliyor"""
        # HATA 36 DÜZELTMESİ: ai_assistant None kontrolü
        if not self.explanation_viewer or not self.explanation_viewer.ai_assistant:
            messagebox.showwarning("Uyarı", "AI aktif değil. Önce API key ayarlayın.")
            return

        # Çevrimdışı: AI kapalıysa kayıtlı Zaman Gezgini analizini göster
        if not self.explanation_viewer.ai_assistant.has_available_provider():
            get_cached = getattr(self.explanation_viewer, "get_cached_core_meaning", None)
            cached = get_cached(word) if get_cached else None
            if cached:
                messagebox.showinfo(
                    f"Zaman Gezgini (çevrimdışı): {word}",
                    f"📦 Kayıtlı analiz gösteriliyor (çevrimdışı).\n\n{cached}",
                )
            else:
                messagebox.showwarning(
                    "Uyarı",
                    "AI kapalı (çevrimdışı) ve bu kelime için kayıtlı Zaman Gezgini analizi yok. "
                    "Yeni analiz için API key ayarlayın.",
                )
            return
            
        loading = tk.Toplevel(self.window)
        loading.title("AI Düşünüyor...")
        loading.geometry("350x120")
        loading.configure(bg="#f8f9fa")
        tk.Label(loading, text="Zaman Gezgini cevap bekliyor...", font=("Arial", 11), bg="#f8f9fa").pack(expand=True, pady=20)
        loading.update()

        def _show_result(core_meaning: str):
            try:
                if loading.winfo_exists():
                    loading.destroy()
            except tk.TclError:
                pass
            self.explanation_viewer.save_ai_content_auto(word, core_meaning, "core_meaning")
            popup = tk.Toplevel(self.window)
            popup.title(f"AI: {word.capitalize()}'in Temel Anlamı")
            popup.geometry("600x500")
            popup.configure(bg="#f8f9fa")
            
            # ✅ GELİŞTİRİLDİ: Model bilgisi de gösteriliyor
            provider_name = self.explanation_viewer.ai_assistant.client_preference.upper()
            if provider_name == "OLLAMA":
                model_name = self.explanation_viewer.ai_assistant.ollama_model
            elif provider_name == "COHERE":
                model_name = self.explanation_viewer.ai_assistant.cohere_model
            else:
                model_name = "Bilinmeyen"
            
            tk.Label(popup, text=f"🛸 ZAMAN GEZGİNİ'NDEN ({provider_name} - {model_name}): '{word.upper()}'",
                    font=("Arial", 12, "bold"), bg="#f8f9fa", fg="#e74c3c").pack(pady=10)
            
            text_widget = scrolledtext.ScrolledText(popup, font=("Arial", 11), wrap="word", padx=15, pady=15)
            text_widget.pack(fill="both", expand=True, padx=10, pady=10)
            text_widget.insert("1.0", core_meaning)
            text_widget.config(state="disabled")
            
            tk.Button(popup, text="Kapat", command=popup.destroy,
                     font=("Arial", 11), bg="#e74c3c", fg="white", padx=20, pady=5).pack(pady=10)
            
            popup.update_idletasks()
            x = (popup.winfo_screenwidth() // 2) - (popup.winfo_width() // 2)
            y = (popup.winfo_screenheight() // 2) - (popup.winfo_height() // 2)
            popup.geometry(f"+{x}+{y}")

        def fetch_and_display():
            try:
                core_meaning = self.explanation_viewer.ai_assistant.get_core_meaning(word)
            except Exception as e:
                core_meaning = f"AI'dan yanıt alınamadı: {str(e)}"
            self.window.after(0, lambda cm=core_meaning: _show_result(cm))
        threading.Thread(target=fetch_and_display, daemon=True).start()

    def show_ai_content_popup(self, word, sentence):
        # Önce loading popup aç
        loading = tk.Toplevel(self.window)
        loading.title("AI Yükleniyor...")
        loading.geometry("300x80")
        loading.configure(bg="#f8f9fa")
        tk.Label(loading, text="AI içeriği yükleniyor...",
                 font=("Arial", 11), bg="#f8f9fa").pack(expand=True, pady=20)
        loading.update()

        def _load_in_background():
            content = self.load_ai_enrichment(word, sentence)
            # UI güncellemesi ana thread'e
            self.window.after(0, lambda c=content: _show_popup(c))

        def _show_popup(content):
            # Loading penceresini kapat
            try:
                if loading.winfo_exists():
                    loading.destroy()
            except tk.TclError:
                pass

            # İçeriği otomatik kaydet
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
                self.explanation_viewer.save_ai_content_auto(word, content_text, "explanation")

            # Popup oluştur
            popup = tk.Toplevel(self.window)
            popup.title(f"AI: {word.capitalize()}")
            popup.geometry("600x500")
            popup.configure(bg="#f8f9fa")
            popup.rowconfigure(0, weight=1)  # Text satırı genişlesin
            popup.rowconfigure(1, weight=0)  # Buton satırı sabit
            popup.columnconfigure(0, weight=1)
            
            # Text frame (satır 0 - üstte, tüm boşluğu kaplar)
            text_frame = tk.Frame(popup, bg="#f8f9fa")
            text_frame.grid(row=0, column=0, sticky="nsew", padx=10, pady=(10, 5))
            text_frame.columnconfigure(0, weight=1)  # Text sütunu genişlesin
            text_frame.columnconfigure(1, weight=0)  # Scrollbar sütunu sabit
            text_frame.rowconfigure(0, weight=1)
            
            # Text widget solda (genişleyen alan)
            text_widget = tk.Text(text_frame, font=("Arial", 11), wrap="word",
                                padx=10, pady=10, yscrollcommand=lambda f, l: None)
            text_widget.grid(row=0, column=0, sticky="nsew")
            
            # Scrollbar sağda (sabit genişlik)
            scrollbar = tk.Scrollbar(text_frame, command=text_widget.yview)
            scrollbar.grid(row=0, column=1, sticky="ns")
            
            # Scrollbar bağlantısını ayarla
            text_widget.config(yscrollcommand=scrollbar.set)
            
            # Buton frame (satır 1 - altta, sabit yükseklik)
            button_frame = tk.Frame(popup, bg="#f8f9fa")
            button_frame.grid(row=1, column=0, sticky="ew", padx=10, pady=(0, 10))
            close_btn = tk.Button(button_frame, text="Kapat", command=popup.destroy,
                                font=("Arial", 11), bg="#e74c3c", fg="white", padx=20, pady=5)
            close_btn.pack()
            
            if content:
                output = ""
                if content.get("visual_hint"):
                    output += f"🎨 Görsel İpucu: {content['visual_hint']}\n"
                if content.get("explanation"):
                    explanation = content["explanation"]
                    output += f"💡 Açıklama:\n{explanation}\n"
                if content.get("synonyms"):
                    output += f"🔗 Eş/Zıt Anlamlılar:\n{content['synonyms']}\n"
                if content.get("examples"):
                    output += "🔤 Örnek Cümleler:\n"
                    for ex in content["examples"]:
                        output += f"  • {ex}\n"
                    output += "\n"
                text_widget.insert("1.0", output.strip())
            else:
                text_widget.insert("1.0", "AI içeriği alınamadı.")
            # Scroll region güncelle
            text_widget.update_idletasks()
            # Text widget disabled yapma (scroll çalışması için)

        threading.Thread(target=_load_in_background, daemon=True).start()

    def load_ai_enrichment(self, word, sentence):
        viewer = self.explanation_viewer
        if not viewer or not viewer.ai_assistant:
            return {}
        word_lower = word.lower().strip()
        if not viewer.ai_assistant.has_available_provider():
            # Çevrimdışı: önbellekte kayıtlı açıklama varsa onu göster
            get_cached = getattr(viewer, "get_cached_explanation", None)
            cached = get_cached(word_lower) if get_cached else None
            if isinstance(cached, dict) and cached.get("explanation"):
                return {
                    "explanation": cached.get("explanation", ""),
                    "synonyms": cached.get("synonyms", ""),
                    "examples": cached.get("examples", []),
                    "visual_hint": cached.get("visual_hint", ""),
                }
            return {}
        try:
            explanation = viewer.ai_assistant.explain_word_usage(word, sentence)
            synonyms = viewer.ai_assistant.get_synonyms_antonyms(word)
            examples = viewer.ai_assistant.generate_example_sentences(word, count=2)
            visual_hint = self.generate_visual_hint_from_ai(word, sentence)
            save_to_cache = getattr(viewer, "_save_word_to_cache", None)
            if save_to_cache:
                save_to_cache(word_lower, {
                    "explanation": explanation or "",
                    "synonyms": synonyms if isinstance(synonyms, str) else "\n".join(synonyms or []),
                    "examples": list(examples or []),
                    "visual_hint": visual_hint or "",
                })
            return {
                "explanation": explanation,
                "synonyms": synonyms,
                "examples": examples,
                "visual_hint": visual_hint
            }
        except Exception as e:
            logger.error(f"AI zenginleştirme hatası: {e}", exc_info=True)
            return {}

    def generate_visual_hint_from_ai(self, word, sentence) -> str:
        """✅ GÜNCELLENDİ v99: prompts_v99 modülü kullanılıyor - optimize edilmiş görsel ipucu"""
        if (not self.explanation_viewer or not self.explanation_viewer.ai_assistant
                or not self.explanation_viewer.ai_assistant.has_available_provider()):
            return ""
        prompt = build_visual_hint_prompt(word, sentence or "")
        response = self.explanation_viewer.ai_assistant.make_request(prompt, max_tokens=200, system=SYSTEM_PROMPT)
        return response or "Görsel ipucu üretilemedi."
