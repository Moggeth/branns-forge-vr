import assert from 'node:assert/strict';
import {Readable} from 'node:stream';
import {createReceiver} from '../server/play-reports.mjs';
import {sessionReport, validateReport} from '../shared/play-report.js';

const group = {frames:3, fps:30, ms:100, over33:1, over50:0, over100:0, maxMs:48,
  meanCpuMs:22, meanRenderSubmitMs:8, meanCalls:412, meanTriangles:650000};
const run = {all:group, steady:group, turning:null, xrFrames:0, build:'76804de · 12-24 05:07Z',
  windows:[{...group, graphics:{mode:'auto', mobile:true, ratio:1.15}, width:960, height:448}],
  worstFrames:[], events:[{kind:'error', message:'SECRET'}], room:'SECRET'};
const report = sessionReport(run, crypto.randomUUID(), 'solo','left');
assert.deepEqual(validateReport(report), report);
assert(!JSON.stringify(report).includes('SECRET'));
assert.equal(report.events.error,1);
assert.equal(report.all.within9,undefined,'old reports stay valid');
const cadence=structuredClone(report);
cadence.all.within9=cadence.steady.within9=1;
assert.deepEqual(validateReport(cadence),cadence);
for(const invalid of [-1,1.5,4,'1']){
  cadence.all.within9=invalid;
  assert.throws(()=>validateReport(cadence),/Invalid cadence/);
}
const writes = [];
const receive = createReceiver(async (...args) => { writes.push(args); });
async function request(data, headers = {}, method = 'POST', handler = receive) {
  const raw = Buffer.from(JSON.stringify(data));
  const req = Object.assign(Readable.from([raw]), {method, headers:{host:'game.example',
    origin:'https://game.example', 'content-length':raw.length, 'content-type':'application/json', ...headers}});
  const res = {setHeader(){}, end(){}};
  await handler(req, res);
  return res.statusCode;
}
assert.equal(await request(report, {}, 'GET'), 405);
assert.equal(await request(report, {origin:'https://other.example'}), 403);
assert.equal(await request(report, {'content-type':'text/plain'}), 415);
assert.equal(await request(report, {'content-length':50000}), 413);
for (const bad of [{id:'a/b'}, {build:'not-a-revision'}, {windows:[[0]]}, {reason:'SECRET'},
  {events:{}}, {worst:[['SECRET']]}, {all:{...group,frames:10}}, {steady:{...group,fps:-1}}]) {
  assert.equal(await request({...report,...bad}),400);
}
assert.equal(writes.length, 0);
assert.equal(await request({...report, player:'SECRET', all:{...group, address:'SECRET'}}), 204);
assert.equal(writes[0][0], 'play/v1/' + report.id + '/3.json');
assert(!writes[0][1].includes('SECRET'));
assert.equal(writes[0][2].access, 'private');
assert.equal(writes[0][2].ttlDays, 30);
assert.equal(await request(report, {}, 'POST', createReceiver(async () => {throw Error('private');})),503);
console.log('Session payload bounds, redaction, write-only handler and failure recovery passed.');
