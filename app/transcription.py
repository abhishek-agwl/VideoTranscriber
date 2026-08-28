from __future__ import annotations
from pathlib import Path
import os, subprocess
from .config import Config
from .captions import transcript_and_srt
def transcribe(wav: Path, directory: Path, config: Config, cancel, language: str = "en") -> tuple[str, str]:
    if not config.model.is_file(): raise RuntimeError("The local transcription model is missing. Use Repair Setup to install it.")
    prefix = directory / "whisper"
    cmd = [config.whisper, "-m", str(config.model), "-f", str(wav), "-otxt", "-osrt", "-of", str(prefix), "-t", str(config.threads)]
    if language != "auto": cmd.extend(["-l", language])
    env=os.environ.copy()
    if config.whisper_backend: env["GGML_BACKEND_PATH"]=config.whisper_backend
    process = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, env=env); cancel.register(process)
    try: _, err=process.communicate()
    finally: cancel.unregister(process)
    if process.returncode: raise RuntimeError("The audio was downloaded, but local transcription couldn't be completed.")
    txt = prefix.with_suffix(".txt"); srt = prefix.with_suffix(".srt")
    return txt.read_text(encoding="utf-8").strip(), srt.read_text(encoding="utf-8")
