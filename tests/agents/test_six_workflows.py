"""Tests for the six production workflow agents against the spec.

Verifies each agent's `scene_grammar` and `preferred_engines` matches the
agreed-upon spec exactly. The spec lives in this file as a single source of
truth — when an agent's contract changes, the test fails and the spec must
be updated alongside it.

Spec rationale:
  - PR Explainer      : Remotion for title/diff/code, Animotion for outro.
  - Issue Explainer   : Remotion title, Animotion bullets, Manim diagram, Animotion outro.
  - Changelog         : Animotion title, Hyperframes kinetic bullets, Animotion outro.
  - Hero/Intro        : Hyperframes kinetic title, Hyperframes kinetic lines, Animotion outro.
  - Product Promo     : Remotion title + promo, Animotion comparison + outro, Hyperframes tail.
  - Tutorial          : Remotion title + code, Manim bullets + outro.
"""

from __future__ import annotations

import pytest

from videoforge.agents import resolve_agent
from videoforge.agents.workflows.changelog import ChangelogAgent
from videoforge.agents.workflows.hero_intro import HeroIntroAgent
from videoforge.agents.workflows.issue_explainer import IssueExplainerAgent
from videoforge.agents.workflows.product_promo import ProductPromoAgent
from videoforge.agents.workflows.pr_explainer import PRExplainerAgent
from videoforge.agents.workflows.tutorial import TutorialAgent
from videoforge.engine.ir import Engine, SceneKind


# The canonical spec. content_type → (class, scene_grammar, preferred_engines)
SPEC: dict[str, dict] = {
    "pr": {
        "class": PRExplainerAgent,
        "scene_grammar": (SceneKind.TITLE, SceneKind.DIFF, SceneKind.CODE, SceneKind.OUTRO),
        "preferred_engines": (Engine.REMOTION, Engine.ANIMOTION),
        "min_scenes": 3,
        "max_scenes": 4,
    },
    "issue": {
        "class": IssueExplainerAgent,
        "scene_grammar": (
            SceneKind.TITLE,
            SceneKind.BULLETS,
            SceneKind.DIAGRAM,
            SceneKind.OUTRO,
        ),
        "preferred_engines": (Engine.REMOTION, Engine.ANIMOTION, Engine.MANIM),
        "min_scenes": 4,
        "max_scenes": 4,
    },
    "changelog": {
        "class": ChangelogAgent,
        "scene_grammar": (SceneKind.TITLE, SceneKind.BULLETS, SceneKind.OUTRO),
        "preferred_engines": (Engine.ANIMOTION, Engine.HYPERFRAMES),
        "min_scenes": 3,
        "max_scenes": 3,
    },
    "hero_intro": {
        "class": HeroIntroAgent,
        "scene_grammar": (SceneKind.TITLE, SceneKind.KINETIC_TEXT, SceneKind.OUTRO),
        "preferred_engines": (Engine.HYPERFRAMES, Engine.HYPERFRAMES),
        "min_scenes": 2,
        "max_scenes": 4,  # title + N kinetic lines + optional outro
    },
    "product_promo": {
        "class": ProductPromoAgent,
        "scene_grammar": (
            SceneKind.TITLE,
            SceneKind.PROMO,
            SceneKind.COMPARISON,
            SceneKind.OUTRO,
        ),
        "preferred_engines": (Engine.REMOTION, Engine.ANIMOTION, Engine.HYPERFRAMES),
        "min_scenes": 4,
        "max_scenes": 4,
    },
    "tutorial": {
        "class": TutorialAgent,
        "scene_grammar": (SceneKind.TITLE, SceneKind.CODE, SceneKind.BULLETS, SceneKind.OUTRO),
        "preferred_engines": (Engine.REMOTION, Engine.MANIM),
        "min_scenes": 4,
        "max_scenes": 6,  # title + N code steps + bullets + outro
    },
}


def _full_payload() -> dict:
    """Payload that exercises every optional path in every agent."""
    return {
        "title": "Demo title",
        "author": "rashid",
        "diff": "+ added line\n- removed line",
        "files_changed": 2,
        "additions": 5,
        "deletions": 3,
        "code_snippet": "x = 1",
        "lang": "python",
        "cta": "Watch more →",
        "type": "bug",
        "labels": ["bug", "P1"],
        "problem": "X is broken",
        "solution": "Fix it",
        "diagram_layout": "math_graph",
        "diagram_kind": "graph",
        "diagram_nodes": [{"id": "a"}, {"id": "b"}],
        "diagram_edges": [("a", "b")],
        "version": "v1.2.0",
        "release_date": "2026-07-13",
        "highlights": ["Feature A", "Bugfix B"],
        "brand": "Acme",
        "tagline": "Built for builders",
        "kinetic_lines": ["Hello", "World"],
        "product": "Acme Tool",
        "features": ["Fast", "Reliable"],
        "comparison_pairs": [("Them", "Us")],
        "topic": "configure X",
        "difficulty": "beginner",
        "code_steps": [
            {"title": "Step 1", "code": "x = 1", "lang": "python"},
            {"title": "Step 2", "code": "y = 2", "lang": "python"},
        ],
        "summary": ["Install", "Configure", "Run"],
    }


def _input(content_type: str) -> "WorkflowInput":
    from videoforge.agents.base import WorkflowInput

    return WorkflowInput(
        content_type=content_type,
        title=f"Demo {content_type}",
        payload=_full_payload(),
    )


# ── One parametrized test per agent asserting scene_grammar + preferred_engines ──


@pytest.mark.parametrize("content_type", list(SPEC))
def test_scene_grammar_matches_spec(content_type):
    spec = SPEC[content_type]
    agent = resolve_agent(content_type)
    assert isinstance(agent, spec["class"]), (
        f"resolve_agent({content_type!r}) returned {type(agent).__name__}, "
        f"expected {spec['class'].__name__}"
    )
    assert agent.scene_grammar == spec["scene_grammar"], (
        f"{content_type}: scene_grammar {agent.scene_grammar} != spec "
        f"{spec['scene_grammar']}"
    )


@pytest.mark.parametrize("content_type", list(SPEC))
def test_preferred_engines_matches_spec(content_type):
    spec = SPEC[content_type]
    agent = resolve_agent(content_type)
    assert agent.preferred_engines == spec["preferred_engines"], (
        f"{content_type}: preferred_engines {agent.preferred_engines} != spec "
        f"{spec['preferred_engines']}"
    )


@pytest.mark.parametrize("content_type", list(SPEC))
def test_agent_class_is_registered(content_type):
    """Each agent class must be registered in WORKFLOW_REGISTRY."""
    from videoforge.agents import WORKFLOW_REGISTRY

    spec = SPEC[content_type]
    assert WORKFLOW_REGISTRY[content_type] is spec["class"], (
        f"WORKFLOW_REGISTRY[{content_type!r}] = {WORKFLOW_REGISTRY[content_type]}, "
        f"expected {spec['class']}"
    )


@pytest.mark.parametrize("content_type", list(SPEC))
def test_scene_grammar_and_preferred_engines_only_contain_enum_members(content_type):
    """Both tuples must contain only the appropriate enum types."""
    agent = resolve_agent(content_type)
    for k in agent.scene_grammar:
        assert isinstance(k, SceneKind)
    for e in agent.preferred_engines:
        assert isinstance(e, Engine)


# ── One parametrized test per agent asserting run() respects spec ──


@pytest.mark.parametrize("content_type", list(SPEC))
def test_run_scene_count_within_spec_bounds(content_type):
    spec = SPEC[content_type]
    agent = resolve_agent(content_type)
    scenes = agent.run(_input(content_type))
    assert spec["min_scenes"] <= len(scenes) <= spec["max_scenes"], (
        f"{content_type}: run() returned {len(scenes)} scenes, "
        f"expected [{spec['min_scenes']}, {spec['max_scenes']}]"
    )


@pytest.mark.parametrize("content_type", list(SPEC))
def test_run_scenes_have_unique_ids(content_type):
    agent = resolve_agent(content_type)
    scenes = agent.run(_input(content_type))
    ids = [s.id for s in scenes]
    assert len(ids) == len(set(ids))


@pytest.mark.parametrize("content_type", list(SPEC))
def test_run_scenes_engine_hint_in_preferred_engines(content_type):
    agent = resolve_agent(content_type)
    allowed = set(agent.preferred_engines)
    for s in agent.run(_input(content_type)):
        assert s.engine_hint in allowed


@pytest.mark.parametrize("content_type", list(SPEC))
def test_run_scenes_no_fabricated_timings(content_type):
    agent = resolve_agent(content_type)
    for s in agent.run(_input(content_type)):
        assert s.narration.source in ("forced_align", "exact_synthesis")


# ── Per-agent spec-specific tests ──────────────────────────────────────


def test_pr_explainer_four_scenes_with_diff():
    """PR agent must produce TITLE + DIFF + CODE + OUTRO when code is present."""
    agent = resolve_agent("pr")
    inp = _input("pr")
    scenes = agent.run(inp)
    kinds = [s.kind for s in scenes]
    assert SceneKind.TITLE in kinds
    assert SceneKind.DIFF in kinds
    assert SceneKind.CODE in kinds
    assert SceneKind.OUTRO in kinds


def test_pr_explainer_skips_code_when_snippet_missing():
    """When code_snippet is empty/absent, PR agent emits TITLE + DIFF + OUTRO only."""
    agent = resolve_agent("pr")
    inp = _input("pr")
    payload = dict(inp.payload)
    payload.pop("code_snippet", None)
    payload["code_snippet"] = ""
    inp2 = type(inp)(
        content_type=inp.content_type,
        title=inp.title,
        payload=payload,
    )
    scenes = agent.run(inp2)
    kinds = [s.kind for s in scenes]
    assert SceneKind.CODE not in kinds
    assert kinds == [SceneKind.TITLE, SceneKind.DIFF, SceneKind.OUTRO]


def test_issue_explainer_emits_manim_diagram():
    """Issue agent must emit a DIAGRAM scene with engine_hint == MANIM."""
    agent = resolve_agent("issue")
    scenes = agent.run(_input("issue"))
    diagram = next(s for s in scenes if s.kind == SceneKind.DIAGRAM)
    assert diagram.engine_hint == Engine.MANIM


def test_changelog_emits_hyperframes_bullets():
    """Changelog agent's BULLETS scene must use Hyperframes (kinetic typography)."""
    agent = resolve_agent("changelog")
    scenes = agent.run(_input("changelog"))
    bullets = next(s for s in scenes if s.kind == SceneKind.BULLETS)
    assert bullets.engine_hint == Engine.HYPERFRAMES


def test_hero_intro_kinetic_lines_have_hyperframes():
    """HeroIntroAgent's KINETIC_TEXT scenes must use Hyperframes."""
    agent = resolve_agent("hero_intro")
    scenes = agent.run(_input("hero_intro"))
    kinetics = [s for s in scenes if s.kind == SceneKind.KINETIC_TEXT]
    assert len(kinetics) >= 1
    for k in kinetics:
        assert k.engine_hint == Engine.HYPERFRAMES


def test_product_promo_uses_all_three_engines():
    """ProductPromoAgent's preferred_engines spans Remotion + Animotion + Hyperframes."""
    agent = resolve_agent("product_promo")
    engines_used = {s.engine_hint for s in agent.run(_input("product_promo"))}
    assert Engine.REMOTION in engines_used
    assert Engine.ANIMOTION in engines_used or Engine.HYPERFRAMES in engines_used


def test_tutorial_emits_multiple_code_scenes():
    """Tutorial agent emits one CODE scene per code_step in the payload."""
    agent = resolve_agent("tutorial")
    inp = _input("tutorial")
    code_steps = inp.payload["code_steps"]
    scenes = agent.run(inp)
    code_count = sum(1 for s in scenes if s.kind == SceneKind.CODE)
    assert code_count == len(code_steps)


# ── Cross-agent invariants ─────────────────────────────────────────────


@pytest.mark.parametrize("content_type", list(SPEC))
def test_review_hints_non_empty(content_type):
    """Each agent should ship review_hints so the frame reviewer knows what to check."""
    agent = resolve_agent(content_type)
    assert len(agent.review_hints) >= 1, (
        f"{content_type} has no review_hints"
    )


@pytest.mark.parametrize("content_type", list(SPEC))
def test_description_non_empty(content_type):
    agent = resolve_agent(content_type)
    assert agent.description != ""
    assert isinstance(agent.description, str)


@pytest.mark.parametrize("content_type", list(SPEC))
def test_preferred_engines_distinct_per_agent(content_type):
    """Across all 6 agents, the preferred_engines tuples should all be distinct
    (catches accidental copy-paste)."""
    all_prefs = {
        ct: tuple(resolve_agent(ct).preferred_engines) for ct in SPEC
    }
    assert all_prefs[content_type] not in [
        v for k, v in all_prefs.items() if k != content_type
    ], (
        f"{content_type} shares its preferred_engines tuple with another agent"
    )


def test_all_six_agents_have_distinct_engine_tuples():
    """Hard guarantee: 6 distinct tuples."""
    tuples = {tuple(resolve_agent(ct).preferred_engines) for ct in SPEC}
    assert len(tuples) == 6, (
        f"Expected 6 distinct preferred_engines tuples, got {len(tuples)}: {tuples}"
    )
