import assert from 'node:assert/strict';
import * as T from 'three';
import {createMobileDraws} from '../client/mobile-draws.js';

const scene=new T.Scene(),town=new T.Group(),arm=new T.Group();
town.name='home-towns';
scene.add(town); town.add(arm);
const material=new T.MeshStandardMaterial(),box=new T.BoxGeometry();
const parts=Array.from({length:5},(_,i)=>{
  const m=new T.Mesh(box,material);
  m.position.x=i;
  arm.add(m);
  return m;
});
const draws=createMobileDraws(scene);
const original=scene.onBeforeRender;
const first=()=>scene.children.find(o=>o.isBatchedMesh);
function run(check){
  const before=parts.map(o=>o.layers.mask);
  try{
    draws.render(()=>{
      scene.updateMatrixWorld(true);
      scene.onBeforeRender();
      check(first());
    });
  } finally {
    assert.equal(scene.onBeforeRender,original);
    assert.deepEqual(parts.map(o=>o.layers.mask),before);
    if(first())assert.equal(first().visible,false);
  }
}
run(batch=>{
  assert.ok(batch.visible);
  assert.equal(batch.material,material);
  assert.equal(batch.geometry.attributes.position.count,box.attributes.position.count);
  for(const [i,p] of parts.entries()){
    const mat=new T.Matrix4();
    batch.getMatrixAt(i,mat);
    assert.ok(mat.equals(p.matrixWorld));
    assert.equal(p.layers.mask,0);
  }
});
const saved=first();
arm.position.x=3;
parts[1].visible=false;
parts[2].scale.x=-1;
parts[3].material=material.clone();
parts[4].removeFromParent();
run(batch=>{
  const mat=new T.Matrix4();
  batch.getMatrixAt(0,mat);
  assert.ok(mat.equals(parts[0].matrixWorld));
  for(const i of [1,2,3,4]){
    assert.equal(batch.getVisibleAt(i),false);
    assert.equal(parts[i].layers.mask,1);
  }
});
box.attributes.position.needsUpdate=true;
run(batch=>assert.equal(batch.visible,false,'never substitute stale vertices'));
arm.visible=false;
run(batch=>assert.equal(batch.visible,false));
arm.visible=true;
assert.throws(()=>run(()=>{throw Error('interrupted');}),/interrupted/);
draws.refresh();
assert.equal(saved.parent,null);
draws.dispose();
assert.equal(first(),undefined);
assert.equal(parts[0].parent,arm);
console.log('Mobile material groups preserve moving parts, visibility, source meshes and interrupted draws.');
