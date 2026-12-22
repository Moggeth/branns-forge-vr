// The forest: three species built from code, planted across the valley in
// instanced chunks, and the whole life of a felled tree: notch, creak, fall,
// stump, and the logs it gives.
import * as THREE from 'three';
import {rng, hash2, fbm, noise2, smoothstep, clamp, lerp} from './noise.js';
import {heightAt, normalAt, creek, CABIN, BOOM, VALLEY_CENTRE, PLAY_HALF, WATER_Y} from './world.js';
import {ringTexture, treeHistory} from './rings.js';

export const SPECIES = {
  fir: {name: 'Douglas fir', plural: 'fir', h: [22, 34], r: [0.36, 0.62], bark: '#4c3427', foliage: ['#1f3a30', '#2e4c36', '#4f6a3a'],
    crownStart: [0.32, 0.45], crownR: [3.2, 4.6], hitsPerM: 11, value: 1.0},
  cedar: {name: 'Red cedar', plural: 'cedar', h: [18, 27], r: [0.5, 0.8], bark: '#7a4430', foliage: ['#2d4a2c', '#46642e', '#7a8a3a'],
    crownStart: [0.22, 0.32], crownR: [3.8, 5.4], hitsPerM: 9, value: 1.25},
  birch: {name: 'Paper birch', plural: 'birch', h: [12, 17], r: [0.15, 0.26], bark: '#e9e3d6', foliage: ['#b8892c', '#d6a93a', '#e8c65a'],
    crownStart: [0.45, 0.55], crownR: [2.4, 3.2], hitsPerM: 14, value: 0.7},
};
export const SPECIES_KEYS = ['fir', 'cedar', 'birch'];
const VARIANTS = 2;

// ------------------------------------------------------------------ geometry

class Soup {
  constructor() { this.p = []; this.c = []; this.s = []; }
  tri(a, b, c, ca, cb, cc, sa, sb, sc) {
    this.p.push(...a, ...b, ...c);
    this.c.push(ca.r, ca.g, ca.b, cb.r, cb.g, cb.b, cc.r, cc.g, cc.b);
    this.s.push(sa, sb, sc);
  }
  quad(a, b, c, d, ca, cb, cc, cd, sa, sb, sc, sd) { this.tri(a, b, c, ca, cb, cc, sa, sb, sc); this.tri(c, b, d, cc, cb, cd, sc, sb, sd); }
  geometry() {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(this.p, 3));
    g.setAttribute('color', new THREE.Float32BufferAttribute(this.c, 3));
    g.setAttribute('sway', new THREE.Float32BufferAttribute(this.s, 1));
    g.computeVertexNormals();
    g.computeBoundingSphere();
    return g;
  }
}

const tmpC = () => new THREE.Color();

export function trunkRadius(spec, H, r0, y) {
  const flare = spec === SPECIES.cedar ? 0.55 : spec === SPECIES.fir ? 0.3 : 0.12;
  return r0 * (1 + flare * Math.exp(-y / 0.7)) * Math.pow(Math.max(0.02, 1 - y / H), 0.85);
}

function buildTrunk(soup, spec, H, r0, rand, crownBase, lo, topFrac = 0.97) {
  const seg = lo ? 5 : 7;
  const ys = lo ? [0, 1.2] : [0, 0.35, 1.0, 1.8];
  for (let y = 3; y < H * topFrac; y += lo ? 7 : 3.6) ys.push(y);
  ys.push(H * topFrac);
  const bark = new THREE.Color(spec.bark);
  const ring = (y) => {
    const r = trunkRadius(spec, H, r0, y);
    const out = [];
    for (let i = 0; i < seg; i++) {
      const a = (i / seg) * Math.PI * 2;
      const rr = r * (1 + 0.06 * Math.sin(a * 3 + y * 0.7 + rand() * 0.2));
      out.push([Math.cos(a) * rr, y, Math.sin(a) * rr]);
    }
    return out;
  };
  const colAt = (y, i) => {
    const c = bark.clone();
    const k = 0.78 + 0.32 * Math.abs(Math.sin(i * 2.3 + y * 1.7));
    c.multiplyScalar(k);
    if (spec === SPECIES.birch) {
      // Dark lenticels and knots on white bark.
      const mark = Math.sin(y * 9.3 + i * 1.3) > 0.82 || (Math.sin(y * 2.1 + i) > 0.93);
      if (mark) c.set('#2b2522');
    } else if (y < 2.2) {
      c.lerp(new THREE.Color('#4f5a2c'), (1 - y / 2.2) * 0.35 * (i % 3 === 0 ? 1 : 0.4));  // moss at the foot
    }
    return c;
  };
  const sw = (y) => y < crownBase ? 0 : Math.pow((y - crownBase) / (H - crownBase), 2) * 0.55;
  let prev = ring(ys[0]);
  for (let k = 1; k < ys.length; k++) {
    const cur = ring(ys[k]);
    for (let i = 0; i < seg; i++) {
      const j = (i + 1) % seg;
      soup.quad(prev[i], prev[j], cur[i], cur[j], colAt(ys[k - 1], i), colAt(ys[k - 1], j), colAt(ys[k], i), colAt(ys[k], j),
        sw(ys[k - 1]), sw(ys[k - 1]), sw(ys[k]), sw(ys[k]));
    }
    prev = cur;
  }
  const top = [0, H * topFrac + 0.4, 0];
  for (let i = 0; i < seg; i++) {
    const j = (i + 1) % seg;
    soup.tri(prev[i], prev[j], top, colAt(H, i), colAt(H, j), colAt(H, i), sw(H), sw(H), sw(H));
  }
}

function buildConiferCrown(soup, spec, H, rand, crownBase, R, lo, droopy) {
  const n = lo ? 6 : Math.round(clamp((H - crownBase) / 1.7, 8, 12));
  const m = lo ? 6 : 8;
  const [deep, mid, tip] = spec.foliage.map((h) => new THREE.Color(h));
  const warm = new THREE.Color('#9a8a4a');
  for (let k = 0; k < n; k++) {
    const u = k / n;
    const y = crownBase + (H - crownBase) * u;
    const tierH = (H - crownBase) / n * (lo ? 2.1 : 1.9);
    const Rk = (R * Math.pow(1 - u, droopy ? 0.75 : 0.9) * (0.82 + 0.3 * rand()) + 0.35) * (k === 0 ? 0.8 : 1);
    const droop = (droopy ? 0.9 : 0.55) * Rk * 0.55;
    const rot = rand() * Math.PI * 2;
    const topR = Rk * 0.16;
    const top = [], bot = [], inner = [];
    for (let i = 0; i < m; i++) {
      const a = rot + (i / m) * Math.PI * 2;
      const jag = i % 2 === 0 ? 1 : 0.72 + 0.1 * rand();
      const rr = Rk * jag * (0.9 + 0.2 * rand());
      const dy = i % 2 === 0 ? -droop : -droop * 0.55;
      top.push([Math.cos(a) * topR, y + tierH, Math.sin(a) * topR]);
      bot.push([Math.cos(a) * rr, y + dy + (rand() - 0.5) * 0.3, Math.sin(a) * rr]);
      inner.push([Math.cos(a) * rr * 0.45, y - droop * 0.15 + 0.25, Math.sin(a) * rr * 0.45]);
    }
    const lift = smoothstep(0, 1, u);
    const cTop = mid.clone().lerp(tip, 0.35 + 0.4 * lift);
    const sw = (yy) => Math.pow(clamp((yy - crownBase) / (H - crownBase)), 1.6) * 0.9 + 0.08;
    for (let i = 0; i < m; i++) {
      const j = (i + 1) % m;
      const cb = (i % 2 === 0 ? tip : deep).clone().lerp(mid, i % 2 === 0 ? 0.35 : 0.45);
      const cbj = (j % 2 === 0 ? tip : deep).clone().lerp(mid, j % 2 === 0 ? 0.35 : 0.45);
      if (i % 3 === 0) cb.lerp(warm, 0.12);
      const bi = bot[i], bj = bot[j];
      soup.quad(top[i], top[j], bi, bj, cTop, cTop, cb, cbj, sw(top[i][1]), sw(top[j][1]), sw(bi[1]) + 0.25, sw(bj[1]) + 0.25);
      // Underside: dark, so the tiers read as layered skirts.
      const dk = deep.clone().multiplyScalar(0.45);
      soup.quad(bj, bi, inner[j], inner[i], dk, dk, dk, dk, sw(bj[1]) + 0.25, sw(bi[1]) + 0.25, sw(inner[j][1]), sw(inner[i][1]));
    }
  }
  // Leader at the top.
  const y0 = H - 0.4, ap = [0, H + 1.4, 0];
  const r = 0.35;
  for (let i = 0; i < 5; i++) {
    const a0 = (i / 5) * Math.PI * 2, a1 = ((i + 1) / 5) * Math.PI * 2;
    soup.tri([Math.cos(a0) * r, y0, Math.sin(a0) * r], [Math.cos(a1) * r, y0, Math.sin(a1) * r], ap, mid, mid, tip, 0.95, 0.95, 1.0);
  }
}

function blob(soup, centre, radius, detail, cTop, cBot, rand, swayK, flat = 0.8) {
  const g = new THREE.IcosahedronGeometry(radius, detail);
  const p = g.attributes.position;
  const seed = rand() * 100;
  const v = [];
  for (let i = 0; i < p.count; i++) {
    let x = p.getX(i), y = p.getY(i) * flat, z = p.getZ(i);
    const l = Math.hypot(x, y, z) || 1;
    const k = 1 + 0.38 * noise2(x * 2.1 + seed, z * 2.1 + y * 1.7, 11);
    v.push([centre[0] + x * k, centre[1] + y * k, centre[2] + z * k, y / (radius * flat)]);
  }
  for (let i = 0; i < v.length; i += 3) {
    const cs = [v[i], v[i + 1], v[i + 2]].map((q) => cBot.clone().lerp(cTop, clamp(0.5 + q[3] * 0.6)));
    soup.tri(v[i].slice(0, 3), v[i + 1].slice(0, 3), v[i + 2].slice(0, 3), cs[0], cs[1], cs[2], swayK, swayK, swayK);
  }
}

function buildBirchCrown(soup, spec, H, rand, crownBase, R, lo) {
  const [deep, mid, tip] = spec.foliage.map((h) => new THREE.Color(h));
  const green = new THREE.Color('#7f8a36');
  // A few limbs so the white bark reaches into the crown.
  if (!lo) {
    const bark = new THREE.Color(spec.bark);
    for (let i = 0; i < 4; i++) {
      const a = rand() * Math.PI * 2, y0 = crownBase + (H - crownBase) * (0.1 + 0.4 * rand());
      const ex = Math.cos(a) * R * 0.7, ez = Math.sin(a) * R * 0.7, ey = y0 + 2.2;
      const w = 0.06;
      soup.quad([-w, y0, 0], [w, y0, 0], [ex - w * 0.4, ey, ez], [ex + w * 0.4, ey, ez], bark, bark, bark, bark, 0.1, 0.1, 0.5, 0.5);
      soup.quad([0, y0, -w], [0, y0, w], [ex, ey, ez - w * 0.4], [ex, ey, ez + w * 0.4], bark, bark, bark, bark, 0.1, 0.1, 0.5, 0.5);
    }
  }
  // Leafy clusters filling an upright oval crown.
  const count = lo ? 4 : 14;
  for (let i = 0; i < count; i++) {
    const a = rand() * Math.PI * 2;
    const v = rand();
    const yy = crownBase + 0.8 + (H - crownBase - 0.8) * (0.15 + 0.8 * v);
    const width = R * Math.sin(Math.PI * (0.2 + 0.75 * v)) * (i < 3 ? 0.25 : 0.55 + 0.45 * rand());
    const rad = (i < 3 ? R * 0.62 : R * (0.32 + 0.22 * rand())) * (lo ? 1.5 : 1);
    const top = tip.clone().lerp(mid, rand() * 0.6);
    if (rand() < 0.22) top.lerp(green, 0.55);
    if (rand() < 0.15) top.lerp(new THREE.Color('#d0702c'), 0.45);
    const bot = deep.clone().multiplyScalar(0.5);
    blob(soup, [Math.cos(a) * width, yy, Math.sin(a) * width], rad, lo ? 0 : (i < 3 ? 1 : 0), top, bot, rand,
      0.35 + 0.45 * ((yy - crownBase) / (H - crownBase)), 0.9);
  }
}

// Canonical geometry for one variant at its canonical height.
function buildVariant(key, variant, lo) {
  const spec = SPECIES[key];
  const rand = rng(1000 + SPECIES_KEYS.indexOf(key) * 100 + variant * 7 + (lo ? 0 : 0));
  const H = (spec.h[0] + spec.h[1]) / 2;
  const r0 = (spec.r[0] + spec.r[1]) / 2;
  const crownBase = H * lerp(spec.crownStart[0], spec.crownStart[1], rand());
  const R = lerp(spec.crownR[0], spec.crownR[1], rand());
  const soup = new Soup();
  if (key === 'birch') {
    buildTrunk(soup, spec, H, r0, rand, crownBase, lo, 0.8);
    buildBirchCrown(soup, spec, H, rand, crownBase, R, lo);
  } else {
    buildTrunk(soup, spec, H, r0, rand, crownBase, lo);
    buildConiferCrown(soup, spec, H, rand, crownBase, R, lo, key === 'cedar');
  }
  const g = soup.geometry();
  g.userData = {H, r0, crownBase, R};
  return g;
}

// ------------------------------------------------------------------ materials

export function makeTreeMaterial(uniforms, {wind = true} = {}) {
  const mat = new THREE.MeshStandardMaterial({vertexColors: true, flatShading: true, roughness: 0.88, metalness: 0});
  const uWind = {value: wind ? 1 : 0};
  mat.userData.uWind = uWind;
  mat.onBeforeCompile = (sh) => {
    sh.uniforms.uTime = uniforms.uTime;
    sh.uniforms.uWind = uWind;
    sh.uniforms.uGust = uniforms.uGust;
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nattribute float sway;\nuniform float uTime;\nuniform float uWind;\nuniform float uGust;')
      .replace('#include <begin_vertex>', `#include <begin_vertex>
{
  vec3 origin = vec3(0.0);
  #ifdef USE_INSTANCING
    origin = (instanceMatrix * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
  #endif
  float ph = origin.x * 0.11 + origin.z * 0.13;
  float s = sway * uWind * (0.7 + uGust);
  transformed.x += s * (sin(uTime * 0.9 + ph) * 0.55 + sin(uTime * 2.3 + ph * 1.7 + position.y * 0.6) * 0.12);
  transformed.z += s * (cos(uTime * 0.7 + ph * 1.3) * 0.35 + sin(uTime * 3.1 + position.x) * 0.06);
}`);
  };
  mat.customProgramCacheKey = () => 'heartwood-tree';
  return mat;
}

// ------------------------------------------------------------------ forest

const CHUNK = 100;
export let TREE_LOD_DIST = 95;

export function createForest(scene, uniforms, {mobile = false} = {}) {
  if (mobile) TREE_LOD_DIST = 75;
  const geos = {};
  for (const k of SPECIES_KEYS) for (let v = 0; v < VARIANTS; v++) {
    geos[`${k}${v}`] = {hi: buildVariant(k, v, false), lo: buildVariant(k, v, true)};
  }
  const material = makeTreeMaterial(uniforms);
  const stillMaterial = makeTreeMaterial(uniforms, {wind: false});

  // ---------------- placement
  const trees = [];
  const cell = mobile ? 8.6 : 7.4;
  const R = rng(4242);
  for (let gz = -PLAY_HALF + 4; gz < PLAY_HALF - 4; gz += cell) {
    for (let gx = -PLAY_HALF + 4; gx < PLAY_HALF - 4; gx += cell) {
      const x = gx + (R() - 0.5) * cell * 0.9, z = gz + (R() - 0.5) * cell * 0.9;
      const rv = Math.hypot(x - VALLEY_CENTRE.x, z - VALLEY_CENTRE.y);
      if (rv > 232) continue;
      const y = heightAt(x, z);
      if (y < 0.9 || y > 95) continue;
      const n = normalAt(x, z);
      if (n.y < 0.8) continue;
      const c = creek.nearest(x, z);
      if (c.d < c.width * 0.5 + 2.2) continue;
      if (Math.hypot(x - CABIN.x, z - CABIN.z) < 17) continue;
      if (Math.hypot(x - BOOM.x, z - BOOM.z) < 15) continue;
      const dens = fbm(x / 70, z / 70, 3, 51) + 0.25 * fbm(x / 18, z / 18, 2, 52);
      const edge = 1 - smoothstep(18, 26, Math.hypot(x - CABIN.x, z - CABIN.z));
      if (dens - edge * 0.4 < -0.12 + (rv > 200 ? 0.2 : 0)) continue;
      const wet = 1 - smoothstep(4, 26, c.d);
      const birchy = fbm(x / 45 + 30, z / 45, 2, 53);
      let species = 'fir';
      if (birchy > 0.18 || (dens < 0.0 && birchy > 0.02)) species = 'birch';
      else if (wet > 0.2 && hash2(Math.round(x), Math.round(z), 3) < 0.85) species = 'cedar';
      else if (hash2(Math.round(x), Math.round(z), 4) < 0.18) species = 'cedar';
      const spec = SPECIES[species];
      const seed = Math.floor(R() * 1e9);
      const tr = rng(seed);
      const variant = Math.floor(tr() * VARIANTS);
      const g = geos[`${species}${variant}`].hi.userData;
      const H = lerp(spec.h[0], spec.h[1], tr());
      const s = H / g.H;
      const xz = s * (0.9 + 0.2 * tr());
      const radius = g.r0 * xz;
      trees.push({id: trees.length, x, y: y - 0.05, z, species, variant, H, s, xz, radius, rotY: tr() * Math.PI * 2, seed,
        state: 'standing', hits: 0, notch: null, cutY: 0.9, crownBase: g.crownBase * s, crownR: g.R * xz});
    }
  }

  // ---------------- spatial hash
  const HC = 10, hgrid = new Map();
  const hkey = (x, z) => (Math.floor(x / HC) + 512) * 4096 + Math.floor(z / HC) + 512;
  for (const t of trees) { const k = hkey(t.x, t.z); if (!hgrid.has(k)) hgrid.set(k, []); hgrid.get(k).push(t); }
  function near(x, z, r, out = []) {
    out.length = 0;
    const c = Math.ceil(r / HC);
    const cx = Math.floor(x / HC), cz = Math.floor(z / HC);
    for (let i = -c; i <= c; i++) for (let j = -c; j <= c; j++) {
      const l = hgrid.get((cx + i + 512) * 4096 + cz + j + 512);
      if (l) for (const t of l) if ((t.x - x) ** 2 + (t.z - z) ** 2 <= r * r) out.push(t);
    }
    return out;
  }

  // ---------------- instanced chunks
  const group = new THREE.Group();
  group.name = 'Forest';
  scene.add(group);
  const chunks = new Map();
  for (const t of trees) {
    const ck = `${Math.floor(t.x / CHUNK)},${Math.floor(t.z / CHUNK)}`;
    if (!chunks.has(ck)) chunks.set(ck, {key: ck, cx: (Math.floor(t.x / CHUNK) + 0.5) * CHUNK, cz: (Math.floor(t.z / CHUNK) + 0.5) * CHUNK, lists: {}, meshes: []});
    const ch = chunks.get(ck);
    const vk = `${t.species}${t.variant}`;
    (ch.lists[vk] ||= []).push(t);
    t.chunk = ch;
  }
  const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), sc = new THREE.Vector3(), ps = new THREE.Vector3();
  const zero = new THREE.Matrix4().makeScale(0, 0, 0);
  const up = new THREE.Vector3(0, 1, 0);
  function treeMatrix(t, out = m4) {
    q.setFromAxisAngle(up, t.rotY);
    sc.set(t.xz, t.s, t.xz);
    ps.set(t.x, t.y, t.z);
    return out.compose(ps, q, sc);
  }
  for (const ch of chunks.values()) {
    for (const [vk, list] of Object.entries(ch.lists)) {
      const pair = {};
      for (const lod of ['hi', 'lo']) {
        const im = new THREE.InstancedMesh(geos[vk][lod], material, list.length);
        im.castShadow = lod === 'hi';
        im.receiveShadow = lod === 'hi';
        list.forEach((t, i) => { im.setMatrixAt(i, treeMatrix(t)); if (lod === 'hi') t.idx = i; });
        im.computeBoundingSphere();
        im.visible = lod === 'hi';
        group.add(im);
        pair[lod] = im;
      }
      for (const t of list) t.meshes = pair;
      ch.meshes.push(pair);
    }
  }

  function setInstanceHidden(t, hidden) {
    for (const lod of ['hi', 'lo']) {
      const im = t.meshes[lod];
      im.setMatrixAt(t.idx, hidden ? zero : treeMatrix(t));
      im.instanceMatrix.needsUpdate = true;
    }
  }

  function updateLod(camPos) {
    for (const ch of chunks.values()) {
      const d = Math.hypot(ch.cx - camPos.x, ch.cz - camPos.z);
      const hi = d < TREE_LOD_DIST;
      for (const pair of ch.meshes) { pair.hi.visible = hi; pair.lo.visible = !hi; }
    }
  }

  return {trees, near, group, geos, material, stillMaterial, setInstanceHidden, treeMatrix, updateLod, chunks};
}

// ------------------------------------------------------------------ notch decal

let notchTex = null;
function getNotchTexture() {
  if (notchTex) return notchTex;
  const cv = document.createElement('canvas');
  cv.width = 128; cv.height = 128;
  const g = cv.getContext('2d');
  g.clearRect(0, 0, 128, 128);
  // A felling notch: pale upper face, darker lower face, deep shadow line.
  g.fillStyle = '#e8cfa4';
  g.beginPath(); g.moveTo(4, 24); g.lineTo(124, 24); g.lineTo(64, 70); g.closePath(); g.fill();
  g.fillStyle = '#b48a5e';
  g.beginPath(); g.moveTo(4, 104); g.lineTo(124, 104); g.lineTo(64, 70); g.closePath(); g.fill();
  g.strokeStyle = '#3a2416'; g.lineWidth = 4;
  g.beginPath(); g.moveTo(10, 70); g.lineTo(118, 70); g.stroke();
  g.strokeStyle = 'rgba(60,36,20,0.6)'; g.lineWidth = 2;
  for (let i = 0; i < 9; i++) { g.beginPath(); g.moveTo(14 + i * 12, 30); g.lineTo(40 + i * 6, 64); g.stroke(); }
  notchTex = new THREE.CanvasTexture(cv);
  notchTex.colorSpace = THREE.SRGBColorSpace;
  return notchTex;
}

export function makeNotch(t, dirX, dirZ) {
  // Curved patch on the trunk surface facing (dirX, dirZ).
  const r = trunkRadius(SPECIES[t.species], t.H, t.radius, t.cutY) + 0.012;
  const ang = Math.atan2(dirX, dirZ);
  const geo = new THREE.CylinderGeometry(r, r, 0.42, 10, 1, true, ang - 0.75, 1.5);
  const mat = new THREE.MeshStandardMaterial({map: getNotchTexture(), transparent: true, alphaTest: 0.3, roughness: 0.9,
    polygonOffset: true, polygonOffsetFactor: -2});
  const mesh = new THREE.Mesh(geo, mat);
  mesh.position.set(t.x, t.y + t.cutY, t.z);
  mesh.scale.set(1, 0.25, 1);
  mesh.userData.ang = ang;
  return mesh;
}

// ------------------------------------------------------------------ felled tree

const barkMats = {};
export function barkMaterial(species) {
  if (barkMats[species]) return barkMats[species];
  const m = new THREE.MeshStandardMaterial({color: SPECIES[species].bark, roughness: 0.95, flatShading: true});
  barkMats[species] = m;
  return m;
}

export function makeStump(t) {
  const spec = SPECIES[t.species];
  const rTop = trunkRadius(spec, t.H, t.radius, t.cutY);
  const rBot = trunkRadius(spec, t.H, t.radius, 0) * 1.02;
  const geo = new THREE.CylinderGeometry(rTop, rBot, t.cutY + 0.15, 10, 1, false);
  geo.translate(0, (t.cutY + 0.15) / 2 - 0.15, 0);
  const capMat = new THREE.MeshStandardMaterial({map: ringTexture(t), roughness: 0.85});
  const mesh = new THREE.Mesh(geo, [barkMaterial(t.species), capMat, barkMaterial(t.species)]);
  mesh.position.set(t.x, t.y, t.z);
  mesh.rotation.y = t.rotY;
  mesh.castShadow = true; mesh.receiveShadow = true;
  mesh.name = `Stump${t.id}`;
  mesh.userData.tree = t;
  return mesh;
}

// The falling part: canonical variant geometry clipped at the cut, pivoting
// about the hinge left by the notch.
export class FallingTree {
  constructor(forest, t, dirX, dirZ, events) {
    this.t = t;
    this.events = events;
    const spec = SPECIES[t.species];
    this.dir = new THREE.Vector3(dirX, 0, dirZ).normalize();
    this.axis = new THREE.Vector3().crossVectors(new THREE.Vector3(0, 1, 0), this.dir).normalize();
    const rc = trunkRadius(spec, t.H, t.radius, t.cutY);
    this.hinge = new THREE.Vector3(t.x, t.y + t.cutY, t.z).addScaledVector(this.dir, rc * 0.55);
    this.pivot = new THREE.Group();
    this.pivot.position.copy(this.hinge);
    this.material = forest.stillMaterial.clone();
    this.material.onBeforeCompile = forest.stillMaterial.onBeforeCompile;
    this.material.customProgramCacheKey = forest.stillMaterial.customProgramCacheKey;
    this.material.userData.uWind = {value: 0};
    this.plane = new THREE.Plane(new THREE.Vector3(0, 1, 0), -(t.y + t.cutY));
    this.material.clippingPlanes = [this.plane];
    this.material.clipShadows = true;
    const geo = forest.geos[`${t.species}${t.variant}`].hi;
    this.mesh = new THREE.Mesh(geo, this.material);
    this.mesh.castShadow = true;
    this.mesh.receiveShadow = true;
    forest.treeMatrix(t, this.mesh.matrix);
    this.mesh.matrixAutoUpdate = false;
    // Express the tree's matrix relative to the pivot.
    const inv = new THREE.Matrix4().makeTranslation(-this.hinge.x, -this.hinge.y, -this.hinge.z);
    this.mesh.matrix.premultiply(inv);
    this.pivot.add(this.mesh);
    this.theta = 0.06;
    this.omega = 0.1;
    this.L = t.H - t.cutY;
    this.state = 'falling';
    this.bounces = 0;
    this.time = 0;
    this.restAngle = Math.PI / 2;
    this._q = new THREE.Quaternion();
    this._tip = new THREE.Vector3();
    this._n = new THREE.Vector3();
  }
  pointAlong(frac, out = new THREE.Vector3()) {
    // World point on the trunk axis at `frac` of the falling length.
    out.set(0, this.L * frac, 0).applyQuaternion(this.pivot.quaternion).add(this.hinge);
    return out;
  }
  update(dt) {
    this.time += dt;
    if (this.state === 'falling') {
      const g = 9.81;
      const alpha = (3 * g / (2 * this.L)) * Math.sin(this.theta) * 0.9;
      this.omega += alpha * dt;
      this.omega *= 1 - 0.05 * dt;
      this.theta += this.omega * dt;
      // Ground contact: sample along the trunk and at the crown.
      let contact = false;
      for (const f of [0.35, 0.6, 0.85, 1.0]) {
        const p = this.pointAlong(f, this._tip);
        const clearance = f > 0.5 ? this.t.crownR * 0.32 * (f === 1 ? 0.3 : 1) : trunkRadius(SPECIES[this.t.species], this.t.H, this.t.radius, this.t.cutY + this.L * f);
        if (p.y < heightAt(p.x, p.z) + clearance && this.omega > 0) { contact = true; break; }
      }
      if (contact || this.theta > 1.72) {
        const speed = this.omega;
        if (this.bounces === 0) this.events.emit('tree_land', {tree: this.t, speed, point: this.pointAlong(0.75), fall: this});
        this.bounces++;
        this.omega = -Math.abs(this.omega) * (this.bounces === 1 ? 0.18 : 0.1);
        if (Math.abs(speed) < 0.25 || this.bounces > 3) {
          this.omega = 0;
          this.state = 'fallen';
          this.events.emit('tree_settled', {tree: this.t, fall: this});
        }
      }
    }
    this._q.setFromAxisAngle(this.axis, this.theta);
    this.pivot.quaternion.copy(this._q);
    this.pivot.updateMatrixWorld(true);
    // The clip plane rides with the trunk so the stump part never shows.
    this._n.set(0, 1, 0).applyQuaternion(this._q);
    this.plane.setFromNormalAndCoplanarPoint(this._n, this._tip.set(this.t.x, this.t.y + this.t.cutY, this.t.z)
      .sub(this.hinge).applyQuaternion(this._q).add(this.hinge).addScaledVector(this._n, -0.02));
  }
  dispose() {
    this.pivot.removeFromParent();
    this.material.dispose();
  }
}

export {treeHistory};
