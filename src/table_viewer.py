"""Kelime Öğren - sözlük, açıklama ve tablo görüntüleyicileri."""

import tkinter as tk

from .common import fit_window_to_screen, screen_wraplength
from .table_enhanced import EnhancedTableMixin
from .table_panels import TableDisplayMixin, _create_scrollable
from .table_parsing import TableParsingMixin


class TableViewer(TableDisplayMixin, TableParsingMixin):
    def __init__(self, parent, table_html, sentence, data_loader=None):
        self.window = tk.Toplevel(parent)
        self.window.title("Cümle Analizi Tablosu")
        fit_window_to_screen(self.window, 1000, 700)
        self.window.configure(bg="#f8f9fa")
        self.data_loader = data_loader

        main_frame = tk.Frame(self.window, bg="#f8f9fa", padx=20, pady=20)
        main_frame.pack(fill=tk.BOTH, expand=True)
        title_label = tk.Label(main_frame, text="Cümle Analizi ve Kelime Tablosu", font=("Arial", 16, "bold"), bg="#f8f9fa", fg="#2c3e50")
        title_label.pack(pady=(0, 15))
        sentence_frame = tk.LabelFrame(main_frame, text="Analiz Edilen Cümle", font=("Arial", 12, "bold"), bg="#f8f9fa", fg="#34495e")
        sentence_frame.pack(fill="x", pady=(0, 20))

        display_sentence = sentence
        ai_result = None
        if isinstance(sentence, str) and len(sentence) > 100:
            ai_result = sentence
            extracted = self.get_sentence_from_ai_result(ai_result)
            if extracted != "Cümle bulunamadı":
                display_sentence = extracted
            else:
                display_sentence = ai_result[:200] + "..."
        elif isinstance(sentence, str) and len(sentence) > 200:
            display_sentence = sentence[:200] + "..."

        sentence_label = tk.Label(sentence_frame, text=display_sentence,
                                font=("Arial", 11), bg="#f8f9fa", fg="#2c3e50",
                                wraplength=screen_wraplength(self.window, 850), justify="left")
        sentence_label.pack(padx=15, pady=10)

        scrollable_frame = _create_scrollable(main_frame)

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


class EnhancedTableViewer(EnhancedTableMixin, TableViewer):
    """Gelişmiş cümle analizi görüntüleyici"""

    def __init__(self, parent, table_html, sentence, data_loader=None, save_on_confirm=False, parent_app=None):
        super().__init__(parent, table_html, sentence, data_loader)
        self.save_on_confirm = save_on_confirm
        self.sentence = sentence
        self.parent_app = parent_app
        # Pencere kapatma protocol handler'ı - onay dialogunu önle
        self.window.protocol("WM_DELETE_WINDOW", self.on_close)
