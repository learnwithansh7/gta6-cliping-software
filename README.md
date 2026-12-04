# GTA Clipper 🎬🔥

> **Autonomous AI-Powered Short Video Generator for TikTok, Instagram Reels, and YouTube Shorts.**
> Paste ONE video link (YouTube live stream, Twitch VOD, or local MP4) and automatically generate finished vertical 1080x1920 split-screen clips with reaction facecam, gameplay, meme action captions, and word-by-word highlighted subtitles.

---

## 🚀 Features

- **Split-Screen Vertical Output (1080x1920)**:
  - **Top 40%**: Streamer facecam reaction overlay.
  - **Bottom 60%**: Gameplay action (centered and scaled).
  - **Middle**: Bold uppercase meme action captions (e.g. `*WAIT WHAT*`, `*NO WAY*`, `*TRIES AGAIN*`, `*GETS CHASED*`).
  - **Lower Middle**: Word-by-word highlighted subtitles (current active word in yellow with pop effect).
  - **Bottom**: Smooth animated progress bar.
- **🔴 Real-Time Live Stream Auto-Clipper (Chat Pulse)**:
  - Monitors active YouTube Live streams while the streamer is still broadcasting.
  - Automatically detects **Live Chat Velocity Spikes** (sudden bursts of `lol`, `omg`, `wtf`, `bhai`, `dead`, and emojis 😂💀🔥).
  - When the chat explodes, it automatically cuts and renders a 1080x1920 reel of the peak reaction moment before the stream even ends!
  - Real-time live chat messages-per-second (MPS) telemetry pulse chart in the UI.
  - Instant manual **"⚡ Clip That Now!"** button to capture any live moment with one click.
- **Auto Layout Detection**:
  - Samples video frames, locates the facecam overlay box using OpenCV face tracking, expands by 2.3x for reaction framing, and clamps to frame boundaries.
  - Manual box adjustment available in the UI ("Fix manually" fallback).
- **Multi-Signal Virality Scoring (0-100)**:
  - **Audio Loudness**: Librosa RMS energy, peak volume, screams, and laughter.
  - **Hype Keywords**: Detects high-energy gaming phrases ("no way", "bro", "let's go", "wait", "holy shit", "again", etc.).
  - **Hook Opening**: Analyzes sentence structure for strong questions (`?`), exclamations (`!`), or numeric claims.
  - **Heatmap**: Leverages YouTube's "most replayed" viewer retention heatmap peaks.
  - **Optional Free Web-Cloud AI (`Duck.ai`, `Gemini`, `ChatGPT`, `Claude`)**: Semantic Hook / Flow / Value / Trend rating with zero paid API keys and automatic fallback to rule-based scoring.
- **📺 Direct YouTube Shorts Upload & AI SEO**:
  - Connect your YouTube channel via Google OAuth 2.0 (`client_secret.json`).
  - Automatically generates short viral **Titles** with `#shorts`, keyword-rich **Descriptions** with hashtags, and **25+ viral SEO tags** using Free Web-Cloud AI.
  - Upload or schedule vertical `1080x1920` Shorts directly from any clip card.
- **Low-RAM CPU Engine (8 GB RAM Friendly)**:
  - Runs 100% on CPU without requiring an expensive GPU.
  - Whisper speech recognition in `int8` quantization (`tiny`, `base`, or `small`).
  - Direct FFmpeg + ASS subtitle filtergraph rendering (zero heavy Chromium / Remotion memory overhead).
  - Transcript caching: subsequent trims or template changes render in seconds without re-transcribing.
- **Web UI & REST API**:
  - Modern React + TypeScript + Tailwind CSS interface.
  - Real-time stage stepper and live terminal logging.
  - Inline video trimming and subtitle template switching.
  - HTTP 206 Partial Content video streaming for smooth scrubbing.

---

## 🛠️ Tech Stack

- **Backend**: Python 3.11+, FastAPI, Uvicorn, SQLite, `yt-dlp`, FFmpeg (Gyan.dev), `faster-whisper`, `soundfile`, `librosa`, `opencv-python`.
- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, Lucide Icons.
- **Subtitles & Fonts**: Advanced SubStation Alpha (`.ass`), Anton, Bangers, Impact.

---

## ⚡ Quick Start

### 1. Prerequisites
- **Windows 10 / 11**
- **FFmpeg**: If not already installed:
  ```powershell
  winget install Gyan.FFmpeg
  ```
- **Python 3.11+** and **Node.js 18+**

### 2. Launch App
Double-click `run.bat` in the project root:
```bat
run.bat
```
This automatically verifies FFmpeg, starts the backend server, and opens your browser at:
👉 **`http://localhost:8000`**

---

## 💻 CLI Usage (Direct Terminal Execution)

You can also run the clipping pipeline directly from PowerShell:

```powershell
cd D:\Projects\gta-clipper
.\backend\venv\Scripts\python.exe backend/app/cli.py --url "https://www.youtube.com/live/LMbea5SozeM" --clips 4 --from-middle
```

### CLI Options:
| Flag | Description | Default |
|---|---|---|
| `--url`, `-u` | YouTube/Twitch URL or local file path | *(Required)* |
| `--clips`, `-c` | Number of clips to extract | `5` |
| `--min-len` | Minimum clip duration (sec) | `15` |
| `--max-len` | Maximum clip duration (sec) | `45` |
| `--from-middle` | Focus on middle gameplay (skips long stream intros) | `False` |
| `--template`, `-t` | Subtitle template (`classic-white`, `yellow-pop`, `meme-bold`) | `classic-white` |
| `--model`, `-m` | Whisper model (`tiny`, `base`, `small`) | `base` |
| `--section`, `-s` | Slice long stream (e.g. `00:05:00-00:15:00`) | Auto-caps >1hr |

---

## 📂 Project Structure

```
gta-clipper/
  backend/
    app/
      main.py            # FastAPI REST API, streaming, and static SPA serving
      config.py          # Environment, paths, scoring weights, hype words
      db.py              # SQLite jobs & clips database
      jobs.py            # Sequential background worker & stage reporter
      cli.py             # Command-line pipeline runner
      llm.py             # Optional Gemini API scoring & captions
      pipeline/
        download.py      # yt-dlp ingest, SHA-256 URL caching, section slicing
        audio.py         # 16kHz mono WAV extract, RMS energy analysis
        transcribe.py    # faster-whisper int8 speech transcription
        layout.py        # Facecam clustering & 1080x1920 layout geometry
        scoring.py       # Candidate window generation & multi-signal scoring
        captions.py      # Word-by-word highlight karaoke ASS + action captions
        render.py        # High-performance FFmpeg split-screen renderer
      templates/         # JSON caption and layout templates
    requirements.txt
  frontend/              # React + TypeScript + Vite + Tailwind web app
  fonts/                 # OFL Fonts (Anton, Bangers)
  data/
    downloads/           # Cached downloaded source videos & transcripts
    work/                # Temporary audio WAVs, frame previews
    outputs/             # Rendered MP4 clips, thumbnails, ASS/SRT files
  run.bat                # 1-Click Windows startup script
  README.md
```

---

## 🎨 Subtitle Templates

Located in `backend/app/templates/`:
- `classic-white.json`: Crisp white text, vivid yellow active-word highlight, black outline.
- `yellow-pop.json`: High-contrast yellow primary text with white glow.
- `meme-bold.json`: Anton uppercase heavy font with thick black outline.

---

## ⚖️ Compliance Notice
*Only clip content you own or have permission to use.*
