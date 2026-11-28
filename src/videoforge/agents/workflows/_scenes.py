"""Shared scene-building helpers for the production workflow agents.

Each WorkflowAgent's run() constructs deterministic SceneNodes. These helpers
centralize that construction so the agents stay focused on workflow logic
rather than boilerplate.
"""

from __future__ import annotations

import json
from typing import Any

from videoforge.engine.ir import Engine, NarrationSpec, SceneKind, SceneNode


# Standard scene durations in frames (30fps; 1 frame ≈ 33ms).
DUR_TITLE = 90        # 3.0s
DUR_BODY = 120        # 4.0s
DUR_DIFF = 150        # 5.0s
DUR_CODE = 150        # 5.0s
DUR_OUTRO = 75        # 2.5s
DUR_BULLETS = 150     # 5.0s
DUR_KINETIC = 180     # 6.0s


def make_scene(
    scene_id: str,
    kind: SceneKind,
    engine: Engine,
    payload: dict[str, Any],
    narration_text: str,
    duration_frames: int,
    spring_preset: str = "flyout",
) -> SceneNode:
    """Construct a deterministic SceneNode with the canonical shape.

    The payload is JSON-serialized with sort_keys=True so the content_hash
    is stable across runs.
    """
    payload_dict = dict(payload)
    payload_dict.setdefault("spring_preset", spring_preset)
    payload_str = json.dumps(payload_dict, sort_keys=True)
    return SceneNode(
        id=scene_id,
        kind=kind,
        payload=payload_str,
        engine_hint=engine,
        duration_frames=duration_frames,
        narration=NarrationSpec(
            text=narration_text,
            words=(),  # filled by forced-alignment pipeline (Phase 1)
            source="exact_synthesis",
        ),
        overlays=(),
    )


def title_scene(
    agent_name: str,
    title: str,
    subtitle: str,
    engine: Engine,
    spring_preset: str = "flyout",
) -> SceneNode:
    return make_scene(
        scene_id=f"{agent_name}_title",
        kind=SceneKind.TITLE,
        engine=engine,
        payload={"title": title, "subtitle": subtitle},
        narration_text=f"{title}. {subtitle}".strip(". "),
        duration_frames=DUR_TITLE,
        spring_preset=spring_preset,
    )


def outro_scene(
    agent_name: str,
    call_to_action: str,
    engine: Engine,
    spring_preset: str = "flyout",
) -> SceneNode:
    return make_scene(
        scene_id=f"{agent_name}_outro",
        kind=SceneKind.OUTRO,
        engine=engine,
        payload={"cta": call_to_action},
        narration_text=call_to_action,
        duration_frames=DUR_OUTRO,
        spring_preset=spring_preset,
    )
