"""Validate MAE 10-min scene plan integrity.

Checks:
  - Scene plan file exists and is valid JSON
  - Correct number of scenes (12 lessons)
  - All scene types are known/valid
  - Total timing sums to ~600s
  - Per-part timing matches script spec
  - Every scene has title + text
  - Narration text is non-empty and speakable (>50 chars)
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

SCENE_PLAN_PATH = Path(__file__).parent.parent / "config" / "courses" / "mae_10min" / "scene_plan.json"

VALID_SCENE_TYPES = {
    "title", "bullet", "code", "diff", "image", "mindmap",
    "chart", "timeline", "diagram", "comparison", "outro",
    "hero3d", "kinetic-text", "screenflow", "audio-reactive",
    "map-geo", "ranking-bar", "canvas-composite", "overlay-cta",
    "three-scene", "dual-chart",
}

# Script spec from docs/MASTERING-AGENTIC-ENGINEERING-VIDEO.md
PART_TIMING = {
    "Part 1: Foundations": (0, 120),       # 0:00 - 2:00 (L1, L2)
    "Part 2: Agent Internals": (120, 300),  # 2:00 - 5:00 (L3-L6)
    "Part 3: Multi-Agent": (300, 450),       # 5:00 - 7:30 (L7-L10)
    "Part 4: Production": (450, 600),        # 7:30 - 10:00 (L11, L12)
}

# Scene index ranges per part (0-indexed)
PART_SCENE_RANGES = {
    "Part 1: Foundations": (0, 2),      # scenes[0:2]
    "Part 2: Agent Internals": (2, 6),   # scenes[2:6]
    "Part 3: Multi-Agent": (6, 10),      # scenes[6:10]
    "Part 4: Production": (10, 12),      # scenes[10:12]
}


@pytest.fixture(scope="session")
def scene_plan() -> list[dict]:
    """Load the MAE scene plan once per test session."""
    assert SCENE_PLAN_PATH.exists(), f"Scene plan not found: {SCENE_PLAN_PATH}"
    return json.loads(SCENE_PLAN_PATH.read_text())


def test_scene_plan_exists():
    """Scene plan file must exist."""
    assert SCENE_PLAN_PATH.exists()


def test_scene_plan_is_valid_json():
    """Must parse as valid JSON array."""
    data = json.loads(SCENE_PLAN_PATH.read_text())
    assert isinstance(data, list)


def test_scene_count(scene_plan):
    """Must have 12 scenes (one per lesson)."""
    assert len(scene_plan) == 12, f"Expected 12 scenes, got {len(scene_plan)}"


def test_all_scene_types_valid(scene_plan):
    """Every scene type must be in VALID_SCENE_TYPES."""
    for i, s in enumerate(scene_plan):
        assert s["type"] in VALID_SCENE_TYPES, \
            f"Scene {i}: unknown type '{s['type']}'. Valid: {sorted(VALID_SCENE_TYPES)}"


def test_every_scene_has_title(scene_plan):
    """Every scene must have a non-empty title."""
    for i, s in enumerate(scene_plan):
        assert s.get("title"), f"Scene {i} missing title"


def test_every_scene_has_text(scene_plan):
    """Every scene must have narration text."""
    for i, s in enumerate(scene_plan):
        assert s.get("text"), f"Scene {i} missing text"


def test_narration_text_length(scene_plan):
    """Every scene's text must be at least 50 chars (speakable)."""
    for i, s in enumerate(scene_plan):
        assert len(s["text"]) >= 50, f"Scene {i} text too short: {len(s['text'])} chars"


def test_total_word_count(scene_plan):
    """Total narration words should be 800-2000 for a 10-min video at 80-200 wpm."""
    total_words = sum(len(s["text"].split()) for s in scene_plan)
    assert 800 <= total_words <= 2000, \
        f"Total words {total_words} outside expected range (800-2000)"


def test_part_timing_variance(scene_plan):
    """Part durations should be within 30% of script spec when spoken at 150 wpm."""
    for part_name, (start_sec, end_sec) in PART_TIMING.items():
        lo, hi = PART_SCENE_RANGES[part_name]
        part_scenes = scene_plan[lo:hi]
        expected_duration_s = end_sec - start_sec

        total_words = sum(len(s["text"].split()) for s in part_scenes)
        estimated_s = (total_words / 150) * 60

        lower = expected_duration_s * 0.70
        upper = expected_duration_s * 1.30
        assert lower <= estimated_s <= upper, \
            f"{part_name}: {total_words} words ≈ {estimated_s:.0f}s, expected {expected_duration_s}s " \
            f"(range: {lower:.0f}-{upper:.0f}s)"


def test_bullet_scenes_have_points(scene_plan):
    """Bullet-type scenes should have point lists."""
    for i, s in enumerate(scene_plan):
        if s["type"] == "bullet":
            assert "points" in s and len(s["points"]) > 0, \
                f"Scene {i} has type 'bullet' but no points list"


def test_outro_has_cta(scene_plan):
    """Outro scene must have a CTA."""
    for i, s in enumerate(scene_plan):
        if s["type"] == "outro":
            assert s.get("cta"), f"Scene {i} (outro) missing cta"
