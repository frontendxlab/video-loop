# Mastering Agentic Engineering — 10-Minute Video Script

**Source:** https://cc.frontendx.dev/domains/mastering-agentic-engineering
**Format:** Video course summary (12 lessons)
**Target:** 10 minutes (600s total)
**License:** CC-F

---

## Part 1: Foundations (2:00)

### 1. Introduction to Agentic Engineering — 1:00

**Hook (0:00–0:15):** Agentic engineering = building systems where LLM doesn't just respond — it reasons, plans, acts, adapts to achieve goals. Not about making model smarter. About scaffolding that turns raw reasoning into reliable goal-directed behavior.

**Four-stage evolution (0:15–0:35):**
1. LLM — Text in, text out. Stateless, passive
2. AI Workflow — Fixed steps, predefined tools. Predictable but rigid
3. AI Agent — Dynamic steps, chooses tools, adapts to results. Paradigm shift
4. Agentic System — Multiple agents, collaborative, distributed goals

**Key distinction (0:35–0:50):** Workflow executes developer's plan. Agent makes own plan. Agent decides tools, order, interpretation.

**Six traits (0:50–1:00):** Goal-directed, perceives, reasons, acts, remembers, self-evaluates. Lacks any trait → not full agent.

### 2. Agent Architecture: Capability Map and Runtime Shape — 1:00

**Two-axis framework (0:00–0:25):** Describe agents by (1) internal work performed and (2) runtime arrangement. Separates *what* system does from *how* runtime organized.

**Recurring internal jobs (0:25–0:45):**
- Perception (gathering info)
- Memory (retaining state)
- Reasoning (deciding next action)
- Action (calling tools)
- Self-checking (evaluating outcomes)
- Coordination (with other agents)
- Oversight (policy compliance)

**Runtime shapes (0:45–1:00):** Single loop → Pipeline → Parallel → Layered supervisor-worker. Start simple. Add structure only when task demands it.

---

## Part 2: Agent Internals (3:00)

### 3. Perception and Memory in Agents — 1:00

**Perception (0:00–0:25):** Active information gathering, not passive. Agent *chooses* what to perceive. Perception-action loop: perceive → reason → act → perceive result → repeat.

**Memory types (0:25–0:50):**
- Short-term = context window. Lossless but finite. Agent's working memory
- Long-term = external storage (DB, vector store, cache). Lossy but persistent

**Key challenges (0:50–1:00):** Lost-in-the-middle effect (most relevant info at start/end of context, not middle). Signal-to-noise ratio. Memory compaction strategies: summarization, extraction, eviction.

### 4. Reasoning and Planning — 1:00

**Reasoning (0:00–0:15):** Core decision function. Happens every model call. Quality depends on context structure, not just model capability.

**Three planning patterns (0:15–0:45):**
1. Pre-planning — Full plan before acting. Best for predictable tasks. Risk: wrong assumptions
2. Adaptive planning — Initial plan, execute, observe, revise. Most common in production. Risk: analysis paralysis
3. Hierarchical planning — Decompose goals into sub-goals tree. Maps to supervisor-worker. Risk: over-decomposition

**Effort routing (0:45–1:00):** Match reasoning depth to task complexity. Simple tasks → direct response. Complex tasks → structured plan. Don't pay for what you don't need.

### 5. Action and Tool Use in Agents — 0:30

**Tools as action space (0:00–0:15):** Toolset = boundary of agent capability. No file-write tool → cannot create files. Tool design is as important as prompt design.

**Design principles (0:15–0:30):** Clear descriptions (what, when, params, return, side effects). Structured results (for model, not machine). Graceful errors (what went wrong, why, what to do).

### 6. Reflection and Self-Correction — 0:30

**What reflection is (0:00–0:15):** Agent evaluates own performance and adjusts course. Separates agents that repeat mistakes from those that learn within a session.

**Two modes (0:15–0:30):**
- Explicit: Separate reasoning step. High cost, high quality. Best for complex failures
- Implicit: Inline adjustment in next action. Low cost, moderate quality. Best for simple tweaks

---

## Part 3: Single → Multi-Agent (2:30)

### 7. Single-Agent Design Patterns — 1:00

**Runtime controls harness (0:00–0:30):** Code around model decides tool scope, context management, pacing, guidance, approvals. Five levers:
- Tools: Focused action set per agent
- Session: Managed history, compaction
- Pacing: Fast / standard / deep reasoning modes
- Guidance: Loadable task-specific instructions (declarative skills)
- Execution Review: Approval gates for risky actions

**Patterns (0:30–0:50):** Small composable toolset. Compactable memory (summarize old turns). Complexity router (route task depth). Permission gates for destructive operations.

**When one is enough (0:50–1:00):** Single agent sufficient for focused scope, no conflicting expertise needed. Add agents only when separation of concerns forces it.

### 8. Multi-Agent Systems: Why and When — 0:30

**What changes (0:00–0:15):** Not number of model calls. Separation of context, tools, perspective. Each agent has own context window, system prompt, tools.

**Advantages (0:15–0:25):** Diverse expertise per agent. Parallel execution. Context isolation (no cross-contamination). Specialization.

**Costs (0:25–0:30):** Coordination overhead. Communication complexity. Information loss across boundaries. New failure modes.

### 9. Multi-Agent Orchestration Patterns — 0:30

**Spectrum (0:00–0:15):** Fixed (developer decides order at design time) → Runtime (agents decide dynamically). Mix both.

**Six patterns (0:15–0:30):**
- Sequential: Fixed order, highest predictability
- Conditional routing: Rule-based branching
- Parallel fan-out: Concurrent execution
- Planner-driven: Agent plans delegation at runtime
- Peer handoff: Agent to agent transfer
- Group chat: Open discussion among agents

### 10. Communication, Handoffs, and Coordination — 0:30

**Three dimensions (0:00–0:15):** Communication (how info shared), State (shared vs per-agent), Context transfer (what passes during handoff).

**Mechanisms (0:15–0:30):**
- Message passing: Low coupling, high control, low context cost
- Shared memory: High coupling, state consistency, context cost
- Handoff protocols: Structured context summaries transfer critical state without overwhelming

---

## Part 4: Production (2:30)

### 11. Agent Governance and Trust — 1:00

**Governance stack (0:00–0:20):** Permissions → Observability → Evaluation → Policy. Each layer builds on previous.

**Trust calibration (0:20–0:40):** Match oversight level to task risk:
- Full trust: Low risk, reversible (list dirs) — autonomous
- Monitored: Medium risk (write code) — human-on-the-loop
- Constrained: Higher risk — approvals needed
- Human-gated: Destructive (delete DB) — human-in-the-loop

**HITL modes (0:40–1:00):**
- Human-in-the-loop: Pause and wait for approval
- Human-on-the-loop: Monitor, can intervene
- Fully autonomous: No human involvement. Only for low-risk reversible actions

### 12. Production Agent Engineering — 1:30

**Demo-to-production gap (0:00–0:30):** Demo: curated input, 0% failure, controlled environment. Production: unpredictable inputs, quantified failure bounds, environment changes, cost tracking.

**Evaluation frameworks (0:30–0:50):** Systematic quality measurement. Not just accuracy — latency, cost, failure modes, recovery behavior.

**Observability (0:50–1:10):** Traces (every tool call, model response, decision), Metrics (success rate, latency, cost per task), Alerts (deviations from expected patterns).

**Production practices (1:10–1:30):** CI/CD for agent configs. Benchmarking against baselines. Cost optimization (model tier routing, caching, prompt compression). Incident response for agent failures.

---

## Timing Summary

| Part | Duration | Lessons |
|------|----------|---------|
| Part 1: Foundations | 2:00 | L1–L2 |
| Part 2: Agent Internals | 3:00 | L3–L6 |
| Part 3: Single → Multi-Agent | 2:30 | L7–L10 |
| Part 4: Production | 2:30 | L11–L12 |
| **Total** | **10:00** | **12 lessons** |

## Key Takeaways

1. Agent = goal-directed loop with perception, reasoning, action, memory, reflection
2. Start simple (single agent, pre-planning if needed). Add multi-agent only when context isolation demands it
3. Tool design = agent capability boundary. Clear descriptions, structured results, graceful errors
4. Governance stack scales with autonomy: permissions → observability → evaluation → policy
5. Production gap is real: evaluation, observability, CI/CD, cost optimization are non-negotiable

---

## Production Readiness Checklist

Use this checklist after baseline pipeline (`generate_tts_audio.py` + `assemble_video.py`) is stable.

### Phase A — Scene Plan Verification (prerequisite)
- [ ] `config/courses/mae_10min/scene_plan.json` loads without error
- [ ] All 12 scenes have `type` in valid set: `title`, `bullet`, `code`, `diff`, `outro`, `mindmap`, `diagram`, `chart`
- [ ] Each scene has non-empty `text` (>50 chars) and `title`
- [ ] Bullet scenes have `points` list; outro scene has `cta`
- [ ] Run `pytest tests/test_mae_scene_plan.py -v` — all pass
- [ ] Total narration words 800–2000 (target ~1500 for 10 min at 150 wpm)

### Phase B — TTS Audio Generation
- [ ] Pocket TTS MCP server is running (`http://172.236.176.29:8000/sse`)
- [ ] Run: `python3 scripts/generate_tts_audio.py --voice charles --output /tmp/mae-tts --scenes config/courses/mae_10min/scene_plan.json`
- [ ] Verify output: 12 WAV files in `/tmp/mae-tts/scene_*.wav`
- [ ] Verify total duration ≈ 600s ±10% from `tts_manifest.json`
- [ ] Spot-check 2–3 WAV files for audio quality (no silence, no clipping)
- [ ] Copy WAVs to `remotion-project/public/audio/` for local rendering

### Phase C — Scene Rendering (Remotion)
- [ ] Remotion dependencies installed: `cd remotion-project && npx remotion compositions`
- [ ] Run: `python3 scripts/assemble_video.py --course mae --output /tmp/mae-final.mp4 --skip-tts`
- [ ] First run: use `--skip-render` to verify scene plan loads and timing is sane
- [ ] Full render: remove `--skip-render`, expect ~1–5 min per scene (12 scenes = 12–60 min)
- [ ] Verify output: `/tmp/mae-final.mp4` exists, duration ~600s

### Phase D — Validation
- [ ] Run assembled video through `scripts/render.py` (if exists) for quality checks
- [ ] Manual spot-check: 3 random 30-second segments for audio sync
- [ ] Manual spot-check: all scene transitions are smooth (no abrupt cuts)
- [ ] Manual spot-check: captions (if enabled) sync with narration
- [ ] Verify resolution: 1920×1080, 30fps, H.264 + AAC

### Phase E — Polish and Publish
- [ ] Review narration text for natural flow (read aloud if possible)
- [ ] Adjust TTS voice if `charles` does not suit the tone (try `alba`)
- [ ] Add visual polish: section divider animations, branded lower-thirds
- [ ] Generate final video with `--output videos/mae-10min-overview.mp4`
- [ ] Upload to target platform (`https://cc.frontendx.dev/domains/mastering-agentic-engineering`)

### Phase F — Regression Prevention
- [ ] Scene plan changes trigger `tests/test_mae_scene_plan.py` in CI
- [ ] TTS pipeline changes test with both built-in SCENES and `--scenes` flag
- [ ] Any change to `assemble_video.py` verifies `--course mae` still works
