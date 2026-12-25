// The Golden Arrow trailer stems, edited for real-time play. Seconds in the
// stereo 24 kHz bank. Web Audio decodes at the listener's own sample rate.
const clips = {
  peeps: [0, .62, .155],
  crown: [.65, 3, .27],
  shot: [3.68, 1.6, .46],
  answer: [5.31, .77, .25],
};

// One voice per phrase, separate from the ratchet's busy one-shot pool.
// The shared SFX bus still owns master volume, ducking and limiting.
export function createGoldenArrow(context, out) {
  let buffer, quietUntil = 0, disposed = false;
  const active = new Map(), answered = new Set();
  const stats = {ready:false, error:null, peeps:0, crown:0, shot:0, answer:0};
  async function load() {
    try {
      const response = await fetch('/assets/siegebird-gold.wav');
      if (!response.ok) throw Error('HTTP ' + response.status);
      const decoded = await context.decodeAudioData(await response.arrayBuffer());
      if (decoded.numberOfChannels !== 2 || decoded.duration < 6.08) throw Error('Invalid Golden Arrow bank');
      if (!disposed) { buffer = decoded; stats.ready = true; }
    } catch (error) {
      stats.error = String(error);
      console.warn('Siegebird is using synthesized calls. Reload to retry the Golden Arrow recordings.', stats.error);
    }
  }
  const ready = load();

  function stop(name) {
    const voice = active.get(name);
    if (!voice) return;
    const t = context.currentTime;
    voice.gain.setTargetAtTime(0, t, .009);
    voice.source.stop(t + .04);
    active.delete(name);
  }
  function play(name, start = context.currentTime, side = 0) {
    if (!buffer || disposed || context.state !== 'running') return false;
    stop(name);
    const [offset, seconds, level] = clips[name];
    const source = context.createBufferSource(), volume = context.createGain();
    const pan = side && context.createStereoPanner ? context.createStereoPanner() : null;
    if (pan) {
      pan.pan.setValueAtTime(side * .48, start);
      pan.pan.linearRampToValueAtTime(0, start + .48);
      volume.connect(pan).connect(out);
    } else volume.connect(out);
    volume.gain.value = level;
    source.buffer = buffer;
    source.connect(volume);
    source.onended = () => {
      if (active.get(name)?.source === source) active.delete(name);
      source.disconnect(); volume.disconnect(); pan?.disconnect();
    };
    source.start(start, offset, seconds);
    active.set(name, {source, gain:volume.gain});
    stats[name]++;
    return true;
  }
  function stow() {
    stop('crown'); stop('peeps'); quietUntil = 0;
  }
  return {
    stats, ready,
    enter(side) {
      quietUntil = context.currentTime + clips.peeps[1];
      return play('peeps', context.currentTime, side);
    },
    seat() { return play('crown', Math.max(context.currentTime, quietUntil)); },
    fire() {
      // The two peeps get to finish even on an immediate perfect-wind shot.
      stop('crown');
      return play('shot');
    },
    landed(event, playerId) {
      if (!event.golden) return;
      const apple = event.kind === 'apple_pierce';
      if (!apple && event.kind !== 'pierce' && event.kind !== 'embed') return;
      const id = apple ? event.projectileId : event.id;
      if (!id || (apple ? event.by : event.ownerId) !== playerId || answered.has(id)) return;
      // One reply per projectile, even through a shield, several foes and a tree.
      answered.add(id);
      if (answered.size > 16) answered.delete(answered.values().next().value);
      play('answer');
    },
    stow,
    dispose() {
      disposed = true;
      for (const name of active.keys()) stop(name);
      buffer = null; answered.clear();
    },
  };
}
