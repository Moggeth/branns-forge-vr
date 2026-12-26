// The Underways' surface entrances: a timbered mine portal set into the hillside, its lanterns, rails running out of
// the dark and a weathered sign with the mine's name. Presentation only (the mouth's rule is shared/underways/rules.js).
import * as THREE from 'three';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';
import {underwayKit} from './props.js';

const rng = seed => { let s = seed >>> 0 || 1; return () => (s = Math.imul(s ^ s >>> 15, 0x2c1b3c6d) + 0x6d2b79f5 >>> 0, (s >>> 8) / 16777216); };
function colored(geo, color, glow = 0, jitter = 0, seed = 1) {
  const g = geo.index ? geo.toNonIndexed() : geo; g.deleteAttribute('uv');
  const n = g.attributes.position.count, c = new Float32Array(n * 3), gl = new Float32Array(n), pl = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) { const k = jitter ? 1 + ((Math.imul(Math.floor(i / 3) + seed * 77, 2654435761) >>> 0) % 1000 / 1000 - .5) * jitter : 1; c[i * 3] = color[0] * k; c[i * 3 + 1] = color[1] * k; c[i * 3 + 2] = color[2] * k; gl[i] = glow; }
  g.setAttribute('color', new THREE.BufferAttribute(c, 3)); g.setAttribute('aGlow', new THREE.BufferAttribute(gl, 1)); g.setAttribute('aPropLight', new THREE.BufferAttribute(pl, 3));
  return g;
}
function frameGeometry() {
  const T = [.43, .28, .16], D = [.3, .19, .1], parts = [];
  const beam = (w, h, d, x, y, z, rz = 0) => { const g = new THREE.BoxGeometry(w, h, d); g.rotateZ(rz); g.translate(x, y, z); parts.push(colored(g, T, 0, .14, x * 10 + y)); const c = new THREE.BoxGeometry(w * .88, h * 1.004, d * .88); c.rotateZ(rz); c.translate(x, y, z); parts.push(colored(c, D)); };
  beam(.42, 3.4, .42, -1.45, 1.7, 0); beam(.42, 3.4, .42, 1.45, 1.7, 0); // posts
  beam(3.7, .46, .5, 0, 3.4, 0); beam(3.2, .26, .3, 0, 3.0, .12);         // lintel and under-beam
  beam(.24, 1.1, .28, -1.05, 2.75, .1, -.75); beam(.24, 1.1, .28, 1.05, 2.75, .1, .75); // knee braces
  // Brass-edged direction board on the lintel.
  const board = new THREE.BoxGeometry(2.3, .5, .08); board.translate(0, 3.42, .3); parts.push(colored(board, [.5, .34, .18], 0, .1));
  const rim = new THREE.BoxGeometry(2.42, .58, .05); rim.translate(0, 3.42, .27); parts.push(colored(rim, [.78, .58, .26]));
  // Inward chevrons point to the opening even before the arrival title appears.
  for (const side of [-1, 1]) for (const offset of [.4, .82]) for (const half of [-1, 1]) {
    const mark = new THREE.BoxGeometry(.34, .095, .02);
    mark.rotateZ(side * half * .59);
    mark.translate(side * offset, 3.42 + half * .088, .345);
    parts.push(colored(mark, [1, .85, .55], .55));
  }
  const g = mergeGeometries(parts.map(p => p.index ? p.toNonIndexed() : p)); g.computeVertexNormals(); return g;
}
function rockCollar(seed) {
  // Boulders and slabs piled round the frame so the portal sits in the hill (the terrain carries on behind them).
  const r = rng(seed), parts = [], rock = [[.3, .26, .22], [.25, .22, .2], [.34, .29, .24]];
  const place = (x, y, z, s, sy = .8) => {
    const g = new THREE.DodecahedronGeometry(s, 1), p = g.attributes.position;
    // A continuous warp keeps duplicated face corners together on this unindexed mesh.
    const phase = r() * Math.PI * 2, stretch = .9 + r() * .2;
    for (let i = 0; i < p.count; i++) {
      const a = p.getX(i), b = p.getY(i), c = p.getZ(i);
      const n = 1 + .085 * Math.sin(phase + 3 * a - 2 * b) * Math.cos(4 * c + phase);
      p.setXYZ(i, a * n * stretch, b * n * sy, c * n / stretch);
    }
    g.rotateY(r() * 6); g.translate(x, y, z);
    parts.push(colored(g, rock[Math.floor(r() * 3)], 0, .09, Math.floor(x * 10 + y)));
  };
  for (const side of [-1, 1]) {
    place(side * 2.35, .55, -.25, .95, .9); place(side * 2.15, 1.75, -.5, .8); place(side * 2.6, 2.7, -.9, .95); place(side * 3.3, .7, -.8, .9, .75); place(side * 2.0, 3.45, -.6, .75);
  }
  place(0, 4.15, -.85, 1.25, .6); place(-1.1, 3.95, -.9, .9, .7); place(1.15, 4.0, -1.0, .95, .7);
  const g = mergeGeometries(parts.map(p => p.index ? p.toNonIndexed() : p)); g.computeVertexNormals(); return g;
}
// The dark of the tunnel: a gradient that is deepest at the centre and carries a faint warm lamp-glow from inside.
const mouthMaterial = () => new THREE.ShaderMaterial({
  uniforms: {uTime: {value: 0}},
  vertexShader: 'varying vec2 vUv; void main(){vUv=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0);}',
  fragmentShader: `varying vec2 vUv; uniform float uTime;
    void main(){ vec2 p=vUv-vec2(.5,.38); float d=length(p*vec2(1.0,1.25));
      vec3 col=mix(vec3(.11,.08,.06),vec3(.012,.01,.012),smoothstep(.05,.42,1.0-d)*.9+.1);
      float glow=exp(-pow(length((vUv-vec2(.5,.16))*vec2(1.8,4.0)),2.0)*2.0)*(.85+.15*sin(uTime*2.3));
      col+=vec3(1.0,.62,.3)*glow*.16; gl_FragColor=vec4(col,1.0);
      #include <colorspace_fragment>
    }`,
});

const BAKED = ['position', 'normal', 'color', 'aGlow', 'aPropLight'];
function bakeStatic(meshes) {
  const parts = meshes.map(m => {
    m.updateMatrix(); const src = m.geometry.index ? m.geometry.toNonIndexed() : m.geometry.clone(), g = new THREE.BufferGeometry();
    for (const k of BAKED) g.setAttribute(k, src.attributes[k]);
    g.applyMatrix4(m.matrix); src.dispose(); return g;
  });
  const merged = mergeGeometries(parts); for (const p of parts) p.dispose(); merged.computeBoundingSphere(); return merged;
}

export function createUnderwayPortal({scene, sites = [], height = null, propMat}) {
  const kit = underwayKit(), group = new THREE.Group(); group.name = 'UnderwayPortals'; scene.add(group);
  const frame = frameGeometry(), mats = [], made = [];
  for (const s of sites) {
    const y = height ? height(s.mouth[0], s.mouth[1]) : s.y, g = new THREE.Group();
    g.position.set(s.mouth[0], y, s.mouth[1]); g.rotation.y = s.yaw; // local -z leads into the hill
    const f = new THREE.Mesh(frame, propMat); f.position.z = -.25; g.add(f);
    let seed = 7;
    for (const ch of s.id) seed = Math.imul(seed, 31) + ch.charCodeAt(0);
    const collar = new THREE.Mesh(rockCollar(seed), propMat); collar.position.z = -.25; g.add(collar);
    const mm = mouthMaterial(); mats.push(mm);
    const mouth = new THREE.Mesh(new THREE.PlaneGeometry(2.55, 3.15), mm); mouth.position.set(0, 1.55, -.3); g.add(mouth);
    const lit = geo => { const c = geo.clone(); const n = c.attributes.position.count; c.setAttribute('aPropLight', new THREE.BufferAttribute(new Float32Array(n * 3), 3)); return c; };
    // Sample in world space after yaw. Work on clones only, before the static bake.
    const cos = Math.cos(s.yaw), sin = Math.sin(s.yaw);
    const ground = (x, z) => height ? height(s.mouth[0] + cos*x + sin*z, s.mouth[1] - sin*x + cos*z) - y : 0;
    function prop(geo, x, z, yaw, scale = 1, postZ = 0) {
      const m = new THREE.Mesh(lit(geo), propMat);
      m.geometry.computeBoundingBox();
      const base = m.geometry.boundingBox.min.y * scale;
      m.position.set(x, ground(x + Math.sin(yaw)*postZ, z + Math.cos(yaw)*postZ) - base - .01, z);
      m.rotation.y = yaw; m.scale.setScalar(scale); g.add(m);
      return m;
    }
    function seatPost(m) {
      // At the cliff foot a post can straddle a ledge. Fit just the bottom
      // ring to the slope, leaving the upper joinery upright.
      m.updateMatrix();
      const p = m.geometry.attributes.position, v = new THREE.Vector3();
      for (let i = 0; i < p.count; i++) {
        if (p.getY(i) > .001) continue;
        v.fromBufferAttribute(p, i).applyMatrix4(m.matrix);
        p.setY(i, (ground(v.x, v.z) - m.position.y - .01) / m.scale.y);
      }
      m.geometry.computeVertexNormals();
    }
    for (const side of [-1, 1]) seatPost(prop(kit.lantern, side * 1.95, .05, side * .5 + Math.PI, .85, .085));
    for (let k = 0; k < 3; k++) {
      const z = k * 2 + .7, track = prop(kit.rails, 0, z, 0), p = track.geometry.attributes.position;
      // Shared rail ends sample identical points. Cache repeated corners of sleepers.
      const offsets = new Map();
      for (let i = 0; i < p.count; i++) {
        const x = p.getX(i), dz = p.getZ(i), key = x + ',' + dz;
        if (!offsets.has(key)) offsets.set(key, ground(x, z + dz) - track.position.y - .01);
        p.setY(i, p.getY(i) + offsets.get(key));
      }
      track.geometry.computeVertexNormals();
    }
    const cart = prop(kit.cart, 2.3, 2.8, .35);
    // Fit a support plane under the four wheel centres in cart space.
    const wheel = (x, z) => ground(2.3 + Math.cos(.35)*x + Math.sin(.35)*z, 2.8 - Math.sin(.35)*x + Math.cos(.35)*z);
    const a = wheel(-.48,-.46), b = wheel(.48,-.46), c = wheel(-.48,.46), d = wheel(.48,.46);
    cart.position.y += (a+b+c+d)/4 - ground(2.3, 2.8);
    cart.geometry.applyMatrix4(new THREE.Matrix4().makeShear((b+d-a-c)/1.92, 0, 0, 0, 0, (c+d-a-b)/1.84));
    seatPost(prop(kit.sign, -2.6, 2.2, Math.PI + .5));
    // Everything but the mouth shares propMat and never moves, so bake it into one mesh per portal: one draw and one
    // shadow caster instead of nine (the shader reads world position, so the look is unchanged).
    const solid = new THREE.Mesh(bakeStatic(g.children.filter(o => o.isMesh && o.material === propMat)), propMat);
    for (const o of [...g.children]) if (o !== mouth) { g.remove(o); if (o.geometry !== frame) o.geometry.dispose(); }
    g.add(solid);
    g.traverse(o => { if (o.isMesh) { o.raycast = () => {}; o.userData.presentationOnly = true; o.castShadow = true; o.receiveShadow = true; } });
    mouth.castShadow = false;
    group.add(g); made.push({s, g});
  }
  let time = 0;
  return {
    update(dt, {inside = false} = {}) { time += dt; for (const m of mats) m.uniforms.uTime.value = time; group.visible = !inside; },
    stats: () => ({portals: made.length}),
    dispose() { scene.remove(group); frame.dispose(); for (const m of mats) m.dispose(); group.traverse(o => { if (o.isMesh && o.geometry !== frame) o.geometry.dispose(); }); },
  };
}
