#!/usr/bin/env bash
# Yayin oncesi kontrol betigi.
#
# Kullanim:
#   ./scripts/preflight_release.sh [--cert PATH] [--password-file PATH]
#
# Etiket push etmeden once yerel durumu kontrol eder. Derleme yapmaz.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

OWNER="sevinsaygi3080-tech"
REPO="KelimeOgren"

CERT="$HOME/kelimeogren-signing/ca-cert.pfx"
PASS_FILE="$HOME/kelimeogren-signing/ca-cert.pass.txt"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --cert) CERT="$2"; shift 2 ;;
    --password-file) PASS_FILE="$2"; shift 2 ;;
    --help|-h) sed -n '1,10p' "$0"; exit 0 ;;
    *) echo "HATA: Bilinmeyen argüman: $1" >&2; exit 1 ;;
  esac
done

ERRORS=0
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
else
  SECRETS="$(gh secret list --repo "${OWNER}/${REPO}" 2>/dev/null || true)"
  for name in WINDOWS_CERTIFICATE WINDOWS_CERT_PASSWORD; do
    if printf '%s\n' "$SECRETS" | grep -q "^${name}"; then
      echo "  $name mevcut"
    else
      fail "Secret $name tanımlı değil."
    fi
  done
fi

echo "== 7. CA sertifikası =="
if [[ ! -f "$CERT" ]]; then
  fail "Sertifika dosyası bulunamadı: $CERT"
elif [[ ! -f "$PASS_FILE" ]]; then
  fail "Parola dosyası bulunamadı: $PASS_FILE"
else
  if ! WINDOWS_CERTIFICATE="$(base64 -w0 "$CERT")" \
       WINDOWS_CERT_PASSWORD="$(cat "$PASS_FILE")" \
       bash "$ROOT/scripts/verify_windows_cert.sh"; then
    fail "Sertifika CA kontrolü başarısız."
  fi
fi

echo "== 8. Testler =="
TEST_LOG="$(mktemp)"
trap 'rm -f "$TEST_LOG"' EXIT
if python3 -m pytest tests/test_version_consistency.py tests/test_bump_version.py -q >"$TEST_LOG" 2>&1; then
  echo "  test_version_consistency ve test_bump_version: geçti"
else
  fail "Sürüm testleri başarısız."
  cat "$TEST_LOG" >&2
fi

echo
if [[ "$ERRORS" -eq 0 ]]; then
  echo "Ön kontrol tamamlandı. Etiket oluşturup push edebilirsiniz: git tag $TAG && git push origin $TAG"
  exit 0
else
  echo "Ön kontrolde $ERRORS hata var. Yayın yapmayın." >&2
  exit 1
fi
