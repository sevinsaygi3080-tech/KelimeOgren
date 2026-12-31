# Değişiklik Günlüğü

Bu dosya, her sürümde kullanıcıların gördüğü önemli değişiklikleri listeler.

## [1.0.20] - 2026-12-31

### Düzeltmeler

- Windows uygulaması ve kurucusu artık CA imzalı sertifika ile imzalanıyor. Yayın doğrulaması sertifikayı sistem güvenilir köklerine göre kontrol eder.

## [1.0.19] - 2026-12-31

### Yenilikler

- Ana sayfada büyük bir **🚀 Öğrenmeye Başla** düğmesi eklendi.
- Üstte yeni menü çubuğu var: **Dosya**, **Öğrenme**, **Araçlar**, **Ayarlar**. Ana sayfadaki hızlı erişim düğmeleri bu menülere taşındı.
- Klavye kısayolları: `F1` dosya seç, `F2` öğrenmeye başla, `F3` cümle analizi, `F5` tekrar testi, `Ctrl+S` oturumu kaydet.
- `README.md` içine menüleri ve kısayolları anlatan yeni bir bölüm eklendi.

### Düzeltmeler

- Menü komutları artık her zaman etkin. Dosya yoksa uygulama kısa bir uyarı gösterir.
- "Paragraf Bağlam" komutundaki yanlış `F3` etiketi kaldırıldı.

### Yayın

- Windows, macOS ve Linux varlıkları yayınlandı. Her varlık Ed25519 imzası, SHA-256 özeti ve GitHub Attestations ile doğrulanabilir.
