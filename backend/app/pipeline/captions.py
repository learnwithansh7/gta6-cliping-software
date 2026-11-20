import json
import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..config import TEMPLATES_DIR

logger = logging.getLogger("gta_clipper.captions")

def format_ass_time(seconds: float) -> str:
    """Format seconds into ASS timestamp: H:MM:SS.cc"""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    centis = int(round((seconds - int(seconds)) * 100))
    if centis >= 100:
        centis = 99
    return f"{hours}:{minutes:02d}:{secs:02d}.{centis:02d}"

def format_srt_time(seconds: float) -> str:
    """Format seconds into SRT timestamp: HH:MM:SS,mmm"""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int(round((seconds - int(seconds)) * 1000))
    if millis >= 1000:
        millis = 999
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"

def load_template(template_name: str) -> Dict[str, Any]:
    """Load template JSON file or fallback to classic-white."""
    tmpl_path = TEMPLATES_DIR / f"{template_name}.json"
    if not tmpl_path.exists():
        tmpl_path = TEMPLATES_DIR / "classic-white.json"
    
    if tmpl_path.exists():
        with open(tmpl_path, "r", encoding="utf-8") as f:
            return json.load(f)
    
    return {
        "name": "classic-white",
        "font_name": "Impact",
        "font_size": 26,
        "primary_color": "&H00FFFFFF",
        "highlight_color": "&H0000FFFF",
        "outline_color": "&H00000000",
        "outline_width": 4.5,
        "shadow_depth": 2.0,
        "subtitle_y_offset": 820,
        "action_caption": {
            "font_name": "Impact",
            "font_size": 38,
            "color": "&H0000FFFF",
            "outline_color": "&H00000000",
            "outline_width": 5.0,
            "y_offset": 730,
            "duration": 2.0
        }
    }

def detect_action_captions(
    clip_words: List[Dict[str, Any]],
    clip_start: float,
    clip_end: float
) -> List[Dict[str, Any]]:
    """
    Rule-based meme action caption detection:
    Detects key exciting gaming moments and maps to bold meme captions:
    e.g. *NO WAY*, *TRIES AGAIN*, *WATCH THIS*, *GETS CHASED*, *CRASHES*, *INSANE*.
    """
    captions = []
    text_full = " ".join(w["word"] for w in clip_words).lower()

    action_rules = [
        (r"\b(again|try again|wapis|phir se)\b", "*TRIES AGAIN*"),
        (r"\b(no way|impossible|ho nahi sakta|nah)\b", "*NO WAY*"),
        (r"\b(cops|police|chase|chasing|busted)\b", "*GETS CHASED*"),
        (r"\b(crash|hit|thuk gayi|accident|boom)\b", "*CRASHES*"),
        (r"\b(watch this|look|dekho|dekhna)\b", "*WATCH THIS*"),
        (r"\b(oh my god|omg|holy|bhai re)\b", "*OH MY GOD*"),
        (r"\b(run|bhago|escape|niklo)\b", "*ESCAPING*"),
        (r"\b(let's go|lets go|chalo|yesss)\b", "*LET'S GO*"),
        (r"\b(dead|mar gaya|kill|wasted)\b", "*WASTED*"),
        (r"\b(wait|ruko|suno|kya)\b", "*WAIT WHAT*")
    ]

    for pattern, label in action_rules:
        match = re.search(pattern, text_full)
        if match:
            # Find the word timestamp for this match
            matched_word = match.group(0).split()[0]
            action_time = 0.5
            for w in clip_words:
                if matched_word in w["word"].lower():
                    action_time = max(0.0, w["start"] - clip_start)
                    break
            
            # Avoid overlaps with existing action captions
            conflict = any(abs(c["time"] - action_time) < 2.5 for c in captions)
            if not conflict and len(captions) < 3:
                captions.append({
                    "text": label,
                    "time": round(action_time, 2),
                    "duration": 2.0
                })

    # If no rule matched, insert one strong hook at opening 0.5s
    if not captions:
        captions.append({
            "text": "*WATCH THIS*",
            "time": 0.5,
            "duration": 2.0
        })

    return captions

def generate_clip_captions(
    words: List[Dict[str, Any]],
    clip_start: float,
    clip_end: float,
    output_ass_path: Path,
    output_srt_path: Optional[Path] = None,
    template_name: str = "classic-white"
) -> Tuple[Path, Optional[Path], List[Dict[str, Any]]]:
    """
    Build word-by-word highlighted subtitles and meme action captions in ASS format.
    Group words into chunks of 3-4 words. The currently spoken word is highlighted (e.g. yellow).
    """
    tmpl = load_template(template_name)
    output_ass_path.parent.mkdir(parents=True, exist_ok=True)

    # Filter words belonging to this clip
    clip_words = [
        w for w in words
        if w["start"] >= clip_start - 0.2 and w["end"] <= clip_end + 0.2
    ]

    # Generate action captions
    action_caps = detect_action_captions(clip_words, clip_start, clip_end)

    # ASS Header and Styles
    font_name = tmpl.get("font_name", "Impact")
    font_size = int(tmpl.get("font_size", 26) * 2.0) # Scale for 1080p
    primary_color = tmpl.get("primary_color", "&H00FFFFFF") # White
    highlight_color = tmpl.get("highlight_color", "&H0000FFFF") # Yellow
    outline_color = tmpl.get("outline_color", "&H00000000")
    outline_w = float(tmpl.get("outline_width", 5.0))
    sub_y = int(tmpl.get("subtitle_y_offset", 820))

    act_cfg = tmpl.get("action_caption", {})
    act_font = act_cfg.get("font_name", "Impact")
    act_size = int(act_cfg.get("font_size", 38) * 2.0)
    act_color = act_cfg.get("color", "&H0000FFFF")
    act_outline = act_cfg.get("outline_color", "&H00000000")
    act_out_w = float(act_cfg.get("outline_width", 6.0))
    act_y = int(act_cfg.get("y_offset", 730))

    ass_lines = [
        "[Script Info]",
        "Title: GTA Clipper Subtitles",
        "ScriptType: v4.00+",
        "PlayResX: 1080",
        "PlayResY: 1920",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Subtitle,{font_name},{font_size},{primary_color},&H00000000,{outline_color},&H00000000,-1,0,0,0,100,100,1,0,1,{outline_w},2,8,40,40,{sub_y},1",
        f"Style: ActionCaption,{act_font},{act_size},{act_color},&H00000000,{act_outline},&H00000000,-1,0,0,0,100,100,2,0,1,{act_out_w},3,8,40,40,{act_y},1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"
    ]

    # 1. Add Action Captions to Events
    for ac in action_caps:
        a_start = format_ass_time(ac["time"])
        a_end = format_ass_time(ac["time"] + ac["duration"])
        # Pop-in scale effect: \t(0,120,\fscx110\fscy110)
        pop_effect = "{\\fscx90\\fscy90\\t(0,100,\\fscx105\\fscy105)}"
        ass_lines.append(f"Dialogue: 1,{a_start},{a_end},ActionCaption,,0,0,0,,{pop_effect}{ac['text']}")

    # 2. Add Word-by-Word Highlight Subtitles
    chunk_size = 4
    for i in range(0, len(clip_words), chunk_size):
        chunk = clip_words[i : i + chunk_size]
        if not chunk:
            continue

        # Each word in chunk gets an event where it is highlighted in yellow
        for active_idx, target_word in enumerate(chunk):
            w_start = max(0.0, target_word["start"] - clip_start)
            w_end = max(w_start + 0.1, target_word["end"] - clip_start)

            event_start = format_ass_time(w_start)
            event_end = format_ass_time(w_end)

            # Build text where active word is highlighted
            formatted_tokens = []
            for j, w in enumerate(chunk):
                clean_w = str(w["word"]).strip().upper()
                if j == active_idx:
                    # Highlighted word with highlight color and pop scale
                    formatted_tokens.append(f"{{\\c{highlight_color}\\fscx108\\fscy108}}{clean_w}{{\\c{primary_color}\\fscx100\\fscy100}}")
                else:
                    formatted_tokens.append(clean_w)

            dialogue_text = " ".join(formatted_tokens)
            ass_lines.append(f"Dialogue: 0,{event_start},{event_end},Subtitle,,0,0,0,,{dialogue_text}")

    # Write ASS file
    with open(output_ass_path, "w", encoding="utf-8") as f:
        f.write("\n".join(ass_lines))

    # Also write clean SRT file if requested
    if output_srt_path and clip_words:
        srt_lines = []
        counter = 1
        for i in range(0, len(clip_words), chunk_size):
            chunk = clip_words[i : i + chunk_size]
            c_start = max(0.0, chunk[0]["start"] - clip_start)
            c_end = max(c_start + 0.5, chunk[-1]["end"] - clip_start)
            c_text = " ".join(str(w["word"]).strip() for w in chunk)

            srt_lines.append(f"{counter}")
            srt_lines.append(f"{format_srt_time(c_start)} --> {format_srt_time(c_end)}")
            srt_lines.append(c_text)
            srt_lines.append("")
            counter += 1

        output_srt_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_srt_path, "w", encoding="utf-8") as f:
            f.write("\n".join(srt_lines))

    return output_ass_path, output_srt_path, action_caps
