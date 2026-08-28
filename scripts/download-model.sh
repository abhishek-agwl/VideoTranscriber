#!/bin/zsh
set -eu
MODEL_DIR="$HOME/Library/Application Support/VideoTranscriber/models"
mkdir -p "$MODEL_DIR"
echo 'Download ggml-base.en.bin from the official whisper.cpp releases, verify its published checksum, then place it at:'
echo "$MODEL_DIR/ggml-base.en.bin"
echo 'This script intentionally does not embed a mutable third-party download URL or checksum.'
