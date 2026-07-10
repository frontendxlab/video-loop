import { describe, expect, it } from "vitest";
import { calcSpring, SPRING_PRESETS, useSpring } from "../../src/animations/spring";
import { EASING_PRESETS, bounceOut, elasticOut, backOut } from "../../src/animations/easing";

/* ─── Spring physics ─── */

describe("calcSpring", () => {
  it("returns 0 at frame 0", () => {
    expect(calcSpring(0, 30)).toBeCloseTo(0, 3);
  });

  it("monotonically increases to ~1 for smooth preset", () => {
    const fps = 30;
    const cfg = SPRING_PRESETS.smooth;
    let prev = 0;
    for (let f = 1; f <= 60; f++) {
      const v = calcSpring(f, fps, cfg);
      expect(v).toBeGreaterThanOrEqual(prev);
      prev = v;
    }
    // Should reach ~1 by frame 60
    expect(prev).toBeCloseTo(1, 1);
  });

  it("bounce preset overshoots past 1", () => {
    const fps = 30;
    const values = Array.from({ length: 60 }, (_, i) =>
      calcSpring(i + 1, fps, SPRING_PRESETS.bounce),
    );
    const max = Math.max(...values);
    expect(max).toBeGreaterThan(1.0);
    // Eventually settles near 1
    const last = values[values.length - 1];
    expect(last).toBeCloseTo(1, 1);
  });

  it("elastic preset oscillates", () => {
    const fps = 30;
    const values = Array.from({ length: 90 }, (_, i) =>
      calcSpring(i + 1, fps, SPRING_PRESETS.elastic),
    );
    // Should have at least 2 sign changes (oscillation)
    let signChanges = 0;
    for (let i = 2; i < values.length; i++) {
      const diff1 = values[i] - values[i - 1];
      const diff2 = values[i - 1] - values[i - 2];
      if (diff1 * diff2 < 0) signChanges++;
    }
    expect(signChanges).toBeGreaterThanOrEqual(2);
  });

  it("snappy preset settles quickly", () => {
    const fps = 30;
    const v30 = calcSpring(30, fps, SPRING_PRESETS.snappy);
    expect(v30).toBeCloseTo(1, 1);
  });

  it("overshootClamping prevents negative progress", () => {
    const fps = 30;
    for (let f = 0; f < 90; f++) {
      const v = calcSpring(f, fps, { stiffness: 300, damping: 4, mass: 1, overshootClamping: true });
      expect(v).toBeGreaterThanOrEqual(0);
      expect(v).toBeLessThanOrEqual(1);
    }
  });
});

/* ─── Easing functions ─── */

describe("easing presets", () => {
  it("bounceOut at boundaries", () => {
    expect(bounceOut(0)).toBe(0);
    expect(bounceOut(1)).toBe(1);
  });

  it("bounceOut produces values in [0,1]", () => {
    for (let i = 0; i <= 100; i++) {
      const t = i / 100;
      const v = bounceOut(t);
      expect(v).toBeGreaterThanOrEqual(0);
      expect(v).toBeLessThanOrEqual(1);
    }
  });

  it("elasticOut overshoots past 1", () => {
    let max = 0;
    for (let i = 1; i < 100; i++) {
      const t = i / 100;
      const v = elasticOut(t);
      if (v > max) max = v;
    }
    // Typical elastic at amplitude=1, period=0.3
    expect(max).toBeGreaterThan(1.02);
  });

  it("backOut overshoots past 1", () => {
    const peak = backOut(0.5);
    expect(peak).toBeGreaterThan(1);
  });

  it("EASING_PRESETS contains all expected keys", () => {
    expect(EASING_PRESETS.smooth).toBeDefined();
    expect(EASING_PRESETS.bounce).toBeDefined();
    expect(EASING_PRESETS.elastic).toBeDefined();
    expect(EASING_PRESETS.back).toBeDefined();
    expect(EASING_PRESETS.easeIn).toBeDefined();
    expect(EASING_PRESETS.easeOut).toBeDefined();
  });

  it("all presets produce [0,1] output for [0,1] input", () => {
    for (const [name, fn] of Object.entries(EASING_PRESETS)) {
      expect(fn(0)).toBeCloseTo(0, 3);
      expect(fn(1)).toBeCloseTo(1, 3);
      // Don't strict-check middle for overshoot presets (bounce, elastic, back)
    }
  });
});

/* ─── React hooks (pure math test — no component render) ─── */

describe("useSpring hook logic", () => {
  it("exports useSpring as function", () => {
    expect(typeof useSpring).toBe("function");
  });
});
