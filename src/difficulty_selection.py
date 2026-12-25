"""Kelime Öğren - zorluk seviyesi seçim penceresi."""

import tkinter as tk
from tkinter import messagebox


def _flashcard_mode():
    from .flashcards import FlashcardMode
    return FlashcardMode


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
        _flashcard_mode()(
            self.root,
            self.entries,
            explanation_viewer=self.explanation_viewer,
            difficulty=difficulty,
            data_loader=self.data_loader,
        )

    def start_smart_review(self) -> None:
        """Tekrar zamanı gelmiş kelimelerle aralıklı tekrar oturumu başlat."""
        self.window.destroy()
        _flashcard_mode()(
            self.root,
            self.entries,
            explanation_viewer=self.explanation_viewer,
            data_loader=self.data_loader,
            mode='review',
        )

    def start_weak_words(self) -> None:
        """Başarı oranı düşük kelimelerle hedefli çalışma oturumu başlat."""
        self.window.destroy()
        _flashcard_mode()(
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
        _flashcard_mode()(
            self.root,
            self.entries,
            explanation_viewer=self.explanation_viewer,
            manual_time=time_sec,
            data_loader=self.data_loader,
        )
