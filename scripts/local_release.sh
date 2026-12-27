#!/usr/bin/env bash
# Yerel release betiği.
#
# Kullanım:
#   ./scripts/local_release.sh [--skip-build] [--skip-upload] [--dry-run] [--clean]
#
# Sürüm src/__init__.py içindeki __version__ değerinden alınır.
# Yükleme için GITHUB_TOKEN veya GH_TOKEN gerekir.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

OWNER="sevinsaygi3080-tech"
REPO="KelimeOgren"
REMOTE="git@github.com:${OWNER}/${REPO}.git"

SKIP_BUILD=0
SKIP_UPLOAD=0
DRY_RUN=0
CLEAN=0

for arg in "$@"; do
    case "$arg" in
        --skip-build) SKIP_BUILD=1 ;;
        --skip-upload) SKIP_UPLOAD=1 ;;
        --dry-run) DRY_RUN=1 ;;
        --clean) CLEAN=1 ;;
        --help|-h)
            sed -n '1,20p' "$0"
            exit 0
            ;;
        *)
            echo "HATA: Bilinmeyen argüman: $arg" >&2
            exit 1
            ;;
    esac
done

VERSION="$(sed -n 's/^__version__[[:space:]]*=[[:space:]]*"\([^"]*\)".*/\1/p' src/__init__.py)"
[[ "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || {
    echo "HATA: Geçersiz sürüm: $VERSION" >&2
    exit 1
}

TAG="v${VERSION}"
NODOT="${VERSION//./}"
APPIMAGE="KelimeOgren-v${NODOT}-platform-independent-x86_64.AppImage"
DEB="KelimeOgren-v${NODOT}-x86_64.deb"
SHA="KelimeOgren-v${NODOT}.sha256"
DEB_SHA="${DEB}.sha256"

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

if (( ! SKIP_UPLOAD )); then
    TOKEN="${GITHUB_TOKEN:-${GH_TOKEN:-}}"
    [[ -n $TOKEN ]] || {
        echo "HATA: GITHUB_TOKEN veya GH_TOKEN gerekli." >&2
        exit 1
    }
fi

if ! git ls-remote "$REMOTE" "refs/tags/${TAG}" 2>/dev/null | grep -q "refs/tags/${TAG}"; then
    echo "Etiket uzak depoya gönderiliyor..."
    git push "$REMOTE" "$TAG"
fi

if (( SKIP_BUILD )); then
    echo "Derleme atlandı."
else
    echo "=== Derleme ==="
    APPIMAGE_NAME="$APPIMAGE" ./docker_build.sh

    rm -rf staging
    mkdir -p staging/usr/bin staging/DEBIAN
    install -m 0755 "$APPIMAGE" staging/usr/bin/kelimeogren
    cat > staging/DEBIAN/control <<EOF
Package: kelimeogren
Version: ${VERSION}
Section: utils
Priority: optional
Architecture: amd64
Maintainer: Kelime Ogren Gelistirme Ekibi
Description: Kelime Ogren - AI destekli kelime ogrenme uygulamasi
EOF
    dpkg-deb --build staging "$DEB"
    rm -rf staging
fi

for f in "$APPIMAGE" "$DEB"; do
    [[ -f $f ]] || { echo "HATA: Dosya yok: $f" >&2; exit 1; }
done

echo "=== Checksum ==="
sha256sum "$APPIMAGE" > "$SHA"
sha256sum "$DEB" > "$DEB_SHA"

if (( SKIP_UPLOAD )); then
    echo "Yükleme atlandı."
    exit 0
fi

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

    old_id="$(curl -fsS "${AUTH[@]}" "${API}/releases/${RELEASE_ID}/assets" |
        python3 -c 'import json,sys; name=sys.argv[1]
for a in json.load(sys.stdin):
    if a.get("name") == name:
        print(a.get("id"))
        break' "$name" || true)"

    if [[ -n ${old_id:-} ]]; then
        curl -fsS -X DELETE "${AUTH[@]}" "${API}/assets/${old_id}" >/dev/null
    fi

    echo "Yükleniyor: $name"
    curl -fsS -X POST "${AUTH[@]}" \
        -H "Content-Type: application/octet-stream" \
        --data-binary "@${file}" \
        "${UPLOAD}/releases/${RELEASE_ID}/assets?name=${name}" >/dev/null
}

upload_asset "$APPIMAGE"
upload_asset "$SHA"
upload_asset "$DEB"
upload_asset "$DEB_SHA"

echo "Tamamlandı: https://github.com/${OWNER}/${REPO}/releases/tag/${TAG}"

if (( CLEAN )); then
    rm -f "$APPIMAGE" "$SHA" "$DEB" "$DEB_SHA"
    rm -rf staging
fi
