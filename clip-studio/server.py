"""Run osave Clip Studio locally with: python server.py"""
import json
import mimetypes
import os
import re
import shutil
import subprocess
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from clipping import make_captions, suggest_clips, valid_interval, valid_montage, valid_settings, plan_montage, plan_visual_montage

ROOT = Path(__file__).resolve().parent
DATA = ROOT / ".osave-data"
DATA.mkdir(exist_ok=True)
MAX_BYTES = 2 * 1024**3
VIDEOS = {}
JOBS = {}
LOCK = threading.Lock()
WORKER = threading.Semaphore(1)
STATIC = {"/": "index.html", "/index.html": "index.html", "/app.js": "app.js", "/style.css": "style.css"}
MODEL = None


def new_id():
    return uuid.uuid4().hex


def run_ffmpeg(args, cwd=None):
    result = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args],
                            cwd=cwd, capture_output=True, text=True, timeout=7200)
    if result.returncode:
        raise RuntimeError(result.stderr[-1200:] or "FFmpeg could not process the video.")


def job_update(job_id, **fields):
    with LOCK:
        JOBS[job_id].update(fields)


def detect_visual_changes(source):
    try:
        result = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(source),
                                 "-an", "-vf", "scale=320:-2,select='gt(scene,0.35)',showinfo",
                                 "-f", "null", os.devnull], capture_output=True, text=True, timeout=7200)
    except (OSError, subprocess.TimeoutExpired):
        return []
    if result.returncode:
        return []
    return [float(t) for t in re.findall(r"pts_time:([\d.]+)", result.stderr)]


def run_job(job_id, fn):
    try:
        with WORKER:
            job_update(job_id, status="running")
            result = fn(job_id)
            job_update(job_id, status="done", result=result)
    except Exception as exc:
        job_update(job_id, status="error", error=str(exc))


def start_job(fn):
    job_id = new_id()
    with LOCK:
        JOBS[job_id] = {"id": job_id, "status": "queued", "phase": "Waiting"}
    threading.Thread(target=run_job, args=(job_id, fn), daemon=True).start()
    return job_id


def build_plan(job_id, source, target, count):
    path = source.parent / "analysis.json"
    analysis = json.loads(path.read_text(encoding="utf-8"))
    duration = analysis["duration"]
    montage = plan_montage(analysis["segments"], duration, target, count)
    basis = "speech"
    if len(montage) < count:
        job_update(job_id, phase="Looking for visual scene changes")
        if "cuts" not in analysis:
            analysis["cuts"] = detect_visual_changes(source)
            path.write_text(json.dumps(analysis, ensure_ascii=False), encoding="utf-8")
        visual = plan_visual_montage(analysis["cuts"], duration, target, count)
        if len(visual) > len(montage):
            montage, basis = visual, "visual"
    return {"montage": montage, "montage_basis": basis, "duration": duration}


def video_filter(layout, resolution):
    width, height = (720, 1280) if resolution == "720" else (1080, 1920)
    if layout == "crop":
        return f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},setsar=1"
    return f"scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1"


def analyze(video_id, target=30, count=3):
    def task(job_id):
        global MODEL
        source = VIDEOS[video_id]
        folder = source.parent
        job_update(job_id, phase="Extracting audio")
        audio = folder / "audio.wav"
        run_ffmpeg(["-i", str(source), "-vn", "-ac", "1", "-ar", "16000", str(audio)])
        job_update(job_id, phase="Loading speech model (first use downloads it)")
        try:
            from faster_whisper import WhisperModel
        except ImportError:
            raise RuntimeError("Install dependencies with: python -m pip install -r requirements.txt")
        if MODEL is None:
            MODEL = WhisperModel(os.environ.get("OSAVE_MODEL", "tiny"), device="cpu", compute_type="int8")
        job_update(job_id, phase="Transcribing speech")
        stream, info = MODEL.transcribe(str(audio), vad_filter=True, beam_size=1)
        segments = []
        for s in stream:
            segments.append({"start": float(s.start), "end": float(s.end), "text": s.text.strip()})
        duration = float(info.duration)
        clips = suggest_clips(segments)
        (folder / "analysis.json").write_text(json.dumps({"duration": duration, "segments": segments}, ensure_ascii=False), encoding="utf-8")
        return {"language": info.language, "clips": clips, **build_plan(job_id, source, target, count)}
    return task


def render(video_id, start, end, layout, captions, resolution="720"):
    def task(job_id):
        source = VIDEOS[video_id]
        analysis = json.loads((source.parent / "analysis.json").read_text(encoding="utf-8"))
        if not valid_interval(start, end, analysis["duration"]):
            raise ValueError("Choose a valid clip between 1 and 120 seconds.")
        folder = DATA / job_id
        folder.mkdir()
        vf = video_filter(layout, resolution)
        if captions:
            (folder / "captions.ass").write_text(make_captions(analysis["segments"], start, end), encoding="utf-8")
            vf += ",subtitles=captions.ass"
        job_update(job_id, phase="Rendering vertical clip")
        run_ffmpeg(["-ss", str(start), "-i", str(source), "-t", str(end-start),
                    "-vf", vf, "-r", "30", "-c:v", "libx264", "-preset", "ultrafast",
                    "-crf", "25", "-threads", "2", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", "clip.mp4"], cwd=folder)
        return {"download": f"/api/jobs/{job_id}/download"}
    return task


def render_montage(video_id, ranges, layout, captions, resolution="720"):
    def task(job_id):
        source = VIDEOS[video_id]
        analysis = json.loads((source.parent / "analysis.json").read_text(encoding="utf-8"))
        if not valid_montage(ranges, analysis["duration"]):
            raise ValueError("Choose 2–6 non-overlapping moments, up to 120 seconds total.")
        folder = DATA / job_id
        folder.mkdir()
        base = video_filter(layout, resolution)
        names = []
        for i, part in enumerate(ranges):
            start, end = float(part["start"]), float(part["end"])
            vf = base
            if captions:
                subtitle = f"captions{i}.ass"
                (folder / subtitle).write_text(make_captions(analysis["segments"], start, end), encoding="utf-8")
                vf += ",subtitles=" + subtitle
            name = f"part{i}.mp4"
            job_update(job_id, phase=f"Rendering moment {i+1} of {len(ranges)}")
            run_ffmpeg(["-ss", str(start), "-i", str(source), "-t", str(end-start),
                        "-map", "0:v:0", "-map", "0:a:0?", "-vf", vf, "-r", "30",
                        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "25", "-threads", "2",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2", name], cwd=folder)
            names.append(name)
        (folder / "parts.txt").write_text("".join(f"file '{name}'\n" for name in names), encoding="utf-8")
        job_update(job_id, phase="Joining moments")
        run_ffmpeg(["-f", "concat", "-safe", "1", "-i", "parts.txt", "-c", "copy", "-movflags", "+faststart", "clip.mp4"], cwd=folder)
        return {"download": f"/api/jobs/{job_id}/download"}
    return task


class Handler(BaseHTTPRequestHandler):
    def send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_file(self, path, download=False):
        size = path.stat().st_size
        self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(str(path))[0] or "application/octet-stream")
        self.send_header("Content-Length", str(size))
        if download:
            self.send_header("Content-Disposition", 'attachment; filename="osave-clip.mp4"')
        self.end_headers()
        with path.open("rb") as f:
            shutil.copyfileobj(f, self.wfile)

    def do_GET(self):
        route = urlparse(self.path).path
        if route in STATIC:
            return self.send_file(ROOT / STATIC[route])
        if route == "/api/status":
            return self.send_json({"ffmpeg": bool(shutil.which("ffmpeg"))})
        parts = route.strip("/").split("/")
        if len(parts) in (3, 4) and parts[:2] == ["api", "jobs"]:
            job_id = parts[2]
            with LOCK:
                job = dict(JOBS[job_id]) if job_id in JOBS else None
            if not job:
                return self.send_json({"error": "Job not found."}, 404)
            if len(parts) == 4 and parts[3] == "download" and job["status"] == "done" and "download" in job.get("result", {}):
                return self.send_file(DATA / job_id / "clip.mp4", download=True)
            if len(parts) == 3:
                return self.send_json(job)
        self.send_json({"error": "Not found."}, 404)

    def do_POST(self):
        route = urlparse(self.path).path
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if route == "/api/upload":
                if not 0 < length <= MAX_BYTES:
                    return self.send_json({"error": "Select a video up to 2 GiB."}, 400)
                video_id = new_id()
                folder = DATA / video_id
                folder.mkdir()
                path = folder / "source.media"
                remaining = length
                with path.open("wb") as f:
                    while remaining:
                        chunk = self.rfile.read(min(1024 * 1024, remaining))
                        if not chunk:
                            raise ValueError("Upload ended early.")
                        f.write(chunk)
                        remaining -= len(chunk)
                VIDEOS[video_id] = path
                return self.send_json({"video_id": video_id})
            if not 0 < length <= 65536:
                raise ValueError("Invalid request size.")
            data = json.loads(self.rfile.read(length))
            video_id = data.get("video_id")
            if video_id not in VIDEOS:
                raise ValueError("Choose and upload a video first.")
            if route in ("/api/analyze", "/api/plan"):
                target, count = data.get("target_seconds", 30), data.get("moment_count", 3)
                if not valid_settings(target, count):
                    raise ValueError("Choose 10–120 seconds and 2–6 moments.")
                if route == "/api/analyze":
                    job_id = start_job(analyze(video_id, target, count))
                else:
                    source = VIDEOS[video_id]
                    job_id = start_job(lambda job: build_plan(job, source, target, count))
            elif route in ("/api/render", "/api/montage"):
                layout = data.get("layout", "fit")
                resolution = data.get("resolution", "720")
                if resolution not in ("720", "1080"):
                    raise ValueError("Choose 720 or 1080 vertical resolution.")
                if layout not in ("fit", "crop"):
                    raise ValueError("Choose fit or crop.")
                if route == "/api/montage":
                    ranges = data["ranges"]
                    if not isinstance(ranges, list) or not 2 <= len(ranges) <= 6:
                        raise ValueError("Choose 2–6 moments.")
                    job_id = start_job(render_montage(video_id, ranges, layout, bool(data.get("captions", True)), resolution))
                else:
                    start, end = float(data["start"]), float(data["end"])
                    job_id = start_job(render(video_id, start, end, layout, bool(data.get("captions", True)), resolution))
            else:
                return self.send_json({"error": "Not found."}, 404)
            self.send_json({"job_id": job_id})
        except (ValueError, KeyError, TypeError, OSError) as exc:
            self.send_json({"error": str(exc)}, 400)


if __name__ == "__main__":
    print("osave Clip Studio: http://127.0.0.1:8765", flush=True)
    if not shutil.which("ffmpeg"):
        print("FFmpeg was not found. Install it and restart this program.", flush=True)
    ThreadingHTTPServer(("127.0.0.1", 8765), Handler).serve_forever()
