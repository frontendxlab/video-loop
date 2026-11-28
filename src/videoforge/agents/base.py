"""WorkflowAgent — abstract base for per-workflow internal Python agent personas.

Each concrete subclass owns the decision of *which engine renders its scenes*.
The Director (`videoforge.engine.director`) is reduced to a content_type →
WorkflowAgent dispatcher; per-scene engine choice is then derived from
`preferred_engines` plus `scene_grammar`, not from an LLM per-scene router.

Stateless in v1: `run(input) -> list[SceneNode]` is a pure function of
`(input, tokens, design-tokens)`. No persistence layer.

Contract surface:
    class MyAgent(WorkflowAgent):
        name: str                                       # e.g. "pr_explainer"
        description: str                                # human-readable
        scene_grammar: tuple[SceneKind, ...]            # scenes this workflow emits
        preferred_engines: tuple[Engine, ...]           # deterministic engine order
        review_hints: tuple[str, ...]                   # L1–L5 reviewer hints
        input_contract: type[WorkflowInput]             # input schema class

        def run(self, input: WorkflowInput) -> list[SceneNode]: ...

`pick_engine_for(scene_kind)` resolves which engine renders a given scene
based on `preferred_engines`; this is what the Director uses to bypass the
YAML routing table.
"""

from __future__ import annotations

import abc
from dataclasses import dataclass, field
from typing import Any, ClassVar

from videoforge.engine.ir import Engine, NarrationSpec, SceneKind, SceneNode


class InputValidationError(ValueError):
    """Raised when an input does not satisfy a workflow agent's contract."""


@dataclass(frozen=True)
class WorkflowInput:
    """The standard input envelope passed to every workflow agent's run().

    Attributes:
        content_type: machine-readable identifier, e.g. "pr", "issue",
            "changelog", "hero_intro", "product_promo", "tutorial".
        title: short title for the video; surfaces in the first scene and
            audio narration.
        payload: workflow-specific data (PR diff, issue body, version list,
            product description, etc.). Subclasses may validate keys.
        tts_text: optional pre-written narration text. If omitted, the agent
            derives it from `payload` (e.g. PR summary).
        spring_preset: which spring-tokens preset drives visual flyouts.
            Defaults to "flyout" but subclasses may override per-scene.
    """

    content_type: str
    title: str
    payload: dict[str, Any] = field(default_factory=dict)
    tts_text: str = ""
    spring_preset: str = "flyout"

    def get(self, key: str, default: Any = None) -> Any:
        return self.payload.get(key, default)


class WorkflowAgent(abc.ABC):
    """Abstract base class for every workflow agent persona.

    Subclasses MUST define all five class attributes and implement `run()`.
    `pick_engine_for()` is a concrete helper that resolves an engine choice
    for a given scene kind based on `preferred_engines` and `scene_grammar`.
    """

    # ── Class-level identity (set by subclasses) ──────────────────────────

    name: ClassVar[str] = ""
    description: ClassVar[str] = ""
    scene_grammar: ClassVar[tuple[SceneKind, ...]] = ()
    preferred_engines: ClassVar[tuple[Engine, ...]] = ()
    review_hints: ClassVar[tuple[str, ...]] = ()
    input_contract: ClassVar[type[WorkflowInput]] = WorkflowInput

    # ── Abstract API ─────────────────────────────────────────────────────

    @abc.abstractmethod
    def run(self, input: WorkflowInput) -> list[SceneNode]:
        """Produce a deterministic list of SceneNode objects for the input.

        The output MUST be deterministic given (input, spring_preset) so
        the IR content-hash is stable across runs. The SceneNode narration
        `.source` field MUST be `forced_align` or `exact_synthesis` —
        never `estimated`.
        """
        raise NotImplementedError

    # ── Concrete helpers ─────────────────────────────────────────────────

    def pick_engine_for(self, scene_kind: SceneKind | str) -> Engine:
        """Resolve which engine renders the given scene.

        Resolution order:
            1. If `scene_kind` is in `scene_grammar`, use the corresponding
               engine from `preferred_engines` (index-aligned).
            2. Else, fall back to `preferred_engines[0]`.

        Raises:
            RuntimeError: if `preferred_engines` is empty (subclass
                forgot to declare it).
        """
        if not self.preferred_engines:
            raise RuntimeError(
                f"{type(self).__name__}.preferred_engines is empty — "
                "every workflow agent must declare at least one engine."
            )
        kind = SceneKind(scene_kind) if not isinstance(scene_kind, SceneKind) else scene_kind
        try:
            idx = self.scene_grammar.index(kind)
        except ValueError:
            return self.preferred_engines[0]
        if idx >= len(self.preferred_engines):
            return self.preferred_engines[0]
        return self.preferred_engines[idx]

    def validate_input(self, input: WorkflowInput) -> None:
        """Validate input against this agent's contract.

        Default: asserts `input.content_type` matches a derived key from the
        agent's `name` (PRExplainerAgent → "pr", etc.) and that the input
        contract class matches. Subclasses MAY override for stricter checks.
        """
        if not isinstance(input, self.input_contract):
            raise InputValidationError(
                f"{type(self).__name__}: expected {self.input_contract.__name__}, "
                f"got {type(input).__name__}"
            )
        expected_ct = _content_type_for_agent(self.name)
        if expected_ct and input.content_type != expected_ct:
            raise InputValidationError(
                f"{type(self).__name__}: expected content_type={expected_ct!r}, "
                f"got {input.content_type!r}"
            )

    def narrate(self, text: str) -> NarrationSpec:
        """Build a placeholder NarrationSpec with source='exact_synthesis'.

        Concrete subclasses use this in run() when they know the exact TTS
        text up-front. The forced-alignment pipeline (Phase 1) later
        upgrades the `words` tuple from the synthesized WAV.
        """
        return NarrationSpec(
            text=text,
            words=(),
            source="exact_synthesis",
        )

    # ── Dunder ───────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        return (
            f"<{type(self).__name__} name={self.name!r} "
            f"engines={[e.value for e in self.preferred_engines]} "
            f"kinds={[k.value for k in self.scene_grammar]}>"
        )


def _content_type_for_agent(agent_name: str) -> str:
    """Map agent class name → canonical content_type string.

    Used by the default `validate_input()` to enforce the contract.
    "PRExplainerAgent" → "pr", "IssueExplainerAgent" → "issue", etc.

    Order matters — longer/more-specific substrings are checked first so
    "product_promo" doesn't accidentally match the bare "pr" rule.
    """
    name = agent_name.lower()
    if "product_promo" in name or "promo" in name or "product" in name:
        return "product_promo"
    if "issue" in name:
        return "issue"
    if "changelog" in name:
        return "changelog"
    if "hero" in name:
        return "hero_intro"
    if "tutorial" in name:
        return "tutorial"
    if name.startswith("pr") or "pr_explainer" in name:
        return "pr"
    return ""
