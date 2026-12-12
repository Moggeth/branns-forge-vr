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


def _mask(p):
    """1 where the face may move; 0 on the lips, eye apertures and the back of the head."""
    mx, mz, mc = MOUTH
    r = (p.x / mx) ** 2 + ((p.z - mc) / mz) ** 2
    m = _ss(1.15, 2.3, r)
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
    bulb = V((0, ty + 0.017, tz - 0.001))   # bulb centre behind the tip: radial inflate -> round potato nose
    n = 0
    moved = []
    for v in vs:
        p = v.co.copy()
        m = _mask(p)
        if m <= 1e-4: continue
        d = V((0, 0, 0))
        # 1. broad, rounded, projecting bulb (much larger radius than before) + upturn (tip lifted, columella shown)
        w = _g(p, (0, ty + 0.008, tz - 0.001), (0.024, 0.024, 0.020))
        d += (p - bulb) * 0.62 * w
        # SECOND PASS: no blade tip. Broad (x-wide) forward fill instead of a narrow spike, then the whole bulb
        # mass filled ~5 mm downward into a fleshy ball; round off the leading edge so the tip reads as a sphere.
        d += V((0, -0.0030, 0.0008)) * _g(p, (0, ty, tz - 0.002), (0.022, 0.024, 0.016))   # soft projection
        fill = _g(p, (0, ty + 0.010, tz - 0.004), (0.022, 0.026, 0.016))
        d += V((0, -0.0016, -0.0050)) * fill                                                # bulb drops 5 mm
        d.x += p.x * 0.45 * _g(p, (0, ty + 0.008, tz - 0.006), (0.018, 0.02, 0.012))       # wider lower bulb
        d.y += 0.0030 * _g(p, (0, ty - 0.002, tz + 0.001), (0.0045, 0.006, 0.006))          # blunt the fin edge
        d.z += 0.0008 * _g(p, (0, ty + 0.004, tz - 0.012), (0.008, 0.02, 0.006))           # columella
        # broad fleshy bridge (no blade): widen and round the dorsum, soft hump above the bulb
        w = _g(p, (0, ty + 0.014, tz + 0.022), (0.013, 0.03, 0.026))
        d.x += p.x * 0.70 * w
        d.y -= 0.0022 * _g(p, (0, ty + 0.010, tz + 0.020), (0.008, 0.03, 0.020))
        # 2. alar wings: round lobes pushed out/forward, crisp crease groove behind each wing
        for k in (-1, 1):
            w = _g(p, (k * 0.017, ty + 0.014, tz - 0.006), (0.010, 0.017, 0.009))
            d += V((k * 0.0120, -0.0050, 0.0012)) * w
            w = _g(p, (k * 0.029, ty + 0.022, tz - 0.004), (0.004, 0.02, 0.011))
            d += V((0, 0.0032, 0)) * w
            # nostril underside tucked back so the openings shade
            w = _g(p, (k * 0.010, ty + 0.010, tz - 0.012), (0.006, 0.012, 0.004))
            d += V((0, 0.0020, 0.0010)) * w
        # 3. cheeks: high round apples (push forward/up), stocky mass under, nasolabial fold ridge
        for k in (-1, 1):
            w = _g(p, (k * 0.049, -0.095, 1.654), (0.022, 0.04, 0.017))
            d += V((k * 0.0035, -0.0115, 0.0028)) * w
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
    for v, d in moved:
        v.co += d
        if d.length > 1e-5: n += 1
    mesh.update()
    print('FACE_SCULPT nose_tip', tuple(round(c, 4) for c in tip), 'verts', n,
          'max_mm', round(max((d.length for _, d in moved), default=0) * 1000, 2))
    return tip
