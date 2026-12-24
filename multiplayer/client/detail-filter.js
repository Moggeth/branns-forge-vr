import {Frustum, Matrix4, Sphere} from 'three';

// The ten decoration meshes each span the whole courtyard. Three can reject a
// whole batch, but otherwise draws every mushroom, stone and leaf behind you.
// Keep source transforms in scatter order for partial terrain edits. Compact
// only the GPU-facing matrices, preserving draw order and the full bounds.
export function createDetailFilter() {
  const clip = new Matrix4(), frustum = new Frustum();
  let submitted = 0, total = 0, uploads = 0;

  function capture(batch) {
    const {mesh} = batch, array = mesh.instanceMatrix.array;
    const state = batch.filter ??= {
      source: new Float32Array(array.length),
      bounds: Array.from({length:mesh.count}, () => new Sphere()),
      order: new Uint32Array(mesh.count),
    };
    state.source.set(array);
    if (!mesh.geometry.boundingSphere) mesh.geometry.computeBoundingSphere();
    // Decoration groups and meshes live in world coordinates (identity parents).
    for (let i = 0; i < mesh.count; i++) {
      mesh.getMatrixAt(i, clip);
      state.bounds[i].copy(mesh.geometry.boundingSphere).applyMatrix4(clip);
      state.order[i] = i;
    }
  }

  function restore(batch) {
    const state = batch.filter;
    if (!state || batch.mesh.count === state.bounds.length) return;
    batch.mesh.instanceMatrix.array.set(state.source);
    batch.mesh.count = state.bounds.length;
    batch.mesh.instanceMatrix.needsUpdate = true;
    for (let i = 0; i < state.order.length; i++) state.order[i] = i;
  }

  function update(batches, camera) {
    total = submitted = 0;
    if (camera) frustum.setFromProjectionMatrix(clip.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
    for (const batch of batches) {
      const {mesh, filter} = batch;
      if (!filter) continue;
      const {source, bounds, order} = filter;
      total += bounds.length;
      // Stereo draws need coverage for both eyes. Restore once on entering XR.
      if (!camera) { restore(batch); submitted += mesh.count; continue; }
      let count = 0, changed = false;
      const out = mesh.instanceMatrix.array;
      for (let i = 0; i < bounds.length; i++) {
        if (!frustum.intersectsSphere(bounds[i])) continue;
        if (order[count] !== i) {
          order[count] = i;
          for (let j = 0; j < 16; j++) out[count*16+j] = source[i*16+j];
          changed = true;
        }
        count++;
      }
      mesh.count = count;
      submitted += count;
      if (changed) { mesh.instanceMatrix.needsUpdate = true; uploads++; }
    }
  }
  return {capture, restore, update, stats: () => ({submitted, total, uploads})};
}
