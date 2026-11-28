"""PRExplainerAgent — produces a video explaining a pull request."""

from __future__ import annotations

from videoforge.agents.base import WorkflowAgent, WorkflowInput
from videoforge.agents.workflows._scenes import (
    DUR_CODE,
    DUR_DIFF,
    make_scene,
    outro_scene,
    title_scene,
)
from videoforge.engine.ir import Engine, SceneKind, SceneNode


class PRExplainerAgent(WorkflowAgent):
    """PR Explainer: title → diff → code highlight → outro.

    Preferred engines: Remotion (for title/diff/code), Animotion (for outro).
    pick_engine_for() falls back to preferred_engines[0] when the scene
    grammar index exceeds the preferred_engines tuple length.
    """

    name = "pr_explainer"
    description = "Explains a pull request with title, diff, code, and CTA."
    scene_grammar = (
        SceneKind.TITLE,
        SceneKind.DIFF,
        SceneKind.CODE,
        SceneKind.OUTRO,
    )
    preferred_engines = (Engine.REMOTION, Engine.ANIMOTION)
    review_hints = (
        "L1: ensure PR title is legible at the chosen font size",
        "L2: diff must fit within scene bounds — truncate or split if too long",
        "L3: code highlighting colors must pass WCAG AA contrast",
    )
    input_contract = WorkflowInput

    def run(self, input: WorkflowInput) -> list[SceneNode]:
        self.validate_input(input)
        pr = input.payload or {}
        title = pr.get("title") or input.title
        author = pr.get("author", "the author")
        diff = pr.get("diff", "")
        files = pr.get("files_changed", 1)
        additions = pr.get("additions", 0)
        deletions = pr.get("deletions", 0)
        code_snippet = pr.get("code_snippet", "")
        code_lang = pr.get("lang", "python")
        cta = pr.get("cta", "Watch more PR breakdowns →")

        scenes: list[SceneNode] = []

        # 1. TITLE (REMOTION — index 0)
        scenes.append(
            title_scene(
                self.name,
                title=title,
                subtitle=f"by {author}",
                engine=self.pick_engine_for(SceneKind.TITLE),
                spring_preset=input.spring_preset,
            )
        )

        # 2. DIFF (REMOTION — fallback, since index 1 > preferred_engines len 2-1=1)
        scenes.append(
            make_scene(
                scene_id=f"{self.name}_diff",
                kind=SceneKind.DIFF,
                engine=self.pick_engine_for(SceneKind.DIFF),
                payload={
                    "diff": diff,
                    "files_changed": files,
                    "additions": additions,
                    "deletions": deletions,
                },
                narration_text=(
                    f"This PR changes {files} file{'s' if files != 1 else ''}, "
                    f"with {additions} additions and {deletions} deletions."
                ),
                duration_frames=DUR_DIFF,
                spring_preset=input.spring_preset,
            )
        )

        # 3. CODE (only when a snippet is provided)
        if code_snippet:
            scenes.append(
                make_scene(
                    scene_id=f"{self.name}_code",
                    kind=SceneKind.CODE,
                    engine=self.pick_engine_for(SceneKind.CODE),
                    payload={"code": code_snippet, "lang": code_lang},
                    narration_text="Here is the highlighted code change.",
                    duration_frames=DUR_CODE,
                    spring_preset=input.spring_preset,
                )
            )

        # 4. OUTRO (ANIMOTION — index 1, when in bounds)
        scenes.append(
            outro_scene(
                self.name,
                call_to_action=cta,
                engine=self.pick_engine_for(SceneKind.OUTRO),
                spring_preset=input.spring_preset,
            )
        )

        return scenes
