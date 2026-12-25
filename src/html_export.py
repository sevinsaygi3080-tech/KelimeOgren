"""Kelime Öğren - cümle analizini HTML'e çevirme."""

import html


def build_analysis_html(sentence, translation="", grammar=None, words=None) -> str:
    """Cümle analizini tek dosyalık, tarayıcıda açılabilir HTML'e çevirir."""
    escape = html.escape

    grammar_labels = {
        "structure": "Yapı", "yapı": "Yapı", "yapi": "Yapı",
        "tense": "Zaman", "zaman": "Zaman",
        "voice": "Çatı", "çatı": "Çatı", "cati": "Çatı",
    }
    grammar_rows = ""
    if isinstance(grammar, dict):
        for key, value in grammar.items():
            if not value:
                continue
            label = grammar_labels.get(str(key).lower(), str(key))
            grammar_rows += (
                f"<tr><th scope=\"row\">{escape(label)}</th><td>{escape(str(value))}</td></tr>\n"
            )

    word_rows = ""
    for item in words or []:
        if isinstance(item, dict):
            word = item.get("word", "")
            meaning = item.get("meaning", "")
            element = item.get("element", "")
        elif isinstance(item, (list, tuple)) and len(item) >= 2:
            word, meaning = item[0], item[1]
            element = item[2] if len(item) > 2 else ""
        else:
            continue
        if not word:
            continue
        word_rows += (
            "<tr>"
            f"<td>{escape(str(word))}</td>"
            f"<td>{escape(str(meaning))}</td>"
            f"<td>{escape(str(element))}</td>"
            "</tr>\n"
        )

    sentence_html = escape(str(sentence or ""))
    translation_html = escape(str(translation or ""))
    parts = [
        "<!DOCTYPE html>",
        '<html lang="tr">',
        "<head>",
        '<meta charset="utf-8">',
        f"<title>Cümle Analizi: {sentence_html[:60]}</title>",
        "<style>",
        "body{font-family:Arial,Helvetica,sans-serif;background:#f5f7fa;color:#2c3e50;margin:0;padding:24px;}",
        ".card{max-width:900px;margin:0 auto 16px auto;background:#fff;border-radius:8px;padding:20px 24px;box-shadow:0 1px 4px rgba(0,0,0,.08);}",
        "h1{font-size:20px;margin:0 0 12px 0;}h2{font-size:16px;margin:0 0 10px 0;color:#34495e;}",
        ".sentence{font-size:17px;font-weight:bold;margin:0;}",
        ".translation{font-size:15px;color:#1e8449;margin:0;}",
        "table{border-collapse:collapse;width:100%;}th,td{border:1px solid #dfe6e9;padding:8px 10px;text-align:left;vertical-align:top;}",
        "th{background:#f4f6f7;}",
        ".footer{max-width:900px;margin:0 auto;color:#95a5a6;font-size:12px;text-align:center;}",
        "</style>",
        "</head>",
        "<body>",
        '<div class="card">',
        "<h1>📖 Cümle Analizi</h1>",
        f'<p class="sentence">{sentence_html}</p>',
        "</div>",
    ]
    if translation_html:
        parts += [
            '<div class="card">',
            "<h2>Türkçe Çeviri</h2>",
            f'<p class="translation">{translation_html}</p>',
            "</div>",
        ]
    if grammar_rows:
        parts += [
            '<div class="card">',
            "<h2>Dilbilgisi</h2>",
            "<table>",
            grammar_rows,
            "</table>",
            "</div>",
        ]
    if word_rows:
        parts += [
            '<div class="card">',
            "<h2>Kelimeler</h2>",
            "<table>",
            "<thead><tr><th>Kelime</th><th>Bağlamdaki Anlamı</th><th>Cümle Öğesi</th></tr></thead>",
            "<tbody>",
            word_rows,
            "</tbody>",
            "</table>",
            "</div>",
        ]
    parts += ['<p class="footer">Kelime Öğren ile oluşturuldu.</p>', "</body>", "</html>", ""]
    return "\n".join(parts)
