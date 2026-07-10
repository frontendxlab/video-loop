/**
 * ZoomTransition — scale + opacity zoom in/out.
 *
 * "in" mode: scale from 0.8→1, opacity fades in.
 * "out" mode: scale from 1.2→1, opacity fades out.
 *
 * Usage:
 *   <TransitionSeries.Transition
 *     presentation={ZoomTransition({ mode: "in" })}
 *     timing={linearTiming({ durationInFrames: 30 })}
 *   />
 */

import React, { useMemo } from "react";
import { AbsoluteFill, interpolate } from "remotion";
import type {
  TransitionPresentation,
  TransitionPresentationComponentProps,
} from "@remotion/transitions";

export type ZoomMode = "in" | "out";

export type ZoomTransitionProps = {
  /** Zoom direction (default "in") */
  mode?: ZoomMode;
};

const ZoomPresentation: React.FC<
  TransitionPresentationComponentProps<ZoomTransitionProps>
> = ({
  children,
  presentationProgress,
  presentationDirection,
  passedProps: { mode = "in" },
}) => {
  const progress =
    presentationDirection === "entering"
      ? presentationProgress
      : 1 - presentationProgress;

  const scale = useMemo(
    () =>
      mode === "in"
        ? interpolate(progress, [0, 1], [0.8, 1])
        : interpolate(progress, [0, 1], [1.2, 1]),
    [progress, mode],
  );

  const opacity = useMemo(
    () =>
      mode === "in"
        ? interpolate(progress, [0, 0.3, 1], [0, 1, 1], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
          })
        : interpolate(progress, [0, 0.7, 1], [1, 1, 0], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
          }),
    [progress, mode],
  );

  return (
    <AbsoluteFill
      style={{ transform: `scale(${scale})`, opacity }}
    >
      {children}
    </AbsoluteFill>
  );
};

/**
 * Creates a zoom transition with scale and opacity.
 * "in" — entering scene zooms in from slightly smaller.
 * "out" — exiting scene zooms out to slightly larger.
 */
export const ZoomTransition = (
  props?: ZoomTransitionProps,
): TransitionPresentation<ZoomTransitionProps> => ({
  component: ZoomPresentation,
  props: { mode: "in", ...props },
});
