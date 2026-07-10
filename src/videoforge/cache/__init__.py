"""Deterministic content-addressable cache for VideoForge.

Prevents infinite AI loops and saves tokens by caching deterministic
computation results: TTS audio, scene plans, render outputs.
"""

from __future__ import annotations

from videoforge.cache.content_cache import CACHE_VERSION, CacheStats, ContentCache

__all__ = ["ContentCache", "CacheStats", "CACHE_VERSION"]
