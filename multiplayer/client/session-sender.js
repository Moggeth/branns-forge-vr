import {sessionReport, validateReport, MAX_REPORT_BYTES} from '../shared/play-report.js';

const PREFIX = 'branns-forge.pending-report.';
const DAY = 86400_000;
const MAX_VISITS = 12;

// One pending checkpoint per visit. The server keeps distinct frame counts, so
// a slow retry can't overwrite a newer result. Nothing runs in the frame loop.
export function createSessionSender({read, enabled, status = () => {},
  storage = () => localStorage, send = fetch, uuid = () => crypto.randomUUID(),
  now = Date.now, schedule = setTimeout, cancel = clearTimeout}) {
  let visit = null, timer = null, last = 0;
  const queued = new Map(), sending = new Map();
  function remove(id) {
    queued.delete(id);
    try { storage().removeItem(PREFIX + id); } catch {}
  }
  function restore() {
    try {
      const store = storage();
      for (const key of Object.keys(store).filter(k => k.startsWith(PREFIX))) {
        try {
          const record = JSON.parse(store.getItem(key));
          if (!enabled || !Number.isFinite(record.at) || now()-record.at > DAY || record.at > now() ||
              key !== PREFIX + record.report.id) throw Error('Expired');
          queued.set(record.report.id, {at:record.at, report:validateReport(record.report)});
        } catch { store.removeItem(key); }
      }
      trim();
    } catch {} // In-memory reporting still works with storage blocked.
  }
  function trim() {
    if (queued.size <= MAX_VISITS) return;
    const oldest = [...queued.values()].sort((a,b) => a.at-b.at);
    for (const item of oldest.slice(0,-MAX_VISITS)) remove(item.report.id);
  }
  async function deliver(item) {
    const {report} = item;
    const key = report.id + '/' + report.all.frames;
    if (!enabled || sending.has(key)) return;
    if (now() - item.at > DAY) { remove(report.id); return; }
    const controller = new AbortController();
    sending.set(key, controller);
    const timeout = schedule(() => controller.abort(), 15000);
    try {
      const response = await send('/api/play-performance', {
        method:'POST', headers:{'Content-Type':'application/json'}, referrerPolicy:'no-referrer',
        credentials:'same-origin', redirect:'error', keepalive:true,
        signal:controller.signal, body:JSON.stringify(report)
      });
      if (response.status === 204 && queued.get(report.id) === item) {
        remove(report.id);
        if (visit?.id === report.id) status('Sent privately');
      } else if (response.status !== 204) throw Error('Not acknowledged');
    } catch {
      if (enabled && queued.get(report.id) === item && visit?.id === report.id) status('Waiting to retry');
    } finally {
      cancel(timeout);
      sending.delete(key);
    }
  }
  function retry() {
    if (enabled) for (const item of queued.values()) void deliver(item);
  }
  function checkpoint(reason) {
    if (!visit?.id || !enabled) return;
    try {
      const run = read();
      if (!run || run.all.frames === visit.frames) return;
      if (reason === 'menu' && last && now() - last < 30000) return;
      const report = sessionReport(run, visit.id, visit.mode, reason);
      const record = {at:now(), report};
      const serialized = JSON.stringify(record);
      if (serialized.length > MAX_REPORT_BYTES) throw Error('Too large');
      queued.set(visit.id, record);
      trim();
      try { storage().setItem(PREFIX + visit.id, serialized); } catch {}
      last = record.at;
      visit.frames = report.all.frames;
      status('Sending privately…');
      void deliver(record);
    } catch { status('Local log only'); }
  }
  function tick() {
    if (!visit?.id || !enabled) return;
    checkpoint('playing');
    retry();
    timer = schedule(tick, 120000);
  }
  restore();
  retry();
  return {
    begin(solo) {
      if (visit) return false; // A reconnect is part of the same visit.
      visit = {mode:solo ? 'solo' : 'multiplayer', frames:0};
      last = 0;
      if (enabled) {
        try {
          visit.id = uuid();
          timer = schedule(tick, 8000);
          status('Recording');
        } catch { status('Local log only'); }
      }
      return true;
    },
    finish() {
      checkpoint('left');
      cancel(timer);
      visit = null;
    },
    setEnabled(value) {
      enabled = value;
      if (!enabled) {
        cancel(timer);
        if (visit) visit.id = null;
        for (const controller of sending.values()) controller.abort();
        for (const id of queued.keys()) remove(id);
        status('Off');
      } else status(visit ? 'Starts next visit' : 'On');
    },
    checkpoint, retry
  };
}
