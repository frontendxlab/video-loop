import { createFileRoute } from "@tanstack/react-router";
import { ChatCreatePage } from "@/components/create-flow/chat-create-page";

export const Route = createFileRoute("/create/")({
  component: ChatCreatePage,
});
