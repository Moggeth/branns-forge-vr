import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import {createUnderwayPortal} from '../client/underways/portal.js';
import {underwayKit} from '../client/underways/props.js';
import {createSettlementView} from '../client/settlement-view.js';
import {ARENA_UNDERWAYS} from '../shared/underways/sites.js';
import {baseHeight} from '../shared/terrain.js';
import {slotOrigin} from '../shared/underways/space.js';

function measure(site, height) {
  const scene = new THREE.Scene(), propMat = new THREE.MeshStandardMaterial();
  const portal = createUnderwayPortal({scene, sites:[site], height, propMat});
  scene.updateMatrixWorld();
  const [root] = scene.children, [gate] = root.children;
  assert.equal(gate.children.length, 2);
  const solid = gate.children.find(o => o.material === propMat);
  const {position:p, aGlow:glow} = solid.geometry.attributes;
  const v = new THREE.Vector3(), markers = new THREE.Box3();
  let end = p.count;
  // Read the final static batch backwards using the real kit sizes.
  function clearance(kind) {
    const src = underwayKit()[kind].attributes.position;
    end -= src.count;
    let min = Infinity, max = -Infinity;
    for (let i = 0; i < src.count; i++) {
      if (src.getY(i) > (kind === 'cart' ? .021 : .001)) continue;
      v.fromBufferAttribute(p, end+i).applyMatrix4(solid.matrixWorld);
      const gap = v.y - height(v.x,v.z);
      min = Math.min(min, gap); max = Math.max(max, gap);
    }
    return [min,max].map(x => Math.round(x*1000));
  }
  const contacts = ['sign','cart','rails','rails','rails','lantern','lantern'].map(clearance);
  // Each closed stone should have two incident faces per undirected edge.
  const edges = new Map(), start = end - 13 * new THREE.DodecahedronGeometry(1,1).attributes.position.count;
  const key = i => v.fromBufferAttribute(p,i).toArray().map(x => Math.round(x*1e5)).join(',');
  for (let i = start; i < end; i += 3) for (let j = 0; j < 3; j++) {
    const edge = [key(i+j),key(i+(j+1)%3)].sort().join('/');
    edges.set(edge,(edges.get(edge)||0)+1);
  }
  for (let i=0; i<start; i++) if (glow.getX(i) > .5) markers.expandByPoint(v.fromBufferAttribute(p,i));
  const pixels = [3,6,10].map(d => +(markers.getSize(v).y*360/Math.tan(35*Math.PI/180)/d).toFixed(2));
  const result = {triangles:p.count/3, contacts, openEdges:[...edges.values()].filter(n=>n!==2).length, pixels};
  portal.update(.016,{inside:true}); assert.equal(root.visible,false);
  portal.update(.016,{inside:false}); assert.equal(root.visible,true);
  portal.dispose(); propMat.dispose(); assert.equal(scene.children.length,0);
  return result;
}

test('arena and rotated mine approach geometry', () => {
  const site = ARENA_UNDERWAYS[0];
  const results = [measure(site,baseHeight), ...[Math.PI/2,-.7,Math.PI].map(yaw =>
    measure({...site,yaw}, (x,z)=>.14*x-.09*z))];
  console.log(JSON.stringify(results));
  for (const [i,r] of results.entries()) {
    assert.equal(r.openEdges,0);
    assert.ok(r.triangles<=3664 && r.pixels[1]>=24);
    for (const [min,max] of r.contacts) {
      assert.ok(min>=-40 && max<=20, JSON.stringify({i,min,max}));
    }
  }
});

test('surface actors reappear at the current snapshot without skating from their old pose', () => {
  const scene = new THREE.Scene(), camera = new THREE.Vector3();
  const view = createSettlementView({scene,heroView:{create:()=>new THREE.Group(),update(){},release(){}}});
  const sync = x => view.sync({settlement:{workers:[{id:'worker1',position:[x,0,0],yaw:x/10}]}});
  sync(0);
  const [worker] = scene.children, [x,z] = slotOrigin(0);
  view.update(.016,camera.set(x,1,z)); assert.equal(worker.visible,false);
  sync(10); view.update(.016,camera.set(0,1,0));
  assert.ok(worker.visible); assert.equal(worker.position.x,10); assert.equal(worker.rotation.y,1);
  sync(11); view.update(.016,camera);
  assert.ok(worker.position.x>10 && worker.position.x<11);
  view.dispose();
});
