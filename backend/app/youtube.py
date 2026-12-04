"""YouTube Data API v3 OAuth 2.0 & Direct Shorts Upload Service."""

import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from google.auth.transport.requests import Request as GoogleAuthRequest
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

from .config import DATA_DIR

logger = logging.getLogger("gta_clipper.youtube")

CLIENT_SECRET_PATH = DATA_DIR / "client_secret.json"
YOUTUBE_TOKEN_PATH = DATA_DIR / "youtube_token.json"
YOUTUBE_CHANNEL_CACHE_PATH = DATA_DIR / "youtube_channel.json"

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]

# Allow OAuth over http://localhost for local development
os.environ.setdefault("OAUTHLIB_INSECURE_TRANSPORT", "1")
os.environ.setdefault("OAUTHLIB_RELAX_TOKEN_SCOPE", "1")

# Temporary store for PKCE code_verifier keyed by OAuth state
_PENDING_OAUTH_STATES: Dict[str, Optional[str]] = {}


def has_client_secret() -> bool:
    return CLIENT_SECRET_PATH.exists() and CLIENT_SECRET_PATH.stat().st_size > 20


def save_client_secret(raw_bytes: bytes) -> Dict[str, Any]:
    """Validate and save Google OAuth client_secret.json."""
    try:
        parsed = json.loads(raw_bytes.decode("utf-8"))
    except Exception as exc:
        raise ValueError(f"Invalid JSON file: {exc}")

    if "web" not in parsed and "installed" not in parsed:
        raise ValueError(
            "Invalid client_secret.json: missing 'web' or 'installed' OAuth client configuration."
        )

    CLIENT_SECRET_PATH.parent.mkdir(parents=True, exist_ok=True)
    CLIENT_SECRET_PATH.write_bytes(raw_bytes)
    logger.info(f"Saved YouTube OAuth client_secret.json ({len(raw_bytes)} bytes)")
    return {"saved": True, "size": len(raw_bytes)}


def _load_credentials() -> Optional[Credentials]:
    if not YOUTUBE_TOKEN_PATH.exists():
        return None
    try:
        creds = Credentials.from_authorized_user_file(str(YOUTUBE_TOKEN_PATH), SCOPES)
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(GoogleAuthRequest())
            YOUTUBE_TOKEN_PATH.write_text(creds.to_json(), encoding="utf-8")
        if creds and creds.valid:
            return creds
    except Exception as exc:
        logger.warning(f"Failed to load/refresh YouTube credentials: {exc}")
    return None


def _fetch_and_cache_channel(creds: Credentials) -> Optional[Dict[str, Any]]:
    try:
        youtube = build("youtube", "v3", credentials=creds)
        resp = youtube.channels().list(part="snippet,statistics", mine=True).execute()
        items = resp.get("items", [])
        if not items:
            return None
        ch = items[0]
        snippet = ch.get("snippet", {})
        stats = ch.get("statistics", {})
        thumbs = snippet.get("thumbnails", {})
        thumb_url = (
            thumbs.get("default", {}).get("url")
            or thumbs.get("medium", {}).get("url")
            or ""
        )
        info = {
            "id": ch.get("id"),
            "title": snippet.get("title", "YouTube Channel"),
            "custom_url": snippet.get("customUrl", ""),
            "thumbnail": thumb_url,
            "subscribers": stats.get("subscriberCount", "0"),
        }
        YOUTUBE_CHANNEL_CACHE_PATH.write_text(json.dumps(info, indent=2), encoding="utf-8")
        return info
    except Exception as exc:
        logger.warning(f"Could not fetch YouTube channel info: {exc}")
        return None


def get_youtube_status() -> Dict[str, Any]:
    """Return current YouTube connection status and cached channel info."""
    client_ok = has_client_secret()
    creds = _load_credentials()
    if not creds:
        return {
            "has_client_secret": client_ok,
            "connected": False,
            "channel": None,
        }

    channel_info = None
    if YOUTUBE_CHANNEL_CACHE_PATH.exists():
        try:
            channel_info = json.loads(YOUTUBE_CHANNEL_CACHE_PATH.read_text(encoding="utf-8"))
        except Exception:
            channel_info = None

    if not channel_info:
        channel_info = _fetch_and_cache_channel(creds)

    return {
        "has_client_secret": client_ok,
        "connected": True,
        "channel": channel_info,
    }


def create_auth_url(redirect_uri: str) -> str:
    """Create Google OAuth 2.0 authorization URL for YouTube upload access."""
    if not has_client_secret():
        raise ValueError(
            "Missing client_secret.json. Please upload your Google OAuth client_secret.json first."
        )

    flow = Flow.from_client_secrets_file(
        str(CLIENT_SECRET_PATH),
        scopes=SCOPES,
        redirect_uri=redirect_uri,
    )
    auth_url, state = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
    )
    _PENDING_OAUTH_STATES[state] = getattr(flow, "code_verifier", None)
    return auth_url


def handle_oauth_callback(code: str, state: Optional[str], redirect_uri: str) -> Dict[str, Any]:
    """Exchange OAuth authorization code for tokens and cache channel details."""
    if not has_client_secret():
        raise ValueError("Missing client_secret.json.")

    flow = Flow.from_client_secrets_file(
        str(CLIENT_SECRET_PATH),
        scopes=SCOPES,
        state=state,
        redirect_uri=redirect_uri,
    )
    if state and state in _PENDING_OAUTH_STATES:
        verifier = _PENDING_OAUTH_STATES.pop(state)
        if verifier:
            flow.code_verifier = verifier

    flow.fetch_token(code=code)
    creds = flow.credentials
    YOUTUBE_TOKEN_PATH.parent.mkdir(parents=True, exist_ok=True)
    YOUTUBE_TOKEN_PATH.write_text(creds.to_json(), encoding="utf-8")

    channel = _fetch_and_cache_channel(creds)
    logger.info(f"Connected YouTube channel: {channel.get('title') if channel else 'Unknown'}")
    return {"connected": True, "channel": channel}


def disconnect_youtube() -> Dict[str, Any]:
    """Remove saved YouTube OAuth tokens and channel cache."""
    for path in (YOUTUBE_TOKEN_PATH, YOUTUBE_CHANNEL_CACHE_PATH):
        if path.exists():
            try:
                path.unlink()
            except Exception:
                pass
    return {"connected": False}


def upload_short_to_youtube(
    video_path: Path,
    title: str,
    description: str,
    tags: List[str],
    privacy_status: str = "private",
    publish_at: Optional[str] = None,
    category_id: str = "20",
) -> Dict[str, Any]:
    """Upload a vertical video file to YouTube as a Short."""
    if not video_path.exists():
        raise FileNotFoundError(f"Rendered clip file not found: {video_path}")

    creds = _load_credentials()
    if not creds:
        raise ValueError("YouTube channel is not connected. Please connect your YouTube account first.")

    clean_title = (title or "GTA 5 Viral Moment #shorts").strip()[:100]
    clean_desc = (description or "").strip()
    if "#shorts" not in clean_title.lower() and "#shorts" not in clean_desc.lower():
        clean_desc = f"{clean_desc}\n\n#shorts".strip()

    # YouTube Data API allows up to 500 chars total across all tags
    clean_tags: List[str] = []
    total_chars = 0
    for raw_t in (tags or []):
        t = raw_t.strip().lstrip("#")
        if not t:
            continue
        if total_chars + len(t) + 3 > 480:
            break
        clean_tags.append(t)
        total_chars += len(t) + 3
        if len(clean_tags) >= 35:
            break
    if "shorts" not in [t.lower() for t in clean_tags]:
        clean_tags.insert(0, "shorts")

    valid_privacy = privacy_status if privacy_status in ("public", "unlisted", "private") else "private"
    status_body: Dict[str, Any] = {
        "privacyStatus": valid_privacy,
        "selfDeclaredMadeForKids": False,
    }
    if publish_at and publish_at.strip():
        # YouTube Data API requires privacyStatus='private' when publishAt is specified
        status_body["privacyStatus"] = "private"
        status_body["publishAt"] = publish_at.strip()

    body = {
        "snippet": {
            "title": clean_title,
            "description": clean_desc[:5000],
            "tags": clean_tags,
            "categoryId": category_id,
        },
        "status": status_body,
    }

    youtube = build("youtube", "v3", credentials=creds)
    media = MediaFileUpload(
        str(video_path),
        mimetype="video/mp4",
        chunksize=4 * 1024 * 1024,
        resumable=True,
    )

    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=media,
    )

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            logger.info(f"YouTube upload progress: {int(status.progress() * 100)}%")

    video_id = response.get("id")
    if not video_id:
        raise RuntimeError(f"YouTube upload returned unexpected response: {response}")

    short_url = f"https://youtube.com/shorts/{video_id}"
    studio_url = f"https://studio.youtube.com/video/{video_id}/edit"
    logger.info(f"Uploaded YouTube Short: {short_url}")

    return {
        "video_id": video_id,
        "url": short_url,
        "studio_url": studio_url,
        "privacy_status": status_body["privacyStatus"],
        "title": clean_title,
    }
