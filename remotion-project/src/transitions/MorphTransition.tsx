/**
 * MorphTransition — liquid distortion via SVG displacement map.
 *
 * Applies feDisplacementMap at full strength at progress=0,
 * fading to zero at progress=1 for a "morphing" effect.
 *
 * Usage:
 *   <TransitionSeries.Transition
 *     presentation={MorphTransition({ strength: 20 })}
 *     timing={linearTiming({ durationInFrames: 30 })}
 *   />
 */

import React, { useId, useMemo } from "react";
import { AbsoluteFill } from "remotion";
import type {
  TransitionPresentation,
  TransitionPresentationComponentProps,
} from "@remotion/transitions";

export type MorphTransitionProps = {
  /** Displacement strength multiplier (default 20) */
  strength?: number;
};

const MorphPresentation: React.FC<
  TransitionPresentationComponentProps<MorphTransitionProps>
> = ({
  children,
  presentationProgress,
  passedProps: { strength = 20 },
}) => {
  const id = useId();
  const filterId = `morph-${id}`;

  // Displacement scale: max at start, 0 at end
  const scale = useMemo(
    () => Math.round(100 * (1 - presentationProgress) * strength),
    [presentationProgress, strength],
  );

  // Turbulence seed changes per mount for variation
  const seed = useMemo(() => Math.floor(Math.random() * 100), []);

  return (
    <AbsoluteFill
      style={{
        width: "100%",
        height: "100%",
        filter: presentationProgress < 1 ? `url(#${filterId})` : undefined,
      }}
    >
      {presentationProgress < 1 && (
        <svg width={0} height={0} style={{ position: "absolute" }}>
          <defs>
            <filter id={filterId}>
              <feTurbulence
                type="fractalNoise"
                baseFrequency="0.04"
                numOctaves={2}
                seed={seed}
              />
              <feDisplacementMap
                in="SourceGraphic"
                scale={scale}
                xChannelSelector="R"
                yChannelSelector="G"
              />
            </filter>
          </defs>
        </svg>
      )}
      {children}
    </AbsoluteFill>
  );
};

/**
 * Creates a morph transition using SVG displacement filter.
 * The entering scene appears to "morph" in through liquid distortion.
 */
export const MorphTransition = (
  props?: MorphTransitionProps,
): TransitionPresentation<MorphTransitionProps> => ({
  component: MorphPresentation,
  props: { strength: 20, ...props },
});
