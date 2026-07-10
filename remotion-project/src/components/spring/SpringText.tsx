import React, { useMemo } from "react";
import { useCurrentFrame, spring, useVideoConfig } from "remotion";

export interface SpringTextProps {
  text: string;
  startFrame?: number;
  springConfig?: {
    damping?: number;
    stiffness?: number;
    mass?: number;
  };
  staggerDelay?: number;
  direction?: "up" | "down" | "left" | "right" | "scale";
  className?: string;
  style?: React.CSSProperties;
}

const DIRECTION_VECTORS: Record<string, { x: number; y: number }> = {
  up: { x: 0, y: -40 },
  down: { x: 0, y: 40 },
  left: { x: -40, y: 0 },
  right: { x: 40, y: 0 },
  scale: { x: 0, y: 0 },
};

export const SpringText: React.FC<SpringTextProps> = ({
  text,
  startFrame = 0,
  springConfig = { damping: 12, stiffness: 100, mass: 1 },
  staggerDelay = 4,
  direction = "up",
  className,
  style,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const words = useMemo(() => text.split(/\s+/).filter(Boolean), [text]);

  const vec = DIRECTION_VECTORS[direction];

  return (
    <span
      className={className}
      style={{
        display: "inline-flex",
        flexWrap: "wrap",
        gap: "0.3em",
        ...style,
      }}
    >
      {words.map((word, i) => {
        const wordFrame = frame - startFrame - i * staggerDelay;
        const s = spring({
          frame: Math.max(0, wordFrame),
          fps,
          config: springConfig,
        });

        const opacity = s;
        const translateX = vec.x * (1 - s);
        const translateY = vec.y * (1 - s);
        const scale = direction === "scale" ? s : 1;

        return (
          <span
            key={`${word}-${i}`}
            style={{
              display: "inline-block",
              opacity,
              transform: `translateX(${translateX}px) translateY(${translateY}px) scale(${scale})`,
              whiteSpace: "nowrap",
            }}
          >
            {word}
          </span>
        );
      })}
    </span>
  );
};
