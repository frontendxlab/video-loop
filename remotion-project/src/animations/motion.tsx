/**
 * Motion graphics components — Trail, Glow, ParticleField, Stagger.
 *
 * All components use Remotion's `useCurrentFrame` for frame-accurate animation.
 *
 * ponytail: add GPU particle system via Three.js when particle count exceeds 500.
 * ponytail: add WebGL glow blur via framebuffer ping-pong for mobile perf.
 */

import React, { useMemo } from "react";
import { useCurrentFrame, interpolate, Easing } from "remotion";

/* ══════════════════════════════════════════════════════════
 * Stagger
 * ══════════════════════════════════════════════════════════ */

interface StaggerProps {
  children: React.ReactNode[];
  /** Frames between each child starting (default 5) */
  staggerFrames?: number;
  /** Total duration for each child animation (default 30) */
  durationInFrames?: number;
  /** Easing function or preset name */
  easing?: (t: number) => number;
  /** Render function (child, index, progress) => element */
  render?: (child: React.ReactNode, index: number, progress: number) => React.ReactNode;
}

/**
 * Stagger children start times. Each child gets sequential delay.
 *
 * Usage:
 * ```tsx
 * <Stagger staggerFrames={8}>
 *   {items.map((item) => <Item key={item.id} data={item} />)}
 * </Stagger>
 * ```
 */
export const Stagger: React.FC<StaggerProps> = ({
  children,
  staggerFrames = 5,
  durationInFrames = 30,
  easing = Easing.out(Easing.cubic),
  render,
}) => {
  const frame = useCurrentFrame();
  const childrenArray = React.Children.toArray(children);

  return (
    <>
      {childrenArray.map((child, i) => {
        const localFrame = frame - i * staggerFrames;
        const progress = interpolate(
          localFrame,
          [0, durationInFrames],
          [0, 1],
          { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing },
        );
        if (render) return <React.Fragment key={i}>{render(child, i, progress)}</React.Fragment>;
        return <React.Fragment key={i}>{child}</React.Fragment>;
      })}
    </>
  );
};

/* ══════════════════════════════════════════════════════════
 * Trail
 * ══════════════════════════════════════════════════════════ */

interface TrailPoint {
  x: number;
  y: number;
  t: number; // timestamp or frame
}

interface TrailProps {
  /** Total trail length in frames */
  trailLength: number;
  /** Current x position of head */
  x: number;
  /** Current y position of head */
  y: number;
  /** Trail history (managed externally) */
  history: TrailPoint[];
  /** Render each trail segment */
  renderPoint: (point: TrailPoint, index: number, progress: number) => React.ReactNode;
  /** Max number of history points to keep (default 100) */
  maxPoints?: number;
}

/**
 * Trail renders ghost copies behind a moving element.
 * Parent owns history array and pushes current position each frame.
 *
 * Usage:
 * ```tsx
 * const [history, setHistory] = useState<TrailPoint[]>([]);
 * const frame = useCurrentFrame();
 * const x = /* animated position * /;
 * const y = /* animated position * /;
 *
 * // Push current position
 * useEffect(() => {
 *   setHistory((prev) => [...prev.slice(-99), { x, y, t: frame }]);
 * }, [frame, x, y]);
 *
 * return (
 *   <Trail
 *     trailLength={20}
 *     x={x} y={y}
 *     history={history}
 *     renderPoint={(p, i, progress) => (
 *       <circle cx={p.x} cy={p.y} r={3} opacity={0.2 + 0.8 * progress}
 *         fill="white" />
 *     )}
 *   />
 * );
 * ```
 */
export const Trail: React.FC<TrailProps> = ({
  trailLength,
  x,
  y,
  history,
  renderPoint,
  maxPoints = 100,
}) => {
  const frame = useCurrentFrame();

  const visibleHistory = useMemo(() => {
    // Add current position as head
    const all = [...history, { x, y, t: frame }];
    const cutoff = frame - trailLength;
    const filtered = all.filter((p) => p.t >= cutoff);
    // Trim to maxPoints
    return filtered.slice(-maxPoints);
  }, [history, x, y, frame, trailLength, maxPoints]);

  return (
    <>
      {visibleHistory.map((point, i) => {
        const progress = visibleHistory.length > 1
          ? i / (visibleHistory.length - 1)
          : 1;
        return (
          <React.Fragment key={`${point.t}-${i}`}>
            {renderPoint(point, i, progress)}
          </React.Fragment>
        );
      })}
    </>
  );
};

/* ══════════════════════════════════════════════════════════
 * Glow
 * ══════════════════════════════════════════════════════════ */

interface GlowProps {
  children: React.ReactNode;
  /** Glow color (default "#00a6ff") */
  color?: string;
  /** Blur radius in px (default 12) */
  blurRadius?: number;
  /** Spread radius in px (default 4) */
  spreadRadius?: number;
  /** Opacity of glow layer (default 0.6) */
  opacity?: number;
  /** Animation: glow pulsing speed (0 = static). default 0.02 */
  pulseSpeed?: number;
}

/**
 * Glow wrapper — adds blurred drop-shadow with optional pulse.
 *
 * ```tsx
 * <Glow color="#ff0066" blurRadius={20} pulseSpeed={0.03}>
 *   <div style={{ width: 100, height: 100, background: "#ff0066" }} />
 * </Glow>
 * ```
 */
export const Glow: React.FC<GlowProps> = ({
  children,
  color = "#00a6ff",
  blurRadius = 12,
  spreadRadius = 4,
  opacity = 0.6,
  pulseSpeed = 0,
}) => {
  const frame = useCurrentFrame();

  const pulse = pulseSpeed > 0
    ? 0.6 + 0.4 * Math.sin(frame * pulseSpeed * Math.PI * 2)
    : 1;

  const glowOpacity = opacity * pulse;

  return (
    <div style={{ position: "relative", display: "inline-block" }}>
      <div
        style={{
          position: "absolute",
          inset: -spreadRadius,
          borderRadius: "inherit",
          background: color,
          filter: `blur(${blurRadius}px)`,
          opacity: glowOpacity,
          pointerEvents: "none",
          // ponytail: use box-shadow instead of filter for better perf on static glows
          // when rendering many glows simultaneously.
        }}
        aria-hidden
      />
      {children}
    </div>
  );
};

/* ══════════════════════════════════════════════════════════
 * ParticleField
 * ══════════════════════════════════════════════════════════ */

interface Particle {
  x: number;
  y: number;
  vx: number;
  vy: number;
  life: number;       // 0 → 1
  maxLife: number;
  size: number;
  color: string;
}

interface ParticleFieldProps {
  /** Number of active particles (default 30) */
  particleCount?: number;
  /** Emission rate: particles spawned per frame (default 2) */
  emissionRate?: number;
  /** Speed range [min, max] px/frame (default [0.5, 3]) */
  speed?: [number, number];
  /** Size range [min, max] px (default [2, 6]) */
  size?: [number, number];
  /** Lifetime range [min, max] frames (default [30, 80]) */
  lifetime?: [number, number];
  /** Canvas width (default 1920) */
  width?: number;
  /** Canvas height (default 1080) */
  height?: number;
  /** Spawn area { x, y, w, h } — default full canvas */
  spawnArea?: { x: number; y: number; w: number; h: number };
  /** Color palette (default white) */
  colors?: string[];
  /** Render function for each particle. Falls back to circle SVG. */
  renderParticle?: (particle: Particle, progress: number) => React.ReactNode;
  /** Seed for deterministic behavior */
  seed?: string;
  /** Opacity of entire field (default 0.8) */
  opacity?: number;
}

function seededRandom(seed: string) {
  let s = 0;
  for (let i = 0; i < seed.length; i++) {
    s = ((s << 5) - s) + seed.charCodeAt(i);
    s |= 0;
  }
  return () => {
    s = (s + 0x6d2b79f5) | 0;
    let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function randRange(rng: () => number, min: number, max: number) {
  return min + rng() * (max - min);
}

/**
 * Deterministic particle field with emission, physics, and lifecycle.
 *
 * ```tsx
 * <ParticleField particleCount={50} emissionRate={3} speed={[1, 5]} />
 * ```
 */
export const ParticleField: React.FC<ParticleFieldProps> = ({
  particleCount = 30,
  emissionRate = 2,
  speed = [0.5, 3],
  size = [2, 6],
  lifetime = [30, 80],
  width = 1920,
  height = 1080,
  spawnArea,
  colors = ["#ffffff"],
  renderParticle,
  seed = "particle-field-default",
  opacity = 0.8,
}) => {
  const frame = useCurrentFrame();
  const rng = useMemo(() => seededRandom(seed), [seed]);

  const SA = spawnArea ?? { x: 0, y: 0, w: width, h: height };

  // Simulate particles up to current frame (deterministic)
  const particles: Particle[] = useMemo(() => {
    const result: Particle[] = [];
    let carry = 0; // fractional emission carryover

    for (let f = 0; f <= frame; f++) {
      // Spawn new particles
      carry += emissionRate;
      const spawnCount = Math.floor(carry);
      carry -= spawnCount;

      for (let s = 0; s < spawnCount && result.length < particleCount; s++) {
        result.push({
          x: SA.x + rng() * SA.w,
          y: SA.y + rng() * SA.h,
          vx: (rng() - 0.5) * randRange(rng, speed[0], speed[1]) * 2,
          vy: (rng() - 0.5) * randRange(rng, speed[0], speed[1]) * 2,
          life: 0,
          maxLife: Math.round(randRange(rng, lifetime[0], lifetime[1])),
          size: randRange(rng, size[0], size[1]),
          color: colors[Math.floor(rng() * colors.length)],
        });
      }

      // Update all particles
      for (const p of result) {
        p.life++;
        const t = p.life / p.maxLife;
        // Slow down over lifetime
        const drag = 1 - t * 0.5;
        p.x += p.vx * drag;
        p.y += p.vy * drag;

        // Boundary wrap
        p.x = ((p.x % width) + width) % width;
        p.y = ((p.y % height) + height) % height;
      }

      // Remove dead particles
      for (let i = result.length - 1; i >= 0; i--) {
        if (result[i].life >= result[i].maxLife) {
          result.splice(i, 1);
        }
      }
    }

    // Limit to particleCount
    return result.slice(-particleCount);
    // ponytail: O(frame × particleCount) simulation. pre-compute once for static seeds
    // when using long durations (>300 frames) with many particles.
  }, [frame, emissionRate, particleCount, speed, size, lifetime, SA, width, height, colors, rng]);

  return (
    <svg
      width={width}
      height={height}
      style={{
        position: "absolute",
        inset: 0,
        pointerEvents: "none",
        opacity,
      }}
    >
      {particles.map((p, i) => {
        const lifeProgress = p.life / p.maxLife;
        const alpha = 1 - lifeProgress;

        if (renderParticle) {
          return (
            <React.Fragment key={`pf-${i}`}>
              {renderParticle(p, lifeProgress)}
            </React.Fragment>
          );
        }

        return (
          <circle
            key={`pf-${i}`}
            cx={p.x}
            cy={p.y}
            r={p.size * (1 - lifeProgress * 0.5)}
            fill={p.color}
            opacity={alpha}
          />
        );
      })}
    </svg>
  );
};
