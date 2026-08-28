from __future__ import annotations
from pathlib import Path
import hashlib, json, os, re, shutil, tempfile, uuid
from datetime import datetime, timezone

class Storage:
    def __init__(self, root: Path | None = None):
        self.root = root or Path.home() / "Documents" / "VideoTranscriber"
        self.legacy_root = Path.home() / "Library/Application Support/VideoTranscriber"
        if root is None and not self.root.exists() and self.legacy_root.exists():
            shutil.copytree(self.legacy_root, self.root)
        self.tmp = self.root / "tmp"; self.models = self.root / "models"; self.jobs = self.root / "jobs"; self.projects = self.root / "projects"; self.imports = self.root / "imports"; self.sync_file = self.root / "sync.json"
        for p in (self.tmp, self.models, self.jobs, self.projects, self.imports): p.mkdir(parents=True, exist_ok=True)
        self._write_readme()
    def item_dir(self, item_id: str) -> Path:
        if not re.fullmatch(r"[0-9a-f-]{36}", item_id): raise ValueError("invalid item id")
        p = self.tmp / item_id; p.mkdir(exist_ok=True); return p
    def cleanup(self, item_id: str) -> None:
        p = self.tmp / item_id
        if p.exists(): shutil.rmtree(p)

    def _project_path(self, project_id: str) -> Path:
        if not re.fullmatch(r"[0-9a-f-]{36}", project_id): raise ValueError("invalid project id")
        # IDs remain part of the data so links and queued jobs stay stable, but
        # folders are named for people, not implementation details.  Searching
        # also keeps projects saved by earlier versions (which used UUID folders)
        # available after the update.
        for path in self.projects.glob("*/project.json"):
            try:
                if self._read(path).get("id") == project_id:
                    return path
            except (OSError, json.JSONDecodeError):
                continue
        return self.projects / project_id / "project.json"

    def _project_folder(self, name: str) -> Path:
        readable = re.sub(r"[\\/:*?\"<>|\x00-\x1f]+", "-", name).strip(" .-") or "Untitled project"
        readable = readable[:120]
        candidate = self.projects / readable
        number = 2
        # macOS is commonly case-insensitive, so treat names that differ only by
        # case as duplicates too.
        existing = {p.name.casefold() for p in self.projects.iterdir() if p.is_dir()}
        while candidate.name.casefold() in existing:
            candidate = self.projects / f"{readable} ({number})"
            number += 1
        return candidate

    def create_project(self, name: str, description: str = "") -> dict:
        if not isinstance(name, str) or not isinstance(description, str): raise ValueError("Project name and description must be text.")
        name = name.strip()
        if not name or len(name) > 120: raise ValueError("Project name must be between 1 and 120 characters.")
        sync_all = self._read_optional(self.sync_file).get("all_projects", False)
        project = {"id": str(uuid.uuid4()), "name": name, "description": description.strip()[:500], "created_at": _now(), "updated_at": _now(), "sync_enabled": bool(sync_all), "items": []}
        path = self._project_folder(name) / "project.json"; path.parent.mkdir(parents=True, exist_ok=True); self._write(path, project); self._sync_project(project)
        return project

    def list_projects(self) -> list[dict]:
        folder = self.root / "projects"
        if not folder.exists(): return []
        values=[]
        for path in folder.glob("*/project.json"):
            project=self._read_optional(path)
            if project.get("id") and isinstance(project.get("items", []), list): values.append(project)
        return sorted(values, key=lambda x: x.get("updated_at", ""), reverse=True)

    def get_project(self, project_id: str) -> dict:
        path = self._project_path(project_id)
        if not path.exists(): raise FileNotFoundError(project_id)
        return self._read(path)

    def add_project_item(self, project_id: str, item: dict) -> None:
        project = self.get_project(project_id)
        project["items"] = [x for x in project["items"] if x.get("id") != item.get("id")]
        project["items"].append(item); project["updated_at"] = _now(); self._write(self._project_path(project_id), project); self._sync_project(project)

    def delete_project(self, project_id: str) -> None:
        folder = self._project_path(project_id).parent
        if not folder.exists(): raise FileNotFoundError(project_id)
        shutil.rmtree(folder)

    def recent_items(self, query: str = "") -> list[dict]:
        needle = query.casefold().strip()
        results=[]
        for project in self.list_projects():
            for item in project.get("items", []):
                haystack=" ".join(str(item.get(k, "")) for k in ("title", "url", "transcript")).casefold()
                if not needle or needle in haystack:
                    results.append({**item, "project_id": project["id"], "project_name": project["name"]})
        return sorted(results, key=lambda x: x.get("completed_at", ""), reverse=True)

    def update_item(self, project_id: str, item_id: str, transcript: str) -> dict:
        if not isinstance(transcript, str): raise ValueError("Transcript text must be text.")
        project=self.get_project(project_id)
        for item in project.get("items", []):
            if item.get("id") == item_id:
                item["transcript"] = transcript.strip(); item["updated_at"] = _now()
                project["updated_at"] = _now(); self._write(self._project_path(project_id), project); self._sync_project(project); return item
        raise FileNotFoundError(item_id)

    def delete_item(self, project_id: str, item_id: str) -> None:
        project=self.get_project(project_id); before=len(project.get("items", []))
        project["items"]=[x for x in project.get("items", []) if x.get("id") != item_id]
        if len(project["items"]) == before: raise FileNotFoundError(item_id)
        project["updated_at"]=_now(); self._write(self._project_path(project_id), project); self._sync_project(project)

    def google_drive_locations(self) -> list[str]:
        cloud = Path.home() / "Library" / "CloudStorage"
        if not cloud.is_dir(): return []
        locations=[]
        for folder in cloud.glob("GoogleDrive*"):
            candidate=folder / "My Drive"
            if candidate.is_dir(): locations.append(str(candidate))
        return sorted(locations)

    def sync_status(self) -> dict:
        config=self._read_optional(self.sync_file)
        return {"configured": bool(config.get("root")), "root": config.get("root"), "all_projects": bool(config.get("all_projects")), "locations": self.google_drive_locations()}

    def configure_google_drive(self, root: str) -> dict:
        if not isinstance(root, str): raise ValueError("Choose a Google Drive folder detected on this Mac.")
        destination=Path(root).expanduser().resolve()
        if not destination.is_dir() or "googledrive" not in str(destination).casefold():
            raise ValueError("Choose a Google Drive folder detected on this Mac.")
        old=self._read_optional(self.sync_file)
        self._write(self.sync_file, {"provider":"google_drive_desktop", "root":str(destination), "configured_at":_now(), "all_projects":bool(old.get("all_projects"))})
        return self.sync_status()

    def set_project_sync(self, project_id: str, enabled: bool) -> dict:
        project=self.get_project(project_id); project["sync_enabled"]=bool(enabled); project["updated_at"]=_now(); self._write(self._project_path(project_id), project)
        if enabled: self._sync_project(project)
        return project

    def set_all_projects_sync(self, enabled: bool) -> int:
        config=self._read_optional(self.sync_file)
        self._write(self.sync_file, {**config, "all_projects":bool(enabled), "updated_at":_now()})
        count=0
        for project in self.list_projects():
            project["sync_enabled"]=bool(enabled); project["updated_at"]=_now(); self._write(self._project_path(project["id"]), project)
            if enabled: self._sync_project(project)
            count += 1
        return count

    def _sync_project(self, project: dict) -> None:
        if not project.get("sync_enabled") or not self.sync_file.exists(): return
        config=self._read_optional(self.sync_file); root_value=config.get("root")
        if not isinstance(root_value, str) or not root_value.strip(): return
        root=Path(root_value)
        if not root.is_dir(): return
        try:
            local=self._project_path(project["id"]); remote=root / "VideoTranscriber" / "projects" / local.parent.name / "project.json"
            remote.parent.mkdir(parents=True, exist_ok=True); self._write(remote, project)
        except OSError:
            # Local work always succeeds even when Drive is temporarily offline.
            return

    def save_import(self, filename: str, data: bytes) -> Path:
        suffix=Path(filename).suffix.lower()
        if suffix not in {".mp4", ".mov", ".m4v", ".avi", ".mkv", ".webm", ".mp3", ".wav", ".m4a", ".aac", ".ogg"}:
            raise ValueError("Choose a video or audio file: MP4, MOV, MP3, WAV, M4A, WebM, or a common recording format.")
        if len(data) > 1024 * 1024 * 1024: raise ValueError("This file is over the 1 GB local upload limit.")
        name=safe_filename(Path(filename).stem, suffix); digest=hashlib.sha256(data).hexdigest()[:16]; target=self.imports / f"{digest}-{name}"
        # Repeated clicks and retries should reuse the same local original,
        # rather than silently filling the user's Documents folder with copies.
        if not target.exists(): target.write_bytes(data)
        return target

    @staticmethod
    def _read(path: Path) -> dict: return json.loads(path.read_text(encoding="utf-8"))
    @classmethod
    def _read_optional(cls, path: Path) -> dict:
        try:
            value=cls._read(path)
            return value if isinstance(value, dict) else {}
        except (OSError, json.JSONDecodeError): return {}
    @staticmethod
    def _write(path: Path, data: dict) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary=path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
        try:
            temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(temporary, path)
        finally:
            if temporary.exists(): temporary.unlink(missing_ok=True)

    def _write_readme(self) -> None:
        guide = self.root / "README.txt"
        if not guide.exists():
            guide.write_text("VideoTranscriber stores your private projects and transcripts here.\n\nprojects/ contains each saved research project, in folders named after the project.\nimports/ keeps the local audio and video files you choose to transcribe.\ntmp/ contains temporary processing files and can be cleaned when the app is closed.\n", encoding="utf-8")

def _now() -> str: return datetime.now(timezone.utc).isoformat()

def safe_filename(title: str, suffix: str) -> str:
    base = re.sub(r"[\\/:*?\"<>|\x00-\x1f]+", "-", title).strip(" .-") or "transcript"
    return base[:160] + suffix
