import logging
import subprocess
from pathlib import Path
from typing import Any, Callable, Dict, Optional

logger = logging.getLogger("gta_clipper.render")

def plain_cut_clip(
    source_video: Path,
    start: float,
    end: float,
    output_path: Path,
    thumb_path: Optional[Path] = None,
    progress_callback: Optional[Callable[[int, str], None]] = None,
    preset: str = "veryfast"
) -> Path:
    """Fast plain cut without split-screen layout."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    duration = max(0.1, round(end - start, 3))
    cmd = [
        "ffmpeg", "-y",
        "-ss", str(start),
        "-t", str(duration),
        "-i", str(source_video),
        "-c:v", "libx264",
        "-preset", preset,
        "-crf", "20",
        "-c:a", "aac",
        "-b:a", "192k",
        "-movflags", "+faststart",
        str(output_path)
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if thumb_path:
        thumb_path.parent.mkdir(parents=True, exist_ok=True)
        mid_point = round(duration / 2.0, 2)
        subprocess.run(["ffmpeg", "-y", "-ss", str(mid_point), "-i", str(output_path), "-vframes", "1", "-q:v", "2", str(thumb_path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return output_path

def render_vertical_clip(
    source_video: Path,
    start: float,
    end: float,
    output_path: Path,
    layout: Dict[str, Any],
    thumb_path: Optional[Path] = None,
    ass_path: Optional[Path] = None,
    add_progress_bar: bool = True,
    progress_callback: Optional[Callable[[int, str], None]] = None,
    preset: str = "veryfast",
    quality: str = "hd"
) -> Path:
    """
    Renders 1080x1920 vertical short video with crisp high quality:
    - Top (40% height, 1080x768): Streamer Facecam (Lanczos scaling)
    - Bottom (60% height, 1080x1152): Gameplay (Lanczos scaling)
    - Thin clean divider line
    - Optional animated progress bar at bottom
    - Optional burned-in ASS subtitles
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)
    duration = max(0.5, round(end - start, 3))

    if quality == "ultra":
        crf = "16"
        preset = "fast"
        scale_flags = "flags=lanczos"
        audio_bitrate = "320k"
    elif quality == "fast":
        crf = "21"
        preset = "veryfast"
        scale_flags = "flags=lanczos"
        audio_bitrate = "192k"
    else:  # "hd" (Recommended 1080p)
        crf = "18"
        preset = "fast"
        scale_flags = "flags=lanczos"
        audio_bitrate = "256k"

    layout_type = layout.get("layout_type", "split_screen")
    split_ratio = float(layout.get("split_ratio", 0.40))
    facecam = layout.get("facecam")
    gameplay = layout.get("gameplay")

    top_h = int(1920 * split_ratio)
    bottom_h = 1920 - top_h

    filter_chains = []

    if layout_type == "split_screen" and facecam:
        fx = int(facecam.get("x", 0))
        fy = int(facecam.get("y", 0))
        fw = int(facecam.get("w", 320))
        fh = int(facecam.get("h", 230))

        gx = int(gameplay.get("x", 0)) if gameplay else 0
        gy = int(gameplay.get("y", 0)) if gameplay else 0
        gw = int(gameplay.get("w", 1280)) if gameplay else 1280
        gh = int(gameplay.get("h", 720)) if gameplay else 720

        # Facecam (top): crop -> scale with Lanczos sharpness -> smart unsharp mask to restore crisp eyes, hair, and face details
        top_filter = f"[0:v]crop={fw}:{fh}:{fx}:{fy},scale=1080:{top_h}:force_original_aspect_ratio=increase:{scale_flags},crop=1080:{top_h},unsharp=lx=5:ly=5:la=1.2:cx=5:cy=5:ca=0.6[top]"
        # Gameplay (bottom): crop -> scale with Lanczos sharpness -> color vibrance pop & edge sharpening
        bottom_filter = f"[0:v]crop={gw}:{gh}:{gx}:{gy},scale=1080:{bottom_h}:force_original_aspect_ratio=increase:{scale_flags},crop=1080:{bottom_h},eq=contrast=1.06:brightness=0.01:saturation=1.12,unsharp=lx=3:ly=3:la=0.8:cx=3:cy=3:ca=0.3[bottom]"
        # Stack vertically
        stack_filter = "[top][bottom]vstack=inputs=2[v_base]"

        filter_chains.extend([top_filter, bottom_filter, stack_filter])
        cur_v = "[v_base]"

        # Add thin aesthetic 3px dark divider between top and bottom
        divider_y = top_h - 2
        divider_filter = f"{cur_v}drawbox=x=0:y={divider_y}:w=1080:h=4:color=black@0.9:t=fill[v_div]"
        filter_chains.append(divider_filter)
        cur_v = "[v_div]"

    elif layout_type == "single_view" and facecam:
        # Podcast / full face layout (9:16 crop)
        fx = int(facecam.get("x", 0))
        fy = int(facecam.get("y", 0))
        fw = int(facecam.get("w", 640))
        fh = int(facecam.get("h", 720))
        filter_chains.append(f"[0:v]crop={fw}:{fh}:{fx}:{fy},scale=1080:1920:force_original_aspect_ratio=increase:{scale_flags},crop=1080:1920,unsharp=lx=5:ly=5:la=1.2:cx=5:cy=5:ca=0.6[v_base]")
        cur_v = "[v_base]"

    else:
        # Gameplay only (blur background fit)
        bg_filter = "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=25:5[bg]"
        fg_filter = f"[0:v]scale=1080:1920:force_original_aspect_ratio=decrease:{scale_flags}[fg]"
        overlay_filter = "[bg][fg]overlay=(W-w)/2:(H-h)/2[v_base]"
        filter_chains.extend([bg_filter, fg_filter, overlay_filter])
        cur_v = "[v_base]"

    # Subtitles burn-in if ASS path exists
    if ass_path and ass_path.exists():
        clean_ass = str(ass_path.resolve()).replace("\\", "/").replace(":", "\\:")
        sub_filter = f"{cur_v}ass='{clean_ass}'[v_sub]"
        filter_chains.append(sub_filter)
        cur_v = "[v_sub]"

    # Progress bar at very bottom (6px high yellow bar advancing with time)
    if add_progress_bar:
        pbar_filter = f"{cur_v}drawbox=x=0:y=1914:w='1080*(t/{duration})':h=6:color=yellow@0.95:t=fill[v_final]"
        filter_chains.append(pbar_filter)
        cur_v = "[v_final]"

    filter_complex = ";".join(filter_chains)

    cmd = [
        "ffmpeg", "-y",
        "-ss", str(start),
        "-t", str(duration),
        "-i", str(source_video),
        "-filter_complex", filter_complex,
        "-map", cur_v,
        "-map", "0:a?",
        "-c:v", "libx264",
        "-preset", preset,
        "-crf", crf,
        "-pix_fmt", "yuv420p",
        "-profile:v", "high",
        "-level", "4.2",
        "-c:a", "aac",
        "-b:a", audio_bitrate,
        "-movflags", "+faststart",
        str(output_path)
    ]

    logger.info(f"Rendering split-screen vertical clip ({output_path.name})...")
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if result.returncode != 0:
        logger.error(f"FFmpeg split-screen error: {result.stderr}")
        raise RuntimeError(f"FFmpeg split-screen render failed: {result.stderr.splitlines()[-1] if result.stderr else 'Unknown error'}")

    # Generate thumbnail at middle
    if thumb_path:
        thumb_path.parent.mkdir(parents=True, exist_ok=True)
        mid_point = round(duration / 2.0, 2)
        thumb_cmd = [
            "ffmpeg", "-y",
            "-ss", str(mid_point),
            "-i", str(output_path),
            "-vframes", "1",
            "-q:v", "2",
            str(thumb_path)
        ]
        subprocess.run(thumb_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    return output_path
