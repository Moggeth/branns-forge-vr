import assert from 'node:assert/strict';
import * as T from 'three';
import {createSimulation} from '../shared/simulation.js';
import {createTownLife} from '../client/town-life.js';

const scene = new T.Scene(), camera = new T.PerspectiveCamera(70,2,.05,180);
const world = createSimulation({seed:9}).adventureWorld();
world.battle = {...world.battle, v:2, status:'running'};
let mobile = true;
const town = createTownLife({scene, mobileDetail:()=>mobile});
town.sync(world);
const batches = town.object.children.filter(m=>m.isInstancedMesh);
assert.ok(batches.length > 10);
const capacity = batches.map(m=>m.count);
const m = new T.Matrix4(), bounds = new T.Sphere(), clip = new T.Matrix4(), frustum = new T.Frustum();
camera.position.set(-29,1.7,-29);
let skipped = 0;
for(let i=0;i<24;i++){
  camera.rotation.y = i*Math.PI/12;
  camera.updateMatrixWorld();
  frustum.setFromProjectionMatrix(clip.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse));
  town.update(.05,412);
  town.filterView(camera);
  for(const [j,mesh] of batches.entries()){
    skipped += capacity[j]-mesh.count;
    for(let k=0;k<mesh.count;k++){
      mesh.getMatrixAt(k,m);
      assert.ok(frustum.intersectsSphere(bounds.copy(mesh.geometry.boundingSphere).applyMatrix4(m)));
    }
  }
}
assert.ok(skipped>0);
for(const view of [null,camera]){
  mobile = view===null;
  town.update(.016,412);
  town.filterView(view);
  assert.deepEqual(batches.map(m=>m.count),capacity,'stereo and Clarity restore all instances');
}
town.dispose();
console.log('Town poses and props follow the current view across a full turn and restore for stereo.');
