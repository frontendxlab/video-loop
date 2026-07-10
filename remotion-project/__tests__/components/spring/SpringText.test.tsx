import { describe, it, expect, vi, beforeEach } from "vitest";
import React from "react";
import { render, screen } from "@testing-library/react";
import { SpringText } from "../../../src/components/spring/SpringText";

const mockState = vi.hoisted(() => ({ frame: 0 }));

vi.mock("remotion", () => ({
  useCurrentFrame: () => mockState.frame,
  useVideoConfig: () => ({ width: 1920, height: 1080, fps: 30, durationInFrames: 300 }),
  spring: ({ frame: f, fps = 30 }: { frame: number; fps?: number }) =>
    Math.min(1, Math.max(0, f / fps)),
  Img: ({ src, style }: { src: string; style?: React.CSSProperties }) =>
    React.createElement("img", { src, style }),
}));

describe("SpringText", () => {
  beforeEach(() => {
    mockState.frame = 0;
  });

  it("renders text content", () => {
    render(<SpringText text="Hello World" />);
    expect(screen.getByText("Hello")).toBeTruthy();
    expect(screen.getByText("World")).toBeTruthy();
  });

  it("splits text into word spans", () => {
    const { container } = render(<SpringText text="one two three" />);
    const spans = container.querySelectorAll("span > span");
    expect(spans.length).toBe(3);
  });

  it("words have opacity 0 at frame 0 before startFrame", () => {
    mockState.frame = 0;
    const { container } = render(
      <SpringText text="test" startFrame={10} />,
    );
    const wordSpan = container.querySelector("span > span");
    expect(Number(wordSpan?.style.opacity)).toBe(0);
  });

  it("words become visible after startFrame", () => {
    mockState.frame = 15;
    const { container } = render(
      <SpringText text="test" startFrame={10} />,
    );
    const wordSpan = container.querySelector("span > span");
    expect(Number(wordSpan?.style.opacity)).toBeGreaterThan(0);
  });

  it("applies custom className", () => {
    const { container } = render(
      <SpringText text="hello" className="my-class" />,
    );
    const outer = container.firstChild as HTMLElement;
    expect(outer.className).toBe("my-class");
  });

  it("applies custom style", () => {
    const { container } = render(
      <SpringText text="hello" style={{ color: "red" }} />,
    );
    const outer = container.firstChild as HTMLElement;
    expect(outer.style.color).toBe("red");
  });

  it("direction up applies translateY", () => {
    mockState.frame = 0;
    const { container } = render(
      <SpringText text="test" direction="up" />,
    );
    const wordSpan = container.querySelector("span > span");
    expect(wordSpan?.style.transform).toContain("translateY");
  });

  it("direction scale applies scale transform", () => {
    mockState.frame = 0;
    const { container } = render(
      <SpringText text="test" direction="scale" />,
    );
    const wordSpan = container.querySelector("span > span");
    expect(wordSpan?.style.transform).toContain("scale");
  });
});
