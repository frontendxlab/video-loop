"""Prompt storage tests — schema validity, deterministic loading, queries."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from videoforge.prompts import (
    Prompt,
    clear_prompt_cache,
    get_prompt,
    insert_prompt_variables,
    load_prompts,
    prompts_by_engine,
    prompts_by_scene_kind,
    prompts_by_tag,
)


@pytest.fixture(autouse=True)
def _clear_cache():
    clear_prompt_cache()
    yield
    clear_prompt_cache()


# ── schema validity ────────────────────────────────────────────────


def test_loads_all_prompts():
    prompts = load_prompts()
    assert len(prompts) >= 6, f"Expected >=6 prompts, got {len(prompts)}"


def test_all_prompts_have_required_fields():
    for p in load_prompts():
        assert p.id, f"Missing id: {p}"
        assert p.name, f"Missing name: {p.id}"
        assert p.content, f"Missing content: {p.id}"
        assert p.scene_kind, f"Missing scene_kind: {p.id}"
        assert p.engine_hint, f"Missing engine_hint: {p.id}"


def test_all_prompts_have_unique_ids():
    ids = [p.id for p in load_prompts()]
    assert len(ids) == len(set(ids)), f"Duplicate ids: {ids}"


def test_all_prompts_have_non_empty_tags():
    for p in load_prompts():
        assert len(p.tags) > 0, f"Prompt {p.id}: no tags"


def test_all_prompts_have_variables():
    for p in load_prompts():
        assert isinstance(p.variables, tuple), f"Prompt {p.id}: variables not tuple"
        # Every prompt should define at least one variable slot
        assert len(p.variables) >= 1, f"Prompt {p.id}: no variable slots"


# ── deterministic loading ─────────────────────────────────────────


def test_loading_is_deterministic():
    a = load_prompts()
    b = load_prompts()
    assert a == b
    assert [p.id for p in a] == [p.id for p in b]


def test_loading_from_path_is_deterministic():
    default_path = (
        Path(__file__).resolve().parents[1] / "config" / "prompts" / "prompts.json"
    )
    a = load_prompts(default_path)
    b = load_prompts(default_path)
    assert a == b


def test_prompt_fields_are_frozen():
    p = load_prompts()[0]
    with pytest.raises(Exception):
        p.id = "mutated"  # type: ignore[misc]


def test_cache_used_on_second_call():
    a = load_prompts()
    b = load_prompts()
    assert a is b  # same object from cache


# ── known prompts ──────────────────────────────────────────────────


def test_hero_intro_prompt_exists():
    p = get_prompt("hero-intro")
    assert p is not None
    assert p.scene_kind == "title"
    assert p.engine_hint == "remotion"


def test_code_walkthrough_prompt():
    p = get_prompt("code-walkthrough")
    assert p is not None
    assert p.scene_kind == "code"
    assert p.engine_hint == "remotion"


def test_data_insight_prompt():
    p = get_prompt("data-insight")
    assert p is not None
    assert p.scene_kind == "chart"
    assert p.engine_hint == "manim"


def test_comparison_split_prompt():
    p = get_prompt("comparison-split")
    assert p is not None
    assert p.scene_kind == "comparison"
    assert p.engine_hint == "remotion"


def test_timeline_story_prompt():
    p = get_prompt("timeline-story")
    assert p is not None
    assert p.scene_kind == "timeline"
    assert p.engine_hint == "manim"


def test_outro_cta_prompt():
    p = get_prompt("outro-cta")
    assert p is not None
    assert p.scene_kind == "outro"
    assert p.engine_hint == "remotion"


# ── query functions ────────────────────────────────────────────────


def test_get_prompt_returns_none_for_missing():
    assert get_prompt("nonexistent-prompt") is None


def test_prompts_by_scene_kind_returns_correct_kinds():
    for p in prompts_by_scene_kind("title"):
        assert p.scene_kind == "title"


def test_prompts_by_engine_returns_correct_engines():
    for p in prompts_by_engine("manim"):
        assert p.engine_hint == "manim"


def test_prompts_by_tag_returns_tagged():
    tagged = prompts_by_tag("cinematic")
    assert len(tagged) >= 1
    for p in tagged:
        assert "cinematic" in p.tags


def test_prompts_by_tag_empty_for_unused_tag():
    assert len(prompts_by_tag("nonexistent-tag-xyz")) == 0


# ── variable insertion ────────────────────────────────────────────


def test_insert_prompt_variables_basic():
    content = "Hello {name}, your score is {score}"
    result = insert_prompt_variables(content, {"name": "Alice", "score": "42"})
    assert result == "Hello Alice, your score is 42"


def test_insert_prompt_variables_partial():
    """Unmatched placeholders remain as-is."""
    content = "Hello {name}, {missing}"
    result = insert_prompt_variables(content, {"name": "Bob"})
    assert result == "Hello Bob, {missing}"


def test_insert_prompt_variables_empty():
    assert insert_prompt_variables("no vars", {}) == "no vars"
    assert insert_prompt_variables("", {"x": "y"}) == ""


# ── invalid registry rejection ────────────────────────────────────


def test_duplicate_id_raises(tmp_path: Path):
    bad = tmp_path / "bad_prompts.json"
    bad.write_text(
        json.dumps({
            "version": 1,
            "prompts": [
                {"id": "dup", "name": "A", "content": "text", "scene_kind": "title", "engine_hint": "remotion", "variables": ["x"]},
                {"id": "dup", "name": "B", "content": "text 2", "scene_kind": "code", "engine_hint": "remotion", "variables": ["y"]},
            ],
        })
    )
    with pytest.raises(ValueError, match="Duplicate prompt id"):
        load_prompts(bad)


def test_empty_content_raises(tmp_path: Path):
    bad = tmp_path / "bad_content.json"
    bad.write_text(
        json.dumps({
            "version": 1,
            "prompts": [
                {"id": "r1", "name": "R1", "content": "", "scene_kind": "title", "engine_hint": "remotion", "variables": ["x"]},
            ],
        })
    )
    with pytest.raises(ValueError, match="empty content"):
        load_prompts(bad)


def test_missing_scene_kind_raises(tmp_path: Path):
    bad = tmp_path / "no_kind.json"
    bad.write_text(
        json.dumps({
            "version": 1,
            "prompts": [
                {"id": "r1", "name": "R1", "content": "text", "engine_hint": "remotion", "variables": ["x"]},
            ],
        })
    )
    with pytest.raises(ValueError, match="missing scene_kind"):
        load_prompts(bad)


def test_missing_version_raises(tmp_path: Path):
    bad = tmp_path / "no_version.json"
    bad.write_text(json.dumps({"prompts": []}))
    with pytest.raises(ValueError, match="Unsupported prompt storage version"):
        load_prompts(bad)


def test_file_not_found_raises():
    with pytest.raises(FileNotFoundError):
        load_prompts("/nonexistent/path/prompts.json")


# ── version field ─────────────────────────────────────────────────


def test_all_prompts_have_version():
    for p in load_prompts():
        assert isinstance(p.version, int)
        assert p.version >= 1
