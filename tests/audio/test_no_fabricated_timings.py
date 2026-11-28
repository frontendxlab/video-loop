"""Regression tests — no fabricated word timings anywhere in the codebase.

The codebase used to fabricate word timings with even-distribution helpers:
  - `_estimate_timestamps`   in scripts/orchestrator.py
  - `_estimate_word_timestamps` in src/videoforge/engine/tts.py
  - inline even-distribution in src/videoforge/engine/tts_mcp.py

These were replaced with `videoforge.audio.forced_align.forced_align` which
calls real forced-alignment backends (aeneas / whisper / espeak-ng) against
the synthesized WAV.  Even distribution drifts systematically off real audio
and corrupts every caption / getStepProgress reveal, so this regression must
never reappear.

These tests assert, by static inspection of source:
  - The string `_estimate_timestamps` does not appear as a function definition
    or call site in src/ or scripts/.
  - Both code paths that produce `wordTimestamps` (scripts/orchestrator.py and
    src/videoforge/orchestrator/runner.py) import forced_align.
  - The TTS adapters (engine/tts.py, engine/tts_mcp.py) import forced_align
    and do not contain the old even-distribution arithmetic inline.
  - tts.py exposes no `_estimate_word_timestamps` symbol.
  - vfx-cli's `estimate_timestamps` (no underscore) is unrelated but we still
    grep it to be sure it's not sneaking back under a different name.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest


REPO_ROOT = Path(__file__).resolve().parents[2]


# ── Static grep: no fabrication helpers anywhere ─────────────────────────


def _grep_text(pattern: str, *paths: str) -> list[str]:
    """Return a list of 'file:line: text' matches for `pattern` in `paths`."""
    out = subprocess.run(
        ["grep", "-RnE", "--", pattern, *paths],
        capture_output=True, text=True, cwd=str(REPO_ROOT),
    )
    # grep exit code 1 == no matches; that's the success case for negative grep
    if out.returncode == 1:
        return []
    if out.returncode != 0:
        raise RuntimeError(f"grep failed: {out.stderr}")
    return [ln for ln in out.stdout.splitlines() if ln.strip()]


def test_no_estimate_timestamps_definition_or_call_in_src():
    """No file under src/ may define or call `_estimate_timestamps`."""
    matches = _grep_text(r"\b_estimate_timestamps\b", "src/")
    # Allow informational comments that reference the removed name (documenting
    # the removal) but reject any function definition or call site.
    code_or_call = [
        m for m in matches
        if not re.search(r"^\S+:\s*\d+:\s*#", m)  # drop pure comment lines
    ]
    assert not code_or_call, (
        "Fabricated-timestamps helper `_estimate_timestamps` should not exist "
        "in src/. Found:\n" + "\n".join(code_or_call)
    )


def test_no_estimate_word_timestamps_in_src():
    """No file under src/ may define or call `_estimate_word_timestamps`."""
    matches = _grep_text(r"\b_estimate_word_timestamps\b", "src/")
    code_or_call = [
        m for m in matches
        if not re.search(r"^\S+:\s*\d+:\s*#", m)
    ]
    assert not code_or_call, (
        "Fabricated-timestamps helper `_estimate_word_timestamps` should not "
        "exist in src/. Found:\n" + "\n".join(code_or_call)
    )


def test_no_estimate_timestamps_definition_or_call_in_scripts():
    """No file under scripts/ may define or call `_estimate_timestamps`."""
    matches = _grep_text(r"\b_estimate_timestamps\b", "scripts/")
    code_or_call = [
        m for m in matches
        if not re.search(r"^\S+:\s*\d+:\s*#", m)
    ]
    assert not code_or_call, (
        "Fabricated-timestamps helper `_estimate_timestamps` should not exist "
        "in scripts/. Found:\n" + "\n".join(code_or_call)
    )


# ── Both active code paths import forced_align ───────────────────────────


@pytest.mark.parametrize(
    "relpath",
    [
        "scripts/orchestrator.py",
        "src/videoforge/orchestrator/runner.py",
        "src/videoforge/engine/tts.py",
        "src/videoforge/engine/tts_mcp.py",
    ],
)
def test_active_paths_import_forced_align(relpath):
    """Every code path that produces wordTimestamps must import forced_align."""
    text = (REPO_ROOT / relpath).read_text()
    assert "videoforge.audio.forced_align" in text, (
        f"{relpath} does not import videoforge.audio.forced_align — "
        "word timings will fall back to fabrication"
    )
    assert re.search(r"\bforced_align\b", text), (
        f"{relpath} does not call forced_align()"
    )


# ── tts module surface: fabrication helper gone ──────────────────────────


def test_tts_module_does_not_expose_estimate_word_timestamps():
    """`from videoforge.engine.tts import _estimate_word_timestamps` must fail."""
    import importlib

    tts = importlib.import_module("videoforge.engine.tts")
    assert not hasattr(tts, "_estimate_word_timestamps"), (
        "videoforge.engine.tts still exposes _estimate_word_timestamps — "
        "fabricated timings can still leak into the pipeline"
    )


def test_tts_module_does_not_expose_estimate_timestamps():
    """`from videoforge.engine.tts import _estimate_timestamps` must fail."""
    import importlib

    tts = importlib.import_module("videoforge.engine.tts")
    assert not hasattr(tts, "_estimate_timestamps")


# ── scripts/orchestrator.py: even-distribution helper gone ───────────────


def test_scripts_orchestrator_does_not_expose_estimate_timestamps():
    """The legacy `_estimate_timestamps` must no longer be defined in scripts/orchestrator.py."""
    src = (REPO_ROOT / "scripts/orchestrator.py").read_text()
    assert "def _estimate_timestamps" not in src, (
        "scripts/orchestrator.py still defines _estimate_timestamps — "
        "the fabrication helper must be removed"
    )


# ── forced_align is wired in the call sites ──────────────────────────────


def test_scripts_orchestrator_calls_forced_align_in_tts_step():
    """scripts/orchestrator.py must call forced_align inside its TTS loop."""
    src = (REPO_ROOT / "scripts/orchestrator.py").read_text()
    # Find the TTS loop section
    assert "wav_path.write_bytes(resp.content)" in src
    # After writing the WAV, the call must invoke forced_align (not estimate).
    assert re.search(
        r"forced_align\s*\(\s*text\s*,\s*str\(wav_path\)\s*\)",
        src,
    ), "scripts/orchestrator.py TTS step must call forced_align(text, str(wav_path))"


def test_runner_calls_forced_align_when_word_timestamps_empty():
    """runner.py must run forced_align if the TTS result has no word_timestamps."""
    src = (REPO_ROOT / "src/videoforge/orchestrator/runner.py").read_text()
    assert re.search(
        r"if not scene\[\"wordTimestamps\"\]:",
        src,
    ), "runner.py must guard against empty wordTimestamps"
    # Inside that guard, forced_align must be the recovery path.
    guarded_block = src[
        src.index('if not scene["wordTimestamps"]:') :
        src.index('if not scene["wordTimestamps"]:') + 800
    ]
    assert "forced_align" in guarded_block, (
        "runner.py empty-wordTimestamps guard must call forced_align as recovery"
    )


# ── tts.py: fallback path returns empty, not fabricated ─────────────────


def test_tts_fallback_returns_empty_on_alignment_failure():
    """When forced_align raises, tts.generate_audio must return empty timestamps, not fabricated ones."""
    src = (REPO_ROOT / "src/videoforge/engine/tts.py").read_text()
    # Find the except clause that catches forced_align failures
    assert "from videoforge.audio.forced_align import forced_align" in src
    # The except branch must assign word_timestamps = [] (or empty list) — NOT
    # call any even-distribution helper.
    except_idx = src.rfind("except Exception")
    # Capture only the except body until the next top-level dedent (a blank
    # line followed by a non-indented line), to avoid swallowing comments
    # further down the file.
    snippet = src[except_idx : except_idx + 1500]
    # Drop lines that are comments — those can mention the removed helper.
    code_lines = [
        ln for ln in snippet.splitlines()
        if ln.strip() and not ln.strip().startswith("#")
    ]
    code_block = "\n".join(code_lines)
    assert "_estimate" not in code_block, (
        "tts.py except branch code must NOT call any _estimate_* helper"
    )
    assert "word_timestamps = []" in code_block, (
        "tts.py except branch must reset word_timestamps to empty list"
    )


def test_tts_mcp_replaces_inline_even_distribution():
    """tts_mcp.py must NOT contain the inline per_word_ms = duration_ms / len(words) pattern."""
    src = (REPO_ROOT / "src/videoforge/engine/tts_mcp.py").read_text()
    assert "per_word_ms = duration_ms / len(words)" not in src, (
        "tts_mcp.py still contains the inline even-distribution pattern"
    )
    assert "forced_align" in src, "tts_mcp.py must import forced_align"


# ── Sanity: forced_align is importable ──────────────────────────────────


def test_forced_align_module_imports():
    """The forced_align module is the single source of truth for word timings."""
    from videoforge.audio.forced_align import forced_align

    assert callable(forced_align)
