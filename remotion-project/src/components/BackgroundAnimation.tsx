import React, { useMemo } from "react";
import { useCurrentFrame, interpolate } from "remotion";
import { colors } from "../design-tokens";

// ---- Types ----

export type GradientDirection = "horizontal" | "vertical" | "diagonal" | "radial";

export interface BackgroundAnimationProps {
  /** Gradient color stops (default: token primary → secondary → accent). */
  colors?: readonly string[];
  /** Gradient direction (default "diagonal"). */
  direction?: GradientDirection;
  /** Animation speed multiplier (default 1). */
  speed?: number;
  /** Noise texture overlay opacity (0 = off, default 0.04). */
  noiseOpacity?: number;
  /** Whether to show animated mesh circles (default true). */
  showMesh?: boolean;
  /** Number of mesh circles (default 5). */
  meshCount?: number;
  /** Mesh animation speed multiplier (default 0.3). */
  meshSpeed?: number;
  /** Canvas width px (default 1920). */
  width?: number;
  /** Canvas height px (default 1080). */
  height?: number;
  /** Master opacity (default 1). */
  masterOpacity?: number;
  /** Frame offset (default 0). */
  frameOffset?: number;
}

// ---- Default colors ----

const DEFAULT_GRADIENT_COLORS: readonly string[] = [
  colors.background || "#0A0A1A",
  colors.primary,
  colors.secondary,
];

// ---- Seeded RNG for mesh ----

function hashString(s: string): number {
  let h = 0;
  for (let i = 0; i < s.length; i++) {
    h = ((h << 5) - h) + s.charCodeAt(i);
    h |= 0;
  }
  return h;
}

function createSeededRng(seed: string): () => number {
  let s = hashString(seed) | 0;
  return () => {
    s = (s + 0x6d2b79f5) | 0;
    let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// ---- Mesh circle ----

interface MeshCircle {
  cx: number;
  cy: number;
  r: number;
  color: string;
  speedX: number;
  speedY: number;
  opacity: number;
}

// ---- Component ----

export const BackgroundAnimation: React.FC<BackgroundAnimationProps> = ({
  colors: gradientColors,
  direction = "diagonal",
  speed = 1,
  noiseOpacity = 0.04,
  showMesh = true,
  meshCount = 5,
  meshSpeed = 0.3,
  width = 1920,
  height = 1080,
  masterOpacity = 1,
  frameOffset = 0,
}) => {
  const frame = useCurrentFrame();
  const currentFrame = frame + frameOffset;

  // Gradient angle from direction
  const gradientAngle = useMemo(() => {
    switch (direction) {
      case "horizontal": return 0;
      case "vertical": return 90;
      case "diagonal": return 135;
      case "radial": return 0; // handled specially
    }
  }, [direction]);

  // Animated gradient stops — shift positions over time
  const stopPositions = useMemo(() => {
    const shift = (currentFrame * 0.002 * speed) % 1;
    return [
      `${((0 + shift) * 100) % 100}%`,
      `${((50 + shift) * 100) % 100}%`,
      `${((100 + shift) * 100) % 100}%`,
    ];
  }, [currentFrame, speed]);

  const finalColors = gradientColors ?? DEFAULT_GRADIENT_COLORS;

  // Mesh circles — deterministic, gently floating
  const meshCircles: MeshCircle[] = useMemo(() => {
    if (!showMesh) return [];
    const rng = createSeededRng("bg-mesh");
    return Array.from({ length: meshCount }, () => ({
      cx: rng() * width,
      cy: rng() * height,
      r: 100 + rng() * 300,
      color: finalColors[Math.floor(rng() * finalColors.length)],
      speedX: (rng() - 0.5) * 0.3 * meshSpeed,
      speedY: (rng() - 0.5) * 0.3 * meshSpeed,
      opacity: 0.06 + rng() * 0.1,
    }));
  }, [showMesh, meshCount, finalColors, width, height, meshSpeed]);

  // Animated mesh positions
  const animatedMesh = useMemo(() => {
    return meshCircles.map((m) => ({
      ...m,
      cx: ((m.cx + m.speedX * currentFrame) % width + width) % width,
      cy: ((m.cy + m.speedY * currentFrame) % height + height) % height,
    }));
  }, [meshCircles, currentFrame, width, height]);

  // Noise SVG — purely cosmetic grain
  const noiseId = useMemo(() => `bg-noise-${Math.random().toString(36).slice(2, 8)}`, []);

  const gradientId = useMemo(() => `bg-grad-${Math.random().toString(36).slice(2, 8)}`, []);

  return (
    <svg
      width={width}
      height={height}
      style={{
        position: "absolute",
        inset: 0,
        opacity: masterOpacity,
        pointerEvents: "none",
      }}
    >
      <defs>
        <linearGradient
          id={gradientId}
          gradientTransform={`rotate(${gradientAngle})`}
        >
          {finalColors.map((c, i) => (
            <stop
              key={`stop-${i}`}
              offset={stopPositions[i] || `${(i / (finalColors.length - 1)) * 100}%`}
              stopColor={c}
              stopOpacity={1}
            />
          ))}
        </linearGradient>

        {noiseOpacity > 0 && (
          <filter id={noiseId}>
            <feTurbulence
              type="fractalNoise"
              baseFrequency={0.65}
              numOctaves={3}
              stitchTiles="stitch"
            />
            <feColorMatrix type="saturate" values="0" />
            <feComponentTransfer>
              <feFuncA type="linear" slope={noiseOpacity} />
            </feComponentTransfer>
          </filter>
        )}
      </defs>

      {/* Base gradient fill */}
      {direction === "radial" ? (
        <radialGradient id={`${gradientId}-radial`} cx="50%" cy="50%" r="70%">
          {finalColors.map((c, i) => (
            <stop
              key={`rstop-${i}`}
              offset={stopPositions[i] || `${(i / (finalColors.length - 1)) * 100}%`}
              stopColor={c}
            />
          ))}
        </radialGradient>
      ) : null}

      <rect
        width={width}
        height={height}
        fill={direction === "radial" ? `url(#${gradientId}-radial)` : `url(#${gradientId})`}
      />

      {/* Mesh overlay — blurred color circles */}
      {animatedMesh.map((m, i) => (
        <circle
          key={`mesh-${i}`}
          cx={m.cx}
          cy={m.cy}
          r={m.r}
          fill={m.color}
          opacity={m.opacity}
          filter="blur(40px)"
          style={{ filter: "blur(40px)" }}
        />
      ))}

      {/* Noise texture overlay */}
      {noiseOpacity > 0 && (
        <rect
          width={width}
          height={height}
          fill={`url(#${noiseId})`}
          style={{ filter: `url(#${noiseId})` }}
          opacity={noiseOpacity}
        />
      )}
    </svg>
  );
};
