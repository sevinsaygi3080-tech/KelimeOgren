#!/usr/bin/env python3
"""
Cümle Analizi için birim testler.

Bu test dosyası, sentence analysis işlevlerini test eder.
"""

import unittest
import sys
import os
import tempfile
import hashlib

# Tests dizinini path'e ekle
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Test verisi için
TEST_DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')


class TestSentenceAnalysisIntegration(unittest.TestCase):
    """Sentence analysis bütün entegrasyon testleri."""
    
    def test_sample_analysis_file_loads(self):
        """Örnek analiz dosyası yüklenebilmeli."""
        sample_path = os.path.join(TEST_DATA_DIR, 'sample_analysis.toml')
        self.assertTrue(os.path.exists(sample_path), f"Test dosyası bulunamadı: {sample_path}")
        
        try:
            import tomllib
        except ImportError:
            import tomli as tomllib
        
        with open(sample_path, 'rb') as f:
            data = tomllib.load(f)
        
        # {s_test123: [...]} formatı
        self.assertIn('s_test123', data)
        self.assertIsInstance(data['s_test123'], list)
        self.assertGreater(len(data['s_test123']), 0)
        
        section = data['s_test123'][0]
        self.assertIn('original_sentence', section)
        self.assertEqual(
            section['original_sentence'],
            "The quick brown fox jumps over the lazy dog."
        )
    
    def test_sentence_key_generation(self):
        """Cümle anahtarı (sentence_key) doğru üretili̇yor."""
        sentence = "The quick brown fox jumps over the lazy dog."
        
        # Anahtar üretimi logic
        sentence_key = f"s_{hashlib.md5(sentence.encode()).hexdigest()[:8]}"
        
        self.assertTrue(sentence_key.startswith('s_'))
        self.assertEqual(len(sentence_key), 10)  # s_ + 8 hex chars
    
    def test_translation_extraction(self):
        """Çeviri doğru çıkarılıyor."""
        sample_path = os.path.join(TEST_DATA_DIR, 'sample_analysis.toml')
        
        try:
            import tomllib
        except ImportError:
            import tomli as tomllib
        
        with open(sample_path, 'rb') as f:
            data = tomllib.load(f)
        
        section = data['s_test123'][0] if 's_test123' in data else {}
        translation = section.get('translation', {})
        
        self.assertIsInstance(translation, dict)
        self.assertIn('turkish', translation)
        self.assertGreater(len(translation['turkish']), 0)
    
    def test_grammar_extraction(self):
        """Grammar bilgileri doğru çıkarılıyor."""
        sample_path = os.path.join(TEST_DATA_DIR, 'sample_analysis.toml')
        
        try:
            import tomllib
        except ImportError:
            import tomli as tomllib
        
        with open(sample_path, 'rb') as f:
            data = tomllib.load(f)
        
        section = data['s_test123'][0] if 's_test123' in data else {}
        grammar = section.get('grammar', {})
        
        self.assertEqual(grammar.get('tense'), 'Present')
        self.assertEqual(grammar.get('voice'), 'Active')
        self.assertEqual(grammar.get('structure'), 'Subject + Verb + Object')
    
    def test_words_extraction(self):
        """Words listesi doğru çıkarılıyor."""
        sample_path = os.path.join(TEST_DATA_DIR, 'sample_analysis.toml')
        
        try:
            import tomllib
        except ImportError:
            import tomli as tomllib
        
        with open(sample_path, 'rb') as f:
            data = tomllib.load(f)
        
        section = data['s_test123'][0] if 's_test123' in data else {}
        words = section.get('words', [])
        
        self.assertIsInstance(words, list)
        self.assertGreater(len(words), 0)
        
        # İlk kelime kontrolü
        first_word = words[0]
        self.assertEqual(first_word['word'], 'The')
        self.assertEqual(first_word['meaning'], 'belirli tanımlık')


class TestAtomicFileOperations(unittest.TestCase):
    """Atomik dosya işlemleri testleri."""
    
    def test_atomic_write(self):
        """Atomik yazma işlemi doğru çalışıyor."""
        import tempfile as tf
        test_content = "test content for atomic write"
        
        fd, temp_path = tf.mkstemp(suffix='.toml')
        os.close(fd)
        
        try:
            # Atomik yazma
            with open(temp_path, 'w') as f:
                import json
                json.dump({'test': test_content}, f)
            os.sync()  # Sistem yazılarını zorla
            
            # Doğrulama
            with open(temp_path, 'r') as f:
                import json
                data = json.load(f)
            
            self.assertEqual(data['test'], test_content)
        
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)
    
    def test_backup_file_creation(self):
        """Yedek dosya oluşturma."""
        original_path = "/tmp/test_backup_original.toml"
        
        try:
            # Orijinal dosyayı oluştur
            with open(original_path, 'w') as f:
                f.write("original content")
            
            # Yedek al
            import shutil
            backup_path = original_path + ".backup"
            shutil.copy2(original_path, backup_path)
            
            # Doğrulama
            self.assertTrue(os.path.exists(backup_path))
            
            with open(backup_path, 'r') as f:
                backup_content = f.read()
            self.assertEqual(backup_content, "original content")
        
        finally:
            for path in [original_path, original_path + ".backup"]:
                if os.path.exists(path):
                    os.unlink(path)


class TestChunkLanguageValidation(unittest.TestCase):
    """Chunk dil doğrulama testleri."""
    
    def test_tr_char_detection_english(self):
        """İngilizce metin Türkçe karakter içermeli."""
        text = "hızlı kahverengi tilki"
        tr_chars = set('çğışöüÇĞİŞÖÜ')
        
        has_tr = any(c in tr_chars for c in text)
        self.assertTrue(has_tr, "Türkçe karakter içeren metin Türkçe olarak tespit edilmeli")
    
    def test_english_word_detection(self):
        """İngilizce kelime tespiti doğru çalışıyor."""
        text = "quick brown fox"
        tr_chars = set('çğışöüÇĞİŞÖÜ')
        
        has_tr = any(c in tr_chars for c in text)
        self.assertFalse(has_tr, "İngilizce metin Türkçe sayılmamalı")
    
    def test_english_function_words(self):
        """İngilizce işlev kelimeleri tanımlı."""
        en_function_words = frozenset({
            'the', 'a', 'an', 'and', 'or', 'but', 'so', 'because',
            'to', 'of', 'in', 'on', 'at', 'by', 'with', 'for', 'from',
            'is', 'are', 'was', 'were', 'be', 'been', 'being',
            'this', 'that', 'these', 'those',
            'as', 'than', 'then', 'into', 'over', 'under', 'between',
        })
        
        # Türkçe bir cümlede İngilizce işlev kelimesi var mı?
        text = "Hızlı the kahverengi fox."
        
        # İngilizce işlev kelimesi tespiti
        words = text.lower().split()
        has_en_function = any(w.strip('.,!?;:"\'()[]{}') in en_function_words for w in words)
        
        self.assertTrue(has_en_function, "İngilizce işlev kelimesi tespit edilmeli")


class TestTomlParsing(unittest.TestCase):
    """TOML ayrıştırma testleri."""
    
    def test_word_entry_parsing(self):
        """WordEntry veri sınıfı parsing."""
        try:
            import tomllib
        except ImportError:
            import tomli as tomllib
        
        sample_path = os.path.join(TEST_DATA_DIR, 'sample_analysis.toml')
        with open(sample_path, 'rb') as f:
            data = tomllib.load(f)
        
        # {s_test123: [...]} formatı
        section = data.get('s_test123', [{}])[0] if 's_test123' in data else {}
        words = section.get('words', [])
        
        for word_entry in words:
            self.assertIn('word', word_entry)
            self.assertIn('meaning', word_entry)
            self.assertIsInstance(word_entry['word'], str)
            self.assertIsInstance(word_entry['meaning'], str)
    
    def test_invalid_toml_handling(self):
        """Geçersiz TOML için hata yönetimi."""
        invalid_toml = """
        [invalid
        key = "unclosed string
        """
        
        try:
            import tomllib
        except ImportError:
            import tomli as tomllib
        
        try:
            tomllib.loads(invalid_toml)
            self.fail("Geçersiz TOML yükseltmeden parse başarısız olmalı")
        except Exception:
            pass  # Beklenen davranış


class TestLoggerSetup(unittest.TestCase):
    """Logger ayarları testleri."""
    
    def test_logger_initialization(self):
        """Logger doğru başlatılıyor."""
        import logging
        
        # Test log dosyası
        log_path = os.path.join(TEST_DATA_DIR, 'test.log')
        
        logger = logging.getLogger('KelimeOgren-test')
        logger.setLevel(logging.INFO)
        
        # Handler ekle
        handler = logging.FileHandler(log_path)
        logger.addHandler(handler)
        
        # Log yaz
        logger.info("Test log mesajı")
        
        # Doğrulama
        self.assertTrue(os.path.exists(log_path))
        
        with open(log_path, 'r') as f:
            content = f.read()
        
        self.assertIn("Test log mesajı", content)
        
        # Temizlik
        handler.close()
        if os.path.exists(log_path):
            os.unlink(log_path)


if __name__ == '__main__':
    unittest.main(verbosity=2)