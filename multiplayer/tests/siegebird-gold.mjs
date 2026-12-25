import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createGoldenArrow} from '../client/siegebird-gold.js';

const wav = readFileSync(new URL('../public/assets/siegebird-gold.wav', import.meta.url));
assert.equal(wav.toString('ascii', 0, 4), 'RIFF');
assert.equal(wav.readUInt16LE(22), 2);
assert.equal(wav.readUInt32LE(24), 24000);
assert.equal(wav.readUInt16LE(34), 16);
assert.equal(wav.readUInt32LE(40), wav.length - 44);
function peak(a, b) {
  let max = 0;
  for (let i = Math.round(a*24000); i < Math.round(b*24000); i++)
    max = Math.max(max, Math.abs(wav.readInt16LE(44 + 4*i)), Math.abs(wav.readInt16LE(46 + 4*i)));
  return max / 32768;
}
for (let i=0; i<.62*24000; i++) assert.equal(wav.readInt16LE(44+4*i), wav.readInt16LE(46+4*i), 'the arriving bird supplies the pan');
assert.ok(peak(.04,.16) > .3 && peak(.47,.57) > .3, 'both original peeps present');
assert.ok(peak(.22,.43) < .015, 'comic pause between the two calls');
assert.ok(peak(5.75,5.95) > .2, 'reply after impact');

const starts = [], stops = [];
const param = {setTargetAtTime(){}, setValueAtTime(){}, linearRampToValueAtTime(){}};
const node = () => ({connect(dest){return dest;}, disconnect(){}, gain:param, pan:param});
const ctx = {
  currentTime:0, state:'running', createGain:node, createStereoPanner:node,
  createBufferSource:() => ({...node(), start(...args){starts.push(args);}, stop(t){stops.push(t);}}),
  decodeAudioData:async () => ({duration:(wav.length-44)/96000,numberOfChannels:2,sampleRate:48000}),
};
const original = globalThis.fetch;
try {
  globalThis.fetch = async url => {
    assert.equal(url, '/assets/siegebird-gold.wav');
    return {ok:true, arrayBuffer:async()=>wav};
  };
  const gold = createGoldenArrow(ctx, node());
  assert.equal(gold.enter(-1), false);
  await gold.ready;
  assert.deepEqual(starts, [], 'loading cannot replay an old cue');
  ctx.currentTime = .195; gold.enter(1);
  ctx.currentTime = .6; gold.seat();
  assert.deepEqual(starts[0], [.195,0,.62]);
  assert.ok(starts[1][0] >= .815, 'brass waits until the second peep');
  ctx.currentTime = .75; gold.fire();
  assert.equal(stops.length, 1, 'immediate fire cancels just the score');
  assert.deepEqual(starts[2],[.75,3.68,1.6]);
  const hit = {kind:'pierce', ownerId:'p', golden:true, id:'bolt'};
  gold.landed(hit, 'other'); gold.landed({...hit, golden:false}, 'p');
  assert.equal(gold.stats.answer, 0);
  gold.landed(hit,'p'); gold.landed({...hit,kind:'embed'},'p');
  assert.equal(gold.stats.answer, 1, 'one answer across pierces and embed');
  gold.landed({kind:'apple_pierce', projectileId:'next', by:'p', golden:true},'p');
  assert.equal(gold.stats.answer, 2);
  gold.enter(-1); gold.seat();
  const before = stops.length;
  gold.stow();
  assert.equal(stops.length,before+2, 'stowing clears the pair and the held chord');
  gold.dispose();
  assert.equal(gold.enter(1),false);
} finally { globalThis.fetch = original; }
console.log('Golden Arrow recordings, perfect wind, interrupt, impact ownership and deduplication passed.');
