"""TutorialAgent — produces a step-by-step tutorial video."""

from __future__ import annotations

from videoforge.agents.base import WorkflowAgent, WorkflowInput
from videoforge.agents.workflows._scenes import (
    DUR_BULLETS,
    DUR_CODE,
    make_scene,
    outro_scene,
    title_scene,
)
from videoforge.engine.ir import Engine, SceneKind, SceneNode


class TutorialAgent(WorkflowAgent):
    """Tutorial: title → code walkthrough → bullet steps → outro.

    Preferred engines: Remotion (title + code), Manim (bullets + outro).
    """

    name = "tutorial"
    description = "Step-by-step tutorial video with code and bullets."
    scene_grammar = (
        SceneKind.TITLE,
        SceneKind.CODE,
        SceneKind.BULLETS,
        SceneKind.OUTRO,
    )
    preferred_engines = (Engine.REMOTION, Engine.MANIM)
    review_hints = (
        "L1: step numbers must be prominent and consistent",
        "L2: code must use monospace font",
        "L3: bullet count per scene ≤ 5",
        "L4: step transitions must be in order — no flash-back animations",
    )
    input_contract = WorkflowInput

    def run(self, input: WorkflowInput) -> list[SceneNode]:
        self.validate_input(input)
        tut = input.payload or {}
        topic = tut.get("topic") or input.title
        difficulty = tut.get("difficulty", "beginner")
        code_steps = tut.get("code_steps") or []
        if not code_steps:
            code_steps = [
                {
                    "title": "Step 1",
                    "code": tut.get("code", "# your code here"),
                    "lang": tut.get("lang", "python"),
                }
            ]
        summary_points = tut.get("summary") or [
            "Install the library",
            "Configure your environment",
            "Run the example",
        ]
        cta = tut.get("cta", "Follow for more tutorials →")

        scenes: list[SceneNode] = []

        # 1. TITLE (REMOTION — index 0)
        scenes.append(
            title_scene(
                self.name,
                title=f"How to {topic}",
                subtitle=f"{difficulty.title()} tutorial",
                engine=self.pick_engine_for(SceneKind.TITLE),
                spring_preset=input.spring_preset,
            )
        )

        # 2. CODE — one scene per step (REMOTION — fallback, since index 1 > 1)
        for idx, step in enumerate(code_steps):
            scenes.append(
                make_scene(
                    scene_id=f"{self.name}_code_{idx}",
                    kind=SceneKind.CODE,
                    engine=self.pick_engine_for(SceneKind.CODE),
                    payload={
                        "step": idx + 1,
                        "title": step.get("title", f"Step {idx + 1}"),
                        "code": step.get("code", ""),
                        "lang": step.get("lang", "python"),
                    },
                    narration_text=step.get("title", f"Step {idx + 1}"),
                    duration_frames=DUR_CODE,
                    spring_preset=input.spring_preset,
                )
            )

        # 3. BULLETS — summary (MANIM — fallback, since index 2 > 1)
        scenes.append(
            make_scene(
                scene_id=f"{self.name}_summary",
                kind=SceneKind.BULLETS,
                engine=self.pick_engine_for(SceneKind.BULLETS),
                payload={"points": summary_points},
                narration_text="To recap: " + ". ".join(summary_points),
                duration_frames=DUR_BULLETS,
                spring_preset=input.spring_preset,
            )
        )

        # 4. OUTRO (MANIM — fallback)
        scenes.append(
            outro_scene(
                self.name,
                call_to_action=cta,
                engine=self.pick_engine_for(SceneKind.OUTRO),
                spring_preset=input.spring_preset,
            )
        )

        return scenes
