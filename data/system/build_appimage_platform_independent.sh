#!/bin/bash

# KelimeOgren v91 - Platform Bağımsız AppImage Builder
# Linux, macOS, Windows için taşınabilir uygulama paketi
# Sistem python3 kullanır, venv bağımlılığı YOK
#
# ÖZELLİKLER:
# • Platform bağımsız data directory (XDG/AppData/Library)
# • Sabit sistem python3 yolu (venv izolasyonu)
# • Bağımlılıkları --user ile kurar (root gerektirmez)
# • KELIMEOGREN_DATA_DIR environment variable desteği

APP_NAME="KelimeOgren"
APP_VERSION="91"
APP_BUILD_DATE="2026-04-12"
APP_BUILD_TYPE="PLATFORM-INDEPENDENT"
APP_EXECUTABLE="kelime_ogren-v91.py"
APP_ICON="kelimeogren-icon.png"
DESKTOP_FILE="kelimeogren.desktop"
TEMP_DIR=""

trap 'rm -rf "$TEMP_DIR"' EXIT

set -euo pipefail

if [ ! -f "$APP_EXECUTABLE" ]; then
    echo "❌ Hata: '$APP_EXECUTABLE' bulunamadı!"
    echo "   Bu script KelimeOgren ana dizininde çalıştırılmalıdır"
    exit 1
fi

if [ ! -d "data" ]; then
    echo "❌ Hata: 'data' klasörü bulunamadı!"
    exit 1
fi

echo "🚀 ${APP_NAME} v${APP_VERSION} AppImage oluşturuluyor (${APP_BUILD_TYPE})..."
echo "📅 Build tarihi: ${APP_BUILD_DATE}"
echo "📁 Ana dosya: $(pwd)/${APP_EXECUTABLE}"

TEMP_DIR=$(mktemp -d)
APPDIR="${TEMP_DIR}/${APP_NAME}.AppDir"
echo "📁 Geçici dizin: ${APPDIR}"

mkdir -p "${APPDIR}/usr/bin"
mkdir -p "${APPDIR}/usr/share/applications"
mkdir -p "${APPDIR}/usr/share/icons/hicolor/256x256/apps"

# AppImage'e SADECE system data gömülür
echo "📁 System data kopyalanıyor..."
if [ -d "data/system" ]; then
    mkdir -p "${APPDIR}/data/system"
    cp -r "data/system/." "${APPDIR}/data/system/"
    echo "✅ System data: $(find "${APPDIR}/data/system" -type f | wc -l) dosya"
else
    mkdir -p "${APPDIR}/data/system"
    echo "⚠️  data/system/ bulunamadı, boş oluşturuldu"
fi

if [ -d "data/user" ]; then
    echo "ℹ️  data/user/ AppImage'e dahil edilmiyor (kullanıcı verisi)"
fi

# Sabit sistem python3 yolu (venv'den bağımsız)
echo "🐍 Sistem Python kontrol ediliyor..."
BUILD_PYTHON=""
for _py in /usr/bin/python3 /usr/local/bin/python3 /bin/python3 \
           /usr/bin/python3.14 /usr/bin/python3.13 /usr/bin/python3.12 \
           /usr/bin/python3.11 /usr/bin/python3.10; do
    if [ -x "$_py" ]; then
        BUILD_PYTHON="$_py"
        break
    fi
done
[ -z "$BUILD_PYTHON" ] && { echo "❌ Sistem python3 bulunamadı!"; exit 1; }
echo "🐍 Build python: ${BUILD_PYTHON} ($("$BUILD_PYTHON" --version))"

# AppImage'e bağımlılıkları kur
PY_VER=$("$BUILD_PYTHON" -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
APPDIR_LIB="${APPDIR}/usr/lib/python${PY_VER}/site-packages"
mkdir -p "${APPDIR_LIB}"

echo "📦 Bağımlılıklar AppImage'e kuruluyor (Python ${PY_VER})..."
if ! "${BUILD_PYTHON}" -m pip install --target="${APPDIR_LIB}" \
    -r "$(dirname "$0")/requirements.txt" 2>/dev/null; then
    echo "❌ pip install --target başarısız!"
    exit 1
fi

echo "📁 Lib dizini oluşturuldu: ${APPDIR_LIB}"

# AppImage içindeki bağımlılıkları doğrula
echo "🔍 AppImage içindeki bağımlılıklar doğrulanıyor..."
"${BUILD_PYTHON}" -c "
import sys, importlib
sys.path.insert(0, '${APPDIR_LIB}')
pkgs = ['tenacity', 'cohere', 'requests', 'wordfreq', 'zeyrek', 'ollama']
missing = []
for p in pkgs:
    try:
        importlib.import_module(p)
        print(f'✅ {p}: AppImage e kuruldu')
    except ImportError:
        missing.append(p)
        print(f'❌ {p}: AppImage e kurulum başarısız')
if missing:
    print(f'⚠️ Eksik bağımlılıklar: {missing}')
    sys.exit(1)
else:
    print('✅ Tüm bağımlılıklar AppImage içine kuruldu!')
"

echo "📄 Uygulama dosyaları kopyalanıyor..."
cp "${APP_EXECUTABLE}" "${APPDIR}/usr/bin/"
[ -f "requirements.txt" ] && cp "requirements.txt" "${APPDIR}/usr/bin/"

# İkon oluştur
if [ ! -f "${APP_ICON}" ]; then
    if command -v magick >/dev/null 2>&1; then
        magick -size 256x256 xc:#27ae60 \
            -font DejaVu-Sans -pointsize 64 -fill white -gravity center \
            -annotate +0+0 "Kelime\nÖğren" "${APP_ICON}"
        echo "✅ İkon oluşturuldu: ${APP_ICON}"
    else
        echo "⚠️  ImageMagick yok, Python ile basit ikon oluşturuluyor..."
        "${BUILD_PYTHON}" -c "from PIL import Image; Image.new('RGB', (256,256), '#27ae60').save('${APP_ICON}')" 2>/dev/null || printf '\x89PNG\r\n\x1a\n' > "${APP_ICON}"
    fi
fi

if [ ! -f "${APP_ICON}" ]; then
    echo "❌ İkon bulunamadı: ${APP_ICON}" >&2
    exit 1
fi

cp "${APP_ICON}" "${APPDIR}/${APP_ICON}"
cp "${APP_ICON}" "${APPDIR}/usr/share/icons/hicolor/256x256/apps/${APP_ICON}"
echo "✅ İkon kopyalandı"

# Desktop entry
cat > "${APPDIR}/usr/share/applications/${DESKTOP_FILE}" << EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=Kelime Öğren v${APP_VERSION} (${APP_BUILD_TYPE})
Comment=AI destekli kelime öğrenme uygulaması (Cohere + Ollama Cloud)
Comment[tr]=AI destekli kelime öğrenme uygulaması
Exec=kelimeogren-launcher %U
Icon=kelimeogren-icon
Terminal=false
Categories=Education;Office;
Keywords=kelime;ingilizce;öğrenme;ai;cohere;ollama;
StartupNotify=true
StartupWMClass=KelimeOgren
EOF
cp "${APPDIR}/usr/share/applications/${DESKTOP_FILE}" "${APPDIR}/"

# AppRun
cat > "${APPDIR}/AppRun" << 'APPRUN_EOF'
#!/bin/bash
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export HERE
exec "${HERE}/usr/bin/kelimeogren-launcher" "$@"
APPRUN_EOF
chmod +x "${APPDIR}/AppRun"

# Platform bağımsız launcher
cat > "${APPDIR}/usr/bin/kelimeogren-launcher" << 'LAUNCHER_EOF'
#!/bin/bash
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Platform bağımsız data directory
detect_platform() {
    case "$(uname -s)" in
        Linux*)     echo "linux" ;;
        Darwin*)    echo "macos" ;;
        CYGWIN*|MINGW*|MSYS*) echo "windows" ;;
        *)          echo "unknown" ;;
    esac
}

PLATFORM=$(detect_platform)
echo "🖥️  Platform: $PLATFORM"

if [ -n "${KELIMEOGREN_DATA_DIR:-}" ]; then
    echo "📁 Harici data: $KELIMEOGREN_DATA_DIR"
    export KELIMEOGREN_DATA_DIR="$(cd "$KELIMEOGREN_DATA_DIR" && pwd)"
    DATA_DIR="$KELIMEOGREN_DATA_DIR"
else
    case "$PLATFORM" in
        linux)
            # XDG Data Home standardı
            XDG_DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
            DATA_DIR="$XDG_DATA/KelimeOgren"
            ;;
        macos)
            # macOS Application Support
            DATA_DIR="$HOME/Library/Application Support/KelimeOgren"
            ;;
        windows)
            # Windows AppData (Local)
            DATA_DIR="$LOCALAPPDATA/KelimeOgren"
            ;;
        *)
            # Fallback
            DATA_DIR="$HOME/.kelimeogren"
            ;;
    esac
    echo "📁 Varsayılan data: $DATA_DIR"
fi

CACHE_DIR="${DATA_DIR}/.cache"
LOG_DIR="${DATA_DIR}/logs"
mkdir -p "$CACHE_DIR" "$LOG_DIR"

export XDG_CACHE_HOME="$CACHE_DIR"
export TK_SILENCE_DEPRECATION=1

# Venv izolasyonu
unset VIRTUAL_ENV
unset VIRTUAL_ENV_PROMPT
unset PYTHONHOME
unset PYTHONPATH
unset PYTHONSTARTUP

export PYTHONPYCACHEPREFIX="$CACHE_DIR/python"
export PYTHONUNBUFFERED=1

# AppImage'in gerçek disk konumunu bul
if [ -n "${APPIMAGE:-}" ]; then
    APPIMAGE_REAL_DIR="$(dirname "$APPIMAGE")"
else
    APPIMAGE_REAL_DIR="$(dirname "$(dirname "$HERE")")"
fi

# User data yolu belirleme
USER_DATA_DIR="${DATA_DIR}/data/user"
if [ -d "${APPIMAGE_REAL_DIR}/data/user" ]; then
    USER_DATA_DIR="${APPIMAGE_REAL_DIR}/data/user"
    echo "📁 AppImage yanındaki user data: $USER_DATA_DIR"
else
    echo "📁 User data oluşturuluyor: $USER_DATA_DIR"
    mkdir -p "$USER_DATA_DIR"
fi
export KELIMEOGREN_DATA_DIR="$USER_DATA_DIR"

# System data'dan user data'ya eksik config'leri kopyala
APPDIR_ROOT="$(cd "$HERE/../.." && pwd)"
SYSTEM_DATA="${APPDIR_ROOT}/data/system"
if [ -d "$SYSTEM_DATA" ]; then
    for f in requirements.txt; do
        if [ -f "$SYSTEM_DATA/$f" ] && [ ! -f "$USER_DATA_DIR/$f" ]; then
            cp "$SYSTEM_DATA/$f" "$USER_DATA_DIR/" 2>/dev/null || true
        fi
    done
fi

# Sabit sistem python3 bul (venv'den bağımsız)
PYTHON_CMD=""
for _py in /usr/bin/python3 /usr/local/bin/python3 /bin/python3 \
           /usr/bin/python3.14 /usr/bin/python3.13 /usr/bin/python3.12 \
           /usr/bin/python3.11 /usr/bin/python3.10; do
    if [ -x "$_py" ]; then
        PYTHON_CMD="$_py"
        break
    fi
done

[ -z "$PYTHON_CMD" ] && {
    echo "❌ Sistem python3 bulunamadı." >&2
    case "$PLATFORM" in
        linux)
            echo "   Arch: sudo pacman -S python" >&2
            echo "   Deb:  sudo apt install python3" >&2
            echo "   Fedora: sudo dnf install python3" >&2
            ;;
        macos)
            echo "   brew install python3" >&2
            ;;
        windows)
            echo "   https://www.python.org/downloads/" >&2
            ;;
    esac
    exit 1
}

# PYTHONPATH'i AppImage içindeki lib'e ayarla
APPDIR_ROOT="$(cd "$HERE/../.." && pwd)"
PY_VER=$("${PYTHON_CMD}" -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
BUNDLED_LIB="${APPDIR_ROOT}/usr/lib/python${PY_VER}/site-packages"
BUNDLED_LIB_GENERIC="${APPDIR_ROOT}/usr/lib"

export PYTHONPATH="${BUNDLED_LIB}:${BUNDLED_LIB_GENERIC}${PYTHONPATH:+:$PYTHONPATH}"

echo "🚀 Kelime Öğren başlatılıyor..."
echo "📁 Platform : $PLATFORM"
echo "📁 Cache   : $CACHE_DIR"
echo "📁 Data    : $KELIMEOGREN_DATA_DIR"
echo "🐍 Python  : ${PYTHON_CMD}"
exec "${PYTHON_CMD}" "$HERE/kelime_ogren-v91.py" "$@"
LAUNCHER_EOF

chmod +x "${APPDIR}/usr/bin/kelimeogren-launcher"

# AppImage oluştur
echo "📦 AppImage oluşturuluyor..."
APPIMAGE_NAME="${APP_NAME}-v${APP_VERSION}-${APP_BUILD_TYPE,,}-x86_64.AppImage"
OUTPUT_PATH="$(pwd)/${APPIMAGE_NAME}"

if command -v ./appimagetool-new >/dev/null 2>&1; then
    APPIMAGETOOL="./appimagetool-new"
    echo "🔧 appimagetool (yeni) kullanılıyor..."
elif command -v appimagetool >/dev/null 2>&1; then
    APPIMAGETOOL="appimagetool"
    echo "🔧 appimagetool kullanılıyor..."
else
    echo "❌ appimagetool bulunamadı!"
    echo "   İndirin: wget https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage"
    echo "   chmod +x appimagetool-x86_64.AppImage && sudo mv appimagetool-x86_64.AppImage /usr/local/bin/appimagetool"
    exit 1
fi

ARCH="x86_64" "$APPIMAGETOOL" --no-appstream "${APPDIR}" "${OUTPUT_PATH}"
chmod +x "${OUTPUT_PATH}"

SIZE=$(du -sh "${OUTPUT_PATH}" | cut -f1)
echo ""
echo "✅ AppImage başarıyla oluşturuldu!"
echo "📍 Konum    : ${OUTPUT_PATH}"
echo "📦 Boyut    : ${SIZE}"
echo "🏷️  Versiyon : v${APP_VERSION} (${APP_BUILD_TYPE})"
echo "📅 Build    : ${APP_BUILD_DATE}"
echo ""
echo "🚀 Çalıştır: ./${APPIMAGE_NAME}"
echo ""
echo "Platform bağımsız data directory:"
echo "  Linux   : ~/.local/share/KelimeOgren/"
echo "  macOS   : ~/Library/Application Support/KelimeOgren/"
echo "  Windows : %LOCALAPPDATA%\\KelimeOgren\\"
echo ""
echo "Environment variable override:"
echo "  KELIMEOGREN_DATA_DIR=/custom/path ./${APPIMAGE_NAME}"
