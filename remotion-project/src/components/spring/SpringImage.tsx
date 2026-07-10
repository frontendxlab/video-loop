import React from "react";
import { useCurrentFrame, spring, useVideoConfig, Img } from "remotion";

export interface SpringImageProps {
  src: string;
  startFrame?: number;
  springConfig?: {
    damping?: number;
    stiffness?: number;
    mass?: number;
  };
  animation?: "scale" | "rotate" | "fade";
  style?: React.CSSProperties;
  className?: string;
}

export const SpringImage: React.FC<SpringImageProps> = ({
  src,
  startFrame = 0,
  springConfig = { damping: 10, stiffness: 90, mass: 1 },
  animation = "scale",
  style,
  className,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const elapsed = Math.max(0, frame - startFrame);
  const s = spring({
    frame: elapsed,
    fps,
    config: springConfig,
  });

  const opacity = animation === "fade" ? s : 1;
  const scale = animation === "scale" || animation === "fade" ? s : 1;
  const rotate =
    animation === "rotate" ? `${(1 - s) * -15}deg` : "0deg";

  return (
    <Img
      src={src}
      className={className}
      style={{
        opacity,
        transform: `scale(${scale}) rotate(${rotate})`,
        display: "block",
        ...style,
      }}
    />
  );
};
