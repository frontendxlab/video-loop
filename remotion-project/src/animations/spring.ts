/**
 * Spring physics engine.
 *
 * Solves damped harmonic oscillator:
 *   m·x″ + b·x′ + k·x = 0
 *
 * Returns normalized progress [0, 1]. Overshoot can exceed 1,
 * then settle back — producing bounce/elastic feel at frame level,
 * not via easing compositing.
 *
 * ponytail: RK4 integration. add mass-spring-damper chains (linked springs)
 * when character-rigging or multi-element orchestration needed.
 */

/* ─── Spring Config ─── */

export interface SpringConfig {
  /** Spring stiffness (default 120) */
  stiffness?: number;
  /** Damping coefficient (default 12) */
  damping?: number;
  /** Mass of object (default 1) */
  mass?: number;
  /** Clamp overshoot to [0,1] (default false) */
  overshootClamping?: boolean;
}

export const SPRING_PRESETS = {
  /** Gentle settle — no overshoot, soft landing */
  smooth: { stiffness: 80, damping: 16, mass: 1, overshootClamping: true },
  /** Noticeable bounce back */
  bounce: { stiffness: 180, damping: 8, mass: 1, overshootClamping: false },
  /** Pronounced oscillation before settling */
  elastic: { stiffness: 300, damping: 6, mass: 0.8, overshootClamping: false },
  /** Snappy — fast spring with minimal overshoot */
  snappy: { stiffness: 300, damping: 18, mass: 0.5, overshootClamping: false },
  /** Slow, floaty motion */
  gentle: { stiffness: 40, damping: 10, mass: 2, overshootClamping: false },
  /** Wobbly — cartoonish overshoot */
  wobbly: { stiffness: 120, damping: 4, mass: 1.5, overshootClamping: false },
} as const satisfies Record<string, Required<SpringConfig>>;

export type SpringPreset = keyof typeof SPRING_PRESETS;

/* ─── Spring Physics Solver ─── */

interface SpringState {
  x: number;  // position
  v: number;  // velocity
}

/**
 * Compute spring progress for a given frame.
 *
 * Heads-up: each call re-simulates from frame 0 → target frame.
 * Fine for ≤300 frame bursts. For real-time or long springs,
 * memoize with incremental stepping.
 */
export function calcSpring(
  frame: number,
  fps: number,
  config: SpringConfig = {},
): number {
  const {
    stiffness = 120,
    damping = 12,
    mass = 1,
    overshootClamping = false,
  } = config;

  if (frame <= 0) return 0;

  const dt = 1 / fps;

  // Semi-implicit Euler integration
  let state: SpringState = { x: 1, v: 0 }; // start at displacement 1

  for (let i = 0; i < frame; i++) {
    // acceleration = -(k·x + b·v) / m
    const a = -(stiffness * state.x + damping * state.v) / mass;
    state.v += a * dt;
    state.x += state.v * dt;

    if (overshootClamping && state.x < 0) {
      state.x = 0;
      state.v = 0;
    }
  }

  // Normalize: spring settles at x=0, so progress = 1 - x
  // At frame=0, x=1 → progress=0. As spring settles, x→0 → progress→1
  const progress = Math.max(0, 1 - state.x);

  // Clamp to [0, 1] when overshootClamping is on
  if (overshootClamping) return Math.min(1, progress);
  return progress;
}

/* ─── React Hook ─── */

import { useCurrentFrame, useVideoConfig } from "remotion";

export interface UseSpringOptions extends SpringConfig {
  /** Spring preset — overrides individual stiffness/damping/mass */
  preset?: SpringPreset;
  /** Delay in frames before spring starts */
  delay?: number;
  /** Duration to hold spring at 0 before starting (same as delay, kept for clarity) */
  durationInFrames?: number;
}

/**
 * Spring hook — wraps calcSpring with Remotion current frame + video config.
 *
 * `durationInFrames` not used by spring (spring auto-settles).
 * Included for API consistency with other remotion hooks.
 * Use `delay` to offset start.
 */
export function useSpring(opts: UseSpringOptions = {}): number {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const { preset, delay = 0, ...springConfig } = opts;

  const mergedConfig: SpringConfig = preset
    ? { ...SPRING_PRESETS[preset], ...springConfig }
    : springConfig;

  const effectiveFrame = Math.max(0, frame - delay);

  return calcSpring(effectiveFrame, fps, mergedConfig);
}

/* ─── Convenience — preset-specific hooks ─── */

export function useBounce(opts?: Partial<UseSpringOptions>) {
  return useSpring({ preset: "bounce", ...opts });
}

export function useElastic(opts?: Partial<UseSpringOptions>) {
  return useSpring({ preset: "elastic", ...opts });
}

export function useSmoothSpring(opts?: Partial<UseSpringOptions>) {
  return useSpring({ preset: "smooth", ...opts });
}
