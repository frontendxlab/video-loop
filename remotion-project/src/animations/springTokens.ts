/**
 * Typed wrapper around config/spring-tokens.json (the cross-engine motion contract).
 *
 * The Python side (`src/videoforge/engine/spring_tokens.py`) is the source of truth
 * for these values; the JSON file is the single shared artifact. Both sides
 * validate against `config/spring_tokens_schema.json` so this stays in sync.
 *
 * ponytail: when the per-engine adapters diverge from the Python side, surface the
 * mismatch in CI by diffing adapter outputs from `spring_for_engine()` against
 * `deriveRemotionConfig(preset)` here.
 */

import rawTokens from "../../../config/spring-tokens.json";

export interface SpringPresetConfig {
  mass: number;
  damping: number;
  stiffness: number;
  initialVelocity: number;
  description?: string;
}

export interface SpringTokensFile {
  version: number;
  presets: Record<string, SpringPresetConfig>;
}

export const SPRING_TOKENS = rawTokens as unknown as SpringTokensFile;

/** All preset names available to the Flyout component. */
export type SpringPresetName = keyof typeof SPRING_TOKENS.presets;

/** Resolve a preset name to its numeric config (throws if unknown). */
export function getSpringPreset(name: string): SpringPresetConfig {
  const p = (SPRING_TOKENS.presets as Record<string, SpringPresetConfig | undefined>)[name];
  if (!p) {
    throw new Error(
      `Unknown spring preset '${name}'. Available: ${Object.keys(SPRING_TOKENS.presets).join(", ")}`,
    );
  }
  return {
    mass: Number(p.mass),
    damping: Number(p.damping),
    stiffness: Number(p.stiffness),
    initialVelocity: Number(p.initialVelocity),
    description: p.description,
  };
}

/** Convert a preset to the @remotion/spring config shape (mass/damping/stiffness + iv). */
export function deriveRemotionConfig(name: string): {
  mass: number;
  damping: number;
  stiffness: number;
  initialVelocity: number;
  overshootClamping: boolean;
} {
  const p = getSpringPreset(name);
  return {
    mass: p.mass,
    damping: p.damping,
    stiffness: p.stiffness,
    initialVelocity: p.initialVelocity,
    // Cross-engine contract: under-damped presets must overshoot.
    overshootClamping: false,
  };
}

/** List preset names for iteration / UI. */
export function listSpringPresets(): SpringPresetName[] {
  return Object.keys(SPRING_TOKENS.presets) as SpringPresetName[];
}
