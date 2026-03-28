"""
app.py — Agentic Animator Web Server

Full browser-based studio for the agentic frame-by-frame animator.
"""

from __future__ import annotations

import json
import os
import queue
import shutil
import sys
import threading
import uuid
from datetime import datetime
from pathlib import Path

from flask import (Flask, Response, abort, jsonify,
                   render_template, request, send_file, url_for)

# ── Add project root to path ──────────────────────────────────────────────
sys.path.insert(0, str(Path(__file__).parent))

from engine.pipeline import run_pipeline

# ── Config ────────────────────────────────────────────────────────────────
BASE_DIR   = Path(__file__).parent
JOBS_DIR   = BASE_DIR / "static" / "output"
JOBS_DIR.mkdir(parents=True, exist_ok=True)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024  # 10MB for JSON

# ── Job store ─────────────────────────────────────────────────────────────
JOBS: dict[str, dict] = {}
JOB_QUEUES: dict[str, queue.Queue] = {}
JOBS_LOCK = threading.Lock()

STYLES  = ["anime", "comic", "sketch", "realistic"]
PRESETS = {
    "Jab":                  "throw a jab",
    "Cross":                "throw a cross",
    "Jab-Cross":            "jab cross combination",
    "Roundhouse Kick":      "roundhouse kick",
    "Elbow Strike":         "elbow strike",
    "Knee Strike":          "knee strike",
    "Uppercut":             "uppercut",
    "Full Combo":           "full combo jab cross kick",
    "High Block":           "high block defensive",
    "Low Block":            "low block sweep defense",
    "Training Sequence":    "jab cross roundhouse kick elbow sequence",
    "Fight Sequence":       "jab cross uppercut roundhouse kick full combo",
    "Defence & Counter":    "high block low block jab cross counter",
}


def _new_job(params: dict) -> str:
    jid = str(uuid.uuid4())[:8]
    with JOBS_LOCK:
        JOBS[jid] = {
            "id":           jid,
            "status":       "queued",
            "progress_log": [],
            "result":       None,
            "error":        None,
            "created_at":   datetime.utcnow().isoformat(),
            "params":       params,
        }
        JOB_QUEUES[jid] = queue.Queue()
    return jid


def _run_job(jid: str, prompt: str, style: str, fps: int, output_dir: Path):
    q = JOB_QUEUES[jid]

    def log(msg: str):
        with JOBS_LOCK:
            JOBS[jid]["progress_log"].append(msg)
        q.put(msg)

    with JOBS_LOCK:
        JOBS[jid]["status"] = "running"

    try:
        result = run_pipeline(
            prompt=prompt,
            output_dir=output_dir,
            style=style,
            fps=fps,
            progress_cb=log,
        )
        with JOBS_LOCK:
            JOBS[jid]["status"] = "done"
            JOBS[jid]["result"] = result
        log("__DONE__")
    except Exception as exc:
        import traceback
        err = traceback.format_exc()
        with JOBS_LOCK:
            JOBS[jid]["status"] = "error"
            JOBS[jid]["error"]  = err
        log(f"__ERROR__:{str(exc)}")
    finally:
        q.put(None)


# ── Routes ────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    with JOBS_LOCK:
        history = [
            {
                "id":         jid,
                "status":     j["status"],
                "created_at": j["created_at"],
                "params":     j.get("params", {}),
            }
            for jid, j in sorted(
                JOBS.items(), key=lambda x: x[1]["created_at"], reverse=True
            )[:15]
        ]
    return render_template("index.html",
                           styles=STYLES,
                           presets=PRESETS,
                           history=history)


@app.route("/job/<jid>")
def job_page(jid: str):
    with JOBS_LOCK:
        job = JOBS.get(jid)
    if not job:
        abort(404)
    return render_template("job.html", job=job, jid=jid)


@app.route("/api/create", methods=["POST"])
def api_create():
    data   = request.get_json(silent=True) or {}
    prompt = data.get("prompt", "").strip()
    style  = data.get("style",  "anime")
    fps    = int(data.get("fps", 24))

    if not prompt:
        return jsonify({"error": "prompt is required"}), 400
    if style not in STYLES:
        style = "anime"
    fps = max(12, min(30, fps))

    params  = {"prompt": prompt, "style": style, "fps": fps}
    jid     = _new_job(params)
    out_dir = JOBS_DIR / jid
    out_dir.mkdir(parents=True, exist_ok=True)

    t = threading.Thread(
        target=_run_job,
        args=(jid, prompt, style, fps, out_dir),
        daemon=True,
    )
    t.start()

    return jsonify({"job_id": jid, "redirect": url_for("job_page", jid=jid)})


@app.route("/api/progress/<jid>")
def api_progress(jid: str):
    with JOBS_LOCK:
        if jid not in JOBS:
            abort(404)
        q          = JOB_QUEUES.get(jid)
        status     = JOBS[jid]["status"]
        existing   = list(JOBS[jid]["progress_log"])

    def stream():
        for line in existing:
            yield f"data: {json.dumps({'msg': line})}\n\n"

        if status in ("done", "error") or q is None:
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

    return Response(
        stream(),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.route("/api/status/<jid>")
def api_status(jid: str):
    with JOBS_LOCK:
        job = JOBS.get(jid)
    if not job:
        abort(404)

    resp = {
        "id":         jid,
        "status":     job["status"],
        "error":      job.get("error"),
        "created_at": job["created_at"],
        "params":     job.get("params", {}),
    }

    if job["status"] == "done" and job.get("result"):
        res = job["result"]

        def web(p: str) -> str:
            try:
                return "/static/output/" + str(Path(p).relative_to(JOBS_DIR)).replace("\\", "/")
            except ValueError:
                return p

        resp["result"] = {
            "video":        web(res["video"])      if res.get("video")    else None,
            "plan_json":    web(res["plan_json"])  if res.get("plan_json") else None,
            "thumbnails":   [web(t) for t in res.get("thumbnails", [])],
            "total_frames": res.get("total_frames", 0),
            "duration_sec": res.get("duration_sec", 0),
            "fps":          res.get("fps", 24),
            "plan":         res.get("plan", {}),
            "probe":        res.get("probe", {}),
        }

    return jsonify(resp)


@app.route("/api/jobs")
def api_jobs():
    with JOBS_LOCK:
        jobs = [
            {"id": jid, "status": j["status"],
             "created_at": j["created_at"], "params": j.get("params", {})}
            for jid, j in sorted(JOBS.items(), key=lambda x: x[1]["created_at"], reverse=True)
        ]
    return jsonify(jobs)


@app.route("/api/download/<jid>/video")
def api_download_video(jid: str):
    with JOBS_LOCK:
        job = JOBS.get(jid)
    if not job or job["status"] != "done":
        abort(404)
    path = Path(job["result"]["video"])
    if not path.exists():
        abort(404)
    return send_file(path, as_attachment=True,
                     download_name=f"animation_{jid}.mp4", mimetype="video/mp4")


@app.route("/api/download/<jid>/plan")
def api_download_plan(jid: str):
    with JOBS_LOCK:
        job = JOBS.get(jid)
    if not job or job["status"] != "done":
        abort(404)
    path = Path(job["result"]["plan_json"])
    if not path.exists():
        abort(404)
    return send_file(path, as_attachment=True,
                     download_name=f"plan_{jid}.json", mimetype="application/json")


@app.route("/api/delete/<jid>", methods=["DELETE"])
def api_delete(jid: str):
    with JOBS_LOCK:
        if jid not in JOBS:
            abort(404)
        if JOBS[jid]["status"] == "running":
            return jsonify({"error": "Cannot delete a running job"}), 400
        del JOBS[jid]
        JOB_QUEUES.pop(jid, None)
    d = JOBS_DIR / jid
    if d.exists():
        shutil.rmtree(d, ignore_errors=True)
    return jsonify({"deleted": jid})


# ── Entry point ───────────────────────────────────────────────────────────
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 7860))
    print(f"\n🎬 Agentic Animator running → http://0.0.0.0:{port}\n")
    app.run(host="0.0.0.0", port=port, debug=False, threaded=True)
