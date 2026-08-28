from __future__ import annotations
import threading, subprocess
import re
from pathlib import Path
from datetime import datetime, timezone
from .models import Job, Item
from .validation import platform_for_url
from .storage import Storage
from .config import Config
from .downloader import Downloader
from .captions import transcript_and_srt
from .audio import convert_to_wav
from .transcription import transcribe

class Cancellation:
    def __init__(self): self.cancelled=False; self.processes:set[subprocess.Popen]=set(); self.lock=threading.Lock()
    def register(self, p):
        with self.lock:
            self.processes.add(p)
            if self.cancelled: p.terminate()
    def unregister(self,p):
        with self.lock: self.processes.discard(p)
    def cancel(self):
        with self.lock:
            self.cancelled=True
            for p in list(self.processes):
                if p.poll() is None: p.terminate()

class JobManager:
    def __init__(self, config: Config | None = None, storage: Storage | None = None):
        self.config=config or Config(); self.storage=storage or Storage(); self.downloader=Downloader(self.config); self.jobs:dict[str,Job]={}; self.cancellations:dict[str,Cancellation]={}; self.lock=threading.RLock()
    def create(self, urls: list[str], project_id: str | None = None, language: str = "en", browser: str | None = None) -> Job:
        if project_id: self.storage.get_project(project_id)
        if not isinstance(language, str) or not re.fullmatch(r"auto|[a-z]{2,3}", language): raise ValueError("Choose a valid spoken language.")
        if browser not in (None, "chrome", "firefox", "brave", "edge"): raise ValueError("Choose Chrome, Firefox, Brave, or Edge for browser sign-in.")
        job=Job([Item(url, platform_for_url(url) or "unknown") for url in urls], project_id=project_id, language=language, browser=browser)
        with self.lock: self.jobs[job.id]=job
        threading.Thread(target=self._run, args=(job,), daemon=True).start(); return job
    def create_files(self, files: list[Path], project_id: str, language: str = "en") -> Job:
        self.storage.get_project(project_id)
        items=[Item(path.as_uri(), "local file", source_path=str(path), source_type="file", title=path.name) for path in files]
        job=Job(items, project_id=project_id, language=language)
        with self.lock: self.jobs[job.id]=job
        threading.Thread(target=self._run, args=(job,), daemon=True).start(); return job
    def event(self, job: Job, kind: str, item: Item | None = None):
        data={"job_id":job.id};
        if item: data.update(item.public())
        with self.lock: job.events.append((kind, data))
    def _stage(self, job, item, status): item.status=status; self.event(job, "item_progress", item)
    def _run(self, job: Job):
        self.event(job,"job_started")
        for item in job.items:
            if job.cancelled: item.status="cancelled"; self.event(job,"item_cancelled",item); continue
            cancel=Cancellation(); self.cancellations[item.id]=cancel; self.event(job,"item_started",item)
            try: self._process(job,item,cancel)
            except Exception as exc:
                item.status="cancelled" if cancel.cancelled else "error"; item.error="Cancelled" if cancel.cancelled else self._friendly_error(str(exc)); self.event(job, "item_cancelled" if cancel.cancelled else "item_error", item)
            finally: self.storage.cleanup(item.id); self.cancellations.pop(item.id,None)
        self.event(job,"job_complete")
    def _friendly_error(self, detail: str) -> str:
        low=detail.lower()
        if "429" in low or "too many requests" in low or "not a bot" in low:
            return "YouTube is temporarily rate-limiting automated requests from this network. Wait a while before trying again, or try a different network."
        if "couldn't establish a connection" in low or "took too long" in low or "timed out" in low:
            if "facebook" in low: return "Facebook did not respond from this network in time. Check VPN, firewall, or network filtering, or import a local copy of the video instead."
            return "We couldn't connect to the video site from this Mac. Check your internet connection, VPN, firewall, or network filter, then try again."
        if "private" in low or "unavailable" in low: return "This video couldn't be accessed. It may be private, deleted, restricted, or unavailable in your region."
        return detail or "We couldn't retrieve this video."
    def _process(self, job, item, cancel):
        if item.source_type == "file":
            source=Path(item.source_path or "")
            if not source.is_file(): raise RuntimeError("The local file is no longer available in Documents/VideoTranscriber/imports.")
            work=self.storage.item_dir(item.id); self._stage(job,item,"converting_audio"); wav=work/"audio.wav"; convert_to_wav(source,wav,self.config,cancel)
            self._stage(job,item,"transcribing"); item.transcript,item.srt=transcribe(wav,work,self.config,cancel,job.language); item.method="local Whisper"; item.language=job.language
            self._stage(job,item,"finalizing"); item.status="complete"; self._persist_project_item(job,item); self.event(job,"item_complete",item); return
        return self._process_url(job,item,cancel)

    def _process_url(self, job, item, cancel):
        work=self.storage.item_dir(item.id); self._stage(job,item,"fetching_metadata"); meta=self.downloader.metadata(item.url,cancel,job.browser)
        item.title=meta.get("title") or "Untitled video"; item.duration_seconds=meta.get("duration")
        self._stage(job,item,"checking_captions")
        subtitles=meta.get("subtitles") or {}; autos=meta.get("automatic_captions") or {}
        langs=list(subtitles)+list(autos); requested=() if job.language == "auto" else (job.language,)
        preferred=next((x for x in requested if x in subtitles), None) or next((x for x in requested if x in autos), None) or next((x for x in ("en","en-US","en-GB") if x in subtitles), None) or next((x for x in ("en","en-US","en-GB") if x in autos), None) or (langs[0] if langs else None)
        if preferred:
            self._stage(job,item,"downloading_captions"); cap=self.downloader.captions(item.url,preferred,work,cancel,job.browser)
            if cap:
                item.transcript,item.srt=transcript_and_srt(cap.read_text(encoding="utf-8",errors="replace"))
                if item.transcript: item.method="captions"; item.language=preferred; self._stage(job,item,"finalizing"); item.status="complete"; self._persist_project_item(job,item); self.event(job,"item_complete",item); return
        self._stage(job,item,"downloading_audio"); source=self.downloader.audio(item.url,work,cancel,job.browser)
        self._stage(job,item,"converting_audio"); wav=work/"audio.wav"; convert_to_wav(source,wav,self.config,cancel)
        self._stage(job,item,"transcribing"); item.transcript,item.srt=transcribe(wav,work,self.config,cancel,job.language); item.method="whisper"; item.language=job.language
        self._stage(job,item,"finalizing"); item.status="complete"; self._persist_project_item(job,item); self.event(job,"item_complete",item)

    def _persist_project_item(self, job, item):
        if job.project_id:
            saved=item.public(); saved["completed_at"]=datetime.now(timezone.utc).isoformat(); self.storage.add_project_item(job.project_id, saved)
    def cancel_job(self,id):
        job=self.jobs.get(id)
        if not job: return False
        job.cancelled=True
        for item in job.items:
            if item.status not in ("complete","error","cancelled") and item.id in self.cancellations: self.cancellations[item.id].cancel()
        return True
    def cancel_item(self,id):
        cancel=self.cancellations.get(id)
        if not cancel:return False
        cancel.cancel(); return True
