# Değişiklik Günlüğü

Bu dosya, her sürümde kullanıcıların gördüğü önemli değişiklikleri listeler.

## [1.0.20] - 2026-12-31

### Yenilikler

- Yayın akışına varlık yükleme retry/backoff eklendi (macOS ve Windows). Her varlık için tek retry, 20 sn bekleme.
- Yayın notları artık `CHANGELOG.md` içindeki sürüm bölümüden alınır; bölüm yoksa hata verir (git log yedeği yalnızca `ALLOW_GITLOG_NOTES=true` ile açıkken).
- Windows CA imzalı sertifika ön kontrolü ve sıkı doğrulama eklendi; kendinden imzalı sertifika yayını durdurur.
- Yayın öncesi kontrol betiği (`scripts/preflight_release.sh`) eklendi.

### Düzeltmeler

- Windows ve macOS varlık yükleme adımları kısmi hataları yönetecek şekilde güncellendi.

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
