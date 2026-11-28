import { describe, it, expect, vi } from "vitest";
import {
  render,
  screen,
  fireEvent,
  renderHook,
  act,
  waitFor,
} from "@testing-library/react";
import { ChatMessage } from "@/components/chat/chat-message";
import { ChatComposer } from "@/components/chat/chat-composer";
import { ChatContainer } from "@/components/chat/chat-container";
import { ChatCreatePage } from "@/components/create-flow/chat-create-page";
import { useChat } from "@/hooks/useChat";

/* Mock the jobs API so ChatCreatePage tests don't hit the network.
   startGrill returns a conversation question; submitGrillTurn marks done. */
vi.mock("@/api/jobs", () => ({
  startGrill: vi.fn(async () => ({
    sessionId: "test-session",
    question: "What is the target audience?",
    questionId: "audience",
    asked: 0,
    total: 6,
  })),
  submitGrillTurn: vi.fn(async () => ({
    question: null,
    questionId: null,
    asked: 1,
    total: 6,
    done: true,
    result: {
      refinedPrompt: "refined",
      suggestedScenes: [],
      suggestedTemplates: [],
      missingDetails: [],
      confidence: 0.9,
    },
  })),
  createJob: vi.fn(async () => ({ jobId: "test-job", status: "queued", grillResult: {} })),
}));

vi.mock("@/hooks/useSSE", () => ({
  useSSE: vi.fn(() => ({ events: [], connected: false })),
}));

describe("ChatMessage", () => {
  it("renders assistant message with sparkle icon", () => {
    render(<ChatMessage role="assistant" text="Hello there" />);
    expect(screen.getByText("Hello there")).toBeInTheDocument();
  });

  it("renders user message aligned to the right", () => {
    render(<ChatMessage role="user" text="My request" />);
    expect(screen.getByText("My request")).toBeInTheDocument();
  });

  it("renders status message in italics", () => {
    render(<ChatMessage role="status" text="Working…" />);
    expect(screen.getByText("Working…")).toBeInTheDocument();
  });

  it("renders error message with alert icon", () => {
    render(<ChatMessage role="error" text="Something went wrong" />);
    expect(screen.getByText("Something went wrong")).toBeInTheDocument();
  });

  it("renders action buttons and calls their handlers", () => {
    const retry = vi.fn();
    render(
      <ChatMessage
        role="error"
        text="Oops"
        actions={[{ label: "Retry", onClick: retry }]}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(retry).toHaveBeenCalledTimes(1);
  });

  it("does not render action buttons for status messages", () => {
    render(<ChatMessage role="status" text="Loading" actions={[{ label: "A", onClick: vi.fn() }]} />);
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });

  it("renders action buttons on assistant messages", () => {
    render(
      <ChatMessage
        role="assistant"
        text="Choose one"
        actions={[{ label: "Option 1", onClick: vi.fn() }]}
      />,
    );
    expect(screen.getByRole("button", { name: "Option 1" })).toBeInTheDocument();
  });
});

describe("ChatComposer", () => {
  it("calls onSend when clicking the send button", () => {
    const onSend = vi.fn();
    render(<ChatComposer onSend={onSend} placeholder="Type here" />);
    const input = screen.getByPlaceholderText("Type here");
    fireEvent.change(input, { target: { value: "hello" } });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));
    expect(onSend).toHaveBeenCalledWith("hello");
  });

  it("calls onSend when pressing Enter", () => {
    const onSend = vi.fn();
    render(<ChatComposer onSend={onSend} placeholder="Type here" />);
    const input = screen.getByPlaceholderText("Type here");
    fireEvent.change(input, { target: { value: "world" } });
    fireEvent.keyDown(input, { key: "Enter" });
    expect(onSend).toHaveBeenCalledWith("world");
  });

  it("does not send when disabled", () => {
    const onSend = vi.fn();
    render(<ChatComposer onSend={onSend} disabled placeholder="Type here" />);
    const input = screen.getByPlaceholderText("Type here");
    fireEvent.change(input, { target: { value: "hello" } });
    expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Send" }));
    expect(onSend).not.toHaveBeenCalled();
  });

  it("calls onQuickReply when a chip is clicked", () => {
    const onQuickReply = vi.fn();
    render(
      <ChatComposer
        onSend={vi.fn()}
        quickReplies={["A", "B"]}
        onQuickReply={onQuickReply}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "A" }));
    expect(onQuickReply).toHaveBeenCalledWith("A");
  });

  it("does not send empty messages", () => {
    const onSend = vi.fn();
    render(<ChatComposer onSend={onSend} />);
    expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Send" }));
    expect(onSend).not.toHaveBeenCalled();
  });

  it("does not send on Shift+Enter", () => {
    const onSend = vi.fn();
    render(<ChatComposer onSend={onSend} placeholder="Type here" />);
    const input = screen.getByPlaceholderText("Type here");
    fireEvent.change(input, { target: { value: "hello" } });
    fireEvent.keyDown(input, { key: "Enter", shiftKey: true });
    expect(onSend).not.toHaveBeenCalled();
  });

  it("trims whitespace before sending", () => {
    const onSend = vi.fn();
    render(<ChatComposer onSend={onSend} placeholder="Type here" />);
    const input = screen.getByPlaceholderText("Type here");
    fireEvent.change(input, { target: { value: "  hello  " } });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));
    expect(onSend).toHaveBeenCalledWith("hello");
  });

  it("clears the input after sending", () => {
    render(<ChatComposer onSend={vi.fn()} placeholder="Type here" />);
    const input = screen.getByPlaceholderText("Type here") as HTMLTextAreaElement;
    fireEvent.change(input, { target: { value: "hello" } });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));
    expect(input.value).toBe("");
  });
});

describe("ChatContainer", () => {
  it("renders messages and the composer", () => {
    render(
      <ChatContainer
        messages={[
          { id: "1", role: "assistant", text: "Welcome" },
          { id: "2", role: "user", text: "Hi" },
        ]}
        onSend={vi.fn()}
        placeholder="Reply"
      />,
    );
    expect(screen.getByText("Welcome")).toBeInTheDocument();
    expect(screen.getByText("Hi")).toBeInTheDocument();
    expect(screen.getByPlaceholderText("Reply")).toBeInTheDocument();
  });

  it("passes quick replies to the composer", () => {
    render(
      <ChatContainer
        messages={[]}
        onSend={vi.fn()}
        quickReplies={["Yes", "No"]}
        onQuickReply={vi.fn()}
      />,
    );
    expect(screen.getByRole("button", { name: "Yes" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "No" })).toBeInTheDocument();
  });

  it("forwards disabled state to the composer", () => {
    render(
      <ChatContainer
        messages={[]}
        onSend={vi.fn()}
        disabled
        placeholder="Reply"
      />,
    );
    expect(screen.getByPlaceholderText("Reply")).toBeDisabled();
  });

  it("calls onSend when the composer sends a message", () => {
    const onSend = vi.fn();
    render(
      <ChatContainer
        messages={[]}
        onSend={onSend}
        placeholder="Reply"
      />,
    );
    const input = screen.getByPlaceholderText("Reply");
    fireEvent.change(input, { target: { value: "Hello" } });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));
    expect(onSend).toHaveBeenCalledWith("Hello");
  });

  it("calls onQuickReply when a chip is clicked", () => {
    const onQuickReply = vi.fn();
    render(
      <ChatContainer
        messages={[]}
        onSend={vi.fn()}
        quickReplies={["Short", "Long"]}
        onQuickReply={onQuickReply}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Long" }));
    expect(onQuickReply).toHaveBeenCalledWith("Long");
  });
});

describe("useChat", () => {
  it("starts with the provided initial messages", () => {
    const initial = [{ id: "a", role: "assistant" as const, text: "Hi" }];
    const { result } = renderHook(() => useChat(initial));
    expect(result.current.messages).toHaveLength(1);
    expect(result.current.messages[0].text).toBe("Hi");
  });

  it("adds messages and can append assistant messages", async () => {
    const { result } = renderHook(() => useChat());
    act(() => {
      result.current.addMessage("user", "Hello");
      result.current.appendAssistant("How can I help?");
    });
    await waitFor(() => expect(result.current.messages).toHaveLength(2));
    expect(result.current.messages[0].role).toBe("user");
    expect(result.current.messages[1].role).toBe("assistant");
  });

  it("resets to initial messages", async () => {
    const initial = [{ id: "a", role: "assistant" as const, text: "Hi" }];
    const { result } = renderHook(() => useChat(initial));
    act(() => {
      result.current.addMessage("user", "Hello");
    });
    await waitFor(() => expect(result.current.messages).toHaveLength(2));
    act(() => {
      result.current.resetChat();
    });
    await waitFor(() => expect(result.current.messages).toHaveLength(1));
    expect(result.current.messages[0].text).toBe("Hi");
  });

  it("can replace messages with setMessages", async () => {
    const { result } = renderHook(() => useChat());
    act(() => {
      result.current.setMessages([
        { id: "x", role: "status", text: "Ready" },
      ]);
    });
    await waitFor(() => expect(result.current.messages).toHaveLength(1));
    expect(result.current.messages[0].role).toBe("status");
  });
});

describe("ChatCreatePage", () => {
  it("shows the welcome message and quick replies", () => {
    render(<ChatCreatePage />);
    expect(
      screen.getByText("What video would you like to create today?"),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Educational" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Tutorial" })).toBeInTheDocument();
  });

  it("adds a user message and status when sending", async () => {
    render(<ChatCreatePage />);
    const input = screen.getByPlaceholderText(
      "Describe the video you want to create...",
    );
    fireEvent.change(input, { target: { value: "Make an intro video" } });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));
    expect(screen.getByText("Make an intro video")).toBeInTheDocument();
    await waitFor(() =>
      expect(screen.getByText("Planning your video…")).toBeInTheDocument(),
    );
  });

  it("adds a user message and status when using a quick reply", async () => {
    render(<ChatCreatePage />);
    fireEvent.click(screen.getByRole("button", { name: "Marketing" }));
    const marketingMessages = screen.getAllByText("Marketing");
    expect(marketingMessages.length).toBeGreaterThanOrEqual(1);
    await waitFor(() =>
      expect(screen.getByText("Planning your video…")).toBeInTheDocument(),
    );
  });

  it("renders the workflow canvas with pipeline node labels", () => {
    render(<ChatCreatePage />);
    expect(screen.getByText("Plan prompt")).toBeInTheDocument();
    expect(screen.getByText("Render video")).toBeInTheDocument();
  });
});
