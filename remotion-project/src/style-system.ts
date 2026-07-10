/** Style system — composable style presets built from design tokens.
 *
 *  Provides reusable React CSSProperties for consistent look across all scenes.
 *  ponytail: no RSC or CSS-in-JS runtime; plain style objects work with Remotion's
 *  platform-agnostic approach. Add dynamic theme switching when multi-theme lands.
 */

import type { CSSProperties } from "react";
import {
  colors, fonts, spacing, glass, hud, device, codeTheme,
  radius, shadow, easing, showcase,
} from "./design-tokens";

// ── Layout helpers ────────────────────────────────────────────────────────

export function flexRow(gap: number = spacing.md): CSSProperties {
  return { display: "flex", flexDirection: "row", gap };
}

export function flexCol(gap: number = spacing.md): CSSProperties {
  return { display: "flex", flexDirection: "column", gap };
}

export function centered(gap?: number): CSSProperties {
  return { ...flexCol(gap), alignItems: "center", justifyContent: "center" };
}

// ── Surface presets ───────────────────────────────────────────────────────

export function glassPanel(overrides?: CSSProperties): CSSProperties {
  return {
    background: glass.background,
    backdropFilter: `blur(${glass.backdropBlur}px)`,
    WebkitBackdropFilter: `blur(${glass.backdropBlur}px)`,
    border: `1px solid ${glass.border}`,
    borderRadius: glass.borderRadius,
    boxShadow: glass.shadow,
    ...overrides,
  };
}

export function surfaceCard(overrides?: CSSProperties): CSSProperties {
  return {
    background: colors.surface,
    borderRadius: radius.lg,
    border: `1px solid ${colors.chromeBorder}`,
    boxShadow: shadow.md,
    ...overrides,
  };
}

// ── HUD / overlay presets ─────────────────────────────────────────────────

export function hudOverlay(overrides?: CSSProperties): CSSProperties {
  return {
    position: "absolute",
    inset: 0,
    background: hud.dataReadout.background,
    border: `1px solid ${hud.dataReadout.border}`,
    ...overrides,
  };
}

export function hudReadout(overrides?: CSSProperties): CSSProperties {
  return {
    fontFamily: fonts.mono,
    fontSize: 12,
    color: hud.dataReadout.value,
    background: hud.dataReadout.background,
    border: `1px solid ${hud.dataReadout.border}`,
    borderRadius: radius.sm,
    padding: `${spacing.xs}px ${spacing.sm}px`,
    ...overrides,
  };
}

// ── Device frame presets ──────────────────────────────────────────────────

export type DeviceKind = keyof typeof device;

export function deviceFrame(
  kind: DeviceKind = "phone",
  overrides?: CSSProperties,
): CSSProperties {
  const d = device[kind];
  return {
    background: d.bezel,
    borderRadius: "bezelRadius" in d ? (d as typeof device.phone).bezelRadius : radius.xl,
    boxShadow: "shadow" in d ? (d as typeof device.monitor).shadow : shadow.lg,
    overflow: "hidden",
    ...overrides,
  };
}

// ── Code display preset ───────────────────────────────────────────────────

export function codeBlock(overrides?: CSSProperties): CSSProperties {
  return {
    background: codeTheme.background,
    color: codeTheme.text,
    fontFamily: fonts.mono,
    borderRadius: radius.md,
    padding: spacing.md,
    fontSize: 14,
    lineHeight: 1.6,
    border: `1px solid ${colors.chromeBorder}`,
    ...overrides,
  };
}

// ── Text effect presets ───────────────────────────────────────────────────

export function gradientText(
  from: string = colors.primary,
  to: string = colors.highlight,
  angle: number = 135,
): CSSProperties {
  return {
    background: `linear-gradient(${angle}deg, ${from}, ${to})`,
    WebkitBackgroundClip: "text",
    WebkitTextFillColor: "transparent",
    backgroundClip: "text",
  };
}

// ── Motion presets ────────────────────────────────────────────────────────

export function entranceSlide(
  delayFrames: number = 0,
  direction: "up" | "down" | "left" | "right" = "up",
): CSSProperties {
  const offset = 20;
  const translateMap = {
    up: `translateY(${offset}px)`,
    down: `translateY(-${offset}px)`,
    left: `translateX(${offset}px)`,
    right: `translateX(-${offset}px)`,
  };
  return {
    opacity: 0,
    transform: translateMap[direction],
    transition: `opacity 0.4s ${easing.entrance}, transform 0.5s ${easing.entrance}`,
    transitionDelay: `${delayFrames * 0.033}s`,
  };
}

export function entranceFade(delayFrames: number = 0): CSSProperties {
  return {
    opacity: 0,
    transition: `opacity 0.3s ${easing.smooth}`,
    transitionDelay: `${delayFrames * 0.033}s`,
  };
}

// ── CTA / button presets ──────────────────────────────────────────────────

export function ctaButton(overrides?: CSSProperties): CSSProperties {
  return {
    background: showcase.cta.background,
    color: showcase.cta.text,
    borderRadius: showcase.cta.borderRadius,
    boxShadow: showcase.cta.shadow,
    border: "none",
    cursor: "pointer",
    fontFamily: fonts.sans,
    fontWeight: 600,
    padding: `${spacing.sm}px ${spacing.lg}px`,
    ...overrides,
  };
}
