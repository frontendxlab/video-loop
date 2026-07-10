/** ParticleSystem: emission, simulation, shapes, fade-in/out. */

import { describe, it, expect, vi } from "vitest";
import { render } from "@testing-library/react";
import React from "react";
import { ParticleSystem } from "../../src/components/ParticleSystem";

const mockUseCurrentFrame = vi.hoisted(() => vi.fn(() => 0));
vi.mock("remotion", () => ({
  useCurrentFrame: mockUseCurrentFrame,
}));

describe("ParticleSystem rendering", () => {
  it("renders SVG element", () => {
    const { container } = render(<ParticleSystem />);
    expect(container.querySelector("svg")).toBeTruthy();
  });

  it("renders particles when emitRate > 0 and frame > 0", () => {
    mockUseCurrentFrame.mockReturnValue(30);
    const { container } = render(
      <ParticleSystem emitRate={30} maxParticles={50} />,
    );
    const groups = container.querySelectorAll("svg > g");
    expect(groups.length).toBeGreaterThan(0);
  });

  it("renders zero particles at frame 0", () => {
    mockUseCurrentFrame.mockReturnValue(0);
    const { container } = render(
      <ParticleSystem emitRate={30} maxParticles={50} />,
    );
    const groups = container.querySelectorAll("svg > g");
    expect(groups.length).toBe(0);
  });

  it("respects maxParticles cap", () => {
    mockUseCurrentFrame.mockReturnValue(300);
    const { container } = render(
      <ParticleSystem emitRate={100} maxParticles={5} />,
    );
    const groups = container.querySelectorAll("svg > g");
    expect(groups.length).toBeLessThanOrEqual(5);
  });

  it("renders circle shapes by default", () => {
    mockUseCurrentFrame.mockReturnValue(60);
    const { container } = render(
      <ParticleSystem emitRate={20} maxParticles={10} />,
    );
    const circles = container.querySelectorAll("circle");
    expect(circles.length).toBeGreaterThan(0);
  });

  it("renders square shapes when specified", () => {
    mockUseCurrentFrame.mockReturnValue(60);
    const { container } = render(
      <ParticleSystem
        emitRate={20}
        maxParticles={10}
        shapes={["square"]}
      />,
    );
    const rects = container.querySelectorAll("rect");
    expect(rects.length).toBeGreaterThan(0);
  });

  it("renders diamond shapes when specified", () => {
    mockUseCurrentFrame.mockReturnValue(60);
    const { container } = render(
      <ParticleSystem
        emitRate={20}
        maxParticles={10}
        shapes={["diamond"]}
      />,
    );
    const polys = container.querySelectorAll("polygon");
    expect(polys.length).toBeGreaterThan(0);
  });

  it("applies masterOpacity to SVG", () => {
    mockUseCurrentFrame.mockReturnValue(0);
    const { container } = render(<ParticleSystem masterOpacity={0.5} />);
    const svg = container.querySelector("svg");
    expect(svg?.style.opacity).toBe("0.5");
  });

  it("deterministic seed produces consistent particle count", () => {
    mockUseCurrentFrame.mockReturnValue(60);
    const { container: c1 } = render(
      <ParticleSystem seed="test-seed" emitRate={10} maxParticles={20} />,
    );
    const { container: c2 } = render(
      <ParticleSystem seed="test-seed" emitRate={10} maxParticles={20} />,
    );
    expect(c1.querySelectorAll("svg > g").length).toBe(
      c2.querySelectorAll("svg > g").length,
    );
  });

  it("applies frameOffset to shift particle positions", () => {
    mockUseCurrentFrame.mockReturnValue(0);
    const { container: c1 } = render(
      <ParticleSystem seed="offset-test" emitRate={10} maxParticles={10} frameOffset={0} />,
    );
    const { container: c2 } = render(
      <ParticleSystem seed="offset-test" emitRate={10} maxParticles={10} frameOffset={100} />,
    );
    expect(c1.querySelectorAll("svg > g").length).toBe(0);
    expect(c2.querySelectorAll("svg > g").length).toBeGreaterThan(0);
  });

  it("renders particles with custom colors", () => {
    mockUseCurrentFrame.mockReturnValue(60);
    const { container } = render(
      <ParticleSystem
        emitRate={10}
        maxParticles={5}
        particleColors={["#FF0000", "#00FF00"]}
      />,
    );
    const circles = container.querySelectorAll("circle");
    circles.forEach((c) => {
      expect(["#FF0000", "#00FF00"]).toContain(c.getAttribute("fill"));
    });
  });

  it("SVG pointerEvents is none", () => {
    mockUseCurrentFrame.mockReturnValue(0);
    const { container } = render(<ParticleSystem />);
    const svg = container.querySelector("svg");
    expect(svg?.style.pointerEvents).toBe("none");
  });
});
