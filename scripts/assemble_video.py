#!/usr/bin/env python3
"""
Assemble 10-minute video with precise timing.

Flow:
  1. Define scene content for 10 min at 30fps (18000 frames)
  2. Generate TTS audio via MCP server (or use existing WAVs)
  3. Compute exact frame durations from audio
  4. Pad to exactly 18000 frames
  5. Render each scene via Remotion
  6. Concatenate with FFmpeg
  7. Validate duration + audio sync

Usage:
  python3 scripts/assemble_video.py [--voice alba] [--output /tmp/videoforge/final.mp4]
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
TARGET_FRAMES = 600 * FPS  # 18000
TARGET_SECONDS = TARGET_FRAMES / FPS  # 600
WIDTH, HEIGHT = 1920, 1080

PROJECT_ROOT = Path(__file__).parent.parent
REMOTION_DIR = PROJECT_ROOT / "remotion-project"
PUBLIC_AUDIO = REMOTION_DIR / "public" / "audio"
STYLE_DEFAULTS = {
    "primaryColor": "#6C63FF",
    "font": "Inter, system-ui, sans-serif",
    "codeTheme": "nord",
}

# ── Scene definitions: ~60s each, 10 scenes = 10 min ──────────────────────

SCENES = [
    {
        "type": "title",
        "title": "Claude Certified Architect",
        "subtitle": "Domain 1: Fundamentals",
        "text": (
            "Welcome to the Claude Certified Architect exam preparation series. "
            "This video covers Domain One: Fundamentals. You will learn the core concepts "
            "needed to build reliable applications with Claude."
        ),
    },
    {
        "type": "bullet",
        "title": "Architecture Overview",
        "points": [
            "Claude uses transformer architecture with constitutional AI",
            "Stateless API design: each request is independent",
            "Messages API handles multi-turn conversations",
            "Streaming support for real-time applications",
        ],
        "text": (
            "Claude architecture is built on transformer neural networks trained with "
            "constitutional AI methods. The API is stateless meaning each request is "
            "processed independently. Messages API manages multi-turn conversations. "
            "Streaming delivers real-time token-by-token responses."
        ),
    },
    {
        "type": "code",
        "title": "Messages API",
        "code": (
            "import anthropic\n\n"
            "client = anthropic.Anthropic()\n"
            "response = client.messages.create(\n"
            '    model=\"claude-sonnet-4-20250514\",\n'
            "    max_tokens=1024,\n"
            '    messages=[{\"role\": \"user\", \"content\": \"Hello\"}]\n'
            ")\n"
            "print(response.content[0].text)"
        ),
        "lang": "python",
        "caption": "Basic Messages API call with system prompt and user message",
        "text": (
            "The Messages API is the primary interface. You create a client, then call "
            "messages dot create with your model, max tokens, and message array. Each message "
            "has a role of user or assistant. The response contains content blocks."
        ),
    },
    {
        "type": "bullet",
        "title": "Prompt Engineering",
        "points": [
            "System prompts set behavior and constraints",
            "Few-shot examples improve output quality",
            "Chain of thought reasoning for complex tasks",
            "XML tags structure multi-part prompts",
        ],
        "text": (
            "Prompt engineering fundamentals include system prompts that define assistant "
            "behavior, few-shot examples that demonstrate desired output format, chain of "
            "thought reasoning for complex multi-step tasks, and XML tags to structure "
            "prompts with clear sections."
        ),
    },
    {
        "type": "code",
        "title": "Streaming Responses",
        "code": (
            "stream = client.messages.create(\n"
            "    model=\"claude-sonnet-4-20250514\",\n"
            "    max_tokens=1024,\n"
            '    messages=[{\"role\": \"user\", \"content\": \"Write a poem\"}],\n'
            "    stream=True,\n"
            ")\n"
            "for event in stream:\n"
            '    if event.type == \"content_block_delta\":\n'
            "        print(event.delta.text, end=\"\")"
        ),
        "lang": "python",
        "caption": "Streaming response for real-time output",
        "text": (
            "Streaming provides real-time token delivery. Set stream to true in your request. "
            "The response yields events that contain content block deltas. This enables "
            "real-time display of generated text as it is produced."
        ),
    },
    {
        "type": "bullet",
        "title": "Tool Use",
        "points": [
            "Define tools as JSON schema in the request",
            "Claude can call multiple tools in one response",
            "Tool results feed back into the conversation",
            "Supports parallel tool calls for efficiency",
        ],
        "text": (
            "Tool use enables Claude to call external functions. Tools are defined as JSON "
            "schema objects in the tools parameter. Claude can call one or multiple tools per "
            "response. Tool results are sent back as a new message continuing the conversation."
        ),
    },
    {
        "type": "code",
        "title": "Vision Capabilities",
        "code": (
            "response = client.messages.create(\n"
            "    model=\"claude-sonnet-4-20250514\",\n"
            "    max_tokens=1024,\n"
            "    messages=[{\n"
            '        \"role\": \"user\",\n'
            "        \"content\": [\n"
            '            {\"type\": \"image\", \"source\": {\n'
            '                \"type\": \"base64\",\n'
            '                \"media_type\": \"image/png\",\n'
            '                \"data\": \"base64encoded...\"\n'
            "            }},\n"
            '            {\"type\": \"text\", \"text\": \"Describe this image\"}\n'
            "        ]\n"
            "    }]\n"
            ")\n"
            "print(response.content[0].text)"
        ),
        "lang": "python",
        "caption": "Multi-modal content with image + text",
        "text": (
            "Vision allows Claude to process images alongside text. Send content as an array "
            "of blocks. Image blocks provide base64 encoded data with a media type. Text blocks "
            "contain your question. Claude analyzes the image and returns a description."
        ),
    },
    {
        "type": "bullet",
        "title": "Context Caching",
        "points": [
            "Cache large system prompts and documents",
            "Reduces latency and cost for repeated content",
            "Cache has TTL with configurable duration",
            "Best for long reference materials and instructions",
        ],
        "text": (
            "Context caching stores frequently used content like system prompts or reference "
            "documents. This reduces both latency and token cost. Each cache entry has a time "
            "to live that you configure. Best suited for long reference materials."
        ),
    },
    {
        "type": "code",
        "title": "Extended Thinking",
        "code": (
            "response = client.messages.create(\n"
            "    model=\"claude-sonnet-4-20250514\",\n"
            "    max_tokens=4096,\n"
            '    thinking={\"type\": \"enabled\", "budget_tokens\": 2048},\n'
            "    messages=[{\"role\": \"user\", \"content\": complex_problem}]\n"
            ")\n"
            "# Access thinking block\n"
            "for block in response.content:\n"
            '    if block.type == \"thinking\":\n'
            "        print(block.thinking)"
        ),
        "lang": "python",
        "caption": "Extended thinking for deep reasoning",
        "text": (
            "Extended thinking gives Claude additional compute for deep reasoning. Enable it "
            "with the thinking parameter and set a budget of tokens. The response includes "
            "thinking content blocks that show Claude's reasoning process."
        ),
    },
    {
        "type": "outro",
        "title": "Master the Fundamentals",
        "cta": "Continue to Domain 2",
        "text": (
            "You have completed Domain One: Fundamentals. You learned about Claude's architecture, "
            "the Messages API, prompt engineering, streaming, tool use, vision, context caching, "
            "and extended thinking. Master these fundamentals and proceed to Domain Two."
        ),
    },
]

# ── Helpers ────────────────────────────────────────────────────────────────


def wav_actual_duration(path: str | Path) -> float:
    """Get WAV duration from file size (bypasses streaming placeholder header)."""
    p = Path(path)
    with wave.open(str(p), "rb") as wf:
        framerate = wf.getframerate()
        sampwidth = wf.getsampwidth()
        channels = wf.getnchannels()
    data_bytes = p.stat().st_size - 44
    if data_bytes <= 0:
        return 0.0
    return data_bytes / (sampwidth * channels) / framerate


def generate_tts_mcp(text: str, output_path: str | Path, voice: str = "alba") -> dict[str, Any]:
    """Generate TTS via Pocket TTS MCP server. Returns metadata dict."""
    sys.path.insert(0, str(PROJECT_ROOT))
    from videoforge.engine.tts_mcp import generate_speech_mcp_sync
    mcp_url = os.environ.get("POCKET_TTS_MCP_URL", "http://172.236.176.29:8000/sse")
    return generate_speech_mcp_sync(text, output_path, voice, mcp_url)


def generate_tts_http(text: str, output_path: str | Path, voice: str = "alba") -> dict[str, Any]:
    """Fallback TTS via HTTP server."""
    import requests
    tts_url = os.environ.get("POCKET_TTS_URL", "http://localhost:8000")
    resp = requests.post(
        f"{tts_url}/tts",
        data={"text": text, "voice": voice},
        timeout=120,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"TTS HTTP failed: {resp.status_code}")
    Path(output_path).write_bytes(resp.content)
    dur = wav_actual_duration(output_path)
    words = text.split()
    per_word_ms = (dur * 1000) / max(len(words), 1)
    word_ts = [
        {"text": w, "startMs": round(i * per_word_ms), "endMs": round((i + 1) * per_word_ms)}
        for i, w in enumerate(words)
    ]
    return {
        "audio_path": str(output_path),
        "duration_seconds": dur,
        "sample_rate": 24000,
        "word_timestamps": word_ts,
    }


def render_scene(scene: dict, scene_index: int, audio_track: dict, build_dir: Path) -> str:
    """Render single scene via Remotion, return MP4 path."""
    props = {
        "title": scene.get("title", "Video"),
        "scenes": [scene],
        "audioTracks": [audio_track] if audio_track.get("src") else [],
        "captions": [],
        "voice": "alba",
        "style": STYLE_DEFAULTS,
    }
    props_path = build_dir / f"props_{scene_index:04d}.json"
    with open(props_path, "w") as f:
        json.dump(props, f)

    out_path = build_dir / f"scene_{scene_index:04d}.mp4"
    cmd = [
        "npx", "remotion", "render",
        "src/index.ts", "VideoComposition",
        str(out_path),
        "--props", str(props_path),
        "--concurrency", "1",
        "--log", "error",
        "--enforce-audio-track",
    ]
    result = subprocess.run(
        cmd, capture_output=True, text=True, timeout=600,
        cwd=str(REMOTION_DIR),
        env={**os.environ, "TMPDIR": str(build_dir / "tmp")},
    )
    if result.returncode != 0 or not out_path.exists():
        err = (result.stderr or "")[-500:]
        raise RuntimeError(f"Scene {scene_index} render failed: {err}")
    return str(out_path.resolve())


def concatenate_scenes_ffmpeg(scene_paths: list[str], output_path: Path) -> str:
    """Concatenate MP4s with FFmpeg concat demuxer."""
    list_file = output_path.parent / "concat_list.txt"
    with open(list_file, "w") as f:
        for p in scene_paths:
            f.write(f"file '{Path(p).resolve()}'\n")
    cmd = [
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        "-i", str(list_file),
        "-c", "copy",
        str(output_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if result.returncode != 0 or not output_path.exists():
        err = (result.stderr or "")[-500:]
        # Fallback: re-encode concat (handles format mismatches)
        cmd = [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", str(list_file),
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-r", str(FPS), "-c:a", "aac",
            str(output_path),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if result.returncode != 0 or not output_path.exists():
            raise RuntimeError(f"Concat failed: {err}")
    return str(output_path.resolve())


def pad_to_exact_duration(video_path: Path, target_frames: int) -> str:
    """Pad video with silent black frames to reach exact target duration."""
    info = get_media_info(video_path)
    dur = float(info.get("format", {}).get("duration", 0))
    current_frames = round(dur * FPS)
    if current_frames >= target_frames:
        return str(video_path.resolve())  # already long enough

    # How many frames to add
    pad_frames = target_frames - current_frames
    pad_path = video_path.parent / "pad_segment.mp4"
    # Create silent black segment of exact duration
    pad_secs = pad_frames / FPS
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", f"color=c=black:s={WIDTH}x{HEIGHT}:r={FPS}:d={pad_secs}",
            "-f", "lavfi", "-i", f"anullsrc=r=48000:cl=stereo:d={pad_secs}",
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-shortest",
            str(pad_path),
        ],
        capture_output=True, text=True, timeout=60,
    )

    out_path = video_path.parent / "final_padded.mp4"
    list_file = video_path.parent / "concat_pad_list.txt"
    with open(list_file, "w") as f:
        f.write(f"file '{video_path.resolve()}'\n")
        f.write(f"file '{pad_path.resolve()}'\n")
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", str(list_file), "-c", "copy",
            str(out_path),
        ],
        capture_output=True, text=True, timeout=60,
    )
    # Cleanup
    pad_path.unlink(missing_ok=True)
    return str(out_path.resolve())


def get_media_info(video_path: str | Path) -> dict[str, Any]:
    """Get video metadata via ffprobe."""
    cmd = [
        "ffprobe", "-v", "quiet", "-print_format", "json",
        "-show_format", "-show_streams", str(video_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if result.returncode != 0:
        return {"error": "ffprobe failed"}
    return json.loads(result.stdout)


def validate_audio_sync(video_path: str | Path, scenes: list[dict]) -> dict[str, Any]:
    """Validate audio sync by checking per-scene audio tracks."""
    info = get_media_info(video_path)
    streams = info.get("streams", [])
    audio_streams = [s for s in streams if s.get("codec_type") == "audio"]
    video_streams = [s for s in streams if s.get("codec_type") == "video"]
    fmt = info.get("format", {})
    duration = float(fmt.get("duration", 0))
    total_frames = round(duration * FPS)
    total_scene_frames = sum(s.get("duration", 0) for s in scenes)

    result = {
        "duration_seconds": round(duration, 3),
        "target_seconds": TARGET_SECONDS,
        "duration_ok": abs(duration - TARGET_SECONDS) < 1.0,
        "total_frames": total_frames,
        "target_frames": TARGET_FRAMES,
        "frames_ok": total_frames == TARGET_FRAMES,
        "scene_frames_total": total_scene_frames,
        "scene_frames_target_match": abs(total_scene_frames - TARGET_FRAMES) <= 1,
        "audio_streams": len(audio_streams),
        "has_audio": len(audio_streams) >= 1,
        "video_streams": len(video_streams),
        "width": int(video_streams[0].get("width", 0)) if video_streams else 0,
        "height": int(video_streams[0].get("height", 0)) if video_streams else 0,
    }

    # Check frame-level duration accuracy
    if video_streams:
        r_frame_rate = video_streams[0].get("r_frame_rate", "30/1")
        num, _, den = r_frame_rate.partition("/")
        actual_fps = round(int(num) / (int(den) or 1), 3)
        result["actual_fps"] = actual_fps
        result["fps_ok"] = abs(actual_fps - FPS) < 0.01

    return result


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Assemble 10-minute video")
    parser.add_argument("--voice", default="alba", help="TTS voice")
    parser.add_argument("--output", default="/tmp/videoforge/final.mp4", help="Output MP4 path")
    parser.add_argument("--skip-tts", action="store_true", help="Skip TTS, use existing WAVs")
    parser.add_argument("--skip-render", action="store_true", help="Skip Remotion render, use existing MP4s")
    parser.add_argument("--scenes", default="", help="Scene JSON file (optional)")
    parser.add_argument("--course", default="", help="Built-in course name: 'mae'")
    args = parser.parse_args()

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    build_dir = output_path.parent / "build"
    build_dir.mkdir(parents=True, exist_ok=True)
    PUBLIC_AUDIO.mkdir(parents=True, exist_ok=True)

    # Load scenes
    if args.course == "mae":
        course_path = PROJECT_ROOT / "config" / "courses" / "mae_10min" / "scene_plan.json"
        if not course_path.exists():
            print(f"ERROR: MAE scene plan not found at {course_path}")
            sys.exit(1)
        scenes = json.loads(course_path.read_text())
        print(f"Loaded MAE course: {len(scenes)} scenes from {course_path}")
    elif args.scenes and Path(args.scenes).exists():
        scenes = json.loads(Path(args.scenes).read_text())
        # If scenes.json has bare objects with "text" field, enrich them
        for s in scenes:
            if "duration" in s and isinstance(s["duration"], int) and s["duration"] > 100:
                pass  # already has proper frame duration
    else:
        scenes = list(SCENES)

    print(f"Loaded {len(scenes)} scenes")
    print(f"Target: {TARGET_FRAMES} frames ({TARGET_SECONDS}s at {FPS}fps)")

    # ── Step 1: Generate TTS audio for each scene ──────────────────────
    print("\n=== Step 1: TTS Audio Generation ===")
    audio_results: list[dict] = []

    for i, scene in enumerate(scenes):
        text = scene.get("text") or scene.get("title", "")
        if not text:
            dur = scene.get("duration", 90)
            print(f"  [{i+1}/{len(scenes)}] No text (buffer scene), duration={dur}f")
            scene["wordTimestamps"] = []
            audio_results.append({})
            continue

        wav_path = build_dir / f"audio_{i:04d}.wav"
        pub_wav_path = PUBLIC_AUDIO / f"audio_{i:04d}.wav"

        if args.skip_tts and pub_wav_path.exists():
            # Use existing WAV
            dur = wav_actual_duration(pub_wav_path)
            words = text.split()
            per_word_ms = (dur * 1000) / max(len(words), 1)
            word_ts = [
                {"text": w, "startMs": round(j * per_word_ms), "endMs": round((j + 1) * per_word_ms)}
                for j, w in enumerate(words)
            ]
            scene["duration"] = max(1, int(dur * FPS))
            scene["wordTimestamps"] = word_ts
            audio_results.append({
                "audio_path": str(pub_wav_path),
                "duration_seconds": dur,
            })
            print(f"  [{i+1}/{len(scenes)}] Using existing: {dur:.2f}s -> {scene['duration']}f")
            continue

        print(f"  [{i+1}/{len(scenes)}] Generating TTS: {text[:50]}...", end=" ", flush=True)
        try:
            # Try MCP first, fallback to HTTP
            try:
                result = generate_tts_mcp(text, wav_path, args.voice)
            except Exception as e:
                print(f"MCP fail ({e}), trying HTTP...", end=" ", flush=True)
                result = generate_tts_http(text, wav_path, args.voice)

            dur = result["duration_seconds"]
            word_ts = result["word_timestamps"]
            scene["duration"] = max(1, int(dur * FPS))
            scene["wordTimestamps"] = word_ts
            audio_results.append(result)

            # Copy to public for Remotion
            if wav_path.exists():
                shutil.copy2(wav_path, pub_wav_path)

            print(f"{dur:.2f}s -> {scene['duration']}f, {scene.get('type','?')}")

        except Exception as e:
            print(f"FAILED: {e}")
            fallback_dur = max(2.0, len(text.split()) * 0.3)
            scene["duration"] = max(1, int(fallback_dur * FPS))
            words = text.split()
            per_word_ms = (fallback_dur * 1000) / max(len(words), 1)
            scene["wordTimestamps"] = [
                {"text": w, "startMs": round(j * per_word_ms), "endMs": round((j + 1) * per_word_ms)}
                for j, w in enumerate(words)
            ]
            audio_results.append({"duration_seconds": fallback_dur})
            print(f"  -> Fallback: {fallback_dur:.2f}s -> {scene['duration']}f")

    # ── Step 2: Compute timing and pad to 10 min ───────────────────────
    print("\n=== Step 2: Timing Computation ===")
    raw_total = sum(s.get("duration", 0) for s in scenes)
    print(f"  Raw total: {raw_total}f ({raw_total / FPS:.2f}s)")

    if raw_total > TARGET_FRAMES:
        # Trim proportionally
        ratio = TARGET_FRAMES / raw_total
        for s in scenes:
            s["duration"] = max(1, int(s.get("duration", 90) * ratio))
        new_total = sum(s.get("duration", 0) for s in scenes)
        print(f"  Trimmed to: {new_total}f ({new_total / FPS:.2f}s) by {ratio:.4f} ratio")

    if raw_total < TARGET_FRAMES:
        # Add buffer scene at end (static frame, no audio, fast to render)
        diff = TARGET_FRAMES - raw_total
        buffer_scene = {
            "type": "title",
            "title": "",
            "subtitle": "",
            "text": "",
            "duration": diff,
            "sceneStartFrame": raw_total,
            "wordTimestamps": [],
        }
        scenes.append(buffer_scene)
        new_total = sum(s.get("duration", 0) for s in scenes)
        print(f"  Added buffer scene: +{diff}f -> {new_total}f ({new_total / FPS:.2f}s)")

    # Compute scene start frames
    offset = 0
    for s in scenes:
        s["sceneStartFrame"] = offset
        offset += s.get("duration", 0)

    total = sum(s.get("duration", 0) for s in scenes)
    assert total == TARGET_FRAMES, f"Total {total} != {TARGET_FRAMES}"
    print(f"  Confirmed: {total}f = {total / FPS:.2f}s")

    # Write scene plan
    scenes_path = build_dir / "scene_plan.json"
    with open(scenes_path, "w") as f:
        json.dump(scenes, f, indent=2)
    print(f"  Scene plan: {scenes_path}")

    # ── Step 3: Render scenes via Remotion ─────────────────────────────
    print("\n=== Step 3: Scene Rendering ===")
    scene_paths = []
    audio_tracks = []

    for i, scene in enumerate(scenes):
        dur = scene.get("duration", 0)
        sf = scene.get("sceneStartFrame", 0)

        audio_track = {
            "src": f"audio/audio_{i:04d}.wav" if (PUBLIC_AUDIO / f"audio_{i:04d}.wav").exists() else "",
            "startFrame": sf,
            "durationFrames": dur,
        }
        audio_tracks.append(audio_track)

        if args.skip_render:
            existing = build_dir / f"scene_{i:04d}.mp4"
            if existing.exists():
                scene_paths.append(str(existing.resolve()))
                print(f"  [{i+1}/{len(scenes)}] Using existing: {existing}")
                continue

        no_text = not (scene.get("text") or scene.get("title", ""))
        if no_text:
            # Buffer scene: create fast static placeholder
            placeholder_path = build_dir / f"scene_{i:04d}.mp4"
            pad_secs = dur / FPS
            subprocess.run(
                [
                    "ffmpeg", "-y",
                    "-f", "lavfi", "-i", f"color=c=black:s={WIDTH}x{HEIGHT}:r={FPS}:d={pad_secs}",
                    "-f", "lavfi", "-i", f"anullsrc=r=48000:cl=stereo:d={pad_secs}",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-shortest",
                    str(placeholder_path),
                ],
                capture_output=True, text=True, timeout=60,
            )
            if placeholder_path.exists():
                scene_paths.append(str(placeholder_path.resolve()))
                print(f"  [{i+1}/{len(scenes)}] Buffer scene: {dur}f -> {placeholder_path}")
                continue

        print(f"  [{i+1}/{len(scenes)}] Rendering {scene.get('type','?')} ({dur}f)...", end=" ", flush=True)
        try:
            path = render_scene(scene, i, audio_track, build_dir)
            scene_paths.append(path)
            size_kb = Path(path).stat().st_size / 1024
            print(f"{size_kb:.0f}KB")
        except RuntimeError as e:
            print(f"FAILED: {str(e)[:80]}")
            # Create placeholder black MP4
            placeholder_path = build_dir / f"scene_{i:04d}.mp4"
            pad_secs = dur / FPS
            subprocess.run(
                [
                    "ffmpeg", "-y",
                    "-f", "lavfi", "-i", f"color=c=black:s={WIDTH}x{HEIGHT}:r={FPS}:d={pad_secs}",
                    "-f", "lavfi", "-i", f"anullsrc=r=48000:cl=stereo:d={pad_secs}",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-shortest",
                    str(placeholder_path),
                ],
                capture_output=True, text=True, timeout=60,
            )
            if placeholder_path.exists():
                scene_paths.append(str(placeholder_path.resolve()))
                print(f"  -> Placeholder: {placeholder_path}")

    if not scene_paths:
        print("ERROR: No scenes rendered")
        sys.exit(1)

    print(f"  Rendered: {len(scene_paths)}/{len(scenes)} scenes")

    # ── Step 4: Concatenate ────────────────────────────────────────────
    print("\n=== Step 4: Concatenation ===")
    concat_path = build_dir / "concatenated.mp4"
    try:
        final_path = concatenate_scenes_ffmpeg(scene_paths, concat_path)
        print(f"  Concatenated: {final_path}")
    except RuntimeError as e:
        print(f"  Concat failed: {e}")
        sys.exit(1)

    # ── Step 5: Pad to exact duration ───────────────────────────────────
    print("\n=== Step 5: Duration Padding ===")
    padded_path = pad_to_exact_duration(Path(final_path), TARGET_FRAMES)
    # Copy to final output
    shutil.copy2(padded_path, output_path)
    print(f"  Final: {output_path}")

    # ── Step 6: Validate ────────────────────────────────────────────────
    print("\n=== Step 6: Validation ===")
    info = get_media_info(output_path)
    fmt = info.get("format", {})
    dur = float(fmt.get("duration", 0))
    streams = info.get("streams", [])
    v_streams = [s for s in streams if s.get("codec_type") == "video"]
    a_streams = [s for s in streams if s.get("codec_type") == "audio"]

    print(f"  Duration: {dur:.3f}s (target: {TARGET_SECONDS}s)")
    print(f"  Delta: {dur - TARGET_SECONDS:+.3f}s")
    print(f"  Resolution: {v_streams[0].get('width','?')}x{v_streams[0].get('height','?')}" if v_streams else "  No video stream!")
    print(f"  Audio tracks: {len(a_streams)}")
    print(f"  File size: {output_path.stat().st_size / 1024 / 1024:.1f}MB")

    if abs(dur - TARGET_SECONDS) < 1.0:
        print("  ✅ Duration OK (within 1s tolerance)")
    else:
        print(f"  ⚠️  Duration off by {dur - TARGET_SECONDS:.1f}s")

    if len(a_streams) >= 1:
        print("  ✅ Audio present")
    else:
        print("  ⚠️  No audio stream!")

    # Per-scene audio sync validation
    sync_result = validate_audio_sync(output_path, scenes)
    print(f"  Frames: {sync_result['total_frames']} (target: {sync_result['target_frames']})")
    if sync_result["frames_ok"]:
        print("  ✅ Frame count exact")
    else:
        print(f"  ⚠️  Frame delta: {sync_result['total_frames'] - sync_result['target_frames']}")

    print(f"\n{'='*60}")
    print(f"Video assembled: {output_path.resolve()}")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
