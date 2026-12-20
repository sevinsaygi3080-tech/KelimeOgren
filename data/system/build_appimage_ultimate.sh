#!/bin/bash

# PDF Chat v2.9 - AppImage Builder Script (ULTIMATE VERSION)
# Linux için taşınabilir uygulama paketi oluşturur
# Platform bağımsız - sistem python3 kullanır, venv bağımlılığı YOK
#
# VERSİYON DEĞİŞİKLİKLERİ:
# v2.9.0 - İlk Ultimate sürümü
#   • 3 katmanlı venv izolasyonu
#   • Sabit sistem python3 yolu
#   • FONTCONFIG_FILE kaldırıldı
#   • pip install --user desteği
#
# DEĞİŞİKLİKLER:
# [1] Build: Sabit sistem yolundan python3 seçiliyor (/usr/bin/python3 öncelikli)
# [2] Launcher: FONTCONFIG_FILE kaldırıldı (font engine çöküşünü önler)
# [3] Launcher: 3 katmanlı venv izolasyonu (sabit yol + unset VIRTUAL_ENV/PYTHONHOME/PYTHONPATH)
# [4] Launcher: pip install --user (root yetkisi gerektirmez)

APP_NAME="PDF-Chat"
APP_VERSION="3.0.0"
APP_BUILD_DATE="2026-04-28"
APP_BUILD_TYPE="ULTIMATE"
APP_EXECUTABLE="pdf_chat_app.py"
APP_ICON="pdf-chat-icon.png"
DESKTOP_FILE="pdf-chat.desktop"
TEMP_DIR=""                          # boş başlat

# Trap for cleanup - TEMP_DIR tanımlandıktan sonra
trap 'rm -rf "$TEMP_DIR"' EXIT

set -euo pipefail

if [ ! -d "data" ]; then
    echo "❌ Hata: 'data' klasörü bulunamadı!"
    echo "   cd /path/to/pdf-chat && ./build_appimage_ultimate.sh"
    exit 1
fi

echo "🚀 PDF Chat v${APP_VERSION} AppImage oluşturuluyor (${APP_BUILD_TYPE})..."
echo "📅 Build tarihi: ${APP_BUILD_DATE}"
echo "📁 Data klasörü: $(pwd)/data"

TEMP_DIR=$(mktemp -d)
APPDIR="${TEMP_DIR}/${APP_NAME}.AppDir"
echo "📁 Geçici dizin: ${APPDIR}"

mkdir -p "${APPDIR}/usr/bin"
mkdir -p "${APPDIR}/usr/share/applications"
mkdir -p "${APPDIR}/usr/share/icons/hicolor/256x256/apps"

# AppImage'e SADECE system data gömülür
# data/user/ dışarıda kalır — kullanıcı verisi AppImage'e girmez
echo "📁 System data kopyalanıyor (user data AppImage dışında kalır)..."
if [ -d "data/system" ]; then
    mkdir -p "${APPDIR}/data/system"
    cp -r "data/system/." "${APPDIR}/data/system/"
    echo "✅ System data: $(find "${APPDIR}/data/system" -type f | wc -l) dosya"
else
    mkdir -p "${APPDIR}/data/system"
    echo "⚠️  data/system/ bulunamadı, boş oluşturuldu"
fi
# data/user/ kontrolü — yanlışlıkla AppImage'e girmesin
if [ -d "data/user" ]; then
    echo "ℹ️  data/user/ AppImage'e dahil edilmiyor (kullanıcı verisi)"
fi

# ── [DEĞİŞİKLİK 1] Build python: sabit sistem yolu ──────────────
# ESKİ: python3   → venv aktifken venv'i seçiyordu
# YENİ: /usr/bin/python3 gibi sabit yolları öncelikli kontrol et
echo "🐍 Sistem Python kontrol ediliyor..."
BUILD_PYTHON=""
for _py in /usr/bin/python3 /usr/local/bin/python3 /bin/python3 \
           /usr/bin/python3.14 /usr/bin/python3.13 /usr/bin/python3.12; do
    if [ -x "$_py" ]; then
        BUILD_PYTHON="$_py"
        break
    fi
done
[ -z "$BUILD_PYTHON" ] && { echo "❌ Sistem python3 bulunamadı!"; exit 1; }
echo "🐍 Build python: ${BUILD_PYTHON} ($("$BUILD_PYTHON" --version))"

"$BUILD_PYTHON" -c "
import sys, importlib
pkgs = ['customtkinter', 'pymupdf', 'requests', 'zeyrek']
missing = []
for p in pkgs:
    try:
        importlib.import_module(p)
        print(f'✅ {p}: MEVCUT')
    except ImportError:
        missing.append(p)
        print(f'❌ {p}: EKSİK')
if missing:
    print(f'⚠️  Eksik: {missing}')
    print(f'Kurun: pip install {\" \".join(missing)}')
    sys.exit(1)
else:
    print('✅ Tüm bağımlılıklar mevcut!')
"

echo "📄 Uygulama dosyaları kopyalanıyor..."
cp "${APP_EXECUTABLE}" "${APPDIR}/usr/bin/"
[ -f "requirements.txt" ] && cp "requirements.txt" "${APPDIR}/usr/bin/"

if [ ! -f "${APP_ICON}" ]; then
    if command -v magick >/dev/null 2>&1; then
        magick -size 256x256 xc:lightblue \
            -font DejaVu-Sans -pointsize 72 -fill white -gravity center \
            -annotate +0+0 "PDF" "${APP_ICON}"
    else
        echo "⚠️  ImageMagick yok, ikon oluşturulamadı"
    fi
fi

# İkon kontrolü
if [ ! -f "${APP_ICON}" ]; then
    echo "❌ İkon bulunamadı: ${APP_ICON}" >&2
    exit 1
fi

cp "${APP_ICON}" "${APPDIR}/${APP_ICON}"
cp "${APP_ICON}" "${APPDIR}/usr/share/icons/hicolor/256x256/apps/${APP_ICON}"
echo "✅ İkon kopyalandı"

echo "🎨 Fontlar gömülüyor..."
FONT_DEST="${APPDIR}/usr/share/fonts/TTF"
mkdir -p "${FONT_DEST}"
# Dağıtımdan bağımsız font kopyalama
find /usr/share/fonts -name "DejaVu*.ttf" 2>/dev/null \
    | head -20 \
    | while IFS= read -r _font; do
        cp "$_font" "$FONT_DEST/" 2>/dev/null || true
    done
FONT_COUNT=$(find "$FONT_DEST" -type f 2>/dev/null | wc -l)
echo "📁 Gömülen font: $FONT_COUNT"

cat > "${APPDIR}/usr/share/applications/${DESKTOP_FILE}" << EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=PDF Chat v${APP_VERSION} (${APP_BUILD_TYPE})
Comment=PDF belgeleri ile AI destekli sohbet uygulaması - ${APP_BUILD_TYPE} sürümü
Comment[tr]=PDF belgeleri ile AI destekli sohbet uygulaması - ${APP_BUILD_TYPE} sürümü
Exec=pdf-chat-launcher %U
Icon=pdf-chat-icon
Terminal=false
Categories=Office;
Keywords=pdf;chat;ai;turkish;${APP_BUILD_TYPE,,};
MimeType=application/pdf;
StartupNotify=true
StartupWMClass=PDFChat
EOF
cp "${APPDIR}/usr/share/applications/${DESKTOP_FILE}" "${APPDIR}/"

echo "🚀 AppRun oluşturuluyor..."
cat > "${APPDIR}/AppRun" << 'APPRUN_EOF'
#!/bin/bash
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export HERE
exec "${HERE}/usr/bin/pdf-chat-launcher" "$@"
APPRUN_EOF
chmod +x "${APPDIR}/AppRun"

echo "🚀 Launcher oluşturuluyor..."
cat > "${APPDIR}/usr/bin/pdf-chat-launcher" << 'LAUNCHER_EOF'
#!/bin/bash
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

DATA_DIR="${PDFCHAT_DATA_DIR:-$HOME/.local/share/pdf-chat}"
CACHE_DIR="${DATA_DIR}/.cache"
FONT_DIR="${DATA_DIR}/.fonts"
LOG_DIR="${DATA_DIR}/logs"
mkdir -p "$CACHE_DIR" "$FONT_DIR" "$LOG_DIR"

export XDG_CACHE_HOME="$CACHE_DIR"
export MPLCONFIGDIR="$CACHE_DIR/matplotlib"
export TK_SILENCE_DEPRECATION=1
export FONTCONFIG_CACHE_DIR="$CACHE_DIR/fontconfig"
mkdir -p "$FONTCONFIG_CACHE_DIR"

unset FONTCONFIG_FILE
unset VIRTUAL_ENV
unset VIRTUAL_ENV_PROMPT
unset PYTHONHOME
unset PYTHONPATH
unset PYTHONSTARTUP
export CTk_CACHE_DIR="$CACHE_DIR/customtkinter"
export CTk_Scaling="1.0"
mkdir -p "$CTk_CACHE_DIR"
rm -f "${CTk_CACHE_DIR}"/*.ttf "${CTk_CACHE_DIR}"/*.json

export PYTHONPYCACHEPREFIX="$CACHE_DIR/python"
export PYTHONUNBUFFERED=1

# AppImage'in gerçek disk konumunu bul (mount noktası değil)
# APPIMAGE env var'ı AppImage'in kendi yolunu verir
if [ -n "${APPIMAGE:-}" ]; then
    APPIMAGE_REAL_DIR="$(dirname "$APPIMAGE")"
else
    # Fallback: mount noktasından 2 seviye çık (usr/bin → AppDir → mount)
    # Ama bu güvenilmez — APPIMAGE env var tercih edilir
    APPIMAGE_REAL_DIR="$(dirname "$(dirname "$HERE")")"
fi

if [ -n "${PDFCHAT_DATA_DIR:-}" ]; then
    echo "📁 Harici data: $PDFCHAT_DATA_DIR"
    export PDFCHAT_DATA_DIR="$(cd "$PDFCHAT_DATA_DIR" && pwd)"

elif [ -d "${APPIMAGE_REAL_DIR}/data/user" ]; then
    # AppImage ile aynı dizinde data/user/ var — kullan
    export PDFCHAT_DATA_DIR="${APPIMAGE_REAL_DIR}/data/user"
    echo "📁 AppImage yanındaki user data: $PDFCHAT_DATA_DIR"

else
    # Yoksa oluştur
    export PDFCHAT_DATA_DIR="$HOME/.local/share/pdf-chat/data/user"
    echo "📁 Varsayılan user data oluşturuluyor: $PDFCHAT_DATA_DIR"
    mkdir -p "$PDFCHAT_DATA_DIR"
fi

# System data'dan user data'ya eksik config'leri kopyala (ilk kurulum)
APPDIR_ROOT="$(cd "$HERE/../.." && pwd)"
SYSTEM_DATA="${APPDIR_ROOT}/data/system"
if [ -d "$SYSTEM_DATA" ]; then
    for f in config.json app_state.json backup_info.json cache_info.json; do
        if [ -f "$SYSTEM_DATA/$f" ] && [ ! -f "$PDFCHAT_DATA_DIR/$f" ]; then
            cp "$SYSTEM_DATA/$f" "$PDFCHAT_DATA_DIR/" 2>/dev/null || true
            echo "   📄 Kopyalandı: $f"
        fi
    done
fi

# ── [DEĞİŞİKLİK 3] Venv'den tam izolasyon ───────────────────────
# ESKİ: command -v python3
#   → Venv aktifken /home/elma/pdf-chat/venv/bin/python3 döndürüyordu
#   → CLEAN_PATH çözümü de yetersizdi: VIRTUAL_ENV, PYTHONHOME hala aktifti
#
# YENİ: 3 katmanlı çözüm:
#   Adım 1 — Sabit sistem yollarından gerçek python3'ü bul
#   Adım 2 — Tüm venv ortam değişkenlerini temizle
#   Adım 3 — Temiz PATH ile başlat

# Adım 1: Sabit sistem yolları (venv PATH'inden etkilenmez)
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
    echo "   Arch: sudo pacman -S python" >&2
    echo "   Deb:  sudo apt install python3" >&2
    exit 1
}

echo "🐍 Python: ${PYTHON_CMD} ($("${PYTHON_CMD}" --version 2>&1))"

echo "🔍 Bağımlılıklar kontrol ediliyor..."
"${PYTHON_CMD}" - << 'PYTHON_EOF'
import sys, subprocess, importlib

required = {
    'customtkinter': 'customtkinter',
    'pymupdf':       'PyMuPDF',
    'requests':      'requests',
    'zeyrek':        'zeyrek'
}

missing = []
for pkg, pip_name in required.items():
    try:
        importlib.import_module(pkg)
        print(f"✅ {pkg}: MEVCUT")
    except ImportError:
        print(f"❌ {pkg}: EKSİK")
        missing.append(pip_name)

if missing:
    print(f"\n📦 Kuruluyor: {', '.join(missing)}")
    try:
        # [DEĞİŞİKLİK 4] --user: root yetkisi gerektirmez
        subprocess.check_call([sys.executable, '-m', 'pip', 'install', '--user'] + missing)
        print("✅ Kurulum tamamlandı!")
    except subprocess.CalledProcessError as e:
        print(f"❌ Kurulum başarısız: {e}")
        sys.exit(1)
else:
    print("\n✅ Tüm bağımlılıklar mevcut!")
PYTHON_EOF

echo "🚀 PDF Chat başlatılıyor..."
echo "📁 Cache : $CACHE_DIR"
echo "📁 Data  : $PDFCHAT_DATA_DIR"
echo "🐍 Python: ${PYTHON_CMD}"
exec "${PYTHON_CMD}" "$HERE/pdf_chat_app.py" "$@"
LAUNCHER_EOF

chmod +x "${APPDIR}/usr/bin/pdf-chat-launcher"

echo "📦 AppImage oluşturuluyor..."
APPIMAGE_NAME="${APP_NAME}-${APP_VERSION}-${APP_BUILD_TYPE,,}-x86_64.AppImage"
OUTPUT_PATH="$(pwd)/${APPIMAGE_NAME}"

if command -v ./appimagetool-new >/dev/null 2>&1; then
    APPIMAGETOOL="./appimagetool-new"
    echo "🔧 appimagetool (yeni) kullanılıyor..."
elif command -v appimagetool >/dev/null 2>&1; then
    APPIMAGETOOL="appimagetool"
    echo "🔧 appimagetool kullanılıyor..."
else
    echo "❌ appimagetool bulunamadı!"
    echo "   wget https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage"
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
echo "Beklenen çıktı:"
echo "  🐍 Python: /usr/bin/python3 (Python 3.x.x)   ← venv YOK"
echo "  🏷️  Versiyon: v${APP_VERSION} (${APP_BUILD_TYPE})"
