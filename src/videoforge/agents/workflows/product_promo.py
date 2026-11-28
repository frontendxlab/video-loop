"""ProductPromoAgent — produces a product showcase / promo video."""

from __future__ import annotations

from videoforge.agents.base import WorkflowAgent, WorkflowInput
from videoforge.agents.workflows._scenes import (
    DUR_BODY,
    DUR_BULLETS,
    make_scene,
    outro_scene,
    title_scene,
)
from videoforge.engine.ir import Engine, SceneKind, SceneNode


class ProductPromoAgent(WorkflowAgent):
    """Product Promo: title → promo body → comparison → outro.

    Preferred engines: Remotion (title + promo), Animotion (comparison + outro).
    """

    name = "product_promo"
    description = "Product showcase / promo video."
    scene_grammar = (
        SceneKind.TITLE,
        SceneKind.PROMO,
        SceneKind.COMPARISON,
        SceneKind.OUTRO,
    )
    preferred_engines = (Engine.REMOTION, Engine.ANIMOTION, Engine.HYPERFRAMES)
    review_hints = (
        "L1: brand colors must be applied consistently",
        "L2: product name must be readable at every scene scale",
        "L3: motion must be smooth (no jitter > 5px)",
        "L5: typography hierarchy clear (title > body > caption)",
    )
    input_contract = WorkflowInput

    def run(self, input: WorkflowInput) -> list[SceneNode]:
        self.validate_input(input)
        promo = input.payload or {}
        product = promo.get("product") or input.title
        tagline = promo.get("tagline", "")
        features = promo.get("features") or []
        if isinstance(features, str):
            features = [f.strip("-* ").strip() for f in features.splitlines() if f.strip()]
        if not features:
            features = ["Fast", "Reliable", "Beautiful"]
        comparison_pairs = promo.get("comparison_pairs") or [
            ("Before", "After"),
            ("Them", "Us"),
        ]
        cta = promo.get("cta", "Try it today →")

        scenes: list[SceneNode] = []

        # 1. TITLE (REMOTION — index 0)
        scenes.append(
            title_scene(
                self.name,
                title=product,
                subtitle=tagline,
                engine=self.pick_engine_for(SceneKind.TITLE),
                spring_preset=input.spring_preset,
            )
        )

        # 2. PROMO (REMOTION — fallback, since index 1 > 1)
        scenes.append(
            make_scene(
                scene_id=f"{self.name}_promo",
                kind=SceneKind.PROMO,
                engine=self.pick_engine_for(SceneKind.PROMO),
                payload={"product": product, "features": features},
                narration_text=f"{product}. " + ", ".join(features),
                duration_frames=DUR_BODY,
                spring_preset=input.spring_preset,
            )
        )

        # 3. COMPARISON (ANIMOTION — fallback)
        scenes.append(
            make_scene(
                scene_id=f"{self.name}_comparison",
                kind=SceneKind.COMPARISON,
                engine=self.pick_engine_for(SceneKind.COMPARISON),
                payload={"pairs": comparison_pairs},
                narration_text="See the difference.",
                duration_frames=DUR_BULLETS,
                spring_preset=input.spring_preset,
            )
        )

        # 4. OUTRO (ANIMOTION — fallback)
        scenes.append(
            outro_scene(
                self.name,
                call_to_action=cta,
                engine=self.pick_engine_for(SceneKind.OUTRO),
                spring_preset=input.spring_preset,
            )
        )

        return scenes
