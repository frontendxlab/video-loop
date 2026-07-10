#!/usr/bin/env python3
"""
Render 10-min video from scenes.json — single-pass Remotion render.
Optimized for speed: --concurrency 4, --quality 70, single Chromium session.

Usage: python3 scripts/render.py
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import wave
from pathlib import Path
from typing import Any

FPS = 30
TARGET_FRAMES = 18000
WIDTH, HEIGHT = 1920, 1080

ROOT = Path(__file__).parent.parent
REMOTION_DIR = ROOT / "remotion-project"
PUBLIC_AUDIO = REMOTION_DIR / "public" / "audio"
BUILD = Path("/tmp/videoforge/build")
OUTPUT = Path("/tmp/videoforge/final.mp4")

STYLE = {
    "primaryColor": "#6C63FF",
    "font": "Inter, system-ui, sans-serif",
    "codeTheme": "nord",
}


def estimate_word_timestamps(text: str, duration_sec: float) -> list[dict]:
    words = text.split()
    if not words or duration_sec <= 0:
        return []
    per_word_ms = (duration_sec * 1000) / len(words)
    return [
        {"text": w, "startMs": round(i * per_word_ms), "endMs": round((i + 1) * per_word_ms)}
        for i, w in enumerate(words)
    ]


def scene_type_remap(scene: dict) -> dict:
    """Convert scenes.json scene to Remotion-compatible format."""
    stype = scene["type"]
    s = {"type": stype, "duration": scene["duration_frames"]}

    if stype == "title":
        s["title"] = scene.get("title", "")
        s["subtitle"] = scene.get("subtitle", "")
    elif stype == "bullet":
        s["points"] = scene.get("points", [])
        nar = scene.get("narration", "")
        existing_title = scene.get("title", scene.get("subtitle", ""))
        s["title"] = existing_title or (nar[:60] + ("..." if len(nar) > 60 else ""))
    elif stype == "code":
        s["code"] = scene.get("code", "")
        s["lang"] = scene.get("lang", "text")
        s["caption"] = scene.get("subtitle", "")
        hl = scene.get("highlightLines", [])
        if hl:
            s["highlightLines"] = hl
    elif stype == "outro":
        s["title"] = scene.get("title", "Thank You")
        s["cta"] = scene.get("cta", "")
    else:
        nar = scene.get("narration", "")
        s["caption"] = nar[:200]

    anim = scene.get("animation")
    if anim:
        s["animation"] = anim.get("entry", "fadeIn")

    narration = scene.get("narration", "")
    if narration:
        dur_sec = s["duration"] / FPS
        s["wordTimestamps"] = estimate_word_timestamps(narration, dur_sec)

    return s


def get_media_info(video_path: str | Path) -> dict[str, Any]:
    cmd = ["ffprobe", "-v", "quiet", "-print_format", "json",
           "-show_format", "-show_streams", str(video_path)]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    return json.loads(result.stdout) if result.returncode == 0 else {}


def main():
    BUILD.mkdir(parents=True, exist_ok=True)
    (BUILD / "tmp").mkdir(parents=True, exist_ok=True)
    PUBLIC_AUDIO.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("VIDEOFORGE RENDER ENGINE")
    print("=" * 60)

    # Step 1: Load and remap scenes
    print("\n=== Step 1: Scene Preparation ===")
    raw = json.loads((ROOT / "scenes.json").read_text())
    scenes_in = raw.get("scenes", raw if isinstance(raw, list) else [])

    scenes = []
    for i, s in enumerate(scenes_in):
        remapped = scene_type_remap(s)
        scenes.append(remapped)

    raw_total = sum(s["duration"] for s in scenes)
    print(f"Loaded {len(scenes)} scenes, {raw_total}f ({raw_total/FPS:.1f}s)")

    # Scale to TARGET_FRAMES if needed
    if raw_total != TARGET_FRAMES:
        ratio = TARGET_FRAMES / raw_total
        for s in scenes:
            s["duration"] = max(1, int(s["duration"] * ratio))
        diff = TARGET_FRAMES - sum(s["duration"] for s in scenes)
        if diff != 0 and scenes:
            scenes[-1]["duration"] = max(1, scenes[-1]["duration"] + diff)
        print(f"Scaled to {TARGET_FRAMES}f (ratio={ratio:.4f})")
    else:
        print(f"Already at {TARGET_FRAMES}f")

    # Build sceneStartFrame, audio tracks, captions
    offset = 0
    audio_tracks = []
    all_captions = []
    for i, s in enumerate(scenes):
        dur = s["duration"]
        s["sceneStartFrame"] = offset

        audio_src = ""
        for name in [f"audio_{i:04d}.wav", f"s{i:03d}.wav", f"a{i:03d}.wav"]:
            if (PUBLIC_AUDIO / name).exists():
                audio_src = f"audio/{name}"
                break

        audio_tracks.append({"src": audio_src, "startFrame": offset, "durationFrames": dur})

        for wt in s.get("wordTimestamps", []):
            all_captions.append({
                "text": wt["text"],
                "startMs": wt["startMs"] + (offset / FPS * 1000),
                "endMs": wt["endMs"] + (offset / FPS * 1000),
            })

        offset += dur

    assert offset == TARGET_FRAMES, f"offset {offset} != {TARGET_FRAMES}"

    # Write input_props
    input_props = {
        "title": "Claude Certified Architect - Domain 1: Fundamentals",
        "scenes": scenes,
        "audioTracks": audio_tracks,
        "captions": all_captions,
        "voice": "alba",
        "style": STYLE,
    }
    props_path = BUILD / "input_props.json"
    props_path.write_text(json.dumps(input_props, indent=2))

    tracks_with_audio = sum(1 for t in audio_tracks if t["src"])
    print(f"Input props: {props_path}")
    print(f"  {len(scenes)} scenes, {len(all_captions)} captions, {tracks_with_audio} audio tracks")

    # Step 2: Single-pass render
    print("\n=== Step 2: Rendering (single pass) ===")
    BUILD.mkdir(parents=True, exist_ok=True)
    if OUTPUT.exists():
        OUTPUT.unlink()

    total_sec = TARGET_FRAMES / FPS
    print(f"  Scenes: {len(scenes)}, Duration: {total_sec:.0f}s ({total_sec/60:.0f} min)")
    print(f"  Concurrency: 4, Quality: 80")

    cmd = [
        "npx", "remotion", "render",
        "src/index.ts", "VideoComposition",
        str(OUTPUT),
        "--props", str(props_path),
        "--concurrency", "4",
        "--quality", "80",
        "--log", "error",
        "--enforce-audio-track",
    ]

    t0 = __import__("time").time()
    result = subprocess.run(
        cmd, capture_output=True, text=True, timeout=14400,  # 4 hours
        cwd=str(REMOTION_DIR),
        env={**os.environ, "TMPDIR": str(BUILD / "tmp")},
    )
    elapsed = __import__("time").time() - t0

    if result.returncode != 0 or not OUTPUT.exists():
        err = (result.stderr or "")[-2000:]
        out_log = (result.stdout or "")[-1000:]
        print(f"  ❌ FAILED after {elapsed:.0f}s (code={result.returncode})")
        print(f"  STDERR: {err}")
        if out_log:
            print(f"  STDOUT: {out_log}")
        sys.exit(1)

    print(f"  ✅ Rendered in {elapsed:.0f}s ({elapsed/60:.1f} min)")
    print(f"  Output: {OUTPUT} ({OUTPUT.stat().st_size / 1024 / 1024:.0f}MB)")

    # Step 3: Validate
    print("\n=== Step 3: Validation ===")
    info = get_media_info(OUTPUT)
    fmt = info.get("format", {})
    streams = info.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    a = [s for s in streams if s.get("codec_type") == "audio"]
    duration = float(fmt.get("duration", 0))

    r_frame_rate = v.get("r_frame_rate", "30/1") if v else "30/1"
    num, _, den = r_frame_rate.partition("/")
    actual_fps = round(int(num) / (int(den or 1)), 3)
    total_frames = round(duration * actual_fps) if duration > 0 else 0

    issues = []
    if abs(duration - TARGET_FRAMES / FPS) > 1.0:
        issues.append(f"Duration {duration:.2f}s != {TARGET_FRAMES/FPS:.1f}s")
    if not v:
        issues.append("No video stream")
    if not a:
        issues.append("No audio stream")
    if v and (int(v.get("width", 0)) != WIDTH or int(v.get("height", 0)) != HEIGHT):
        issues.append(f"Resolution {v['width']}x{v['height']} != {WIDTH}x{HEIGHT}")

    size_mb = OUTPUT.stat().st_size / (1024 * 1024)

    print(f"  Duration: {duration:.3f}s (target: {TARGET_FRAMES/FPS:.1f}s)")
    print(f"  Delta: {duration - TARGET_FRAMES/FPS:+.3f}s")
    print(f"  Frames: {total_frames} @ {actual_fps}fps (target: {TARGET_FRAMES})")
    print(f"  Resolution: {v.get('width','?')}x{v.get('height','?')}" if v else "  No video!")
    print(f"  Audio streams: {len(a)}")
    print(f"  Bitrate: {int(fmt.get('bit_rate', 0))/1000:.0f}kbps")
    print(f"  File size: {size_mb:.1f}MB")

    ok = len(issues) == 0
    if ok:
        print(f"\n  ✅ ALL CHECKS PASSED")
    else:
        print(f"\n  ❌ {len(issues)} issue(s):")
        for iss in issues:
            print(f"     {iss}")

    print(f"\n{'=' * 60}")
    print(f"OUTPUT: {OUTPUT.resolve()}")
    print(f"STATUS: {'PASSED' if ok else 'FAILED'}")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()
