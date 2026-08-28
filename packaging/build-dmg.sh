#!/bin/zsh
set -eu
APP="dist/VideoTranscriber.app"; OUT="dist/VideoTranscriber-2.0.0-$(uname -m).dmg"
test -d "$APP" || { echo "Build the app first."; exit 1; }
STAGE="dist/dmg-stage"; rm -rf "$STAGE"; mkdir -p "$STAGE"; cp -R "$APP" "$STAGE/"; ln -s /Applications "$STAGE/Applications"
hdiutil create -volname VideoTranscriber -srcfolder "$STAGE" -ov -format UDZO "$OUT"
if [[ -n "${VT_CODESIGN_IDENTITY:-}" ]]; then codesign --force --options runtime --deep --sign "$VT_CODESIGN_IDENTITY" "$APP"; fi
echo "$OUT"
