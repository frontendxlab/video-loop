/**
 * Transition library — spring-powered + preset transitions.
 *
 * Each transition is a function returning TransitionPresentation
 * compatible with `<TransitionSeries>` from `@remotion/transitions`.
 *
 * ponytail: add GPU-composited shader transitions (WebGL displacement maps)
 * when WebGL render pipeline is available in Remotion.
 */

import React from "react";
import { interpolate, Easing, useCurrentFrame, useVideoConfig } from "remotion";
import type { TransitionPresentation } from "@remotion/transitions";
import { calcSpring, type SpringConfig, type SpringPreset, SPRING_PRESETS } from "./spring";
import { EASING_PRESETS, type EasingPreset } from "./easing";

/* ─── Shared types ─── */

export interface TransitionOptions {
  durationInFrames?: number;
  easing?: EasingPreset | ((t: number) => number);
  /** When set, spring physics drives the transition instead of easing */
  spring?: SpringPreset | SpringConfig;
}

type TransitionFn = (
  props?: TransitionOptions,
) => TransitionPresentation<Record<string, unknown>>;

/* ─── Spring-driven slide ─── */

/**
 * Slide with spring physics — smooth settle or bouncy.
 * Direction: -1 = left-to-right, 1 = right-to-left
 */
export function springSlide(
  direction: "left" | "right" | "up" | "down" = "left",
  opts?: TransitionOptions,
): TransitionPresentation<Record<string, unknown>> {
  const durationInFrames = opts?.durationInFrames ?? 30;
  const dirMap = { left: -1, right: 1, up: -1, down: 1 };
  const isVertical = direction === "up" || direction === "down";
  const dir = dirMap[direction];

  return {
    component: ({ progress }) => {
      const { fps } = useVideoConfig();
      const f = Math.round(progress * durationInFrames);

      let t: number;
      if (opts?.spring) {
        const cfg: SpringConfig =
          typeof opts.spring === "string"
            ? SPRING_PRESETS[opts.spring]
            : opts.spring;
        t = calcSpring(f, fps, cfg);
      } else {
        const easingFn
          = typeof opts?.easing === "function"
            ? opts.easing
            : EASING_PRESETS[opts?.easing ?? "smooth"];
        t = easingFn(progress);
      }

      const translateVal = 100 * (1 - t);
      return (
        <SlidePanel
          transform={isVertical ? `translateY(${dir * translateVal}%)` : `translateX(${dir * translateVal}%)`}
        />
      );
    },
    durationInFrames,
  };
}

/* ─── Zoom transition ─── */

export function zoomTransition(
  mode: "in" | "out" = "in",
  opts?: TransitionOptions,
): TransitionPresentation<Record<string, unknown>> {
  const durationInFrames = opts?.durationInFrames ?? 30;

  return {
    component: ({ progress }) => {
      let t: number;
      if (opts?.spring) {
        const { fps } = useVideoConfig();
        const f = Math.round(progress * durationInFrames);
        const cfg: SpringConfig =
          typeof opts.spring === "string"
            ? SPRING_PRESETS[opts.spring]
            : opts.spring;
        t = calcSpring(f, fps, cfg);
      } else {
        const easingFn
          = typeof opts?.easing === "function"
            ? opts.easing
            : EASING_PRESETS[opts?.easing ?? "smooth"];
        t = easingFn(progress);
      }

      const scale = mode === "in"
        ? interpolate(t, [0, 1], [0.8, 1])
        : interpolate(t, [0, 1], [1.2, 1]);

      const opacity = mode === "in"
        ? interpolate(t, [0, 0.5], [0, 1])
        : interpolate(t, [0.5, 1], [1, 0]);

      return (
        <SlidePanel
          transform={`scale(${scale})`}
          style={{ opacity }}
        />
      );
    },
    durationInFrames,
  };
}

/* ─── Wipe with custom easing / spring ─── */

export function morphTransition(
  direction: "left" | "right" = "right",
  opts?: TransitionOptions,
): TransitionPresentation<Record<string, unknown>> {
  const durationInFrames = opts?.durationInFrames ?? 30;

  return {
    component: ({ progress }) => {
      let t: number;
      if (opts?.spring) {
        const { fps } = useVideoConfig();
        const f = Math.round(progress * durationInFrames);
        const cfg: SpringConfig =
          typeof opts.spring === "string"
            ? SPRING_PRESETS[opts.spring]
            : opts.spring;
        t = calcSpring(f, fps, cfg);
      } else {
        const easingFn
          = typeof opts?.easing === "function"
            ? opts.easing
            : EASING_PRESETS[opts?.easing ?? "smooth"];
        t = easingFn(progress);
      }

      const inset = direction === "right"
        ? `${(1 - t) * 100}%`
        : `0 0 0 ${(1 - t) * 100}%`;

      return <SlidePanel clipPath={`inset(0 ${direction === "right" ? `${(1 - t) * 100}%` : `0 0 0 ${(1 - t) * 100}%`})`} />;
    },
    durationInFrames,
  };
}

/* ─── Glitch transition ─── */

interface GlitchTransitionOptions extends TransitionOptions {
  /** Maximum pixel offset for glitch slices (default 10) */
  maxOffset?: number;
  /** Number of glitch slices (default 6) */
  sliceCount?: number;
}

export function glitchTransition(
  opts?: GlitchTransitionOptions,
): TransitionPresentation<Record<string, unknown>> {
  const durationInFrames = opts?.durationInFrames ?? 20;
  const maxOffset = opts?.maxOffset ?? 10;
  const sliceCount = opts?.sliceCount ?? 6;

  const GlitchComp: React.FC<{ progress: number }> = ({ progress }) => {
    const frame = useCurrentFrame();

    // Glitch intensifies mid-transition then fades
    const glitchIntensity = interpolate(
      progress,
      [0, 0.15, 0.5, 0.85, 1],
      [0, 1, 0.8, 0.3, 0],
      { extrapolateLeft: "clamp", extrapolateRight: "clamp" },
    );

    const slices = React.useMemo(() => {
      const h = 100 / sliceCount;
      return Array.from({ length: sliceCount }, (_, i) => {
        // Random-looking but deterministic offset based on slice index + frame
        const seed = (i * 7 + frame * 3) % 13;
        const offset = (seed / 13) * maxOffset * glitchIntensity;
        const show = seed > 4; // some slices blank for static effect
        return { i, h, y: i * h, offset, show };
      });
    }, [sliceCount, maxOffset, glitchIntensity, frame]);

    return (
      <div style={{ width: "100%", height: "100%", position: "relative", overflow: "hidden" }}>
        {slices.map(
          (s) =>
            s.show && (
              <div
                key={s.i}
                style={{
                  position: "absolute",
                  top: `${s.y}%`,
                  left: `${s.offset}px`,
                  width: "100%",
                  height: `${s.h}%`,
                  background: "inherit",
                  opacity: interpolate(glitchIntensity, [0, 1], [0, 0.9]),
                  transform: `translateX(${s.i % 2 === 0 ? s.offset : -s.offset}px)`,
                  // ponytail: add RGB channel split per slice for authentic glitch
                  // when display-accuracy parity with After Effects needed.
                }}
              />
            ),
        )}
      </div>
    );
  };

  return {
    component: ({ progress }) => <GlitchComp progress={progress} />,
    durationInFrames,
  };
}

/* ─── Spring-powered fade ─── */

export function springFade(
  opts?: TransitionOptions,
): TransitionPresentation<Record<string, unknown>> {
  const durationInFrames = opts?.durationInFrames ?? 30;

  return {
    component: ({ progress }) => {
      const { fps } = useVideoConfig();
      const f = Math.round(progress * durationInFrames);

      let t: number;
      if (opts?.spring) {
        const cfg: SpringConfig =
          typeof opts.spring === "string"
            ? SPRING_PRESETS[opts.spring]
            : opts.spring;
        t = calcSpring(f, fps, cfg);
      } else {
        const easingFn
          = typeof opts?.easing === "function"
            ? opts.easing
            : EASING_PRESETS[opts?.easing ?? "smooth"];
        t = easingFn(progress);
      }

      return <SlidePanel style={{ opacity: t }} />;
    },
    durationInFrames,
  };
}

/* ─── Spring-powered scale transition ─── */

export function springScale(
  opts?: TransitionOptions,
): TransitionPresentation<Record<string, unknown>> {
  const durationInFrames = opts?.durationInFrames ?? 30;

  return {
    component: ({ progress }) => {
      const { fps } = useVideoConfig();
      const f = Math.round(progress * durationInFrames);

      const cfg: SpringConfig =
        typeof opts?.spring === "string"
          ? SPRING_PRESETS[opts.spring]
          : (opts?.spring as SpringConfig) ?? SPRING_PRESETS.bounce;

      const t = calcSpring(f, fps, cfg);
      const scale = 0.5 + t * 0.5;

      return <SlidePanel transform={`scale(${scale})`} style={{ opacity: t }} />;
    },
    durationInFrames,
  };
}

/* ─── Shared helper ─── */

const SlidePanel: React.FC<{
  children?: React.ReactNode;
  transform?: string;
  clipPath?: string;
  style?: React.CSSProperties;
}> = ({ children, transform, clipPath, style }) => (
  <div
    style={{
      width: "100%",
      height: "100%",
      transform,
      clipPath,
      ...style,
    }}
  >
    {children}
  </div>
);
