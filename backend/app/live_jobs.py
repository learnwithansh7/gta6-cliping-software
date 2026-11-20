import json
import logging
import os
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import OUTPUTS_DIR, WORK_DIR, WHISPER_MODEL
from .db import create_clip, create_job, update_job
from .pipeline.audio import extract_mono_wav, compute_audio_energy
from .pipeline.captions import generate_clip_captions
from .pipeline.layout import detect_facecam_and_gameplay
from .pipeline.live_chat import LiveChatMonitor, extract_video_id
from .pipeline.live_stream import capture_live_segment, get_live_metadata
from .pipeline.render import render_vertical_clip
from .pipeline.transcribe import transcribe_audio

logger = logging.getLogger("gta_clipper.live_jobs")

class LiveStreamManager:
    """Singleton manager for the active YouTube live stream monitor and auto-clipper."""
    def __init__(self):
        self.active_monitor: Optional[LiveChatMonitor] = None
        self.stream_info: Dict[str, Any] = {}
        self.live_clips: List[Dict[str, Any]] = []
        self._clips_lock = threading.Lock()
        self.active_jobs: Dict[str, Dict[str, Any]] = {}
        self._jobs_lock = threading.Lock()
        self._executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="LiveClipper")
        self.last_clip_time: float = 0.0
        self.cached_layout: Optional[Dict[str, Any]] = None
        self.clip_duration: float = 18.0

    def start(
        self,
        url_or_id: str,
        sensitivity: float = 2.5,
        min_gap: float = 15.0,
        clip_duration: float = 18.0
    ) -> Dict[str, Any]:
        self.stop() # Stop any previous monitor

        video_id = extract_video_id(url_or_id)
        logger.info(f"Starting live monitoring for video: {video_id} (duration={clip_duration}s)")
        self.cached_layout = None
        self.clip_duration = max(10.0, min(120.0, float(clip_duration)))
        self.stream_info = get_live_metadata(url_or_id)
        self.stream_info["video_id"] = video_id
        self.stream_info["url"] = url_or_id

        self.active_monitor = LiveChatMonitor(
            video_id=video_id,
            on_spike=self._on_spike_triggered,
            sensitivity=sensitivity,
            min_gap_seconds=min_gap
        )
        self.active_monitor.start()

        return self.get_status()

    def stop(self) -> Dict[str, Any]:
        if self.active_monitor:
            self.active_monitor.stop()
            self.active_monitor = None
        return {"status": "stopped", "is_active": False}

    def get_status(self, user_id: Optional[str] = None) -> Dict[str, Any]:
        with self._jobs_lock:
            if user_id:
                active_list = [j for j in self.active_jobs.values() if j.get("user_id") in (user_id, "all")]
            else:
                active_list = list(self.active_jobs.values())
        with self._clips_lock:
            if user_id:
                clips_list = [c for c in reversed(self.live_clips) if c.get("user_id") in (user_id, "all")]
            else:
                clips_list = list(reversed(self.live_clips)) # newest first

        status_data = {
            "is_active": self.active_monitor.is_alive() if self.active_monitor else False,
            "is_clipping": len(active_list) > 0,
            "active_jobs": active_list,
            "clip_duration": self.clip_duration,
            "stream_info": self.stream_info,
            "clips": clips_list
        }
        if self.active_monitor:
            status_data.update(self.active_monitor.get_status())
        return status_data

    def _update_job_progress(self, job_id: str, status: str, progress_msg: str):
        with self._jobs_lock:
            if job_id in self.active_jobs:
                self.active_jobs[job_id]["status"] = status
                self.active_jobs[job_id]["progress_msg"] = progress_msg

    def trigger_manual_clip(self, duration: Optional[float] = None, user_id: str = "anonymous") -> Dict[str, Any]:
        """Manually trigger immediate clip from the live stream buffer without blocking subsequent clicks."""
        if not self.active_monitor or not self.active_monitor.is_alive():
            raise RuntimeError("No active live stream is currently being monitored.")

        target_dur = float(duration) if duration else self.clip_duration
        target_dur = max(10.0, min(120.0, target_dur))
        video_id = self.stream_info.get("video_id") or "live_stream"
        clip_timestamp = time.time()
        live_job_id = f"live_{video_id[:6]}_{int(clip_timestamp * 1000)}"

        spike_info = {
            "video_id": video_id,
            "timestamp": clip_timestamp,
            "mps": self.active_monitor.current_mps,
            "baseline_mps": self.active_monitor.baseline_mps,
            "velocity_ratio": 1.0,
            "hype_ratio": 1.0,
            "recent_samples": ["MANUAL CLIP TRIGGERED"]
        }

        with self._jobs_lock:
            self.active_jobs[live_job_id] = {
                "job_id": live_job_id,
                "user_id": user_id,
                "status": "capturing",
                "progress_msg": f"Capturing rolling {int(target_dur)}s live buffer...",
                "duration": target_dur,
                "trigger_type": "manual",
                "started_at": clip_timestamp
            }

        logger.info(f"Enqueued manual live clip {live_job_id} ({target_dur}s, user={user_id})")
        self._executor.submit(self._process_live_clip, live_job_id, spike_info, "manual", target_dur, user_id)
        return {"status": "queued", "job_id": live_job_id, "duration": target_dur}

    def _on_spike_triggered(self, spike_info: Dict[str, Any]) -> None:
        """Called automatically when chat velocity spikes."""
        video_id = self.stream_info.get("video_id") or "live_stream"
        clip_timestamp = float(spike_info.get("timestamp", time.time()))
        live_job_id = f"live_{video_id[:6]}_{int(clip_timestamp * 1000)}"
        target_dur = self.clip_duration

        with self._jobs_lock:
            self.active_jobs[live_job_id] = {
                "job_id": live_job_id,
                "user_id": "all",
                "status": "capturing",
                "progress_msg": f"Auto-Spike: Capturing {int(target_dur)}s live buffer...",
                "duration": target_dur,
                "trigger_type": "auto_spike",
                "started_at": clip_timestamp
            }

        logger.info(f"Enqueued auto-spike live clip {live_job_id} ({target_dur}s)")
        self._executor.submit(self._process_live_clip, live_job_id, spike_info, "auto_spike", target_dur, "all")

    def _process_live_clip(self, live_job_id: str, spike_info: Dict[str, Any], trigger_type: str = "auto_spike", duration: float = 18.0, user_id: str = "anonymous") -> None:
        """Captures rolling segment, transcribes, layouts, and renders 1080x1920 short."""
        video_id = self.stream_info.get("video_id") or "live_stream"
        clip_timestamp = float(spike_info.get("timestamp", time.time()))

        work_dir = WORK_DIR / live_job_id
        output_dir = OUTPUTS_DIR / live_job_id
        work_dir.mkdir(parents=True, exist_ok=True)
        output_dir.mkdir(parents=True, exist_ok=True)

        logger.info(f"Processing live clip {live_job_id} ({trigger_type}, duration={duration}s)...")

        try:
            # 1. Capture rolling live video segment (custom duration)
            self._update_job_progress(live_job_id, "capturing", f"Buffering live stream ({int(duration)}s)...")
            raw_segment_path = work_dir / "raw_segment.mp4"
            capture_live_segment(
                url_or_video_id=self.stream_info.get("url") or video_id,
                output_path=raw_segment_path,
                duration=duration
            )

            # 2. Extract Audio
            self._update_job_progress(live_job_id, "transcribing", "Extracting 16kHz audio...")
            wav_path = work_dir / "audio_16k.wav"
            extract_mono_wav(raw_segment_path, wav_path)

            # 3. Transcribe with Whisper (int8, CPU, tiny model for ultra-fast response)
            self._update_job_progress(live_job_id, "transcribing", "Transcribing speech subtitles...")
            transcript_path = work_dir / "transcript.json"
            transcript = transcribe_audio(
                wav_path=wav_path,
                output_json_path=transcript_path,
                model_name="tiny"
            )
            duration = transcript.get("duration", duration)

            # 4. Detect Layout or reuse cached facecam layout (instant 0.0s)
            self._update_job_progress(live_job_id, "layout", "Analyzing facecam layout...")
            if self.cached_layout:
                layout_info = self.cached_layout
            else:
                preview_path = work_dir / "layout_preview.jpg"
                layout_info = detect_facecam_and_gameplay(
                    video_path=raw_segment_path,
                    sample_count=12,
                    preview_output_path=preview_path
                )
                self.cached_layout = layout_info

            # 5. Captions (Word highlights + Action meme captions)
            ass_path = output_dir / "reel.ass"
            srt_path = output_dir / "reel.srt"
            _, _, action_caps = generate_clip_captions(
                words=transcript.get("words", []),
                clip_start=0.0,
                clip_end=duration,
                output_ass_path=ass_path,
                output_srt_path=srt_path,
                template_name="classic-white"
            )

            # 6. Render vertical 1080x1920 split-screen clip (ultrafast preset)
            self._update_job_progress(live_job_id, "rendering", "Rendering 1080x1920 vertical short...")
            final_reel_path = output_dir / "reel.mp4"
            thumb_path = output_dir / "reel_thumb.jpg"
            render_vertical_clip(
                source_video=raw_segment_path,
                start=0.0,
                end=duration,
                output_path=final_reel_path,
                layout=layout_info,
                thumb_path=thumb_path,
                ass_path=ass_path,
                add_progress_bar=True,
                preset="ultrafast"
            )

            # Register clip
            with self._clips_lock:
                clip_record = {
                    "id": f"{live_job_id}_01",
                    "job_id": live_job_id,
                    "user_id": user_id,
                    "index_num": len(self.live_clips) + 1,
                    "start": 0.0,
                    "end": duration,
                    "duration": round(duration, 1),
                    "score": round(min(99.0, max(60.0, spike_info.get("velocity_ratio", 2.0) * 25.0)), 1),
                    "score_breakdown": {
                        "hype": {"score": round(spike_info.get("hype_ratio", 0.5) * 100, 1)},
                        "mps": spike_info.get("mps", 10.0),
                        "trigger": trigger_type
                    },
                    "video_url": f"/api/files/{live_job_id}/reel.mp4",
                    "thumb_url": f"/api/files/{live_job_id}/reel_thumb.jpg",
                    "srt_url": f"/api/files/{live_job_id}/reel.srt",
                    "template": "classic-white",
                    "action_captions": action_caps,
                    "created_at": time.strftime("%H:%M:%S", time.localtime(clip_timestamp)),
                    "trigger_type": trigger_type
                }
                self.live_clips.append(clip_record)

            self.last_clip_time = time.time()
            logger.info(f"Live clip ready: {final_reel_path}")

        except Exception as e:
            logger.exception(f"Failed to process live clip {live_job_id}: {e}")
        finally:
            with self._jobs_lock:
                self.active_jobs.pop(live_job_id, None)

# Global Singleton Manager
live_stream_manager = LiveStreamManager()

# Global Singleton Manager
live_stream_manager = LiveStreamManager()
