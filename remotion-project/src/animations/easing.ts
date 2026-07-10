/**
 * Extended easing presets for motion graphics.
 *
 * Builds on Remotion's Easing with additional curves
 * commonly used in Premier Pro / After Effects motion design.
 *
 * ponytail: add custom bezier curve parser for importing from AE keyframe data
 * when direct AE-to-Remotion pipeline needed.
 */

import { Easing } from "remotion";

/* ─── Elastic Easing ─── */

/**
 * Elastic ease-out: overshoots past target, oscillates, settles.
 * amplitude=1, period=0.3
 */
export function elasticOut(t: number): number {
  if (t === 0 || t === 1) return t;
  return (
    Math.pow(2, -10 * t) * Math.sin(((t - 0.075) * (2 * Math.PI)) / 0.3) + 1
  );
}

/** Elastic ease-in */
export function elasticIn(t: number): number {
  return 1 - elasticOut(1 - t);
}

/** Elastic ease-in-out */
export function elasticInOut(t: number): number {
  return t < 0.5
    ? elasticIn(t * 2) / 2
    : 0.5 + elasticOut(t * 2 - 1) / 2;
}

/* ─── Bounce Easing ─── */

function bounceOutImpl(t: number): number {
  const n1 = 7.5625;
  const d1 = 2.75;
  if (t < 1 / d1) return n1 * t * t;
  if (t < 2 / d1) return n1 * (t -= 1.5 / d1) * t + 0.75;
  if (t < 2.5 / d1) return n1 * (t -= 2.25 / d1) * t + 0.9375;
  return n1 * (t -= 2.625 / d1) * t + 0.984375;
}

/** Bounce ease-out */
export function bounceOut(t: number): number {
  if (t === 0 || t === 1) return t;
  return bounceOutImpl(t);
}

/** Bounce ease-in */
export function bounceIn(t: number): number {
  return 1 - bounceOut(1 - t);
}

/** Bounce ease-in-out */
export function bounceInOut(t: number): number {
  return t < 0.5
    ? (1 - bounceOut(1 - 2 * t)) / 2
    : (1 + bounceOut(2 * t - 1)) / 2;
}

/* ─── Back Easing (overshoot w/ cubic) ─── */

const BACK_S1 = 1.70158;
const BACK_S2 = BACK_S1 * 1.525;

export function backOut(t: number): number {
  return (t -= 1) * t * ((BACK_S1 + 1) * t + BACK_S1) + 1;
}

export function backIn(t: number): number {
  return t * t * ((BACK_S1 + 1) * t - BACK_S1);
}

export function backInOut(t: number): number {
  return t < 0.5
    ? (t * 2 * t * ((BACK_S2 + 1) * 2 * t - BACK_S2)) / 2
    : ((t = 2 * t - 1) * t * ((BACK_S2 + 1) * t + BACK_S2) + 2) / 2;
}

/* ─── Expo Easing ─── */

export function expoOut(t: number): number {
  return t === 1 ? 1 : 1 - Math.pow(2, -10 * t);
}

export function expoIn(t: number): number {
  return t === 0 ? 0 : Math.pow(2, 10 * t - 10);
}

export function expoInOut(t: number): number {
  return t === 0
    ? 0
    : t === 1
      ? 1
      : t < 0.5
        ? Math.pow(2, 20 * t - 10) / 2
        : (2 - Math.pow(2, -20 * t + 10)) / 2;
}

/* ─── Preset Map ─── */

export const EASING_PRESETS = {
  /** Gentle ease-in-out cubic (default) */
  smooth: Easing.inOut(Easing.cubic),
  /** Fast in, slow out */
  easeIn: Easing.in(Easing.cubic),
  /** Slow in, fast out — natural feel */
  easeOut: Easing.out(Easing.cubic),
  /** Bounces at end */
  bounce: bounceOut,
  /** Elastic oscillate at end */
  elastic: elasticOut,
  /** Overshoots then snaps back */
  back: backOut,
  /** Dramatic slow start */
  expo: expoOut,
  /** Constant motion */
  linear: (t: number) => t,
} as const satisfies Record<string, (t: number) => number>;

export type EasingPreset = keyof typeof EASING_PRESETS;
