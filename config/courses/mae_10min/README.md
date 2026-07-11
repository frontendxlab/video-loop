# MAE 10-Min Overview — Course Config

**Source:** https://cc.frontendx.dev/domains/mastering-agentic-engineering
**Script:** docs/MASTERING-AGENTIC-ENGINEERING-VIDEO.md
**Scene Plan:** scene_plan.json
**Validation:** tests/test_mae_scene_plan.py

## Usage

```bash
# Generate TTS audio
python3 scripts/generate_tts_audio.py \
  --voice charles \
  --output /tmp/mae-tts \
  --scenes config/courses/mae_10min/scene_plan.json

# Assemble video
python3 scripts/assemble_video.py \
  --course mae \
  --output /tmp/mae-final.mp4
```

## Scene Plan

12 scenes mapping to 12 lessons across 4 parts:

| Part | Scenes | Duration |
|------|--------|----------|
| Part 1: Foundations | 0-1 | 2:00 |
| Part 2: Agent Internals | 2-5 | 3:00 |
| Part 3: Multi-Agent | 6-9 | 2:30 |
| Part 4: Production | 10-11 | 2:30 |

## When Scene Plan Changes

1. Run `pytest tests/test_mae_scene_plan.py -v` — fix any failures
2. Re-run TTS generation (Phase B above)
3. Re-render and validate
