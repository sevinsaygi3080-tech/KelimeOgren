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

TAG_COMMIT="$(git rev-parse "${TAG}^{commit}")"
HEAD_COMMIT="$(git rev-parse HEAD)"
if [[ "$TAG_COMMIT" != "$HEAD_COMMIT" ]]; then
    if (( DRY_RUN )); then
        echo "UYARI: Etiket $TAG mevcut commit'e işaret etmiyor." >&2
    else
        echo "HATA: Etiket $TAG mevcut commit'e işaret etmiyor." >&2
        exit 1
    fi
fi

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
RESPONSE_FILE="$(mktemp)"
trap 'rm -f "$RESPONSE_FILE"' EXIT

echo "=== GitHub release ==="
if ! curl -fsS "${AUTH[@]}" "${API}/releases/tags/${TAG}" -o "$RESPONSE_FILE" 2>/dev/null; then
    curl -fsS -X POST "${AUTH[@]}" \
        -H "Content-Type: application/json" \
        -d "{\"tag_name\":\"${TAG}\",\"name\":\"${TAG}\",\"generate_release_notes\":true}" \
        "${API}/releases" -o "$RESPONSE_FILE"
fi

RELEASE_ID="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["id"])' "$RESPONSE_FILE")"

upload_asset() {
    local file="$1" name expected_size ids
    name="$(basename "$file")"
    expected_size="$(python3 -c 'import os,sys; print(os.path.getsize(sys.argv[1]))' "$file")"

    # GitHub release asset upload does not support resumable uploads.
    # A good existing asset is kept. Stale assets with the same name are deleted.
    ids="$(curl -fsS "${AUTH[@]}" "${API}/releases/${RELEASE_ID}/assets" |
        python3 -c 'import json,sys
name, expected = sys.argv[1], int(sys.argv[2])
good = False
for a in json.load(sys.stdin):
    if a.get("name") != name:
        continue
    if a.get("state") == "uploaded" and a.get("size") == expected:
        good = True
    else:
        print(a.get("id"))
if good:
    print("GOOD")' "$name" "$expected_size")"

    if grep -qx 'GOOD' <<<"$ids"; then
        echo "Zaten yüklü, atlanıyor: $name"
        return 0
    fi

    while IFS= read -r id; do
        [[ -n $id && $id != GOOD ]] || continue
        curl -fsS -X DELETE "${AUTH[@]}" "${API}/releases/assets/${id}" >/dev/null 2>&1 || true
    done <<<"$ids"

    echo "Yükleniyor: $name"
    local attempt
    for attempt in 1 2 3; do
        echo "Deneme $attempt/3: tam dosya yükleniyor..."
        if curl -f -S --progress-bar -X POST "${AUTH[@]}" \
            -H "Content-Type: application/octet-stream" \
            --data-binary "@${file}" \
            "${UPLOAD}/releases/${RELEASE_ID}/assets?name=${name}" -o "$RESPONSE_FILE"; then
            if python3 - "$RESPONSE_FILE" "$expected_size" <<'PY'
import json, sys
path, expected = sys.argv[1], int(sys.argv[2])
try:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
except (OSError, json.JSONDecodeError) as exc:
    print(f"HATA: yanıt okunamadı: {exc}", file=sys.stderr)
    sys.exit(1)
if data.get("state") != "uploaded":
    print(f"HATA: varlık durumu 'uploaded' değil: {data.get('state')}", file=sys.stderr)
    sys.exit(1)
if data.get("size") != expected:
    print(f"HATA: boyut uyuşmuyor: {data.get('size')} != {expected}", file=sys.stderr)
    sys.exit(1)
PY
            then
                echo
                return 0
            fi
        fi
        echo "HATA: yükleme başarısız, tam dosya yeniden denenecek ($attempt/3)..." >&2
        # A failed attempt may leave a stale asset with the same name.
        curl -fsS "${AUTH[@]}" "${API}/releases/${RELEASE_ID}/assets" 2>/dev/null |
            python3 -c 'import json,sys
name, expected = sys.argv[1], int(sys.argv[2])
for a in json.load(sys.stdin):
    if a.get("name") == name and not (a.get("state") == "uploaded" and a.get("size") == expected):
        print(a.get("id"))' "$name" "$expected_size" |
            while IFS= read -r id; do
                [[ -n $id ]] || continue
                curl -fsS -X DELETE "${AUTH[@]}" "${API}/releases/assets/${id}" >/dev/null 2>&1 || true
            done
        sleep $((attempt * 5))
    done

    echo "HATA: yükleme başarısız: $name" >&2
    return 1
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
