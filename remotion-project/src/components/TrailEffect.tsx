import React, { useMemo } from "react";
import { useCurrentFrame } from "remotion";

// ---- Types ----

export interface TrailEffectProps {
  /** Child elements to trail. */
  children: React.ReactNode;
  /** Number of ghost trail copies (default 8). */
  trailCount?: number;
  /** Frame delay between each ghost (default 2). */
  delay?: number;
  /** Opacity multiplier per step (0-1, default 0.7). 0.7 → first ghost 0.7^n. */
  opacityDecay?: number;
  /** Scale multiplier per step (0-1, default 0.95). */
  scaleDecay?: number;
  /** Max offset drift px per step (default 3). */
  jitter?: number;
  /** Color shift per step as hex tint or "none" (default "none"). */
  colorTint?: string;
  /** Show the leading (real) child (default true). */
  showLead?: boolean;
}

// ---- Trail ghost helper ----

interface GhostLayer {
  index: number;
  offset: number;
  opacity: number;
  scale: number;
  dx: number;
  dy: number;
}

// ---- Component ----

export const TrailEffect: React.FC<TrailEffectProps> = ({
  children,
  trailCount = 8,
  delay = 2,
  opacityDecay = 0.7,
  scaleDecay = 0.95,
  jitter = 3,
  colorTint,
  showLead = true,
}) => {
  const frame = useCurrentFrame();

  // Compute ghost layer properties
  const ghosts: GhostLayer[] = useMemo(() => {
    const layers: GhostLayer[] = [];

    // Use deterministic pseudo-offsets based on index so ghosts don't overlap identically
    for (let i = 1; i <= trailCount; i++) {
      const n = i / trailCount;
      layers.push({
        index: i,
        offset: i * delay,
        opacity: Math.max(0, Math.pow(opacityDecay, i)),
        scale: Math.max(0.05, Math.pow(scaleDecay, i)),
        dx: (Math.sin(n * 12.7) * jitter * i) / trailCount,
        dy: (Math.cos(n * 9.3) * jitter * i) / trailCount,
      });
    }
    return layers;
  }, [trailCount, delay, opacityDecay, scaleDecay, jitter]);

  return (
    <div style={{ position: "relative", display: "inline-block" }}>
      {/* Render ghosts from oldest (bottom) to newest (below lead) */}
      {frame >= 0 &&
        ghosts
          .filter((g) => frame >= g.offset)
          .map((g) => (
            <div
              key={`trail-${g.index}`}
              style={{
                position: "absolute",
                inset: 0,
                opacity: g.opacity,
                transform: `translate(${g.dx}px, ${g.dy}px) scale(${g.scale})`,
                // ponytail: filter hue-rotate when non-hex color tint needed
                filter: colorTint ? `drop-shadow(0 0 0 ${colorTint})` : undefined,
                pointerEvents: "none",
              }}
            >
              {children}
            </div>
          ))}
      {/* Lead (real) element on top */}
      {showLead && (
        <div style={{ position: "relative", zIndex: 1 }}>{children}</div>
      )}
    </div>
  );
};
