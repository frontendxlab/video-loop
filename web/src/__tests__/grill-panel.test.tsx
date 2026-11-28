import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { GrillPanel } from "@/components/create-flow/grill-panel";
import type { GrillResult } from "@/contracts/create";

const MOCK_RESULT: GrillResult = {
  refinedPrompt: "Create modern tech explainer about quantum computing",
  suggestedScenes: [
    { kind: "title", title: "Quantum Intro", description: "Opening title", reasoning: "Hook viewer" },
    { kind: "diagram", title: "Qubit Basics", description: "Qubit diagram", reasoning: "Core concept" },
  ],
  suggestedTemplates: [],
  missingDetails: ["Target audience"],
  confidence: 0.85,
};

describe("GrillPanel", () => {
  it("shows placeholder when idle", () => {
    render(<GrillPanel result={null} loading={false} />);
    expect(screen.getByText("Submit a prompt to see grill results")).toBeInTheDocument();
  });

  it("shows loading skeleton when loading (idle mode)", () => {
    const { container } = render(<GrillPanel result={null} loading={true} />);
    const skeletons = container.querySelectorAll(".animate-pulse");
    expect(skeletons.length).toBeGreaterThan(0);
  });

  it("shows confidence badge when result provided", () => {
    render(<GrillPanel result={MOCK_RESULT} loading={false} />);
    expect(screen.getByText("85% confidence")).toBeInTheDocument();
  });

  it("shows refined prompt when result provided", () => {
    render(<GrillPanel result={MOCK_RESULT} loading={false} />);
    expect(screen.getByText("Create modern tech explainer about quantum computing")).toBeInTheDocument();
  });

  it("shows suggested scene count", () => {
    render(<GrillPanel result={MOCK_RESULT} loading={false} />);
    expect(screen.getByText(/Suggested scenes/)).toBeInTheDocument();
  });

  it("shows missing details count", () => {
    render(<GrillPanel result={MOCK_RESULT} loading={false} />);
    expect(screen.getByText(/Missing details/)).toBeInTheDocument();
  });

  // ── Conversation mode ──

  it("conversation mode shows input and send/done buttons", () => {
    render(
      <GrillPanel
        result={null}
        loading={false}
        conversationMode={true}
        messages={[]}
        currentQuestion="What style?"
        onSendAnswer={vi.fn()}
      />,
    );
    expect(screen.getByPlaceholderText("Type your answer...")).toBeInTheDocument();
    const buttons = screen.getAllByRole("button");
    // Send icon button + Done button
    expect(buttons.length).toBe(2);
    expect(screen.getByText("Done")).toBeInTheDocument();
  });

  it("conversation mode renders messages", () => {
    render(
      <GrillPanel
        result={null}
        loading={false}
        conversationMode={true}
        messages={[
          { role: "assistant" as const, text: "What style?" },
          { role: "user" as const, text: "Modern" },
        ]}
        currentQuestion="Any colors?"
        onSendAnswer={vi.fn()}
      />,
    );
    expect(screen.getByText("What style?")).toBeInTheDocument();
    expect(screen.getByText("Modern")).toBeInTheDocument();
  });

  it("conversation mode does not duplicate currentQuestion (only in messages)", () => {
    const messages = [
      { role: "assistant" as const, text: "What style?" },
      { role: "user" as const, text: "Modern" },
    ];
    render(
      <GrillPanel
        result={null}
        loading={false}
        conversationMode={true}
        messages={messages}
        currentQuestion="Any colors?"
        onSendAnswer={vi.fn()}
      />,
    );
    // "What style?" appears exactly once (in messages only, not as separate currentQuestion block)
    const styleElements = screen.getAllByText("What style?");
    expect(styleElements.length).toBe(1);
    // "Any colors?" is the currentQuestion — should NOT be rendered as separate block
    // currentQuestion is only tracked internally, not rendered as a duplicate bubble
    expect(screen.queryByText("Any colors?")).not.toBeInTheDocument();
  });

  it("conversation mode calls onSendAnswer on send", () => {
    const onSend = vi.fn();
    render(
      <GrillPanel
        result={null}
        loading={false}
        conversationMode={true}
        messages={[]}
        currentQuestion="What style?"
        onSendAnswer={onSend}
      />,
    );
    const input = screen.getByPlaceholderText("Type your answer...");
    fireEvent.change(input, { target: { value: "Modern" } });
    // Send button is the first button (icon-only), Done is second
    const buttons = screen.getAllByRole("button");
    fireEvent.click(buttons[0]); // Send button
    expect(onSend).toHaveBeenCalledWith("Modern", false);
  });

  it("conversation mode calls onSendAnswer on done", () => {
    const onSend = vi.fn();
    render(
      <GrillPanel
        result={null}
        loading={false}
        conversationMode={true}
        messages={[]}
        currentQuestion="What style?"
        onSendAnswer={onSend}
      />,
    );
    const input = screen.getByPlaceholderText("Type your answer...");
    fireEvent.change(input, { target: { value: "Modern" } });
    fireEvent.click(screen.getByText("Done"));
    expect(onSend).toHaveBeenCalledWith("Modern", true);
  });

  it("conversation mode hides input when loading", () => {
    render(
      <GrillPanel
        result={null}
        loading={true}
        conversationMode={true}
        messages={[]}
        currentQuestion="What style?"
        onSendAnswer={vi.fn()}
      />,
    );
    expect(screen.queryByPlaceholderText("Type your answer...")).not.toBeInTheDocument();
    expect(screen.getByText("Processing...")).toBeInTheDocument();
  });

  // ── Completed conversation (result + messages visible) ──

  it("keeps conversation visible when result provided with messages", () => {
    render(
      <GrillPanel
        result={MOCK_RESULT}
        loading={false}
        conversationMode={false}
        messages={[
          { role: "assistant" as const, text: "What style?" },
          { role: "user" as const, text: "Modern" },
        ]}
      />,
    );
    // Messages still visible after completion
    expect(screen.getByText("What style?")).toBeInTheDocument();
    expect(screen.getByText("Modern")).toBeInTheDocument();
    // Completion indicator visible
    expect(screen.getByText("Grill complete")).toBeInTheDocument();
    // Result also visible
    expect(screen.getByText("85% confidence")).toBeInTheDocument();
  });
});
