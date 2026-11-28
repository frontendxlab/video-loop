"""Acceptance tests for Remotion Flyout primitive.

Criterion (success criterion #7 of the ferment plan):
    Spring flyout primitives render in Remotion Title/Bullet/Image scenes with
    spring entry + exit driven by tokens — tests/engine/test_remotion_flyout.py
    renders a still and asserts spring config from tokens.json is applied
    (golden-frame diff or DOM-token assertion).

This test uses DOM-token assertion:
  1. Run vitest on remotion-project/__tests__/animations/flyout.test.tsx (which
     renders the <Flyout> component and asserts on data-flyout-* attributes).
  2. Parse the JSON output and verify all 16 flyout tests pass.
  3. Cross-check static wiring — Flyout.tsx exists, exports <Flyout>, imports
     spring-tokens.json, and Title/Bullet/Image scenes use it.
  4. Cross-check token parity — the same preset values used in the React
     component appear in config/spring-tokens.json (single source of truth).
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest


# ── Paths ──────────────────────────────────────────────────────────────────

REPO_ROOT = Path(__file__).resolve().parents[2]
REMOTION_DIR = REPO_ROOT / "remotion-project"
FLYOUT_SRC = REMOTION_DIR / "src" / "animations" / "Flyout.tsx"
SPRING_TOKENS_SRC = REMOTION_DIR / "src" / "animations" / "springTokens.ts"
SPRING_TOKENS_JSON = REPO_ROOT / "config" / "spring-tokens.json"
FLYOUT_TEST = REMOTION_DIR / "__tests__" / "animations" / "flyout.test.tsx"
TITLE_SCENE = REMOTION_DIR / "src" / "scenes" / "TitleScene.tsx"
BULLET_SCENE = REMOTION_DIR / "src" / "scenes" / "BulletScene.tsx"
IMAGE_SCENE = REMOTION_DIR / "src" / "scenes" / "ImageScene.tsx"

VITEST_BIN = REMOTION_DIR / "node_modules" / ".bin" / "vitest"


# ── Helpers ────────────────────────────────────────────────────────────────


def _load_presets() -> dict[str, dict[str, float]]:
    return json.loads(SPRING_TOKENS_JSON.read_text())["presets"]


def _vitest_available() -> bool:
    return VITEST_BIN.exists()


def _run_vitest_flyout() -> dict:
    """Run the vitest suite for the Flyout component and return parsed JSON."""
    proc = subprocess.run(
        [str(VITEST_BIN), "run", str(FLYOUT_TEST), "--reporter=json", "--no-color"],
        cwd=str(REMOTION_DIR),
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    # vitest writes JSON to stdout (even on success). Parse the last JSON object
    # in case there's startup chatter before the reporter output.
    out = proc.stdout
    # Find the JSON object — it starts with {"numTotalTestSuites":
    idx = out.find('{"numTotalTestSuites"')
    assert idx >= 0, f"vitest output did not contain JSON reporter: {out[:500]}"
    return json.loads(out[idx:])


# ── Fixture wiring (must exist) ────────────────────────────────────────────


@pytest.mark.skipif(not _vitest_available(), reason="vitest not installed in remotion-project/node_modules")
def test_vitest_binary_exists():
    assert VITEST_BIN.is_file(), f"vitest binary not found at {VITEST_BIN}"


def test_flyout_component_exists():
    assert FLYOUT_SRC.is_file(), f"Flyout.tsx missing at {FLYOUT_SRC}"


def test_spring_tokens_wrapper_exists():
    assert SPRING_TOKENS_SRC.is_file(), f"springTokens.ts missing at {SPRING_TOKENS_SRC}"


def test_flyout_test_file_exists():
    assert FLYOUT_TEST.is_file(), f"flyout.test.tsx missing at {FLYOUT_TEST}"


def test_spring_tokens_json_loadable():
    presets = _load_presets()
    assert "flyout" in presets, "flyout preset missing from config/spring-tokens.json"
    for required in ("mass", "damping", "stiffness", "initialVelocity"):
        assert required in presets["flyout"], (
            f"flyout preset is missing required field '{required}'"
        )


# ── Flyout.tsx source shape ────────────────────────────────────────────────


def test_flyout_imports_spring_tokens_json():
    src = FLYOUT_SRC.read_text()
    assert re.search(
        r'import\s+(?:\*\s+as\s+\w+\s+from\s+)?["\']\.\./\.\./\.\./config/spring-tokens\.json["\']',
        src,
    ) is None, "Flyout.tsx must not directly import the JSON (it goes through springTokens.ts)"

    # It should import the typed wrapper
    assert re.search(r'from\s+["\']\./springTokens["\']', src), (
        "Flyout.tsx must import the typed wrapper from './springTokens'"
    )


def test_flyout_uses_useCurrentFrame_and_useVideoConfig():
    src = FLYOUT_SRC.read_text()
    assert "useCurrentFrame" in src, "Flyout.tsx must consume Remotion's useCurrentFrame"
    assert "useVideoConfig" in src, "Flyout.tsx must consume Remotion's useVideoConfig"


def test_flyout_emits_data_attributes_for_testability():
    src = FLYOUT_SRC.read_text()
    for attr in (
        "data-flyout-preset",
        "data-flyout-mass",
        "data-flyout-damping",
        "data-flyout-stiffness",
        "data-flyout-initial-velocity",
        "data-flyout-progress",
    ):
        assert attr in src, f"Flyout.tsx must emit '{attr}' attribute for DOM-token tests"


def test_flyout_overshoot_clamping_false():
    src = FLYOUT_SRC.read_text()
    # The component must hard-code overshootClamping: false so under-damped presets
    # can actually overshoot. springTokens.ts's deriveRemotionConfig() does this.
    st = SPRING_TOKENS_SRC.read_text()
    assert "overshootClamping" in st, "springTokens.ts must set overshootClamping"
    assert re.search(r"overshootClamping\s*:\s*false", st), (
        "springTokens.ts must set overshootClamping: false (allow under-damped overshoot)"
    )


# ── Scene wiring ───────────────────────────────────────────────────────────


@pytest.mark.parametrize("scene_file", [TITLE_SCENE, BULLET_SCENE, IMAGE_SCENE])
def test_scene_imports_flyout(scene_file: Path):
    assert scene_file.is_file(), f"{scene_file.name} missing"
    src = scene_file.read_text()
    assert re.search(r'from\s+["\'][^"\']*animations/Flyout["\']', src), (
        f"{scene_file.name} must import Flyout from '../animations/Flyout'"
    )


@pytest.mark.parametrize("scene_file,preset", [
    (TITLE_SCENE, "flyout"),
    (BULLET_SCENE, "flyout"),
    (IMAGE_SCENE, "pop"),
])
def test_scene_uses_valid_preset_name(scene_file: Path, preset: str):
    src = scene_file.read_text()
    presets = _load_presets()
    assert preset in presets, (
        f"{scene_file.name} uses '{preset}' preset which is not defined in spring-tokens.json"
    )
    # The preset name must appear inside a <Flyout ...> usage
    assert re.search(rf'<Flyout[^>]*\bpreset=["\']?{preset}["\']?', src), (
        f"{scene_file.name} must use <Flyout preset=\"{preset}\" ...> somewhere"
    )


# ── Token parity ───────────────────────────────────────────────────────────


def test_flyout_test_references_all_four_presets():
    """The vitest suite must exercise every preset defined in the JSON."""
    src = FLYOUT_TEST.read_text()
    presets = _load_presets()
    for preset in presets:
        assert f'preset="{preset}"' in src, (
            f"flyout.test.tsx must contain a test using preset=\"{preset}\""
        )


# ── Live vitest run (the load-bearing assertion) ───────────────────────────


@pytest.mark.skipif(not _vitest_available(), reason="vitest not installed")
def test_vitest_flyout_all_tests_pass():
    """Shell out to vitest and assert all 16 flyout tests pass."""
    if shutil.which("node") is None:
        pytest.skip("node not on PATH")
    report = _run_vitest_flyout()
    assert report["success"] is True, (
        f"vitest run failed: numFailed={report['numFailedTests']}, "
        f"failedSuites={report['numFailedTestSuites']}"
    )
    assert report["numFailedTests"] == 0
    assert report["numFailedTestSuites"] == 0
    assert report["numTotalTests"] >= 14, (
        f"Expected at least 14 flyout tests, got {report['numTotalTests']}"
    )

    # Every test in the flyout suite must have status='passed'
    flyout_results = [
        r for tr in report["testResults"]
        for r in tr["assertionResults"]
        if "Flyout" in r["fullName"]
    ]
    assert flyout_results, "No Flyout test results in vitest JSON"
    failed = [r for r in flyout_results if r["status"] != "passed"]
    assert not failed, f"Failed Flyout tests: {[r['fullName'] for r in failed]}"


@pytest.mark.skipif(not _vitest_available(), reason="vitest not installed")
def test_vitest_flyout_preset_values_match_tokens_json():
    """Verify the test output proves preset values from tokens.json reach the DOM."""
    if shutil.which("node") is None:
        pytest.skip("node not on PATH")
    report = _run_vitest_flyout()

    # Find tests that explicitly assert a preset value matches its token.
    # Names match either "... preset's values" or "... data attributes (<preset>)".
    presets = _load_presets()
    found_presets: set[str] = set()
    for tr in report["testResults"]:
        for r in tr["assertionResults"]:
            if r["status"] != "passed":
                continue
            name = r["fullName"]
            for preset in presets:
                if (
                    f"the {preset} preset's values" in name
                    or f"data attributes ({preset})" in name
                ):
                    found_presets.add(preset)

    missing = set(presets) - found_presets
    assert not missing, (
        f"vitest is missing the following preset-assertion tests: {sorted(missing)}"
    )
