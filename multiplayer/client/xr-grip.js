// Metres in the tracked controller's local frame. Rough ore bases are
// recessed around the centre, so they sit lower than flat bars and crystals.
export const GRIP_RADIUS = .045;
export function pickupLift(kind) {
  return kind.endsWith('Ore') ? .022 : .04;
}
