import assert from 'node:assert/strict';
import {Raycaster,Vector3} from 'three';
import {buildBeryl} from '../client/beryl.js';
import {RAM_ID,ROAD_LENGTH} from '../shared/living-siege.js';
import {atGate} from '../client/living-siege-view.js';
import {quantizeWire} from '../client/wire-quantize.js';

for(const [owner,end,approach] of [['party',ROAD_LENGTH,ROAD_LENGTH-.01],['rivals',0,.01]]){
  assert.equal(atGate({owner,distance:end}),true);
  assert.equal(atGate(quantizeWire({owner,distance:end})),true);
  assert.equal(atGate(quantizeWire({owner,distance:approach})),false);
}
const {root,wheels}=buildBeryl();
let calls=0,triangles=0;
root.updateMatrixWorld(true);
root.traverse(o=>{
  if(!o.isMesh)return;
  calls++;triangles+=o.geometry.attributes.position.count/3;
  o.geometry.computeBoundingSphere();
  assert.ok(Number.isFinite(o.geometry.boundingSphere.radius));
});
assert.ok(calls<=8&&triangles<11000);
assert.equal(root.userData.targetId,RAM_ID);
const ray=new Raycaster(new Vector3(1.17,.66,5),new Vector3(0,0,-1));
assert.ok(wheels.includes(ray.intersectObject(root)[0].object));
ray.ray.origin.set(0,2,5);
assert.match(ray.intersectObject(root)[0].object.name,/Beryl/);
console.log('Beryl',calls,'draws',triangles,'triangles, wheel and bronze triangle contacts');
