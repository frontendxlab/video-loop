"""Tests for timeline manager — frame accuracy, audio sync, validation."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from videoforge.engine.models import (
    AudioTrack,
    SceneDefinition,
    SceneType,
    VideoDefinition,
    WordTiming,
)
from videoforge.engine.timeline_manager import (
    FPS,
    TOTAL_FRAMES,
    TimelineManager,
    TimelineValidation,
)


# ──────────────────────────────────────────────
# fixtures
# ──────────────────────────────────────────────

@pytest.fixture
def sample_scenes() -> list[SceneDefinition]:
    """5 scenes summing to 1800 frames (= 60s @ 30fps for fast tests)."""
    return [
        SceneDefinition(type=SceneType.TITLE, duration=300, title="Intro"),
        SceneDefinition(type=SceneType.BULLET, duration=540, points=["A", "B", "C", "D"]),
        SceneDefinition(type=SceneType.TITLE, duration=180, title="Section 1"),
        SceneDefinition(type=SceneType.CODE, duration=480, code="x = 1", lang="python"),
        SceneDefinition(type=SceneType.OUTRO, duration=300, title="End", cta="Subscribe"),
    ]


@pytest.fixture
def sample_transitions() -> list[dict]:
    return [
        {"from": 0, "to": 1, "type": "fade", "duration_frames": 15},
        {"from": 1, "to": 2, "type": "slide", "duration_frames": 20},
        {"from": 2, "to": 3, "type": "wipe", "duration_frames": 15},
        {"from": 3, "to": 4, "type": "dissolve", "duration_frames": 10},
    ]


@pytest.fixture
def sample_word_timings() -> list[WordTiming]:
    """1.5s of narrated words."""
    return [
        WordTiming(text="Hello", startMs=0.0, endMs=300.0),
        WordTiming(text="world", startMs=350.0, endMs=700.0),
        WordTiming(text="this", startMs=750.0, endMs=950.0),
        WordTiming(text="is", startMs=980.0, endMs=1100.0),
        WordTiming(text="fine", startMs=1150.0, endMs=1500.0),
    ]


@pytest.fixture
def timeline_10min_scenes_json(tmp_path: Path) -> Path:
    """Create a realistic 18000-frame scenes.json."""
    scenes = []
    offset = 0
    durations = [300, 540, 180, 720, 600, 600, 180, 840, 600, 900,
                 180, 720, 720, 840, 180, 720, 720, 180, 840, 720,
                 600, 600, 180, 720, 660, 900, 600, 360, 180, 600,
                 420, 540, 360]
    for i, d in enumerate(durations):
        scenes.append({
            "index": i,
            "type": "bullet" if i % 2 == 0 else "code",
            "duration_frames": d,
            "start_frame": offset,
            "title": f"Scene {i}" if i % 3 == 0 else "",
        })
        offset += d

    data = {
        "meta": {
            "title": "Test 10min Video",
            "fps": 30,
            "total_frames": 18000,
            "duration_seconds": 600,
            "duration_display": "10:00",
        },
        "scenes": scenes,
        "transitions": [],
    }
    p = tmp_path / "scenes.json"
    p.write_text(json.dumps(data, indent=2))
    return p


# ──────────────────────────────────────────────
# construction & factories
# ──────────────────────────────────────────────

class TestConstruction:
    def test_from_scenes(self, sample_scenes):
        mgr = TimelineManager(sample_scenes)
        assert len(mgr.scenes) == 5
        assert mgr.fps == 30
        assert mgr.total_frames == 18000

    def test_from_scenes_json(self, timeline_10min_scenes_json):
        mgr = TimelineManager.from_scenes_json(timeline_10min_scenes_json)
        assert len(mgr.scenes) == 33
        assert mgr.fps == 30
        assert mgr.total_frames == 18000

    def test_from_video_definition(self, sample_scenes):
        vd = VideoDefinition(
            title="Test",
            scenes=sample_scenes,
            audioTracks=[],
            captions=[],
        )
        mgr = TimelineManager.from_video_definition(vd)
        assert len(mgr.scenes) == 5

    def test_from_scene_dicts(self):
        dicts = [
            {"type": "title", "duration": 300, "title": "A"},
            {"type": "outro", "duration": 200, "title": "B"},
        ]
        mgr = TimelineManager.from_scene_dicts(dicts, fps=30, total_frames=500)
        assert len(mgr.scenes) == 2
        assert mgr.total_frames == 500


# ──────────────────────────────────────────────
# frame assignment
# ──────────────────────────────────────────────

class TestFrameAssignment:
    def test_assign_start_frames(self, sample_scenes):
        mgr = TimelineManager(sample_scenes)
        mgr.assign_start_frames()
        assert mgr.scenes[0].sceneStartFrame == 0
        assert mgr.scenes[1].sceneStartFrame == 300
        assert mgr.scenes[2].sceneStartFrame == 300 + 540
        total = sum(s.duration for s in mgr.scenes)
        assert mgr.scenes[-1].sceneStartFrame + mgr.scenes[-1].duration == total

    def test_assign_start_frames_recalculates(self, sample_scenes):
        mgr = TimelineManager(sample_scenes)
        mgr.scenes[1].duration = 600  # change after initial assign
        mgr.assign_start_frames()
        assert mgr.scenes[2].sceneStartFrame == 300 + 600  # updated

    def test_auto_assign_on_validate(self, sample_scenes):
        mgr = TimelineManager(sample_scenes)
        # Don't call assign_start_frames — validate() should do it
        val = mgr.validate()
        assert mgr.scenes[1].sceneStartFrame != 0  # was assigned


# ──────────────────────────────────────────────
# validation
# ──────────────────────────────────────────────

class TestValidation:
    def test_valid_timeline(self, sample_scenes):
        mgr = TimelineManager(sample_scenes, total_frames=1800)
        mgr.assign_start_frames()
        val = mgr.validate()
        # 300+540+180+480+300 = 1800 ✓
        assert val.valid
        assert val.total_frames == 1800
        assert val.remaining_frames == 0

    def test_invalid_total_frames(self, sample_scenes):
        mgr = TimelineManager(sample_scenes, total_frames=1800)
        mgr.assign_start_frames()
        mgr.scenes[0].duration = 400  # now total = 1900
        val = mgr.validate()
        assert not val.valid
        assert val.total_frames == 1900
        assert len(val.frame_issues) > 0

    def test_narration_overflow(self, sample_scenes):
        # Scene 1 has 540 frames = 18000ms. Narration longer than that.
        long_narration = [
            WordTiming(text="A", startMs=0.0, endMs=20000.0),
        ]
        sample_scenes[1].wordTimestamps = long_narration
        mgr = TimelineManager(sample_scenes, total_frames=1800)
        val = mgr.validate()
        assert not val.valid
        assert len(val.narration_issues) > 0

    def test_no_narration_no_overflow(self, sample_scenes):
        mgr = TimelineManager(sample_scenes, total_frames=1800)
        val = mgr.validate()
        assert len(val.narration_issues) == 0

    def test_transition_boundary_check(self, sample_scenes, sample_transitions):
        # Make a transition exceed its scene duration
        sample_transitions[0]["duration_frames"] = 9999  # scene 0 has 300 frames
        mgr = TimelineManager(sample_scenes, transitions=sample_transitions, total_frames=1800)
        val = mgr.validate()
        assert any("Transition" in i for i in val.frame_issues)

    def test_10min_scenes_json_valid(self, timeline_10min_scenes_json):
        mgr = TimelineManager.from_scenes_json(timeline_10min_scenes_json)
        val = mgr.validate()
        assert val.valid, f"10min timeline invalid: {val.frame_issues + val.narration_issues}"
        assert val.total_frames == 18000
        assert val.scene_count == 33

    def test_validation_object_fields(self, sample_scenes):
        mgr = TimelineManager(sample_scenes, total_frames=1800)
        val = mgr.validate()
        assert isinstance(val, TimelineValidation)
        assert val.expected_frames == 1800
        assert len(val.scenes) == 5
        assert isinstance(val.scenes[0].duration_ms, float)
        assert isinstance(val.scenes[0].narration_end_ms, float)


# ──────────────────────────────────────────────
# repair
# ──────────────────────────────────────────────

class TestRepair:
    def test_repair_adds_frames(self, sample_scenes):
        mgr = TimelineManager(sample_scenes, total_frames=2000)  # 200 short
        actions = mgr.repair()
        assert len(actions) > 0
        total = sum(s.duration for s in mgr.scenes)
        assert total == 2000

    def test_repair_removes_frames(self, sample_scenes):
        mgr = TimelineManager(sample_scenes, total_frames=1500)  # 300 over
        actions = mgr.repair()
        assert len(actions) > 0
        total = sum(s.duration for s in mgr.scenes)
        assert total == 1500

    def test_repair_narration_overflow(self, sample_scenes):
        long_narration = [
            WordTiming(text="A", startMs=0.0, endMs=20000.0),  # 20s
        ]
        sample_scenes[1].wordTimestamps = long_narration
        mgr = TimelineManager(sample_scenes, total_frames=1800)
        actions = mgr.repair()
        assert any("extended" in a for a in actions)
        # Narration should now fit
        val = mgr.validate()
        assert len(val.narration_issues) == 0

    def test_repair_already_valid(self, sample_scenes):
        mgr = TimelineManager(sample_scenes, total_frames=1800)
        actions = mgr.repair()
        assert len(actions) == 0  # no repairs needed

    def test_repair_preserves_start_frames(self, sample_scenes):
        mgr = TimelineManager(sample_scenes, total_frames=2000)
        mgr.repair()
        # Start frames should be reassigned
        offset = 0
        for s in mgr.scenes:
            assert s.sceneStartFrame == offset
            offset += s.duration

    def test_repair_single_scene(self):
        scenes = [SceneDefinition(type=SceneType.TITLE, duration=100, title="X")]
        mgr = TimelineManager(scenes, total_frames=180)
        actions = mgr.repair()
        assert mgr.scenes[0].duration == 180


# ──────────────────────────────────────────────
# audio sync
# ──────────────────────────────────────────────

class TestAudioSync:
    def test_audio_tracks_empty_when_no_words(self, sample_scenes):
        mgr = TimelineManager(sample_scenes)
        mgr.assign_start_frames()
        tracks = mgr.audio_tracks()
        assert len(tracks) == 0  # no wordTimestamps

    def test_audio_tracks_from_words(self, sample_scenes, sample_word_timings):
        sample_scenes[0].wordTimestamps = sample_word_timings
        mgr = TimelineManager(sample_scenes)
        mgr.assign_start_frames()
        tracks = mgr.audio_tracks()
        assert len(tracks) == 1
        assert tracks[0].startFrame == 0
        assert tracks[0].durationFrames > 0

    def test_audio_tracks_multiple_scenes(self, sample_scenes, sample_word_timings):
        sample_scenes[0].wordTimestamps = sample_word_timings
        sample_scenes[2].wordTimestamps = sample_word_timings
        mgr = TimelineManager(sample_scenes)
        mgr.assign_start_frames()
        tracks = mgr.audio_tracks()
        assert len(tracks) == 2
        assert tracks[0].startFrame == 0
        assert tracks[1].startFrame == sample_scenes[2].sceneStartFrame

    def test_word_timing_sync(self, sample_word_timings):
        mgr = TimelineManager([])
        sync = mgr.word_timing_sync(sample_word_timings, scene_start_frame=300)
        assert "words" in sync
        assert len(sync["words"]) == 5
        first = sync["words"][0]
        assert first["text"] == "Hello"
        assert first["startFrame"] == 300  # 0ms → frame 300
        assert first["endFrame"] >= first["startFrame"]
        assert first["durationFrames"] >= 0

    def test_word_timing_sync_empty(self):
        mgr = TimelineManager([])
        sync = mgr.word_timing_sync([], scene_start_frame=0)
        assert sync == {"words": []}


# ──────────────────────────────────────────────
# export
# ──────────────────────────────────────────────

class TestExport:
    def test_to_scene_dicts(self, sample_scenes):
        mgr = TimelineManager(sample_scenes)
        mgr.assign_start_frames()
        dicts = mgr.to_scene_dicts()
        assert len(dicts) == 5
        assert dicts[0]["index"] == 0
        assert dicts[0]["start_frame"] == 0
        assert dicts[1]["start_frame"] == 300

    def test_to_scene_dicts_includes_timestamps(self, sample_scenes, sample_word_timings):
        sample_scenes[0].wordTimestamps = sample_word_timings
        mgr = TimelineManager(sample_scenes)
        mgr.assign_start_frames()
        dicts = mgr.to_scene_dicts()
        assert "wordTimestamps" in dicts[0]
        assert dicts[0]["wordTimestamps"][0]["text"] == "Hello"

    def test_to_video_definition(self, sample_scenes, sample_word_timings):
        sample_scenes[0].wordTimestamps = sample_word_timings
        mgr = TimelineManager(sample_scenes)
        mgr.assign_start_frames()
        vd = mgr.to_video_definition(title="My Video", voice="alba")
        assert isinstance(vd, VideoDefinition)
        assert vd.title == "My Video"
        assert vd.fps == 30
        assert len(vd.scenes) == 5
        assert len(vd.captions) == 5  # from scene 0 wordTimestamps

    def test_summary_output(self, sample_scenes):
        mgr = TimelineManager(sample_scenes, total_frames=1800)
        mgr.assign_start_frames()
        summary = mgr.summary()
        assert "Timeline:" in summary
        assert "1800" in summary or "1800" in summary
        assert "Scenes:" in summary
        assert "title" in summary
        assert "bullet" in summary


# ──────────────────────────────────────────────
# integration: scenes.json round-trip
# ──────────────────────────────────────────────

class TestRoundTrip:
    def test_round_trip_10min(self, timeline_10min_scenes_json, tmp_path):
        mgr = TimelineManager.from_scenes_json(timeline_10min_scenes_json)
        assert mgr.validate().valid
        # Export back
        dicts = mgr.to_scene_dicts()
        assert len(dicts) == 33
        total = sum(d["duration_frames"] for d in dicts)
        assert total == 18000

    def test_parse_from_existing_scenes_json(self):
        """Parse the real scenes.json from project root (flat list format)."""
        p = Path("scenes.json")
        if not p.exists():
            pytest.skip("scenes.json not found at project root")
        mgr = TimelineManager.from_scenes_json(p)
        # current scenes.json has 10 scenes (flat list, no meta)
        assert len(mgr.scenes) > 0
        assert mgr.fps == 30
        assert mgr.total_frames == 18000  # default


# ──────────────────────────────────────────────
# edge cases
# ──────────────────────────────────────────────

class TestEdgeCases:
    def test_empty_scenes(self):
        mgr = TimelineManager([])
        mgr.assign_start_frames()
        val = mgr.validate()
        assert not val.valid  # 0 != 18000
        assert "Total frames 0" in val.frame_issues[0]

    def test_single_scene(self):
        scenes = [SceneDefinition(type=SceneType.TITLE, duration=18000, title="Full video")]
        mgr = TimelineManager(scenes)
        val = mgr.validate()
        assert val.valid
        assert val.total_frames == 18000

    def test_zero_duration_scene(self):
        scenes = [
            SceneDefinition(type=SceneType.TITLE, duration=0, title="Empty"),
            SceneDefinition(type=SceneType.OUTRO, duration=18000, title="Rest"),
        ]
        mgr = TimelineManager(scenes)
        mgr.assign_start_frames()
        val = mgr.validate()
        assert not val.valid

    def test_large_narration_overflow_repaired(self):
        # 1 frame scene, 10s narration
        scenes = [
            SceneDefinition(
                type=SceneType.TITLE, duration=1,
                wordTimestamps=[WordTiming(text="x", startMs=0.0, endMs=10000.0)],
            ),
        ]
        mgr = TimelineManager(scenes, total_frames=18000)
        actions = mgr.repair()
        assert any("extended" in a for a in actions)
        assert mgr.scenes[0].duration >= 300  # 10s = 300 frames
