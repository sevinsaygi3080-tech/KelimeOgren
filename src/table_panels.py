"""Kelime Öğren - tablo görüntüleme panelleri (mixin)."""

import re
import tkinter as tk
from tkinter import scrolledtext, ttk

from .common import _make_scoped_scroll

_WORD_COLUMNS = ("Kelime", "Bağlamdaki Anlamı", "Cümle Öğesi")
_FORMAT_MARKER_RE = re.compile(
    r'\[(?:SENTENCE_ANALYSIS|WORD_TABLE|CHUNK|TRANSLATION)_(?:START|END)\]'
)
_SIMPLE_TRANSLATIONS = {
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
    "must": "zorunluluk",
}


def strip_format_markers(text: str) -> str:
    """AI format işaretleyicilerini metinden temizler."""
    return _FORMAT_MARKER_RE.sub('', text)


def _create_scrollable(parent):
    """Kaydırılabilir canvas alanı oluşturur ve iç frame'i döndürür."""
    canvas = tk.Canvas(parent, bg="#f8f9fa", highlightthickness=0)
    scrollbar = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview)
    inner = tk.Frame(canvas, bg="#f8f9fa")
    inner.bind(
        "<Configure>",
        lambda e: canvas.configure(scrollregion=canvas.bbox("all")),
    )
    canvas.create_window((0, 0), window=inner, anchor="nw")
    canvas.configure(yscrollcommand=scrollbar.set)

    bind_scroll, unbind_scroll = _make_scoped_scroll(canvas)
    bind_scroll()
    canvas.bind("<Destroy>", lambda e: unbind_scroll(), add=True)

    canvas.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")
    return inner


def _create_word_tree(parent, rows, column_width=250):
    tree = ttk.Treeview(parent, columns=_WORD_COLUMNS, show="headings", height=15)
    for col in _WORD_COLUMNS:
        tree.heading(col, text=col)
        tree.column(col, width=column_width, anchor="w")
    for row in rows:
        tree.insert("", "end", values=row)
    scrollbar = ttk.Scrollbar(parent, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=scrollbar.set)
    tree.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")


class TableDisplayMixin:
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
        cleaned_result = strip_format_markers(ai_result or "AI analizi alınamadı.")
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

    def create_table_view(self, parent_frame, table_data) -> None:
        rows = [(row['word'], row['meaning'], row['element']) for row in table_data]
        _create_word_tree(parent_frame, rows)

    def display_table_data(self, parent_frame, table_html) -> None:
        rows = []
        if 'word = "' in table_html or '[words]' in table_html:
            table_data = self.extract_table_from_ai_result(table_html) or []
            rows = [
                (row['word'].strip(), row['meaning'].strip(), row['element'].strip())
                for row in table_data
            ]
        # HTML tablosunu dene (Cohere formatı)
        if not rows:
            row_pattern = r'<tr>\s*<td class="english-word">([^<]+)</td>\s*<td class="turkish-meaning">([^<]+)</td>\s*<td class="sentence-element">([^<]+)</td>\s*</tr>'
            rows = [
                (w.strip(), m.strip(), e.strip())
                for w, m, e in re.findall(row_pattern, table_html, re.DOTALL)
            ]

        # Boş satırları ve separator satırlarını atla
        rows = [
            row for row in rows
            if row[0] and row[1] and len(row[0]) > 1 and not all(c in '-|' for c in row[0])
        ]

        if rows:
            tree_frame = tk.Frame(parent_frame, bg="#f8f9fa")
            tree_frame.pack(fill="both", expand=True, padx=10, pady=10)
            _create_word_tree(tree_frame, rows)
        else:
            text_widget = scrolledtext.ScrolledText(parent_frame, wrap="word", font=("Arial", 10),
                                                  bg="white", height=20)
            text_widget.insert("1.0", "Tablo verisi formatlanamadı. Ham veri:\n" + table_html)
            text_widget.config(state="disabled")
            text_widget.pack(fill="both", expand=True, padx=10, pady=10)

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
        """Gelişmiş tablo görünümü"""
        container = tk.Frame(parent_frame, bg="#f8f9fa")
        container.pack(fill="both", expand=True, padx=5, pady=5)

        columns = ("Kelime", "Bağlamdaki Anlamı", "Cümle Öğesi", "Türkçe Karşılığı")
        tree = ttk.Treeview(container, columns=columns, show="headings", height=12)
        tree.column("Kelime", width=100, anchor="w", minwidth=80)
        tree.column("Bağlamdaki Anlamı", width=300, anchor="w", minwidth=200)
        tree.column("Cümle Öğesi", width=150, anchor="w", minwidth=100)
        tree.column("Türkçe Karşılığı", width=120, anchor="w", minwidth=80)
        for col in columns:
            tree.heading(col, text=col)

        for row in table_data:
            tree.insert("", "end", values=(
                row['word'],
                row['meaning'],
                row['element'],
                self.simple_translate(row['word']),
            ))

        scrollbar = ttk.Scrollbar(container, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        tk.Label(parent_frame,
                 text=f"Toplam {len(table_data)} kelime",
                 font=("Arial", 9), fg="#7f8c8d", bg="#f8f9fa").pack(anchor="e", padx=5, pady=(0, 5))

    def simple_translate(self, word) -> str:
        """Basit kelime çevirisi"""
        return _SIMPLE_TRANSLATIONS.get(word.lower(), "")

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

        inner = _create_scrollable(parent_frame)

        type_colors = {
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

            color = type_colors.get(elem_type.upper(), "#7f8c8d")

            card = tk.Frame(inner, bg="white", relief="ridge", borderwidth=2)
            card.pack(fill="x", padx=10, pady=5)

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

        tk.Label(parent_frame, text="🧩 Anlamlı Kelime Grupları (Chunks)",
                 font=("Arial", 14, "bold"), fg="#2c3e50", bg="#f8f9fa").pack(pady=(0, 15))

        scrollable_frame = _create_scrollable(parent_frame)

        for idx, chunk in enumerate(chunks_data, 1):
            chunk_frame = tk.Frame(scrollable_frame, bg="white", relief="ridge", borderwidth=2)
            chunk_frame.pack(fill="x", padx=10, pady=8)

            chunk_num = chunk.get('number', idx)
            chunk_text = chunk.get('chunk', '')
            chunk_meaning = chunk.get('meaning', '')

            tk.Label(chunk_frame, text=f"Chunk {chunk_num}",
                     font=("Arial", 11, "bold"), fg="#3498db", bg="white").pack(anchor="w", padx=10, pady=(8, 2))

            tk.Label(chunk_frame, text=chunk_text,
                     font=("Arial", 12), fg="#2c3e50", bg="white", wraplength=700).pack(anchor="w", padx=10, pady=(2, 5))

            meaning_frame = tk.Frame(chunk_frame, bg="#ecf0f1")
            meaning_frame.pack(fill="x", padx=10, pady=(0, 8))

            tk.Label(meaning_frame, text=f"Anlamı: {chunk_meaning}",
                     font=("Arial", 11), fg="#27ae60", bg="#ecf0f1", wraplength=680).pack(anchor="w", padx=10, pady=5)

        tk.Label(parent_frame,
                 text=f"Toplam {len(chunks_data)} kelime grubu",
                 font=("Arial", 9), fg="#7f8c8d", bg="#f8f9fa").pack(anchor="e", padx=5, pady=(5, 5))
