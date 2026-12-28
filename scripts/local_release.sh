#!/usr/bin/env bash
# Yerel release betiği.
#
# Kullanım:
#   ./scripts/local_release.sh [--skip-build] [--skip-upload] [--dry-run] [--clean] [--allow-published] [--build-rpm] [--log-file YOL]
#
# Sürüm src/__init__.py içindeki __version__ değerinden alınır.
# Yükleme için GITHUB_TOKEN veya GH_TOKEN gerekir.
# Yayınlanmış bir release'in varlıklarını değiştirmek için --allow-published gerekir.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

cleanup() {
    rm -rf "$ROOT/staging"
    if [[ -n "${RESPONSE_FILE:-}" ]]; then rm -f "$RESPONSE_FILE"; fi
    if [[ -n "${CURL_CONFIG:-}" ]]; then rm -f "$CURL_CONFIG"; fi
    if [[ -n "${RPM_TOP:-}" ]]; then rm -rf "$RPM_TOP"; fi
}
trap cleanup EXIT

OWNER="sevinsaygi3080-tech"
REPO="KelimeOgren"
REMOTE="git@github.com:${OWNER}/${REPO}.git"
API="https://api.github.com/repos/${OWNER}/${REPO}"
UPLOAD="https://uploads.github.com/repos/${OWNER}/${REPO}"

# Yükleme zaman aşımı ayarları.
# Bağlantı 30 saniyede kurulmalı. Hız 60 saniye boyunca saniyede 1 KB'ın altında kalırsa aktarım iptal edilir.
UPLOAD_CONNECT_TIMEOUT=30
UPLOAD_LOW_SPEED_LIMIT=1024
UPLOAD_LOW_SPEED_TIME=60

SKIP_BUILD=0
SKIP_UPLOAD=0
DRY_RUN=0
CLEAN=0
ALLOW_PUBLISHED=0
BUILD_RPM=0
LOG_FILE=""

while [[ $# -gt 0 ]]; do
    case "$1" in
        --skip-build) SKIP_BUILD=1; shift ;;
        --skip-upload) SKIP_UPLOAD=1; shift ;;
        --dry-run) DRY_RUN=1; shift ;;
        --clean) CLEAN=1; shift ;;
        --allow-published) ALLOW_PUBLISHED=1; shift ;;
        --build-rpm) BUILD_RPM=1; shift ;;
        --log-file)
            [[ $# -ge 2 ]] || { echo "HATA: --log-file bir yol bekliyor." >&2; exit 1; }
            LOG_FILE="$2"; shift 2 ;;
        --log-file=*)
            LOG_FILE="${1#*=}"; shift ;;
        --help|-h)
            sed -n '1,20p' "$0"
            exit 0
            ;;
        *)
            echo "HATA: Bilinmeyen argüman: $1" >&2
            exit 1
            ;;
    esac
done

if [[ -n "$LOG_FILE" ]]; then
    mkdir -p "$(dirname "$LOG_FILE")"
    exec > >(tee "$LOG_FILE") 2>&1
fi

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
RPM="KelimeOgren-v${NODOT}-x86_64.rpm"
RPM_SHA="${RPM}.sha256"

echo "Sürüm: $VERSION"
echo "Etiket: $TAG"

git rev-parse "$TAG" >/dev/null 2>&1 || {
    echo "HATA: Git etiketi yok: $TAG" >&2
    exit 1
}

TAG_COMMIT="$(git rev-parse "${TAG}^{commit}")"
HEAD_COMMIT="$(git rev-parse HEAD)"
DIRTY="$(git status --porcelain)"
if [[ -n "$DIRTY" ]]; then
    if (( DRY_RUN )); then
        echo "UYARI: Çalışma ağacı temiz değil." >&2
    else
        echo "HATA: Çalışma ağacı temiz değil." >&2
        printf '%s\n' "$DIRTY" >&2
        exit 1
    fi
fi

if [[ "$TAG_COMMIT" != "$HEAD_COMMIT" ]]; then
    if (( DRY_RUN )); then
        echo "UYARI: Etiket $TAG mevcut commit'e işaret etmiyor." >&2
    else
        echo "HATA: Etiket $TAG mevcut commit'e işaret etmiyor." >&2
        exit 1
    fi
fi

REMOTE_LS="$(git ls-remote "$REMOTE" 2>/dev/null)"
REMOTE_MAIN="$(awk '$2 == "refs/heads/main" { print $1; exit }' <<<"$REMOTE_LS")"
if [[ "$REMOTE_MAIN" != "$HEAD_COMMIT" ]]; then
    if (( DRY_RUN )); then
        echo "UYARI: Uzak main HEAD ile aynı değil." >&2
    else
        echo "HATA: Uzak main HEAD ile aynı değil. Önce main dalını gönderin." >&2
        exit 1
    fi
fi

REMOTE_TAG_COMMIT="$(awk -v tag="refs/tags/${TAG}" '
    $2 == tag "^{}" { peeled = $1 }
    $2 == tag { plain = $1 }
    END { print (peeled != "" ? peeled : plain) }
' <<<"$REMOTE_LS")"

if (( DRY_RUN )); then
    if [[ -n "$REMOTE_TAG_COMMIT" ]]; then
        if [[ "$REMOTE_TAG_COMMIT" == "$HEAD_COMMIT" ]]; then
            echo "Uzak etiket mevcut ve HEAD'e işaret ediyor."
        else
            echo "UYARI: Uzak etiket HEAD ile aynı commit'e işaret etmiyor." >&2
        fi
    else
        echo "UYARI: Uzak etiket yok." >&2
    fi
    echo "Doğrulama tamamlandı (--dry-run)."
    exit 0
fi

if [[ -n "$REMOTE_TAG_COMMIT" && "$REMOTE_TAG_COMMIT" != "$HEAD_COMMIT" ]]; then
    echo "HATA: Uzak etiket $TAG HEAD ile aynı commit'e işaret etmiyor." >&2
    exit 1
fi

for cmd in git docker dpkg-deb sha256sum curl python3 timeout flock df; do
    command -v "$cmd" >/dev/null 2>&1 || {
        echo "HATA: Gerekli komut yok: $cmd" >&2
        exit 1
    }
done

LOCK_FILE="${TMPDIR:-/tmp}/kelimeogren-release-${OWNER}-${REPO}-${TAG}.lock"
exec 9>"$LOCK_FILE"
if ! flock -n 9; then
    echo "HATA: Bu sürüm için başka bir release betiği çalışıyor: $LOCK_FILE" >&2
    exit 1
fi

if (( ! SKIP_UPLOAD )); then
    TOKEN="${GITHUB_TOKEN:-${GH_TOKEN:-}}"
    [[ -n $TOKEN ]] || {
        echo "HATA: GITHUB_TOKEN veya GH_TOKEN gerekli." >&2
        exit 1
    }
    CURL_CONFIG="$(mktemp)"
    chmod 600 "$CURL_CONFIG"
    printf 'header = "Authorization: Bearer %s"\n' "$TOKEN" > "$CURL_CONFIG"
    echo "Token yetkisi kontrol ediliyor..."
    REPO_JSON="$(curl -fsS -K "$CURL_CONFIG" "$API" 2>/dev/null)" || {
        echo "HATA: Token geçersiz veya depoya erişimi yok." >&2
        exit 1
    }
    if ! python3 -c 'import json, sys
repo = json.load(sys.stdin)
sys.exit(0 if repo.get("permissions", {}).get("push", True) else 1)' <<<"$REPO_JSON"; then
        echo "HATA: Tokenin bu depoya yazma yetkisi yok." >&2
        exit 1
    fi
fi

if [[ -z "$REMOTE_TAG_COMMIT" ]]; then
    echo "Etiket uzak depoya gönderiliyor..."
    git push "$REMOTE" "$TAG"
fi

if (( ! SKIP_BUILD )); then
    # Derlemeden önce yeterli disk alanı olduğundan emin ol.
    MIN_DISK_BYTES="${MIN_DISK_BYTES:-2147483648}"
    AVAILABLE_BYTES="$(df -B1 "$ROOT" | awk 'NR==2 { print $4 }')"
    if [[ -z "$AVAILABLE_BYTES" || "$AVAILABLE_BYTES" -lt "$MIN_DISK_BYTES" ]]; then
        echo "HATA: Yetersiz disk alanı. Gerekli: $((MIN_DISK_BYTES / 1024 / 1024)) MB, mevcut: $((AVAILABLE_BYTES / 1024 / 1024)) MB." >&2
        exit 1
    fi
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

echo "=== Paket doğrulama ==="
APPIMAGE_VERSION="$(APPIMAGE_EXTRACT_AND_RUN=1 timeout 180 "$ROOT/$APPIMAGE" --version 2>/dev/null)" || {
    echo "HATA: AppImage ekransız çalıştırılamadı veya sürüm vermedi." >&2
    exit 1
}
if [[ "$APPIMAGE_VERSION" != "$VERSION" ]]; then
    echo "HATA: AppImage sürümü uyuşmuyor: '$APPIMAGE_VERSION' != '$VERSION'" >&2
    exit 1
fi
echo "AppImage sürümü doğru: $APPIMAGE_VERSION"

DEB_PACKAGE="$(dpkg-deb --field "$DEB" Package)" || { echo "HATA: .deb okunamadı: $DEB" >&2; exit 1; }
DEB_VERSION="$(dpkg-deb --field "$DEB" Version)" || { echo "HATA: .deb okunamadı: $DEB" >&2; exit 1; }
DEB_ARCH="$(dpkg-deb --field "$DEB" Architecture)" || { echo "HATA: .deb okunamadı: $DEB" >&2; exit 1; }
if [[ "$DEB_PACKAGE" != "kelimeogren" || "$DEB_VERSION" != "$VERSION" || "$DEB_ARCH" != "amd64" ]]; then
    echo "HATA: .deb bilgileri uyuşmuyor: paket='$DEB_PACKAGE' sürüm='$DEB_VERSION' mimari='$DEB_ARCH'" >&2
    exit 1
fi
DEB_FILES="$(dpkg-deb --contents "$DEB")" || { echo "HATA: .deb içeriği okunamadı: $DEB" >&2; exit 1; }
if ! grep -q 'usr/bin/kelimeogren$' <<<"$DEB_FILES"; then
    echo "HATA: .deb içinde usr/bin/kelimeogren yok." >&2
    exit 1
fi
echo ".deb doğru: $DEB_PACKAGE $DEB_VERSION ($DEB_ARCH)"

if (( BUILD_RPM )); then
    echo "=== RPM derleme ==="
    command -v rpmbuild >/dev/null 2>&1 || { echo "HATA: rpmbuild bulunamadı." >&2; exit 1; }
    RPM_TOP="$(mktemp -d)"
    mkdir -p "$RPM_TOP"/{BUILD,RPMS,SOURCES,SPECS,SRPMS}
    mkdir -p "$RPM_TOP/BUILDROOT/usr/bin"
    install -m 0755 "$APPIMAGE" "$RPM_TOP/BUILDROOT/usr/bin/kelimeogren"
    cat > "$RPM_TOP/SPECS/kelimeogren.spec" <<EOF
Name: kelimeogren
Version: ${VERSION}
Release: 1
Summary: Kelime Ogren
License: MIT
BuildArch: x86_64

%description
Kelime Ogren - AI destekli kelime ogrenme uygulamasi

%files
/usr/bin/kelimeogren
EOF
    rpmbuild --define "_topdir $RPM_TOP" -bb "$RPM_TOP/SPECS/kelimeogren.spec"
    RPM_BUILT="$(find "$RPM_TOP/RPMS" -name '*.rpm' | head -n 1)"
    [[ -n "$RPM_BUILT" && -f "$RPM_BUILT" ]] || { echo "HATA: RPM üretilemedi." >&2; exit 1; }
    mv "$RPM_BUILT" "$ROOT/$RPM"
    rm -rf "$RPM_TOP"
    RPM_TOP=""
    echo "RPM üretildi: $RPM"
fi

echo "=== Checksum ==="
sha256sum "$APPIMAGE" > "$SHA"
sha256sum "$DEB" > "$DEB_SHA"
if (( BUILD_RPM )); then
    sha256sum "$RPM" > "$RPM_SHA"
fi

CHECKSUM_PAIRS=("$APPIMAGE:$SHA" "$DEB:$DEB_SHA")
if (( BUILD_RPM )); then
    CHECKSUM_PAIRS+=("$RPM:$RPM_SHA")
fi

echo "=== Checksum dosyaları doğrulanıyor ==="
for pair in "${CHECKSUM_PAIRS[@]}"; do
    file="${pair%%:*}"
    shafile="${pair##*:}"
    [[ -f "$shafile" ]] || { echo "HATA: Checksum dosyası yok: $shafile" >&2; exit 1; }
    if [[ "$(wc -l < "$shafile")" -ne 1 ]]; then
        echo "HATA: Checksum dosyası tek satır olmalı: $shafile" >&2
        exit 1
    fi
    if ! grep -Eq '^[0-9a-f]{64}  .+' "$shafile"; then
        echo "HATA: Checksum dosyası biçimi geçersiz: $shafile" >&2
        exit 1
    fi
    if ! sha256sum -c "$shafile" >/dev/null 2>&1; then
        echo "HATA: Checksum doğrulaması başarısız: $shafile" >&2
        exit 1
    fi
done
echo "Checksum dosyaları geçerli."

ASSETS=("$APPIMAGE" "$SHA" "$DEB" "$DEB_SHA")
if (( BUILD_RPM )); then
    ASSETS+=("$RPM" "$RPM_SHA")
fi

if (( SKIP_UPLOAD )); then
    echo "Yükleme atlandı."
    exit 0
fi

RESPONSE_FILE="$(mktemp)"

echo "=== GitHub release ==="
if ! curl -fsS -K "$CURL_CONFIG" "${API}/releases/tags/${TAG}" -o "$RESPONSE_FILE" 2>/dev/null; then
    curl -fsS -X POST -K "$CURL_CONFIG" \
        -H "Content-Type: application/json" \
        -d "{\"tag_name\":\"${TAG}\",\"name\":\"${TAG}\",\"generate_release_notes\":true,\"draft\":true}" \
        "${API}/releases" -o "$RESPONSE_FILE"
fi

RELEASE_ID="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["id"])' "$RESPONSE_FILE")"
IS_DRAFT="$(python3 -c 'import json,sys; print(1 if json.load(open(sys.argv[1])).get("draft") else 0)' "$RESPONSE_FILE")"

if [[ "$IS_DRAFT" == 0 && "$ALLOW_PUBLISHED" == 0 ]]; then
    echo "HATA: ${TAG} sürümü zaten yayınlanmış. Varlıkları değiştirmek için --allow-published kullanın." >&2
    exit 1
fi

# Deletes stale assets with the same name.
# Returns 0 when a complete asset already exists.
delete_stale_assets() {
    local name="$1" expected_size="$2" expected_hash="$3" ids id skip=0

    # GitHub release asset upload does not support resumable uploads.
    if ids="$(curl -fsS -K "$CURL_CONFIG" "${API}/releases/${RELEASE_ID}/assets" |
        python3 -c 'import json,sys
name, expected_size, expected_hash = sys.argv[1], int(sys.argv[2]), sys.argv[3]
good = False
for a in json.load(sys.stdin):
    if a.get("name") != name:
        continue
    if (a.get("state") == "uploaded" and a.get("size") == expected_size
            and a.get("digest") == "sha256:" + expected_hash):
        good = True
    else:
        print(a.get("id"))
sys.exit(0 if good else 1)' "$name" "$expected_size" "$expected_hash")"; then
        skip=1
    fi

    for id in $ids; do
        curl -fsS -X DELETE -K "$CURL_CONFIG" "${API}/releases/assets/${id}" >/dev/null 2>&1 || true
    done
    (( skip == 1 ))
}

upload_asset() {
    local file="$1" name expected_size expected_hash attempt
    name="$(basename "$file")"
    expected_size="$(python3 -c 'import os,sys; print(os.path.getsize(sys.argv[1]))' "$file")"
    expected_hash="$(sha256sum "$file" | awk '{ print $1 }')"

    echo "Yükleniyor: $name"
    for attempt in 1 2 3; do
        if delete_stale_assets "$name" "$expected_size" "$expected_hash"; then
            echo "Zaten yüklü: $name"
            return 0
        fi
        echo "Deneme $attempt/3: tam dosya yükleniyor..."
        if curl -f -S --progress-bar -X POST -K "$CURL_CONFIG" \
            --connect-timeout "$UPLOAD_CONNECT_TIMEOUT" \
            --speed-limit "$UPLOAD_LOW_SPEED_LIMIT" \
            --speed-time "$UPLOAD_LOW_SPEED_TIME" \
            -H "Content-Type: application/octet-stream" \
            --data-binary "@${file}" \
            "${UPLOAD}/releases/${RELEASE_ID}/assets?name=${name}" -o "$RESPONSE_FILE"; then
            if python3 - "$RESPONSE_FILE" "$expected_size" "$expected_hash" <<'PY'
import json, sys
path, expected_size, expected_hash = sys.argv[1], int(sys.argv[2]), sys.argv[3]
try:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
except (OSError, json.JSONDecodeError) as exc:
    print(f"HATA: yanıt okunamadı: {exc}", file=sys.stderr)
    sys.exit(1)
if data.get("state") != "uploaded":
    print(f"HATA: varlık durumu 'uploaded' değil: {data.get('state')}", file=sys.stderr)
    sys.exit(1)
if data.get("size") != expected_size:
    print(f"HATA: boyut uyuşmuyor: {data.get('size')} != {expected_size}", file=sys.stderr)
    sys.exit(1)
if data.get("digest") != "sha256:" + expected_hash:
    print(f"HATA: SHA-256 değeri uyuşmuyor: {data.get('digest')} != sha256:{expected_hash}", file=sys.stderr)
    sys.exit(1)
PY
            then
                echo
                return 0
            fi
        fi
        echo "HATA: yükleme başarısız ($attempt/3)." >&2
        if (( attempt < 3 )); then
            sleep $((attempt * 5))
        fi
    done

    echo "HATA: yükleme başarısız: $name" >&2
    return 1
}

for asset in "${ASSETS[@]}"; do
    upload_asset "$asset"
done

if [[ "$IS_DRAFT" == 1 ]]; then
    echo "=== Release yayınlanıyor ==="
    curl -fsS -X PATCH -K "$CURL_CONFIG" \
        -H "Content-Type: application/json" \
        -d '{"draft":false}' \
        "${API}/releases/${RELEASE_ID}" -o "$RESPONSE_FILE"
fi

echo "=== Release doğrulama ==="
curl -fsS -K "$CURL_CONFIG" "${API}/releases/${RELEASE_ID}" -o "$RESPONSE_FILE"
python3 - "$RESPONSE_FILE" "${ASSETS[@]}" <<'PY'
import hashlib, json, os, sys
path = sys.argv[1]
files = sys.argv[2:]
with open(path, encoding="utf-8") as f:
    data = json.load(f)
if data.get("draft"):
    print("HATA: release hâlâ taslak.", file=sys.stderr)
    sys.exit(1)
assets = {a.get("name"): a for a in data.get("assets", [])}
for file in files:
    name = os.path.basename(file)
    asset = assets.get(name)
    if asset is None:
        print(f"HATA: varlık yok: {name}", file=sys.stderr)
        sys.exit(1)
    if asset.get("state") != "uploaded":
        print(f"HATA: varlık durumu 'uploaded' değil: {name} = {asset.get('state')}", file=sys.stderr)
        sys.exit(1)
    size = os.path.getsize(file)
    if asset.get("size") != size:
        print(f"HATA: boyut uyuşmuyor: {name}: {asset.get('size')} != {size}", file=sys.stderr)
        sys.exit(1)
    digest = "sha256:" + hashlib.sha256(open(file, "rb").read()).hexdigest()
    if asset.get("digest") != digest:
        print(f"HATA: SHA-256 değeri uyuşmuyor: {name}: {asset.get('digest')} != {digest}", file=sys.stderr)
        sys.exit(1)
print(f"Release doğrulandı: taslak değil, {len(files)} varlık yüklü.")
PY

echo "=== Özet ==="
echo "Sürüm: $VERSION"
echo "Etiket: $TAG"
echo "Release: https://github.com/${OWNER}/${REPO}/releases/tag/${TAG}"
echo "Varlıklar:"
for asset in "${ASSETS[@]}"; do
    if [[ -f "$asset" ]]; then
        echo "  - $(basename "$asset")"
    fi
done

echo "Tamamlandı: https://github.com/${OWNER}/${REPO}/releases/tag/${TAG}"

if (( CLEAN )); then
    rm -f "${ASSETS[@]}"
fi
