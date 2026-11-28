"""ChangelogAgent — produces a video summarizing a release changelog."""

from __future__ import annotations

from videoforge.agents.base import WorkflowAgent, WorkflowInput
from videoforge.agents.workflows._scenes import (
    DUR_BULLETS,
    make_scene,
    outro_scene,
    title_scene,
)
from videoforge.engine.ir import Engine, SceneKind, SceneNode


class ChangelogAgent(WorkflowAgent):
    """Changelog: title → bullets (what's new) → outro.

    Preferred engines: Animotion (title + outro), Hyperframes (bullets — kinetic typography).
    """

    name = "changelog"
    description = "Summarizes a release changelog with title, bullet points, and CTA."
    scene_grammar = (SceneKind.TITLE, SceneKind.BULLETS, SceneKind.OUTRO)
    preferred_engines = (Engine.ANIMOTION, Engine.HYPERFRAMES)
    review_hints = (
        "L1: version number must be prominent",
        "L2: bullet count per scene ≤ 6",
        "L5: typography kerning consistent across release labels",
    )
    input_contract = WorkflowInput

    def run(self, input: WorkflowInput) -> list[SceneNode]:
        self.validate_input(input)
        cl = input.payload or {}
        version = cl.get("version", "v0.0.0")
        release_date = cl.get("release_date", "")
        highlights = cl.get("highlights") or cl.get("changes") or []
        if isinstance(highlights, str):
            highlights = [h.strip("-* ").strip() for h in highlights.splitlines() if h.strip()]
        if not highlights:
            highlights = ["Bug fixes and improvements"]
        cta = cl.get("cta", "Upgrade today →")

        scenes: list[SceneNode] = []

        # 1. TITLE (ANIMOTION — index 0)
        scenes.append(
            title_scene(
                self.name,
                title=f"Release {version}",
                subtitle=release_date,
                engine=self.pick_engine_for(SceneKind.TITLE),
                spring_preset=input.spring_preset,
            )
        )

        # 2. BULLETS (HYPERFRAMES — index 1, kinetic typography)
        scenes.append(
            make_scene(
                scene_id=f"{self.name}_bullets",
                kind=SceneKind.BULLETS,
                engine=self.pick_engine_for(SceneKind.BULLETS),
                payload={"points": highlights, "version": version},
                narration_text=f"Release {version}: " + ", ".join(highlights),
                duration_frames=DUR_BULLETS,
                spring_preset=input.spring_preset,
            )
        )

        # 3. OUTRO (ANIMOTION — fallback, since index 2 > 1)
        scenes.append(
            outro_scene(
                self.name,
                call_to_action=cta,
                engine=self.pick_engine_for(SceneKind.OUTRO),
                spring_preset=input.spring_preset,
            )
        )

        return scenes
