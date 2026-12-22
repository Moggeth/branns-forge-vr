// The Timberline in Heartwood: the valley's old twin-bolt ballista. You tow
// it on its skids, set it down facing a stand, man it, and loose a pair of
// bolts whose filament shears every trunk it can between them. Trees fall
// the way the wire was travelling.
import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {createTimberlineBallista} from './timberline/timberline-ballista.js';
import {createTimberlineBoltPair, collectMaterials} from './timberline/timberline-bolts.js';
import {TIMBERLINE_FLIGHT} from './timberline/timberline-flight.js';
import {createTimberlineFx} from './timberline/timberline-fx.js';
import {heightAt, normalAt} from './world.js';
import {SPECIES, trunkRadius} from './trees.js';

export async function createTimberline(scene, {forest, events, onProgress}) {
  const loader = new GLTFLoader();
  const load = (url) => new Promise((res, rej) => loader.load(url, res, (e) => onProgress?.(url, e), rej));
  const [machineGltf, boltGltf] = await Promise.all([load('assets/timberline_ballista.glb'), load('assets/timberline_bolts.glb')]);
  const tb = createTimberlineBallista(machineGltf, {lodDistance: 22});
  scene.add(tb.object);
  const shared = collectMaterials(tb.object);
  const fx = createTimberlineFx({maxChips: 220});
  scene.add(fx.object);

  let wide = false;
  const flight = () => ({...TIMBERLINE_FLIGHT, tautHalf: wide ? 1.45 : 1.0, range: 120, maxYawDeg: 9});
  const pool = [];
  function getPair() {
    let p = pool.find((x) => !x.busy);
    if (!p || p.wide !== wide) {
      if (p) { p.pair.dispose(); pool.splice(pool.indexOf(p), 1); }
      p = {pair: createTimberlineBoltPair(boltGltf, {flight: flight(), sharedMaterials: shared}), busy: false, wide};
      scene.add(p.pair.group);
      p.pair.group.visible = false;
      pool.push(p);
    }
    return p;
  }

  // ---------------- placement and towing
  const state = {mode: 'placed', pos: new THREE.Vector3(), yaw: 0, vel: new THREE.Vector3()};
  function place(x, z, yaw) {
    state.pos.set(x, heightAt(x, z), z);
    state.yaw = yaw;
    apply();
  }
  const up = new THREE.Vector3(0, 1, 0), nrm = new THREE.Vector3(), qa = new THREE.Quaternion(), qb = new THREE.Quaternion();
  function apply() {
    tb.object.position.copy(state.pos);
    // Sit square on the slope.
    normalAt(state.pos.x, state.pos.z, nrm);
    qa.setFromUnitVectors(up, nrm.lerp(up, 0.35).normalize());
    qb.setFromAxisAngle(up, state.yaw);
    tb.object.quaternion.copy(qa).multiply(qb);
  }

  function tow(playerPos, playerYaw, dt) {
    // Trails 2.8 m behind on its skids; yaw follows the pull.
    const tx = playerPos.x + Math.sin(playerYaw) * 2.8, tz = playerPos.z + Math.cos(playerYaw) * 2.8;
    const dx = tx - state.pos.x, dz = tz - state.pos.z;
    const k = 1 - Math.exp(-dt * 5);
    state.pos.x += dx * k; state.pos.z += dz * k;
    state.pos.y = heightAt(state.pos.x, state.pos.z) + 0.04;
    const pull = Math.atan2(-(playerPos.x - state.pos.x), -(playerPos.z - state.pos.z));
    let d = pull - state.yaw; d = Math.atan2(Math.sin(d), Math.cos(d));
    state.yaw += d * (1 - Math.exp(-dt * 3));
    apply();
  }

  // ---------------- firing
  const flights = [];
  tb.on('release', (frame) => {
    const p = getPair();
    p.busy = true;
    p.pair.group.visible = true;
    p.pair.launch(frame);
    const f = {p, frame, energy: wide ? 2.6 : 1.8, prevL: null, prevR: null, stopped: false, cut: new Set(), age: 0, linger: 0};
    flights.push(f);
    fx.dust(frame.launch.origin.clone().addScaledVector(frame.launch.forward, 0.6), {count: 5});
    events.emit('tl_release', {frame});
    p.pair.on('filament_taut', () => events.emit('tl_taut', {}));
  });
  tb.on('*', (e) => { if (e.name === 'winding_start' || e.name === 'strings_latched' || e.name === 'bolts_seat' || e.name === 'reload_complete') events.emit('tl_' + e.name, {}); });

  const v = new THREE.Vector3(), L = new THREE.Vector3(), R = new THREE.Vector3(), C = new THREE.Vector3(), C0 = new THREE.Vector3();
  const near = [];
  function stepFlight(f, dt, camera, vh) {
    const pair = f.p.pair;
    pair.update(dt, camera, vh);
    f.age += dt;
    const s = pair.state;
    if (!s) return;
    L.fromArray(s.left); R.fromArray(s.right); C.fromArray(s.centre);
    const fwd = f.frame.launch.forward, right = f.frame.launch.right;
    if (!f.stopped && f.prevC) {
      C0.copy(f.prevC);
      forest.near(C.x, C.z, 9, near);
      for (const t of near) {
        if (t.state !== 'standing' && t.state !== 'notched') continue;
        if (f.cut.has(t.id)) continue;
        const rel0 = v.set(t.x - C0.x, 0, t.z - C0.z).dot(fwd);
        const rel1 = v.set(t.x - C.x, 0, t.z - C.z).dot(fwd);
        const rc = trunkRadius(SPECIES[t.species], t.H, t.radius, Math.max(0.2, C.y - t.y));
        if (!(rel0 > -rc && rel1 <= rc)) continue;
        const lat = v.set(t.x - C.x, 0, t.z - C.z).dot(right);
        const half = s.half;
        const yCut = C.y - t.y;
        if (yCut < 0.15 || yCut > t.crownBase + 2) continue;
        if (Math.abs(lat) > half + rc + 0.05) continue;
        const point = new THREE.Vector3(t.x, C.y, t.z).addScaledVector(right, -Math.sign(lat || 1) * rc);
        if (Math.abs(lat) > half + rc * 0.25) {
          // A bolt strikes the trunk head on: it buries itself and the pair stops.
          f.stopped = true;
          pair.impact({point, resistance: 1});
          fx.chips(point, fwd.clone().negate(), {count: 26, speed: 4});
          events.emit('tl_bury', {tree: t, point});
          break;
        }
        // The filament shears it.
        f.cut.add(t.id);
        const res = Math.min(1.2, rc / 0.42);
        f.energy -= 0.35 + res * 0.55;
        pair.filament.pluck(1.2);
        fx.chips(point, fwd.clone().negate(), {count: 40, speed: 6});
        fx.chips(point.clone().addScaledVector(fwd, rc * 2), fwd, {count: 18, speed: 3});
        events.emit('tl_shear', {tree: t, cutY: yCut, dir: fwd, point});
        if (f.energy <= 0) {
          f.stopped = true;
          pair.impact({point: point.clone().addScaledVector(fwd, 0.4), resistance: 0.97});
          events.emit('tl_spent', {point});
          break;
        }
      }
      // The pair comes down to earth.
      const g = heightAt(C.x, C.z);
      if (!f.stopped && C.y < g + 0.08) {
        f.stopped = true;
        pair.impact({point: C.clone(), resistance: 1});
        fx.dust(C, {count: 8});
        events.emit('tl_ground', {point: C.clone()});
      }
    }
    f.prevC = (f.prevC || new THREE.Vector3()).copy(C);
    if (!pair.alive) {
      f.linger += dt;
      if (f.linger > 5) { pair.group.visible = false; f.p.busy = false; f.done = true; }
    }
  }

  // ---------------- aim guide: a faint chalk ribbon along the coming cut
  const guideN = 36;
  const guideGeo = new THREE.BufferGeometry();
  const gp = new Float32Array(guideN * 2 * 3);
  const ga = new Float32Array(guideN * 2);
  const gi = [];
  for (let i = 0; i < guideN - 1; i++) { const k = i * 2; gi.push(k, k + 2, k + 1, k + 1, k + 2, k + 3); }
  guideGeo.setAttribute('position', new THREE.BufferAttribute(gp, 3));
  guideGeo.setAttribute('alpha', new THREE.BufferAttribute(ga, 1));
  guideGeo.setIndex(gi);
  const guideMat = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false,
    uniforms: {uCol: {value: new THREE.Color('#fff2d6')}, uTime: {value: 0}},
    vertexShader: 'attribute float alpha; varying float vA; varying float vD; void main(){ vA = alpha; vD = float(gl_VertexID / 2); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
    fragmentShader: 'uniform vec3 uCol; uniform float uTime; varying float vA; varying float vD; void main(){ float dash = step(0.4, fract(vD * 0.5 - uTime * 1.2)); gl_FragColor = vec4(uCol, vA * (0.18 + 0.45 * dash)); }',
  });
  const guide = new THREE.Mesh(guideGeo, guideMat);
  guide.frustumCulled = false;
  guide.visible = false;
  scene.add(guide);
  function updateGuide(time) {
    if (!guide.visible) return;
    const fr = tb.launchFrame();
    const o = fr.launch.origin, fw = fr.launch.forward, rt = fr.launch.right;
    const cfg = flight();
    let stop = false;
    // Chalked on the ground under the flight: two rails as wide as the filament
    // will spread, fading out where the pair would come down.
    for (let i = 0; i < guideN; i++) {
      const t = i * 0.05;
      const d = cfg.speed * t;
      const half = Math.min(cfg.tautHalf, 0.45 + (cfg.tautHalf - 0.45) * Math.min(1, t / cfg.tautTime));
      const x = o.x + fw.x * d, z = o.z + fw.z * d, y = o.y + fw.y * d - 0.5 * cfg.gravity * t * t;
      if (y < heightAt(x, z)) stop = true;
      for (const sgn of [-1, 1]) {
        const k = (i * 2 + (sgn > 0 ? 1 : 0));
        const px = x + rt.x * half * sgn * 1.0, pz = z + rt.z * half * sgn * 1.0;
        gp[k * 3] = px; gp[k * 3 + 1] = heightAt(px, pz) + 0.06; gp[k * 3 + 2] = pz;
        ga[k] = stop ? 0 : (1 - i / guideN) * Math.min(1, i / 2);
      }
    }
    guideGeo.attributes.position.needsUpdate = true;
    guideGeo.attributes.alpha.needsUpdate = true;
    guideMat.uniforms.uTime.value = time;
  }

  function update(dt, camera, vh, time) {
    tb.update(dt, camera, vh);
    for (let i = flights.length - 1; i >= 0; i--) {
      stepFlight(flights[i], dt, camera, vh);
      if (flights[i].done) flights.splice(i, 1);
    }
    fx.update(dt);
    updateGuide(time);
  }

  return {
    tb, state, place, tow, apply, update, fx,
    get object() { return tb.object; },
    setWide(w) { wide = !!w; },
    setGuide(on) { guide.visible = on; },
    fire() { return tb.fire(); },
    get loaded() { return tb.state === 'loaded'; },
    operatorEye(out) { return tb.socketWorld('Socket_OperatorEye', out); },
  };
}
