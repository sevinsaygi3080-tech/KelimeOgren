# Kalite Olcutleri ve Yayin Takvimi

Bu belge, Kelime Ogren uygulamasinin her noktasinda uygulanacak kalite olcutlerini ve yayin takvimini tanimlar.

## 1. Genel kalite hedefleri

- Tum testler (pytest tests/) her desteklenen isletim sistemi ve Python surumunde gecer.
- Guvenlik taramalari (gitleaks, pip-audit, bandit) temiz calisir.
- Kod stili (ruff) hatalari sifirdir.
- Surum tek kaynaktan yonetilir: src/__init__.py icindeki __version__.
- README ve CI surum referanslari guncel surumle eslesir.

## 2. Nokta bazli kalite olcutleri

### 2.1 Uygulama baslangici

- `python -m src` ve `python src/main.py` hata vermeden acilir.
- `import src.main` her desteklenen Python surumunde basarilidir.
- Acilis suresi 5 saniyenin altinda olmalidir.

### 2.2 Yapay zeka saglayicilari

- Cohere, Groq, NVIDIA NIM ve Ollama Cloud istekleri zaman asimi ile korunur.
- Hatali veya eksik API anahtari durumunda kullaniciya acik mesaj gosterilir.
- Saglayici cevabi parse edilemezse uygulama cokmez; hata kaydedilir.

### 2.3 Cevrimdisi ceviri

- Model bulunamazsa ozellik sessizce devre disi kalir ve kullanici bilgilendirilir.
- Model yukleme basarisiz olursa uygulama cokmez.

### 2.4 Veri yukleme ve disa aktarma

- Anki CSV ve Quizlet TXT dosyalari dogru parse edilir.
- Bozuk dosya durumunda anlasilir hata mesaji verilir.
- Son kullanilan dosyalar listesi tutarli kalir.

### 2.5 Flashcard ve tekrar

- CEFR seviyesine gore siralama testlerle dogrulanir.
- Tekrar zamanlamasi (spaced repetition) birim testlerle kontrol edilir.

### 2.6 Cümle ve paragraf analizi

- AI destekli analiz sonuclari beklenen yapiya uyar.
- Baglamsal anlam gosterimi testlerle dogrulanir.

### 2.7 Kisisellestirme

- Offline ML istatistikleri bozuk veri durumunda guvenli sekilde atlanir.
- Model dosyasi eksikse uygulama calismaya devam eder.

### 2.8 Yedekleme

- Otomatik yedek dosyasi olusturulur ve geri yuklenebilir.
- Yedekleme hatasi uygulamayi durdurmaz.

### 2.9 Sesli okuma (TTS)

- espeak/say bulunamazsa ozellik devre disi kalir.
- TTS hatalari kullaniciya bildirilir.

### 2.10 Guncelleme sistemi

- Indirme HTTPS uzerinden yapilir.
- SHA-256 dogrulamasi zorunludur.
- Imza dogrulamasi (Ed25519) zorunludur.
- Iptal durumunda kismi ve gecici dosyalar temizlenir.
- Basarisiz guncelleme uygulamayi bozmaz.

### 2.11 Guvenlik

- Gizli anahtarlar depoya eklenmez.
- Bagimlilik guvenlik taramasi temizdir.
- Bandit baseline ihlalleri sifirdir.
- Windows ikilisi kurulumu icin istege bagli Authenticode imzalama desteklenir.
- Yayin sonrasi dogrulama, imzali exe ve kurucunun Authenticode imzasini ve zaman damgasini osslsigncode ile kontrol eder.
- Sertifika kendinden imzaliysa guvenilir CA zinciri kontrolu atlanir ve uyari yazilir; imza ve zaman damgasi yine kontrol edilir.
- Her yayin icin CycloneDX SBOM (sbom.json) uretilir.

### 2.12 Paketleme

- AppImage, .deb, Windows exe, Windows kurucusu (Inno Setup) ve macOS ikili dosyasi olusturulur.
- Duman testleri gecer.
- SHA-256 dosyalari olusturulur.
- Yayin notlari commit gecmisinden otomatik uretilir.
- SOURCE_DATE_EPOCH commit zamanindan ayarlanir (yinelenebilir derleme).
- SBOM (sbom.json) yayin varliklarina eklenir ve attestation ile dogrulanir.

### 2.13 Test ve kapsam

- Linux, Windows, macOS uzerinde testler gecer.
- Python 3.11, 3.12, 3.13 desteklenir.
- Kapsam (coverage) %70'in altina dusmez.

## 3. Yayin takvimi

### 3.1 Surum politikasi

- SemVer kullanilir: MAJOR.MINOR.PATCH.
- PATCH: hata duzeltmeleri, her zaman.
- MINOR: yeni ozellikler, aylik.
- MAJOR: kirici degisiklikler, planli.

### 3.2 Rutin takvim

- Haftalik: Pazartesi guvenlik taramasi (CI zamanli).
- Aylik: Ilk sali minor surum adayi.
- Ihtiyaca gore: PATCH surumleri.
- Her surum icin etiket (vX.Y.Z) push edilir.

### 3.3 2027 Q1 takvimi (plan)

- 2027-01-06: v1.1.0 aday surumu
- 2027-01-20: v1.1.0 yayini
- 2027-02-03: v1.1.1 patch (varsa)
- 2027-02-17: v1.2.0 aday surumu
- 2027-03-03: v1.2.0 yayini
- 2027-03-17: v1.2.1 patch (varsa)

### 3.4 Yayin oncesi kontrol listesi

- Surum numarasi guncellendi (src/__init__.py).
- README surum referanslari guncel.
- Tum testler gecti.
- Guvenlik taramalari temiz.
- Etiket main dalindan olusturuldu.
- Release workflow basarili.

## 4. Sorumluluklar

- Gelismis ozellikler ve hata duzeltmeleri gelistirici tarafindan.
- Guvenlik taramalari CI tarafindan otomatik.
- Yayin onayi proje sahibi tarafindan.
