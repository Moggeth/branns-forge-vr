// Heartwood: a quiet season at the timberline.
// One lumberer, one valley, one old Timberline. Fell with care, float the
// logs to the boom, fill the mill's orders, plant what you take, and read the
// valley's history in its stumps.
import * as THREE from 'three';
import {buildTerrain, buildWater, buildSky, buildFarLayers, skyState, newSkyState, heightAt, creek, CABIN, CABIN_YAW, BOOM,
  WATER_Y, LAKE, VALLEY_CENTRE} from './world.js';
import {createForest, makeNotch, makeStump, FallingTree, SPECIES, SPECIES_KEYS, trunkRadius} from './trees.js';
import {drawRings, THIS_YEAR} from './rings.js';
import {createLogs} from './logs.js';
import {buildHomestead} from './cabin.js';
import {createFx} from './fx.js';
import {createAudio} from './audio.js';
import {createInput, createPlayer, EYE} from './player.js';
import {createTimberline} from './timberline.js';
import {smoothstep, clamp} from './noise.js';

const $ = (id) => document.getElementById(id);
const MOBILE = matchMedia('(pointer: coarse)').matches || /Android|iPhone|iPad/i.test(navigator.userAgent);
const SAVE_KEY = 'heartwood.save.v1';
const DAY_SECONDS = 16 * 60;

// ------------------------------------------------------------------ events
const listeners = new Map();
const events = {
  on(n, f) { if (!listeners.has(n)) listeners.set(n, []); listeners.get(n).push(f); },
  emit(n, d = {}) { for (const f of listeners.get(n) || []) f(d); },
};

// ------------------------------------------------------------------ renderer
const canvas = $('c');
const renderer = new THREE.WebGLRenderer({canvas, antialias: !MOBILE, powerPreference: 'high-performance'});
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.05;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = MOBILE ? THREE.PCFShadowMap : THREE.PCFSoftShadowMap;
renderer.localClippingEnabled = true;
let pixelRatio = Math.min(devicePixelRatio || 1, MOBILE ? 1.5 : 1.75);
renderer.setPixelRatio(pixelRatio);

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(MOBILE ? 74 : 70, innerWidth / innerHeight, 0.05, 6000);
scene.add(camera);
const uniforms = {uTime: {value: 0}, uGust: {value: 0}};
scene.fog = new THREE.FogExp2(0xb6cad6, 0.004);

const sun = new THREE.DirectionalLight(0xffffff, 2);
sun.castShadow = true;
const SH = MOBILE ? 38 : 56;
sun.shadow.mapSize.set(MOBILE ? 1024 : 2048, MOBILE ? 1024 : 2048);
Object.assign(sun.shadow.camera, {left: -SH, right: SH, top: SH, bottom: -SH, near: 1, far: 420});
sun.shadow.bias = -0.0006;
sun.shadow.normalBias = 0.04;
scene.add(sun, sun.target);
const hemi = new THREE.HemisphereLight(0xb4cbe6, 0x544a36, 0.9);
scene.add(hemi);

function resize() {
  renderer.setSize(innerWidth, innerHeight, false);
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
}
addEventListener('resize', resize);
resize();

// ------------------------------------------------------------------ world
const sky = buildSky(uniforms);
scene.add(sky.mesh);
const far = buildFarLayers();
scene.add(far.group);
const terrain = buildTerrain(uniforms, {mobile: MOBILE});
scene.add(terrain.terrain, terrain.outer);
const water = buildWater(uniforms);
scene.add(water.lake, water.creek);
const forest = createForest(scene, uniforms, {mobile: MOBILE});
const home = buildHomestead(scene, uniforms);
const logs = createLogs(scene, events);
const fx = createFx(scene, {mobile: MOBILE});
const audio = createAudio();
const input = createInput(canvas);
const colliders = [...home.colliders];
const tlCollider = {c: new THREE.Vector3(), r: 1.25, enabled: true};
colliders.push(tlCollider);
const player = createPlayer(camera, {colliders, forest, events, audio});
const P = player.p;
const skyS = newSkyState();

// Ground cover: rocks, ferns and grass, instanced and scattered once.
(function scatter() {
  const rnd = (() => { let a = 99; return () => ((a = (a * 16807) % 2147483647) / 2147483647); })();
  const fernGeo = (() => {
    const pos = [], col = [];
    const c0 = new THREE.Color('#3f5a2e'), c1 = new THREE.Color('#7f8f44');
    for (let i = 0; i < 7; i++) {
      const a = (i / 7) * Math.PI * 2 + rnd() * 0.4;
      const l = 0.7 + rnd() * 0.4, w = 0.13;
      const dx = Math.cos(a), dz = Math.sin(a);
      const tip = [dx * l, 0.25 + rnd() * 0.2, dz * l], mid = [dx * l * 0.5, 0.45, dz * l * 0.5];
      const sx = -dz * w, sz = dx * w;
      pos.push(0, 0.02, 0, mid[0] + sx, mid[1], mid[2] + sz, mid[0] - sx, mid[1], mid[2] - sz);
      pos.push(mid[0] + sx, mid[1], mid[2] + sz, tip[0], tip[1], tip[2], mid[0] - sx, mid[1], mid[2] - sz);
      for (const cc of [c0, c1, c1, c1, c0.clone().lerp(c1, 1.2), c1]) col.push(cc.r, cc.g, cc.b);
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
    g.setAttribute('sway', new THREE.Float32BufferAttribute(pos.map((_, i) => (i % 3 === 1 ? pos[i] * 0.25 : 0)).filter((_, i) => i % 3 === 1), 1));
    g.computeVertexNormals();
    return g;
  })();
  const grassGeo = (() => {
    const pos = [], col = [];
    const base = new THREE.Color('#5d6a2e'), tip = new THREE.Color('#c2b464');
    for (let i = 0; i < 9; i++) {
      const a = rnd() * Math.PI, r = rnd() * 0.25, h = 0.35 + rnd() * 0.35;
      const x = Math.cos(a * 2) * r, z = Math.sin(a * 2) * r, w = 0.035;
      const lx = (rnd() - 0.5) * 0.25, lz = (rnd() - 0.5) * 0.25;
      pos.push(x - Math.cos(a) * w, 0, z - Math.sin(a) * w, x + Math.cos(a) * w, 0, z + Math.sin(a) * w, x + lx, h, z + lz);
      col.push(base.r, base.g, base.b, base.r, base.g, base.b, tip.r, tip.g, tip.b);
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
    g.setAttribute('sway', new THREE.Float32BufferAttribute(pos.filter((_, i) => i % 3 === 1).map((y) => y * 0.5), 1));
    g.computeVertexNormals();
    return g;
  })();
  const rockGeo = new THREE.DodecahedronGeometry(1, 0);
  const plantMat = forest.material.clone();
  plantMat.onBeforeCompile = forest.material.onBeforeCompile;
  plantMat.customProgramCacheKey = forest.material.customProgramCacheKey;
  plantMat.side = THREE.DoubleSide;
  const rockMat = new THREE.MeshStandardMaterial({color: '#77716b', roughness: 1, flatShading: true});
  const sets = [
    {geo: fernGeo, mat: plantMat, n: MOBILE ? 1600 : 3200, want: (x, z, h, dens) => dens > 0 && h > 1, s: [0.7, 1.5], shadow: false},
    {geo: grassGeo, mat: plantMat, n: MOBILE ? 2200 : 4800, want: (x, z, h, dens) => dens < 0.1 && h > 0.8, s: [0.8, 1.6], shadow: false},
    {geo: rockGeo, mat: rockMat, n: MOBILE ? 260 : 420, want: (x, z, h) => h > 0.4, s: [0.25, 1.4], shadow: true, sink: 0.35},
  ];
  const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler(), sc = new THREE.Vector3(), ps = new THREE.Vector3();
  for (const set of sets) {
    const im = new THREE.InstancedMesh(set.geo, set.mat, set.n);
    let k = 0, tries = 0;
    while (k < set.n && tries++ < set.n * 8) {
      const rr = 205 * Math.sqrt(rnd()), aa = rnd() * Math.PI * 2;
      const x = VALLEY_CENTRE.x + Math.cos(aa) * rr, z = VALLEY_CENTRE.y + Math.sin(aa) * rr;
      const h = heightAt(x, z);
      const c = creek.nearest(x, z);
      if (c.d < c.width * 0.5 + 0.6) continue;
      if (Math.hypot(x - CABIN.x, z - CABIN.z) < 9) continue;
      const dens = Math.sin(x * 0.05) * Math.cos(z * 0.043) + (rnd() - 0.5) * 0.8;
      if (!set.want(x, z, h, dens)) continue;
      const s = set.s[0] + (set.s[1] - set.s[0]) * rnd() * rnd();
      e.set(set.sink ? rnd() * 3 : 0, rnd() * 6.3, set.sink ? rnd() * 3 : 0);
      q.setFromEuler(e);
      sc.set(s, s * (set.sink ? 0.7 : 1), s);
      ps.set(x, h - (set.sink ? s * set.sink : 0), z);
      im.setMatrixAt(k++, m4.compose(ps, q, sc));
    }
    im.count = k;
    im.castShadow = set.shadow; im.receiveShadow = true;
    im.computeBoundingSphere();
    scene.add(im);
  }
})();

// Saplings you plant: one instanced mesh of small firs that grow day by day.
const saplingMesh = new THREE.InstancedMesh(forest.geos.fir0.lo, forest.material, 400);
saplingMesh.count = 0;
saplingMesh.castShadow = true;
scene.add(saplingMesh);

// ------------------------------------------------------------------ game state
const ORDERS = [
  {from: 'Lowwater Mill', species: 'fir', n: 4, pay: 60, note: 'Fir for the new bridge piers at Lowwater.'},
  {from: 'Ada Pell, shingle-maker', species: 'cedar', n: 3, pay: 66, note: 'Straight cedar. She splits it for roofs.'},
  {from: 'Tomas the turner', species: 'birch', n: 4, pay: 44, note: 'Birch for spools, bowls and a cradle.'},
  {from: 'Lowwater Mill', species: 'fir', n: 6, pay: 96, note: 'Beams for the schoolhouse roof.'},
  {from: 'The boatwright at the narrows', species: 'cedar', n: 5, pay: 115, note: 'Cedar for a lake boat. No knots, if I can.'},
];
function orderFor(i) {
  if (i < ORDERS.length) return ORDERS[i];
  const sp = SPECIES_KEYS[i % 3];
  const n = 4 + (i % 4);
  return {from: ['Lowwater Mill', 'Ada Pell, shingle-maker', 'Tomas the turner'][i % 3], species: sp, n, pay: Math.round(n * 15 * SPECIES[sp].value + i * 2), note: 'Another order down the lake.'};
}
const UPGRADES = [
  {id: 'whetstone', name: 'Honed bit', cost: 30, text: 'A proper edge on the felling axe. Fewer swings to bring a tree down.'},
  {id: 'lantern', name: 'Hand lantern', cost: 20, text: 'Tin and glass. Light on your hands after dark.'},
  {id: 'strap', name: 'Pack frame', cost: 45, text: 'Shoulder four logs at a time instead of two.'},
  {id: 'filament', name: 'Long filament', cost: 80, text: 'Re-strung Timberline: the bolts spread wider and shear more trunks before they spend.'},
];

const G = {
  day: 1, tod: 0.745, coins: 0, orderIdx: 0, got: 0, seeds: 3, upgrades: {}, ringsRead: [], journal: [],
  felled: [], planted: [], ground: [], carry: [], stats: {felled: 0, planted: 0, logs: 0, earned: 0, tl: 0},
  tl: null, started: false, mode: 'walk', paused: true, lastSave: 0,
};
const notches = new Map();
const falls = [];

// ------------------------------------------------------------------ UI helpers
function toast(text) {
  const el = document.createElement('div');
  el.className = 'toast';
  el.textContent = text;
  $('toasts').appendChild(el);
  setTimeout(() => el.remove(), 5200);
}
let subTimer = 0;
function subtitle(text, sec = 6) {
  $('sub').textContent = text;
  $('sub').classList.add('on');
  subTimer = sec;
}
function addJournal(text) {
  G.journal.push({day: G.day, text});
  if (G.journal.length > 80) G.journal.shift();
}
function timeName(t) {
  if (t < 0.22) return 'Night';
  if (t < 0.29) return 'Dawn';
  if (t < 0.45) return 'Morning';
  if (t < 0.58) return 'Midday';
  if (t < 0.7) return 'Afternoon';
  if (t < 0.79) return 'Dusk';
  return 'Night';
}
function updateHud() {
  $('clock').firstChild.nodeValue = `Day ${G.day} · ${timeName(G.tod)}`;
  $('purse').textContent = `${G.coins} coin · ${G.seeds} seedling${G.seeds === 1 ? '' : 's'}`;
  const o = orderFor(G.orderIdx);
  $('order').innerHTML = '';
  const b = document.createElement('b'); b.textContent = o.from;
  const s = document.createElement('span'); s.textContent = `${o.n} ${SPECIES[o.species].plural} logs to the boom · ${G.got} of ${o.n}`;
  const bar = document.createElement('div'); bar.className = 'bar';
  const bi = document.createElement('i'); bi.style.width = `${(G.got / o.n) * 100}%`; bar.appendChild(bi);
  $('order').append(b, s, bar);
  const cap = capacity();
  $('carry').textContent = P.carrying ? `On your shoulder: ${G.carry.map((c) => SPECIES[c].plural).join(', ')} (${P.carrying}/${cap})` : '';
  document.querySelectorAll('#tools span[data-t]').forEach((el) => el.classList.toggle('on', el.dataset.t === P.tool));
  $('btnTool').textContent = P.tool === 'axe' ? 'Axe' : 'Seeds';
}
const capacity = () => (G.upgrades.strap ? 4 : 2);

// ------------------------------------------------------------------ felling
const ray = new THREE.Ray();
const tmpV = new THREE.Vector3(), tmpV2 = new THREE.Vector3();
const nearList = [];

function rayCylinder(o, d, cx, cz, r) {
  // Ray vs infinite vertical cylinder in XZ; returns entry distance or -1.
  const ox = o.x - cx, oz = o.z - cz;
  const a = d.x * d.x + d.z * d.z;
  if (a < 1e-6) return -1;
  const b = 2 * (ox * d.x + oz * d.z), c = ox * ox + oz * oz - r * r;
  const disc = b * b - 4 * a * c;
  if (disc < 0) return -1;
  const t = (-b - Math.sqrt(disc)) / (2 * a);
  return t > 0 ? t : -1;
}

function targetTree(reach = 2.9) {
  camera.getWorldPosition(ray.origin);
  camera.getWorldDirection(ray.direction);
  forest.near(P.pos.x, P.pos.z, reach + 1.5, nearList);
  let best = null, bt = reach;
  for (const t of nearList) {
    if (t.state !== 'standing' && t.state !== 'notched') continue;
    const r = trunkRadius(SPECIES[t.species], t.H, t.radius, 1);
    const d = rayCylinder(ray.origin, ray.direction, t.x, t.z, r);
    if (d < 0 || d > bt) continue;
    const y = ray.origin.y + ray.direction.y * d;
    if (y < t.y || y > t.y + t.crownBase) continue;
    bt = d; best = {tree: t, dist: d, point: ray.origin.clone().addScaledVector(ray.direction, d), y: y - t.y};
  }
  return best;
}

function targetFallen(reach = 3.4) {
  camera.getWorldPosition(ray.origin);
  camera.getWorldDirection(ray.direction);
  let best = null, bd = 1e9;
  for (const f of falls) {
    if (f.state !== 'fallen') continue;
    const a = f.pointAlong(0.02, new THREE.Vector3()), b = f.pointAlong(0.8, new THREE.Vector3());
    const dist = ray.distanceSqToSegment(a, b, tmpV, tmpV2);
    const r = trunkRadius(SPECIES[f.t.species], f.t.H, f.t.radius, f.t.cutY + f.L * 0.3) + 0.45;
    const along = tmpV.distanceTo(ray.origin);
    if (dist < r * r && along < reach && along < bd) { bd = along; best = {fall: f, point: tmpV2.clone()}; }
  }
  return best;
}

function hitsNeeded(t) {
  return Math.max(3, Math.round((1.5 + t.radius * SPECIES[t.species].hitsPerM * 0.75) * (G.upgrades.whetstone ? 0.72 : 1)));
}

function chop(hit) {
  const t = hit.tree;
  const dx = P.pos.x - t.x, dz = P.pos.z - t.z, l = Math.hypot(dx, dz) || 1;
  if (!notches.has(t.id)) {
    t.cutY = clamp(hit.y, 0.45, 1.35);
    const n = makeNotch(t, dx / l, dz / l);
    scene.add(n);
    notches.set(t.id, n);
    t.state = 'notched';
    t.hits = 0;
  }
  const n = notches.get(t.id);
  t.hits++;
  const need = hitsNeeded(t);
  const k = t.hits / need;
  n.scale.set(1, 0.25 + 0.75 * k, 1);
  const pan = 0.2;
  audio.play(t.hits >= need ? 'axe_bite_deep' : (t.hits % 2 ? 'axe_bite_a' : 'axe_bite_b'), {gain: 0.9, pan, rate: t.species === 'birch' ? 1.12 : 1});
  const cp = new THREE.Vector3(t.x, t.y + t.cutY, t.z).add(tmpV.set(dx / l, 0, dz / l).multiplyScalar(trunkRadius(SPECIES[t.species], t.H, t.radius, t.cutY)));
  tl?.fx.chips(cp, tmpV.clone(), {count: 14 + t.hits * 2, speed: 3.5});
  player.recoil(0.6);
  if (t.hits >= need) fell(t, -dx / l, -dz / l);
}

function fell(t, dirX, dirZ, {quiet = false, impulse = 0} = {}) {
  t.state = 'falling';
  forest.setInstanceHidden(t, true);
  const n = notches.get(t.id);
  if (n) { n.removeFromParent(); notches.delete(t.id); }
  const stump = makeStump(t);
  scene.add(stump);
  t.stump = stump;
  t.stumpR = trunkRadius(SPECIES[t.species], t.H, t.radius, t.cutY);
  const f = new FallingTree(forest, t, dirX, dirZ, quiet ? {emit() {}} : events);
  f.omega += impulse;
  scene.add(f.pivot);
  falls.push(f);
  t.fall = f;
  if (!quiet) {
    G.felled.push({id: t.id, cutY: +t.cutY.toFixed(2)});
    G.stats.felled++;
    G.seeds += t.species === 'birch' ? 1 : 2;
    audio.play('trunk_fracture', {gain: 0.85, wet: 0.3});
    setTimeout(() => audio.creak(1), 250);
    if (G.stats.felled === 1) addJournal(`The first tree of the season. A ${SPECIES[t.species].name.toLowerCase()}. I'll read its stump before I go.`);
  }
  return f;
}

events.on('axe_contact', () => {
  const hit = targetTree(3.0);
  if (hit) { chop(hit); return; }
  const fh = targetFallen(3.6);
  if (fh) {
    const f = fh.fall;
    f.buckHits = (f.buckHits || 0) + 1;
    audio.play(f.buckHits % 2 ? 'axe_bite_a' : 'axe_bite_b', {gain: 0.8});
    tl?.fx.chips(fh.point, tmpV.set(0, 1, 0), {count: 16, speed: 3});
    fx.burst(fh.point, {count: 10, colors: SPECIES[f.t.species].foliage, spread: 1});
    player.recoil(0.5);
    if (f.buckHits >= 3) buck(f);
    return;
  }
  // Swing at nothing: a soft whoosh only.
});

function buck(f) {
  const t = f.t;
  const crown = f.pointAlong(0.82, new THREE.Vector3());
  fx.burst(crown, {count: MOBILE ? 60 : 120, colors: SPECIES[t.species].foliage, spread: t.crownR, up: 2.5, life: 5});
  fx.puff(crown, {count: 5, size: 1.6});
  const made = logs.buck(f);
  audio.play('log_bounce_a', {gain: 0.7});
  setTimeout(() => audio.play('log_settle', {gain: 0.6}), 300);
  f.dispose();
  falls.splice(falls.indexOf(f), 1);
  t.state = 'bucked';
  toast(`${made.length} ${SPECIES[t.species].plural} log${made.length > 1 ? 's' : ''} bucked`);
  // Saved as ground logs on the next save.
}

events.on('tree_land', ({tree, speed, fall}) => {
  const p = fall.pointAlong(0.7);
  const d = p.distanceTo(P.pos);
  audio.play('log_land_heavy', {gain: clamp(1.4 - d / 60, 0.2, 1.2), wet: 0.4, rate: 0.85});
  fx.burst(fall.pointAlong(0.85), {count: MOBILE ? 70 : 140, colors: SPECIES[tree.species].foliage, spread: tree.crownR * 0.9, up: 3, life: 5});
  fx.puff(fall.pointAlong(0.55), {count: 6, size: 1.4, speed: 2.5});
  fx.puff(fall.pointAlong(0.9), {count: 5, size: 1.8});
  P.shake = Math.max(P.shake, clamp(2.2 - d / 25, 0, 2));
  uniforms.uGust.value = Math.min(1.5, uniforms.uGust.value + 0.5);
});
events.on('tree_settled', () => {});

// ------------------------------------------------------------------ Timberline glue
let tl = null;
events.on('tl_release', () => { audio.twang(); P.shake = Math.max(P.shake, 0.7); G.stats.tl++; });
events.on('tl_taut', () => audio.zing());
events.on('tl_winding_start', () => audio.ratchet(14, 0.1));
events.on('tl_bolts_seat', () => audio.play('log_grab', {gain: 0.4, rate: 1.4}));
events.on('tl_reload_complete', () => audio.play('log_stow', {gain: 0.35, rate: 1.3}));
events.on('tl_shear', ({tree, cutY, dir}) => {
  tree.cutY = clamp(cutY, 0.2, tree.crownBase);
  const f = fell(tree, dir.x, dir.z, {impulse: 0.22});
  audio.play('axe_bite_deep', {gain: 0.9, rate: 1.3});
  if (G.stats.tl === 1 && !G.tlFirst) { G.tlFirst = true; addJournal('The old Timberline still sings when it lets go. The filament took the trunk clean.'); }
});
events.on('tl_bury', () => audio.play('axe_bite_deep', {gain: 0.7, rate: 0.8}));
events.on('tl_ground', () => audio.play('bark_glance_a', {gain: 0.5, rate: 0.7}));

// ------------------------------------------------------------------ logs & orders
events.on('log_boomed', ({log}) => {
  G.stats.logs++;
  const o = orderFor(G.orderIdx);
  audio.play('log_bounce_b', {gain: 0.35, wet: 0.3});
  if (log.species === o.species && G.got < o.n) {
    G.got++;
    toast(`A ${SPECIES[log.species].plural} log reached the boom · ${G.got} of ${o.n}`);
    if (G.got >= o.n) completeOrder();
  } else {
    const pay = Math.round(6 * SPECIES[log.species].value);
    G.coins += pay; G.stats.earned += pay;
    toast(`A ${SPECIES[log.species].plural} log reached the boom · sold at the yard for ${pay}`);
  }
  updateHud();
});

events.on('raft_full', () => toast('The pen is full · the mill’s tug takes the raft down the lake'));

function completeOrder() {
  const o = orderFor(G.orderIdx);
  G.coins += o.pay; G.stats.earned += o.pay;
  audio.chord();
  subtitle(`${o.from}: order filled. ${o.pay} coin.`, 6);
  addJournal(`Filled the order for ${o.from}. ${o.n} ${SPECIES[o.species].plural} logs, ${o.pay} coin.`);
  G.orderIdx++;
  G.got = 0;
  setTimeout(() => { const n = logs.towRaft(); if (n) toast('The mill’s tug takes the raft down the lake'); }, 5000);
  const next = orderFor(G.orderIdx);
  setTimeout(() => toast(`New order: ${next.from}, ${next.n} ${SPECIES[next.species].plural}`), 7000);
  saveGame();
}

function nearWater(p) {
  const c = creek.nearest(p.x, p.z);
  if (c.d < c.width * 0.5 + 3.2 && c.s < creek.total - 4) return {kind: 'creek'};
  if (Math.hypot(p.x - BOOM.x, p.z - BOOM.z) < 14) return {kind: 'boom'};
  return null;
}

// ------------------------------------------------------------------ interactions
let context = null;
function computeContext() {
  if (G.mode === 'mounted') {
    return {use: tl.loaded ? 'Loose' : 'Winding…', act: 'Step down', actFn: dismount, useFn: () => tl.fire()};
  }
  if (G.mode === 'towing') {
    return {use: null, act: 'Set it down', actFn: setDown};
  }
  const ctx = {use: null, act: null, alt: null};
  if (P.tool === 'axe' && !P.carrying) {
    const t = targetTree(3.0);
    if (t) { ctx.use = 'Chop'; ctx.target = true; ctx.detail = `${SPECIES[t.tree.species].name} · ${Math.round(t.tree.H)} m`; }
    else if (targetFallen(3.6)) { ctx.use = 'Limb & buck'; ctx.target = true; }
    else ctx.use = 'Swing';
  } else if (P.tool === 'seed' && !P.carrying) {
    ctx.use = G.seeds > 0 ? 'Plant' : null;
  }
  if (tl) {
    const d = Math.hypot(P.pos.x - tl.state.pos.x, P.pos.z - tl.state.pos.z);
    if (d < 2.8 && !P.carrying) { ctx.act = 'Man the Timberline'; ctx.actFn = mount; ctx.alt = 'Tow'; ctx.altFn = startTow; return ctx; }
  }
  if (P.carrying) {
    const w = nearWater(P.pos);
    if (w) { ctx.act = w.kind === 'creek' ? 'Roll logs into the creek' : 'Pole logs into the boom'; ctx.actFn = () => dropInWater(w.kind); }
  }
  if (!ctx.act) {
    const l = logs.nearest(P.pos, 2.4);
    if (l && P.carrying < capacity()) { ctx.act = `Shoulder the ${SPECIES[l.species].plural} log`; ctx.actFn = () => shoulder(l); }
    else if (l) { ctx.act = 'Your shoulders are full'; }
  }
  if (!ctx.act) {
    forest.near(P.pos.x, P.pos.z, 2.6, nearList);
    const st = nearList.find((t) => t.stump);
    if (st) { ctx.act = 'Read the rings'; ctx.actFn = () => readRings(st); }
  }
  if (!ctx.act) {
    if (P.pos.distanceTo(home.spots.door) < 2.4) {
      const evening = G.tod > 0.68 || G.tod < 0.22;
      ctx.act = evening ? 'Rest until morning' : 'Open the journal';
      ctx.actFn = evening ? sleep : () => openJournal('days');
    } else if (P.pos.distanceTo(home.spots.bench) < 2.4) {
      ctx.act = 'Workbench'; ctx.actFn = () => openJournal('bench');
    }
  }
  return ctx;
}

function shoulder(l) {
  logs.pickUp(l);
  P.carrying++;
  G.carry.push(l.species);
  l.picked = true;
  logs.logs.splice(logs.logs.indexOf(l), 1);
  l.mesh.removeFromParent();
  audio.play('log_grab', {gain: 0.7});
  updateHud();
}

function dropInWater(kind) {
  const fw = player.forward(new THREE.Vector3()).setY(0).normalize();
  const at = P.pos.clone().addScaledVector(fw, 2);
  G.carry.forEach((sp, i) => {
    const tree = {id: `carry${Date.now()}${i}`, species: sp, seed: Math.floor(Math.random() * 1e9), radius: 0.4};
    const r = sp === 'birch' ? 0.17 : 0.3;
    const mesh = logs.makeMesh(tree, r * 1.05, r * 0.95, 4.2);
    logs.group.add(mesh);
    const log = {tree, species: sp, mesh, r, len: 4.2, state: 'ground', pos: at.clone(), yaw: 0, roll: 0, settle: 1, startY: at.y, s: 0, off: 0,
      bob: Math.random() * 10, spin: 0, slot: -1, value: SPECIES[sp].value};
    logs.logs.push(log);
    setTimeout(() => {
      if (kind === 'creek') logs.launch(log, at.clone().addScaledVector(fw, i * 0.8));
      else { log.pos.copy(at).setY(WATER_Y); logs.toRaft(log); }
    }, i * 380);
    setTimeout(() => audio.play('log_toss', {gain: 0.7}), i * 380);
  });
  toast(kind === 'creek' ? 'The creek takes them down to the boom' : 'Into the boom');
  P.carrying = 0;
  G.carry = [];
  updateHud();
}

function plant() {
  if (G.seeds <= 0) return;
  const fw = player.forward(new THREE.Vector3()).setY(0).normalize();
  const x = P.pos.x + fw.x * 1.6, z = P.pos.z + fw.z * 1.6;
  const h = heightAt(x, z);
  const c = creek.nearest(x, z);
  if (h < 0.6 || c.d < c.width * 0.5 + 1) { toast('Too wet to plant here'); return; }
  forest.near(x, z, 1.6, nearList);
  if (nearList.some((t) => t.state === 'standing' || t.stump)) { toast('Too close to another tree'); return; }
  G.seeds--;
  G.planted.push({x: +x.toFixed(2), z: +z.toFixed(2), day: G.day});
  G.stats.planted++;
  fx.puff(new THREE.Vector3(x, h, z), {count: 3, size: 0.4, speed: 0.6});
  audio.play('bark_glance_b', {gain: 0.25, rate: 0.6});
  rebuildSaplings();
  if (G.stats.planted === 1) addJournal('Planted the first seedling by hand. It will be a tree long after I am not a lumberer.');
  updateHud();
}

function rebuildSaplings() {
  const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), s = new THREE.Vector3(), p = new THREE.Vector3();
  const geoH = forest.geos.fir0.lo.userData.H;
  saplingMesh.count = Math.min(400, G.planted.length);
  G.planted.slice(0, 400).forEach((sp, i) => {
    const age = G.day - sp.day + G.tod;
    const height = 0.35 + Math.min(1, age / 12) * 3.2;
    const k = height / geoH;
    q.setFromAxisAngle(tmpV.set(0, 1, 0), (sp.x * 13.1 + sp.z) % 6.28);
    saplingMesh.setMatrixAt(i, m4.compose(p.set(sp.x, heightAt(sp.x, sp.z) - 0.02, sp.z), q, s.set(k * 1.1, k, k * 1.1)));
  });
  saplingMesh.instanceMatrix.needsUpdate = true;
  saplingMesh.computeBoundingSphere();
}

// ------------------------------------------------------------------ Timberline modes
function mount() {
  G.mode = 'mounted';
  tl.setGuide(true);
  tlCollider.enabled = false;
  subtitleOnce('mount', 'Look to aim. Loose to fire. The filament shears whatever passes between the bolts.');
}
function dismount() {
  G.mode = 'walk';
  tl.setGuide(false);
  tlCollider.enabled = true;
  const back = new THREE.Vector3(Math.sin(tl.state.yaw), 0, Math.cos(tl.state.yaw));
  P.pos.copy(tl.state.pos).addScaledVector(back, 1.9);
  P.groundY = heightAt(P.pos.x, P.pos.z);
}
function startTow() {
  G.mode = 'towing';
  tlCollider.enabled = false;
  audio.play('log_grab', {gain: 0.5, rate: 0.8});
  subtitleOnce('tow', 'The Timberline rides on its skids behind you. Set it down facing the stand you want.');
}
function setDown() {
  G.mode = 'walk';
  // Face the way you're walking, muzzle forward.
  tl.state.yaw = P.yaw;
  tl.apply();
  tlCollider.enabled = true;
  audio.play('log_settle', {gain: 0.5});
  saveGame();
}
const shown = new Set();
function subtitleOnce(key, text) { if (shown.has(key)) return; shown.add(key); subtitle(text, 7); }

// ------------------------------------------------------------------ rings
function readRings(t) {
  const cv = $('ringCanvas');
  const g = cv.getContext('2d');
  g.clearRect(0, 0, 512, 512);
  g.drawImage(drawRings(t, 512, {labels: true}), 0, 0);
  const h = t.history;
  const el = $('ringText');
  el.innerHTML = '';
  const h2 = document.createElement('h2'); h2.textContent = SPECIES[t.species].name;
  const lead = document.createElement('p'); lead.textContent = `${h.age} rings. ${Math.round(t.H)} metres tall when it fell.`;
  el.append(h2, lead);
  for (const ev of h.events) {
    const d = document.createElement('div'); d.className = 'entry';
    const i = document.createElement('i'); i.textContent = ev.text; d.appendChild(i);
    el.appendChild(d);
  }
  const end = document.createElement('div'); end.className = 'entry';
  const ei = document.createElement('i'); ei.textContent = `${THIS_YEAR}: felled by you, in the autumn.`; end.appendChild(ei);
  el.appendChild(end);
  if (!G.ringsRead.includes(t.id)) {
    G.ringsRead.push(t.id);
    const dry = h.events.find((e) => /dry summer/.test(e.text));
    if (G.ringsRead.length === 2 && dry) addJournal(`Two stumps now, and both keep ${dry.year} thin. The whole valley remembers that summer.`);
  }
  openPanel('rings');
}

// ------------------------------------------------------------------ journal
function openPanel(id) {
  $(id).classList.add('on');
  input.state.menuOpen = true;
  if (document.pointerLockElement) document.exitPointerLock();
}
function closePanels() {
  document.querySelectorAll('.panel').forEach((p) => p.classList.remove('on'));
  input.state.menuOpen = false;
}
document.querySelectorAll('[data-close]').forEach((b) => b.addEventListener('click', closePanels));
document.querySelectorAll('.panel').forEach((p) => p.addEventListener('click', (e) => { if (e.target === p) closePanels(); }));
let jtab = 'days';
$('jtabs').addEventListener('click', (e) => { const t = e.target.closest('button'); if (t) { jtab = t.dataset.tab; renderJournal(); } });
function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
function renderJournal() {
  document.querySelectorAll('#jtabs button').forEach((b) => b.classList.toggle('on', b.dataset.tab === jtab));
  const body = $('jbody');
  body.innerHTML = '';
  if (jtab === 'days') {
    const list = [...G.journal].reverse();
    if (!list.length) body.appendChild(el('p', null, 'Nothing written yet.'));
    for (const j of list) { const d = el('div', 'entry'); d.append(el('small', null, `Day ${j.day}`), el('i', null, j.text)); body.appendChild(d); }
  } else if (jtab === 'orders') {
    const o = orderFor(G.orderIdx);
    body.append(el('h3', null, o.from), el('p', null, `${o.note} ${o.n} ${SPECIES[o.species].plural} logs to the boom. ${G.got} there so far. Pays ${o.pay} coin.`));
    body.append(el('h3', null, 'How the logs travel'), el('p', null, 'Fell, then buck the fallen trunk into logs with the axe. Shoulder them and roll them into the creek: the current carries them to the boom on the lake, where the mill’s tug collects them. Logs that don’t fill an order sell at the yard.'));
    const n = orderFor(G.orderIdx + 1);
    body.append(el('h3', null, 'After that'), el('p', null, `${n.from}: ${n.n} ${SPECIES[n.species].plural}.`));
  } else if (jtab === 'bench') {
    body.appendChild(el('p', null, `You have ${G.coins} coin.`));
    for (const u of UPGRADES) {
      const r = el('div', 'row');
      const t = el('div', 'grow'); t.append(el('b', null, u.name), el('small', null, u.text));
      const b = el('button', 'btn', G.upgrades[u.id] ? 'Done' : `${u.cost} coin`);
      b.disabled = !!G.upgrades[u.id] || G.coins < u.cost;
      b.addEventListener('click', () => {
        if (G.coins < u.cost || G.upgrades[u.id]) return;
        G.coins -= u.cost; G.upgrades[u.id] = true;
        if (u.id === 'filament') tl?.setWide(true);
        audio.play('log_stow', {gain: 0.6});
        addJournal(`Bought: ${u.name.toLowerCase()}.`);
        saveGame(); renderJournal(); updateHud();
      });
      r.append(t, b);
      body.appendChild(r);
    }
  } else if (jtab === 'ledger') {
    const s = G.stats;
    const wrap = el('div');
    for (const [k, v] of [['Trees felled', s.felled], ['Seedlings planted', s.planted], ['Logs to the boom', s.logs], ['Coin earned', s.earned], ['Timberline shots', s.tl]]) {
      const d = el('div', 'stat'); d.append(el('b', null, String(v)), el('span', null, k)); wrap.appendChild(d);
    }
    body.appendChild(wrap);
    const ratio = s.felled ? s.planted / s.felled : 1;
    body.append(el('h3', null, 'The valley'), el('p', null,
      s.felled < 4 ? 'The valley hardly knows you are here yet.' :
      ratio >= 1 ? 'You plant more than you take. The birds are loud in the mornings.' :
      ratio >= 0.5 ? 'You take a little more than you plant. The valley can carry that, for now.' :
      'The stumps outnumber the seedlings. The mornings are getting quieter.'));
  } else if (jtab === 'rings') {
    if (!G.ringsRead.length) body.appendChild(el('p', null, 'Stand at a stump and read its rings. Every old tree in the valley lived through the same weather.'));
    for (const id of [...G.ringsRead].reverse()) {
      const t = forest.trees[id];
      if (!t) continue;
      const r = el('div', 'row');
      const tx = el('div', 'grow'); tx.append(el('b', null, `${SPECIES[t.species].name}, ${t.history?.age ?? '?'} rings`), el('small', null, t.history?.events.map((e) => e.year).join(' · ') ?? ''));
      r.appendChild(tx);
      body.appendChild(r);
    }
  }
}
function openJournal(tab = jtab) { jtab = tab; renderJournal(); openPanel('journal'); }

// ------------------------------------------------------------------ sleep
function sleep() {
  $('fade').classList.add('on');
  G.paused = true;
  setTimeout(() => {
    const quiet = G.stats.felled - G.stats.planted;
    addJournal(`End of day ${G.day}. ${G.stats.felled} trees down this season, ${G.stats.planted} planted.${quiet > 10 ? ' Fewer birds this evening.' : ''}`);
    G.day++;
    G.tod = 0.255;
    rebuildSaplings();
    saveGame();
    G.paused = false;
    $('fade').classList.remove('on');
    subtitle(`Day ${G.day}.`, 4);
  }, 1900);
}

// ------------------------------------------------------------------ save / load
function snapshot() {
  const ground = logs.logs.filter((l) => l.state === 'ground').map((l) => ({sp: l.species, t: l.tree.id, x: +l.pos.x.toFixed(2), z: +l.pos.z.toFixed(2), yaw: +l.yaw.toFixed(3), r: +l.r.toFixed(3)}));
  // Logs still drifting are saved by species and delivered to the boom on load.
  const water = logs.logs.filter((l) => l.state === 'water').map((l) => ({sp: l.species, t: l.tree.id, r: +l.r.toFixed(3)}));
  // Fallen (or still falling) trees not yet bucked are saved as their logs.
  const pending = falls.map((f) => ({id: f.t.id, dx: +f.dir.x.toFixed(3), dz: +f.dir.z.toFixed(3)}));
  return {v: 1, day: G.day, tod: +G.tod.toFixed(4), coins: G.coins, orderIdx: G.orderIdx, got: G.got, water, seeds: G.seeds, upgrades: G.upgrades,
    ringsRead: G.ringsRead, journal: G.journal, felled: G.felled, planted: G.planted, ground, pending, carry: G.carry, stats: G.stats,
    tl: tl ? {x: +tl.state.pos.x.toFixed(2), z: +tl.state.pos.z.toFixed(2), yaw: +tl.state.yaw.toFixed(3)} : G.tl,
    player: {x: +P.pos.x.toFixed(2), z: +P.pos.z.toFixed(2), yaw: +P.yaw.toFixed(3)}, tlFirst: G.tlFirst};
}
function saveGame() {
  if (!G.started) return;
  try { localStorage.setItem(SAVE_KEY, JSON.stringify(snapshot())); } catch { /* private mode: play on without saving */ }
  G.lastSave = performance.now();
}
function readSave() {
  try { const s = JSON.parse(localStorage.getItem(SAVE_KEY) || 'null'); return s && s.v === 1 ? s : null; } catch { return null; }
}
function applySave(s) {
  Object.assign(G, {day: s.day, tod: s.tod, coins: s.coins, orderIdx: s.orderIdx, got: s.got, seeds: s.seeds, upgrades: s.upgrades || {},
    ringsRead: s.ringsRead || [], journal: s.journal || [], planted: s.planted || [], carry: s.carry || [], stats: {...G.stats, ...(s.stats || {})}, tlFirst: s.tlFirst});
  for (const f of s.felled || []) {
    const t = forest.trees[f.id];
    if (!t || t.state !== 'standing') continue;
    t.cutY = f.cutY;
    forest.setInstanceHidden(t, true);
    t.stump = makeStump(t);
    scene.add(t.stump);
    t.stumpR = trunkRadius(SPECIES[t.species], t.H, t.radius, t.cutY);
    t.state = 'bucked';
  }
  G.felled = s.felled || [];
  for (const pd of s.pending || []) {
    const t = forest.trees[pd.id];
    if (!t) continue;
    const f = new FallingTree(forest, t, pd.dx, pd.dz, {emit() {}});
    for (let i = 0; i < 600 && f.state === 'falling'; i++) f.update(1 / 60);
    scene.add(f.pivot);
    logs.buck(f).forEach((l) => { l.settle = 1; });
    f.dispose();
    t.state = 'bucked';
  }
  for (const g of s.ground || []) {
    const tree = forest.trees[g.t] || {id: `g${g.x}`, species: g.sp, seed: 7, radius: 0.4};
    const mesh = logs.makeMesh(tree, g.r * 1.05, g.r * 0.95, 4.2);
    logs.group.add(mesh);
    logs.logs.push({tree, species: g.sp, mesh, r: g.r, len: 4.2, state: 'ground', pos: new THREE.Vector3(g.x, heightAt(g.x, g.z) + g.r, g.z), yaw: g.yaw,
      roll: 0, settle: 1, startY: 0, s: 0, off: 0, bob: 0, spin: 0, slot: -1, value: SPECIES[g.sp].value});
  }
  for (const w of Array.isArray(s.water) ? s.water : []) {
    const tree = forest.trees[w.t] || {id: `w${w.t}`, species: w.sp, seed: 7, radius: 0.4};
    const mesh = logs.makeMesh(tree, w.r * 1.05, w.r * 0.95, 4.2);
    logs.group.add(mesh);
    const log = {tree, species: w.sp, mesh, r: w.r, len: 4.2, state: 'water', pos: new THREE.Vector3(BOOM.x, WATER_Y, BOOM.z), yaw: 0,
      roll: 0, settle: 1, startY: 0, s: 0, off: 0, bob: 0, spin: 0, slot: -1, value: SPECIES[w.sp].value};
    logs.logs.push(log);
    logs.toRaft(log);
  }
  P.carrying = G.carry.length;
  if (s.player) { P.pos.set(s.player.x, 0, s.player.z); P.yaw = s.player.yaw; }
  G.tl = s.tl;
  rebuildSaplings();
}

// ------------------------------------------------------------------ boot
const startPos = new THREE.Vector3().copy(home.spots.porch);
P.pos.copy(startPos);
P.yaw = CABIN_YAW + Math.PI + 0.25;
P.groundY = heightAt(P.pos.x, P.pos.z);
let saved = readSave();
const hot = window.claude?.hot;
hot?.snapshot?.(() => (G.started ? snapshot() : null));

function loadProgress(frac) { $('loadbar').firstElementChild.style.width = `${Math.round(frac * 100)}%`; }
loadProgress(0.35);

createTimberline(scene, {forest, events, onProgress: () => {}}).then((t) => {
  tl = t;
  const pos = G.tl || bestTimberlineSpot();
  tl.place(pos.x, pos.z, pos.yaw);
  tlCollider.c.copy(tl.state.pos);
  if (G.upgrades.filament) tl.setWide(true);
  ready();
}).catch((e) => { console.error(e); ready(); });

// First placement: at the edge of the cabin clearing, facing the best lane of fir.
function bestTimberlineSpot() {
  let best = {x: CABIN.x + 10, z: CABIN.z - 8, yaw: 0}, bc = -1;
  for (let k = 0; k < 24; k++) {
    const a = (k / 24) * Math.PI * 2, r = 15 + (k % 3) * 3;
    const x = CABIN.x + Math.cos(a) * r, z = CABIN.z + Math.sin(a) * r;
    if (heightAt(x, z) < 1 || creek.nearest(x, z).d < 6) continue;
    forest.near(x, z, 45, nearList);
    if (nearList.some((t) => Math.hypot(t.x - x, t.z - z) < 3)) continue;
    for (let j = 0; j < 48; j++) {
      const yaw = (j / 48) * Math.PI * 2, fx = -Math.sin(yaw), fz = -Math.cos(yaw);
      let c = 0;
      for (const t of nearList) {
        const dx = t.x - x, dz = t.z - z, along = dx * fx + dz * fz, lat = Math.abs(dx * -fz + dz * fx);
        if (along > 5 && along < 40 && lat < 0.75) c += t.species === 'fir' ? 1.2 : 1;
      }
      if (c > bc) { bc = c; best = {x, z, yaw}; }
    }
  }
  return best;
}

function ready() {
  loadProgress(1);
  setTimeout(() => { $('loadbar').style.opacity = 0; }, 400);
  const b = $('begin');
  b.disabled = false;
  b.textContent = saved ? `Continue · day ${saved.day}` : 'Begin the season';
  if (saved) $('fresh').hidden = false;
  if (MOBILE) $('help').textContent = 'Left thumb walks, right thumb looks. The big button swings the axe; the smaller one picks up, reads stumps and mans the Timberline. Turn your phone sideways.';
}

function begin(fresh) {
  audio.start();
  $('fade').classList.add('on');
  $('title').classList.add('gone');
  setTimeout(() => { reallyBegin(fresh); $('fade').classList.remove('on'); }, 1300);
}
function reallyBegin(fresh) {
  if (fresh) { try { localStorage.removeItem(SAVE_KEY); } catch {} saved = null; }
  if (saved) applySave(saved);
  if (tl && G.tl) { tl.place(G.tl.x, G.tl.z, G.tl.yaw); tlCollider.c.copy(tl.state.pos); if (G.upgrades.filament) tl.setWide(true); }
  if (!saved) G.tod = 0.27;
  G.started = true;
  G.paused = false;
  $('hud').classList.remove('hidden');
  $('touchUI').classList.remove('hidden');
  if (MOBILE) document.body.classList.add('touch');
  if (!saved) {
    addJournal('The lease on the valley is mine now, and the old Timberline with it. Lowwater wants fir for the bridge. I mean to take only what the valley can spare.');
    setTimeout(() => subtitle('Lowwater wants fir for the bridge. The fir stand is north of the cabin, along the creek.', 7), 1500);
    setTimeout(() => subtitle(MOBILE ? 'Walk up to a trunk and tap Chop. Keep cutting the same notch until it goes.' : 'Walk up to a trunk and click to chop. Keep cutting the same notch until it goes.', 7), 10000);
  } else subtitle(`Day ${G.day}. ${orderFor(G.orderIdx).from} is waiting on ${orderFor(G.orderIdx).n - G.got} more ${SPECIES[orderFor(G.orderIdx).species].plural}.`, 6);
  updateHud();
}
$('begin').addEventListener('click', () => {
  // Pointer lock and fullscreen must be asked for inside the click itself.
  if (!MOBILE) canvas.requestPointerLock?.()?.catch?.(() => {});
  else document.documentElement.requestFullscreen?.()?.catch?.(() => {});
  begin(false);
});
$('fresh').addEventListener('click', () => begin(true));
addEventListener('visibilitychange', () => { if (document.hidden) saveGame(); });
addEventListener('pagehide', saveGame);

// ------------------------------------------------------------------ loop
const clock = new THREE.Clock();
const DEBUG = {timeScale: 1, cam: null};
let frameAvg = 16, adaptT = 0, lodT = 0, hudT = 0;
const fogDensity = (t) => 0.0026 + 0.0042 * (1 - smoothstep(0.24, 0.36, t)) + 0.0028 * smoothstep(0.7, 0.8, t) * (1 - smoothstep(0.86, 0.95, t));
const camPos = new THREE.Vector3();
const titleCam = {t: 0};
let TITLE_YAW = 0.93;

function frame() {
  const dt = Math.min(0.05, clock.getDelta()) * DEBUG.timeScale;
  const time = clock.elapsedTime;
  uniforms.uTime.value = time;
  uniforms.uGust.value = Math.max(0, uniforms.uGust.value - dt * 0.4) * 0.999 + (Math.sin(time * 0.13) * 0.5 + 0.5) * 0.002;

  // Time of day: daylight passes at a walk, night hurries a little.
  if (G.started && !G.paused) {
    const night = G.tod < 0.22 || G.tod > 0.82;
    G.tod += dt / DAY_SECONDS * (night ? 2.2 : 1);
    if (G.tod >= 1) { G.tod -= 1; G.day++; rebuildSaplings(); }
  }
  skyState(G.tod, skyS);
  applySky();

  input.poll();
  const inp = input.consume();
  if (inp.escape && input.state.menuOpen) closePanels();
  if (G.started && !G.paused && !input.state.menuOpen) {
    if (inp.journal) openJournal();
    if (inp.tool) {
      P.tool = inp.tool === 'toggle' ? (P.tool === 'axe' ? 'seed' : 'axe') : inp.tool;
      updateHud();
    }
    const mounted = G.mode === 'mounted';
    player.update(dt, inp, input, {mounted});
    if (mounted && tl) {
      // Aim the machine with your gaze; the camera rides the operator seat.
      const base = tl.state.yaw;
      let yaw = P.yaw - base; yaw = Math.atan2(Math.sin(yaw), Math.cos(yaw));
      const lim = 1.35;
      if (Math.abs(yaw) > lim) { yaw = Math.sign(yaw) * lim; P.yaw = base + yaw; }
      P.pitch = clamp(P.pitch, -0.2, 0.42);
      tl.tb.setAim(yaw, clamp(P.pitch, -0.139, 0.436));
      tl.operatorEye(camPos);
      camPos.y += 0.42;
      camPos.x += Math.sin(P.yaw) * 0.35; camPos.z += Math.cos(P.yaw) * 0.35;
      if (camera.position.distanceTo(camPos) > 3) camera.position.copy(camPos);
      else camera.position.lerp(camPos, 1 - Math.exp(-dt * 20));
      camera.rotation.set(P.pitch, P.yaw, 0, 'YXZ');
      if (P.shake > 0.01) { camera.rotation.x += (Math.random() - 0.5) * P.shake * 0.01; P.shake *= Math.exp(-dt * 6); }
    }
    if (G.mode === 'towing' && tl) tl.tow(P.pos, P.yaw, dt);
    if (tl && G.mode !== 'towing') tlCollider.c.copy(tl.state.pos);

    context = computeContext();
    if (inp.primaryPressed || (input.state.primary && P.tool === 'axe' && G.mode === 'walk' && !P.carrying)) {
      if (G.mode === 'mounted') { if (inp.primaryPressed) context.useFn?.(); }
      else if (!P.carrying) {
        if (P.tool === 'axe') player.swing();
        else if (inp.primaryPressed) plant();
      }
    }
    if (inp.interact && context.actFn) context.actFn();
    if (inp.alt && context.altFn) context.altFn();
    renderPrompt(context);
  } else if (!G.started) {
    // Title: a slow drift along the shore, looking back at the cabin under the range.
    titleCam.t += dt;
    player.view.visible = false;
    const u = titleCam.t * 0.012;
    camera.position.set(BOOM.x - 6 + Math.sin(u) * 3, 2.6, BOOM.z + 6 + Math.cos(u) * 1.5);
    camera.rotation.set(0.06, TITLE_YAW + Math.sin(titleCam.t * 0.04) * 0.06, 0, 'YXZ');
  }

  if (DEBUG.cam) { camera.position.fromArray(DEBUG.cam[0]); camera.lookAt(tmpV.fromArray(DEBUG.cam[1])); }
  // Simulation and presentation, every frame.
  for (let i = falls.length - 1; i >= 0; i--) falls[i].update(dt);
  logs.update(dt, time);
  home.update(dt, time, skyS);
  fx.update(dt, camera.position, skyS);
  if (tl) tl.update(dt, camera, innerHeight * renderer.getPixelRatio(), time);
  if (subTimer > 0) { subTimer -= dt; if (subTimer <= 0) $('sub').classList.remove('on'); }
  hudT -= dt;
  if (hudT < 0 && G.started) { hudT = 1; updateHud(); }
  lodT -= dt;
  if (lodT < 0) { lodT = 0.5; forest.updateLod(camera.position); }

  // Lantern.
  player.handLight.intensity = G.upgrades.lantern ? smoothstep(0.25, 0.8, skyS.night) * 1.8 : 0;
  player.handLight.distance = G.upgrades.lantern ? 16 : 2;

  // Audio bed.
  const cn = creek.nearest(camera.position.x, camera.position.z);
  audio.update(dt, {night: skyS.night, creekDist: cn.d, wind: 0.35 + uniforms.uGust.value * 0.4 + (camera.position.y > 40 ? 0.4 : 0)});
  audio.setQuietness(clamp((G.stats.felled - G.stats.planted - 10) / 30));

  // Autosave every 45 s of play.
  if (G.started && performance.now() - G.lastSave > 45000) saveGame();

  renderer.render(scene, camera);

  // Adaptive resolution keeps phones smooth.
  frameAvg = frameAvg * 0.95 + dt * 1000 * 0.05;
  adaptT += dt;
  if (adaptT > 2) {
    adaptT = 0;
    const max = Math.min(devicePixelRatio || 1, MOBILE ? 1.5 : 1.75);
    if (frameAvg > 24 && pixelRatio > 0.6) { pixelRatio = Math.max(0.6, pixelRatio - 0.15); renderer.setPixelRatio(pixelRatio); resize(); }
    else if (frameAvg < 13 && pixelRatio < max) { pixelRatio = Math.min(max, pixelRatio + 0.1); renderer.setPixelRatio(pixelRatio); resize(); }
    fx.setPixelScale(innerHeight * pixelRatio / (2 * Math.tan(THREE.MathUtils.degToRad(camera.fov) / 2)));
  }
  requestAnimationFrame(frame);
}

function applySky() {
  const s = skyS;
  sky.material.uniforms.uZenith.value.copy(s.zen);
  sky.material.uniforms.uHorizon.value.copy(s.hor);
  sky.material.uniforms.uGround.value.copy(s.fog).multiplyScalar(0.7);
  sky.material.uniforms.uSunDir.value.copy(s.sunDir);
  sky.material.uniforms.uSunCol.value.copy(s.sun);
  sky.material.uniforms.uNight.value = s.night;
  sky.mesh.position.copy(camera.position);
  scene.fog.color.copy(s.fog);
  scene.fog.density = fogDensity(G.tod);
  hemi.color.copy(s.hemiS);
  hemi.groundColor.copy(s.hemiG);
  hemi.intensity = s.hemiI * 1.25;
  // Sun by day, a cool moon by night: one shadowing light either way.
  const moon = s.night > 0.5;
  const dir = moon ? s.moonDir : s.sunDir;
  sun.color.copy(moon ? tmpColor.set('#8fa6d8') : s.sun);
  sun.intensity = moon ? 0.35 * s.night : s.sunI;
  const fp = G.mode === 'mounted' || !G.started ? camera.position : P.pos;
  const snap = 2;
  sun.target.position.set(Math.round(fp.x / snap) * snap, fp.y, Math.round(fp.z / snap) * snap);
  sun.position.copy(sun.target.position).addScaledVector(dir, 200);
  for (const L of far.layers) {
    L.mesh.material.color.copy(s.far).lerp(s.hor, L.tint * 0.75);
    L.mesh.position.set(camera.position.x, 0, camera.position.z);
  }
  water.material.uniforms.uSky.value.copy(s.zen);
  water.material.uniforms.uHorizon.value.copy(s.hor);
  water.material.uniforms.uSunDir.value.copy(s.sunDir);
  water.material.uniforms.uSunCol.value.copy(s.sun);
  water.material.uniforms.uNight.value = s.night;
  water.material.uniforms.uDeep.value.set('#1d3a40').lerp(s.fog, 0.25).multiplyScalar(0.55 + 0.45 * (1 - s.night));
  renderer.toneMappingExposure = 1.18 + 0.3 * s.night;
}
const tmpColor = new THREE.Color();

function renderPrompt(c) {
  const pr = $('prompt');
  pr.innerHTML = '';
  let any = false;
  if (c.act) {
    const s = document.createElement('span');
    const k = document.createElement('kbd'); k.textContent = 'E';
    s.append(k, document.createTextNode(c.act));
    pr.appendChild(s); any = true;
  }
  if (c.alt) {
    const s = document.createElement('span'); s.className = 'alt';
    const k = document.createElement('kbd'); k.textContent = 'T';
    s.append(k, document.createTextNode(c.alt));
    pr.appendChild(s); any = true;
  }
  if (!any && c.detail) { pr.textContent = c.detail; any = true; }
  pr.classList.toggle('on', any);
  $('reticle').classList.toggle('on', !!c.target);
  const bu = $('btnUse'), ba = $('btnAct'), bt = $('btnAlt');
  bu.textContent = c.use || '·'; bu.classList.toggle('off', !c.use);
  ba.textContent = c.act || '·'; ba.classList.toggle('off', !c.actFn);
  bt.textContent = c.alt || '·'; bt.classList.toggle('off', !c.altFn);
}

// Debug hooks for automated captures.
window.__hw = {DEBUG, snapshot, saveGame, heightAt, setTitleYaw(v) { TITLE_YAW = v; }, G, P, scene, camera, forest, logs, falls, get tl() { return tl; }, fell, buck, begin, skyS, renderer, readRings, openJournal, events, chop, targetTree, mount, dismount};

requestAnimationFrame(frame);
