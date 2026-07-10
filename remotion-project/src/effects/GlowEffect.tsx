import React, { useMemo } from "react";
import { useCurrentFrame } from "remotion";

// ---- Types ----

export type GlowMode = "outer" | "inner" | "both";

export interface GlowEffectProps {
  /** Child content to apply glow to. */
  children?: React.ReactNode;
  /** Glow color (default "#00D8FF" — cyan). */
  color?: string;
  /** Blur radius in px (default 12). */
  blurRadius?: number;
  /** Glow intensity multiplier (default 1). */
  intensity?: number;
  /** Glow mode (default "outer"). */
  mode?: GlowMode;
  /** Enable animated pulse (default false). */
  pulse?: boolean;
  /** Pulse speed — frames per full cycle (default 60). */
  pulseSpeed?: number;
  /** Minimum intensity during pulse (default 0.3). */
  pulseMin?: number;
  /** Maximum intensity during pulse (default 1). */
  pulseMax?: number;
}

// ---- SVG filter IDs ----

let filterCounter = 0;
function nextFilterId(): string {
  filterCounter++;
  return `glow-filter-${filterCounter}`;
}

// ---- Component ----

export const GlowEffect: React.FC<GlowEffectProps> = ({
  children,
  color = "#00D8FF",
  blurRadius = 12,
  intensity = 1,
  mode = "outer",
  pulse = false,
  pulseSpeed = 60,
  pulseMin = 0.3,
  pulseMax = 1,
}) => {
  const frame = useCurrentFrame();
  const filterId = useMemo(() => nextFilterId(), []);

  // Compute animated intensity
  const currentIntensity = useMemo(() => {
    if (!pulse) return intensity;
    const t = (frame % pulseSpeed) / pulseSpeed;
    const sinVal = Math.sin(t * Math.PI * 2);
    const range = pulseMax - pulseMin;
    const mid = (pulseMax + pulseMin) / 2;
    return (mid + sinVal * (range / 2)) * intensity;
  }, [frame, pulse, pulseSpeed, pulseMin, pulseMax, intensity]);

  // Opacity for inner glow overlay
  const innerOpacity = useMemo(() => {
    if (mode === "outer") return 0;
    return Math.min(1, currentIntensity * 0.6);
  }, [mode, currentIntensity]);

  const stdDev = blurRadius * currentIntensity;

  return (
    <div style={{ position: "relative", display: "inline-block" }}>
      <svg width={0} height={0} style={{ position: "absolute" }}>
        <defs>
          <filter id={filterId} x="-50%" y="-50%" width="200%" height="200%">
            {/* Outer glow: blur + flood composite */}
            {mode !== "inner" && (
              <>
                <feGaussianBlur
                  in="SourceAlpha"
                  stdDeviation={stdDev}
                  result="blur"
                />
                <feFlood
                  floodColor={color}
                  floodOpacity={currentIntensity * 0.8}
                  result="color"
                />
                <feComposite
                  in="color"
                  in2="blur"
                  operator="in"
                  result="glow"
                />
                {/* Merge glow behind original */}
                <feMerge>
                  <feMergeNode in="glow" />
                  <feMergeNode in="SourceGraphic" />
                </feMerge>
              </>
            )}

            {/* Pure inner glow */}
            {mode === "inner" && (
              <>
                <feGaussianBlur
                  in="SourceAlpha"
                  stdDeviation={stdDev}
                  result="blur"
                />
                <feFlood
                  floodColor={color}
                  floodOpacity={innerOpacity}
                  result="color"
                />
                <feComposite
                  in="color"
                  in2="blur"
                  operator="in"
                  result="glow"
                />
                <feComposite
                  in="glow"
                  in2="SourceGraphic"
                  operator="in"
                />
              </>
            )}
          </filter>
        </defs>
      </svg>

      <div
        style={{
          filter: mode !== "inner" ? `url(#${filterId})` : undefined,
          position: "relative",
        }}
      >
        {children}
      </div>

      {/* Inner glow overlay — separate semi-transparent layer clipped to content */}
      {mode !== "outer" && (
        <div
          style={{
            position: "absolute",
            inset: 0,
            pointerEvents: "none",
            boxShadow: `inset 0 0 ${blurRadius * 2}px ${color}`,
            opacity: innerOpacity,
            borderRadius: "inherit",
          }}
        />
      )}
    </div>
  );
};
