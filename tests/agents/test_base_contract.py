"""Tests for the WorkflowAgent base contract.

Verifies:
  1. `WorkflowAgent` is properly abstract — cannot be instantiated directly.
  2. Each class-level attribute (name, description, scene_grammar,
     preferred_engines, review_hints, input_contract) is required and read.
  3. Six minimal subclasses (mirroring the production set:
     PRExplainerAgent, IssueExplainerAgent, ChangelogAgent,
     HeroIntroAgent, ProductPromoAgent, TutorialAgent) all
     instantiate and run successfully.
  4. `pick_engine_for(scene_kind)` resolves correctly from
     preferred_engines + scene_grammar.
  5. `validate_input()` enforces content_type and contract type.
  6. `narrate()` produces a valid NarrationSpec.
  7. `run()` returns a list of SceneNode objects (deterministic, no
     fabricated timestamps — source must be 'exact_synthesis' or
     'forced_align', never 'estimated').
"""

from __future__ import annotations

import json
import pytest

from videoforge.agents.base import (
    InputValidationError,
    WorkflowAgent,
    WorkflowInput,
)
from videoforge.engine.ir import (
    Engine,
    NarrationSpec,
    SceneKind,
    SceneNode,
    WordTiming,
)


# ── Minimal concrete subclasses (one per production agent) ───────────────
# These mirror the production class names without depending on step 2's
# implementations. Each sets the five class attributes and implements run().
# Their run() returns a single SceneNode so the contract is exercisable.


class PRExplainerAgent(WorkflowAgent):
    name = "pr_explainer"
    description = "Explains a pull request."
    scene_grammar = (SceneKind.TITLE, SceneKind.DIFF, SceneKind.CODE, SceneKind.OUTRO)
    preferred_engines = (Engine.REMOTION, Engine.REMOTION, Engine.REMOTION, Engine.ANIMOTION)
    review_hints = ("L1: ensure diff is readable", "L3: code highlighting contrast")
    input_contract = WorkflowInput

    def run(self, input: WorkflowInput) -> list[SceneNode]:
        self.validate_input(input)
        return [_mk_scene(SceneKind.TITLE, Engine.REMOTION, input.title, 60, input.spring_preset)]


class IssueExplainerAgent(WorkflowAgent):
    name = "issue_explainer"
    description = "Explains a bug or feature issue."
    scene_grammar = (SceneKind.TITLE, SceneKind.BULLETS, SceneKind.DIAGRAM, SceneKind.OUTRO)
    preferred_engines = (Engine.REMOTION, Engine.ANIMOTION, Engine.MANIM, Engine.ANIMOTION)
    review_hints = ("L1: clear status icon",)
    input_contract = WorkflowInput

    def run(self, input: WorkflowInput) -> list[SceneNode]:
        self.validate_input(input)
        return [_mk_scene(SceneKind.TITLE, Engine.REMOTION, input.title, 60, input.spring_preset)]


class ChangelogAgent(WorkflowAgent):
    name = "changelog"
    description = "Summarizes a release changelog."
    scene_grammar = (SceneKind.TITLE, SceneKind.BULLETS, SceneKind.OUTRO)
    preferred_engines = (Engine.ANIMOTION, Engine.HYPERFRAMES, Engine.ANIMOTION)
    review_hints = ("L2: version dates visible",)
    input_contract = WorkflowInput

    def run(self, input: WorkflowInput) -> list[SceneNode]:
        self.validate_input(input)
        return [_mk_scene(SceneKind.TITLE, Engine.ANIMOTION, input.title, 60, input.spring_preset)]


class HeroIntroAgent(WorkflowAgent):
    name = "hero_intro"
    description = "Hero/intro cinematic."
    scene_grammar = (SceneKind.TITLE, SceneKind.KINETIC_TEXT, SceneKind.OUTRO)
    preferred_engines = (Engine.HYPERFRAMES, Engine.HYPERFRAMES, Engine.HYPERFRAMES)
    review_hints = ("L4: cinematic motion", "L5: typography kerning")
    input_contract = WorkflowInput

    def run(self, input: WorkflowInput) -> list[SceneNode]:
        self.validate_input(input)
        return [_mk_scene(SceneKind.TITLE, Engine.HYPERFRAMES, input.title, 90, input.spring_preset)]


class ProductPromoAgent(WorkflowAgent):
    name = "product_promo"
    description = "Product showcase / promo video."
    scene_grammar = (SceneKind.TITLE, SceneKind.PROMO, SceneKind.COMPARISON, SceneKind.OUTRO)
    preferred_engines = (Engine.REMOTION, Engine.REMOTION, Engine.ANIMOTION, Engine.ANIMOTION)
    review_hints = ("L1: brand colors", "L3: motion smooth")
    input_contract = WorkflowInput

    def run(self, input: WorkflowInput) -> list[SceneNode]:
        self.validate_input(input)
        return [_mk_scene(SceneKind.TITLE, Engine.REMOTION, input.title, 60, input.spring_preset)]


class TutorialAgent(WorkflowAgent):
    name = "tutorial"
    description = "Step-by-step tutorial video."
    scene_grammar = (SceneKind.TITLE, SceneKind.CODE, SceneKind.BULLETS, SceneKind.OUTRO)
    preferred_engines = (Engine.REMOTION, Engine.REMOTION, Engine.ANIMOTION, Engine.ANIMOTION)
    review_hints = ("L2: step numbers clear", "L3: code monospace")
    input_contract = WorkflowInput

    def run(self, input: WorkflowInput) -> list[SceneNode]:
        self.validate_input(input)
        return [_mk_scene(SceneKind.TITLE, Engine.REMOTION, input.title, 60, input.spring_preset)]


# ── Test fixtures ───────────────────────────────────────────────────────


ALL_AGENTS = (
    PRExplainerAgent,
    IssueExplainerAgent,
    ChangelogAgent,
    HeroIntroAgent,
    ProductPromoAgent,
    TutorialAgent,
)


def _mk_scene(kind: SceneKind, engine: Engine, title: str, dur_frames: int, spring: str) -> SceneNode:
    """Build a minimal valid SceneNode for tests."""
    payload = json.dumps({"title": title, "spring_preset": spring}, sort_keys=True)
    return SceneNode(
        id=f"scene_{kind.value}",
        kind=kind,
        payload=payload,
        engine_hint=engine,
        duration_frames=dur_frames,
        narration=NarrationSpec(text=title, words=(), source="exact_synthesis"),
        overlays=(),
    )


def _input(content_type: str, title: str = "Test") -> WorkflowInput:
    return WorkflowInput(content_type=content_type, title=title, payload={})


# ── Abstract base contract ──────────────────────────────────────────────


def test_workflow_agent_is_abstract():
    """Cannot instantiate WorkflowAgent directly — it's abstract."""
    with pytest.raises(TypeError):
        WorkflowAgent()  # type: ignore[abstract]


def test_workflow_agent_missing_run_is_abstract():
    """A subclass that doesn't implement run() is still abstract."""
    class HalfAgent(WorkflowAgent):
        name = "half"
        scene_grammar = (SceneKind.TITLE,)
        preferred_engines = (Engine.REMOTION,)
        review_hints = ()
        input_contract = WorkflowInput

    with pytest.raises(TypeError):
        HalfAgent()  # type: ignore[abstract]


# ── 6 subclasses instantiate and run ────────────────────────────────────


@pytest.mark.parametrize("agent_cls", ALL_AGENTS, ids=lambda c: c.__name__)
def test_six_subclasses_instantiate(agent_cls):
    agent = agent_cls()
    assert isinstance(agent, WorkflowAgent)
    assert agent.name != ""
    assert agent.description != ""
    assert len(agent.scene_grammar) > 0
    assert len(agent.preferred_engines) > 0
    assert isinstance(agent.review_hints, tuple)


@pytest.mark.parametrize("agent_cls", ALL_AGENTS, ids=lambda c: c.__name__)
def test_six_subclasses_implement_run(agent_cls):
    """Each subclass implements run() and returns a list of SceneNode."""
    agent = agent_cls()
    content_type_map = {
        "PRExplainerAgent": "pr",
        "IssueExplainerAgent": "issue",
        "ChangelogAgent": "changelog",
        "HeroIntroAgent": "hero_intro",
        "ProductPromoAgent": "product_promo",
        "TutorialAgent": "tutorial",
    }
    inp = _input(content_type_map[agent_cls.__name__])
    scenes = agent.run(inp)
    assert isinstance(scenes, list)
    assert len(scenes) >= 1
    for s in scenes:
        assert isinstance(s, SceneNode)
        # No fabricated timings — narration source must be exact_synthesis
        # or forced_align, never estimated (success criterion #2).
        assert s.narration.source in ("forced_align", "exact_synthesis"), (
            f"{agent_cls.__name__} returned scene with fabricated source="
            f"{s.narration.source}"
        )


# ── Class-level attributes are required and well-formed ─────────────────


@pytest.mark.parametrize("agent_cls", ALL_AGENTS, ids=lambda c: c.__name__)
def test_scene_grammar_contains_only_scene_kind_enums(agent_cls):
    agent = agent_cls()
    for k in agent.scene_grammar:
        assert isinstance(k, SceneKind), (
            f"{agent_cls.__name__}.scene_grammar contains {k!r} which is not a SceneKind"
        )


@pytest.mark.parametrize("agent_cls", ALL_AGENTS, ids=lambda c: c.__name__)
def test_preferred_engines_contains_only_engine_enums(agent_cls):
    agent = agent_cls()
    for e in agent.preferred_engines:
        assert isinstance(e, Engine), (
            f"{agent_cls.__name__}.preferred_engines contains {e!r} which is not an Engine"
        )


@pytest.mark.parametrize("agent_cls", ALL_AGENTS, ids=lambda c: c.__name__)
def test_scene_grammar_and_preferred_engines_align_when_indexed(agent_cls):
    """When preferred_engines is shorter than scene_grammar, the helper
    falls back to preferred_engines[0] — verify that index-aligned lookup
    doesn't exceed bounds."""
    agent = agent_cls()
    for k in agent.scene_grammar:
        engine = agent.pick_engine_for(k)
        assert isinstance(engine, Engine)
        assert engine in agent.preferred_engines


# ── pick_engine_for ─────────────────────────────────────────────────────


def test_pick_engine_for_resolves_known_scene_kind():
    agent = PRExplainerAgent()
    # scene_grammar[1] is DIFF, preferred_engines[1] is REMOTION
    assert agent.pick_engine_for(SceneKind.DIFF) == Engine.REMOTION
    assert agent.pick_engine_for("diff") == Engine.REMOTION


def test_pick_engine_for_falls_back_for_unknown_scene_kind():
    agent = PRExplainerAgent()
    # KINETIC_TEXT isn't in PRExplainerAgent.scene_grammar → fallback
    assert agent.pick_engine_for(SceneKind.KINETIC_TEXT) == Engine.REMOTION


def test_pick_engine_for_raises_when_preferred_engines_empty():
    class BadAgent(WorkflowAgent):
        name = "bad"
        scene_grammar = (SceneKind.TITLE,)
        preferred_engines = ()
        review_hints = ()
        input_contract = WorkflowInput

        def run(self, input):
            return []

    agent = BadAgent()
    with pytest.raises(RuntimeError):
        agent.pick_engine_for(SceneKind.TITLE)


def test_pick_engine_for_hyperframes_only_hero():
    agent = HeroIntroAgent()
    assert agent.pick_engine_for(SceneKind.TITLE) == Engine.HYPERFRAMES
    assert agent.pick_engine_for(SceneKind.KINETIC_TEXT) == Engine.HYPERFRAMES
    assert agent.pick_engine_for(SceneKind.OUTRO) == Engine.HYPERFRAMES


# ── validate_input ──────────────────────────────────────────────────────


def test_validate_input_accepts_correct_content_type():
    agent = PRExplainerAgent()
    agent.validate_input(_input("pr"))  # should not raise


@pytest.mark.parametrize("agent_cls", ALL_AGENTS, ids=lambda c: c.__name__)
def test_validate_input_rejects_wrong_content_type(agent_cls):
    agent = agent_cls()
    with pytest.raises(InputValidationError):
        agent.validate_input(_input("not-the-right-type"))


def test_validate_input_rejects_wrong_contract_type():
    class OtherInput:
        content_type = "pr"
        title = "x"

    agent = PRExplainerAgent()
    with pytest.raises(InputValidationError):
        agent.validate_input(OtherInput())  # type: ignore[arg-type]


# ── narrate ─────────────────────────────────────────────────────────────


def test_narrate_returns_exact_synthesis_source():
    """narrate() must NOT return source='estimated' — that's a fabricated timing source."""
    agent = PRExplainerAgent()
    spec = agent.narrate("hello world")
    assert isinstance(spec, NarrationSpec)
    assert spec.text == "hello world"
    assert spec.source == "exact_synthesis"
    assert spec.words == ()


# ── Run determinism + IR invariants ─────────────────────────────────────


@pytest.mark.parametrize("agent_cls", ALL_AGENTS, ids=lambda c: c.__name__)
def test_run_is_deterministic(agent_cls):
    """run() with the same input must produce SceneNodes with the same content_hash."""
    content_type_map = {
        "PRExplainerAgent": "pr",
        "IssueExplainerAgent": "issue",
        "ChangelogAgent": "changelog",
        "HeroIntroAgent": "hero_intro",
        "ProductPromoAgent": "product_promo",
        "TutorialAgent": "tutorial",
    }
    inp = _input(content_type_map[agent_cls.__name__])
    agent = agent_cls()
    scenes1 = agent.run(inp)
    scenes2 = agent.run(inp)
    assert [s.content_hash() for s in scenes1] == [s.content_hash() for s in scenes2]


@pytest.mark.parametrize("agent_cls", ALL_AGENTS, ids=lambda c: c.__name__)
def test_run_scenes_have_unique_ids(agent_cls):
    content_type_map = {
        "PRExplainerAgent": "pr",
        "IssueExplainerAgent": "issue",
        "ChangelogAgent": "changelog",
        "HeroIntroAgent": "hero_intro",
        "ProductPromoAgent": "product_promo",
        "TutorialAgent": "tutorial",
    }
    inp = _input(content_type_map[agent_cls.__name__])
    agent = agent_cls()
    scenes = agent.run(inp)
    ids = [s.id for s in scenes]
    assert len(ids) == len(set(ids)), f"{agent_cls.__name__} produced duplicate scene ids"


@pytest.mark.parametrize("agent_cls", ALL_AGENTS, ids=lambda c: c.__name__)
def test_run_scenes_have_positive_duration(agent_cls):
    content_type_map = {
        "PRExplainerAgent": "pr",
        "IssueExplainerAgent": "issue",
        "ChangelogAgent": "changelog",
        "HeroIntroAgent": "hero_intro",
        "ProductPromoAgent": "product_promo",
        "TutorialAgent": "tutorial",
    }
    inp = _input(content_type_map[agent_cls.__name__])
    agent = agent_cls()
    for s in agent.run(inp):
        assert s.duration_frames > 0, f"{agent_cls.__name__} produced zero-duration scene"


# ── Repr / module surface ──────────────────────────────────────────────


def test_workflow_input_get_returns_payload_key():
    inp = WorkflowInput(content_type="pr", title="T", payload={"diff": "x"})
    assert inp.get("diff") == "x"
    assert inp.get("missing", "default") == "default"


def test_repr_includes_class_metadata():
    agent = PRExplainerAgent()
    r = repr(agent)
    assert "PRExplainerAgent" in r
    assert "remotion" in r  # engine values appear in repr
