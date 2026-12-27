#!/usr/bin/env bash
# Yerel release betiği: AppImage ve .deb üretir, checksum dosyaları oluşturur,
# GitHub release'ini bulur veya oluşturur ve varlıkları yükler.
#
# Kullanım:
#   ./scripts/local_release.sh [SÜRÜM] [--skip-build] [--skip-upload] [--clean] [--smoke] [--force]
#
# SÜRÜM verilmezse src/__init__.py içindeki __version__ kullanılır.
# GitHub token GITHUB_TOKEN veya GH_TOKEN ortam değişkeninden alınır.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

OWNER="sevinsaygi3080-tech"
REPO="KelimeOgren"
REMOTE="git@github.com:${OWNER}/${REPO}.git"

VERSION=""
SKIP_BUILD=0
SKIP_UPLOAD=0
CLEAN=0
SMOKE=0
FORCE=0

while [[ $# -gt 0 ]]; do
    case "$1" in
        --skip-build) SKIP_BUILD=1 ;;
        --skip-upload) SKIP_UPLOAD=1 ;;
        --clean) CLEAN=1 ;;
        --smoke) SMOKE=1 ;;
        --force) FORCE=1 ;;
        --help|-h)
            sed -n '1,40p' "$0"
            exit 0
            ;;
        *)
            if [[ -z "$VERSION" ]]; then
                VERSION="$1"
            else
                echo "HATA: Beklenmeyen argüman: $1" >&2
                exit 1
            fi
            ;;
    esac
    shift
done

if [[ -z "$VERSION" ]]; then
    VERSION="$(sed -n 's/^__version__[[:space:]]*=[[:space:]]*"\([^"]*\)".*/\1/p' src/__init__.py)"
fi

if [[ ! "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    echo "HATA: Geçersiz sürüm: ${VERSION}" >&2
    exit 1
fi

SOURCE_VERSION="$(sed -n 's/^__version__[[:space:]]*=[[:space:]]*"\([^"]*\)".*/\1/p' src/__init__.py)"
if [[ "$VERSION" != "$SOURCE_VERSION" ]]; then
    echo "HATA: İstenen sürüm ($VERSION) ile src/__init__.py ($SOURCE_VERSION) uyuşmuyor." >&2
    exit 1
fi

TAG="v${VERSION}"
VERSION_NODOT="${VERSION//./}"
APPIMAGE_NAME="KelimeOgren-v${VERSION_NODOT}-platform-independent-x86_64.AppImage"
DEB_NAME="KelimeOgren-v${VERSION_NODOT}-x86_64.deb"
SHA_NAME="KelimeOgren-v${VERSION_NODOT}.sha256"
DEB_SHA_NAME="${DEB_NAME}.sha256"

echo "Sürüm: ${VERSION}"
echo "Etiket: ${TAG}"
echo "AppImage: ${APPIMAGE_NAME}"
echo "Deb: ${DEB_NAME}"

for cmd in git docker dpkg-deb sha256sum curl python3; do
    if ! command -v "$cmd" >/dev/null 2>&1; then
        echo "HATA: Gerekli komut bulunamadı: $cmd" >&2
        exit 1
    fi
done

if ! git rev-parse "$TAG" >/dev/null 2>&1; then
    echo "HATA: Git etiketi bulunamadı: $TAG" >&2
    echo "Önce etiketi oluşturun: git tag $TAG" >&2
    exit 1
fi

if ! git ls-remote "$REMOTE" "refs/tags/${TAG}" 2>/dev/null | grep -q "refs/tags/${TAG}"; then
    echo "Etiket uzak depoda yok; SSH ile gönderiliyor..."
    git push "$REMOTE" "$TAG"
fi

build_appimage() {
    if [[ "$FORCE" -eq 1 || ! -f "$APPIMAGE_NAME" ]]; then
        APPIMAGE_NAME="$APPIMAGE_NAME" ./docker_build.sh
    else
        echo "AppImage zaten var, atlanıyor (yeniden derlemek için --force)."
    fi
}

build_deb() {
    if [[ "$FORCE" -eq 1 || ! -f "$DEB_NAME" ]]; then
        rm -rf staging
        mkdir -p staging/usr/bin staging/DEBIAN
        cp "$APPIMAGE_NAME" "staging/usr/bin/kelimeogren"
        chmod 755 "staging/usr/bin/kelimeogren"
        cat > staging/DEBIAN/control <<EOF
Package: kelimeogren
Version: ${VERSION}
Section: utils
Priority: optional
Architecture: amd64
Maintainer: Kelime Ogren Gelistirme Ekibi
Description: Kelime Ogren - AI destekli kelime ogrenme uygulamasi
EOF
        dpkg-deb --build staging "$DEB_NAME"
    else
        echo ".deb zaten var, atlanıyor (yeniden derlemek için --force)."
    fi
}

if [[ "$SKIP_BUILD" -eq 0 ]]; then
    echo "=== Derleme başlıyor ==="
    build_appimage
    build_deb
else
    echo "Derleme atlandı (--skip-build)."
fi

MISSING=0
for f in "$APPIMAGE_NAME" "$DEB_NAME"; do
    if [[ ! -f "$f" ]]; then
        echo "UYARI: Dosya bulunamadı: $f" >&2
        MISSING=1
    fi
done

if [[ "$SKIP_BUILD" -eq 0 && "$MISSING" -eq 1 ]]; then
    echo "HATA: Derleme sonrası gerekli dosya bulunamadı." >&2
    exit 1
fi

if [[ "$MISSING" -eq 0 ]]; then
    echo "=== Checksum dosyaları oluşturuluyor ==="
    sha256sum "$APPIMAGE_NAME" > "$SHA_NAME"
    sha256sum "$DEB_NAME" > "$DEB_SHA_NAME"
else
    echo "Checksum atlandı (eksik dosya var)."
fi

if [[ "$SMOKE" -eq 1 ]]; then
    echo "=== AppImage duman testi ==="
    docker run --rm -e APPIMAGE_NAME="$APPIMAGE_NAME" -v "$PWD:/work:ro" kelimeogren-build:py313 bash -lc '
        set -euo pipefail
        cp "/work/'"$APPIMAGE_NAME"'" /tmp/app.AppImage
        chmod +x /tmp/app.AppImage
        cd /tmp
        Xvfb :99 -screen 0 1280x1024x24 -nolisten tcp >/tmp/xvfb.log 2>&1 &
        XVFB_PID=$!
        trap "kill $XVFB_PID 2>/dev/null || true" EXIT
        export DISPLAY=:99
        set +e
        timeout 45s ./app.AppImage --appimage-extract-and-run >/tmp/app.log 2>&1
        code=$?
        set -e
        if [ "$code" -eq 124 ] || [ "$code" -eq 0 ]; then
            echo "Duman testi geçti (çıkış kodu: $code)."
            exit 0
        fi
        echo "HATA: AppImage erken kapandı (çıkış kodu: $code)." >&2
        tail -n 100 /tmp/app.log >&2 || true
        exit "$code"
    '
fi

if [[ "$SKIP_UPLOAD" -eq 1 ]]; then
    echo "Yükleme atlandı (--skip-upload)."
    exit 0
fi

TOKEN="${GITHUB_TOKEN:-${GH_TOKEN:-}}"
if [[ -z "$TOKEN" ]]; then
    echo "HATA: GITHUB_TOKEN veya GH_TOKEN ortam değişkeni gerekli." >&2
    echo "Örnek: GITHUB_TOKEN=ghp_... ./scripts/local_release.sh" >&2
    exit 1
fi

API="https://api.github.com/repos/${OWNER}/${REPO}"
UPLOAD="https://uploads.github.com/repos/${OWNER}/${REPO}"

echo "=== GitHub release kontrol ediliyor ==="
if curl -fsS -H "Authorization: Bearer ${TOKEN}" "${API}/releases/tags/${TAG}" -o /tmp/kelimeogren-release.json >/dev/null 2>&1; then
    echo "Release mevcut: ${TAG}"
else
    echo "Release oluşturuluyor: ${TAG}"
    curl -fsS -X POST \
        -H "Authorization: Bearer ${TOKEN}" \
        -H "Content-Type: application/json" \
        -d "{\"tag_name\":\"${TAG}\",\"name\":\"${TAG}\",\"generate_release_notes\":true}" \
        "${API}/releases" -o /tmp/kelimeogren-release.json
fi

RELEASE_ID="$(python3 -c 'import json,sys; print(json.load(open("/tmp/kelimeogren-release.json"))["id"])')"

upload_asset() {
    local file="$1"
    local name
    name="$(basename "$file")"

    # Aynı adlı eski varlığı sil (tekrar yüklenebilmesi için).
    local old_id
    old_id="$(curl -fsS -H "Authorization: Bearer ${TOKEN}" "${API}/releases/${RELEASE_ID}/assets" | python3 -c '
import json,sys
name=sys.argv[1]
for a in json.load(sys.stdin):
    if a.get("name")==name:
        print(a.get("id"))
        break
' "$name")"
    if [[ -n "$old_id" ]]; then
        curl -fsS -X DELETE -H "Authorization: Bearer ${TOKEN}" "${API}/assets/${old_id}" >/dev/null
    fi

    echo "Yükleniyor: ${name}"
    curl -fsS -X POST \
        -H "Authorization: Bearer ${TOKEN}" \
        -H "Content-Type: application/octet-stream" \
        --data-binary "@${file}" \
        "${UPLOAD}/releases/${RELEASE_ID}/assets?name=${name}" >/dev/null
}

upload_asset "$APPIMAGE_NAME"
upload_asset "$SHA_NAME"
upload_asset "$DEB_NAME"
upload_asset "$DEB_SHA_NAME"

echo "=== Release tamamlandı ==="
echo "https://github.com/${OWNER}/${REPO}/releases/tag/${TAG}"

if [[ "$CLEAN" -eq 1 ]]; then
    echo "=== Yerel varlıklar temizleniyor ==="
    rm -f "$APPIMAGE_NAME" "$SHA_NAME" "$DEB_NAME" "$DEB_SHA_NAME"
    rm -rf staging
fi
