import { describe, it, expect, vi, beforeEach } from "vitest";
import React from "react";
import { render } from "@testing-library/react";
import { WordTiming } from "../../src/captions/wordTiming";

// ─── Pure function tests (no Remotion mock needed) ───────────────────────────

import {
  computeWordAnimationStates,
  frameToMs,
} from "../../src/components/WordSyncedAnimation";

const mockWords: WordTiming[] = [
  { text: "Hello", startMs: 0, endMs: 200 },
  { text: "world", startMs: 200, endMs: 400 },
  { text: "this", startMs: 400, endMs: 600 },
  { text: "is", startMs: 600, endMs: 800 },
  { text: "a", startMs: 800, endMs: 1000 },
  { text: "test", startMs: 1000, endMs: 1200 },
];

describe("frameToMs", () => {
  it("converts frame to ms correctly", () => {
    expect(frameToMs(0, 30)).toBe(0);
    expect(frameToMs(30, 30)).toBe(1000);
    expect(frameToMs(15, 30)).toBe(500);
    expect(frameToMs(60, 60)).toBe(1000);
  });
});

describe("computeWordAnimationStates", () => {
  it("returns empty output for empty words", () => {
    const result = computeWordAnimationStates([], 0);
    expect(result.activeIndex).toBe(-1);
    expect(result.wordStates).toHaveLength(0);
    expect(result.activeWord).toBeNull();
    expect(result.globalProgress).toBe(1);
  });

  it("returns idle for all words before first word start", () => {
    const result = computeWordAnimationStates(mockWords, -150);
    expect(result.activeIndex).toBe(-1);
    expect(result.activeWord).toBeNull();
    result.wordStates.forEach((w) => {
      expect(w.phase).toBe("idle");
      expect(w.opacity).toBe(0);
    });
  });

  it("returns entering phase for word before its start (within enter window)", () => {
    // word 0 starts at 0ms, enterDurationMs=100, so enter window is [-100, 0)
    const result = computeWordAnimationStates(mockWords, -50, {
      enterDurationMs: 100,
    });
    expect(result.wordStates[0].phase).toBe("entering");
    expect(result.wordStates[0].progress).toBeCloseTo(0.5, 1);
    expect(result.wordStates[0].opacity).toBeGreaterThan(0);
    expect(result.wordStates[0].opacity).toBeLessThan(1);
  });

  it("returns active for current word", () => {
    const result = computeWordAnimationStates(mockWords, 100);
    expect(result.activeIndex).toBe(0);
    expect(result.activeWord?.text).toBe("Hello");
    expect(result.wordStates[0].phase).toBe("active");
    expect(result.wordStates[0].opacity).toBe(1);
  });

  it("returns correct active word for middle of sequence", () => {
    const result = computeWordAnimationStates(mockWords, 500);
    expect(result.activeIndex).toBe(2);
    expect(result.activeWord?.text).toBe("this");
  });

  it("returns correct active word for last word", () => {
    const result = computeWordAnimationStates(mockWords, 1100);
    expect(result.activeIndex).toBe(5);
    expect(result.activeWord?.text).toBe("test");
  });

  it("dims past words", () => {
    const result = computeWordAnimationStates(mockWords, 500);
    // word 0 and 1 are past
    expect(result.wordStates[0].opacity).toBe(0.4);
    expect(result.wordStates[1].opacity).toBe(0.4);
    // word 2 is active
    expect(result.wordStates[2].opacity).toBe(1);
    // word 3-5 are future
    expect(result.wordStates[3].opacity).toBe(0);
    expect(result.wordStates[4].opacity).toBe(0);
    expect(result.wordStates[5].opacity).toBe(0);
  });

  it("computes global progress", () => {
    const atStart = computeWordAnimationStates(mockWords, 0);
    expect(atStart.globalProgress).toBe(0);

    const atEnd = computeWordAnimationStates(mockWords, 1200);
    expect(atEnd.globalProgress).toBe(1);

    const atMid = computeWordAnimationStates(mockWords, 600);
    expect(atMid.globalProgress).toBeCloseTo(0.5, 1);
  });

  it("clamps global progress past end", () => {
    const result = computeWordAnimationStates(mockWords, 9999);
    expect(result.globalProgress).toBe(1);
    // all words past → dimmed
    result.wordStates.forEach((w) => {
      expect(w.phase).toBe("idle");
      expect(w.opacity).toBe(0.4);
    });
  });
});

describe("emphasis", () => {
  const emphasisSet = new Set([0, 3]);

  it("pulses emphasized active word", () => {
    const result = computeWordAnimationStates(mockWords, 100, {
      emphasisWords: emphasisSet,
    });
    expect(result.wordStates[0].emphasis).toBeGreaterThan(0);
    expect(result.wordStates[0].emphasisScale).toBeGreaterThan(1);
  });

  it("does not pulse non-emphasized active word", () => {
    const result = computeWordAnimationStates(mockWords, 100, {
      emphasisWords: emphasisSet,
    });
    // word 1 is not in emphasis set
    const { wordStates } = computeWordAnimationStates(mockWords, 300, {
      emphasisWords: emphasisSet,
    });
    expect(wordStates[1].emphasis).toBe(0);
    expect(wordStates[1].emphasisScale).toBe(1);
  });

  it("does not pulse emphasized past word", () => {
    const result = computeWordAnimationStates(mockWords, 500, {
      emphasisWords: emphasisSet,
    });
    // word 0 is past but emphasized — no pulse
    expect(result.wordStates[0].emphasis).toBe(0);
  });

  it("emphasis oscillates between 0 and 1", () => {
    const values = new Set<number>();
    for (let ms = 0; ms < 2000; ms += 16) {
      const result = computeWordAnimationStates(mockWords, ms, {
        emphasisWords: new Set([0]),
      });
      // collect word 0 emphasis when it's active (0-200ms)
      if (result.wordStates[0]?.phase === "active") {
        values.add(Math.round(result.wordStates[0].emphasis * 10) / 10);
      }
    }
    // Should have multiple distinct emphasis values (it's oscillating)
    expect(values.size).toBeGreaterThan(1);
  });
});

describe("pause detection", () => {
  it("detects zero pause for consecutive words", () => {
    const result = computeWordAnimationStates(mockWords, 300);
    // word 1 starts at 200ms, word 0 ends at 200ms → 0 gap
    expect(result.wordStates[1].pauseBeforeMs).toBe(0);
  });

  it("detects positive pause when gap exists", () => {
    const gappedWords: WordTiming[] = [
      { text: "first", startMs: 0, endMs: 100 },
      { text: "paused", startMs: 300, endMs: 400 },
    ];
    const result = computeWordAnimationStates(gappedWords, 350);
    expect(result.wordStates[1].pauseBeforeMs).toBe(200);
  });

  it("returns 0 pause for first word", () => {
    const result = computeWordAnimationStates(mockWords, 100);
    expect(result.wordStates[0].pauseBeforeMs).toBe(0);
  });
});

describe("entering animation", () => {
  it("slides up during enter phase", () => {
    const result = computeWordAnimationStates(mockWords, -50, {
      enterDurationMs: 100,
    });
    const transform = result.wordStates[0].transform;
    expect(transform).toContain("translateY");
    // at 50% progress: should be around 10px
    expect(transform).toMatch(/translateY\(1\d?\.?\d*px\)/);
  });

  it("has translateY(0) in active phase", () => {
    const result = computeWordAnimationStates(mockWords, 100);
    expect(result.wordStates[0].transform).toBe("translateY(0)");
  });
});

describe("exit phase", () => {
  it("does not exit when exitDurationMs=0", () => {
    const result = computeWordAnimationStates(mockWords, 250);
    // word 0 ended at 200ms, no exit window
    expect(result.wordStates[0].phase).toBe("idle");
  });

  it("enters exiting phase after word end", () => {
    const result = computeWordAnimationStates(mockWords, 250, {
      exitDurationMs: 100,
    });
    // word 0 ends at 200ms, exit window [200, 300)
    expect(result.wordStates[0].phase).toBe("exiting");
    expect(result.wordStates[0].progress).toBeCloseTo(0.5, 1);
    expect(result.wordStates[0].opacity).toBeGreaterThan(0.4);
    expect(result.wordStates[0].opacity).toBeLessThan(1);
  });
});

// ─── React component integration tests ───────────────────────────────────────

const mockState: { frame: number } = { frame: 0 };

vi.mock("remotion", () => ({
  useCurrentFrame: () => mockState.frame,
  useVideoConfig: () => ({ fps: 30, width: 1920, height: 1080, durationInFrames: 300 }),
}));

describe("WordSyncedAnimation component", () => {
  beforeEach(() => {
    mockState.frame = 0;
  });

  it("renders children with animation state", async () => {
    const { WordSyncedAnimation } = await import(
      "../../src/components/WordSyncedAnimation"
    );
    let captured: any = null;
    render(
      <WordSyncedAnimation words={mockWords}>
        {(state) => {
          captured = state;
          return <div data-testid="out" />;
        }}
      </WordSyncedAnimation>,
    );
    expect(captured).not.toBeNull();
    expect(captured.activeIndex).toBe(0);
    expect(captured.wordStates).toHaveLength(6);
  });

  it("updates active word when frame changes", async () => {
    const { WordSyncedAnimation } = await import(
      "../../src/components/WordSyncedAnimation"
    );
    mockState.frame = 15; // 15/30fps = 500ms → word index 2
    let captured: any = null;
    render(
      <WordSyncedAnimation words={mockWords}>
        {(state) => {
          captured = state;
          return <div data-testid="out" />;
        }}
      </WordSyncedAnimation>,
    );
    expect(captured.activeWord?.text).toBe("this");
  });

  it("accepts explicit frame and fps overrides", async () => {
    const { WordSyncedAnimation } = await import(
      "../../src/components/WordSyncedAnimation"
    );
    let captured: any = null;
    render(
      <WordSyncedAnimation words={mockWords} frame={30} fps={30}>
        {(state) => {
          captured = state;
          return <div data-testid="out" />;
        }}
      </WordSyncedAnimation>,
    );
    // 30f at 30fps = 1000ms → word index 5 (test: 1000-1200ms)
    expect(captured.activeWord?.text).toBe("test");
  });

  it("handles empty words", async () => {
    const { WordSyncedAnimation } = await import(
      "../../src/components/WordSyncedAnimation"
    );
    let captured: any = null;
    render(
      <WordSyncedAnimation words={[]}>
        {(state) => {
          captured = state;
          return <div data-testid="out" />;
        }}
      </WordSyncedAnimation>,
    );
    expect(captured.wordStates).toHaveLength(0);
    expect(captured.activeIndex).toBe(-1);
  });

  it("passes emphasisWords to computation", async () => {
    const { WordSyncedAnimation } = await import(
      "../../src/components/WordSyncedAnimation"
    );
    mockState.frame = 3; // 100ms → word 0 active
    let captured: any = null;
    render(
      <WordSyncedAnimation words={mockWords} emphasisWords={new Set([0])}>
        {(state) => {
          captured = state;
          return <div data-testid="out" />;
        }}
      </WordSyncedAnimation>,
    );
    expect(captured.wordStates[0].emphasis).toBeGreaterThan(0);
  });
});
