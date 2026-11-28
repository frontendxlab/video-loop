/**
 * FlyoutBlock — Animotion-side spring flyout primitive.
 *
 * Loads config/spring-tokens.json (the cross-engine motion contract) and emits
 * CSS @keyframes + animation rules derived from the same mass/damping/stiffness
 * values that drive Remotion/Manim/Hyperframes. This is the Animotion twin of
 * remotion-project/src/animations/Flyout.tsx.
 *
 * The math is intentionally identical to src/videoforge/engine/spring_tokens.py
 * (_to_animotion). The two paths must agree byte-for-byte — the
 * tests/engine/test_animotion_flyout.py test asserts this cross-engine parity.
 *
 * Usage (from a browser dev tool, ChromeDriver eval, or design preview):
 *   const { FlyoutBlock } = await import('./flyoutBlock.js');
 *   const css = FlyoutBlock.cssFor('flyout', 'y');        // CSS string for <style>
 *   const css2 = FlyoutBlock.cssForAll(['flyout','pop']); // combined rules
 *
 * Usage (from Python — the production path):
 *   src.videoforge.animotion.flyout_block.css_for(preset, axis)
 *   This calls the same spring math via spring_for_engine(Engine.ANIMOTION, preset).
 */

// ponytail: this file is loaded via ChromeDriver eval / Node, not via Vite —
// so we use a tiny fetch + JSON parse, not an ESM import.

/* ── Token loading ──────────────────────────────────────────────────────── */

let _tokensPromise = null;

/**
 * Lazy-load spring-tokens.json. Resolves to { presets: { flyout: {...}, ... } }.
 * @param {string} [tokensUrl] — path to spring-tokens.json; defaults to relative.
 */
export function loadTokens(tokensUrl = '../../../config/spring-tokens.json') {
  if (!_tokensPromise) {
    _tokensPromise = fetch(tokensUrl).then((r) => {
      if (!r.ok) throw new Error(`Failed to load spring tokens: ${r.status}`);
      return r.json();
    });
  }
  return _tokensPromise;
}

/* ── Spring math (mirror of _to_animotion in spring_tokens.py) ──────────── */

/**
 * Compute the Animotion CSS adapter for a given preset.
 * Returns: { cubic_bezier, keyframes, duration_ms, initial_velocity }
 *
 * Math is identical to spring_tokens._to_animotion — DO NOT change in isolation.
 */
export function animotionAdapter(preset) {
  const mass = Number(preset.mass);
  const damping = Number(preset.damping);
  const stiffness = Number(preset.stiffness);
  const initialVelocity = Number(preset.initialVelocity);

  if (!(stiffness > 0)) {
    throw new Error(`Spring preset '${preset.name || "?"}' has invalid stiffness=${stiffness}`);
  }

  const omega = Math.sqrt(Math.max(mass * stiffness, 1e-9));
  const zeta = damping / (2.0 * omega);

  // Under-damped → overshoot approximation; over-damped → smooth ease-out.
  let cubic_bezier;
  let keyframes;
  if (zeta < 1.0) {
    cubic_bezier = 'cubic-bezier(0.34, 1.56, 0.64, 1)';
    const peak = 1.0 + Math.max(0, (1.0 - zeta) * 0.4);
    keyframes = [
      { percent: 0,   opacity: 0, transform: 'translateY(24px)' },
      { percent: 60,  opacity: 1, transform: `translateY(-${(peak * 6).toFixed(1)}px)` },
      { percent: 100, opacity: 1, transform: 'translateY(0)' },
    ];
  } else {
    cubic_bezier = 'cubic-bezier(0.16, 1, 0.3, 1)';
    keyframes = [
      { percent: 0,   opacity: 0, transform: 'translateY(24px)' },
      { percent: 100, opacity: 1, transform: 'translateY(0)' },
    ];
  }

  // Half-oscillation time, clamped for UI feel. Match the Python side's
  // int() truncation (floor for positive numbers) so both paths produce the
  // same duration_ms byte-for-byte.
  const periodMs = (2 * Math.PI / omega) * 1000 * (1 + zeta);
  const clamped = Math.min(1500, Math.max(120, periodMs / 2));
  const durationMs = Math.floor(clamped);

  return {
    cubic_bezier,
    keyframes,
    duration_ms: durationMs,
    initial_velocity: initialVelocity,
  };
}

/* ── CSS emission ───────────────────────────────────────────────────────── */

const AXIS_TRANSFORM = {
  x: 'translateX',
  y: 'translateY',
  scale: 'scale',
  opacity: 'opacity',
};

/**
 * Build a @keyframes block from keyframe entries. axis picks the transform fn.
 */
function buildKeyframes(name, keyframes, axis) {
  const lines = [`@keyframes ${name} {`];
  for (const k of keyframes) {
    const pct = `${Math.round(k.percent)}%`;
    if (axis === 'opacity') {
      lines.push(`  ${pct} { opacity: ${k.opacity}; transform: none; }`);
    } else {
      const ax = AXIS_TRANSFORM[axis] || 'translateY';
      lines.push(`  ${pct} { opacity: ${k.opacity}; transform: ${ax}(${axis === 'scale' ? k.transform.replace(/[a-z()]/g, '') : '0'}); }`);
    }
  }
  lines.push('}');
  return lines.join('\n');
}

/**
 * Emit a CSS rule + @keyframes for one preset + axis.
 * The selector targets Animotion's data-anim attribute so the rule binds to
 * the same elements that currently use data-anim="fade-up" etc.
 *
 *   .anim-element[data-anim="flyout-flyout-y"] {
 *     animation: flyout-flyout-y 470ms cubic-bezier(0.34, 1.56, 0.64, 1) both;
 *   }
 *
 * @param {string} presetName — e.g. "flyout" | "pop" | "glide" | "hero"
 * @param {"x"|"y"|"scale"|"opacity"} axis
 */
export function cssFor(presetName, axis, tokens) {
  if (!tokens) throw new Error('cssFor requires the loaded tokens object');
  const preset = tokens.presets[presetName];
  if (!preset) {
    throw new Error(
      `Unknown spring preset '${presetName}'. Available: ${Object.keys(tokens.presets).join(', ')}`,
    );
  }
  const adapter = animotionAdapter({ ...preset, name: presetName });
  const animName = `flyout-${presetName}-${axis}`;
  const keyframes = buildKeyframes(animName, adapter.keyframes, axis);
  const rule = (
    `.anim-element[data-anim="${animName}"] {\n` +
    `  animation: ${animName} ${adapter.duration_ms}ms ${adapter.cubic_bezier} both;\n` +
    `}\n`
  );
  return { keyframes, rule, adapter };
}

/**
 * Emit combined CSS for many presets × axes. Used to build a single <style> block.
 */
export function cssForAll(specs, tokens) {
  // specs: Array<{ preset: string, axis: string }>
  const blocks = [];
  for (const s of specs) {
    const { keyframes, rule } = cssFor(s.preset, s.axis, tokens);
    blocks.push(keyframes, rule);
  }
  return blocks.join('\n\n');
}

/* ── Named export FlyoutBlock ───────────────────────────────────────────── */

export const FlyoutBlock = {
  loadTokens,
  animotionAdapter,
  cssFor,
  cssForAll,
};

export default FlyoutBlock;
