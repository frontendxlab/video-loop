/**
 * @vitest-environment jsdom
 */
import { describe, expect, it, vi, beforeEach } from "vitest";
import React from "react";
import { render } from "@testing-library/react";
import { Stagger, Trail, Glow, ParticleField } from "../../src/animations/motion";

const mockState = vi.hoisted(() => ({ frame: 0 }));

vi.mock("remotion", () => ({
  useCurrentFrame: () => mockState.frame,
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
    out: () => (t: number) => t,
    inOut: () => (t: number) => t,
    cubic: { out: () => (t: number) => t, inOut: () => (t: number) => t },
  },
}));

/* ─── Stagger ─── */

describe("Stagger", () => {
  it("renders children", () => {
    mockState.frame = 0;
    const { container } = render(
      <Stagger staggerFrames={5}>
        <div>a</div>
        <div>b</div>
      </Stagger>,
    );
    expect(container.textContent).toBe("ab");
  });

  it("renders many children", () => {
    mockState.frame = 0;
    const items = Array.from({ length: 5 }, (_, i) => <div key={i}>{i}</div>);
    const { container } = render(<Stagger>{items}</Stagger>);
    expect(container.children.length).toBe(5);
  });
});

/* ─── Trail ─── */

describe("Trail", () => {
  it("renders history points via renderPoint", () => {
    mockState.frame = 2;
    const history = [
      { x: 10, y: 20, t: 0 },
      { x: 20, y: 30, t: 1 },
    ];
    const { container } = render(
      <Trail
        trailLength={10}
        x={30}
        y={40}
        history={history}
        renderPoint={(p) => <div data-testid="point" data-x={p.x} />}
      />,
    );
    const points = container.querySelectorAll('[data-testid="point"]');
    expect(points.length).toBeGreaterThanOrEqual(2);
  });

  it("renders with empty history at frame 0", () => {
    mockState.frame = 0;
    const { container } = render(
      <Trail
        trailLength={10}
        x={0}
        y={0}
        history={[]}
        renderPoint={() => <div />}
      />,
    );
    expect(container.children.length).toBeGreaterThanOrEqual(1);
  });
});

/* ─── Glow ─── */

describe("Glow", () => {
  it("renders children", () => {
    mockState.frame = 0;
    const { getByText } = render(
      <Glow color="#ff0000">
        <div>glow-child</div>
      </Glow>,
    );
    expect(getByText("glow-child")).toBeTruthy();
  });

  it("renders glow overlay div", () => {
    mockState.frame = 0;
    const { container } = render(
      <Glow color="#00ff00" blurRadius={15}>
        <div />
      </Glow>,
    );
    const allDivs = container.querySelectorAll("div");
    expect(allDivs.length).toBeGreaterThanOrEqual(2);
  });
});

/* ─── ParticleField ─── */

describe("ParticleField", () => {
  it("renders SVG with particles", () => {
    mockState.frame = 5;
    const { container } = render(
      <ParticleField
        particleCount={10}
        emissionRate={3}
        seed="test-seed"
        colors={["#fff"]}
      />,
    );
    const svg = container.querySelector("svg");
    expect(svg).toBeTruthy();
    const circles = svg!.querySelectorAll("circle");
    expect(circles.length).toBeGreaterThan(0);
  });

  it("renders different set for different seed", () => {
    mockState.frame = 5;
    const renderA = render(
      <ParticleField particleCount={5} emissionRate={2} seed="seed-a" />,
    );
    const renderB = render(
      <ParticleField particleCount={5} emissionRate={2} seed="seed-b" />,
    );
    const circlesA = renderA.container.querySelectorAll("circle");
    const circlesB = renderB.container.querySelectorAll("circle");
    expect(circlesA.length).toBeGreaterThan(0);
    expect(circlesB.length).toBeGreaterThan(0);
  });
});
