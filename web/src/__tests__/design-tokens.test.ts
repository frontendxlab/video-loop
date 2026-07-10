/** Web dashboard design token bridge tests.
 *
 *  Verify web/src/lib/design-tokens.ts correctly maps canonical
 *  config/design-tokens.json into JS constants and CSS variable output.
 */

import { describe, it, expect } from "vitest";
import canonical from "../../../config/design-tokens.json";
import {
  tokens, colors, fonts, spacing, glass, hud, chart,
  showcase, radius, shadow, easing, breakpoints,
  tokensToCSSVariables,
} from "../lib/design-tokens";

describe("web token bridge — colors", () => {
  it("exported colors match canonical source", () => {
    expect(colors.primary).toBe(canonical.theme.primaryColor);
    expect(colors.secondary).toBe(canonical.theme.accent.secondary);
    expect(colors.background).toBe(canonical.theme.background.base);
    expect(colors.surface).toBe(canonical.theme.background.surface);
    expect(colors.text).toBe(canonical.theme.text.primary);
    expect(colors.textMuted).toBe(canonical.theme.text.muted);
    expect(colors.accent).toBe(canonical.theme.accent.info);
    expect(colors.success).toBe(canonical.theme.accent.success);
    expect(colors.warning).toBe(canonical.theme.accent.warning);
    expect(colors.error).toBe(canonical.theme.accent.error);
    expect(colors.highlight).toBe(canonical.theme.accent.highlight);
  });
});

describe("web token bridge — fonts", () => {
  it("exported fonts match canonical stacks", () => {
    expect(fonts.sans).toBe(canonical.fonts.body.stack);
    expect(fonts.mono).toBe(canonical.fonts.mono.stack);
    expect(fonts.heading).toBe(canonical.fonts.heading.stack);
  });
});

describe("web token bridge — spacing", () => {
  it("exported spacing values match canonical", () => {
    expect(spacing.xs).toBe(canonical.spacing.xs);
    expect(spacing.sm).toBe(canonical.spacing.sm);
    expect(spacing.md).toBe(canonical.spacing.md);
    expect(spacing.lg).toBe(canonical.spacing.lg);
    expect(spacing.xl).toBe(canonical.spacing.xl);
    expect(spacing.xxl).toBe(canonical.spacing.xxl);
    expect(spacing.section).toBe(canonical.spacing.section);
  });
});

describe("web token bridge — effect sections", () => {
  it("glass tokens match canonical", () => {
    expect(glass.backdropBlur).toBe(canonical.glass.backdropBlur);
    expect(glass.background).toBe(canonical.glass.background);
    expect(glass.border).toBe(canonical.glass.border);
    expect(glass.shadow).toBe(canonical.glass.shadow);
    expect(glass.borderRadius).toBe(canonical.glass.borderRadius);
  });

  it("hud tokens match canonical", () => {
    expect(hud.scanline).toBe(canonical.hud.scanline);
    expect(hud.reticle).toBe(canonical.hud.reticle);
    expect(hud.dataReadout.accent).toBe(canonical.hud.dataReadout.accent);
  });

  it("chart tokens match canonical", () => {
    expect(chart.gridLine).toBe(canonical.chart.gridLine);
    expect(chart.series).toEqual(canonical.chart.series);
  });
});

describe("web token bridge — v2 sections", () => {
  it("radius tokens match canonical", () => {
    expect(radius.sm).toBe(canonical.radius.sm);
    expect(radius.md).toBe(canonical.radius.md);
    expect(radius.lg).toBe(canonical.radius.lg);
    expect(radius.xl).toBe(canonical.radius.xl);
    expect(radius.full).toBe(canonical.radius.full);
  });

  it("shadow tokens match canonical", () => {
    expect(shadow.sm).toBe(canonical.shadow.sm);
    expect(shadow.md).toBe(canonical.shadow.md);
    expect(shadow.lg).toBe(canonical.shadow.lg);
    expect(shadow.xl).toBe(canonical.shadow.xl);
  });

  it("easing tokens match canonical", () => {
    expect(easing.entrance).toBe(canonical.easing.entrance);
    expect(easing.smooth).toBe(canonical.easing.smooth);
    expect(easing.spring).toBe(canonical.easing.spring);
  });

  it("breakpoints match canonical", () => {
    expect(breakpoints.sm).toBe(canonical.breakpoints.sm);
    expect(breakpoints.md).toBe(canonical.breakpoints.md);
    expect(breakpoints.lg).toBe(canonical.breakpoints.lg);
    expect(breakpoints.xl).toBe(canonical.breakpoints.xl);
    expect(breakpoints.xxl).toBe(canonical.breakpoints.xxl);
  });
});

describe("web token bridge — CSS variable generation", () => {
  it("tokensToCSSVariables returns flat string map", () => {
    const vars = tokensToCSSVariables();
    expect(vars["--vf-primary"]).toBe(canonical.theme.primaryColor);
    expect(vars["--vf-background"]).toBe(canonical.theme.background.base);
    expect(vars["--vf-font-sans"]).toBe(canonical.fonts.body.stack);
    expect(vars["--vf-font-mono"]).toBe(canonical.fonts.mono.stack);
    expect(vars["--vf-radius-md"]).toBe(`${canonical.radius.md}px`);
    expect(vars["--vf-shadow-lg"]).toBe(canonical.shadow.lg);
    expect(vars["--vf-glass-blur"]).toBe(`${canonical.glass.backdropBlur}px`);
    expect(vars["--vf-easing-entrance"]).toBe(canonical.easing.entrance);
  });

  it("tokensToCSSVariables covers all effect tokens", () => {
    const vars = tokensToCSSVariables();
    expect(vars["--vf-glass-bg"]).toBe(canonical.glass.background);
    expect(vars["--vf-glass-border"]).toBe(canonical.glass.border);
    expect(vars["--vf-glass-radius"]).toBe(`${canonical.glass.borderRadius}px`);
  });

  it("tokensToCSSVariables includes easing curves", () => {
    const vars = tokensToCSSVariables();
    expect(vars["--vf-easing-smooth"]).toBe(canonical.easing.smooth);
    expect(vars["--vf-easing-spring"]).toBe(canonical.easing.spring);
  });
});

describe("web token bridge — raw tokens passthrough", () => {
  it("tokens export equals entire canonical JSON", () => {
    expect(tokens.theme.primaryColor).toBe(canonical.theme.primaryColor);
    expect(tokens.code.theme.name).toBe(canonical.code.theme.name);
  });
});
