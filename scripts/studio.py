import hashlib
import uuid
import json
import shutil
import subprocess
import io
from pathlib import Path
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import simpleSplit
import tempfile
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

from transcribe import PROJECT_ROOT, WHISPER_CPP_MODELS_DIR, transcribe_cpp

from engines import EXTRA, ROOT, install, recognize

PORT = 8765
HOST = f"127.0.0.1:{PORT}"
UI = PROJECT_ROOT / "studio"
models = {
    "tiny": [
        "75 MiB",
        "bd577a113a864445d4c299885e0cb97d4ba92b5f"
    ],
    "base": [
        "142 MiB",
        "465707469ff3a37a2b9b8d8f89f2f99de7299dac"
    ],
    "small": [
        "466 MiB",
        "55356645c2b361a969dfd0ef2c5a50d530afd8d5"
    ],
    "medium": [
        "1.5 GiB",
        "fd9727b6e1217c2f614f9b698455c4ffd82463b4"
    ],
    "large-v1": [
        "2.9 GiB",
        "b1caaf735c4cc1429223d5a74f0f4d0b9b59a299"
    ],
    "large-v2": [
        "2.9 GiB",
        "0f4c8e34f21cf1a914c59d8b3ce882345ad349d6"
    ],
    "large-v2-q5_0": [
        "1.1 GiB",
        "00e39f2196344e901b3a2bd5814807a769bd1630"
    ],
    "large-v3": [
        "2.9 GiB",
        "ad82bf6a9043ceed055076d0fd39f5f186ff8062"
    ],
    "large-v3-q5_0": [
        "1.1 GiB",
        "e6e2ed78495d403bef4b7cff42ef4aaadcfea8de"
    ],
    "large-v3-turbo": [
        "1.5 GiB",
        "4af2b29d7ec73d781377bfd1758ca957a807e941"
    ],
    "large-v3-turbo-q5_0": [
        "547 MiB",
        "e050f7970618a659205450ad97eb95a18d69c9ee"
    ]
}
models.update({"parakeet": ("643 MiB", ""), "vosk": ("91 MiB", "")})
lock = threading.Lock()
history = Path.home() / "Library/Application Support/LocalScribe/history.json"
runs = json.loads(history.read_text()) if history.exists() else []
speeds = {r["model"]: r["speed"] for r in reversed(runs)}

def export_document(body, fmt):
    if fmt == "docx":
        return subprocess.run(["textutil","-convert","docx","-format","txt","-encoding","UTF-8","-stdin","-stdout"],
                              input=body, capture_output=True, check=True).stdout
    stream = io.BytesIO()
    pdfmetrics.registerFont(TTFont("Arial","/System/Library/Fonts/Supplemental/Arial.ttf"))
    pdf = Canvas(stream,pagesize=(595,842))
    y = 790
    for line in body.decode().splitlines():
        for part in simpleSplit(line,"Arial",11,495) or [""]:
            if y < 50:
                pdf.showPage()
                y = 790
            pdf.setFont("Arial",11)
            pdf.drawString(50,y,part)
            y -= 16
    pdf.save()
    return stream.getvalue()


def path_for(name):
    if name in EXTRA:
        return ROOT / EXTRA[name][0]
    return WHISPER_CPP_MODELS_DIR / f"ggml-{name}.bin"

def download(name, report):
    if name in EXTRA:
        return install(name, report)
    dest = path_for(name)
    dest.parent.mkdir(parents=True, exist_ok=True)
    url = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/" + dest.name
    digest = hashlib.sha1()
    report(stage="download", done=0, total=0)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        part = dest.__class__(tmp) / dest.name
        with urllib.request.urlopen(url, timeout=60) as response, part.open("wb") as out:
            total = int(response.headers.get("Content-Length",0))
            while chunk := response.read(1024**2):
                out.write(chunk)
                digest.update(chunk)
                report(stage="download", done=out.tell(), total=total)
        if digest.hexdigest() != models[name][1]:
            raise ValueError("Model doğrulanamadı. Tekrar deneyin.")
        part.replace(dest)

class Studio(BaseHTTPRequestHandler):
    def send(self, data, mime="application/json", status=200):
        if not isinstance(data,bytes):
            data = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type",mime)
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.headers.get("Host") != HOST:
            return self.send_error(403)
        if self.path == "/history":
            return self.send(runs)
        if self.path == "/models":
            return self.send([dict(name=n,size=v[0],ready=path_for(n).exists(),
                                   speed=speeds.get(n)) for n,v in models.items()])
        if self.path in ("/","/b","/studio.js","/style.css"):
            file, mime = {"/studio.js":("studio.js","text/javascript"),
                          "/style.css":("style.css","text/css")}.get(self.path,("index.html","text/html"))
            return self.send((UI/file).read_bytes(),mime+"; charset=utf-8")
        self.send_error(404)

    def do_POST(self):
        if self.headers.get("Host") != HOST or self.headers.get("Origin") != "http://"+HOST:
            return self.send_error(403)
        url = urlparse(self.path)
        args = parse_qs(url.query)
        name = args.get("model",[""])[0]
        lang = args.get("lang",[""])[0]
        size = int(self.headers.get("Content-Length",0))
        if url.path in ("/pdf","/docx") and 0<size<=16000000:
            return self.send(export_document(self.rfile.read(size),url.path[1:]),"application/octet-stream")
        if url.path == "/download-model":
            if name not in models or size != 0:
                return self.send_error(400)
            if not lock.acquire(False):
                return self.send({"error":"Başka bir işlem sürüyor."},status=409)
            def emit(**event):
                self.wfile.write((json.dumps(event)+"\n").encode())
                self.wfile.flush()
            try:
                self.send_response(200)
                self.send_header("Content-Type","application/x-ndjson")
                self.end_headers()
                if not path_for(name).exists():
                    download(name,emit)
                emit(stage="ready")
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception as exc:
                emit(error=str(exc) if isinstance(exc,ValueError) else "İndirme başarısız. Bağlantıyı ve disk alanını kontrol edin.")
            finally:
                lock.release()
            return
        if url.path == "/remove-model":
            if name not in models or size != 0:
                return self.send_error(400)
            if not lock.acquire(False):
                return self.send({"error":"İşlem sürüyor. Bitince tekrar deneyin."},status=409)
            try:
                target = path_for(name)
                root = WHISPER_CPP_MODELS_DIR.parent
                if target.parent.is_symlink() or root.is_symlink() or target.is_symlink():
                    return self.send({"error":"Bağlantılı model silinemiyor."},status=400)
                trash = Path.home() / ".Trash"
                trash.mkdir(exist_ok=True, mode=0o700)
                if target.exists():
                    target.rename(trash / (uuid.uuid4().hex[:8]+"-"+target.name))
                return self.send({"removed":name})
            except OSError:
                return self.send({"error":"Model Çöp Sepeti’ne taşınamadı."},status=500)
            finally:
                lock.release()
        if url.path != "/run" or name not in models or lang not in "de en tr auto fr es it".split() or not 0<size<=4*1024**3:
            return self.send_error(400)
        if name in EXTRA and lang not in EXTRA[name][3].split():
            return self.send({"error":"Bu dil desteklenmiyor."},status=400)
        if not lock.acquire(False):
            return self.send({"error":"Başka bir işlem sürüyor."},status=409)
        def report(**event):
            self.wfile.write((json.dumps(event)+"\n").encode())
            self.wfile.flush()
        try:
            self.send_response(200)
            self.send_header("Content-Type","application/x-ndjson")
            self.end_headers()
            with tempfile.TemporaryDirectory() as tmp:
                audio = PROJECT_ROOT.__class__(tmp)/"input.media"
                with audio.open("wb") as out:
                    while size:
                        chunk = self.rfile.read(min(size,1024**2))
                        if not chunk:
                            return
                        out.write(chunk)
                        size -= len(chunk)
                if not path_for(name).exists():
                    if args.get("approve") != ["yes"]:
                        return report(error="Model indirmek için onay gerekiyor.")
                    download(name,report)
                    report(stage="ready")
                    time.sleep(1.5)
                report(stage="running")
                started = time.monotonic()
                result = (recognize if name in EXTRA else transcribe_cpp)(audio,name,lang)
                elapsed = time.monotonic()-started
                duration = float(subprocess.check_output([
                    "ffprobe","-v","error","-show_entries","format=duration",
                    "-of","csv=p=0",str(audio)
                ]).strip() or 0) if shutil.which("ffprobe") else 0
                stats = dict(model=name, date=int(time.time()), seconds=round(elapsed,2),
                             duration=round(duration,2), speed=round(duration/elapsed,2),
                             words=len(result["text"].split()))
                result["stats"] = stats
                if duration:
                    speeds[name] = stats["speed"]
                    runs.insert(0,stats)
                    history.parent.mkdir(parents=True,exist_ok=True)
                    pending = history.with_suffix(".tmp")
                    pending.write_text(json.dumps(runs))
                    pending.replace(history)
                result.pop("source_backend_output", None)
                report(result=result)
        except (BrokenPipeError,ConnectionResetError):
            pass
        except Exception as exc:
            print(exc)
            report(error=str(exc) if isinstance(exc,ValueError) else "İşlem tamamlanamadı. Bağlantıyı, disk alanını ve dosya biçimini kontrol edin.")
        finally:
            lock.release()

if __name__ == "__main__":
    import os
    server = ThreadingHTTPServer(("127.0.0.1",0 if os.getenv("STUDIO_APP") else PORT), Studio)
    HOST = f"127.0.0.1:{server.server_port}"
    print(HOST, flush=True)
    server.serve_forever()
