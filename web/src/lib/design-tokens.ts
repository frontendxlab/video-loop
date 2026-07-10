/** Web dashboard design token bridge.
 *
 *  Imports canonical design-tokens.json and exports typed constants
 *  for use in React components + CSS variable mapping.
 *  ponytail: no runtime CSS-in-JS; values used for inline styles and
 *  dynamic theming. Add Tailwind v4 plugin generation when CSS vars need
 *  auto-sync.
 */

import canonical from "../../../config/design-tokens.json";

// ── Re-export raw sections ────────────────────────────────────────────────

export const tokens = canonical;

// ── Colors ────────────────────────────────────────────────────────────────

export const colors = {
  primary: canonical.theme.primaryColor,
  secondary: canonical.theme.accent.secondary,
  background: canonical.theme.background.base,
  backgroundElevated: canonical.theme.background.elevated,
  surface: canonical.theme.background.surface,
  text: canonical.theme.text.primary,
  textMuted: canonical.theme.text.muted,
  textSubtle: canonical.theme.text.subtle,
  accent: canonical.theme.accent.info,
  success: canonical.theme.accent.success,
  warning: canonical.theme.accent.warning,
  error: canonical.theme.accent.error,
  highlight: canonical.theme.accent.highlight,
  chromeBorder: canonical.theme.chrome.border,
  chromePanel: canonical.theme.chrome.panel,
} as const;

// ── Fonts ─────────────────────────────────────────────────────────────────

export const fonts = {
  sans: canonical.fonts.body.stack,
  mono: canonical.fonts.mono.stack,
  heading: canonical.fonts.heading.stack,
} as const;

// ── Spacing ───────────────────────────────────────────────────────────────

export const spacing = canonical.spacing;

// ── Effects ───────────────────────────────────────────────────────────────

export const glass = canonical.glass;
export const hud = canonical.hud;
export const chart = canonical.chart;
export const showcase = canonical.showcase;

// ── Tokens new in v2 ──────────────────────────────────────────────────────

export const radius = canonical.radius;
export const shadow = canonical.shadow;
export const easing = canonical.easing;
export const breakpoints = canonical.breakpoints;

// ── CSS variable mapping (for dynamic style injection) ────────────────────

export type CSSVarMap = Record<string, string>;

/** Generate CSS custom property declarations from canonical tokens.
 *  Use to inject theme into shadow DOM or dynamic containers. */
export function tokensToCSSVariables(): CSSVarMap {
  return {
    "--vf-primary": colors.primary,
    "--vf-secondary": colors.secondary,
    "--vf-background": colors.background,
    "--vf-background-elevated": colors.backgroundElevated,
    "--vf-surface": colors.surface,
    "--vf-text": colors.text,
    "--vf-text-muted": colors.textMuted,
    "--vf-text-subtle": colors.textSubtle,
    "--vf-accent": colors.accent,
    "--vf-success": colors.success,
    "--vf-warning": colors.warning,
    "--vf-error": colors.error,
    "--vf-highlight": colors.highlight,
    "--vf-chrome-border": colors.chromeBorder,
    "--vf-chrome-panel": colors.chromePanel,
    "--vf-font-sans": fonts.sans,
    "--vf-font-mono": fonts.mono,
    "--vf-font-heading": fonts.heading,
    "--vf-radius-sm": `${radius.sm}px`,
    "--vf-radius-md": `${radius.md}px`,
    "--vf-radius-lg": `${radius.lg}px`,
    "--vf-radius-xl": `${radius.xl}px`,
    "--vf-shadow-sm": shadow.sm,
    "--vf-shadow-md": shadow.md,
    "--vf-shadow-lg": shadow.lg,
    "--vf-shadow-xl": shadow.xl,
    "--vf-glass-bg": glass.background,
    "--vf-glass-border": glass.border,
    "--vf-glass-blur": `${glass.backdropBlur}px`,
    "--vf-glass-radius": `${glass.borderRadius}px`,
    "--vf-easing-entrance": easing.entrance,
    "--vf-easing-smooth": easing.smooth,
    "--vf-easing-spring": easing.spring,
  };
}
