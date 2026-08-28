from __future__ import annotations
from dataclasses import dataclass, field, asdict
from typing import Any
import uuid

STAGES = ("queued", "fetching_metadata", "checking_captions", "downloading_captions", "downloading_audio", "converting_audio", "transcribing", "finalizing", "complete", "error", "cancelled")

@dataclass
class Item:
    url: str
    platform: str
    source_path: str | None = None
    source_type: str = "url"
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    title: str | None = None
    status: str = "queued"
    method: str | None = None
    language: str | None = None
    duration_seconds: float | None = None
    transcript: str | None = None
    srt: str | None = None
    error: str | None = None

    def public(self) -> dict[str, Any]:
        return asdict(self)

@dataclass
class Job:
    items: list[Item]
    project_id: str | None = None
    language: str = "en"
    browser: str | None = None
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    cancelled: bool = False
    events: list[tuple[str, dict[str, Any]]] = field(default_factory=list)
    def public(self) -> dict[str, Any]:
        statuses = [x.status for x in self.items]
        return {"job_id": self.id, "project_id": self.project_id, "total": len(self.items), "completed": statuses.count("complete"), "failed": statuses.count("error"), "cancelled": statuses.count("cancelled"), "items": [x.public() for x in self.items]}
