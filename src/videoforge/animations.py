"""Stored animation library — deterministic, versioned animation templates.

Each template targets a specific engine with parameterized code.
Load once, cache forever. Same file → same Animation tuples every time.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_AnimationCache: tuple[Animation, ...] | None = None


@dataclass(frozen=True)
class AnimationParameter:
    """A parameter definition for an animation template."""

    key: str
    type: str  # "string" | "number" | "boolean"
    required: bool
    default: Any | None = None
    description: str = ""


@dataclass(frozen=True)
class Animation:
    """A deterministic animation template."""

    id: str
    name: str
    description: str
    scene_kinds: tuple[str, ...]
    engine: str
    code: str
    parameters: tuple[AnimationParameter, ...]
    version: int
    tags: tuple[str, ...]


def _dict_to_parameter(d: dict[str, Any]) -> AnimationParameter:
    return AnimationParameter(
        key=str(d["key"]),
        type=str(d.get("type", "string")),
        required=bool(d.get("required", False)),
        default=d.get("default"),
        description=str(d.get("description", "")),
    )


def _dict_to_animation(d: dict[str, Any]) -> Animation:
    return Animation(
        id=str(d["id"]),
        name=str(d.get("name", "")),
        description=str(d.get("description", "")),
        scene_kinds=tuple(str(s) for s in d.get("scene_kinds", [])),
        engine=str(d.get("engine", "")),
        code=str(d["code"]),
        parameters=tuple(
            _dict_to_parameter(p) for p in d.get("parameters", [])
        ),
        version=int(d.get("version", 1)),
        tags=tuple(str(t) for t in d.get("tags", [])),
    )


def _validate_animations(animations: tuple[Animation, ...]) -> None:
    valid_engines = {"manim", "animotion", "remotion"}
    seen_ids: set[str] = set()
    for a in animations:
        if a.id in seen_ids:
            raise ValueError(f"Duplicate animation id: {a.id}")
        seen_ids.add(a.id)
        if not a.code:
            raise ValueError(f"Animation {a.id} has empty code")
        if not a.engine:
            raise ValueError(f"Animation {a.id} missing engine")
        if a.engine not in valid_engines:
            raise ValueError(
                f"Animation {a.id}: invalid engine '{a.engine}', "
                f"must be one of {valid_engines}"
            )


def load_animations(path: str | Path | None = None) -> tuple[Animation, ...]:
    """Load animations from JSON file. Deterministic.

    Returns sorted tuple of Animation frozen dataclasses.
    Cached on first call when path is None (default config path).
    """
    global _AnimationCache
    if _AnimationCache is not None and path is None:
        return _AnimationCache

    p = (
        Path(path)
        if path
        else Path(__file__).resolve().parents[2] / "config" / "animations" / "animations.json"
    )
    if not p.exists():
        raise FileNotFoundError(f"Animation storage not found: {p}")

    data = json.loads(p.read_text())
    version = data.get("version", 0)
    if version < 1:
        raise ValueError(f"Unsupported animation storage version: {version}")

    animations = tuple(
        sorted(
            (_dict_to_animation(a) for a in data.get("animations", [])),
            key=lambda a: a.id,
        )
    )
    _validate_animations(animations)

    if path is None:
        _AnimationCache = animations
    return animations


def get_animation(animation_id: str, path: str | Path | None = None) -> Animation | None:
    """Lookup a single animation by id. Returns None if not found."""
    for a in load_animations(path):
        if a.id == animation_id:
            return a
    return None


def animations_by_engine(
    engine: str, path: str | Path | None = None
) -> tuple[Animation, ...]:
    """Return all animations for the given engine."""
    return tuple(a for a in load_animations(path) if a.engine == engine)


def animations_by_scene_kind(
    scene_kind: str, path: str | Path | None = None
) -> tuple[Animation, ...]:
    """Return all animations that support the given scene kind."""
    return tuple(
        a for a in load_animations(path) if scene_kind in a.scene_kinds
    )


def animations_by_tag(tag: str, path: str | Path | None = None) -> tuple[Animation, ...]:
    """Return all animations tagged with the given tag."""
    return tuple(a for a in load_animations(path) if tag in a.tags)


def clear_animation_cache() -> None:
    """Clear the module-level animation cache (for testing)."""
    global _AnimationCache
    _AnimationCache = None
