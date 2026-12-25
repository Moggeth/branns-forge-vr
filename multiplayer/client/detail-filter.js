import {Frustum, Matrix4, Sphere, Vector3} from 'three';

// The ten decoration meshes each span the whole courtyard. Three can reject a
// whole batch, but otherwise draws every mushroom, stone and leaf behind you.
// Keep source transforms in scatter order for partial terrain edits. Compact
// only the GPU-facing matrices, preserving draw order and the full bounds.
export function createDetailFilter() {
  const clip = new Matrix4(), frustum = new Frustum(), eye = new Vector3();
  const inverseLocal = new Matrix4();
  let submitted = 0, total = 0, uploads = 0;

  function capture(batch) {
    const {mesh} = batch, array = mesh.instanceMatrix.array;
    const state = batch.filter ??= {
      source: new Float32Array(array.length),
      bounds: Array.from({length:mesh.count}, () => new Sphere()),
      order: new Uint32Array(mesh.count),
      scale: new Float32Array(mesh.count),
      anchors: Array.from({length:mesh.count}, () => new Vector3()),
    };
    state.source.set(array);
    state.scale.fill(1);
    state.modified = false;
    if (batch.local) inverseLocal.copy(batch.local).invert();
    if (!mesh.geometry.boundingSphere) mesh.geometry.computeBoundingSphere();
    // Decoration groups and meshes live in world coordinates (identity parents).
    for (let i = 0; i < mesh.count; i++) {
      mesh.getMatrixAt(i, clip);
      state.bounds[i].copy(mesh.geometry.boundingSphere).applyMatrix4(clip);
      state.order[i] = i;
      // Shrink the entire clump about its ground contact, including meshes
      // whose origin is offset in the source file.
      if (batch.local) clip.multiply(inverseLocal);
      state.anchors[i].setFromMatrixPosition(clip);
    }
  }

  function restore(batch) {
    const state = batch.filter;
    if (!state || (!state.modified && batch.mesh.count === state.bounds.length)) return;
    state.scale.fill(1);
    state.modified = false;
    batch.mesh.instanceMatrix.array.set(state.source);
    batch.mesh.count = state.bounds.length;
    batch.mesh.instanceMatrix.needsUpdate = true;
    for (let i = 0; i < state.order.length; i++) state.order[i] = i;
  }

  function update(batches, camera, taper = false) {
    total = submitted = 0;
    if (camera) frustum.setFromProjectionMatrix(clip.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
    const zoom = camera && taper ? Math.max(1, camera.projectionMatrix.elements[5] / 1.43) : 1;
    if (camera && taper) eye.setFromMatrixPosition(camera.matrixWorld);
    for (const batch of batches) {
      const {mesh, filter} = batch;
      if (!filter) continue;
      const {source, bounds, order, anchors, scale} = filter;
      total += bounds.length;
      // Stereo draws need coverage for both eyes. Restore once on entering XR.
      if (!camera) { restore(batch); submitted += mesh.count; continue; }
      let count = 0, changed = false;
      const out = mesh.instanceMatrix.array;
      for (let i = 0; i < bounds.length; i++) {
        if (!frustum.intersectsSphere(bounds[i])) continue;
        const anchor = anchors[i];
        let weight = 1;
        if (taper) {
          const distance = eye.distanceTo(anchor) / zoom;
          if (distance >= 34) continue;
          if (distance > 22) {
            const t = (34 - distance) / 12;
            weight = Math.fround(t*t*(3-2*t));
          }
        }
        if (order[count] !== i || scale[count] !== weight) {
          order[count] = i;
          scale[count] = weight;
          const dst = count*16, src = i*16;
          for (let j = 0; j < 12; j++) out[dst+j] = source[src+j] * weight;
          out[dst+12] = source[src+12]*weight + anchor.x*(1-weight);
          out[dst+13] = source[src+13]*weight + anchor.y*(1-weight);
          out[dst+14] = source[src+14]*weight + anchor.z*(1-weight);
          out[dst+15] = source[src+15];
          changed = true;
        }
        count++;
      }
      mesh.count = count;
      submitted += count;
      if (changed) { filter.modified = true; mesh.instanceMatrix.needsUpdate = true; uploads++; }
    }
  }
  return {capture, restore, update, stats: () => ({submitted, total, uploads})};
}
