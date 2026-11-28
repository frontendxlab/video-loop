"""Manim spring_rate helper — derive a manim.rate_functions callable from tokens.

Manim has no native spring physics, so we map the spring's character to one of
its built-in `manim.rate_functions` (ease_out_back, ease_out_cubic, smooth,
ease_out_quart) based on the spring's damping ratio ζ. The mapping is the same
deterministic one used by `spring_for_engine(Engine.MANIM, preset)` so a single
preset drives both the manim adapter and the runtime rate function.

Mapping (from `spring_tokens._to_manim`):
    ζ < 0.5  (under-damped, bouncy)  -> ease_out_back
    0.5..1  (light overshoot)         -> ease_out_cubic
    ≈1      (critical)                -> smooth
    >1      (over-damped, slow)       -> ease_out_quart

Usage:
    from videoforge.engine.spring_rate import spring_rate
    rate = spring_rate("flyout")      # -> callable(t) -> eased_t
    self.play(animation, rate_func=rate, run_time=0.7)
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Callable, Union

from videoforge.engine.spring_tokens import Engine, spring_for_engine


# ── Pure-Python rate functions mirroring manim.rate_functions ────────────
# We implement small variants here so the helper is testable WITHOUT a
# manim install. The same shapes are exposed via `manim_rate_func()` for
# use inside manim scenes (which import manim at scene runtime).

RateFunc = Callable[[float], float]


def _ease_out_back(t: float) -> float:
    """Standard ease_out_back — overshoots 1.0 then settles back."""
    c1 = 1.70158
    c3 = c1 + 1.0
    u = t - 1.0
    return 1.0 + c3 * (u**3) + c1 * (u**2)


def _ease_out_cubic(t: float) -> float:
    u = 1.0 - t
    return 1.0 - (u**3)


def _smooth(t: float) -> float:
    """manim.rate_functions.smooth — sigmoid."""
    return 0.5 - 0.5 * math.cos(math.pi * max(0.0, min(1.0, t)))


def _ease_out_quart(t: float) -> float:
    u = 1.0 - t
    return 1.0 - (u**4)


_RATE_FUNCS: dict[str, RateFunc] = {
    "ease_out_back": _ease_out_back,
    "ease_out_cubic": _ease_out_cubic,
    "smooth": _smooth,
    "ease_out_quart": _ease_out_quart,
}


def rate_func_name_for(preset: Union[str, dict[str, Any]]) -> str:
    """Return the manim rate_func name that the given preset maps to."""
    return str(spring_for_engine(Engine.MANIM, preset)["rate_func_name"])


def spring_rate(preset: Union[str, dict[str, Any]]) -> RateFunc:
    """Return a callable `t -> eased_t` for the given spring preset.

    The callable has the same signature as `manim.rate_functions.rate_func`.
    Use as `self.play(anim, rate_func=spring_rate("flyout"), run_time=0.7)`.
    """
    name = rate_func_name_for(preset)
    func = _RATE_FUNCS.get(name)
    if func is None:
        # Defensive: should never happen — spring_tokens._to_manim only emits
        # the four names above.
        raise ValueError(f"Unknown rate_func_name {name!r} for preset {preset!r}")
    return func


def manim_rate_func(preset: Union[str, dict[str, Any]]):
    """Return the actual manim.rate_functions function for the given preset.

    Import is deferred to the call site so this module loads without manim.
    """
    name = rate_func_name_for(preset)
    try:
        import manim.rate_functions as rf  # type: ignore[import-not-found]
    except ImportError as e:  # pragma: no cover — manim unavailable in CI
        raise RuntimeError(
            "manim is not installed; use spring_rate() (pure-Python) "
            "instead of manim_rate_func()"
        ) from e
    func = getattr(rf, name, None)
    if func is None:
        raise ValueError(f"manim.rate_functions has no attribute {name!r}")
    return func


# ── Frame sampling for tests / E2E ──────────────────────────────────────


@dataclass(frozen=True)
class RateFrame:
    """One frame's worth of rate-function evaluation."""

    frame: int
    time_sec: float
    linear: float       # t in [0, 1]
    eased: float        # rate_func(t)
    preset: str
    rate_func_name: str


def sample_rate(preset: Union[str, dict[str, Any]], n_frames: int = 30, fps: int = 30) -> list[RateFrame]:
    """Sample the rate function into `n_frames` evenly-spaced frames.

    Returns one `RateFrame` per integer frame from 0..n_frames-1, where
    `linear = frame / (n_frames - 1)` and `eased = rate_func(linear)`.
    """
    rate = spring_rate(preset)
    name = rate_func_name_for(preset)
    preset_label = preset if isinstance(preset, str) else str(preset.get("name", "custom"))
    samples: list[RateFrame] = []
    n = max(n_frames, 2)
    for f in range(n_frames):
        t = f / (n - 1)
        t_clamped = max(0.0, min(1.0, t))
        samples.append(
            RateFrame(
                frame=f,
                time_sec=round(f / fps, 4),
                linear=t_clamped,
                eased=rate(t_clamped),
                preset=preset_label,
                rate_func_name=name,
            )
        )
    return samples


def to_dict(preset: Union[str, dict[str, Any]]) -> dict[str, Any]:
    """Return a serializable dict describing the spring rate for the preset."""
    name = rate_func_name_for(preset)
    return {
        "preset": preset if isinstance(preset, str) else str(preset.get("name", "custom")),
        "rate_func_name": name,
        "spring_for_engine": spring_for_engine(Engine.MANIM, preset),
    }
