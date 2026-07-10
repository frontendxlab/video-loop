import React, { useMemo } from "react";
import { useCurrentFrame } from "remotion";
import { colors } from "../design-tokens";

// ---- Seeded PRNG (copy from ParticleBackground to keep self-contained) ----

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

// ---- Types ----

export type ParticleShape = "circle" | "square" | "diamond";

export interface ParticleState {
  x: number;
  y: number;
  vx: number;
  vy: number;
  size: number;
  color: string;
  baseOpacity: number;
  shape: ParticleShape;
  rotation: number;
  birthFrame: number;
  lifetime: number;
}

export interface ParticleSystemProps {
  /** Max concurrent particles (default 100). */
  maxParticles?: number;
  /** Emit rate: particles per 30-frame "second" (default 5). */
  emitRate?: number;
  /** Emitter position, normalised 0-1 (default [0.5, 0.5]). */
  emitter?: readonly [number, number];
  /** Emission spread angle in degrees (default 60). */
  spread?: number;
  /** Speed range [min, max] px/frame (default [0.5, 2]). */
  speed?: readonly [number, number];
  /** Lifetime range [min, max] in frames (default [60, 180]). */
  lifetime?: readonly [number, number];
  /** Size range [min, max] in px (default [2, 6]). */
  size?: readonly [number, number];
  /** Colour palette. Defaults to token accent colors. */
  colors?: readonly string[];
  /** Allowed shapes (default ["circle"]). */
  shapes?: readonly ParticleShape[];
  /** Gravity px/frame² (default 0). */
  gravity?: number;
  /** Wind px/frame (constant X velocity, default 0). */
  wind?: number;
  /** Velocity drag 0-1 per frame (default 0). */
  drag?: number;
  /** Fade-in duration frames (default 10). */
  fadeIn?: number;
  /** Fade-out duration frames (default 20). */
  fadeOut?: number;
  /** Canvas width px (default 1920). */
  width?: number;
  /** Canvas height px (default 1080). */
  height?: number;
  /** Deterministic seed (default "particle-system"). */
  seed?: string;
  /** Master opacity (default 1). */
  masterOpacity?: number;
  /** Frame offset (default 0). */
  frameOffset?: number;
}

// ---- Defaults ----

const DEFAULT_COLORS: readonly string[] = [
  colors.primary,
  colors.secondary,
  colors.accent,
  colors.highlight,
];

// ---- Component ----

export const ParticleSystem: React.FC<ParticleSystemProps> = ({
  maxParticles = 100,
  emitRate = 5,
  emitter = [0.5, 0.5],
  spread = 60,
  speed = [0.5, 2],
  lifetime = [60, 180],
  size = [2, 6],
  particleColors,
  shapes = ["circle"],
  gravity = 0,
  wind = 0,
  drag = 0,
  fadeIn = 10,
  fadeOut = 20,
  width = 1920,
  height = 1080,
  seed = "particle-system",
  masterOpacity = 1,
  frameOffset = 0,
}) => {
  const frame = useCurrentFrame();
  const currentFrame = frame + frameOffset;

  // Deterministic particle emission and simulation
  const particles: ParticleState[] = useMemo(() => {
    const rng = createSeededRng(seed);
    const pColors = particleColors ?? DEFAULT_COLORS;
    const emitX = emitter[0] * width;
    const emitY = emitter[1] * height;
    const spreadRad = (spread * Math.PI) / 180;
    const result: ParticleState[] = [];

    // Determine how many particles have been emitted up to currentFrame
    // emitRate is per 30 frames
    const totalEmitted = Math.min(
      Math.floor((currentFrame / 30) * emitRate),
      maxParticles,
    );

    for (let i = 0; i < totalEmitted; i++) {
      // Use deterministic spacing: frame offset per particle
      const particleFrame = Math.max(
        0,
        currentFrame - Math.floor((i / emitRate) * 30),
      );
      const age = particleFrame;

      // Randomise parameters from seed + index
      const angle = rng() * spreadRad - spreadRad / 2 - Math.PI / 2; // bias upward
      const spd = speed[0] + rng() * (speed[1] - speed[0]);
      const sz = size[0] + rng() * (size[1] - size[0]);
      const life = lifetime[0] + Math.floor(rng() * (lifetime[1] - lifetime[0]));
      const col = pColors[Math.floor(rng() * pColors.length)];
      const shp = shapes[Math.floor(rng() * shapes.length)];
      const baseOp = 0.5 + rng() * 0.5;

      // Physics simulation
      let px = emitX;
      let py = emitY;
      let pvx = Math.cos(angle) * spd + wind;
      let pvy = Math.sin(angle) * spd;

      for (let t = 0; t < age && t < life; t++) {
        pvx *= 1 - drag;
        pvy *= 1 - drag;
        pvy += gravity;
        px += pvx;
        py += pvy;
      }

      // Wrap around edges
      px = ((px % width) + width) % width;
      py = ((py % height) + height) % height;

      const isAlive = age < life;
      if (!isAlive) continue;

      result.push({
        x: px,
        y: py,
        vx: pvx,
        vy: pvy,
        size: sz,
        color: col,
        baseOpacity: baseOp,
        shape: shp,
        rotation: Math.atan2(pvy, pvx),
        birthFrame: i,
        lifetime: life,
      });
    }

    return result;
    // ponytail: O(n * lifetime) simulation — fine for ≤500 particles.
    // spatial hash + per-particle tick when count grows.
    // ponytail: wrap-at-edges only. add bounce/reflect when walls needed.
  }, [
    seed, currentFrame, maxParticles, emitRate, emitter, spread,
    speed, lifetime, size, particleColors, shapes, gravity, wind,
    drag, width, height,
  ]);

  // Compute opacity with fade-in/out
  const getOpacity = (p: ParticleState): number => {
    const age = currentFrame - p.birthFrame;
    let op = p.baseOpacity;
    if (age < fadeIn) op *= age / fadeIn;
    if (p.lifetime - age < fadeOut) op *= (p.lifetime - age) / fadeOut;
    return op;
  };

  return (
    <svg
      width={width}
      height={height}
      style={{
        position: "absolute",
        inset: 0,
        pointerEvents: "none",
        opacity: masterOpacity,
      }}
    >
      {particles.map((p, i) => {
        const opacity = getOpacity(p);
        return (
          <g
            key={`ps-${i}`}
            transform={`translate(${p.x}, ${p.y}) rotate(${(p.rotation * 180) / Math.PI})`}
            opacity={opacity}
          >
            {p.shape === "circle" && (
              <circle cx={0} cy={0} r={p.size} fill={p.color} />
            )}
            {p.shape === "square" && (
              <rect
                x={-p.size / 2}
                y={-p.size / 2}
                width={p.size}
                height={p.size}
                fill={p.color}
              />
            )}
            {p.shape === "diamond" && (
              <polygon
                points={`0,${-p.size} ${p.size},0 0,${p.size} ${-p.size},0`}
                fill={p.color}
              />
            )}
          </g>
        );
      })}
    </svg>
  );
};
