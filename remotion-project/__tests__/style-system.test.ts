/** Style system preset tests — verify composable style objects
 *  reference shared design tokens, not hardcoded values. */

import { describe, it, expect } from "vitest";
import { colors, glass, codeTheme, hud } from "../src/design-tokens";
import {
  flexRow, flexCol, centered,
  glassPanel, surfaceCard,
  hudOverlay, hudReadout,
  deviceFrame,
  codeBlock,
  gradientText,
  entranceSlide, entranceFade,
  ctaButton,
} from "../src/style-system";

describe("style-system layout presets", () => {
  it("flexRow uses token spacing by default", () => {
    const s = flexRow();
    expect(s.display).toBe("flex");
    expect(s.flexDirection).toBe("row");
    expect(s.gap).toBe(16); // spacing.md
  });

  it("flexRow accepts custom gap", () => {
    const s = flexRow(24);
    expect(s.gap).toBe(24);
  });

  it("flexCol uses column direction", () => {
    expect(flexCol().flexDirection).toBe("column");
  });

  it("centered includes align + justify center", () => {
    const s = centered();
    expect(s.alignItems).toBe("center");
    expect(s.justifyContent).toBe("center");
  });
});

describe("style-system surface presets", () => {
  it("glassPanel references glass tokens", () => {
    const s = glassPanel();
    expect(s.background).toBe(glass.background);
    expect(s.borderRadius).toBe(glass.borderRadius);
    expect(s.boxShadow).toBe(glass.shadow);
  });

  it("glassPanel merges overrides", () => {
    const s = glassPanel({ padding: 8 });
    expect(s.padding).toBe(8);
    expect(s.background).toBe(glass.background); // base preserved
  });

  it("surfaceCard references token colors", () => {
    const s = surfaceCard();
    expect(s.background).toBe(colors.surface);
    expect(s.border).toContain(colors.chromeBorder);
    expect(s.borderRadius).toBe(12); // radius.lg
  });
});

describe("style-system HUD presets", () => {
  it("hudOverlay references hud tokens", () => {
    const s = hudOverlay();
    expect(s.background).toBe(hud.dataReadout.background);
    expect(s.border).toContain(hud.dataReadout.border);
  });

  it("hudReadout uses mono font", () => {
    const s = hudReadout();
    expect(s.fontFamily).toContain("JetBrains Mono");
    expect(s.color).toBe(hud.dataReadout.value);
  });
});

describe("style-system device presets", () => {
  it("deviceFrame defaults to phone", () => {
    const s = deviceFrame();
    expect(s.background).toBe("#1C1C1E"); // device.phone.bezel
    expect(s.overflow).toBe("hidden");
  });

  it("deviceFrame accepts laptop kind", () => {
    const s = deviceFrame("laptop");
    expect(s.background).toBe("#1A1A1A"); // device.laptop.bezel
  });

  it("deviceFrame merges overrides", () => {
    const s = deviceFrame("tablet", { padding: 16 });
    expect(s.padding).toBe(16);
  });
});

describe("style-system code preset", () => {
  it("codeBlock references codeTheme tokens", () => {
    const s = codeBlock();
    expect(s.background).toBe(codeTheme.background);
    expect(s.color).toBe(codeTheme.text);
    expect(s.fontFamily).toContain("JetBrains Mono");
    expect(s.borderRadius).toBe(8); // radius.md
    expect(s.padding).toBe(16); // spacing.md
  });
});

describe("style-system text presets", () => {
  it("gradientText uses primary and highlight by default", () => {
    const s = gradientText();
    expect(s.background).toContain(colors.primary);
    expect(s.background).toContain(colors.highlight);
    expect(s.WebkitBackgroundClip).toBe("text");
    expect(s.WebkitTextFillColor).toBe("transparent");
  });

  it("gradientText accepts custom colors and angle", () => {
    const s = gradientText("#ff0000", "#00ff00", 90);
    expect(s.background).toBe("linear-gradient(90deg, #ff0000, #00ff00)");
  });
});

describe("style-system motion presets", () => {
  it("entranceSlide default is up fade+translate", () => {
    const s = entranceSlide();
    expect(s.opacity).toBe(0);
    expect(s.transform).toContain("translateY");
    expect(s.transition).toContain("opacity");
    expect(s.transition).toContain("transform");
  });

  it("entranceSlide direction right uses translateX", () => {
    const s = entranceSlide(0, "right");
    expect(s.transform).toContain("translateX");
  });

  it("entranceSlide delayFrames sets transitionDelay", () => {
    const s = entranceSlide(15);
    expect(s.transitionDelay).toContain("0.495"); // 15 * 0.033
  });

  it("entranceFade has opacity 0 with smooth easing", () => {
    const s = entranceFade();
    expect(s.opacity).toBe(0);
    expect(s.transition).toContain("opacity");
  });
});

describe("style-system CTA preset", () => {
  it("ctaButton references showcase tokens", () => {
    const s = ctaButton();
    expect(s.color).toBe("#FFFFFF"); // showcase.cta.text
    expect(s.fontWeight).toBe(600);
    expect(s.border).toBe("none");
  });

  it("ctaButton merges overrides", () => {
    const s = ctaButton({ width: 200 });
    expect(s.width).toBe(200);
    expect(s.color).toBe("#FFFFFF"); // base preserved
  });
});
