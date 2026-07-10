"""Timeline manager — frame-accurate scene layout for 10-minute video.

Assigns sceneStartFrame, validates total = 18000, syncs audio with video.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from videoforge.engine.models import (
    AudioTrack,
    SceneDefinition,
    SceneType,
    VideoDefinition,
    WordTiming,
)

FPS = 30
TOTAL_FRAMES = 18000  # 10 minutes @ 30fps
TOTAL_MS = 600_000.0  # 10 minutes in ms


@dataclass
class SceneFrameInfo:
    """Per-scene frame accounting."""
    index: int
    duration_frames: int
    start_frame: int
    end_frame: int
    duration_ms: float
    narration_end_ms: float
    narration_fits: bool
    transition_in: dict[str, Any] | None = None
    transition_out: dict[str, Any] | None = None


@dataclass
class TimelineValidation:
    """Validation result for a complete timeline."""
    valid: bool
    total_frames: int
    expected_frames: int
    remaining_frames: int
    scene_count: int
    scenes: list[SceneFrameInfo] = field(default_factory=list)
    narration_issues: list[str] = field(default_factory=list)
    frame_issues: list[str] = field(default_factory=list)


class TimelineManager:
    """Frame-accurate timeline builder and validator.

    Usage:
        manager = TimelineManager.from_scenes_json("scenes.json")
        validation = manager.validate()
        if not validation.valid:
            manager.repair()
    """

    def __init__(
        self,
        scenes: list[SceneDefinition],
        transitions: list[dict[str, Any]] | None = None,
        fps: int = FPS,
        total_frames: int = TOTAL_FRAMES,
    ):
        self.scenes = scenes
        self.transitions = transitions or []
        self.fps = fps
        self.total_frames = total_frames

    # ──────────────────────────────────────────────
    # factories
    # ──────────────────────────────────────────────

    @classmethod
    def from_scenes_json(cls, path: str | Path) -> TimelineManager:
        """Load timeline from scenes.json file.

        Supports two formats:
        - List of scene dicts (flat)
        - Dict with "meta", "scenes", "transitions" keys
        """
        data = json.loads(Path(path).read_text())
        if isinstance(data, list):
            scenes = _parse_scene_defs(data)
            return cls(scenes, fps=FPS, total_frames=TOTAL_FRAMES)
        meta = data.get("meta", {})
        fps = meta.get("fps", FPS)
        total = meta.get("total_frames", TOTAL_FRAMES)
        transitions = data.get("transitions", [])
        scenes = _parse_scene_defs(data.get("scenes", []))
        return cls(scenes, transitions=transitions, fps=fps, total_frames=total)

    @classmethod
    def from_video_definition(cls, video_def: VideoDefinition) -> TimelineManager:
        """Build from VideoDefinition (already has sceneStartFrame)."""
        return cls(
            scenes=list(video_def.scenes),
            fps=video_def.fps,
            total_frames=video_def.total_frames(),
        )

    @classmethod
    def from_scene_dicts(
        cls,
        scene_dicts: list[dict[str, Any]],
        fps: int = FPS,
        total_frames: int = TOTAL_FRAMES,
    ) -> TimelineManager:
        """Build from raw dicts (e.g. from orchestrator pipeline)."""
        scenes = _parse_scene_defs(scene_dicts)
        return cls(scenes, fps=fps, total_frames=total_frames)

    # ──────────────────────────────────────────────
    # frame assignment
    # ──────────────────────────────────────────────

    def assign_start_frames(self) -> TimelineManager:
        """Assign sequential sceneStartFrame to all scenes.

        Each scene gets start_frame = cumulative sum of previous durations.
        """
        offset = 0
        for scene in self.scenes:
            scene.sceneStartFrame = offset
            offset += scene.duration
        return self

    def _validate_start_frames_assigned(self) -> None:
        if any(s.sceneStartFrame == 0 for s in self.scenes[1:]):
            self.assign_start_frames()

    # ──────────────────────────────────────────────
    # validation
    # ──────────────────────────────────────────────

    def validate(self) -> TimelineValidation:
        """Run all timeline checks: frame total, narration sync, transitions."""
        self._validate_start_frames_assigned()

        total = sum(s.duration for s in self.scenes)
        remaining = self.total_frames - total

        # Build per-scene frame info
        scenes_info: list[SceneFrameInfo] = []
        for i, scene in enumerate(self.scenes):
            dur_ms = (scene.duration / self.fps) * 1000.0
            last_word_end = _last_word_end_ms(scene.wordTimestamps)
            scenes_info.append(SceneFrameInfo(
                index=i,
                duration_frames=scene.duration,
                start_frame=scene.sceneStartFrame,
                end_frame=scene.sceneStartFrame + scene.duration,
                duration_ms=dur_ms,
                narration_end_ms=last_word_end,
                narration_fits=last_word_end <= dur_ms,
            ))

        # Narration issues
        narration_issues: list[str] = []
        for info in scenes_info:
            if not info.narration_fits:
                overflow = info.narration_end_ms - info.duration_ms
                narration_issues.append(
                    f"Scene {info.index}: narration ends {overflow:.0f}ms "
                    f"past scene end ({info.narration_end_ms:.0f}ms > "
                    f"{info.duration_ms:.0f}ms)"
                )

        # Frame total issues
        frame_issues: list[str] = []
        if total != self.total_frames:
            frame_issues.append(
                f"Total frames {total} != expected {self.total_frames} "
                f"(diff {remaining})"
            )

        # Zero-duration scenes
        for i, s in enumerate(self.scenes):
            if s.duration < 1:
                frame_issues.append(
                    f"Scene {i}: duration {s.duration} — must be ≥ 1"
                )

        # Check transitions respect scene boundaries
        for t in self.transitions:
            t_from = t.get("from", -1)
            t_dur = t.get("duration_frames", 0)
            t_to = t.get("to", -1)
            if 0 <= t_from < len(self.scenes):
                scene = self.scenes[t_from]
                if t_dur > scene.duration:
                    frame_issues.append(
                        f"Transition {t_from}→{t_to}: duration {t_dur} > "
                        f"scene {t_from} duration {scene.duration}"
                    )

        valid = len(narration_issues) == 0 and len(frame_issues) == 0

        return TimelineValidation(
            valid=valid,
            total_frames=total,
            expected_frames=self.total_frames,
            remaining_frames=remaining,
            scene_count=len(self.scenes),
            scenes=scenes_info,
            narration_issues=narration_issues,
            frame_issues=frame_issues,
        )

    # ──────────────────────────────────────────────
    # repair
    # ──────────────────────────────────────────────

    def repair(self) -> list[str]:
        """Auto-fix timeline to meet 18000-frame target.

        Strategies:
        1. Fix narration overflow first (protect those scenes from shrink).
        2. Distribute remaining frame diff across non-protected scenes.
        3. If under target, pad proportionally.

        Returns: list of repair actions taken.
        """
        self._validate_start_frames_assigned()
        actions: list[str] = []
        protected: set[int] = set()

        # Phase 1: fix narration overflow — extend scenes where narration doesn't fit
        for i, scene in enumerate(self.scenes):
            dur_ms = (scene.duration / self.fps) * 1000.0
            last_word_end = _last_word_end_ms(scene.wordTimestamps)
            if last_word_end > dur_ms:
                needed_frames = int((last_word_end / 1000.0) * self.fps) + 2  # 2-frame pad
                if needed_frames > scene.duration:
                    extra = needed_frames - scene.duration
                    scene.duration = needed_frames
                    protected.add(i)
                    actions.append(
                        f"Scene {i}: extended by {extra} frames to fit narration "
                        f"({scene.duration - extra} → {scene.duration})"
                    )

        # Phase 2: fix total frame count
        total = sum(s.duration for s in self.scenes)
        diff = self.total_frames - total

        if diff > 0:
            self._distribute_frames(diff, actions, "added")
        elif diff < 0:
            self._distribute_frames(abs(diff), actions, "removed", protected)

        self.assign_start_frames()
        return actions

    def _distribute_frames(
        self,
        amount: int,
        actions: list[str],
        verb: str,
        protected: set[int] | None = None,
    ) -> None:
        """Distribute frame amount across scenes proportionally to duration.

        When removing (verb="removed"), protected scenes are skipped.
        """
        protected = protected or set()
        total = sum(s.duration for s in self.scenes)
        if total == 0:
            return

        removing = verb == "removed"
        remaining = amount
        threshold = 2 if removing else 1  # keep 2 frames min when removing

        # Sort by duration descending so largest scenes absorb most change
        indexed = sorted(
            enumerate(self.scenes),
            key=lambda x: x[1].duration,
            reverse=True,
        )

        for idx, scene in indexed:
            if remaining <= 0:
                break
            if removing and idx in protected:
                continue  # never shrink narration-fixed scenes
            # Proportion of total
            share = max(1, int(scene.duration / total * amount))
            take = min(remaining, share)
            if removing:
                take = min(take, scene.duration - threshold)
                if take <= 0:
                    continue
            scene.duration += -take if removing else take
            remaining -= take
            actions.append(
                f"Scene {idx}: {verb} {take} frames "
                f"(now {scene.duration})"
            )

        # If still remaining, dump on last non-protected scene
        if remaining > 0:
            if removing:
                for idx in range(len(self.scenes) - 1, -1, -1):
                    if idx not in protected:
                        take = min(remaining, self.scenes[idx].duration - threshold)
                        if take > 0:
                            self.scenes[idx].duration -= take
                            actions.append(
                                f"Scene {idx}: {verb} {take} frames (now {self.scenes[idx].duration})"
                            )
                            remaining -= take
                        break
            else:
                self.scenes[-1].duration += remaining
                actions.append(
                    f"Scene {len(self.scenes)-1}: {verb} {remaining} frames "
                    f"(now {self.scenes[-1].duration})"
                )

    def _has_narration_overflow(self) -> bool:
        for scene in self.scenes:
            dur_ms = (scene.duration / self.fps) * 1000.0
            if _last_word_end_ms(scene.wordTimestamps) > dur_ms:
                return True
        return False

    # ──────────────────────────────────────────────
    # audio sync helpers
    # ──────────────────────────────────────────────

    def audio_tracks(self) -> list[AudioTrack]:
        """Build AudioTrack list from scenes with narration."""
        self._validate_start_frames_assigned()
        tracks: list[AudioTrack] = []
        for scene in self.scenes:
            if scene.wordTimestamps:
                dur_ms = scene.wordTimestamps[-1].endMs - scene.wordTimestamps[0].startMs
                dur_frames = int((dur_ms / 1000.0) * self.fps) + 1
                tracks.append(AudioTrack(
                    src="",  # caller fills in src path
                    startFrame=scene.sceneStartFrame,
                    durationFrames=dur_frames,
                ))
        return tracks

    def word_timing_sync(
        self,
        words: list[WordTiming],
        scene_start_frame: int,
    ) -> dict[str, Any]:
        """Map word timings to frame positions for a single scene.

        Returns dict with per-word frame info for renderer.
        """
        sync_data = []
        for w in words:
            start_frame = scene_start_frame + _ms_to_frame(w.startMs, self.fps)
            end_frame = scene_start_frame + _ms_to_frame(w.endMs, self.fps)
            sync_data.append({
                "text": w.text,
                "startMs": w.startMs,
                "endMs": w.endMs,
                "startFrame": start_frame,
                "endFrame": end_frame,
                "durationFrames": end_frame - start_frame,
            })
        return {"words": sync_data}

    # ──────────────────────────────────────────────
    # export
    # ──────────────────────────────────────────────

    def to_scene_dicts(self) -> list[dict[str, Any]]:
        """Export scenes as list of dicts (compatible with scenes.json format)."""
        self._validate_start_frames_assigned()
        result = []
        for i, scene in enumerate(self.scenes):
            d: dict[str, Any] = {
                "index": i,
                "type": scene.type.value,
                "duration_frames": scene.duration,
                "start_frame": scene.sceneStartFrame,
            }
            if scene.title:
                d["title"] = scene.title
            if scene.subtitle:
                d["subtitle"] = scene.subtitle
            if scene.text:
                d["text"] = scene.text
            if scene.code:
                d["code"] = scene.code
                d["lang"] = scene.lang
            if scene.points:
                d["points"] = scene.points
            if scene.caption:
                d["caption"] = scene.caption
            if scene.cta:
                d["cta"] = scene.cta
            if scene.src:
                d["src"] = scene.src
            if scene.highlightLines:
                d["highlightLines"] = scene.highlightLines
            if scene.wordTimestamps:
                d["wordTimestamps"] = [
                    {"text": w.text, "startMs": w.startMs, "endMs": w.endMs}
                    for w in scene.wordTimestamps
                ]
            result.append(d)
        return result

    def to_video_definition(
        self,
        title: str = "Video",
        voice: str = "alba",
        width: int = 1920,
        height: int = 1080,
        **style_kwargs: Any,
    ) -> VideoDefinition:
        """Build VideoDefinition from current timeline state."""
        self._validate_start_frames_assigned()
        captions: list[WordTiming] = []
        for s in self.scenes:
            captions.extend(s.wordTimestamps)
        return VideoDefinition(
            title=title,
            scenes=list(self.scenes),
            audioTracks=self.audio_tracks(),
            captions=captions,
            voice=voice,
            fps=self.fps,
            width=width,
            height=height,
            **style_kwargs,
        )

    def summary(self) -> str:
        """Human-readable timeline summary."""
        self._validate_start_frames_assigned()
        lines = [f"Timeline: {self.total_frames} frames @ {self.fps}fps = {self.total_frames // (self.fps * 60)}min"]
        lines.append(f"Scenes: {len(self.scenes)}")
        total = sum(s.duration for s in self.scenes)
        lines.append(f"Total: {total} frames (target {self.total_frames}, diff {self.total_frames - total})")
        lines.append("")
        lines.append(f"{'#':>3}  {'Type':<20} {'Frames':>6}  {'Start':>6}  {'End':>6}  {'Narration':>10}")
        lines.append("-" * 65)
        for i, s in enumerate(self.scenes):
            dur_ms = (s.duration / self.fps) * 1000.0
            n_end = _last_word_end_ms(s.wordTimestamps)
            ok = "✓" if n_end <= dur_ms else "✗"
            lines.append(
                f"{i:>3}  {s.type.value:<20} {s.duration:>6}  "
                f"{s.sceneStartFrame:>6}  {s.sceneStartFrame + s.duration:>6}  "
                f"{n_end:>8.0f}ms {ok}"
            )
        lines.append("")
        val = self.validate()
        if val.valid:
            lines.append("✓ All checks passed")
        else:
            for issue in val.frame_issues + val.narration_issues:
                lines.append(f"✗ {issue}")
        return "\n".join(lines)


# ──────────────────────────────────────────────
# internal helpers
# ──────────────────────────────────────────────


def _parse_scene_defs(dicts: list[dict[str, Any]]) -> list[SceneDefinition]:
    """Parse a list of scene dicts into SceneDefinition list."""
    scenes: list[SceneDefinition] = []
    for d in dicts:
        # sceneStartFrame: prefer explicit, fallback to 0
        start = d.get("start_frame", d.get("sceneStartFrame", 0))
        scene = SceneDefinition(
            type=SceneType(d.get("type", "title")),
            duration=d.get("duration", d.get("duration_frames", 180)),
            title=d.get("title", ""),
            subtitle=d.get("subtitle", ""),
            text=d.get("text", ""),
            code=d.get("code", ""),
            lang=d.get("lang", ""),
            points=d.get("points", []),
            caption=d.get("caption", ""),
            cta=d.get("cta", ""),
            src=d.get("src", ""),
            wordTimestamps=[
                WordTiming(**w) for w in d.get("wordTimestamps", d.get("wordTimings", []))
            ],
            sceneStartFrame=start,
            highlightLines=d.get("highlightLines", []),
            renderer=d.get("renderer", "remotion"),
        )
        scenes.append(scene)
    return scenes


def _last_word_end_ms(timings: list[WordTiming]) -> float:
    """Return endMs of last word, or 0 if no timing data."""
    if not timings:
        return 0.0
    return timings[-1].endMs


def _ms_to_frame(ms: float, fps: int) -> int:
    """Convert milliseconds to frame number."""
    return int(ms / 1000 * fps)
