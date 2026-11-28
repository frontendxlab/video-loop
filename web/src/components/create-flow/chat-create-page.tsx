import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Sparkles } from "lucide-react";
import { ChatContainer } from "@/components/chat/chat-container";
import { McqChatPanel, type McqOption } from "@/components/create-flow/mcq-chat-panel";
import { FlowJobCanvas } from "@/components/flow-job-canvas";
import { useChat } from "@/hooks/useChat";
import { useSSE } from "@/hooks/useSSE";
import { startGrill, submitGrillTurn, createJob } from "@/api/jobs";
import { DEFAULT_OPTIONS } from "@/contracts/create";
import type { WorkflowNodeStatus } from "@/components/workflow/workflow-node";
import type { SSEEvent } from "@/types/sse";

const WELCOME_MESSAGE = {
  id: "welcome",
  role: "assistant" as const,
  text: "What video would you like to create today?",
};

const WELCOME_QUICK_REPLIES = ["Educational", "Marketing", "Tutorial"];

// Option sets for the deterministic griller's questionIds, so the MCQ chat
// panel always has sensible suggestions to offer (no free text required).
// Falls back to generic Yes/No/Other if a questionId isn't recognised.
const MCQ_OPTIONS: Record<string, { id: string; label: string; description?: string }[]> = {
  audience: [
    { id: "beginners", label: "Beginners", description: "New to the topic, needs context" },
    { id: "intermediate", label: "Intermediate", description: "Familiar with basics, wants depth" },
    { id: "advanced", label: "Advanced / pros", description: "Experienced practitioners" },
    { id: "mixed", label: "Mixed audience", description: "All levels in one" },
  ],
  duration: [
    { id: "30s", label: "30 seconds", description: "Quick teaser" },
    { id: "2min", label: "2 minutes", description: "Short explainer" },
    { id: "5min", label: "5 minutes", description: "Standard tutorial" },
    { id: "10min", label: "10 minutes", description: "Deep dive" },
  ],
  style: [
    { id: "professional", label: "Professional", description: "Polished, corporate" },
    { id: "educational", label: "Educational", description: "Clear, instructive" },
    { id: "casual", label: "Casual", description: "Friendly, relaxed" },
    { id: "humorous", label: "Humorous", description: "Fun, witty" },
  ],
  message: [
    { id: "learn", label: "Learn a concept", description: "Explain a new idea" },
    { id: "howto", label: "How-to guide", description: "Step-by-step instructions" },
    { id: "overview", label: "Overview / intro", description: "High-level summary" },
    { id: "review", label: "Review / recap", description: "Summarise what was covered" },
  ],
  examples: [
    { id: "yes_code", label: "Yes — include code", description: "Show real examples" },
    { id: "yes_diagram", label: "Yes — include diagrams", description: "Visual aids" },
    { id: "yes_both", label: "Yes — both", description: "Code + diagrams" },
    { id: "no", label: "No, concepts only", description: "Keep it abstract" },
  ],
  scenes: [
    { id: "code", label: "Code", description: "Live code walkthrough" },
    { id: "diagram", label: "Diagram", description: "Architecture / flow" },
    { id: "chart", label: "Chart", description: "Data visualisation" },
    { id: "comparison", label: "Comparison", description: "Side-by-side" },
  ],
};
const MCQ_FALLBACK_OPTIONS = [
  { id: "yes", label: "Yes" },
  { id: "no", label: "No" },
  { id: "skip", label: "Skip this question" },
];

const PIPELINE_NODES = [
  { id: "grill", label: "Plan prompt" },
  { id: "plan", label: "Plan scenes" },
  { id: "tts", label: "Generate audio" },
  { id: "render", label: "Render video" },
  { id: "review", label: "Review quality" },
  { id: "done", label: "Done" },
];

const STAGE_TO_NODE: Record<string, string> = {
  grill: "grill",
  plan: "plan",
  director: "plan",
  tts: "tts",
  timing: "tts",
  render: "render",
  review: "review",
  repair: "review",
  assemble: "render",
  report: "done",
  done: "done",
};

const STAGE_CHAT_MESSAGE: Record<string, string> = {
  plan: "Planning your scenes…",
  tts: "Generating narration…",
  timing: "Syncing timing…",
  render: "Rendering your video…",
  review: "Reviewing quality…",
  done: "Done!",
};

type Phase = "idle" | "grilling" | "grilled" | "creating" | "rendering" | "completed" | "failed";

function initialPipeline(): Record<string, WorkflowNodeStatus> {
  return Object.fromEntries(PIPELINE_NODES.map((n) => [n.id, "idle"]));
}

export function ChatCreatePage() {
  const { messages, addMessage } = useChat([WELCOME_MESSAGE]);
  const [phase, setPhase] = useState<Phase>("idle");
  const [grillInFlight, setGrillInFlight] = useState(false);
  const [prompt, setPrompt] = useState<string>("");
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [currentQuestion, setCurrentQuestion] = useState<string | null>(null);
  const [pipelineStatus, setPipelineStatus] = useState<Record<string, WorkflowNodeStatus>>(initialPipeline);
  const [currentStage, setCurrentStage] = useState<string | null>(null);
  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [videoPath, setVideoPath] = useState<string | null>(null);
  const [errorNodeId, setErrorNodeId] = useState<string | null>(null);

  const { events } = useSSE(activeJobId ?? undefined, { enabled: !!activeJobId });

  const workflowNodes: WorkflowCanvasNode[] = useMemo(
    () =>
      PIPELINE_NODES.map((node) => ({
        ...node,
        status: pipelineStatus[node.id] ?? "idle",
      })),
    [pipelineStatus],
  );

  const activeNodeId = useMemo(() => {
    if (errorNodeId) return errorNodeId;
    if (currentStage && STAGE_TO_NODE[currentStage]) {
      return STAGE_TO_NODE[currentStage];
    }
    if (phase === "grilling") return "grill";
    return undefined;
  }, [currentStage, errorNodeId, phase]);

  const updateNodeStatus = useCallback(
    (stage: string, status: WorkflowNodeStatus, detail?: string) => {
      const nodeId = STAGE_TO_NODE[stage];
      if (!nodeId) return;
      setPipelineStatus((prev) => {
        const next = { ...prev, [nodeId]: status };
        if (detail) {
          // detail is not stored in status record; could be extended later
        }
        return next;
      });
    },
    [],
  );

  const markPreviousCompleted = useCallback(
    (activeNodeId: string) => {
      const index = PIPELINE_NODES.findIndex((n) => n.id === activeNodeId);
      if (index <= 0) return;
      setPipelineStatus((prev) => {
        const next = { ...prev };
        for (let i = 0; i < index; i++) {
          if (next[PIPELINE_NODES[i].id] !== "failed") {
            next[PIPELINE_NODES[i].id] = "completed";
          }
        }
        return next;
      });
    },
    [],
  );

  const finalizeGrill = useCallback(
    async (grillSessionId: string, currentPrompt: string) => {
      setPhase("creating");
      addMessage("status", "Creating your video job…");
      try {
        const response = await createJob(
          currentPrompt,
          DEFAULT_OPTIONS,
          undefined,
          undefined,
          grillSessionId,
        );
        setActiveJobId(response.jobId);
        setPhase("rendering");
        addMessage("status", "Your video is rendering…");
        updateNodeStatus("plan", "completed");
        updateNodeStatus("tts", "running");
        setCurrentStage("tts");
      } catch (err) {
        const message = err instanceof Error ? err.message : "Could not start rendering.";
        setPhase("failed");
        addMessage("error", `Something went wrong starting your video: ${message}`);
      }
    },
    [addMessage, updateNodeStatus],
  );

  const handleTurnResponse = useCallback(
    async (turn: {
      question: string | null;
      questionId: string | null;
      asked: number;
      total: number;
      done: boolean;
      result: import("@/contracts/create").GrillResult | null;
    }) => {
      if (turn.done && turn.result) {
        setPhase("grilled");
        setCurrentQuestion(null);
        updateNodeStatus("grill", "completed");
        updateNodeStatus("plan", "completed");
        const sceneCount = turn.result.suggestedScenes.length;
        addMessage(
          "assistant",
          `Got it — I'll create a video with ${sceneCount} scene${sceneCount === 1 ? "" : "s"}.`,
        );
        if (sessionId) {
          await finalizeGrill(sessionId, prompt);
        }
        return;
      }

      if (turn.question) {
        setCurrentQuestion(turn.question);
        setCurrentQuestionId(turn.questionId ?? null);
        addMessage("assistant", turn.question);
      } else {
        setCurrentQuestion(null);
        setCurrentQuestionId(null);
        addMessage("assistant", "Thanks — planning your scenes now.");
        updateNodeStatus("grill", "completed");
        updateNodeStatus("plan", "running");
        if (sessionId) {
          await finalizeGrill(sessionId, prompt);
        }
      }
    },
    [addMessage, finalizeGrill, prompt, sessionId, updateNodeStatus],
  );

  const handleSend = useCallback(
    async (text: string) => {
      addMessage("user", text);

      if (!sessionId) {
        setPrompt(text);
        setPhase("grilling");
        setGrillInFlight(true);
        updateNodeStatus("grill", "running");
        addMessage("status", "Planning your video…");
        try {
          const response = await startGrill(text, DEFAULT_OPTIONS);
          setSessionId(response.sessionId);
          if (response.question) {
            setCurrentQuestion(response.question);
            setCurrentQuestionId(response.questionId ?? null);
            addMessage("assistant", response.question);
          } else {
            setCurrentQuestion(null);
            setCurrentQuestionId(null);
            updateNodeStatus("grill", "completed");
            updateNodeStatus("plan", "completed");
            await finalizeGrill(response.sessionId, text);
          }
        } catch (err) {
          const message = err instanceof Error ? err.message : "Could not start planning.";
          setPhase("failed");
          updateNodeStatus("grill", "failed");
          setErrorNodeId("grill");
          addMessage("error", `Sorry, I couldn't start planning: ${message}`);
        } finally {
          setGrillInFlight(false);
        }
        return;
      }

      setPhase("grilling");
      setGrillInFlight(true);
      updateNodeStatus("grill", "running");
      try {
        const turn = await submitGrillTurn(sessionId, text, false);
        await handleTurnResponse(turn);
      } catch (err) {
        const message = err instanceof Error ? err.message : "Could not send your answer.";
        setPhase("failed");
        updateNodeStatus("grill", "failed");
        setErrorNodeId("grill");
        addMessage("error", `Sorry, I couldn't send your answer: ${message}`);
      } finally {
        setGrillInFlight(false);
      }
    },
    [addMessage, finalizeGrill, handleTurnResponse, sessionId, updateNodeStatus],
  );

  const handleQuickReply = useCallback(
    (text: string) => {
      handleSend(text);
    },
    [handleSend],
  );

  const handleRetry = useCallback(
    async (nodeId: string) => {
      if (nodeId === "grill" && prompt) {
        setErrorNodeId(null);
        await handleSend(prompt);
      }
    },
    [handleSend, prompt],
  );

  useEffect(() => {
    if (events.length === 0) return;
    const event = events[events.length - 1];
    handleSSEEvent(event);
  }, [events]);

  const handleSSEEvent = useCallback(
    (event: SSEEvent) => {
      const { type, data } = event;

      if (type === "job.stage" && "stage" in data) {
        const stage = String(data.stage);
        const nodeId = STAGE_TO_NODE[stage];
        if (nodeId) {
          setCurrentStage(stage);
          markPreviousCompleted(nodeId);
          updateNodeStatus(stage, "running");
          const statusText = STAGE_CHAT_MESSAGE[stage];
          if (statusText) {
            addMessage("status", statusText);
          }
        }
      }

      if (type === "artifact.ready" && "artifactType" in data && "path" in data) {
        const artifactType = String(data.artifactType).toLowerCase();
        if (artifactType === "video" || artifactType === "final_video") {
          setVideoPath(String(data.path));
        }
      }

      if (type === "job.completed") {
        setPhase("completed");
        setPipelineStatus((prev) =>
          Object.fromEntries(
            Object.keys(prev).map((k) => [k, k === "done" ? "completed" : prev[k]]),
          ),
        );
        updateNodeStatus("done", "completed");
        const jobId = activeJobId ?? "";
        const actions = [
          {
            label: "View job",
            onClick: () => {
              window.location.href = `/jobs/${jobId}`;
            },
          },
        ];
        if (videoPath) {
          actions.push({
            label: "Download",
            onClick: () => {
              window.location.href = videoPath;
            },
          });
        }
        addMessage(
          "assistant",
          "Your video is ready! 🎉",
          actions,
        );
      }

      if (type === "job.failed") {
        setPhase("failed");
        const error = "error" in data ? String(data.error) : "Something went wrong while rendering.";
        const failedStage = currentStage ? STAGE_TO_NODE[currentStage] : null;
        if (failedStage) {
          updateNodeStatus(currentStage!, "failed");
          setErrorNodeId(failedStage);
        }
        addMessage("error", `Rendering failed: ${error}`);
      }
    },
    [activeJobId, addMessage, currentStage, markPreviousCompleted, updateNodeStatus, videoPath],
  );

  const quickReplies = useMemo(() => {
    if (phase === "idle") return WELCOME_QUICK_REPLIES;
    return [];
  }, [phase]);

  // MCQ state: the current grill questionId drives the suggested option set.
  // Stored in a ref so handleTurnResponse can write it without re-renders
  // (it already calls setCurrentQuestion to update the visible question text).
  const [currentQuestionId, setCurrentQuestionId] = useState<string | null>(null);

  // MCQ options for the currently active question, derived from currentQuestionId.
  const mcqOptions: McqOption[] = useMemo(() => {
    if (!currentQuestionId) return [];
    return MCQ_OPTIONS[currentQuestionId] ?? MCQ_FALLBACK_OPTIONS;
  }, [currentQuestionId]);

  // Which MCQ option the user picked for the current question (shown as selected
  // until the next question arrives).
  const [pickedOptionId, setPickedOptionId] = useState<string | null>(null);

  // Whenever the current question changes (new turn), reset the picked option.
  useEffect(() => {
    setPickedOptionId(null);
  }, [currentQuestion]);

  const composerDisabled = grillInFlight || phase === "creating" || phase === "rendering";

  // Per-node detail strings: what each pipeline node is currently doing.
  // Updated as stage events arrive so the user can SEE the work happening.
  const NODE_LABELS: Record<string, string> = {
    grill: "Asking clarifying questions about your video...",
    plan: "Planning scenes and writing the script...",
    tts: "Synthesizing narration audio with pocket-tts...",
    render: "Rendering scenes with the selected engines...",
    review: "Checking quality gates (L0–L5 frame review)...",
    done: "Your video is ready!",
  };
  const nodeDetail = (id: string): string => NODE_LABELS[id] ?? "";

  // Inject detail into every workflow node so the canvas can display
  // what each step is currently doing — not just a static status colour.
  const workflowNodesWithDetail = workflowNodes.map((n) => ({
    ...n,
    detail: n.detail ?? nodeDetail(n.id),
  }));

  return (
    <div className="flex h-full w-full flex-col overflow-hidden md:flex-row">
      {/* Chat pane — full width on mobile, fixed 420px on md+ */}
      <div className="flex h-1/2 min-h-[280px] w-full flex-col border-b md:h-full md:w-[420px] md:border-b-0 md:border-r">
        {currentQuestion && mcqOptions.length > 0 ? (
          <McqChatPanel
            question={currentQuestion}
            options={mcqOptions}
            selectedId={pickedOptionId}
            disabled={composerDisabled}
            onSelect={(opt) => {
              setPickedOptionId(opt.id);
              void handleSend(opt.label);
            }}
          />
        ) : null}
        <ChatContainer
          messages={messages}
          onSend={handleSend}
          disabled={composerDisabled}
          quickReplies={currentQuestion && mcqOptions.length > 0 ? mcqOptions.map(o => o.label) : quickReplies}
          onQuickReply={handleQuickReply}
          placeholder={currentQuestion ? 'Type a custom value or pick a suggestion above…' : 'Describe the video you want to create…'}
        />
      </div>

      {/* Workflow pane — visible on all sizes, below the chat on mobile */}
      <div className="flex h-1/2 min-h-[220px] flex-1 flex-col bg-muted/30 md:h-full">
        <div className="flex items-center gap-2 border-b bg-background/50 px-4 py-3">
          <Sparkles className="h-4 w-4 text-primary" />
          <h2 className="text-sm font-medium">Workflow</h2>
          <span className="ml-auto text-xs text-muted-foreground">
            {phase === "idle"
              ? "Waiting to start"
              : phase === "creating"
                ? "Creating job…"
                : phase === "rendering"
                  ? "Rendering pipeline"
                  : phase === "completed"
                    ? "Done"
                    : phase === "failed"
                      ? "Failed"
                      : "Planning"}
          </span>
        </div>
        <div className="flex flex-1 items-center justify-center overflow-hidden p-4">
          <FlowJobCanvas
            job={{
              id: "live",
              title: workflowNodesWithDetail.find(n => n.id === "grill")?.detail ?? "Your video",
              status:
                phase === "completed"
                  ? "completed"
                  : phase === "failed"
                    ? "failed"
                    : phase === "rendering" || phase === "creating"
                      ? "running"
                      : "running",
              stage: currentStage ?? "grill",
              progressPct:
                phase === "completed"
                  ? 100
                  : phase === "failed"
                    ? 0
                    : pipelineStatus && PIPELINE_NODES
                      ? Math.round(
                          (Object.values(pipelineStatus).filter(s => s === "completed").length /
                            PIPELINE_NODES.length) *
                            100,
                        )
                      : 5,
              subagents: workflowNodesWithDetail.map(n => ({
                id: n.id,
                name: n.label,
                engine: "remotion",
                status:
                  n.status === "completed"
                    ? "completed"
                    : n.status === "failed"
                      ? "failed"
                      : n.status === "running"
                        ? "running"
                        : "pending",
                progress: n.status === "completed" ? 100 : n.status === "running" ? 50 : 0,
              })),
            } as any}
            className="max-w-full rounded-xl border bg-card/50 h-[400px]"
          />
        </div>
      </div>
    </div>
  );
}
