"""Tests for forced alignment quality scoring and metadata propagation."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# pylint: disable=protected-access  # tests exercise internals


# ---------------------------------------------------------------------------
# AlignmentResult / AlignmentMetadata shape
# ---------------------------------------------------------------------------

class TestAlignmentResult:
    def test_is_list_and_carries_metadata(self):
        from videoforge.audio.forced_align import AlignmentMetadata, AlignmentResult
        meta = AlignmentMetadata(source="aeneas", confidence=0.95, fallback_used=False)
        result = AlignmentResult(
            [{"text": "hi", "startMs": 0.0, "endMs": 100.0}], metadata=meta,
        )
        assert len(result) == 1
        assert result[0]["text"] == "hi"
        assert result.metadata is meta

    def test_default_metadata_none(self):
        from videoforge.audio.forced_align import AlignmentResult
        result = AlignmentResult()
        assert result.metadata is None

    def test_iteration_backwards_compatible(self):
        from videoforge.audio.forced_align import AlignmentResult
        items = [{"text": "a", "startMs": 0.0, "endMs": 1.0}]
        result = AlignmentResult(items)
        assert list(result) == items


# ---------------------------------------------------------------------------
# forced_align — edge cases
# ---------------------------------------------------------------------------

class TestForcedAlignEdgeCases:
    def test_empty_text(self):
        from videoforge.audio.forced_align import forced_align
        result = forced_align("", "/fake.wav")
        assert len(result) == 0
        assert result.metadata.source == "none"
        assert result.metadata.confidence == 1.0
        assert result.metadata.fallback_used is False

    def test_missing_wav_returns_estimate_with_low_confidence(self):
        from videoforge.audio.forced_align import forced_align
        result = forced_align("Hello world", "/nonexistent.wav")
        assert len(result) == 2
        assert result.metadata.source == "punctuation_estimate"
        assert result.metadata.confidence == 0.4
        assert result.metadata.fallback_used is True


# ---------------------------------------------------------------------------
# forced_align — backend-specific paths
# ---------------------------------------------------------------------------

class TestForcedAlignBackends:
    def test_aeneas_success(self, tmp_path: Path):
        wav = tmp_path / "test.wav"
        wav.write_bytes(b"\x00" * 1000)

        from videoforge.audio.forced_align import forced_align
        with patch("videoforge.audio.forced_align._align_aeneas") as mock:
            mock.return_value = [
                {"text": "Hello", "startMs": 0.0, "endMs": 500.0},
                {"text": "world", "startMs": 500.0, "endMs": 1000.0},
            ]
            result = forced_align("Hello world", str(wav))

        assert len(result) == 2
        assert result.metadata.source == "aeneas"
        assert result.metadata.confidence == 0.95
        assert result.metadata.fallback_used is False
        assert result.metadata.attempted_backends == ("aeneas",)

    def test_aeneas_fails_whisper_succeeds(self, tmp_path: Path):
        wav = tmp_path / "test.wav"
        wav.write_bytes(b"\x00" * 1000)

        from videoforge.audio.forced_align import forced_align
        with (
            patch("videoforge.audio.forced_align._align_aeneas", return_value=None),
            patch("videoforge.audio.forced_align._align_whisper") as mock_w,
        ):
            mock_w.return_value = [
                {"text": "Hello", "startMs": 0.0, "endMs": 500.0},
                {"text": "world", "startMs": 500.0, "endMs": 1000.0},
            ]
            result = forced_align("Hello world", str(wav))

        assert result.metadata.source == "whisper"
        assert result.metadata.confidence == 0.85
        assert result.metadata.fallback_used is True
        assert result.metadata.attempted_backends == ("aeneas", "whisper")

    def test_aeneas_whisper_fail_espeak_succeeds(self, tmp_path: Path):
        wav = tmp_path / "test.wav"
        wav.write_bytes(b"\x00" * 1000)

        from videoforge.audio.forced_align import forced_align
        with (
            patch("videoforge.audio.forced_align._align_aeneas", return_value=None),
            patch("videoforge.audio.forced_align._align_whisper", return_value=None),
            patch("videoforge.audio.forced_align._align_espeak") as mock_e,
        ):
            mock_e.return_value = [
                {"text": "Hello", "startMs": 0.0, "endMs": 500.0},
                {"text": "world", "startMs": 500.0, "endMs": 1000.0},
            ]
            result = forced_align("Hello world", str(wav))

        assert result.metadata.source == "espeak"
        assert result.metadata.confidence == 0.60
        assert result.metadata.fallback_used is True
        assert result.metadata.attempted_backends == ("aeneas", "whisper", "espeak")

    def test_all_backends_fail_punctuation_fallback(self, tmp_path: Path):
        wav = tmp_path / "test.wav"
        wav.write_bytes(b"\x00" * 1000)

        from videoforge.audio.forced_align import forced_align
        with (
            patch("videoforge.audio.forced_align._align_aeneas", return_value=None),
            patch("videoforge.audio.forced_align._align_whisper", return_value=None),
            patch("videoforge.audio.forced_align._align_espeak", return_value=None),
        ):
            result = forced_align("Hello world", str(wav))

        assert len(result) == 2
        assert result.metadata.source == "punctuation_estimate"
        assert result.metadata.confidence == 0.4
        assert result.metadata.fallback_used is True
        assert result.metadata.attempted_backends == ("aeneas", "whisper", "espeak")

    def test_backend_raises_exception(self, tmp_path: Path):
        """Exception from backend is caught, next backend tried."""
        wav = tmp_path / "test.wav"
        wav.write_bytes(b"\x00" * 1000)

        from videoforge.audio.forced_align import forced_align
        with (
            patch("videoforge.audio.forced_align._align_aeneas", side_effect=RuntimeError("boom")) as mock_a,
            patch("videoforge.audio.forced_align._align_whisper") as mock_w,
        ):
            mock_a.side_effect = RuntimeError("boom")
            mock_w.return_value = [
                {"text": "Hello", "startMs": 0.0, "endMs": 500.0},
            ]
            result = forced_align("Hello world", str(wav))

        assert result.metadata.source == "whisper"
        assert mock_a.call_count == 1
        assert mock_w.call_count == 1


# ---------------------------------------------------------------------------
# Integration: generate_audio includes alignment_metadata
# ---------------------------------------------------------------------------

class TestGenerateAudioMetadata:
    def test_alignment_metadata_in_return_dict(self, tmp_path: Path):
        wav = tmp_path / "audio.wav"
        from videoforge.audio.forced_align import AlignmentMetadata, AlignmentResult
        from videoforge.engine.tts import generate_audio

        fake_timings = [
            {"text": "Hello", "startMs": 0.0, "endMs": 100.0},
            {"text": "world", "startMs": 100.0, "endMs": 200.0},
        ]
        fake_meta = AlignmentMetadata(
            source="whisper", confidence=0.85, fallback_used=True,
            attempted_backends=("aeneas", "whisper"),
        )

        with (
            patch("videoforge.engine.tts.requests.post") as mock_post,
            patch("videoforge.engine.tts._wav_duration", return_value=0.5),
            patch("videoforge.audio.forced_align.forced_align") as mock_fa,
        ):
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_resp.headers = {"content-type": "audio/wav"}
            mock_resp.content = b"\x00" * 1000
            mock_post.return_value = mock_resp

            mock_fa.return_value = AlignmentResult(fake_timings, metadata=fake_meta)

            result = generate_audio("Hello world", str(wav))

        assert "alignment_metadata" in result
        meta = result["alignment_metadata"]
        assert meta["source"] == "whisper"
        assert meta["confidence"] == 0.85
        assert meta["fallback_used"] is True
        assert meta["attempted_backends"] == ["aeneas", "whisper"]

    def test_alignment_metadata_fallback_when_forced_align_raises(self, tmp_path: Path):
        """When forced_align raises, metadata reflects failure and no fabricated timings are returned.

        We no longer fall back to even-distribution word timestamps — that's
        the regression `test_no_fabricated_timings.py` prevents.  Surface the
        failure in metadata + an empty word_timestamps list.
        """
        wav = tmp_path / "audio.wav"
        from videoforge.engine.tts import generate_audio

        with (
            patch("videoforge.engine.tts.requests.post") as mock_post,
            patch("videoforge.engine.tts._wav_duration", return_value=0.5),
            patch("videoforge.audio.forced_align.forced_align", side_effect=RuntimeError("align failed")),
        ):
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_resp.headers = {"content-type": "audio/wav"}
            mock_resp.content = b"\x00" * 1000
            mock_post.return_value = mock_resp

            result = generate_audio("Hello world", str(wav))

        assert "alignment_metadata" in result
        assert result["alignment_metadata"]["source"] == "failed"
        assert result["alignment_metadata"]["fallback_used"] is True
        # Word timestamps must be empty — we never fabricate.
        assert result["word_timestamps"] == []


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

class TestPhraseGrouping:
    def test_groups_words_by_size(self):
        from videoforge.audio.forced_align import _group_phrases
        words = "hello world this is a test".split()
        groups = _group_phrases(words, group_size=2)
        assert groups == [["hello", "world"], ["this", "is"], ["a", "test"]]

    def test_last_group_shorter(self):
        from videoforge.audio.forced_align import _group_phrases
        words = "hello world this".split()
        groups = _group_phrases(words, group_size=4)
        assert groups == [["hello", "world", "this"]]

    def test_empty_returns_empty(self):
        from videoforge.audio.forced_align import _group_phrases
        assert _group_phrases([], group_size=4) == []


class TestInterpolateWordTimes:
    def test_interpolates_evenly(self):
        from videoforge.audio.forced_align import _interpolate_word_times
        words = ["a", "b", "c"]
        result = _interpolate_word_times(words, 0.0, 300.0)
        assert len(result) == 3
        assert result[0] == {"text": "a", "startMs": 0.0, "endMs": 100.0}
        assert result[1] == {"text": "b", "startMs": 100.0, "endMs": 200.0}
        assert result[2] == {"text": "c", "startMs": 200.0, "endMs": 300.0}

    def test_single_word(self):
        from videoforge.audio.forced_align import _interpolate_word_times
        result = _interpolate_word_times(["only"], 100.0, 500.0)
        assert result == [{"text": "only", "startMs": 100.0, "endMs": 500.0}]

    def test_empty_returns_empty(self):
        from videoforge.audio.forced_align import _interpolate_word_times
        assert _interpolate_word_times([], 0.0, 0.0) == []


class TestMatchWordsToInput:
    def test_exact_match_same_count(self):
        from videoforge.audio.forced_align import _match_words_to_input
        input_w = ["hello", "world"]
        whisper_w = [
            {"text": "Hello", "startMs": 0.0, "endMs": 500.0},
            {"text": "world", "startMs": 500.0, "endMs": 1000.0},
        ]
        result = _match_words_to_input(input_w, whisper_w)
        assert len(result) == 2
        assert result[0]["text"] == "hello"
        assert result[1]["text"] == "world"
        assert result[0]["startMs"] == 0.0

    def test_whisper_fewer_words_falls_back_to_interpolate(self):
        from videoforge.audio.forced_align import _match_words_to_input
        input_w = ["hello", "beautiful", "world"]
        whisper_w = [
            {"text": "Hello", "startMs": 100.0, "endMs": 300.0},
            {"text": "world", "startMs": 300.0, "endMs": 900.0},
        ]
        result = _match_words_to_input(input_w, whisper_w)
        # Falls back to interpolation across whisper span
        assert len(result) == 3
        assert result[0]["text"] == "hello"
        assert result[1]["text"] == "beautiful"
        assert result[2]["text"] == "world"
        # Whisper span: 100-900 = 800ms => 266.6ms per word
        assert result[0]["startMs"] == 100.0
        assert result[2]["endMs"] == 900.0

    def test_empty_input_returns_empty(self):
        from videoforge.audio.forced_align import _match_words_to_input
        assert _match_words_to_input([], [{"text": "x", "startMs": 0.0, "endMs": 1.0}]) == []

    def test_empty_whisper_returns_empty(self):
        from videoforge.audio.forced_align import _match_words_to_input
        assert _match_words_to_input(["hi"], []) == []


class TestWhisperModelCache:
    def test_get_whisper_caches_model(self):
        from videoforge.audio.forced_align import _WHISPER_MODEL_CACHE, _get_whisper

        _WHISPER_MODEL_CACHE.clear()
        # Patch at the module-import level inside _get_whisper
        import builtins
        orig_import = builtins.__import__

        def _fake_import(name, *args, **kwargs):
            if name == "whisper":
                class FakeWhisper:
                    @staticmethod
                    def load_model(name):
                        return MagicMock()
                return FakeWhisper()
            return orig_import(name, *args, **kwargs)

        with patch.dict(_WHISPER_MODEL_CACHE, clear=True):
            with patch("builtins.__import__", side_effect=_fake_import):
                m1 = _get_whisper("base")
                m2 = _get_whisper("base")
                assert m1 is m2


class TestPunctuationAwareEstimate:
    def test_distributes_with_punctuation_pause(self):
        from videoforge.audio.forced_align import _punctuation_aware_estimate
        result = _punctuation_aware_estimate("Hello world. Next sentence.", 10.0)
        assert len(result) == 4
        assert result[0]["text"] == "Hello"
        assert result[-1]["endMs"] == 10000.0
        # Word after punctuation ("Next") should have wider span than "world"
        assert result[2]["endMs"] - result[2]["startMs"] > result[1]["endMs"] - result[1]["startMs"]

    def test_empty_text_returns_empty(self):
        from videoforge.audio.forced_align import _punctuation_aware_estimate
        assert _punctuation_aware_estimate("", 10.0) == []

    def test_zero_duration_uses_fallback(self):
        from videoforge.audio.forced_align import _punctuation_aware_estimate
        result = _punctuation_aware_estimate("Hello world", 0.0)
        assert len(result) == 2
        assert result[-1]["endMs"] > 0  # uses len(words) * 400 fallback


class TestWavDurationSafe:
    def test_missing_file_returns_zero(self):
        from videoforge.audio.forced_align import _wav_duration_safe
        assert _wav_duration_safe("/nonexistent/file.wav") == 0.0

    def test_valid_wav_returns_duration(self, tmp_path: Path):
        from videoforge.audio.forced_align import _wav_duration_safe
        import struct, wave
        wav = tmp_path / "test.wav"
        sr = 24000
        n = sr  # 1 second
        with wave.open(str(wav), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(struct.pack(f"<{n}h", *([0] * n)))
        dur = _wav_duration_safe(str(wav))
        assert dur == pytest.approx(1.0, abs=0.05)


class TestAeneasAvailable:
    def test_aeneas_not_available_returns_false(self):
        from videoforge.audio.forced_align import _aeneas_available
        with patch("videoforge.audio.forced_align._aeneas_available", return_value=False):
            assert not _aeneas_available()


class TestAeneasIntegration:
    def test_align_aeneas_not_installed_returns_none(self):
        from videoforge.audio.forced_align import _align_aeneas
        with patch("videoforge.audio.forced_align._aeneas_available", return_value=False):
            result = _align_aeneas("hello world", "/fake.wav", "en")
        assert result is None


class TestEspeakIntegration:
    def test_align_espeak_no_binary_returns_none(self):
        from videoforge.audio.forced_align import _align_espeak
        with patch("shutil.which", return_value=None):
            result = _align_espeak("hello world", "/fake.wav", "en")
        assert result is None

    def test_phone_counts_fallback_on_missing_binary(self):
        from videoforge.audio.forced_align import _phone_counts_per_word
        with patch("subprocess.run") as mock_run:
            mock_resp = MagicMock()
            mock_resp.returncode = 1
            mock_run.return_value = mock_resp
            result = _phone_counts_per_word("hello world", "en")
        assert result is None


class TestForcedAlignIntegration:
    """Integration-style tests with real WAV files (no real backends)."""

    def test_real_wav_punctuation_fallback(self, tmp_path: Path, sample_wav_bytes):
        """With a real WAV but no backends, uses punctuation-aware estimate."""
        wav = tmp_path / "test.wav"
        wav.write_bytes(sample_wav_bytes)

        from videoforge.audio.forced_align import forced_align
        with (
            patch("videoforge.audio.forced_align._align_aeneas", return_value=None),
            patch("videoforge.audio.forced_align._align_whisper", return_value=None),
            patch("videoforge.audio.forced_align._align_espeak", return_value=None),
        ):
            result = forced_align("Hello world, this is a test.", str(wav))

        assert len(result) == 6
        assert result.metadata.source == "punctuation_estimate"
        assert result.metadata.fallback_used is True
        assert all(isinstance(w["startMs"], (int, float)) for w in result)
        assert all(isinstance(w["endMs"], (int, float)) for w in result)
        assert result[-1]["endMs"] == round(result[-1]["endMs"], 1)  # rounded
        assert result[0]["text"] == "Hello"

    def test_alignment_result_backwards_compatible_dict(self):
        """AlignmentResult behaves like plain list of dicts."""
        from videoforge.audio.forced_align import AlignmentResult
        data = [
            {"text": "hello", "startMs": 0.0, "endMs": 100.0},
            {"text": "world", "startMs": 100.0, "endMs": 200.0},
        ]
        result = AlignmentResult(data)
        assert json.dumps(result) == json.dumps(data)  # serdes compatible

    def test_confidence_vs_source_mapping_complete(self):
        """Every source key has a confidence value."""
        from videoforge.audio.forced_align import _SOURCE_CONFIDENCE
        assert _SOURCE_CONFIDENCE["aeneas"] == 0.95
        assert _SOURCE_CONFIDENCE["whisper"] == 0.85
        assert _SOURCE_CONFIDENCE["espeak"] == 0.60
        assert _SOURCE_CONFIDENCE["punctuation_estimate"] == 0.40
        assert _SOURCE_CONFIDENCE["none"] == 1.0
