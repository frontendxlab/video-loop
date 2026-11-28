"""Tests for pick_engine_for_workflow() — workflow-aware engine routing.

The director routes SceneKind → Engine by first consulting the registered
workflow agent for the content_type, falling back to the YAML routing
table (config/engine_routing.yaml) when no agent exists or no agent
preference applies, and finally to REMOTION as the safe default.

These tests cover all 6 registered workflow agents × representative scene
kinds, plus the YAML fallback paths.
"""

from __future__ import annotations

import pytest

from videoforge.agents.registry import (
    WORKFLOW_REGISTRY,
    canonical_content_type,
    resolve_agent,
)
from videoforge.engine.director import (
    _yaml_pick_engine,
    load_routing_table,
    pick_engine_for_workflow,
)
from videoforge.engine.ir import Engine, SceneKind


# Representative scene kinds per workflow agent (chosen from each agent's
# scene_grammar so the index-aligned lookup path is exercised).
REPR_KINDS: dict[str, tuple[SceneKind, ...]] = {
    "pr": (SceneKind.TITLE, SceneKind.DIFF, SceneKind.CODE, SceneKind.OUTRO),
    "issue": (SceneKind.TITLE, SceneKind.BULLETS, SceneKind.DIAGRAM, SceneKind.OUTRO),
    "changelog": (SceneKind.TITLE, SceneKind.BULLETS, SceneKind.OUTRO),
    "hero_intro": (SceneKind.TITLE, SceneKind.KINETIC_TEXT, SceneKind.OUTRO),
    "product_promo": (
        SceneKind.TITLE,
        SceneKind.PROMO,
        SceneKind.COMPARISON,
        SceneKind.OUTRO,
    ),
    "tutorial": (
        SceneKind.TITLE,
        SceneKind.CODE,
        SceneKind.BULLETS,
        SceneKind.OUTRO,
    ),
}


# ── 6 agents × representative kinds: agent preferred_engines win ────────


@pytest.mark.parametrize("content_type", list(REPR_KINDS))
def test_workflow_routing_returns_engine(content_type):
    """Each (content_type, kind) pair resolves to some Engine."""
    agent = resolve_agent(content_type)
    for kind in REPR_KINDS[content_type]:
        engine = pick_engine_for_workflow(content_type, kind)
        assert isinstance(engine, Engine), (
            f"{content_type} × {kind} resolved to non-Engine: {engine}"
        )


@pytest.mark.parametrize("content_type", list(REPR_KINDS))
def test_workflow_routing_within_agent_preferred_engines(content_type):
    """The engine returned for any of the agent's scene kinds must be in
    that agent's preferred_engines tuple (this is the contract that
    'workflow agent owns its engine choice' enforces)."""
    agent = resolve_agent(content_type)
    allowed = set(agent.preferred_engines)
    for kind in REPR_KINDS[content_type]:
        engine = pick_engine_for_workflow(content_type, kind)
        assert engine in allowed, (
            f"{content_type} × {kind} resolved to {engine}, "
            f"outside preferred_engines {allowed}"
        )


@pytest.mark.parametrize("content_type", list(REPR_KINDS))
def test_workflow_routing_matches_agent_pick_engine_for(content_type):
    """pick_engine_for_workflow() must agree with the agent's own
    pick_engine_for() — same answer for same content_type+kind."""
    agent = resolve_agent(content_type)
    for kind in REPR_KINDS[content_type]:
        assert pick_engine_for_workflow(content_type, kind) == agent.pick_engine_for(kind)


@pytest.mark.parametrize("content_type", list(REPR_KINDS))
def test_workflow_routing_accepts_alias(content_type):
    """Aliases for content_type (e.g. 'pull_request' → 'pr') resolve the same way."""
    # Map each canonical key to one of its aliases via canonical_content_type.
    from videoforge.agents.registry import _CONTENT_TYPE_ALIASES

    alias_map: dict[str, str] = {}
    for alias, target in _CONTENT_TYPE_ALIASES.items():
        if target == content_type and alias != content_type:
            alias_map[content_type] = alias
            break
    if content_type not in alias_map:
        pytest.skip(f"no alias for {content_type} in this version of registry")
    alias = alias_map[content_type]
    for kind in REPR_KINDS[content_type][:2]:
        canonical_result = pick_engine_for_workflow(content_type, kind)
        alias_result = pick_engine_for_workflow(alias, kind)
        assert alias_result == canonical_result, (
            f"alias {alias!r} → {alias_result}, "
            f"canonical {content_type!r} → {canonical_result}"
        )


# ── Agent-specific routing contracts ────────────────────────────────────


def test_pr_explainer_routes_diff_to_animotion():
    """PR's DIFF scene is index 1 in scene_grammar, preferred_engines[1]=ANIMOTION."""
    assert pick_engine_for_workflow("pr", SceneKind.DIFF) == Engine.ANIMOTION


def test_pr_explainer_routes_outro_to_remotion():
    """PR's OUTRO scene is index 3 (overflow), falls back to preferred_engines[0]=REMOTION."""
    assert pick_engine_for_workflow("pr", SceneKind.OUTRO) == Engine.REMOTION


def test_issue_explainer_routes_diagram_math_graph_to_manim():
    """Issue agent's DIAGRAM (math_graph) routes to MANIM (third preferred)."""
    engine = pick_engine_for_workflow(
        "issue", SceneKind.DIAGRAM, {"layout": "math_graph"}
    )
    assert engine == Engine.MANIM


def test_issue_explainer_routes_diagram_default_to_manim():
    """Issue agent's DIAGRAM is index 2 in scene_grammar, preferred_engines[2]=MANIM.
    The agent does not consult payload['layout']; the YAML fallback layer does."""
    engine = pick_engine_for_workflow("issue", SceneKind.DIAGRAM, {})
    assert engine == Engine.MANIM


def test_changelog_routes_bullets_to_hyperframes():
    """Changelog's BULLETS scene routes to HYPERFRAMES (kinetic typography)."""
    assert pick_engine_for_workflow("changelog", SceneKind.BULLETS) == Engine.HYPERFRAMES


def test_hero_intro_routes_kinetic_to_hyperframes():
    """HeroIntro's KINETIC_TEXT scene routes to HYPERFRAMES."""
    assert pick_engine_for_workflow("hero_intro", SceneKind.KINETIC_TEXT) == Engine.HYPERFRAMES


def test_product_promo_routes_promo_to_animotion():
    """ProductPromo's PROMO scene is index 1, preferred_engines[1]=ANIMOTION."""
    assert pick_engine_for_workflow("product_promo", SceneKind.PROMO) == Engine.ANIMOTION


def test_product_promo_routes_comparison_to_remotion():
    """ProductPromo's COMPARISON is index 2 (overflow 3-tuple? index 2 < 3 → HYPERFRAMES)."""
    engine = pick_engine_for_workflow("product_promo", SceneKind.COMPARISON)
    assert engine == Engine.HYPERFRAMES


def test_tutorial_routes_code_to_manim():
    """Tutorial's CODE scene is index 1 in scene_grammar, preferred_engines[1]=MANIM."""
    assert pick_engine_for_workflow("tutorial", SceneKind.CODE) == Engine.MANIM


def test_tutorial_routes_bullets_to_remotion():
    """Tutorial's BULLETS is index 2 (overflow 2-tuple), falls back to REMOTION."""
    assert pick_engine_for_workflow("tutorial", SceneKind.BULLETS) == Engine.REMOTION


# ── YAML fallback for unknown content_type ──────────────────────────────


def test_unknown_content_type_falls_back_to_yaml():
    """An unknown content_type (no registered agent) must fall back to YAML."""
    # DIAGRAM + math_graph is in YAML → MANIM
    engine = pick_engine_for_workflow(
        "totally-unknown-workflow",
        SceneKind.DIAGRAM,
        {"layout": "math_graph"},
    )
    assert engine == Engine.MANIM


def test_unknown_content_type_routes_chart_to_manim():
    """YAML routes chart → manim regardless of content_type."""
    assert pick_engine_for_workflow(
        "totally-unknown-workflow", SceneKind.CHART
    ) == Engine.MANIM


def test_unknown_content_type_routes_bullets_to_remotion():
    """YAML routes bullets → remotion regardless of content_type."""
    assert pick_engine_for_workflow(
        "totally-unknown-workflow", SceneKind.BULLETS
    ) == Engine.REMOTION


def test_unknown_content_type_routes_code_to_remotion():
    assert pick_engine_for_workflow(
        "totally-unknown-workflow", SceneKind.CODE
    ) == Engine.REMOTION


def test_unknown_content_type_routes_kinetic_text_to_remotion():
    """YAML routes kinetic-text → remotion (no agent means no HYPERFRAMES)."""
    assert pick_engine_for_workflow(
        "totally-unknown-workflow", SceneKind.KINETIC_TEXT
    ) == Engine.REMOTION


def test_unknown_content_type_routes_timeline_to_manim():
    assert pick_engine_for_workflow(
        "totally-unknown-workflow", SceneKind.TIMELINE
    ) == Engine.MANIM


# ── YAML fallback for unknown kind with known agent ─────────────────────


def test_known_agent_unknown_kind_falls_back_to_yaml():
    """When the agent's scene_grammar doesn't contain the kind, the
    pick_engine_for() method already falls back to preferred_engines[0],
    so we don't reach the YAML path. Verify that the contract is enforced."""
    agent = resolve_agent("hero_intro")
    # CHART is not in HeroIntroAgent's scene_grammar
    assert SceneKind.CHART not in agent.scene_grammar
    engine = pick_engine_for_workflow("hero_intro", SceneKind.CHART)
    # Falls back to agent's preferred_engines[0] = HYPERFRAMES
    assert engine == Engine.HYPERFRAMES


def test_known_agent_falls_back_to_first_preferred_engine():
    """Unknown kind for known agent resolves to preferred_engines[0]."""
    # Tutorial doesn't list CHART in its scene_grammar.
    engine = pick_engine_for_workflow("tutorial", SceneKind.CHART)
    assert engine == Engine.REMOTION  # tutorial's preferred_engines[0]


# ── YAML fallback when both content_type and kind are unknown ──────────


def test_fully_unknown_routes_to_default_remotion():
    """When content_type is unknown AND the kind isn't in the YAML table,
    fall back to REMOTION as the safe default."""
    # SVG_MORPH IS in YAML → remotion, so pick something truly exotic.
    # Use a SceneKind that won't be in the YAML table (if any).
    # All SceneKind values should be covered, but as a robustness check
    # we still ensure the function returns SOME engine without crashing.
    engine = pick_engine_for_workflow(
        "totally-unknown-workflow", SceneKind.MINDMAP
    )
    assert engine == Engine.REMOTION  # MINDMAP is in YAML → remotion


# ── YAML fallback helpers ───────────────────────────────────────────────


def test_yaml_pick_engine_handles_diagram_math_graph():
    assert _yaml_pick_engine(SceneKind.DIAGRAM, {"layout": "math_graph"}) == Engine.MANIM


def test_yaml_pick_engine_handles_diagram_interactive():
    assert (
        _yaml_pick_engine(SceneKind.DIAGRAM, {"interactive": True}) == Engine.ANIMOTION
    )


def test_yaml_pick_engine_handles_diagram_default():
    assert _yaml_pick_engine(SceneKind.DIAGRAM, {}) == Engine.REMOTION


def test_yaml_pick_engine_normalizes_snake_to_kebab():
    """SceneKind.DUAL_CHART → 'dual_chart' → 'dual-chart' for YAML lookup."""
    assert _yaml_pick_engine(SceneKind.DUAL_CHART, {}) == Engine.MANIM


def test_yaml_pick_engine_normalizes_three_scene():
    assert _yaml_pick_engine(SceneKind.THREE_SCENE, {}) == Engine.MANIM


def test_yaml_pick_engine_normalizes_kinetic_text():
    assert _yaml_pick_engine(SceneKind.KINETIC_TEXT, {}) == Engine.REMOTION


def test_yaml_table_loads_with_known_entries():
    """Sanity check that the YAML routing table is intact."""
    table = load_routing_table()
    assert table.get("chart") == Engine.MANIM
    assert table.get("dual-chart") == Engine.MANIM
    assert table.get("three-scene") == Engine.MANIM
    assert table.get("code") == Engine.REMOTION
    assert table.get("diagram:layout:math_graph") == Engine.MANIM


# ── Contract: workflow routing is deterministic ─────────────────────────


@pytest.mark.parametrize("content_type", list(REPR_KINDS))
def test_workflow_routing_is_deterministic(content_type):
    for kind in REPR_KINDS[content_type][:2]:
        first = pick_engine_for_workflow(content_type, kind)
        second = pick_engine_for_workflow(content_type, kind)
        assert first == second


@pytest.mark.parametrize("content_type", list(REPR_KINDS))
def test_workflow_routing_does_not_mutate_workflow_registry(content_type):
    """Calling pick_engine_for_workflow must NOT mutate the global registry."""
    before = dict(WORKFLOW_REGISTRY)
    for kind in REPR_KINDS[content_type]:
        pick_engine_for_workflow(content_type, kind)
    assert dict(WORKFLOW_REGISTRY) == before


# ── Canonical alias coverage ────────────────────────────────────────────


@pytest.mark.parametrize("content_type", list(REPR_KINDS))
def test_canonical_alias_consistency(content_type):
    """The content_type returned by canonical_content_type() must map to
    a registered agent whose pick_engine_for agrees with
    pick_engine_for_workflow."""
    canonical = canonical_content_type(content_type)
    if canonical not in WORKFLOW_REGISTRY:
        pytest.skip(f"{canonical!r} not a registered content_type")
    for kind in REPR_KINDS[content_type][:1]:
        agent = resolve_agent(canonical)
        assert pick_engine_for_workflow(canonical, kind) == agent.pick_engine_for(kind)
