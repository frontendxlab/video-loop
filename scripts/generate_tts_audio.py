#!/usr/bin/env python3
"""
TTS audio generation for 10-min video — uses Pocket TTS MCP server.

Generates audio per scene, computes precise duration via file-size method,
produces word timestamps, and ensures total approx 600s.

Usage:
  python3 scripts/generate_tts_audio.py
  python3 scripts/generate_tts_audio.py --voice charles --output /tmp/vfx-tts
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import wave
from pathlib import Path
from typing import Any

from mcp import ClientSession
from mcp.client.sse import sse_client

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
logger = logging.getLogger("generate_tts")

TTS_MCP_URL = "http://172.236.176.29:8000/sse"
FPS = 30
TARGET_SECONDS = 600  # 10 min

# Scene script — "Context Management"
# Target ~1500 words at ~150 wpm = ~600s

SCENES: list[dict[str, Any]] = [
    {
        "type": "title",
        "title": "Context Management",
        "subtitle": "Mastering AI Context Windows",
        "text": (
            "Welcome to Context Management. In this comprehensive video, "
            "you will learn everything you need to know about effectively managing context "
            "when working with large language models. We will cover how to optimize token usage, "
            "reduce costs, improve response quality, and build better AI applications that scale. "
            "Context management is one of the most important skills for any AI engineer, "
            "and mastering it will give you a significant advantage "
            "in building production ready systems. "
            "By the end of this video, you will have a solid practical foundation "
            "in all the key concepts and techniques for context management."
        ),
    },
    {
        "type": "bullet",
        "points": [
            "What context means in AI systems and why it matters",
            "Context window limits across different models",
            "Token counting and optimization strategies",
            "Context caching for cost reduction",
        ],
        "text": (
            "Context is the information a language model can see at any given moment. "
            "Think of it as the model's short term working memory. "
            "Every conversation you have, every prompt you write, and every document you include "
            "must all fit within a single context window. "
            "Managing this window effectively is perhaps the single most important skill "
            "for getting high quality results from large language models. "
            "Get this right and your applications will be faster, cheaper, and more accurate. "
            "Get it wrong and you will face truncated responses, high costs, and poor quality. "
            "In this video we will cover everything from the basics to advanced strategies. "
            "We will look at concrete code examples and real world scenarios "
            "that you can apply immediately to your own projects. "
            "Let us start by understanding what context really means "
            "and why it is so important for modern AI applications."
        ),
    },
    {
        "type": "bullet",
        "points": [
            "GPT-4 Turbo and GPT-4o support up to 128K tokens",
            "Claude 3 and Claude 4 support up to 200K tokens",
            "Gemini 1.5 Pro and 2.0 support up to 1 million tokens",
            "Llama 3 open models range from 8K to 128K tokens",
        ],
        "text": (
            "Modern language models support massive context windows, "
            "but they vary significantly between providers. "
            "GPT-4 Turbo and GPT-4o handle up to 128,000 tokens of context. "
            "Claude models support 200,000 tokens. "
            "Google's Gemini can process up to one million tokens, which is truly remarkable. "
            "Meta's Llama models range from 8,000 tokens in the smaller variants "
            "up to 128,000 in the larger ones. "
            "Understanding these limits is crucial for designing your applications. "
            "A strategy that works for a 128K model may not work for an 8K model. "
            "You need to design your system around the constraints of your chosen model. "
            "Always check the specific model version you are using "
            "because context limits can change between model updates. "
            "A model that worked with 8K tokens yesterday "
            "might now support 32K or even 128K tokens after an update. "
            "Stay current with model release notes."
        ),
    },
    {
        "type": "code",
        "code": (
            "import tiktoken\n"
            "\n"
            'encoding = tiktoken.get_encoding("cl100k_base")\n'
            'text = "Your prompt text goes here"\n'
            "tokens = encoding.encode(text)\n"
            'print(f"Token count: {len(tokens)}")\n'
            "\n"
            "# For Anthropic models\n"
            "# import anthropic\n"
            "# client = anthropic.Anthropic()\n"
            "# tokens = client.count_tokens(text)"
        ),
        "lang": "python",
        "text": (
            "Token counting is the absolute foundation of context management. "
            "Before you send any request to a model, you need to know "
            "exactly how many tokens you are using. "
            "For OpenAI models, use the tiktoken library. "
            "It provides tokenizers for all their model families. "
            "For Anthropic models, use their SDKs count tokens method. "
            "Always count tokens before sending requests "
            "to prevent truncation errors and to ensure you stay within model limits. "
            "Make this a habit and you will avoid many common pitfalls. "
            "Token counting should be part of every API call you make. "
            "It helps you debug issues, optimize costs, and plan your context budget. "
            "Different models use different tokenizers, "
            "so make sure you use the correct encoding for your model. "
            "A single mistokenized word can add dozens of unnecessary tokens, "
            "so pay attention to how you format your inputs."
        ),
    },
    {
        "type": "bullet",
        "points": [
            "Keep prompts under 50 percent of context window",
            "Reserve space for model responses and reasoning",
            "Use structured prompts to maximize information density",
        ],
        "text": (
            "A key rule of thumb is to keep your prompt under half the context window. "
            "Reserve the rest for the model's response and any reasoning tokens it needs. "
            "If your prompt takes up the entire context window, "
            "the model has no room to generate a meaningful response. "
            "Structured prompts with clear formatting pack more meaning into fewer tokens. "
            "Use XML tags, markdown headers, or JSON structures "
            "to organize information efficiently. "
            "Clear structure helps the model understand what you want "
            "and reduces the need for verbose instructions. "
            "Think of your prompt as a blueprint: every token should serve a purpose. "
            "Well structured prompts consistently outperform unstructured ones "
            "even when they use the same number of tokens "
            "because the model can more easily parse the information. "
            "Invest time in designing your prompt templates carefully, "
            "just as you would design any other part of your system."
        ),
    },
    {
        "type": "bullet",
        "points": [
            "Remove redundant instructions from every prompt",
            "Use shorthand where the meaning stays clear",
            "Prefer examples over lengthy descriptive explanations",
            "Trim boilerplate and repetitive formatting",
        ],
        "text": (
            "Eliminate redundancy from your prompts. "
            "Every repeated instruction wastes tokens that could be used for actual content. "
            "Use shorthand where the meaning stays clear and unambiguous. "
            "Prefer concise examples over lengthy descriptive explanations. "
            "One well chosen example often replaces entire paragraphs of description. "
            "Trim boilerplate text and repetitive formatting. "
            "Small savings add up across thousands of requests. "
            "Review your prompts regularly and remove anything that is not essential. "
            "A lean prompt is a fast prompt. "
            "It also reduces the chance of the model getting confused by conflicting instructions. "
            "Set aside time each month to audit your prompts and prune unnecessary content."
        ),
    },
    {
        "type": "code",
        "code": (
            "# Inefficient: 87 tokens\n"
            '"Please carefully analyze the following text and provide a detailed summary. '
            'Make sure to include all key points."\n'
            "\n"
            "# Efficient: 18 tokens\n"
            '"Summarize: {text}"'
        ),
        "lang": "python",
        "text": (
            "Here is a practical example of token optimization. "
            "The verbose version uses 87 tokens with polite phrases and redundant instructions. "
            "The efficient version uses only 18 tokens, a 79 percent reduction. "
            "That means more room for actual content and model reasoning. "
            "Apply this thinking to every prompt you write. "
            "Ask yourself: what is the minimum number of tokens needed to convey this instruction? "
            "Often you will find that you can cut your token usage in half "
            "without losing any clarity. "
            "This is one of the highest leverage skills in AI engineering. "
            "Every engineer should master prompt compression "
            "before moving on to more advanced techniques. "
            "Start by reviewing your longest prompts "
            "and see how much you can trim without losing meaning. "
            "You will often be surprised by how much fat you can cut."
        ),
    },
    {
        "type": "bullet",
        "points": [
            "Context caching reduces cost for repeated prompt prefixes",
            "Cache system prompts and few-shot examples",
            "Fresh context avoids staleness for dynamic content",
        ],
        "text": (
            "Context caching is a powerful technique for reducing costs. "
            "It stores repeated prompt prefixes so they don't need to be reprocessed each time. "
            "Cache your system prompts and few-shot examples that stay the same across requests. "
            "This dramatically reduces both cost and latency. "
            "However, be mindful of cache staleness for dynamic content. "
            "If your context contains time sensitive information, "
            "you need to ensure fresh context is used. "
            "Most providers offer built in caching features. "
            "Anthropic and OpenAI both support automatic prompt caching "
            "that requires no additional code on your part. "
            "Enable it and watch your costs drop significantly. "
            "In some cases, caching can reduce costs by up to fifty percent "
            "for applications that use the same system prompt across many requests."
        ),
    },
    {
        "type": "bullet",
        "points": [
            "Implement sliding window for long conversations",
            "Summarize or discard old messages to stay within limits",
            "Use semantic chunking for RAG applications",
        ],
        "text": (
            "For long conversations, implement a sliding window approach. "
            "Keep the most recent messages and summarize or discard older ones. "
            "This mirrors how human attention works. "
            "We remember the gist of earlier parts of a conversation "
            "but focus on the most recent exchange. "
            "In RAG applications, use semantic chunking "
            "to fit the most relevant context into your window. "
            "Retrieve only the chunks that matter for the current query. "
            "Combine this with re-ranking to ensure the most relevant chunks are included. "
            "A good RAG pipeline retrieves ten chunks, re-ranks them, "
            "and includes only the top three in the context window. "
            "This ensures you only pay for the most relevant information."
        ),
    },
    {
        "type": "code",
        "code": (
            "from langchain.text_splitter import RecursiveCharacterTextSplitter\n"
            "\n"
            "splitter = RecursiveCharacterTextSplitter(\n"
            "    chunk_size=1000,\n"
            "    chunk_overlap=200,\n"
            '    separators=["\\n\\n", "\\n", ".", " "],\n'
            ")\n"
            "chunks = splitter.split_text(document)"
        ),
        "lang": "python",
        "text": (
            "Semantic chunking splits documents at natural boundaries "
            "like paragraphs and sentences. "
            "Use the RecursiveCharacterTextSplitter from LangChain "
            "with overlap between chunks to preserve context across boundaries. "
            "The chunk size determines how much text goes into each piece. "
            "Overlap prevents information from being lost at chunk boundaries. "
            "This preserves meaning while staying within context limits. "
            "Experiment with different chunk sizes for your specific use case. "
            "A chunk size of 500 tokens works well for question answering, "
            "while 1500 tokens may be better for summarization tasks. "
            "Always test different chunk sizes with your specific data "
            "to find the optimal balance between context preservation and token efficiency."
        ),
    },
    {
        "type": "bullet",
        "points": [
            "Plan context usage before writing prompts",
            "Test with minimal viable context first and add more as needed",
            "Monitor token usage in production to catch regressions",
        ],
        "text": (
            "Best practices start with planning. "
            "Before writing a prompt, map out your context budget. "
            "Decide how many tokens to allocate for instructions, "
            "how many for the input data, and how many for the response. "
            "Test with the minimum viable context first. "
            "Add more only when you need it. "
            "Monitor token usage in production "
            "to catch regressions and identify optimization opportunities. "
            "What works today may need adjustment as your application evolves. "
            "Set up monitoring dashboards that track tokens per request, "
            "cost per request, and average response quality. "
            "Use this data to continuously improve your context management strategy. "
            "Treat context optimization as an ongoing process, not a one time task. "
            "As your application evolves, your context needs will change "
            "and your strategy should adapt accordingly."
        ),
    },
    {
        "type": "bullet",
        "points": [
            "Use structured output formats like JSON to reduce reasoning tokens",
            "Batch related requests to share context overhead",
            "Compress images and truncate documents before sending",
        ],
        "text": (
            "Reduce reasoning tokens by requesting structured output "
            "like JSON or typed data structures. "
            "This gives the model a clear format to follow "
            "and reduces meandering or repetitive output. "
            "Batch related requests together to share context overhead across multiple queries. "
            "Compress images before sending them to vision models. "
            "Truncate documents to only the relevant sections. "
            "Every token you save on input gives more room for quality output. "
            "Think of every API call as a scarce resource to be optimized. "
            "For images, resize to the minimum resolution needed "
            "and use JPEG compression to reduce token costs. "
            "For documents, extract only the sections that are relevant to the current task. "
            "These small optimizations compound across thousands of API calls. "
            "If you save just fifty tokens per request on a million requests, "
            "that is a substantial cost reduction "
            "with no impact on quality whatsoever."
        ),
    },
    {
        "type": "outro",
        "title": "Context Management Mastery",
        "cta": "Apply these techniques today",
        "text": (
            "Context management is a superpower. "
            "It reduces costs, improves quality, "
            "and enables applications that were impossible before. "
            "Start applying these techniques today: count your tokens, "
            "optimize your prompts, implement caching, and monitor your usage. "
            "Mastering context management will make you a better AI engineer. "
            "The best time to start was yesterday, "
            "the second best time is now. "
            "Keep learning, keep experimenting, "
            "and always look for ways to use your context window more effectively. "
            "Thanks for watching and happy building. "
            "If you found this video helpful, "
            "please share it with your team and colleagues. "
            "Context management is a skill that improves with practice, "
            "so start applying what you have learned right away."
        ),
    },
]


def wav_parse_header(path: Path) -> tuple[int, int, int, int]:
    """Parse WAV header by walking chunks — handles LIST/metadata chunks."""
    import struct
    with open(str(path), "rb") as f:
        if f.read(4) != b"RIFF":
            raise ValueError("Not a RIFF file")
        f.read(4)
        if f.read(4) != b"WAVE":
            raise ValueError("Not a WAVE file")
        sr = sp = ch = 0
        while True:
            cid = f.read(4)
            if len(cid) < 4:
                break
            csz = struct.unpack("<I", f.read(4))[0]
            cdata = f.read(csz)
            if cid == b"fmt ":
                ch = struct.unpack("<H", cdata[2:4])[0]
                sr = struct.unpack("<I", cdata[4:8])[0]
                sp = struct.unpack("<H", cdata[14:16])[0] // 8
            elif cid == b"data":
                if sr and sp and ch:
                    return sr, sp, ch, csz
                continue
            if cid in (b"data", b"\x00\x00\x00\x00"):
                break
    if sr and sp and ch:
        return sr, sp, ch, 0
    raise ValueError(f"Cannot parse WAV: sr={sr} sp={sp} ch={ch}")


def wav_duration(path: Path) -> float:
    """Real duration from data chunk size."""
    if not path.exists() or path.stat().st_size < 44:
        return 0.0
    try:
        sr, sp, ch, db = wav_parse_header(path)
    except Exception:
        with wave.open(str(path), "rb") as wf:
            sr, sp, ch = wf.getframerate(), wf.getsampwidth(), wf.getnchannels()
        db = path.stat().st_size - 44
    return db / (sp * ch) / sr if db > 0 else 0.0


def convert_wav_to_pcm(inp: Path, out: Path | None = None) -> Path:
    """Normalize WAV to PCM s16le 24kHz mono via FFmpeg."""
    import subprocess
    out = out or inp.with_suffix(".pcm.wav")
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(inp), "-acodec", "pcm_s16le",
         "-ar", "24000", "-ac", "1", "-map_metadata", "-1",
         "-fflags", "+bitexact", str(out)],
        capture_output=True, text=True, timeout=30, check=True,
    )
    if out != inp:
        inp.unlink(missing_ok=True)
    return out


async def generate_scene_audio(
    session: ClientSession, scene: dict[str, Any],
    index: int, output_dir: Path, voice: str, scene_count: int,
) -> dict[str, Any]:
    """Generate TTS for one scene, return metadata."""
    text = scene["text"]
    wav_path = output_dir / f"scene_{index:03d}.wav"
    logger.info(f"[{index+1}/{scene_count}] TTS ({len(text)} chars, ~{len(text.split())} words)...")

    result = await session.call_tool(
        "generate_speech",
        arguments={"text": text, "voice": voice, "return_format": "audio"},
    )
    if not result.content or not hasattr(result.content[0], "data"):
        raise RuntimeError(f"No audio for scene {index}")

    import base64
    raw = output_dir / f"scene_{index:03d}.raw.wav"
    raw.write_bytes(base64.b64decode(result.content[0].data))
    final = convert_wav_to_pcm(raw, wav_path)
    dur = wav_duration(final)

    words = text.split()
    pms = (dur * 1000) / len(words) if words else 0
    ts = [{"text": w, "startMs": round(i * pms), "endMs": round((i + 1) * pms)}
          for i, w in enumerate(words)]

    logger.info(f"  -> {dur:.2f}s, {len(words)} words")
    return {
        "index": index, "type": scene["type"],
        "title": scene.get("title", scene.get("subtitle", "")),
        "text": text,
        "audio_path": str(wav_path.resolve()),
        "duration_seconds": dur,
        "duration_frames": max(1, int(dur * FPS)),
        "word_count": len(words), "char_count": len(text),
        "word_timestamps": ts,
    }


async def generate_all_scenes(args: argparse.Namespace, output_dir: Path, scenes_override: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """Generate all scenes with retry on connection drops."""
    scenes = scenes_override if scenes_override is not None else SCENES
    meta: list[dict[str, Any]] = []
    total = 0.0
    existing = {int(p.stem.split("_")[1]) for p in output_dir.glob("scene_???.wav")}

    for i, scene in enumerate(scenes):
        if i in existing:
            dur = wav_duration(output_dir / f"scene_{i:03d}.wav")
            words = scene["text"].split()
            pms = (dur * 1000) / len(words) if words else 0
            ts = [{"text": w, "startMs": round(j * pms), "endMs": round((j + 1) * pms)}
                  for j, w in enumerate(words)]
            meta.append({
                "index": i, "type": scene["type"],
                "title": scene.get("title", scene.get("subtitle", "")),
                "text": scene["text"],
                "audio_path": str((output_dir / f"scene_{i:03d}.wav").resolve()),
                "duration_seconds": dur, "duration_frames": max(1, int(dur * FPS)),
                "word_count": len(words), "char_count": len(scene["text"]),
                "word_timestamps": ts,
            })
            total += dur
            logger.info(f"[{i+1}/{len(scenes)}] RESUME scene_{i:03d}.wav ({dur:.1f}s)")
            continue

        for attempt in range(3):
            try:
                async with sse_client(TTS_MCP_URL) as (r, w):
                    async with ClientSession(r, w) as s:
                        await s.initialize()
                        m = await generate_scene_audio(s, scene, i, output_dir, args.voice, len(scenes))
                        meta.append(m)
                        total += m["duration_seconds"]
                        break
            except Exception as e:
                logger.warning(f"  Attempt {attempt+1} failed: {e}")
                if attempt == 2:
                    raise
                await asyncio.sleep(2)

        wpm = (sum(s["word_count"] for s in meta) / total * 60) if total > 0 else 0
        logger.info(f"  Run: {total:.1f}s ({total/60:.1f} min), ~{wpm:.0f} wpm")

    return meta


async def main() -> None:
    parser = argparse.ArgumentParser(description="Generate TTS audio for 10-min video")
    parser.add_argument("--voice", default="charles", help="TTS voice name")
    parser.add_argument("--output", default="/tmp/vfx-tts", help="Output directory")
    parser.add_argument("--no-verify", action="store_true", help="Skip duration verification")
    parser.add_argument("--scenes", default=None, help="Path to scene plan JSON (overrides built-in SCENES)")
    args = parser.parse_args()

    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)

    scenes = SCENES
    if args.scenes:
        scenes_path = Path(args.scenes)
        if not scenes_path.exists():
            logger.error(f"Scene file not found: {scenes_path}")
            sys.exit(1)
        scenes = json.loads(scenes_path.read_text())
        logger.info(f"Loaded {len(scenes)} scenes from {scenes_path}")

    logger.info(f"Voice: {args.voice}")
    logger.info(f"Output: {out}")
    logger.info(f"Scenes: {len(scenes)}, Target: {TARGET_SECONDS}s ({TARGET_SECONDS/60:.1f} min)")
    logger.info("=" * 60)

    scenes = await generate_all_scenes(args, out, scenes_override=scenes)
    t = sum(s["duration_seconds"] for s in scenes)

    manifest = {
        "voice": args.voice,
        "total_scenes": len(scenes),
        "total_duration_seconds": round(t, 2),
        "total_duration_frames": int(t * FPS),
        "total_word_count": sum(s["word_count"] for s in scenes),
        "target_seconds": TARGET_SECONDS,
        "scenes": scenes,
    }
    (out / "tts_manifest.json").write_text(json.dumps(manifest, indent=2))

    logger.info("=" * 60)
    logger.info(f"TOTAL: {t:.1f}s ({t/60:.1f} min) vs target {TARGET_SECONDS}s ({TARGET_SECONDS/60:.1f} min)")
    logger.info(f"Delta: {t - TARGET_SECONDS:+.1f}s, Scenes: {len(scenes)}, Words: {manifest['total_word_count']}")

    if not args.no_verify:
        diff = abs(t - TARGET_SECONDS)
        pct = diff / TARGET_SECONDS * 100
        if pct < 5:
            logger.info(f"OK: {diff:.1f}s off ({pct:.1f}%)")
        else:
            logger.warning(f"OFF: {diff:.1f}s off ({pct:.1f}%)")

    # Write orchestrator-compatible outputs
    scenes_out = []
    for s in scenes:
        entry = {"type": s["type"], "text": s["text"], "duration": s["duration_frames"],
                 "wordTimestamps": s["word_timestamps"]}
        if s["title"]:
            entry["title"] = s["title"]
        scenes_out.append(entry)
    (out / "scenes.json").write_text(json.dumps(scenes_out, indent=2))

    offset = 0
    tracks, captions = [], []
    for s in scenes:
        dur = s["duration_frames"]
        tracks.append({"src": f"audio/scene_{s['index']:03d}.wav",
                       "startFrame": offset, "durationFrames": dur})
        for wt in s["word_timestamps"]:
            captions.append({
                "text": wt["text"],
                "startMs": wt["startMs"] + (offset / FPS * 1000),
                "endMs": wt["endMs"] + (offset / FPS * 1000),
            })
        offset += dur
    video_title = scenes[0].get("title", "Video") if scenes else "Video"
    props = {"title": video_title, "scenes": scenes,
             "audioTracks": tracks, "captions": captions, "voice": args.voice}
    (out / "input_props.json").write_text(json.dumps(props, indent=2))

    logger.info(f"Manifest: {out/'tts_manifest.json'}")
    logger.info(f"Scenes: {out/'scenes.json'}")
    logger.info(f"InputProps: {out/'input_props.json'}")
    logger.info("Done. Audio ready for video assembly.")


if __name__ == "__main__":
    asyncio.run(main())
