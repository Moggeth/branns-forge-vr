// Logs: bucked from a fallen tree, shouldered, rolled into the creek, and
// carried by the water down to the boom on the lake, where they wait for the
// mill's tow.
import * as THREE from 'three';
import {heightAt, creek, BOOM, WATER_Y} from './world.js';
import {SPECIES, trunkRadius, barkMaterial} from './trees.js';
import {ringTexture} from './rings.js';
import {clamp, lerp} from './noise.js';

const LOG_LEN = 4.2;
const RAFT_COLS = 3, RAFT_ROWS = 12;

export function createLogs(scene, events) {
  const group = new THREE.Group();
  group.name = 'Logs';
  scene.add(group);
  const logs = [];
  const raft = new Array(RAFT_COLS * RAFT_ROWS).fill(null);
  const tmp = new THREE.Vector3(), q = new THREE.Quaternion(), e = new THREE.Euler(0, 0, 0, 'YXZ');

  function makeMesh(tree, r0, r1, len) {
    const geo = new THREE.CylinderGeometry(r1, r0, len, 10, 1);
    geo.rotateZ(-Math.PI / 2);     // axis along +X (r0 end at -X)
    const cap = new THREE.MeshStandardMaterial({map: ringTexture(tree), roughness: 0.85});
    const m = new THREE.Mesh(geo, [barkMaterial(tree.species), cap, cap]);
    m.castShadow = true; m.receiveShadow = true;
    return m;
  }

  // Lay logs along the fallen trunk.
  function buck(fall) {
    const t = fall.t;
    const spec = SPECIES[t.species];
    const usable = t.H * (t.species === 'birch' ? 0.62 : 0.72) - t.cutY;
    const n = Math.max(1, Math.min(6, Math.floor(usable / (LOG_LEN + 0.2))));
    const out = [];
    for (let i = 0; i < n; i++) {
      const y0 = t.cutY + 0.3 + i * (LOG_LEN + 0.25);
      const y1 = y0 + LOG_LEN;
      const r0 = trunkRadius(spec, t.H, t.radius, y0), r1 = trunkRadius(spec, t.H, t.radius, y1);
      const mid = fall.pointAlong(((y0 + y1) / 2 - t.cutY) / fall.L, new THREE.Vector3());
      const mesh = makeMesh(t, r0, r1, LOG_LEN);
      const log = {tree: t, species: t.species, mesh, r: (r0 + r1) / 2, len: LOG_LEN, state: 'ground',
        pos: mid.clone(), yaw: Math.atan2(-fall.dir.z, fall.dir.x), roll: 0, settle: 0, startY: mid.y,
        s: 0, off: 0, bob: Math.random() * 10, spin: 0, slot: -1, fade: 1, value: spec.value};
      group.add(mesh);
      logs.push(log);
      out.push(log);
    }
    return out;
  }

  function nearest(p, maxD = 2.6) {
    let best = null, bd = maxD;
    for (const l of logs) {
      if (l.state !== 'ground') continue;
      // Distance to the log's axis segment in XZ.
      const ax = Math.cos(l.yaw), az = -Math.sin(l.yaw);
      const dx = p.x - l.pos.x, dz = p.z - l.pos.z;
      const u = clamp(dx * ax + dz * az, -l.len / 2, l.len / 2);
      const d = Math.hypot(dx - ax * u, dz - az * u) - l.r;
      if (d < bd) { bd = d; best = l; }
    }
    return best;
  }

  function pickUp(log) {
    log.state = 'carried';
    log.mesh.visible = false;
  }

  // Put carried logs into the water. Into the creek they ride the current;
  // straight into the lake beside the boom they are poled into the raft.
  function launch(log, at) {
    const c = creek.nearest(at.x, at.z);
    log.mesh.visible = true;
    log.state = 'water';
    log.s = c.s;
    log.off = clamp((at.x - c.x) * -c.dz + (at.z - c.z) * c.dx, -1.5, 1.5);
    log.pos.set(c.x, c.water, c.z);
    log.yaw = Math.atan2(-c.dz, c.dx) + (Math.random() - 0.5) * 0.8;
    log.spin = (Math.random() - 0.5) * 0.3;
  }

  function toRaft(log) {
    let slot = raft.indexOf(null);
    // A full pen never swallows a log: the mill's tug clears it first.
    if (slot < 0) { towRaft(); events.emit('raft_full', {}); slot = 0; }
    raft[slot] = log;
    log.slot = slot;
    log.state = 'boom';
    const col = slot % RAFT_COLS, row = Math.floor(slot / RAFT_COLS);
    log.target = new THREE.Vector3(BOOM.x + 2.2 + col * 4.6 - 4.6, WATER_Y, BOOM.z + 3.2 + row * 0.95 + (col % 2) * 0.4);
    events.emit('log_boomed', {log});
  }

  // The mill's tow takes the whole raft away down the lake.
  function towRaft() {
    const leaving = [];
    for (let i = 0; i < raft.length; i++) {
      const l = raft[i];
      if (!l) continue;
      raft[i] = null;
      l.state = 'towed';
      l.towT = 0;
      leaving.push(l);
    }
    return leaving.length;
  }

  function raftCount() { return raft.filter(Boolean).length; }

  function update(dt, time) {
    for (let i = logs.length - 1; i >= 0; i--) {
      const l = logs[i];
      if (l.state === 'ground') {
        // A short settle: drop onto the ground and roll a quarter turn.
        if (l.settle < 1) {
          l.settle = Math.min(1, l.settle + dt * 1.6);
          l.roll += dt * 2.5 * (1 - l.settle);
        }
        const ax = Math.cos(l.yaw), az = -Math.sin(l.yaw);
        const ha = heightAt(l.pos.x - ax * l.len * 0.45, l.pos.z - az * l.len * 0.45);
        const hb = heightAt(l.pos.x + ax * l.len * 0.45, l.pos.z + az * l.len * 0.45);
        const rest = (ha + hb) / 2 + l.r * 0.92;
        l.pos.y = lerp(l.startY, rest, l.settle * l.settle);
        e.set(0, l.yaw, Math.atan2(hb - ha, l.len * 0.9) * l.settle);
        l.mesh.quaternion.setFromEuler(e);
        l.mesh.rotateX(l.roll);
        l.mesh.position.copy(l.pos);
      } else if (l.state === 'water') {
        const p = creek.at(l.s);
        const next = creek.at(l.s + 2);
        const slope = Math.max(0, p.water - next.water);
        const v = 1.3 + slope * 3.2;
        l.s += v * dt;
        l.off *= 1 - 0.4 * dt;
        l.bob += dt;
        const target = Math.atan2(-p.dz, p.dx) + Math.sin(l.bob * 0.4) * 0.35;
        let dy = target - l.yaw;
        dy = Math.atan2(Math.sin(dy), Math.cos(dy));
        l.yaw += dy * Math.min(1, dt * 0.8) + l.spin * dt;
        l.pos.set(p.x - p.dz * l.off, p.water - l.r * 0.35 + Math.sin(l.bob * 2.1) * 0.04, p.z + p.dx * l.off);
        e.set(Math.sin(l.bob * 1.7) * 0.03, l.yaw, Math.sin(l.bob * 1.3) * 0.04);
        l.mesh.quaternion.setFromEuler(e);
        l.mesh.rotateX(l.bob * 0.6);
        l.mesh.position.copy(l.pos);
        if (l.s >= creek.total - 1.5) toRaft(l);
      } else if (l.state === 'boom') {
        l.bob += dt;
        l.pos.lerp(l.target, Math.min(1, dt * 0.7));
        l.yaw += (0 - l.yaw) * Math.min(1, dt * 0.8);
        l.mesh.position.set(l.pos.x, WATER_Y - l.r * 0.3 + Math.sin(l.bob * 1.4 + l.slot) * 0.035, l.pos.z);
        e.set(Math.sin(l.bob * 1.1 + l.slot) * 0.02, l.yaw, Math.sin(l.bob * 0.9 + l.slot) * 0.03);
        l.mesh.quaternion.setFromEuler(e);
      } else if (l.state === 'towed') {
        l.towT += dt;
        l.bob += dt;
        const k = Math.min(1, l.towT / 40);
        l.mesh.position.x += dt * (1.2 + k * 2.4) * 0.6;
        l.mesh.position.z += dt * (1.2 + k * 2.4);
        l.mesh.position.y = WATER_Y - l.r * 0.3 + Math.sin(l.bob * 1.4) * 0.035;
        if (l.towT > 60) { l.state = 'gone'; }
      }
      if (l.state === 'gone') {
        l.mesh.removeFromParent();
        l.mesh.geometry.dispose();
        logs.splice(i, 1);
      }
    }
  }

  return {group, logs, buck, nearest, pickUp, launch, toRaft, towRaft, raftCount, update, makeMesh};
}
