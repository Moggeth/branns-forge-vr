// The valley: terrain, lake, creek, far ranges and sky.
// Metres, +Y up, -Z is north. The lake sits south of the cabin; the creek
// comes down out of the northern range, past the cabin and into the lake at
// the log boom.
import * as THREE from 'three';
import {fbm, noise2, smoothstep, clamp, lerp} from './noise.js';

export const WATER_Y = 0;
export const PLAY_HALF = 240;               // fine terrain covers +-240 m
export const VALLEY_CENTRE = new THREE.Vector2(0, -40);
export const CABIN = new THREE.Vector3(-14, 0, 14);
export const CABIN_YAW = -0.55;            // cabin faces south-east, toward the lake
export const LAKE = {x: 34, z: 78, rx: 74, rz: 46};
export const BOOM = new THREE.Vector3(26, 0, 33);   // where the creek meets the lake

// ------------------------------------------------------------------ height

function lakeNorm(x, z) {
  const dx = (x - LAKE.x) / LAKE.rx, dz = (z - LAKE.z) / LAKE.rz;
  const wob = 1 + 0.08 * noise2(x * 0.02, z * 0.02, 5);
  return Math.sqrt(dx * dx + dz * dz) * wob;
}

function baseHeight(x, z) {
  const rv = Math.hypot(x - VALLEY_CENTRE.x, z - VALLEY_CENTRE.y);
  const warp = 40 * fbm(x * 0.004, z * 0.004, 2, 9);
  let h = 4 + 9 * fbm(x / 120, z / 120, 4, 1) + 1.6 * fbm(x / 28, z / 28, 3, 2);
  h += Math.max(0, -z - 40) * 0.035;                      // the valley climbs gently north
  const ridge = 1 - Math.abs(noise2(x / 70, z / 70, 3));
  const mtn = smoothstep(165, 300, rv + warp);
  h += mtn * (55 + 110 * fbm(x / 160, z / 160, 5, 4) + 50 * ridge * ridge);
  h += smoothstep(380, 700, rv) * 160;
  // Lake basin with a soft beach.
  const ln = lakeNorm(x, z);
  h = lerp(-6.5 + ln * 3, h, smoothstep(0.82, 1.28, ln));
  return h;
}

// ------------------------------------------------------------------ creek

const CREEK_CTRL = [
  [-82, -300], [-58, -238], [-74, -186], [-40, -142], [-52, -96], [-22, -58], [-24, -24], [0, 6], [14, 22], [BOOM.x, BOOM.z + 6],
];

function catmull(p0, p1, p2, p3, t) {
  const t2 = t * t, t3 = t2 * t;
  return 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3);
}

export const creek = (() => {
  const pts = [];
  const C = CREEK_CTRL;
  for (let i = 0; i < C.length - 1; i++) {
    const p0 = C[Math.max(0, i - 1)], p1 = C[i], p2 = C[i + 1], p3 = C[Math.min(C.length - 1, i + 2)];
    const seg = Math.hypot(p2[0] - p1[0], p2[1] - p1[1]);
    const n = Math.max(2, Math.ceil(seg / 2));
    for (let k = 0; k < n; k++) {
      const t = k / n;
      pts.push({x: catmull(p0[0], p1[0], p2[0], p3[0], t), z: catmull(p0[1], p1[1], p2[1], p3[1], t)});
    }
  }
  pts.push({x: C[C.length - 1][0], z: C[C.length - 1][1]});
  // Waterline: runs downhill only, from the range to the lake.
  let run = Infinity;
  let len = 0;
  for (let i = 0; i < pts.length; i++) {
    const p = pts[i];
    if (i) len += Math.hypot(p.x - pts[i - 1].x, p.z - pts[i - 1].z);
    p.s = len;
    const g = baseHeight(p.x, p.z);
    run = Math.min(run, g - 0.7);
    p.water = run;
  }
  const total = len;
  for (const p of pts) {
    const u = p.s / total;
    // Ease the last stretch down to lake level so the mouth is flush.
    p.water = lerp(p.water, WATER_Y + 0.05, smoothstep(0.82, 1, u));
    p.water = Math.max(WATER_Y + 0.05, p.water);
    p.width = lerp(3.2, 6.5, u) * (1 + 0.25 * noise2(p.s * 0.03, 0, 7));
  }
  for (let i = 0; i < pts.length; i++) {
    const a = pts[Math.max(0, i - 1)], b = pts[Math.min(pts.length - 1, i + 1)];
    const dx = b.x - a.x, dz = b.z - a.z, l = Math.hypot(dx, dz) || 1;
    pts[i].dx = dx / l; pts[i].dz = dz / l;
  }
  // Coarse spatial grid for fast nearest-segment lookups.
  const cell = 24, grid = new Map();
  const key = (cx, cz) => cx * 4096 + cz;
  for (let i = 0; i < pts.length - 1; i++) {
    const a = pts[i], b = pts[i + 1];
    const minx = Math.floor((Math.min(a.x, b.x) - 16) / cell), maxx = Math.floor((Math.max(a.x, b.x) + 16) / cell);
    const minz = Math.floor((Math.min(a.z, b.z) - 16) / cell), maxz = Math.floor((Math.max(a.z, b.z) + 16) / cell);
    for (let cx = minx; cx <= maxx; cx++) for (let cz = minz; cz <= maxz; cz++) {
      const k = key(cx, cz);
      if (!grid.has(k)) grid.set(k, []);
      grid.get(k).push(i);
    }
  }
  function nearest(x, z) {
    const list = grid.get(key(Math.floor(x / cell), Math.floor(z / cell)));
    let best = {d: Infinity, i: 0, u: 0};
    if (!list) return best;
    for (const i of list) {
      const a = pts[i], b = pts[i + 1];
      const ax = b.x - a.x, az = b.z - a.z;
      const l2 = ax * ax + az * az || 1e-6;
      const u = clamp(((x - a.x) * ax + (z - a.z) * az) / l2);
      const d = Math.hypot(a.x + ax * u - x, a.z + az * u - z);
      if (d < best.d) best = {d, i, u};
    }
    if (best.d < Infinity) {
      const a = pts[best.i], b = pts[best.i + 1];
      best.water = lerp(a.water, b.water, best.u);
      best.width = lerp(a.width, b.width, best.u);
      best.s = lerp(a.s, b.s, best.u);
      best.dx = lerp(a.dx, b.dx, best.u); best.dz = lerp(a.dz, b.dz, best.u);
      best.x = lerp(a.x, b.x, best.u); best.z = lerp(a.z, b.z, best.u);
    }
    return best;
  }
  function at(s) {
    s = clamp(s, 0, total);
    let lo = 0, hi = pts.length - 1;
    while (hi - lo > 1) { const m = (lo + hi) >> 1; if (pts[m].s <= s) lo = m; else hi = m; }
    const a = pts[lo], b = pts[hi];
    const u = (s - a.s) / ((b.s - a.s) || 1);
    return {x: lerp(a.x, b.x, u), z: lerp(a.z, b.z, u), water: lerp(a.water, b.water, u), width: lerp(a.width, b.width, u),
      dx: lerp(a.dx, b.dx, u), dz: lerp(a.dz, b.dz, u)};
  }
  return {pts, total, nearest, at};
})();

const CABIN_PAD = (() => baseHeight(CABIN.x, CABIN.z) + 0.4)();
CABIN.y = CABIN_PAD;

export function rawHeight(x, z) {
  let h = baseHeight(x, z);
  // Creek channel.
  const c = creek.nearest(x, z);
  if (c.d < 22) {
    const bed = c.water - 0.85 - 0.45 * (1 - smoothstep(0, c.width * 0.5, c.d));
    const bank = smoothstep(c.width * 0.42, c.width * 0.5 + 7, c.d);
    // Banks slope down to the water; never raise ground that is already low.
    h = Math.min(h, lerp(bed, Math.max(h, c.water + 0.6), bank));
  }
  // Cabin clearing: a level pad with soft edges.
  const dc = Math.hypot(x - CABIN.x, z - CABIN.z);
  h = lerp(CABIN_PAD, h, smoothstep(11, 24, dc));
  // Boom landing: a little flat gravel bar on the north shore.
  const db = Math.hypot(x - (BOOM.x - 8), z - (BOOM.z - 4));
  h = lerp(Math.max(0.55, Math.min(h, 1.1)), h, smoothstep(6, 13, db));
  return h;
}

// Cached grid that matches the fine terrain mesh, sampled bilinearly so the
// player, the trees and the logs sit exactly on the triangles you see.
const SEG = 192;
const STEP = (PLAY_HALF * 2) / SEG;
const HGRID = new Float32Array((SEG + 1) * (SEG + 1));
for (let j = 0; j <= SEG; j++) for (let i = 0; i <= SEG; i++) {
  HGRID[j * (SEG + 1) + i] = rawHeight(-PLAY_HALF + i * STEP, -PLAY_HALF + j * STEP);
}

export function heightAt(x, z) {
  const fx = clamp((x + PLAY_HALF) / STEP, 0, SEG - 1e-4), fz = clamp((z + PLAY_HALF) / STEP, 0, SEG - 1e-4);
  const i = Math.floor(fx), j = Math.floor(fz), u = fx - i, v = fz - j;
  const W = SEG + 1;
  const a = HGRID[j * W + i], b = HGRID[j * W + i + 1], c = HGRID[(j + 1) * W + i], d = HGRID[(j + 1) * W + i + 1];
  // Match the PlaneGeometry triangle split (a-c-b, c-d-b).
  if (u + v <= 1) return a + (b - a) * u + (c - a) * v;
  return d + (c - d) * (1 - u) + (b - d) * (1 - v);
}

export function normalAt(x, z, out = new THREE.Vector3()) {
  const e = 1.2;
  return out.set(heightAt(x - e, z) - heightAt(x + e, z), 2 * e, heightAt(x, z - e) - heightAt(x, z + e)).normalize();
}

export function inLake(x, z, margin = 0) { return heightAt(x, z) < WATER_Y - margin; }

export function waterSurfaceAt(x, z) {
  const c = creek.nearest(x, z);
  if (c.d < c.width * 0.5 + 0.5 && heightAt(x, z) < c.water) return {y: c.water, creek: c};
  if (heightAt(x, z) < WATER_Y) return {y: WATER_Y, creek: null};
  return null;
}

// ------------------------------------------------------------------ materials

const C = (h) => new THREE.Color(h);
const PAL = {
  duff: C('#76603f'), needle: C('#8a6a42'), moss: C('#6c7a3a'), meadow: C('#99a04e'), gold: C('#b8a456'),
  rock: C('#6f6a66'), rockDark: C('#4c4a4c'), sand: C('#b49c76'), mud: C('#4a3c2c'), snow: C('#e9eef2'),
};

function terrainColor(x, z, h, slope, out) {
  const n1 = fbm(x / 22, z / 22, 3, 31), n2 = fbm(x / 7, z / 7, 2, 32);
  const forest = smoothstep(-0.15, 0.35, fbm(x / 60, z / 60, 3, 33));
  out.copy(PAL.meadow).lerp(PAL.gold, smoothstep(-0.2, 0.5, n1));
  out.lerp(n2 > 0 ? PAL.needle : PAL.duff, forest * 0.85);
  out.lerp(PAL.moss, smoothstep(0.2, 0.6, n2) * forest * 0.5);
  const c = creek.nearest(x, z);
  if (c.d < 10) out.lerp(PAL.mud, (1 - smoothstep(c.width * 0.4, c.width * 0.5 + 2.5, c.d)) * 0.9);
  if (c.d < 14) out.lerp(PAL.moss, (1 - smoothstep(c.width * 0.5 + 1, 14, c.d)) * 0.35);
  out.lerp(PAL.sand, 1 - smoothstep(0.3, 1.6, h));
  if (h < -0.6) out.lerp(PAL.mud, smoothstep(-0.6, -3, h));
  const rocky = smoothstep(0.55, 0.8, slope) + smoothstep(40, 90, h) * 0.6;
  out.lerp(n2 > 0.1 ? PAL.rockDark : PAL.rock, clamp(rocky));
  out.lerp(PAL.snow, smoothstep(150, 185, h + 18 * n1) * smoothstep(0.85, 0.55, slope));
  const dc = Math.hypot(x - CABIN.x, z - CABIN.z);
  out.lerp(PAL.gold, (1 - smoothstep(6, 16, dc)) * 0.35);
  return out;
}

function patchTerrainMaterial(mat, uniforms) {
  mat.onBeforeCompile = (sh) => {
    sh.uniforms.uTime = uniforms.uTime;
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vWorld;')
      .replace('#include <worldpos_vertex>', '#include <worldpos_vertex>\nvWorld = (modelMatrix * vec4(transformed, 1.0)).xyz;');
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', `#include <common>
varying vec3 vWorld;
float hh(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float vn(vec2 p){ vec2 i=floor(p), f=fract(p); f=f*f*(3.-2.*f);
  return mix(mix(hh(i),hh(i+vec2(1,0)),f.x), mix(hh(i+vec2(0,1)),hh(i+vec2(1,1)),f.x), f.y); }`)
      .replace('#include <color_fragment>', `#include <color_fragment>
{
  float n = vn(vWorld.xz * 0.9) * 0.55 + vn(vWorld.xz * 3.7) * 0.3 + vn(vWorld.xz * 0.17) * 0.6;
  diffuseColor.rgb *= 0.82 + 0.3 * n;
  // Wet shore band right at the waterline.
  float wet = 1.0 - smoothstep(0.0, 0.5, abs(vWorld.y - 0.05));
  diffuseColor.rgb *= 1.0 - 0.28 * wet;
}`);
  };
}

// ------------------------------------------------------------------ meshes

export function buildTerrain(uniforms, {mobile = false} = {}) {
  const geo = new THREE.PlaneGeometry(PLAY_HALF * 2, PLAY_HALF * 2, SEG, SEG);
  geo.rotateX(-Math.PI / 2);
  const pos = geo.attributes.position;
  const colors = new Float32Array(pos.count * 3);
  const col = new THREE.Color();
  // PlaneGeometry rotated -90 about X: rows run from z=-H (j=0) to z=+H.
  for (let k = 0; k < pos.count; k++) {
    const x = pos.getX(k), z = pos.getZ(k);
    const i = Math.round((x + PLAY_HALF) / STEP), j = Math.round((z + PLAY_HALF) / STEP);
    const h = HGRID[j * (SEG + 1) + i];
    pos.setY(k, h);
  }
  geo.computeVertexNormals();
  const nrm = geo.attributes.normal;
  for (let k = 0; k < pos.count; k++) {
    const x = pos.getX(k), z = pos.getZ(k), h = pos.getY(k);
    terrainColor(x, z, h, 1 - nrm.getY(k), col);
    colors[k * 3] = col.r; colors[k * 3 + 1] = col.g; colors[k * 3 + 2] = col.b;
  }
  geo.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  const mat = new THREE.MeshStandardMaterial({vertexColors: true, roughness: 0.96, metalness: 0});
  patchTerrainMaterial(mat, uniforms);
  const mesh = new THREE.Mesh(geo, mat);
  mesh.receiveShadow = true;
  mesh.name = 'Terrain';

  // Outer ranges: a coarse polar skirt that carries the same height field out
  // to the horizon. It sits a hair lower so the fine terrain always wins.
  const rings = mobile ? 40 : 56, segs = mobile ? 120 : 180;
  const r0 = 200, r1 = 1500;
  const op = [], oc = [], idx = [];
  for (let r = 0; r <= rings; r++) {
    const rad = r0 + (r1 - r0) * Math.pow(r / rings, 1.6);
    for (let s = 0; s <= segs; s++) {
      const a = (s / segs) * Math.PI * 2;
      const x = Math.cos(a) * rad, z = Math.sin(a) * rad;
      const h = baseHeight(x, z) - 0.35;
      op.push(x, h, z);
      terrainColor(x, z, h, smoothstep(40, 140, h) * 0.75, col);
      oc.push(col.r, col.g, col.b);
    }
  }
  const W = segs + 1;
  for (let r = 0; r < rings; r++) for (let s = 0; s < segs; s++) {
    const a = r * W + s, b = a + 1, c = a + W, d = c + 1;
    idx.push(a, c, b, b, c, d);
  }
  const og = new THREE.BufferGeometry();
  og.setAttribute('position', new THREE.Float32BufferAttribute(op, 3));
  og.setAttribute('color', new THREE.Float32BufferAttribute(oc, 3));
  og.setIndex(idx);
  og.computeVertexNormals();
  const outer = new THREE.Mesh(og, mat);
  outer.name = 'Ranges';
  outer.receiveShadow = false;
  return {terrain: mesh, outer, material: mat};
}

// Layered silhouettes beyond the ranges; tinted to the sky every frame.
export function buildFarLayers() {
  const group = new THREE.Group();
  const layers = [];
  const spec = [[1900, 260, 0.0, 61], [2600, 420, 0.35, 62], [3400, 640, 0.65, 63]];
  for (const [rad, amp, tint, seed] of spec) {
    const n = 220, pos = [], idx = [];
    for (let i = 0; i <= n; i++) {
      const a = (i / n) * Math.PI * 2;
      const x = Math.cos(a) * rad, z = Math.sin(a) * rad;
      const p = Math.abs(fbm(Math.cos(a) * 3 + seed, Math.sin(a) * 3, 5, seed));
      const peak = 1 - Math.abs(noise2(i * 0.09, seed, seed + 1));
      const h = 60 + amp * (0.35 * p + 0.75 * peak * peak * peak);
      pos.push(x, -200, z, x, h, z);
      if (i < n) { const k = i * 2; idx.push(k, k + 2, k + 1, k + 1, k + 2, k + 3); }
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    g.setIndex(idx);
    const m = new THREE.MeshBasicMaterial({color: 0x8899aa, fog: false, side: THREE.DoubleSide, depthWrite: true});
    const mesh = new THREE.Mesh(g, m);
    mesh.renderOrder = -5 + layers.length;
    mesh.frustumCulled = false;
    group.add(mesh);
    layers.push({mesh, tint});
  }
  return {group, layers};
}

const WATER_VERT = `
varying vec3 vWorld;
varying float vFlow;
attribute float flow;
#include <fog_pars_vertex>
void main(){
  vec4 wp = modelMatrix * vec4(position, 1.0);
  vWorld = wp.xyz; vFlow = flow;
  vec4 mvPosition = viewMatrix * wp;
  gl_Position = projectionMatrix * mvPosition;
  #include <fog_vertex>
}`;

const WATER_FRAG = `
uniform float uTime; uniform vec3 uSky; uniform vec3 uHorizon; uniform vec3 uDeep; uniform vec3 uSunDir; uniform vec3 uSunCol;
uniform float uNight;
varying vec3 vWorld; varying float vFlow;
#include <fog_pars_fragment>
float hh(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float vn(vec2 p){ vec2 i=floor(p), f=fract(p); f=f*f*(3.-2.*f);
  return mix(mix(hh(i),hh(i+vec2(1,0)),f.x), mix(hh(i+vec2(0,1)),hh(i+vec2(1,1)),f.x), f.y); }
void main(){
  vec2 p = vWorld.xz;
  vec2 drift = vec2(uTime * 0.05, uTime * 0.03) + vec2(0.0, vFlow * uTime * 0.6);
  float e = 0.15;
  float h0 = vn(p * 0.35 + drift) + 0.5 * vn(p * 1.3 - drift * 1.7) + 0.25 * vn(p * 4.1 + drift * 2.3);
  float hx = vn((p + vec2(e,0.)) * 0.35 + drift) + 0.5 * vn((p + vec2(e,0.)) * 1.3 - drift * 1.7) + 0.25 * vn((p + vec2(e,0.)) * 4.1 + drift * 2.3);
  float hz = vn((p + vec2(0.,e)) * 0.35 + drift) + 0.5 * vn((p + vec2(0.,e)) * 1.3 - drift * 1.7) + 0.25 * vn((p + vec2(0.,e)) * 4.1 + drift * 2.3);
  vec3 n = normalize(vec3((h0 - hx) * 0.45, 1.0, (h0 - hz) * 0.45));
  vec3 V = normalize(cameraPosition - vWorld);
  float fres = pow(1.0 - max(dot(n, V), 0.0), 4.0);
  vec3 R = reflect(-V, n);
  vec3 refl = mix(uHorizon, uSky, smoothstep(0.0, 0.45, R.y));
  vec3 deep = uDeep * (1.0 + 0.5 * vFlow);
  vec3 col = mix(deep, refl * (0.72 - 0.25 * vFlow), 0.08 + 0.62 * fres);
  float spec = pow(max(dot(R, uSunDir), 0.0), 400.0) * 2.0 + pow(max(dot(R, uSunDir), 0.0), 40.0) * 0.12;
  col += uSunCol * spec * (1.0 - uNight);
  float glint = step(0.985, vn(p * 6.0 + drift * 3.0)) * pow(max(dot(R, uSunDir), 0.0), 6.0);
  col += uSunCol * glint * 0.6 * (1.0 - uNight);
  // Creek water whitens where it runs fast.
  col += vec3(0.09) * vFlow * smoothstep(0.78, 1.0, vn(p * 2.0 + vec2(0.0, uTime * 2.2)));
  gl_FragColor = vec4(col, 0.92);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
  #include <fog_fragment>
}`;

export function buildWater(uniforms) {
  const mat = new THREE.ShaderMaterial({
    vertexShader: WATER_VERT, fragmentShader: WATER_FRAG, transparent: true, fog: true, depthWrite: false,
    uniforms: THREE.UniformsUtils.merge([THREE.UniformsLib.fog, {
      uSky: {value: new THREE.Color()}, uHorizon: {value: new THREE.Color()}, uDeep: {value: new THREE.Color('#183a40')},
      uSunDir: {value: new THREE.Vector3(0, 1, 0)}, uSunCol: {value: new THREE.Color(1, 0.9, 0.7)}, uNight: {value: 0},
    }]),
  });
  mat.uniforms.uTime = uniforms.uTime;
  const lakeGeo = new THREE.CircleGeometry(1, 96);
  lakeGeo.rotateX(-Math.PI / 2);
  lakeGeo.scale(LAKE.rx * 1.5, 1, LAKE.rz * 1.6);
  lakeGeo.translate(LAKE.x, WATER_Y, LAKE.z);
  lakeGeo.setAttribute('flow', new THREE.Float32BufferAttribute(new Float32Array(lakeGeo.attributes.position.count), 1));
  const lake = new THREE.Mesh(lakeGeo, mat);
  lake.name = 'Lake';
  lake.renderOrder = 2;

  // Creek ribbon at the waterline.
  const P = creek.pts, pos = [], flow = [], idx = [];
  for (let i = 0; i < P.length; i++) {
    const p = P[i], w = p.width * 0.5 + 0.35;
    const nx = -p.dz, nz = p.dx;
    pos.push(p.x + nx * w, p.water, p.z + nz * w, p.x - nx * w, p.water, p.z - nz * w);
    const steep = i ? clamp((P[i - 1].water - p.water) / Math.max(0.5, p.s - P[i - 1].s) * 8) : 0;
    flow.push(0.4 + steep, 0.4 + steep);
    if (i < P.length - 1) { const k = i * 2; idx.push(k, k + 2, k + 1, k + 1, k + 2, k + 3); }
  }
  const cg = new THREE.BufferGeometry();
  cg.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  cg.setAttribute('flow', new THREE.Float32BufferAttribute(flow, 1));
  cg.setIndex(idx);
  const creekMesh = new THREE.Mesh(cg, mat);
  creekMesh.name = 'Creek';
  creekMesh.renderOrder = 2;
  return {lake, creek: creekMesh, material: mat};
}

// ------------------------------------------------------------------ sky

const SKY_VERT = `varying vec3 vDir; void main(){ vDir = normalize(position); vec4 p = projectionMatrix * modelViewMatrix * vec4(position, 1.0); gl_Position = p.xyww; }`;
const SKY_FRAG = `
uniform vec3 uZenith; uniform vec3 uHorizon; uniform vec3 uGround; uniform vec3 uSunDir; uniform vec3 uSunCol; uniform float uNight; uniform float uTime;
varying vec3 vDir;
float hh(vec3 p){ return fract(sin(dot(p, vec3(127.1, 311.7, 74.7))) * 43758.5453); }
float vn(vec2 p){ vec2 i=floor(p), f=fract(p); f=f*f*(3.-2.*f);
  float a=fract(sin(dot(i,vec2(127.1,311.7)))*43758.5), b=fract(sin(dot(i+vec2(1,0),vec2(127.1,311.7)))*43758.5);
  float c=fract(sin(dot(i+vec2(0,1),vec2(127.1,311.7)))*43758.5), d=fract(sin(dot(i+vec2(1,1),vec2(127.1,311.7)))*43758.5);
  return mix(mix(a,b,f.x), mix(c,d,f.x), f.y); }
void main(){
  vec3 d = normalize(vDir);
  float h = d.y;
  vec3 col = mix(uHorizon, uZenith, smoothstep(0.0, 0.55, h));
  col = mix(col, uGround, smoothstep(0.0, -0.2, h));
  float s = max(dot(d, uSunDir), 0.0);
  col += uSunCol * (pow(s, 6.0) * 0.35 + pow(s, 60.0) * 0.6) * (1.0 - uNight * 0.8);
  col += uSunCol * smoothstep(0.9993, 0.9997, s) * 2.0;
  // Long, thin cloud streaks lit from the sun side.
  vec2 cp = d.xz / max(h + 0.12, 0.05);
  float cl = vn(cp * 1.4 + vec2(uTime * 0.004, 0.0)) * 0.6 + vn(cp * 3.7 - vec2(uTime * 0.006, 0.0)) * 0.4;
  cl = smoothstep(0.58, 0.85, cl) * smoothstep(0.02, 0.25, h) * (1.0 - smoothstep(0.55, 0.9, h));
  vec3 cloudCol = mix(uHorizon * 1.08, uSunCol, 0.35 + 0.5 * pow(s, 3.0));
  col = mix(col, cloudCol, cl * 0.55 * (1.0 - uNight * 0.85));
  // Stars and a faint river of them.
  if (uNight > 0.01 && h > 0.0) {
    vec3 sp = floor(d * 380.0);
    float st = step(0.9965, hh(sp)) * (0.5 + 0.5 * sin(uTime * 2.0 + hh(sp + 1.0) * 40.0));
    float band = exp(-pow(dot(d, normalize(vec3(0.5, 0.2, -0.8))) * 3.2, 2.0));
    col += vec3(st) * uNight * smoothstep(0.0, 0.2, h);
    col += vec3(0.07, 0.08, 0.12) * band * vn(d.xz * 18.0) * uNight;
  }
  gl_FragColor = vec4(col, 1.0);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

export function buildSky(uniforms) {
  const mat = new THREE.ShaderMaterial({
    vertexShader: SKY_VERT, fragmentShader: SKY_FRAG, side: THREE.BackSide, depthWrite: false, fog: false,
    uniforms: {
      uZenith: {value: new THREE.Color()}, uHorizon: {value: new THREE.Color()}, uGround: {value: new THREE.Color()},
      uSunDir: {value: new THREE.Vector3(0, 1, 0)}, uSunCol: {value: new THREE.Color()}, uNight: {value: 0}, uTime: uniforms.uTime,
    },
  });
  const mesh = new THREE.Mesh(new THREE.SphereGeometry(5000, 32, 16), mat);
  mesh.renderOrder = -10;
  mesh.frustumCulled = false;
  mesh.name = 'Sky';
  return {mesh, material: mat};
}

// ------------------------------------------------------------------ time of day

// Keyframes across a day (0 = midnight). Warm, painterly: teal shadows, amber
// light, a long orange dusk.
const KEYS = [
  {t: 0.00, zen: '#0a1230', hor: '#1b2747', fog: '#18213a', sun: '#6d7fb0', sunI: 0.0, hemiS: '#2a3a66', hemiG: '#141418', hemiI: 0.42, far: '#1b2440'},
  {t: 0.20, zen: '#121a3e', hor: '#3b3a5c', fog: '#2a2c48', sun: '#8a7aa0', sunI: 0.0, hemiS: '#36406e', hemiG: '#1a1820', hemiI: 0.45, far: '#2c2e4c'},
  {t: 0.245, zen: '#36487e', hor: '#e79d72', fog: '#b98a7e', sun: '#ffb07a', sunI: 1.4, hemiS: '#6a78a8', hemiG: '#3a2e2a', hemiI: 0.65, far: '#9a7f8a'},
  {t: 0.31, zen: '#5a8bcf', hor: '#f4d3a8', fog: '#c6c4b8', sun: '#ffe2b8', sunI: 2.3, hemiS: '#9fb8d8', hemiG: '#4a4030', hemiI: 0.85, far: '#9fb0bf'},
  {t: 0.50, zen: '#4a86d8', hor: '#cde0ec', fog: '#b6cad6', sun: '#fff4e4', sunI: 2.7, hemiS: '#b4cbe6', hemiG: '#544a36', hemiI: 0.95, far: '#a8bccb'},
  {t: 0.68, zen: '#5b82c4', hor: '#f2c98a', fog: '#d2b994', sun: '#ffd9a0', sunI: 2.5, hemiS: '#a6b6d2', hemiG: '#584630', hemiI: 0.85, far: '#b7a998'},
  {t: 0.755, zen: '#3c4b86', hor: '#f08a52', fog: '#c98462', sun: '#ff9a5a', sunI: 1.8, hemiS: '#7f7fae', hemiG: '#4a3426', hemiI: 0.7, far: '#a06e68'},
  {t: 0.80, zen: '#26285c', hor: '#b45a5a', fog: '#6b4a5a', sun: '#ff7a4a', sunI: 0.35, hemiS: '#4e4a80', hemiG: '#2a2026', hemiI: 0.55, far: '#5a4560'},
  {t: 0.86, zen: '#121a3e', hor: '#3a3358', fog: '#26263f', sun: '#7d7fb0', sunI: 0.0, hemiS: '#33406c', hemiG: '#16161c', hemiI: 0.45, far: '#262a44'},
  {t: 1.00, zen: '#0a1230', hor: '#1b2747', fog: '#18213a', sun: '#6d7fb0', sunI: 0.0, hemiS: '#2a3a66', hemiG: '#141418', hemiI: 0.42, far: '#1b2440'},
];
const KC = KEYS.map((k) => ({...k, zen: C(k.zen), hor: C(k.hor), fog: C(k.fog), sun: C(k.sun), hemiS: C(k.hemiS), hemiG: C(k.hemiG), far: C(k.far)}));

export function skyState(t, out) {
  t = ((t % 1) + 1) % 1;
  let i = 0;
  while (i < KC.length - 2 && KC[i + 1].t < t) i++;
  const a = KC[i], b = KC[i + 1];
  const u = smoothstep(0, 1, (t - a.t) / (b.t - a.t));
  for (const k of ['zen', 'hor', 'fog', 'sun', 'hemiS', 'hemiG', 'far']) out[k].copy(a[k]).lerp(b[k], u);
  out.sunI = lerp(a.sunI, b.sunI, u);
  out.hemiI = lerp(a.hemiI, b.hemiI, u);
  // Sun path: rises in the east (+X), sets in the west over the lake.
  const ang = (t - 0.25) * Math.PI * 2;
  const el = Math.sin(ang) * 0.95;
  out.sunDir.set(Math.cos(ang) * 0.9, el, 0.35 + 0.25 * Math.cos(ang)).normalize();
  // Moon opposite, softer.
  out.moonDir.copy(out.sunDir).negate().setY(Math.abs(out.sunDir.y) * 0.8 + 0.25).normalize();
  out.night = 1 - smoothstep(-0.12, 0.08, el);
  return out;
}

export function newSkyState() {
  return {zen: new THREE.Color(), hor: new THREE.Color(), fog: new THREE.Color(), sun: new THREE.Color(), hemiS: new THREE.Color(),
    hemiG: new THREE.Color(), far: new THREE.Color(), sunI: 1, hemiI: 1, sunDir: new THREE.Vector3(), moonDir: new THREE.Vector3(), night: 0};
}
