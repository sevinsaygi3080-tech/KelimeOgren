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
docker build -t "${IMAGE_NAME}" - << 'DOCKERFILE'
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
        git wget ca-certificates file \
        tk8.6 xvfb xauth \
    && rm -rf /var/lib/apt/lists/*

# Test + build icin tum paketler (konteyner geneli).
# Not: `docker build -` ile context olmadigi icin COPY kullanilamiyor,
# paketler burada acikca listeleniyor (requirements.txt ile ayni).
RUN pip install --no-cache-dir \
        tenacity>=8.2.0 \
        groq>=0.11.0 \
        openai>=1.0.0 \
        cohere>=5.0.0 \
        requests>=2.31.0 \
        toml>=0.10.2 \
        tomli-w>=1.0 \
        zeyrek>=0.1.0 \
        wordfreq>=3.0.0 \
        ollama>=0.1.0 \
        spacy>=3.8.0 \
        ctranslate2>=4.0.0 \
        sentencepiece>=0.2.0 \
        nltk>=3.9.0 \
        pytest>=8.0.0 \
        pytest-cov>=5.0.0

# spaCy modeli (spacy 3.8.x ile uyumlu sürüm)
RUN pip install --no-cache-dir \
    https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl

# nltk tokenizer veri (opsiyonel; indirilemezse build devam eder)
# chmod: konteyner kullanıcısı bu dosyaları okuyabilsin (nltk 0600 oluşturuyor)
RUN mkdir -p /usr/local/nltk_data \
    && (python3 -m nltk.downloader -d /usr/local/nltk_data punkt || true) \
    && chmod -R a+rX /usr/local/nltk_data

# appimagetool
RUN wget -q -O /usr/local/bin/appimagetool \
    https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage \
    && chmod +x /usr/local/bin/appimagetool

WORKDIR /app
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
# (pytest/pytest-cov calisma zamaninda gerekli degil)
grep -vE '^(#|pytest)' /app/requirements.txt > /tmp/runtime-requirements.txt
pip install --no-cache-dir --target="${APPDIR}/usr/lib/site-packages" \
    -r /tmp/runtime-requirements.txt
pip install --no-cache-dir --target="${APPDIR}/usr/lib/site-packages" \
    https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl

# nltk veri (download klasorune ekle)
if [ -d /usr/local/nltk_data ]; then
    cp -r /usr/local/nltk_data "${APPDIR}/usr/share/"
elif [ -d /usr/local/lib/python3.13/site-packages/nltk_data ]; then
    cp -r /usr/local/lib/python3.13/site-packages/nltk_data "${APPDIR}/usr/share/"
fi

# AppRun: CRITICAL - site-packages ve src dizinlerini PYTHONPATH'e ekle
# nltk veri klasörünü de NLTK_DATA ortam degiskenine ekle
cat > "${APPDIR}/AppRun" << 'EOF'
#!/bin/bash
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Paketlenmis bagimliliklar + kaynak kod
export PYTHONPATH="${HERE}/usr/lib/site-packages:${HERE}/src${PYTHONPATH:+:${PYTHONPATH}}"

# nltk verileri (wordfreq gerektirir)
if [ -d "${HERE}/usr/share/nltk_data" ]; then
    export NLTK_DATA="${HERE}/usr/share/nltk_data"
fi

# Kullanici veri dizinleri (AppImage salt-okunur mount alanina yazmasin diye)
export KELIMEOGREN_DATA_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/KelimeOgren/data/user"
mkdir -p "${KELIMEOGREN_DATA_DIR}" "${KELIMEOGREN_DATA_DIR}/logs"
export XDG_CACHE_HOME="${XDG_CACHE_HOME:-$HOME/.cache}/KelimeOgren"

exec python3 "${HERE}/usr/bin/kelime_ogren-v101.py" "$@"
EOF
chmod +x "${APPDIR}/AppRun"

# Masaustu launcher'i (AppRun ile ayni ortam)
cat > "${APPDIR}/usr/bin/kelimeogren-launcher" << 'EOF'
#!/bin/bash
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_ROOT="$(cd "${HERE}/../.." && pwd)"
export PYTHONPATH="${APP_ROOT}/usr/lib/site-packages:${APP_ROOT}/src${PYTHONPATH:+:${PYTHONPATH}}"

# nltk verileri
if [ -d "${APP_ROOT}/usr/share/nltk_data" ]; then
    export NLTK_DATA="${APP_ROOT}/usr/share/nltk_data"
fi

export KELIMEOGREN_DATA_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/KelimeOgren/data/user"
mkdir -p "${KELIMEOGREN_DATA_DIR}" "${KELIMEOGREN_DATA_DIR}/logs"
export XDG_CACHE_HOME="${XDG_CACHE_HOME:-$HOME/.cache}/KelimeOgren"
exec python3 "${HERE}/kelime_ogren-v101.py" "$@"
EOF
chmod +x "${APPDIR}/usr/bin/kelimeogren-launcher"

# Izinleri duzelt: nltk zip'leri 0600 geliyor, AppImage'i baska kullanici
# calistirinca "Permission denied" olmamasi icin herkese okunur yap.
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
