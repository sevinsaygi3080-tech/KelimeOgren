"""Kelime Öğren - telaffuz görüntüleme yardımcıları (mixin)."""

import tkinter as tk

from .common import fit_window_to_screen, logger


class FlashcardPronunciationMixin:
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

    def show_pronunciation_details(self, word, context="") -> None:
        """Telaffuz detaylarını göster - tüm araçları içerir"""
        pron_details = self.data_loader.get_pronunciation_with_details(word, context)
        details_window = tk.Toplevel(self.window)
        details_window.title(f"Telaffuz Detayları: {word}")
        fit_window_to_screen(details_window, 600, 550)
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
