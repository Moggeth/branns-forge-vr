// You: walking, looking, the axe in your hands, logs on your shoulder.
// Desktop uses mouse-look with pointer lock; phones get a thumb stick on the
// left, drag-to-look on the right and big buttons for the hands.
import * as THREE from 'three';
import {heightAt, normalAt, creek, VALLEY_CENTRE, WATER_Y} from './world.js';
import {SPECIES, trunkRadius} from './trees.js';

export const EYE = 1.66;

export function createInput(canvas) {
  const s = {mx: 0, my: 0, lookX: 0, lookY: 0, primary: false, primaryPressed: false, interact: false, alt: false, tool: null,
    journal: false, sprint: false, keys: new Set(), locked: false, touch: false, menuOpen: false, escape: false};
  // ---------- keyboard / mouse
  addEventListener('keydown', (e) => {
    if (e.repeat) return;
    s.keys.add(e.code);
    if (e.code === 'KeyE' || e.code === 'KeyF') s.interact = true;
    if (e.code === 'KeyT' || e.code === 'KeyR') s.alt = true;
    if (e.code === 'Digit1') s.tool = 'axe';
    if (e.code === 'Digit2') s.tool = 'seed';
    if (e.code === 'Tab' || e.code === 'KeyJ') { s.journal = true; e.preventDefault(); }
    if (e.code === 'Escape') s.escape = true;
  });
  addEventListener('keyup', (e) => s.keys.delete(e.code));
  addEventListener('blur', () => { s.keys.clear(); s.primary = false; });
  // Pointer lock when the page allows it; otherwise drag to look and click to use.
  let lockRefused = false, drag = null;
  canvas.addEventListener('mousedown', (e) => {
    if (s.touch || s.menuOpen) return;
    if (!s.locked && !lockRefused) {
      const r = canvas.requestPointerLock?.();
      if (r?.catch) r.catch(() => { lockRefused = true; });
      else if (!canvas.requestPointerLock) lockRefused = true;
      setTimeout(() => { if (!s.locked) lockRefused = true; }, 400);
    }
    if (s.locked) {
      if (e.button === 0) { s.primary = true; s.primaryPressed = true; }
      if (e.button === 2) s.alt = true;
      return;
    }
    drag = {x: e.clientX, y: e.clientY, moved: 0, button: e.button};
  });
  addEventListener('mouseup', (e) => {
    if (e.button === 0) s.primary = false;
    if (drag && !s.locked) {
      if (drag.moved < 6) { if (drag.button === 0) { s.primaryPressed = true; } else if (drag.button === 2) s.alt = true; }
      drag = null;
    }
  });
  canvas.addEventListener('contextmenu', (e) => e.preventDefault());
  document.addEventListener('pointerlockchange', () => { s.locked = document.pointerLockElement === canvas; });
  document.addEventListener('pointerlockerror', () => { lockRefused = true; });
  addEventListener('mousemove', (e) => {
    if (s.locked) {
      s.lookX += e.movementX * 0.0022;
      s.lookY += e.movementY * 0.0022;
    } else if (drag) {
      drag.moved += Math.abs(e.movementX) + Math.abs(e.movementY);
      s.lookX += e.movementX * 0.004;
      s.lookY += e.movementY * 0.004;
    }
  });

  // ---------- touch
  const stick = {id: null, x0: 0, y0: 0, x: 0, y: 0};
  const look = {id: null, x: 0, y: 0};
  const knob = document.getElementById('stick');
  const knobIn = document.getElementById('stickKnob');
  canvas.addEventListener('touchstart', (e) => {
    s.touch = true;
    document.body.classList.add('touch');
    for (const t of e.changedTouches) {
      if (t.clientX < innerWidth * 0.45 && stick.id === null) {
        stick.id = t.identifier; stick.x0 = stick.x = t.clientX; stick.y0 = stick.y = t.clientY;
        knob.style.display = 'block'; knob.style.left = `${t.clientX}px`; knob.style.top = `${t.clientY}px`;
        knobIn.style.transform = 'translate(-50%,-50%)';
      } else if (look.id === null) { look.id = t.identifier; look.x = t.clientX; look.y = t.clientY; }
    }
    e.preventDefault();
  }, {passive: false});
  canvas.addEventListener('touchmove', (e) => {
    for (const t of e.changedTouches) {
      if (t.identifier === stick.id) {
        stick.x = t.clientX; stick.y = t.clientY;
        const dx = stick.x - stick.x0, dy = stick.y - stick.y0, l = Math.hypot(dx, dy), m = Math.min(l, 52);
        const k = l > 0 ? m / l : 0;
        knobIn.style.transform = `translate(calc(-50% + ${dx * k}px), calc(-50% + ${dy * k}px))`;
      } else if (t.identifier === look.id) {
        s.lookX += (t.clientX - look.x) * 0.0052;
        s.lookY += (t.clientY - look.y) * 0.0052;
        look.x = t.clientX; look.y = t.clientY;
      }
    }
    e.preventDefault();
  }, {passive: false});
  const end = (e) => {
    for (const t of e.changedTouches) {
      if (t.identifier === stick.id) { stick.id = null; knob.style.display = 'none'; }
      if (t.identifier === look.id) look.id = null;
    }
  };
  canvas.addEventListener('touchend', end);
  canvas.addEventListener('touchcancel', end);
  const hold = (id, on, off) => {
    const el = document.getElementById(id);
    if (!el) return;
    el.addEventListener('touchstart', (e) => { s.touch = true; e.preventDefault(); e.stopPropagation(); on(); }, {passive: false});
    el.addEventListener('touchend', (e) => { e.preventDefault(); off?.(); }, {passive: false});
    el.addEventListener('click', () => { if (!s.touch) { on(); off?.(); } });
  };
  hold('btnUse', () => { s.primary = true; s.primaryPressed = true; }, () => { s.primary = false; });
  hold('btnAct', () => { s.interact = true; });
  hold('btnAlt', () => { s.alt = true; });
  hold('btnTool', () => { s.tool = 'toggle'; });
  hold('btnJournal', () => { s.journal = true; });

  function poll() {
    let x = 0, y = 0;
    if (stick.id !== null) {
      const dx = stick.x - stick.x0, dy = stick.y - stick.y0;
      const l = Math.hypot(dx, dy);
      if (l > 6) { const k = Math.min(1, l / 52) / l; x = dx * k; y = -dy * k; }
      s.sprint = Math.hypot(x, y) > 0.97 && l > 70;
    } else {
      if (s.keys.has('KeyW') || s.keys.has('ArrowUp')) y += 1;
      if (s.keys.has('KeyS') || s.keys.has('ArrowDown')) y -= 1;
      if (s.keys.has('KeyD') || s.keys.has('ArrowRight')) x += 1;
      if (s.keys.has('KeyA') || s.keys.has('ArrowLeft')) x -= 1;
      s.sprint = s.keys.has('ShiftLeft') || s.keys.has('ShiftRight');
    }
    s.mx = x; s.my = y;
  }
  function consume() {
    const out = {lookX: s.lookX, lookY: s.lookY, primaryPressed: s.primaryPressed, interact: s.interact, alt: s.alt, tool: s.tool, journal: s.journal, escape: s.escape};
    s.lookX = s.lookY = 0; s.primaryPressed = s.interact = s.alt = s.journal = s.escape = false; s.tool = null;
    return out;
  }
  return {state: s, poll, consume};
}

// ------------------------------------------------------------------ viewmodels

function buildAxe() {
  const g = new THREE.Group();
  const ash = new THREE.MeshStandardMaterial({color: '#c9a273', roughness: 0.7});
  const steel = new THREE.MeshStandardMaterial({color: '#6f7377', roughness: 0.45, metalness: 0.75});
  const edge = new THREE.MeshStandardMaterial({color: '#d9dde0', roughness: 0.25, metalness: 0.9});
  const leather = new THREE.MeshStandardMaterial({color: '#4a2e1e', roughness: 0.85});
  const brass = new THREE.MeshStandardMaterial({color: '#b08a42', roughness: 0.4, metalness: 0.8});
  // Haft with a gentle swell toward the knob.
  const pts = [];
  for (let i = 0; i <= 12; i++) {
    const y = i / 12 * 0.82;
    const r = 0.017 + 0.005 * Math.sin(i / 12 * Math.PI) + (i < 1 ? 0.008 : 0);
    pts.push(new THREE.Vector2(r, y));
  }
  const haft = new THREE.Mesh(new THREE.LatheGeometry(pts, 10), ash);
  haft.position.y = -0.62;
  g.add(haft);
  const wrap = new THREE.Mesh(new THREE.CylinderGeometry(0.023, 0.023, 0.16, 10), leather);
  wrap.position.y = -0.48;
  g.add(wrap);
  const ring = new THREE.Mesh(new THREE.CylinderGeometry(0.024, 0.024, 0.02, 10), brass);
  ring.position.y = -0.39;
  g.add(ring);
  // Single-bit felling head, extruded profile.
  const sh = new THREE.Shape();
  sh.moveTo(-0.045, -0.035); sh.lineTo(0.03, -0.04); sh.quadraticCurveTo(0.09, -0.05, 0.135, -0.085);
  sh.lineTo(0.15, 0.055); sh.quadraticCurveTo(0.09, 0.03, 0.03, 0.04); sh.lineTo(-0.045, 0.035); sh.closePath();
  const head = new THREE.Mesh(new THREE.ExtrudeGeometry(sh, {depth: 0.034, bevelEnabled: true, bevelSize: 0.006, bevelThickness: 0.006, bevelSegments: 1}), steel);
  head.geometry.translate(0, 0, -0.017);
  head.rotation.y = Math.PI / 2;
  head.position.y = 0.16;
  g.add(head);
  const bit = new THREE.Mesh(new THREE.BoxGeometry(0.008, 0.15, 0.03), edge);
  bit.position.set(0, 0.145, -0.143);
  bit.rotation.x = 0.1;
  g.add(bit);
  g.traverse((o) => { if (o.isMesh) { o.castShadow = false; o.renderOrder = 10; } });
  return g;
}

function buildSapling() {
  const g = new THREE.Group();
  const ball = new THREE.Mesh(new THREE.IcosahedronGeometry(0.09, 1), new THREE.MeshStandardMaterial({color: '#8c7350', roughness: 1, flatShading: true}));
  ball.scale.y = 0.8;
  g.add(ball);
  const leaf = new THREE.MeshStandardMaterial({color: '#3d5c38', roughness: 0.9, flatShading: true});
  for (let i = 0; i < 4; i++) {
    const c = new THREE.Mesh(new THREE.ConeGeometry(0.11 - i * 0.022, 0.12, 7), leaf);
    c.position.y = 0.1 + i * 0.07;
    g.add(c);
  }
  const twine = new THREE.Mesh(new THREE.TorusGeometry(0.085, 0.006, 4, 16), new THREE.MeshStandardMaterial({color: '#d8c08a'}));
  twine.rotation.x = Math.PI / 2; twine.position.y = 0.02;
  g.add(twine);
  return g;
}

function buildShoulderLog() {
  const geo = new THREE.CylinderGeometry(0.2, 0.22, 1.6, 9);
  geo.rotateX(Math.PI / 2);
  const m = new THREE.Mesh(geo, [new THREE.MeshStandardMaterial({color: '#5a3c2a', roughness: 1, flatShading: true}),
    new THREE.MeshStandardMaterial({color: '#d4ad80', roughness: 0.9}), new THREE.MeshStandardMaterial({color: '#d4ad80', roughness: 0.9})]);
  return m;
}

// ------------------------------------------------------------------ player

export function createPlayer(camera, {colliders, forest, events, audio}) {
  const p = {
    pos: new THREE.Vector3(), vel: new THREE.Vector3(), yaw: 0, pitch: 0, tool: 'axe', carrying: 0, wading: false,
    swingT: -1, swingHit: false, bob: 0, stepDist: 0, shake: 0, mode: 'walk', groundY: 0,
  };
  const view = new THREE.Group();
  camera.add(view);
  const axe = buildAxe();
  const axeRig = new THREE.Group();
  axeRig.add(axe);
  view.add(axeRig);
  const sapling = buildSapling();
  sapling.position.set(0.25, -0.3, -0.5);
  view.add(sapling);
  const shoulder = new THREE.Group();
  const shoulderLogs = [buildShoulderLog(), buildShoulderLog(), buildShoulderLog(), buildShoulderLog()];
  shoulderLogs.forEach((m, i) => { m.position.set(0.42 + (i % 2) * 0.2, 0.02 + Math.floor(i / 2) * 0.22, -0.2 - (i % 2) * 0.05); shoulder.add(m); });
  view.add(shoulder);
  // A key light just for the hands so the axe reads at night too.
  const handLight = new THREE.PointLight('#ffe8c8', 0.0, 2.2, 2);
  handLight.position.set(0.3, 0.2, 0.2);
  view.add(handLight);

  // Swing keyframes: [t, pos, rot]
  const REST = {p: new THREE.Vector3(0.34, -0.36, -0.52), r: new THREE.Euler(0.15, -0.25, -0.35)};
  const KEYS = [
    [0.0, REST.p, REST.r],
    [0.2, new THREE.Vector3(0.42, -0.1, -0.35), new THREE.Euler(0.95, -0.4, -0.6)],
    [0.32, new THREE.Vector3(0.05, -0.36, -0.72), new THREE.Euler(-1.1, 0.25, 0.45)],
    [0.42, new THREE.Vector3(0.0, -0.4, -0.7), new THREE.Euler(-1.25, 0.3, 0.55)],
    [0.7, REST.p, REST.r],
  ];
  const CONTACT = 0.31, SWING = 0.7;
  const tp = new THREE.Vector3(), te = new THREE.Euler(), qa = new THREE.Quaternion(), qb = new THREE.Quaternion();
  function swingPose(t) {
    let i = 0;
    while (i < KEYS.length - 2 && KEYS[i + 1][0] < t) i++;
    const [t0, p0, r0] = KEYS[i], [t1, p1, r1] = KEYS[i + 1];
    let u = Math.min(1, Math.max(0, (t - t0) / (t1 - t0)));
    u = i === 1 ? u * u * u : u * u * (3 - 2 * u);
    tp.lerpVectors(p0, p1, u);
    qa.setFromEuler(r0); qb.setFromEuler(r1); qa.slerp(qb, u);
    axeRig.position.copy(tp);
    axeRig.quaternion.copy(qa);
  }
  swingPose(0);

  const fwd = new THREE.Vector3(), right = new THREE.Vector3(), nrm = new THREE.Vector3();
  const near = [];

  function collide() {
    // Trees and stumps: circles.
    forest.near(p.pos.x, p.pos.z, 3, near);
    for (const t of near) {
      if (t.state === 'falling' || t.state === 'fallen' || t.state === 'gone') {
        if (!t.stumpR) continue;
      }
      const r = (t.stumpR || trunkRadius(SPECIES[t.species], t.H, t.radius, 0.5)) + 0.32;
      const dx = p.pos.x - t.x, dz = p.pos.z - t.z, d = Math.hypot(dx, dz);
      if (d < r && d > 1e-4) { p.pos.x = t.x + dx / d * r; p.pos.z = t.z + dz / d * r; }
    }
    for (const c of colliders) {
      if (c.r) {
        const dx = p.pos.x - c.c.x, dz = p.pos.z - c.c.z, d = Math.hypot(dx, dz);
        if (c.enabled !== false && d < c.r && d > 1e-4) { p.pos.x = c.c.x + dx / d * c.r; p.pos.z = c.c.z + dz / d * c.r; }
        continue;
      }
      // Oriented box, pushed out along the shallowest axis.
      const cs = Math.cos(c.yaw), sn = Math.sin(c.yaw);
      const dx = p.pos.x - c.c.x, dz = p.pos.z - c.c.z;
      const lx = dx * cs - dz * sn, lz = dx * sn + dz * cs;
      const hx = c.hx + 0.3, hz = c.hz + 0.3;
      if (Math.abs(lx) < hx && Math.abs(lz) < hz) {
        const ox = hx - Math.abs(lx), oz = hz - Math.abs(lz);
        let nx = lx, nz = lz;
        if (ox < oz) nx = Math.sign(lx) * hx; else nz = Math.sign(lz) * hz;
        p.pos.x = c.c.x + nx * cs + nz * sn;
        p.pos.z = c.c.z - nx * sn + nz * cs;
      }
    }
    // Valley edge and deep water.
    const vx = p.pos.x - VALLEY_CENTRE.x, vz = p.pos.z - VALLEY_CENTRE.y, vr = Math.hypot(vx, vz);
    if (vr > 226) { p.pos.x = VALLEY_CENTRE.x + vx / vr * 226; p.pos.z = VALLEY_CENTRE.y + vz / vr * 226; }
  }

  function update(dt, inp, input, {mounted = false} = {}) {
    p.yaw -= inp.lookX;
    p.pitch = Math.max(-1.45, Math.min(1.45, p.pitch - inp.lookY));
    if (mounted) { camera.rotation.set(p.pitch, p.yaw, 0, 'YXZ'); view.visible = false; return; }
    view.visible = true;
    const s = input.state;
    fwd.set(-Math.sin(p.yaw), 0, -Math.cos(p.yaw));
    right.set(-fwd.z, 0, fwd.x);
    const load = p.carrying > 0 ? 0.78 - p.carrying * 0.04 : 1;
    const speed = (s.sprint ? 6.2 : 3.7) * load * (p.wading ? 0.55 : 1);
    const want = new THREE.Vector3().addScaledVector(fwd, s.my).addScaledVector(right, s.mx);
    if (want.lengthSq() > 1) want.normalize();
    want.multiplyScalar(speed);
    const k = 1 - Math.exp(-dt * (want.lengthSq() > 0 ? 9 : 7));
    p.vel.lerp(want, k);
    const prev = p.pos.clone();
    // Too steep to climb? Slide back.
    const nx = p.pos.x + p.vel.x * dt, nz = p.pos.z + p.vel.z * dt;
    normalAt(nx, nz, nrm);
    const climbing = heightAt(nx, nz) > heightAt(p.pos.x, p.pos.z);
    if (!(nrm.y < 0.66 && climbing)) { p.pos.x = nx; p.pos.z = nz; }
    collide();
    // Deep lake water stops you.
    if (heightAt(p.pos.x, p.pos.z) < WATER_Y - 0.95) { p.pos.x = prev.x; p.pos.z = prev.z; }
    const g = heightAt(p.pos.x, p.pos.z);
    const c = creek.nearest(p.pos.x, p.pos.z);
    p.wading = (c.d < c.width * 0.5 + 0.4 && g < c.water) || g < WATER_Y;
    const floorY = p.onDeck ? Math.max(g, p.onDeck) : g;
    p.groundY += (floorY - p.groundY) * (1 - Math.exp(-dt * 14));
    p.pos.y = p.groundY;
    const moved = Math.hypot(p.pos.x - prev.x, p.pos.z - prev.z);
    p.bob += moved * 2.1;
    p.stepDist += moved;
    if (p.stepDist > (s.sprint ? 1.35 : 1.05)) { p.stepDist = 0; audio.step(p.wading ? 'water' : p.onDeck ? 'wood' : 'duff'); }
    const bobY = Math.sin(p.bob * 2) * 0.035 * Math.min(1, moved / dt / 3);
    camera.position.set(p.pos.x, p.pos.y + EYE + bobY - (p.carrying ? 0.05 : 0), p.pos.z);
    p.shake *= Math.exp(-dt * 6);
    const sh = p.shake * 0.02;
    camera.rotation.set(p.pitch + (Math.random() - 0.5) * sh, p.yaw + (Math.random() - 0.5) * sh, Math.sin(p.bob) * 0.004, 'YXZ');

    // Hands.
    const carrying = p.carrying > 0;
    axeRig.visible = p.tool === 'axe' && !carrying;
    sapling.visible = p.tool === 'seed' && !carrying;
    shoulder.visible = carrying;
    shoulderLogs.forEach((m, i) => { m.visible = i < p.carrying; });
    shoulder.position.set(0, Math.sin(p.bob * 2) * 0.02, 0);
    shoulder.rotation.z = Math.sin(p.bob) * 0.03;
    if (p.swingT >= 0) {
      p.swingT += dt;
      swingPose(p.swingT);
      if (!p.swingHit && p.swingT >= CONTACT) { p.swingHit = true; events.emit('axe_contact', {}); }
      if (p.swingT >= SWING) p.swingT = -1;
    } else {
      swingPose(0);
      axeRig.position.y += Math.sin(p.bob * 2) * 0.012 + Math.sin(performance.now() * 0.0012) * 0.004;
      axeRig.position.x += Math.cos(p.bob) * 0.008;
    }
    sapling.position.y = -0.3 + Math.sin(p.bob * 2) * 0.012;
  }

  function swing() {
    if (p.swingT >= 0 && p.swingT < SWING - 0.12) return false;
    p.swingT = 0; p.swingHit = false;
    return true;
  }

  // Bounce the axe off on contact.
  function recoil(strength = 1) {
    if (p.swingT >= CONTACT) p.swingT = Math.max(p.swingT, 0.42 + 0.05 * (1 - strength));
    p.shake = Math.max(p.shake, strength);
  }

  return {p, update, swing, recoil, view, handLight,
    forward(out = new THREE.Vector3()) { return camera.getWorldDirection(out); }};
}
