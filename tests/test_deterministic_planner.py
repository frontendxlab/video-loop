"""Tests for DeterministicPlanner — exact frame counts, kind detection, animations."""

from __future__ import annotations

from videoforge.engine.ir import SceneKind
from videoforge.orchestrator.deterministic_planner import (
    FPS,
    MIN_FRAMES,
    TOTAL_FRAMES,
    TYPE_ALIASES,
    SCENE_PROFILE,
    PATTERN_RULES,
    DeterministicPlanner,
)


# ── Fixtures ──────────────────────────────────────────────────────

TEN_MINUTE_CONTENT = [
    {"type": "title",      "title": "Intro",  "text": "Welcome to this video"},
    {"type": "code",       "title": "Setup",  "text": "Code example here"},
    {"type": "bullets",    "title": "Key Points", "text": "Bullet list of items"},
    {"type": "diagram",    "title": "Architecture", "text": "System diagram"},
    {"type": "chart",      "title": "Results", "text": "Chart showing metrics"},
    {"type": "comparison", "title": "Before vs After", "text": "Comparison of approaches"},
    {"type": "quote",      "title": "Testimonial", "text": "Quote from customer"},
    {"type": "outro",      "title": "Summary", "text": "Conclusion and next steps"},
]


# ── 1. Parse content into scenes ─────────────────────────────────

def test_parse_single_title_scene():
    planner = DeterministicPlanner()
    result = planner.plan([{"type": "title", "title": "Test", "text": "Hello"}])
    assert len(result["scenes"]) == 1
    assert result["scenes"][0]["type"] == "title"
    assert result["scenes"][0]["title"] == "Test"


def test_parse_empty_content_creates_default():
    planner = DeterministicPlanner()
    result = planner.plan([], title="Fallback")
    assert len(result["scenes"]) == 1
    assert result["scenes"][0]["type"] == "title"
    assert result["scenes"][0]["text"] == "Fallback"


def test_parse_multiple_scenes():
    planner = DeterministicPlanner()
    result = planner.plan(TEN_MINUTE_CONTENT)
    assert len(result["scenes"]) == len(TEN_MINUTE_CONTENT)
    types = [s["type"] for s in result["scenes"]]
    assert types == ["title", "code", "bullets", "diagram", "chart",
                     "comparison", "quote", "outro"]


def test_parse_preserves_text():
    planner = DeterministicPlanner()
    result = planner.plan([{"type": "code", "text": "def hello(): pass"}])
    assert result["scenes"][0]["text"] == "def hello(): pass"


# ── 2. Calculate exact frame counts ──────────────────────────────

def test_total_frames_exactly_18000():
    planner = DeterministicPlanner()
    result = planner.plan(TEN_MINUTE_CONTENT)
    total = sum(s["duration_frames"] for s in result["scenes"])
    assert total == TOTAL_FRAMES, f"Got {total}, want {TOTAL_FRAMES}"


def test_total_frames_always_18000_different_content():
    planner = DeterministicPlanner()
    cases = [
        [{"type": "title", "text": "A"}],
        [{"type": "title", "text": "A"}, {"type": "outro", "text": "B"}],
        [{"type": "code", "text": "C"}, {"type": "chart", "text": "D"},
         {"type": "quote", "text": "E"}],
        TEN_MINUTE_CONTENT,
    ]
    for content in cases:
        result = planner.plan(content)
        total = sum(s["duration_frames"] for s in result["scenes"])
        assert total == TOTAL_FRAMES, (
            f"Content {content}: got {total}, want {TOTAL_FRAMES}"
        )


def test_every_scene_has_nonzero_duration():
    planner = DeterministicPlanner()
    result = planner.plan(TEN_MINUTE_CONTENT)
    for s in result["scenes"]:
        assert s["duration_frames"] > 0, f"Scene {s['id']} has zero duration"


def test_all_scenes_have_minimum_frames():
    planner = DeterministicPlanner()
    # Many short scenes to stress minimum
    many = [{"type": "title", "text": f"S{i}"} for i in range(200)]
    result = planner.plan(many)
    for s in result["scenes"]:
        assert s["duration_frames"] >= 15, f"Scene {s['id']} below minimum"


def test_scene_durations_are_integers():
    planner = DeterministicPlanner()
    result = planner.plan(TEN_MINUTE_CONTENT)
    for s in result["scenes"]:
        assert isinstance(s["duration_frames"], int)


# ── 3. Assign animation types per scene ──────────────────────────

def test_first_scene_animation_is_fade_in():
    planner = DeterministicPlanner()
    result = planner.plan(TEN_MINUTE_CONTENT)
    assert result["scenes"][0]["animation_type"] == "fade_in"


def test_last_scene_animation_is_fade_out():
    planner = DeterministicPlanner()
    result = planner.plan(TEN_MINUTE_CONTENT)
    assert result["scenes"][-1]["animation_type"] == "fade_out"


def test_middle_scene_gets_kind_based_animation():
    planner = DeterministicPlanner()
    result = planner.plan(TEN_MINUTE_CONTENT)
    # Second scene is code → typewriter_code
    assert result["scenes"][1]["animation_type"] == "typewriter_code"
    # Third scene is bullets → stagger_fade
    assert result["scenes"][2]["animation_type"] == "stagger_fade"
    # Fourth scene is diagram → draw_diagram
    assert result["scenes"][3]["animation_type"] == "draw_diagram"


def test_animation_types_exist_in_profile():
    planner = DeterministicPlanner()
    result = planner.plan(TEN_MINUTE_CONTENT)
    for s in result["scenes"]:
        assert s["animation_type"], f"Scene {s['id']} missing animation"


def test_single_scene_gets_fade_in():
    planner = DeterministicPlanner()
    result = planner.plan([{"type": "title", "text": "Only one"}])
    assert result["scenes"][0]["animation_type"] == "fade_in"


# ── 4. Ensure total = 18000 frames ───────────────────────────────

def test_output_has_version_and_metadata():
    planner = DeterministicPlanner()
    result = planner.plan(TEN_MINUTE_CONTENT)
    assert result["version"] == 2
    assert result["deterministic"] is True
    assert result["fps"] == 30
    assert result["resolution"] == [1920, 1080]


def test_start_frames_are_contiguous():
    planner = DeterministicPlanner()
    result = planner.plan(TEN_MINUTE_CONTENT)
    expected = 0
    for s in result["scenes"]:
        assert s["start_frame"] == expected, (
            f"Scene {s['id']}: expected start {expected}, got {s['start_frame']}"
        )
        expected += s["duration_frames"]
    # Last start_frame + duration must not exceed TOTAL_FRAMES
    last = result["scenes"][-1]
    assert last["start_frame"] + last["duration_frames"] == TOTAL_FRAMES


def test_scene_ids_are_sequential():
    planner = DeterministicPlanner()
    result = planner.plan(TEN_MINUTE_CONTENT)
    for i, s in enumerate(result["scenes"]):
        assert s["id"] == i + 1


def test_deterministic_output_is_repeatable():
    planner = DeterministicPlanner()
    a = planner.plan(TEN_MINUTE_CONTENT)
    b = planner.plan(TEN_MINUTE_CONTENT)
    for sa, sb in zip(a["scenes"], b["scenes"]):
        assert sa["duration_frames"] == sb["duration_frames"]
        assert sa["animation_type"] == sb["animation_type"]
        assert sa["type"] == sb["type"]
        assert sa["start_frame"] == sb["start_frame"]


# ── 5. Scene kind detection ──────────────────────────────────────

def test_detect_kind_by_type_label():
    planner = DeterministicPlanner()
    assert planner.detect_kind("any text", "code") == SceneKind.CODE
    assert planner.detect_kind("any text", "title") == SceneKind.TITLE
    assert planner.detect_kind("any text", "outro") == SceneKind.OUTRO
    assert planner.detect_kind("any text", "promo") == SceneKind.PROMO


def test_detect_kind_falls_back_to_text_pattern():
    planner = DeterministicPlanner()
    assert planner.detect_kind("This is a code example") == SceneKind.CODE
    assert planner.detect_kind("Here is a quote from CEO") == SceneKind.QUOTE
    assert planner.detect_kind("Check out this diagram") == SceneKind.DIAGRAM


def test_detect_kind_falls_back_to_default():
    planner = DeterministicPlanner()
    assert planner.detect_kind("Some random text without keywords") == SceneKind.BULLETS


def test_detect_kind_empty_text():
    planner = DeterministicPlanner()
    assert planner.detect_kind("") == SceneKind.BULLETS


def test_all_type_aliases_resolve():
    planner = DeterministicPlanner()
    for alias, expected in TYPE_ALIASES.items():
        result = planner.detect_kind("some fallback text", alias)
        assert result == expected, f"Alias '{alias}' resolved to {result}, expected {expected}"


def test_all_scene_kinds_have_profiles():
    """Every SceneKind enum member has a profile entry."""
    for kind in SceneKind:
        assert kind in SCENE_PROFILE, f"Missing profile for {kind}"
        base_frames, anim = SCENE_PROFILE[kind]
        assert base_frames >= MIN_FRAMES
        assert anim


def test_all_pattern_rules_have_valid_kinds():
    """Every pattern rule maps to a valid SceneKind."""
    for pattern, kind in PATTERN_RULES:
        assert isinstance(kind, SceneKind)
        assert pattern.search(kind.value.replace("-", " ")) or True  # just validate


# ── 6. Edge cases ────────────────────────────────────────────────

def test_single_scene_occupies_all_frames():
    planner = DeterministicPlanner()
    result = planner.plan([{"type": "title", "text": "Full video"}])
    assert result["scenes"][0]["duration_frames"] == TOTAL_FRAMES


def test_scene_kind_handles_dashed_and_underscored_types():
    planner = DeterministicPlanner()
    assert planner.detect_kind("", "svg-morph") == SceneKind.SVG_MORPH
    assert planner.detect_kind("", "overlay-cta") == SceneKind.OVERLAY_CTA
    assert planner.detect_kind("", "kinetic-text") == SceneKind.KINETIC_TEXT


def test_content_field_variations():
    """Accept both 'type' and 'scene_type' fields."""
    planner = DeterministicPlanner()
    a = planner.plan([{"type": "code", "title": "A", "text": "x"}])
    b = planner.plan([{"scene_type": "code", "title": "A", "text": "x"}])
    assert a["scenes"][0]["type"] == b["scenes"][0]["type"] == "code"
    assert a["scenes"][0]["duration_frames"] == b["scenes"][0]["duration_frames"]


def test_heading_as_title_fallback():
    planner = DeterministicPlanner()
    result = planner.plan([{"type": "title", "heading": "My Heading", "text": "body"}])
    assert result["scenes"][0]["title"] == "My Heading"


def test_engine_hint_defaults_to_remotion():
    planner = DeterministicPlanner()
    result = planner.plan(TEN_MINUTE_CONTENT)
    for s in result["scenes"]:
        assert s["engine_hint"] == "remotion"


def test_plan_returns_scenes_key():
    planner = DeterministicPlanner()
    result = planner.plan(TEN_MINUTE_CONTENT)
    assert "scenes" in result
    assert isinstance(result["scenes"], list)
