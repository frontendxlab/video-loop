/**
 * WipeTransition — directional clip-path wipe.
 *
 * Usage:
 *   <TransitionSeries.Transition
 *     presentation={WipeTransition({ direction: "from-left" })}
 *     timing={linearTiming({ durationInFrames: 30 })}
 *   />
 */

import React, { useMemo } from "react";
import { AbsoluteFill } from "remotion";
import type {
  TransitionPresentation,
  TransitionPresentationComponentProps,
} from "@remotion/transitions";

export type WipeDirection =
  | "from-left"
  | "from-right"
  | "from-top"
  | "from-bottom";

export type WipeTransitionProps = {
  direction?: WipeDirection;
};

const WipePresentation: React.FC<
  TransitionPresentationComponentProps<WipeTransitionProps>
> = ({
  children,
  presentationProgress,
  presentationDirection,
  passedProps: { direction = "from-left" },
}) => {
  const progress =
    presentationDirection === "entering"
      ? presentationProgress
      : 1 - presentationProgress;

  const clipPath = useMemo(() => {
    const p = progress * 100;
    switch (direction) {
      case "from-left":
        return `inset(0 ${100 - p}% 0 0)`;
      case "from-right":
        return `inset(0 0 0 ${100 - p}%)`;
      case "from-top":
        return `inset(${100 - p}% 0 0 0)`;
      case "from-bottom":
        return `inset(0 0 ${100 - p}% 0)`;
    }
  }, [progress, direction]);

  return (
    <AbsoluteFill>
      <AbsoluteFill style={{ clipPath }}>{children}</AbsoluteFill>
    </AbsoluteFill>
  );
};

/**
 * Creates a wipe transition that reveals the entering scene from a direction.
 */
export const WipeTransition = (
  props?: WipeTransitionProps,
): TransitionPresentation<WipeTransitionProps> => ({
  component: WipePresentation,
  props: props ?? {},
});
