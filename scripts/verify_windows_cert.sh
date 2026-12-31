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
# Verilen dosyaların Authenticode imzası ve zaman damgası doğrulanır.

set -euo pipefail

if [[ -z "${WINDOWS_CERTIFICATE:-}" ]]; then
    echo "HATA: WINDOWS_CERTIFICATE tanımlı değil; CA imzası doğrulanamaz." >&2
    exit 1
fi
if [[ -z "${WINDOWS_CERT_PASSWORD:-}" ]]; then
    echo "HATA: WINDOWS_CERT_PASSWORD tanımlı değil; CA imzası doğrulanamaz." >&2
    exit 1
fi

CA_BUNDLE="${CA_BUNDLE:-/etc/ssl/certs/ca-certificates.crt}"

TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

printf '%s' "$WINDOWS_CERTIFICATE" | base64 -d > "$TMP_DIR/cert.pfx"
openssl pkcs12 -in "$TMP_DIR/cert.pfx" -passin env:WINDOWS_CERT_PASSWORD \
    -clcerts -nokeys -out "$TMP_DIR/signer.pem" 2>/dev/null

SUBJECT="$(openssl x509 -in "$TMP_DIR/signer.pem" -noout -subject -nameopt RFC2253)"
ISSUER="$(openssl x509 -in "$TMP_DIR/signer.pem" -noout -issuer -nameopt RFC2253)"

if [[ "${SUBJECT#subject=}" == "${ISSUER#issuer=}" ]]; then
    echo "HATA: Windows sertifikası kendinden imzalı ($SUBJECT); CA imzalı sertifika gerekli." >&2
    exit 1
fi
ENDDATE="$(openssl x509 -in "$TMP_DIR/signer.pem" -noout -enddate | cut -d= -f2)"
if ! openssl x509 -in "$TMP_DIR/signer.pem" -noout -checkend 0 >/dev/null 2>&1; then
    echo "HATA: Sertifika süresi dolmuş (bitiş: $ENDDATE)." >&2
    exit 1
fi
echo "Sertifika CA imzalı: $SUBJECT / $ISSUER"
echo "  geçerli (bitiş: $ENDDATE)"

for file in "$@"; do
    if [[ ! -f "$file" ]]; then
        echo "HATA: Dosya bulunamadı: $file" >&2
        exit 1
    fi
    OUT="$(osslsigncode verify -CAfile "$CA_BUNDLE" -TSA-CAfile "$CA_BUNDLE" -in "$file" 2>&1)" || {
        echo "$OUT" >&2
        echo "HATA: Authenticode imzası geçersiz: $file" >&2
        exit 1
    }
    if ! printf '%s\n' "$OUT" | grep -q "Timestamp time:"; then
        echo "$OUT" >&2
        echo "HATA: Authenticode zaman damgası yok: $file" >&2
        exit 1
    fi
    echo "Authenticode imzası doğrulandı: $file"
done
