import logging
import os
import re
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Request, Response, status, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .config import (
    DATA_DIR,
    DEFAULT_CLIPS_COUNT,
    DEFAULT_HYPE_WORDS,
    DEFAULT_WEIGHTS,
    MAX_CLIP_LEN,
    MIN_CLIP_LEN,
    OUTPUTS_DIR,
    TEMPLATES_DIR,
    WHISPER_MODEL,
    WORK_DIR,
    check_ffmpeg_installed
)
from .db import (
    init_db,
    get_connection,
    create_clip,
    create_job,
    list_jobs,
    get_clip,
    get_clips_for_job,
    get_job,
    reset_interrupted_jobs,
    update_clip,
    update_job,
    record_visitor,
    get_admin_stats
)
from .jobs import run_pipeline
from .live_jobs import live_stream_manager
from .pipeline.captions import generate_clip_captions, load_template
from .pipeline.render import render_vertical_clip
from .llm import is_gemini_available, generate_short_metadata
from .youtube import (
    create_auth_url,
    disconnect_youtube,
    get_youtube_status,
    handle_oauth_callback,
    save_client_secret,
    upload_short_to_youtube,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S"
)
logger = logging.getLogger("gta_clipper.main")

app = FastAPI(
    title="GTA Clipper API",
    description="Automated AI-powered video clipping pipeline for TikTok, Reels and Shorts.",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.middleware("http")
async def track_visitors_middleware(request: Request, call_next):
    cf_ip = request.headers.get("cf-connecting-ip")
    x_forwarded = request.headers.get("x-forwarded-for")
    client_ip = cf_ip or (x_forwarded.split(",")[0].strip() if x_forwarded else None) or (request.client.host if request.client else None)

    if client_ip and client_ip not in ("127.0.0.1", "localhost", "::1"):
        user_agent = request.headers.get("user-agent", "Web Browser")[:120]
        country = request.headers.get("cf-ipcountry", "IN")
        try:
            record_visitor(client_ip, user_agent=user_agent, country=country)
        except Exception:
            pass

    response = await call_next(request)
    return response

# Startup routine
@app.on_event("startup")
def on_startup():
    init_db()
    ffmpeg_ok, ffmpeg_ver = check_ffmpeg_installed()
    if not ffmpeg_ok:
        logger.warning(
            "FFmpeg is NOT installed or not on PATH! "
            "Install on Windows: winget install Gyan.FFmpeg"
        )
    else:
        logger.info(f"FFmpeg verified: {ffmpeg_ver}")
    reset_interrupted_jobs()

# Request schemas
class CreateJobRequest(BaseModel):
    url: str = Field(..., description="YouTube/Twitch URL or local mp4 path")
    clips: int = Field(DEFAULT_CLIPS_COUNT, ge=1, le=20)
    min_len: float = Field(MIN_CLIP_LEN, ge=5.0, le=90.0)
    max_len: float = Field(MAX_CLIP_LEN, ge=10.0, le=120.0)
    template: str = Field("classic-white")
    use_llm: bool = Field(False)
    from_middle: bool = Field(False)
    section: Optional[str] = Field(None, description="Optional stream slice e.g. 00:05:00-00:15:00")
    whisper_model: str = Field(WHISPER_MODEL)
    quality: str = Field("hd", description="fast | hd | ultra")

class RerenderClipRequest(BaseModel):
    start: Optional[float] = None
    end: Optional[float] = None
    template: Optional[str] = None

class UpdateLayoutRequest(BaseModel):
    facecam_box: Optional[Dict[str, Any]] = None
    gameplay_box: Optional[Dict[str, Any]] = None

class StartLiveMonitorRequest(BaseModel):
    url: str = Field(..., description="YouTube Live stream URL or video ID")
    sensitivity: float = Field(2.5, ge=1.5, le=5.0)
    min_gap: float = Field(15.0, ge=10.0, le=300.0)
    clip_duration: float = Field(18.0, ge=10.0, le=120.0)

# Background job worker pool (1 dedicated worker on CPU prevents CPU thrashing and completes in ~20s)
_vod_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="VODWorker")
_active_job_ids = set()
_active_job_ids_lock = threading.Lock()
_job_futures: Dict[str, Any] = {}

def _run_job_worker(job_id: str, url: str, options: Dict[str, Any]):
    # Check if job was cancelled while waiting in queue
    job = get_job(job_id)
    if job and (job.get("status") == "failed" or job.get("stage") == "Cancelled"):
        logger.info(f"Skipping cancelled job {job_id}")
        _job_futures.pop(job_id, None)
        return

    with _active_job_ids_lock:
        _active_job_ids.add(job_id)
    try:
        run_pipeline(job_id=job_id, url_or_path=url, options=options)
    except Exception as e:
        logger.exception(f"Background worker error for job {job_id}: {e}")
    finally:
        with _active_job_ids_lock:
            _active_job_ids.discard(job_id)
        _job_futures.pop(job_id, None)

# ----------------- API ROUTES ----------------- #

ADMIN_SECRET_KEY = os.getenv("ADMIN_KEY", "ansh7").strip()

class AdminAuthRequest(BaseModel):
    key: str

@app.post("/api/admin/auth")
def admin_auth_route(req: AdminAuthRequest):
    if req.key.strip() == ADMIN_SECRET_KEY:
        return {"authenticated": True, "token": ADMIN_SECRET_KEY}
    raise HTTPException(status_code=401, detail="Invalid admin key")

@app.post("/api/admin/reset-analytics")
def admin_reset_analytics_route(request: Request):
    req_key = request.headers.get("x-admin-key")
    if req_key != ADMIN_SECRET_KEY:
        raise HTTPException(status_code=403, detail="Forbidden: Admin access only")
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM visitors")
        cursor.execute("DELETE FROM jobs")
        cursor.execute("DELETE FROM clips")
        conn.commit()
    logger.info("Admin reset all visitor, job, and clip analytics to 0.")
    return {"success": True, "message": "All analytics reset to 0."}

@app.get("/api/admin/stats")
def get_admin_live_stats_route(request: Request, key: Optional[str] = None):
    req_key = request.headers.get("x-admin-key") or key
    if req_key != ADMIN_SECRET_KEY:
        raise HTTPException(status_code=403, detail="Forbidden: Admin access only")
    return get_admin_stats()

COOKIES_FILE = DATA_DIR / "cookies.txt"

@app.get("/api/admin/cookies")
def get_admin_cookies_status(request: Request, key: Optional[str] = None):
    req_key = request.headers.get("x-admin-key") or key
    if req_key != ADMIN_SECRET_KEY:
        raise HTTPException(status_code=403, detail="Forbidden: Admin access only")
    if COOKIES_FILE.exists() and COOKIES_FILE.stat().st_size > 0:
        return {
            "has_cookies": True,
            "size": COOKIES_FILE.stat().st_size,
            "updated_at": datetime.fromtimestamp(COOKIES_FILE.stat().st_mtime, tz=timezone.utc).isoformat()
        }
    return {"has_cookies": False, "size": 0}

@app.post("/api/admin/cookies")
async def upload_admin_cookies(file: UploadFile = File(...), request: Request = None):
    req_key = request.headers.get("x-admin-key")
    if req_key != ADMIN_SECRET_KEY:
        raise HTTPException(status_code=403, detail="Forbidden: Admin access only")
    content = await file.read()
    if not content or len(content) < 10:
        raise HTTPException(status_code=400, detail="Empty or invalid cookies file")
    with open(COOKIES_FILE, "wb") as f:
        f.write(content)
    logger.info(f"Admin uploaded YouTube cookies file ({len(content)} bytes)")
    return {"success": True, "size": len(content)}

@app.delete("/api/admin/cookies")
def delete_admin_cookies(request: Request):
    req_key = request.headers.get("x-admin-key")
    if req_key != ADMIN_SECRET_KEY:
        raise HTTPException(status_code=403, detail="Forbidden: Admin access only")
    if COOKIES_FILE.exists():
        COOKIES_FILE.unlink()
    return {"success": True}

@app.get("/api/health")
def get_health():
    ffmpeg_ok, ffmpeg_ver = check_ffmpeg_installed()
    return {
        "status": "healthy" if ffmpeg_ok else "degraded",
        "ffmpeg": {
            "installed": ffmpeg_ok,
            "version": ffmpeg_ver
        },
        "gemini_api": {
            "configured": is_gemini_available()
        },
        "active_job": list(_active_job_ids)[0] if _active_job_ids else None
    }

@app.get("/api/templates")
def list_templates():
    templates = []
    if TEMPLATES_DIR.exists():
        for f in TEMPLATES_DIR.glob("*.json"):
            try:
                tmpl = load_template(f.stem)
                templates.append({
                    "id": f.stem,
                    "name": tmpl.get("name", f.stem),
                    "font_name": tmpl.get("font_name", "Impact"),
                    "font_size": tmpl.get("font_size", 26),
                    "primary_color": tmpl.get("primary_color", "#FFFFFF"),
                    "highlight_color": tmpl.get("highlight_color", "#FFFF00"),
                })
            except Exception:
                pass
    return templates

# ----------------- LIVE STREAM AUTO-CLIPPER ROUTES ----------------- #

@app.post("/api/live/start")
def start_live_monitor_route(req: StartLiveMonitorRequest):
    try:
        res = live_stream_manager.start(
            url_or_id=req.url,
            sensitivity=req.sensitivity,
            min_gap=req.min_gap,
            clip_duration=req.clip_duration
        )
        return res
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/api/live/stop")
def stop_live_monitor_route():
    return live_stream_manager.stop()

@app.get("/api/live/status")
def get_live_status_route(request: Request):
    user_id = request.headers.get("x-user-id")
    return live_stream_manager.get_status(user_id=user_id)

@app.post("/api/live/clip-now")
def trigger_manual_live_clip_route(request: Request, duration: Optional[float] = None):
    try:
        user_id = request.headers.get("x-user-id", "anonymous")
        return live_stream_manager.trigger_manual_clip(duration=duration, user_id=user_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

# ----------------- VOD & FILE JOBS ROUTES ----------------- #
@app.post("/api/jobs")
def create_new_job(req: CreateJobRequest, request: Request):
    user_id = request.headers.get("x-user-id", "anonymous").strip()
    
    # Avoid duplicate spamming if user re-submits while a job is running or queued
    user_jobs = list_jobs(user_id=user_id, limit=5)
    for existing in user_jobs:
        if existing.get("status") in ("queued", "downloading", "transcribing", "layout", "scoring", "captions", "rendering"):
            if existing.get("url") == req.url:
                logger.info(f"User {user_id} re-requested active job {existing['id']}")
                return {"job_id": existing["id"], "status": existing["status"]}

    job_id = f"job_{uuid.uuid4().hex[:10]}"
    options = {
        "clips": req.clips,
        "min_len": req.min_len,
        "max_len": req.max_len,
        "template": req.template,
        "use_llm": req.use_llm,
        "from_middle": req.from_middle,
        "section": req.section,
        "whisper_model": req.whisper_model,
        "quality": req.quality or "hd"
    }

    create_job(job_id=job_id, url=req.url, options=options, user_id=user_id)
    fut = _vod_executor.submit(_run_job_worker, job_id, req.url, options)
    _job_futures[job_id] = fut

    return {"job_id": job_id, "status": "queued"}

@app.post("/api/jobs/{job_id}/cancel")
def cancel_job_route(job_id: str, request: Request):
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    user_id = request.headers.get("x-user-id")
    admin_key = request.headers.get("x-admin-key")
    if admin_key != ADMIN_SECRET_KEY and user_id and job.get("user_id") not in (user_id.strip(), "anonymous"):
        raise HTTPException(status_code=403, detail="Private job: access restricted to owner.")

    # Cancel future if still waiting in queue
    fut = _job_futures.get(job_id)
    if fut:
        try:
            fut.cancel()
        except Exception:
            pass

    update_job(
        job_id=job_id,
        status="failed",
        stage="Cancelled",
        error="Cancelled by user",
        log_msg="Job stopped and cancelled by user request."
    )
    with _active_job_ids_lock:
        _active_job_ids.discard(job_id)
    _job_futures.pop(job_id, None)

    logger.info(f"Job {job_id} successfully cancelled by user/admin.")
    return {"status": "cancelled", "job_id": job_id}

@app.get("/api/jobs")
def get_jobs_list(request: Request):
    user_id = request.headers.get("x-user-id")
    admin_key = request.headers.get("x-admin-key")
    
    # Strict isolation: Admin sees all jobs; regular users only see their own private jobs
    if admin_key == ADMIN_SECRET_KEY:
        jobs = list_jobs(limit=50)
    elif user_id and user_id.strip() and user_id.strip() != "anonymous":
        jobs = list_jobs(user_id=user_id.strip(), limit=30)
    else:
        # Never leak other users' clips or jobs to an unauthenticated visitor
        return []

    for j in jobs:
        j["log_lines"] = j.get("log", [])
    return jobs

@app.get("/api/jobs/{job_id}")
def get_job_status(job_id: str, request: Request):
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    user_id = request.headers.get("x-user-id")
    admin_key = request.headers.get("x-admin-key")
    if admin_key != ADMIN_SECRET_KEY and user_id and job.get("user_id") not in (user_id.strip(), "anonymous"):
        raise HTTPException(status_code=403, detail="Private job: access restricted to owner.")

    job["log_lines"] = job.get("log", [])
    if job.get("status") == "queued":
        # Calculate real position in queue
        all_active = [
            j for j in list_jobs(limit=100)
            if j.get("status") not in ("done", "failed")
        ]
        ahead = [j for j in all_active if (j.get("created_at") or "") < (job.get("created_at") or "")]
        job["queue_position"] = len(ahead) + 1
    else:
        job["queue_position"] = 0
    return job

@app.get("/api/jobs/{job_id}/clips")
def get_clips_for_job_route(job_id: str, request: Request):
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    user_id = request.headers.get("x-user-id")
    admin_key = request.headers.get("x-admin-key")
    if admin_key != ADMIN_SECRET_KEY and user_id and job.get("user_id") not in (user_id.strip(), "anonymous"):
        raise HTTPException(status_code=403, detail="Private clips: access restricted to owner.")

    clips = get_clips_for_job(job_id)
    # Add web-accessible file paths
    results = []
    for c in clips:
        cid = c["id"]
        c_dict = dict(c)
        c_dict["video_url"] = f"/api/files/{job_id}/clip_{c['index_num']:02d}.mp4"
        c_dict["thumb_url"] = f"/api/files/{job_id}/clip_{c['index_num']:02d}_thumb.jpg"
        c_dict["srt_url"] = f"/api/files/{job_id}/clip_{c['index_num']:02d}.srt"
        results.append(c_dict)

    return {
        "job": job,
        "clips": results
    }

@app.post("/api/jobs/{job_id}/clips/{clip_id}/rerender")
def rerender_clip(job_id: str, clip_id: str, req: RerenderClipRequest):
    clip = get_clip(clip_id)
    if not clip or clip.get("job_id") != job_id:
        raise HTTPException(status_code=404, detail="Clip not found")

    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    # Locate source video
    job_meta = job.get("metadata", {})
    video_source_path = None
    source_url = job.get("url")

    # Search in downloads or work
    from .pipeline.download import get_url_hash, DOWNLOADS_DIR
    url_hash = get_url_hash(source_url)
    for p in DOWNLOADS_DIR.glob(f"{url_hash}*.mp4"):
        video_source_path = p
        break

    if not video_source_path or not video_source_path.exists():
        # Fallback check
        if Path(source_url).exists():
            video_source_path = Path(source_url)
        else:
            raise HTTPException(status_code=400, detail="Original source video not found on disk.")

    new_start = req.start if req.start is not None else clip["start"]
    new_end = req.end if req.end is not None else clip["end"]
    new_template = req.template or clip.get("template") or "classic-white"

    if new_end <= new_start:
        raise HTTPException(status_code=400, detail="End time must be greater than start time.")

    # Transcript for subtitles
    cached_transcript = video_source_path.parent / f"{video_source_path.stem}_transcript.json"
    transcript_json_path = WORK_DIR / job_id / "transcript.json"
    words = []
    import json
    if cached_transcript.exists():
        with open(cached_transcript, "r", encoding="utf-8") as f:
            t_data = json.load(f)
            words = t_data.get("words", [])
    elif transcript_json_path.exists():
        with open(transcript_json_path, "r", encoding="utf-8") as f:
            t_data = json.load(f)
            words = t_data.get("words", [])

    clip_out_path = Path(clip["video_path"])
    thumb_path = clip_out_path.parent / f"{clip_out_path.stem}_thumb.jpg"
    ass_path = clip_out_path.parent / f"{clip_out_path.stem}.ass"
    srt_path = clip_out_path.parent / f"{clip_out_path.stem}.srt"

    # Regenerate subtitles for new range and template
    _, _, action_caps = generate_clip_captions(
        words=words,
        clip_start=new_start,
        clip_end=new_end,
        output_ass_path=ass_path,
        output_srt_path=srt_path,
        template_name=new_template
    )

    layout_info = job_meta.get("layout", {
        "layout_type": "split_screen",
        "has_facecam": True,
        "facecam_box": None,
        "split_ratio": 0.40
    })

    # Render
    render_vertical_clip(
        source_video=video_source_path,
        start=new_start,
        end=new_end,
        output_path=clip_out_path,
        layout=layout_info,
        thumb_path=thumb_path,
        ass_path=ass_path,
        add_progress_bar=True
    )

    new_duration = round(new_end - new_start, 3)
    update_clip(clip_id, {
        "start": new_start,
        "end": new_end,
        "duration": new_duration,
        "template": new_template,
        "action_captions": action_caps
    })

    return get_clip(clip_id)

@app.put("/api/jobs/{job_id}/layout")
def update_job_layout(job_id: str, req: UpdateLayoutRequest):
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    meta = job.get("metadata", {})
    layout = meta.get("layout", {})
    if req.facecam_box:
        layout["facecam_box"] = req.facecam_box
        layout["has_facecam"] = True
    if req.gameplay_box:
        layout["gameplay_box"] = req.gameplay_box

    meta["layout"] = layout
    update_job(job_id, metadata=meta, log_msg="Manual layout boxes updated by user.")
    return {"status": "success", "layout": layout}

# ----------------- YOUTUBE AUTOMATION & FREE AI ROUTES ----------------- #

class YouTubeSuggestRequest(BaseModel):
    model: str = Field("duck", description="Free AI model: duck | gemini | chatgpt | claude")

class YouTubeUploadRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=100)
    description: str = Field("", max_length=5000)
    tags: List[str] = Field(default_factory=list)
    privacy_status: str = Field("private", description="private | unlisted | public")
    publish_at: Optional[str] = Field(None, description="Optional ISO-8601 UTC timestamp for scheduled publish")

def _extract_clip_transcript(job_id: str, clip: Dict[str, Any]) -> str:
    """Read spoken text for a clip from its .srt or job transcript.json."""
    srt_path_str = clip.get("srt_path")
    if srt_path_str and Path(srt_path_str).exists():
        try:
            raw = Path(srt_path_str).read_text(encoding="utf-8", errors="ignore")
            lines = [
                line.strip()
                for line in raw.splitlines()
                if line.strip() and not line.strip().isdigit() and "-->" not in line
            ]
            if lines:
                return " ".join(lines)
        except Exception:
            pass

    transcript_path = WORK_DIR / job_id / "transcript.json"
    if transcript_path.exists():
        try:
            import json as _json
            data = _json.loads(transcript_path.read_text(encoding="utf-8"))
            c_start = float(clip.get("start", 0.0))
            c_end = float(clip.get("end", 0.0))
            words = [
                w.get("word", "").strip()
                for w in data.get("words", [])
                if float(w.get("end", 0)) >= c_start and float(w.get("start", 0)) <= c_end
            ]
            if words:
                return " ".join(words)
        except Exception:
            pass
    return ""

@app.get("/api/youtube/status")
def youtube_status_route():
    return get_youtube_status()

@app.post("/api/youtube/client-secret")
async def youtube_upload_client_secret(file: UploadFile = File(...)):
    raw = await file.read()
    try:
        return save_client_secret(raw)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@app.get("/api/youtube/auth-url")
def youtube_auth_url_route(request: Request):
    # Use the backend callback URL so Google OAuth Console only needs http://localhost:8000/api/youtube/callback
    base_url = str(request.base_url).rstrip("/")
    redirect_uri = f"{base_url}/api/youtube/callback"
    try:
        url = create_auth_url(redirect_uri=redirect_uri)
        return {"auth_url": url, "redirect_uri": redirect_uri}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@app.get("/api/youtube/callback", response_class=HTMLResponse)
def youtube_oauth_callback_route(request: Request, code: Optional[str] = None, state: Optional[str] = None, error: Optional[str] = None):
    if error:
        return HTMLResponse(
            f"<html><body style='background:#09090b;color:#f43f5e;font-family:sans-serif;padding:40px;text-align:center'>"
            f"<h2>YouTube Connection Cancelled</h2><p>{error}</p>"
            f"<script>if(window.opener){{window.opener.postMessage({{type:'yt-error',error:{error!r}}},'*');}}setTimeout(()=>window.close(),1500);</script>"
            f"</body></html>"
        )
    if not code:
        raise HTTPException(status_code=400, detail="Missing OAuth code.")

    base_url = str(request.base_url).rstrip("/")
    redirect_uri = f"{base_url}/api/youtube/callback"
    try:
        res = handle_oauth_callback(code=code, state=state, redirect_uri=redirect_uri)
        ch_title = (res.get("channel") or {}).get("title", "YouTube Channel")
        return HTMLResponse(
            f"<html><body style='background:#09090b;color:#34d399;font-family:sans-serif;padding:40px;text-align:center'>"
            f"<h2>Connected: {ch_title}</h2><p>You can close this window and upload Shorts directly from GTA Clipper.</p>"
            f"<script>if(window.opener){{window.opener.postMessage({{type:'yt-connected'}},'*');}}setTimeout(()=>window.close(),1200);</script>"
            f"</body></html>"
        )
    except Exception as exc:
        logger.exception(f"YouTube OAuth callback failed: {exc}")
        return HTMLResponse(
            f"<html><body style='background:#09090b;color:#f43f5e;font-family:sans-serif;padding:40px;text-align:center'>"
            f"<h2>YouTube Connection Failed</h2><p>{exc}</p></body></html>",
            status_code=400,
        )

@app.post("/api/youtube/disconnect")
def youtube_disconnect_route():
    return disconnect_youtube()

@app.post("/api/jobs/{job_id}/clips/{clip_id}/youtube/suggest")
def youtube_suggest_metadata_route(job_id: str, clip_id: str, req: YouTubeSuggestRequest):
    clip = get_clip(clip_id)
    if not clip or clip.get("job_id") != job_id:
        raise HTTPException(status_code=404, detail="Clip not found")
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    source_title = (job.get("metadata") or {}).get("title") or "Gaming Stream Highlight"
    transcript_text = _extract_clip_transcript(job_id, clip)
    hooks = [ac.get("text", "") for ac in (clip.get("action_captions") or []) if ac.get("text")]

    suggestion = generate_short_metadata(
        transcript_text=transcript_text,
        source_title=source_title,
        meme_hooks=hooks,
        model=req.model,
    )
    return suggestion

@app.post("/api/jobs/{job_id}/clips/{clip_id}/youtube/upload")
def youtube_upload_clip_route(job_id: str, clip_id: str, req: YouTubeUploadRequest):
    clip = get_clip(clip_id)
    if not clip or clip.get("job_id") != job_id:
        raise HTTPException(status_code=404, detail="Clip not found")

    video_path = Path(clip.get("video_path") or "")
    if not video_path.exists():
        fallback_path = OUTPUTS_DIR / job_id / f"clip_{clip['index_num']:02d}.mp4"
        if fallback_path.exists():
            video_path = fallback_path

    try:
        result = upload_short_to_youtube(
            video_path=video_path,
            title=req.title,
            description=req.description,
            tags=req.tags,
            privacy_status=req.privacy_status,
            publish_at=req.publish_at,
        )
        update_clip(clip_id, {
            "youtube_video_id": result["video_id"],
            "youtube_url": result["url"],
            "youtube_title": result["title"],
        })
        return result
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        logger.exception(f"YouTube upload failed for clip {clip_id}: {exc}")
        raise HTTPException(status_code=500, detail=f"YouTube upload failed: {exc}")

# ----------------- HTTP 206 Partial Content (Streaming) ----------------- #

def _send_bytes_range_requests(
    file_path: Path,
    range_header: Optional[str]
) -> Response:
    """Streams video file with support for HTTP 206 range requests (scrubbing/seeking)."""
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found")

    file_size = file_path.stat().st_size
    content_type = "video/mp4"
    if file_path.suffix.lower() == ".jpg" or file_path.suffix.lower() == ".jpeg":
        content_type = "image/jpeg"
    elif file_path.suffix.lower() == ".srt":
        content_type = "text/plain; charset=utf-8"
    elif file_path.suffix.lower() == ".ass":
        content_type = "text/plain; charset=utf-8"

    if not range_header or content_type != "video/mp4":
        return FileResponse(file_path, media_type=content_type)

    range_match = re.search(r"bytes=(\d+)-(\d*)", range_header)
    if not range_match:
        return FileResponse(file_path, media_type=content_type)

    start_byte = int(range_match.group(1))
    end_byte_str = range_match.group(2)
    end_byte = int(end_byte_str) if end_byte_str else file_size - 1

    if start_byte >= file_size or end_byte >= file_size or start_byte > end_byte:
        return Response(
            status_code=status.HTTP_416_REQUESTED_RANGE_NOT_SATISFIABLE,
            headers={"Content-Range": f"bytes */{file_size}"}
        )

    chunk_length = (end_byte - start_byte) + 1

    def iterfile():
        with open(file_path, "rb") as f:
            f.seek(start_byte)
            bytes_left = chunk_length
            chunk_size = 1024 * 1024 # 1MB chunks
            while bytes_left > 0:
                to_read = min(chunk_size, bytes_left)
                data = f.read(to_read)
                if not data:
                    break
                bytes_left -= len(data)
                yield data

    headers = {
        "Content-Range": f"bytes {start_byte}-{end_byte}/{file_size}",
        "Accept-Ranges": "bytes",
        "Content-Length": str(chunk_length),
        "Content-Type": content_type,
    }
    return StreamingResponse(
        iterfile(),
        status_code=status.HTTP_206_PARTIAL_CONTENT,
        headers=headers
    )

@app.get("/api/files/{job_id}/{filename}")
def stream_file(job_id: str, filename: str, request: Request):
    # Check outputs directory first
    file_path = OUTPUTS_DIR / job_id / filename
    if not file_path.exists():
        # Check work directory (e.g. layout preview image)
        file_path = WORK_DIR / job_id / filename
    
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found")

    range_header = request.headers.get("Range")
    return _send_bytes_range_requests(file_path, range_header)

# Serve frontend static build if present
frontend_dist = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if frontend_dist.exists() and (frontend_dist / "index.html").exists():
    app.mount("/", StaticFiles(directory=str(frontend_dist), html=True), name="frontend")
