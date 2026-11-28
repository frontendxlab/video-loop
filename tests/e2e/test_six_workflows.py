"""End-to-end tests for all six workflow agents through PipelineRunner.

Each test exercises the full pipeline:

    workflow agent → TTS (mocked) → forced alignment → renderer →
    FFmpeg assembler → frame-reviewer gates

External services are mocked so tests run offline and deterministically.
The final MP4 is validated with ffprobe.
"""

from __future__ import annotations

import asyncio
import json
import struct
import subprocess
import wave
from pathlib import Path
from unittest.mock import patch

import pytest

from videoforge.agents.registry import resolve_agent
from videoforge.audio.forced_align import AlignmentMetadata, AlignmentResult
from videoforge.orchestrator.runner import PipelineRunner, Stage


# (content_type, payload, expected_scene_count)
E2E_CASES: list[tuple[str, dict, int]] = [
    (
        "pr",
        {
            "title": "Fix login",
            "author": "dev",
            "diff": "@@ -1 +1 @@\n-old\n+new",
            "additions": 1,
            "deletions": 1,
            "code_snippet": "def login(): pass",
        },
        4,
    ),
    (
        "issue",
        {
            "title": "Bug #42",
            "problem": "Crash on start",
            "solution": "Add a null check",
            "diagram_layout": "math_graph",
            "cta": "Subscribe for more issue deep-dives",
        },
        4,
    ),
    (
        "changelog",
        {
            "version": "v1.2.0",
            "release_date": "2026-07-13",
            "highlights": ["Faster exports", "New themes", "Bug fixes"],
            "cta": "Upgrade today",
        },
        3,
    ),
    (
        "hero_intro",
        {
            "brand": "VideoForge",
            "tagline": "AI videos in seconds",
            "kinetic_lines": ["Create", "Share", "Grow"],
            "cta": "Get started",
        },
        5,
    ),
    (
        "product_promo",
        {
            "product": "VideoForge",
            "tagline": "AI videos for everyone",
            "features": ["Fast", "Easy", "Beautiful"],
            "cta": "Try it today",
        },
        4,
    ),
    (
        "tutorial",
        {
            "topic": "render a scene",
            "difficulty": "beginner",
            "code_steps": [
                {
                    "title": "Step 1",
                    "code": "print('hello world')",
                    "lang": "python",
                }
            ],
            "summary": ["Install the tool", "Write the script", "Run it"],
            "cta": "Follow for more tutorials",
        },
        4,
    ),
]


def _write_silent_wav(path: Path, duration_sec: float = 0.5, sample_rate: int = 24000) -> None:
    """Write a tiny silent WAV file to ``path``."""
    path.parent.mkdir(parents=True, exist_ok=True)
    n_samples = int(sample_rate * duration_sec)
    frames = struct.pack(f"<{n_samples}h", *([0] * n_samples))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(frames)


def _fake_tts(
    text: str,
    output_path: str | Path,
    voice: str = "alba",
    mcp_url: str | None = None,
) -> dict:
    """Mock Pocket TTS MCP — writes a synthetic WAV and returns metadata."""
    out = Path(output_path)
    _write_silent_wav(out, duration_sec=0.5)
    return {
        "audio_path": str(out.resolve()),
        "duration_seconds": 0.5,
        "sample_rate": 24000,
        "word_timestamps": [],
        "alignment_source": "forced_align",
        "alignment_confidence": 0.95,
    }


def _fake_forced_align(text: str, wav_path: str, language: str = "en") -> AlignmentResult:
    """Mock forced alignment with source='forced_align'.

    Even though the backend is mocked, the pipeline still sees the alignment
    as coming from the forced-alignment stage, satisfying the quality-gate
    requirement that word timings are not estimated.
    """
    words = text.split() or ["word"]
    try:
        with wave.open(str(wav_path), "rb") as wf:
            duration = wf.getnframes() / max(wf.getframerate(), 1)
    except Exception:
        duration = 0.5
    total_ms = duration * 1000
    per_word = total_ms / max(len(words), 1)
    timings = [
        {"text": w, "startMs": i * per_word, "endMs": (i + 1) * per_word}
        for i, w in enumerate(words)
    ]
    meta = AlignmentMetadata(
        source="forced_align",
        confidence=0.95,
        fallback_used=False,
    )
    return AlignmentResult(timings, metadata=meta)


def _generate_test_video(path: Path, duration_sec: float) -> None:
    """Create a tiny valid H.264 MP4 clip using FFmpeg testsrc."""
    path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "lavfi",
        "-i",
        f"testsrc=duration={duration_sec}:size=1920x1080:rate=30",
        "-pix_fmt",
        "yuv420p",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        str(path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        raise RuntimeError(
            f"Failed to generate test video {path}: {result.stderr[-500:]}"
        )


def _ffprobe_duration(path: str) -> float:
    """Return video duration in seconds using ffprobe."""
    cmd = [
        "ffprobe",
        "-v",
        "quiet",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if result.returncode != 0:
        raise RuntimeError(f"ffprobe failed for {path}: {result.stderr}")
    data = json.loads(result.stdout)
    duration = data.get("format", {}).get("duration")
    if duration is None:
        for stream in data.get("streams", []):
            if stream.get("codec_type") == "video":
                duration = stream.get("duration")
                break
    if duration is None:
        raise RuntimeError(f"Could not determine duration for {path}")
    return float(duration)


async def _noop_sleep(*args, **kwargs):
    """Instant no-op replacement for asyncio.sleep in the runner."""
    return None


def _make_render_side_effect(captured: dict, tmp_path: Path):
    """Build a render_scenes side effect that records engine choices."""

    def _render_side_effect(video, remotion_dir, output_dir, tmpdir=None, **kwargs):
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        scene_paths: list[str] = []
        captured["renderers"] = [
            getattr(scene, "renderer", "remotion") for scene in video.scenes
        ]
        for i, scene in enumerate(video.scenes):
            clip_path = output_dir / f"scene_{i:04d}.mp4"
            duration = max(0.1, scene.duration / video.fps)
            _generate_test_video(clip_path, duration)
            scene_paths.append(str(clip_path.resolve()))
        return scene_paths

    return _render_side_effect


@pytest.mark.parametrize("content_type,payload,expected_scenes", E2E_CASES)
def test_workflow_produces_valid_mp4(
    content_type: str,
    payload: dict,
    expected_scenes: int,
    tmp_path: Path,
    monkeypatch,
) -> None:
    """Run the full pipeline for a workflow and assert a valid MP4 result."""
    # Keep tests fast: turn the runner's UX sleeps into no-ops.
    monkeypatch.setattr(
        "videoforge.orchestrator.runner.asyncio.sleep",
        _noop_sleep,
    )

    output_path = tmp_path / f"e2e_{content_type}.mp4"
    captured: dict = {"renderers": []}
    render_side_effect = _make_render_side_effect(captured, tmp_path)

    # Patch at the source modules because the runner imports these names
    # locally / at the top of the module.
    with patch(
        "videoforge.engine.tts_mcp.generate_speech_mcp_sync",
        side_effect=_fake_tts,
    ), patch(
        "videoforge.audio.forced_align.forced_align",
        side_effect=_fake_forced_align,
    ), patch(
        "videoforge.orchestrator.runner.render_scenes",
        side_effect=render_side_effect,
    ):
        runner = PipelineRunner()
        result_path = asyncio.run(
            runner.run_pipeline(
                topic=f"E2E {content_type}",
                output_path=str(output_path),
                content_type=content_type,
                payload=payload,
                remotion_dir=str(tmp_path / "remotion"),
            )
        )

    assert Path(result_path).exists()
    assert Path(result_path).stat().st_size > 0

    duration = _ffprobe_duration(result_path)
    assert 0 < duration <= 60, f"Expected duration <=60s, got {duration}s"

    # The orchestrator preserved the workflow agent's scene count.
    assert len(captured["renderers"]) == expected_scenes

    # The orchestrator routed each scene to an engine the agent prefers.
    agent = resolve_agent(content_type, payload)
    allowed_engines = {engine.value for engine in agent.preferred_engines}
    for renderer in captured["renderers"]:
        assert renderer in allowed_engines, (
            f"Renderer {renderer!r} not in {agent.name}'s preferred_engines "
            f"{allowed_engines}"
        )

    # Pipeline stages reached RENDER and CONCAT successfully.
    assert runner.stages[Stage.RENDER].status.value == "complete"
    assert runner.stages[Stage.CONCAT].status.value == "complete"
