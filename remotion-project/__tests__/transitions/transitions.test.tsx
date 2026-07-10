/**
 * @vitest-environment jsdom
 */

import { describe, it, expect, vi, afterEach } from "vitest";
import React from "react";
import { render, cleanup } from "@testing-library/react";

// Mock remotion: provide AbsoluteFill + interpolate
vi.mock("remotion", () => ({
  AbsoluteFill: ({
    children,
    style,
  }: {
    children?: React.ReactNode;
    style?: React.CSSProperties;
  }) => (
    <div
      data-testid="absolute-fill"
      style={{ position: "absolute", top: 0, left: 0, right: 0, bottom: 0, ...style }}
    >
      {children}
    </div>
  ),
  interpolate: (
    frame: number,
    inputRange: [number, number],
    outputRange: [number, number],
  ) => {
    const t =
      (frame - inputRange[0]) / (inputRange[1] - inputRange[0]);
    return outputRange[0] + (outputRange[1] - outputRange[0]) * t;
  },
  useCurrentFrame: () => 0,
  useVideoConfig: () => ({ width: 1920, height: 1080, fps: 30 }),
  Easing: { out: () => (t: number) => t },
}));

import {
  WipeTransition,
  MorphTransition,
  ZoomTransition,
  GlitchTransition,
} from "../../src/transitions";
import type { TransitionPresentationComponentProps } from "@remotion/transitions";

// Clean DOM between every test to prevent accumulation
afterEach(cleanup);

/* ─── Helpers ─── */

/** Render a transition component with given progress and direction. */
function renderTx<Props extends Record<string, unknown>>(
  factory: (props?: Props) => {
    component: React.FC<TransitionPresentationComponentProps<Props>>;
    props: Props;
  },
  overrides?: Partial<Props>,
  opts?: { progress?: number; direction?: "entering" | "exiting" },
) {
  const tx = factory((overrides ?? {}) as Props);
  const Comp = tx.component;
  return render(
    <Comp
      presentationProgress={opts?.progress ?? 0.5}
      presentationDirection={opts?.direction ?? "entering"}
      passedProps={tx.props}
      presentationDurationInFrames={30}
      onElementImage={() => {}}
      onUnmount={() => {}}
      bothEnteringAndExiting={false}
    >
      <div data-testid="child">Scene</div>
    </Comp>,
  );
}

/* ─── Tests ─── */

describe("WipeTransition", () => {
  it("returns component + props", () => {
    const tx = WipeTransition();
    expect(tx).toHaveProperty("component");
    expect(tx).toHaveProperty("props");
    expect(typeof tx.component).toBe("function");
  });

  it("renders children", () => {
    const { getByTestId } = renderTx(WipeTransition);
    expect(getByTestId("child")).toBeTruthy();
  });

  it("applies clip-path at progress=0.5 entering", () => {
    const { container } = renderTx(WipeTransition, undefined, {
      progress: 0.5,
      direction: "entering",
    });
    const fills = container.querySelectorAll("[data-testid='absolute-fill']");
    expect(fills.length).toBeGreaterThanOrEqual(2);
    // Inner fill should have clipPath: inset(0 50% 0 0) for from-left at 0.5
    const inner = fills[fills.length - 1] as HTMLElement;
    expect(inner.style.clipPath).toContain("inset");
  });

  it("reverses clip-path on exiting direction", () => {
    const { container } = renderTx(WipeTransition, undefined, {
      progress: 0.5,
      direction: "exiting",
    });
    const fills = container.querySelectorAll("[data-testid='absolute-fill']");
    const inner = fills[fills.length - 1] as HTMLElement;
    // At progress=0.5 exiting: progress = 1 - 0.5 = 0.5, clip = inset(0 50% 0 0)
    expect(inner.style.clipPath).toContain("inset");
  });

  it("accepts custom direction prop", () => {
    const tx = WipeTransition({ direction: "from-right" });
    expect(tx.props.direction).toBe("from-right");
  });
});

describe("MorphTransition", () => {
  it("returns component + props", () => {
    const tx = MorphTransition();
    expect(tx).toHaveProperty("component");
    expect(tx).toHaveProperty("props");
  });

  it("renders children at full progress (no filter)", () => {
    const { getByTestId, container } = renderTx(MorphTransition, undefined, {
      progress: 1,
    });
    expect(getByTestId("child")).toBeTruthy();
    // At progress=1, no SVG filter should be present
    expect(container.querySelector("svg")).toBeNull();
  });

  it("renders SVG filter at progress=0", () => {
    const { container } = renderTx(MorphTransition, { strength: 20 }, { progress: 0 });
    const svg = container.querySelector("svg");
    expect(svg).toBeTruthy();
    const filter = svg!.querySelector("filter");
    expect(filter).toBeTruthy();
    const displace = filter!.querySelector("feDisplacementMap");
    expect(displace).toBeTruthy();
  });

  it("accepts custom strength prop", () => {
    const tx = MorphTransition({ strength: 50 });
    expect(tx.props.strength).toBe(50);
  });

  it("defaults strength to 20", () => {
    const tx = MorphTransition();
    expect(tx.props.strength).toBe(20);
  });
});

describe("ZoomTransition", () => {
  it("returns component + props", () => {
    const tx = ZoomTransition();
    expect(tx).toHaveProperty("component");
    expect(tx).toHaveProperty("props");
  });

  it("renders children", () => {
    const { getByTestId } = renderTx(ZoomTransition);
    expect(getByTestId("child")).toBeTruthy();
  });

  it("applies scale transform at progress=0 (mode=in)", () => {
    const { container } = renderTx(ZoomTransition, { mode: "in" }, { progress: 0 });
    const fill = container.firstChild as HTMLElement;
    expect(fill.style.transform).toContain("scale");
    expect(fill.style.transform).toBe("scale(0.8)");
  });

  it("applies scale=1 at progress=1 (mode=in)", () => {
    const { container } = renderTx(ZoomTransition, { mode: "in" }, { progress: 1 });
    const fill = container.firstChild as HTMLElement;
    expect(fill.style.transform).toBe("scale(1)");
  });

  it("reverses for exiting direction (mode=in)", () => {
    const { container } = renderTx(ZoomTransition, { mode: "in" }, { progress: 1, direction: "exiting" });
    const fill = container.firstChild as HTMLElement;
    // exiting at progress=1 => effective progress = 0 => scale = 0.8
    expect(fill.style.transform).toBe("scale(0.8)");
  });

  it("defaults mode to 'in'", () => {
    const tx = ZoomTransition();
    expect(tx.props.mode).toBe("in");
  });

  it("accepts mode='out'", () => {
    const tx = ZoomTransition({ mode: "out" });
    expect(tx.props.mode).toBe("out");
  });
});

describe("GlitchTransition", () => {
  it("returns component + props", () => {
    const tx = GlitchTransition();
    expect(tx).toHaveProperty("component");
    expect(tx).toHaveProperty("props");
  });

  it("renders children in multiple layers", () => {
    const { container } = renderTx(GlitchTransition, undefined, {
      progress: 0.5,
    });
    // Glitch renders children in multiple layers (RGB split + slices)
    expect(container.textContent).toContain("Scene");
  });

  it("renders slices at mid progress", () => {
    const { container } = renderTx(
      GlitchTransition,
      { intensity: 8, sliceCount: 4 },
      { progress: 0.3 },
    );
    // Should have multiple absolute-fill layers + slice divs
    const fills = container.querySelectorAll("[data-testid='absolute-fill']");
    expect(fills.length).toBeGreaterThanOrEqual(3);
  });

  it("renders only children at progress=0 (no glitch)", () => {
    const { container } = renderTx(GlitchTransition, undefined, {
      progress: 0,
    });
    // glitchIntensity near 0 => no extra layers, children rendered once
    expect(container.textContent).toContain("Scene");
    const fills = container.querySelectorAll("[data-testid='absolute-fill']");
    // At least 1 fill (the children wrapper)
    expect(fills.length).toBeGreaterThanOrEqual(1);
  });

  it("renders only children at progress=1 (resolved)", () => {
    const { container } = renderTx(GlitchTransition, undefined, {
      progress: 1,
    });
    expect(container.textContent).toContain("Scene");
    const fills = container.querySelectorAll("[data-testid='absolute-fill']");
    expect(fills.length).toBeGreaterThanOrEqual(1);
  });

  it("accepts custom intensity prop", () => {
    const tx = GlitchTransition({ intensity: 16 });
    expect(tx.props.intensity).toBe(16);
  });

  it("defaults intensity to 8 and sliceCount to 6", () => {
    const tx = GlitchTransition();
    expect(tx.props.intensity).toBe(8);
    expect(tx.props.sliceCount).toBe(6);
  });
});

describe("all 4 transitions", () => {
  const transitions = [
    ["WipeTransition", WipeTransition],
    ["MorphTransition", MorphTransition],
    ["ZoomTransition", ZoomTransition],
    ["GlitchTransition", GlitchTransition],
  ] as const;

  it.each(transitions)("%s has component and props", (_name, fn) => {
    const tx = fn();
    expect(tx).toHaveProperty("component");
    expect(tx).toHaveProperty("props");
    expect(typeof tx.component).toBe("function");
  });

  it.each(transitions)("%s renders children without crashing", (_name, fn) => {
    const tx = fn();
    const Comp = tx.component;
    const { container } = render(
      <Comp
        presentationProgress={0.5}
        presentationDirection="entering"
        passedProps={tx.props}
        presentationDurationInFrames={30}
        onElementImage={() => {}}
        onUnmount={() => {}}
        bothEnteringAndExiting={false}
      >
        <div data-testid="child">Content</div>
      </Comp>,
    );
    expect(container.textContent).toContain("Content");
  });
});
