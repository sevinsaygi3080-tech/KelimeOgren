#!/usr/bin/env bash
# Yerel etiket ve gönderim betiği.
#
# Kullanım:
#   ./scripts/local_release.sh [--dry-run] [--log-file YOL]
#
# Sürüm src/__init__.py içindeki __version__ değerinden alınır.
# Etiket oluşturulur, main dalı ve etiket uzak depoya gönderilir.
# Derleme ve yayın GitHub Actions (release.yml) tarafından yapılır.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

cleanup() {
    if [[ -n "${CURL_CONFIG:-}" ]]; then rm -f "$CURL_CONFIG"; fi
}
trap cleanup EXIT

OWNER="sevinsaygi3080-tech"
REPO="KelimeOgren"
REMOTE="git@github.com:${OWNER}/${REPO}.git"

DRY_RUN=0
LOG_FILE=""

while [[ $# -gt 0 ]]; do
    case "$1" in
        --dry-run) DRY_RUN=1; shift ;;
        --log-file)
            [[ $# -ge 2 ]] || { echo "HATA: --log-file bir yol bekliyor." >&2; exit 1; }
            LOG_FILE="$2"; shift 2 ;;
        --log-file=*)
            LOG_FILE="${1#*=}"; shift ;;
        --help|-h)
            sed -n '1,16p' "$0"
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

echo "Sürüm: $VERSION"
echo "Etiket: $TAG"

command -v git >/dev/null 2>&1 || { echo "HATA: git yok." >&2; exit 1; }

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

if git rev-parse "$TAG" >/dev/null 2>&1; then
    TAG_COMMIT="$(git rev-parse "${TAG}^{commit}")"
    if [[ "$TAG_COMMIT" != "$HEAD_COMMIT" ]]; then
        if (( DRY_RUN )); then
            echo "UYARI: Etiket $TAG mevcut commit'e işaret etmiyor." >&2
        else
            echo "HATA: Etiket $TAG mevcut commit'e işaret etmiyor." >&2
            exit 1
        fi
    fi
else
    if (( DRY_RUN )); then
        echo "Etiket $TAG oluşturulacak."
    else
        git tag "$TAG"
        echo "Etiket oluşturuldu: $TAG"
    fi
fi

if (( DRY_RUN )); then
    echo "Gönderilecek: main dalı ve etiket $TAG -> $REMOTE"
    echo "Doğrulama tamamlandı (--dry-run)."
    exit 0
fi

echo "Gönderiliyor: main dalı..."
git push "$REMOTE" HEAD:main
echo "Gönderiliyor: etiket $TAG..."
git push "$REMOTE" "$TAG"

echo "Tamamlandı. Yayın GitHub Actions tarafından oluşturulacak:"
echo "  https://github.com/${OWNER}/${REPO}/actions"
echo "  https://github.com/${OWNER}/${REPO}/releases/tag/${TAG}"
