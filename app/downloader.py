from __future__ import annotations
import json, subprocess
from pathlib import Path
from .config import Config

class DownloadError(RuntimeError): pass
class Downloader:
    def __init__(self, config: Config): self.config=config
    @staticmethod
    def _browser_cookies(browser: str | None) -> list[str]:
        # yt-dlp reads the browser's encrypted profile directly for this one
        # process.  We deliberately never export cookies into a file.
        return ["--cookies-from-browser", browser] if browser else []
    def _run(self, args: list[str], cancel, cwd: Path | None = None, timeout: int = 75) -> subprocess.CompletedProcess[str]:
        try: process = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=cwd)
        except OSError as exc: raise DownloadError("The video retrieval helper could not be started. Use Repair Setup, then try again.") from exc
        cancel.register(process)
        try:
            try:
                out, err = process.communicate(timeout=timeout)
            except subprocess.TimeoutExpired:
                process.terminate()
                try: out, err = process.communicate(timeout=5)
                except subprocess.TimeoutExpired: process.kill(); out, err = process.communicate()
                raise DownloadError(f"This Mac couldn't establish a connection to the video site in time ({args[-1]}).")
        finally: cancel.unregister(process)
        if process.returncode: raise DownloadError(err.strip() or "We couldn't retrieve this video.")
        return subprocess.CompletedProcess(args, process.returncode, out, err)
    def metadata(self, url: str, cancel, browser: str | None = None) -> dict:
        p = self._run([self.config.yt_dlp, "--no-playlist", *self._browser_cookies(browser), "--socket-timeout", "12", "--retries", "0", "--extractor-retries", "0", "--dump-single-json", url], cancel, timeout=35)
        try: return json.loads(p.stdout)
        except json.JSONDecodeError as e: raise DownloadError("We couldn't read this video's details.") from e
    def captions(self, url: str, language: str, directory: Path, cancel, browser: str | None = None) -> Path | None:
        template = str(directory / "caption.%(ext)s")
        try:
            self._run([self.config.yt_dlp, "--no-playlist", *self._browser_cookies(browser), "--skip-download", "--write-subs", "--write-auto-subs", "--sub-langs", language, "--sub-format", "vtt/srt", "-o", template, url], cancel)
        except DownloadError: return None
        return next(iter(sorted(directory.glob("caption.*"))), None)
    def audio(self, url: str, directory: Path, cancel, browser: str | None = None) -> Path:
        template = str(directory / "source.%(ext)s")
        self._run([self.config.yt_dlp, "--no-playlist", *self._browser_cookies(browser), "-f", "bestaudio/best", "-o", template, url], cancel)
        result = next(iter(directory.glob("source.*")), None)
        if not result: raise DownloadError("We couldn't retrieve this video's audio.")
        return result
