"""Unified spring-physics token loader + per-engine adapter.

Single source of truth for motion curves across all four engines.
Reads config/spring-tokens.json (validated against config/spring_tokens_schema.json)
and exposes:

  - load_preset(name)               -> dict  # raw preset tokens
  - list_presets()                  -> list[str]
  - spring_for_engine(engine, preset) -> dict  # engine-native config
  - validate_tokens_file()          -> None  # raises if the JSON fails the schema

The four engines consume the tokens as:
  - remotion     -> {"mass","damping","stiffness","initialVelocity"} (remotion.spring())
  - manim        -> {"mass","damping","stiffness","initialVelocity","rate_func_name"}
                    rate_func_name is a deterministic mapping to a manim.rate_functions
                    name (ease_out_cubic / ease_out_back / smooth / ease_out_quart)
  - animotion    -> {"cubic_bezier","keyframes","duration_ms"}
                    CSS animation-timing-function approximated from the spring's
                    damping ratio (ζ = damping / 2·sqrt(mass·stiffness))
  - hyperframes  -> {"control_points","duration_ms"}
                    cubic-bezier control points for kinetic-text flyout paths

All four derivations are pure functions of the preset tokens — deterministic and
byte-identical for identical inputs.
"""

from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path
from typing import Any, Union

from videoforge.engine.ir import Engine

# ── Paths ─────────────────────────────────────────────────────────────────

_REPO_ROOT = Path(__file__).resolve().parents[3]
_TOKENS_PATH = _REPO_ROOT / "config" / "spring-tokens.json"
_SCHEMA_PATH = _REPO_ROOT / "config" / "spring_tokens_schema.json"

# ── Public API ────────────────────────────────────────────────────────────


def tokens_path() -> Path:
    """Absolute path to config/spring-tokens.json (overridable for tests)."""
    return _TOKENS_PATH


def schema_path() -> Path:
    """Absolute path to config/spring_tokens_schema.json (overridable for tests)."""
    return _SCHEMA_PATH


def validate_tokens_file(path: Path | None = None) -> None:
    """Validate the tokens file against the JSON-Schema. Raises on shape error."""
    p = path or _TOKENS_PATH
    schema_p = _SCHEMA_PATH
    try:
        import jsonschema  # type: ignore
    except ImportError as e:  # pragma: no cover
        raise RuntimeError(
            "jsonschema package is required to validate spring tokens. "
            "Install with: pip install jsonschema"
        ) from e
    data = json.loads(p.read_text())
    schema = json.loads(schema_p.read_text())
    jsonschema.validate(data, schema)


@lru_cache(maxsize=1)
def _load_all() -> dict[str, dict[str, Any]]:
    """Read & validate the tokens file once. Return {preset_name: preset_dict}."""
    # Validate first so we surface schema errors before consumers see bad data.
    validate_tokens_file()
    data = json.loads(_TOKENS_PATH.read_text())
    presets: dict[str, dict[str, Any]] = data["presets"]
    return presets


def list_presets() -> list[str]:
    """Names of every preset defined in spring-tokens.json."""
    return list(_load_all().keys())


def load_preset(name: str) -> dict[str, Any]:
    """Return a single preset by name. Raises KeyError if not found.

    Returns a deep-copied dict so callers cannot mutate the cached copy.
    """
    presets = _load_all()
    if name not in presets:
        raise KeyError(
            f"Unknown spring preset '{name}'. Available: {sorted(presets.keys())}"
        )
    return json.loads(json.dumps(presets[name]))  # deepcopy


def load_all_presets() -> dict[str, dict[str, Any]]:
    """Return a deep copy of every preset (name -> preset_dict)."""
    return json.loads(json.dumps(_load_all()))


# ── Per-engine adapters ───────────────────────────────────────────────────


def _preset_dict(preset: Union[str, dict[str, Any]]) -> dict[str, Any]:
    """Resolve a preset argument to its raw dict."""
    if isinstance(preset, str):
        return load_preset(preset)
    if isinstance(preset, dict):
        return preset
    raise TypeError(f"preset must be str or dict, got {type(preset).__name__}")


def _to_remotion(p: dict[str, Any]) -> dict[str, Any]:
    """Remotion consumes @remotion/spring config directly."""
    return {
        "mass": float(p["mass"]),
        "damping": float(p["damping"]),
        "stiffness": float(p["stiffness"]),
        "initialVelocity": float(p["initialVelocity"]),
        "overshootClamping": False,
    }


def _to_manim(p: dict[str, Any]) -> dict[str, Any]:
    """Manim has no native spring physics — map the spring's character to a rate function.

    Mapping is purely deterministic (no LLM, no time-based entropy):
      ζ < 0.5  (under-damped, bouncy)  -> ease_out_back
      0.5..1  (light overshoot)         -> ease_out_cubic
      ≈1      (critical)                -> smooth
      >1      (over-damped, slow)       -> ease_out_quart

    Where ζ = damping / (2 * sqrt(mass * stiffness))
    """
    mass = float(p["mass"])
    damping = float(p["damping"])
    stiffness = float(p["stiffness"])
    v0 = float(p["initialVelocity"])
    omega = math.sqrt(max(mass * stiffness, 1e-9))
    zeta = damping / (2.0 * omega) if omega > 0 else 1.0

    if zeta < 0.5:
        rate_func_name = "ease_out_back"
    elif zeta < 1.0:
        rate_func_name = "ease_out_cubic"
    elif zeta < 1.5:
        rate_func_name = "smooth"
    else:
        rate_func_name = "ease_out_quart"

    return {
        "mass": mass,
        "damping": damping,
        "stiffness": stiffness,
        "initialVelocity": v0,
        "damping_ratio": round(zeta, 4),
        "rate_func_name": rate_func_name,
    }


def _to_animotion(p: dict[str, Any]) -> dict[str, Any]:
    """Animotion renders CSS animations. Approximate the spring with a cubic-bezier.

    Duration is approximated from the natural period: T = 2π·sqrt(mass/stiffness).
    """
    mass = float(p["mass"])
    damping = float(p["damping"])
    stiffness = float(p["stiffness"])
    v0 = float(p["initialVelocity"])
    omega = math.sqrt(max(mass * stiffness, 1e-9))
    zeta = damping / (2.0 * omega) if omega > 0 else 1.0

    # Under-damped (ζ<1) -> overshoot approximation: cubic-bezier(0.34, 1.56, 0.64, 1)
    # Near-critical or over-damped -> ease-out-expo: cubic-bezier(0.16, 1, 0.3, 1)
    if zeta < 1.0:
        cubic_bezier = "cubic-bezier(0.34, 1.56, 0.64, 1)"
        peak = 1.0 + max(0.0, (1.0 - zeta) * 0.4)
        keyframes = [
            {"percent": 0, "opacity": 0, "transform": "translateY(24px)"},
            {"percent": 60, "opacity": 1, "transform": f"translateY(-{peak * 6:.1f}px)"},
            {"percent": 100, "opacity": 1, "transform": "translateY(0)"},
        ]
    else:
        cubic_bezier = "cubic-bezier(0.16, 1, 0.3, 1)"
        keyframes = [
            {"percent": 0, "opacity": 0, "transform": "translateY(24px)"},
            {"percent": 100, "opacity": 1, "transform": "translateY(0)"},
        ]

    # Half-oscillation time scaled to ms, clamped for usable UI feel.
    period_ms = (2.0 * math.pi / omega) * 1000.0 * (1.0 + zeta)
    duration_ms = int(max(120.0, min(1500.0, period_ms / 2.0)))

    return {
        "cubic_bezier": cubic_bezier,
        "keyframes": keyframes,
        "duration_ms": duration_ms,
        "initial_velocity": v0,
    }


def _to_hyperframes(p: dict[str, Any]) -> dict[str, Any]:
    """Hyperframes animates kinetic text along cubic-bezier paths.

    Control points are in [0,1]² space: t→progress, y→eased position.
    """
    mass = float(p["mass"])
    damping = float(p["damping"])
    stiffness = float(p["stiffness"])
    v0 = float(p["initialVelocity"])
    omega = math.sqrt(max(mass * stiffness, 1e-9))
    zeta = damping / (2.0 * omega) if omega > 0 else 1.0

    # Cubic-bezier control points: (x1, y1, x2, y2) given start (0,0) and end (1,1).
    if zeta < 1.0:
        # Overshoot: overshoot the y-axis before settling.
        x1, y1 = 0.5, 1.18
        x2, y2 = 0.78, 0.95
    elif zeta < 1.5:
        x1, y1 = 0.42, 1.0
        x2, y2 = 0.58, 1.0
    else:
        # Over-damped: smooth ease-out.
        x1, y1 = 0.16, 1.0
        x2, y2 = 0.3, 1.0

    period_ms = (2.0 * math.pi / omega) * 1000.0 * (1.0 + zeta)
    duration_ms = int(max(150.0, min(1800.0, period_ms / 2.0)))

    return {
        "control_points": [[0.0, 0.0], [x1, y1], [x2, y2], [1.0, 1.0]],
        "duration_ms": duration_ms,
        "initial_velocity": v0,
        "damping_ratio": round(zeta, 4),
    }


_ENGINE_ADAPTERS = {
    Engine.REMOTION: _to_remotion,
    Engine.MANIM: _to_manim,
    Engine.ANIMOTION: _to_animotion,
    Engine.HYPERFRAMES: _to_hyperframes,
}


def spring_for_engine(
    engine: Union[str, Engine, "SceneKind"],
    preset: Union[str, dict[str, Any]],
) -> dict[str, Any]:
    """Translate a preset into the engine-native animation config.

    Args:
        engine: one of "remotion" | "manim" | "animotion" | "hyperframes"
                (also accepts the Engine enum directly).
        preset: preset name (str) or raw preset dict.

    Returns:
        Engine-specific config dict — see module docstring for the shape per engine.

    Raises:
        ValueError: if engine is not one of the 4 supported engines.
        KeyError:  if preset is a name that doesn't exist in spring-tokens.json.
    """
    engine_str = engine.value if isinstance(engine, Engine) else str(engine)
    if engine_str not in _ENGINE_ADAPTERS:
        raise ValueError(
            f"Unsupported engine '{engine_str}'. "
            f"Supported: {sorted(e.value for e in _ENGINE_ADAPTERS)}"
        )
    preset_dict = _preset_dict(preset)
    return _ENGINE_ADAPTERS[Engine(engine_str)](preset_dict)


def reset_cache() -> None:
    """Clear the lru_cache. Used by tests that mutate the tokens file."""
    _load_all.cache_clear()
