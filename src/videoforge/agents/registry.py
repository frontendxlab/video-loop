"""Workflow agent registry — maps content_type → WorkflowAgent class.

The Director (and the orchestrator) use `resolve_agent(content_type, payload)`
to dispatch input to the correct workflow persona. Each persona owns its
preferred engines; no per-scene LLM routing happens downstream.

`WORKFLOW_REGISTRY` is the single source of truth — the test
`tests/agents/test_registry.py` enumerates all six canonical content types
and asserts they resolve to the expected agent classes.
"""

from __future__ import annotations

from typing import Any

from videoforge.agents.base import WorkflowAgent, WorkflowInput
from videoforge.agents.workflows.changelog import ChangelogAgent
from videoforge.agents.workflows.hero_intro import HeroIntroAgent
from videoforge.agents.workflows.issue_explainer import IssueExplainerAgent
from videoforge.agents.workflows.product_promo import ProductPromoAgent
from videoforge.agents.workflows.pr_explainer import PRExplainerAgent
from videoforge.agents.workflows.tutorial import TutorialAgent


# Canonical content_type keys → WorkflowAgent class. The keys are what the
# Director (and any orchestrator) hands us; the values are concrete classes
# (not instances) so the Director can introspect the contract surface
# (scene_grammar, preferred_engines, review_hints) before instantiating.
WORKFLOW_REGISTRY: dict[str, type[WorkflowAgent]] = {
    "pr": PRExplainerAgent,
    "issue": IssueExplainerAgent,
    "changelog": ChangelogAgent,
    "hero_intro": HeroIntroAgent,
    "product_promo": ProductPromoAgent,
    "tutorial": TutorialAgent,
}


# Aliases — alternative spellings that map to the same agent class. These
# exist so the Director can accept common variations without forcing every
# caller to canonicalize.
_CONTENT_TYPE_ALIASES: dict[str, str] = {
    "pull_request": "pr",
    "pull-request": "pr",
    "pr_explainer": "pr",
    "bug": "issue",
    "feature": "issue",
    "feature_request": "issue",
    "feature-request": "issue",
    "release": "changelog",
    "release_notes": "changelog",
    "release-notes": "changelog",
    "hero": "hero_intro",
    "intro": "hero_intro",
    "product": "product_promo",
    "promo": "product_promo",
    "how_to": "tutorial",
    "how-to": "tutorial",
}


def canonical_content_type(content_type: str) -> str:
    """Normalize a content_type alias to its canonical WORKFLOW_REGISTRY key.

    >>> canonical_content_type("pull_request")
    'pr'
    >>> canonical_content_type("release-notes")
    'changelog'
    >>> canonical_content_type("pr")
    'pr'
    """
    ct = (content_type or "").strip().lower()
    if ct in WORKFLOW_REGISTRY:
        return ct
    if ct in _CONTENT_TYPE_ALIASES:
        return _CONTENT_TYPE_ALIASES[ct]
    return ct  # unknown — return as-is; resolve_agent will raise


def resolve_agent(
    content_type: str,
    payload: dict[str, Any] | None = None,
) -> WorkflowAgent:
    """Return a fresh WorkflowAgent instance for the given content_type.

    `payload` is accepted (and ignored) for forward-compatibility — future
    versions may use payload keys to pick between sub-variants of an agent
    (e.g. "feature_request" vs "bug" within IssueExplainerAgent). v1 keeps
    every content_type → exactly one agent class.

    Raises:
        KeyError: when content_type is not in WORKFLOW_REGISTRY (after alias
            normalization).
    """
    canonical = canonical_content_type(content_type)
    agent_cls = WORKFLOW_REGISTRY.get(canonical)
    if agent_cls is None:
        raise KeyError(
            f"Unknown content_type={content_type!r} (canonicalized to "
            f"{canonical!r}). Known types: {sorted(WORKFLOW_REGISTRY)}"
        )
    return agent_cls()


def registered_content_types() -> tuple[str, ...]:
    """Return the canonical content_type keys registered in WORKFLOW_REGISTRY."""
    return tuple(sorted(WORKFLOW_REGISTRY))


def alias_for(content_type: str) -> str | None:
    """Return the canonical key for a known alias, or None if not aliased."""
    return _CONTENT_TYPE_ALIASES.get(content_type.strip().lower())


__all__ = [
    "WORKFLOW_REGISTRY",
    "alias_for",
    "canonical_content_type",
    "registered_content_types",
    "resolve_agent",
]
