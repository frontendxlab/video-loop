"""Stored prompt library — deterministic, versioned, reusable prompts.

Each prompt encodes scene intent, engine hint, and variable slots.
Load once, cache forever. Same file → same Prompt tuples every time.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_PromptCache: tuple[Prompt, ...] | None = None


@dataclass(frozen=True)
class Prompt:
    """A deterministic stored prompt for video generation."""

    id: str
    name: str
    description: str
    content: str
    scene_kind: str
    engine_hint: str
    variables: tuple[str, ...]
    version: int
    tags: tuple[str, ...]


def _dict_to_prompt(d: dict[str, Any]) -> Prompt:
    return Prompt(
        id=str(d["id"]),
        name=str(d.get("name", "")),
        description=str(d.get("description", "")),
        content=str(d["content"]),
        scene_kind=str(d.get("scene_kind", "")),
        engine_hint=str(d.get("engine_hint", "")),
        variables=tuple(str(v) for v in d.get("variables", [])),
        version=int(d.get("version", 1)),
        tags=tuple(str(t) for t in d.get("tags", [])),
    )


def _validate_prompts(prompts: tuple[Prompt, ...]) -> None:
    seen_ids: set[str] = set()
    for p in prompts:
        if p.id in seen_ids:
            raise ValueError(f"Duplicate prompt id: {p.id}")
        seen_ids.add(p.id)
        if not p.content:
            raise ValueError(f"Prompt {p.id} has empty content")
        if not p.scene_kind:
            raise ValueError(f"Prompt {p.id} missing scene_kind")


def load_prompts(path: str | Path | None = None) -> tuple[Prompt, ...]:
    """Load prompts from JSON file. Deterministic.

    Returns sorted tuple of Prompt frozen dataclasses.
    Cached on first call when path is None (default config path).
    """
    global _PromptCache
    if _PromptCache is not None and path is None:
        return _PromptCache

    p = (
        Path(path)
        if path
        else Path(__file__).resolve().parents[2] / "config" / "prompts" / "prompts.json"
    )
    if not p.exists():
        raise FileNotFoundError(f"Prompt storage not found: {p}")

    data = json.loads(p.read_text())
    version = data.get("version", 0)
    if version < 1:
        raise ValueError(f"Unsupported prompt storage version: {version}")

    prompts = tuple(
        sorted(
            (_dict_to_prompt(r) for r in data.get("prompts", [])),
            key=lambda r: r.id,
        )
    )
    _validate_prompts(prompts)

    if path is None:
        _PromptCache = prompts
    return prompts


def get_prompt(prompt_id: str, path: str | Path | None = None) -> Prompt | None:
    """Lookup a single prompt by id. Returns None if not found."""
    for p in load_prompts(path):
        if p.id == prompt_id:
            return p
    return None


def prompts_by_scene_kind(
    scene_kind: str, path: str | Path | None = None
) -> tuple[Prompt, ...]:
    """Return all prompts for the given scene kind."""
    return tuple(p for p in load_prompts(path) if p.scene_kind == scene_kind)


def prompts_by_engine(
    engine: str, path: str | Path | None = None
) -> tuple[Prompt, ...]:
    """Return all prompts hinting at the given engine."""
    return tuple(p for p in load_prompts(path) if p.engine_hint == engine)


def prompts_by_tag(tag: str, path: str | Path | None = None) -> tuple[Prompt, ...]:
    """Return all prompts tagged with the given tag."""
    return tuple(p for p in load_prompts(path) if tag in p.tags)


def insert_prompt_variables(
    content: str, variables: dict[str, str]
) -> str:
    """Replace {variable} placeholders in prompt content with given values.

    Unmatched placeholders are left as-is.
    """
    for key, val in variables.items():
        content = content.replace("{" + key + "}", val)
    return content


def clear_prompt_cache() -> None:
    """Clear the module-level prompt cache (for testing)."""
    global _PromptCache
    _PromptCache = None
