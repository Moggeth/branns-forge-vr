"""Brann face: hand-authored sculpt deformations for the MakeHuman head (run on body.data after attach_head()).

All edits are smooth Gaussian offsets in world space, masked so that:
  * the mouth aperture ellipse (PA_X/PA_Z/PA_C in build_brann.py) and the lip seat stay untouched,
  * the eye apertures (EyeL/EyeR bone heads) stay untouched, so lids still fit,
  * the back/top of the skull (outer head size, hair/goggle fit) never moves.
Tune each feature in the numbered blocks of sculpt(): each is a Gaussian (centre, radii) times an offset vector.
"""
import math
from mathutils import Vector as V

EYES = ((0.039, -0.088, 1.684), (-0.039, -0.088, 1.684))
MOUTH = (0.045, 0.0185, 1.613)          # PA_X, PA_Z, PA_C mirror of build_brann.py
STRENGTH = 1.0


def _ss(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a))); return t * t * (3 - 2 * t)


def _g(p, c, r):
    return math.exp(-(((p.x - c[0]) / r[0]) ** 2 + ((p.y - c[1]) / r[1]) ** 2 + ((p.z - c[2]) / r[2]) ** 2))


def _mask(p):
    """1 where the face may move; 0 on the lips, eye apertures and the back of the head."""
    mx, mz, mc = MOUTH
    r = (p.x / mx) ** 2 + ((p.z - mc) / mz) ** 2
    m = _ss(1.25, 2.6, r)
    for e in EYES:
        d = math.sqrt((p.x - e[0]) ** 2 + ((p.z - e[2]) * 1.35) ** 2)
        m *= _ss(0.017, 0.028, d)
    m *= _ss(-0.040, -0.075, p.y)        # front of the face only
    m *= _ss(1.555, 1.585, p.z) * (1 - _ss(1.735, 1.765, p.z))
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
    # nose bulb centre sits behind the tip; the bulb inflates radially from it (broad heroic nose)
    bulb = V((0, ty + 0.014, tz - 0.002))
    n = 0
    moved = []
    for v in vs:
        p = v.co.copy()
        m = _mask(p)
        if m <= 1e-4: continue
        d = V((0, 0, 0))
        # 1. broad, fleshy nose: radial inflate of the bulb + wider bridge
        w = _g(p, (0, ty + 0.006, tz - 0.002), (0.020, 0.020, 0.017))
        d += (p - bulb) * 0.42 * w
        d.y -= 0.0035 * _g(p, (0, ty, tz - 0.001), (0.012, 0.02, 0.010))           # tip forward
        w = _g(p, (0, ty + 0.012, tz + 0.020), (0.011, 0.03, 0.022))                 # bridge widen
        d.x += p.x * 0.45 * w
        # 2. flared alae: wings pushed out and forward either side of the tip
        for k in (-1, 1):
            w = _g(p, (k * 0.015, ty + 0.012, tz - 0.006), (0.009, 0.016, 0.008))
            d += V((k * 0.0090, -0.0040, 0.0005)) * w
            # alar crease groove behind the wing (reads in AO + silhouette)
            w = _g(p, (k * 0.025, ty + 0.020, tz - 0.004), (0.004, 0.02, 0.010))
            d += V((0, 0.0018, 0)) * w
        # 3. warm soft cheek apples, high and round (the smile pushes them up)
        for k in (-1, 1):
            w = _g(p, (k * 0.046, -0.095, 1.652), (0.022, 0.04, 0.018))
            d += V((k * 0.0030, -0.0090, 0.0020)) * w
            # cheek mass under the apple, broad and stocky
            w = _g(p, (k * 0.058, -0.08, 1.628), (0.025, 0.05, 0.022))
            d += V((k * 0.004, -0.003, 0)) * w
            # 4. heavy brow ridge and lowered outer brow (affable, weathered)
            w = _g(p, (k * 0.036, -0.10, 1.708), (0.024, 0.04, 0.008))
            d += V((0, -0.0045, -0.0008)) * w
            # nasolabial fold bulge (laugh line), outside the mouth mask
            w = _g(p, (k * 0.036, -0.10, 1.622), (0.008, 0.04, 0.014))
            d += V((k * 0.0015, -0.0025, 0)) * w
        # glabella knot between the brows
        d.y -= 0.0025 * _g(p, (0, -0.10, 1.703), (0.010, 0.04, 0.008))
        moved.append((v, d * (m * strength)))
    for v, d in moved:
        v.co += d
        if d.length > 1e-5: n += 1
    mesh.update()
    print('FACE_SCULPT nose_tip', tuple(round(c, 4) for c in tip), 'verts', n,
          'max_mm', round(max((d.length for _, d in moved), default=0) * 1000, 2))
    return tip
