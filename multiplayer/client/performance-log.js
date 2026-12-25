// A rolling, local flight recorder. Attach the work of a draw to the *next*
// RAF interval. No per-frame allocation, logging, storage access or GPU reads.
const KEY = 'branns-forge.performance.v1';
const round = n => Math.round(n * 10) / 10;
const group = () => ({frames:0, ms:0, within9:0, over33:0, over50:0, over100:0, maxMs:0,
  cpuMs:0, renderSubmitMs:0, calls:0, triangles:0});
const average = g => g.frames ? {
  frames:g.frames, fps:round(g.frames * 1000 / g.ms), ms:round(g.ms),
  within9:g.within9, over33:g.over33, over50:g.over50, over100:g.over100, maxMs:round(g.maxMs),
  meanCpuMs:round(g.cpuMs/g.frames), meanRenderSubmitMs:round(g.renderSubmitMs/g.frames),
  meanCalls:Math.round(g.calls/g.frames), meanTriangles:Math.round(g.triangles/g.frames)
} : null;

export function createPerformanceLog({context, build, store = () => localStorage}) {
  let previous = null, storageAvailable = true, pending = false, idle = null, xrFrames = 0, lastXR = false;
  try {
    const raw = store().getItem(KEY);
    if (raw && raw.length < 160000) {
      const saved = JSON.parse(raw);
      if (saved?.version === 1 && saved.all?.frames > 0 && Array.isArray(saved.windows)) previous = saved;
    }
  } catch { storageAvailable = false; }
  const started = new Date().toISOString();
  const windows = [], hitches = [], events = [];
  const all = group(), turning = group(), steady = group();
  const intervals = new Float32Array(512);
  const last = {turning:false, cpuMs:0, renderSubmitMs:0, calls:0, triangles:0};
  let window = group(), turns = 0, snapshots = 0, snapshotMax = 0, snapshotTotal = 0;
  let lastSave = 0, dirty = false, worst = 50;

  function record(g, ms) {
    g.frames++; g.ms += ms;
    // An 8.33 ms refresh plus a small allowance for RAF timestamp rounding.
    if (ms <= 9) g.within9++;
    if (ms > 33.34) g.over33++;
    if (ms > 50) g.over50++;
    if (ms > 100) g.over100++;
    g.maxMs = Math.max(g.maxMs, ms);
    g.cpuMs += last.cpuMs; g.renderSubmitMs += last.renderSubmitMs;
    g.calls += last.calls; g.triangles += last.triangles;
  }
  function summarize() {
    const sorted = intervals.slice(0, window.frames).sort();
    return {atMs:round(all.ms), ...average(window), turningFrames:turns,
      p50Ms:round(sorted[Math.ceil(sorted.length*.5)-1]), p95Ms:round(sorted[Math.ceil(sorted.length*.95)-1]),
      snapshots, snapshotMaxMs:round(snapshotMax), snapshotTotalMs:round(snapshotTotal), ...context()};
  }
  function closeWindow() {
    if (window.frames) {
      windows.push(summarize());
      if (windows.length > 60) windows.shift();
      window = group();
    }
    turns = snapshots = snapshotMax = snapshotTotal = 0;
  }
  function current() {
    if (!all.frames) return null;
    return {version:1, build, started, xrFrames, all:average(all), turning:average(turning), steady:average(steady),
      windows:window.frames ? [...windows.slice(-59), summarize()] : windows.slice(),
      worstFrames:hitches.slice(), events:events.slice()};
  }
  function save() {
    if (!dirty || !all.frames) return;
    dirty = false;
    try {
      store().setItem(KEY, JSON.stringify(current()));
      storageAvailable = true;
    } catch { storageAvailable = false; }
  }
  function sample(ms, moved, cpu, submit, render, xr = false) {
    if (pending && ms > 0 && Number.isFinite(ms)) {
      intervals[window.frames] = ms;
      record(all, ms); record(window, ms); record(last.turning ? turning : steady, ms);
      if (last.turning) turns++;
      if (lastXR) xrFrames++;
      dirty = true;
      if (ms > worst) {
        hitches.push({atMs:round(all.ms), intervalMs:round(ms), ...last,
          cpuMs:round(last.cpuMs), renderSubmitMs:round(last.renderSubmitMs)});
        hitches.sort((a,b) => b.intervalMs - a.intervalMs);
        if (hitches.length >= 16) { hitches.length = 16; worst = hitches[15].intervalMs; }
      }
      if (window.ms >= 2000 || window.frames === intervals.length) closeWindow();
      if (all.ms-lastSave >= 30000 && idle === null && globalThis.requestIdleCallback) {
        lastSave = all.ms;
        idle = globalThis.requestIdleCallback(() => { idle = null; save(); });
      }
    }
    last.turning = moved; last.cpuMs = cpu; last.renderSubmitMs = submit;
    last.calls = render.calls; last.triangles = render.triangles;
    lastXR = xr;
    pending = true;
  }
  function pause() {
    pending = false;
    closeWindow();
    if (idle !== null) { globalThis.cancelIdleCallback(idle); idle = null; }
    save();
  }
  return {
    sample, pause,
    snapshot(ms) {
      if (!pending) return;
      snapshots++; snapshotTotal += ms; snapshotMax = Math.max(snapshotMax, ms);
    },
    event(kind) {
      events.push({atMs:round(all.ms), kind});
      if (events.length > 24) events.shift();
      dirty = true;
    },
    report: () => ({current:current(), previous, storageAvailable})
  };
}

export function performanceSummary(run) {
  if (!run) return 'Play for a few seconds, then return here.';
  const fps = g => g ? g.fps + ' FPS' : 'no samples';
  return 'Turning ' + fps(run.turning) + ' · Steady ' + fps(run.steady) +
    '\n' + run.all.over50 + ' frames over 50 ms · Worst ' + run.all.maxMs + ' ms';
}
