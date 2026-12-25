// One mono recording shared by all three mix buses. Offsets are PCM frames at
// the source rate. Web Audio may decode at the device rate, so seek in seconds.
import {clips} from './foley-index.js';

const rate = 22050;
const banks = new WeakMap();
const key = ctx => ctx.raw || ctx;
export function prepareFoley(ctx, phone = false) {
  const raw = key(ctx);
  if (banks.has(raw)) return banks.get(raw).ready;
  const state = {buffer:null, active:0, loops:0, played:0, dropped:0, cap:phone ? 10 : 18, error:null};
  banks.set(raw, state);
  state.ready = (async () => {
    try {
      const response = await fetch('/assets/forge-foley.wav');
      if (!response.ok) throw new Error('HTTP '+response.status);
      const buffer = await raw.decodeAudioData(await response.arrayBuffer());
      if (buffer.numberOfChannels !== 1 || Object.values(clips).some(([at,n]) => (at+n)/rate > buffer.duration)) {
        throw new Error('Incomplete sound bank');
      }
      state.buffer = buffer;
      return true;
    } catch (e) {
      state.error = String(e);
      console.warn('Forge recordings unavailable. Using synthesized cues until reload.', state.error);
      return false;
    }
  })();
  return state.ready;
}

export function foleyStats(ctx) {
  const s = ctx && banks.get(key(ctx));
  if (!s) return null;
  return {ready:!!s.buffer, active:s.active, loops:s.loops, played:s.played, dropped:s.dropped, cap:s.cap, error:s.error};
}

// The caller owns placement, attenuation, and ducking. An unavailable layer
// never delays a cue or replays an old event once the download completes.
export function accent(ctx, dest, name, gain, time = ctx.currentTime, pitch = 1, limit = Infinity) {
  const s = banks.get(key(ctx)), part = clips[name];
  if (!s?.buffer || !part || ctx.state!=='running' || !(gain>0)) return false;
  if (s.active >= s.cap) { s.dropped++; return false; }
  const src = ctx.createBufferSource(), volume = ctx.createGain();
  const speed = Math.min(2,Math.max(.5,pitch));
  const start = Math.max(time, ctx.currentTime), length = Math.min(limit,part[1]/rate/speed);
  src.buffer = s.buffer;
  src.playbackRate.value = speed;
  volume.gain.setValueAtTime(gain,start);
  volume.gain.setValueAtTime(gain,start+length*.84);
  volume.gain.linearRampToValueAtTime(0,start+length);
  src.connect(volume).connect(dest);
  src.onended = () => { src.disconnect(); volume.disconnect(); s.active--; };
  src.start(start,part[0]/rate);
  src.stop(start+length);
  s.active++; s.played++;
  return true;
}

// Crossfade a real recording onto the existing ambience gain/pan. Keep the
// original source alive as a fallback until the recording has actually loaded.
export function texture(ctx, dest, name, gain, fallback) {
  let stopped = false, src, volume;
  const s = banks.get(key(ctx));
  s?.ready.then(ok => {
    if (!ok || stopped || ctx.state==='closed') return;
    const [offset, frames] = clips[name], t = ctx.currentTime;
    src = ctx.createBufferSource(); volume = ctx.createGain();
    src.buffer = s.buffer; src.loop = true;
    src.loopStart = offset/rate; src.loopEnd = (offset+frames)/rate;
    volume.gain.setValueAtTime(0,t);
    volume.gain.linearRampToValueAtTime(gain,t+.7);
    src.connect(volume).connect(dest);
    src.start(t,src.loopStart);
    s.loops++;
    fallback.gain.setTargetAtTime(.18,t,.22);
  });
  return () => {
    if (stopped) return;
    stopped = true;
    if (src) { s.loops--; src.stop(); src.disconnect(); volume.disconnect(); }
  };
}

// A recorded attack or texture under each original cue. The pitched parts
// still convey success, danger, compass direction and skill level.
export const actions = {
  death_bone:'crack', death_stone:'debris', death_soft:'brush', skull_thunk:'guard',
  bone_shatter:'crack', bone_clack:'log', detach:'crack', shockwave:'blast', hurt:'punch',
  shoot:'bow', shield_block:'guard', shield_up:'magic', shield_down:'glass', part_broken:'debris',
  turret_fire:'bow', swing:'swing', strike_ring:'steel', strike_wrench:'creak', strike_earth:'earth',
  hero_down:'punch', respawn:'magic', radiant:'magic', saw:'creak', unfurl:'brush', ignite:'flame',
  splat:'splash', bloop:'water', throw:'swing', flame_puff:'flame', telegraph:'bell', star_impact:'blast',
  stage:'chime', support:'magic', battle_start:'steel', battle_victory:'fanfare', battle_stop:'guard',
  battle_wave:'sweep', pickup:'gather', build:'steel', place:'log', forge_success:'chime',
  forge_fail:'hiss', smelt:'steel', worker_summon:'magic', deliver:'log', reward:'chime',
  resource_use:'gold', turtle_breath:'hiss', water_splash:'splash', turtle_bubble:'water',
  step:'grass', jump:'brush', land:'earth', swap:'lock', click:'click', confirm:'bell',
  open:'lock', close:'log', deny:'guard', talent:'magic',
};
export const spells = {
  skeleton:'crack', squad:'steel', sapper:'lock', muster:'guard', golem:'debris', rabble:'brush',
  raise:'debris', lower:'earth', sunder:'blast', wall:'guard', grove:'brush', ring:'bell',
  starfall:'magic', crystal:'glass', heal:'chime', lightning:'crack', frost:'glass', wave:'splash',
  spring:'water', blessing:'chime', rainfall:'splash', awaken:'creak', wildwake:'brush',
  quake:'blast', charge:'steel', swift:'swing', bloom_level:'fanfare', charged_strike:'steel',
};

export function actionLayer(name, options) {
  if (name==='step') return ({wet:'water', snow:'snow', stone:'stone', grass:'grass'})[options.surface] || 'earth';
  if (name==='swing' && options.tool==='hammer') return 'sweep';
  if (name==='pickup') return ({gold:'gold', stone:'chip', iron:'steel', bone:'crack', wood:'log'})[options.material] || 'gather';
  return actions[name];
}
