# Kelime Öğrenme v101 Kod Kalitesi Düzeltme Raporu

> **Rapor Tarihi**: 05.05.2026  
> **Analiz Edilen Dosyalar**: `kelime_ogren-v101.py`, `prompts_v99.py`, `sentence_analysis_config.py`  
> **Öncelik**: Kritik sorunların tespiti ve düzeltilmesi

---

## 🚨 KRİTİK SORUNLAR (Hemen Düzeltmeli)

### 1. **tomli ve tomli_w Bağımlılık Eksikliği**
**Konum**: `requirements.txt` / `kelime_ogren-v101.py:761-777`  
**Sorun**: `tomli` ve `tomli_w` kütüphaneleri import ediliyor ama `requirements.txt`'te sadece `toml` var. Python < 3.11'de `tomllib` standart kütüphanesi yok.

**Risk**: Python < 3.11 kullanan sistemlerde uygulama başlamaz.

**Çözüm**:
```toml
# requirements.txt'e ekle:
tomli>=2.0; python_version < "3.11"
tomli-w>=1.0
```

**Kod Düzeltmesi**:
```python
# kelime_ogren-v101.py:761-777
try:
    import tomllib
except ImportError:
    import tomli as tomllib
```

---

### 2. **Yanlış Exception Sınıfı (_read_unique_id_from_toml)**
**Konum**: `kelime_ogren-v101.py:856`  
**Sorun**: `tomli.TOMLDecodeError` yakalanıyor ama kod içinde `tomllib` alias olarak tanımlanmış. `tomli` yüklenmediğinde bu satır `NameError` fırlatırır.

**Risk**: Hata sessizce yutulur, debugging zorlaşır.

**Çözüm**:
```python
# ÖNCE (hatalı):
except (tomli.TOMLDecodeError, OSError, KeyError, TypeError) as e:

# SONRA (doğru):
except (tomllib.TOMLDecodeError, OSError, KeyError, TypeError) as e:
```

---

### 3. **Modül Import Anında os.makedirs PermissionError**
**Konum**: `kelime_ogren-v101.py:301-314`  
**Sorun**: `DATA_DIR`, `USER_DIR` ve alt klasörler oluşturulurken `PermissionError` ile uygulama çöküyor.

**Risk**: Kullanıcı dizin izin hatasında uygulama hiçbir mesaj vermeden sonlanır.

**Çözüm**:
```python
def initialize_app_dirs() -> None:
    """Uygulama dizinlerini güvenli şekilde oluştur"""
    for path in [DATA_DIR, USER_DIR, 
                 os.path.join(USER_DIR, 'logs'),
                 os.path.join(USER_DIR, 'backups')]:
        try:
            os.makedirs(path, exist_ok=True)
        except PermissionError as e:
            print(f'[HATA] Klasör oluşturulamadı: {path}\n{e}')
            sys.exit(1)

if __name__ == '__main__':
    initialize_app_dirs()
    app = MainApp()
    app.run()
```

---

### 4. **sentence_analysis_config.py Encoding Sorunu**
**Konum**: `sentence_analysis_config.py` (tüm dosya)  
**Sorun**: Dosya Windows-1252/Latin-5 encoding ile kaydedilmiş, UTF-8 olarak okunmaya çalışılıyor.

**Risk**: Türkçe karakterlerde bozulma, uygulama hataları.

**Çözüm**:
```bash
# Terminal ile dönüştürme:
iconv -f WINDOWS-1252 -t UTF-8 sentence_analysis_config.py > fixed.py
mv fixed.py sentence_analysis_config.py

# Doğrulama:
python3 -c "open('sentence_analysis_config.py', encoding='utf-8').read(); print('OK')"
```

---

### 5. **save_config - Geçersiz indent Parametresi**
**Konum**: `sentence_analysis_config.py:155`  
**Sorun**: `toml.dump(self.config, f, indent=2)` çağrılıyor. `toml` kütüphanesi `indent` parametresi kabul etmez.

**Risk**: Konfigürasyon kaydedilemez, TypeError fırlatırır.

**Çözüm**:
```python
# ÖNCE (hatalı):
toml.dump(self.config, f, indent=2)

# SONRA (doğru):
toml.dump(self.config, f)

# Alternatif (önerilen):
with open(self.config_file, 'wb') as f:
    tomli_w.dump(self.config, f)
```

---

## ⚠️ ÖNEMLİ SORUNLAR (Kısa Sürede Düzeltmeli)

### 1. **hashlib Çift Import**
**Konum**: `kelime_ogren-v101.py:201` ve `829`  
**Sorun**: Modül seviyesinde `import hashlib` var, `_get_stats_file_path` fonksiyonu içinde tekrar import ediliyor.

**Risk**: Gereksiz import, PEP 8 aykırısı.

**Çözüm**:
```python
# Satır 829 içindeki şu satırı silin:
import hashlib  # <- KALDIR

# Satır 201'deki modül-seviyesi import yeterli:
import hashlib  # <- BU KALSIN
```

---

### 2. **İç İçe Closure - Nonlocal Riski**
**Konum**: `kelime_ogren-v101.py:10674-10706`  
**Sorun**: `perform_analysis` içinde `result` ve `error_msg` değişkenleri tanımlanıyor, `_finish` closure'ı bunları okuyor.

**Risk**: Threading ile birlikte kullanımda öngörülemeyen davranışlara yol açabilir.

**Çözüm**:
```python
def perform_analysis():
    state = {'result': None, 'error': None}

    def _finish():
        try:
            if loading.winfo_exists(): loading.destroy()
        except tk.TclError: pass
        if state['error']:
            messagebox.showerror('Hata', state['error'])
            return
        try:
            EnhancedTableViewer(..., sentence=state['result'], ...)
        except Exception as e:
            messagebox.showerror('Hata', str(e))

    try:
        state['result'] = self.data_loader.ai_assistant\
            .generate_enhanced_sentence_analysis(sentence)
        if state['result'] is None:
            state['error'] = 'AI yanıt vermedi.'
    except Exception as e:
        state['error'] = str(e)
    finally:
        self.root.after(0, _finish)
```

---

### 3. **print() ile logger Karışımı**
**Konum**: `kelime_ogren-v101.py:728-757` ve diğer noktalar  
**Sorun**: Kütüphane yükleme mesajları `print()` ile yazılıyor, diğer yerlerde `logger.info()` kullanılıyor.

**Risk**: Production ortamında log yönetimi zorlaşır.

**Çözüm**:
```python
# ÖNCE:
print('✅ Cohere kütüphanesi yüklendi')
print('⚠️ Groq kütüphanesi yüklenemedi.')

# SONRA:
logger.info('Cohere kütüphanesi yüklendi')
logger.warning('Groq kütüphanesi yüklenemedi; pip install groq')
```

---

### 4. **prompts_v99.py - Şablonda Placeholder Kullanımı**
**Konum**: `prompts_v99.py:228-240`  
**Sorun**: System prompt'ta "placeholder kullanma" kuralı var, ama `build_core_meaning_prompt` şablonu placeholder'larla dolu.

**Risk**: AI'ın aynı placeholder'ları çıktıda bırakmasına yol açabilir.

**Çözüm**:
```python
# ÖNCE (şablonlu):
Kullanıldığı Bağlamlar:
· [Örnek İngilizce cümle 1 — {word} doğal bağlamda]
· [Örnek İngilizce cümle 2]

# SONRA (direktif):
Kullanıldığı Bağlamlar (3 farklı bağlamda, doğal İngilizce cümle yaz):

1. [Word] doğal bağlamda [explanation].
2. [Word] [context] içinde [usage].
3. [Word] için [specific_application].
```

---

### 5. **Dosya Adında Sürüm Numarası**
**Konum**: `kelime_ogren-v101.py`, `prompts_v99.py`  
**Sorun**: Versiyon bilgisi dosya adına gömülmüş.

**Risk**: Import yollarını kırar, git geçmişini zorlaştırır.

**Çözüm**:
```python
# Dosyaları yeniden adlandırın:
# kelime_ogren-v101.py  →  kelime_ogren.py
# prompts_v99.py        →  prompts.py

# kelime_ogren.py içinde:
__version__ = '1.0.1'

# import satırını güncelleyin:
from prompts import (SYSTEM_PROMPT, build_analysis_prompt, ...)
```

---

### 6. **WordEntry dataclass - Optional[str] = '' Tutarsızlığı**
**Konum**: `kelime_ogren-v101.py:788-792`  
**Sorun**: `Optional[str] = ''` kullanılmış. `Optional`, değerin `None` olabileceğini belirtir ama default boş string verir.

**Risk**: Tip semantiği ile çelişiyor, statik analiz araçlarında hata.

**Çözüm**:
```python
# ÖNCE (tutarsız):
turkish_sentence: Optional[str] = ''
hint: Optional[str] = ''

# SONRA (boş string default, None gelemez):
turkish_sentence: str = ''
hint: str = ''
```

---

### 7. **Dosya Adından Hash için MD5 Kullanımı**
**Konum**: `kelime_ogren-v101.py:831`  
**Sorun**: İstatistik dosyası adı oluşturmak için `hashlib.md5` kullanılıyor.

**Risk**: MD5 kriptografik açıdan zayıf, modern kodlarda güvenlik dışı amaçlarla bile daha güvenli alternatifler tercih edilmeli.

**Çözüm**:
```python
# ÖNCE:
file_hash = hashlib.md5(file_name.encode('utf-8')).hexdigest()[:8]

# SONRA:
file_hash = hashlib.blake2b(
    file_name.encode('utf-8'), digest_size=4
).hexdigest()
```

---

### 8. **requirements.txt - Üst Sınır Eksikliği**
**Konum**: `requirements.txt`  
**Sorun**: Sadece `cohere>=5.0.0` gibi alt sınır tanımlanmış.

**Risk**: Kütüphane yeni major versiyonla kırıcı değişiklik yaptığında uygulama aniden bozulabilir.

**Çözüm**:
```toml
# Önceki:
cohere>=5.0.0
requests>=2.31.0

# Sonrası:
cohere>=5.0.0,<6.0.0
requests>=2.31.0,<3.0.0
tenacity>=8.2.0,<10.0.0
toml>=0.10.2,<1.0.0
wordfreq>=3.0.0,<4.0.0
ollama>=0.1.0,<1.0.0
spacy>=3.8.0,<4.0.0
```

---

### 9. **Sık Kullanılan Regex'ler Compile Edilmiyor**
**Konum**: `sentence_analysis_config.py`  
**Sorun**: `grammar_patterns`, `sentence_extraction` gibi regex'ler raw string olarak saklanıyor.

**Risk**: Her kullanımda `re.compile()` maliyeti tekrar ödeniyor.

**Çözüm**:
```python
import re
from functools import cached_property

class SentenceAnalysisConfig:
    @cached_property
    def compiled_grammar_patterns(self) -> dict:
        raw = self.get_grammar_patterns()
        return {k: re.compile(v) for k, v in raw.items()}
```

---

### 10. **180+ Satır Değişiklik Günlüğü Kaynak Dosyada**
**Konum**: `kelime_ogren-v101.py:1-186`  
**Sorun**: Versiyon notları ve düzeltme listeleri kaynak koda gömülmüş.

**Risk**: Dosyayı gereksiz büyütüyor, git geçişini zorlaştırır.

**Çözüm**:
```python
"""
kelime_ogren — Cohere ve Ollama Cloud tabanlı İngilizce kelime öğrenme uygulaması.
Bağımlılıklar: bkz. requirements.txt
Değişiklik geçmişi: bkz. CHANGELOG.md
"""

# Değişiklik notlarını ayrı dosyaya taşı:
# CHANGELOG.md'de detaylı bilgi bulunur.
```

---

## 🔧 ÖNERİLEN İYİŞTİRMELER

### 1. **Modüler Yapı İyileştirmesi**
```python
# Örnek: Sabit kelime listesini dışarı taşı
# data/system/tr_function_words.txt
_TR_FUNCTION_WORDS = frozenset({
    've', 'veya', 'ama', 'fakat', 'ancak', 'lakin',
    'hatta', 'bilakis', 'gelin', 'gerekir', 'lazım',
    # ... daha fazlası
})
```

### 2. **Error Handling Standardizasyonu**
```python
# Tüm hata yakalama bloklarında standart format
try:
    # risky operation
except SpecificException as e:
    logger.error(f"Operation failed: {operation_name} - {e}")
    # graceful fallback
except Exception as e:
    logger.critical(f"Unexpected error: {operation_name} - {e}")
    raise
```

### 3. **Test Kapsamı Genişletme**
```python
# Unit testler için örnek
def test_sentence_analysis_persistence():
    """Cümle analizi kaydetme/silme testi"""
    # Test senaryoları
    # 1. Normal kaydetme
    # 2. Aynı anda kaydetme (thread safety)
    # 3. Bozuk veri ile kaydetme
    # 4. Silme işlemi
    pass
```

---

## 📊 DÜZELTME ÖNCELİK SIRASI

### 🔴 Acil (Bug Fix)
1. **tomli/tomllib import sorunu** - Uygulama başlaması
2. **Exception sınıfı düzeltmesi** - Sessiz hatalar
3. **PermissionError handling** - Uygulama çökmesi
4. **Encoding sorunu** - Karakter bozulması

### 🟡 Yüksek (Stability)
1. **Closure nonlocal riski** - Threading sorunları
2. **print/logger karışımı** - Log yönetimi
3. **Placeholder kullanımı** - AI çıktı sorunları
4. **Regex optimizasyonu** - Performans

### 🟡 Orta (Code Quality)
1. **Hash algoritması** - Güvenlik
2. **Dosya adlandırma** - Versiyon yönetimi
3. **Dataclass tutarsızlığı** - Tip güvenliği
4. **requirements.txt limits** - Bağımlılık yönetimi

### 🟢 Düşük (Enhancement)
1. **Değişiklik günlüğü** - Kod organizasyonu
2. **Sabit kelime dışa aktarımı** - Modülerlik
3. **Test kapsamı** - Kalite güvencesi

---

## 🎯 HEDEF

Bu rapordaki düzeltmeler uygulandığında:

- ✅ **Stabilitenin artması**: Çökme ve sessiz hatalar önlenmiş olacak
- ✅ **Bakılabilirliğin iyileşmesi**: Kod daha temiz ve anlaşılır olacak  
- ✅ **Performansın artması**: Optimizasyonlar ve caching ile verimlilik
- ✅ **Test edilebilirliğin artması**: Daha güvenli kod değişiklikleri

---

## 📄 Rapor Özeti

**Toplam Tespit Edilen Sorun**: 10  
**Kritik**: 4 (Acil düzeltme)  
**Önemli**: 6 (Kısa sürede)  

**En Riskli Alan**: Exception handling ve dosya sistemi operasyonları  
**En Kolay Düzeltme**: requirements.txt ve import düzeltmeleri

**Öneri**: Kritik sorunlar önce düzeltildiğinde v101 stabil hale gelebilir.
