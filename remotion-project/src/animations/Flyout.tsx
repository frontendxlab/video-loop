/**
 * Flyout — a content/item entrance primitive driven by the cross-engine spring tokens.
 *
 * Consumes config/spring-tokens.json via `springTokens.ts`. Uses Remotion's native
 * `spring()` (via `calcSpring` from `./spring.ts`) so the motion is consistent with
 * the existing animation library (Stagger, Trail, etc.).
 *
 * Props:
 *   - preset: "flyout" | "pop" | "glide" | "hero" — selects the spring tokens
 *   - axis:   "x" | "y" | "scale" | "opacity" — what property is animated
 *   - delay:  frames before the spring starts (default 0)
 *   - distance: pixel/percent magnitude of the entry offset (default 60)
 *   - fps:   override useVideoConfig fps (mostly for tests; default: useVideoConfig fps)
 *
 * The component also stamps the resolved spring config + frame + progress on the
 * rendered `<div>` via `data-flyout-*` attributes. Tests assert on those attributes
 * to verify the JSON preset values reached the rendered DOM (without needing a
 * real browser / golden-frame diff).
 *
 * ponytail: when exit animations are added, derive a second config using negative
 * delay + the same preset so entry and exit are physically consistent.
 */

import React, { useMemo } from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { calcSpring } from "./spring";
import {
  getSpringPreset,
  deriveRemotionConfig,
  type SpringPresetName,
} from "./springTokens";

export type FlyoutAxis = "x" | "y" | "scale" | "opacity";

export interface FlyoutProps {
  /** Spring preset name from config/spring-tokens.json */
  preset: SpringPresetName | string;
  /** Which transform/opacity axis is animated */
  axis?: FlyoutAxis;
  /** Frames before the spring starts (default 0) */
  delay?: number;
  /** Magnitude of the entry offset in px/%/units depending on axis (default 60) */
  distance?: number;
  /** Direction multiplier along the axis. +1 = from below, -1 = from above. */
  direction?: 1 | -1;
  /** Style override applied to the wrapping div */
  style?: React.CSSProperties;
  /** Class name applied to the wrapping div */
  className?: string;
  /** Children rendered inside the flyout wrapper */
  children?: React.ReactNode;
}

/**
 * Compute the per-axis transform/opacity value at a given spring progress.
 * progress in [0, 1] (or overshoots 1 for under-damped presets).
 */
function axisValue(
  axis: FlyoutAxis,
  progress: number,
  distance: number,
  direction: 1 | -1,
): { transform: string; opacity: number } {
  const eased = Math.max(0, Math.min(1, progress));
  const offset = distance * (1 - eased); // remaining offset → 0 at rest
  const translate = offset * direction;

  switch (axis) {
    case "x":
      return { transform: `translateX(${translate.toFixed(2)}px)`, opacity: 1 };
    case "y":
      return { transform: `translateY(${translate.toFixed(2)}px)`, opacity: 1 };
    case "scale":
      // scale up from (1 - distance/100) → 1
      const s = 1 - (distance / 100) * (1 - eased);
      return { transform: `scale(${s.toFixed(4)})`, opacity: eased };
    case "opacity":
      return { transform: "none", opacity: eased };
  }
}

/**
 * The Flyout component. Renders children inside a div whose transform/opacity
 * is driven by the spring from config/spring-tokens.json.
 */
export const Flyout: React.FC<FlyoutProps> = ({
  preset,
  axis = "y",
  delay = 0,
  distance = 60,
  direction = 1,
  style,
  className,
  children,
}) => {
  const frame = useCurrentFrame();
  const video = useVideoConfig();
  const fps = video?.fps ?? 30;

  // Resolve preset to its numeric config (memoized — preset name rarely changes).
  const presetConfig = useMemo(() => getSpringPreset(preset), [preset]);
  const remotionConfig = useMemo(
    () => deriveRemotionConfig(preset),
    [preset],
  );

  const effectiveFrame = Math.max(0, frame - delay);
  const progress = calcSpring(effectiveFrame, fps, remotionConfig);

  const { transform, opacity } = axisValue(axis, progress, distance, direction);

  const composedStyle: React.CSSProperties = {
    transform,
    opacity,
    transformOrigin: "center",
    willChange: "transform, opacity",
    ...style,
  };

  // data-flyout-* attributes make the preset config observable from tests/Playwright.
  return (
    <div
      data-flyout-preset={preset}
      data-flyout-axis={axis}
      data-flyout-mass={presetConfig.mass}
      data-flyout-damping={presetConfig.damping}
      data-flyout-stiffness={presetConfig.stiffness}
      data-flyout-initial-velocity={presetConfig.initialVelocity}
      data-flyout-frame={effectiveFrame}
      data-flyout-progress={progress.toFixed(4)}
      data-flyout-overshoot-clamping={remotionConfig.overshootClamping ? "true" : "false"}
      style={composedStyle}
      className={className}
    >
      {children}
    </div>
  );
};

export default Flyout;
