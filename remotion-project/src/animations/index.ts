/**
 * Animation library — spring physics, transitions, motion graphics.
 *
 * ├── spring.ts        Spring physics engine + hooks
 * ├── easing.ts        Extended easing presets
 * ├── transitions.ts   Transition library (spring-powered, zoom, glitch, morph)
 * ├── motion.tsx       Motion graphics components (Trail, Glow, ParticleField, Stagger)
 * ├── springTokens.ts  Typed wrapper around config/spring-tokens.json (cross-engine motion contract)
 * └── Flyout.tsx       Content/item entrance primitive driven by shared spring tokens
 */

export {
  calcSpring,
  useSpring,
  useBounce,
  useElastic,
  useSmoothSpring,
  SPRING_PRESETS,
} from "./spring";
export type {
  SpringConfig,
  SpringPreset,
  UseSpringOptions,
} from "./spring";

export {
  elasticOut,
  elasticIn,
  bounceOut,
  bounceIn,
  backOut,
  backIn,
  expoOut,
  expoIn,
  EASING_PRESETS,
} from "./easing";
export type { EasingPreset } from "./easing";

export {
  springSlide,
  springFade,
  springScale,
  zoomTransition,
  morphTransition,
  glitchTransition,
} from "./transitions";
export type {
  TransitionOptions,
  GlitchTransitionOptions,
} from "./transitions";

export {
  Stagger,
  Trail,
  Glow,
  ParticleField,
} from "./motion";

export {
  Flyout,
} from "./Flyout";
export type {
  FlyoutProps,
  FlyoutAxis,
} from "./Flyout";

export {
  SPRING_TOKENS,
  getSpringPreset,
  deriveRemotionConfig,
  listSpringPresets,
} from "./springTokens";
export type {
  SpringPresetConfig,
  SpringPresetName,
  SpringTokensFile,
} from "./springTokens";

