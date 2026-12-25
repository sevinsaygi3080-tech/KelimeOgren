"""Kelime Öğren - filtrelenen kelimelerin TOML okuma/yazma (mixin)."""

import os
import re
import time

from .common import (
    data_path,
    logger,
)


class FilteredWordsMixin:
    def add_filtered_word_to_toml(self, word: str, filename="global_filtered.toml") -> bool:
        """Filtrelenen kelimeyi global_filtered.toml dosyasına [filtered_words] section'ına ekler"""
        try:
            filepath = data_path(filename)
            timestamp = time.strftime("%Y-%m-%d %H:%M:%S")

            # Dosya yoksa oluştur
            if not os.path.exists(filepath):
                with open(filepath, 'w', encoding='utf-8') as f:
                    f.write('[filtered_words]\nfiltered_words = []\n')

            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()

            # Kelime zaten kayıtlı mı kontrol et
            word_lower = word.lower().strip()
            filtered_pattern = re.compile(
                r'filtered_words\s*=\s*(\[.*?\])',
                re.MULTILINE | re.DOTALL
            )
            match = filtered_pattern.search(content)

            if match:
                # Mevcut listeyi al
                existing_list_str = match.group(1)
                try:
                    # TOML formatını regex ile parse et
                    word_pattern = re.compile(r'word\s*=\s*"([^"]+)"')
                    timestamp_pattern = re.compile(r'timestamp\s*=\s*"([^"]+)"')

                    existing_list = []
                    word_matches = list(word_pattern.finditer(existing_list_str))
                    timestamp_matches = list(timestamp_pattern.finditer(existing_list_str))

                    for i, word_match in enumerate(word_matches):
                        try:
                            word_val = word_match.group(1)
                            timestamp_val = timestamp_matches[i].group(1) if i < len(timestamp_matches) else time.strftime("%Y-%m-%d %H:%M:%S")
                            existing_list.append({'word': word_val, 'timestamp': timestamp_val})
                        except (IndexError, AttributeError) as e:
                            logger.debug(f"Filtered list parsing hatası: {e}")
                            existing_list = []

                    # Kelime zaten var mı kontrol et
                    for item in existing_list:
                        if isinstance(item, dict) and item.get('word', '').lower() == word_lower:
                            logger.info(f"ℹ️ Kelime zaten filtrelenmiş: {word}")
                            return True
                        logger.info(f"ℹ️ Kelime zaten filtrelenmiş: {word}")
                        return True
                except Exception as e:
                    logger.debug(f"Filtered list processing hatası: {e}")

                # Yeni kelimeyi ekle (sadece kelime ve timestamp, cümle kaydı yok)
                new_entry = {
                    'word': word,
                    'timestamp': timestamp
                }
                existing_list.append(new_entry)

                # Listeyi alt alta yazılacak TOML formatına çevir
                list_lines = ['filtered_words = [']
                for item in existing_list:
                    list_lines.append(f'  {{word = "{item["word"]}", timestamp = "{item["timestamp"]}"}},')
                list_lines.append(']')
                list_str = '\n'.join(list_lines)
                new_content = filtered_pattern.sub(list_str, content)
            else:
                # filtered_words array yoksa oluştur
                new_entry = {
                    'word': word,
                    'timestamp': timestamp
                }
                list_lines = ['filtered_words = [']
                list_lines.append(f'  {{word = "{new_entry["word"]}", timestamp = "{new_entry["timestamp"]}"}},')
                list_lines.append(']')
                list_str = '\n'.join(list_lines)
                new_content = content.replace('[filtered_words]', f'[filtered_words]\n{list_str}')

            # Atomik yazma
            tmp_path = filepath + '.tmp'
            with open(tmp_path, 'w', encoding='utf-8') as f:
                f.write(new_content)
                f.flush()
                os.fsync(f.fileno())

            os.replace(tmp_path, filepath)
            logger.info(f"✅ Filtrelenen kelime global_filtered.toml'a eklendi: {word}")
            return True

        except (OSError, PermissionError, ValueError) as e:
            logger.error(f"❌ Filtrelenen kelime global_filtered.toml'a eklenemedi: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return False

    def load_filtered_words(self, filename="global_filtered.toml") -> list:
        """global_filtered.toml dosyasından filtrelenen kelimeleri okur"""
        try:
            filepath = data_path(filename)
            if not os.path.exists(filepath):
                logger.info(f"ℹ️ global_filtered.toml bulunamadı, boş filtre listesi")
                return set()

            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()

            filtered_words = set()

            # [filtered_words] section'ını bul
            section_match = re.search(
                r'\[filtered_words\]([\s\S]*?)(?=\n\[|\Z)',
                content,
                re.DOTALL
            )

            if section_match:
                section_content = section_match.group(1)
                # filtered_words array'ini bul
                array_match = re.search(
                    r'filtered_words\s*=\s*(\[[\s\S]*?\])',
                    section_content,
                    re.DOTALL
                )
                if array_match:
                    try:
                        # TOML formatını regex ile parse et
                        toml_list_str = array_match.group(1)
                        word_pattern = re.compile(r'word\s*=\s*"([^"]+)"')
                        for match in word_pattern.finditer(toml_list_str):
                            word = match.group(1).lower().strip()
                            if word:
                                filtered_words.add(word)
                    except ValueError as e:
                        logger.error(f"❌ Filtrelenen kelimeler parse edilemedi (ValueError): {e}")
                    except TypeError as e:
                        logger.error(f"❌ Filtrelenen kelimeler parse edilemedi (TypeError): {e}")
                    except AttributeError as e:
                        logger.error(f"❌ Filtrelenen kelimeler parse edilemedi (AttributeError): {e}")

            logger.info(f"📋 {len(filtered_words)} filtrelenen kelime yüklendi (global)")
            return filtered_words

        except OSError as e:
            logger.error(f"❌ Filtrelenen kelimeler yüklenemedi (OSError): {e}")
            return set()
        except PermissionError as e:
            logger.error(f"❌ Filtrelenen kelimeler yüklenemedi (PermissionError): {e}")
            return set()
        except FileNotFoundError as e:
            logger.error(f"❌ Filtrelenen kelimeler yüklenemedi (FileNotFoundError): {e}")
            return set()
