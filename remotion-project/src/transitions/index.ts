/**
 * Transition library — `@remotion/transitions`-compatible presentations.
 *
 * Each transition factory returns `TransitionPresentation<T>` for use
 * with `<TransitionSeries.Transition presentation={...} timing={...} />`.
 *
 * ─── Transitions ───
 * - WipeTransition   — directional clip-path reveal
 * - MorphTransition   — liquid SVG displacement morph
 * - ZoomTransition    — scale + opacity zoom in/out
 * - GlitchTransition  — RGB split + slice displacement glitch
 */

export { WipeTransition } from "./WipeTransition";
export type { WipeTransitionProps, WipeDirection } from "./WipeTransition";

export { MorphTransition } from "./MorphTransition";
export type { MorphTransitionProps } from "./MorphTransition";

export { ZoomTransition } from "./ZoomTransition";
export type { ZoomTransitionProps, ZoomMode } from "./ZoomTransition";

export { GlitchTransition } from "./GlitchTransition";
export type { GlitchTransitionProps } from "./GlitchTransition";
