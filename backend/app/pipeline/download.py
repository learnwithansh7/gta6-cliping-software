import hashlib
import json
import logging
import re
import shutil
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Tuple
import yt_dlp

from ..config import DOWNLOADS_DIR

logger = logging.getLogger("gta_clipper.download")

def get_url_hash(url: str) -> str:
    """Generate a clean SHA-256 hash for URL caching."""
    clean_url = url.strip()
    return hashlib.sha256(clean_url.encode("utf-8")).hexdigest()[:16]

def is_local_file(path_or_url: str) -> bool:
    """Check if the provided input is an existing local file."""
    try:
        p = Path(path_or_url)
        return p.is_file()
    except Exception:
        return False

def parse_time_str(time_str: str) -> float:
    """Parse time string like '00:05:00', '5:00', or '300' into seconds."""
    parts = time_str.strip().split(":")
    if len(parts) == 3:
        return float(parts[0]) * 3600 + float(parts[1]) * 60 + float(parts[2])
    elif len(parts) == 2:
        return float(parts[0]) * 60 + float(parts[1])
    else:
        return float(parts[0])

def download_or_fetch(
    url_or_path: str,
    section: Optional[str] = None,
    quality: str = "hd",
    clips_count: int = 4,
    progress_callback: Optional[Callable[[int, str], None]] = None
) -> Tuple[Path, Dict[str, Any]]:
    """
    Download a video via yt-dlp or ingest a local file.
    Supports quality tiers: 'fast' (720p), 'hd' (1080p), 'ultra' (1440p/4K).
    Supports section download (e.g., '00:05:00-00:15:00') for long streams/VODs.
    Returns:
        (video_file_path, metadata_dict)
    """
    # 1. Handle local file
    if is_local_file(url_or_path):
        source_path = Path(url_or_path).resolve()
        logger.info(f"Using local file: {source_path}")
        if progress_callback:
            progress_callback(5, f"Reading local file: {source_path.name}")
        
        url_hash = get_url_hash(str(source_path))
        cached_meta_path = DOWNLOADS_DIR / f"{url_hash}_meta.json"
        
        metadata = {
            "id": url_hash,
            "title": source_path.stem,
            "duration": 0,
            "uploader": "Local File",
            "heatmap": [],
            "source": str(source_path)
        }
        
        # Probe duration via ffprobe
        try:
            import subprocess
            cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(source_path)]
            out = subprocess.check_output(cmd, text=True).strip()
            if out:
                metadata["duration"] = round(float(out), 2)
        except Exception as e:
            logger.warning(f"Failed to probe local file duration: {e}")

        with open(cached_meta_path, "w", encoding="utf-8") as f:
            json.dump(metadata, f, indent=2)

        if progress_callback:
            progress_callback(10, f"Local video ready: {metadata['title']}")
        return source_path, metadata

    # 2. Handle remote URL
    url = url_or_path.strip()
    url_hash = get_url_hash(url)
    
    # Section handling
    sec_tag = ""
    range_tuple: Optional[Tuple[float, float]] = None
    if section:
        s_parts = section.split("-")
        if len(s_parts) == 2:
            s_from = parse_time_str(s_parts[0])
            s_to = parse_time_str(s_parts[1])
            range_tuple = (s_from, s_to)
            sec_tag = f"_sec_{int(s_from)}_{int(s_to)}"

    # Quality format selection: prioritize MP4/M4A streams for reliable ffmpeg range slicing
    if quality == "ultra":
        download_format = 'bestvideo[height>=1440][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height>=1440]+bestaudio/bestvideo+bestaudio/best'
        q_tag = "_ultra"
    elif quality == "fast":
        download_format = 'bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<=720]+bestaudio/best[height<=720]/best'
        q_tag = "_fast"
    else:  # "hd" (Default 1080p Recommended)
        download_format = 'bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<=1080]+bestaudio/best[height<=1080]/best'
        q_tag = "_hd"

    expected_video_path = DOWNLOADS_DIR / f"{url_hash}{sec_tag}{q_tag}.mp4"
    cached_meta_path = DOWNLOADS_DIR / f"{url_hash}{sec_tag}{q_tag}_meta.json"

    # Check cache
    if expected_video_path.exists() and cached_meta_path.exists():
        logger.info(f"Using cached video for URL: {url} -> {expected_video_path}")
        try:
            with open(cached_meta_path, "r", encoding="utf-8") as f:
                metadata = json.load(f)
            if progress_callback:
                progress_callback(10, f"Using cached download: {metadata.get('title', 'Video')}")
            return expected_video_path, metadata
        except Exception:
            logger.warning("Cache metadata invalid; redownloading.")

    if progress_callback:
        progress_callback(1, "Fetching video metadata...")

    cookie_file = DOWNLOADS_DIR.parent / "cookies.txt"
    ydl_opts_meta = {
        'quiet': True,
        'no_warnings': True,
        'skip_download': True,
        'socket_timeout': 15,
        'retries': 2,
        'js_runtimes': {'node': {}},
    }
    if cookie_file.exists():
        logger.info(f"Using cookies file: {cookie_file}")
        ydl_opts_meta['cookiefile'] = str(cookie_file)

    try:
        with yt_dlp.YoutubeDL(ydl_opts_meta) as ydl:
            info = ydl.extract_info(url, download=False)
    except yt_dlp.utils.DownloadError as e:
        err_msg = str(e)
        if "Private video" in err_msg:
            raise ValueError("This video is private. Please provide a public link.")
        elif "Sign in to confirm" in err_msg or "bot" in err_msg.lower():
            raise ValueError("YouTube temporarily flagged this link with an anti-bot check due to high traffic. Try another video link or live stream!")
        elif "age" in err_msg.lower():
            raise ValueError("This video is age-restricted and requires account login.")
        elif "The read operation timed out" in err_msg or "network" in err_msg.lower():
            raise ValueError(f"Network error while connecting to video source: {err_msg}")
        else:
            raise ValueError(f"Could not fetch video info: {err_msg}")
    except Exception as e:
        raise ValueError(f"Invalid video link or source error: {str(e)}")

    if not info:
        raise ValueError("Could not retrieve video information from the provided URL.")

    raw_duration = info.get("duration", 0) or 0
    title = info.get("title", f"Video_{url_hash}")
    uploader = info.get("uploader", "Unknown")
    heatmap = info.get("heatmap", []) or []

    # Handle active live stream URLs directly
    if info.get("is_live") or "/live/" in url:
        logger.info(f"Detected active live stream in VOD clipper: {url}. Capturing 60s rolling segment...")
        from .live_stream import capture_live_segment
        live_video_path = DOWNLOADS_DIR / f"{url_hash}_live.mp4"
        live_meta_path = DOWNLOADS_DIR / f"{url_hash}_live_meta.json"
        if progress_callback:
            progress_callback(2, f"Capturing 60s live stream buffer: {title}")
        capture_live_segment(url, live_video_path, duration=60.0)
        metadata = {
            "id": url_hash,
            "title": title + " (Live Stream)",
            "duration": 60.0,
            "raw_duration": 60.0,
            "uploader": uploader,
            "heatmap": [],
            "url": url,
            "section": "0-60"
        }
        with open(live_meta_path, "w", encoding="utf-8") as f:
            json.dump(metadata, f, indent=2)
        if progress_callback:
            progress_callback(10, f"Live video buffer ready: {title}")
        return live_video_path, metadata

    # Slice enough duration for the requested clips (e.g. 180s / 3 mins for 4 clips)
    target_slice = min(float(raw_duration), max(160.0, float(clips_count) * 45.0))
    if raw_duration > target_slice and not range_tuple:
        logger.warning(f"Video duration is {raw_duration}s ({raw_duration/60:.1f} mins). Fast-slicing to {int(target_slice)}s ({target_slice/60:.1f} mins) to yield {clips_count} distinct clips.")
        range_tuple = (0.0, target_slice)
        sec_tag = f"_sec_0_{int(target_slice)}"
        expected_video_path = DOWNLOADS_DIR / f"{url_hash}{sec_tag}{q_tag}.mp4"
        cached_meta_path = DOWNLOADS_DIR / f"{url_hash}{sec_tag}{q_tag}_meta.json"
        if expected_video_path.exists() and cached_meta_path.exists():
            logger.info(f"Using cached sliced video for URL: {url} -> {expected_video_path}")
            try:
                with open(cached_meta_path, "r", encoding="utf-8") as f:
                    metadata = json.load(f)
                if progress_callback:
                    progress_callback(10, f"Using cached download: {metadata.get('title', 'Video')}")
                return expected_video_path, metadata
            except Exception:
                pass

    effective_duration = (range_tuple[1] - range_tuple[0]) if range_tuple else raw_duration

    metadata = {
        "id": url_hash,
        "title": title,
        "duration": effective_duration,
        "raw_duration": raw_duration,
        "uploader": uploader,
        "heatmap": heatmap,
        "url": url,
        "section": section or (f"0-600" if range_tuple else None)
    }

    # Custom progress hook for yt-dlp
    def ydl_progress_hook(d: Dict[str, Any]) -> None:
        if d.get('status') == 'downloading':
            total = d.get('total_bytes') or d.get('total_bytes_estimate') or 0
            downloaded = d.get('downloaded_bytes') or 0
            if total > 0 and progress_callback:
                pct = int((downloaded / total) * 9) # 1% to 10%
                speed = d.get('speed')
                speed_str = f" ({speed / (1024*1024):.1f} MB/s)" if speed else ""
                progress_callback(1 + pct, f"Downloading video: {pct*10}%{speed_str}")

    outtmpl = str(DOWNLOADS_DIR / f"{url_hash}{sec_tag}{q_tag}.%(ext)s")
    ydl_opts_download = {
        'format': download_format,
        'merge_output_format': 'mp4',
        'outtmpl': outtmpl,
        'quiet': True,
        'no_warnings': True,
        'socket_timeout': 20,
        'retries': 2,
        'fragment_retries': 2,
        'progress_hooks': [ydl_progress_hook],
        'concurrent_fragment_downloads': 5,
        'buffersize': 1024 * 1024,
        'js_runtimes': {'node': {}},
    }
    if cookie_file.exists():
        ydl_opts_download['cookiefile'] = str(cookie_file)

    if range_tuple:
        ydl_opts_download['download_ranges'] = yt_dlp.utils.download_range_func(None, [range_tuple])

    logger.info(f"Downloading {url} to {outtmpl} (section: {range_tuple})")
    if progress_callback:
        progress_callback(2, f"Starting download: {title}")

    dl_timeout = max(360, int((range_tuple[1] - range_tuple[0]) * 2.5) if range_tuple else 360)
    try:
        with yt_dlp.YoutubeDL(ydl_opts_download) as ydl:
            with ThreadPoolExecutor(max_workers=1) as dl_pool:
                fut = dl_pool.submit(ydl.download, [url])
                fut.result(timeout=dl_timeout)
    except TimeoutError:
        logger.error(f"Download timed out after {dl_timeout}s for {url}")
        raise RuntimeError(f"Download timed out (exceeded {dl_timeout}s). Video source is slow or rate-limited; please try another video or live stream.")
    except Exception as e:
        err_str = str(e)
        if "ffmpeg exited with code" in err_str and range_tuple:
            logger.warning(f"Primary range download failed ({err_str}); retrying with progressive mp4 format...")
            fallback_opts = dict(ydl_opts_download)
            fallback_opts['format'] = 'best[height<=720][ext=mp4]/best[ext=mp4]/best'
            try:
                with yt_dlp.YoutubeDL(fallback_opts) as ydl_fb:
                    with ThreadPoolExecutor(max_workers=1) as dl_pool:
                        fut = dl_pool.submit(ydl_fb.download, [url])
                        fut.result(timeout=dl_timeout)
            except Exception as fb_err:
                raise RuntimeError(f"Download failed: {str(fb_err)}")
        else:
            raise RuntimeError(f"Download failed: {err_str}")

    # Locate output file
    if expected_video_path.exists():
        final_video_path = expected_video_path
    else:
        # Check for any valid video file starting with url_hash
        candidates = [
            f for f in DOWNLOADS_DIR.glob(f"{url_hash}*")
            if f.is_file() and f.suffix.lower() in [".mp4", ".mkv", ".webm", ".ts", ".mov"] and not f.name.endswith(".part")
        ]
        matching_sec = [c for c in candidates if sec_tag and sec_tag in c.name]
        if matching_sec:
            final_video_path = matching_sec[0]
        elif candidates:
            final_video_path = candidates[0]
        else:
            raise FileNotFoundError(f"Downloaded video file not found for hash {url_hash}")

    with open(cached_meta_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    if progress_callback:
        progress_callback(10, f"Download completed: {title}")

    return final_video_path, metadata
