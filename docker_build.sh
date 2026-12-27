#!/bin/bash
# Docker icinde test + AppImage build script'i
# Testleri calistirir, bagimliliklari AppDir'e kurar, AppImage uretir ve yerel diske yazar.
#
# Kullanim: ./docker_build.sh
# Dosya adi icin en yakin git etiketi kullanilir; APPIMAGE_NAME ile degistirilebilir.

set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUTPUT_DIR="${APP_DIR}"
if [ -z "${APPIMAGE_NAME:-}" ]; then
    TAG="$(git -C "${APP_DIR}" describe --tags --abbrev=0 2>/dev/null || echo v0)"
    VERSION="${TAG#v}"
    VERSION="${VERSION//./}"
    APPIMAGE_NAME="KelimeOgren-v${VERSION}-platform-independent-x86_64.AppImage"
fi
IMAGE_NAME="kelimeogren-build:py313"

echo "=========================================="
echo "  Kelime Ogren - Docker AppImage Build   "
echo "=========================================="
echo "  Proje : ${APP_DIR}"
echo "  Cikti : ${OUTPUT_DIR}/${APPIMAGE_NAME}"
echo ""

# ---------------------------------------------------------------------------
# 1. Docker imajini olustur
#    python:3.13-slim kullanıyoruz: host'taki Python 3.13 ile ayni ABI.
#    Boylece derlenmis wheel'ler (numpy, pydantic-core, spacy/blis...) AppImage
#    icinde sorunsuz import edilebiliyor.
# ---------------------------------------------------------------------------
echo "[1/3] Docker imaji olusturuluyor..."
docker build -t "${IMAGE_NAME}" -f - "${APP_DIR}" << 'DOCKERFILE'
# Digest sabitlenmistir: ayni imaj her derlemede kullanilir.
# Guncellemek icin: docker buildx imagetools inspect python:3.13-slim
FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
        git wget ca-certificates file \
        tk8.6 xvfb xauth \
    && rm -rf /var/lib/apt/lists/*

# Proje dosyalari ve bagimliliklar (tek liste: requirements.txt)
WORKDIR /app
COPY pyproject.toml requirements.txt README.md ./
COPY src ./src
RUN pip install --no-cache-dir -e ".[dev]"

# appimagetool
RUN wget -q -O /usr/local/bin/appimagetool \
    https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage \
    && chmod +x /usr/local/bin/appimagetool
DOCKERFILE

echo "OK: Docker imaji hazir"
echo ""

# ---------------------------------------------------------------------------
# 2. Konteyner icinde testleri calistir + AppDir olustur + AppImage paketle
# ---------------------------------------------------------------------------
echo "[2/3] Testler ve AppImage olusturma (konteyner icinde)..."

docker run --rm -i \
    --user "$(id -u):$(id -g)" \
    -e HOME=/tmp \
    -e APPIMAGE_NAME="${APPIMAGE_NAME}" \
    -v "${OUTPUT_DIR}:/app:rw" \
    "${IMAGE_NAME}" \
    /bin/bash << 'INNER_SCRIPT'
set -euo pipefail

echo "--- Testler calistiriliyor ---"
cd /app
export PYTHONPATH="/app:/app/src${PYTHONPATH:+:${PYTHONPATH}}"
# Tk tabanlı UI testleri icin sanal ekran.
# Not: xvfb-run seklinde zarf kullanmak yerine Xvfb dogrudan kapatilir;
# boylece 'wait' sinyal yarismalarinda konteyner takilmasini onleyebiliriz.
Xvfb :99 -screen 0 1280x1024x24 -nolisten tcp >/tmp/xvfb.log 2>&1 &
XVFB_PID=$!
trap 'if [ -n "${XVFB_PID:-}" ]; then kill "$XVFB_PID" 2>/dev/null || true; fi' EXIT
export DISPLAY=:99
python3 -m pytest tests/ -v --tb=short
echo "OK: Testler basarili"

echo "--- AppDir olusturuluyor ---"
APPDIR="/tmp/KelimeOgren.AppDir"
APP_NAME="${APPIMAGE_NAME:?APPIMAGE_NAME gerekli}"
rm -rf "${APPDIR}"
mkdir -p "${APPDIR}/usr/bin" \
         "${APPDIR}/usr/lib/site-packages" \
         "${APPDIR}/usr/share/applications" \
         "${APPDIR}/usr/share/icons/hicolor/256x256/apps" \
         "${APPDIR}/data/system" \
         "${APPDIR}/src"

# Uygulama dosyalari
cp -f /app/kelime_ogren-v101.py "${APPDIR}/usr/bin/"
cp -r /app/src/. "${APPDIR}/src/"
cp -f /app/kelimeogren.desktop "${APPDIR}/usr/share/applications/"
cp -f /app/kelimeogren.desktop "${APPDIR}/kelimeogren.desktop"
if [ -f /app/kelimeogren-icon.png ]; then
    cp -f /app/kelimeogren-icon.png "${APPDIR}/kelimeogren-icon.png"
    cp -f /app/kelimeogren-icon.png "${APPDIR}/usr/share/icons/hicolor/256x256/apps/kelimeogren-icon.png"
fi
if [ -d /app/data/system ]; then
    cp -r /app/data/system/. "${APPDIR}/data/system/"
fi

# Calisma zamanı bagimliliklari: surumden bagimsiz tek dizine kur.
pip install --no-cache-dir --target="${APPDIR}/usr/lib/site-packages" \
    -r /app/requirements.txt

# AppRun
cat > "${APPDIR}/AppRun" << 'EOF'
#!/bin/bash
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Paketlenmis bagimliliklar
export PYTHONPATH="${HERE}/usr/lib/site-packages${PYTHONPATH:+:${PYTHONPATH}}"

# Kullanici veri dizinleri (AppImage salt-okunur mount alanina yazmasin diye)
export KELIMEOGREN_DATA_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/KelimeOgren/data/user"
mkdir -p "${KELIMEOGREN_DATA_DIR}" "${KELIMEOGREN_DATA_DIR}/logs"
export XDG_CACHE_HOME="${XDG_CACHE_HOME:-$HOME/.cache}/KelimeOgren"

exec python3 "${HERE}/usr/bin/kelime_ogren-v101.py" "$@"
EOF
chmod +x "${APPDIR}/AppRun"

# Masaustu launcher'i: ortami tek yerde tutmak icin AppRun'i cagirir
cat > "${APPDIR}/usr/bin/kelimeogren-launcher" << 'EOF'
#!/bin/bash
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec "${HERE}/../../AppRun" "$@"
EOF
chmod +x "${APPDIR}/usr/bin/kelimeogren-launcher"

# Izinleri duzelt: AppImage'i baska kullanici calistirinca izin hatasi olmamasi icin
# herkese okunur yap.
chmod -R a+rX "${APPDIR}"

echo "--- AppImage paketleniyor ---"
# Konteynerde FUSE yok: appimagetool'un kendi AppImage runtime'ini
# --appimage-extract-and-run ile aciyoruz.
appimagetool --appimage-extract-and-run "${APPDIR}" "/app/${APP_NAME}"
echo "OK: AppImage olusturuldu"
INNER_SCRIPT

# ---------------------------------------------------------------------------
# 3. Dogrula
# ---------------------------------------------------------------------------
echo ""
echo "[3/3] Dogrulama..."
if [ -f "${OUTPUT_DIR}/${APPIMAGE_NAME}" ]; then
    chmod +x "${OUTPUT_DIR}/${APPIMAGE_NAME}"
    echo ""
    echo "=========================================="
    echo "  BASARI: AppImage hazir                "
    echo "=========================================="
    ls -lh "${OUTPUT_DIR}/${APPIMAGE_NAME}"
    echo ""
    echo "Calistirmak icin:"
    echo "  ${OUTPUT_DIR}/${APPIMAGE_NAME}"
else
    echo "HATA: AppImage olusturulamadi: ${OUTPUT_DIR}/${APPIMAGE_NAME}" >&2
    exit 1
fi
