"""Subtle subtitle converter.

Upload an SRT, VTT, or ASS file and download it in another language.
Timestamps stay the same. Only the spoken lines are translated.
"""

from __future__ import annotations

import threading
import uuid
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from subtitles import SubtitleDoc, output_name, parse_subtitle, render_subtitle, split_translatable
from translator import detect_language, list_languages, translate_text

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
TEMP_DIR = BASE_DIR / ".jobs"
TEMP_DIR.mkdir(exist_ok=True)

MAX_BYTES = 5 * 1024 * 1024

app = FastAPI(title="Subtle subtitle converter")

_jobs: dict[str, dict] = {}
_jobs_lock = threading.Lock()


@app.get("/api/languages")
def languages() -> JSONResponse:
    try:
        items = list_languages()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return JSONResponse({"languages": items})


@app.post("/api/jobs")
async def create_job(
    file: UploadFile = File(...),
    source: str = Form(...),
    target: str = Form(...),
) -> JSONResponse:
    filename = Path(file.filename or "subtitles.srt").name
    if not filename.lower().endswith((".srt", ".vtt", ".ass", ".ssa")):
        raise HTTPException(status_code=400, detail="Upload an .srt, .vtt, .ass, or .ssa file.")
    payload = await file.read()
    if not payload:
        raise HTTPException(status_code=400, detail="That file is empty.")
    if len(payload) > MAX_BYTES:
        raise HTTPException(status_code=400, detail="Subtitle file is larger than 5 MB.")
    try:
        raw = payload.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=400, detail="File must be UTF-8 text.") from exc
    try:
        doc = parse_subtitle(raw, filename)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    source_code = source.strip().lower()
    target_code = target.strip().lower()
    if source_code == "auto":
        sample = "\n".join(cue.text for cue in doc.cues[:40])
        try:
            source_code = detect_language(sample)
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=400, detail=f"Could not detect the language. Pick one. ({exc})") from exc
    if source_code == target_code:
        raise HTTPException(status_code=400, detail="Source and target language are the same.")

    job_id = uuid.uuid4().hex
    record = {
        "id": job_id,
        "status": "queued",
        "done": 0,
        "total": len(doc.cues),
        "message": "Starting…",
        "filename": output_name(filename, target_code),
        "source": source_code,
        "error": "",
    }
    with _jobs_lock:
        _jobs[job_id] = record

    thread = threading.Thread(
        target=_run_job,
        args=(job_id, doc, source_code, target_code),
        daemon=True,
    )
    thread.start()
    return JSONResponse({"id": job_id, "source": source_code, "total": len(doc.cues)})


@app.get("/api/jobs/{job_id}")
def job_status(job_id: str) -> JSONResponse:
    record = _get_job(job_id)
    return JSONResponse(
        {
            "id": job_id,
            "status": record["status"],
            "done": record["done"],
            "total": record["total"],
            "message": record["message"],
            "filename": record["filename"],
            "source": record["source"],
            "error": record["error"],
        }
    )


@app.get("/api/jobs/{job_id}/download")
def job_download(job_id: str) -> FileResponse:
    record = _get_job(job_id)
    if record["status"] != "done":
        raise HTTPException(status_code=409, detail="Translation is not finished yet.")
    path = TEMP_DIR / f"{job_id}.txt"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Translated file is no longer on disk.")
    return FileResponse(path, filename=record["filename"], media_type="text/plain; charset=utf-8")


def _get_job(job_id: str) -> dict:
    with _jobs_lock:
        record = _jobs.get(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Unknown job.")
    return record


def _update(job_id: str, **fields: object) -> None:
    with _jobs_lock:
        if job_id in _jobs:
            _jobs[job_id].update(fields)


def _run_job(job_id: str, doc: SubtitleDoc, source: str, target: str) -> None:
    try:
        _update(job_id, status="running", message="Preparing the language package…")
        for index, cue in enumerate(doc.cues, start=1):
            cue.text = _translate_cue(cue.text, source, target)
            _update(
                job_id,
                done=index,
                message=f"Translating line {index} of {len(doc.cues)}…",
            )
        out_path = TEMP_DIR / f"{job_id}.txt"
        out_path.write_text(render_subtitle(doc), encoding="utf-8")
        _update(job_id, status="done", message="Ready to download.")
    except Exception as exc:  # noqa: BLE001
        _update(job_id, status="error", error=str(exc), message="Translation failed.")


def _translate_cue(text: str, source: str, target: str) -> str:
    pieces: list[str] = []
    for part, should_translate in split_translatable(text):
        if not should_translate or not part.strip():
            pieces.append(part)
            continue
        pieces.append(translate_text(part, source, target))
    return "".join(pieces)


app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
