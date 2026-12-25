import {BatchedMesh, Matrix4, StaticDrawUsage} from 'three';

// Opaque, rigid parts on the shipped rigs. A batch shares one actual material
// (including its textures and live uniforms). Articulated parts still get their
// own transforms. Keep the original graph for contacts, animation and XR.
const roots = /^(home-bases|home-towns|back-towns|ForgeWorks|StoneChunk|OrchardApple|Boulder|home-stormspire-(party|rivals)|crossbow:canonical|Deposit:[^/]+)$/;
const eligible = o => {
  const m=o.material, g=o.geometry;
  return o.isMesh && !o.isBatchedMesh && !o.isSkinnedMesh && !o.isInstancedMesh &&
    !o.morphTargetInfluences && o.layers.mask===1 && !o.renderOrder &&
    !Object.hasOwn(o,'onBeforeRender') && !Object.hasOwn(o,'onAfterRender') &&
    m?.isMeshStandardMaterial && !m.isMeshPhysicalMaterial && !m.transparent && !m.transmission &&
    !m.clippingPlanes &&
    // Deposit shaders read the unmodified local position and UV. Other
    // custom shaders can rely on modelMatrix and must keep their own draw.
    (!m._bfUserCompile || m.name.startsWith('ResourceArt:')) && !Object.hasOwn(m,'onBeforeCompile') &&
    !Object.hasOwn(m,'onBeforeRender') && g.drawRange.start===0 && g.drawRange.count===Infinity &&
    g.attributes.position && !g.isInstancedBufferGeometry &&
    Object.values(g.attributes).every(a=>a.usage===StaticDrawUsage && !a.isInterleavedBufferAttribute);
};

function collect(scene, crossbow) {
  const groups=new Map();
  function visit(o, inside) {
    if (o.isBatchedMesh) return;
    inside ||= roots.test(o.name);
    if (inside && eligible(o)) {
      const g=o.geometry;
      const layout=Object.keys(g.attributes).sort().map(k=>{
        const a=g.attributes[k];
        return [k,a.itemSize,a.normalized,a.array.constructor.name].join(':');
      });
      const key=[o.material.id,o.receiveShadow,!!g.index,...layout].join('/');
      let group=groups.get(key);
      if (!group) groups.set(key,group=[]);
      group.push(o);
    }
    for(const child of o.children) visit(child,inside);
  }
  visit(scene,false);
  // A holstered Siegebird keeps its geometry and slot IDs across equips.
  if (crossbow && !crossbow.parent) visit(crossbow,false);
  return groups;
}

function makeBatch(nodes) {
  const ids=new Map();
  for(const node of nodes) ids.set(node.geometry,null);
  let vertices=0, indices=0;
  for(const g of ids.keys()){
    vertices+=g.attributes.position.count;
    indices+=g.index?.count||0;
  }
  if (vertices>140000) return null;
  const mesh=new BatchedMesh(nodes.length,vertices,indices,nodes[0].material);
  mesh.name='MobileMultiDraw';
  mesh.frustumCulled=false;
  mesh.sortObjects=false;
  mesh.visible=false;
  mesh.receiveShadow=nodes[0].receiveShadow;
  mesh.matrixAutoUpdate=false;
  mesh.raycast=()=>{};
  for (const g of ids.keys()) ids.set(g,mesh.addGeometry(g));
  const parts=nodes.map(node=>{
    const geometry=node.geometry;
    return {node,geometry,position:geometry.attributes.position,version:geometry.attributes.position.version,index:mesh.addInstance(ids.get(geometry)),last:new Matrix4().makeScale(0,0,0)};
  });
  return {mesh,parts};
}

export function createMobileDraws(scene, getCrossbow=()=>null) {
  const batches=new Map(), hidden=[];
  let dirty=true;
  function drop(key,batch) {
    batch.mesh.removeFromParent();
    batch.mesh.dispose();
    batches.delete(key);
  }
  // Discover late installations without rebuilding unchanged geometry.
  function refresh() {
    const groups=collect(scene,getCrossbow());
    dirty=false;
    for(const [key,batch] of batches){
      const list=groups.get(key);
      if(list?.length===batch.parts.length && batch.parts.every((p,i)=>p.node===list[i] && p.geometry===p.node.geometry)) {
        groups.delete(key);
      } else drop(key,batch);
    }
    for (const [key,list] of groups) {
      if(list.length<3) continue;
      const batch=makeBatch(list);
      if(batch) { batches.set(key,batch); scene.add(batch.mesh); }
    }
  }
  // Called after Three updates all world matrices, before it builds the draw
  // list. A changed material, detached rig or reflected transform falls back
  // to its normal draw immediately, even between discovery passes.
  function project() {
    for(const {mesh,parts} of batches.values()){
      let count=0;
      for(const p of parts) {
        const o=p.node;
        let ancestor=o;
        while(ancestor!==scene && ancestor?.visible) ancestor=ancestor.parent;
        const active=ancestor===scene && o.layers.mask===1 && o.material===mesh.material &&
          o.geometry===p.geometry && o.geometry.drawRange.count===Infinity &&
          p.position===o.geometry.attributes.position && p.position.version===p.version &&
          !o.material.transparent && o.material.visible && o.matrixWorld.determinant()>0;
        mesh.setVisibleAt(p.index,active);
        if(!active) continue;
        if(!p.last.equals(o.matrixWorld)){
          p.last.copy(o.matrixWorld);
          mesh.setMatrixAt(p.index,p.last);
        }
        o.layers.mask=0;
        hidden.push(o);
        count++;
      }
      mesh.visible=count>0;
    }
  }
  function restore() {
    for (const o of hidden) o.layers.mask=1;
    hidden.length=0;
    for(const b of batches.values()) b.mesh.visible=false;
  }
  function render(draw) {
    if(dirty) refresh();
    const before=scene.onBeforeRender;
    scene.onBeforeRender=function(...args){before.apply(scene,args);project();};
    try { draw(); }
    finally { scene.onBeforeRender=before;restore(); }
  }
  return {render,refresh,invalidate(){dirty=true;},stats:()=>({batches:batches.size,parts:[...batches.values()].reduce((n,b)=>n+b.parts.length,0)}),
    dispose(){restore();for(const [key,batch] of batches)drop(key,batch);}};
}
