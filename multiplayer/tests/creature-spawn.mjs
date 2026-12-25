import assert from 'node:assert/strict';
import * as T from 'three';
import {loadGlb} from './glb-node.mjs';
import {mergeCreatureSkins} from '../client/merge-creature-skins.js';
import {prepareAsset} from '../client/asset-pose.js';
import {prepareSkeletonTemplate, dressSkeleton} from '../client/skeleton-look.js';
import {dressForgelingModel} from '../client/forgeling-look.js';

const proto = T.SkinnedMesh.prototype, getVertex = proto.getVertexPosition;
let visits = 0;
function spawn(template,name,i){
  const {visual} = prepareAsset(template,name);
  if (name==='skeleton') dressSkeleton(visual,'wave-'+i,i);
  else dressForgelingModel(visual,'wave-'+i,i===0?'fusewick':'');
  const parts=[];
  visual.traverse(m=>{if(m.isSkinnedMesh)parts.push(m);});
  return {norm:visual.children[0],parts};
}
for(const name of ['skeleton','forgeling']){
  const gltf = await loadGlb(new URL('../public/assets/'+name+'.glb',import.meta.url));
  mergeCreatureSkins(gltf);
  const start=performance.now();
  const reference=Array.from({length:6},(_,i)=>spawn(gltf,name,i));
  const warm=performance.now();
  prepareSkeletonTemplate(gltf.scene);
  const prepared=performance.now();
  proto.getVertexPosition=function(...args){ visits++; return getVertex.apply(this,args); };
  let actors;
  try { actors=reference.map((_,i)=>spawn(gltf,name,i)); }
  finally { proto.getVertexPosition=getVertex; }
  console.log(name,{before:warm-start,prepare:prepared-warm,after:performance.now()-prepared,visits});
  assert.equal(visits,0,'repeated spawns should never skin individual vertices');
  for(const [i,actual] of actors.entries()){
    const expected=reference[i];
    assert.ok(actual.norm.scale.distanceTo(expected.norm.scale)<1e-6);
    assert.ok(actual.norm.position.distanceTo(expected.norm.position)<1e-6);
    assert.equal(actual.parts.length,expected.parts.length);
    assert.ok(actual.parts.length>0);
    for(const [j,m] of actual.parts.entries()){
      const original=expected.parts[j];
      assert.ok(m.boundingBox.equals(original.boundingBox));
      assert.ok(m.boundingSphere.center.distanceTo(original.boundingSphere.center)<1e-5,m.name);
      assert.ok(Math.abs(m.boundingSphere.radius-original.boundingSphere.radius)<1e-5,m.name);
      const vertex=new T.Vector3();
      for(let k=0;k<m.geometry.attributes.position.count;k++){
        m.getVertexPosition(k,vertex);
        assert.ok(m.boundingSphere.containsPoint(vertex),'standing body includes '+m.name);
      }
    }
  }
  const set=new Set();
  for(const actor of actors) for(const m of actor.parts){
    assert.ok(!set.has(m.boundingBox)&&!set.has(m.boundingSphere));
    set.add(m.boundingBox);set.add(m.boundingSphere);
  }
}
