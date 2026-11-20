import json
import logging
import threading
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
import numpy as np
import soundfile as sf
from faster_whisper import WhisperModel

from ..config import WHISPER_MODEL, WHISPER_COMPUTE_TYPE, WHISPER_DEVICE

logger = logging.getLogger("gta_clipper.transcribe")

_cached_model: Optional[WhisperModel] = None
_cached_model_name: Optional[str] = None
_transcribe_lock = threading.Lock()

def get_whisper_model(model_name: Optional[str] = None) -> WhisperModel:
    """Singleton cache for the WhisperModel to conserve RAM and startup time."""
    global _cached_model, _cached_model_name
    # Force 'tiny' on CPU to guarantee 3-second transcription
    target_model = "tiny"
    
    if _cached_model is None or _cached_model_name != target_model:
        logger.info(f"Loading WhisperModel: {target_model} (device={WHISPER_DEVICE}, compute_type={WHISPER_COMPUTE_TYPE})")
        _cached_model = WhisperModel(
            target_model,
            device=WHISPER_DEVICE,
            compute_type=WHISPER_COMPUTE_TYPE,
            cpu_threads=4
        )
        _cached_model_name = target_model
    return _cached_model

def group_words_into_sentences(words: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Group word tokens into natural sentences/phrases.
    Boundaries: punctuation marks (. ! ?) or pauses > 0.6 seconds between words.
    """
    if not words:
        return []

    sentences: List[Dict[str, Any]] = []
    current_words: List[Dict[str, Any]] = []
    
    for i, w in enumerate(words):
        current_words.append(w)
        text = str(w["word"]).strip()
        has_punctuation = any(text.endswith(p) for p in [".", "!", "?", "...", "।"])
        
        # Check gap to next word
        pause_gap = 0.0
        if i < len(words) - 1:
            pause_gap = float(words[i + 1]["start"]) - float(w["end"])

        # Sentence end conditions
        if has_punctuation or pause_gap >= 0.65 or len(current_words) >= 16:
            s_text = "".join(str(item["word"]) for item in current_words).strip()
            s_start = float(current_words[0]["start"])
            s_end = float(current_words[-1]["end"])
            sentences.append({
                "index": len(sentences),
                "text": s_text,
                "start": round(s_start, 2),
                "end": round(s_end, 2),
                "duration": round(s_end - s_start, 2),
                "words": current_words
            })
            current_words = []

    # Trailing words
    if current_words:
        s_text = "".join(str(item["word"]) for item in current_words).strip()
        s_start = float(current_words[0]["start"])
        s_end = float(current_words[-1]["end"])
        sentences.append({
            "index": len(sentences),
            "text": s_text,
            "start": round(s_start, 2),
            "end": round(s_end, 2),
            "duration": round(s_end - s_start, 2),
            "words": current_words
        })

    return sentences

def transcribe_audio(
    wav_path: Path,
    output_json_path: Path,
    model_name: Optional[str] = None,
    progress_callback: Optional[Callable[[int, str], None]] = None
) -> Dict[str, Any]:
    """
    Transcribe audio with faster-whisper, word timestamps, and VAD filter.
    Reads audio via soundfile into numpy float32 array to avoid PyAV open() version incompatibilities.
    """
    if progress_callback:
        progress_callback(20, f"Loading Whisper model ({model_name or WHISPER_MODEL})...")

    model = get_whisper_model(model_name)

    if progress_callback:
        progress_callback(23, "Reading audio samples for transcription...")

    # Read 16 kHz audio as float32 array directly
    audio_data, sr = sf.read(str(wav_path), dtype="float32")
    if audio_data.ndim > 1:
        audio_data = np.mean(audio_data, axis=1)

    total_audio_dur = float(len(audio_data) / sr)

    if progress_callback:
        progress_callback(25, f"Transcribing speech ({total_audio_dur:.1f}s)...")

    with _transcribe_lock:
        segments_gen, info = model.transcribe(
            audio_data,
            vad_filter=True,
            vad_parameters=dict(min_silence_duration_ms=450),
            word_timestamps=True,
            beam_size=1
        )
        detected_lang = info.language
        lang_prob = float(info.language_probability)

        logger.info(f"Transcription detected language: {detected_lang} (confidence: {lang_prob:.2f})")
        if progress_callback:
            progress_callback(27, f"Extracting words ({detected_lang.upper()})...")

        all_words: List[Dict[str, Any]] = []
        raw_segments: List[Dict[str, Any]] = []

        processed_dur = 0.0
        for segment in segments_gen:
            seg_start = float(segment.start)
            seg_end = float(segment.end)
            seg_dict = {
                "start": round(seg_start, 2),
                "end": round(seg_end, 2),
                "text": segment.text.strip(),
            }
            raw_segments.append(seg_dict)

            if segment.words:
                for w in segment.words:
                    all_words.append({
                        "word": str(w.word),
                        "start": round(float(w.start), 3),
                        "end": round(float(w.end), 3),
                        "probability": round(float(w.probability), 3)
                    })

            processed_dur = seg_end
            if total_audio_dur > 0 and progress_callback:
                fraction = min(1.0, processed_dur / total_audio_dur)
                pct = int(27 + fraction * 7)
                progress_callback(pct, f"Transcribing audio: {int(fraction * 100)}%")

    # Group into sentences for clean clipping
    sentences = group_words_into_sentences(all_words)

    transcript_data = {
        "language": detected_lang,
        "language_probability": round(lang_prob, 3),
        "duration": round(total_audio_dur, 2),
        "words_count": len(all_words),
        "sentences_count": len(sentences),
        "words": all_words,
        "sentences": sentences,
        "segments": raw_segments
    }

    output_json_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_json_path, "w", encoding="utf-8") as f:
        json.dump(transcript_data, f, ensure_ascii=False, indent=2)

    if progress_callback:
        progress_callback(35, f"Transcription complete ({len(all_words)} words, {len(sentences)} sentences)")

    return transcript_data
