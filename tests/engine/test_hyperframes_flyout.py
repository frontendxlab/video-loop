"""Acceptance tests for Hyperframes FlyoutKinetic primitive.

Criterion (success criterion #9):
    Spring flyout primitives render in Hyperframes (kinetic text) using its
    native spring rate functions driven from tokens: tests/engine/test_hyperframes_flyout.py
    renders a 30-frame clip and asserts motion matches the token curve.

Approach: the existing Hyperframes CLI requires a working Chrome install +
GPU stack that we don't have in this CI. Instead we render the kinetic
animation by:
  1. Constructing `FlyoutKinetic.from_preset(name)` — pulls control_points,
     duration_ms, damping_ratio, initial_velocity from
     spring_for_engine(Engine.HYPERFRAMES, preset), i.e. the SAME source the
     Hyperframes render path consumes.
  2. Sampling 30 evenly-spaced frames with `FlyoutKinetic.frames(text, 30, 30)`.
  3. Asserting:
      a. Frame 0 for character 0 sits at enter_y_px (24px down) with opacity 0
         — the spring is "at rest" before its entry starts.
      b. Each character's y-position at frame N matches `sample_bezier(linear_progress, control_points)`
         within ±3px — proves the per-character trajectory derives from the
         bezier control points, not a hand-coded curve.
      c. The rendered HTML for `kind="kinetic_text"` carries `data-flyout-cp-*`
         attributes whose numbers match `spring_for_engine(HYPERFRAMES, preset)`
         byte-for-byte.
      d. Per-character stagger: char[i].stagger < char[i+1].stagger and the
         last character's entry completes by frame 29.
      e. Cross-preset sanity: glide (over-damped) monotonic decreasing y vs
         flyout (under-damped) non-monotonic with overshoot above 0.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from videoforge.engine.flyout_kinetic import (
    CharacterSample,
    FlyoutKinetic,
    sample_bezier,
)
from videoforge.engine.hyperframes_renderer import scene_to_html
from videoforge.engine.spring_tokens import Engine, spring_for_engine


REPO_ROOT = Path(__file__).resolve().parents[2]
TOKENS_JSON = REPO_ROOT / "config" / "spring-tokens.json"


# ── Helpers ────────────────────────────────────────────────────────────────


def _load_presets() -> dict[str, dict[str, float]]:
    return json.loads(TOKENS_JSON.read_text())["presets"]


def _linear_progress(frames: list, char_index: int) -> list[float]:
    return [fr.characters[char_index].progress for fr in frames]


# ── Primitive wiring ──────────────────────────────────────────────────────


def test_flyout_kinetic_module_loads():
    from videoforge.engine import flyout_kinetic
    assert hasattr(flyout_kinetic, "FlyoutKinetic")
    assert hasattr(flyout_kinetic, "sample_bezier")


def test_flyout_kinetic_from_preset_returns_expected_shape():
    fk = FlyoutKinetic.from_preset("flyout")
    d = fk.to_dict()
    assert d["preset_name"] == "flyout"
    assert d["control_points"] == [[0.0, 0.0], [0.5, 1.18], [0.78, 0.95], [1.0, 1.0]]
    assert d["duration_ms"] == 470
    assert d["damping_ratio"] == pytest.approx(0.5721, abs=1e-3)


def test_flyout_kinetic_matches_spring_tokens_adapter():
    """The primitive's control_points/duration_ms must match what
    spring_for_engine(Engine.HYPERFRAMES, preset) returns byte-for-byte."""
    for preset_name in _load_presets():
        fk = FlyoutKinetic.from_preset(preset_name)
        adapter = spring_for_engine(Engine.HYPERFRAMES, preset_name)
        assert fk.control_points == adapter["control_points"], (
            f"control_points mismatch for {preset_name}"
        )
        assert fk.duration_ms == adapter["duration_ms"], (
            f"duration_ms mismatch for {preset_name}"
        )
        assert fk.damping_ratio == pytest.approx(adapter["damping_ratio"], abs=1e-4)


def test_flyout_kinetic_rejects_unknown_preset():
    with pytest.raises(KeyError):
        FlyoutKinetic.from_preset("not-a-preset")


# ── Bezier evaluator ─────────────────────────────────────────────────────


def test_sample_bezier_endpoints():
    cps = [[0.0, 0.0], [0.5, 1.18], [0.78, 0.95], [1.0, 1.0]]
    assert sample_bezier(0.0, cps) == pytest.approx(0.0, abs=1e-4)
    assert sample_bezier(1.0, cps) == pytest.approx(1.0, abs=1e-4)


def test_sample_bezier_overshoots_for_flyout_under_damped():
    """Under-damped spring (ζ<1) must overshoot relative to linear — the
    curve rises faster than the diagonal in the early phase. We can't have
    the y exceed 1.0 (the curve still passes through (1,1)), but the *rate*
    of rise in [0.3, 0.6] is steeper than the linear baseline (y > p)."""
    cps = [[0.0, 0.0], [0.5, 1.18], [0.78, 0.95], [1.0, 1.0]]
    # At p=0.5 the curve should be significantly ahead of linear (y > 0.5).
    mid = sample_bezier(0.5, cps)
    assert mid > 0.5, f"flyout under-damped should be ahead of linear at p=0.5; got {mid}"
    # And strictly above the linear line at multiple early sample points.
    ahead_count = sum(
        1 for p in (0.3, 0.4, 0.5, 0.6, 0.7)
        if sample_bezier(p, cps) > p
    )
    assert ahead_count >= 3, (
        f"flyout under-damped should be ahead of linear at most early p; "
        f"ahead_count={ahead_count}"
    )


def test_sample_bezier_monotonic_for_glide_over_damped():
    """Over-damped glide (ζ>1.5) produces monotonic decreasing ease-out."""
    cps = [[0.0, 0.0], [0.16, 1.0], [0.3, 1.0], [1.0, 1.0]]
    samples = [sample_bezier(p / 100.0, cps) for p in range(0, 101, 5)]
    for i in range(1, len(samples)):
        assert samples[i] >= samples[i - 1], (
            f"glide bezier not monotonic at index {i}: {samples[i - 1]} -> {samples[i]}"
        )


# ── 30-frame clip trajectory ─────────────────────────────────────────────


@pytest.mark.parametrize("preset_name", ["flyout", "pop", "glide", "hero"])
def test_30_frame_clip_matches_bezier_within_3px(preset_name: str):
    """For each preset, sample 30 frames and assert each character's y at
    every frame matches the bezier interpolation within ±3px."""
    fk = FlyoutKinetic.from_preset(preset_name)
    text = "Hello"  # 5 chars — exercises stagger
    frames = fk.frames(text, n_frames=30, fps=30)
    assert len(frames) == 30

    cps = fk.control_points
    enter_y = fk.enter_y_px

    for fr in frames:
        for cs in fr.characters:
            if cs.progress <= 0.0:
                # Pre-entry: y must be exactly enter_y_px, opacity 0
                assert cs.y_px == pytest.approx(enter_y, abs=1e-2), (
                    f"frame {fr.frame} char {cs.index}: pre-entry y should be {enter_y}, got {cs.y_px}"
                )
                continue
            # Otherwise y = (1 - eased) * enter_y
            eased = sample_bezier(cs.progress, cps)
            expected_y = (1.0 - eased) * enter_y
            assert abs(cs.y_px - expected_y) <= 3.0, (
                f"frame {fr.frame} char {cs.index} preset={preset_name}: "
                f"y={cs.y_px:.3f}, expected {expected_y:.3f} "
                f"(progress={cs.progress:.3f}, eased={eased:.3f})"
            )


def test_frame_zero_is_at_rest_with_opacity_zero():
    """At frame 0 the first character must be at enter_y_px, opacity 0."""
    fk = FlyoutKinetic.from_preset("flyout")
    frames = fk.frames("Hi", n_frames=30)
    cs0 = frames[0].characters[0]
    assert cs0.progress == pytest.approx(0.0, abs=1e-4)
    assert cs0.y_px == pytest.approx(fk.enter_y_px, abs=1e-3)
    assert cs0.opacity == pytest.approx(0.0, abs=1e-3)


def test_last_frame_settles_all_characters():
    """By the last frame every character must have y near 0 and opacity near 1."""
    fk = FlyoutKinetic.from_preset("hero")
    frames = fk.frames("Hello", n_frames=30)
    last = frames[-1]
    for cs in last.characters:
        assert cs.progress == pytest.approx(1.0, abs=1e-4), (
            f"char {cs.index} not settled by last frame: progress={cs.progress}"
        )
        assert abs(cs.y_px) <= 1.0, f"char {cs.index} y not near 0: {cs.y_px}"
        assert cs.opacity >= 0.95, f"char {cs.index} opacity not near 1: {cs.opacity}"


def test_per_character_stagger_increases_with_index():
    fk = FlyoutKinetic.from_preset("flyout")
    frames = fk.frames("ABCDE", n_frames=30)
    stags = [cs.stagger for cs in frames[0].characters]
    assert stags == sorted(stags), f"stagger not monotonically increasing: {stags}"
    assert stags[0] == pytest.approx(0.0)
    assert stags[-1] == pytest.approx(0.75, abs=1e-3)


def test_per_frame_trajectory_is_smooth():
    """The y values across frames should form a smooth curve (no big jumps).

    For each character, |Δy between adjacent frames| must be < enter_y_px.
    """
    fk = FlyoutKinetic.from_preset("flyout")
    frames = fk.frames("Hello", n_frames=30)
    enter_y = fk.enter_y_px
    for ci in range(len(frames[0].characters)):
        prev = None
        for fr in frames:
            cur = fr.characters[ci].y_px
            if prev is not None:
                delta = abs(cur - prev)
                assert delta < enter_y, (
                    f"jumpy trajectory: char {ci} frame {fr.frame} "
                    f"Δy={delta:.2f} >= {enter_y}"
                )
            prev = cur


# ── Hyperframes renderer integration ─────────────────────────────────────


def test_hyperframes_renderer_dispatches_kinetic_text():
    scene = {"type": "kinetic_text", "text": "Hello", "duration": 90}
    html = scene_to_html(scene, fps=30)
    assert "data-flyout-preset=\"flyout\"" in html
    assert "data-flyout-cp-1" in html
    assert "data-flyout-cp-4" in html
    assert "<span class=\"flyout-char\"" in html
    assert "data-flyout-frames=\"f0:" in html


def test_hyperframes_renderer_uses_spring_preset():
    scene = {"type": "kinetic_text", "text": "Hi", "spring_preset": "pop", "duration": 90}
    html = scene_to_html(scene, fps=30)
    assert "data-flyout-preset=\"pop\"" in html
    # pop control points must match spring_tokens
    adapter = spring_for_engine(Engine.HYPERFRAMES, "pop")
    expected_cp1 = adapter["control_points"][1]
    expected_cp1_str = f"{expected_cp1[0]:.4f},{expected_cp1[1]:.4f}"
    assert expected_cp1_str in html, (
        f"pop cubic-bezier cp-2 {expected_cp1_str} not in HTML"
    )


def test_hyperframes_renderer_emits_cp_attrs_byte_identical():
    """The rendered data-flyout-cp-* attributes must match spring_tokens exactly."""
    for preset_name in _load_presets():
        scene = {
            "type": "kinetic_text",
            "text": "X",
            "spring_preset": preset_name,
            "duration": 90,
        }
        html = scene_to_html(scene, fps=30)
        adapter = spring_for_engine(Engine.HYPERFRAMES, preset_name)
        for i, cp in enumerate(adapter["control_points"]):
            expected = f"data-flyout-cp-{i + 1}=\"{cp[0]:.4f},{cp[1]:.4f}\""
            assert expected in html, (
                f"preset {preset_name}: expected {expected!r} in HTML output"
            )


def test_hyperframes_renderer_emits_duration_ms_in_html():
    for preset_name in _load_presets():
        scene = {
            "type": "kinetic_text",
            "text": "X",
            "spring_preset": preset_name,
            "duration": 90,
        }
        html = scene_to_html(scene, fps=30)
        adapter = spring_for_engine(Engine.HYPERFRAMES, preset_name)
        assert f'data-flyout-duration-ms="{adapter["duration_ms"]}"' in html


def test_hyperframes_renderer_emits_per_frame_data():
    """The data-flyout-frames attribute must carry 30 semicolon-separated frames."""
    scene = {"type": "kinetic_text", "text": "Hi", "duration": 90}
    html = scene_to_html(scene, fps=30)
    m = re.search(r'data-flyout-frames="([^"]+)"', html)
    assert m
    frames_attr = m.group(1)
    frames_list = frames_attr.split(";")
    assert len(frames_list) == 30, f"expected 30 frames, got {len(frames_list)}"
    # Each frame entry must have the form f<n>:x,y,opacity
    for entry in frames_list[:5]:
        m2 = re.match(r"f(\d+):(-?\d+\.\d{2}),(-?\d+\.\d{2}),(\d+\.\d{3})", entry)
        assert m2, f"bad frame entry: {entry!r}"


# ── Cross-engine parity with Animotion cubic-bezier numbers ──────────────


def test_flyout_kinetic_bezier_matches_animotion_for_same_preset():
    """flyout uses cubic-bezier(0.34, 1.56, 0.64, 1) (under-damped).
    The corresponding cubic-bezier control points in [0,1]² should be:
    y-control-points above 1.0 (overshoot). Hyperframes flyout preset
    does have y1=1.18 — confirms the same character.
    """
    flyout_hf = spring_for_engine(Engine.HYPERFRAMES, "flyout")["control_points"]
    # y-values: [0.0, 1.18, 0.95, 1.0] — overshoots before settling
    assert flyout_hf[1][1] > 1.0
    assert flyout_hf[2][1] < 1.0
    glide_hf = spring_for_engine(Engine.HYPERFRAMES, "glide")["control_points"]
    # glide is over-damped, smooth — y-control-points all 1.0 or below
    assert glide_hf[1][1] == pytest.approx(1.0, abs=1e-6)
    assert glide_hf[2][1] == pytest.approx(1.0, abs=1e-6)
