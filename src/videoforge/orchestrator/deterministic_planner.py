"""Deterministic scene planner — 90% rule-based, 10% AI.

Converts content segments into precise scene graph with exact frame counts.
Total always sums to exactly 18000 frames (10 min @ 30fps).

Key properties:
  - Scene kind detection via type label or content pattern matching
  - Base durations per scene kind, rebalanced to hit frame budget exactly
  - Animation type assignment per kind (first/last scenes get fade in/out)
  - Output format compatible with existing pipeline ScenePlanner output
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from videoforge.engine.ir import Engine, SceneKind

# ── Constants ─────────────────────────────────────────────────────

FPS = 30
TOTAL_FRAMES = 18_000  # 10 min @ 30 fps
MIN_FRAMES = 15        # 0.5 s floor per scene

# SceneKind → (base_frames, animation_type)
# Base frames chosen as reasonable display time for each scene type.
SCENE_PROFILE: dict[SceneKind, tuple[int, str]] = {
    SceneKind.TITLE:              (150, "fade_in_title"),
    SceneKind.CODE:               (300, "typewriter_code"),
    SceneKind.DIFF:               (240, "diff_highlight"),
    SceneKind.BULLETS:            (240, "stagger_fade"),
    SceneKind.DIAGRAM:            (300, "draw_diagram"),
    SceneKind.CHART:              (240, "grow_chart"),
    SceneKind.TIMELINE:           (180, "progressive_reveal"),
    SceneKind.MAP3D:              (300, "orbit_camera"),
    SceneKind.MAP_GEO:            (240, "zoom_to_location"),
    SceneKind.COMPARISON:         (300, "side_by_side"),
    SceneKind.QUOTE:              (180, "typewriter_quote"),
    SceneKind.OUTRO:              (150, "fade_out"),
    SceneKind.MINDMAP:            (300, "expand_branches"),
    SceneKind.DUAL_CHART:         (300, "dual_grow"),
    SceneKind.THREE_SCENE:        (240, "three_d_rotate"),
    SceneKind.SCREENFLOW:         (360, "screen_transition"),
    SceneKind.OVERLAY_CTA:        (180, "slide_up_cta"),
    SceneKind.AUDIO_REACTIVE:     (240, "audio_pulse"),
    SceneKind.DOCUMENT_HIGHLIGHT: (240, "highlight_scroll"),
    SceneKind.SVG_MORPH:          (240, "morph_path"),
    SceneKind.KINETIC_TEXT:       (180, "kinetic_type"),
    SceneKind.CANVAS_COMPOSITE:   (300, "canvas_layers"),
    SceneKind.REAL_ESTATE:        (240, "pan_scan"),
    SceneKind.PROMO:              (240, "cinematic_reveal"),
}

# String type aliases → SceneKind (for user-facing type labels)
TYPE_ALIASES: dict[str, SceneKind] = {
    "title":               SceneKind.TITLE,
    "code":                SceneKind.CODE,
    "diff":                SceneKind.DIFF,
    "bullets":             SceneKind.BULLETS,
    "bullet":              SceneKind.BULLETS,
    "diagram":             SceneKind.DIAGRAM,
    "chart":               SceneKind.CHART,
    "timeline":            SceneKind.TIMELINE,
    "map":                 SceneKind.MAP_GEO,
    "map-geo":             SceneKind.MAP_GEO,
    "comparison":          SceneKind.COMPARISON,
    "quote":               SceneKind.QUOTE,
    "outro":               SceneKind.OUTRO,
    "mindmap":             SceneKind.MINDMAP,
    "dual-chart":          SceneKind.DUAL_CHART,
    "three-scene":         SceneKind.THREE_SCENE,
    "screenflow":          SceneKind.SCREENFLOW,
    "overlay-cta":         SceneKind.OVERLAY_CTA,
    "cta":                 SceneKind.OVERLAY_CTA,
    "svg-morph":           SceneKind.SVG_MORPH,
    "kinetic-text":        SceneKind.KINETIC_TEXT,
    "canvas-composite":    SceneKind.CANVAS_COMPOSITE,
    "real-estate":         SceneKind.REAL_ESTATE,
    "promo":               SceneKind.PROMO,
}

# Content text patterns → SceneKind (fallback when no type label)
PATTERN_RULES: list[tuple[re.Pattern, SceneKind]] = [
    (re.compile(r"(?i)\btitle\b|\bintro\b|\bwelcome\b"),          SceneKind.TITLE),
    (re.compile(r"(?i)\bcode\b|```"),                              SceneKind.CODE),
    (re.compile(r"(?i)\bdiff\b|\bpatch\b|\bchange"),               SceneKind.DIFF),
    (re.compile(r"(?i)\bbullet(s|ed)?\b|\blist\b"),                SceneKind.BULLETS),
    (re.compile(r"(?i)\bdiagram\b|\bschema\b|\bflowchart\b"),      SceneKind.DIAGRAM),
    (re.compile(r"(?i)\bchart\b|\bgraph\b|\bplot\b"),              SceneKind.CHART),
    (re.compile(r"(?i)\btimeline\b|\bsequence\b"),                 SceneKind.TIMELINE),
    (re.compile(r"(?i)\blocation\b|\bgeo"),                        SceneKind.MAP_GEO),
    (re.compile(r"(?i)\bcompare\b|\bversus\b|\bvs\b|\bcontrast\b"), SceneKind.COMPARISON),
    (re.compile(r"(?i)\bquote\b|\bcite\b|\btestimonial\b"),        SceneKind.QUOTE),
    (re.compile(r"(?i)\bmindmap\b"),                               SceneKind.MINDMAP),
    (re.compile(r"(?i)\bdemo\b|\btutorial\b"),                     SceneKind.SCREENFLOW),
    (re.compile(r"(?i)\bcta\b|\bcall.to.action\b|\bsubscribe\b"),  SceneKind.OVERLAY_CTA),
    (re.compile(r"(?i)\bpromo\b|\bpromotion\b|\badvertisement\b"), SceneKind.PROMO),
    (re.compile(r"(?i)\boutro\b|\bend\b|\bconclusion\b|\bsummary\b"), SceneKind.OUTRO),
]


@dataclass
class ScenePlan:
    """Intermediate representation of a planned scene."""
    kind: SceneKind
    title: str
    text: str
    duration_frames: int = 0
    animation_type: str = "stagger_fade"
    engine_hint: Engine = Engine.REMOTION


class DeterministicPlanner:
    """90% deterministic scene planner with exact frame accounting.

    Usage:
        planner = DeterministicPlanner()
        plan = planner.plan(content_segments, title="My Video")
        # plan["scenes"] contains all scenes with exact frame counts
        # sum(s["duration_frames"] for s in plan["scenes"]) == 18000
    """

    def plan(
        self,
        content: list[dict[str, Any]],
        title: str = "Untitled",
        fps: int = FPS,
    ) -> dict[str, Any]:
        """Convert content segments into precise scene plan.

        Args:
            content: List of segment dicts, each with optional keys:
                type | scene_type: Scene kind label (see TYPE_ALIASES)
                title | heading:   Scene title
                text:              Scene body text
            title: Video title (used when content is empty).
            fps:   Frames per second (default 30).

        Returns:
            Scene plan dict compatible with existing pipeline format.
            Guarantees sum(scenes[].duration_frames) == TOTAL_FRAMES.
        """
        if not content:
            content = [{"type": "title", "title": title, "text": title}]

        scenes = self._build_scenes(content)
        self._assign_animation_types(scenes)
        self._assign_frames(scenes)

        planned: list[dict[str, Any]] = []
        current_frame = 0
        for i, s in enumerate(scenes):
            planned.append({
                "id": i + 1,
                "type": s.kind.value,
                "duration_frames": s.duration_frames,
                "start_frame": current_frame,
                "title": s.title,
                "text": s.text,
                "animation_type": s.animation_type,
                "engine_hint": s.engine_hint.value,
            })
            current_frame += s.duration_frames

        return {
            "version": 2,
            "deterministic": True,
            "video_type": "DETERMINISTIC",
            "fps": fps,
            "resolution": [1920, 1080],
            "scenes": planned,
        }

    def detect_kind(self, text: str, seg_type: str | None = None) -> SceneKind:
        """Detect scene kind from type label or text content.

        Priority: TYPE_ALIASES match > PATTERN_RULES match > BULLETS default.
        """
        if seg_type:
            # Direct enum value match
            try:
                return SceneKind(seg_type)
            except ValueError:
                pass
            # Type alias lookup
            lower = seg_type.lower().replace("_", "-")
            if lower in TYPE_ALIASES:
                return TYPE_ALIASES[lower]

        # Content pattern fallback
        for pattern, kind in PATTERN_RULES:
            if pattern.search(text):
                return kind

        return SceneKind.BULLETS

    # ── Internal helpers ──────────────────────────────────────────

    def _build_scenes(self, content: list[dict[str, Any]]) -> list[ScenePlan]:
        scenes: list[ScenePlan] = []
        for segment in content:
            seg_type = segment.get("type") or segment.get("scene_type")
            text = segment.get("text", "")
            kind = self.detect_kind(text, seg_type)
            title = segment.get("title") or segment.get("heading") or f"Scene {len(scenes) + 1}"
            scenes.append(ScenePlan(kind=kind, title=title, text=text))
        return scenes

    def _assign_animation_types(self, scenes: list[ScenePlan]) -> None:
        for i, s in enumerate(scenes):
            if i == 0:
                s.animation_type = "fade_in"
            elif i == len(scenes) - 1:
                s.animation_type = "fade_out"
            else:
                _, anim = SCENE_PROFILE.get(s.kind, (180, "stagger_fade"))
                s.animation_type = anim

    def _assign_frames(self, scenes: list[ScenePlan]) -> None:
        """Assign exact frame counts summing to TOTAL_FRAMES."""
        if not scenes:
            return

        # Stage 1: Apply base frame counts per scene kind
        for s in scenes:
            base, _ = SCENE_PROFILE.get(s.kind, (180, "stagger_fade"))
            s.duration_frames = max(base, MIN_FRAMES)

        # Stage 2: Rebalance to hit TOTAL_FRAMES exactly
        current = sum(s.duration_frames for s in scenes)
        delta = TOTAL_FRAMES - current

        if delta > 0:
            self._distribute_surplus(scenes, delta)
        elif delta < 0:
            self._distribute_deficit(scenes, -delta)

    def _distribute_surplus(self, scenes: list[ScenePlan], surplus: int) -> None:
        """Add extra frames round-robin from last scene backward."""
        idx = len(scenes) - 1
        for _ in range(surplus):
            scenes[idx].duration_frames += 1
            idx = (idx - 1) % len(scenes)

    def _distribute_deficit(self, scenes: list[ScenePlan], deficit: int) -> None:
        """Remove frames from longest scenes first."""
        indexed = sorted(
            [(i, s) for i, s in enumerate(scenes)],
            key=lambda x: x[1].duration_frames,
            reverse=True,
        )
        removed = 0
        for _orig_idx, s in indexed:
            if removed >= deficit:
                break
            can_remove = min(deficit - removed, s.duration_frames - MIN_FRAMES)
            if can_remove > 0:
                s.duration_frames -= can_remove
                removed += can_remove
