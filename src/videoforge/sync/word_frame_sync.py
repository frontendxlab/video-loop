"""Word-to-frame synchronization engine.

Maps word-level timestamps from forced alignment to exact frame numbers
and generates frame-by-frame animation triggers for render engines.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

from videoforge.engine.models import WordTiming


_WORD_TOKEN_RE = re.compile(r"\w+|[^\w\s]", re.UNICODE)
_SENTENCE_END = frozenset({".", "!", "?"})
_PAUSE_THRESHOLD_MS = 150.0


@dataclass
class WordFrameInfo:
    """Frame-accurate mapping for a single word token.

    Attributes match the input ``WordTiming`` plus frame and context info.
    """
    text: str
    startMs: float
    endMs: float
    startFrame: int
    endFrame: int  # exclusive — word is active on frames [startFrame, endFrame)
    durationFrames: int
    emphasis: float       # 0.0–1.0 relative emphasis (higher = more emphatic)
    is_punctuation: bool
    has_pause_before: bool
    is_sentence_end: bool


@dataclass
class FrameTrigger:
    """Animation triggers active on a single composition frame.

    Render engines consume this to drive word-by-word highlighting,
    emphasis effects, and pause timing.
    """
    frame: int
    words_starting: list[str] = field(default_factory=list)
    words_active: list[str] = field(default_factory=list)
    words_ending: list[str] = field(default_factory=list)
    words_emphasized: list[str] = field(default_factory=list)
    has_sentence_end: bool = False


@dataclass
class SyncResult:
    """Complete word-frame sync output for one scene."""
    words: list[WordFrameInfo]
    triggers: list[FrameTrigger]
    fps: int
    total_frames: int
    total_duration_ms: float


class WordFrameMapper:
    """Convert word timestamps to frame numbers; generate animation triggers.

    Bridges forced alignment output -> animation engine.
    Works with existing ``WordTiming`` model from engine layer.

    Parameters
    ----------
    fps:
        Frames per second (default 30).
    pause_threshold_ms:
        Minimum gap (ms) between end of one word and start of next to
        mark ``has_pause_before`` on the following word.
    emphasis_window:
        Number of neighboring words on each side to consider when
        computing local average duration per character for emphasis.
    """

    def __init__(
        self,
        fps: int = 30,
        pause_threshold_ms: float = _PAUSE_THRESHOLD_MS,
        emphasis_window: int = 5,
    ):
        self.fps = fps
        self.pause_threshold_ms = pause_threshold_ms
        self.emphasis_window = max(1, emphasis_window)

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------

    @staticmethod
    def ms_to_frame(ms: float, fps: int) -> int:
        """Convert milliseconds to frame number (floor)."""
        return int(ms / 1000 * fps)

    @staticmethod
    def frame_to_ms(frame: int, fps: int) -> float:
        """Convert frame number to milliseconds."""
        return (frame / fps) * 1000

    @staticmethod
    def _classify_token(text: str) -> tuple[bool, bool]:
        """Return (is_punctuation_only, is_sentence_end).

        Checks last non-whitespace character — handles both standalone
        tokens like ``.`` and attached punctuation like ``Hello.``
        """
        stripped = text.strip()
        if not stripped:
            return True, False
        last_char = stripped[-1]
        is_punct = not last_char.isalnum() and not last_char.isspace()
        is_end = last_char in _SENTENCE_END
        return is_punct, is_end

    @staticmethod
    def _compute_emphasis(
        words: list[WordTiming],
        window: int = 5,
    ) -> list[float]:
        """Compute emphasis score (0.0–1.0) per word.

        0.0 = spoken at or faster than local average pace
        1.0 = spoken ~50%+ slower than local average (emphatic)

        Uses duration-per-character relative to sliding window average.
        """
        n = len(words)
        if n == 0:
            return []

        # Duration per character for each word
        dur_per_char: list[float] = []
        for w in words:
            nchars = len(w.text.strip())
            dur = max(0.001, w.endMs - w.startMs)
            dur_per_char.append(dur / max(1, nchars))

        scores: list[float] = []
        for i in range(n):
            lo = max(0, i - window)
            hi = min(n, i + window + 1)
            local_avg = sum(dur_per_char[lo:hi]) / (hi - lo)

            ratio = dur_per_char[i] / local_avg if local_avg > 0 else 1.0
            # Linear scale: 0.0 at ratio=1.0, 1.0 at ratio>=1.5
            emphasis = max(0.0, min(1.0, (ratio - 1.0) / 0.5))
            scores.append(emphasis)

        return scores

    # ------------------------------------------------------------------
    # public API
    # ------------------------------------------------------------------

    def map_words(
        self,
        words: list[WordTiming],
        scene_start_frame: int = 0,
    ) -> list[WordFrameInfo]:
        """Map word timestamps to frame-accurate positions.

        Parameters
        ----------
        words:
            Word timings from forced alignment or TTS.
        scene_start_frame:
            Composition frame where this scene starts.

        Returns
        -------
        list[WordFrameInfo]
            Frame mapping for each word.
        """
        if not words:
            return []

        emphasis_scores = self._compute_emphasis(words, self.emphasis_window)

        mapped: list[WordFrameInfo] = []
        for i, w in enumerate(words):
            start_frame = self.ms_to_frame(w.startMs, self.fps) + scene_start_frame
            # Exclusive end: ceil with epsilon to avoid float rounding up
            # e.g. 33.33ms * 30/1000 = 0.9999... → ceil = 1 (not 2)
            exact = w.endMs * self.fps / 1000
            end_frame = int(math.ceil(exact - 1e-9)) + scene_start_frame
            duration_frames = max(1, end_frame - start_frame)

            is_punct, is_end = self._classify_token(w.text)

            # Detect pause before (gap between prev end and this start)
            has_pause = False
            if i > 0:
                gap = w.startMs - words[i - 1].endMs
                has_pause = gap >= self.pause_threshold_ms

            mapped.append(WordFrameInfo(
                text=w.text,
                startMs=w.startMs,
                endMs=w.endMs,
                startFrame=start_frame,
                endFrame=end_frame,
                durationFrames=duration_frames,
                emphasis=emphasis_scores[i] if emphasis_scores else 0.0,
                is_punctuation=is_punct,
                has_pause_before=has_pause,
                is_sentence_end=is_end,
            ))

        return mapped

    def generate_triggers(
        self,
        words: list[WordTiming],
        scene_start_frame: int = 0,
        scene_duration_frames: int | None = None,
    ) -> list[FrameTrigger]:
        """Generate frame-by-frame animation triggers.

        Each frame lists words that start, are active, end, or are
        emphasized on that frame.

        Parameters
        ----------
        words:
            Word timings from forced alignment or TTS.
        scene_start_frame:
            Composition frame where this scene starts.
        scene_duration_frames:
            Total scene duration in frames. If ``None``, computed from
            the last word's end frame.

        Returns
        -------
        list[FrameTrigger]
            One entry per frame of the scene.
        """
        mapped = self.map_words(words, scene_start_frame)

        if not mapped:
            return []

        if scene_duration_frames is not None:
            total_frames = scene_duration_frames
        else:
            # endFrame is exclusive; total_frames = last active frame + 1
            total_frames = max(w.endFrame for w in mapped)

        triggers: list[FrameTrigger] = []
        scene_end = scene_start_frame + total_frames

        for frame in range(scene_start_frame, scene_end):
            starting: list[str] = []
            active: list[str] = []
            ending: list[str] = []
            emphasized: list[str] = []
            sent_end = False

            for w in mapped:
                # Active on this frame?
                if w.startFrame <= frame < w.endFrame:
                    active.append(w.text)
                    if w.emphasis > 0.6:
                        emphasized.append(w.text)
                    # Ending on last active frame
                    if frame == w.endFrame - 1:
                        ending.append(w.text)
                        if w.is_sentence_end:
                            sent_end = True

                # Exactly starting
                if w.startFrame == frame:
                    starting.append(w.text)

            triggers.append(FrameTrigger(
                frame=frame,
                words_starting=starting,
                words_active=active,
                words_ending=ending,
                words_emphasized=emphasized,
                has_sentence_end=sent_end,
            ))

        return triggers

    def build_sync(
        self,
        words: list[WordTiming],
        scene_start_frame: int = 0,
        scene_duration_frames: int | None = None,
    ) -> SyncResult:
        """Build complete sync result — frame mappings + triggers.

        Convenience wrapper that calls both ``map_words`` and
        ``generate_triggers`` in one shot.
        """
        mapped = self.map_words(words, scene_start_frame)
        triggers = self.generate_triggers(words, scene_start_frame, scene_duration_frames)
        total_frames = len(triggers)
        total_duration_ms = sum(w.endMs - w.startMs for w in words) if words else 0.0
        return SyncResult(
            words=mapped,
            triggers=triggers,
            fps=self.fps,
            total_frames=total_frames,
            total_duration_ms=total_duration_ms,
        )


# ------------------------------------------------------------------
# standalone helpers
# ------------------------------------------------------------------

def ms_to_frame(ms: float, fps: int) -> int:
    """Convert milliseconds to frame number (floor)."""
    return WordFrameMapper.ms_to_frame(ms, fps)


def frame_to_ms(frame: int, fps: int) -> float:
    """Convert frame number to milliseconds."""
    return WordFrameMapper.frame_to_ms(frame, fps)


def tokenize_with_punctuation(text: str) -> list[str]:
    """Split text into tokens, keeping punctuation separate.

    Example:
        ``"Hello, world!"`` -> ``["Hello", ",", "world", "!"]``
    """
    return _WORD_TOKEN_RE.findall(text)
