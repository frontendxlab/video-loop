"""FlyoutBlock — Animotion-side spring flyout primitive (Python wrapper).

Mirrors src/videoforge/animotion/flyoutBlock.js. Both paths must compute the
same cubic-bezier + keyframes + duration from the same spring preset — that
parity is asserted by tests/engine/test_animotion_flyout.py.

Production render path:
  - scene_to_html() calls flyout_block.css_for(preset, axis) to compute the
    CSS strings injected into the <style> block.
  - It uses spring_tokens.spring_for_engine(Engine.ANIMOTION, preset) which
    is the same algorithm, just run in Python.
"""

from __future__ import annotations

from typing import Iterable

from videoforge.engine.spring_tokens import spring_for_engine, Engine


_AXIS_TRANSFORM = {
    "x": "translateX",
    "y": "translateY",
    "scale": "scale",
    "opacity": "none",
}


def adapter_for(preset: str) -> dict:
    """Return the Animotion adapter dict for a preset name."""
    return spring_for_engine(Engine.ANIMOTION, preset)


def _build_keyframes(name: str, keyframes: list[dict], axis: str) -> str:
    """Build a CSS @keyframes block matching the axis."""
    lines = [f"@keyframes {name} {{"]
    for k in keyframes:
        pct = f"{int(k['percent'])}%"
        if axis == "opacity":
            lines.append(f"  {pct} {{ opacity: {k['opacity']}; transform: none; }}")
        else:
            ax = _AXIS_TRANSFORM.get(axis, "translateY")
            # parse transform like "translateY(-6.0px)" → extract the numeric
            transform_str = k["transform"]
            if axis == "scale":
                # transform is "scale(0.96)"; use it directly
                value = transform_str
            else:
                # extract numeric inside translateX/Y(...)
                # supports negative numbers, decimals, units
                import re as _re
                m = _re.search(r"-?\d+\.?\d*", transform_str)
                value = f"0" if not m else f"{m.group(0)}px"
            lines.append(
                f"  {pct} {{ opacity: {k['opacity']}; transform: {ax}({value}); }}"
            )
    lines.append("}")
    return "\n".join(lines)


def css_for(preset: str, axis: str = "y") -> dict:
    """Return CSS for one preset + axis.

    Returns:
        {"keyframes": str, "rule": str, "adapter": dict, "name": str}
    """
    if axis not in _AXIS_TRANSFORM:
        raise ValueError(
            f"Unknown axis '{axis}'. Available: {sorted(_AXIS_TRANSFORM)}"
        )
    adapter = adapter_for(preset)
    anim_name = f"flyout-{preset}-{axis}"
    keyframes = _build_keyframes(anim_name, adapter["keyframes"], axis)
    rule = (
        f".anim-element[data-anim=\"{anim_name}\"] {{\n"
        f"  animation: {anim_name} {adapter['duration_ms']}ms "
        f"{adapter['cubic_bezier']} both;\n"
        f"}}\n"
    )
    return {
        "keyframes": keyframes,
        "rule": rule,
        "adapter": adapter,
        "name": anim_name,
    }


def css_for_all(specs: Iterable[tuple[str, str]]) -> str:
    """Emit combined CSS for many (preset, axis) pairs as one string."""
    blocks: list[str] = []
    for preset, axis in specs:
        block = css_for(preset, axis)
        blocks.append(block["keyframes"])
        blocks.append(block["rule"])
    return "\n\n".join(blocks)


def data_anim(preset: str, axis: str = "y") -> str:
    """Return the data-anim value Animotion elements should use to opt in."""
    if axis not in _AXIS_TRANSFORM:
        raise ValueError(
            f"Unknown axis '{axis}'. Available: {sorted(_AXIS_TRANSFORM)}"
        )
    return f"flyout-{preset}-{axis}"
