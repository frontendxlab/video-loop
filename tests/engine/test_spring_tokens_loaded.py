"""Tests for the spring-token loader + per-engine adapter.

Critical invariant: all four engines (Remotion / Manim / Animotion / Hyperframes)
must derive their motion configuration from the SAME spring-tokens.json preset
so a flyout feels identical regardless of which engine renders it.

These tests assert:
  - load_preset returns the raw token dict
  - list_presets returns the four named presets
  - spring_for_engine returns an engine-native config for each engine
  - All four adapter outputs reference the same underlying preset values
    (same mass/damping/stiffness/initialVelocity wherever that field exists)
  - Adapter output is deterministic across calls
  - The JSON file validates against the schema
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from videoforge.engine.ir import Engine
from videoforge.engine.spring_tokens import (
    _to_animotion,
    _to_hyperframes,
    _to_manim,
    _to_remotion,
    list_presets,
    load_all_presets,
    load_preset,
    reset_cache,
    spring_for_engine,
    validate_tokens_file,
)


# ── Loader ────────────────────────────────────────────────────────────────


@pytest.fixture(autouse=True)
def _clear_cache():
    """Ensure no stale cache between tests."""
    reset_cache()
    yield
    reset_cache()


def test_loader_presets_match_expected_set():
    """All four expected preset names exist."""
    assert set(list_presets()) == {"flyout", "pop", "glide", "hero"}


def test_loader_returns_raw_token_dict():
    """load_preset returns the dict from the JSON file."""
    p = load_preset("flyout")
    assert isinstance(p, dict)
    for k in ("mass", "damping", "stiffness", "initialVelocity"):
        assert k in p, f"flyout preset missing required field {k}"
        assert isinstance(p[k], (int, float))


def test_loader_returns_copied_dict():
    """Mutating the returned dict must not corrupt the cached copy."""
    a = load_preset("flyout")
    a["mass"] = 999.0
    b = load_preset("flyout")
    assert b["mass"] != 999.0


def test_loader_unknown_preset_raises():
    with pytest.raises(KeyError):
        load_preset("nonexistent_preset")


def test_loader_all_presets_returns_copy():
    all_p = load_all_presets()
    assert set(all_p.keys()) == {"flyout", "pop", "glide", "hero"}
    all_p["flyout"]["mass"] = 0.0
    assert load_preset("flyout")["mass"] != 0.0


def test_loader_file_validates_against_schema():
    """The on-disk JSON conforms to spring_tokens_schema.json."""
    validate_tokens_file()


def test_loader_schema_rejects_extra_preset():
    """Schema enforces additionalProperties:false on presets."""
    import jsonschema

    schema = json.loads(Path("config/spring_tokens_schema.json").read_text())
    bad = {"version": 1, "presets": {"flyout": {"mass": 1, "damping": 1, "stiffness": 1, "initialVelocity": 0}}}
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(bad, schema)


# ── Per-engine adapter: covers all 4 engines ─────────────────────────────


ALL_ENGINES = [Engine.REMOTION, Engine.MANIM, Engine.ANIMOTION, Engine.HYPERFRAMES]
ALL_PRESETS = ["flyout", "pop", "glide", "hero"]


@pytest.mark.parametrize("preset_name", ALL_PRESETS)
def test_spring_for_engine_string_engine(preset_name):
    """spring_for_engine accepts a string engine name."""
    cfg = spring_for_engine("remotion", preset_name)
    assert isinstance(cfg, dict)
    assert "mass" in cfg and "damping" in cfg


@pytest.mark.parametrize("preset_name", ALL_PRESETS)
def test_spring_for_engine_enum_engine(preset_name):
    """spring_for_engine accepts an Engine enum."""
    cfg = spring_for_engine(Engine.MANIM, preset_name)
    assert cfg["rate_func_name"] in {
        "ease_out_cubic",
        "ease_out_back",
        "smooth",
        "ease_out_quart",
    }


def test_spring_for_engine_accepts_preset_dict():
    """A preset may also be passed as a raw dict (skip name lookup)."""
    p = {"mass": 1, "damping": 12, "stiffness": 110, "initialVelocity": 0}
    cfg = spring_for_engine("remotion", p)
    assert cfg["mass"] == 1
    assert cfg["stiffness"] == 110


def test_spring_for_engine_unknown_engine_raises():
    with pytest.raises(ValueError):
        spring_for_engine("not_a_real_engine", "flyout")


# ── 4/4 engines load tokens (this is the headline criterion) ─────────────


@pytest.mark.parametrize("engine", ALL_ENGINES)
@pytest.mark.parametrize("preset_name", ALL_PRESETS)
def test_spring_tokens_loaded_by_all_engines(engine, preset_name):
    """Each of the 4 engines can load every preset and produce a non-empty config.

    4 engines × 4 presets = 16 (engine, preset) cases; this is the 4/4 case
    the success criterion promises: every engine successfully loads tokens.
    """
    cfg = spring_for_engine(engine, preset_name)
    assert isinstance(cfg, dict)
    assert cfg, f"{engine.value} adapter returned empty config for {preset_name}"


# ── Cross-engine consistency ──────────────────────────────────────────────


@pytest.mark.parametrize("preset_name", ALL_PRESETS)
def test_all_adapters_share_underlying_spring_values(preset_name):
    """Every engine adapter that surfaces mass/damping/stiffness/v0 reports the
    same numbers — they all came from the same preset."""
    raw = load_preset(preset_name)
    for engine in ALL_ENGINES:
        cfg = spring_for_engine(engine, preset_name)
        # Only check fields the adapter actually surfaces
        for k in ("mass", "damping", "stiffness", "initialVelocity"):
            if k in cfg:
                assert cfg[k] == pytest.approx(raw[k]), (
                    f"{engine.value} adapter for {preset_name} altered {k}: "
                    f"{cfg[k]} vs raw {raw[k]}"
                )


@pytest.mark.parametrize("preset_name", ALL_PRESETS)
def test_adapter_output_is_deterministic(preset_name):
    """Calling the adapter twice yields byte-identical output."""
    a = spring_for_engine(Engine.ANIMOTION, preset_name)
    b = spring_for_engine(Engine.ANIMOTION, preset_name)
    assert a == b


# ── Per-engine shape checks ───────────────────────────────────────────────


def test_remotion_adapter_shape():
    cfg = spring_for_engine(Engine.REMOTION, "flyout")
    assert set(cfg.keys()) >= {
        "mass",
        "damping",
        "stiffness",
        "initialVelocity",
        "overshootClamping",
    }


def test_manim_adapter_shape():
    cfg = spring_for_engine(Engine.MANIM, "pop")
    assert "rate_func_name" in cfg
    assert cfg["rate_func_name"] == "ease_out_back"  # pop is snappy/overshoot


def test_animotion_adapter_shape():
    cfg = spring_for_engine(Engine.ANIMOTION, "flyout")
    assert cfg["cubic_bezier"].startswith("cubic-bezier(")
    assert isinstance(cfg["keyframes"], list) and cfg["keyframes"]
    assert 100 <= cfg["duration_ms"] <= 2000


def test_hyperframes_adapter_shape():
    cfg = spring_for_engine(Engine.HYPERFRAMES, "glide")
    pts = cfg["control_points"]
    assert len(pts) == 4
    assert pts[0] == [0.0, 0.0] and pts[-1] == [1.0, 1.0]
    assert 100 <= cfg["duration_ms"] <= 2000


# ── Sanity: adapter dispatch table matches Engine enum ───────────────────


def test_every_engine_has_an_adapter():
    """Every Engine enum member has a corresponding adapter registered."""
    from videoforge.engine.spring_tokens import _ENGINE_ADAPTERS

    for engine in Engine:
        assert engine in _ENGINE_ADAPTERS, f"No adapter for {engine.value}"


# ── Smoke: private adapter functions callable directly ───────────────────


def test_private_adapters_are_callable():
    p = load_preset("flyout")
    assert _to_remotion(p)["mass"] == p["mass"]
    assert _to_manim(p)["rate_func_name"]
    assert _to_animotion(p)["cubic_bezier"].startswith("cubic-bezier(")
    assert _to_hyperframes(p)["control_points"][0] == [0.0, 0.0]
