import argparse
import logging
import sys
import uuid
from pathlib import Path

# Add project root to sys.path so backend module can be imported cleanly
BASE_DIR = Path(__file__).resolve().parent.parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from backend.app.config import check_ffmpeg, check_ffprobe, DEFAULT_CLIPS_COUNT, MIN_CLIP_LEN, MAX_CLIP_LEN, WHISPER_MODEL
from backend.app.db import init_db, create_job, get_clips_for_job, get_job
from backend.app.jobs import run_pipeline

def setup_logging():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S"
    )

def main():
    setup_logging()
    print("=" * 60)
    print("   GTA CLIPPER - Phase 1 CLI Pipeline Runner")
    print("=" * 60)

    # 1. Check prerequisites
    if not check_ffmpeg():
        print("\n[ERROR] ffmpeg is not installed or not in PATH!")
        print("Please install ffmpeg using Windows Package Manager:")
        print("   winget install Gyan.FFmpeg")
        print("Or download from https://www.gyan.dev/ffmpeg/builds/ and add to PATH.\n")
        sys.exit(1)

    # 2. Parse arguments
    parser = argparse.ArgumentParser(description="GTA Clipper Phase 1 Pipeline")
    parser.add_argument("--url", "-u", type=str, required=True, help="Video URL (YouTube/Twitch) or path to local mp4")
    parser.add_argument("--clips", "-c", type=int, default=DEFAULT_CLIPS_COUNT, help=f"Number of clips to generate (default: {DEFAULT_CLIPS_COUNT})")
    parser.add_argument("--min-len", type=int, default=MIN_CLIP_LEN, help=f"Minimum clip duration in sec (default: {MIN_CLIP_LEN})")
    parser.add_argument("--max-len", type=int, default=MAX_CLIP_LEN, help=f"Maximum clip duration in sec (default: {MAX_CLIP_LEN})")
    parser.add_argument("--section", "-s", type=str, default=None, help="Optional time section for long streams (e.g. '00:05:00-00:15:00')")
    parser.add_argument("--from-middle", action="store_true", help="Focus clip selection on the middle gameplay action")
    parser.add_argument("--template", "-t", type=str, default="classic-white", choices=["classic-white", "yellow-pop", "meme-bold"], help="Caption template (default: classic-white)")
    parser.add_argument("--model", "-m", type=str, default=WHISPER_MODEL, help=f"Whisper model: tiny, base, small (default: {WHISPER_MODEL})")

    args = parser.parse_args()

    # 3. Init DB
    init_db()

    job_id = f"job_{uuid.uuid4().hex[:10]}"
    options = {
        "clips": args.clips,
        "min_len": args.min_len,
        "max_len": args.max_len,
        "whisper_model": args.model,
        "section": args.section,
        "from_middle": args.from_middle,
        "template": args.template
    }

    create_job(job_id, args.url, options)
    print(f"\n[+] Created Job ID: {job_id}")
    print(f"[+] Source: {args.url}")
    print(f"[+] Clips to extract: {args.clips} (durations: {args.min_len}s - {args.max_len}s)")
    print(f"[+] Whisper Model: {args.model}\n")

    try:
        run_pipeline(job_id, args.url, options)
        
        job = get_job(job_id)
        clips = get_clips_for_job(job_id)

        print("\n" + "=" * 60)
        print("   PHASE 1 PIPELINE RUN SUCCESSFUL!")
        print("=" * 60)
        print(f"Status: {job.get('status')}")
        print(f"Video Title: {job.get('metadata', {}).get('title')}")
        print(f"Total Clips Generated: {len(clips)}\n")

        for c in clips:
            print(f"--- Clip #{c['index_num']} ---")
            print(f"  Score: {c['score']}/100")
            print(f"  Range: {c['start']}s -> {c['end']}s ({c['duration']}s)")
            print(f"  File : {c['video_path']}")
            print(f"  Breakdown: {c['score_breakdown']}")
            print()

        print("Done.")

    except Exception as e:
        print(f"\n[FATAL ERROR] Job execution failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
