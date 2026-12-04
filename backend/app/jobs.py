import json
import logging
import shutil
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from .config import (
    DEFAULT_CLIPS_COUNT,
    MIN_CLIP_LEN,
    MAX_CLIP_LEN,
    WORK_DIR,
    OUTPUTS_DIR,
    WHISPER_MODEL
)
from .db import (
    create_clip,
    create_job,
    get_job,
    update_job,
)
from .pipeline.download import download_or_fetch
from .pipeline.audio import extract_mono_wav, compute_audio_energy
from .pipeline.transcribe import transcribe_audio
from .pipeline.layout import detect_facecam_and_gameplay
from .pipeline.scoring import generate_candidate_windows, score_and_rank_candidates
from .pipeline.captions import generate_clip_captions
from .pipeline.render import plain_cut_clip, render_vertical_clip

logger = logging.getLogger("gta_clipper.jobs")

def run_pipeline(
    job_id: str,
    url_or_path: str,
    options: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Executes the clipping pipeline stages sequentially.
    Phase 1: Download -> Transcribe -> Audio Energy -> Rule Scoring -> Plain Cuts.
    """
    opts = options or {}
    clips_count = int(opts.get("clips", DEFAULT_CLIPS_COUNT))
    min_len = float(opts.get("min_len", MIN_CLIP_LEN))
    max_len = float(opts.get("max_len", MAX_CLIP_LEN))
    # Always use 'tiny' Whisper on CPU to ensure 3-second transcription and zero freezing
    model_name = "tiny"

    job_work_dir = WORK_DIR / job_id
    job_output_dir = OUTPUTS_DIR / job_id
    job_work_dir.mkdir(parents=True, exist_ok=True)
    job_output_dir.mkdir(parents=True, exist_ok=True)

    def progress_callback(pct: int, msg: str, stage_name: Optional[str] = None) -> None:
        logger.info(f"[{job_id}] ({pct}%) {msg}")
        update_job(
            job_id=job_id,
            progress=pct,
            stage=stage_name or f"Stage ({pct}%)",
            log_msg=msg
        )

    def check_cancelled():
        j = get_job(job_id)
        if j and (j.get("status") == "failed" or j.get("stage") == "Cancelled"):
            raise RuntimeError("Job cancelled by user request.")

    try:
        check_cancelled()
        # Stage 1: Download / Ingest (0-10%)
        update_job(job_id, status="downloading", stage="Downloading", progress=1, log_msg="Starting ingest...")
        section = opts.get("section")
        video_path, metadata = download_or_fetch(
            url_or_path,
            section=section,
            quality=opts.get("quality", "hd"),
            clips_count=clips_count,
            progress_callback=lambda p, m: progress_callback(p, m, "Downloading")
        )
        check_cancelled()
        update_job(job_id, metadata=metadata)

        # Stage 2: Audio & Energy Analysis (10-20%)
        update_job(job_id, status="transcribing", stage="Audio Extraction", progress=10, log_msg="Extracting audio...")
        wav_path = job_work_dir / "audio_16k.wav"
        extract_mono_wav(
            video_path,
            wav_path,
            progress_callback=lambda p, m: progress_callback(p, m, "Audio Extraction")
        )

        energy_data = compute_audio_energy(
            wav_path,
            progress_callback=lambda p, m: progress_callback(p, m, "Audio Energy Analysis")
        )

        # Stage 3: Transcription (20-35%)
        transcript_json_path = job_work_dir / "transcript.json"
        cached_transcript_path = video_path.parent / f"{video_path.stem}_transcript.json"

        if cached_transcript_path.exists():
            logger.info(f"Using cached transcript from {cached_transcript_path}")
            progress_callback(35, "Loaded speech transcript from cache (instant reuse)!", "Transcription")
            with open(cached_transcript_path, "r", encoding="utf-8") as f:
                transcript = json.load(f)
            import shutil
            shutil.copy(cached_transcript_path, transcript_json_path)
        else:
            transcript = transcribe_audio(
                wav_path,
                transcript_json_path,
                model_name=model_name,
                progress_callback=lambda p, m: progress_callback(p, m, "Transcription")
            )
            import shutil
            shutil.copy(transcript_json_path, cached_transcript_path)

        total_duration = metadata.get("duration") or transcript.get("duration") or 0.0

        # Stage 4: Layout Detection (35-45%)
        update_job(job_id, status="layout", stage="Layout Detection", progress=36, log_msg="Detecting facecam & gameplay layout...")
        layout_preview_path = job_work_dir / "layout_preview.jpg"
        layout_info = opts.get("layout") or detect_facecam_and_gameplay(
            video_path=video_path,
            sample_count=24,
            preview_output_path=layout_preview_path,
            progress_callback=lambda p, m: progress_callback(p, m, "Layout Detection")
        )
        metadata["layout"] = layout_info
        update_job(job_id, metadata=metadata, log_msg=f"Layout set: {layout_info['layout_type'].upper()}")

        # Stage 5: Candidate Windows & Scoring (45-75%)
        update_job(job_id, status="scoring", stage="Scoring", progress=48, log_msg="Generating candidate windows...")
        sentences = transcript.get("sentences", [])
        candidates = generate_candidate_windows(
            sentences=sentences,
            total_duration=total_duration,
            min_len=min_len,
            max_len=max_len
        )
        # Filter for middle section if requested (e.g. gameplay focus)
        from_middle = opts.get("from_middle", False)
        if from_middle and total_duration >= 240:
            mid_start = total_duration * 0.15
            mid_end = total_duration * 0.90
            mid_cands = [c for c in candidates if c["start"] >= mid_start and c["end"] <= mid_end]
            if len(mid_cands) >= clips_count:
                candidates = mid_cands

        progress_callback(52, f"Generated {len(candidates)} candidate windows", "Scoring")

        selected_clips = score_and_rank_candidates(
            candidates=candidates,
            energy_data=energy_data,
            heatmap_data=metadata.get("heatmap", []),
            top_n=clips_count,
            min_gap=4.0,
            total_duration=total_duration,
            progress_callback=lambda p, m: progress_callback(p, m, "Scoring")
        )

        if not selected_clips:
            raise RuntimeError("No candidate clips could be found matching duration parameters.")

        # Stage 6: Captions (75-85%)
        update_job(job_id, status="captions", stage="Captions", progress=75, log_msg="Generating word-highlight subtitles & meme action captions...")
        words = transcript.get("words", [])
        template_name = opts.get("template", "classic-white")
        clip_caption_map = {}

        for i, clip in enumerate(selected_clips):
            clip_idx = i + 1
            clip_ass_path = job_output_dir / f"clip_{clip_idx:02d}.ass"
            clip_srt_path = job_output_dir / f"clip_{clip_idx:02d}.srt"
            
            _, _, action_caps = generate_clip_captions(
                words=words,
                clip_start=clip["start"],
                clip_end=clip["end"],
                output_ass_path=clip_ass_path,
                output_srt_path=clip_srt_path,
                template_name=template_name
            )
            clip_caption_map[clip_idx] = {
                "ass": clip_ass_path,
                "srt": clip_srt_path,
                "action_captions": action_caps
            }

        progress_callback(84, "Subtitles and action captions ready", "Captions")

        # Stage 7: Render clips (85-100%)
        update_job(job_id, status="rendering", stage="Rendering", progress=85, log_msg="Rendering vertical 1080x1920 split-screen clips with subtitles...")
        
        rendered_clips = []
        total_clips = len(selected_clips)

        for i, clip in enumerate(selected_clips):
            clip_idx = i + 1
            clip_id = f"{job_id}_{clip_idx:02d}"
            output_clip_path = job_output_dir / f"clip_{clip_idx:02d}.mp4"
            thumb_path = job_output_dir / f"clip_{clip_idx:02d}_thumb.jpg"
            captions_info = clip_caption_map.get(clip_idx, {})

            # Progress from 85% to 98%
            render_pct = int(85 + ((i + 1) / total_clips) * 13)
            progress_callback(render_pct, f"Rendering split-screen reel {clip_idx}/{total_clips} ({clip['duration']}s)...", "Rendering")

            render_vertical_clip(
                source_video=video_path,
                start=clip["start"],
                end=clip["end"],
                output_path=output_clip_path,
                layout=layout_info,
                thumb_path=thumb_path,
                ass_path=captions_info.get("ass"),
                add_progress_bar=True,
                quality=opts.get("quality", "hd")
            )

            clip_record = {
                "id": clip_id,
                "job_id": job_id,
                "index_num": clip_idx,
                "start": clip["start"],
                "end": clip["end"],
                "duration": clip["duration"],
                "score": clip["score"],
                "score_breakdown": clip["score_breakdown"],
                "video_path": str(output_clip_path),
                "srt_path": str(captions_info.get("srt")) if captions_info.get("srt") else None,
                "ass_path": str(captions_info.get("ass")) if captions_info.get("ass") else None,
                "thumb_path": str(thumb_path) if thumb_path.exists() else None,
                "template": template_name,
                "action_captions": captions_info.get("action_captions", [])
            }
            create_clip(clip_record)
            rendered_clips.append(clip_record)

        # Mark done
        update_job(
            job_id=job_id,
            status="done",
            stage="Completed",
            progress=100,
            log_msg=f"Successfully rendered {len(rendered_clips)} clips!"
        )

        return get_job(job_id)

    except Exception as e:
        logger.exception(f"Pipeline failed for job {job_id}: {e}")
        update_job(
            job_id=job_id,
            status="failed",
            stage="Failed",
            error=str(e),
            log_msg=f"Error: {str(e)}"
        )
        raise
