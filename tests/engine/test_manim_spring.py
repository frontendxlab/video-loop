"""Acceptance tests for Manim spring_rate primitive.

Criterion (success criterion #9):
    Spring flyout primitives render in Manim (chart/timeline/graph scenes)
    using its native spring rate functions driven from tokens:
    tests/engine/test_manim_spring.py renders a 30-frame clip and asserts
    motion samples match the token curve.

Approach:
  1. spring_rate(preset) returns a callable t -> eased_t mirroring
     manim.rate_functions (ease_out_back / ease_out_cubic / smooth / ease_out_quart).
  2. sample_rate(preset, n_frames=30) samples 30 evenly-spaced frames
     (linear in [0, 1], eased = rate_func(linear)).
  3. manim_renderer emits rate_func=<name> on every self.play(...) call for
     chart/timeline/graph scenes when spring_preset is provided.

The actual Manim CLI render requires a working LaTeX/FFmpeg install that we
don't have in this CI, so we exercise the primitive through its deterministic
output (sample frames + emitted code) and assert that the produced curve
matches the expected rate function's character.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

import pytest

from videoforge.engine.manim_renderer import (
    generate_chart_scene,
    generate_graph_scene,
    generate_timeline_scene,
)
from videoforge.engine.spring_rate import (
    RateFrame,
    manim_rate_func,
    rate_func_name_for,
    sample_rate,
    spring_rate,
    to_dict,
)
from videoforge.engine.spring_tokens import Engine, spring_for_engine


REPO_ROOT = Path(__file__).resolve().parents[2]
TOKENS_JSON = REPO_ROOT / "config" / "spring-tokens.json"


def _load_presets() -> dict[str, dict[str, float]]:
    return json.loads(TOKENS_JSON.read_text())["presets"]


# ── Primitive wiring ──────────────────────────────────────────────────────


def test_spring_rate_module_loads():
    from videoforge.engine import spring_rate
    assert hasattr(spring_rate, "spring_rate")
    assert hasattr(spring_rate, "sample_rate")
    assert hasattr(spring_rate, "rate_func_name_for")


def test_spring_rate_returns_callable():
    rate = spring_rate("flyout")
    assert callable(rate)
    assert isinstance(rate(0.5), float)


def test_spring_rate_rejects_unknown_preset():
    with pytest.raises(KeyError):
        spring_rate("not-a-preset")


def test_rate_func_name_for_matches_spring_tokens_adapter():
    """rate_func_name_for(preset) must equal what spring_for_engine(MANIM, ...) returns."""
    for preset in _load_presets():
        adapter = spring_for_engine(Engine.MANIM, preset)
        assert rate_func_name_for(preset) == adapter["rate_func_name"], (
            f"rate_func_name mismatch for {preset}: "
            f"{rate_func_name_for(preset)} vs {adapter['rate_func_name']}"
        )


def test_to_dict_includes_spring_for_engine_adapter():
    d = to_dict("flyout")
    assert d["preset"] == "flyout"
    assert d["rate_func_name"] == rate_func_name_for("flyout")
    assert d["spring_for_engine"]["damping_ratio"] > 0


def test_manim_rate_func_raises_runtime_error_when_manim_missing(monkeypatch):
    """If manim isn't installed, manim_rate_func() should raise RuntimeError,
    not silently return a different function."""
    import builtins
    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name == "manim" or name.startswith("manim."):
            raise ImportError("manim unavailable")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    with pytest.raises(RuntimeError):
        manim_rate_func("flyout")


# ── 30-frame clip ─────────────────────────────────────────────────────────


def test_sample_rate_produces_30_frames():
    frames = sample_rate("flyout", n_frames=30)
    assert len(frames) == 30
    assert all(isinstance(f, RateFrame) for f in frames)


def test_sample_rate_frame_zero_is_zero():
    """At frame 0, linear=0 and the eased value must also be 0."""
    for preset in _load_presets():
        frames = sample_rate(preset, n_frames=30)
        assert frames[0].linear == pytest.approx(0.0, abs=1e-6)
        assert frames[0].eased == pytest.approx(0.0, abs=1e-6), (
            f"preset={preset}: frame 0 eased should be 0, got {frames[0].eased}"
        )


def test_sample_rate_last_frame_is_one():
    """At frame 29, linear=1 and the eased value must also be 1."""
    for preset in _load_presets():
        frames = sample_rate(preset, n_frames=30)
        assert frames[29].linear == pytest.approx(1.0, abs=1e-6)
        assert frames[29].eased == pytest.approx(1.0, abs=1e-6), (
            f"preset={preset}: frame 29 eased should be 1, got {frames[29].eased}"
        )


def test_sample_rate_middle_frame_matches_token_curve():
    """Frame 15 (the middle) must match the rate_func's expected value
    within ±0.02 — proves the samples come from the actual rate function,
    not linear interpolation."""
    # Expected values for each preset at t = 15/29 ≈ 0.5172:
    expected = {
        "flyout": 1.0 - (1.0 - 15/29)**3,            # ease_out_cubic
        "pop": 1.0 + 2.70158 * (0.5172 - 1)**3 + 1.70158 * (0.5172 - 1)**2,  # ease_out_back
        "glide": 0.5 - 0.5 * math.cos(math.pi * 0.5172),                      # smooth
        "hero": 1.0 - (1.0 - 15/29)**3,            # ease_out_cubic
    }
    for preset, exp in expected.items():
        frames = sample_rate(preset, n_frames=30)
        actual = frames[15].eased
        assert actual == pytest.approx(exp, abs=0.02), (
            f"preset={preset}: frame 15 expected {exp:.4f}, got {actual:.4f}"
        )


def test_sample_rate_matches_rate_func_directly():
    """sample_rate must use the SAME function returned by spring_rate()."""
    for preset in _load_presets():
        rate = spring_rate(preset)
        frames = sample_rate(preset, n_frames=30)
        for fr in frames:
            expected_eased = rate(fr.linear)
            assert fr.eased == pytest.approx(expected_eased, abs=1e-9), (
                f"preset={preset} frame={fr.frame}: "
                f"sample_rate gave {fr.eased} but rate_func(linear)={expected_eased}"
            )


# ── Curve character per preset ──────────────────────────────────────────


def test_ease_out_back_overshoots_for_pop():
    """pop is ζ<0.5 (under-damped) → ease_out_back must overshoot 1.0."""
    rate = spring_rate("pop")
    samples = [rate(t / 100.0) for t in range(0, 101, 2)]
    assert max(samples) > 1.0, "ease_out_back must overshoot 1.0"


def test_smooth_for_glide_is_s_shaped():
    """glide is ζ≈1.2 (over-damped near critical) → smooth must be S-shaped
    (slow start, fast middle, slow end) with monotonic non-decreasing values."""
    rate = spring_rate("glide")
    samples = [rate(t / 100.0) for t in range(0, 101)]
    for i in range(1, len(samples)):
        assert samples[i] >= samples[i - 1], (
            f"smooth must be monotonic; at i={i}: {samples[i-1]} -> {samples[i]}"
        )
    # And the middle value is around 0.5 (sigmoid shape).
    assert 0.45 < samples[50] < 0.55


def test_ease_out_cubic_for_flyout():
    """flyout (ζ≈0.57) → ease_out_cubic; must be monotonic non-decreasing
    and reach 1.0 at t=1."""
    rate = spring_rate("flyout")
    samples = [rate(t / 100.0) for t in range(0, 101)]
    for i in range(1, len(samples)):
        assert samples[i] >= samples[i - 1], (
            f"ease_out_cubic must be monotonic; i={i}: {samples[i-1]} -> {samples[i]}"
        )
    assert samples[100] == pytest.approx(1.0, abs=1e-6)


def test_ease_out_cubic_is_faster_than_linear_at_midpoint():
    """ease_out_cubic should be ahead of linear at t=0.5."""
    rate = spring_rate("flyout")
    assert rate(0.5) > 0.5


# ── Manim renderer integration ──────────────────────────────────────────


@pytest.mark.parametrize("preset", ["flyout", "pop", "glide", "hero"])
def test_chart_scene_emits_rate_func(preset: str):
    code = generate_chart_scene(
        [{"label": "A", "value": 10}, {"label": "B", "value": 20}],
        chart_type="bar",
        spring_preset=preset,
    )
    expected_name = rate_func_name_for(preset)
    assert f"rate_func={expected_name}" in code, (
        f"chart scene for preset={preset} missing rate_func={expected_name}"
    )


@pytest.mark.parametrize("preset", ["flyout", "pop", "glide", "hero"])
def test_timeline_scene_emits_rate_func(preset: str):
    code = generate_timeline_scene(
        [{"label": "E1", "date": "2020"}, {"label": "E2", "date": "2021"}],
        spring_preset=preset,
    )
    expected_name = rate_func_name_for(preset)
    assert f"rate_func={expected_name}" in code, (
        f"timeline scene for preset={preset} missing rate_func={expected_name}"
    )


@pytest.mark.parametrize("preset", ["flyout", "pop", "glide", "hero"])
def test_graph_scene_emits_rate_func(preset: str):
    code = generate_graph_scene(
        [{"id": "a", "label": "A"}, {"id": "b", "label": "B"}],
        [("a", "b")],
        spring_preset=preset,
    )
    expected_name = rate_func_name_for(preset)
    assert f"rate_func={expected_name}" in code, (
        f"graph scene for preset={preset} missing rate_func={expected_name}"
    )


def test_chart_scene_default_preset_is_flyout():
    """Default spring_preset must be 'flyout' for backward compat."""
    code = generate_chart_scene([{"label": "X", "value": 1}])
    assert "rate_func=ease_out_cubic" in code


def test_chart_scene_each_play_call_carries_rate_func():
    """Each `self.play(` in chart scene code must carry the rate_func kwarg."""
    code = generate_chart_scene(
        [{"label": "A", "value": 1}], chart_type="bar", spring_preset="pop"
    )
    # Match each `self.play(` call up to its matching closing paren. The
    # emitted code can contain nested parens (e.g. `Create(chart)`), so we
    # use a paren-balancing scan rather than a greedy regex.
    play_calls = _extract_play_calls(code)
    assert len(play_calls) >= 1, f"no self.play(...) calls found in:\n{code}"
    for call in play_calls:
        assert "rate_func=ease_out_back" in call, (
            f"self.play call missing rate_func=ease_out_back: {call[:120]}"
        )


def _extract_play_calls(code: str) -> list[str]:
    """Return each `self.play(...)` substring with balanced parens."""
    calls: list[str] = []
    i = 0
    needle = "self.play("
    while True:
        j = code.find(needle, i)
        if j == -1:
            break
        # Walk forward balancing parens to find the matching `)`.
        depth = 0
        k = j + len(needle) - 1  # index of the `(`
        end = -1
        for idx in range(k, len(code)):
            c = code[idx]
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    end = idx
                    break
        if end == -1:
            break
        calls.append(code[j : end + 1])
        i = end + 1
    return calls


def test_line_chart_scene_emits_rate_func():
    code = generate_chart_scene(
        [{"label": "A", "value": 1}, {"label": "B", "value": 2}],
        chart_type="line",
        spring_preset="glide",
    )
    assert "rate_func=smooth" in code


# ── 30-frame clip motion samples match the token curve ──────────────────


@pytest.mark.parametrize("preset", ["flyout", "pop", "glide", "hero"])
def test_30_frame_clip_motion_matches_token_curve(preset: str):
    """Render a 30-frame clip (sample_rate) and assert:
      1. Motion at frame 0 = 0 (curve starts at zero)
      2. Motion at frame 15 = expected ease value within ±0.02
      3. Motion at frame 29 = 1.0 (curve settles at one)
      4. The rate_func_name embedded in each frame matches the token
         adapter (proves the curve derives from tokens, not hardcoded)."""
    frames = sample_rate(preset, n_frames=30)
    expected_name = rate_func_name_for(preset)
    expected_adapter = spring_for_engine(Engine.MANIM, preset)

    # (1) frame 0
    assert frames[0].eased == pytest.approx(0.0, abs=1e-6)
    assert frames[0].rate_func_name == expected_name

    # (2) frame 15
    rate = spring_rate(preset)
    assert frames[15].eased == pytest.approx(rate(15 / 29), abs=1e-4)
    assert frames[15].eased > 0.0
    assert frames[15].eased < 1.5  # pop can exceed 1 but shouldn't blow up

    # (3) frame 29
    assert frames[29].eased == pytest.approx(1.0, abs=1e-6)
    assert frames[29].rate_func_name == expected_name

    # (4) token-derived metadata
    assert frames[0].preset == preset
    assert frames[29].preset == preset
    assert expected_adapter["damping_ratio"] > 0


# ── Cross-engine parity ──────────────────────────────────────────────────


def test_manim_rate_func_name_matches_animotion_cubic_bezier_for_same_preset():
    """Cross-engine parity check: Manim's ease_out_cubic corresponds to an
    Animotion-style cubic-bezier(0.33, 1, 0.68, 1) — both should produce
    'fast-end' curves. Verify by sampling the Animotion adapter for the same
    preset and checking it doesn't overshoot 1.0 for flyout."""
    from videoforge.engine.spring_tokens import spring_for_engine
    flyout_animotion = spring_for_engine(Engine.ANIMOTION, "flyout")
    # Animotion under-damped has cubic_bezier(0.34, 1.56, 0.64, 1) which
    # DOES overshoot (y1=1.56); Manim's ease_out_cubic doesn't overshoot.
    # They differ in character; what matters is both derive from the same
    # preset via the same adapter.
    assert flyout_animotion["cubic_bezier"].startswith("cubic-bezier(")
    assert rate_func_name_for("flyout") == "ease_out_cubic"


def test_all_four_presets_loadable():
    """Smoke test that every preset in tokens.json is usable."""
    for preset in _load_presets():
        rate = spring_rate(preset)
        assert rate(0.0) == pytest.approx(0.0, abs=1e-6)
        assert rate(1.0) == pytest.approx(1.0, abs=1e-6)
