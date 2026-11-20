import sqlite3
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from .config import DB_PATH

def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db() -> None:
    """Initialize the SQLite tables for jobs and clips."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY,
                user_id TEXT DEFAULT 'anonymous',
                url TEXT,
                status TEXT NOT NULL,
                stage TEXT NOT NULL,
                progress INTEGER DEFAULT 0,
                log TEXT DEFAULT '[]',
                error TEXT,
                metadata TEXT DEFAULT '{}',
                options TEXT DEFAULT '{}',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        # Safe migration if table already existed without user_id
        try:
            cursor.execute("ALTER TABLE jobs ADD COLUMN user_id TEXT DEFAULT 'anonymous'")
        except Exception:
            pass

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS clips (
                id TEXT PRIMARY KEY,
                job_id TEXT NOT NULL,
                index_num INTEGER NOT NULL,
                start REAL NOT NULL,
                end REAL NOT NULL,
                duration REAL NOT NULL,
                score REAL NOT NULL,
                score_breakdown TEXT DEFAULT '{}',
                video_path TEXT,
                srt_path TEXT,
                ass_path TEXT,
                thumb_path TEXT,
                template TEXT DEFAULT 'classic-white',
                action_captions TEXT DEFAULT '[]',
                created_at TEXT NOT NULL,
                FOREIGN KEY (job_id) REFERENCES jobs (id) ON DELETE CASCADE
            )
        """)
        conn.commit()

def create_job(job_id: str, url: str, options: Dict[str, Any], user_id: str = "anonymous") -> Dict[str, Any]:
    now = datetime.now(timezone.utc).isoformat()
    initial_log = json.dumps([f"[{datetime.now().strftime('%H:%M:%S')}] Job created"])
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO jobs (id, user_id, url, status, stage, progress, log, error, metadata, options, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            job_id,
            user_id,
            url,
            "queued",
            "Queued",
            0,
            initial_log,
            None,
            json.dumps({}),
            json.dumps(options),
            now,
            now
        ))
        conn.commit()
    return get_job(job_id)

def get_job(job_id: str) -> Optional[Dict[str, Any]]:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM jobs WHERE id = ?", (job_id,))
        row = cursor.fetchone()
        if not row:
            return None
        data = dict(row)
        data["log"] = json.loads(data["log"] or "[]")
        data["metadata"] = json.loads(data["metadata"] or "{}")
        data["options"] = json.loads(data["options"] or "{}")
        return data

def list_jobs(user_id: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
    with get_connection() as conn:
        cursor = conn.cursor()
        if user_id:
            cursor.execute("SELECT * FROM jobs WHERE user_id = ? ORDER BY created_at DESC LIMIT ?", (user_id, limit))
        else:
            cursor.execute("SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?", (limit,))
        rows = cursor.fetchall()
        result = []
        for r in rows:
            d = dict(r)
            d["log"] = json.loads(d["log"] or "[]")
            d["metadata"] = json.loads(d["metadata"] or "{}")
            d["options"] = json.loads(d["options"] or "{}")
            result.append(d)
        return result

def update_job(
    job_id: str,
    status: Optional[str] = None,
    stage: Optional[str] = None,
    progress: Optional[int] = None,
    error: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
    log_msg: Optional[str] = None
) -> None:
    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT log, metadata FROM jobs WHERE id = ?", (job_id,))
        row = cursor.fetchone()
        if not row:
            return
        
        current_logs = json.loads(row["log"] or "[]")
        if log_msg:
            time_str = datetime.now().strftime("%H:%M:%S")
            current_logs.append(f"[{time_str}] {log_msg}")

        updates = ["updated_at = ?"]
        params: List[Any] = [now]

        if status is not None:
            updates.append("status = ?")
            params.append(status)
        if stage is not None:
            updates.append("stage = ?")
            params.append(stage)
        if progress is not None:
            updates.append("progress = ?")
            params.append(progress)
        if error is not None:
            updates.append("error = ?")
            params.append(error)
        if metadata is not None:
            updates.append("metadata = ?")
            params.append(json.dumps(metadata))
        if log_msg is not None:
            updates.append("log = ?")
            params.append(json.dumps(current_logs))

        params.append(job_id)
        query = f"UPDATE jobs SET {', '.join(updates)} WHERE id = ?"
        cursor.execute(query, params)
        conn.commit()

def create_clip(clip_data: Dict[str, Any]) -> None:
    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO clips (
                id, job_id, index_num, start, end, duration, score,
                score_breakdown, video_path, srt_path, ass_path,
                thumb_path, template, action_captions, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            clip_data["id"],
            clip_data["job_id"],
            clip_data["index_num"],
            clip_data["start"],
            clip_data["end"],
            clip_data["duration"],
            clip_data["score"],
            json.dumps(clip_data.get("score_breakdown", {})),
            clip_data.get("video_path"),
            clip_data.get("srt_path"),
            clip_data.get("ass_path"),
            clip_data.get("thumb_path"),
            clip_data.get("template", "classic-white"),
            json.dumps(clip_data.get("action_captions", [])),
            now
        ))
        conn.commit()

def get_clips_for_job(job_id: str) -> List[Dict[str, Any]]:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM clips WHERE job_id = ? ORDER BY index_num ASC", (job_id,))
        rows = cursor.fetchall()
        clips = []
        for r in rows:
            d = dict(r)
            d["score_breakdown"] = json.loads(d["score_breakdown"] or "{}")
            d["action_captions"] = json.loads(d["action_captions"] or "[]")
            clips.append(d)
        return clips

def get_clip(clip_id: str) -> Optional[Dict[str, Any]]:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM clips WHERE id = ?", (clip_id,))
        row = cursor.fetchone()
        if not row:
            return None
        d = dict(row)
        d["score_breakdown"] = json.loads(d["score_breakdown"] or "{}")
        d["action_captions"] = json.loads(d["action_captions"] or "[]")
        return d

def update_clip(clip_id: str, updates_dict: Dict[str, Any]) -> None:
    """Update fields on an existing clip."""
    with get_connection() as conn:
        cursor = conn.cursor()
        fields = []
        params = []
        for k, v in updates_dict.items():
            fields.append(f"{k} = ?")
            if isinstance(v, (dict, list)):
                params.append(json.dumps(v))
            else:
                params.append(v)
        if not fields:
            return
        params.append(clip_id)
        cursor.execute(f"UPDATE clips SET {', '.join(fields)} WHERE id = ?", params)
        conn.commit()

def reset_interrupted_jobs() -> None:
    """Reset non-terminal jobs on startup."""
    active_statuses = ("queued", "downloading", "transcribing", "layout", "scoring", "captions", "rendering")
    placeholders = ",".join("?" * len(active_statuses))
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(f"""
            UPDATE jobs
            SET status = 'failed',
                error = 'Interrupted by server restart'
            WHERE status IN ({placeholders})
        """, active_statuses)
        conn.commit()

# Ensure database tables and migrations run on import
init_db()
