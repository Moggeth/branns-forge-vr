// The homestead: a log cabin with a porch and workbench, the chopping block,
// the boom on the lake where logs gather for the mill, and smoke from the
// chimney when the stove is lit.
import * as THREE from 'three';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';
import {CABIN, CABIN_YAW, BOOM, WATER_Y, heightAt} from './world.js';

const W = 7.2, D = 5.6, WALL = 2.7, LOGR = 0.17;

function logGeo(len, r = LOGR, seg = 8) {
  const g = new THREE.CylinderGeometry(r, r * 1.04, len, seg, 1);
  g.rotateZ(Math.PI / 2);
  return g;
}

export function buildHomestead(scene, uniforms) {
  const root = new THREE.Group();
  root.name = 'Homestead';
  root.position.copy(CABIN);
  root.rotation.y = CABIN_YAW;
  scene.add(root);

  const wood = new THREE.MeshStandardMaterial({color: '#8a5a3a', roughness: 0.92, flatShading: true});
  const woodDark = new THREE.MeshStandardMaterial({color: '#5a3b28', roughness: 0.95, flatShading: true});
  const shake = new THREE.MeshStandardMaterial({color: '#6b5444', roughness: 1, flatShading: true});
  const stone = new THREE.MeshStandardMaterial({color: '#7b7672', roughness: 1, flatShading: true});
  const iron = new THREE.MeshStandardMaterial({color: '#3a3836', roughness: 0.6, metalness: 0.5});
  const glow = new THREE.MeshStandardMaterial({color: '#2a2a2a', emissive: new THREE.Color('#ffb060'), emissiveIntensity: 0, roughness: 0.4});

  const walls = [], darks = [], roofs = [], stones = [];
  const put = (arr, g, x, y, z, ry = 0) => { if (ry) g.rotateY(ry); g.translate(x, y, z); arr.push(g); };

  // Log walls, notched at the corners (logs overhang).
  const courses = Math.round(WALL / (LOGR * 1.85));
  for (let i = 0; i < courses; i++) {
    const y = LOGR + i * LOGR * 1.85;
    const off = i % 2 ? 0 : LOGR;
    // Back wall and side walls: solid.
    put(walls, logGeo(W + 0.7), 0, y + off * 0.0, -D / 2, 0);
    if (i % 2) { put(walls, logGeo(D + 0.7), -W / 2, y, 0, Math.PI / 2); put(walls, logGeo(D + 0.7), W / 2, y, 0, Math.PI / 2); }
    else { put(walls, logGeo(D + 0.7), -W / 2, y + LOGR * 0.9, 0, Math.PI / 2); put(walls, logGeo(D + 0.7), W / 2, y + LOGR * 0.9, 0, Math.PI / 2); }
    // Front wall: a door gap at left of centre and a window to the right.
    const doorL = -1.6, doorR = -0.45, winL = 1.0, winR = 2.4;
    const inDoor = y < 2.05, inWin = y > 0.95 && y < 1.95;
    const segs = [];
    let x0 = -W / 2 - 0.35;
    const cuts = [];
    if (inDoor) cuts.push([doorL, doorR]);
    if (inWin) cuts.push([winL, winR]);
    for (const [a, b] of cuts) { segs.push([x0, a]); x0 = b; }
    segs.push([x0, W / 2 + 0.35]);
    for (const [a, b] of segs) if (b - a > 0.1) put(walls, logGeo(b - a), (a + b) / 2, y, D / 2, 0);
  }
  // Door, frame and window.
  const door = new THREE.BoxGeometry(1.1, 2.0, 0.08);
  put(darks, door, -1.025, 1.0, D / 2 - 0.02);
  for (const x of [-1.62, -0.43]) put(darks, new THREE.BoxGeometry(0.12, 2.15, 0.3), x, 1.07, D / 2);
  put(darks, new THREE.BoxGeometry(1.35, 0.12, 0.3), -1.025, 2.12, D / 2);
  const pane = new THREE.Mesh(new THREE.PlaneGeometry(1.35, 0.95), glow);
  pane.position.set(1.7, 1.45, D / 2 - 0.05);
  root.add(pane);
  for (const x of [0.98, 2.42]) put(darks, new THREE.BoxGeometry(0.1, 1.1, 0.26), x, 1.45, D / 2);
  for (const y of [0.92, 1.98]) put(darks, new THREE.BoxGeometry(1.55, 0.1, 0.3), 1.7, y, D / 2);
  put(darks, new THREE.BoxGeometry(0.06, 0.95, 0.05), 1.7, 1.45, D / 2 + 0.02);
  put(darks, new THREE.BoxGeometry(1.35, 0.06, 0.05), 1.7, 1.45, D / 2 + 0.02);

  // Gables and roof.
  const ridgeY = WALL + 1.9;
  for (const z of [-D / 2, D / 2]) {
    const sh = new THREE.Shape();
    sh.moveTo(-W / 2 - 0.1, 0); sh.lineTo(W / 2 + 0.1, 0); sh.lineTo(0, ridgeY - WALL); sh.closePath();
    const g = new THREE.ExtrudeGeometry(sh, {depth: 0.18, bevelEnabled: false});
    g.translate(0, WALL, z - 0.09);
    walls.push(g);
  }
  const slope = Math.atan2(ridgeY - WALL + 0.5, W / 2 + 0.9);
  const roofLen = Math.hypot(W / 2 + 0.9, ridgeY - WALL + 0.5);
  for (const side of [-1, 1]) {
    // Rows of cedar shakes, slightly ragged.
    for (let r = 0; r < 9; r++) {
      const g = new THREE.BoxGeometry(roofLen / 9 + 0.12, 0.09, D + 2.6);
      const u = (r + 0.5) / 9;
      const x = side * (W / 2 + 0.9) * (1 - u) + side * 0.0;
      const y = WALL - 0.5 + (ridgeY - WALL + 0.5) * u + 0.12;
      g.rotateZ(side * -slope);
      g.translate(x, y + (r % 2) * 0.02, 0.9);
      roofs.push(g);
    }
  }
  put(darks, logGeo(D + 2.8, 0.14), 0, ridgeY + 0.12, 0.9, Math.PI / 2);
  // Porch: deck, posts, beam.
  put(darks, new THREE.BoxGeometry(W + 0.6, 0.16, 2.4), 0, 0.12, D / 2 + 1.25);
  for (const x of [-W / 2 + 0.1, -0.2, W / 2 - 0.1]) put(walls, new THREE.CylinderGeometry(0.12, 0.13, WALL - 0.1, 7), x, (WALL - 0.1) / 2 + 0.1, D / 2 + 2.25);
  put(walls, logGeo(W + 0.6, 0.15), 0, WALL - 0.05, D / 2 + 2.25);
  // Stone chimney on the west gable.
  for (let i = 0; i < 16; i++) {
    const g = new THREE.BoxGeometry(1.2 - (i > 9 ? 0.35 : 0), 0.42, 1.0 - (i > 9 ? 0.25 : 0));
    g.rotateY((i % 3) * 0.05);
    put(stones, g, -W / 2 - 0.55, 0.21 + i * 0.42, -0.6);
  }
  const chimneyTop = new THREE.Vector3(-W / 2 - 0.55, 16 * 0.42 + 0.2, -0.6);

  // Workbench under the porch, east end.
  put(darks, new THREE.BoxGeometry(1.8, 0.1, 0.7), 2.4, 0.95, D / 2 + 0.6);
  for (const [x, z] of [[1.6, 0.35], [3.2, 0.35], [1.6, 0.85], [3.2, 0.85]]) put(darks, new THREE.BoxGeometry(0.09, 0.9, 0.09), x, 0.5, D / 2 + z);
  const vise = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.16, 0.18), iron);
  vise.position.set(3.05, 1.08, D / 2 + 0.6);
  root.add(vise);
  // Chopping block with a split round and a firewood stack against the east wall.
  const block = new THREE.CylinderGeometry(0.42, 0.46, 0.6, 10);
  put(walls, block, 4.6, 0.3, D / 2 + 3.2);
  for (let r = 0; r < 4; r++) for (let k = 0; k < 7 - r; k++) {
    const g = logGeo(0.5, 0.11, 6);
    g.rotateY(Math.PI / 2);
    put(k % 3 ? walls : darks, g, W / 2 + 0.45, 0.12 + r * 0.2, -1.8 + k * 0.24 + r * 0.12);
  }

  const mk = (arr, mat, shadow = true) => {
    const m = new THREE.Mesh(mergeGeometries(arr.map((g) => g.index ? g.toNonIndexed() : g)), mat);
    m.castShadow = shadow; m.receiveShadow = true;
    root.add(m);
    return m;
  };
  mk(walls, wood); mk(darks, woodDark); mk(roofs, shake); mk(stones, stone);

  // Foundation stones so the cabin sits on the ground, not in it.
  const fs = [];
  for (const [x, z] of [[-W / 2, -D / 2], [W / 2, -D / 2], [-W / 2, D / 2], [W / 2, D / 2], [0, -D / 2], [0, D / 2]]) {
    const g = new THREE.DodecahedronGeometry(0.42, 0);
    g.scale(1.2, 0.6, 1.2);
    g.translate(x, -0.05, z);
    fs.push(g.index ? g.toNonIndexed() : g);
  }
  const fm = new THREE.Mesh(mergeGeometries(fs), stone);
  fm.receiveShadow = true;
  root.add(fm);

  // Lantern on the porch: one pooled light, warm, on at dusk.
  const lamp = new THREE.PointLight('#ffb35a', 0, 14, 1.6);
  lamp.position.set(-0.2, WALL - 0.45, D / 2 + 1.9);
  root.add(lamp);
  const lampGlass = new THREE.Mesh(new THREE.SphereGeometry(0.11, 10, 8), glow);
  lampGlass.position.copy(lamp.position);
  root.add(lampGlass);

  root.updateMatrixWorld(true);
  const toWorld = (x, y, z) => new THREE.Vector3(x, y, z).applyMatrix4(root.matrixWorld);

  // ---------------- the boom: a floating log pen on the lake, with pilings
  const boom = new THREE.Group();
  boom.name = 'Boom';
  scene.add(boom);
  const boomLogs = [];
  const pen = [[-7, 1.5], [9, 1.5], [9.5, 15.5], [-7.5, 15.5]];
  for (let i = 0; i < pen.length; i++) {
    const a = pen[i], b = pen[(i + 1) % pen.length];
    if (i === 3) continue;   // open on the creek side so logs can drift in
    const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
    const n = Math.ceil(len / 3.4);
    for (let k = 0; k < n; k++) {
      const u = (k + 0.5) / n;
      const g = logGeo(len / n - 0.15, 0.22, 8);
      const m = new THREE.Mesh(g, woodDark);
      m.position.set(BOOM.x + a[0] + (b[0] - a[0]) * u, WATER_Y - 0.06, BOOM.z + a[1] + (b[1] - a[1]) * u);
      m.rotation.y = -Math.atan2(b[1] - a[1], b[0] - a[0]);
      m.userData.phase = Math.random() * 6;
      m.castShadow = true;
      boom.add(m);
      boomLogs.push(m);
    }
  }
  for (const [x, z] of pen) {
    const p = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.2, 3.2, 7), woodDark);
    p.position.set(BOOM.x + x, WATER_Y + 0.4, BOOM.z + z);
    p.castShadow = true;
    boom.add(p);
  }
  // A little landing stage beside the creek mouth.
  const dock = new THREE.Mesh(new THREE.BoxGeometry(2.4, 0.14, 6), wood);
  dock.position.set(BOOM.x - 9.5, 0.62, BOOM.z + 2.5);
  dock.castShadow = true; dock.receiveShadow = true;
  boom.add(dock);
  for (const [dx, dz] of [[-1, -2.6], [1, -2.6], [-1, 2.6], [1, 2.6], [-1, 0], [1, 0]]) {
    const p = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.12, 2.2, 6), woodDark);
    p.position.set(dock.position.x + dx, -0.4, dock.position.z + dz);
    boom.add(p);
  }

  // ---------------- chimney smoke
  const smokeMat = new THREE.MeshStandardMaterial({color: '#cfc8c0', transparent: true, opacity: 0.1, depthWrite: false, roughness: 1});
  const smoke = new THREE.InstancedMesh(new THREE.IcosahedronGeometry(1, 2), smokeMat, 22);
  smoke.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  smoke.frustumCulled = false;
  scene.add(smoke);
  const smokeOrigin = toWorld(chimneyTop.x, chimneyTop.y, chimneyTop.z);
  const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), s = new THREE.Vector3(), p = new THREE.Vector3();

  // ---------------- colliders (oriented boxes in world space)
  const colliders = [
    {c: toWorld(0, 0, 0), hx: W / 2 + 0.25, hz: D / 2 + 0.25, yaw: CABIN_YAW},
    {c: toWorld(-W / 2 - 0.55, 0, -0.6), hx: 0.65, hz: 0.55, yaw: CABIN_YAW},
    {c: toWorld(4.6, 0, D / 2 + 3.2), hx: 0.45, hz: 0.45, yaw: CABIN_YAW},
    {c: toWorld(W / 2 + 0.45, 0, -1.0), hx: 0.3, hz: 1.1, yaw: CABIN_YAW},
  ];
  for (const x of [-W / 2 + 0.1, -0.2, W / 2 - 0.1]) colliders.push({c: toWorld(x, 0, D / 2 + 2.25), hx: 0.15, hz: 0.15, yaw: CABIN_YAW});

  const spots = {
    door: toWorld(-1.0, 0, D / 2 + 0.9),
    bench: toWorld(2.4, 0, D / 2 + 1.2),
    porch: toWorld(0.6, 0.2, D / 2 + 1.4),
    landing: new THREE.Vector3(BOOM.x - 9.5, 0.7, BOOM.z + 2.5),
  };

  function update(dt, time, sky) {
    const dusk = Math.max(sky.night, 1 - Math.min(1, sky.sunI / 1.2));
    glow.emissiveIntensity = 0.15 + dusk * 2.2;
    lamp.intensity = dusk * 9;
    for (const b of boomLogs) b.position.y = WATER_Y - 0.06 + Math.sin(time * 1.2 + b.userData.phase) * 0.03;
    for (let i = 0; i < 22; i++) {
      const u = ((time * 0.06 + i / 22) % 1);
      p.copy(smokeOrigin);
      p.y += u * 9;
      p.x += Math.sin(i * 3.1 + time * 0.3) * u * 1.4 + u * u * 4;
      p.z += Math.cos(i * 2.3) * u * 1.0;
      const sc = (0.3 + u * 2.2) * Math.sin(Math.min(1, u * 1.2) * Math.PI * 0.5 + 0.2) * (1 - u * u * 0.6);
      smoke.setMatrixAt(i, m4.compose(p, q, s.setScalar(sc)));
    }
    smoke.instanceMatrix.needsUpdate = true;
    smokeMat.opacity = 0.09 * (1 - sky.night * 0.5);
    smokeMat.color.copy(sky.fog).lerp(new THREE.Color('#e8e2da'), 0.5);
  }

  return {root, boom, colliders, spots, update, lamp};
}
