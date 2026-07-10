"""Tests for word-to-frame synchronization engine.

Covers WordFrameMapper (map_words, generate_triggers, build_sync),
standalone helpers, and edge cases (empty, pauses, emphasis, punct).
"""

from __future__ import annotations

import math

import pytest

from videoforge.engine.models import WordTiming
from videoforge.sync.word_frame_sync import (
    FrameTrigger,
    SyncResult,
    WordFrameInfo,
    WordFrameMapper,
    frame_to_ms,
    ms_to_frame,
    tokenize_with_punctuation,
)


# ======================================================================
# WordFrameMapper.map_words
# ======================================================================

FPS = 30
MS_PER_FRAME = 1000 / FPS  # 33.33...


def _wt(text: str, start_ms: float, end_ms: float) -> WordTiming:
    return WordTiming(text=text, startMs=start_ms, endMs=end_ms)


class TestMapWordsEmpty:
    def test_empty_list(self):
        mapper = WordFrameMapper(fps=FPS)
        assert mapper.map_words([]) == []


class TestMapWordsSingleWord:
    def test_single_word(self):
        """Single word spanning 1 frame maps correctly."""
        mapper = WordFrameMapper(fps=FPS)
        # 30fps, 1 frame = 33.33ms; use 32ms to stay clearly within 1 frame
        words = [_wt("Hello", 0.0, 32.0)]
        result = mapper.map_words(words)

        assert len(result) == 1
        info = result[0]
        assert info.text == "Hello"
        assert info.startFrame == 0
        assert info.endFrame == 1  # exclusive — one active frame
        assert info.durationFrames == 1
        assert not info.is_punctuation
        assert not info.has_pause_before

    def test_single_word_multi_frame(self):
        """Word spanning multiple frames."""
        mapper = WordFrameMapper(fps=FPS)
        words = [_wt("Hello", 0.0, 200.0)]
        result = mapper.map_words(words)

        assert len(result) == 1
        info = result[0]
        assert info.startFrame == 0
        assert info.endFrame == 6  # ceil(200 * 30 / 1000) = ceil(6.0) = 6
        assert info.durationFrames == 6

    def test_word_starts_and_ends_same_frame(self):
        """Word shorter than 1 frame still occupies that frame."""
        mapper = WordFrameMapper(fps=FPS)
        # 10ms is less than 1 frame (33.33ms)
        words = [_wt("Hi", 100.0, 110.0)]
        result = mapper.map_words(words)

        assert len(result) == 1
        info = result[0]
        assert info.startFrame == 3  # int(100 * 30 / 1000) = 3
        assert info.endFrame == 4  # ceil(110 * 30 / 1000) = ceil(3.3) = 4
        assert info.durationFrames == 1


class TestMapWordsMultiple:
    def test_two_words_contiguous(self):
        mapper = WordFrameMapper(fps=FPS)
        words = [
            _wt("Hello", 0.0, 100.0),
            _wt("world", 100.0, 200.0),
        ]
        result = mapper.map_words(words)

        assert len(result) == 2
        assert result[0].text == "Hello"
        assert result[1].text == "world"
        assert result[0].endFrame == result[1].startFrame  # contiguous
        assert not result[1].has_pause_before

    def test_pause_between_words(self):
        """Gap >= threshold marks has_pause_before."""
        mapper = WordFrameMapper(fps=FPS, pause_threshold_ms=150.0)
        words = [
            _wt("Hello", 0.0, 100.0),
            _wt("world", 300.0, 400.0),  # 200ms gap > 150ms
        ]
        result = mapper.map_words(words)

        assert result[0].has_pause_before is False
        assert result[1].has_pause_before is True

    def test_small_gap_not_pause(self):
        """Gap below threshold is not a pause."""
        mapper = WordFrameMapper(fps=FPS, pause_threshold_ms=150.0)
        words = [
            _wt("Hello", 0.0, 100.0),
            _wt("world", 120.0, 200.0),  # 20ms gap < 150ms
        ]
        result = mapper.map_words(words)
        assert result[1].has_pause_before is False

    def test_scene_start_frame_offset(self):
        mapper = WordFrameMapper(fps=FPS)
        words = [_wt("Hello", 0.0, 100.0)]
        result = mapper.map_words(words, scene_start_frame=50)

        assert len(result) == 1
        assert result[0].startFrame == 50
        assert result[0].endFrame == 53  # ceil(100*30/1000) + 50 = 3 + 50


class TestMapWordsPunctuation:
    def test_standalone_punctuation(self):
        mapper = WordFrameMapper(fps=FPS)
        words = [
            _wt("Hello", 0.0, 100.0),
            _wt(",", 100.0, 120.0),
            _wt("world", 120.0, 200.0),
        ]
        result = mapper.map_words(words)

        assert result[0].is_punctuation is False
        assert result[1].is_punctuation is True
        assert result[1].is_sentence_end is False

    def test_sentence_end_period(self):
        mapper = WordFrameMapper(fps=FPS)
        words = [
            _wt("Hello", 0.0, 100.0),
            _wt(".", 100.0, 120.0),
        ]
        result = mapper.map_words(words)
        assert result[1].is_punctuation is True
        assert result[1].is_sentence_end is True

    def test_sentence_end_exclamation(self):
        mapper = WordFrameMapper(fps=FPS)
        words = [_wt("Wow", 0.0, 100.0), _wt("!", 100.0, 120.0)]
        result = mapper.map_words(words)
        assert result[1].is_sentence_end is True

    def test_question_mark(self):
        mapper = WordFrameMapper(fps=FPS)
        words = [_wt("Really", 0.0, 100.0), _wt("?", 100.0, 120.0)]
        result = mapper.map_words(words)
        assert result[1].is_sentence_end is True

    def text_attached_punctuation(self):
        """Word with trailing punctuation like 'Hello.'"""
        mapper = WordFrameMapper(fps=FPS)
        words = [_wt("Hello.", 0.0, 100.0)]
        result = mapper.map_words(words)
        assert result[0].is_punctuation is True
        assert result[0].is_sentence_end is True


class TestMapWordsEmphasis:
    def test_equal_duration_no_emphasis(self):
        """Words of same length and duration get ~0 emphasis."""
        mapper = WordFrameMapper(fps=FPS)
        words = [
            _wt("one", 0.0, 100.0),
            _wt("two", 100.0, 200.0),
            _wt("three", 200.0, 320.0),
        ]
        result = mapper.map_words(words)
        # All ~equivalent duration per char → ~equal, low emphasis
        for info in result:
            assert info.emphasis < 0.3

    def test_slow_word_gets_emphasis(self):
        """Word spoken much slower than neighbors gets high emphasis."""
        mapper = WordFrameMapper(fps=FPS)
        words = [
            _wt("a", 0.0, 50.0),
            _wt("very", 50.0, 500.0),  # very slow — 450ms for 3 chars = 150ms/char
            _wt("long", 500.0, 550.0),
        ]
        result = mapper.map_words(words)
        # "very" should have highest emphasis
        emph = [w.emphasis for w in result]
        assert emph[1] > 0.5
        # The slow word should be > fast neighbors
        assert emph[1] > emph[0]
        assert emph[1] > emph[2]


class TestMapWordsEdgeCases:
    def test_zero_duration_word(self):
        """Word with 0 duration maps to 1 frame."""
        mapper = WordFrameMapper(fps=FPS)
        words = [_wt("Ah", 100.0, 100.0)]
        result = mapper.map_words(words)
        assert result[0].durationFrames >= 1

    def test_negative_gap_not_treated_as_pause(self):
        """Overlapping words (negative gap) not marked as pause."""
        mapper = WordFrameMapper(fps=FPS)
        words = [
            _wt("Hello", 0.0, 150.0),
            _wt("world", 100.0, 200.0),  # starts before "Hello" ends
        ]
        result = mapper.map_words(words)
        assert result[1].has_pause_before is False


# ======================================================================
# WordFrameMapper.generate_triggers
# ======================================================================

class TestGenerateTriggers:
    def test_empty_words(self):
        mapper = WordFrameMapper(fps=FPS)
        assert mapper.generate_triggers([]) == []

    def test_single_word_triggers(self):
        mapper = WordFrameMapper(fps=FPS)
        words = [_wt("Hello", 0.0, 32.0)]
        triggers = mapper.generate_triggers(words)

        assert len(triggers) == 1
        assert triggers[0].frame == 0
        assert triggers[0].words_starting == ["Hello"]
        assert triggers[0].words_active == ["Hello"]
        assert triggers[0].words_ending == ["Hello"]

    def test_active_across_frames(self):
        """Word spanning 3 frames: active on 0,1,2; ending on 2."""
        mapper = WordFrameMapper(fps=FPS)
        # 83ms at 30fps → frames 0,1,2 (3 frames, since ceil(83*30/1000 - eps) = 3)
        words = [_wt("Long", 0.0, 83.0)]
        triggers = mapper.generate_triggers(words)

        assert len(triggers) == 3
        for t in triggers:
            assert "Long" in t.words_active
        assert triggers[0].words_starting == ["Long"]
        assert triggers[2].words_ending == ["Long"]

    def test_multi_word_phases(self):
        """Two words back-to-back: contiguous, no overlap."""
        mapper = WordFrameMapper(fps=FPS)
        words = [
            _wt("Hello", 0.0, 100.0),
            _wt("world", 100.0, 200.0),
        ]
        triggers = mapper.generate_triggers(words)

        # Hello: frames [0, 3), world: frames [3, 6)
        # Hello ends on frame 2, world starts on frame 3
        hello_ending_frames = [
            t.frame for t in triggers if "Hello" in t.words_ending
        ]
        world_starting_frames = [
            t.frame for t in triggers if "world" in t.words_starting
        ]
        assert len(hello_ending_frames) >= 1
        assert len(world_starting_frames) >= 1
        # Contiguous — ending frame is right before starting frame
        assert hello_ending_frames[0] + 1 == world_starting_frames[0]

    def test_sentence_end_in_triggers(self):
        mapper = WordFrameMapper(fps=FPS)
        words = [
            _wt("Done", 0.0, 100.0),
            _wt(".", 100.0, 120.0),
        ]
        triggers = mapper.generate_triggers(words)

        period_trigger = next(t for t in triggers if "." in t.words_ending)
        assert period_trigger.has_sentence_end is True

    def test_emphasis_in_triggers(self):
        """Emphasized words appear in words_emphasized."""
        mapper = WordFrameMapper(fps=FPS)
        words = [
            _wt("a", 0.0, 30.0),
            _wt("very", 30.0, 400.0),  # much slower → emphasis > 0.6
            _wt("fast", 400.0, 430.0),
        ]
        triggers = mapper.generate_triggers(words)

        frames_with_very = [t for t in triggers if "very" in t.words_active]
        assert frames_with_very  # "very" appears on at least one frame
        # "very" should be in words_emphasized on at least one frame
        emph_frames = [t for t in triggers if "very" in t.words_emphasized]
        assert len(emph_frames) > 0

    def test_explicit_duration_pads_triggers(self):
        """scene_duration_frames longer than audio produces silent frames."""
        mapper = WordFrameMapper(fps=FPS)
        words = [_wt("Hi", 0.0, 33.0)]
        triggers = mapper.generate_triggers(words, scene_duration_frames=5)

        assert len(triggers) == 5
        # Last 4 frames should have empty active lists
        assert triggers[0].words_active == ["Hi"]
        for t in triggers[1:]:
            assert t.words_active == []

    def test_sentence_end_resets(self):
        """has_sentence_end only true on ending frame, not all frames."""
        mapper = WordFrameMapper(fps=FPS)
        words = [
            _wt("End", 0.0, 100.0),
            _wt(".", 100.0, 120.0),
            _wt("Next", 120.0, 200.0),
        ]
        triggers = mapper.generate_triggers(words)

        sent_end_frames = [t.frame for t in triggers if t.has_sentence_end]
        assert len(sent_end_frames) == 1  # only when period ends
        # Period should end on specific frame
        dot_ending = [t.frame for t in triggers if "." in t.words_ending]
        assert sent_end_frames == dot_ending


# ======================================================================
# WordFrameMapper.build_sync
# ======================================================================

class TestBuildSync:
    def test_build_sync_includes_both(self):
        mapper = WordFrameMapper(fps=FPS)
        words = [_wt("Hello", 0.0, 83.0)]
        result = mapper.build_sync(words)

        assert isinstance(result, SyncResult)
        assert len(result.words) == 1
        assert len(result.triggers) == 3  # frames 0,1,2
        assert result.fps == FPS
        assert result.total_frames == 3
        assert result.total_duration_ms == 83.0

    def test_build_sync_explicit_duration(self):
        mapper = WordFrameMapper(fps=FPS)
        words = [_wt("Hi", 0.0, 33.0)]
        result = mapper.build_sync(words, scene_duration_frames=10)

        assert result.total_frames == 10
        assert len(result.triggers) == 10

    def test_build_sync_empty(self):
        mapper = WordFrameMapper(fps=FPS)
        result = mapper.build_sync([])
        assert result.words == []
        assert result.triggers == []
        assert result.total_frames == 0
        assert result.total_duration_ms == 0.0


# ======================================================================
# Standalone helpers
# ======================================================================

class TestMsToFrame:
    def test_conversion(self):
        assert ms_to_frame(0.0, 30) == 0
        assert ms_to_frame(33.33, 30) == 0  # floor
        assert ms_to_frame(33.34, 30) == 1
        assert ms_to_frame(1000.0, 30) == 30

    def test_round_trip(self):
        """ms -> frame -> ms should not gain time."""
        ms = 500.0
        f = ms_to_frame(ms, 30)
        back = frame_to_ms(f, 30)
        assert back <= ms


class TestFrameToMs:
    def test_conversion(self):
        assert frame_to_ms(0, 30) == 0.0
        assert frame_to_ms(1, 30) == pytest.approx(33.33, rel=0.01)
        assert frame_to_ms(30, 30) == 1000.0


class TestTokenizeWithPunctuation:
    def test_simple_sentence(self):
        assert tokenize_with_punctuation("Hello, world!") == ["Hello", ",", "world", "!"]

    def test_no_punctuation(self):
        assert tokenize_with_punctuation("Hello world") == ["Hello", "world"]

    def test_empty(self):
        assert tokenize_with_punctuation("") == []

    def test_only_punctuation(self):
        assert tokenize_with_punctuation("...") == [".", ".", "."]

    def test_preserves_case(self):
        assert tokenize_with_punctuation("Hello World") == ["Hello", "World"]
