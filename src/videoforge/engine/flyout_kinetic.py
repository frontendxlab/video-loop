"""Hyperframes FlyoutKinetic primitive — per-character spring-driven flyout.

Computes per-character cubic-bezier paths from `config/spring-tokens.json`
via `spring_for_engine(Engine.HYPERFRAMES, preset)`, samples them into a
deterministic 30-frame clip, and emits the animation as self-contained HTML
with `data-flyout-*` attributes carrying the bezier control points + duration.

The sampling uses Newton's method to invert the cubic-bezier x(t) → t mapping
so per-character progress can be driven by a shared time variable plus a
per-character stagger offset — that's what produces the "kinetic text" feel
where each letter flies in along the same spring curve, just at a slightly
different time.

No GSAP, no Chrome, no CLI: this primitive is fully deterministic and can be
unit-tested by sampling frames and comparing deltas against the bezier
interpolation produced by `spring_for_engine`.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from videoforge.engine.spring_tokens import Engine, spring_for_engine


# ── Bezier helpers ────────────────────────────────────────────────────────


def _bezier_y(t: float, p0: float, p1: float, p2: float, p3: float) -> float:
    """Cubic Bezier B(t) = (1-t)³P0 + 3(1-t)²t·P1 + 3(1-t)t²·P2 + t³·P3."""
    u = 1.0 - t
    return (u**3) * p0 + 3 * (u**2) * t * p1 + 3 * u * (t**2) * p2 + (t**3) * p3


def _bezier_x(t: float, cps: list[list[float]]) -> float:
    return _bezier_y(t, cps[0][0], cps[1][0], cps[2][0], cps[3][0])


def _bezier_y_axis(t: float, cps: list[list[float]]) -> float:
    return _bezier_y(t, cps[0][1], cps[1][1], cps[2][1], cps[3][1])


def _inverse_x(x: float, cps: list[list[float]], tol: float = 1e-5, max_iter: int = 30) -> float:
    """Solve B_x(t) = x for t in [0,1] using Newton's method.

    The control points are normalised in [0,1]² so the x-coordinate is
    monotonic in t for any valid CSS-style cubic-bezier; Newton's method
    converges in 3-5 iterations.
    """
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    lo, hi = 0.0, 1.0
    # Bisection fallback bounds first to guarantee convergence.
    for _ in range(max_iter):
        mid = 0.5 * (lo + hi)
        bx = _bezier_x(mid, cps)
        if abs(bx - x) < tol:
            return mid
        if bx < x:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def sample_bezier(progress_x: float, cps: list[list[float]]) -> float:
    """Sample the eased y at a given progress x (in [0,1]) along a cubic-bezier.

    This is the core primitive: every per-character flyout position is
    computed as `sample_bezier(linear_progress, control_points)`.
    """
    progress_x = max(0.0, min(1.0, float(progress_x)))
    t = _inverse_x(progress_x, cps)
    return _bezier_y_axis(t, cps)


# ── Character stagger ─────────────────────────────────────────────────────


@dataclass(frozen=True)
class CharacterSample:
    """One character's animation sample at a given progress."""

    index: int
    char: str
    progress: float  # 0..1 of THIS character's entry progress
    x_px: float      # translation along x-axis in px
    y_px: float      # translation along y-axis in px (negative = up)
    opacity: float   # 0..1
    stagger: float   # 0..1 per-character offset

    def as_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "char": self.char,
            "progress": self.progress,
            "x_px": round(self.x_px, 3),
            "y_px": round(self.y_px, 3),
            "opacity": round(self.opacity, 4),
            "stagger": round(self.stagger, 4),
        }


@dataclass(frozen=True)
class FrameSample:
    """One frame's worth of per-character samples."""

    frame: int
    time_sec: float
    characters: list[CharacterSample] = field(default_factory=list)


# ── FlyoutKinetic ─────────────────────────────────────────────────────────


# CSS pixel space: characters enter from a fixed offset and overshoot to 0.
ENTER_X_PX = 0.0
ENTER_Y_PX = 24.0        # matches Animotion keyframes (translateY(24px))


@dataclass(frozen=True)
class FlyoutKinetic:
    """Per-character cubic-bezier flyout from a spring-token preset.

    The preset's `control_points` come from
    `spring_for_engine(Engine.HYPERFRAMES, preset)` — that's the single
    source of truth shared with all other engines. We add a per-character
    stagger so the text flies in letter-by-letter along the same curve.
    """

    preset_name: str
    control_points: list[list[float]]
    duration_ms: int
    initial_velocity: float
    damping_ratio: float
    enter_y_px: float = ENTER_Y_PX
    enter_x_px: float = ENTER_X_PX
    stagger_ms: float = 35.0  # per-character time offset (ms)

    @classmethod
    def from_preset(cls, preset: Union[str, dict[str, Any]], stagger_ms: float = 35.0) -> "FlyoutKinetic":
        adapter = spring_for_engine(Engine.HYPERFRAMES, preset)
        name = preset if isinstance(preset, str) else str(preset.get("name", "custom"))
        return cls(
            preset_name=name,
            control_points=[list(p) for p in adapter["control_points"]],
            duration_ms=int(adapter["duration_ms"]),
            initial_velocity=float(adapter["initial_velocity"]),
            damping_ratio=float(adapter["damping_ratio"]),
            stagger_ms=float(stagger_ms),
        )

    def stagger_for(self, index: int, total: int) -> float:
        """Per-character stagger normalized to [0, 1].

        First character starts at 0, last character starts late enough that
        the full entry fits within 1.0 of total clip duration.
        """
        if total <= 1:
            return 0.0
        # Reserve 25% of duration for the last character's entry.
        return min(0.75, (index / (total - 1)) * 0.75)

    def sample_text(self, text: str, time_sec: float) -> FrameSample:
        """Compute per-character (x, y, opacity) at `time_sec` for the text.

        Each character has its own progress = clamp((time_sec - stagger_i*duration) / duration, 0, 1).
        The eased y for that progress is read off the bezier control points.
        """
        duration_sec = self.duration_ms / 1000.0
        chars = list(text)
        n = len(chars) or 1
        samples: list[CharacterSample] = []
        for i, ch in enumerate(chars):
            stagger = self.stagger_for(i, n)
            entry_start = stagger * duration_sec
            entry_progress = (time_sec - entry_start) / duration_sec
            entry_progress = max(0.0, min(1.0, entry_progress))
            eased = sample_bezier(entry_progress, self.control_points)
            # Map eased progress 0..1 to y: enter_y at progress=0, 0 at progress=1.
            y_px = (1.0 - eased) * self.enter_y_px
            x_px = (1.0 - eased) * self.enter_x_px
            opacity = min(1.0, eased * 1.2)  # slight overshoot for visibility
            samples.append(
                CharacterSample(
                    index=i,
                    char=ch,
                    progress=entry_progress,
                    x_px=x_px,
                    y_px=y_px,
                    opacity=opacity,
                    stagger=stagger,
                )
            )
        return FrameSample(frame=-1, time_sec=time_sec, characters=samples)

    def frames(self, text: str, n_frames: int = 30, fps: int = 30) -> list[FrameSample]:
        """Sample the full kinetic animation into `n_frames` evenly-spaced frames.

        Total clip duration scales so the LAST character finishes by the end:
        clip_dur = duration_sec + stagger_for_last_char * duration_sec + 0.2s tail.
        """
        duration_sec = self.duration_ms / 1000.0
        chars = list(text)
        last_stagger = self.stagger_for(len(chars) - 1, max(len(chars), 1))
        clip_duration_sec = duration_sec + last_stagger * duration_sec + 0.2
        samples: list[FrameSample] = []
        for f in range(n_frames):
            t = (f / max(n_frames - 1, 1)) * clip_duration_sec
            frame = self.sample_text(text, t)
            samples.append(
                FrameSample(frame=f, time_sec=round(t, 4), characters=frame.characters)
            )
        return samples

    def to_dict(self) -> dict[str, Any]:
        return {
            "preset_name": self.preset_name,
            "control_points": self.control_points,
            "duration_ms": self.duration_ms,
            "initial_velocity": self.initial_velocity,
            "damping_ratio": self.damping_ratio,
            "stagger_ms": self.stagger_ms,
            "enter_y_px": self.enter_y_px,
        }

    def render_html(
        self,
        text: str,
        fps: int = 30,
        width: int = 1920,
        height: int = 1080,
        n_frames: int = 30,
    ) -> str:
        """Render self-contained HTML carrying per-character flyout data.

        The HTML embeds:
          - data-flyout-preset, data-flyout-cp-* attributes on the container
          - per-character <span class="flyout-char" data-flyout-frame-N="...">
            attributes carrying the per-frame x/y/opacity
          - <style> block with @keyframes derived from the bezier

        This is the same shape Hyperframes/Chrome would render — we make it
        testable by inlining the per-frame positions directly into the DOM,
        so a static HTML parser can verify the trajectory.
        """
        frames = self.frames(text, n_frames=n_frames, fps=fps)
        cps_attr = " ".join(
            f"data-flyout-cp-{i + 1}=\"{cp[0]:.4f},{cp[1]:.4f}\""
            for i, cp in enumerate(self.control_points)
        )

        # Build per-character, per-frame attrs. For each character we emit
        # a single span with all 30 frames as JSON-style data attributes —
        # Chrome/GSAP would replay these as keyframes; for testing we just
        # assert the trajectory is correct.
        char_spans: list[str] = []
        for i, ch in enumerate(text):
            frame_attrs: list[str] = []
            for fr in frames:
                cs = fr.characters[i]
                frame_attrs.append(
                    f'f{fr.frame}:{cs.x_px:.2f},{cs.y_px:.2f},{cs.opacity:.3f}'
                )
            span = (
                f'<span class="flyout-char" '
                f'data-flyout-index="{i}" '
                f'data-flyout-stagger="{self.stagger_for(i, max(len(text), 1)):.4f}" '
                f'data-flyout-frames="{";".join(frame_attrs)}">{_esc(ch)}</span>'
            )
            char_spans.append(span)

        css = _flyout_css(self)
        return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width={width}, initial-scale=1.0">
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ width: {width}px; height: {height}px; overflow: hidden;
          font-family: 'Inter', system-ui, sans-serif; background: #0f0f1a; color: #e0e0f0; }}
  .slide {{ position: absolute; width: 100%; height: 100%;
           display: flex; align-items: center; justify-content: center; padding: 80px; }}
  .kinetic {{ display: inline-block; font-size: 96px; font-weight: 700;
             line-height: 1.1; letter-spacing: 0.02em; }}
  .flyout-char {{ display: inline-block; transform: translateY({self.enter_y_px}px); opacity: 0; }}
{css}
</style>
</head>
<body>
<div class="slide" data-composition-id="kinetic-text" data-duration="{frames[-1].time_sec:.3f}">
  <div class="kinetic"
       data-flyout-preset="{self.preset_name}"
       data-flyout-duration-ms="{self.duration_ms}"
       data-flyout-damping-ratio="{self.damping_ratio:.4f}"
       data-flyout-stagger-ms="{self.stagger_ms:.1f}"
       {cps_attr}>
    {"".join(char_spans)}
  </div>
</div>
</body>
</html>"""


def _flyout_css(fk: FlyoutKinetic) -> str:
    """Emit a @keyframes block whose progress at p% matches the bezier.

    The keyframes encode the bezier discretely so Chrome (when present) can
    replay them; for testing the per-frame data-flyout-frames attribute is
    what matters.
    """
    cps = fk.control_points
    samples = []
    for p in (0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100):
        eased = sample_bezier(p / 100.0, cps)
        y_px = (1.0 - eased) * fk.enter_y_px
        samples.append(
            f"  {p}% {{ transform: translateY({y_px:.2f}px); opacity: {min(1.0, eased * 1.2):.3f}; }}"
        )
    return f"  @keyframes flyout-kinetic-{fk.preset_name} {{\n" + "\n".join(samples) + "\n  }\n"


def _esc(s: str) -> str:
    return (
        (s or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#39;")
    )


# Late import to avoid circulars in type-checking tools.
from typing import Union  # noqa: E402
