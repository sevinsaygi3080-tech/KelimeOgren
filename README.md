# Kelime Öğren - AI Destekli Kelime Öğrenme Uygulaması

[![Python: 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)

## 📖 Hakkında

Kelime Öğren, Türkçe konuşanlar için İngilizce kelime öğrenimini kolaylaştıran bir Tkinter tabanlı uygulamasıdır. **Cohere**, **Groq**, **NVIDIA NIM** ve **Ollama Cloud** API'leri kullanarak AI destekli cümle analizi sunar.

## ✨ Özellikler

- 🤖 AI destekli kelime analizi (Cohere + Groq + NVIDIA NIM + Ollama Cloud)
- 📊 Görsel kelime kartları (Flashcards)
- 🧠 CEFR seviyesine göre kelime sıralaması
- 🗣️ Zeyrek morfolojik analiz entegrasyonu
- 📝 Cümle analizi ve çeviri
- 📚 Paragraf bağlam analizi: kelimelerin sözlük anlamı yerine cümledeki bağlamsal Türkçe anlamı parantez içinde gösterilir
- 🔄 Otomatik yedekleme sistemi
- 🗂️ Anki CSV ve Quizlet TXT dosyalarından kelime yükleme (dışa aktarım dahil)
- 🔊 Sesli okuma (espeak Linux / say macOS)
- 🎯 ML kişiselleştirme (offline, öğrenme istatistiklerinden)
- 🌐 Çoklu dil etiketi (WordEntry.language, örn. "İngilizce→Türkçe")
- 🔀 Çevrimdışı OPUS-MT çeviri (CTranslate2 + SentencePiece; `KELIMEOGREN_OFFLINE_MODEL` ile model dizini ayarlanır)
- 📁 Son kullanılan dosyalar listesi (✕ ile kaldırma)

## 🖥️ Arayüz ve Klavye Kısayolları

Ana pencerenin üstünde dört menü vardır:

- **Dosya**: Kelimeler dosyası seç (F1), son dosya, debug, çıkış
- **Öğrenme**: Öğrenmeye başla (F2), tekrar testi (F5), istatistik, hızlı analiz, sesli okuma, ML kişiselleştirme, paragraf bağlam, analiz geçmişi
- **Araçlar**: Bakım modu, dev mod, yerel sözlük oluştur, AI özellikleri, çevrimdışı çeviri, güncelle, yedek al, yedekten geri yükle
- **Ayarlar**: API key ayarla, sağlayıcı değiştir

Ana sayfada ayrıca büyük bir **🚀 Öğrenmeye Başla** düğmesi ve son dosyalar listesi bulunur.

### Klavye Kısayolları

| Kısayol | İşlev |
|---------|-------|
| `F1` | Kelimeler dosyası seç |
| `F2` | Öğrenmeye başla |
| `F3` | Cümle analizi |
| `F5` | Tekrar testi |
| `Ctrl+S` | Mevcut oturumu kaydet |

## 🚀 Hızlı Başlangıç

### Gerekli Araçlar

```bash
# Python 3.11+ (önerilir 3.13)
# pip ve venv

# Sanal ortam oluştur
python3 -m venv .venv
source .venv/bin/activate  # Linux/Mac
# .venv\Scripts\activate  # Windows
```

### Kurulum

```bash
# Bağımlılıkları kur
pip install -e .[dev]

# Veya requirements.txt kullan
pip install -r requirements.txt

# Lock dosyası Python 3.11+ için çözülmüştür (filelock 4.7.0).
```

### Lock dosyalarını yenileme

Her lock dosyası, **o Python sürümüyle** çözülür. Örnek (3.12 için):

```bash
# Uygulama kilidi
python3.12 -m venv /tmp/lockvenv
/tmp/lockvenv/bin/pip install -e .
/tmp/lockvenv/bin/pip freeze --exclude-editable --exclude pip,wheel > requirements.lock

# Geliştirme kilidi (dev)
/tmp/lockvenv/bin/pip install -e ".[dev]"
/tmp/lockvenv/bin/pip freeze --exclude-editable --exclude pip,wheel > requirements-dev.lock
rm -rf /tmp/lockvenv
```

Tek bir kilidi kullanın: `requirements.lock` / `requirements-dev.lock` (Python 3.11 ile çözülmüş, 3.12 ve 3.13'te kurulumu doğrulanmış).

### Çalıştırma

```bash
# Paket olarak
python -m src

# Kurulu komut (pip install -e . sonrası)
kelimeogren

# Veya doğrudan
python src/main.py

# AppImage kullan
./KelimeOgren-v1021-platform-independent-x86_64.AppImage
```

## 🔑 API Anahtarları

### AI Sağlayıcılar

| Sağlayıcı | Model | Kayıt |
|-----------|-------|-------|
| **Cohere** | `command-a-03-2025` | https://dashboard.cohere.com/api-keys |
| **Groq** | `llama-3.1-8b-instant` (varsayılan) | https://console.groq.com/keys |
| **NVIDIA NIM** | `meta/llama-3.1-8b-instruct` (varsayılan) | https://build.nvidia.com/ |
| **Ollama Cloud** | Cloud model adresi | https://ollama.com/settings |

NVIDIA NIM, OpenAI uyumlu `https://integrate.api.nvidia.com/v1` endpoint'i üzerinden kullanılır.

### Anahtar Eklemek

1. Uygulamayı açın
2. **API Key Ayarla** butonuna tıklayın
3. Anahtarları girin → **💾 Kaydet**

## 🐳 Docker ile Çalıştırma

```bash
# Tek komut: Docker imajı oluştur, test et, AppImage üret
./docker_build.sh
```

### Docker Gereksinimleri

- Docker 24.0+ (BuildKit etkin)
- Python 3.13 (Docker `python:3.13-slim` tabanlı)
- Yeterli RAM: 4GB+

## 📦 AppImage Oluşturma

```bash
# Docker ile (temiz, tutarlı ortam)
./docker_build.sh

# Sonuç (dosya adı etiketten gelir; ör. v1.0.21)
KelimeOgren-v1021-platform-independent-x86_64.AppImage  (≈194 MB)
```

### Otomatik Sürüm

Sürüm numarasını güncellemek için:

```bash
python scripts/bump_version.py 1.0.6
```

Bu komut `src/__init__.py` ve `README.md` içindeki sürümü birlikte günceller.

`v*` biçiminde bir etiket push edildiğinde GitHub Actions testleri çalıştırır,
AppImage ve SHA-256 dosyasını oluşturur ve GitHub release'e yükler:

```bash
git tag v1.0.21
git push origin v1.0.21
```

Dosya adları etiketteki sürümden üretilir: `v1.0.21` etiketi
`KelimeOgren-v1021-platform-independent-x86_64.AppImage` ve
`KelimeOgren-v1021.sha256` dosyalarını oluşturur.

### AppImage İndirme ve Doğrulama

v1.0.21 sürümünün dosyaları GitHub release sayfasındadır:

- `KelimeOgren-v1021-platform-independent-x86_64.AppImage`
- `KelimeOgren-v1021.sha256`

SHA-256 dosyasını ve AppImage'ı aynı klasöre indirin. Ardından özeti doğrulayın:

```bash
chmod +x KelimeOgren-v1021-platform-independent-x86_64.AppImage
sha256sum -c KelimeOgren-v1021.sha256
```

Beklenen SHA-256 değeri release sayfasındaki `KelimeOgren-v1021.sha256` dosyasında bulunur.

Güncelleme, HTTPS üzerinden indirilir ve SHA-256 ile doğrulanır.

### Diğer platformlar (v1.0.21)

Aynı sürüm için aşağıdaki varlıklar da yayınlanır:

- Windows kurucusu: `KelimeOgren-v1021-setup.exe` (Inno Setup, Program Files kurulumu)
- Windows çalıştırılabilir: `kelimeogren.exe`
- macOS çalıştırılabilir: `kelimeogren` (tek dosya, çalıştırılabilir bit ayarlı)
- Debian paketi: `KelimeOgren-v1021-x86_64.deb`

SHA-256 dosyaları: `kelimeogren.exe.sha256`, `kelimeogren.sha256`, `KelimeOgren-v1021-x86_64.deb.sha256`.
Her varlık Ed25519 imzası (`.sig`) ve GitHub Attestations ile doğrulanabilir.

### Yayın Kanıtı Doğrulama (GitHub Attestations)

Release dosyaları GitHub Actions içinde imzalı yayın kanıtı (provenance) ile doğrulanabilir. [GitHub CLI](https://cli.github.com/) kurun ve dosyayı doğrulayın (AppImage örneği):

```bash
gh attestation verify KelimeOgren-v1021-platform-independent-x86_64.AppImage \
  --repo sevinsaygi3080-tech/KelimeOgren
```

Başarılı doğrulama `✓ Verification succeeded` yazar. `.deb` paketi için aynı komutu dosya adını değiştirerek çalıştırın.

### AppImage Çalıştırma

```bash
# Doğrudan (GUI için X11 forwarding veya xvfb gerekir)
xvfb-run -a ./KelimeOgren-v1021-platform-independent-x86_64.AppImage

# Ya da normal X11 ortamında
./KelimeOgren-v1021-platform-independent-x86_64.AppImage
```

## 🔀 Çevrimdışı Çeviri Modeli

Çevrimdışı çeviri, `ooeoeo/opus-mt-tc-big-en-tr-ct2-float16` modelini kullanır. Model bir kez indirilir ve internet olmadan çalışır.

```bash
# Çeviri paketleri requirements.txt kurulumuyla gelir; modeli indirmek için:
pip install huggingface_hub

# Model dosyalarını indir (yaklaşık 472 MB)
hf download ooeoeo/opus-mt-tc-big-en-tr-ct2-float16 \
  --local-dir ~/.kelimeogren-offline-models/opus-en-tr-ct2

# Model dizinini ayarla
export KELIMEOGREN_OFFLINE_MODEL="$HOME/.kelimeogren-offline-models/opus-en-tr-ct2"
```

Model dizininde şu dosyalar bulunmalıdır: `model.bin`, `config.json`, `shared_vocabulary.json`, `source.spm`, `target.spm`.

`KELIMEOGREN_OFFLINE_MODEL` değişkenini kalıcı yapmak için satırı `~/.bashrc` dosyasına ekleyin. Çeviri testi model klasörü veya gerekli paketler yoksa atlanır.

## 🧪 Test Çalıştırma

```bash
# Tüm testleri çalıştır
pytest tests/ -v

# Kapsam raporu
pytest tests/ --cov=src --cov-report=html
```

## 📁 Proje Yapısı

```
.
├── src/                    # Modern kaynak kod düzeni
│   ├── __init__.py
│   ├── __main__.py         # Entry point
│   ├── main.py             # Ana uygulama
│   ├── ai_format_engine.py # AI format dönüşümü
│   ├── config.py           # Konfigürasyon
│   └── ...
├── tests/                   # Test paketi (Tüm testler)
├── data/                    # Veri dosyaları
│   ├── system/             # Sistem ayarları
│   └── user/               # Kullanıcı verileri
├── pyproject.toml          # Python projesi yapılandırması
├── requirements.txt        # Bağımlılıklar
├── docker_build.sh         # Tek komut Docker build
└── README.md               # Bu dosya
```

## 📏 Kalite ve Yayın

Kalite ölçütleri ve yayın takvimi: `docs/KALITE_VE_RELEASE.md`.

## 🤝 Katkı Sağlama

1. Fork edin
2. Feature branch oluşturun (`git checkout -b feature/yeni-ozellik`)
3. Değişikliklerinizi yapın
4. Testlerinizi çalıştırın (`pytest tests/`)
5. Pull request açın

## 🙏 Teşekkür

- [Cohere](https://cohere.com) - AI dil modelleri
- [Groq](https://groq.com) - Hızlı AI inference
- [Ollama](https://ollama.com) - Cloud API
- [Zeyrek](https://github.com/andreas-treiber/zeyrek) - Türkçe morfolojik analiz
- [AppImage](https://appimage.org) - Platform bağımsız paketleme
# CodeRabbit test
