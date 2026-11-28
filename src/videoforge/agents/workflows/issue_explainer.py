"""IssueExplainerAgent — produces a video explaining a bug or feature issue."""

from __future__ import annotations

from videoforge.agents.base import WorkflowAgent, WorkflowInput
from videoforge.agents.workflows._scenes import (
    DUR_BULLETS,
    DUR_DIFF,
    make_scene,
    outro_scene,
    title_scene,
)
from videoforge.engine.ir import Engine, SceneKind, SceneNode


class IssueExplainerAgent(WorkflowAgent):
    """Issue Explainer: title → bullets (problem/solution) → diagram → outro.

    Preferred engines: Remotion (title), Animotion (bullets + outro), Manim (diagram).
    """

    name = "issue_explainer"
    description = "Explains a bug or feature issue with title, bullets, diagram, and CTA."
    scene_grammar = (
        SceneKind.TITLE,
        SceneKind.BULLETS,
        SceneKind.DIAGRAM,
        SceneKind.OUTRO,
    )
    preferred_engines = (Engine.REMOTION, Engine.ANIMOTION, Engine.MANIM)
    review_hints = (
        "L1: status icon (bug vs feature) must be recognizable",
        "L2: bullet count ≤ 5 per scene",
        "L4: diagram motion should match problem/solution narrative",
    )
    input_contract = WorkflowInput

    def run(self, input: WorkflowInput) -> list[SceneNode]:
        self.validate_input(input)
        issue = input.payload or {}
        title = issue.get("title") or input.title
        issue_type = issue.get("type", "bug")
        labels = issue.get("labels", [])
        problem = issue.get("problem", "")
        solution = issue.get("solution", "")
        diagram_layout = issue.get("diagram_layout", "math_graph")
        cta = issue.get("cta", "Subscribe for more issue deep-dives →")

        scenes: list[SceneNode] = []

        # 1. TITLE (REMOTION — index 0)
        scenes.append(
            title_scene(
                self.name,
                title=title,
                subtitle=f"{issue_type.title()} · {', '.join(labels) if labels else 'no labels'}",
                engine=self.pick_engine_for(SceneKind.TITLE),
                spring_preset=input.spring_preset,
            )
        )

        # 2. BULLETS (ANIMOTION — index 1)
        bullet_points: list[str] = []
        if problem:
            bullet_points.append(f"Problem: {problem}")
        if solution:
            bullet_points.append(f"Solution: {solution}")
        if not bullet_points:
            bullet_points = [issue.get("body", title)]
        scenes.append(
            make_scene(
                scene_id=f"{self.name}_bullets",
                kind=SceneKind.BULLETS,
                engine=self.pick_engine_for(SceneKind.BULLETS),
                payload={"points": bullet_points},
                narration_text=" ".join(bullet_points),
                duration_frames=DUR_BULLETS,
                spring_preset=input.spring_preset,
            )
        )

        # 3. DIAGRAM (MANIM — index 2, math graphs)
        diagram_kind = issue.get("diagram_kind", "graph")
        diagram_nodes = issue.get("diagram_nodes", [{"id": "a"}, {"id": "b"}])
        diagram_edges = issue.get("diagram_edges", [("a", "b")])
        scenes.append(
            make_scene(
                scene_id=f"{self.name}_diagram",
                kind=SceneKind.DIAGRAM,
                engine=self.pick_engine_for(SceneKind.DIAGRAM),
                payload={
                    "layout": diagram_layout,
                    "kind": diagram_kind,
                    "nodes": diagram_nodes,
                    "edges": diagram_edges,
                },
                narration_text="Here is the architecture diagram.",
                duration_frames=DUR_DIFF,
                spring_preset=input.spring_preset,
            )
        )

        # 4. OUTRO (ANIMOTION — fallback, since index 3 > 2)
        scenes.append(
            outro_scene(
                self.name,
                call_to_action=cta,
                engine=self.pick_engine_for(SceneKind.OUTRO),
                spring_preset=input.spring_preset,
            )
        )

        return scenes
