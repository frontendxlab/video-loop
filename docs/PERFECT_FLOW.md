# VideoForge Perfect Flow Runbook

The perfect flow turns a structured content payload into a valid H.264 MP4 in one deterministic pass. It routes the payload to the right `WorkflowAgent`, synthesizes audio through the forced-alignment TTS pipeline, renders each scene with the agent's preferred engine, concatenates the segments with FFmpeg, and gates the result through the L0-L5 frame reviewer. The guarantees are: word timings come from forced alignment (never estimated), motion derives from shared spring tokens, and the final video passes every review level with zero issues.

## 1. PR Explainer -> MP4 with PRExplainerAgent

Use content type `pr`.

### Example payload

```python
payload = {
    "title": "Fix login",
    "author": "dev",
    "diff": "@@ -1 +1 @@\n-old\n+new",
    "additions": 1,
    "deletions": 1,
    "code_snippet": "def login(): pass",
}
```

### Invoke the pipeline

```python
import asyncio
from pathlib import Path
from videoforge.orchestrator.runner import PipelineRunner

runner = PipelineRunner()
mp4_path = asyncio.run(
    runner.run_pipeline(
        topic="Fix login",
        output_path="/tmp/videoforge/pr_fix_login.mp4",
        content_type="pr",
        payload=payload,
        remotion_dir="remotion-project",
    )
)
```

### Scene grammar and preferred engines

`PRExplainerAgent` declares:

```python
scene_grammar = (
    SceneKind.TITLE,
    SceneKind.DIFF,
    SceneKind.CODE,
    SceneKind.OUTRO,
)
preferred_engines = (Engine.REMOTION, Engine.ANIMOTION)
```

Engine selection is deterministic via `WorkflowAgent.pick_engine_for(scene_kind)`, which maps each `scene_grammar` index to the same index in `preferred_engines` and falls back to `preferred_engines[0]` when the grammar index exceeds the tuple length:

- `TITLE` -> `remotion`
- `DIFF` -> `animotion`
- `CODE` -> `remotion` (fallback)
- `OUTRO` -> `remotion` (fallback)

### Expected output assertions

```python
from pathlib import Path
from videoforge.review import FrameReviewer

assert Path(mp4_path).exists()
assert Path(mp4_path).stat().st_size > 0

# Duration is capped at 60 seconds.
duration = _ffprobe_duration(mp4_path)
assert 0 < duration <= 60

# The agent plans 4 scenes for the PR payload above.
assert len(scene_paths) == 4

# Every scene is rendered with an engine the agent allows.
allowed = {"remotion", "animotion"}
for renderer in captured_renderers:
    assert renderer in allowed

# L1-L5 gates report zero issues.
reviewer = FrameReviewer()
report = reviewer.aggregate_review(mp4_path)
assert report["passed"] is True
for level in report["levels"].values():
    assert level.get("passed") is True
    assert len(level.get("issues", [])) == 0
```

The narration source is `forced_align`; the orchestrator upgrades empty word timestamps with `videoforge.audio.forced_align.forced_align`, so the final video never uses estimated timings.

## 2. Hero Promo -> MP4 with HeroIntroAgent

Use content type `hero_intro`.

### Example payload

```python
payload = {
    "brand": "VideoForge",
    "tagline": "AI videos in seconds",
    "kinetic_lines": ["Create", "Share", "Grow"],
    "cta": "Get started",
}
```

### Invoke the pipeline

```python
import asyncio
from videoforge.orchestrator.runner import PipelineRunner

runner = PipelineRunner()
mp4_path = asyncio.run(
    runner.run_pipeline(
        topic="VideoForge hero",
        output_path="/tmp/videoforge/hero_videoforge.mp4",
        content_type="hero_intro",
        payload=payload,
        remotion_dir="remotion-project",
    )
)
```

### Scene grammar and preferred engines

`HeroIntroAgent` declares:

```python
scene_grammar = (SceneKind.TITLE, SceneKind.KINETIC_TEXT, SceneKind.OUTRO)
preferred_engines = (Engine.HYPERFRAMES, Engine.HYPERFRAMES)
```

Because both entries in `preferred_engines` are `hyperframes`, every scene is rendered by Hyperframes:

- `TITLE` -> `hyperframes`
- each `KINETIC_TEXT` line -> `hyperframes`
- `OUTRO` -> `hyperframes` (fallback)

### Why Hyperframes twice and how spring tokens feed the flyouts

Hero intros are built from kinetic typography. `SceneKind.KINETIC_TEXT` needs text that flies in along a path, overshoots, and settles. Hyperframes is the engine that animates cubic-bezier control points along a 2D path, so `HeroIntroAgent` reserves it for every scene by setting both preferred-engine slots to `Engine.HYPERFRAMES`.

Each scene receives the `spring_preset` from the `WorkflowInput` (default `flyout`). The engine adapter calls `spring_for_engine(Engine.HYPERFRAMES, preset)` and receives a payload such as:

```python
{
    "control_points": [[0.0, 0.0], [0.5, 1.18], [0.78, 0.95], [1.0, 1.0]],
    "duration_ms": 403,
    "initial_velocity": 0.0,
    "damping_ratio": 0.5721,
}
```

Hyperframes uses those control points and duration to drive the kinetic text flyout, keeping the motion visually consistent with the other engines. See `docs/SPRING_TOKENS.md` for the full token-to-engine mapping.

### Expected output assertions

```python
from pathlib import Path
from videoforge.review import FrameReviewer

assert Path(mp4_path).exists()
assert Path(mp4_path).stat().st_size > 0

# The payload above produces 5 scenes: title + 3 kinetic lines + outro.
assert len(scene_paths) == 5

# Every scene is rendered by Hyperframes.
for renderer in captured_renderers:
    assert renderer == "hyperframes"

# L1-L5 gates report zero issues.
reviewer = FrameReviewer()
report = reviewer.aggregate_review(mp4_path)
assert report["passed"] is True
for level in report["levels"].values():
    assert level.get("passed") is True
    assert len(level.get("issues", [])) == 0
```

## 3. Reading a FrameReviewReport

The `FrameReviewer` aggregates every quality gate into a single report. The levels are:

- **L0 - deterministic visual sampling**: samples frames across the final MP4 to detect mixed-engine visual defects (blank frames, palette drift, etc.). Implemented by `L0MixedEngineReview`.
- **L1 - integrity**: probes the file with `ffprobe` and checks for black frames and frozen frames. A failure here usually means a broken render or an empty segment.
- **L2 - layout / overlap**: runs `ffmpeg freezedetect` for frame freezes (`l2_frames`) and, if you supply element metadata, checks that bounding boxes do not overlap (`l2_layout_overlap`).
- **L3 - smoothness**: validates frame-to-frame smoothness and motion continuity.
- **L4 - transitions**: detects incomplete or jarring scene transitions.
- **L5 - consistency**: checks visual-theme consistency across scenes, including element disappear/reappear artifacts.

### Call `aggregate_review()`

```python
from videoforge.review import FrameReviewer

reviewer = FrameReviewer()
report = reviewer.aggregate_review("/tmp/videoforge/hero_videoforge.mp4")

print("passed:", report["passed"])
for name, level in report["levels"].items():
    print(name, "issues:", len(level.get("issues", [])), "passed:", level.get("passed"))
```

Optional `input_props` can be passed for the L2 layout-overlap gate:

```python
input_props = {
    "elements": [
        {"x": 100, "y": 100, "width": 400, "height": 80},
        {"x": 520, "y": 100, "width": 400, "height": 80},
    ]
}
report = reviewer.aggregate_review(video_path, input_props=input_props)
```

### Example report shape

```json
{
  "video_path": "/tmp/videoforge/hero_videoforge.mp4",
  "passed": true,
  "levels": {
    "l0_mixed_engine": {
      "issues": [],
      "passed": true,
      "sampled_frames": 60,
      "total_frames": 900
    },
    "l1_integrity": {
      "issues": [],
      "passed": true,
      "total_frames": 900
    },
    "l2_frames": {
      "issues": [],
      "passed": true
    },
    "l2_layout_overlap": {
      "issues": [],
      "passed": true
    },
    "l3_smoothness": {
      "issues": [],
      "passed": true
    },
    "l4_transitions": {
      "issues": [],
      "passed": true
    },
    "l5_consistency": {
      "issues": [],
      "passed": true
    }
  }
}
```

### Interpreting the result

**Zero issues at every level** means `report["passed"]` is `True` and every level dict has `"passed": true` and an empty `"issues"` list. The video is cleared for use.

**If a level has issues**, `report["passed"]` is `False` and `report["gate_blocked"]` names the first failing level (e.g., `l1_integrity` or `l2_frames`). Inspect `report["levels"][<level>]["issues"]` for severity, type, and detail. L0 issues are often repairable through the rerender orchestrator; call `videoforge.review.frame_reviewer.run_review(video_path, rerender=True)` or use `run_orchestrated_review` directly to retry the render with repair actions.

## 4. Quick reference

### Canonical content types

```
pr
issue
changelog
hero_intro
product_promo
tutorial
```

Aliases such as `pull_request`, `release-notes`, `hero`, and `promo` are accepted by `canonical_content_type()`.

### Commands

Run the full technical checklist:

```bash
make check-tech-checklist
```

Run the frame-reviewer E2E gate that asserts zero L1-L5 issues across all six workflows:

```bash
pytest tests/e2e/test_frame_reviewer_pass.py
```
