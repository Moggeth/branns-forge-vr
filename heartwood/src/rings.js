// Tree rings. Every tree in the valley carries its own history, but they all
// lived through the same weather: a dry summer narrows the ring of every old
// tree that year, and a fire leaves scars on the same side of many trunks.
// Reading stumps is how you come to know the valley.
import * as THREE from 'three';
import {rng, noise2, clamp} from './noise.js';

export const THIS_YEAR = 1951;
const FIRE_YEARS = [1868, 1911];
const DIRS = ['north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west'];

// Shared valley climate: ring width multiplier for a given year (0.35..1.4).
export function climate(year) {
  let c = 1 + 0.22 * noise2(year * 0.31, 0.5, 71) + 0.12 * noise2(year * 0.07, 1.5, 72);
  if (DROUGHTS.has(year)) c *= 0.38;
  if (WET.has(year)) c *= 1.35;
  return clamp(c, 0.3, 1.5);
}
const DROUGHTS = new Set([1756, 1792, 1817, 1846, 1889, 1890, 1917, 1931, 1934, 1939]);
const WET = new Set([1802, 1862, 1906, 1927, 1948]);

const SPECIES_AGE = {fir: [90, 280], cedar: [140, 420], birch: [38, 85]};
const SPECIES_GROWTH = {fir: 2.4, cedar: 1.9, birch: 2.2};   // mm of radius per year, typical

export function treeHistory(tree) {
  const r = rng(tree.seed * 7 + 11);
  const [a0, a1] = SPECIES_AGE[tree.species];
  const age = Math.round(a0 + (a1 - a0) * (0.25 + 0.75 * Math.min(1, tree.radius / ({fir: 0.62, cedar: 0.8, birch: 0.26}[tree.species]))) * (0.85 + r() * 0.3));
  const born = THIS_YEAR - age;
  // Early shade: a slow start for many under a canopy.
  const shaded = r() < 0.55 ? Math.round(10 + r() * 35) : 0;
  const release = r() < 0.4 && age > 50 ? born + Math.round(age * (0.25 + r() * 0.5)) : null;
  const fireDir = Math.floor(r() * 8);
  const widths = [];
  const events = [];
  for (let i = 0; i < age; i++) {
    const year = born + i;
    let w = SPECIES_GROWTH[tree.species] * climate(year);
    w *= i < shaded ? 0.45 : 1;
    if (release && year >= release && year < release + 18) w *= 1.8 - (year - release) / 30;
    w *= 1 / (1 + i / (age * 0.9));            // rings narrow as the trunk widens
    w *= 0.85 + 0.3 * r();
    widths.push(w);
  }
  if (shaded > 12) events.push({year: born, text: `Sprouted in ${born}, in the shade of older trees. It waited ${shaded} years for light.`});
  else events.push({year: born, text: `Sprouted in ${born}, in open ground.`});
  for (const fy of FIRE_YEARS) {
    if (fy > born + 4) {
      events.push({year: fy, fire: true, dir: fireDir,
        text: `${fy}: fire came through the valley. A scar on the ${DIRS[fireDir]} side, healed over in ${4 + (tree.seed % 9)} years.`});
      break;
    }
  }
  const dry = [...DROUGHTS].filter((y) => y > born + 3).slice(-2);
  for (const y of dry) events.push({year: y, text: `${y}: a hard, dry summer. Every old tree in the valley kept this ring thin.`});
  if (release) events.push({year: release, text: `${release}: a neighbour fell. Light came in, and it grew fat for the next eighteen years.`});
  events.sort((a, b) => a.year - b.year);
  return {age, born, widths, events, fireDir};
}

const ENDGRAIN = {fir: ['#d9b48a', '#b0784c'], cedar: ['#c98a66', '#8d4a32'], birch: ['#eadcbf', '#c6a87e']};
const BARK = {fir: '#4a3326', cedar: '#6a3a28', birch: '#e8e2d4'};

// Draw a cross-section into a canvas of `size` px; returns the canvas.
export function drawRings(tree, size = 128, {labels = false} = {}) {
  const hist = tree.history || (tree.history = treeHistory(tree));
  const cv = document.createElement('canvas');
  cv.width = cv.height = size;
  const g = cv.getContext('2d');
  const cx = size / 2, cy = size / 2, R = size * 0.47;
  const [light, dark] = ENDGRAIN[tree.species];
  // Bark rim.
  g.fillStyle = BARK[tree.species];
  g.beginPath(); g.arc(cx, cy, R, 0, Math.PI * 2); g.fill();
  const inner = R * 0.93;
  g.fillStyle = light;
  g.beginPath(); g.arc(cx, cy, inner, 0, Math.PI * 2); g.fill();
  const total = hist.widths.reduce((s, w) => s + w, 0);
  const wobbleSeed = tree.seed % 1000;
  let acc = 0;
  g.lineCap = 'round';
  for (let i = 0; i < hist.widths.length; i++) {
    acc += hist.widths[i];
    const rr = (acc / total) * inner;
    if (rr < 0.8) continue;
    const late = Math.max(0.5, Math.min(2.2, hist.widths[i] / 2 * size / 256 * 3));
    g.strokeStyle = dark;
    g.globalAlpha = 0.55 + 0.35 * Math.min(1, size / 400);
    g.lineWidth = Math.max(0.5, late * (size / 256));
    g.beginPath();
    const N = 48;
    for (let k = 0; k <= N; k++) {
      const a = (k / N) * Math.PI * 2;
      const wob = 1 + 0.035 * noise2(Math.cos(a) * 1.7 + wobbleSeed, Math.sin(a) * 1.7, 3) * (rr / inner);
      const x = cx + Math.cos(a) * rr * wob, y = cy + Math.sin(a) * rr * wob * 0.97;
      if (k) g.lineTo(x, y); else g.moveTo(x, y);
    }
    g.stroke();
  }
  g.globalAlpha = 1;
  // Sapwood: a paler outer band.
  g.strokeStyle = 'rgba(255,240,210,0.25)';
  g.lineWidth = inner * 0.12;
  g.beginPath(); g.arc(cx, cy, inner * 0.93, 0, Math.PI * 2); g.stroke();
  // Fire scar wedge, if it lived through one.
  const fire = hist.events.find((e) => e.fire);
  if (fire) {
    let r0 = 0;
    for (let i = 0; i < fire.year - hist.born; i++) r0 += hist.widths[i];
    r0 = (r0 / total) * inner;
    const a = -Math.PI / 2 + fire.dir * Math.PI / 4;
    g.fillStyle = 'rgba(30,18,12,0.7)';
    g.beginPath();
    g.moveTo(cx + Math.cos(a) * r0 * 0.85, cy + Math.sin(a) * r0 * 0.85);
    g.arc(cx, cy, r0 * 1.02, a - 0.22, a + 0.22);
    g.closePath(); g.fill();
  }
  // Checking cracks and the pith.
  const rr = rng(tree.seed);
  g.strokeStyle = 'rgba(40,24,14,0.55)';
  g.lineWidth = Math.max(0.6, size / 300);
  for (let i = 0; i < 3; i++) {
    const a = rr() * Math.PI * 2, l = inner * (0.15 + rr() * 0.35);
    g.beginPath(); g.moveTo(cx + Math.cos(a) * (inner - l), cy + Math.sin(a) * (inner - l));
    g.lineTo(cx + Math.cos(a) * inner * 0.98, cy + Math.sin(a) * inner * 0.98); g.stroke();
  }
  g.fillStyle = dark;
  g.beginPath(); g.arc(cx, cy, Math.max(1, size * 0.008), 0, Math.PI * 2); g.fill();
  if (labels) {
    // Mark drought and fire years with small ticks along one radius.
    g.font = `${Math.round(size * 0.026)}px "Work Sans", sans-serif`;
    g.fillStyle = 'rgba(30,20,12,0.85)';
    for (const ev of hist.events) {
      let r0 = 0;
      for (let i = 0; i < ev.year - hist.born; i++) r0 += hist.widths[i];
      r0 = (r0 / total) * inner;
      if (r0 < 6) continue;
      const a = 0.35;
      g.fillRect(cx + Math.cos(a) * r0 - 1.5, cy + Math.sin(a) * r0 - 1.5, 3, 3);
      g.fillText(String(ev.year), cx + Math.cos(a) * r0 + 5, cy + Math.sin(a) * r0 + 4);
    }
  }
  return cv;
}

const texCache = new Map();
export function ringTexture(tree) {
  if (texCache.has(tree.id)) return texCache.get(tree.id);
  const tex = new THREE.CanvasTexture(drawRings(tree, 128));
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 2;
  texCache.set(tree.id, tex);
  return tex;
}
