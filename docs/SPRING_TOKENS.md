# Spring Tokens — Motion Contract Across All Engines

VideoForge renders the same motion across **four** engines:

| Engine | Where it's used |
| --- | --- |
| **Remotion** | React/composition-based renders (title cards, bullet scenes, image cards) |
| **Manim** | Math/chart/timeline/graph scenes (rate-function driven) |
| **Animotion** | HTML/CSS animation frames (cubic-bezier + keyframes) |
| **Hyperframes** | Kinetic text reveals (cubic-bezier control points along a path) |

Without a shared contract, each engine would invent its own easing — every engine
ends up with subtly different motion for "the same flyout," and the assembled MP4
suffers motion drift between cuts.  Spring tokens are the single source of truth:

* `config/spring-tokens.json` — the **token file**, validated by
  `config/spring_tokens_schema.json` (JSON-Schema draft-07, `additionalProperties: false`).
* `src/videoforge/engine/spring_tokens.py` — the **loader + per-engine adapter**.
* `tests/engine/test_spring_tokens_loaded.py` — every (preset × engine) combination
  must produce a valid adapter payload (47 tests).

This document is the canonical reference for **how the token fields map to each
engine's native animation API**.  Read it before tuning motion or adding a preset.


## Token schema

Every preset in `config/spring-tokens.json` has these fields:

| Field | Type | Range | Meaning |
| --- | --- | --- | --- |
| `mass` | float | `0 < m ≤ 100` | Inertial mass of the moving element. Higher = more sluggish. |
| `damping` | float | `0 < c ≤ 100` | Velocity-decay coefficient. Higher = less bouncy. |
| `stiffness` | float | `0 < k ≤ 1000` | Spring constant. Higher = faster snap. |
| `initialVelocity` | float | `-100 ≤ v₀ ≤ 100` | Initial push before damping takes over. `0` = start from rest. |
| `description` | string | — | Human-readable intent (used by tooling, not by adapters). |

The derived quantity every engine consumes is the **damping ratio**:

```
ζ = damping / (2 · √(mass · stiffness))
```

| ζ range | Character | Manim rate function |
| --- | --- | --- |
| `ζ < 0.5` | Under-damped, visible overshoot | `ease_out_back` |
| `0.5 ≤ ζ < 1.0` | Light overshoot, smooth settle | `ease_out_cubic` |
| `1.0 ≤ ζ < 1.5` | Near-critical, smooth | `smooth` |
| `ζ ≥ 1.5` | Over-damped, slow approach | `ease_out_quart` |

The Manim rate function mapping is **deterministic** — same tokens always produce the
same `rate_func_name`.  Animotion and Hyperframes compute equivalent cubic-bezier
curves from the same ζ so the four engines stay in motion lock-step.


## Presets

| Preset | mass | damping | stiffness | initialVelocity | ζ | Rate function | Intended use |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| `flyout` | 1.0 | 12 | 110 | 0 | 0.5721 | `ease_out_cubic` | Default content flyout — bullets, code lines, image cards |
| `pop`    | 0.5 |  8 | 220 | 3 | 0.3814 | `ease_out_back`  | Snappy punch with brief overshoot — callouts, highlight tags |
| `glide`  | 1.0 | 22 |  90 | 0 | 1.1595 | `smooth`         | Smooth no-overshoot motion — captions, body text, calm camera |
| `hero`   | 2.0 | 14 |  75 | 1 | 0.5715 | `ease_out_cubic` | Cinematic entrance with momentum — title cards, hero compositions |


## Per-engine mapping

The adapter signature is `spring_for_engine(engine, preset)` — `engine` is one of
`"remotion" | "manim" | "animotion" | "hyperframes"` (or the `Engine` enum), and
`preset` is either a preset name string or a raw preset dict.

### Remotion → `@remotion/spring`

Remotion has native spring physics, so the preset values pass through directly. The
adapter adds `overshootClamping: false` so under-damped presets can actually overshoot.

```ts
import { spring, useCurrentFrame, useVideoConfig } from "remotion";

const frame = useCurrentFrame();
const { fps } = useVideoConfig();
const tokens = springForEngine("remotion", "flyout");
// → { mass: 1.0, damping: 12, stiffness: 110, initialVelocity: 0, overshootClamping: false }

const progress = spring({
  frame,
  fps,
  config: tokens,
});
```

### Manim → `rate_functions`

Manim has **no native spring physics**, so we derive a deterministic rate function
from the damping ratio (ζ). This keeps Manim's render-time motion visually
consistent with the other three engines without inventing a custom interpolator.

```python
from manim import *
from videoforge.engine.spring_tokens import spring_for_engine

class FlyoutScene(Scene):
    def construct(self):
        tokens = spring_for_engine("manim", "pop")
        # → { mass, damping, stiffness, initialVelocity, damping_ratio: 0.3814,
        #     rate_func_name: "ease_out_back" }

        rate_func = getattr(rate_functions, tokens["rate_func_name"])
        self.play(
            Create(square, rate_func=rate_func, run_time=0.4),
        )
```

The four supported rate functions (all from `manim.rate_functions`):

* `ease_out_cubic`  — light overshoot, smooth settle
* `ease_out_back`   — under-damped, visible overshoot
* `smooth`          — near-critical, no overshoot
* `ease_out_quart`  — over-damped, slow approach

### Animotion → CSS `cubic-bezier(...)` + keyframes

Animotion renders to HTML, so the spring is approximated by a CSS cubic-bezier easing
function plus a small keyframe array. Duration is computed from the natural period
`T = 2π·√(mass/stiffness)` and clamped to `[120ms, 1500ms]` for usable UI feel.

```js
import { flyoutTokens } from "@videoforge/spring-tokens";

const tokens = flyoutTokens("animotion", "pop");
// → {
//     cubic_bezier: "cubic-bezier(0.34, 1.56, 0.64, 1)",
//     keyframes: [
//       { percent: 0,   opacity: 0, transform: "translateY(24px)" },
//       { percent: 60,  opacity: 1, transform: "translateY(-7.5px)" },
//       { percent: 100, opacity: 1, transform: "translateY(0)" },
//     ],
//     duration_ms: 413,
//     initial_velocity: 3.0,
//   }
```

Curve selection by ζ:

| ζ | `cubic_bezier(...)` | Keyframes |
| --- | --- | --- |
| `ζ < 1.0` (under-damped) | `cubic-bezier(0.34, 1.56, 0.64, 1)` | 3 frames: enter → overshoot → settle |
| `ζ ≥ 1.0` (near-critical or over-damped) | `cubic-bezier(0.16, 1, 0.3, 1)` | 2 frames: enter → settle |

### Hyperframes → cubic-bezier control points

Hyperframes animates kinetic text along a 2D path. The adapter returns the four
`[x, y]` control points of a cubic-bezier curve in `[0, 1]²` space, plus a
`duration_ms` (computed the same way as Animotion: half-period, clamped).

```python
from videoforge.engine.spring_tokens import spring_for_engine
from videoforge.engine.ir import Engine

tokens = spring_for_engine(Engine.HYPERFRAMES, "hero")
# → {
//     control_points: [[0.0, 0.0], [0.5, 1.18], [0.78, 0.95], [1.0, 1.0]],
//     duration_ms: 403,
//     initial_velocity: 1.0,
//     damping_ratio: 0.5715,
//   }
```

Curve selection by ζ:

| ζ | Control points `[P0, P1, P2, P3]` | Behavior |
| --- | --- | --- |
| `ζ < 1.0` | `[[0,0], [0.5, 1.18], [0.78, 0.95], [1,1]]` | Overshoots the y-axis before settling (under-damped) |
| `1.0 ≤ ζ < 1.5` | `[[0,0], [0.42, 1.0], [0.58, 1.0], [1,1]]` | Near-critical, smooth ease-out |
| `ζ ≥ 1.5` | `[[0,0], [0.16, 1.0], [0.3, 1.0], [1,1]]` | Over-damped, gentle ease-out |


## Worked example — `pop` preset across all four engines

```
config/spring-tokens.json:pop → mass=0.5, damping=8, stiffness=220, initialVelocity=3
```

| Engine | Adapter output |
| --- | --- |
| Remotion | `{"mass": 0.5, "damping": 8.0, "stiffness": 220.0, "initialVelocity": 3.0, "overshootClamping": false}` |
| Manim    | `{"mass": 0.5, "damping": 8.0, "stiffness": 220.0, "initialVelocity": 3.0, "damping_ratio": 0.3814, "rate_func_name": "ease_out_back"}` |
| Animotion | `{"cubic_bezier": "cubic-bezier(0.34, 1.56, 0.64, 1)", "keyframes": […3 frames…], "duration_ms": 413, "initial_velocity": 3.0}` |
| Hyperframes | `{"control_points": [[0.0, 0.0], [0.5, 1.18], [0.78, 0.95], [1.0, 1.0]], "duration_ms": 413, "initial_velocity": 3.0, "damping_ratio": 0.3814}` |

The same physical "snap with brief overshoot" intent translates to four different
runtime APIs while staying in motion lock-step — ζ drives the curve character in
all four engines, and the half-period `T/2` drives the timing.


## Adding a preset

1. Edit `config/spring-tokens.json` — add an entry under `presets` with all four
   numeric fields plus a `description`.
2. Run `python3 -m pytest tests/engine/test_spring_tokens_loaded.py` — the schema
   will reject negative mass, stiffness > 1000, missing fields, etc.
3. If the preset is for a new kind of motion (e.g. `bounce`, `wobble`), add a
   matching ζ-driven branch to `_to_animotion` / `_to_hyperframes` and document
   the new curve selection row in this file.
4. Update `tests/engine/test_spring_tokens_loaded.py` to include the new preset in
   the (engine × preset) cross-product matrix.


## Anti-patterns — what NOT to do

* **Don't** hard-code a `cubic-bezier(...)` or `ease_in_out` anywhere in engine
  adapters. Always derive from the token preset so all four engines stay aligned.
* **Don't** change the ζ → rate function mapping without re-running the
  fixture-based frame reviewer — the visual contract between engines will drift.
* **Don't** add a preset whose `damping` is `0` — the spring is mathematically
  perpetual and renders with infinite overshoot.
* **Don't** mutate the cached preset dict returned by `load_preset`. The loader
  returns a deep copy for a reason.


## Test coverage

* `tests/engine/test_spring_tokens_loaded.py` — 47 tests covering loader, schema,
  per-engine adapter shape, dispatch table, cross-engine consistency, and private
  adapter smoke.
* The schema is re-validated on every `load_preset` call (cheap, in-process).
* Any new preset must extend the cross-product matrix in
  `test_spring_tokens_loaded.py`.

For the full pipeline contract (work-flow agents, frame-reviewer quality gates,
end-to-end MP4 assembly), see `docs/PERFECT_FLOW.md`.
