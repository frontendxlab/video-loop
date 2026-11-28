"""TTS engine — deterministic audio generation with word timing.

This module deterministically generates TTS audio from text and computes
word-level timestamps. It wraps the Pocket TTS HTTP server.
"""

from __future__ import annotations

import json
import logging
import wave
from pathlib import Path
from typing import Any

import requests

from videoforge.engine.models import WordTiming

logger = logging.getLogger("videoforge.engine.tts")


def generate_audio(
    text: str,
    output_path: str | Path,
    voice: str = "alba",
    tts_url: str = "http://localhost:8000",
) -> dict[str, Any]:
    """Generate TTS audio and return metadata.

    Args:
        text: Text to synthesize.
        output_path: Where to save the WAV file.
        voice: TTS voice name.
        tts_url: Pocket TTS server URL.

    Returns:
        dict with: audio_path, duration_seconds, sample_rate, word_timestamps
    """
    resp = requests.post(
        f"{tts_url}/tts",
        data={"text": text, "voice": voice},
        timeout=120,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"TTS failed: {resp.status_code} {resp.text[:200]}")

    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    ct = resp.headers.get("content-type", "")
    if "audio" in ct:
        path.write_bytes(resp.content)
    elif resp.text.strip().startswith("{"):
        body = resp.json()
        if "audio" in body:
            import base64
            path.write_bytes(base64.b64decode(body["audio"]))
        else:
            raise RuntimeError(f"TTS returned JSON without audio: {list(body.keys())}")
    else:
        path.write_bytes(resp.content)

    # Get actual duration from WAV file size
    duration = _wav_duration(path)

    # Real word timings via forced alignment (aeneas / whisper / espeak-ng).
    # We never fabricate timestamps from a flat even split — that drifts
    # systematically off the synthesized audio and corrupts every caption /
    # getStepProgress reveal. If alignment fails entirely, we return an empty
    # list and log loudly; downstream consumers must surface this as a gap
    # rather than silently substituting made-up timings.
    words = text.split()
    word_timestamps: list[WordTiming] = []
    alignment_metadata: dict[str, object] = {
        "source": "none",
        "confidence": 0.0,
        "fallback_used": True,
    }
    try:
        from videoforge.audio.forced_align import forced_align
        aligned = forced_align(text, str(path))
        word_timestamps = [
            WordTiming(text=w["text"], startMs=float(w["startMs"]), endMs=float(w["endMs"]))
            for w in aligned
        ]
        meta = aligned.metadata
        if meta is not None:
            alignment_metadata = {
                "source": meta.source,
                "confidence": meta.confidence,
                "fallback_used": meta.fallback_used,
                "attempted_backends": list(meta.attempted_backends),
            }
    except Exception as exc:
        # Forced alignment failed entirely. Surface as a warning rather than
        # silently fabricating — better no captions than wrong captions.
        logger.warning(
            "generate_audio: forced_align failed (%s) for %d words; "
            "returning empty word_timestamps",
            exc, len(words),
        )
        word_timestamps = []
        alignment_metadata = {
            "source": "failed",
            "confidence": 0.0,
            "fallback_used": True,
            "error": str(exc),
        }

    return {
        "audio_path": str(path.resolve()),
        "duration_seconds": duration,
        "sample_rate": 24000,
        "word_timestamps": [{"text": w.text, "startMs": w.startMs, "endMs": w.endMs} for w in word_timestamps],
        "alignment_metadata": alignment_metadata,
    }


def wav_duration(path: Path) -> float:
    """Get actual WAV duration from file size, not header (which is wrong for streamed WAVs)."""
    with wave.open(str(path), "rb") as wf:
        framerate = wf.getframerate()
        sampwidth = wf.getsampwidth()
        channels = wf.getnchannels()
    data_bytes = path.stat().st_size - 44
    return data_bytes / (sampwidth * channels) / framerate if data_bytes > 0 else 0.0


_wav_duration = wav_duration  # alias for backward compat


# NOTE: the previous even-distribution helper `_estimate_word_timestamps` has
# been removed. Word timings must come from forced alignment via
# `videoforge.audio.forced_align.forced_align` against the synthesized WAV.


def build_scene_timing(
    scene_duration_frames: int,
    fps: int,
    word_timestamps: list[dict[str, Any]],
) -> list[WordTiming]:
    """Convert raw word timestamps to scene-relative WordTiming objects."""
    return [
        WordTiming(text=w["text"], startMs=w["startMs"], endMs=w["endMs"])
        for w in word_timestamps
    ]
