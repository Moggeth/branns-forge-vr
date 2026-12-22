// Seeded randomness and smooth noise shared by the world, the forest and the
// ring stories. Everything in Heartwood is generated from one seed, so the
// valley is the same valley every time you come back to it.

export function rng(seed = 1) {
  let a = seed >>> 0;
  return function next() {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function hash2(x, z, s = 0) {
  let h = Math.imul(x | 0, 374761393) + Math.imul(z | 0, 668265263) + Math.imul(s | 0, 2147483647);
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
}

const fade = (t) => t * t * t * (t * (t * 6 - 15) + 10);
const lerp = (a, b, t) => a + (b - a) * t;

// 2D gradient noise in roughly [-1, 1].
function grad(ix, iz, s, x, z) {
  const a = hash2(ix, iz, s) * Math.PI * 2;
  return Math.cos(a) * (x - ix) + Math.sin(a) * (z - iz);
}

export function noise2(x, z, s = 0) {
  const ix = Math.floor(x), iz = Math.floor(z);
  const fx = fade(x - ix), fz = fade(z - iz);
  const a = grad(ix, iz, s, x, z), b = grad(ix + 1, iz, s, x, z);
  const c = grad(ix, iz + 1, s, x, z), d = grad(ix + 1, iz + 1, s, x, z);
  return lerp(lerp(a, b, fx), lerp(c, d, fx), fz) * 1.41;
}

export function fbm(x, z, oct = 4, s = 0) {
  let sum = 0, amp = 0.5, f = 1, norm = 0;
  for (let i = 0; i < oct; i++) {
    sum += amp * noise2(x * f, z * f, s + i * 17);
    norm += amp; amp *= 0.5; f *= 2.03;
  }
  return sum / norm;
}

export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const smoothstep = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };
export { lerp };
