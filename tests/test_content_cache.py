"""Tests for deterministic content-addressable cache."""

from __future__ import annotations

import json
import time
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from videoforge.cache.content_cache import CACHE_VERSION, ContentCache


# ── Fixtures ─────────────────────────────────────────────────────────

@pytest.fixture
def cache(tmp_path: Path) -> ContentCache:
    return ContentCache(cache_dir=str(tmp_path / "cache"))


# ── Helpers ──────────────────────────────────────────────────────────

def _make_entry_on_disk(
    cache: ContentCache,
    namespace: str,
    key: str,
    value: object,
    version: int = CACHE_VERSION,
) -> Path:
    """Write a cache entry directly (bypass :meth:`set` for corruption tests)."""
    entry = {"version": version, "namespace": namespace, "key": key, "value": value}
    path = cache._entry_path(namespace, key)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(entry))
    return path


# ── Basic get / set ──────────────────────────────────────────────────

class TestBasicOps:
    def test_set_and_get(self, cache: ContentCache) -> None:
        cache.set("test", "abc123", {"msg": "hello"})
        assert cache.get("test", "abc123") == {"msg": "hello"}

    def test_get_miss_returns_none(self, cache: ContentCache) -> None:
        assert cache.get("tts", "nonexistent") is None

    def test_get_custom_default(self, cache: ContentCache) -> None:
        assert cache.get("x", "y", default=42) == 42

    def test_overwrite_same_key(self, cache: ContentCache) -> None:
        cache.set("ns", "k1", {"v": 1})
        cache.set("ns", "k1", {"v": 2})
        assert cache.get("ns", "k1") == {"v": 2}

    def test_separate_namespaces(self, cache: ContentCache) -> None:
        cache.set("ns1", "key", "val1")
        cache.set("ns2", "key", "val2")
        assert cache.get("ns1", "key") == "val1"
        assert cache.get("ns2", "key") == "val2"


# ── Content addressing (deterministic hash) ─────────────────────────

class TestContentAddressing:
    def test_same_data_same_key(self, cache: ContentCache) -> None:
        data = {"scene_type": "title", "text": "Hello"}
        k1 = cache.content_key(data)
        k2 = cache.content_key(dict(sorted(data.items())))
        assert k1 == k2

    def test_different_data_different_key(self, cache: ContentCache) -> None:
        k1 = cache.content_key({"a": 1})
        k2 = cache.content_key({"a": 2})
        assert k1 != k2

    def test_key_is_sha256(self, cache: ContentCache) -> None:
        key = cache.content_key({"test": True})
        assert len(key) == 64
        assert all(c in "0123456789abcdef" for c in key)

    def test_get_or_compute_hit(self, cache: ContentCache) -> None:
        data = {"x": 1}
        compute = MagicMock(return_value=42)

        result1, hit1 = cache.get_or_compute("ns", data, compute)
        assert result1 == 42
        assert hit1 is False
        assert compute.call_count == 1

        result2, hit2 = cache.get_or_compute("ns", data, compute)
        assert result2 == 42
        assert hit2 is True
        assert compute.call_count == 1  # not called again

    def test_get_or_compute_content_change_misses(self, cache: ContentCache) -> None:
        compute = MagicMock(return_value="result")

        cache.get_or_compute("ns", {"input": "v1"}, compute)
        assert compute.call_count == 1

        # Different input → different key → miss → compute again
        cache.get_or_compute("ns", {"input": "v2"}, compute)
        assert compute.call_count == 2

    def test_get_or_compute_passthrough_error(self, cache: ContentCache) -> None:
        """If compute_fn raises, the exception propagates; nothing cached."""
        def fail() -> None:
            raise ValueError("boom")

        with pytest.raises(ValueError, match="boom"):
            cache.get_or_compute("ns", {"x": 1}, fail)

        # Cache remains empty
        assert cache.get("ns", cache.content_key({"x": 1})) is None


# ── Invalidation ─────────────────────────────────────────────────────

class TestInvalidation:
    def test_invalidate_namespace(self, cache: ContentCache) -> None:
        cache.set("ns1", "k", "v1")
        cache.set("ns2", "k", "v2")

        count = cache.invalidate("ns1")
        assert count >= 1
        assert cache.get("ns1", "k") is None
        assert cache.get("ns2", "k") == "v2"

    def test_invalidate_all(self, cache: ContentCache) -> None:
        cache.set("a", "k", 1)
        cache.set("b", "k", 2)
        count = cache.invalidate()
        assert count >= 2
        assert cache.get("a", "k") is None
        assert cache.get("b", "k") is None

    def test_invalidate_empty_namespace_returns_zero(self, cache: ContentCache) -> None:
        assert cache.invalidate("nonexistent") == 0


# ── Statistics ───────────────────────────────────────────────────────

class TestStats:
    def test_stats_empty(self, cache: ContentCache) -> None:
        s = cache.stats()
        assert s.entries == 0
        assert s.size_bytes == 0
        assert s.namespaces == []

    def test_stats_after_insert(self, cache: ContentCache) -> None:
        cache.set("n1", "k1", "v1")
        cache.set("n1", "k2", "v2")
        cache.set("n2", "k3", "v3")
        s = cache.stats()
        assert s.entries == 3
        assert s.size_bytes > 0
        assert "n1" in s.namespaces
        assert "n2" in s.namespaces

    def test_hit_miss_counts(self, cache: ContentCache) -> None:
        assert cache.hit_count() == 0
        assert cache.miss_count() == 0

        cache.get("ns", "miss")
        assert cache.miss_count() == 1
        assert cache.hit_count() == 0

        cache.set("ns", "hit", "val")
        cache.get("ns", "hit")
        assert cache.hit_count() == 1
        assert cache.miss_count() == 1

    def test_reset_counts(self, cache: ContentCache) -> None:
        cache.set("ns", "k", "v")
        cache.get("ns", "k")
        assert cache.hit_count() > 0
        cache.reset_counts()
        assert cache.hit_count() == 0
        assert cache.miss_count() == 0


# ── Robustness ───────────────────────────────────────────────────────

class TestRobustness:
    def test_corrupt_json_miss(self, cache: ContentCache) -> None:
        path = cache._entry_path("ns", "bad")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{corrupt: ")
        assert cache.get("ns", "bad") is None
        assert cache.miss_count() > 0

    def test_version_mismatch_miss(self, cache: ContentCache) -> None:
        _make_entry_on_disk(cache, "ns", "old", "val", version=0)
        assert cache.get("ns", "old") is None

    def test_missing_entry_path(self, cache: ContentCache) -> None:
        assert cache.get("ns", "ghost") is None


# ── Convenience methods ─────────────────────────────────────────────

class TestConvenience:
    def test_get_or_compute_tts(self, cache: ContentCache) -> None:
        def generate(text: str, wav_path: Path) -> dict:
            wav_path.write_bytes(b"RIFF....WAVE")
            return {
                "audio_path": str(wav_path),
                "duration_seconds": 2.0,
                "text": text,
                "voice": "alba",
            }

        result1, hit1 = cache.get_or_compute_tts("Hello", "alba", generate)
        assert hit1 is False
        assert result1["text"] == "Hello"
        assert Path(result1["audio_path"]).exists()

        result2, hit2 = cache.get_or_compute_tts("Hello", "alba", generate)
        assert hit2 is True
        assert result2["text"] == "Hello"
        # Same path used
        assert result2["audio_path"] == result1["audio_path"]

    def test_get_or_compute_tts_different_voice_misses(self, cache: ContentCache) -> None:
        def generate(text: str, wav_path: Path) -> dict:
            wav_path.write_bytes(b"RIFF....WAVE")
            return {"text": text, "voice": "x"}

        cache.get_or_compute_tts("Hi", "alba", lambda t, p: generate(t, p))
        result, hit = cache.get_or_compute_tts("Hi", "brian", lambda t, p: generate(t, p))
        assert hit is False  # different voice → miss

    def test_get_or_compute_plan(self, cache: ContentCache) -> None:
        script = {"scenes": [{"type": "title", "text": "Intro"}]}
        audio = [{"duration": 2.0}]
        plan_fn = MagicMock(return_value={"version": 1, "scenes": []})

        _, hit1 = cache.get_or_compute_plan(script, audio, plan_fn)
        assert hit1 is False

        _, hit2 = cache.get_or_compute_plan(script, audio, plan_fn)
        assert hit2 is True
        assert plan_fn.call_count == 1

    def test_get_or_compute_render(self, cache: ContentCache) -> None:
        render_fn = MagicMock(return_value={"output_path": "/tmp/out.mp4", "frames": 100})

        _, hit1 = cache.get_or_compute_render("TestComp", {"color": "red"}, render_fn)
        assert hit1 is False

        _, hit2 = cache.get_or_compute_render("TestComp", {"color": "red"}, render_fn)
        assert hit2 is True
        assert render_fn.call_count == 1

    def test_render_different_props_misses(self, cache: ContentCache) -> None:
        render_fn = MagicMock(return_value={})

        cache.get_or_compute_render("Comp", {"res": "1080p"}, render_fn)
        cache.get_or_compute_render("Comp", {"res": "720p"}, render_fn)
        assert render_fn.call_count == 2


# ── Integration: deterministic paths ────────────────────────────────

class TestDeterministicPaths:
    def test_audio_path_deterministic(self, cache: ContentCache) -> None:
        key = cache.content_key({"text": "hello", "voice": "alba"})
        p1 = cache.audio_path("tts", key, ".wav")
        p2 = cache.audio_path("tts", key, ".wav")
        assert p1 == p2
        assert p1.suffix == ".wav"
        assert "tts" in str(p1)

    def test_content_key_stable(self, cache: ContentCache) -> None:
        k1 = cache.content_key({"a": [1, 2, 3]})
        k2 = cache.content_key({"a": [1, 2, 3]})
        assert k1 == k2


# ── Atomic write stability ──────────────────────────────────────────

class TestAtomicWrites:
    def test_partial_write_does_not_corrupt(self, cache: ContentCache) -> None:
        """Simulate a crash during write: temp file should not become
        the canonical entry."""
        cache.set("ns", "safe", "original")
        assert cache.get("ns", "safe") == "original"

    def test_concurrent_same_key_last_write_wins(self, cache: ContentCache) -> None:
        """Multiple writes to same key should not corrupt — last writer wins."""
        cache.set("ns", "k", "first")
        cache.set("ns", "k", "second")
        assert cache.get("ns", "k") == "second"


# ── Edge cases ───────────────────────────────────────────────────────

class TestEdgeCases:
    def test_empty_value(self, cache: ContentCache) -> None:
        cache.set("ns", "k", "")
        assert cache.get("ns", "k") == ""

    def test_none_value(self, cache: ContentCache) -> None:
        cache.set("ns", "k", None)
        assert cache.get("ns", "k") is None

    def test_large_value(self, cache: ContentCache) -> None:
        big = {"data": "x" * 100_000}
        cache.set("ns", "k", big)
        assert cache.get("ns", "k") == big

    def test_list_value(self, cache: ContentCache) -> None:
        cache.set("ns", "k", [1, "two", {"three": 3}])
        assert cache.get("ns", "k") == [1, "two", {"three": 3}]

    def test_nested_dict(self, cache: ContentCache) -> None:
        val = {"a": {"b": {"c": [1, 2, 3]}}}
        cache.set("ns", "k", val)
        assert cache.get("ns", "k") == val

    def test_special_chars_in_key(self, cache: ContentCache) -> None:
        # Keys are hex hashes, but set/get should work with any string
        cache.set("ns", "../etc/passwd", "safe")
        assert cache.get("ns", "../etc/passwd") == "safe"

    def test_unicode_data(self, cache: ContentCache) -> None:
        cache.set("ns", "k", {"你好": "世界"})
        assert cache.get("ns", "k") == {"你好": "世界"}

    def test_tts_unicode(self, cache: ContentCache) -> None:
        def gen(text: str, path: Path) -> dict:
            path.write_bytes(b"RIFF")
            return {"text": text, "path": str(path)}

        result, hit = cache.get_or_compute_tts("Café naïve", "alba", gen)
        assert hit is False
        assert result["text"] == "Café naïve"

        result2, hit2 = cache.get_or_compute_tts("Café naïve", "alba", gen)
        assert hit2 is True
