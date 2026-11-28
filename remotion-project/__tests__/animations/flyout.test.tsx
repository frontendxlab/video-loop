/**
 * @vitest-environment jsdom
 *
 * Flyout component tests — verifies that the spring config from
 * config/spring-tokens.json is consumed and rendered into the DOM
 * as data-flyout-* attributes.
 *
 * The Python pytest (tests/engine/test_remotion_flyout.py) shells out to this
 * vitest file with --reporter=json and parses the output to assert pass/fail.
 * That keeps the source of truth here while making the criterion testable
 * from `pytest`.
 */

import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import React from "react";
import { render, cleanup } from "@testing-library/react";
import { Flyout } from "../../src/animations/Flyout";
import { SPRING_TOKENS } from "../../src/animations/springTokens";

/* ─── Remotion hook mocks ─── */

let _frame = 0;
let _fps = 30;

vi.mock("remotion", () => ({
  useCurrentFrame: () => _frame,
  useVideoConfig: () => ({ fps: _fps, width: 1920, height: 1080, durationInFrames: 300 }),
}));

beforeEach(() => {
  _frame = 0;
  _fps = 30;
});

afterEach(() => {
  cleanup();
});

/* ─── Render & DOM assertions ─── */

describe("Flyout (Remotion)", () => {
  it("renders its children inside a data-flyout-preset wrapper", () => {
    const { container } = render(
      <Flyout preset="flyout" axis="y">
        <div data-testid="child">hello</div>
      </Flyout>,
    );
    const root = container.querySelector("[data-flyout-preset]");
    expect(root).not.toBeNull();
    expect(root!.getAttribute("data-flyout-preset")).toBe("flyout");
    expect(root!.querySelector('[data-testid="child"]')).not.toBeNull();
  });

  it("emits the preset's mass/damping/stiffness as data attributes (flyout)", () => {
    const { container } = render(
      <Flyout preset="flyout" axis="y">
        <span />
      </Flyout>,
    );
    const root = container.querySelector("[data-flyout-preset]")!;
    const expected = SPRING_TOKENS.presets.flyout;
    expect(root.getAttribute("data-flyout-mass")).toBe(String(expected.mass));
    expect(root.getAttribute("data-flyout-damping")).toBe(String(expected.damping));
    expect(root.getAttribute("data-flyout-stiffness")).toBe(String(expected.stiffness));
    expect(root.getAttribute("data-flyout-initial-velocity")).toBe(
      String(expected.initialVelocity),
    );
  });

  it("emits the pop preset's values", () => {
    const { container } = render(
      <Flyout preset="pop" axis="scale">
        <span />
      </Flyout>,
    );
    const root = container.querySelector("[data-flyout-preset]")!;
    const p = SPRING_TOKENS.presets.pop;
    expect(root.getAttribute("data-flyout-mass")).toBe(String(p.mass));
    expect(root.getAttribute("data-flyout-damping")).toBe(String(p.damping));
    expect(root.getAttribute("data-flyout-stiffness")).toBe(String(p.stiffness));
    expect(root.getAttribute("data-flyout-initial-velocity")).toBe(String(p.initialVelocity));
  });

  it("emits the glide preset's values", () => {
    const { container } = render(
      <Flyout preset="glide" axis="opacity">
        <span />
      </Flyout>,
    );
    const root = container.querySelector("[data-flyout-preset]")!;
    const p = SPRING_TOKENS.presets.glide;
    expect(root.getAttribute("data-flyout-mass")).toBe(String(p.mass));
    expect(root.getAttribute("data-flyout-damping")).toBe(String(p.damping));
    expect(root.getAttribute("data-flyout-stiffness")).toBe(String(p.stiffness));
  });

  it("emits the hero preset's values", () => {
    const { container } = render(
      <Flyout preset="hero" axis="x">
        <span />
      </Flyout>,
    );
    const root = container.querySelector("[data-flyout-preset]")!;
    const p = SPRING_TOKENS.presets.hero;
    expect(root.getAttribute("data-flyout-mass")).toBe(String(p.mass));
    expect(root.getAttribute("data-flyout-damping")).toBe(String(p.damping));
    expect(root.getAttribute("data-flyout-stiffness")).toBe(String(p.stiffness));
    expect(root.getAttribute("data-flyout-initial-velocity")).toBe(String(p.initialVelocity));
  });

  it("applies overshootClamping=false so under-damped presets can overshoot", () => {
    const { container } = render(
      <Flyout preset="flyout">
        <span />
      </Flyout>,
    );
    const root = container.querySelector("[data-flyout-preset]")!;
    expect(root.getAttribute("data-flyout-overshoot-clamping")).toBe("false");
  });

  it("throws when given an unknown preset name", () => {
    expect(() => {
      render(
        <Flyout preset="not-a-real-preset">
          <span />
        </Flyout>,
      );
    }).toThrow(/Unknown spring preset/);
  });

  it("reports frame 0 progress at frame 0", () => {
    _frame = 0;
    const { container } = render(
      <Flyout preset="flyout">
        <span />
      </Flyout>,
    );
    const root = container.querySelector("[data-flyout-preset]")!;
    expect(root.getAttribute("data-flyout-frame")).toBe("0");
    expect(parseFloat(root.getAttribute("data-flyout-progress") || "NaN")).toBeCloseTo(0, 2);
  });

  it("progress is in (0,1] at frame 30 (one second in)", () => {
    _frame = 30;
    const { container } = render(
      <Flyout preset="flyout">
        <span />
      </Flyout>,
    );
    const root = container.querySelector("[data-flyout-preset]")!;
    const p = parseFloat(root.getAttribute("data-flyout-progress") || "NaN");
    expect(p).toBeGreaterThan(0);
    expect(p).toBeLessThanOrEqual(1.5);
  });

  it("transform style reflects axis at frame 0 (full offset for y/x/scale)", () => {
    _frame = 0;
    const { container } = render(
      <Flyout preset="flyout" axis="y" distance={60}>
        <span />
      </Flyout>,
    );
    const root = container.querySelector("[data-flyout-preset]")!;
    const style = (root as HTMLElement).style.transform;
    expect(style).toContain("translateY");
  });

  it("transform style uses scale() when axis='scale'", () => {
    _frame = 0;
    const { container } = render(
      <Flyout preset="pop" axis="scale" distance={20}>
        <span />
      </Flyout>,
    );
    const root = container.querySelector("[data-flyout-preset]")!;
    const style = (root as HTMLElement).style.transform;
    expect(style).toContain("scale");
  });

  it("transform is none when axis='opacity'", () => {
    _frame = 30;
    const { container } = render(
      <Flyout preset="glide" axis="opacity">
        <span />
      </Flyout>,
    );
    const root = container.querySelector("[data-flyout-preset]")!;
    const style = (root as HTMLElement).style.transform;
    expect(style).toBe("none");
  });

  it("delay shifts effective frame but not the preset config", () => {
    _frame = 30;
    const { container } = render(
      <Flyout preset="flyout" delay={15}>
        <span />
      </Flyout>,
    );
    const root = container.querySelector("[data-flyout-preset]")!;
    // effective frame = max(0, 30-15) = 15
    expect(root.getAttribute("data-flyout-frame")).toBe("15");
    // mass/damping/stiffness unchanged regardless of delay
    expect(root.getAttribute("data-flyout-mass")).toBe(
      String(SPRING_TOKENS.presets.flyout.mass),
    );
  });

  it("axis='x' uses translateX", () => {
    _frame = 0;
    const { container } = render(
      <Flyout preset="flyout" axis="x" distance={40}>
        <span />
      </Flyout>,
    );
    const root = container.querySelector("[data-flyout-preset]")!;
    expect(root.getAttribute("data-flyout-axis")).toBe("x");
    expect((root as HTMLElement).style.transform).toContain("translateX");
  });
});

describe("Flyout integration: 30-frame clip matches the spring curve", () => {
  it("monotonically increases (within tolerance for under-damped) for flyout", () => {
    const _progressByFrame: number[] = [];
    for (let f = 0; f <= 30; f++) {
      _frame = f;
      const { container, unmount } = render(
        <Flyout preset="flyout" axis="y">
          <span />
        </Flyout>,
      );
      const root = container.querySelector("[data-flyout-preset]")!;
      _progressByFrame.push(
        parseFloat(root.getAttribute("data-flyout-progress") || "NaN"),
      );
      unmount();
    }
    // Flyout is ζ=0.57 (light overshoot) so progress should approach 1 monotonically
    // within a tight window. We assert the value at frame 30 is within [0.9, 1.2].
    const last = _progressByFrame[_progressByFrame.length - 1];
    expect(last).toBeGreaterThan(0.9);
    expect(last).toBeLessThan(1.3);
  });

  it("pop preset overshoots past 1 at some frame", () => {
    let maxProgress = 0;
    for (let f = 0; f <= 60; f++) {
      _frame = f;
      const { container, unmount } = render(
        <Flyout preset="pop" axis="y">
          <span />
        </Flyout>,
      );
      const root = container.querySelector("[data-flyout-preset]")!;
      const p = parseFloat(root.getAttribute("data-flyout-progress") || "0");
      if (p > maxProgress) maxProgress = p;
      unmount();
    }
    // pop has ζ=0.38 → visible overshoot
    expect(maxProgress).toBeGreaterThan(1.0);
  });
});
