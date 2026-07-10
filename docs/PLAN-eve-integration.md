# Eve.dev Integration Plan for VideoForge

**Date:** 2026-07-10
**Status:** Planning Complete
**Depends On:** docs/RESEARCH-eve-integration.md

---

## Overview

Adopt Eve (Vercel) as orchestration layer for VideoForge. Python engine stays intact — Eve agents orchestrate via MCP/HTTP. Incremental migration: no rewrites.

## Phase 0: Foundation (Week 1)

### 0.1 Create Eve project scaffold

```
videoforge-agent/
├── package.json          # deps: eve, @vercel/connect, zod
├── tsconfig.json
├── eve.config.ts
└── agent/
    ├── agent.ts          # defineAgent({ model: "..." })
    ├── instructions.md   # "You orchestrate video generation"
    └── connections/
        └── videoforge.ts # MCP connection to Python engine
```

### 0.2 Wire MCP connection to Python engine

```typescript
// agent/connections/videoforge.ts
import { defineMcpClientConnection } from "eve/connections";

export default defineMcpClientConnection({
  url: "http://localhost:8080/mcp",  // VideoForge FastMCP server
  description: "VideoForge engine: plan scenes, generate TTS, render video, review quality.",
  tools: {
    allow: [
      "engine_plan_scenes",
      "engine_generate_tts",
      "engine_render_video",
      "engine_review_video",
      "engine_estimate_timing",
      "engine_generate_manim",
    ],
  },
});
```

### 0.3 Verify connectivity

- `eve dev` starts agent locally
- Agent calls `engine_plan_scenes` via MCP
- Agent returns results to terminal

### 0.4 Deliverables

```
videoforge-agent/
├── package.json
├── tsconfig.json
├── eve.config.ts
├── agent/
│   ├── agent.ts
│   ├── instructions.md
│   └── connections/
│       └── videoforge.ts
└── agent/workspace/
    └── README.md
```

## Phase 1: Pipeline Orchestration (Week 2)

### 1.1 Define pipeline phases as subagents

```typescript
// agent/subagents/ingestor.ts
export default defineAgent({
  description: "Fetch and parse GitHub PR/issue/changelog content.",
});

// agent/subagents/scriptwriter.ts
export default defineAgent({
  description: "Generate narration script from ingested content.",
});

// ... one subagent per phase (12 total)
```

### 1.2 Create pipeline orchestrator tool

```typescript
// agent/tools/run_pipeline.ts
import { defineTool } from "eve/tools";
import { z } from "zod";

export default defineTool({
  description: "Run the full video generation pipeline.",
  inputSchema: z.object({
    source: z.object({
      type: z.enum(["pr", "issue", "changelog"]),
      url: z.string().url(),
    }),
    recipe: z.string().optional(),
  }),
  async execute({ source, recipe }) {
    // Delegate to subagents in sequence
    // Each subagent calls engine MCP tools
    // Checkpoint after each phase
  },
});
```

### 1.3 Implement phase sequence

```
run_pipeline tool
  → ingestor subagent     (fetch content)
  → researcher subagent   (analyze content)
  → scriptwriter subagent (generate script)
  → factchecker subagent  (validate claims)
  → sceneplanner subagent (plan visuals)
  → logicchecker subagent (validate narrative)
  → audiogen subagent     (TTS + alignment)
  → assetmgr subagent     (prepare assets)
  → composer subagent     (compose scenes)
  → renderer subagent     (render video)
  → reviewer subagent     (quality review)
  → publisher subagent    (output + GitHub)
```

### 1.4 State checkpointing

```typescript
// Each phase writes checkpoint
export async function runPhase(input: PhaseInput): Promise<PhaseOutput> {
  "use step";  // durable checkpoint boundary
  const result = await executePhaseWork(input);
  return createDurableSessionState({ phase: input.phase, result });
}
```

### 1.5 Deliverables

- 12 subagent definitions (some real, some stubs to match current Python state)
- `run_pipeline` orchestrator tool
- Checkpoint save/load per phase
- Pipeline resume on restart

## Phase 2: Quality & Observability (Week 3)

### 2.1 Hooks for audit logging

```typescript
// agent/hooks/audit.ts
export default defineHook({
  events: {
    async "session.started"(event, ctx) {
      // Log pipeline start
    },
    async "message.completed"(event) {
      // Log phase completion
    },
    async "turn.started"(event) {
      // Log tool calls
    },
  },
});
```

### 2.2 Hooks for metrics

```typescript
// agent/hooks/metrics.ts
export default defineHook({
  events: {
    async "step.started"(event, ctx) {
      metricsClient.increment("pipeline.step");
    },
    async "step.completed"(event) {
      metricsClient.timing("pipeline.step.duration", event.duration);
    },
  },
});
```

### 2.3 Error handling with retry

Replace Python try/except with Eve step retry:

```typescript
export async function renderPhase(input: RenderInput): Promise<RenderOutput> {
  "use step";
  const meta = getStepMetadata();

  if (meta.attempt > 1) {
    // On retry, check if previous attempt partially completed
    const checkpoint = await readDurableSession(input.sessionState);
    if (checkpoint.partialRender) {
      return resumePartialRender(checkpoint);
    }
  }

  return executeRender(input);
}
```

### 2.4 Deliverables

- Audit hook
- Metrics hook
- Retry-aware phase execution
- Error reporting via hooks

## Phase 3: Scheduling & Automation (Week 4)

### 3.1 Scheduled cleanup job

```typescript
// agent/schedules/cleanup.ts
export default defineSchedule({
  cron: "0 3 * * *",  // daily at 3am
  markdown: "Clean up old render artifacts and temp files.",
});
```

### 3.2 Scheduled report generation

```typescript
// agent/schedules/daily_report.ts
export default defineSchedule({
  cron: "0 9 * * *",  // daily at 9am
  markdown: "Generate daily video production report.",
});
```

### 3.3 Dynamic scheduling for queued jobs

```typescript
// agent/schedules/job_dispatcher.ts
export default defineSchedule({
  cron: "* * * * *",  // every minute
  async run({ receive, waitUntil }) {
    const jobs = await db.claimDue({ limit: 5 });
    await Promise.all(jobs.map(job =>
      receive(someChannel, {
        message: `Generate video for job ${job.id}: ${job.source}`,
        auth: { principalId: "system", principalType: "system" },
      })
    ));
  },
});
```

### 3.4 Deliverables

- Cleanup schedule
- Report generation schedule
- Job dispatcher for async video generation
- DB-backed job queue

## Phase 4: Advanced Features (Week 5+)

### 4.1 Skills for on-demand capabilities

```markdown
<!-- agent/skills/video-templates.md -->
# Video Templates

Load this skill when user asks about available templates.

Provides guidance on selecting from 30+ video recipes.
```

### 4.2 Dynamic tools per tenant/user

```typescript
// agent/tools/dynamic/dynamic_tools.ts
import { defineDynamic, defineTool } from "eve/tools";

export default defineDynamic({
  events: {
    "session.started": async (_event, ctx) => {
      const tenantId = ctx.session.auth.current?.attributes.tenantId;
      return {
        list_templates: defineTool({
          description: "List available video templates for this tenant.",
          inputSchema: z.object({}),
          execute: () => db.getTemplates(tenantId),
        }),
      };
    },
  },
});
```

### 4.3 External MCP connections

```typescript
// agent/connections/github.ts
export default defineMcpClientConnection({
  url: "https://api.github.com/mcp",  // hypothetical GitHub MCP
  description: "GitHub: issues, PRs, repos.",
  tools: { allow: ["get_issue", "get_pr", "list_files"] },
});
```

### 4.4 Deliverables

- Skills for template guidance
- Dynamic tools per context
- External MCP connections (GitHub, etc.)
- Multi-tenant support

## Migration Strategy

### Keep (no change)

```
src/videoforge/engine/       → Director, IR, renderers, TTS
src/videoforge/review/       → 5-level frame review
src/videoforge/validation/   → Fact checker, logic checker, coherence gate
src/videoforge/api/          → FastAPI REST endpoints (dashboard UI)
config/                      → Design tokens, engine routing, recipe registry
remotion-project/            → Remotion compositions (TypeScript)
web/                         → React frontend (TanStack Router)
```

### Migrate to Eve

```
src/videoforge/orchestrator/  → videoforge-agent/agent/subagents/
src/videoforge/agents/        → videoforge-agent/agent/ (replaces)
orchestrator/runner.py        → videoforge-agent/agent/tools/run_pipeline.ts
orchestrator/pipeline.py      → videoforge-agent/agent/subagents/ (per phase)
orchestrator/state_machine.py → videoforge-agent/agent/lib/state.ts
```

### Deprecate (remove after migration)

```
src/videoforge/orchestrator/  → Full removal after Eve parity
orchestrator/runner.py        → PipelineRunner replaced by Eve tool
orchestrator/pipeline.py      → 12-phase skeleton replaced by Eve subagents
orchestrator/state_machine.py → In-memory state replaced by Eve durable sessions
```

## Success Criteria

| Criteria | Current | Target (Phase 3) |
|----------|---------|-------------------|
| State persistence | None | Durable checkpoints per phase |
| Crash recovery | Full restart | Resume from last step |
| Pipeline completion | 8-stage (2 stubs) | 12-phase (Eve subagents) |
| Observability | print() | Hooks: audit, metrics, logs |
| Error handling | try/except | Step retry + getStepMetadata() |
| Scheduling | None | Cron cleanup + reports |
| External tooling | None | MCP connections to GitHub, etc. |
| Agent framework | Empty agents/ dir | Full Eve agent directory |

## File Change Summary

### New files

```
videoforge-agent/package.json
videoforge-agent/tsconfig.json
videoforge-agent/eve.config.ts
videoforge-agent/agent/agent.ts
videoforge-agent/agent/instructions.md
videoforge-agent/agent/connections/videoforge.ts
videoforge-agent/agent/connections/github.ts          (Phase 4)
videoforge-agent/agent/tools/run_pipeline.ts
videoforge-agent/agent/subagents/ingestor.ts
videoforge-agent/agent/subagents/researcher.ts
videoforge-agent/agent/subagents/scriptwriter.ts
videoforge-agent/agent/subagents/factchecker.ts
videoforge-agent/agent/subagents/sceneplanner.ts
videoforge-agent/agent/subagents/logicchecker.ts
videoforge-agent/agent/subagents/audiogen.ts
videoforge-agent/agent/subagents/assetmgr.ts
videoforge-agent/agent/subagents/composer.ts
videoforge-agent/agent/subagents/renderer.ts
videoforge-agent/agent/subagents/reviewer.ts
videoforge-agent/agent/subagents/publisher.ts
videoforge-agent/agent/lib/state.ts
videoforge-agent/agent/lib/types.ts
videoforge-agent/agent/hooks/audit.ts                 (Phase 2)
videoforge-agent/agent/hooks/metrics.ts               (Phase 2)
videoforge-agent/agent/schedules/cleanup.ts            (Phase 3)
videoforge-agent/agent/schedules/daily_report.ts       (Phase 3)
videoforge-agent/agent/schedules/job_dispatcher.ts     (Phase 3)
videoforge-agent/agent/skills/video-templates.md       (Phase 4)
videoforge-agent/agent/tools/dynamic/dynamic_tools.ts  (Phase 4)
videoforge-agent/agent/workspace/README.md
docs/RESEARCH-eve-integration.md
docs/PLAN-eve-integration.md
```

### Modified files

```
.gitignore               → add videoforge-agent/node_modules/, .eve/
Makefile                 → add eve-dev, eve-build targets
.github/workflows/ci.yml → add Eve build + verify step
pyproject.toml           → (no change — Python engine stays)
```

### Deleted files (after Phase 5 migration complete)

```
src/videoforge/orchestrator/runner.py
src/videoforge/orchestrator/pipeline.py
src/videoforge/orchestrator/state_machine.py
```

## Risk Register

| Risk | Impact | Likelihood | Mitigation |
|------|--------|------------|------------|
| Language boundary (TS vs Python) | High | High | Eve orchestrates via MCP; Python engine unchanged |
| Vercel lock-in | Medium | Low | Eve agents run anywhere Node.js runs |
| Migration velocity | Medium | Medium | Incremental phases, no big-bang rewrite |
| Team TS proficiency | Medium | Low | Eve TS surface is small (config + thin wrappers) |
| Eve pre-1.0 stability | Medium | Medium | Pin version, test in isolation first |
| Stub phases (GRILL, PLAN) | Low | High | Keep as stubs until LLM-powered agents are ready |

## Decision Record

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Eve for orchestration | Yes | Solves state persistence, subagent isolation, observability |
| Python engine stays | Yes | 30K+ LOC Python, multi-engine rendering, not portable |
| MCP bridge pattern | Yes | Cleanest boundary between TS orchestration and Python engine |
| Incremental migration | Yes | Phase 0 starts with single tool call, grows organically |
| Separate eve project dir | Yes | Avoids TS/Node dependency in existing Python package |
| Keep Director pattern | Yes | Works; no need to rewrite in Eve |
