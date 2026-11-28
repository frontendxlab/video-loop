import React from "react";
import { AbsoluteFill, useCurrentFrame, interpolate, spring, useVideoConfig, Easing } from "remotion";
import { z } from "zod";
import { WordTiming } from "../captions/wordTiming";
import { getStepProgress } from "../timing/audio-timing";
import { colors, fonts } from "../design-tokens";
import { Flyout } from "../animations/Flyout";

export const TitleSceneSchema = z.object({
  title: z.string(),
  subtitle: z.string().optional(),
  duration: z.number().positive(),
  animation: z.enum(["fadeIn", "slideUp", "typewriter"]).optional().default("fadeIn"),
  wordTimestamps: z.array(z.object({ text: z.string(), startMs: z.number(), endMs: z.number() })).optional(),
  sceneStartFrame: z.number().optional().default(0),
});

export type TitleSceneProps = z.infer<typeof TitleSceneSchema> & {
  width?: number;
  height?: number;
  scale?: number;
};

export const TitleScene: React.FC<TitleSceneProps> = ({
  title, subtitle, animation = "fadeIn", wordTimestamps, sceneStartFrame = 0,
  width = 1920, height = 1080, scale = 1,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  let titleProgress: number;
  let subProgress: number;

  if (wordTimestamps && wordTimestamps.length >= 4) {
    const titleStartMs = wordTimestamps[0].startMs;
    const titleEndMs = wordTimestamps[1].endMs;
    const subStartMs = wordTimestamps[2].startMs;
    const subEndMs = wordTimestamps[3].endMs;
    titleProgress = getStepProgress(frame, fps, titleStartMs, titleEndMs, sceneStartFrame);
    subProgress = getStepProgress(frame, fps, subStartMs, subEndMs, sceneStartFrame);
  } else if (wordTimestamps && wordTimestamps.length >= 2) {
    const titleStartMs = wordTimestamps[0].startMs;
    const titleEndMs = wordTimestamps[wordTimestamps.length - 1].endMs;
    titleProgress = getStepProgress(frame, fps, titleStartMs, titleEndMs, sceneStartFrame);
    subProgress = getStepProgress(frame, fps, titleStartMs, titleEndMs, sceneStartFrame);
  } else {
    titleProgress = interpolate(frame, [0, 40], [0, 1], { extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) });
    subProgress = interpolate(frame, [20, 50], [0, 1], { extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) });
  }

  const springProgress = spring({ frame, fps, config: { damping: 12, stiffness: 100 } });
  const slideY = interpolate(springProgress, [0, 1], [60, 0]);
  const charsPerFrame = title.length / 30;
  const typewritten = title.slice(0, Math.floor(frame * charsPerFrame));

  const isPortrait = height > width;

  const cardStyle: React.CSSProperties = {
    position: "absolute", inset: 0,
    display: "flex", flexDirection: "column",
    alignItems: "center", justifyContent: "center",
    background: colors.backgroundGradient,
  };

  const titleCardStyle: React.CSSProperties = {
    background: colors.chromePanel,
    backdropFilter: "blur(2px)",
    borderRadius: Math.round(24 * scale),
    padding: `${Math.round(48 * scale)}px ${Math.round(64 * scale)}px`,
    border: `1px solid ${colors.chromeBorder}`,
    boxShadow: "none",
    transform: `translateY(${slideY}px)`,
    opacity: titleProgress,
    maxWidth: isPortrait ? `${Math.round(width * 0.85)}px` : undefined,
  };

  const titleTextStyle: React.CSSProperties = {
    fontFamily: fonts.heading,
    fontSize: Math.round(52 * scale),
    fontWeight: "700",
    color: colors.text,
    textAlign: "center",
    letterSpacing: `${-0.5 * scale}px`,
    lineHeight: 1.2,
  };

  const accentStyle: React.CSSProperties = {
    width: Math.round(60 * scale),
    height: Math.round(4 * scale),
    borderRadius: Math.round(2 * scale),
    background: `linear-gradient(90deg, ${colors.primary}, ${colors.secondary})`,
    margin: `${Math.round(16 * scale)}px auto`,
    transform: `scaleX(${springProgress})`,
  };

  const subtitleStyle: React.CSSProperties = {
    fontFamily: fonts.sans,
    fontSize: Math.round(20 * scale),
    color: colors.textSubtle,
    textAlign: "center",
    marginTop: Math.round(8 * scale),
    opacity: subProgress,
    letterSpacing: Math.round(1 * scale),
  };

  return (
    <AbsoluteFill style={cardStyle}>
      <Flyout preset="flyout" axis="y" delay={0} distance={60} direction={1}>
        <div style={titleCardStyle}>
          <div style={titleTextStyle}>
            {animation === "typewriter" ? typewritten : title}
          </div>
          <div style={accentStyle} />
          {subtitle && <div style={subtitleStyle}>{subtitle}</div>}
        </div>
      </Flyout>
    </AbsoluteFill>
  );
};
