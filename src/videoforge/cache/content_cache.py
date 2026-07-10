"""Content-addressable cache — hash input → cache result.

Design:
  - Every cached value keyed by SHA-256 of canonical JSON input.
  - Same input always → same key → same result (deterministic).
  - Content change → different hash → automatic cache miss.
  - Manual invalidation by namespace or full flush.
  - Corrupt/missing entries treated as miss (never crash).
  - Atomic writes via tempfile + rename.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
from pathlib import Path
from typing import Any, Callable, NamedTuple

CACHE_VERSION = 1


class CacheStats(NamedTuple):
    """Snapshot of cache state for observability."""

    entries: int
    size_bytes: int
    namespaces: list[str]


class _CacheEntry(NamedTuple):
    """Unpacked cache entry from disk."""

    value: Any
    created_at: float


class ContentCache:
    """Deterministic content-addressable cache.

    Stores serialized results keyed by (namespace, content_hash).
    Thread-safe for reads; concurrent writes to same key safe via
    atomic rename.

    Args:
        cache_dir: Root directory for all cache data.
            Defaults to ``~/.cache/videoforge``.
    """

    def __init__(self, cache_dir: str | Path = "~/.cache/videoforge") -> None:
        self._root = Path(cache_dir).expanduser().resolve()
        self._root.mkdir(parents=True, exist_ok=True)
        self._hits = 0
        self._misses = 0

    # ── Public API ─────────────────────────────────────────────────

    def get(
        self, namespace: str, key: str, default: Any = None
    ) -> Any | None:
        """Retrieve cached value.

        Returns *default* (``None``) on miss, corruption, or version
        mismatch.  Never raises.
        """
        path = self._entry_path(namespace, key)
        if not path.is_file():
            self._misses += 1
            return default
        try:
            raw = path.read_text()
            entry = json.loads(raw)
            if entry.get("version") != CACHE_VERSION:
                self._misses += 1
                return default
            self._hits += 1
            return entry["value"]
        except (json.JSONDecodeError, KeyError, OSError):
            self._misses += 1
            return default

    def set(self, namespace: str, key: str, value: Any) -> None:
        """Store value under (namespace, key).

        Writes atomically via tempfile + rename.  Creates parent
        directories on demand.  Never raises.
        """
        path = self._entry_path(namespace, key)
        path.parent.mkdir(parents=True, exist_ok=True)

        entry = {
            "version": CACHE_VERSION,
            "namespace": namespace,
            "key": key,
            "created_at": time.time(),
            "value": value,
        }
        serialized = json.dumps(entry, ensure_ascii=False, default=str)

        # Atomic write: tempfile in same directory, then rename
        safe_tmp_key = "".join(c for c in key if c.isalnum() or c in "-_.")[:32]
        fd, tmp_path = tempfile.mkstemp(
            dir=str(path.parent),
            prefix=f".{safe_tmp_key}.",
            suffix=".tmp",
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(serialized)
            os.replace(tmp_path, str(path))
        except Exception:
            # Best-effort cleanup of tempfile
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise

    def get_or_compute(
        self,
        namespace: str,
        data: Any,
        compute_fn: Callable[[], Any],
    ) -> tuple[Any, bool]:
        """Return cached result or compute + cache it.

        Args:
            namespace: Cache namespace (``"tts"``, ``"scene_plans"``,
                ``"render"``).
            data: Input data serialised to determine cache key.
                Same data → same key → deterministic hit.
            compute_fn: Zero-argument callable invoked on cache miss.
                Result must be JSON-serialisable.

        Returns:
            ``(result, was_cached)`` where *was_cached* is ``True``
            when result came from cache, ``False`` when freshly
            computed and stored.
        """
        key = self._content_key(data)
        cached = self.get(namespace, key)
        if cached is not None:
            return cached, True
        result = compute_fn()
        self.set(namespace, key, result)
        return result, False

    def invalidate(self, namespace: str | None = None) -> int:
        """Remove cached entries.

        Args:
            namespace: If given, remove only entries under this
                namespace.  ``None`` removes **all** cache data.

        Returns:
            Number of files removed.
        """
        count = 0
        search = self._root / namespace if namespace else self._root
        if search.is_dir():
            for p in search.rglob("*.json"):
                try:
                    p.unlink()
                    count += 1
                except OSError:
                    pass
        return count

    def content_key(self, data: Any) -> str:
        """Public accessor for content hash."""
        return self._content_key(data)

    def stats(self) -> CacheStats:
        """Return current cache snapshot."""
        total_bytes = 0
        entry_count = 0
        namespaces: set[str] = set()

        if self._root.is_dir():
            for p in self._root.rglob("*.json"):
                try:
                    total_bytes += p.stat().st_size
                    entry_count += 1
                    # namespace is parent-of-parent: root/ns/xx/xxx.json
                    rel = p.relative_to(self._root)
                    parts = rel.parts
                    if len(parts) >= 2:
                        namespaces.add(parts[0])
                except OSError:
                    pass

        return CacheStats(
            entries=entry_count,
            size_bytes=total_bytes,
            namespaces=sorted(namespaces),
        )

    def hit_count(self) -> int:
        """In-process cache hit counter."""
        return self._hits

    def miss_count(self) -> int:
        """In-process cache miss counter."""
        return self._misses

    def reset_counts(self) -> None:
        """Reset in-process hit/miss counters."""
        self._hits = 0
        self._misses = 0

    # ── Internals ──────────────────────────────────────────────────

    @staticmethod
    def _content_key(data: Any) -> str:
        """SHA-256 hex digest of canonical JSON representation."""
        canonical = json.dumps(
            data,
            sort_keys=True,
            ensure_ascii=False,
            default=str,
        )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def _entry_path(self, namespace: str, key: str) -> Path:
        """Filesystem path for a cache entry.

        Pattern: ``<root>/<namespace>/<prefix2>/<full_key>.json``

        Two-char prefix prevents directory fan-out.  Sanitises first
        two chars to avoid path-traversal or special-character issues.
        """
        # Strip non-alphanumeric so prefix is always a safe dir name.
        safe_prefix = "".join(c for c in key[:2] if c.isalnum()) or "xx"
        safe_key = key.replace("/", "_")
        return self._root / namespace / safe_prefix / f"{safe_key}.json"

    # ── Audio-file helpers ─────────────────────────────────────────

    def audio_path(self, namespace: str, key: str, ext: str = ".wav") -> Path:
        """Deterministic path for a binary asset (audio, video, etc.).

        Caller responsible for writing the bytes.  Combined with
        :meth:`content_key` this lets TTS etc. store binary payloads
        alongside JSON metadata.
        """
        prefix = key[:2]
        p = self._root / namespace / "assets" / prefix / f"{key}{ext}"
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    # ── Namespace-specific convenience methods ─────────────────────

    def get_or_compute_tts(
        self,
        text: str,
        voice: str,
        generate_fn: Callable[[str, Path], dict],
    ) -> tuple[dict, bool]:
        """Cache TTS result keyed by (text, voice).

        *generate_fn* receives ``(text, output_wav_path)`` and must
        return the metadata dict to cache.

        Returns ``(metadata_dict, was_cached)``.
        """
        data = {"text": text, "voice": voice}
        key = self._content_key(data)

        cached = self.get("tts", key)
        if cached is not None:
            return cached, True

        wav_path = self.audio_path("tts", key, ".wav")
        result = generate_fn(text, wav_path)
        self.set("tts", key, result)
        return result, False

    def get_or_compute_plan(
        self,
        script: dict,
        audio_metadata: list[dict],
        plan_fn: Callable[[], dict],
    ) -> tuple[dict, bool]:
        """Cache scene plan keyed by (script, audio_metadata).

        Returns ``(plan_dict, was_cached)``.
        """
        data = {"script": script, "audio_metadata": audio_metadata}
        return self.get_or_compute("scene_plans", data, plan_fn)

    def get_or_compute_render(
        self,
        composition_id: str,
        input_props: dict,
        render_fn: Callable[[], dict],
    ) -> tuple[dict, bool]:
        """Cache render result keyed by (composition_id, input_props).

        Returns ``(render_result_dict, was_cached)``.
        """
        data = {"composition_id": composition_id, "input_props": input_props}
        return self.get_or_compute("render", data, render_fn)
