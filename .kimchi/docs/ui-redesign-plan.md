# VideoForge Web UI Redesign — Chat-First Plan

## Goal
Transform the current form-heavy, multi-card Create page into a single-screen, chat-first experience where every user interaction flows through a chat widget. The right side shows a live, infinite/canva-style workflow canvas. All AI/engine configuration moves to a Settings modal/page hidden behind a gear icon.

## Inspiration
- ChatGPT / Claude style persistent chat on the left.
- n8n / ComfyUI style node canvas on the right.
- One primary action: type and send.

## Layout

```
┌──────────────────────────────────────────────────────────────────────────────┐
│  Logo (optional)                                    [Jobs] [Settings ⚙]      │  Topbar (minimal)
├──────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌──────────────────────────────┐  ┌──────────────────────────────────────┐ │
│  │                              │  │                                      │ │
│  │  💬 Chat                     │  │  🌊 Workflow Canvas                  │ │
│  │                              │  │  (infinite / auto-fit flow)          │ │
│  │  Assistant: What would you   │  │                                      │ │
│  │  like to create today?       │  │   ┌─────────┐    ┌─────────┐        │ │
│  │                              │  │   │  Grill  │───▶│  Plan   │        │ │
│  │  User: Explain Docker...     │  │   └────┬────┘    └────┬────┘        │ │
│  │                              │  │        │              │              │ │
│  │  Assistant: Quick questions: │  │        ▼              ▼              │ │
│  │  - Target audience?          │  │   ┌─────────┐    ┌─────────┐        │ │
│  │  - Duration?                 │  │   │  TTS    │───▶│ Render  │        │ │
│  │                              │  │   └─────────┘    └────┬────┘        │ │
│  │  [input] [send]              │  │                       │              │ │
│  │                              │  │                       ▼              │ │
│  │                              │  │                  ┌─────────┐         │ │
│  │                              │  │                  │  Done   │         │ │
│  │                              │  │                  └─────────┘         │ │
│  └──────────────────────────────┘  └──────────────────────────────────────┘ │
│                                                                              │
└──────────────────────────────────────────────────────────────────────────────┘
```

### Breakdown
- **Topbar**: remove sidebar; keep a minimal topbar with:
  - Logo + app name.
  - Status indicator.
  - Icon button to `/jobs` (list of past videos).
  - Gear icon that opens `/settings` in a modal overlay (or navigates to `/settings` if modal is too much for v1).
- **Left pane (chat)**: fixed width ~420 px (responsive: full width on mobile, collapsible).
  - Scrollable message list.
  - Message types: `assistant`, `user`, `status`, `error`.
  - Quick-reply chips when the assistant asks a multiple-choice question.
  - Composer at bottom with text input, send button, and a subtle "New video" reset.
- **Right pane (workflow canvas)**: flexes to fill remaining width.
  - Auto-layout of pipeline nodes: Grill → Plan → TTS → Render → Review → Done.
  - Nodes show status (idle / active / completed / failed) with animated pulse when active.
  - Edges connect nodes in a left-to-right flow.
  - When a job is created, the canvas zooms/focuses on the running node and shows a mini log tail.
  - Canvas can be a custom SVG/absolute layout (no external canvas library to keep build simple).

## Behavior

1. **Landing state**
   - Chat shows a friendly assistant welcome: "What video would you like to create today?"
   - Canvas shows a faint preview of the default pipeline flow (all nodes idle).
   - Composer is focused.

2. **User sends a prompt**
   - Message appears in chat.
   - POST `/api/jobs/grill/start`.
   - Canvas node `Grill` becomes active.
   - Assistant message types out the first clarification question or, if no questions, says "Got it — planning your scenes now."

3. **Multi-turn grill**
   - User answers via text or quick chips.
   - POST `/api/jobs/grill/turn`.
   - Each answer adds to the chat thread.
   - When `done`, the assistant summarizes: "I'll create a 3-minute educational video with code and diagram scenes."
   - `Grill` node completes, `Plan` node activates, shows planned scene count.

4. **Job creation**
   - POST `/api/jobs` with `grillSessionId`.
   - Assistant: "Your video is rendering. You can watch the pipeline on the right."
   - Connect to `/api/jobs/{jobId}/progress` SSE.
   - Canvas nodes update in real time based on SSE `job.stage` events.
   - When `job.completed` arrives, assistant shares the result card with a play/download link.

5. **Errors**
   - Show a red assistant message with a plain-English explanation.
   - Highlight failing node in canvas.
   - Offer a retry chip.

## Settings
- Remove provider/model/retry/review controls from Create page.
- Keep existing `/settings` page but open it from the gear icon.
- Optional: convert `/settings` into a full-screen modal reachable from any page.

## Routes
- `/` redirect to `/create`.
- `/create` hosts the new chat-first page.
- `/jobs` remains as a lightweight history list.
- `/jobs/$jobId` remains for deep-linking a specific job (but we may later embed a slim version in the canvas).
- `/settings` kept for direct navigation; also opened as modal from gear.

## Components to build/modify

### New
- `web/src/components/chat/chat-container.tsx` — scrollable message list + composer.
- `web/src/components/chat/chat-message.tsx` — assistant/user/status/error bubbles.
- `web/src/components/chat/chat-composer.tsx` — input + send + quick chips.
- `web/src/components/workflow/workflow-canvas.tsx` — SVG/absolute node graph.
- `web/src/components/workflow/workflow-node.tsx` — single pipeline node.
- `web/src/components/layout/app-shell.tsx` — new root layout without sidebar, with gear/jobs icons.
- `web/src/hooks/useChat.ts` — chat message state and grill/job orchestration.

### Modify
- `web/src/routes/__root.tsx` — swap Sidebar/Topbar for AppShell.
- `web/src/routes/create/index.tsx` — replace `CreatePage` with `ChatCreatePage`.
- `web/src/components/create-flow/create-page.tsx` — either delete or keep as legacy; new page is separate component.
- `web/src/components/topbar.tsx` — simplify to AppShell topbar.
- `web/src/components/sidebar.tsx` — remove or repurpose as a thin dock.

## State management
- `ChatMessage[]` in `useChat` hook.
- `pipelineStatus`: map of node id → `idle | running | completed | failed`.
- `activeJobId`: current rendering job id for SSE.
- SSE events feed both chat status messages and canvas node updates.

## API surface (already exists)
- `POST /api/jobs/grill/start`
- `POST /api/jobs/grill/turn`
- `POST /api/jobs`
- `GET /api/jobs/{jobId}/progress` (SSE)
- `GET /api/jobs` and `GET /api/jobs/{jobId}` already used elsewhere.

## Styling
- Tailwind CSS v4; reuse existing `components/ui/*` primitives.
- Dark-friendly default palette already in place.
- Canvas nodes: `bg-card`, `border`, `rounded-xl`, shadow on active.
- Active node: ring + subtle pulse.

## Acceptance criteria
1. `pnpm build` (tsc + vite build) passes with no new TS errors.
2. `pnpm test` passes (existing tests; add minimal smoke test if time permits).
3. `/create` shows chat + canvas side by side on desktop and stacked on mobile.
4. Typing a prompt and sending triggers grill flow; assistant questions appear as chat messages.
5. Canvas nodes animate through Grill/Plan/TTS/Render/Review/Done as a job runs.
6. Gear icon opens Settings; provider/model/retry/review controls no longer appear on Create.
7. No UI jargon shown to the user (no "grill", "subagent", "scene node" in visible copy; use friendly terms like "planning your video", "scenes", "rendering").

## Chunking for implementation
1. **Layout shell + routing** (simple) — `app-shell.tsx`, update `__root.tsx`, update `topbar.tsx`, redirect `/` → `/create`.
2. **Chat UI primitives** (simple) — `chat-message.tsx`, `chat-composer.tsx`, `chat-container.tsx`, `useChat.ts` skeleton.
3. **Workflow canvas** (medium) — `workflow-node.tsx`, `workflow-canvas.tsx`, node layout + status animation.
4. **Chat orchestration** (medium) — wire `useChat` to grill API, handle multi-turn, job creation, SSE, status messages.
5. **Settings cleanup** (simple) — remove options from Create page, ensure gear opens Settings modal/page.
6. **Build + test verification** (simple) — run `pnpm build` and `pnpm test`.

## Notes
- Keep external dependencies minimal; we already have `@tanstack/react-router`, `lucide-react`, Radix UI, Tailwind.
- Do not introduce a heavy canvas library; absolute/SVG layout is enough for v1.
- Preserve existing settings page logic; only change how it is reached.
