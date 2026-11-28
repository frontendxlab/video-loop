"""Per-scene subprocess TTS synthesis (avoids asyncio / pocket-tts batch timeouts).

Calls pocket-tts in a fresh subprocess per scene so each scene gets its own
process + event loop. This solves the "generating 6 scenes in one Python
loop times out at scene 0" problem because each scene is now a short-lived
subprocess (~5-8s) rather than a long-running task that blocks the asyncio
event loop.

Public API:
    synthesize_scene_subprocess(scene_index, text, output_path, voice="alba", timeout=180)
        → dict(audio_path, duration_seconds, sample_rate, word_timestamps)

Used by orchestrator/runner.py so the chat-flow pipeline can do
`asyncio.to_thread(synthesize_scene_subprocess, i, text, p)` for each scene
without blocking the event loop.
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from typing import Any


def synthesize_scene_subprocess(
    scene_index: int,
    text: str,
    output_path: str,
    voice: str = "alba",
    timeout: int = 180,
) -> dict[str, Any]:
    """Run pocket-tts synthesis for one scene in a fresh subprocess.

    Writes a plain RIFF/WAVE + PCM_16LE mono WAV at output_path (the same
    hand-rolled format as runner._offline_tts_synthesize so the result is
    compatible with ffmpeg's wav demuxer without WAVEFORMATEXTENSIBLE).
    """
    code = (
        "import sys\n"
        "from pathlib import Path\n"
        "import struct\n"
        "import numpy as np\n"
        "from pocket_tts import TTSModel\n"
        "model = TTSModel.load_model()\n"
        "state = model.get_state_for_audio_prompt('alba')\n"
        "audio = model.generate_audio(state, %r)\n"
        "audio = np.asarray(audio, dtype=np.float32).reshape(-1)\n"
        "sr = int(getattr(model, 'sample_rate', 24000) or 24000)\n"
        "peak = float(np.max(np.abs(audio))) if audio.size else 0.0\n"
        "if peak > 0:\n"
        "    audio = audio * (0.708 / peak)\n"
        "pcm16 = np.clip(audio * 32767.0, -32768.0, 32767.0).astype(np.int16).tobytes()\n"
        "n_data = len(pcm16)\n"
        "out = Path(%r)\n"
        "out.parent.mkdir(parents=True, exist_ok=True)\n"
        "with open(out, 'wb') as f:\n"
        "    f.write(b'RIFF')\n"
        "    f.write(struct.pack('<I', 36 + n_data))\n"
        "    f.write(b'WAVE')\n"
        "    f.write(b'fmt ')\n"
        "    f.write(struct.pack('<I', 16))\n"
        "    f.write(struct.pack('<H', 1))\n"
        "    f.write(struct.pack('<H', 1))\n"
        "    f.write(struct.pack('<I', sr))\n"
        "    f.write(struct.pack('<I', sr * 2))\n"
        "    f.write(struct.pack('<H', 2))\n"
        "    f.write(struct.pack('<H', 16))\n"
        "    f.write(b'data')\n"
        "    f.write(struct.pack('<I', n_data))\n"
        "    f.write(pcm16)\n"
        "print(len(pcm16) / 2 / sr)\n"
    ) % (text, output_path)
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"pocket-tts subprocess for scene {scene_index} failed: "
            f"{proc.stderr.strip() or proc.stdout.strip()}"
        )
    try:
        frames = float((proc.stdout or "0").strip())
    except ValueError:
        frames = 0.0
    sr = 24000
    duration = float(frames) / sr if sr else 0.0
    return {
        "audio_path": output_path,
        "duration_seconds": duration,
        "sample_rate": sr,
        "word_timestamps": [],
    }
