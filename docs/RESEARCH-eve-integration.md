# Eve.dev Integration Research for VideoForge

**Date:** 2026-07-10
**Status:** Research Complete
**Context:** Evaluate eve.dev framework for agent orchestration in VideoForge

---

## 1. Eve.dev Overview

Eve (Vercel) — filesystem-first framework for durable AI agents. TypeScript/Node.js. Each agent component lives in conventional file location. Key concepts:

| Concept | File Location | Purpose |
|---------|--------------|---------|
| Agent config | `agent/agent.ts` | Runtime config (model, name, build, compaction) |
| Instructions | `agent/instructions.md` | Always-on system prompt |
| Tools | `agent/tools/*.ts` | Typed executable integrations (Zod schemas) |
| Skills | `agent/skills/*.md` | On-demand procedures loaded via `load_skill` |
| Subagents | `agent/subagents/*.ts` | Specialist child agents with own context/sandbox |
| Hooks | `agent/hooks/*.ts` | Lifecycle/stream event subscribers |
| Channels | `agent/channels/*.ts` | Message ingress/delivery (HTTP, Slack, custom) |
| Connections | `agent/connections/*.ts` | External MCP server integrations |
| Schedules | `agent/schedules/*.ts` | Cron recurring jobs |
| Sandbox | `agent/sandbox.ts` | Isolated bash environment |
| Workspace | `agent/workspace/*` | Files seeded into sandbox per session |
| Lib | `agent/lib/*.ts` | Shared code imported by other agent files |

## 2. Eve Architecture Deep-Dive

### 2.1 Durable Execution Model

Three-level hierarchy:
- **Session** — entire long-lived conversation (video generation job)
- **Turn** — user message + response cycle (pipeline phase)
- **Step** — durable checkpoint within turn (model call + tool calls)

Key properties:
- Checkpoints after each step — crash recovery resumes from last completed step
- Steps never re-run after completion
- `"use step"` directive marks workflow function boundaries
- `getStepMetadata()` exposes attempt number for retry logic
- Default max subagent depth: 3 levels

### 2.2 Subagent Pattern

```
root-agent (depth 0)
├── researcher-subagent (depth 1, own instructions/tools/sandbox)
│   └── fact-checker-subagent (depth 2)
├── planner-subagent (depth 1)
└── renderer-subagent (depth 1)
```

- Each subagent has own `defineAgent()` with description, model, limits
- No implicit info sharing across subagent boundary
- Parent sees structured output, not internal steps
- Depth limit prevents runaway delegation

### 2.3 Tool System

```typescript
// agent/tools/get_weather.ts — filename = tool name
import { defineTool } from "eve/tools";
import { z } from "zod";

export default defineTool({
  description: "Get current weather for a city.",
  inputSchema: z.object({ city: z.string().min(1) }),
  async execute({ city }) {
    return { city, condition: "Sunny", temperatureF: 72 };
  },
});
```

- Filename determines tool name (`get_weather.ts` → `get_weather`)
- Wrap in `defineTool()` for workflow step boundary survival
- Dynamic tools via `defineDynamic` for session/turn-scoped tool sets
- MCP connections expose remote tools via `connection_search`

### 2.4 Skills System (On-Demand Procedures)

- Skills NOT in prompt by default — prevents bloat
- Eve advertises skill descriptions, model calls `load_skill` when relevant
- Loaded skill appended to active instructions for current turn
- Follows Agent Skills standard (SKILL.md convention)
- `defineSkill()` with name, description, parameters, execute
- `defineDynamic()` for context-dependent skills (tenant, channel)

### 2.5 MCP Connections

```typescript
import { defineMcpClientConnection } from "eve/connections";

export default defineMcpClientConnection({
  url: "https://mcp.linear.app/mcp",
  description: "Linear: issues and projects.",
  tools: { allow: ["search_issues", "get_issue"] },
});
```

- Consumes remote MCP servers as tool providers
- Filter tools with `allow`/`deny` lists
- Dynamic `headers()` for tenant-scoped auth
- `connect()` helper for Vercel Connect-managed credentials

### 2.6 Hooks (Observability)

```typescript
import { defineHook } from "eve/hooks";

export default defineHook({
  events: {
    async "session.started"(_event, ctx) {
      console.info("session started", { sessionId: ctx.session.id });
    },
    async "message.completed"(event) {
      console.info("model finished", { length: event.data.message?.length ?? 0 });
    },
  },
});
```

- Subscribe to lifecycle events: `session.started`, `message.completed`, `turn.started`
- `*` wildcard matches all events
- Observe-only — cannot modify model context
- Execution order: channel adapter → hooks → dynamic tool resolvers

### 2.7 Schedules

```typescript
import { defineSchedule } from "eve/schedules";

export default defineSchedule({
  cron: "*/5 * * * *",
  markdown: "Check for stale video jobs and send alerts.",
});
```

- Cron syntax for recurring agent tasks
- Root-only — subagents cannot have schedules
- Dynamic scheduling pattern: app-managed DB rows, dispatcher schedule picks them

### 2.8 Sandbox

- Isolated bash environment rooted at `/workspace`
- Built-in tools: `bash`, `read_file`, `write_file`, `glob`, `grep`
- Sandbox runs shell commands, scripts, file ops in isolation
- Workspace files from `agent/workspace/` mapped to `/workspace/` at bootstrap

## 3. VideoForge Current State Analysis

### 3.1 Dual Pipeline Architecture

**12-Phase Pipeline** (aspirational, `pipeline.py`):
```
INGEST → RESEARCH → SCRIPT → FACT_CHECK → SCENE_PLAN → LOGIC_CHECK → AUDIO → ASSETS → COMPOSE → RENDER → REVIEW → PUBLISH
```
- `_run_phase()` returns dummy `{"status": "passed"}` — ALL stubs
- No per-phase logic implemented

**8-Stage PipelineRunner** (concrete, `runner.py`):
```
GRILL → PLAN → TTS → TIMING → RENDER → CONCAT → REVIEW → DONE
```
- Stages 1-2 (GRILL, PLAN) are `asyncio.sleep(1)` stubs
- Stages 3-7 run real work (TTS, timing, Remotion, FFmpeg, review)
- Uses `StageState`/`AgentStatus` enums, not `StateMachine`

**Key Gap**: Two pipeline systems share no code, state models, or phase lists.

### 3.2 Error Handling

| Pattern | Location | Bounded? |
|---------|----------|----------|
| catch-all → continue | Pipeline.run() | No |
| per-stage try/except | PipelineRunner (REVIEW only) | No |
| MCP → HTTP fallback | TTS stage | Yes |
| retry L0 on infra failure | FrameReviewer | Yes (max_retries) |
| rerender/review loop | rerender_orchestrator | Yes (max_rounds) |

**Gaps**: No circuit breakers, no exponential backoff, no dead-letter queues, no persistence.

### 3.3 State Persistence

**Zero persistence.** Both state systems are in-memory:
- `StateMachine._jobs`: dict
- `PipelineRunner.stages`: list[StageState]

Crash = full restart. No resume capability.

### 3.4 Existing Agent Infrastructure

- `src/videoforge/agents/` directory exists but NO agent framework code
- `agents/__init__.py` empty
- `agents/server.py` contains FastMCP server setup, not agent logic
- MCP tools in `engine/mcp_tools.py` are standalone, no orchestration layer
- Tool naming uses `engine_` prefix convention

### 3.5 Strengths (Keep)

- **Director Pattern** (`engine/director.py`): Clean scene-kind → engine routing, deterministic, testable, YAML-backed
- **Multi-Engine Rendering**: Remotion + Manim + Animotion with shared Scene IR
- **5-Level Frame Review**: Cascading quality gates (L1 failure skips L2-L5)
- **Recipe System**: 30+ deterministic video recipes
- **Validation Gates**: Fact checker, logic checker, coherence gate
- **MCP-Native**: Exposes tools any MCP client can consume

## 4. Eve Patterns Applicable to VideoForge

### 4.1 Direct Matches

| Eve Pattern | VideoForge Gap | Value |
|-------------|---------------|-------|
| Durable session/step | No state persistence | Crash recovery, resume mid-pipeline |
| Subagent per phase | 12-phase pipeline all stubs | Real agent for each phase |
| Tool system | MCP tools are flat | Structured tool definitions with Zod schemas |
| MCP connections | No external MCP integration | Consume external MCP servers |
| Hooks | No observability pipeline | Audit logging, metrics, event stream |
| Schedules | No cron jobs | Periodic cleanup, report generation |
| Sandbox | Subprocess management | Isolated execution for rendering/TTS |
| instructions.md | No system prompt management | Clear agent personality per phase |

### 4.2 Architectural Mapping

```
VideoForge Pipeline Phase → Eve Agent
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
INGEST       → subagent/ingestor    (fetch GitHub content)
RESEARCH     → subagent/researcher  (analyze content, gather context)
SCRIPT       → subagent/scriptwriter (generate narration script)
FACT_CHECK   → subagent/factchecker (cross-ref claims vs source)
SCENE_PLAN   → subagent/sceneplanner (plan visual scenes)
LOGIC_CHECK  → subagent/logicchecker (validate narrative arc)
AUDIO        → subagent/audiogen    (TTS generation + alignment)
ASSETS       → subagent/assetmgr    (prepare visual assets)
COMPOSE      → subagent/composer    (compose scene definitions)
RENDER       → subagent/renderer    (Remotion/Manim rendering)
REVIEW       → subagent/reviewer    (5-level quality review)
PUBLISH      → subagent/publisher   (output + GitHub publish)
```

### 4.3 Director + Eve Integration

The existing Director pattern (Python) stays as the routing engine. Eve agents call it via:
1. **MCP tool** — Eve agent calls `engine_plan_scenes` tool
2. **Subprocess** — Eve sandbox runs Python CLI
3. **Hybrid** — Eve agent with MCP connection to VideoForge's own MCP server

Option 3 (Hybrid) is recommended: Eve agent connects to VideoForge MCP server for engine operations, handles orchestration logic in Eve.

### 4.4 Error Handling Enhancement

```
Current:  try/except → log → continue
Eve:      step-level retry → getStepMetadata() → exhausted → subagent error
```

Eve's workflow SDK provides:
- Automatic step retry on transient failure
- `getStepMetadata().attempt` for conditional logic
- First-attempt failure detection
- Exhaustion routes to error handler

### 4.5 State Management

```
Current:  in-memory dicts (lost on crash)
Eve:      createDurableSessionState() → checkpoint after each step
          readDurableSession() → resume from last completed step
```

Each pipeline phase becomes a turn with checkpointable steps:
1. Load input checkpoint
2. Execute phase work
3. Write output checkpoint
4. Signal next phase

## 5. Risks & Concerns

### 5.1 Language Boundary
- Eve is TypeScript/Node.js — VideoForge backend is Python
- **Mitigation**: Eve agents orchestrate via MCP/HTTP calls to Python engine
- Python stays for: video rendering, TTS, audio pipeline, ffmpeg, MCP tools
- Eve handles: orchestration, state management, observability, scheduling

### 5.2 Vercel Dependency
- Eve built for Vercel deployment ecosystem
- Self-hosting eve requires Node.js runtime + Vercel SDK compatibility
- **Mitigation**: Eve agents can run in any Node.js environment; Vercel is optional

### 5.3 Migration Complexity
- Dual pipeline system needs unification before migration
- Current pipeline stubs (GRILL, PLAN) must be built as TypeScript agents or left as Python stubs
- **Mitigation**: Incremental migration — wrap existing Python tools, add Eve layer gradually

### 5.4 Build & CI Impact
- Eve adds TypeScript compilation step (`eve build`)
- CI must run `eve build` + existing Python tests
- **Mitigation**: Eve project in separate directory, independent build pipeline

## 6. Recommendations

1. **Adopt Eve for orchestration layer only** — Python engine stays intact
2. **Phase 1**: Create Eve project, connect to VideoForge MCP server
3. **Phase 2**: Port 12-phase pipeline to Eve subagents (start with real phases, keep stubs as stubs for now)
4. **Phase 3**: Add durable state, crash recovery, observability
5. **Phase 4**: Add schedules, external MCP connections, dynamic skills
6. **Phase 5**: Replace stub phases (GRILL, PLAN) with LLM-powered Eve agents

## 7. Reference Links

- Eve docs: https://eve.dev/docs/introduction
- Eve GitHub: https://github.com/vercel/eve
- Eve project layout: https://eve.dev/docs/reference/project-layout
- Eve subagents: https://eve.dev/docs/subagents
- Eve execution model: https://eve.dev/docs/concepts/execution-model-and-durability
- Eve MCP connections: https://eve.dev/docs/connections/mcp
- Eve skills: https://eve.dev/docs/skills
- Eve hooks: https://eve.dev/docs/guides/hooks
- Eve schedules: https://eve.dev/docs/schedules
- Eve sandbox: https://eve.dev/docs/sandbox
- Eve dynamic tools: https://eve.dev/docs/guides/dynamic-capabilities
- Eve deployment: https://eve.dev/docs/guides/deployment
