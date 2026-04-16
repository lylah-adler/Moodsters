"""
app.py — Moodsters Game Builder Flask Backend
"""
import os
import uuid
import threading
from pathlib import Path

from flask import Flask, request, jsonify, render_template, send_file
from werkzeug.utils import secure_filename

from workflow import run_workflow, extract_pdf_text, encode_image
from game_generator import generate_game

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50 MB

# Ensure runtime dirs exist (Railway ephemeral filesystem)
UPLOAD_DIR  = Path(os.environ.get("UPLOAD_DIR",  "uploads"))
GAME_DIR    = Path(os.environ.get("GAME_DIR",    "generated_games"))
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
GAME_DIR.mkdir(parents=True,   exist_ok=True)

ALLOWED_EXT = {".pdf", ".jpg", ".jpeg", ".png", ".gif", ".webp"}

# In-memory job store  {job_id: {...}}
jobs: dict = {}


# ── Health check ──────────────────────────────────────────────────────────────
@app.route("/healthz")
def healthz():
    """Railway healthcheck endpoint — must respond quickly."""
    return jsonify({"status": "ok"}), 200


# ── Main UI ───────────────────────────────────────────────────────────────────
@app.route("/")
def index():
    return render_template("index.html")


# ── Helpers ───────────────────────────────────────────────────────────────────
def allowed(filename: str) -> bool:
    return Path(filename).suffix.lower() in ALLOWED_EXT


def _run_job(job_id, api_key, asset_text, image_b64, image_type):
    try:
        jobs[job_id]["status"] = "running"

        def progress(step_num, label):
            jobs[job_id]["step"]  = step_num
            jobs[job_id]["label"] = label

        result = run_workflow(
            api_key=api_key,
            asset_text=asset_text,
            image_b64=image_b64,
            image_type=image_type,
            progress_cb=progress,
        )

        jobs[job_id].update({"step": 6, "label": "Generating game code…"})

        game_html = generate_game(api_key, result["s3"], result["s4"], result["s5"])
        game_path = GAME_DIR / f"{job_id}.html"
        game_path.write_text(game_html, encoding="utf-8")

        jobs[job_id].update({
            "status": "done",
            "step":    7,
            "label":   "Complete!",
            "result":  result,
            "game_id": job_id,
        })

    except Exception as exc:
        import traceback
        jobs[job_id].update({
            "status": "error",
            "error":  str(exc),
            "detail": traceback.format_exc(),
        })


# ── API routes ────────────────────────────────────────────────────────────────
@app.route("/generate", methods=["POST"])
def generate():
    api_key = request.form.get("api_key", "").strip()
    if not api_key:
        return jsonify({"error": "OpenAI API key is required."}), 400

    asset_text = image_b64 = image_type = None

    if request.form.get("text_input", "").strip():
        asset_text = request.form["text_input"].strip()

    elif "file" in request.files and request.files["file"].filename:
        f = request.files["file"]
        if not allowed(f.filename):
            return jsonify({"error": "Unsupported file type. Use PDF, JPG, or PNG."}), 400
        fname     = secure_filename(f.filename)
        save_path = UPLOAD_DIR / fname
        f.save(save_path)
        ext = Path(fname).suffix.lower()
        if ext == ".pdf":
            asset_text = extract_pdf_text(str(save_path))
        else:
            image_b64, image_type = encode_image(str(save_path))
    else:
        return jsonify({"error": "Provide a file or text description."}), 400

    job_id = str(uuid.uuid4())
    jobs[job_id] = {"status": "queued", "step": 0, "label": "Starting…"}
    threading.Thread(
        target=_run_job,
        args=(job_id, api_key, asset_text, image_b64, image_type),
        daemon=True,
    ).start()

    return jsonify({"job_id": job_id})


@app.route("/status/<job_id>")
def status(job_id):
    job = jobs.get(job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404
    # Don't send detail traceback to client in production
    return jsonify({k: v for k, v in job.items() if k != "detail"})


@app.route("/preview/<game_id>")
def preview(game_id):
    safe   = secure_filename(game_id + ".html")
    path   = GAME_DIR / safe
    if not path.exists():
        return "Game not found", 404
    return send_file(path, mimetype="text/html")


@app.route("/download/<game_id>")
def download(game_id):
    safe = secure_filename(game_id + ".html")
    path = GAME_DIR / safe
    if not path.exists():
        return "Game not found", 404
    return send_file(path, as_attachment=True,
                     download_name="moodsters_game.html",
                     mimetype="text/html")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
