"""Redis-backed job queue and progress pub/sub using arq."""

from __future__ import annotations

import json
import os
from typing import Any

import redis.asyncio as aioredis

REDIS_URL = os.environ.get("VIDEOFORGE_REDIS_URL", "redis://localhost:16379")
PROGRESS_CHANNEL = "job:{job_id}:progress"
JOB_QUEUE = "videoforge"

_redis_pool: aioredis.Redis | None = None


async def get_redis() -> aioredis.Redis:
    global _redis_pool
    if _redis_pool is None:
        _redis_pool = aioredis.from_url(REDIS_URL, decode_responses=True)
    return _redis_pool


async def enqueue_job(job_id: str, payload: dict[str, Any]) -> str:
    """Enqueue a video generation job to arq."""
    from arq.connections import ArqRedis
    pool = ArqRedis.from_url(REDIS_URL)
    await pool.enqueue_job("pipeline_job", _job_id=job_id, _queue_name=JOB_QUEUE, **payload)
    await pool.close()
    return job_id


# --- Progress Pub/Sub ---

async def publish_progress(job_id: str, stage: str, message: str, progress: float | None = None) -> None:
    """Publish progress event to Redis pub/sub channel."""
    r = await get_redis()
    event = json.dumps({"stage": stage, "message": message, "progress": progress})
    await r.publish(PROGRESS_CHANNEL.format(job_id=job_id), event)


async def subscribe_progress(job_id: str, timeout: float = 3600.0):
    """Async generator yielding progress events for a job. Returns None on timeout."""
    r = await get_redis()
    pubsub = r.pubsub()
    await pubsub.subscribe(PROGRESS_CHANNEL.format(job_id=job_id))
    try:
        while True:
            msg = await pubsub.get_message(timeout=timeout, ignore_subscribe_messages=True)
            if msg is None:
                yield None
                continue
            if msg["type"] == "message":
                yield json.loads(msg["data"])
    finally:
        await pubsub.unsubscribe()
        await pubsub.close()
