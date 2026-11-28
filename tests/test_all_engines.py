"""End-to-end test: render a scene with each engine."""

import json
import subprocess
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REMOTION_DIR = PROJECT_ROOT / "remotion-project"
OUTPUT_DIR = PROJECT_ROOT / "output" / "test_all_engines"


def test_remotion():
    """Render a simple title scene via Remotion."""
    output = OUTPUT_DIR / "test_remotion.mp4"
    output.parent.mkdir(parents=True, exist_ok=True)
    props = json.dumps({"title": "Test", "scenes": [{"type": "title", "title": "Test Title", "text": "Testing Remotion", "duration": 90, "wordTimestamps": [], "sceneStartFrame": 0}], "fps": 30, "width": 1920, "height": 1080, "audioTracks": [], "captions": [], "voice": "alba"})
    props_path = OUTPUT_DIR / "props.json"
    props_path.write_text(props)
    cmd = ["npx", "remotion", "render", "src/index.ts", "VideoComposition", str(output), "--props", str(props_path), "--log", "error", "--gl", "swiftshader", "--codec", "h264", "--fps", "30", "--width", "1920", "--height", "1080"]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=300, cwd=str(REMOTION_DIR))
    assert result.returncode == 0, f"Remotion failed: {result.stderr[-200:]}"
    assert output.exists(), "Remotion output not found"
    return str(output)


def test_hyperframes():
    """Render via Hyperframes."""
    from videoforge.engine.hyperframes_renderer import render_scene
    output = OUTPUT_DIR / "test_hyperframes.mp4"
    scene = {"type": "title", "title": "Hyperframes Test", "text": "Testing HTML+GSAP render via Hyperframes"}
    result = render_scene(scene, str(output), fps=30, width=1920, height=1080)
    assert result["success"], f"Hyperframes failed: {result}"
    return result["scene_path"]


if __name__ == "__main__":
    import sys
    print(f"=== Remotion ===")
    r = test_remotion()
    print(f"  OK: {r}")
    print(f"=== Hyperframes ===")
    h = test_hyperframes()
    print(f"  OK: {h}")
    print(f"\nAll engine tests passed!")
