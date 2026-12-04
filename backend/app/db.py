import sqlite3
import json
import secrets
import string
from datetime import datetime, timezone, timedelta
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
                youtube_video_id TEXT,
                youtube_url TEXT,
                youtube_title TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (job_id) REFERENCES jobs (id) ON DELETE CASCADE
            )
        """)
        for col_sql in (
            "ALTER TABLE clips ADD COLUMN youtube_video_id TEXT",
            "ALTER TABLE clips ADD COLUMN youtube_url TEXT",
            "ALTER TABLE clips ADD COLUMN youtube_title TEXT",
        ):
            try:
                cursor.execute(col_sql)
            except Exception:
                pass

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS visitors (
                ip TEXT PRIMARY KEY,
                user_agent TEXT,
                country TEXT DEFAULT 'IN',
                first_seen TEXT NOT NULL,
                last_seen TEXT NOT NULL,
                visit_count INTEGER DEFAULT 1
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS licenses (
                key TEXT PRIMARY KEY,
                plan_type TEXT NOT NULL,
                duration_days INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                activated_at TEXT,
                expires_at TEXT,
                is_active INTEGER DEFAULT 1,
                customer_label TEXT DEFAULT '',
                used_by_user_id TEXT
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
                stage = 'Failed',
                error = 'Interrupted by server restart'
            WHERE status IN ({placeholders})
        """, active_statuses)
        cursor.execute("""
            UPDATE jobs
            SET stage = 'Failed'
            WHERE status = 'failed' AND stage = 'Queued'
        """)
        conn.commit()

def record_visitor(ip: str, user_agent: Optional[str] = None, country: Optional[str] = None) -> None:
    """Record an external visitor IP in the visitors table."""
    now = datetime.now(timezone.utc).isoformat()
    clean_ip = ip.strip()
    if not clean_ip or clean_ip in ("127.0.0.1", "localhost", "::1"):
        return

    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT ip, visit_count FROM visitors WHERE ip = ?", (clean_ip,))
        row = cursor.fetchone()
        if row:
            cursor.execute("""
                UPDATE visitors 
                SET last_seen = ?, 
                    visit_count = visit_count + 1,
                    user_agent = COALESCE(?, user_agent),
                    country = COALESCE(?, country)
                WHERE ip = ?
            """, (now, user_agent, country, clean_ip))
        else:
            cursor.execute("""
                INSERT INTO visitors (ip, user_agent, country, first_seen, last_seen, visit_count)
                VALUES (?, ?, ?, ?, ?, 1)
            """, (clean_ip, user_agent, country or "IN", now, now))
        conn.commit()

def get_admin_stats() -> Dict[str, Any]:
    """Aggregate real-time metrics for admin live counter."""
    with get_connection() as conn:
        cursor = conn.cursor()

        # Unique visitors count
        cursor.execute("SELECT COUNT(*) FROM visitors")
        total_visitors = cursor.fetchone()[0]

        # Recent visitors (last 20)
        cursor.execute("""
            SELECT ip, user_agent, country, first_seen, last_seen, visit_count
            FROM visitors
            ORDER BY last_seen DESC
            LIMIT 20
        """)
        recent_visitors = [
            {
                "ip": r["ip"],
                "user_agent": r["user_agent"] or "Web Browser",
                "country": r["country"] or "IN",
                "first_seen": r["first_seen"],
                "last_seen": r["last_seen"],
                "visit_count": r["visit_count"]
            }
            for r in cursor.fetchall()
        ]

        # Unique creators
        cursor.execute("SELECT COUNT(DISTINCT user_id) FROM jobs WHERE user_id IS NOT NULL AND user_id != ''")
        total_creators = cursor.fetchone()[0]

        # Total jobs
        cursor.execute("SELECT COUNT(*) FROM jobs")
        total_jobs = cursor.fetchone()[0]

        # Jobs by status
        cursor.execute("SELECT status, COUNT(*) FROM jobs GROUP BY status")
        status_counts = dict(cursor.fetchall())

        # Total clips
        cursor.execute("SELECT COUNT(*) FROM clips")
        total_clips = cursor.fetchone()[0]

        # Top active users
        cursor.execute("""
            SELECT user_id, COUNT(*) as cnt, MAX(created_at) as last_active
            FROM jobs
            WHERE user_id IS NOT NULL AND user_id != 'anonymous'
            GROUP BY user_id
            ORDER BY cnt DESC
            LIMIT 15
        """)
        top_creators = [
            {
                "user_id": r["user_id"],
                "jobs_count": r["cnt"],
                "last_active": r["last_active"]
            }
            for r in cursor.fetchall()
        ]

        # Currently active / queued jobs
        cursor.execute("""
            SELECT id, user_id, url, status, stage, progress, created_at
            FROM jobs
            WHERE status NOT IN ('done', 'failed')
            ORDER BY created_at ASC
        """)
        active_jobs = [
            {
                "id": r["id"],
                "user_id": r["user_id"],
                "url": r["url"],
                "status": r["status"],
                "stage": r["stage"],
                "progress": r["progress"],
                "created_at": r["created_at"]
            }
            for r in cursor.fetchall()
        ]

        return {
            "total_visitors": total_visitors,
            "total_users": total_creators,
            "total_jobs": total_jobs,
            "total_clips": total_clips,
            "status_counts": status_counts,
            "active_jobs": active_jobs,
            "top_creators": top_creators,
            "recent_visitors": recent_visitors,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }

# ==================== VIP LICENSE SYSTEM ==================== #

def generate_license_key(plan_type: str = "monthly") -> str:
    prefix = "VIP-7D" if plan_type == "weekly" else "VIP-30D"
    chars = "".join(c for c in string.ascii_uppercase + string.digits if c not in "0O1I")
    rand_part = "".join(secrets.choice(chars) for _ in range(4))
    return f"{prefix}-{rand_part}"

def create_license(plan_type: str, duration_days: int, label: str = "") -> Dict[str, Any]:
    key = generate_license_key(plan_type)
    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO licenses (key, plan_type, duration_days, created_at, customer_label, is_active)
            VALUES (?, ?, ?, ?, ?, 1)
        """, (key, plan_type, duration_days, now, label.strip()))
        conn.commit()
    return get_license(key)

def get_license(key: str) -> Optional[Dict[str, Any]]:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM licenses WHERE key = ?", (key.strip().upper(),))
        row = cursor.fetchone()
        return dict(row) if row else None

def list_licenses(limit: int = 100) -> List[Dict[str, Any]]:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT * FROM licenses
            ORDER BY created_at DESC
            LIMIT ?
        """, (limit,))
        return [dict(r) for r in cursor.fetchall()]

def revoke_license(key: str) -> bool:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE licenses SET is_active = 0 WHERE key = ?", (key.strip().upper(),))
        conn.commit()
        return cursor.rowcount > 0

def verify_and_claim_license(key: str, user_id: str) -> Dict[str, Any]:
    key_clean = key.strip().upper()
    user_id_clean = user_id.strip()
    if not user_id_clean or user_id_clean == "anonymous":
        return {"success": False, "error": "Invalid user ID"}
    
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM licenses WHERE key = ?", (key_clean,))
        row = cursor.fetchone()
        if not row:
            return {"success": False, "error": "Invalid VIP Key. Please check and try again."}
        
        lic = dict(row)
        if not lic["is_active"]:
            return {"success": False, "error": "This VIP Key has been revoked or is no longer active."}
        
        now = datetime.now(timezone.utc)
        
        # If already claimed
        if lic["activated_at"]:
            if lic["used_by_user_id"] != user_id_clean:
                return {"success": False, "error": "This VIP Key has already been bound to another account/browser."}
            
            # Check expiration
            expires_at = datetime.fromisoformat(lic["expires_at"])
            if now > expires_at:
                return {"success": False, "error": "This VIP Key has expired."}
            
            days_left = max(1, int(round((expires_at - now).total_seconds() / 86400)))
            return {
                "success": True,
                "already_claimed": True,
                "plan_type": lic["plan_type"],
                "expires_at": lic["expires_at"],
                "days_left": days_left
            }
        
        # New first-time activation
        activated_at = now.isoformat()
        expires_at_dt = now + timedelta(days=lic["duration_days"])
        expires_at = expires_at_dt.isoformat()
        cursor.execute("""
            UPDATE licenses
            SET activated_at = ?, expires_at = ?, used_by_user_id = ?
            WHERE key = ?
        """, (activated_at, expires_at, user_id_clean, key_clean))
        conn.commit()
        
        return {
            "success": True,
            "already_claimed": False,
            "plan_type": lic["plan_type"],
            "expires_at": expires_at,
            "days_left": lic["duration_days"]
        }

def get_user_vip_status(user_id: str) -> Dict[str, Any]:
    user_id_clean = (user_id or "").strip()
    if not user_id_clean or user_id_clean == "anonymous":
        return {"is_vip": False, "plan_type": None, "expires_at": None, "days_left": 0}
    
    now = datetime.now(timezone.utc)
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT * FROM licenses
            WHERE used_by_user_id = ? AND is_active = 1 AND activated_at IS NOT NULL
            ORDER BY expires_at DESC
            LIMIT 1
        """, (user_id_clean,))
        row = cursor.fetchone()
        if not row:
            return {"is_vip": False, "plan_type": None, "expires_at": None, "days_left": 0}
        
        lic = dict(row)
        expires_at = datetime.fromisoformat(lic["expires_at"])
        if now > expires_at:
            return {"is_vip": False, "plan_type": lic["plan_type"], "expires_at": lic["expires_at"], "expired": True, "days_left": 0}
        
        days_left = max(1, int(round((expires_at - now).total_seconds() / 86400)))
        return {
            "is_vip": True,
            "plan_type": lic["plan_type"],
            "expires_at": lic["expires_at"],
            "days_left": days_left,
            "key": lic["key"]
        }

def get_user_jobs_today_count(user_id: str) -> int:
    user_id_clean = (user_id or "").strip()
    if not user_id_clean or user_id_clean == "anonymous":
        return 0
    # Last 24 hours
    since = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT COUNT(*) as cnt FROM jobs
            WHERE user_id = ? AND created_at >= ? AND status != 'failed'
        """, (user_id_clean, since))
        row = cursor.fetchone()
        return row["cnt"] if row else 0

# Ensure database tables and migrations run on import
init_db()
