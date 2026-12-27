#!/usr/bin/env bash
# Yerel release betiği.
#
# Kullanım:
#   ./scripts/local_release.sh [--skip-build] [--skip-upload] [--clean] [--force] [--dry-run]
#
# Sürüm src/__init__.py içindeki __version__ değerinden alınır.
# GitHub token GITHUB_TOKEN veya GH_TOKEN ortam değişkeninden alınır.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

OWNER="sevinsaygi3080-tech"
REPO="KelimeOgren"
REMOTE="git@github.com:${OWNER}/${REPO}.git"

SKIP_BUILD=0
SKIP_UPLOAD=0
CLEAN=0
FORCE=0
DRY_RUN=0

while [[ $# -gt 0 ]]; do
    case "$1" in
        --skip-build) SKIP_BUILD=1 ;;
        --skip-upload) SKIP_UPLOAD=1 ;;
        --clean) CLEAN=1 ;;
        --force) FORCE=1 ;;
        --dry-run) DRY_RUN=1 ;;
        --help|-h)
            sed -n '1,24p' "$0"
            exit 0
            ;;
        *)
            echo "HATA: Bilinmeyen argüman: $1" >&2
            exit 1
            ;;
    esac
    shift
done

VERSION="$(sed -n 's/^__version__[[:space:]]*=[[:space:]]*"\([^"]*\)".*/\1/p' src/__init__.py)"
[[ "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || {
    echo "HATA: Geçersiz sürüm: $VERSION" >&2
    exit 1
}

TAG="v${VERSION}"
VERSION_NODOT="${VERSION//./}"
APPIMAGE_NAME="KelimeOgren-v${VERSION_NODOT}-platform-independent-x86_64.AppImage"
DEB_NAME="KelimeOgren-v${VERSION_NODOT}-x86_64.deb"
SHA_NAME="KelimeOgren-v${VERSION_NODOT}.sha256"
DEB_SHA_NAME="${DEB_NAME}.sha256"

echo "Sürüm: $VERSION"
echo "Etiket: $TAG"

for cmd in git docker dpkg-deb sha256sum curl python3; do
    command -v "$cmd" >/dev/null 2>&1 || {
        echo "HATA: Gerekli komut yok: $cmd" >&2
        exit 1
    }
done

git rev-parse "$TAG" >/dev/null 2>&1 || {
    echo "HATA: Git etiketi yok: $TAG" >&2
    exit 1
}

if (( DRY_RUN )); then
    if git ls-remote "$REMOTE" "refs/tags/${TAG}" 2>/dev/null | grep -q "refs/tags/${TAG}"; then
        echo "Uzak etiket mevcut."
    else
        echo "UYARI: Uzak etiket yok." >&2
    fi
    echo "Doğrulama tamamlandı (--dry-run)."
    exit 0
fi

if ! git ls-remote "$REMOTE" "refs/tags/${TAG}" 2>/dev/null | grep -q "refs/tags/${TAG}"; then
    echo "Etiket uzak depoya gönderiliyor..."
    git push "$REMOTE" "$TAG"
fi

if (( ! SKIP_BUILD )); then
    echo "=== Derleme ==="
    if (( FORCE || ! -f "$APPIMAGE_NAME" )); then
        APPIMAGE_NAME="$APPIMAGE_NAME" ./docker_build.sh
    else
        echo "AppImage zaten var."
    fi

    if (( FORCE || ! -f "$DEB_NAME" )); then
        rm -rf staging
        mkdir -p staging/usr/bin staging/DEBIAN
        install -m 0755 "$APPIMAGE_NAME" staging/usr/bin/kelimeogren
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
        echo ".deb zaten var."
    fi
else
    echo "Derleme atlandı."
fi

for f in "$APPIMAGE_NAME" "$DEB_NAME"; do
    [[ -f $f ]] || { echo "HATA: Dosya yok: $f" >&2; exit 1; }
done

echo "=== Checksum ==="
sha256sum "$APPIMAGE_NAME" > "$SHA_NAME"
sha256sum "$DEB_NAME" > "$DEB_SHA_NAME"

if (( SKIP_UPLOAD )); then
    echo "Yükleme atlandı."
    exit 0
fi

TOKEN="${GITHUB_TOKEN:-${GH_TOKEN:-}}"
[[ -n $TOKEN ]] || {
    echo "HATA: GITHUB_TOKEN veya GH_TOKEN gerekli." >&2
    exit 1
}

API="https://api.github.com/repos/${OWNER}/${REPO}"
UPLOAD="https://uploads.github.com/repos/${OWNER}/${REPO}"
AUTH=(-H "Authorization: Bearer ${TOKEN}")

release_json="$(mktemp)"
trap 'rm -f "$release_json"' EXIT

echo "=== GitHub release ==="
if ! curl -fsS "${AUTH[@]}" "${API}/releases/tags/${TAG}" -o "$release_json" 2>/dev/null; then
    curl -fsS -X POST "${AUTH[@]}" \
        -H "Content-Type: application/json" \
        -d "{\"tag_name\":\"${TAG}\",\"name\":\"${TAG}\",\"generate_release_notes\":true}" \
        "${API}/releases" -o "$release_json"
fi

RELEASE_ID="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["id"])' "$release_json")"

upload_asset() {
    local file="$1" name old_id
    name="$(basename "$file")"
    [[ -f $file ]] || { echo "Atlanıyor (yok): $name"; return 0; }

    old_id="$(curl -fsS "${AUTH[@]}" "${API}/releases/${RELEASE_ID}/assets" 2>/dev/null |
        python3 -c 'import json,sys; name=sys.argv[1]
for a in json.load(sys.stdin):
    if a.get("name") == name:
        print(a.get("id"))
        break' "$name" || true)"

    [[ -n ${old_id:-} ]] && curl -fsS -X DELETE "${AUTH[@]}" "${API}/assets/${old_id}" >/dev/null

    echo "Yükleniyor: $name"
    curl -fsS -X POST "${AUTH[@]}" \
        -H "Content-Type: application/octet-stream" \
        --data-binary "@${file}" \
        "${UPLOAD}/releases/${RELEASE_ID}/assets?name=${name}" >/dev/null
}

upload_asset "$APPIMAGE_NAME"
upload_asset "$SHA_NAME"
upload_asset "$DEB_NAME"
upload_asset "$DEB_SHA_NAME"

echo "Tamamlandı: https://github.com/${OWNER}/${REPO}/releases/tag/${TAG}"

if (( CLEAN )); then
    rm -f "$APPIMAGE_NAME" "$SHA_NAME" "$DEB_NAME" "$DEB_SHA_NAME"
    rm -rf staging
fi
