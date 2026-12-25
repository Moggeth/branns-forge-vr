import assert from 'node:assert/strict';
import {createPerformanceLog, performanceSummary} from '../client/performance-log.js';

let saved = null, writes = 0;
const options = {
  context: () => ({tool:'crossbow', width:960, height:448}),
  build:'test',
  store: () => ({getItem:() => saved, setItem:(_key, text) => { saved = text; writes++; }})
};
const log = createPerformanceLog(options);
const draw = (ms, turn=false, cpu=7) => log.sample(ms, turn, cpu, 4, {calls:320, triangles:500000});
assert.match(performanceSummary(log.report().current), /Play/);
draw(4500, true, 38); // First interval includes the lobby.
log.snapshot(4);
draw(80); // The preceding draw was a turn.
draw(20);
log.pause();
const first = log.report().current;
assert.equal(first.all.frames, 2);
assert.equal(first.all.fps, 20);
assert.equal(first.turning.fps, 12.5);
assert.equal(first.steady.fps, 50);
assert.equal(first.windows[0].snapshotMaxMs, 4);
assert.equal(first.windows[0].p95Ms, 80);
assert.equal(first.worstFrames[0].cpuMs, 38);
assert.equal(first.worstFrames[0].turning, true);
assert.match(performanceSummary(first), /Turning 12.5 FPS/);
assert.equal(writes, 1);
const next = createPerformanceLog(options);
next.pause();
assert.deepEqual(next.report().previous, first);
assert.equal(writes, 1, 'a fresh lobby must not erase the last play session');
draw(80000); // No background, overlay or XR time.
for (let i = 0; i < 3000; i++) {
  draw(i % 2 ? 150 : 20, i % 3 === 0);
  if (i % 50 === 0) log.event('error');
}
assert.equal(writes, 1, 'no synchronous writes in draw loop');
log.pause();
const run = log.report().current;
assert.equal(run.windows.length, 60);
assert.equal(run.events.length, 24);
assert.equal(run.worstFrames.length, 16);
assert.equal(run.all.maxMs, 150);
assert.equal(run.all.over100, 1500);
assert.equal(run.all.frames, run.turning.frames + run.steady.frames);
assert.equal(run.turning.meanTriangles, 500000);
assert.equal(run.all.meanRenderSubmitMs, 4);

const rapid = createPerformanceLog(options);
for (const [dt,turn] of [[900,true],[8.3,true],[9,false],[9.1,true],[16.7,false]]) {
  rapid.sample(dt,turn,5,3,{calls:100,triangles:5000});
}
rapid.pause();
const cadence = rapid.report().current;
assert.equal(cadence.all.within9,2);
assert.equal(cadence.turning.within9,2);
assert.equal(cadence.steady.within9,0);

const restricted = createPerformanceLog({...options, store:() => { throw new Error('disabled'); }});
restricted.sample(30, false, 8, 4, {calls:10, triangles:5});
restricted.sample(20, false, 8, 4, {calls:10, triangles:5});
restricted.pause();
assert.equal(restricted.report().storageAvailable, false);
assert.equal(restricted.report().current.all.fps, 50);
assert.equal(createPerformanceLog({...options, store:()=>({getItem:()=>'{'})}).report().previous, null);
console.log('Performance history, turn attribution, bounded logs and storage fallback passed.');
