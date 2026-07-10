# Deterministic Patterns Study

> Study of claude-code + opencode deterministic patterns and videoforge applicability.

## Overview

Two philosophies:

| Aspect | claude-code (AI-assisted) | opencode (engineering) |
|--------|--------------------------|----------------------|
| Strategy | Passive caching | Active compression |
| Mechanism | Server-side prompt cache | Caveman + rtk + GSD |
| Token save | 60-90% via cache reuse | 60-90% via output compression |
| Predictability | Cache break = cost spike | Consistent cost always |
| Config | settings.json + hooks | opencode.json + plugins |

---

## 1. Claude-Code Patterns

### 1.1 Server-Side Prompt Caching
- **2-phase detection:** `recordPromptState()` -> API call -> `checkResponseForCacheBreak()`
- **Cache key:** system prompt hash + tools hash + cache_control hash + model + betas
- **TTL thresholds:** 5 min, 1 hour (`CACHE_TTL_5MIN_MS`, `CACHE_TTL_1HOUR_MS`)
- **Break detection:** Cache read drop >5% AND >2000 tokens triggers notification
- **Stale tracking:** Per-source, max 10 tracked sources, hashed state comparison
- **Videoforge applicability:** Low — 9router doesn't support prompt caching. Skip.

### 1.2 Compaction System (11 files in `src/services/compact/`)
| Type | Trigger | Strategy |
|------|---------|----------|
| Full compact | Context full | Summarize older msgs, preserve recent |
| Partial compact | Direction param | Summarize before/after pivot |
| Auto-compact | `contextWindow - 13000` tokens | Background, no user notice |
| Session memory | 10K-40K tokens, min 5 msgs | Summarize session state |
| Microcompact | Per-tool-result | Compact 9 tool result types |
| Post-compact | After compact | Cleanup caches, reset state |

**Compact prompt template** — 9-section structured:
1. Primary Request Intent
2. Key Technical Concepts
3. Files & Code Sections
4. Errors & Fixes
5. Problem Solving
6. All User Messages
7. Pending Tasks
8. Current Work
9. Optional Next Step

Format: `<analysis>` scratchpad (stripped) + `<summary>` structured output.

**Videoforge applicability:** Medium — microcompact for tool results, session memory for long-running video generation jobs. Implement lighter version.

### 1.3 Memory Taxonomy (4-type closed enum)
```
user | feedback | project | reference
```
- **Enforced via frontmatter `type:` field** — deterministic parse
- **Selection:** Side-query to Sonnet (`getDefaultSonnetModel()`), JSON schema enforced
- **Max 5 memories** per selection
- **Staleness:** Floor-rounded days (`memoryAge.ts`)
- **Limits:** 200 files, 25,000 bytes
- **Videoforge applicability:** Medium — 4-type taxonomy useful for tracking video project context. Use for scene/job/output reference.

### 1.4 Permission Modes (4 deterministic)
```
default | plan | bypassPermissions | auto
```
- Wildcard rules: `Bash(git *)`, `FileEdit(/src/*)`, `Agent(model:opus)`, `Tool(param:value)`
- **Videoforge applicability:** Low — opencode permission system replaces this.

---

## 2. OpenCode Deterministic Patterns

### 2.1 Caveman Communication (Active Compression)
**Core mechanism:** Language-level compression, NOT caching.
- Drops: articles, filler, pleasantries, hedging
- Pattern: `[thing] [action] [reason]. [next step].`
- Measured: **65% output token reduction**
- Intensity: lite(~30%) / full(65%) / ultra(~75%) / wenyan(80-90%)
- Persistence: "ACTIVE EVERY RESPONSE" — no drift
- Auto-Clarity: drops compression for security/irreversible/multi-step
- **Implementation:** `plugins/caveman/plugin.js` + `AGENTS.md` + `skills/caveman/SKILL.md`
- **Videoforge applicability: HIGH** — Already active via caveman plugin. Ensure reinforced.

### 2.2 RTK (Rust Token Killer) — CLI Output Compression
**Mechanism:** Transparent CLI proxy rewriting command output.
- **Hook-based:** `rtk hook claude` in `.claude/settings.json` PreToolUse
- **Savings per category:**
  | Category | Savings |
  |----------|---------|
  | Tests (vitest, playwright, cargo test) | 90-99% |
  | Build (next, tsc, lint, prettier) | 70-87% |
  | Git (status, log, diff, add, commit) | 59-80% |
  | GitHub (gh pr, gh run, gh issue) | 26-87% |
  | Package Managers (pnpm, npm, npx) | 70-90% |
  | Files & Search (ls, read, grep, find) | 60-75% |
  | Infrastructure (docker, kubectl) | 85% |
  | Network (curl, wget) | 65-70% |
- **Plugin:** `plugins/rtk.ts` rewrites bash commands via `rtk rewrite`
- **Videoforge applicability: HIGH** — Already active. Ensure all CLAUDE.md commands use `rtk` prefix.

### 2.3 GSD Workflow Framework (Deterministic Process)

#### 2.3.1 Architecture
```
5-layer system:

Layer 5: Plugin System (event-driven hooks)
Layer 4: Skills (domain-specific orchestration)
Layer 3: GSD Workflow Framework (phase lifecycle)
Layer 2: Agent System (subagent definitions)
Layer 1: Configuration (provider, model, MCP)
```

#### 2.3.2 Core Deterministic Patterns

**A. XML-Structured Process Definitions**
Every workflow file uses XML tags as deterministic structure:
```xml
<purpose>, <required_reading>, <process>, <step>, <output>, <success_criteria>
```
- Steps executed in document order
- Each step has clear input/output contracts
- Success criteria checklist at end

**B. INIT Pattern (single call loads all context)**
```bash
INIT=$(node gsd-tools.cjs init <workflow> <args>)
# Parse JSON for: paths, flags, state, config
```
- One call captures everything needed
- Reduces context drain on orchestrator
- Provides fallback paths (null-safe file references)

**C. Fresh Subagent Per Phase of Work**
- Each subagent gets fresh 200k context
- Orchestrator stays ~10-15%
- No context bleed between phases
- Pass path references, not file contents

**D. Checkpoint Protocol**
- Automation-first: auto-approve or auto-select when config allows
- Structured state handoff (completed tasks + current task + blocker)
- Fresh continuation agent (never resume — resume breaks with parallel tool calls)
- Spot-check claims (verify SUMMARY.md + git commits + no FAILED marker)

**E. Verifier Pattern (4-level existence check)**
1. **Exists** — File present at expected path
2. **Substantive** — Content is real implementation, not placeholder
3. **Wired** — Connected to rest of system
4. **Functional** — Actually works when invoked

**F. Atomic Commits per Task**
- One commit per completed task
- Conventional Commits format: `type(phase-plan): description`
- Plan completion: metadata commit (SUMMARY + STATE + ROADMAP)
- `git log --grep="{phase}-{plan}"` finds all work for a plan

**G. Auto-Advance Pipeline**
```
discuss-phase -> plan-phase -> execute-phase -> verify-phase -> transition
```
- Every step spawnable with `--auto` flag
- Config flag `workflow.auto_advance` persists across sessions
- Pipeline stops on gaps_found or verification failure

**H. Model Profile Resolution**
- `quality` (opus-level for planning/research)
- `balanced` (sonnet-level for most work)
- `budget` (haiku-level for simple tasks)
- Resolved at init, passed to all subagents

**I. Revision Loop (Max 3 iterations)**
- Plan -> Check -> Revise -> Re-check -> ...
- Max 3 iterations, then force-proceed or abort
- Prevents infinite loops while maintaining quality

### 2.4 Skill System (19 skills)
- Loaded on demand via `skill()` or auto-detection
- Each skill has: name, description, trigger conditions
- Categorized: caveman(7), cloudflare(6), agents-sdk(3), web-perf(1), turnstile(1), graphify(1)
- **Videoforge applicability: HIGH** — Already have caveman + graphify skills.

### 2.5 Plugin System (6 plugins)
| Plugin | Mechanism | Purpose |
|--------|-----------|---------|
| caveman | chat.message + system.transform | Dynamic caveman mode |
| rtk | tool.execute.before | CLI output compression |
| context-backup | session.compacting | Save context on compact |
| prompt-logger | chat.message | Log prompts to file |
| graphify | tool.execute.before | Inject graph reminder before bash |
| ponytail | external | Code simplification markers |

**Event hooks available:**
- `tool.execute.before` / `tool.execute.after`
- `chat.message`
- `experimental.chat.system.transform`
- `experimental.session.compacting`
- `event` (session.created, etc.)

### 2.6 Agent Definitions (16 agents)
Each agent has:
- **Model routing:** Which model to use (haiku/flash/sonnet/opus)
- **Description:** When to use this agent
- **Caveman output:** Ultra-compressed agent output (60% savings)
- **Permission boundaries:** Read-only vs edit access

**Key agent types for videoforge:**
- `ds-flash`: General coding (DeepSeek V4 Flash)
- `ds-free`: Lightweight tasks (free tier)
- `cavecrew-builder`: Surgical 1-2 file edits
- `cavecrew-investigator`: Read-only code location
- `cavecrew-reviewer`: Diff/branch review

---

## 3. Applicable Patterns for videoforge

### 3.1 Already Applied (verify/enforce)
| Pattern | File/Location | Status |
|---------|--------------|--------|
| Caveman compression | `AGENTS.md`, `caveman plugin` | Active |
| RTK token optimization | `CLAUDE.md` commands | Active |
| Graphify knowledge graph | `.opencode/plugins/graphify.js` | Active |
| caveman skill | `.agents/skills/caveman/SKILL.md` | Active |

### 3.2 High Priority (implement now)
| Pattern | Why | Enables |
|---------|-----|---------|
| GSD checkpoint protocol | Video gen runs long, needs state handoff | Resume failed renders |
| Microcompact for tool results | Reduce context drain during long sessions | Longer running sessions |
| 4-level verification | Verify video output quality | Automated quality gates |
| Atomic commits per task | Track render iterations | `git bisect` on rendering bugs |
| Agent definitions for subagents | Delegate to specialized agents | Parallel scene rendering |
| Model profile resolution | Route expensive renders vs quick edits | Cost optimization |

### 3.3 Medium Priority (next iteration)
| Pattern | Why | Enables |
|---------|-----|---------|
| Memory taxonomy (4-type) | Track scenes/jobs/outputs | Cross-session project memory |
| INIT pattern (single context load) | Reduce orchestrator context drain | Longer workflow sessions |
| Revision loop (max 3) | Iterate on video quality | Automated refinement |
| Compact prompt template | Standardize context summarization | Better continuations |
| Session memory compact | Summarize long render sessions | Session persistence |

### 3.4 Low Priority / Skip
| Pattern | Reason |
|---------|--------|
| Server-side prompt caching | 9router doesn't support it |
| claude-code permission modes | OpenCode permission system replaces |
| claude-code memory selection | Graphify covers knowledge needs |
| 4-mode permission system | OpenCode agent permissions sufficient |

---

## 4. Implementation Guidance

### 4.1 Add GSD Checkpoint Protocol
File: `.agents/workflows/checkpoint.md`
```markdown
# Checkpoint Protocol
- Automation-first: auto-approve when config allows
- State handoff: completed_tasks + current_task + blocker
- Fresh continuation agent (never resume)
- Spot-check: verify artifacts + git commits + no FAILED marker
```

### 4.2 Add Microcompact Pattern
File: `.agents/patterns/microcompact.md`
```markdown
# Microcompact Pattern
- Compact per-tool-result after each tool call
- Fixed set of compactable results: file reads, bash output, git output
- Track: file content unchanged -> skip re-read
- Tool result > 2000 chars -> compact to first/last/error lines
```

### 4.3 Add Memory Taxonomy
File: `.agents/config/memory-taxonomy.md`
```markdown
# Memory Taxonomy
Types:
- scene: Video scene definitions and parameters
- job: Render job state, progress, failures
- output: Generated video metadata and paths
- reference: External references, docs, templates

Limits: 200 files, 25KB per file, 5 selected per query
```

### 4.4 Add Agent Definitions
File: `.agents/agents/render-agent.md`
```markdown
# Render Agent
Model: 9router/ocg/deepseek-v4-flash
Permission: read=allow, edit=allow, bash=allow
Purpose: Execute video rendering tasks
Output: caveman-ultra compressed
```

---

## 5. File Manifest

| File | Source Pattern | Status |
|------|--------------|--------|
| `.claude/CLAUDE.md` | claude-code memory | Active (repowise) |
| `.claude/RTK.md` | claude-code RTK | Active |
| `.opencode/opencode.json` | opencode config | Active |
| `.opencode/plugins/graphify.js` | opencode plugin | Active |
| `.agents/skills/caveman/SKILL.md` | opencode skill | Active |
| `CLAUDE.md` | RTK instructions | Active |
| This file | Study output | Just created |

---

## 6. Key Insight

**Claude-code relies on caching** (passive token reuse via server-side prompt cache).
**OpenCode relies on compression** (active token reduction via caveman + rtk + GSD).

For videoforge:
- **Caching is unavailable** (9router no prompt cache) — skip cache-dependent patterns
- **Compression is available** (caveman + rtk + opencode plugins) — maximize these
- **GSD determinism is the core advantage** — structured workflows + checkpoint protocol + atomic commits = reliable long-running video generation
- **Graphify replaces claude-code memory** — knowledge graph over memory files
