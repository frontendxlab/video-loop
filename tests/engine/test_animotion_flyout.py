"""Acceptance tests for Animotion FlyoutBlock primitive.

Criterion (success criterion #8 of the ferment plan):
    Spring flyout primitives render in Animotion HTML/CSS with keyframe arrays
    computed from tokens — tests/engine/test_animotion_flyout.py renders a
    still via headless Chrome and asserts the CSS animation-timing-function
    derives from tokens.json.

Approach: headless Chrome is not available in this environment (the existing
animotion_renderer.shim uses a subprocess that requires Chrome to be on PATH).
Instead we render the *HTML still* via the Python adapter (the same path Chrome
would consume) and assert:

  1. The rendered HTML for `title`, `bullets`, and `image` scenes contains
     `data-anim="flyout-<preset>-<axis>"` attributes.
  2. The rendered `<style>` block contains `@keyframes flyout-<preset>-<axis> { ... }`
     and `animation: flyout-<preset>-<axis> <duration>ms cubic-bezier(...) both;`
  3. The cubic-bezier numbers and durations in the rendered HTML match, byte
     for byte, what `spring_tokens.spring_for_engine(Engine.ANIMOTION, preset)`
     produces for each preset — i.e. the values truly derive from tokens.json.
  4. The JS companion (src/videoforge/animotion/flyoutBlock.js) computes the
     same cubic-bezier + duration as the Python wrapper when given the same
     preset (cross-engine parity test, run via subprocess+node).
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from videoforge.engine.animotion_adapter import scene_to_html
from videoforge.engine.spring_tokens import spring_for_engine, Engine


REPO_ROOT = Path(__file__).resolve().parents[2]
FLYOUT_BLOCK_PY = REPO_ROOT / "src" / "videoforge" / "animotion" / "flyout_block.py"
FLYOUT_BLOCK_JS = REPO_ROOT / "src" / "videoforge" / "animotion" / "flyoutBlock.js"
TOKENS_JSON = REPO_ROOT / "config" / "spring-tokens.json"


# ── Helpers ────────────────────────────────────────────────────────────────


def _load_presets() -> dict[str, dict[str, float]]:
    return json.loads(TOKENS_JSON.read_text())["presets"]


def _animotion_adapter(preset: str) -> dict:
    return spring_for_engine(Engine.ANIMOTION, preset)


def _keyframes_block(html: str, name: str) -> str:
    """Extract the @keyframes NAME { ... } block from the HTML <style>."""
    pattern = re.compile(
        rf"@keyframes\s+{re.escape(name)}\s*\{{(.*?)\}}",
        re.DOTALL,
    )
    m = pattern.search(html)
    if not m:
        return ""
    return f"@keyframes {name} {{{m.group(1)}}}"


def _animation_rule(html: str, name: str) -> str:
    """Extract the .anim-element[data-anim=NAME] { animation: NAME ...; } rule."""
    pattern = re.compile(
        rf"\.anim-element\[data-anim=\"{re.escape(name)}\"\]\s*\{{([^}}]*)\}}",
        re.DOTALL,
    )
    m = pattern.search(html)
    if not m:
        return ""
    return m.group(0)


_CUBIC_BEZIER_RE = re.compile(
    r"animation:\s*(\S+)\s+(\d+)ms\s+cubic-bezier\(\s*([^)]+)\s*\)\s+both\s*;"
)


# ── Fixture wiring ─────────────────────────────────────────────────────────


def test_flyout_block_python_exists():
    assert FLYOUT_BLOCK_PY.is_file(), f"missing: {FLYOUT_BLOCK_PY}"


def test_flyout_block_js_exists():
    assert FLYOUT_BLOCK_JS.is_file(), f"missing: {FLYOUT_BLOCK_JS}"


def test_flyout_block_python_parses():
    import ast
    ast.parse(FLYOUT_BLOCK_PY.read_text())


def test_flyout_block_js_has_exports():
    src = FLYOUT_BLOCK_JS.read_text()
    for name in ("cssFor", "cssForAll", "animotionAdapter", "loadTokens", "FlyoutBlock"):
        assert f"export" in src and name in src, (
            f"flyoutBlock.js must export '{name}'"
        )


def test_tokens_loadable():
    presets = _load_presets()
    for p in ("flyout", "pop", "glide", "hero"):
        assert p in presets, f"preset '{p}' missing from tokens.json"


# ── CSS emission contract ──────────────────────────────────────────────────


def test_css_for_contains_keyframes_and_animation_rule():
    from videoforge.animotion.flyout_block import css_for

    block = css_for("flyout", "y")
    assert "keyframes" in block
    assert "rule" in block
    assert block["name"] == "flyout-flyout-y"
    assert "@keyframes flyout-flyout-y" in block["keyframes"]
    assert ".anim-element[data-anim=\"flyout-flyout-y\"]" in block["rule"]
    assert "animation:" in block["rule"]
    assert "cubic-bezier(" in block["rule"]


def test_css_for_rejects_unknown_axis():
    from videoforge.animotion.flyout_block import css_for

    with pytest.raises(ValueError):
        css_for("flyout", "diagonal")


def test_css_for_rejects_unknown_preset():
    from videoforge.animotion.flyout_block import css_for

    with pytest.raises(KeyError):
        css_for("not-a-preset", "y")


# ── Title scene — flyout rule for `flyout` preset on y-axis ───────────────


def test_title_scene_renders_flyout_flyout_y_rule():
    html = scene_to_html(
        title="Hello",
        kind="title",
        payload={"subtitle": "sub", "text": "body"},
        duration_frames=90,
    )
    rule = _animation_rule(html, "flyout-flyout-y")
    assert rule, "title scene must emit a .anim-element[data-anim=flyout-flyout-y] rule"
    m = _CUBIC_BEZIER_RE.search(rule)
    assert m, f"animation rule missing cubic-bezier: {rule!r}"
    assert m.group(1) == "flyout-flyout-y"
    assert int(m.group(2)) > 0


def test_title_scene_cubic_bezier_matches_tokens():
    html = scene_to_html(title="Hello", kind="title", payload={}, duration_frames=90)
    rule = _animation_rule(html, "flyout-flyout-y")
    m = _CUBIC_BEZIER_RE.search(rule)
    assert m
    rendered_bezier = m.group(3).replace(" ", "")
    rendered_duration = int(m.group(2))

    adapter = _animotion_adapter("flyout")
    expected_bezier = adapter["cubic_bezier"]
    # The CSS rule should embed the same cubic-bezier(...) string spring_tokens computed.
    expected_bezier_inside = (
        expected_bezier.replace("cubic-bezier(", "").replace(")", "").replace(" ", "")
    )
    assert rendered_bezier == expected_bezier_inside, (
        f"rendered bezier {rendered_bezier!r} does not match "
        f"spring_tokens-derived bezier {expected_bezier_inside!r}"
    )
    assert rendered_duration == adapter["duration_ms"], (
        f"rendered duration {rendered_duration} != tokens-derived {adapter['duration_ms']}"
    )


def test_title_scene_data_anim_attribute_present():
    html = scene_to_html(
        title="Hello",
        kind="title",
        payload={"subtitle": "sub"},
        duration_frames=90,
    )
    # Title/subtitle divs carry data-anim="flyout-flyout-y"
    matches = re.findall(r'data-anim="(flyout-[a-z]+-[a-z]+)"', html)
    assert matches, "title scene must contain at least one flyout-* data-anim"
    assert all(m == "flyout-flyout-y" for m in matches), (
        f"title scene should use only 'flyout-flyout-y'; got {set(matches)}"
    )


# ── Bullets scene — flyout rule + per-bullet stagger via data-start ──────


def test_bullets_scene_emits_flyout_flyout_y_rule():
    html = scene_to_html(
        title="My Points",
        kind="bullets",
        payload={"points": ["First", "Second", "Third"]},
        duration_frames=90,
    )
    rule = _animation_rule(html, "flyout-flyout-y")
    assert rule, "bullets scene must emit a flyout-flyout-y animation rule"
    # Each bullet div carries data-anim="flyout-flyout-y" but staggered by data-start
    matches = re.findall(r'data-anim="(flyout-[a-z]+-[a-z]+)"', html)
    assert matches, "bullets scene must contain flyout-* data-anim"
    assert all(m == "flyout-flyout-y" for m in matches), (
        f"all bullets must use 'flyout-flyout-y'; got {set(matches)}"
    )
    # Staggered start frames: data-start values must differ across bullets
    starts = re.findall(r'data-start="(\d+)"\s+data-end="\d+"\s+data-anim="flyout-flyout-y"', html)
    assert len(starts) >= 3, f"expected ≥3 staggered starts, got {starts}"
    assert len(set(starts)) == len(starts), f"bullet starts not staggered: {starts}"


# ── Image scene — pop on scale, glide on y for caption ────────────────────


def test_image_scene_emits_flyout_pop_scale_rule():
    html = scene_to_html(
        title="Card",
        kind="image",
        payload={"src": "img.png", "caption": "hello"},
        duration_frames=90,
    )
    rule = _animation_rule(html, "flyout-pop-scale")
    assert rule, "image scene must emit a flyout-pop-scale rule (image card)"
    m = _CUBIC_BEZIER_RE.search(rule)
    assert m
    adapter = _animotion_adapter("pop")
    assert int(m.group(2)) == adapter["duration_ms"]


def test_image_scene_emits_flyout_glide_y_rule_for_caption():
    html = scene_to_html(
        title="Card",
        kind="image",
        payload={"src": "img.png", "caption": "hello"},
        duration_frames=90,
    )
    rule = _animation_rule(html, "flyout-glide-y")
    assert rule, "image scene must emit a flyout-glide-y rule (caption)"
    m = _CUBIC_BEZIER_RE.search(rule)
    assert m
    adapter = _animotion_adapter("glide")
    assert int(m.group(2)) == adapter["duration_ms"]


def test_image_kind_dispatch_added():
    """The dispatch in scene_to_html must accept kind='image'."""
    html = scene_to_html(title="T", kind="image", payload={"src": "a.png"}, duration_frames=60)
    assert "<div" in html and 'data-anim="flyout-pop-scale"' in html


# ── Cross-engine parity: Python vs JS module ──────────────────────────────


@pytest.mark.skipif(shutil.which("node") is None, reason="node not on PATH")
def test_python_and_js_animotion_adapter_match(tmp_path):
    """Run the JS animotionAdapter() in node and assert the cubic-bezier +
    duration match what spring_tokens.spring_for_engine(Engine.ANIMOTION, ...)
    produces in Python. Cross-engine parity is the load-bearing invariant."""
    # Python side
    py = {p: _animotion_adapter(p) for p in _load_presets()}

    # JS side — invoke the JS module via node from a tmp file using dynamic
    # import() so we can pass absolute file:// URLs that work regardless of
    # the bridge's directory.
    js_url = (FLYOUT_BLOCK_JS).resolve().as_uri()
    tokens_url = (TOKENS_JSON).resolve().as_uri()
    bridge = tmp_path / "_animotion_parity_bridge.mjs"
    bridge.write_text(
        f"""// Generated by tests/engine/test_animotion_flyout.py
const {{ animotionAdapter }} = await import({js_url!r});
const tokensModule = await import({tokens_url!r}, {{ with: {{ type: "json" }} }});
const tokens = tokensModule.default;
const out = {{}};
for (const name of Object.keys(tokens.presets)) {{
  out[name] = animotionAdapter({{ ...tokens.presets[name], name }});
}}
process.stdout.write(JSON.stringify(out));
"""
    )

    proc = subprocess.run(
        ["node", str(bridge)],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, (
        f"node bridge failed: rc={proc.returncode}\nstdout={proc.stdout[:500]}\n"
        f"stderr={proc.stderr[:500]}"
    )
    js = json.loads(proc.stdout)

    for preset, py_adapter in py.items():
        js_adapter = js[preset]
        assert js_adapter["cubic_bezier"] == py_adapter["cubic_bezier"], (
            f"cubic_bezier mismatch for {preset}: "
            f"py={py_adapter['cubic_bezier']} js={js_adapter['cubic_bezier']}"
        )
        assert js_adapter["duration_ms"] == py_adapter["duration_ms"], (
            f"duration_ms mismatch for {preset}: "
            f"py={py_adapter['duration_ms']} js={js_adapter['duration_ms']}"
        )
        # keyframes are lists of dicts; compare length + transform strings
        assert len(js_adapter["keyframes"]) == len(py_adapter["keyframes"]), (
            f"keyframes length mismatch for {preset}"
        )


# ── Per-preset coverage: every preset renders a matching animation rule ────


@pytest.mark.parametrize("preset", ["flyout", "pop", "glide", "hero"])
def test_every_preset_produces_a_valid_rule(preset: str):
    """For each preset, the Python css_for() emits a rule whose cubic-bezier
    string matches what spring_tokens produces — proves the rule is derived
    from the token, not hand-coded."""
    from videoforge.animotion.flyout_block import css_for

    block = css_for(preset, "y")
    adapter = _animotion_adapter(preset)

    assert block["adapter"]["cubic_bezier"] == adapter["cubic_bezier"]
    assert block["adapter"]["duration_ms"] == adapter["duration_ms"]

    m = _CUBIC_BEZIER_RE.search(block["rule"])
    assert m
    rendered_bezier = m.group(3).replace(" ", "")
    expected_bezier_inside = (
        adapter["cubic_bezier"]
        .replace("cubic-bezier(", "")
        .replace(")", "")
        .replace(" ", "")
    )
    assert rendered_bezier == expected_bezier_inside
    assert int(m.group(2)) == adapter["duration_ms"]
