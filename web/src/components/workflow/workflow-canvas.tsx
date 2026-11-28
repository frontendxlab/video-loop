import { useEffect, useRef } from "react";
import { ChevronRight } from "lucide-react";
import { WorkflowNode, type WorkflowNodeStatus } from "./workflow-node";
import { cn } from "@/lib/utils";

export interface WorkflowCanvasNode {
  id: string;
  label: string;
  status: WorkflowNodeStatus;
  detail?: string;
}

export interface WorkflowCanvasProps {
  nodes: WorkflowCanvasNode[];
  activeNodeId?: string;
  onRetry?: (id: string) => void;
  className?: string;
}

export function WorkflowCanvas({
  nodes,
  activeNodeId,
  onRetry,
  className,
}: WorkflowCanvasProps) {
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!activeNodeId || !scrollRef.current) return;
    const active = scrollRef.current.querySelector(
      `[data-node-id="${activeNodeId}"]`,
    );
    if (active) {
      active.scrollIntoView({ behavior: "smooth", block: "nearest", inline: "center" });
    }
  }, [activeNodeId]);

  return (
    <div
      ref={scrollRef}
      className={cn(
        "relative flex w-full items-center gap-2 overflow-x-auto overflow-y-hidden px-4 py-8 sm:gap-4 sm:px-8",
        className,
      )}
    >
      {nodes.map((node, index) => (
        <div key={node.id} className="flex shrink-0 items-center gap-2 sm:gap-4">
          {index > 0 && (
            <ChevronRight className="h-4 w-4 shrink-0 text-muted-foreground/50 sm:h-5 sm:w-5" />
          )}
          <WorkflowNode
            id={node.id}
            label={node.label}
            status={node.status}
            detail={node.detail}
            onRetry={onRetry}
          />
        </div>
      ))}
    </div>
  );
}
