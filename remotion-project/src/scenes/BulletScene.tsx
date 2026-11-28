import React from "react";
import { AbsoluteFill, useCurrentFrame, spring, useVideoConfig, interpolate, Easing } from "remotion";
import { z } from "zod";
import { WordTiming } from "../captions/wordTiming";
import { buildTimelineFromWords, getActiveStepIndex, getStepProgress } from "../timing/audio-timing";
import { colors, fonts } from "../design-tokens";
import { Flyout } from "../animations/Flyout";

export const BulletSceneSchema = z.object({
  points: z.array(z.string()).min(1).max(8),
  title: z.string().optional(),
  entry: z.enum(["fadeIn", "slideIn", "scaleIn"]).optional().default("fadeIn"),
  duration: z.number().positive(),
  wordTimestamps: z.array(z.object({ text: z.string(), startMs: z.number(), endMs: z.number() })).optional(),
  sceneStartFrame: z.number().optional().default(0),
});

export type BulletSceneProps = z.infer<typeof BulletSceneSchema> & {
  width?: number;
  height?: number;
  scale?: number;
};

const STAGGER = 25;

export const BulletScene: React.FC<BulletSceneProps> = ({ points, title, entry = "fadeIn", wordTimestamps, sceneStartFrame = 0, width = 1920, height = 1080, scale = 1 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  let activeIndex: number;
  let pointProgress: number[];

  if (wordTimestamps && wordTimestamps.length > 0) {
    const steps = buildTimelineFromWords(wordTimestamps, Math.max(1, Math.floor(wordTimestamps.length / points.length)));
    activeIndex = getActiveStepIndex(frame, fps, steps, sceneStartFrame);
    pointProgress = points.map((_, i) => {
      if (i < steps.length) {
        return getStepProgress(frame, fps, steps[i].startMs, steps[i].endMs, sceneStartFrame);
      }
      return 0;
    });
  } else {
    activeIndex = Math.min(Math.floor(frame / STAGGER), points.length - 1);
    pointProgress = points.map((_, i) => {
      const itemFrame = frame - i * STAGGER;
      return itemFrame < 0 ? 0 : interpolate(itemFrame, [0, 15], [0, 1], { extrapolateRight: "clamp" });
    });
  }

  const titleOpacity = interpolate(frame, [0, 20], [0, 1], { extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) });

  const calcSpring = (itemFrame: number) => spring({ frame: itemFrame, fps, config: { damping: 14, stiffness: 90 } });

  const isPortrait = height > width;
  const basePadding = isPortrait ? Math.round(40 * scale) : Math.round(60 * scale);
  const horizontalPad = isPortrait ? Math.round(24 * scale) : Math.round(80 * scale);

  return (
    <AbsoluteFill style={{
      padding: `${basePadding}px ${horizontalPad}px`, display: "flex", flexDirection: "column", justifyContent: "center",
      background: colors.backgroundGradient,
    }}>
      <Flyout preset="flyout" axis="y" delay={0} distance={40} direction={1}>
        {title && (
          <div style={{
            opacity: titleOpacity, marginBottom: Math.round(40 * scale), fontFamily: fonts.heading,
            fontSize: Math.round(28 * scale), fontWeight: "700", color: colors.text,
            letterSpacing: `${-0.3 * scale}px`,
          }}>
            {title}
          </div>
        )}
        {points.map((point, i) => {
          const itemDelay = i * STAGGER;
          const itemFrame = frame - itemDelay;
          const isActive = i === activeIndex;
          const isDimmed = i < activeIndex;
          const op = wordTimestamps ? pointProgress[i] : (itemFrame < 0 ? 0 : interpolate(itemFrame, [0, 15], [0, 1], { extrapolateRight: "clamp" }));
          const s = wordTimestamps ? spring({ frame: Math.round(op * 30), fps, config: { damping: 14, stiffness: 90 } }) : calcSpring(itemFrame);

          const cardStyle: React.CSSProperties = {
            display: "flex", alignItems: "center",
            padding: `${Math.round(18 * scale)}px ${Math.round(24 * scale)}px`,
            marginBottom: Math.round(12 * scale),
            borderRadius: Math.round(16 * scale),
            background: isActive ? colors.diffAdded : colors.chromePanel,
            border: `1px solid ${isActive ? colors.diffAddedBorder : colors.chromeBorder}`,
            backdropFilter: "blur(2px)",
            transform: `translateX(${(1 - s) * 30 * scale}px) scale(${0.95 + 0.05 * s})`,
            opacity: isDimmed ? 0.4 : op,
          };

          const bulletDot: React.CSSProperties = {
            width: Math.round(10 * scale), height: Math.round(10 * scale),
            borderRadius: "50%",
            background: isActive ? colors.primary : isDimmed ? colors.textMuted : colors.accent,
            marginRight: Math.round(16 * scale),
            flexShrink: 0,
            boxShadow: isActive ? `0 0 ${Math.round(12 * scale)}px ${colors.diffAddedBorder}` : "none",
          };

          return (
            <div key={i} style={cardStyle}>
              <div style={bulletDot} />
              <span style={{
                fontFamily: fonts.sans,
                fontSize: Math.round(20 * scale), color: isActive ? colors.text : isDimmed ? colors.textMuted : colors.textSubtle,
                fontWeight: isActive ? "600" : "400",
              }}>
                {point}
              </span>
            </div>
          );
        })}
      </Flyout>
    </AbsoluteFill>
  );
};
