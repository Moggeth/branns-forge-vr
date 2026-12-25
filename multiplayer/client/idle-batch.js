import {Group, Matrix4, Mesh, Vector3} from 'three';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';

// For an authored rest pose only. Keep the original rig, sockets and material
// references intact. Build once on installation, never on a camera turn.
export function createIdleBatch(model, distance, name) {
  const root = new Group(), groups = new Map();
  root.name = name;
  root.visible = false;
  model.updateWorldMatrix(true, true);
  const inverse = new Matrix4().copy(model.matrixWorld).invert();
  let supported = true;
  model.traverseVisible(node => {
    if (!node.isMesh) return;
    const g = node.geometry;
    if (node.isSkinnedMesh || node.isInstancedMesh || Array.isArray(node.material) ||
        g.morphAttributes.position || g.drawRange.count !== Infinity || node.matrixWorld.determinant() <= 0) {
      supported = false;
      return;
    }
    const layout = Object.keys(g.attributes).sort().map(key => {
      const a = g.attributes[key];
      return [key, a.itemSize, a.normalized, a.array.constructor.name].join('/');
    });
    const key = [node.material.id, !!g.index, node.castShadow, node.receiveShadow, node.renderOrder,
      node.layers.mask, ...layout].join('|');
    const list = groups.get(key) || [];
    list.push(node);
    groups.set(key, list);
  });
  if (!supported || !groups.size) return null;
  function dispose() {
    model.visible = true;
    root.removeFromParent();
    for (const mesh of root.children) mesh.geometry.dispose();
  }
  for (const list of groups.values()) {
    const first = list[0];
    const pieces = list.map(node => node.geometry.clone().applyMatrix4(
      new Matrix4().multiplyMatrices(inverse, node.matrixWorld)));
    const geometry = pieces.length === 1 ? pieces[0] : mergeGeometries(pieces, false);
    if (pieces.length > 1) for (const piece of pieces) piece.dispose();
    if (!geometry) { dispose(); return null; }
    geometry.computeBoundingSphere();
    const mesh = new Mesh(geometry, first.material);
    mesh.castShadow = first.castShadow;
    mesh.receiveShadow = first.receiveShadow;
    mesh.renderOrder = first.renderOrder;
    mesh.layers.mask = first.layers.mask;
    mesh.matrixAutoUpdate = false;
    root.add(mesh);
  }
  const eye = new Vector3(), at = new Vector3();
  function update(camera, idle) {
    // Compare apparent distance so magnified sights keep full detail. Separate
    // enter and exit radii prevent rapid toggling along a distance boundary.
    const radius = (root.visible ? distance - 1 : distance) *
      Math.max(1, (camera?.projectionMatrix.elements[5] || 0) / 1.43);
    const use = !!(camera && idle && model.parent &&
      model.getWorldPosition(at).distanceToSquared(camera.getWorldPosition(eye)) > radius*radius);
    if (use && root.parent !== model.parent) model.parent.add(root);
    if (use) {
      root.position.copy(model.position);
      root.quaternion.copy(model.quaternion);
      root.scale.copy(model.scale);
    }
    root.visible = use;
    model.visible = !use;
    return use;
  }
  return {root, update, dispose};
}
