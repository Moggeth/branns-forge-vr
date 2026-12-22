// Pooled ambient and impact particles: needle and leaf bursts that flutter
// down, soft dust puffs, drifting motes in shafts of light, and fireflies.
import * as THREE from 'three';
import {heightAt} from './world.js';

export function createFx(scene, {mobile = false} = {}) {
  const group = new THREE.Group();
  group.name = 'Fx';
  scene.add(group);

  // ---------- leaves / needles
  const MAXL = mobile ? 260 : 520;
  const leafGeo = new THREE.PlaneGeometry(0.11, 0.07);
  const leafMat = new THREE.MeshStandardMaterial({side: THREE.DoubleSide, roughness: 0.8});
  const leaves = new THREE.InstancedMesh(leafGeo, leafMat, MAXL);
  leaves.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  leaves.frustumCulled = false;
  leaves.count = 0;
  group.add(leaves);
  const L = Array.from({length: MAXL}, () => ({p: new THREE.Vector3(), v: new THREE.Vector3(), r: new THREE.Euler(), w: new THREE.Vector3(), life: 0, max: 1, alive: false}));
  let lNext = 0;
  const col = new THREE.Color();
  for (let i = 0; i < MAXL; i++) leaves.setColorAt(i, col.set('#557040'));

  function burst(point, {count = 40, colors = ['#3e5a34'], spread = 2.5, up = 1.5, life = 4} = {}) {
    for (let k = 0; k < count; k++) {
      const i = lNext; lNext = (lNext + 1) % MAXL;
      const P = L[i];
      P.alive = true; P.life = 0; P.max = life * (0.6 + Math.random() * 0.8);
      P.p.set(point.x + (Math.random() - 0.5) * spread, point.y + (Math.random() - 0.3) * spread, point.z + (Math.random() - 0.5) * spread);
      P.v.set((Math.random() - 0.5) * 3, Math.random() * up + 0.5, (Math.random() - 0.5) * 3);
      P.r.set(Math.random() * 6, Math.random() * 6, Math.random() * 6);
      P.w.set((Math.random() - 0.5) * 8, (Math.random() - 0.5) * 8, (Math.random() - 0.5) * 8);
      leaves.setColorAt(i, col.set(colors[k % colors.length]).offsetHSL(0, 0, (Math.random() - 0.5) * 0.12));
    }
    leaves.instanceColor.needsUpdate = true;
  }

  // ---------- dust puffs
  const MAXD = 48;
  const dustMat = new THREE.MeshStandardMaterial({color: 0xcdb79a, roughness: 1, transparent: true, opacity: 0.3, depthWrite: false});
  const dust = new THREE.InstancedMesh(new THREE.IcosahedronGeometry(1, 1), dustMat, MAXD);
  dust.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  dust.frustumCulled = false;
  dust.count = MAXD;
  group.add(dust);
  const D = Array.from({length: MAXD}, () => ({p: new THREE.Vector3(), v: new THREE.Vector3(), s: 1, life: 0, max: 1, alive: false}));
  let dNext = 0;
  function puff(point, {count = 6, size = 1.2, speed = 1.5, life = 2.2} = {}) {
    for (let k = 0; k < count; k++) {
      const P = D[dNext]; dNext = (dNext + 1) % MAXD;
      P.alive = true; P.life = 0; P.max = life * (0.7 + Math.random() * 0.6);
      P.s = size * (0.6 + Math.random() * 0.8);
      P.p.set(point.x + (Math.random() - 0.5) * size * 2, point.y + Math.random() * 0.4, point.z + (Math.random() - 0.5) * size * 2);
      P.v.set((Math.random() - 0.5) * speed, Math.random() * speed * 0.5 + 0.2, (Math.random() - 0.5) * speed);
    }
  }

  // ---------- motes and fireflies around the player
  const MAXM = mobile ? 70 : 140;
  const moteGeo = new THREE.BufferGeometry();
  const motePos = new Float32Array(MAXM * 3);
  const moteSeed = new Float32Array(MAXM);
  for (let i = 0; i < MAXM; i++) { moteSeed[i] = Math.random() * 100; }
  moteGeo.setAttribute('position', new THREE.BufferAttribute(motePos, 3));
  moteGeo.setAttribute('seed', new THREE.BufferAttribute(moteSeed, 1));
  const moteMat = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    uniforms: {uDay: {value: 1}, uNight: {value: 0}, uTime: {value: 0}, uPx: {value: 600}},
    vertexShader: `attribute float seed; uniform float uTime; uniform float uPx; varying float vA; varying float vF;
      void main(){ vec4 mv = modelViewMatrix * vec4(position, 1.0); gl_Position = projectionMatrix * mv;
        float tw = 0.5 + 0.5 * sin(uTime * (1.5 + fract(seed) * 2.0) + seed * 7.0);
        vA = tw; vF = fract(seed * 3.7);
        gl_PointSize = clamp(uPx * (vF > 0.6 ? 0.09 : 0.045) / -mv.z, 1.0, 24.0); }`,
    fragmentShader: `uniform float uDay; uniform float uNight; varying float vA; varying float vF;
      void main(){ vec2 c = gl_PointCoord - 0.5; float d = length(c); float a = smoothstep(0.5, 0.0, d);
        vec3 day = vec3(1.0, 0.92, 0.75) * 0.22 * uDay;
        vec3 fly = vec3(0.85, 1.0, 0.45) * pow(vA, 3.0) * 1.3 * uNight * step(0.6, vF);
        gl_FragColor = vec4(day + fly, a * (0.5 + 0.5 * vA)); }`,
  });
  const motes = new THREE.Points(moteGeo, moteMat);
  motes.frustumCulled = false;
  group.add(motes);
  const moteHome = Array.from({length: MAXM}, () => new THREE.Vector3(1e9, 0, 0));

  const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), s = new THREE.Vector3(), zero = new THREE.Vector3(0, 0, 0);
  let time = 0;

  function update(dt, camPos, sky) {
    time += dt;
    // leaves
    let n = 0;
    for (let i = 0; i < MAXL; i++) {
      const P = L[i];
      if (!P.alive) { leaves.setMatrixAt(i, m4.makeScale(0, 0, 0)); continue; }
      P.life += dt;
      if (P.life > P.max) { P.alive = false; leaves.setMatrixAt(i, m4.makeScale(0, 0, 0)); continue; }
      P.v.y -= 2.2 * dt;
      P.v.multiplyScalar(1 - 2.4 * dt);
      P.v.x += Math.sin(time * 3 + i) * 0.8 * dt;
      P.p.addScaledVector(P.v, dt);
      const g = heightAt(P.p.x, P.p.z) + 0.03;
      if (P.p.y < g) { P.p.y = g; P.v.set(0, 0, 0); P.w.multiplyScalar(0.9); }
      P.r.x += P.w.x * dt; P.r.y += P.w.y * dt; P.r.z += P.w.z * dt;
      q.setFromEuler(P.r);
      const k = Math.min(1, (P.max - P.life) * 2);
      leaves.setMatrixAt(i, m4.compose(P.p, q, s.setScalar(k)));
      n = i + 1;
    }
    leaves.count = Math.max(n, 1);
    leaves.instanceMatrix.needsUpdate = true;
    // dust
    for (let i = 0; i < MAXD; i++) {
      const P = D[i];
      if (!P.alive) { dust.setMatrixAt(i, m4.makeScale(0, 0, 0)); continue; }
      P.life += dt;
      if (P.life > P.max) { P.alive = false; dust.setMatrixAt(i, m4.makeScale(0, 0, 0)); continue; }
      P.v.multiplyScalar(1 - 1.6 * dt);
      P.p.addScaledVector(P.v, dt);
      const u = P.life / P.max;
      dust.setMatrixAt(i, m4.compose(P.p, q.identity(), s.setScalar(P.s * (0.5 + u * 1.4) * (1 - u * 0.3))));
    }
    dust.instanceMatrix.needsUpdate = true;
    dustMat.color.copy(sky.fog).lerp(new THREE.Color(0xcdb79a), 0.6);
    // motes: kept in a loose cloud around the camera
    for (let i = 0; i < MAXM; i++) {
      const h = moteHome[i];
      if (h.distanceToSquared(camPos) > 26 * 26) {
        h.set(camPos.x + (Math.random() - 0.5) * 40, 0, camPos.z + (Math.random() - 0.5) * 40);
        h.y = heightAt(h.x, h.z) + 0.4 + Math.random() * 3.5;
      }
      const sd = moteSeed[i];
      motePos[i * 3] = h.x + Math.sin(time * 0.3 + sd) * 0.8;
      motePos[i * 3 + 1] = h.y + Math.sin(time * 0.5 + sd * 2) * 0.4;
      motePos[i * 3 + 2] = h.z + Math.cos(time * 0.27 + sd) * 0.8;
    }
    moteGeo.attributes.position.needsUpdate = true;
    moteMat.uniforms.uTime.value = time;
    moteMat.uniforms.uNight.value = sky.night;
    moteMat.uniforms.uDay.value = (1 - sky.night) * Math.max(0, Math.min(1, sky.sunI / 2));
  }

  function setPixelScale(px) { moteMat.uniforms.uPx.value = px; }

  return {group, burst, puff, update, setPixelScale};
}
