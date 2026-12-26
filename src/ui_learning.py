"""Kelime Öğren - öğrenme akışı ve yardımcı pencereler (mixin)."""

import os
import tkinter as tk
from tkinter import messagebox, scrolledtext

from .advanced_features import AdvancedFeaturesWindow, build_paragraph_context_ui
from .common import fit_window_to_screen
from .dictionary import DictionaryGenerator
from .flashcards import DifficultySelection
from .logic import has_ai_client


class UiLearningMixin:
    def load_last_file(self):
        """Son kullanılan dosyayı yükle"""
        if self.last_file_path and os.path.exists(self.last_file_path):
            self.load_specific_file(self.last_file_path)
        else:
            messagebox.showinfo("Bilgi", "Son kullanılan dosya bulunamadı. Lütfen manuel olarak dosya seçin.")
            self.load_file()


    def quick_review(self):
        """Tüm kelimelerden CEFR seviyesine göre filtreleme ile hızlı tekrar"""
        if not self.entries:
            messagebox.showwarning("Uyarı", "Önce kelimeler yükleyin!")
            return
        # Tüm kelimeleri kullan (sadece son 20 değil)
        self.root.withdraw()
        DifficultySelection(self.root, self.entries, explanation_viewer=self.explanation_viewer, data_loader=self.data_loader)


    def show_stats(self):
        """Detaylı istatistikleri göster"""
        stats_window = tk.Toplevel(self.root)
        stats_window.title("Öğrenme İstatistikleri")
        fit_window_to_screen(stats_window, 500, 400)
        tk.Label(stats_window, text="📊 Detaylı Öğrenme İstatistikleri", 
                font=("Arial", 16, "bold")).pack(pady=20)
        stats_text = self.learning_stats.get_stats_summary()
        tk.Label(stats_window, text=stats_text, 
                font=("Arial", 12)).pack(pady=10)
        weak_words = self.learning_stats.get_weak_words()
        if weak_words:
            weak_text = f"Zorlandığınız Kelimeler ({len(weak_words)}):\n" + "\n".join([f"• {word}" for word in weak_words])
            text_widget = scrolledtext.ScrolledText(stats_window, height=12, width=50)
            text_widget.pack(pady=10, padx=20, fill="both", expand=True)
            text_widget.insert("1.0", weak_text)
            text_widget.config(state="disabled")
        tk.Button(stats_window, text="Kapat", command=stats_window.destroy,
                 font=("Arial", 11), bg="#e74c3c", fg="white").pack(pady=10)


    def start_study(self):
        if not self.entries:
            messagebox.showwarning("Uyarı", "Önce bir dosya yükleyin!")
            return
        self.root.withdraw()
        DifficultySelection(self.root, self.entries, explanation_viewer=self.explanation_viewer, data_loader=self.data_loader)


    def open_dictionary_generator(self):
        if not self.entries:
            messagebox.showwarning("Uyarı", "Önce bir dosya yükleyin!")
            return
        DictionaryGenerator(self.root, self.data_loader).show_dictionary_window()


    def _has_ai_client(self) -> bool:
        """En az bir AI sağlayıcısı hazır mı?"""
        ai = getattr(self.data_loader, "ai_assistant", None)
        return has_ai_client(ai)


    def open_ai_features(self):
        if not self.entries:
            messagebox.showwarning("Uyarı", "Önce bir dosya yükleyin!")
            return
        
        if not self._has_ai_client():
            messagebox.showwarning("Uyarı", "AI özellikleri için API key ayarlayın!")
            return
        
        current_words = [entry.english for entry in self.entries if hasattr(entry, 'english')]
        AdvancedFeaturesWindow(self.root, self.data_loader.ai_assistant, current_words)


    def open_paragraph_analysis(self):
        """Paragraf bağlam analizi penceresi - dosya yüklemeden çalışır."""
        if not self._has_ai_client():
            messagebox.showwarning("Uyarı", "Paragraf analizi için API key ayarlayın!")
            return

        paragraph_window = tk.Toplevel(self.root)
        paragraph_window.title("Paragraf Bağlam Analizi")
        fit_window_to_screen(paragraph_window, 760, 700)
        paragraph_window.configure(bg="#f8f9fa")
        build_paragraph_context_ui(
            paragraph_window, self.data_loader.ai_assistant, paragraph_window
        )


    def quick_analysis(self):
        """Hızlı analiz - Cümle analizi penceresini aç"""
        self.open_sentence_analysis()

