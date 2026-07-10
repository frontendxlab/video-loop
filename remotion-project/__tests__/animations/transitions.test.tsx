/**
 * @vitest-environment jsdom
 */
import { describe, expect, it, vi, beforeEach } from "vitest";
import React from "react";
import { render } from "@testing-library/react";
import {
  springSlide,
  springFade,
  springScale,
  zoomTransition,
  morphTransition,
  glitchTransition,
} from "../../src/animations/transitions";

const mockState = vi.hoisted(() => ({ frame: 0 }));

vi.mock("remotion", () => ({
  useCurrentFrame: () => mockState.frame,
  useVideoConfig: () => ({ width: 1920, height: 1080, fps: 30, durationInFrames: 300 }),
  interpolate: (
    frame: number,
    inputRange: number[],
    outputRange: number[],
    opts?: { extrapolateLeft?: string; extrapolateRight?: string; easing?: (t: number) => number },
  ) => {
    const t = (frame - inputRange[0]) / (inputRange[1] - inputRange[0]);
    const clampMin = opts?.extrapolateLeft === "clamp" ? Math.max(0, t) : t;
    const clamped = opts?.extrapolateRight === "clamp" ? Math.min(1, clampMin) : clampMin;
    const eased = opts?.easing ? opts.easing(clamped) : clamped;
    return outputRange[0] + (outputRange[1] - outputRange[0]) * eased;
  },
  Easing: {
    in: () => (t: number) => t,
    out: () => (t: number) => t,
    inOut: () => (t: number) => t,
    cubic: { inOut: () => (t: number) => t, out: () => (t: number) => t, in: () => (t: number) => t },
  },
}));

/* ─── Transition shape ─── */

describe("transitions", () => {
  it.each([
    ["springSlide", springSlide()],
    ["springFade", springFade()],
    ["springScale", springScale()],
    ["zoomTransition", zoomTransition()],
    ["morphTransition", morphTransition()],
    ["glitchTransition", glitchTransition()],
  ])("%s returns TransitionPresentation with component + durationInFrames", (_name, tx) => {
    expect(tx).toHaveProperty("component");
    expect(tx).toHaveProperty("durationInFrames");
    expect(typeof tx.component).toBe("function");
    expect(tx.durationInFrames).toBeGreaterThan(0);
  });

  it("springSlide renders without crashing at progress=0.5", () => {
    mockState.frame = 15;
    const tx = springSlide("left");
    const Comp = tx.component;
    const { container } = render(<Comp progress={0.5} />);
    expect(container.firstChild).toBeTruthy();
  });

  it("springSlide(up) uses translateY", () => {
    mockState.frame = 5;
    const tx = springSlide("up", { spring: "bounce" });
    const Comp = tx.component;
    const { container } = render(<Comp progress={0.2} />);
    const div = container.firstChild as HTMLElement;
    expect(div.style.transform).toContain("translateY");
  });

  it("springFade renders with spring preset", () => {
    mockState.frame = 10;
    const tx = springFade({ spring: "smooth" });
    const Comp = tx.component;
    const { container } = render(<Comp progress={0.3} />);
    expect(container.firstChild).toBeTruthy();
  });

  it("zoomTransition(in) applies scale transform", () => {
    mockState.frame = 0;
    const tx = zoomTransition("in");
    const Comp = tx.component;
    const { container } = render(<Comp progress={0} />);
    const div = container.firstChild as HTMLElement;
    expect(div.style.transform).toContain("scale");
  });

  it("glitchTransition returns component that renders divs", () => {
    mockState.frame = 5;
    const tx = glitchTransition({ sliceCount: 4 });
    const Comp = tx.component;
    const { container } = render(<Comp progress={0.5} />);
    expect(container.firstChild).toBeTruthy();
  });
});
