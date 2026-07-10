"""Forced alignment — real word timings from audio + transcript.

Replaces fabricated even-distribution with real word boundaries.
Tries alignment backends in priority order; falls back to
punctuation-aware distribution.

Backend priority:
  1. aeneas  — forced alignment of text to audio (pip install aeneas)
  2. whisper — transcribe + word timestamps (pip install openai-whisper)
  3. espeak-ng — phone-duration estimation summed to words
  4. punctuation-aware even distribution (last resort)
"""

from __future__ import annotations

import json
import logging
import re
import shutil
import subprocess
import tempfile
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Any

logger = logging.getLogger("videoforge.audio.forced_align")

# ---------------------------------------------------------------------------
# Whisper model cache — load once, reuse across calls
# ---------------------------------------------------------------------------
_WHISPER_MODEL_CACHE: dict[str, Any] = {}


def _get_whisper(model_name: str = "base") -> Any:
    """Return cached whisper model, loading if needed."""
    if model_name not in _WHISPER_MODEL_CACHE:
        import whisper  # type: ignore

        _WHISPER_MODEL_CACHE[model_name] = whisper.load_model(model_name)
    return _WHISPER_MODEL_CACHE[model_name]


# ---------------------------------------------------------------------------
# Alignment metadata
# ---------------------------------------------------------------------------


@dataclass
class AlignmentMetadata:
    """Quality metadata for an alignment run."""

    source: str
    confidence: float
    fallback_used: bool
    attempted_backends: tuple[str, ...] = ()


class AlignmentResult(list):
    """List of word-timing dicts with attached AlignmentMetadata.

    Behaves like a plain list for backward compatibility.
    """

    def __init__(self, iterable=(), *, metadata: AlignmentMetadata | None = None):
        super().__init__(iterable)
        self.metadata = metadata


_SOURCE_CONFIDENCE: dict[str, float] = {
    "aeneas": 0.95,
    "whisper": 0.85,
    "espeak": 0.60,
    "punctuation_estimate": 0.40,
    "none": 1.0,
}

# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def forced_align(
    text: str,
    wav_path: str,
    language: str = "en",
) -> AlignmentResult:
    """Return word timings + alignment metadata for text against wav.

    Tries real backends (aeneas -> whisper -> espeak-ng); falls back to
    punctuation-aware distribution.

    Parameters
    ----------
    text : str
        Transcript text to align.
    wav_path : str
        Path to WAV audio file.
    language : str
        Language code (default ``"en"``).

    Returns
    -------
    AlignmentResult
        List of per-word dicts (``{"text", "startMs", "endMs"}``) with
        a ``.metadata`` attribute carrying source, confidence, and
        fallback info.
    """
    words = text.split()
    if not words:
        return AlignmentResult(
            metadata=AlignmentMetadata(source="none", confidence=1.0, fallback_used=False),
        )
    if not Path(wav_path).exists():
        logger.warning("forced_align: wav missing %s, estimating", wav_path)
        return AlignmentResult(
            _punctuation_aware_estimate(text, _wav_duration_safe(wav_path)),
            metadata=AlignmentMetadata(
                source="punctuation_estimate",
                confidence=_SOURCE_CONFIDENCE["punctuation_estimate"],
                fallback_used=True,
                attempted_backends=(),
            ),
        )

    backends: list[tuple[str, Any]] = [
        ("aeneas", _align_aeneas),
        ("whisper", _align_whisper),
        ("espeak", _align_espeak),
    ]
    attempted: list[str] = []

    for name, backend in backends:
        attempted.append(name)
        try:
            result = backend(text, wav_path, language)
            if result:
                return AlignmentResult(
                    result,
                    metadata=AlignmentMetadata(
                        source=name,
                        confidence=_SOURCE_CONFIDENCE.get(name, 0.5),
                        fallback_used=len(attempted) > 1,
                        attempted_backends=tuple(attempted),
                    ),
                )
        except Exception as exc:
            logger.debug("forced_align: %s failed: %s", name, exc)

    logger.info("forced_align: no backend, using punctuation-aware estimate")
    return AlignmentResult(
        _punctuation_aware_estimate(text, _wav_duration_safe(wav_path)),
        metadata=AlignmentMetadata(
            source="punctuation_estimate",
            confidence=_SOURCE_CONFIDENCE["punctuation_estimate"],
            fallback_used=True,
            attempted_backends=tuple(attempted),
        ),
    )


# ---------------------------------------------------------------------------
# WAV duration helper
# ---------------------------------------------------------------------------


def _wav_duration_safe(path: str) -> float:
    """Read WAV duration from file size (handles streamed WAVs)."""
    try:
        with wave.open(str(path), "rb") as wf:
            fr, sw, ch = wf.getframerate(), wf.getsampwidth(), wf.getnchannels()
        db = Path(path).stat().st_size - 44
        return db / (sw * ch) / fr if db > 0 else 0.0
    except Exception:
        return 0.0


# ---------------------------------------------------------------------------
# Backend: aeneas — forced alignment via phrase-level sync + interpolation
# ---------------------------------------------------------------------------


def _aeneas_available() -> bool:
    try:
        import aeneas.tools.execute_task  # noqa: F401
        return True
    except ImportError:
        return False


def _group_phrases(words: list[str], group_size: int = 4) -> list[list[str]]:
    """Split words into phrase groups of *group_size* for better alignment."""
    return [words[i : i + group_size] for i in range(0, len(words), group_size)]


def _interpolate_word_times(
    phrase_words: list[str],
    phrase_start_ms: float,
    phrase_end_ms: float,
) -> list[dict]:
    """Distribute words evenly within a phrase's time span."""
    n = len(phrase_words)
    if n == 0:
        return []
    duration = phrase_end_ms - phrase_start_ms
    per_word = duration / n
    result = []
    for i, w in enumerate(phrase_words):
        result.append({
            "text": w,
            "startMs": phrase_start_ms + i * per_word,
            "endMs": phrase_start_ms + (i + 1) * per_word,
        })
    return result


def _align_aeneas(text: str, wav_path: str, language: str) -> list[dict] | None:
    """Align using aeneas: phrase-level sync then interpolate words."""
    if not _aeneas_available():
        return None

    words = text.split()
    # Group into phrases of 4 words for better aeneas alignment
    phrases = _group_phrases(words, group_size=4)
    phrase_texts = [" ".join(p) for p in phrases]

    with tempfile.TemporaryDirectory() as tmp:
        tmpd = Path(tmp)
        txt_file = tmpd / "align.txt"
        # One phrase per line — aeneas syncs phrases better than single words
        txt_file.write_text("\n".join(phrase_texts))
        out_json = tmpd / "align.json"

        cmd = [
            "python3",
            "-m",
            "aeneas.tools.execute_task",
            str(wav_path),
            str(txt_file),
            f"task_language={language}|os_task_file_format=json|is_text_type=plain",
            str(out_json),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if res.returncode != 0 or not out_json.exists():
            return None

        fragments = json.loads(out_json.read_text())

    # Build word timings by interpolating within each phrase fragment
    timings: list[dict] = []
    for frag, p_words in zip(fragments, phrases):
        start_ms = float(frag["begin"]) * 1000
        end_ms = float(frag["end"]) * 1000
        timings.extend(_interpolate_word_times(p_words, start_ms, end_ms))

    return timings


# ---------------------------------------------------------------------------
# Backend: whisper — transcribe + word timestamps
# ---------------------------------------------------------------------------


def _match_words_to_input(
    input_words: list[str],
    whisper_words: list[dict],
) -> list[dict]:
    """Map whisper word timings to input words using edit-distance alignment.

    Handles cases where whisper transcribes differently (insertions,
    deletions, substitutions).  Falls back to even distribution if
    mapping fails.
    """
    # Simple case: same word count — just stamp input text
    if len(whisper_words) == len(input_words):
        for i, w in enumerate(input_words):
            whisper_words[i]["text"] = w
        return whisper_words

    # Different counts: build a minimal alignment using word-level LCS
    # Map each input word to its best whisper segment via normalized text
    w_texts = [
        re.sub(r"[^a-z0-9']", "", w["text"].lower().strip()) for w in whisper_words
    ]
    i_texts = [re.sub(r"[^a-z0-9']", "", w.lower().strip()) for w in input_words]

    # Build simple alignment grid — prefer compact many-to-one mapping
    # Strategy: slide whisper words across input, pick best matching segment
    aligned: list[dict] = []
    wi = 0
    for input_w in i_texts:
        if wi >= len(whisper_words):
            # Ran out of whisper words — use last timing
            if aligned:
                last = aligned[-1]
                aligned.append({"text": input_words[len(aligned)], **last})
            continue

        # If current whisper word matches input, use it
        if w_texts[wi] == input_w or (
            len(input_w) > 2 and (input_w in w_texts[wi] or w_texts[wi] in input_w)
        ):
            aligned.append({
                "text": input_words[len(aligned)],
                "startMs": whisper_words[wi]["startMs"],
                "endMs": whisper_words[wi]["endMs"],
            })
            wi += 1
            continue

        # Try next whisper word too (whisper may have merged words)
        if wi + 1 < len(whisper_words):
            merged_text = w_texts[wi] + w_texts[wi + 1]
            if merged_text == input_w or input_w in merged_text:
                aligned.append({
                    "text": input_words[len(aligned)],
                    "startMs": whisper_words[wi]["startMs"],
                    "endMs": whisper_words[wi + 1]["endMs"],
                })
                wi += 2
                continue

        # No match — skip whisper word (whisper insertion)
        wi += 1

    # If we got a reasonable match, return it
    if len(aligned) == len(input_words):
        return aligned

    # Fallback: distribute even using whisper's total span
    if whisper_words:
        total_start = whisper_words[0]["startMs"]
        total_end = whisper_words[-1]["endMs"]
        return _interpolate_word_times(input_words, total_start, total_end)

    return []


def _align_whisper(text: str, wav_path: str, language: str) -> list[dict] | None:
    """Align using whisper word-level timestamps."""
    try:
        model = _get_whisper("base")
    except ImportError:
        return None
    result = model.transcribe(wav_path, language=language, word_timestamps=True)

    raw_words = []
    for seg in result.get("segments", []):
        for w in seg.get("words", []):
            raw_words.append({
                "text": str(w.get("word", "")).strip(),
                "startMs": float(w.get("start", 0)) * 1000,
                "endMs": float(w.get("end", 0)) * 1000,
            })
    if not raw_words:
        return None

    input_words = text.split()
    return _match_words_to_input(input_words, raw_words)


# ---------------------------------------------------------------------------
# Backend: espeak-ng — phone-duration weighted distribution
# ---------------------------------------------------------------------------


def _phone_counts_per_word(text: str, language: str) -> list[int] | None:
    """Return phone count per word from espeak-ng IPA output."""
    cmd = ["espeak-ng", "-v", language, "--ipa=1", "-q", "-x", text]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if res.returncode != 0:
        return None
    # espeak-ng --ipa outputs one line per word with IPA transcription
    lines = res.stdout.strip().split("\n")
    if not lines or len(lines) == 0:
        return None
    phone_counts = []
    for line in lines:
        # Count phoneme segments in IPA (between spaces and marks)
        phones = line.strip().split()
        phone_counts.append(max(len(phones), 1))
    return phone_counts


def _align_espeak(text: str, wav_path: str, language: str) -> list[dict] | None:
    """Align using espeak-ng phone durations as time weights."""
    if not shutil.which("espeak-ng"):
        return None
    duration = _wav_duration_safe(wav_path)
    if duration <= 0:
        return None

    words = text.split()
    phone_counts = _phone_counts_per_word(text, language)
    if not phone_counts or len(phone_counts) != len(words):
        # Fallback to char-count distribution
        phone_counts = [max(len(w), 1) for w in words]

    total_phones = sum(phone_counts) or 1
    total_ms = duration * 1000
    timings: list[dict] = []
    cur_ms = 0.0
    for i, w in enumerate(words):
        word_ms = total_ms * (phone_counts[i] / total_phones)
        timings.append({"text": w, "startMs": cur_ms, "endMs": cur_ms + word_ms})
        cur_ms += word_ms
    return timings


# ---------------------------------------------------------------------------
# Fallback: punctuation-aware estimate
# ---------------------------------------------------------------------------

_PUNCT_BREAK = re.compile(r"[.,!?;:]")


def _punctuation_aware_estimate(text: str, duration: float) -> list[dict]:
    """Even distribution BUT pause at punctuation — better than flat split."""
    words = text.split()
    if not words:
        return []
    total_ms = duration * 1000 if duration > 0 else len(words) * 400.0

    # Weight: words following punctuation get a small pause bonus
    weights = []
    for i, w in enumerate(words):
        base = len(w) + 1
        pause = 0
        if i > 0 and _PUNCT_BREAK.search(words[i - 1]):
            pause = 3
        weights.append(base + pause)
    total_w = sum(weights) or 1

    timings = []
    cur = 0.0
    for i, w in enumerate(words):
        word_ms = total_ms * (weights[i] / total_w)
        timings.append({"text": w, "startMs": cur, "endMs": cur + word_ms})
        cur += word_ms
    # Round and cap last endMs to total
    for t in timings:
        t["startMs"] = round(t["startMs"], 1)
        t["endMs"] = round(t["endMs"], 1)
    if timings:
        timings[-1]["endMs"] = round(total_ms, 1)
    return timings
