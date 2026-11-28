"""Platform-aware content strategy — adapts scene layout, text density, animations per aspect ratio."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

Platform = Literal["youtube", "tiktok", "instagram", "linkedin"]
AspectRatio = Literal["16:9", "9:16", "1:1", "4:5"]

PLATFORM_DEFAULTS = {
    "youtube": {"ratio": "16:9", "width": 1920, "height": 1080, "label": "YouTube"},
    "tiktok":  {"ratio": "9:16", "width": 1080, "height": 1920, "label": "TikTok / Reels"},
    "instagram": {"ratio": "4:5", "width": 1080, "height": 1350, "label": "Instagram"},
    "linkedin": {"ratio": "16:9", "width": 1920, "height": 1080, "label": "LinkedIn"},
}

@dataclass
class ContentStrategy:
    aspectRatio: str
    platform: str
    width: int
    height: int
    maxBulletsPerScene: int        # fewer for vertical
    fontScale: float               # 1.0 = baseline, <1 = smaller
    transitionSpeed: str           # "fast", "normal", "slow"
    animationAxis: str             # "x" (horizontal) or "y" (vertical)
    layoutDirection: str           # "horizontal", "vertical", "centered"
    textMaxCharsPerLine: int       # shorter lines for narrow ratios

    @classmethod
    def for_platform(cls, platform: str, aspect_ratio: str | None = None) -> ContentStrategy:
        base = PLATFORM_DEFAULTS.get(platform, PLATFORM_DEFAULTS["youtube"])
        ratio = aspect_ratio or base["ratio"]
        w, h = base["width"], base["height"]

        # Override width/height if custom ratio
        if ratio == "9:16":
            w, h = 1080, 1920
        elif ratio == "1:1":
            w, h = 1080, 1080
        elif ratio == "4:5":
            w, h = 1080, 1350

        is_vertical = ratio == "9:16"
        is_square = ratio == "1:1"

        return cls(
            aspectRatio=ratio,
            platform=platform,
            width=w, height=h,
            maxBulletsPerScene=4 if is_vertical else 6,
            fontScale=0.85 if is_vertical else 1.0,
            transitionSpeed="fast" if platform == "tiktok" else "normal",
            animationAxis="y" if is_vertical else "x",
            layoutDirection="vertical" if is_vertical else ("centered" if is_square else "horizontal"),
            textMaxCharsPerLine=35 if is_vertical else 60,
        )

    def scene_duration_factor(self) -> float:
        """TikTok/Reels benefit from shorter scenes."""
        return 0.6 if self.platform == "tiktok" else 1.0

    def adjust_scenes(self, scenes: list[dict]) -> list[dict]:
        """Apply strategy to scene list (truncate bullets, adjust text)."""
        adjusted = []
        for s in scenes:
            s = dict(s)
            if s.get("points") and len(s["points"]) > self.maxBulletsPerScene:
                s["points"] = s["points"][:self.maxBulletsPerScene]
            if self.fontScale != 1.0:
                pass  # handled at render time
            adjusted.append(s)
        return adjusted
