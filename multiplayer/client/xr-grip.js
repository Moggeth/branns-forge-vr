// Metres in the tracked controller's local frame. Rough ore bases are
// recessed around the centre, so they sit lower than flat bars and crystals.
export const GRIP_RADIUS = .045;
export function pickupLift(kind) {
  return kind.endsWith('Ore') ? .022 : .04;
}

// Parent to the tracked grip so late controller updates and rig motion
// move the pickup in the same frame. Reset local pose across XR sessions.
export function placePickup(visual, kind, grip, scene, aim) {
  const parent = grip || scene;
  if (visual.parent !== parent) parent.add(visual);
  visual.quaternion.identity();
  if (grip) visual.position.set(0, pickupLift(kind), 0);
  else visual.position.fromArray(aim.origin).addScaledVector(
    {x:aim.direction[0], y:aim.direction[1], z:aim.direction[2]}, .4);
}
