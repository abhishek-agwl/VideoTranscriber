#!/bin/zsh
set -euo pipefail

# Build-time helper: makes the bundled Whisper runtime independent of Homebrew
# at app runtime. It requires the matching build dependencies only on this
# development Mac.
BIN_DIR="resources/binaries/arm64"
WHISPER_PREFIX="/opt/homebrew/Cellar/whisper-cpp/1.9.2"
GGML_PREFIX="/opt/homebrew/Cellar/ggml/0.21.0"

cp "$WHISPER_PREFIX/bin/whisper-cli" "$BIN_DIR/whisper-cli"
cp "$WHISPER_PREFIX/lib/libwhisper.1.9.2.dylib" "$BIN_DIR/libwhisper.1.dylib"
cp "$GGML_PREFIX/lib/libggml.0.21.0.dylib" "$BIN_DIR/libggml.0.dylib"
cp "$GGML_PREFIX/lib/libggml-base.0.21.0.dylib" "$BIN_DIR/libggml-base.0.dylib"
cp /opt/homebrew/opt/libomp/lib/libomp.dylib "$BIN_DIR/libomp.dylib"
cp "$GGML_PREFIX/libexec/libggml-cpu-apple_m1.so" "$GGML_PREFIX/libexec/libggml-cpu-apple_m2_m3.so" "$GGML_PREFIX/libexec/libggml-cpu-apple_m4.so" "$BIN_DIR/"

for file in "$BIN_DIR/whisper-cli" "$BIN_DIR/libwhisper.1.dylib" "$BIN_DIR/libggml.0.dylib" "$BIN_DIR/libggml-base.0.dylib" "$BIN_DIR"/libggml-cpu-apple_*.so; do
  install_name_tool -change /opt/homebrew/opt/ggml/lib/libggml.0.dylib @loader_path/libggml.0.dylib "$file" 2>/dev/null || true
  install_name_tool -change /opt/homebrew/opt/ggml/lib/libggml-base.0.dylib @loader_path/libggml-base.0.dylib "$file" 2>/dev/null || true
  install_name_tool -change @rpath/libggml-base.0.dylib @loader_path/libggml-base.0.dylib "$file" 2>/dev/null || true
  install_name_tool -change /opt/homebrew/opt/libomp/lib/libomp.dylib @loader_path/libomp.dylib "$file" 2>/dev/null || true
done
install_name_tool -change /opt/homebrew/opt/whisper-cpp/lib/libwhisper.1.dylib @loader_path/libwhisper.1.dylib "$BIN_DIR/libwhisper.1.dylib"
install_name_tool -change /opt/homebrew/opt/ggml/lib/libggml.0.dylib @loader_path/libggml.0.dylib "$BIN_DIR/libwhisper.1.dylib"
install_name_tool -change /opt/homebrew/opt/ggml/lib/libggml-base.0.dylib @loader_path/libggml-base.0.dylib "$BIN_DIR/libwhisper.1.dylib"
install_name_tool -add_rpath @loader_path "$BIN_DIR/whisper-cli" 2>/dev/null || true
codesign --force --sign - "$BIN_DIR"/whisper-cli "$BIN_DIR"/libwhisper.1.dylib "$BIN_DIR"/libggml.0.dylib "$BIN_DIR"/libggml-base.0.dylib "$BIN_DIR"/libomp.dylib "$BIN_DIR"/libggml-cpu-apple_*.so
