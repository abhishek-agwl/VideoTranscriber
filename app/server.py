from __future__ import annotations
import argparse, csv, io, json, mimetypes, re, threading, time, webbrowser, sys, zipfile, subprocess
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from .jobs import JobManager
from .validation import normalise_urls, ValidationError
from .config import Config
ROOT=Path(__file__).resolve().parent.parent
_bundle_web = Path(getattr(sys, "_MEIPASS", "")) / "web"
_app_web = Path(sys.executable).resolve().parents[1] / "Resources" / "web"
WEB=next((p.resolve() for p in (_bundle_web, _app_web, ROOT / "web") if p.is_dir()), (ROOT / "web").resolve())
BROWSER_APPS={"chrome":"Google Chrome", "firefox":"Firefox", "brave":"Brave Browser", "edge":"Microsoft Edge"}

class Handler(BaseHTTPRequestHandler):
    manager: JobManager
    def log_message(self, format, *args): pass
    def send_json(self, code, data):
        raw=json.dumps(data).encode(); self.send_response(code); self.send_header("Content-Type","application/json; charset=utf-8"); self.send_header("Content-Length",str(len(raw))); self.end_headers(); self.wfile.write(raw)
    def body(self):
        try:
            size=int(self.headers.get("Content-Length","0"))
            if size < 0 or size > 1024 * 1024: raise ValueError
            payload=json.loads(self.rfile.read(size))
        except (ValueError,json.JSONDecodeError): raise ValidationError("Malformed JSON request.")
        if not isinstance(payload, dict): raise ValidationError("JSON requests must contain an object.")
        return payload
    def multipart_files(self):
        content_type=self.headers.get("Content-Type", "")
        match=re.search(r"boundary=([^;]+)", content_type)
        if not match: raise ValidationError("Choose at least one local file.")
        try: size=int(self.headers.get("Content-Length", "0"))
        except ValueError: raise ValidationError("Invalid upload size.")
        if size <= 0: raise ValidationError("Choose at least one local file.")
        if size > 1024 * 1024 * 1024: raise ValidationError("This file is over the 1 GB local upload limit.")
        raw=self.rfile.read(size)
        boundary=b"--"+match.group(1).strip('"').encode(); files=[]; fields={}
        for part in raw.split(boundary):
            if b"\r\n\r\n" not in part: continue
            headers, data=part.split(b"\r\n\r\n",1)
            if data.endswith(b"\r\n"): data=data[:-2]
            disposition=headers.decode("utf-8", "replace")
            name=re.search(r'name="([^"]+)"', disposition)
            filename=re.search(r'filename="([^"]*)"', disposition)
            if not name: continue
            if filename and filename.group(1): files.append((filename.group(1), data))
            else: fields[name.group(1)]=data.decode("utf-8", "replace")
        return fields, files
    def do_GET(self):
        p=urlparse(self.path).path; parts=p.split("/")
        if p=="/api/health": return self.send_json(200,{"status":"ok","setup_complete":Config().model.is_file(),"web_root":str(WEB)})
        if p=="/api/projects": return self.send_json(200,{"projects":self.manager.storage.list_projects()})
        if p=="/api/sync/status": return self.send_json(200,self.manager.storage.sync_status())
        if p=="/api/recent": return self.send_json(200,{"items":self.manager.storage.recent_items(parse_qs(urlparse(self.path).query).get("q", [""])[0])})
        if p.startswith("/api/projects/") and p.endswith("/export"):
            try: project=self.manager.storage.get_project(parts[3])
            except (FileNotFoundError, ValueError): return self.send_json(404,{"error":"Project not found."})
            content=self.project_markdown(project).encode(); self.send_response(200); self.send_header("Content-Type","text/markdown; charset=utf-8"); self.send_header("Content-Disposition",'attachment; filename="project-transcripts.md"'); self.send_header("Content-Length",str(len(content))); self.end_headers(); self.wfile.write(content); return
        if p.startswith("/api/projects/") and p.endswith("/json"):
            try: project=self.manager.storage.get_project(parts[3])
            except (FileNotFoundError, ValueError): return self.send_json(404,{"error":"Project not found."})
            raw=json.dumps(project, ensure_ascii=False, indent=2).encode(); self.send_response(200); self.send_header("Content-Type","application/json; charset=utf-8"); self.send_header("Content-Disposition",'attachment; filename="project-transcripts.json"'); self.send_header("Content-Length",str(len(raw))); self.end_headers(); self.wfile.write(raw); return
        if p.startswith("/api/projects/"):
            try: return self.send_json(200,self.manager.storage.get_project(parts[3]))
            except (FileNotFoundError, ValueError): return self.send_json(404,{"error":"Project not found."})
        if p.startswith("/api/jobs/") and p.endswith("/events"):
            job=self.manager.jobs.get(parts[3]);
            if not job:return self.send_json(404,{"error":"Job not found."})
            self.send_response(200); self.send_header("Content-Type","text/event-stream"); self.send_header("Cache-Control","no-cache"); self.send_header("Connection","keep-alive"); self.end_headers(); index=0
            try:
                while True:
                    with self.manager.lock: events=job.events[index:]; index=len(job.events)
                    for kind,data in events: self.wfile.write(f"event: {kind}\ndata: {json.dumps(data)}\n\n".encode()); self.wfile.flush()
                    if events and events[-1][0]=="job_complete": break
                    time.sleep(.25)
            except (BrokenPipeError,ConnectionResetError): pass
            return
        if p.startswith("/api/jobs/"):
            job=self.manager.jobs.get(parts[3]); return self.send_json(200,job.public()) if job else self.send_json(404,{"error":"Job not found."})
        if p.startswith("/api/results/") and len(parts)==5:
            item=next((x for j in self.manager.jobs.values() for x in j.items if x.id==parts[3]),None)
            if not item:
                item=next((x for project in self.manager.storage.list_projects() for x in project.get("items", []) if x.get("id")==parts[3]),None)
            if not item or (item.status if hasattr(item, "status") else item.get("status"))!="complete": return self.send_json(404,{"error":"Result not found."})
            ext=parts[4]; transcript=item.transcript if hasattr(item,"transcript") else item.get("transcript", ""); srt=item.srt if hasattr(item,"srt") else item.get("srt", "")
            if ext == "txt": raw=transcript.encode(); mime="text/plain; charset=utf-8"
            elif ext == "srt": raw=srt.encode(); mime="application/x-subrip; charset=utf-8"
            elif ext == "csv":
                output=io.StringIO(); writer=csv.writer(output); writer.writerow(["timestamp", "text"])
                for block in re.split(r"\n\s*\n", srt):
                    lines=block.splitlines()
                    if len(lines) >= 3: writer.writerow([lines[1].split(" --> ")[0], " ".join(lines[2:])])
                raw=output.getvalue().encode(); mime="text/csv; charset=utf-8"
            elif ext == "docx": raw=self.docx(transcript); mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            else: return self.send_json(404,{"error":"Result not found."})
            self.send_response(200); self.send_header("Content-Type",mime); self.send_header("Content-Disposition",f'attachment; filename="transcript.{ext}"'); self.send_header("Content-Length",str(len(raw))); self.end_headers(); self.wfile.write(raw); return
        file=WEB/("index.html" if p=="/" else p.lstrip("/"))
        if not file.is_file() or WEB not in file.resolve().parents: return self.send_json(404,{"error":"Not found."})
        raw=file.read_bytes(); self.send_response(200); self.send_header("Content-Type",mimetypes.guess_type(str(file))[0] or "application/octet-stream"); self.send_header("Content-Length",str(len(raw))); self.end_headers(); self.wfile.write(raw)
    def do_POST(self):
        p=urlparse(self.path).path; parts=p.split("/")
        try:
            if p=="/api/projects":
                payload=self.body(); project=self.manager.storage.create_project(payload.get("name", ""), payload.get("description", "")); return self.send_json(201,project)
            if p=="/api/sync/configure":
                payload=self.body(); return self.send_json(200,self.manager.storage.configure_google_drive(payload.get("root", "")))
            if p=="/api/sync/all":
                payload=self.body()
                if payload.get("enabled") and not self.manager.storage.sync_status().get("configured"):
                    raise ValidationError("Choose a Google Drive folder before enabling sync.")
                return self.send_json(200,{"updated":self.manager.storage.set_all_projects_sync(bool(payload.get("enabled")))})
            if p.startswith("/api/projects/") and p.endswith("/sync"):
                payload=self.body()
                if payload.get("enabled") and not self.manager.storage.sync_status().get("configured"):
                    raise ValidationError("Choose a Google Drive folder before enabling sync.")
                return self.send_json(200,self.manager.storage.set_project_sync(parts[3], bool(payload.get("enabled"))))
            if p=="/api/transcribe":
                payload=self.body(); urls=normalise_urls(payload.get("urls",[]) if isinstance(payload,dict) else []); project_id=payload.get("project_id"); language=payload.get("language", "en"); browser=payload.get("browser") or None; job=self.manager.create(urls, project_id, language, browser); return self.send_json(202,{"job_id":job.id,"count":len(urls),"project_id":project_id})
            if p=="/api/browser/open":
                payload=self.body(); browser=payload.get("browser"); url=normalise_urls([payload.get("url", "")])[0]
                if browser not in BROWSER_APPS: raise ValidationError("Choose Chrome, Firefox, Brave, or Edge for browser sign-in.")
                subprocess.Popen(["open", "-a", BROWSER_APPS[browser], url])
                return self.send_json(200,{"opened":True})
            if p=="/api/import":
                fields, files=self.multipart_files(); project_id=fields.get("project_id"); language=fields.get("language", "en")
                if not project_id: raise ValidationError("Choose a project before importing files.")
                saved=[self.manager.storage.save_import(name, data) for name, data in files]
                if not saved: raise ValidationError("Choose at least one local video or audio file.")
                job=self.manager.create_files(saved, project_id, language); return self.send_json(202,{"job_id":job.id,"count":len(saved),"project_id":project_id})
            if p.startswith("/api/projects/") and "/items/" in p:
                payload=self.body(); item=self.manager.storage.update_item(parts[3], parts[5], payload.get("transcript", "")); return self.send_json(200,item)
            if p.startswith("/api/jobs/") and p.endswith("/cancel"): return self.send_json(200,{"cancelled":self.manager.cancel_job(parts[3])})
            if p.startswith("/api/items/") and p.endswith("/cancel"): return self.send_json(200,{"cancelled":self.manager.cancel_item(parts[3])})
            self.send_json(404,{"error":"Not found."})
        except FileNotFoundError: self.send_json(404,{"error":"Project or transcript not found."})
        except (ValidationError, ValueError) as e: self.send_json(400,{"error":str(e)})
    def do_DELETE(self):
        p=urlparse(self.path).path; parts=p.split("/")
        if p.startswith("/api/projects/"):
            if "/items/" in p:
                try: self.manager.storage.delete_item(parts[3], parts[5]); return self.send_json(200,{"deleted":True})
                except (ValueError, FileNotFoundError): return self.send_json(404,{"error":"Transcript not found."})
            try: self.manager.storage.delete_project(parts[3]); return self.send_json(200,{"deleted":True})
            except (ValueError, FileNotFoundError): return self.send_json(404,{"error":"Project not found."})
        self.send_json(404,{"error":"Not found."})
    @staticmethod
    def project_markdown(project):
        chunks=[f"# {project['name']}", project.get("description", "")]
        for i, item in enumerate(project.get("items", []), 1):
            chunks.extend([f"## Source {i}: {item.get('title') or 'Untitled video'}", f"URL: {item.get('url','')}", "", item.get("transcript", "")])
        return "\n\n".join(x for x in chunks if x is not None) + "\n"
    @staticmethod
    def docx(text):
        escaped=(text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        document="".join(f"<w:p><w:r><w:t xml:space=\"preserve\">{line or ' '}</w:t></w:r></w:p>" for line in escaped.splitlines())
        content=f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>{document}<w:sectPr/></w:body></w:document>'
        out=io.BytesIO()
        with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
            z.writestr("[Content_Types].xml",'<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
            z.writestr("_rels/.rels",'<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
            z.writestr("word/document.xml",content)
        return out.getvalue()

def run(open_browser=True):
    Handler.manager=JobManager(); server=ThreadingHTTPServer(("127.0.0.1",0),Handler); url=f"http://127.0.0.1:{server.server_port}/"
    print(url,flush=True)
    if open_browser: webbrowser.open(url)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
if __name__=="__main__":
    parser=argparse.ArgumentParser(); parser.add_argument("--no-browser",action="store_true"); args=parser.parse_args(); run(not args.no_browser)
