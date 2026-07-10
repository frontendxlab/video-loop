"""Animation storage tests — schema validity, deterministic loading, queries."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from videoforge.animations import (
    Animation,
    AnimationParameter,
    clear_animation_cache,
    get_animation,
    load_animations,
    animations_by_engine,
    animations_by_scene_kind,
    animations_by_tag,
)


@pytest.fixture(autouse=True)
def _clear_cache():
    clear_animation_cache()
    yield
    clear_animation_cache()


# ── schema validity ────────────────────────────────────────────────


def test_loads_all_animations():
    animations = load_animations()
    assert len(animations) >= 12, f"Expected >=12 animations, got {len(animations)}"


def test_all_animations_have_required_fields():
    for a in load_animations():
        assert a.id, f"Missing id: {a}"
        assert a.name, f"Missing name: {a.id}"
        assert a.code, f"Missing code: {a.id}"
        assert a.engine, f"Missing engine: {a.id}"
        assert len(a.scene_kinds) >= 1, f"Animation {a.id}: no scene_kinds"


def test_all_animations_have_unique_ids():
    ids = [a.id for a in load_animations()]
    assert len(ids) == len(set(ids)), f"Duplicate ids: {ids}"


def test_all_animations_have_valid_engine():
    valid = {"manim", "animotion", "remotion"}
    for a in load_animations():
        assert a.engine in valid, (
            f"Animation {a.id}: invalid engine '{a.engine}'"
        )


def test_all_animations_have_non_empty_tags():
    for a in load_animations():
        assert len(a.tags) > 0, f"Animation {a.id}: no tags"


def test_all_animations_have_version():
    for a in load_animations():
        assert isinstance(a.version, int)
        assert a.version >= 1


# ── per-engine counts ─────────────────────────────────────────────


def test_has_manim_animations():
    manim = animations_by_engine("manim")
    assert len(manim) >= 4, f"Expected >=4 manim animations, got {len(manim)}"


def test_has_animotion_animations():
    animotion = animations_by_engine("animotion")
    assert len(animotion) >= 4, f"Expected >=4 animotion animations, got {len(animotion)}"


def test_has_remotion_animations():
    remotion = animations_by_engine("remotion")
    assert len(remotion) >= 4, f"Expected >=4 remotion animations, got {len(remotion)}"


# ── deterministic loading ─────────────────────────────────────────


def test_loading_is_deterministic():
    a = load_animations()
    b = load_animations()
    assert a == b
    assert [a.id for a in a] == [a.id for a in b]


def test_loading_from_path_is_deterministic():
    default_path = (
        Path(__file__).resolve().parents[1] / "config" / "animations" / "animations.json"
    )
    a = load_animations(default_path)
    b = load_animations(default_path)
    assert a == b


def test_animation_fields_are_frozen():
    a = load_animations()[0]
    with pytest.raises(Exception):
        a.id = "mutated"  # type: ignore[misc]


def test_animation_parameter_fields_are_frozen():
    a = load_animations()[0]
    if a.parameters:
        param = a.parameters[0]
        with pytest.raises(Exception):
            param.key = "mutated"  # type: ignore[misc]


def test_cache_used_on_second_call():
    a = load_animations()
    b = load_animations()
    assert a is b  # same object from cache


# ── known animations ──────────────────────────────────────────────


def test_manim_fade_up_exists():
    a = get_animation("manim-fade-up")
    assert a is not None
    assert a.engine == "manim"
    assert "title" in a.scene_kinds


def test_manim_write_text_exists():
    a = get_animation("manim-write-text")
    assert a is not None
    assert a.engine == "manim"
    assert a.code.startswith("title_text = Text(")


def test_manim_grow_from_center_exists():
    a = get_animation("manim-grow-from-center")
    assert a is not None
    assert "GrowFromCenter" in a.code
    assert a.engine == "manim"


def test_manim_move_along_path_exists():
    a = get_animation("manim-move-along-path")
    assert a is not None
    assert "MoveAlongPath" in a.code
    assert "timeline" in a.scene_kinds or "map3d" in a.scene_kinds


def test_animotion_fade_up_exists():
    a = get_animation("animotion-fade-up")
    assert a is not None
    assert a.engine == "animotion"
    assert "@keyframes" in a.code


def test_animotion_slide_in_exists():
    a = get_animation("animotion-slide-in")
    assert a is not None
    assert "slide" in a.code
    assert a.engine == "animotion"


def test_animotion_scale_in_exists():
    a = get_animation("animotion-scale-in")
    assert a is not None
    assert "scale" in a.code
    assert a.engine == "animotion"


def test_animotion_stagger_children_exists():
    a = get_animation("animotion-stagger-children")
    assert a is not None
    assert "stagger" in a.code
    assert "var(--child-index" in a.code


def test_remotion_fade_in_exists():
    a = get_animation("remotion-fade-in")
    assert a is not None
    assert a.engine == "remotion"
    assert "spring" in a.code
    assert "useCurrentFrame" in a.code


def test_remotion_scale_in_exists():
    a = get_animation("remotion-scale-in")
    assert a is not None
    assert "scale" in a.code
    assert "spring" in a.code


def test_remotion_slide_in_exists():
    a = get_animation("remotion-slide-in")
    assert a is not None
    assert "translate" in a.code
    assert "spring" in a.code


def test_remotion_sequential_reveal_exists():
    a = get_animation("remotion-sequential-reveal")
    assert a is not None
    assert "interpolate" in a.code
    assert "stagger" in a.code


# ── query functions ────────────────────────────────────────────────


def test_get_animation_returns_none_for_missing():
    assert get_animation("nonexistent-animation") is None


def test_animations_by_engine_returns_correct_engines():
    for a in animations_by_engine("manim"):
        assert a.engine == "manim"


def test_animations_by_scene_kind_returns_supported():
    for a in animations_by_scene_kind("title"):
        assert "title" in a.scene_kinds


def test_animations_by_tag_returns_tagged():
    tagged = animations_by_tag("entrance")
    assert len(tagged) >= 1
    for a in tagged:
        assert "entrance" in a.tags


def test_animations_by_tag_empty_for_unused_tag():
    assert len(animations_by_tag("nonexistent-tag-xyz")) == 0


# ── parameters ────────────────────────────────────────────────────


def test_parameters_have_required_fields():
    for a in load_animations():
        for param in a.parameters:
            assert param.key, f"Animation {a.id}: parameter missing key"
            assert param.type in ("string", "number", "boolean"), (
                f"Animation {a.id} param {param.key}: invalid type '{param.type}'"
            )


def test_parameters_are_frozen():
    a = load_animations()[0]
    if a.parameters:
        param = a.parameters[0]
        with pytest.raises(Exception):
            param.key = "mutated"  # type: ignore[misc]


# ── invalid registry rejection ────────────────────────────────────


def test_duplicate_id_raises(tmp_path: Path):
    bad = tmp_path / "bad_animations.json"
    bad.write_text(
        json.dumps({
            "version": 1,
            "animations": [
                {"id": "dup", "name": "A", "code": "anim", "engine": "manim", "scene_kinds": ["title"]},
                {"id": "dup", "name": "B", "code": "anim 2", "engine": "remotion", "scene_kinds": ["code"]},
            ],
        })
    )
    with pytest.raises(ValueError, match="Duplicate animation id"):
        load_animations(bad)


def test_empty_code_raises(tmp_path: Path):
    bad = tmp_path / "bad_code.json"
    bad.write_text(
        json.dumps({
            "version": 1,
            "animations": [
                {"id": "a1", "name": "A1", "code": "", "engine": "manim", "scene_kinds": ["title"]},
            ],
        })
    )
    with pytest.raises(ValueError, match="empty code"):
        load_animations(bad)


def test_invalid_engine_raises(tmp_path: Path):
    bad = tmp_path / "bad_engine.json"
    bad.write_text(
        json.dumps({
            "version": 1,
            "animations": [
                {"id": "a1", "name": "A1", "code": "code", "engine": "unknown-engine", "scene_kinds": ["title"]},
            ],
        })
    )
    with pytest.raises(ValueError, match="invalid engine"):
        load_animations(bad)


def test_missing_engine_raises(tmp_path: Path):
    bad = tmp_path / "no_engine.json"
    bad.write_text(
        json.dumps({
            "version": 1,
            "animations": [
                {"id": "a1", "name": "A1", "code": "code", "scene_kinds": ["title"]},
            ],
        })
    )
    with pytest.raises(ValueError, match="missing engine"):
        load_animations(bad)


def test_missing_version_raises(tmp_path: Path):
    bad = tmp_path / "no_version.json"
    bad.write_text(json.dumps({"animations": []}))
    with pytest.raises(ValueError, match="Unsupported animation storage version"):
        load_animations(bad)


def test_file_not_found_raises():
    with pytest.raises(FileNotFoundError):
        load_animations("/nonexistent/path/animations.json")


# ── AnimationParameter dataclass ──────────────────────────────────


def test_animation_parameter_defaults():
    """AnimationParameter sets sensible defaults for optional fields."""
    param = AnimationParameter(key="test", type="string", required=True)
    assert param.default is None
    assert param.description == ""


def test_animation_parameter_all_fields():
    param = AnimationParameter(
        key="test",
        type="number",
        required=False,
        default=42,
        description="A test parameter",
    )
    assert param.key == "test"
    assert param.type == "number"
    assert param.required is False
    assert param.default == 42
    assert param.description == "A test parameter"
