"""Hyperframes scene renderer adapter for VideoForge.

Generates HTML + GSAP animations from SceneDefinition and calls
Hyperframes CLI to render video.
"""

from __future__ import annotations

import logging
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from videoforge.engine.flyout_kinetic import FlyoutKinetic

logger = logging.getLogger("videoforge.engine.hyperframes")

# Default Hyperframes CLI path — installed in remotion-project/node_modules
HYPERFRAMES_BIN = os.environ.get("HYPERFRAMES_BIN", "npx")
HYPERFRAMES_FLAGS = os.environ.get("HYPERFRAMES_GL", "swiftshader")


def scene_to_html(scene: dict | Any, fps: int = 30, width: int = 1920, height: int = 1080) -> str:
    """Convert a scene definition to Hyperframes HTML with GSAP animations.

    Generates a self-contained HTML page with:
    - CSS layout matching scene type
    - GSAP timeline animations for text reveals, bullet fade-ins, transitions
    - Data attributes for timing (data-start, data-duration)
    - Word-level caption timing if wordTimestamps available
    """
    kind = getattr(scene, "type", scene.get("type", "title"))
    title = getattr(scene, "title", scene.get("title", ""))
    subtitle = getattr(scene, "subtitle", scene.get("subtitle", ""))
    text = getattr(scene, "text", scene.get("text", ""))
    points = getattr(scene, "points", scene.get("points", []))
    duration = getattr(scene, "duration", scene.get("duration", 90))
    duration_sec = duration / fps if fps else 3.0

    # Build HTML based on scene type
    body_content = ""
    if kind == "title":
        body_content = _title_html(title, subtitle, text, duration_sec)
    elif kind in ("bullet", "bullets"):
        body_content = _bullets_html(title, text, points, duration_sec)
    elif kind == "outro":
        body_content = _outro_html(title, text, scene.get("cta", ""), duration_sec)
    elif kind in ("kinetic_text", "kinetic-text", "kinetic"):
        # Kinetic text uses the per-character FlyoutKinetic primitive so
        # motion derives from config/spring-tokens.json.
        preset = scene.get("spring_preset", "flyout") if isinstance(scene, dict) else getattr(scene, "spring_preset", "flyout")
        fk = FlyoutKinetic.from_preset(preset)
        return fk.render_html(text or title or "", fps=fps, width=width, height=height, n_frames=30)
    else:
        body_content = _generic_html(title, text, duration_sec)

    body_attrs = f'data-composition-id="scene" data-duration="{duration_sec:.3f}"'
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width={width}, initial-scale=1.0">
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ width: {width}px; height: {height}px; overflow: hidden; font-family: 'Inter', system-ui, sans-serif; background: #0f0f1a; color: #e0e0f0; }}
  .slide {{ position: absolute; width: 100%; height: 100%; display: flex; flex-direction: column; justify-content: center; padding: 80px; }}
  .title {{ font-size: 56px; font-weight: 700; line-height: 1.2; background: linear-gradient(135deg, #667eea, #764ba2); -webkit-background-clip: text; -webkit-text-fill-color: transparent; }}
  .subtitle {{ font-size: 24px; color: #a0a0c0; margin-top: 20px; opacity: 0.8; }}
  .body-text {{ font-size: 22px; line-height: 1.6; margin-top: 30px; color: #c0c0d0; }}
  .bullet {{ font-size: 22px; line-height: 1.5; margin: 12px 0; padding-left: 30px; position: relative; }}
  .bullet::before {{ content: '→'; position: absolute; left: 0; color: #667eea; }}
  .cta {{ margin-top: 40px; padding: 16px 32px; background: linear-gradient(135deg, #667eea, #764ba2); border: none; border-radius: 8px; color: white; font-size: 20px; font-weight: 600; display: inline-block; }}
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&display=swap');
</style>
</head>
<body>
<div {body_attrs}>
{body_content}
</div>
<script src="https://cdnjs.cloudflare.com/ajax/libs/gsap/3.12.5/gsap.min.js"></script>
<script>
  document.addEventListener('DOMContentLoaded', function() {{
    const tl = gsap.timeline({{paused: true}});
    tl.from('.title', {{opacity: 0, y: 30, duration: 0.6, ease: 'power2.out'}}, 0);
    tl.from('.subtitle', {{opacity: 0, y: 20, duration: 0.4, ease: 'power2.out'}}, 0.3);
    tl.from('.body-text', {{opacity: 0, y: 15, duration: 0.4, ease: 'power2.out'}}, 0.6);
    tl.from('.bullet', {{opacity: 0, x: -20, duration: 0.3, ease: 'power2.out', stagger: 0.15}}, 0.8);
    tl.from('.cta', {{opacity: 0, scale: 0.9, duration: 0.4, ease: 'back.out(1.7)'}}, 0.5);
    tl.to({{}}, {{duration: {max(0, duration_sec - 0.8):.1f}}}, {max(0.8, duration_sec - 0.5):.1f});
    window.__timelines = window.__timelines || [];
    window.__timelines.push(tl);
    window.__hf = window.__hf || {{}};
    window.__hf.seek = function(t) {{ tl.seek(t); }};
    window.__hf.duration = {duration_sec:.1f};
  }});
</script>
</body>
</html>"""
    return html


def _title_html(title: str, subtitle: str, text: str, duration: float) -> str:
    body = f'<div class="slide" data-start="0" data-duration="{duration:.1f}">'
    if title:
        body += f'<div class="title">{_esc(title)}</div>'
    if subtitle:
        body += f'<div class="subtitle">{_esc(subtitle)}</div>'
    if text:
        body += f'<div class="body-text">{_esc(text)}</div>'
    body += "</div>"
    return body


def _bullets_html(title: str, text: str, points: list[str], duration: float) -> str:
    body = f'<div class="slide" data-start="0" data-duration="{duration:.1f}">'
    if title:
        body += f'<div class="title">{_esc(title)}</div>'
    if text:
        body += f'<div class="body-text">{_esc(text[:100])}</div>'
    for pt in points:
        body += f'<div class="bullet">{_esc(pt)}</div>'
    body += "</div>"
    return body


def _outro_html(title: str, text: str, cta: str, duration: float) -> str:
    body = f'<div class="slide" data-start="0" data-duration="{duration:.1f}">'
    if title:
        body += f'<div class="title">{_esc(title)}</div>'
    if text:
        body += f'<div class="body-text">{_esc(text[:150])}</div>'
    if cta:
        body += f'<div class="cta">{_esc(cta)}</div>'
    body += "</div>"
    return body


def _generic_html(title: str, text: str, duration: float) -> str:
    body = f'<div class="slide" data-start="0" data-duration="{duration:.1f}">'
    if title:
        body += f'<div class="title">{_esc(title)}</div>'
    if text:
        body += f'<div class="body-text">{_esc(text[:200])}</div>'
    body += "</div>"
    return body


def _esc(s: str) -> str:
    """Escape string for safe HTML insertion."""
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;").replace("'", "&#39;")


def render_scene(
    scene: dict | Any,
    output_path: str | Path,
    fps: int = 30,
    width: int = 1920,
    height: int = 1080,
) -> dict[str, Any]:
    """Render a single scene using Hyperframes CLI.

    Steps:
    1. Generate HTML from scene definition
    2. Write HTML to temp file
    3. Call npx hyperframes render
    4. Return result dict with output_path, duration, etc.

    Returns:
        dict with: scene_path, duration_frames, success
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Write HTML
    html = scene_to_html(scene, fps, width, height)
    html_path = output_path.parent / f"{output_path.stem}.html"
    html_path.write_text(html)

    # Render via Hyperframes CLI
    # Hyperframes v0.7.x expects: hyperframes render <dir> [-c composition] -o output -f fps
    # Create a temp project dir with the HTML as index.html
    hf_dir = Path(tempfile.mkdtemp(prefix="hyperframes_"))
    (hf_dir / "index.html").write_text(html)
    cmd = [
        "npx", "hyperframes", "render",
        str(hf_dir),
        "-o", str(output_path),
        "-f", str(fps),
        "--no-browser-gpu",
    ]

    logger.info("Rendering scene via Hyperframes: %s -> %s", html_path.name, output_path.name)
    timeout = int(os.environ.get("HYPERFRAMES_TIMEOUT", "300"))
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)

    if result.returncode != 0:
        logger.error("Hyperframes render failed: %s", (result.stderr or "")[-500:])
        # Fall back to a simple FFmpeg-generated placeholder
        _fallback_video(output_path, duration=3, width=width, height=height, fps=fps)
        return {"scene_path": str(output_path), "duration_frames": fps * 3, "success": False}

    return {"scene_path": str(output_path), "duration_frames": fps * 3, "success": True}


def _fallback_video(output_path: Path, duration: int = 3, width: int = 1920, height: int = 1080, fps: int = 30) -> None:
    """Generate a simple fallback video using FFmpeg when Hyperframes fails."""
    import subprocess as sp
    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", f"color=c=#0f0f1a:s={width}x{height}:d={duration}:r={fps}",
        "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
        "-shortest",
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        str(output_path),
    ]
    sp.run(cmd, capture_output=True, text=True, timeout=30)
