import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {createKeepBallistaView} from '../client/keep-ballista-view.js';
import {createIdleBatch} from '../client/idle-batch.js';

// Parse the shipped hierarchy and animation clips, omitting browser-only images.
const glb = readFileSync(new URL('../public/assets/timberline_ballista.glb', import.meta.url));
const size = glb.readUInt32LE(12);
const json = JSON.parse(glb.subarray(20,20+size));
delete json.images;
delete json.textures;
delete json.samplers;
for (const mat of json.materials) {
  delete mat.pbrMetallicRoughness?.baseColorTexture;
  delete mat.pbrMetallicRoughness?.metallicRoughnessTexture;
  delete mat.normalTexture;
}
const text = Buffer.from(JSON.stringify(json));
glb.fill(32,20,20+size);
text.copy(glb,20);
const gltf = await new GLTFLoader().parseAsync(glb.buffer.slice(glb.byteOffset, glb.byteOffset+glb.length), '');
let mobile = true;
const root = new T.Group(), camera = new T.PerspectiveCamera(70,2,.05,100);
const keep = createKeepBallistaView({root, timberline:()=>gltf, mobileDetail:()=>mobile});
const data = {id:'gate',side:'party',hp:100,readyTick:0};
const built = {group:new T.Group(),data};
root.add(built.group);
// Only the sight's number atlas needs a 2D canvas in this geometry test.
globalThis.document = {createElement:()=>({getContext:()=>({fillRect(){},strokeRect(){},fillText(){}})})};
try { assert.ok(keep.adopt(built)); } finally { delete globalThis.document; }
const {machine, idleBatch} = built.keep;
assert.ok(idleBatch);
assert.ok(idleBatch.root.children.length < 40);
for (const part of idleBatch.root.children) assert.equal(part.userData.targetId,data.id);
function check(z, use) {
  camera.position.z = z;
  camera.updateMatrixWorld();
  keep.update(1/60, 100, camera);
  assert.equal(idleBatch.root.visible, use);
  assert.equal(machine.object.visible, !use);
}
check(15,true);
check(9.5,true);
check(8,false);
check(9.5,false);
camera.zoom=3;
camera.updateProjectionMatrix();
check(15,false);
camera.zoom=1;
camera.updateProjectionMatrix();
for (const [key,value] of [['operator','gunner'],['hp',0],['readyTick',150]]) {
  const original = data[key];
  check(15,true);
  data[key] = value;
  check(15,false);
  data[key] = original;
}
keep.setLocalAim(data.id, {yaw:0,pitch:0});
check(15,false);
keep.setLocalAim(data.id, null);
check(15,true);
mobile = false;
check(15,false);
keep.dispose();
assert.equal(idleBatch.root.parent,null);

// The display copy retains the same world-space geometry and shares materials.
const model = new T.Group(), mat = new T.MeshStandardMaterial();
root.add(model);
model.position.set(5,3,4);
model.rotation.y = .7;
for (const y of [1,2,3]) {
  const piece = new T.Mesh(new T.BoxGeometry(),mat);
  piece.position.y = y;
  model.add(piece);
}
const display = createIdleBatch(model,9,'display');
assert.ok(display.update(camera,true));
assert.equal(display.root.children.length,1);
assert.equal(display.root.children[0].material,mat);
root.updateMatrixWorld(true); // Propagate parent transforms as the renderer does before a draw.
const a = new T.Box3().setFromObject(model,true), b = new T.Box3().setFromObject(display.root,true);
assert.ok(a.min.distanceTo(b.min)+a.max.distanceTo(b.max)<1e-5);
display.dispose();
assert.equal(model.visible,true);
console.log('Rest batches preserve gate targeting, sight zoom, animation wake-up and display placement.');
