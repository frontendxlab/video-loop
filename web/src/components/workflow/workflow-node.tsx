import {
  Loader2,
  CheckCircle2,
  XCircle,
  Circle,
  RotateCcw,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";

export type WorkflowNodeStatus =
  | "idle"
  | "running"
  | "completed"
  | "failed";

export interface WorkflowNodeProps {
  id: string;
  label: string;
  status: WorkflowNodeStatus;
  detail?: string;
  onRetry?: (id: string) => void;
}

const statusConfig: Record<
  WorkflowNodeStatus,
  {
    icon: React.ReactNode;
    dot: string;
    border: string;
    bg: string;
    ring: string;
    labelColor: string;
  }
> = {
  idle: {
    icon: <Circle className="h-5 w-5 text-muted-foreground" />,
    dot: "bg-muted-foreground",
    border: "border-border/60",
    bg: "bg-card/60",
    ring: "",
    labelColor: "text-muted-foreground",
  },
  running: {
    icon: <Loader2 className="h-5 w-5 animate-spin text-primary" />,
    dot: "bg-primary",
    border: "border-primary/50",
    bg: "bg-card",
    ring: "ring-2 ring-primary/30 animate-pulse",
    labelColor: "text-foreground",
  },
  completed: {
    icon: <CheckCircle2 className="h-5 w-5 text-emerald-500" />,
    dot: "bg-emerald-500",
    border: "border-emerald-500/40",
    bg: "bg-card",
    ring: "",
    labelColor: "text-foreground",
  },
  failed: {
    icon: <XCircle className="h-5 w-5 text-destructive" />,
    dot: "bg-destructive",
    border: "border-destructive/50",
    bg: "bg-card",
    ring: "ring-2 ring-destructive/30",
    labelColor: "text-destructive",
  },
};

export function WorkflowNode({
  id,
  label,
  status,
  detail,
  onRetry,
}: WorkflowNodeProps) {
  const config = statusConfig[status];

  return (
    <div className="flex flex-col items-center gap-2">
      <div
        data-node-id={id}
        className={cn(
          "relative flex w-32 flex-col items-center gap-2 rounded-xl border px-3 py-4 shadow-sm transition-colors sm:w-36",
          config.border,
          config.bg,
          config.ring,
        )}
      >
        {status === "running" && (
          <span className="absolute inset-0 rounded-xl ring-2 ring-primary/20 ring-offset-2 ring-offset-background animate-ping" />
        )}
        <div className="relative">
          {config.icon}
          <span
            className={cn(
              "absolute -right-1 -top-1 h-2.5 w-2.5 rounded-full border-2 border-background",
              config.dot,
            )}
          />
        </div>
        <div className="text-center">
          <p
            className={cn(
              "text-xs font-semibold leading-tight sm:text-sm",
              config.labelColor,
            )}
          >
            {label}
          </p>
          {detail ? (
            <p className="mt-1 line-clamp-2 text-[10px] text-muted-foreground sm:text-xs">
              {detail}
            </p>
          ) : null}
        </div>
      </div>

      {status === "failed" && onRetry ? (
        <Button
          variant="outline"
          size="sm"
          className="h-7 gap-1 rounded-full border-destructive/40 px-2.5 text-[10px] text-destructive hover:bg-destructive/10 sm:text-xs"
          onClick={() => onRetry(id)}
        >
          <RotateCcw className="h-3 w-3" />
          Retry
        </Button>
      ) : null}
    </div>
  );
}
