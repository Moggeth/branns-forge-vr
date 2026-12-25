import assert from 'node:assert/strict';
import {createSessionSender} from '../client/session-sender.js';
import {createPerformanceLog} from '../client/performance-log.js';
import {MAX_REPORT_BYTES} from '../shared/play-report.js';

const state = {};
const storage = () => Object.assign({}, state, {
  getItem:k => state[k],
  setItem:(k,v) => {state[k]=v;},
  removeItem:k => {delete state[k];}
});
const log = createPerformanceLog({store:storage, build:'1234567 · 12-24 18:57Z', context:() => ({
  graphics:{mode:'auto', mobile:true, ratio:1.25}, width:844,height:390, role:'SECRET', tool:'SECRET'
})});
const draw = (xr=false) => log.sample(56,true,12,8,{calls:200,triangles:678901},xr);
for(let i=0;i<3200;i++) draw(i<9);
const run = log.report().current;
assert.equal(run.xrFrames,9);
const pending = () => Object.keys(state).filter(k=>k.startsWith('branns-forge.pending'));
const sent = [], statuses = [], timers = new Map();
let online = false, time = 1000;
const settings = {enabled:true, storage, read:()=>log.report().current, status:m=>statuses.push(m),
  now:()=>time, schedule:(callback,delay)=>{timers.set(delay,callback);return delay;},
  cancel:id=>timers.delete(id),
  send:async (url,opts)=>{
    assert.equal(url,'/api/play-performance');
    assert(opts.keepalive);
    assert(opts.body.length<MAX_REPORT_BYTES);
    assert(!opts.body.includes('SECRET'));
    sent.push(JSON.parse(opts.body));
    return {status:online?204:503};
  }};
const settle = () => new Promise(resolve=>setImmediate(resolve));
const a = createSessionSender(settings);
a.begin(true);
assert.equal(sent.length,0);
timers.get(8000)();
await settle();
assert.equal(sent[0].windows.length,60);
assert.equal(sent[0].mode,'solo');
assert.equal(pending().length,1);
assert.equal(a.begin(false),false); // resume, no split
draw(); a.checkpoint('menu');
assert.equal(sent.length,1); // no redundant send while opening the menu
a.checkpoint('hidden');a.finish();
await settle();
assert.equal(sent[1].id,sent[0].id);
assert.equal(sent[1].all.frames,run.all.frames+1);
assert.equal(pending().length,1);
online = true;
const b = createSessionSender(settings); // reopening the browser after going offline
await settle();
assert.equal(pending().length,0);
assert.equal(sent[2].all.frames,sent[1].all.frames);
b.begin(false);b.finish();
await settle();
assert.notEqual(sent[3].id,sent[0].id);
assert.equal(sent[3].mode,'multiplayer');
assert.equal(sent[3].reason,'left');
online=false;
b.begin(true);b.checkpoint('menu');
await settle();
assert.equal(pending().length,1);
b.setEnabled(false);
assert.equal(pending().length,0);
const count = sent.length;
b.finish();b.begin(true);b.retry();b.setEnabled(true);b.finish();
assert.equal(sent.length,count,'enabling later must not share earlier play');
b.begin(true);b.finish();
await settle();
assert.equal(pending().length,1);
time += 86400_001;
createSessionSender(settings);
assert.equal(pending().length,0,'older pending reports expire');
assert.equal(sent.length,count+1);
console.log('Bounded reports, offline resume, repeat visits, XR, reconnect, expiry and opt-out passed.');
