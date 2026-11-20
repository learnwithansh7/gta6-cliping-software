import os
import shutil
from pathlib import Path
from typing import Dict, List, Tuple
from dotenv import load_dotenv

# Base Directory points to gta-clipper/
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# Load environment variables
ENV_FILE = BASE_DIR / ".env"
if ENV_FILE.exists():
    load_dotenv(ENV_FILE)
else:
    load_dotenv()

# Data Paths
DATA_DIR = BASE_DIR / "data"
DOWNLOADS_DIR = DATA_DIR / "downloads"
WORK_DIR = DATA_DIR / "work"
OUTPUTS_DIR = DATA_DIR / "outputs"
TEMPLATES_DIR = BASE_DIR / "backend" / "app" / "templates"
FONTS_DIR = BASE_DIR / "fonts"
DB_PATH = DATA_DIR / "gta_clipper.db"

# Ensure runtime directories exist
for folder in [DATA_DIR, DOWNLOADS_DIR, WORK_DIR, OUTPUTS_DIR, TEMPLATES_DIR, FONTS_DIR]:
    folder.mkdir(parents=True, exist_ok=True)

# Server Config
HOST = os.getenv("HOST", "127.0.0.1")
PORT = int(os.getenv("PORT", "8000"))

# AI & Model Config
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "tiny").strip()
WHISPER_COMPUTE_TYPE = os.getenv("WHISPER_COMPUTE_TYPE", "int8").strip()
WHISPER_DEVICE = "cpu"

# Pipeline Defaults
MIN_CLIP_LEN = int(os.getenv("MIN_CLIP_LEN", "15"))
MAX_CLIP_LEN = int(os.getenv("MAX_CLIP_LEN", "45"))
DEFAULT_CLIPS_COUNT = int(os.getenv("DEFAULT_CLIPS_COUNT", "5"))
MAX_CACHE_DAYS = int(os.getenv("MAX_CACHE_DAYS", "7"))

# Default Hype Words (can be edited/extended)
DEFAULT_HYPE_WORDS: List[str] = [
    "no way", "bro", "wtf", "oh my god", "let's go", "lets go", "wait", "dead",
    "help", "run", "again", "bruh", "what", "insane", "omg", "crazy", "headshot",
    "clutch", "killed", "die", "cops", "chase", "busted", "wasted", "holy shit",
    "are you kidding", "how", "watch this", "shut up", "yo", "damn", "gg"
]

# Scoring Weights
DEFAULT_WEIGHTS: Dict[str, float] = {
    "audio": 0.25,
    "hype": 0.20,
    "hook": 0.10,
    "facecam_motion": 0.15,
    "gameplay_motion": 0.15,
    "heatmap": 0.10,
    "llm": 0.05
}

def check_ffmpeg() -> bool:
    """Check if ffmpeg is available on the system PATH."""
    return shutil.which("ffmpeg") is not None

def check_ffprobe() -> bool:
    """Check if ffprobe is available on the system PATH."""
    return shutil.which("ffprobe") is not None

def check_ffmpeg_installed() -> Tuple[bool, str]:
    """Check ffmpeg status and version line."""
    if not shutil.which("ffmpeg"):
        return False, "Not found on system PATH"
    try:
        import subprocess
        res = subprocess.run(["ffmpeg", "-version"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=5)
        first_line = res.stdout.splitlines()[0] if res.stdout else "Available"
        return True, first_line
    except Exception as e:
        return True, "Available"
