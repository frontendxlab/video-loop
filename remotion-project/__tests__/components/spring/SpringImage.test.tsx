import { describe, it, expect, vi, beforeEach } from "vitest";
import React from "react";
import { render } from "@testing-library/react";
import { SpringImage } from "../../../src/components/spring/SpringImage";

const mockState = vi.hoisted(() => ({ frame: 0 }));

vi.mock("remotion", () => ({
  useCurrentFrame: () => mockState.frame,
  useVideoConfig: () => ({ width: 1920, height: 1080, fps: 30, durationInFrames: 300 }),
  spring: ({ frame: f, fps = 30 }: { frame: number; fps?: number }) =>
    Math.min(1, Math.max(0, f / fps)),
  Img: ({ src, style, className }: { src: string; style?: React.CSSProperties; className?: string }) =>
    React.createElement("img", { src, style, className }),
}));

describe("SpringImage", () => {
  beforeEach(() => {
    mockState.frame = 0;
  });

  it("renders img with correct src", () => {
    const { container } = render(<SpringImage src="https://example.com/img.png" />);
    const img = container.querySelector("img");
    expect(img?.getAttribute("src")).toBe("https://example.com/img.png");
  });

  it("has opacity 0 at frame 0 with startFrame > 0 (fade mode)", () => {
    mockState.frame = 0;
    const { container } = render(
      <SpringImage src="test.png" startFrame={10} animation="fade" />,
    );
    const img = container.querySelector("img");
    expect(Number(img?.style.opacity)).toBe(0);
  });

  it("has full opacity after spring settles", () => {
    mockState.frame = 60;
    const { container } = render(
      <SpringImage src="test.png" startFrame={0} />,
    );
    const img = container.querySelector("img");
    expect(Number(img?.style.opacity)).toBe(1);
  });

  it("scale animation applies scale transform", () => {
    mockState.frame = 0;
    const { container } = render(
      <SpringImage src="test.png" animation="scale" />,
    );
    const img = container.querySelector("img");
    expect(img?.style.transform).toContain("scale");
  });

  it("rotate animation applies rotate transform", () => {
    mockState.frame = 0;
    const { container } = render(
      <SpringImage src="test.png" animation="rotate" />,
    );
    const img = container.querySelector("img");
    expect(img?.style.transform).toContain("rotate");
  });

  it("scale animation has opacity 1 regardless of spring", () => {
    mockState.frame = 0;
    const { container } = render(
      <SpringImage src="test.png" animation="scale" />,
    );
    const img = container.querySelector("img");
    expect(Number(img?.style.opacity)).toBe(1);
  });

  it("fade animation sets opacity from spring", () => {
    mockState.frame = 0;
    const { container } = render(
      <SpringImage src="test.png" animation="fade" />,
    );
    const img = container.querySelector("img");
    expect(Number(img?.style.opacity)).toBe(0);
  });

  it("applies custom className", () => {
    const { container } = render(
      <SpringImage src="test.png" className="my-img" />,
    );
    const img = container.querySelector("img");
    expect(img?.className).toBe("my-img");
  });
});
