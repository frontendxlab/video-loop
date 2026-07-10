/** TrailEffect: ghost layers, opacity decay, scale decay, lead element. */

import { describe, it, expect, vi } from "vitest";
import { render } from "@testing-library/react";
import React from "react";
import { TrailEffect } from "../../src/components/TrailEffect";

vi.mock("remotion", () => ({
  useCurrentFrame: vi.fn(() => 60),
}));

describe("TrailEffect", () => {
  it("renders lead element", () => {
    const { container } = render(
      <TrailEffect trailCount={3}>
        <div data-testid="child">Hello</div>
      </TrailEffect>,
    );
    // Lead is in a div with position relative + z-index 1
    const lead = container.querySelector('[style*="z-index: 1"]');
    expect(lead).toBeTruthy();
    expect(lead?.textContent).toContain("Hello");
  });

  it("hides lead when showLead is false", () => {
    const { container } = render(
      <TrailEffect trailCount={3} showLead={false}>
        <div>Hidden</div>
      </TrailEffect>,
    );
    const leadContainer = container.querySelector('[style*="z-index: 1"]');
    expect(leadContainer).toBeNull();
  });

  it("renders ghost trail layers", () => {
    const { container } = render(
      <TrailEffect trailCount={5} delay={1}>
        <div>Test</div>
      </TrailEffect>,
    );
    // Ghost layers have position absolute
    const ghostLayers = container.querySelectorAll(
      '[style*="position: absolute"]',
    );
    expect(ghostLayers.length).toBe(5);
  });

  it("ghosts have decreasing opacity", () => {
    const { container } = render(
      <TrailEffect trailCount={3} delay={1} opacityDecay={0.5}>
        <div>Test</div>
      </TrailEffect>,
    );
    const ghostLayers = container.querySelectorAll(
      '[style*="position: absolute"]',
    );
    expect(ghostLayers.length).toBe(3);
    const opacities = Array.from(ghostLayers).map(
      (el) => parseFloat((el as HTMLElement).style.opacity),
    );
    expect(opacities[0]).toBe(0.5);
    expect(opacities[1]).toBe(0.25);
    expect(opacities[2]).toBeCloseTo(0.125);
  });

  it("ghosts have decreasing scale", () => {
    const { container } = render(
      <TrailEffect trailCount={2} delay={1} scaleDecay={0.8}>
        <div>Test</div>
      </TrailEffect>,
    );
    const ghostLayers = container.querySelectorAll(
      '[style*="position: absolute"]',
    );
    const transforms = Array.from(ghostLayers).map(
      (el) => (el as HTMLElement).style.transform,
    );
    expect(transforms[0]).toContain("scale(0.8");
    expect(transforms[1]).toContain("scale(0.64");
  });

  it("renders zero ghosts when trailCount is 0", () => {
    const { container } = render(
      <TrailEffect trailCount={0}>
        <div>No trail</div>
      </TrailEffect>,
    );
    const ghostLayers = container.querySelectorAll(
      '[style*="position: absolute"]',
    );
    expect(ghostLayers.length).toBe(0);
  });

  it("ghosts have pointerEvents none", () => {
    const { container } = render(
      <TrailEffect trailCount={2} delay={1}>
        <div>Test</div>
      </TrailEffect>,
    );
    const ghostLayers = container.querySelectorAll(
      '[style*="position: absolute"]',
    );
    ghostLayers.forEach((el) => {
      expect((el as HTMLElement).style.pointerEvents).toBe("none");
    });
  });
});
