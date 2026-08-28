from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import os, platform, shutil, sys

def bundled_binary(name: str) -> str:
    """Prefer architecture-matched app resources, then PATH for developer use."""
    arch = "arm64" if platform.machine() == "arm64" else "x86_64"
    root = Path(__file__).resolve().parent.parent
    app_resources = Path(sys.executable).resolve().parents[1] / "Resources"
    frozen_resources = Path(getattr(sys, "_MEIPASS", ""))
    for candidate in (root / "resources" / "binaries" / arch / name, root / "binaries" / arch / name, app_resources / "binaries" / arch / name, frozen_resources / "binaries" / arch / name):
        if candidate.is_file() and os.access(candidate, os.X_OK): return str(candidate)
    return shutil.which(name) or name

def bundled_model() -> Path:
    root = Path(__file__).resolve().parent.parent
    app_resources = Path(sys.executable).resolve().parents[1] / "Resources"
    frozen_resources = Path(getattr(sys, "_MEIPASS", ""))
    for candidate in (root / "resources/models/ggml-base.en.bin", app_resources / "models/ggml-base.en.bin", frozen_resources / "models/ggml-base.en.bin"):
        if candidate.is_file(): return candidate
    return Path.home() / "Library/Application Support/VideoTranscriber/models/ggml-base.en.bin"

@dataclass(frozen=True)
class Config:
    yt_dlp: str = os.environ.get("VT_YTDLP", bundled_binary("yt-dlp"))
    ffmpeg: str = os.environ.get("VT_FFMPEG", bundled_binary("ffmpeg"))
    whisper: str = os.environ.get("VT_WHISPER", bundled_binary("whisper-cli"))
    model: Path = Path(os.environ.get("VT_MODEL", str(bundled_model())))
    threads: int = max(1, os.cpu_count() or 1)
    @property
    def architecture(self) -> str: return platform.machine()
    @property
    def whisper_backend(self) -> str:
        # The M1 backend is the conservative Apple Silicon option and runs on
        # newer Apple chips as well, avoiding CPU-family detection assumptions.
        candidate=Path(self.whisper).resolve().parent / "libggml-cpu-apple_m1.so"
        return str(candidate) if candidate.is_file() else ""
