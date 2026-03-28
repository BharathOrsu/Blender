"""
app.py — Flask web server for the Live Story Animator.

Features:
  • Full web UI with drag-and-drop image upload
  • Real-time Server-Sent Events (SSE) progress stream
  • Scene preset selector (martial arts, hero journey, training montage, custom)
  • Style selector (cinematic, anime, documentary, comic, dream)
  • Resolution selector (720p, 1080p, 480p)
  • Per-scene camera motion editor
  • JSON storyboard viewer & download
  • Video playback in-browser
  • Job history (last N jobs)
  • REST API endpoints for headless / CLI use
"""

from __future__ import annotations

import json
import os
import queue
import shutil
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path

from flask import (Flask, Response, abort, jsonify, redirect,
                   render_template, request, send_file, url_for)

from core.animator import (
    CAMERA_MOTIONS, PRESET_SCENES, STYLE_FILTERS,
    build_story, render_animation,
)

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

BASE_DIR = Path(__file__).parent
UPLOAD_DIR = BASE_DIR / "static" / "uploads"
JOBS_DIR = BASE_DIR / "static" / "output"
ALLOWED_EXT = {".png", ".jpg", ".jpeg", ".webp"}
MAX_UPLOAD_MB = 30
MAX_HISTORY = 20

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
JOBS_DIR.mkdir(parents=True, exist_ok=True)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_MB * 1024 * 1024

# ---------------------------------------------------------------------------
# In-memory job store
# ---------------------------------------------------------------------------

# job_id -> {status, progress_log, result, created_at, params}
JOBS: dict[str, dict] = {}
# job_id -> queue.Queue[str|None]  (None = sentinel / done)
JOB_QUEUES: dict[str, queue.Queue] = {}
JOBS_LOCK = threading.Lock()


def _new_job(params: dict) -> str:
    jid = str(uuid.uuid4())[:8]
    with JOBS_LOCK:
        JOBS[jid] = {
            "id": jid,
            "status": "queued",
            "progress_log": [],
            "result": None,
            "error": None,
            "created_at": datetime.utcnow().isoformat(),
            "params": params,
        }
        JOB_QUEUES[jid] = queue.Queue()
    return jid


def _run_job(jid: str, story_spec, output_dir: Path, resolution: str, fps: int, crossfade: bool):
    q = JOB_QUEUES[jid]

    def log(msg: str):
        with JOBS_LOCK:
            JOBS[jid]["progress_log"].append(msg)
        q.put(msg)

    with JOBS_LOCK:
        JOBS[jid]["status"] = "running"

    try:
        result = render_animation(
            story=story_spec,
            output_dir=output_dir,
            resolution=resolution,
            fps=fps,
            crossfade=crossfade,
            progress_cb=log,
        )
        with JOBS_LOCK:
            JOBS[jid]["status"] = "done"
            JOBS[jid]["result"] = result
        log(f"__DONE__:{jid}")
    except Exception as exc:
        err = str(exc)
        with JOBS_LOCK:
            JOBS[jid]["status"] = "error"
            JOBS[jid]["error"] = err
        log(f"__ERROR__:{err}")
    finally:
        q.put(None)  # sentinel

# ---------------------------------------------------------------------------
# Routes — Pages
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    history = []
    with JOBS_LOCK:
        for jid, job in sorted(JOBS.items(), key=lambda x: x[1]["created_at"], reverse=True)[:MAX_HISTORY]:
            history.append({
                "id": jid,
                "status": job["status"],
                "created_at": job["created_at"],
                "params": job.get("params", {}),
            })
    return render_template(
        "index.html",
        presets=list(PRESET_SCENES.keys()),
        styles=list(STYLE_FILTERS.keys()),
        cameras=list(CAMERA_MOTIONS.keys()),
        history=history,
    )


@app.route("/job/<jid>")
def job_page(jid: str):
    with JOBS_LOCK:
        job = JOBS.get(jid)
    if not job:
        abort(404)
    return render_template("job.html", job=job, jid=jid)


# ---------------------------------------------------------------------------
# Routes — API
# ---------------------------------------------------------------------------

@app.route("/api/create", methods=["POST"])
def api_create():
    """
    Create a new animation job.
    Expects multipart/form-data with:
      image      — reference image file
      prompt     — text prompt
      duration   — int seconds (default 20)
      style      — cinematic|anime|documentary|comic|dream
      preset     — martial_arts|hero_journey|training_montage|custom
      resolution — 1280x720|1920x1080|854x480
      fps        — 24|30
      crossfade  — true|false
      title      — optional title
      scenes     — JSON array of scene dicts (only for preset=custom)
    """
    # --- Image upload ---
    if "image" not in request.files or request.files["image"].filename == "":
        return jsonify({"error": "No image uploaded"}), 400

    img_file = request.files["image"]
    ext = Path(img_file.filename).suffix.lower()
    if ext not in ALLOWED_EXT:
        return jsonify({"error": f"Unsupported image type: {ext}"}), 400

    upload_name = f"{uuid.uuid4().hex}{ext}"
    img_save_path = UPLOAD_DIR / upload_name
    img_file.save(img_save_path)

    # --- Params ---
    prompt     = request.form.get("prompt", "Create a cinematic animation from the reference image.")
    duration   = int(request.form.get("duration", 20))
    style      = request.form.get("style", "cinematic")
    preset     = request.form.get("preset", "martial_arts")
    resolution = request.form.get("resolution", "1280x720")
    fps        = int(request.form.get("fps", 24))
    crossfade  = request.form.get("crossfade", "true").lower() == "true"
    title      = request.form.get("title", "").strip() or None

    custom_scenes = None
    if preset == "custom":
        raw = request.form.get("scenes", "[]")
        try:
            custom_scenes = json.loads(raw)
        except Exception:
            return jsonify({"error": "Invalid scenes JSON"}), 400

    params = dict(prompt=prompt, duration=duration, style=style,
                  preset=preset, resolution=resolution, fps=fps,
                  crossfade=crossfade, title=title)
    jid = _new_job(params)
    output_dir = JOBS_DIR / jid
    output_dir.mkdir(parents=True, exist_ok=True)

    story_spec = build_story(
        prompt=prompt,
        image_path=str(img_save_path),
        duration=duration,
        style=style,
        preset=preset,
        custom_scenes=custom_scenes,
        title=title,
    )

    t = threading.Thread(
        target=_run_job,
        args=(jid, story_spec, output_dir, resolution, fps, crossfade),
        daemon=True,
    )
    t.start()

    return jsonify({"job_id": jid, "redirect": url_for("job_page", jid=jid)})


@app.route("/api/progress/<jid>")
def api_progress(jid: str):
    """Server-Sent Events stream for job progress."""
    with JOBS_LOCK:
        if jid not in JOBS:
            abort(404)
        q = JOB_QUEUES.get(jid)
        # If job already done, stream existing log then close
        job_status = JOBS[jid]["status"]
        existing_log = list(JOBS[jid]["progress_log"])

    def stream():
        # Replay existing log
        for line in existing_log:
            yield f"data: {json.dumps({'msg': line})}\n\n"

        if job_status in ("done", "error") or q is None:
            yield f"data: {json.dumps({'msg': '__STREAM_END__'})}\n\n"
            return

        while True:
            try:
                msg = q.get(timeout=30)
            except queue.Empty:
                yield f"data: {json.dumps({'msg': '__KEEPALIVE__'})}\n\n"
                continue
            if msg is None:
                yield f"data: {json.dumps({'msg': '__STREAM_END__'})}\n\n"
                break
            yield f"data: {json.dumps({'msg': msg})}\n\n"

    return Response(stream(), mimetype="text/event-stream",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.route("/api/status/<jid>")
def api_status(jid: str):
    with JOBS_LOCK:
        job = JOBS.get(jid)
    if not job:
        abort(404)
    resp = {
        "id": jid,
        "status": job["status"],
        "error": job.get("error"),
        "created_at": job["created_at"],
    }
    if job["status"] == "done" and job.get("result"):
        res = job["result"]
        # Build web-accessible paths
        def web(p):
            try:
                return "/" + str(Path(p).relative_to(BASE_DIR / "static")).replace("\\", "/")
            except ValueError:
                return p

        resp["result"] = {
            "final_video": web(res["final_video"]) if res.get("final_video") else None,
            "story_json":  web(res["story_json"])  if res.get("story_json")  else None,
            "storyboard_json": web(res["storyboard_json"]) if res.get("storyboard_json") else None,
            "clips":       [web(c) for c in res.get("clips", [])],
            "thumbnails":  [web(t) for t in res.get("thumbnails", [])],
            "probe":       res.get("probe", {}),
        }
    return jsonify(resp)


@app.route("/api/jobs")
def api_jobs():
    with JOBS_LOCK:
        jobs = [
            {"id": jid, "status": j["status"], "created_at": j["created_at"]}
            for jid, j in sorted(JOBS.items(), key=lambda x: x[1]["created_at"], reverse=True)
        ]
    return jsonify(jobs)


@app.route("/api/download/<jid>/video")
def api_download_video(jid: str):
    with JOBS_LOCK:
        job = JOBS.get(jid)
    if not job or job["status"] != "done" or not job.get("result"):
        abort(404)
    path = Path(job["result"]["final_video"])
    if not path.exists():
        abort(404)
    return send_file(path, as_attachment=True, download_name=f"animation_{jid}.mp4")


@app.route("/api/download/<jid>/story")
def api_download_story(jid: str):
    with JOBS_LOCK:
        job = JOBS.get(jid)
    if not job or job["status"] != "done" or not job.get("result"):
        abort(404)
    path = Path(job["result"]["story_json"])
    if not path.exists():
        abort(404)
    return send_file(path, as_attachment=True, download_name=f"story_{jid}.json")


@app.route("/api/delete/<jid>", methods=["DELETE"])
def api_delete_job(jid: str):
    with JOBS_LOCK:
        if jid not in JOBS:
            abort(404)
        if JOBS[jid]["status"] == "running":
            return jsonify({"error": "Cannot delete a running job"}), 400
        del JOBS[jid]
        JOB_QUEUES.pop(jid, None)
    job_dir = JOBS_DIR / jid
    if job_dir.exists():
        shutil.rmtree(job_dir, ignore_errors=True)
    return jsonify({"deleted": jid})


# ---------------------------------------------------------------------------
# Static fallback for serving output files directly
# ---------------------------------------------------------------------------

@app.route("/static/output/<path:filename>")
def serve_output(filename):
    return send_file(JOBS_DIR / filename)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 7860))
    print(f"\n🎬 Live Story Animator running at http://0.0.0.0:{port}\n")
    app.run(host="0.0.0.0", port=port, debug=False, threaded=True)
