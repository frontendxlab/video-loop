# Deterministic Patterns

Study of claude-code + opencode deterministic patterns for videoforge.

## Files

- `DETERMINISTIC_PATTERNS.md` — Full analysis with applicability scoring
- `microcompact.md` — Pattern: reduce context drain via per-tool-result compression (TODO)
- `checkpoint.md` — Pattern: state handoff for long-running jobs (TODO)
- `memory-taxonomy.md` — Pattern: 4-type memory system for video projects (TODO)

## Key Finding

> Claude-code caches. OpenCode compresses. Both save tokens. Different mechanisms.
> For videoforge: compression patterns apply (caveman/rtk/GSD), caching patterns skip (no 9router prompt cache).

See `DETERMINISTIC_PATTERNS.md` for full analysis with implementation priorities.
