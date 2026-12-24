import assert from 'node:assert/strict';
import * as T from 'three';
import {createDetailFilter} from '../client/detail-filter.js';

const filter = createDetailFilter(), camera = new T.PerspectiveCamera(70,2,.05,100);
const geometry = new T.BoxGeometry(.45,1,.2);
geometry.translate(.6,.5,.1);
const mesh = new T.InstancedMesh(geometry,new T.MeshBasicMaterial(),120);
const batch = {mesh}, original = [], m = new T.Matrix4(), clip = new T.Matrix4();
const pos = geometry.attributes.position, vertex = new T.Vector3();
for(let i=0;i<mesh.count;i++){
  const t=i*2*Math.PI/mesh.count;
  m.makeRotationY(t).scale(new T.Vector3(1+i%3,.8,1)).setPosition(Math.sin(t)*10,0,Math.cos(t)*10);
  mesh.setMatrixAt(i,m);
  original.push(new T.Matrix4().fromArray(mesh.instanceMatrix.array,i*16));
}
mesh.computeBoundingSphere();
filter.capture(batch);
function sweep() {
  for(let i=0;i<48;i++){
    camera.rotation.y=i*Math.PI/24;
    camera.updateMatrixWorld();
    filter.update([batch],camera);
    const version=mesh.instanceMatrix.version;
    filter.update([batch],camera);
    assert.equal(mesh.instanceMatrix.version,version,'unchanged view never uploads');
    const drawn=new Set();
    for(let j=0;j<mesh.count;j++){
      mesh.getMatrixAt(j,m);
      const index = original.findIndex(a=>a.equals(m));
      assert.ok(index>=0 && !drawn.has(index)); drawn.add(index);
    }
    assert.ok(mesh.count>0 && mesh.count<100);
    // Every box with even one visible vertex must have retained its full transform.
    for(const [j,world] of original.entries()){
      clip.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse).multiply(world);
      for(let k=0;k<pos.count;k++){
        vertex.fromBufferAttribute(pos,k).applyMatrix4(clip);
        if(Math.max(Math.abs(vertex.x),Math.abs(vertex.y),Math.abs(vertex.z))<=1)assert.ok(drawn.has(j));
      }
    }
  }
}
sweep();
filter.restore(batch);
assert.equal(mesh.count,original.length);
original[9].elements[13]=1.5;mesh.setMatrixAt(9,original[9]);mesh.computeBoundingSphere();
filter.capture(batch);
sweep();
filter.update([batch],null);
for(const [i,a] of original.entries()){mesh.getMatrixAt(i,m);assert.ok(a.equals(m),'XR restores every instance including terrain edits');}
assert.equal(filter.stats().total,120);
console.log('Detail filter preserves visible transforms, changed terrain and stereo coverage across 96 views.');
