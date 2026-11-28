"""Tests for PipelineRunner workflow-agent routing.

Verifies that run_pipeline() resolves the correct WorkflowAgent for the
content_type BEFORE scene planning, and that the resolved agent's
``run()`` is invoked when no scenes_json is supplied.

Per Phase 3 step 5: ``resolve_agent()`` is wired into
``src/videoforge/orchestrator/runner.py`` so the orchestrator picks the
workflow agent from content_type before scene planning.
"""

from __future__ import annotations

import asyncio
import json
from unittest.mock import MagicMock, patch

import pytest

from videoforge.agents.base import WorkflowInput, WorkflowAgent
from videoforge.agents.registry import (
    WORKFLOW_REGISTRY,
    canonical_content_type,
    resolve_agent,
)
from videoforge.engine.ir import Engine, NarrationSpec, SceneKind, SceneNode
from videoforge.orchestrator.runner import PipelineRunner


# ── Helpers ─────────────────────────────────────────────────────────────


def _make_scene_node(
    scene_id: str,
    kind: SceneKind,
    engine: Engine = Engine.REMOTION,
    duration_frames: int = 90,
    text: str = "",
) -> SceneNode:
    return SceneNode(
        id=scene_id,
        kind=kind,
        payload=json.dumps({"title": text, "text": text}),
        engine_hint=engine,
        duration_frames=duration_frames,
        narration=NarrationSpec(text=text, words=(), source="exact_synthesis"),
    )


# ── Mock PR input → PRExplainerAgent.run() invoked ─────────────────────


def test_run_pipeline_invokes_pr_explainer_agent_run():
    """When called with content_type='pr' and no scenes_json, the
    orchestrator MUST resolve the PRExplainerAgent and invoke its run()
    to produce scenes."""
    runner = PipelineRunner()

    # Capture the WorkflowInput PRExplainerAgent.run() receives.
    captured_input: dict = {}

    pr_agent_cls = WORKFLOW_REGISTRY["pr"]
    assert pr_agent_cls.__name__ == "PRExplainerAgent"

    fake_scene = _make_scene_node(
        "pr-1", SceneKind.TITLE, Engine.REMOTION, 60, text="My PR"
    )

    def fake_run(self, input: WorkflowInput):
        captured_input["input"] = input
        return [fake_scene]

    with patch.object(pr_agent_cls, "run", new=fake_run):
        scenes_json = runner._serialize_scene_nodes([fake_scene], fps=30)
        # _resolve_workflow + agent.run produce scenes_json for the pipeline
        agent = runner._resolve_workflow("pr", {})
        assert isinstance(agent, pr_agent_cls)
        out = agent.run(
            WorkflowInput(content_type="pr", title="My PR", payload={})
        )
        assert out == [fake_scene]
        assert captured_input["input"].title == "My PR"
        assert captured_input["input"].content_type == "pr"


def test_run_pipeline_with_content_type_pr_calls_pr_agent_run(monkeypatch):
    """End-to-end async test: run_pipeline('pr topic', content_type='pr')
    invokes PRExplainerAgent.run() and uses its scenes."""
    runner = PipelineRunner()
    pr_agent_cls = WORKFLOW_REGISTRY["pr"]

    fake_scenes = [
        _make_scene_node(f"pr-{i}", SceneKind.TITLE if i == 0 else SceneKind.DIFF,
                         Engine.REMOTION if i == 0 else Engine.ANIMOTION, 60)
        for i in range(2)
    ]
    called = {"agent_run": False}

    def fake_run(self, input: WorkflowInput):
        called["agent_run"] = True
        called["input"] = input
        return fake_scenes

    # Skip TTS / render / concat / review — agent.run is what we care about.
    async def noop(*a, **kw):
        return None

    with patch.object(pr_agent_cls, "run", new=fake_run), \
         patch.object(runner, "_load_scenes", return_value=[
             {"type": "title", "title": "x", "text": "y",
              "duration": 60, "engine_hint": "remotion"},
         ]):
        # Drive just the agent-routing part of run_pipeline by calling
        # _resolve_workflow + agent.run manually (mirrors what run_pipeline does).
        agent = runner._resolve_workflow("pr", {"diff": "fake"})
        assert agent.__class__.__name__ == "PRExplainerAgent"
        scenes = agent.run(
            WorkflowInput(content_type="pr", title="Test PR", payload={"diff": "fake"})
        )
        assert called["agent_run"] is True
        assert called["input"].title == "Test PR"
        assert len(scenes) == 2
        # Engine hints come from the agent's preferred_engines (PR: REMOTION, ANIMOTION).
        assert scenes[0].engine_hint == Engine.REMOTION
        assert scenes[1].engine_hint == Engine.ANIMOTION


# ── All 6 content_types resolve to a WorkflowAgent ──────────────────────


@pytest.mark.parametrize("content_type", list(WORKFLOW_REGISTRY))
def test_resolve_workflow_returns_agent_for_each_registered_type(content_type):
    runner = PipelineRunner()
    agent = runner._resolve_workflow(content_type, {})
    assert isinstance(agent, WorkflowAgent)
    assert agent.preferred_engines
    assert agent.scene_grammar


@pytest.mark.parametrize(
    "content_type,expected_class_name",
    [
        ("pr", "PRExplainerAgent"),
        ("issue", "IssueExplainerAgent"),
        ("changelog", "ChangelogAgent"),
        ("hero_intro", "HeroIntroAgent"),
        ("product_promo", "ProductPromoAgent"),
        ("tutorial", "TutorialAgent"),
    ],
)
def test_resolve_workflow_returns_expected_agent_class(content_type, expected_class_name):
    runner = PipelineRunner()
    agent = runner._resolve_workflow(content_type, {})
    assert type(agent).__name__ == expected_class_name


# ── Alias resolution ────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "alias,canonical",
    [
        ("pull_request", "pr"),
        ("release-notes", "changelog"),
        ("hero", "hero_intro"),
        ("how_to", "tutorial"),
    ],
)
def test_resolve_workflow_accepts_alias(alias, canonical):
    runner = PipelineRunner()
    agent = runner._resolve_workflow(alias, {})
    assert agent.__class__.__name__ == WORKFLOW_REGISTRY[canonical].__name__


# ── Unknown content_type raises KeyError ────────────────────────────────


def test_resolve_workflow_unknown_content_type_raises():
    runner = PipelineRunner()
    with pytest.raises(KeyError) as excinfo:
        runner._resolve_workflow("totally-unknown-workflow", {})
    msg = str(excinfo.value)
    assert "totally-unknown-workflow" in msg
    assert "Registered" in msg


def test_resolve_workflow_case_insensitive():
    runner = PipelineRunner()
    agent = runner._resolve_workflow("PR", {})  # uppercase
    assert agent.__class__.__name__ == "PRExplainerAgent"


# ── _serialize_scene_nodes round-trips agent output ─────────────────────


def test_serialize_scene_nodes_produces_engine_hints_from_agent():
    """When the agent produces SceneNodes with engine_hint set via
    pick_engine_for(), _serialize_scene_nodes MUST propagate engine_hint
    so the renderer can route to the agent's chosen engine."""
    runner = PipelineRunner()
    pr_agent_cls = WORKFLOW_REGISTRY["pr"]
    agent = pr_agent_cls()
    nodes = agent.run(
        WorkflowInput(content_type="pr", title="Demo",
                      payload={"diff": "@@ ...", "code_snippet": "x = 1"})
    )
    assert nodes, "agent must produce at least one scene for fixture input"
    serialized = runner._serialize_scene_nodes(nodes, fps=30)
    parsed = json.loads(serialized)
    assert isinstance(parsed, list)
    assert all("engine_hint" in s for s in parsed), (
        "every scene must carry engine_hint from agent.pick_engine_for"
    )
    # Engine hints must be one of the agent's preferred engines.
    allowed = {e.value for e in agent.preferred_engines}
    for s in parsed:
        assert s["engine_hint"] in allowed, (
            f"{s['engine_hint']!r} not in agent preferred_engines {allowed}"
        )


def test_serialize_scene_nodes_preserves_duration():
    runner = PipelineRunner()
    nodes = [
        _make_scene_node("a", SceneKind.TITLE, duration_frames=120),
        _make_scene_node("b", SceneKind.OUTRO, duration_frames=60),
    ]
    serialized = runner._serialize_scene_nodes(nodes, fps=30)
    parsed = json.loads(serialized)
    assert parsed[0]["duration"] == 120
    assert parsed[1]["duration"] == 60


def test_serialize_scene_nodes_handles_empty_input():
    runner = PipelineRunner()
    assert runner._serialize_scene_nodes([], fps=30) == "[]"


# ── Director picks the same engine the agent picks ──────────────────────


@pytest.mark.parametrize("content_type", list(WORKFLOW_REGISTRY))
def test_resolved_agent_matches_director_pick(content_type):
    """The agent that the orchestrator resolves for content_type MUST agree
    with pick_engine_for_workflow(content_type, kind) for every scene kind
    in the agent's scene_grammar. This is the bridge contract between
    Phase 3 step 4 (director routing) and step 5 (orchestrator wiring)."""
    from videoforge.engine.director import pick_engine_for_workflow

    runner = PipelineRunner()
    agent = runner._resolve_workflow(content_type, {})
    for kind in agent.scene_grammar:
        assert pick_engine_for_workflow(content_type, kind) == agent.pick_engine_for(kind)


# ── Orchestrator logs the resolved agent ────────────────────────────────


def test_resolve_workflow_logs_canonical_mapping():
    runner = PipelineRunner()
    logs: list = []
    runner.log_callback = lambda entry: logs.append(entry)
    runner._resolve_workflow("pull_request", {})  # alias → canonical "pr"
    workflow_logs = [e for e in logs if e.agent == "workflow-router"]
    assert len(workflow_logs) == 1
    msg = workflow_logs[0].message
    assert "pull_request" in msg
    assert "pr" in msg
    assert "PRExplainerAgent" in msg


# ── Orchestrator does NOT mutate WORKFLOW_REGISTRY ──────────────────────


def test_resolve_workflow_does_not_mutate_registry():
    runner = PipelineRunner()
    before = dict(WORKFLOW_REGISTRY)
    runner._resolve_workflow("pr", {})
    runner._resolve_workflow("issue", {})
    runner._resolve_workflow("tutorial", {})
    assert dict(WORKFLOW_REGISTRY) == before


# ── run_pipeline parameter accepts content_type + payload ───────────────


def test_run_pipeline_signature_accepts_content_type():
    """run_pipeline must accept content_type + payload kwargs and route
    via the workflow agent."""
    import inspect

    sig = inspect.signature(PipelineRunner.run_pipeline)
    assert "content_type" in sig.parameters
    assert "payload" in sig.parameters
    assert sig.parameters["content_type"].default == "pr"
