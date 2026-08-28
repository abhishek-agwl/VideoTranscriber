#!/bin/zsh
set -eu
PACKAGER="${VT_PYINSTALLER:-pyinstaller}"
if [[ -x .venv/bin/pyinstaller ]]; then PACKAGER=.venv/bin/pyinstaller; fi
if [[ -x .venv-build/bin/pyinstaller ]]; then PACKAGER=.venv-build/bin/pyinstaller; fi
if command -v "$PACKAGER" >/dev/null; then
  "$PACKAGER" --noconfirm --clean packaging/VideoTranscriber.spec
  exit 0
fi

# Offline fallback: produce a valid macOS app bundle using the host Python.
# A signed release should use PyInstaller to include a private Python runtime.
APP=dist/VideoTranscriber.app
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cp packaging/Info.plist "$APP/Contents/Info.plist"
cp packaging/launcher.py "$APP/Contents/MacOS/VideoTranscriber"
chmod +x "$APP/Contents/MacOS/VideoTranscriber"
cp -R app web resources/binaries "$APP/Contents/Resources/"
find "$APP" -name '__pycache__' -type d -prune -exec rm -rf {} +
echo "Built offline fallback bundle at $APP (uses the host Python runtime)."
