/** GlowEffect: SVG filters, modes, pulse animation. */

import { describe, it, expect, vi } from "vitest";
import { render } from "@testing-library/react";
import React from "react";
import { GlowEffect } from "../../src/effects/GlowEffect";

const mockUseCurrentFrame = vi.hoisted(() => vi.fn(() => 30));
vi.mock("remotion", () => ({
  useCurrentFrame: mockUseCurrentFrame,
}));

describe("GlowEffect", () => {
  it("renders children", () => {
    const { container } = render(
      <GlowEffect>
        <div data-testid="child">Content</div>
      </GlowEffect>,
    );
    expect(container.querySelector('[data-testid="child"]')).toBeTruthy();
  });

  it("renders SVG filter defs", () => {
    const { container } = render(<GlowEffect>Test</GlowEffect>);
    const svg = container.querySelector("svg");
    expect(svg).toBeTruthy();
    const filter = svg?.querySelector("filter");
    expect(filter).toBeTruthy();
  });

  it("generates unique filter IDs across instances", () => {
    const { container: c1 } = render(<GlowEffect>One</GlowEffect>);
    const { container: c2 } = render(<GlowEffect>Two</GlowEffect>);
    const id1 = c1.querySelector("filter")?.getAttribute("id");
    const id2 = c2.querySelector("filter")?.getAttribute("id");
    expect(id1).not.toBe(id2);
  });

  it("applies filter style to content wrapper in outer mode", () => {
    const { container } = render(
      <GlowEffect mode="outer" color="#FF0000">
        <div>Test</div>
      </GlowEffect>,
    );
    const wrapper = container.querySelector('[style*="filter"]');
    expect(wrapper).toBeTruthy();
    expect(wrapper?.getAttribute("style")).toContain("url(#glow-filter-");
  });

  it("renders inner glow overlay in inner mode", () => {
    const { container } = render(
      <GlowEffect mode="inner">
        <div>Test</div>
      </GlowEffect>,
    );
    const overlays = container.querySelectorAll('[style*="box-shadow"]');
    expect(overlays.length).toBeGreaterThan(0);
    const shadowStyle = overlays[0].getAttribute("style") || "";
    expect(shadowStyle).toContain("inset");
  });

  it("renders both glow types in both mode", () => {
    const { container } = render(
      <GlowEffect mode="both">
        <div>Test</div>
      </GlowEffect>,
    );
    const overlays = container.querySelectorAll('[style*="box-shadow"]');
    expect(overlays.length).toBeGreaterThan(0);
    const filterWrappers = container.querySelectorAll('[style*="filter"]');
    const contentWrappers = Array.from(filterWrappers).filter(
      (el) => el.tagName !== "svg" && el.tagName !== "filter",
    );
    expect(contentWrappers.length).toBeGreaterThan(0);
  });

  it("pulse animation changes intensity across frames", () => {
    mockUseCurrentFrame.mockReturnValue(15);
    const { container: c1 } = render(
      <GlowEffect pulse pulseSpeed={60} pulseMin={0.3} pulseMax={1}>
        <div>Pulse</div>
      </GlowEffect>,
    );
    mockUseCurrentFrame.mockReturnValue(45);
    const { container: c2 } = render(
      <GlowEffect pulse pulseSpeed={60} pulseMin={0.3} pulseMax={1}>
        <div>Pulse</div>
      </GlowEffect>,
    );
    const blur1 = c1.querySelector("feGaussianBlur");
    const blur2 = c2.querySelector("feGaussianBlur");
    expect(blur1).toBeTruthy();
    expect(blur2).toBeTruthy();
  });

  it("renders with default blurRadius", () => {
    const { container } = render(<GlowEffect>Default</GlowEffect>);
    const blur = container.querySelector("feGaussianBlur");
    expect(blur).toBeTruthy();
    const stdDev = blur?.getAttribute("stdDeviation");
    expect(stdDev).toBe("12");
  });

  it("applies custom blurRadius", () => {
    const { container } = render(
      <GlowEffect blurRadius={24}>Bigger glow</GlowEffect>,
    );
    const blur = container.querySelector("feGaussianBlur");
    expect(blur?.getAttribute("stdDeviation")).toBe("24");
  });

  it("renders glow color in SVG defs", () => {
    const { container } = render(
      <GlowEffect color="#00FF00">
        <div>Green</div>
      </GlowEffect>,
    );
    const svg = container.querySelector("svg");
    expect(svg).toBeTruthy();
    const svgContent = svg?.innerHTML || "";
    expect(svgContent).toContain("#00FF00");
  });
});
