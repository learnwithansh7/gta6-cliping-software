import logging
import re
from typing import Any, Callable, Dict, List, Optional, Tuple
from ..config import DEFAULT_HYPE_WORDS, DEFAULT_WEIGHTS

logger = logging.getLogger("gta_clipper.scoring")

def generate_candidate_windows(
    sentences: List[Dict[str, Any]],
    total_duration: float,
    min_len: float = 15.0,
    max_len: float = 45.0
) -> List[Dict[str, Any]]:
    """
    Generate candidate clipping windows between min_len and max_len seconds
    aligned to sentence boundaries, with 0.3s total padding (0.15s start/end).
    """
    candidates: List[Dict[str, Any]] = []

    # If transcript has sentences, use sentence boundaries
    if sentences:
        n = len(sentences)
        for i in range(n):
            for j in range(i, n):
                s_start = sentences[i]["start"]
                s_end = sentences[j]["end"]
                raw_dur = s_end - s_start

                if raw_dur < min_len:
                    continue
                if raw_dur > max_len:
                    break # subsequent j will only be longer

                pad_start = max(0.0, round(s_start - 0.15, 3))
                pad_end = min(total_duration, round(s_end + 0.15, 3))
                win_dur = round(pad_end - pad_start, 3)

                window_sentences = sentences[i : j + 1]
                window_text = " ".join(s["text"] for s in window_sentences).strip()

                candidates.append({
                    "start": pad_start,
                    "end": pad_end,
                    "duration": win_dur,
                    "first_sentence": sentences[i]["text"],
                    "text": window_text,
                    "sentences": window_sentences,
                    "sentence_indices": (i, j)
                })

    # Fallback if no speech/sentences found in video (e.g. pure gameplay or music)
    if not candidates and total_duration > 0:
        step = 10.0
        cur = 0.0
        while cur + min_len <= total_duration:
            cur_end = min(total_duration, cur + 30.0)
            candidates.append({
                "start": round(cur, 3),
                "end": round(cur_end, 3),
                "duration": round(cur_end - cur, 3),
                "first_sentence": "",
                "text": "",
                "sentences": [],
                "sentence_indices": (-1, -1)
            })
            cur += step

    return candidates

def compute_hype_score(text: str, hype_words: Optional[List[str]] = None) -> Tuple[float, List[str]]:
    """
    Score hype words presence in text (0-100).
    """
    if not text:
        return 0.0, []

    words_list = hype_words or DEFAULT_HYPE_WORDS
    lower_text = text.lower()
    found: List[str] = []

    for hw in words_list:
        pattern = r"\b" + re.escape(hw.lower()) + r"\b"
        if re.search(pattern, lower_text):
            found.append(hw)

    count = len(found)
    if count == 0:
        score = 10.0
    elif count == 1:
        score = 45.0
    elif count == 2:
        score = 70.0
    elif count == 3:
        score = 88.0
    else:
        score = min(100.0, 90.0 + (count - 3) * 3.0)

    return round(score, 1), found

def compute_hook_score(first_sentence: str) -> Tuple[float, str]:
    """
    Score hook strength of the opening sentence (0-100).
    Questions, exclamations, numbers, and curiosity drivers get boosted.
    """
    if not first_sentence:
        return 20.0, "No opening speech"

    text = first_sentence.strip()
    lower = text.lower()

    if "?" in text:
        return 90.0, "Question hook (?)"
    if "!" in text:
        return 85.0, "Exclamation / high energy (!)"
    
    hook_keywords = [
        "watch this", "what if", "how to", "secret", "never", "crazy",
        "holy", "look at", "wait till", "wait until", "omg", "bruh", "bro"
    ]
    for kw in hook_keywords:
        if kw in lower:
            return 80.0, f"Curiosity hook keyword ('{kw}')"

    # Number / stats hook (e.g., "$1,000,000", "5 things", "level 100")
    if re.search(r"(\$|\b\d+\b)", text):
        return 75.0, "Numbers / stats hook"

    # Default moderate hook
    return 40.0, "Standard opening statement"

def compute_heatmap_score(start: float, end: float, heatmap: List[Dict[str, Any]]) -> Optional[float]:
    """
    Score YouTube "Most Replayed" heatmap for the time window (0-100).
    Returns None if no heatmap is available.
    """
    if not heatmap:
        return None

    # yt-dlp heatmap entries typically contain start_time, end_time, and value (0.0 to 1.0)
    matched_vals: List[float] = []
    for point in heatmap:
        p_start = point.get("start_time", 0.0)
        p_end = point.get("end_time", p_start + 1.0)
        # Check overlap
        if max(start, p_start) < min(end, p_end):
            val = point.get("value", 0.0)
            matched_vals.append(val)

    if not matched_vals:
        return None

    avg_val = sum(matched_vals) / len(matched_vals)
    return round(min(100.0, avg_val * 100.0), 1)

def score_and_rank_candidates(
    candidates: List[Dict[str, Any]],
    energy_data: Dict[str, Any],
    heatmap_data: Optional[List[Dict[str, Any]]] = None,
    weights: Optional[Dict[str, float]] = None,
    hype_words: Optional[List[str]] = None,
    top_n: int = 5,
    min_gap: float = 4.0,
    total_duration: float = 0.0,
    progress_callback: Optional[Callable[[int, str], None]] = None
) -> List[Dict[str, Any]]:
    """
    Score all candidate windows, normalize weights when signals are absent,
    and greedily select top_n non-overlapping clips.
    """
    from .audio import get_window_energy

    active_weights_base = weights or DEFAULT_WEIGHTS
    scored_candidates: List[Dict[str, Any]] = []

    if progress_callback:
        progress_callback(55, f"Scoring {len(candidates)} candidate clips with rule signals...")

    for idx, cand in enumerate(candidates):
        start = cand["start"]
        end = cand["end"]

        # 1. Audio energy signal
        audio_info = get_window_energy(energy_data, start, end)
        audio_score = audio_info["score"]

        # 2. Hype words signal
        hype_score, matched_hype = compute_hype_score(cand["text"], hype_words)

        # 3. Hook signal
        hook_score, hook_reason = compute_hook_score(cand["first_sentence"])

        # 4. Heatmap signal (optional)
        heatmap_score = compute_heatmap_score(start, end, heatmap_data or [])

        # Breakdown dictionary
        breakdown: Dict[str, Any] = {
            "audio": {
                "score": audio_score,
                "mean_rms": audio_info["mean"],
                "peak_rms": audio_info["peak"]
            },
            "hype": {
                "score": hype_score,
                "words": matched_hype
            },
            "hook": {
                "score": hook_score,
                "reason": hook_reason
            }
        }

        # Available score values for normalization
        signal_scores: Dict[str, float] = {
            "audio": audio_score,
            "hype": hype_score,
            "hook": hook_score
        }

        if heatmap_score is not None:
            breakdown["heatmap"] = {"score": heatmap_score}
            signal_scores["heatmap"] = heatmap_score

        # Re-normalize weights based on available signals
        total_weight = sum(active_weights_base.get(sig, 0.0) for sig in signal_scores)
        if total_weight <= 0:
            total_weight = 1.0

        composite_score = sum(
            active_weights_base.get(sig, 0.0) * score
            for sig, score in signal_scores.items()
        ) / total_weight

        cand_copy = dict(cand)
        cand_copy["score"] = round(composite_score, 1)
        cand_copy["score_breakdown"] = breakdown
        scored_candidates.append(cand_copy)

    # Sort candidates descending by score
    scored_candidates.sort(key=lambda c: c["score"], reverse=True)

    if progress_callback:
        progress_callback(68, f"Filtering top {top_n} clips with min gap {min_gap}s...")

    # Pass 1: Strict non-overlapping selection with min_gap
    selected_clips: List[Dict[str, Any]] = []
    for cand in scored_candidates:
        if len(selected_clips) >= top_n:
            break

        c_start = cand["start"]
        c_end = cand["end"]

        conflict = False
        for chosen in selected_clips:
            if not (c_end + min_gap <= chosen["start"] or c_start >= chosen["end"] + min_gap):
                conflict = True
                break

        if not conflict:
            selected_clips.append(cand)

    # Pass 2: If still fewer than top_n, relax gap to 1.0s to fill slots from candidate speech windows
    if len(selected_clips) < top_n:
        for cand in scored_candidates:
            if len(selected_clips) >= top_n:
                break
            if any(c["start"] == cand["start"] and c["end"] == cand["end"] for c in selected_clips):
                continue
            c_start = cand["start"]
            c_end = cand["end"]
            conflict = False
            for chosen in selected_clips:
                if not (c_end + 1.0 <= chosen["start"] or c_start >= chosen["end"] + 1.0):
                    conflict = True
                    break
            if not conflict:
                selected_clips.append(cand)

    # Pass 3: If speech was sparse, fill remaining slots with highest audio energy moments
    if len(selected_clips) < top_n and total_duration > 20:
        step = 5.0
        cur = 0.0
        extra_cands: List[Dict[str, Any]] = []
        clip_len = 18.0
        while cur + clip_len <= total_duration:
            c_start = cur
            c_end = cur + clip_len
            conflict = False
            for chosen in selected_clips:
                if not (c_end <= chosen["start"] or c_start >= chosen["end"]):
                    conflict = True
                    break
            if not conflict:
                audio_info = get_window_energy(energy_data, c_start, c_end)
                extra_cands.append({
                    "start": round(c_start, 2),
                    "end": round(c_end, 2),
                    "duration": clip_len,
                    "first_sentence": "",
                    "text": "",
                    "sentences": [],
                    "sentence_indices": (-1, -1),
                    "score": round(audio_info["score"], 1),
                    "score_breakdown": {
                        "audio": audio_info,
                        "hype": {"score": 0, "words": []},
                        "hook": {"score": 0, "reason": "action"}
                    }
                })
            cur += step

        extra_cands.sort(key=lambda x: x["score"], reverse=True)
        for ec in extra_cands:
            if len(selected_clips) >= top_n:
                break
            conflict = False
            for chosen in selected_clips:
                if not (ec["end"] <= chosen["start"] or ec["start"] >= chosen["end"]):
                    conflict = True
                    break
            if not conflict:
                selected_clips.append(ec)

    # Ensure clean 1-based sequential indexing
    for i, c in enumerate(selected_clips):
        c["index_num"] = i + 1

    if progress_callback:
        progress_callback(75, f"Selected {len(selected_clips)} viral candidate clips")

    return selected_clips
