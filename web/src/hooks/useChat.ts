import { useCallback, useState } from "react";

export type MessageRole = "assistant" | "user" | "status" | "error";

export interface MessageAction {
  label: string;
  onClick: () => void;
}

export interface Message {
  id: string;
  role: MessageRole;
  text: string;
  actions?: MessageAction[];
}

function createId(): string {
  return `${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

export function useChat(initialMessages: Message[] = []) {
  const [messages, setMessages] = useState<Message[]>(initialMessages);

  const addMessage = useCallback(
    (role: MessageRole, text: string, actions?: MessageAction[]) => {
      setMessages((prev) => [
        ...prev,
        { id: createId(), role, text, actions },
      ]);
    },
    [],
  );

  const appendAssistant = useCallback(
    (text: string, actions?: MessageAction[]) =>
      addMessage("assistant", text, actions),
    [addMessage],
  );

  const updateMessage = useCallback(
    (id: string, updates: Partial<Omit<Message, "id">>) => {
      setMessages((prev) =>
        prev.map((m) => (m.id === id ? { ...m, ...updates } : m)),
      );
    },
    [],
  );

  const resetChat = useCallback(() => {
    setMessages(initialMessages);
  }, [initialMessages]);

  return {
    messages,
    setMessages,
    addMessage,
    appendAssistant,
    updateMessage,
    resetChat,
  } as const;
}
