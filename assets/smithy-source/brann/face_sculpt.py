"""Brann face: hand-authored sculpt deformations for the MakeHuman head (run on body.data after attach_head()).

LIKENESS PASS (concept hero, left): big round upturned bulbous nose with flared alar wings, deep eye sockets under a
heavy brow, high round cheek apples, strong nasolabial smile folds, soft dimpled chin.

All edits are smooth Gaussian offsets in world space, masked so that:
  * the mouth aperture ellipse (PA_X/PA_Z/PA_C in build_brann.py) and the lip seat stay untouched,
  * the eye apertures (EyeL/EyeR bone heads) stay untouched, so lids still fit,
  * the back/top of the skull (outer head size, hair/goggle fit) never moves.
"""
import math
from mathutils import Vector as V

EYES = ((0.039, -0.088, 1.684), (-0.039, -0.088, 1.684))
MOUTH = (0.052, 0.020, 1.613)           # PA_X, PA_Z, PA_C mirror of build_brann.py (widened grin aperture)
STRENGTH = 1.0


def _ss(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a))); return t * t * (3 - 2 * t)


def _g(p, c, r):
    return math.exp(-(((p.x - c[0]) / r[0]) ** 2 + ((p.y - c[1]) / r[1]) ** 2 + ((p.z - c[2]) / r[2]) ** 2))


def _eye_d(p, e):
    return math.sqrt((p.x - e[0]) ** 2 + ((p.z - e[2]) * 1.35) ** 2)


def _mask(p, lo=1.15, hi=2.3):
    """1 where the face may move; 0 on the lips, eye apertures and the back of the head."""
    mx, mz, mc = MOUTH
    r = (p.x / mx) ** 2 + ((p.z - mc) / mz) ** 2
    m = _ss(lo, hi, r)
    for e in EYES:
        m *= _ss(0.017, 0.026, _eye_d(p, e))
    m *= _ss(-0.040, -0.075, p.y)        # front of the face only
    m *= _ss(1.545, 1.575, p.z) * (1 - _ss(1.735, 1.765, p.z))
    return m


def _nose_tip(verts):
    best = None
    for v in verts:
        c = v.co
        if abs(c.x) < 0.012 and 1.625 < c.z < 1.675 and (best is None or c.y < best.y): best = c.copy()
    return best or V((0, -0.125, 1.645))


def sculpt(mesh, strength=STRENGTH):
    """Deform the joined head skin in place. Call after attach_head(), before bvh_body / cut_mouth."""
    vs = mesh.vertices
    tip = _nose_tip(vs)
    tx, ty, tz = tip
    n = 0
    moved = []
    for v in vs:
        p = v.co.copy()
        m = _mask(p)
        if m <= 1e-4: continue
        d = V((0, 0, 0))
        # 3. cheeks: high round apples (push forward/up), stocky mass under, nasolabial fold ridge
        for k in (-1, 1):
            w = _g(p, (k * 0.049, -0.095, 1.654), (0.022, 0.04, 0.017))
            d += V((k * 0.0045, -0.0135, 0.0032)) * w
            w = _g(p, (k * 0.060, -0.08, 1.628), (0.026, 0.05, 0.022))
            d += V((k * 0.0045, -0.0035, 0)) * w
            # nasolabial fold: bulge on the cheek side, groove on the lip side (laugh line reads in shading)
            w = _g(p, (k * 0.040, -0.10, 1.624), (0.008, 0.04, 0.016))
            d += V((k * 0.0018, -0.0040, 0)) * w
            w = _g(p, (k * 0.031, -0.10, 1.628), (0.0045, 0.04, 0.014))
            d += V((0, 0.0022, 0)) * w
            # 4. eye sockets: heavy brow shelf forward, recess between brow and lid, hollow at the inner corner,
            #    bag/tear-trough shaping under the lower lid. Ring-shaped so the aperture itself never moves.
            w = _g(p, (k * 0.037, -0.10, 1.709), (0.025, 0.04, 0.008))
            d += V((0, -0.0055, -0.0010)) * w
            e = EYES[0 if k > 0 else 1]
            ring = math.exp(-((_eye_d(p, e) - 0.030) / 0.007) ** 2)
            d.y += 0.0030 * ring * _ss(1.676, 1.700, p.z)                       # upper socket recess
            d.y += 0.0024 * _g(p, (k * 0.019, -0.09, 1.688), (0.006, 0.03, 0.008))  # inner-corner hollow
            d.y -= 0.0016 * _g(p, (k * 0.041, -0.09, 1.664), (0.014, 0.03, 0.004))  # under-eye bag roll
            d.y += 0.0012 * _g(p, (k * 0.036, -0.09, 1.657), (0.016, 0.03, 0.003))  # tear trough below it
            # temple hollow behind the crow's feet
            d.y += 0.0015 * _g(p, (k * 0.070, -0.07, 1.690), (0.010, 0.04, 0.014))
        # glabella knot between the brows
        d.y -= 0.0028 * _g(p, (0, -0.10, 1.703), (0.010, 0.04, 0.008))
        # 5. chin: round forward ball with a subtle central dimple, soft mentolabial sulcus above it
        # SECOND PASS: broad, square-round chin (no triangle): wide shallow fill at the sides, centre point eased back
        d.y -= 0.0030 * _g(p, (0, -0.10, 1.575), (0.034, 0.05, 0.014))
        for k in (-1, 1):
            d += V((k * 0.0012, -0.0022, 0)) * _g(p, (k * 0.022, -0.10, 1.572), (0.012, 0.05, 0.014))
        d.y += 0.0012 * _g(p, (0, -0.11, 1.566), (0.008, 0.05, 0.008))
        d.y += 0.0016 * _g(p, (0, -0.10, 1.576), (0.0035, 0.05, 0.0040))
        d.y += 0.0014 * _g(p, (0, -0.10, 1.589), (0.015, 0.05, 0.003))
        moved.append((v, d * (m * strength)))
    # NOSE (third pass): the earlier additive passes flattened the MakeHuman nose into a 78 mm fin. They are gone;
    # this single pass keeps the base nose's real anatomy and adds only fleshy volume. The bulb is a radial
    # inflate, the wings are separate lobes behind supra-alar grooves, nostrils are carved up and back, and the
    # alar corners lift ~8 mm. Width stays near 0.054 (measured in the head probe). Topology is unchanged.
    for v, d in moved: v.co += d
    nose = []
    for v in vs:
        p = v.co.copy()
        if abs(p.x) > 0.050 or not (1.612 < p.z < 1.700) or p.y > ty + 0.050: continue
        nm = _mask(p, 1.02, 1.45)
        if nm <= 1e-4: continue
        d = V((0, 0, 0))
        # round, fleshy, stocky bulb: radial inflate about a centre behind the tip, slight forward-down heft
        c = V((0, ty + 0.011, tz - 0.002))
        d += (p - c) * 0.42 * _g(p, (0, ty + 0.004, tz - 0.001), (0.013, 0.013, 0.012))
        d += V((0, -0.0012, -0.0006)) * _g(p, (0, ty + 0.002, tz - 0.002), (0.009, 0.009, 0.008))
        # soft rounded dorsum, slightly broader, no ridge
        d.x += p.x * 0.22 * _g(p, (0, ty + 0.016, tz + 0.016), (0.010, 0.03, 0.015))
        d.y -= 0.0008 * _g(p, (0, ty + 0.012, tz + 0.014), (0.007, 0.03, 0.010))
        for k in (-1, 1):
            # raise alar corners and sides ~8 mm (no change on the centre line)
            d.z += 0.0080 * _g(p, (k * 0.019, ty + 0.022, tz - 0.007), (0.009, 0.03, 0.011))
            # alar wing: a rounded lobe out and forward
            d += V((k * 0.0042, -0.0030, 0.0006)) * _g(p, (k * 0.0155, ty + 0.016, tz - 0.003), (0.0055, 0.009, 0.0060))
            # supra-alar groove between bulb and wing; alar-facial crease between wing and cheek
            d.y += 0.0014 * _g(p, (k * 0.0105, ty + 0.009, tz + 0.003), (0.0020, 0.008, 0.0050))
            d.y += 0.0024 * _g(p, (k * 0.0225, ty + 0.024, tz - 0.001), (0.0024, 0.012, 0.0090))
            # nostrils: carve up and back into the underside, facing down and forward
            d += V((0, 0.0032, 0.0042)) * _g(p, (k * 0.0085, ty + 0.011, tz - 0.009), (0.0034, 0.0055, 0.0026))
        if d.length > 1e-6: nose.append((v, d * (nm * strength)))
    for v, d in nose: v.co += d
    moved += nose
    for v, d in moved:
        if d.length > 1e-5: n += 1
    mesh.update()
    print('FACE_SCULPT nose verts', len(nose))
    print('FACE_SCULPT nose_tip', tuple(round(c, 4) for c in tip), 'verts', n,
          'max_mm', round(max((d.length for _, d in moved), default=0) * 1000, 2))
    return tip
