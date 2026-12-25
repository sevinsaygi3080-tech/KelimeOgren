"""Kelime Öğren - analiz metninden cümle öğeleri ve chunk çıkarımı."""

import re

from .common import logger


def extract_sentence_elements_from_analysis(analysis_text) -> dict:
    """
    Cümle öğelerini (eski chunk analizi) analiz metninden çıkarır.
    Dilbilgisi yapısı (özne, nesne, yüklem, tür, zaman) için kullanılır.
    TOML'da "cumle_ogeleri" olarak kaydedilir.

    Args:
        analysis_text: AI analiz metni (TOML formatında)

    Returns:
        List[Dict]: Cümle öğeleri bilgilerini içeren sözlük listesi
    """
    elements = []
    if not analysis_text:
        logger.warning("⚠️ extract_sentence_elements_from_analysis: analysis_text boş!")
        return elements

    # --- CÜMLE ÖĞELERİ TOML PARSER ---
    # DÜZELTME 5: AI bazen "cumle_ogeleri" bazen "cümle_öğeleri" yazar — her ikisini dene
    toml_array_match = re.search(
        r'(?:c[uü]mle_[oö][gğ]eleri)\s*=\s*\[(.*?)\]',
        analysis_text, re.DOTALL | re.IGNORECASE
    )
    if toml_array_match:
        array_content = toml_array_match.group(1)

        # Her { ... } bloğunu ayrı yakala — alan sırası bağımsız
        obj_blocks = re.findall(r'\{([^}]+)\}', array_content, re.DOTALL)
        for block in obj_blocks:
            t_m  = re.search(r'text\s*=\s*"([^"]*)"', block)
            ty_m = re.search(r'type\s*=\s*"([^"]*)"', block)
            f_m  = re.search(r'function\s*=\s*"([^"]*)"', block)
            tr_m = re.search(r'translation\s*=\s*"([^"]*)"', block)
            if t_m and ty_m and f_m:
                elements.append({
                    'text':        t_m.group(1).strip(),
                    'type':        ty_m.group(1).strip(),
                    'function':    f_m.group(1).strip(),
                    'translation': tr_m.group(1).strip() if tr_m else ''
                })

        if elements:
            logger.info(f"✅ TOML formatından {len(elements)} cümle öğesi ayrıştırıldı.")
            return elements

    # AI Format Motoru - [CUMLE_OGELERI_START]...[CUMLE_OGELERI_END]
    new_format_match = re.search(
        r'\[CUMLE_OGELERI_START\](.+?)\[CUMLE_OGELERI_END\]',
        analysis_text, re.DOTALL | re.IGNORECASE
    )
    if new_format_match:
        section = new_format_match.group(1)
        logger.info("✅ Yeni CÜMLE ÖĞELERİ formatı bulundu")
        lines = section.split('\n')
        for line in lines:
            line = line.strip()
            if not line.startswith('|'):
                continue
            cols = [c.strip() for c in line.split('|') if c.strip()]
            if len(cols) >= 3 and not any(skip in cols[0].lower() for skip in ['chunk', 'kelime grubu', '---']):
                elements.append({
                    'text': cols[0],
                    'type': cols[1],
                    'function': cols[2] if len(cols) > 2 else "",
                    'translation': cols[3] if len(cols) >= 4 else ""
                })
        if elements:
            logger.info(f"🧩 Yeni formattan {len(elements)} cümle öğesi bulundu")
            return elements

    return elements


def extract_chunks_from_analysis(analysis_text) -> list:
    """
    Chunk analizi (yeni format) analiz metninden çıkarır.
    Anlamlı kelime grupları ve Türkçe açıklamalar için kullanılır.
    TOML'da "chunk" olarak kaydedilir.
    Format: Chunk N – metin\nAnlamı: "açıklama"

    Args:
        analysis_text: AI analiz metni (TOML formatında)

    Returns:
        List[Dict]: Chunk bilgilerini içeren sözlük listesi
    """
    chunks = []
    if not analysis_text:
        logger.warning("⚠️ extract_chunks_from_analysis: analysis_text boş!")
        return chunks

    # --- YENİ CHUNK FORMAT PARSER ---
    # Format: Chunk N – metin\nAnlamı: "açıklama"
    new_format_pattern = r'Chunk\s*(\d+)\s*–\s*([^\n]+)\s*\n\s*Anlam[ıi]s[ıi]:\s*"([^"]+)"'
    new_matches = re.findall(new_format_pattern, analysis_text, re.IGNORECASE)
    if new_matches:
        for num, chunk_text, meaning in new_matches:
            chunks.append({
                'chunk': chunk_text.strip(),
                'meaning': meaning.strip(),
                'number': int(num)
            })
        if chunks:
            logger.info(f"✅ Yeni chunk formatından {len(chunks)} chunk ayrıştırıldı.")
            return chunks

    # --- CHUNK TOML PARSER ---
    # chunk = [ { text="...", meaning="..." }, ... ]
    toml_array_match = re.search(r'chunk\s*=\s*\[(.*?)\]', analysis_text, re.DOTALL)
    if toml_array_match:
        array_content = toml_array_match.group(1)

        # DÜZELTME 6: Alan sırası bağımsız — her bloğu ayrı parse et
        obj_blocks = re.findall(r'\{([^}]+)\}', array_content, re.DOTALL)
        for block in obj_blocks:
            t_m = re.search(r'text\s*=\s*"([^"]*)"', block)
            m_m = re.search(r'meaning\s*=\s*"([^"]*)"', block)
            if t_m and m_m:
                chunks.append({
                    'chunk': t_m.group(1).strip(),
                    'meaning': m_m.group(1).strip()
                })

        if chunks:
            logger.info(f"✅ TOML formatından {len(chunks)} chunk ayrıştırıldı.")
            return chunks

    # AI Format Motoru - [CHUNK_START]...[CHUNK_END] (geriye dönük uyumluluk)
    new_format_match = re.search(
        r'\[CHUNK_START\](.+?)\[CHUNK_END\]',
        analysis_text, re.DOTALL | re.IGNORECASE
    )
    if new_format_match:
        section = new_format_match.group(1)
        logger.info("✅ Yeni CHUNK formatı bulundu")
        lines = section.split('\n')
        for line in lines:
            line = line.strip()
            if not line.startswith('|'):
                continue
            cols = [c.strip() for c in line.split('|') if c.strip()]
            if len(cols) >= 3 and not any(skip in cols[0].lower() for skip in ['chunk', 'kelime grubu', '---']):
                chunks.append({
                    'chunk': cols[0],
                    'type': cols[1],
                    'function': cols[2] if len(cols) > 2 else "",
                    'translation': cols[3] if len(cols) >= 4 else ""
                })
        if chunks:
            logger.info(f"🧩 Yeni formattan {len(chunks)} chunk bulundu")
            return chunks

    # --- GÜNCELLENMİŞ TOML PARSER ---
    # TOML formatını kontrol et: chunks = [ { number=1, text="...", meaning="..." }, ... ]
    toml_array_match = re.search(r'chunks\s*=\s*\[(.*?)\]', analysis_text, re.DOTALL)
    if toml_array_match:
        array_content = toml_array_match.group(1)

        # DÜZELTME 7: Alan sırası bağımsız — her bloğu ayrı parse et
        obj_blocks = re.findall(r'\{([^}]+)\}', array_content, re.DOTALL)
        for block in obj_blocks:
            n_m = re.search(r'number\s*=\s*(\d+)', block)
            t_m = re.search(r'text\s*=\s*"([^"]*)"', block)
            m_m = re.search(r'meaning\s*=\s*"([^"]*)"', block)
            type_m = re.search(r'type\s*=\s*"([^"]*)"', block)  # YENİ: type alanı
            if t_m and m_m:
                chunk_data = {
                    'chunk':   t_m.group(1).strip(),
                    'meaning': m_m.group(1).strip(),
                    'number':  int(n_m.group(1)) if n_m else len(chunks) + 1
                }
                if type_m:
                    chunk_data['type'] = type_m.group(1).strip()  # YENİ: type ekle
                chunks.append(chunk_data)

        if chunks:
            logger.info(f"✅ TOML formatından {len(chunks)} chunk ayrıştırıldı (type dahil).")
            return chunks

    # Eski format desteği (backward compatibility)
    chunk_section_match = re.search(
        r'\[chunks\].*?(?=\[|\Z)',
        analysis_text, re.DOTALL | re.IGNORECASE
    )
    if chunk_section_match:
        section = chunk_section_match.group(0)
        logger.info(f"✅ Chunk section bulundu, uzunluk: {len(section)}")
        lines = section.split('\n')
        for line in lines:
            line = line.strip()
            if not line.startswith('|'):
                continue

            # Başlık ve separator satırlarını esnek şekilde atla
            # CHUNK-SORUN-2 DÜZELTMESİ: Sadece tam başlık ifadelerini kontrol et, kısa kelimeleri değil
            line_lower = line.lower()
            if any(skip in line_lower for skip in ['chunk (grup)', 'kelime grubu']):
                continue

            cols = [c.strip() for c in line.split('|') if c.strip()]
            if len(cols) < 3:  # En az 3 sütun şartı
                continue

            # Separator kontrolü
            if cols[0].replace('-', '').replace(':', '').strip() == '' or cols[0].count('-') >= 3:
                continue

            # 3 veya 4 sütunlu yapıları destekle
            translation = cols[3] if len(cols) >= 4 else "Belirtilmemiş"
            chunks.append({
                'chunk': cols[0],
                'type': cols[1],
                'function': cols[2],
                'translation': translation
            })
        logger.info(f"🧩 Toplam {len(chunks)} chunk bulundu")
    else:
        logger.warning("⚠️ '[chunks]' section bulunamadı!")

    return chunks
