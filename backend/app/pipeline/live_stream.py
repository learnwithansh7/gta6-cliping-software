import logging
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from ..config import DATA_DIR

logger = logging.getLogger("gta_clipper.live_stream")

def get_live_metadata(url_or_video_id: str) -> Dict[str, Any]:
    """Check if stream is live and get title/uploader."""
    url = url_or_video_id
    if not url.startswith("http"):
        url = f"https://www.youtube.com/watch?v={url_or_video_id}"

    cmd = [
        sys.executable, "-m", "yt_dlp",
        "--dump-json",
        "--skip-download",
        "--no-playlist",
        url
    ]
    try:
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=20)
        if res.returncode == 0 and res.stdout:
            import json
            data = json.loads(res.stdout)
            return {
                "id": data.get("id"),
                "title": data.get("title", "Live Stream"),
                "uploader": data.get("uploader", "Unknown"),
                "is_live": bool(data.get("is_live", False)),
                "was_live": bool(data.get("was_live", False)),
                "view_count": data.get("view_count", 0),
            }
    except Exception as e:
        logger.warning(f"Failed to fetch live metadata: {e}")

    return {
        "id": url_or_video_id,
        "title": "Live Stream",
        "uploader": "Streamer",
        "is_live": True,
        "was_live": False,
        "view_count": 0
    }

def capture_live_segment(
    url_or_video_id: str,
    output_path: Path,
    duration: float = 30.0
) -> Path:
    """
    Captures a rolling live window of ~duration seconds from the active live stream.
    Saves to output_path as an mp4.
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)
    url = url_or_video_id
    if not url.startswith("http"):
        url = f"https://www.youtube.com/watch?v={url_or_video_id}"

    # Extract direct HLS manifest URLs using yt-dlp -g
    stream_urls = []
    try:
        cmd_g = [
            sys.executable, "-m", "yt_dlp",
            "-g",
            "--no-playlist",
            url
        ]
        res_g = subprocess.run(cmd_g, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=20)
        if res_g.returncode == 0 and res_g.stdout.strip():
            lines = [l.strip() for l in res_g.stdout.strip().splitlines() if l.strip().startswith("http")]
            stream_urls = lines
    except Exception as e:
        logger.warning(f"Live manifest URL extraction failed: {e}")

    if stream_urls:
        logger.info(f"Capturing {duration}s live stream using FFmpeg HLS stream...")
        if len(stream_urls) >= 2:
            # First is video HLS, second is audio HLS
            cmd_ff = [
                "ffmpeg", "-y",
                "-i", stream_urls[0],
                "-i", stream_urls[1],
                "-t", str(int(duration)),
                "-c:v", "copy",
                "-c:a", "aac",
                str(output_path)
            ]
        else:
            cmd_ff = [
                "ffmpeg", "-y",
                "-i", stream_urls[0],
                "-t", str(int(duration)),
                "-c:v", "copy",
                "-c:a", "aac",
                str(output_path)
            ]
        
        res_ff = subprocess.run(cmd_ff, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=int(duration + 20))
        if res_ff.returncode == 0 and output_path.exists() and output_path.stat().st_size > 20000:
            logger.info(f"Live segment captured successfully: {output_path} ({output_path.stat().st_size} bytes)")
            return output_path

    # Fallback attempt: Use yt-dlp live downloader with ffmpeg timeout
    logger.info("Falling back to yt-dlp live downloader...")
    temp_target = output_path.parent / f"temp_{output_path.name}"
    cmd_ytdl = [
        sys.executable, "-m", "yt_dlp",
        "--no-live-from-start",
        "--downloader", "ffmpeg",
        "--downloader-args", f"ffmpeg_i:-t {int(duration)}",
        "-o", str(temp_target),
        "--no-part",
        url
    ]
    res_ytdl = subprocess.run(cmd_ytdl, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=int(duration + 30))
    
    if temp_target.exists() and temp_target.stat().st_size > 20000:
        if output_path.exists():
            output_path.unlink()
        temp_target.rename(output_path)
        return output_path

    for cand in output_path.parent.glob(f"temp_{output_path.stem}*"):
        if cand.stat().st_size > 20000:
            if output_path.exists():
                output_path.unlink()
            cand.rename(output_path)
            return output_path

    raise RuntimeError(f"Failed to capture live segment from stream {url}")

    raise RuntimeError(f"Failed to capture live segment from stream {url}")
