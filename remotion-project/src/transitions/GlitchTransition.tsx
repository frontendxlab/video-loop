/**
 * GlitchTransition — RGB split + slice displacement glitch.
 *
 * Creates horizontal glitch slices with color channel offset,
 * peaking mid-transition then resolving clean.
 *
 * Usage:
 *   <TransitionSeries.Transition
 *     presentation={GlitchTransition({ intensity: 10, sliceCount: 6 })}
 *     timing={linearTiming({ durationInFrames: 20 })}
 *   />
 */

import React, { useMemo } from "react";
import { AbsoluteFill, interpolate } from "remotion";
import type {
  TransitionPresentation,
  TransitionPresentationComponentProps,
} from "@remotion/transitions";

export type GlitchTransitionProps = {
  /** Maximum pixel offset for RGB split and slices (default 8) */
  intensity?: number;
  /** Number of horizontal glitch slices (default 6) */
  sliceCount?: number;
};

const GlitchPresentation: React.FC<
  TransitionPresentationComponentProps<GlitchTransitionProps>
> = ({
  children,
  presentationProgress,
  passedProps: { intensity = 8, sliceCount = 6 },
}) => {
  // Glitch intensity: peaks at ~30% then fades
  const glitchIntensity = useMemo(
    () =>
      interpolate(
        presentationProgress,
        [0, 0.15, 0.4, 0.75, 1],
        [0, 1, 0.7, 0.2, 0],
        { extrapolateLeft: "clamp", extrapolateRight: "clamp" },
      ),
    [presentationProgress],
  );

  const slices = useMemo(() => {
    const h = 100 / sliceCount;
    return Array.from({ length: sliceCount }, (_, i) => {
      const seed = (i * 7 + 3) % 13;
      const offset = ((seed / 13) * 2 - 1) * intensity * glitchIntensity;
      const show = seed > 3;
      return { i, h, y: i * h, offset, show };
    });
  }, [sliceCount, intensity, glitchIntensity]);

  if (glitchIntensity < 0.01) {
    return <AbsoluteFill>{children}</AbsoluteFill>;
  }

  return (
    <AbsoluteFill style={{ overflow: "hidden" }}>
      {/* Background layer — children rendered clean */}
      <AbsoluteFill style={{ opacity: 0.7 }}>{children}</AbsoluteFill>

      {/* RGB split ghost layers */}
      <AbsoluteFill
        style={{
          transform: `translateX(${glitchIntensity * intensity * 1.5}px)`,
          opacity: glitchIntensity * 0.3,
          mixBlendMode: "screen" as const,
          pointerEvents: "none",
        }}
      >
        <div style={{ filter: "hue-rotate(0deg) saturate(2)" }}>{children}</div>
      </AbsoluteFill>
      <AbsoluteFill
        style={{
          transform: `translateX(${-glitchIntensity * intensity * 1.5}px)`,
          opacity: glitchIntensity * 0.3,
          mixBlendMode: "screen" as const,
          pointerEvents: "none",
        }}
      >
        <div style={{ filter: "hue-rotate(180deg) saturate(2)" }}>{children}</div>
      </AbsoluteFill>

      {/* Slice displacement layer */}
      <AbsoluteFill style={{ pointerEvents: "none" }}>
        {slices.map(
          (s) =>
            s.show && (
              <div
                key={s.i}
                style={{
                  position: "absolute",
                  top: `${s.y}%`,
                  left: 0,
                  width: "100%",
                  height: `${s.h}%`,
                  transform: `translateX(${s.offset}px)`,
                  opacity: interpolate(glitchIntensity, [0, 1], [0, 0.85]),
                  overflow: "hidden",
                  clipPath: `inset(0 0 0 0)`,
                }}
              >
                {/* ponytail: add per-slice RGB channel split for authentic VHS glitch
                       when display-accuracy parity with After Effects is needed */}
                {children}
              </div>
            ),
        )}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

/**
 * Creates a glitch transition with RGB split and slice displacement.
 * Intensity peaks mid-transition, resolves clean at end.
 */
export const GlitchTransition = (
  props?: GlitchTransitionProps,
): TransitionPresentation<GlitchTransitionProps> => ({
  component: GlitchPresentation,
  props: { intensity: 8, sliceCount: 6, ...props },
});
