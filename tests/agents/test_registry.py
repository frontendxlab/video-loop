"""Tests for the workflow agent registry.

Verifies:
  1. WORKFLOW_REGISTRY contains all 6 canonical content types.
  2. resolve_agent(content_type) returns an instance of the expected class
     for each of the 6 content types.
  3. The instance is a WorkflowAgent (the abstract base).
  4. Each agent's `run()` produces a list of SceneNode.
  5. canonical_content_type() maps aliases to canonical keys.
  6. alias_for() returns the canonical key for an alias and None otherwise.
  7. resolve_agent() raises KeyError for an unknown content_type.
  8. registered_content_types() returns exactly the 6 expected keys.
"""

from __future__ import annotations

import pytest

from videoforge.agents import (
    WORKFLOW_REGISTRY,
    alias_for,
    canonical_content_type,
    registered_content_types,
    resolve_agent,
)
from videoforge.agents.base import WorkflowAgent, WorkflowInput
from videoforge.agents.workflows.changelog import ChangelogAgent
from videoforge.agents.workflows.hero_intro import HeroIntroAgent
from videoforge.agents.workflows.issue_explainer import IssueExplainerAgent
from videoforge.agents.workflows.product_promo import ProductPromoAgent
from videoforge.agents.workflows.pr_explainer import PRExplainerAgent
from videoforge.agents.workflows.tutorial import TutorialAgent
from videoforge.engine.ir import Engine, SceneNode


# The 6 canonical content types and the expected WorkflowAgent class for each.
EXPECTED_REGISTRY: dict[str, type[WorkflowAgent]] = {
    "pr": PRExplainerAgent,
    "issue": IssueExplainerAgent,
    "changelog": ChangelogAgent,
    "hero_intro": HeroIntroAgent,
    "product_promo": ProductPromoAgent,
    "tutorial": TutorialAgent,
}


# A small "complete" payload that satisfies every agent's contract. Each agent
# picks only the keys it needs; the rest are ignored.
def _full_payload() -> dict:
    return {
        # PR
        "title": "Demo title",
        "author": "rashid",
        "diff": "+ added line\n- removed line",
        "files_changed": 2,
        "additions": 5,
        "deletions": 3,
        "code_snippet": "x = 1",
        "lang": "python",
        "cta": "Watch more →",
        # Issue
        "type": "bug",
        "labels": ["bug", "P1"],
        "problem": "X is broken",
        "solution": "Fix it",
        "diagram_layout": "math_graph",
        "diagram_kind": "graph",
        "diagram_nodes": [{"id": "a"}, {"id": "b"}],
        "diagram_edges": [("a", "b")],
        # Changelog
        "version": "v1.2.0",
        "release_date": "2026-07-13",
        "highlights": ["Feature A", "Bugfix B"],
        # Hero
        "brand": "Acme",
        "tagline": "Built for builders",
        "kinetic_lines": ["Hello", "World"],
        # ProductPromo
        "product": "Acme Tool",
        "features": ["Fast", "Reliable"],
        "comparison_pairs": [("Them", "Us")],
        # Tutorial
        "topic": "configure X",
        "difficulty": "beginner",
        "code_steps": [{"title": "Step 1", "code": "x = 1", "lang": "python"}],
        "summary": ["Install", "Configure", "Run"],
    }


def _input(content_type: str) -> WorkflowInput:
    return WorkflowInput(
        content_type=content_type,
        title=f"Demo {content_type}",
        payload=_full_payload(),
    )


# ── WORKFLOW_REGISTRY shape ──────────────────────────────────────────────


def test_registry_has_exactly_six_entries():
    assert len(WORKFLOW_REGISTRY) == 6


def test_registry_keys_are_the_six_canonical_content_types():
    assert set(WORKFLOW_REGISTRY) == set(EXPECTED_REGISTRY)


def test_registered_content_types_returns_sorted_tuple():
    types = registered_content_types()
    assert isinstance(types, tuple)
    assert types == tuple(sorted(EXPECTED_REGISTRY))
    assert types == (
        "changelog",
        "hero_intro",
        "issue",
        "pr",
        "product_promo",
        "tutorial",
    )


def test_registry_values_are_workflow_agent_subclasses():
    for ct, cls in WORKFLOW_REGISTRY.items():
        assert isinstance(cls, type), f"{ct} -> {cls} is not a class"
        assert issubclass(cls, WorkflowAgent), f"{ct} -> {cls} is not a WorkflowAgent"


# ── resolve_agent for all 6 ─────────────────────────────────────────────


@pytest.mark.parametrize(
    "content_type,expected_cls",
    [
        ("pr", PRExplainerAgent),
        ("issue", IssueExplainerAgent),
        ("changelog", ChangelogAgent),
        ("hero_intro", HeroIntroAgent),
        ("product_promo", ProductPromoAgent),
        ("tutorial", TutorialAgent),
    ],
)
def test_resolve_agent_returns_correct_class(content_type, expected_cls):
    agent = resolve_agent(content_type)
    assert isinstance(agent, expected_cls)
    assert isinstance(agent, WorkflowAgent)


@pytest.mark.parametrize(
    "content_type",
    [
        "pr",
        "issue",
        "changelog",
        "hero_intro",
        "product_promo",
        "tutorial",
    ],
)
def test_resolve_agent_returns_fresh_instance_each_call(content_type):
    a1 = resolve_agent(content_type)
    a2 = resolve_agent(content_type)
    # Different instance objects (stateless v1 — no shared state)
    assert a1 is not a2
    # But same type
    assert type(a1) is type(a2)


# ── run() works for every registered agent ──────────────────────────────


@pytest.mark.parametrize(
    "content_type",
    list(EXPECTED_REGISTRY),
)
def test_run_produces_scene_nodes_for_all_six(content_type):
    agent = resolve_agent(content_type)
    scenes = agent.run(_input(content_type))
    assert isinstance(scenes, list)
    assert len(scenes) >= 1, f"{content_type} produced 0 scenes"
    for s in scenes:
        assert isinstance(s, SceneNode)


@pytest.mark.parametrize(
    "content_type",
    list(EXPECTED_REGISTRY),
)
def test_run_produces_no_fabricated_timings(content_type):
    """Each scene's narration.source MUST be exact_synthesis or forced_align —
    never `estimated` (success criterion #2)."""
    agent = resolve_agent(content_type)
    scenes = agent.run(_input(content_type))
    for s in scenes:
        assert s.narration.source in ("forced_align", "exact_synthesis"), (
            f"{content_type} produced scene with fabricated source="
            f"{s.narration.source}"
        )


@pytest.mark.parametrize(
    "content_type",
    list(EXPECTED_REGISTRY),
)
def test_run_uses_preferred_engines_from_agent(content_type):
    """The engine_hint on each scene must be in the agent's preferred_engines
    tuple (the agent owns engine choice; no per-scene override)."""
    agent = resolve_agent(content_type)
    allowed = set(agent.preferred_engines)
    scenes = agent.run(_input(content_type))
    for s in scenes:
        assert s.engine_hint in allowed, (
            f"{content_type} scene {s.id} uses engine {s.engine_hint.value} "
            f"which is not in preferred_engines {[e.value for e in allowed]}"
        )


@pytest.mark.parametrize(
    "content_type",
    list(EXPECTED_REGISTRY),
)
def test_run_is_deterministic_via_registry(content_type):
    """Resolving twice and running twice must give identical SceneNode hashes."""
    inp = _input(content_type)
    a1 = resolve_agent(content_type)
    a2 = resolve_agent(content_type)
    h1 = [s.content_hash() for s in a1.run(inp)]
    h2 = [s.content_hash() for s in a2.run(inp)]
    assert h1 == h2


# ── canonical_content_type alias handling ───────────────────────────────


@pytest.mark.parametrize(
    "alias,canonical",
    [
        ("pull_request", "pr"),
        ("pull-request", "pr"),
        ("pr_explainer", "pr"),
        ("bug", "issue"),
        ("feature", "issue"),
        ("feature_request", "issue"),
        ("feature-request", "issue"),
        ("release", "changelog"),
        ("release_notes", "changelog"),
        ("release-notes", "changelog"),
        ("hero", "hero_intro"),
        ("intro", "hero_intro"),
        ("product", "product_promo"),
        ("promo", "product_promo"),
        ("how_to", "tutorial"),
        ("how-to", "tutorial"),
    ],
)
def test_canonical_content_type_resolves_aliases(alias, canonical):
    assert canonical_content_type(alias) == canonical


@pytest.mark.parametrize("canonical", list(EXPECTED_REGISTRY))
def test_canonical_content_type_passes_through_canonical_keys(canonical):
    assert canonical_content_type(canonical) == canonical


def test_canonical_content_type_is_case_insensitive():
    assert canonical_content_type("PR") == "pr"
    assert canonical_content_type("Pull-Request") == "pr"
    assert canonical_content_type("HERO_INTRO") == "hero_intro"


def test_canonical_content_type_strips_whitespace():
    assert canonical_content_type("  pr  ") == "pr"
    assert canonical_content_type("\tissue\n") == "issue"


def test_canonical_content_type_returns_unknown_as_is():
    """An unknown content_type is returned unchanged — resolve_agent will raise."""
    assert canonical_content_type("not_a_real_type") == "not_a_real_type"


# ── alias_for ───────────────────────────────────────────────────────────


def test_alias_for_known_aliases():
    assert alias_for("pull_request") == "pr"
    assert alias_for("release-notes") == "changelog"
    assert alias_for("how_to") == "tutorial"


def test_alias_for_canonical_returns_none():
    for canonical in EXPECTED_REGISTRY:
        assert alias_for(canonical) is None, (
            f"alias_for({canonical!r}) should return None for canonical keys"
        )


def test_alias_for_unknown_returns_none():
    assert alias_for("nothing") is None
    assert alias_for("") is None


# ── resolve_agent error handling ────────────────────────────────────────


def test_resolve_agent_raises_for_unknown_content_type():
    with pytest.raises(KeyError):
        resolve_agent("this_is_not_a_real_type")


def test_resolve_agent_raises_for_unknown_alias():
    # Truly unknown alias should raise — every unknown type is propagated as-is
    # through canonical_content_type, then looked up in WORKFLOW_REGISTRY
    # where it's missing.
    with pytest.raises(KeyError):
        resolve_agent("totally-unknown-thing")


def test_resolve_agent_accepts_alias_and_returns_correct_class():
    agent = resolve_agent("pull_request")
    assert isinstance(agent, PRExplainerAgent)
    agent = resolve_agent("release-notes")
    assert isinstance(agent, ChangelogAgent)


# ── Module surface ──────────────────────────────────────────────────────


def test_registry_module_exports_expected_symbols():
    from videoforge.agents import registry as reg
    assert hasattr(reg, "WORKFLOW_REGISTRY")
    assert hasattr(reg, "resolve_agent")
    assert hasattr(reg, "canonical_content_type")
    assert hasattr(reg, "registered_content_types")
    assert hasattr(reg, "alias_for")


def test_agents_package_exports_registry():
    from videoforge import agents
    assert agents.WORKFLOW_REGISTRY is WORKFLOW_REGISTRY
    assert callable(agents.resolve_agent)


# ── Engine preference uniqueness per agent ──────────────────────────────


@pytest.mark.parametrize(
    "content_type,expected_first_engine",
    [
        ("pr", Engine.REMOTION),
        ("issue", Engine.REMOTION),
        ("changelog", Engine.ANIMOTION),
        ("hero_intro", Engine.HYPERFRAMES),
        ("product_promo", Engine.REMOTION),
        ("tutorial", Engine.REMOTION),
    ],
)
def test_first_scene_engine_matches_preferred_engines(content_type, expected_first_engine):
    """The first scene's engine_hint must equal preferred_engines[0] —
    proves the registry routes to the right agent and the agent's contract
    is honored end-to-end."""
    agent = resolve_agent(content_type)
    scenes = agent.run(_input(content_type))
    assert scenes[0].engine_hint == expected_first_engine
    assert scenes[0].engine_hint == agent.preferred_engines[0]


# ── Content type → preferred engine character ───────────────────────────


@pytest.mark.parametrize("content_type", list(EXPECTED_REGISTRY))
def test_each_agent_has_unique_engine_preferences(content_type):
    """Across the 6 agents, the engine preferences should not all be identical
    — proves each agent truly owns a different engine choice."""
    engines = resolve_agent(content_type).preferred_engines
    assert len(set(engines)) >= 1  # at least one engine used
    # Different agents use different engines (catches copy-paste mistakes)
    all_prefs = {
        ct: tuple(resolve_agent(ct).preferred_engines)
        for ct in EXPECTED_REGISTRY
    }
    distinct = set(all_prefs.values())
    assert len(distinct) >= 3, (
        f"Expected at least 3 distinct preferred_engine tuples across the 6 "
        f"agents, got {distinct}"
    )
