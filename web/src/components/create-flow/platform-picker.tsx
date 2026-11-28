import type { Platform, AspectRatio } from "@/contracts/create";

interface PlatformConfig {
  label: string;
  ratio: AspectRatio;
  width: number;
  height: number;
  description: string;
}

const PLATFORMS: Record<Platform, PlatformConfig> = {
  youtube: { label: "YouTube", ratio: "16:9", width: 1920, height: 1080, description: "Standard widescreen" },
  tiktok: { label: "TikTok / Reels", ratio: "9:16", width: 1080, height: 1920, description: "Full-screen vertical" },
  instagram: { label: "Instagram", ratio: "4:5", width: 1080, height: 1350, description: "Portrait for feed" },
  linkedin: { label: "LinkedIn", ratio: "16:9", width: 1920, height: 1080, description: "Professional widescreen" },
};

const RATIO_LABELS: Record<AspectRatio, string> = {
  "16:9": "16:9",
  "9:16": "9:16",
  "1:1": "1:1",
  "4:5": "4:5",
};

const RATIO_HEIGHTS: Record<AspectRatio, number> = {
  "16:9": 22,
  "9:16": 50,
  "1:1": 28,
  "4:5": 35,
};

interface PlatformPickerProps {
  platform: Platform;
  aspectRatio: AspectRatio;
  onChange: (platform: Platform, aspectRatio: AspectRatio) => void;
}

export function PlatformPicker({ platform, aspectRatio, onChange }: PlatformPickerProps) {
  const handlePlatformChange = (p: Platform) => {
    const cfg = PLATFORMS[p];
    onChange(p, cfg?.ratio ?? "16:9");
  };

  return (
    <div className="space-y-3">
      <label className="text-sm font-medium">Platform</label>
      <div className="grid grid-cols-2 gap-2">
        {(Object.keys(PLATFORMS) as Platform[]).map((key) => {
          const cfg = PLATFORMS[key];
          return (
            <button
              key={key}
              type="button"
              onClick={() => handlePlatformChange(key)}
              className={`rounded-lg border p-3 text-left transition-colors ${
                platform === key
                  ? "border-primary bg-primary/5 ring-1 ring-primary"
                  : "border-input hover:border-muted-foreground"
              }`}
            >
              <div className="flex items-center gap-2">
                <div
                  className="rounded border bg-muted"
                  style={{
                    width: 28,
                    height: RATIO_HEIGHTS[cfg.ratio] ?? 22,
                  }}
                />
                <div>
                  <div className="text-sm font-medium">{cfg.label}</div>
                  <div className="text-xs text-muted-foreground">{cfg.ratio} — {cfg.description}</div>
                </div>
              </div>
            </button>
          );
        })}
      </div>

      <div className="flex items-center gap-2">
        <label className="text-sm text-muted-foreground">Aspect Ratio</label>
        <select
          value={aspectRatio}
          onChange={(e) => onChange(platform, e.target.value as AspectRatio)}
          className="flex h-8 rounded-md border border-input bg-transparent px-2 text-sm"
        >
          {(Object.keys(RATIO_LABELS) as AspectRatio[]).map((r) => (
            <option key={r} value={r}>{RATIO_LABELS[r]}</option>
          ))}
        </select>
      </div>
    </div>
  );
}
