import logging
import math
import subprocess
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple
import numpy as np
import soundfile as sf

from ..config import WORK_DIR

logger = logging.getLogger("gta_clipper.audio")

def extract_mono_wav(
    video_path: Path,
    output_wav_path: Path,
    progress_callback: Optional[Callable[[int, str], None]] = None
) -> Path:
    """
    Extract mono 16 kHz WAV audio from video using ffmpeg.
    Standardized format required for faster-whisper.
    """
    if progress_callback:
        progress_callback(12, "Extracting audio track (16 kHz mono)...")

    output_wav_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y",
        "-i", str(video_path),
        "-vn",
        "-acodec", "pcm_s16le",
        "-ac", "1",
        "-ar", "16000",
        str(output_wav_path)
    ]
    
    logger.info(f"Running ffmpeg audio extract: {' '.join(cmd)}")
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if result.returncode != 0:
        logger.error(f"FFmpeg error: {result.stderr}")
        raise RuntimeError(f"Failed to extract audio from video: {result.stderr.splitlines()[-1] if result.stderr else 'Unknown error'}")

    if not output_wav_path.exists() or output_wav_path.stat().st_size == 0:
        raise RuntimeError("Extracted audio file is empty or missing.")

    return output_wav_path

def compute_audio_energy(
    wav_path: Path,
    window_sec: float = 0.5,
    progress_callback: Optional[Callable[[int, str], None]] = None
) -> Dict[str, Any]:
    """
    Chunked RMS energy computation to run on weak 8GB RAM PCs.
    Returns:
        {
            "window_sec": 0.5,
            "rms_values": [float, ...], # RMS per 0.5s window
            "times": [float, ...],      # start time of each window
            "mean_rms": float,
            "max_rms": float
        }
    """
    if progress_callback:
        progress_callback(15, "Analyzing audio energy and volume peaks...")

    rms_values: List[float] = []
    times: List[float] = []

    with sf.SoundFile(str(wav_path)) as f:
        sr = f.samplerate # Should be 16000
        block_size = int(sr * window_sec)
        total_frames = len(f)
        total_blocks = math.ceil(total_frames / block_size)

        current_time = 0.0
        for block_idx in range(total_blocks):
            data = f.read(block_size, dtype='float32')
            if len(data) == 0:
                break
            
            # Compute RMS for this window
            rms = float(np.sqrt(np.mean(data ** 2)))
            rms_values.append(rms)
            times.append(current_time)
            current_time += len(data) / sr

    if not rms_values:
        rms_values = [0.0]
        times = [0.0]

    arr = np.array(rms_values)
    mean_rms = float(np.mean(arr))
    max_rms = float(np.max(arr))

    if progress_callback:
        progress_callback(18, f"Audio analysis complete ({len(rms_values)} windows)")

    return {
        "window_sec": window_sec,
        "rms_values": rms_values,
        "times": times,
        "mean_rms": mean_rms,
        "max_rms": max_rms
    }

def get_window_energy(
    energy_data: Dict[str, Any],
    start_sec: float,
    end_sec: float
) -> Dict[str, float]:
    """
    Get RMS stats (mean, peak, score 0-100) for a specific time window.
    """
    window_sec = energy_data.get("window_sec", 0.5)
    rms_vals = energy_data.get("rms_values", [0.0])
    max_overall = energy_data.get("max_rms", 1.0) or 1.0
    mean_overall = energy_data.get("mean_rms", 0.1) or 0.1

    start_idx = max(0, int(start_sec / window_sec))
    end_idx = min(len(rms_vals), int(end_sec / window_sec) + 1)

    if start_idx >= end_idx or start_idx >= len(rms_vals):
        return {"mean": 0.0, "peak": 0.0, "score": 0.0}

    slice_vals = rms_vals[start_idx:end_idx]
    w_mean = float(np.mean(slice_vals))
    w_peak = float(np.max(slice_vals))

    # Normalized relative to overall max and mean
    # Relative boost: how loud is this compared to the average
    ratio = w_mean / max(mean_overall, 1e-5)
    peak_ratio = w_peak / max(max_overall, 1e-5)

    # Score from 0 to 100
    # Blend 60% peak intensity + 40% sustained energy
    raw_score = (0.6 * peak_ratio + 0.4 * min(ratio / 2.0, 1.0)) * 100.0
    score = min(100.0, max(0.0, raw_score))

    return {
        "mean": round(w_mean, 4),
        "peak": round(w_peak, 4),
        "score": round(score, 1)
    }
