import { ScrollArea } from "@/components/ui/scroll-area";
import { ChatMessage } from "./chat-message";
import { ChatComposer } from "./chat-composer";
import type { Message } from "@/hooks/useChat";

export interface ChatContainerProps {
  messages: Message[];
  onSend: (text: string) => void;
  disabled?: boolean;
  quickReplies?: string[];
  onQuickReply?: (text: string) => void;
  placeholder?: string;
}

export function ChatContainer({
  messages,
  onSend,
  disabled,
  quickReplies,
  onQuickReply,
  placeholder,
}: ChatContainerProps) {
  return (
    <div className="flex h-full flex-col">
      <ScrollArea className="flex-1 p-4">
        <div className="flex flex-col gap-3">
          {messages.map((message) => (
            <ChatMessage
              key={message.id}
              role={message.role}
              text={message.text}
              actions={message.actions}
            />
          ))}
        </div>
      </ScrollArea>

      <ChatComposer
        onSend={onSend}
        disabled={disabled}
        quickReplies={quickReplies}
        onQuickReply={onQuickReply}
        placeholder={placeholder}
      />
    </div>
  );
}
