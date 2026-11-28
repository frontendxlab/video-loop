import { CheckCircle2, Circle } from "lucide-react";
import { cn } from "@/lib/utils";

export interface McqOption {
  id: string;
  label: string;
  description?: string;
}

export interface McqChatPanelProps {
  question: string;
  options: McqOption[];
  questionNumber?: number;
  totalQuestions?: number;
  selectedId?: string | null;
  disabled?: boolean;
  onSelect: (option: McqOption) => void;
}

/**
 * MCQ-style chat panel: shows the current grill question and a set of
 * clickable option cards. The user picks one (no free text). The selected
 * option is passed to onSelect, which feeds into the existing
 * submitGrillTurn call in chat-create-page. Modelled on the option-card
 * pattern from frontendcore/apps/prd/web/src/components/CategoryPicker.
 */
export function McqChatPanel({
  question,
  options,
  questionNumber,
  totalQuestions,
  selectedId,
  disabled,
  onSelect,
}: McqChatPanelProps) {
  return (
    <div className="flex flex-col gap-3 p-4">
      <div className="flex items-center justify-between text-xs text-muted-foreground">
        <span>
          Question {questionNumber ?? "?"} of {totalQuestions ?? "?"}
        </span>
        <span>Pick an option</span>
      </div>
      <p className="text-sm font-medium leading-snug text-foreground">{question}</p>
      <div className="flex flex-col gap-2">
        {options.map((opt) => {
          const isSelected = selectedId === opt.id;
          const isDisabled = !!disabled && !isSelected;
          return (
            <button
              key={opt.id}
              type="button"
              disabled={isDisabled}
              onClick={() => onSelect(opt)}
              data-testid={`mcq-option-${opt.id}`}
              className={cn(
                "group flex w-full items-start gap-3 rounded-lg border bg-card p-3 text-left text-sm shadow-sm transition-colors",
                "hover:border-primary/50 hover:bg-primary/5 focus:outline-none focus-visible:ring-2 focus-visible:ring-primary/40",
                isSelected && "border-primary bg-primary/10",
                isDisabled && "cursor-not-allowed opacity-60",
              )}
            >
              {isSelected ? (
                <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-primary" />
              ) : (
                <Circle className="mt-0.5 h-5 w-5 shrink-0 text-muted-foreground" />
              )}
              <div className="flex flex-col">
                <span className="font-medium text-foreground">{opt.label}</span>
                {opt.description ? (
                  <span className="mt-0.5 text-xs text-muted-foreground">
                    {opt.description}
                  </span>
                ) : null}
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}
