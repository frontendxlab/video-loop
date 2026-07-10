import React, { useMemo } from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { WordTiming } from "../captions/wordTiming";

// ─── Types ───────────────────────────────────────────────────────────────────

export type AnimationPhase = "idle" | "entering" | "active" | "exiting";

export interface WordAnimationState {
  wordIndex: number;
  text: string;
  phase: AnimationPhase;
  /** 0-1 progress within current phase */
  progress: number;
  /** 0-1 emphasis pulse intensity */
  emphasis: number;
  /** Scale multiplier from emphasis (1.0 = no emphasis) */
  emphasisScale: number;
  /** Gap in ms before this word */
  pauseBeforeMs: number;
  /** Effective opacity for rendering */
  opacity: number;
  /** CSS transform string */
  transform: string;
}

export interface SyncedAnimationOutput {
  /** Index of active word (-1 if none) */
  activeIndex: number;
  /** Per-word animation states */
  wordStates: WordAnimationState[];
  /** Active word state (null if none) */
  activeWord: WordAnimationState | null;
  /** Global playback progress 0-1 */
  globalProgress: number;
}

export interface WordSyncedAnimationProps {
  words: WordTiming[];
  /** Word indices to emphasize with pulse */
  emphasisWords?: Set<number>;
  /** Entrance duration in milliseconds (default 100) */
  enterDurationMs?: number;
  /** Exit fade duration in milliseconds (default 0) */
  exitDurationMs?: number;
  /** Explicit frame override (for testing) */
  frame?: number;
  /** Explicit fps override (for testing) */
  fps?: number;
  children: (state: SyncedAnimationOutput) => React.ReactNode;
}

// ─── Pure helpers ────────────────────────────────────────────────────────────

function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * Math.max(0, Math.min(1, t));
}

function clamp(v: number, lo: number, hi: number): number {
  return v < lo ? lo : v > hi ? hi : v;
}

/**
 * Frame to milliseconds.
 * Exported for testing.
 */
export function frameToMs(frame: number, fps: number): number {
  return (frame / fps) * 1000;
}

/**
 * Compute animation state for every word at a given moment.
 * Pure function — no Remotion dependency, fully testable.
 */
export function computeWordAnimationStates(
  words: WordTiming[],
  currentMs: number,
  opts?: {
    enterDurationMs?: number;
    exitDurationMs?: number;
    emphasisWords?: Set<number>;
  },
): SyncedAnimationOutput {
  const enterMs = opts?.enterDurationMs ?? 100;
  const exitMs = opts?.exitDurationMs ?? 0;
  const emphasisWords = opts?.emphasisWords ?? new Set();

  if (words.length === 0) {
    return { activeIndex: -1, wordStates: [], activeWord: null, globalProgress: 1 };
  }

  const totalMs = words[words.length - 1].endMs;
  const globalProgress = totalMs > 0 ? clamp(currentMs / totalMs, 0, 1) : 1;

  // Determine active word index (last word whose startMs we've reached)
  let activeIndex = -1;
  for (let i = words.length - 1; i >= 0; i--) {
    if (currentMs >= words[i].startMs) {
      activeIndex = i;
      break;
    }
  }

  const wordStates: WordAnimationState[] = words.map((word, i) => {
    const enterStart = word.startMs - enterMs;
    const exitEnd = word.endMs + exitMs;

    let phase: AnimationPhase;
    let progress: number;

    if (currentMs < enterStart) {
      phase = "idle";
      progress = 0;
    } else if (currentMs < word.startMs) {
      phase = "entering";
      progress = (currentMs - enterStart) / enterMs;
    } else if (currentMs <= word.endMs) {
      phase = "active";
      progress = word.endMs > word.startMs
        ? (currentMs - word.startMs) / (word.endMs - word.startMs)
        : 1;
    } else if (exitMs > 0 && currentMs < exitEnd) {
      phase = "exiting";
      progress = (currentMs - word.endMs) / exitMs;
    } else {
      phase = currentMs >= exitEnd ? "idle" : "idle";
      progress = 1;
    }

    // Emphasis pulse: sine oscillation for marked words during active/entering
    const canEmphasize = phase === "active" || phase === "entering";
    const isEmphasized = emphasisWords.has(i) && canEmphasize;
    const emphasis = isEmphasized
      ? 0.5 + 0.5 * Math.sin((currentMs / 200) * Math.PI * 2)
      : 0;
    const emphasisScale = 1 + emphasis * 0.06;

    // Opacity
    let opacity = 0;
    if (phase === "idle" && currentMs > word.endMs + exitMs) {
      opacity = 0.4; // past word, dimmed
    } else if (phase === "idle") {
      opacity = 0; // future word
    } else if (phase === "entering") {
      opacity = lerp(0, 1, progress);
    } else if (phase === "active") {
      opacity = 1;
    } else if (phase === "exiting") {
      opacity = lerp(1, 0.4, progress);
    }

    // Transform: slide up during entrance
    let transform = "translateY(0)";
    if (phase === "entering") {
      const slide = lerp(20, 0, progress);
      transform = `translateY(${slide}px)`;
    }

    // Pause detection: gap from previous word end to this word start
    const pauseBeforeMs =
      i > 0 ? Math.max(0, word.startMs - words[i - 1].endMs) : 0;

    return {
      wordIndex: i,
      text: word.text,
      phase,
      progress,
      emphasis,
      emphasisScale,
      pauseBeforeMs,
      opacity,
      transform,
    };
  });

  const activeWord = activeIndex >= 0 ? wordStates[activeIndex] : null;

  return { activeIndex, wordStates, activeWord, globalProgress };
}

// ─── React component ─────────────────────────────────────────────────────────

/**
 * Frame-accurate animation controller synced to word timing.
 * Provides per-word phase/progress/opacity/transform for rendering.
 *
 * Usage:
 *   <WordSyncedAnimation words={wordTimestamps} emphasisWords={new Set([2,5])}>
 *     {({ wordStates, activeWord }) => (
 *       <div>
 *         {wordStates.map(w => (
 *           <span key={w.wordIndex} style={{ opacity: w.opacity, transform: w.transform }}>
 *             {w.text}
 *           </span>
 *         ))}
 *       </div>
 *     )}
 *   </WordSyncedAnimation>
 */
export const WordSyncedAnimation: React.FC<WordSyncedAnimationProps> = ({
  words,
  emphasisWords,
  enterDurationMs = 100,
  exitDurationMs = 0,
  frame: explicitFrame,
  fps: explicitFps,
  children,
}) => {
  const hookFrame = useCurrentFrame();
  const { fps: configFps } = useVideoConfig();

  const frame = explicitFrame ?? hookFrame;
  const fps = explicitFps ?? configFps;
  const currentMs = frameToMs(frame, fps);

  const state = useMemo(
    () =>
      computeWordAnimationStates(words, currentMs, {
        enterDurationMs,
        exitDurationMs,
        emphasisWords,
      }),
    [words, currentMs, enterDurationMs, exitDurationMs, emphasisWords],
  );

  return <>{children(state)}</>;
};
