/** BackgroundAnimation: gradient, mesh, noise, direction modes. */

import { describe, it, expect, vi } from "vitest";
import { render } from "@testing-library/react";
import React from "react";
import { BackgroundAnimation } from "../../src/components/BackgroundAnimation";

vi.mock("remotion", () => ({
  useCurrentFrame: vi.fn(() => 0),
  interpolate: vi.fn(
    (val: number, inp: number[], out: number[]) =>
      out[0] + ((val - inp[0]) / (inp[1] - inp[0])) * (out[1] - out[0]),
  ),
}));

describe("BackgroundAnimation", () => {
  it("renders SVG element", () => {
    const { container } = render(<BackgroundAnimation />);
    expect(container.querySelector("svg")).toBeTruthy();
  });

  it("renders base gradient rect", () => {
    const { container } = render(<BackgroundAnimation />);
    const rects = container.querySelectorAll("rect");
    expect(rects.length).toBeGreaterThanOrEqual(1);
    const bgRect = rects[0];
    expect(bgRect?.getAttribute("width")).toBe("1920");
    expect(bgRect?.getAttribute("height")).toBe("1080");
  });

  it("renders mesh circles when showMesh is true", () => {
    const { container } = render(
      <BackgroundAnimation showMesh meshCount={3} />,
    );
    const circles = container.querySelectorAll("circle");
    expect(circles.length).toBe(3);
  });

  it("hides mesh circles when showMesh is false", () => {
    const { container } = render(<BackgroundAnimation showMesh={false} />);
    const circles = container.querySelectorAll("circle");
    expect(circles.length).toBe(0);
  });

  it("renders noise texture when noiseOpacity > 0", () => {
    const { container } = render(<BackgroundAnimation noiseOpacity={0.05} />);
    const filters = container.querySelectorAll("filter");
    expect(filters.length).toBeGreaterThanOrEqual(1);
    const turbulences = container.querySelectorAll("feTurbulence");
    expect(turbulences.length).toBe(1);
  });

  it("omits noise filter when noiseOpacity is 0", () => {
    const { container } = render(<BackgroundAnimation noiseOpacity={0} />);
    const turbulences = container.querySelectorAll("feTurbulence");
    expect(turbulences.length).toBe(0);
  });

  it("uses diagonal gradient direction by default", () => {
    const { container } = render(<BackgroundAnimation direction="diagonal" />);
    const grad = container.querySelector("linearGradient");
    const transform = grad?.getAttribute("gradientTransform") || "";
    expect(transform).toContain("rotate(135)");
  });

  it("uses horizontal gradient direction", () => {
    const { container } = render(<BackgroundAnimation direction="horizontal" />);
    const grad = container.querySelector("linearGradient");
    const transform = grad?.getAttribute("gradientTransform") || "";
    expect(transform).toContain("rotate(0)");
  });

  it("uses vertical gradient direction", () => {
    const { container } = render(<BackgroundAnimation direction="vertical" />);
    const grad = container.querySelector("linearGradient");
    const transform = grad?.getAttribute("gradientTransform") || "";
    expect(transform).toContain("rotate(90)");
  });

  it("renders radial gradient for radial direction", () => {
    const { container } = render(<BackgroundAnimation direction="radial" />);
    const radGrad = container.querySelector("radialGradient");
    expect(radGrad).toBeTruthy();
  });

  it("applies masterOpacity to SVG", () => {
    const { container } = render(<BackgroundAnimation masterOpacity={0.7} />);
    const svg = container.querySelector("svg");
    expect(svg?.style.opacity).toBe("0.7");
  });

  it("respects custom width and height", () => {
    const { container } = render(
      <BackgroundAnimation width={640} height={360} />,
    );
    const svg = container.querySelector("svg");
    expect(svg?.getAttribute("width")).toBe("640");
    expect(svg?.getAttribute("height")).toBe("360");
  });

  it("renders gradient stops from custom colors", () => {
    const { container } = render(
      <BackgroundAnimation colors={["#111", "#222", "#333"]} />,
    );
    const stops = container.querySelectorAll("stop");
    expect(stops.length).toBe(3);
    stops.forEach((s, i) => {
      expect(s.getAttribute("stop-color")).toBe(
        i === 0 ? "#111" : i === 1 ? "#222" : "#333",
      );
    });
  });

  it("SVG pointerEvents is none", () => {
    const { container } = render(<BackgroundAnimation />);
    const svg = container.querySelector("svg");
    expect(svg?.style.pointerEvents).toBe("none");
  });
});
