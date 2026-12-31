#!/usr/bin/env bash
# Yayin oncesi kontrol betigi.
#
# Kullanim:
#   ./scripts/preflight_release.sh [--cert PATH] [--password-file PATH] [--max-secret-age-days N]
#
# Etiket push etmeden once yerel ve GitHub durumunu kontrol eder. Derleme yapmaz.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

OWNER="sevinsaygi3080-tech"
REPO="KelimeOgren"

CERT="$HOME/kelimeogren-signing/cert.pfx"
PASS_FILE="$HOME/kelimeogren-signing/pass.txt"
MAX_AGE=7

while [[ $# -gt 0 ]]; do
  case "$1" in
    --cert) CERT="$2"; shift 2 ;;
    --password-file) PASS_FILE="$2"; shift 2 ;;
    --max-secret-age-days) MAX_AGE="$2"; shift 2 ;;
    --help|-h) sed -n '1,16p' "$0"; exit 0 ;;
    *) echo "HATA: Bilinmeyen argüman: $1" >&2; exit 1 ;;
  esac
done

ERRORS=0
warn() { echo "UYARI: $*" >&2; }
fail() { echo "HATA: $*" >&2; ERRORS=$((ERRORS+1)); }

echo "== 1. Çalışma ağacı =="
if [[ -n "$(git status --porcelain)" ]]; then
  fail "Çalışma ağacı temiz değil. Önce commit edin veya değişiklikleri temizleyin."
  git status --short >&2
else
  echo "  temiz"
fi

echo "== 2. Sürüm =="
VERSION="$(sed -n 's/^__version__[[:space:]]*=[[:space:]]*"\([^"]*\)".*/\1/p' src/__init__.py)"
if [[ ! "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  fail "Geçersiz sürüm: $VERSION"
else
  echo "  $VERSION"
fi
TAG="v${VERSION}"

echo "== 3. README uyumu =="
if ! grep -q "v${VERSION}" README.md; then
  fail "README.md içinde v${VERSION} bulunamadı."
else
  echo "  v${VERSION} mevcut"
fi
NODOT="${VERSION//./}"
if ! grep -q "KelimeOgren-v${NODOT}-platform-independent-x86_64.AppImage" README.md; then
  fail "README.md içinde KelimeOgren-v${NODOT}-platform-independent-x86_64.AppImage bulunamadı."
fi

echo "== 4. CHANGELOG bölümü =="
if grep -qE "^## \[${VERSION}\]" CHANGELOG.md; then
  echo "  [${VERSION}] bölümü mevcut"
else
  fail "CHANGELOG.md içinde [${VERSION}] bölümü yok."
fi

echo "== 5. Etiket =="
if git rev-parse "$TAG" >/dev/null 2>&1; then
  fail "Etiket $TAG yerel depoda zaten var."
else
  echo "  $TAG henüz oluşturulmamış"
fi
if git ls-remote --tags "git@github.com:${OWNER}/${REPO}.git" "$TAG" 2>/dev/null | grep -q "$TAG"; then
  fail "Etiket $TAG uzak depoda zaten var."
fi

echo "== 6. GitHub secret'ları =="
if ! gh auth status >/dev/null 2>&1; then
  fail "gh CLI yetkili değil. Önce 'gh auth login' çalıştırın."
  echo "Kalan kontroller atlandı."
  exit 1
fi
for name in WINDOWS_CERTIFICATE WINDOWS_CERT_PASSWORD; do
  if ! gh secret list --repo "${OWNER}/${REPO}" --json name | grep -q "\"$name\""; then
    fail "Secret $name tanımlı değil."
  fi
done
CUT="$(date -u -d "${MAX_AGE} days ago" +%Y-%m-%dT%H:%M:%SZ)"
for name in WINDOWS_CERTIFICATE WINDOWS_CERT_PASSWORD; do
  UPDATED="$(gh secret list --repo "${OWNER}/${REPO}" --json name,updatedAt | python3 -c 'import json,sys; d=json.load(sys.stdin); print(next((x["updatedAt"] for x in d if x["name"]=="'"$name"'"), ""))')"
  if [[ -z "$UPDATED" ]]; then
    fail "$name için güncelleme tarihi alınamadı."
  elif [[ "$UPDATED" < "$CUT" ]]; then
    fail "$name son ${MAX_AGE} gün içinde güncellenmedi (son: $UPDATED)."
  else
    echo "  $name güncel ($UPDATED)"
  fi
done

echo "== 7. CA sertifikası =="
if [[ ! -f "$CERT" ]]; then
  fail "Sertifika dosyası bulunamadı: $CERT"
elif [[ ! -f "$PASS_FILE" ]]; then
  fail "Parola dosyası bulunamadı: $PASS_FILE"
else
  CERT_DIR="$(mktemp -d)"
  trap 'rm -rf "$CERT_DIR"' EXIT
  openssl pkcs12 -in "$CERT" -passin "file:$PASS_FILE" -clcerts -nokeys -out "$CERT_DIR/signer.pem" 2>/dev/null || fail "Sertifika parola ile açılamadı: $CERT"
  if [[ -f "$CERT_DIR/signer.pem" ]]; then
    SUBJECT="$(openssl x509 -in "$CERT_DIR/signer.pem" -noout -subject -nameopt RFC2253)"
    ISSUER="$(openssl x509 -in "$CERT_DIR/signer.pem" -noout -issuer -nameopt RFC2253)"
    if [[ "${SUBJECT#subject=}" == "${ISSUER#issuer=}" ]]; then
      fail "Sertifika kendinden imzalı ($SUBJECT). CA imzalı sertifika gerekli."
    else
      echo "  CA imzalı: $SUBJECT"
    fi
    ENDDATE="$(openssl x509 -in "$CERT_DIR/signer.pem" -noout -enddate | cut -d= -f2)"
    if ! openssl x509 -in "$CERT_DIR/signer.pem" -noout -checkend 0 >/dev/null 2>&1; then
      fail "Sertifika süresi dolmuş (bitiş: $ENDDATE)."
    else
      echo "  geçerli (bitiş: $ENDDATE)"
    fi
  fi
fi

echo "== 8. Testler =="
if python3 -m pytest tests/test_version_consistency.py -q >/tmp/preflight-tests.log 2>&1; then
  echo "  test_version_consistency: geçti"
else
  fail "test_version_consistency testleri başarısız."
  cat /tmp/preflight-tests.log >&2
fi

echo
if [[ "$ERRORS" -eq 0 ]]; then
  echo "Ön kontrol tamamlandı. Etiket oluşturup push edebilirsiniz: git tag $TAG && git push origin $TAG"
  exit 0
else
  echo "Ön kontrolde $ERRORS hata var. Yayın yapmayın." >&2
  exit 1
fi
