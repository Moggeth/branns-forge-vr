// Presentation-only governor. No simulation, entity or network state is changed.
export const GRAPHICS_MODES = ['auto', 'clarity', 'battery'];
export function createRenderBudget({mobile = false, dpr = 1, mode = 'auto'} = {}) {
  const ceiling = Math.min(Math.max(1, dpr), mobile ? 1.5 : 1.75);
  let current = Math.min(ceiling, mobile ? 1.25 : 1.75), target = current;
  let selected = GRAPHICS_MODES.includes(mode) ? mode : 'auto';
  let samples = [], cpu = [], start = null, lastChange = -Infinity, bad = 0, good = 0, changes = 0;
  if(selected==='clarity')current=target=ceiling;
  if(selected==='battery')current=target=Math.min(1,ceiling);
  let last = {p90Ms: 0, cpuP90Ms: 0};
  // Use the fastest sustained RAF cadence we actually observed. A busy view
  // often presents every other refresh, so never infer the panel from p90.
  let refresh = 60, quick = 0, fast = 0;
  function observe(ms) {
    if (!mobile || refresh === 120 || ms < 5 || ms > 12) return;
    if (++quick >= 12) refresh = 90;
    if (ms < 9.6 && ++fast >= 12) refresh = 120;
  }
  const percentile = a => a.sort((a,b)=>a-b)[Math.floor((a.length-1)*.9)] || 0;
  function reset() { samples = []; cpu = []; start = null; bad = good = quick = fast = 0; }
  function choose(value, now) { target = Math.round(Math.max(.75, Math.min(ceiling, value))*100)/100; lastChange = now; changes++; bad = good = 0; }
  return {
    observe,
    mode(value) { if (!GRAPHICS_MODES.includes(value)) return false; selected = value; reset(); if (value === 'clarity') target = ceiling; else if (value === 'battery') target = Math.min(1, ceiling); return true; },
    sample(now, intervalMs, cpuMs, eligible = true) {
      if (!eligible || !Number.isFinite(intervalMs) || intervalMs <= 0 || intervalMs > 250) { reset(); return; }
      if (selected !== 'auto') { target = selected === 'clarity' ? ceiling : Math.min(1, ceiling); return; }
      observe(intervalMs);
      start ??= now; samples.push(intervalMs); cpu.push(cpuMs);
      // Two independent windows even at 10-15 FPS. Extremely slow frames
      // and background gaps still reset the history above.
      if (now-start < 2000 || samples.length < (mobile ? 12 : 30)) return;
      last = {p90Ms: percentile(samples), cpuP90Ms: percentile(cpu)};
      samples = []; cpu = []; start = now;
      quick = fast = 0;
      const frameMs = 1000 / refresh;
      bad = last.p90Ms > frameMs * 1.2 ? bad+1 : 0;
      good = last.p90Ms < frameMs * 1.08 && last.cpuP90Ms < frameMs * .66 ? good+1 : 0;
      // Four seconds of pressure to step down; twenty seconds of headroom to recover.
      // Never react to one spell, orientation change, background tab or loading frame.
      const floor=last.cpuP90Ms>frameMs&&last.cpuP90Ms>last.p90Ms*.75?1:.75;
      // CPU-bound crowds cannot be cured by making the image increasingly blurry.
      // Under sustained severe load drop to native CSS pixels first.
      // Only take a further step if pressure persists at that size.
      const drop = mobile && last.p90Ms >= frameMs * 1.9 ? .25 : .1;
      const limit = mobile && target > 1 ? 1 : floor;
      if (bad >= 2 && now-lastChange >= 5000 && target > limit) choose(Math.max(limit,target-drop), now);
      else if (good >= 10 && now-lastChange >= 20000 && target < ceiling) choose(target+.05, now);
    },
    ratio(dt = 0) {
      // A gradual phone transition reallocates the whole backbuffer at
      // several intermediate sizes. Apply one resize per quality decision.
      if (mobile) current = target;
      else current += Math.max(-dt*.08, Math.min(dt*.08, target-current));
      return current;
    },
    reset,
    stats: () => ({mode: selected, mobile, refresh, ratio: +current.toFixed(3), target, ceiling, changes, ...last}),
  };
}

// Quantize drawing-buffer changes: continuous quality interpolation must not
// reallocate WebGL targets on every animation frame. CSS/HUD pixels stay native.
export function renderSize(width, height, ratio) {
  const step = 32;
  return {width: Math.max(step, Math.round(width*ratio/step)*step), height: Math.max(step, Math.round(height*ratio/step)*step)};
}
