"""Director — deterministic scene→engine routing table.

Pure, no I/O, no LLM. The routing rules live in config/engine_routing.yaml
and are mirrored by pick_engine() for testability without YAML.
"""

from __future__ import annotations

import json
from pathlib import Path

from videoforge.engine.ir import Engine, SceneKind, SceneNode


def pick_engine(node: SceneNode) -> Engine:
    """Route a SceneNode to the engine that should render it.

    Deterministic, table-driven. Two-level override:
      1. recipe_id in payload → recipe's preferred_engine wins
         (allows recipe to override default kind→engine routing)
      2. kind+layout table (below and config/engine_routing.yaml)
    """
    payload = json.loads(node.payload)
    recipe_id = payload.get("recipe_id")
    if recipe_id:
        from videoforge.engine.recipes import get_recipe as _get_recipe
        recipe = _get_recipe(recipe_id)
        if recipe is not None:
            return Engine(recipe.preferred_engine)

    k = node.kind
    if k in (
        SceneKind.CODE, SceneKind.DIFF, SceneKind.BULLETS, SceneKind.TITLE,
        SceneKind.COMPARISON, SceneKind.QUOTE, SceneKind.OUTRO, SceneKind.MINDMAP,
        SceneKind.SCREENFLOW, SceneKind.OVERLAY_CTA, SceneKind.AUDIO_REACTIVE,
        SceneKind.DOCUMENT_HIGHLIGHT, SceneKind.SVG_MORPH,
        SceneKind.KINETIC_TEXT, SceneKind.CANVAS_COMPOSITE,
        SceneKind.REAL_ESTATE, SceneKind.PROMO,
        SceneKind.MAP_GEO,
    ):
        return Engine.REMOTION
    # Hyperframes rules
    if k in (SceneKind.KINETIC_TEXT, SceneKind.SVG_MORPH, SceneKind.INFOGRAPHIC):
        return Engine.HYPERFRAMES
    if k == SceneKind.DIAGRAM:
        if payload.get("layout") == "math_graph":
            return Engine.MANIM
        if payload.get("interactive"):
            return Engine.ANIMOTION
        return Engine.REMOTION
    if k in (SceneKind.CHART, SceneKind.TIMELINE, SceneKind.MAP3D,
             SceneKind.DUAL_CHART, SceneKind.THREE_SCENE):
        return Engine.MANIM
    return Engine.REMOTION


def pick_engine_for_workflow(
    content_type: str,
    kind: SceneKind,
    payload: dict | None = None,
) -> Engine:
    """Workflow-aware engine routing.

    Two-level precedence:
      1. If content_type maps to a registered workflow agent, ask the agent
         which engine it prefers for this scene kind (via
         ``agent.pick_engine_for(kind)``). Workflow agents OWN their engine
         choice for the scenes they produce.
      2. Otherwise, fall back to the YAML routing table (config/engine_routing.yaml)
         resolved by SceneKind (+ optional payload qualifiers such as
         ``layout=math_graph`` or ``interactive=true``).
      3. If neither resolves the kind, return REMOTION as the safe default.

    Args:
        content_type: The canonical content type key (e.g. ``"pr"``, ``"issue"``,
            ``"hero_intro"``). Aliases are resolved via
            ``videoforge.agents.registry.canonical_content_type``.
        kind: The SceneKind for the scene being routed.
        payload: Optional payload dict for diagram sub-routing (layout,
            interactive, recipe_id, etc.).

    Returns:
        The Engine the workflow agent (or YAML fallback) chose.
    """
    payload = payload or {}

    # 1. Workflow agent owns the scene.
    try:
        from videoforge.agents.registry import (
            canonical_content_type,
            resolve_agent,
        )

        canonical = canonical_content_type(content_type)
        agent = resolve_agent(canonical, payload)
        return agent.pick_engine_for(kind)
    except (KeyError, RuntimeError):
        # Unknown content_type or agent has no preferred_engines → fall through.
        pass

    # 2. YAML routing table fallback.
    yaml_engine = _yaml_pick_engine(kind, payload)
    if yaml_engine is not None:
        return yaml_engine

    # 3. Safe default.
    return Engine.REMOTION


def _yaml_pick_engine(kind: SceneKind, payload: dict) -> Engine | None:
    """Resolve kind+payload qualifiers against the YAML routing table.

    Returns ``None`` if neither the qualified key nor the bare kind key
    matches, signalling the caller to use the default engine.
    """
    try:
        table = load_routing_table()
    except Exception:
        return None

    # Special case: DIAGRAM with payload qualifiers (matches pick_engine's logic).
    if kind == SceneKind.DIAGRAM:
        if payload.get("layout") == "math_graph":
            qualified = "diagram:layout:math_graph"
        elif payload.get("interactive"):
            qualified = "diagram:interactive:true"
        else:
            qualified = "diagram:layout:default"
        if qualified in table:
            return table[qualified]

    # Bare-kind lookup. The YAML table uses kebab-case (e.g. "dual-chart")
    # while SceneKind values are snake_case (e.g. "dual_chart"); normalize.
    bare_key = kind.value.replace("_", "-")
    if bare_key in table:
        return table[bare_key]
    # Also try the raw snake_case value as a tolerant fallback.
    if kind.value in table:
        return table[kind.value]

    return None


_ROUTING_CACHE: dict[str, Engine] | None = None


def load_routing_table(path: str | Path | None = None) -> dict[str, Engine]:
    """Load kind→engine map from YAML (kind+layout keys for diagrams).

    Returns a flat dict keyed by kind (or 'diagram:math_graph' / 'diagram:default').
    """
    global _ROUTING_CACHE
    if _ROUTING_CACHE is not None and path is None:
        return _ROUTING_CACHE
    import yaml

    p = Path(path) if path else Path(__file__).resolve().parents[3] / "config" / "engine_routing.yaml"
    data = yaml.safe_load(p.read_text()) if p.exists() else {"routing": []}
    table: dict[str, Engine] = {}
    for entry in data.get("routing", []):
        kind = entry.get("kind", "")
        qualifiers = []
        if entry.get("layout"):
            qualifiers.append(f"layout:{entry['layout']}")
        if entry.get("interactive"):
            qualifiers.append("interactive:true")
        key = f"{kind}:{':'.join(qualifiers)}" if qualifiers else kind
        table[key] = Engine(entry.get("engine", "remotion"))
    if path is None:
        _ROUTING_CACHE = table
    return table
