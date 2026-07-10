import { describe, it, expect, vi, beforeEach } from "vitest";
import React from "react";
import { render } from "@testing-library/react";
import { SpringChart } from "../../../src/components/spring/SpringChart";

const mockState = vi.hoisted(() => ({ frame: 0 }));

vi.mock("remotion", () => ({
  useCurrentFrame: () => mockState.frame,
  useVideoConfig: () => ({ width: 1920, height: 1080, fps: 30, durationInFrames: 300 }),
  spring: ({ frame: f, fps = 30 }: { frame: number; fps?: number }) =>
    Math.min(1, Math.max(0, f / fps)),
  Img: ({ src, style, className }: { src: string; style?: React.CSSProperties; className?: string }) =>
    React.createElement("img", { src, style, className }),
}));

const sampleData = [
  { label: "A", value: 100 },
  { label: "B", value: 200 },
  { label: "C", value: 150 },
];

describe("SpringChart", () => {
  beforeEach(() => {
    mockState.frame = 0;
  });

  it("renders SVG element", () => {
    const { container } = render(<SpringChart data={sampleData} />);
    expect(container.querySelector("svg")).toBeTruthy();
  });

  it("renders correct number of bars", () => {
    const { container } = render(<SpringChart data={sampleData} />);
    const bars = container.querySelectorAll("rect");
    expect(bars.length).toBe(sampleData.length);
  });

  it("renders labels for each data point", () => {
    const { container } = render(<SpringChart data={sampleData} />);
    const labels = container.querySelectorAll("text");
    const labelTexts = Array.from(labels).map((l) => l.textContent);
    expect(labelTexts).toContain("A");
    expect(labelTexts).toContain("B");
    expect(labelTexts).toContain("C");
  });

  it("bars have fill color", () => {
    const { container } = render(
      <SpringChart data={sampleData} barColor="#FF0000" />,
    );
    const bars = container.querySelectorAll("rect");
    bars.forEach((bar) => {
      expect(bar.getAttribute("fill")).toBe("#FF0000");
    });
  });

  it("bars have height 0 at frame 0 before startFrame", () => {
    mockState.frame = 0;
    const { container } = render(
      <SpringChart data={sampleData} startFrame={10} />,
    );
    const bars = container.querySelectorAll("rect");
    bars.forEach((bar) => {
      expect(Number(bar.getAttribute("height"))).toBe(0);
    });
  });

  it("bars have positive height after spring settles", () => {
    mockState.frame = 120;
    const { container } = render(
      <SpringChart data={sampleData} startFrame={0} />,
    );
    const bars = container.querySelectorAll("rect");
    bars.forEach((bar) => {
      expect(Number(bar.getAttribute("height"))).toBeGreaterThan(0);
    });
  });

  it("renders gridlines (5 lines + 2 axes = 7 lines)", () => {
    const { container } = render(<SpringChart data={sampleData} />);
    const lines = container.querySelectorAll("line");
    // 5 horizontal gridlines + 2 axis lines
    expect(lines.length).toBe(7);
  });

  it("applies custom className", () => {
    const { container } = render(
      <SpringChart data={sampleData} className="chart-svg" />,
    );
    const svg = container.querySelector("svg");
    expect(svg?.getAttribute("class")).toBe("chart-svg");
  });

  it("applies custom style", () => {
    const { container } = render(
      <SpringChart data={sampleData} style={{ margin: 10 }} />,
    );
    const svg = container.querySelector("svg");
    expect(svg?.style.margin).toBe("10px");
  });

  it("handles empty data gracefully", () => {
    const { container } = render(<SpringChart data={[]} />);
    expect(container.querySelector("svg")).toBeTruthy();
    expect(container.querySelectorAll("rect").length).toBe(0);
  });

  it("handles single data point", () => {
    const { container } = render(
      <SpringChart data={[{ label: "Only", value: 50 }]} />,
    );
    expect(container.querySelectorAll("rect").length).toBe(1);
    const texts = container.querySelectorAll("text");
    const labels = Array.from(texts).map((t) => t.textContent);
    expect(labels).toContain("Only");
  });
});
