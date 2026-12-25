// Deliberately exclude names, URL, room, world data, input and raw errors.
// Apply this projection on BOTH sides of the wire, including after offline retry.
export const MAX_REPORT_BYTES = 24 * 1024;
export const REPORT_EVENTS = ['error','rejection','context-lost','context-restored'];
const fields = ['frames','fps','ms','over33','over50','over100','maxMs','meanCpuMs','meanRenderSubmitMs','meanCalls','meanTriangles'];
const number = value => {
  if (!Number.isFinite(value) || value < 0 || value > 1e10) throw Error('Invalid metric');
  return Math.round(value * 10) / 10;
};
function group(g) {
  if (g == null) return null;
  const projected = Object.fromEntries(fields.map(key => [key, number(g[key])]));
  // Absent on earlier builds and offline checkpoints from those builds.
  if (g.within9 !== undefined) {
    if (!Number.isSafeInteger(g.within9) || g.within9 < 0 || g.within9 > projected.frames) throw Error('Invalid cadence');
    projected.within9 = g.within9;
  }
  return projected;
}

// One row per recent interval. Arrays keep the final keepalive request small.
export const WINDOW_FIELDS = ['atMs','fps','frames','turningFrames','p50Ms','p95Ms','maxMs',
  'meanCpuMs','meanRenderSubmitMs','meanCalls','meanTriangles','snapshotMaxMs','snapshots',
  'players','enemies','projectiles','programs','textures','geometries','submitted','total','ratio'];
export function validateReport(data) {
  if (data?.version !== 1 || typeof data.id !== 'string' ||
      !/^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/.test(data.id) ||
      typeof data.build !== 'string' || !/^(?:[a-f0-9]{7,40}(?:-dirty)?|local)$/.test(data.build) ||
      !['solo','multiplayer'].includes(data.mode) || !['auto','clarity','battery'].includes(data.quality) ||
      !['playing','hidden','left','menu','context-lost'].includes(data.reason) ||
      typeof data.touch !== 'boolean' || !Array.isArray(data.windows) || data.windows.length > 60 ||
      !Array.isArray(data.worst) || data.worst.length > 16) throw Error('Invalid report');
  const {id, build, mode, quality, touch, reason} = data;
  const all = group(data.all), turning = group(data.turning), steady = group(data.steady);
  if (!Number.isSafeInteger(all?.frames) || !all.frames ||
      all.frames !== (turning?.frames ?? 0) + (steady?.frames ?? 0)) throw Error('Invalid frames');
  return {version:1, id, build, mode, quality, touch, reason, width:number(data.width), height:number(data.height),
    xrFrames:number(data.xrFrames), all, turning, steady,
    events:Object.fromEntries(REPORT_EVENTS.map(k => [k, number(data.events[k])])),
    windows:data.windows.map(row => {
      if (!Array.isArray(row) || row.length !== WINDOW_FIELDS.length) throw Error('Invalid window');
      return row.map(number);
    }),
    worst:data.worst.map(row => {
      if (!Array.isArray(row) || row.length !== 7) throw Error('Invalid hitch');
      return row.map(number);
    })};
}

export function sessionReport(run, id, mode, reason) {
  const view = run.windows.at(-1);
  return validateReport({
    version:1, id, build:run.build.split(' ')[0], mode, reason,
    touch:view.graphics.mobile, quality:view.graphics.mode, width:view.width, height:view.height,
    xrFrames:run.xrFrames, all:run.all, turning:run.turning, steady:run.steady,
    events:Object.fromEntries(REPORT_EVENTS.map(k => [k, run.events.filter(e => e.kind === k).length])),
    windows:run.windows.map(w => WINDOW_FIELDS.map(key =>
      key === 'ratio' ? w.graphics.ratio : w[key] ?? w.detail?.[key] ?? 0)),
    worst:run.worstFrames.map(h => [h.atMs, h.intervalMs, +h.turning, h.cpuMs, h.renderSubmitMs, h.calls, h.triangles])
  });
}
