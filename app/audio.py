from __future__ import annotations
import subprocess
from pathlib import Path
from .config import Config
def convert_to_wav(source: Path, destination: Path, config: Config, cancel) -> None:
    process = subprocess.Popen([config.ffmpeg, "-y", "-i", str(source), "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(destination)], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    cancel.register(process)
    try: _, err = process.communicate()
    finally: cancel.unregister(process)
    if process.returncode: raise RuntimeError("The audio couldn't be prepared for transcription.")
