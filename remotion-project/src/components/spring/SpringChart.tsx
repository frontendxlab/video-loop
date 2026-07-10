import React, { useMemo } from "react";
import { useCurrentFrame, spring, useVideoConfig } from "remotion";

export interface SpringChartDataPoint {
  label: string;
  value: number;
}

export interface SpringChartProps {
  data: SpringChartDataPoint[];
  startFrame?: number;
  springConfig?: {
    damping?: number;
    stiffness?: number;
    mass?: number;
  };
  staggerDelay?: number;
  barColor?: string;
  width?: number;
  height?: number;
  className?: string;
  style?: React.CSSProperties;
}

const DEFAULT_WIDTH = 800;
const DEFAULT_HEIGHT = 400;
const PAD = { top: 30, right: 30, bottom: 60, left: 60 };

export const SpringChart: React.FC<SpringChartProps> = ({
  data,
  startFrame = 0,
  springConfig = { damping: 14, stiffness: 110, mass: 1 },
  staggerDelay = 3,
  barColor = "#3B82F6",
  width = DEFAULT_WIDTH,
  height = DEFAULT_HEIGHT,
  className,
  style,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const maxVal = useMemo(
    () => Math.max(...data.map((d) => d.value), 1),
    [data],
  );
  const niceMax = Math.ceil(maxVal * 1.1);

  const plotW = width - PAD.left - PAD.right;
  const plotH = height - PAD.top - PAD.bottom;
  const barW = Math.max(8, (plotW / data.length) * 0.6);

  return (
    <svg
      className={className}
      viewBox={`0 0 ${width} ${height}`}
      style={{ display: "block", ...style }}
    >
      {/* Y-axis gridlines */}
      {[0, 0.25, 0.5, 0.75, 1].map((frac) => {
        const y = PAD.top + plotH * (1 - frac);
        return (
          <g key={frac}>
            <line
              x1={PAD.left}
              y1={y}
              x2={PAD.left + plotW}
              y2={y}
              stroke="rgba(255,255,255,0.1)"
              strokeWidth={1}
            />
            <text
              x={PAD.left - 8}
              y={y + 4}
              fill="#999"
              fontSize={12}
              textAnchor="end"
            >
              {Math.round(niceMax * frac)}
            </text>
          </g>
        );
      })}

      {/* Bars */}
      {data.map((d, i) => {
        const barFrame = frame - startFrame - i * staggerDelay;
        const s = spring({
          frame: Math.max(0, barFrame),
          fps,
          config: springConfig,
        });

        const barH = (d.value / niceMax) * plotH * s;
        const x = PAD.left + (i + 0.5) * (plotW / data.length) - barW / 2;
        const y = PAD.top + plotH - barH;

        return (
          <g key={i}>
            <rect
              x={x}
              y={y}
              width={barW}
              height={Math.max(0, barH)}
              fill={barColor}
              rx={3}
              opacity={0.9}
            />
            <text
              x={PAD.left + (i + 0.5) * (plotW / data.length)}
              y={PAD.top + plotH + 20}
              fill="#ccc"
              fontSize={12}
              textAnchor="middle"
            >
              {d.label}
            </text>
          </g>
        );
      })}

      {/* Axes */}
      <line
        x1={PAD.left}
        y1={PAD.top}
        x2={PAD.left}
        y2={PAD.top + plotH}
        stroke="rgba(255,255,255,0.3)"
        strokeWidth={2}
      />
      <line
        x1={PAD.left}
        y1={PAD.top + plotH}
        x2={PAD.left + plotW}
        y2={PAD.top + plotH}
        stroke="rgba(255,255,255,0.3)"
        strokeWidth={2}
      />
    </svg>
  );
};
