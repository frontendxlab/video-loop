import { Sparkles, AlertCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export interface ChatMessageProps {
  role: "assistant" | "user" | "status" | "error";
  text: string;
  actions?: { label: string; onClick: () => void }[];
}

export function ChatMessage({ role, text, actions }: ChatMessageProps) {
  return (
    <div
      className={cn(
        "flex w-full",
        role === "user" && "justify-end",
        role === "status" && "justify-center",
        (role === "assistant" || role === "error") && "justify-start",
      )}
    >
      <div
        className={cn(
          "flex max-w-[80%] flex-col gap-2 rounded-lg px-4 py-3 text-sm",
          role === "assistant" &&
            "border bg-card text-card-foreground shadow-sm",
          role === "user" && "bg-primary text-primary-foreground",
          role === "status" &&
            "max-w-full bg-transparent px-2 py-1 text-center text-xs italic text-muted-foreground",
          role === "error" &&
            "border border-destructive/50 bg-destructive/10 text-destructive",
        )}
      >
        <div className="flex items-start gap-2">
          {role === "assistant" && (
            <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-primary" />
          )}
          {role === "error" && (
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          )}
          <span className="whitespace-pre-wrap">{text}</span>
        </div>

        {actions && actions.length > 0 && role !== "status" && (
          <div className="flex flex-wrap gap-2 pt-1">
            {actions.map((action) => (
              <Button
                key={action.label}
                variant="secondary"
                size="sm"
                onClick={action.onClick}
              >
                {action.label}
              </Button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
