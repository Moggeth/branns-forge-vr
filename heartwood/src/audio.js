// Sound: recorded wood (axe bites, trunk fracture, log thumps) plus a quiet
// synthesised world: wind in the crowns, the creek, birds by day, crickets and
// an owl at night, and a few soft notes now and then.
const SAMPLES = ['axe_bite_a', 'axe_bite_b', 'axe_bite_deep', 'bark_glance_a', 'bark_glance_b', 'foliage_rustle', 'log_bounce_a',
  'log_bounce_b', 'log_grab', 'log_land_heavy', 'log_settle', 'log_stow', 'log_toss', 'trunk_fracture'];

export function createAudio() {
  let ctx = null, master, sfx, amb, music, verb, buffers = {}, started = false;
  const nodes = {};
  let birdTimer = 2, noteTimer = 6, owlTimer = 30, quietness = 0;

  function noiseBuffer(sec = 2, brown = false) {
    const b = ctx.createBuffer(1, ctx.sampleRate * sec, ctx.sampleRate);
    const d = b.getChannelData(0);
    let last = 0;
    for (let i = 0; i < d.length; i++) {
      const w = Math.random() * 2 - 1;
      if (brown) { last = (last + 0.02 * w) / 1.02; d[i] = last * 3.5; } else d[i] = w;
    }
    return b;
  }

  function impulse(sec = 2.6) {
    const len = ctx.sampleRate * sec;
    const b = ctx.createBuffer(2, len, ctx.sampleRate);
    for (let c = 0; c < 2; c++) {
      const d = b.getChannelData(c);
      for (let i = 0; i < len; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / len, 2.6);
    }
    return b;
  }

  async function start() {
    if (started) { ctx?.resume?.(); return; }
    started = true;
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    ctx = new AC();
    master = ctx.createGain(); master.gain.value = 0.9; master.connect(ctx.destination);
    verb = ctx.createConvolver(); verb.buffer = impulse();
    const verbGain = ctx.createGain(); verbGain.gain.value = 0.35; verb.connect(verbGain).connect(master);
    sfx = ctx.createGain(); sfx.gain.value = 0.9; sfx.connect(master);
    amb = ctx.createGain(); amb.gain.value = 0.55; amb.connect(master);
    music = ctx.createGain(); music.gain.value = 0.16; music.connect(master); music.connect(verb);

    // Wind: brown noise through a moving low-pass.
    const wind = ctx.createBufferSource(); wind.buffer = noiseBuffer(4, true); wind.loop = true;
    const wf = ctx.createBiquadFilter(); wf.type = 'lowpass'; wf.frequency.value = 420;
    const wg = ctx.createGain(); wg.gain.value = 0.32;
    wind.connect(wf).connect(wg).connect(amb); wind.start();
    nodes.wind = {f: wf, g: wg};
    // Creek: white noise band-passed, gain by distance.
    const cr = ctx.createBufferSource(); cr.buffer = noiseBuffer(3); cr.loop = true;
    const cf = ctx.createBiquadFilter(); cf.type = 'bandpass'; cf.frequency.value = 1600; cf.Q.value = 0.6;
    const cf2 = ctx.createBiquadFilter(); cf2.type = 'highshelf'; cf2.frequency.value = 3000; cf2.gain.value = -8;
    const cg = ctx.createGain(); cg.gain.value = 0;
    cr.connect(cf).connect(cf2).connect(cg).connect(amb); cr.start();
    nodes.creek = cg;
    // Crickets at night: a pulsing high tone.
    const ck = ctx.createOscillator(); ck.type = 'sine'; ck.frequency.value = 4400;
    const ckAm = ctx.createOscillator(); ckAm.frequency.value = 23;
    const ckAmG = ctx.createGain(); ckAmG.gain.value = 0.5;
    const ckG = ctx.createGain(); ckG.gain.value = 0;
    const ckOut = ctx.createGain(); ckOut.gain.value = 0;
    ckAm.connect(ckAmG).connect(ckG.gain);
    ck.connect(ckG).connect(ckOut).connect(amb); ck.start(); ckAm.start();
    nodes.crickets = ckOut;

    await Promise.all(SAMPLES.map(async (n) => {
      try {
        const r = await fetch(`assets/audio/${n}.wav`);
        buffers[n] = await ctx.decodeAudioData(await r.arrayBuffer());
      } catch { /* a missing sample just stays silent */ }
    }));
  }

  function play(name, {gain = 1, rate = 1, pan = 0, wet = 0.15, when = 0} = {}) {
    if (!ctx || !buffers[name]) return;
    const s = ctx.createBufferSource(); s.buffer = buffers[name];
    s.playbackRate.value = rate * (0.94 + Math.random() * 0.12);
    const g = ctx.createGain(); g.gain.value = gain;
    const p = ctx.createStereoPanner ? ctx.createStereoPanner() : null;
    if (p) { p.pan.value = Math.max(-1, Math.min(1, pan)); s.connect(g).connect(p).connect(sfx); } else s.connect(g).connect(sfx);
    if (wet > 0) { const wg = ctx.createGain(); wg.gain.value = wet; g.connect(wg).connect(verb); }
    s.start(ctx.currentTime + when);
  }

  function env(g, t, a, peak, d) {
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(peak, t + a);
    g.gain.exponentialRampToValueAtTime(0.0001, t + a + d);
  }

  function bird(pan = 0, dist = 1) {
    if (!ctx) return;
    const t = ctx.currentTime;
    const kind = Math.random();
    const notes = kind < 0.4 ? 3 + Math.floor(Math.random() * 4) : kind < 0.75 ? 2 : 1;
    const base = 2200 + Math.random() * 2600;
    const p = ctx.createStereoPanner ? ctx.createStereoPanner() : null;
    const out = ctx.createGain(); out.gain.value = 0.06 / dist * (1 - quietness * 0.75);
    if (p) { p.pan.value = pan; out.connect(p).connect(amb); } else out.connect(amb);
    const wg = ctx.createGain(); wg.gain.value = 0.4; out.connect(wg).connect(verb);
    for (let i = 0; i < notes; i++) {
      const o = ctx.createOscillator(); o.type = 'sine';
      const g = ctx.createGain();
      const t0 = t + i * (0.09 + Math.random() * 0.06);
      const f0 = base * (kind < 0.4 ? 1 + 0.12 * Math.sin(i) : 1);
      o.frequency.setValueAtTime(f0, t0);
      o.frequency.exponentialRampToValueAtTime(f0 * (kind < 0.75 ? 1.35 : 0.6), t0 + 0.07);
      env(g, t0, 0.008, 1, 0.08);
      o.connect(g).connect(out); o.start(t0); o.stop(t0 + 0.2);
    }
  }

  function owl() {
    if (!ctx) return;
    const t = ctx.currentTime;
    for (let i = 0; i < 3; i++) {
      const o = ctx.createOscillator(); o.type = 'sine';
      const g = ctx.createGain();
      const t0 = t + i * (i === 1 ? 0.35 : 0.5);
      o.frequency.setValueAtTime(390, t0); o.frequency.linearRampToValueAtTime(350, t0 + 0.3);
      env(g, t0, 0.05, 0.05, i === 2 ? 0.6 : 0.25);
      o.connect(g).connect(amb); g.connect(verb); o.start(t0); o.stop(t0 + 1);
    }
  }

  // A soft plucked note: two partials and a quick decay into the reverb.
  const SCALE = [0, 2, 4, 7, 9, 12, 14, 16, 19];
  function note(semi, when = 0, vel = 1) {
    if (!ctx) return;
    const t = ctx.currentTime + when;
    const f = 196 * Math.pow(2, semi / 12);
    for (const [mul, type, gmul] of [[1, 'triangle', 1], [2, 'sine', 0.3], [3.01, 'sine', 0.08]]) {
      const o = ctx.createOscillator(); o.type = type; o.frequency.value = f * mul;
      const g = ctx.createGain();
      env(g, t, 0.006, 0.22 * vel * gmul, 2.8);
      const lp = ctx.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 1800;
      o.connect(lp).connect(g).connect(music); o.start(t); o.stop(t + 3.2);
    }
  }
  function phrase() {
    const n = 2 + Math.floor(Math.random() * 4);
    let s = SCALE[Math.floor(Math.random() * 5)];
    for (let i = 0; i < n; i++) {
      note(s, i * (0.45 + Math.random() * 0.5), 0.8 - i * 0.1);
      s = SCALE[Math.max(0, Math.min(SCALE.length - 1, SCALE.indexOf(s) + (Math.random() < 0.5 ? -1 : 1) * (1 + Math.floor(Math.random() * 2))))] ?? s;
    }
    if (Math.random() < 0.4) note(-12 + SCALE[Math.floor(Math.random() * 3)], 0, 0.6);
  }
  function chord(when = 0) { for (const s of [0, 4, 7, 12, 16]) note(s, when + Math.random() * 0.04, 0.6); }

  function creak(intensity = 1) {
    if (!ctx) return;
    const t = ctx.currentTime;
    const o = ctx.createOscillator(); o.type = 'sawtooth';
    o.frequency.setValueAtTime(70, t);
    o.frequency.linearRampToValueAtTime(48, t + 1.6);
    const lfo = ctx.createOscillator(); lfo.frequency.value = 13;
    const lg = ctx.createGain(); lg.gain.value = 18;
    lfo.connect(lg).connect(o.frequency);
    const bp = ctx.createBiquadFilter(); bp.type = 'bandpass'; bp.frequency.value = 420; bp.Q.value = 4;
    const g = ctx.createGain();
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(0.25 * intensity, t + 0.4);
    g.gain.exponentialRampToValueAtTime(0.0001, t + 1.8);
    o.connect(bp).connect(g).connect(sfx); g.connect(verb);
    o.start(t); lfo.start(t); o.stop(t + 2); lfo.stop(t + 2);
  }

  function twang() {
    if (!ctx) return;
    const t = ctx.currentTime;
    const o = ctx.createOscillator(); o.type = 'sawtooth';
    o.frequency.setValueAtTime(180, t); o.frequency.exponentialRampToValueAtTime(70, t + 0.35);
    const g = ctx.createGain(); env(g, t, 0.004, 0.35, 0.4);
    const lp = ctx.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 1400;
    o.connect(lp).connect(g).connect(sfx); g.connect(verb); o.start(t); o.stop(t + 0.5);
    const n = ctx.createBufferSource(); n.buffer = noiseBuffer(0.3);
    const ng = ctx.createGain(); env(ng, t, 0.002, 0.5, 0.12);
    const nb = ctx.createBiquadFilter(); nb.type = 'bandpass'; nb.frequency.value = 900;
    n.connect(nb).connect(ng).connect(sfx); n.start(t);
  }
  function zing() {
    if (!ctx) return;
    const t = ctx.currentTime;
    const o = ctx.createOscillator(); o.type = 'sine';
    o.frequency.setValueAtTime(1800, t); o.frequency.exponentialRampToValueAtTime(2600, t + 0.05); o.frequency.exponentialRampToValueAtTime(1300, t + 0.6);
    const g = ctx.createGain(); env(g, t, 0.003, 0.07, 0.6);
    o.connect(g).connect(sfx); g.connect(verb); o.start(t); o.stop(t + 0.7);
  }
  function ratchet(n = 6, spacing = 0.09) {
    if (!ctx) return;
    for (let i = 0; i < n; i++) {
      const t = ctx.currentTime + i * spacing;
      const s = ctx.createBufferSource(); s.buffer = noiseBuffer(0.05);
      const g = ctx.createGain(); env(g, t, 0.001, 0.18, 0.03);
      const hp = ctx.createBiquadFilter(); hp.type = 'highpass'; hp.frequency.value = 2500;
      s.connect(hp).connect(g).connect(sfx); s.start(t);
    }
  }
  function step(surface = 'duff') {
    if (!ctx) return;
    const t = ctx.currentTime;
    const s = ctx.createBufferSource(); s.buffer = noiseBuffer(0.2);
    const f = ctx.createBiquadFilter();
    f.type = surface === 'water' ? 'bandpass' : 'lowpass';
    f.frequency.value = surface === 'water' ? 900 : surface === 'wood' ? 600 : 1300 + Math.random() * 500;
    const g = ctx.createGain(); env(g, t, 0.005, surface === 'water' ? 0.12 : 0.07, surface === 'wood' ? 0.06 : 0.12);
    s.connect(f).connect(g).connect(sfx); s.start(t);
  }

  function update(dt, {night = 0, creekDist = 99, wind = 0.5, inForest = 0.5}) {
    if (!ctx) return;
    const now = ctx.currentTime;
    nodes.wind.g.gain.setTargetAtTime(0.18 + 0.25 * wind, now, 0.5);
    nodes.wind.f.frequency.setTargetAtTime(300 + 500 * wind, now, 0.8);
    nodes.creek.gain.setTargetAtTime(Math.max(0, 0.38 * (1 - creekDist / 38)), now, 0.3);
    nodes.crickets.gain.setTargetAtTime(0.012 * night, now, 1.5);
    birdTimer -= dt;
    if (birdTimer < 0) {
      birdTimer = (0.6 + Math.random() * 3.5) * (1 + quietness * 3) / (0.3 + 0.7 * (1 - night));
      if (night < 0.6) bird((Math.random() - 0.5) * 1.6, 1 + Math.random() * 2);
    }
    owlTimer -= dt;
    if (owlTimer < 0) { owlTimer = 25 + Math.random() * 40; if (night > 0.7) owl(); }
    noteTimer -= dt;
    if (noteTimer < 0) { noteTimer = 9 + Math.random() * 16; phrase(); }
  }

  return {
    start, play, update, creak, twang, zing, ratchet, step, chord, note,
    setQuietness(q) { quietness = q; },
    get ready() { return !!ctx; },
    setMuted(m) { if (master) master.gain.value = m ? 0 : 0.9; },
  };
}
