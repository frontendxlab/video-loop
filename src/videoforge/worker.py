"""arq worker for background video pipeline processing."""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
from typing import Any

from arq.connections import ArqRedis, RedisSettings
from videoforge.store import patch_job

REDIS_URL = os.environ.get("VIDEOFORGE_REDIS_URL", "redis://localhost:16379")
OUTPUT_BASE = os.environ.get("VIDEOFORGE_OUTPUT_DIR", "/home/rashid/projects/videoforge/output")


os.environ.setdefault("VIDEOFORGE_RENDER_TIMEOUT", "3600")

async def pipeline_job(ctx: dict[str, Any], job_id: str, job_data: dict[str, Any] | None = None) -> dict[str, Any]:
    """Main pipeline job — runs full video generation pipeline."""
    from videoforge.queue import publish_progress
    from videoforge.orchestrator.runner import PipelineRunner

    try:
        await publish_progress(job_id, "started", "Pipeline started", 0.0)
        patch_job(job_id, {"status": "running"})

        def _on_stage(stage_name: str, status: str, progress: float, message: str) -> None:
            asyncio.create_task(
                publish_progress(job_id, f"{stage_name}:{status}", message, progress)
            )

        runner = PipelineRunner(stage_callback=_on_stage)

        job_data = job_data or ctx.get("job_data", {})
        if isinstance(job_data, str):
            job_data = json.loads(job_data)

        topic = job_data.get("prompt", "Video generation")
        scenes_json = job_data.get("scenes_json") or job_data.get("scenesOverride", "")
        voice = job_data.get("options", {}).get("voice", "alba")
        fps = job_data.get("options", {}).get("fps", 30)
        width = job_data.get("options", {}).get("width", 1920)
        height = job_data.get("options", {}).get("height", 1080)

        output_dir = Path(OUTPUT_BASE) / job_id
        output_dir.mkdir(parents=True, exist_ok=True)
        final_path = str(output_dir / "final.mp4")

        final_path = await runner.run_pipeline(
            topic=topic,
            scenes_json=scenes_json,
            voice=voice,
            fps=fps,
            width=width,
            height=height,
            output_path=final_path,
        )

        await publish_progress(job_id, "complete", "Pipeline complete", 1.0)
        patch_job(job_id, {"status": "completed", "stage": "done", "output_path": final_path})
        return {"job_id": job_id, "status": "complete", "output_path": final_path}

    except Exception as e:
        await publish_progress(job_id, "failed", str(e), 0.0)
        patch_job(job_id, {"status": "failed", "error": str(e)})
        raise


class WorkerSettings:
    """arq WorkerSettings for VideoForge pipeline worker."""
    functions = [pipeline_job]
    redis_settings = RedisSettings.from_dsn(REDIS_URL)
    queue_name = "videoforge"
    max_jobs = 2  # Run at most 2 pipeline jobs concurrently
    job_timeout = 7200  # 2 hour max per job
    keep_result = 3600  # Keep results for 1 hour
    keep_result_forever = False
    max_tries = 3
    poll_delay = 0.5
    on_startup = None
    on_shutdown = None
