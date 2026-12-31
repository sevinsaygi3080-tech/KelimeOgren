#!/usr/bin/env bash
# Windows Authenticode sertifika ve imza doğrulama yardımcısı.
#
# Ortam değişkenleri:
#   WINDOWS_CERTIFICATE     base64 kodlu .pfx
#   WINDOWS_CERT_PASSWORD   .pfx parolası
#   CA_BUNDLE               CA paketi (varsayılan: /etc/ssl/certs/ca-certificates.crt)
#
# Kullanım:
#   scripts/verify_windows_cert.sh [DOSYA...]
# Sertifika (CA imzası, süre) ve verilen dosyaların Authenticode imzası/zaman damgası doğrulanır.

set -euo pipefail

fail() { echo "HATA: $*" >&2; exit 1; }

[[ -n "${WINDOWS_CERTIFICATE:-}" ]] || fail "WINDOWS_CERTIFICATE tanımlı değil; CA imzası doğrulanamaz."
[[ -n "${WINDOWS_CERT_PASSWORD:-}" ]] || fail "WINDOWS_CERT_PASSWORD tanımlı değil; CA imzası doğrulanamaz."

CA_BUNDLE="${CA_BUNDLE:-/etc/ssl/certs/ca-certificates.crt}"

TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

printf '%s' "$WINDOWS_CERTIFICATE" | base64 -d > "$TMP_DIR/cert.pfx" \
    || fail "WINDOWS_CERTIFICATE geçerli base64 değil."
openssl pkcs12 -in "$TMP_DIR/cert.pfx" -passin env:WINDOWS_CERT_PASSWORD \
    -nokeys -out "$TMP_DIR/all.pem" 2>/dev/null \
    || fail "Sertifika açılamadı; WINDOWS_CERTIFICATE veya WINDOWS_CERT_PASSWORD hatalı."

# Bazı .pfx biçimlerinde -clcerts boş çıktı üretir; ilk sertifikayı seç.
awk 'BEGIN{c=0} /-----BEGIN CERTIFICATE-----/{c++} c==1{print} /-----END CERTIFICATE-----/{if(c==1) exit}' \
    "$TMP_DIR/all.pem" > "$TMP_DIR/signer.pem"
[[ -s "$TMP_DIR/signer.pem" ]] || fail "Sertifika bulunamadı; .pfx dosyası geçersiz olabilir."

SUBJECT="$(openssl x509 -in "$TMP_DIR/signer.pem" -noout -subject -nameopt RFC2253)"
ISSUER="$(openssl x509 -in "$TMP_DIR/signer.pem" -noout -issuer -nameopt RFC2253)"
[[ "${SUBJECT#subject=}" != "${ISSUER#issuer=}" ]] \
    || fail "Windows sertifikası kendinden imzalı ($SUBJECT); CA imzalı sertifika gerekli."
ENDDATE="$(openssl x509 -in "$TMP_DIR/signer.pem" -noout -enddate | cut -d= -f2)"
openssl x509 -in "$TMP_DIR/signer.pem" -noout -checkend 0 >/dev/null \
    || fail "Sertifika süresi dolmuş (bitiş: $ENDDATE)."
echo "Sertifika CA imzalı: $SUBJECT / $ISSUER"
echo "  geçerli (bitiş: $ENDDATE)"

for file in "$@"; do
    [[ -f "$file" ]] || fail "Dosya bulunamadı: $file"
    OUT="$(osslsigncode verify -CAfile "$CA_BUNDLE" -TSA-CAfile "$CA_BUNDLE" -in "$file" 2>&1)" || {
        echo "$OUT" >&2
        fail "Authenticode imzası geçersiz: $file"
    }
    if ! printf '%s\n' "$OUT" | grep -q "Timestamp time:"; then
        echo "$OUT" >&2
        fail "Authenticode zaman damgası yok: $file"
    fi
    echo "Authenticode imzası doğrulandı: $file"
done
