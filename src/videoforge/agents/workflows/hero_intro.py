"""HeroIntroAgent — produces a cinematic hero/intro video."""

from __future__ import annotations

from videoforge.agents.base import WorkflowAgent, WorkflowInput
from videoforge.agents.workflows._scenes import (
    DUR_KINETIC,
    make_scene,
    outro_scene,
    title_scene,
)
from videoforge.engine.ir import Engine, SceneKind, SceneNode


class HeroIntroAgent(WorkflowAgent):
    """Hero/Intro: title → kinetic typography hero → outro.

    Preferred engines: Animotion (title + outro), Hyperframes (kinetic text).
    """

    name = "hero_intro"
    description = "Cinematic intro/hero video with kinetic typography."
    scene_grammar = (SceneKind.TITLE, SceneKind.KINETIC_TEXT, SceneKind.OUTRO)
    preferred_engines = (Engine.HYPERFRAMES, Engine.HYPERFRAMES)
    review_hints = (
        "L1: hero text must be readable on any background",
        "L4: motion must feel cinematic (≥150ms transitions)",
        "L5: typography kerning must be optical, not metric",
    )
    input_contract = WorkflowInput

    def run(self, input: WorkflowInput) -> list[SceneNode]:
        self.validate_input(input)
        hero = input.payload or {}
        brand = hero.get("brand") or input.title
        tagline = hero.get("tagline", "")
        kinetic_lines = hero.get("kinetic_lines") or [brand, tagline or "Welcome"]
        cta = hero.get("cta", "")

        scenes: list[SceneNode] = []

        # 1. TITLE (ANIMOTION — index 0)
        scenes.append(
            title_scene(
                self.name,
                title=brand,
                subtitle=tagline,
                engine=self.pick_engine_for(SceneKind.TITLE),
                spring_preset=input.spring_preset,
            )
        )

        # 2. KINETIC TEXT — series of kinetic typography lines (HYPERFRAMES — index 1)
        for idx, line in enumerate(kinetic_lines):
            scenes.append(
                make_scene(
                    scene_id=f"{self.name}_kinetic_{idx}",
                    kind=SceneKind.KINETIC_TEXT,
                    engine=self.pick_engine_for(SceneKind.KINETIC_TEXT),
                    payload={"text": line, "line_index": idx, "total_lines": len(kinetic_lines)},
                    narration_text=line,
                    duration_frames=DUR_KINETIC,
                    spring_preset=input.spring_preset,
                )
            )

        # 3. OUTRO (ANIMOTION — fallback) — only when a CTA is provided
        if cta:
            scenes.append(
                outro_scene(
                    self.name,
                    call_to_action=cta,
                    engine=self.pick_engine_for(SceneKind.OUTRO),
                    spring_preset=input.spring_preset,
                )
            )

        return scenes
