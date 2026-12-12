# Brann portrait: authored face-only materials (head skin) + face sculpt hook. Imported by build_brann.py.
# Body/forearm/hand materials stay in textures_brann.py; this module owns only the face read.
#
# Texture space is the existing portrait_uv(): u = 0.5 + x/0.31, v = (z-1.535)/0.30 (front planar, world metres).
# Landmarks below are world (x, z) on that plane, mirrored in x. The mouth hole is never painted into (lips own it).
import numpy as np
import textures_brann as TX
from face_sculpt import sculpt  # noqa: F401  (re-export: PT.sculpt(body.data))

# ---- landmarks (world metres) -------------------------------------------------------------------------------
EYE = (0.039, 1.684)
NOSE_TIP = (0.0, 1.646)
ALA = (0.017, 1.638)
CHEEK = (0.050, 1.652)
BROW = (0.040, 1.706)
MOUTH = (0.045, 0.0185, 1.613)

# ---- palette (linear) ---------------------------------------------------------------------------------------
BASE = np.array((0.62, 0.33, 0.21))        # sun-and-forge tanned ruddy skin, warmer than the old pale peach
ROSE = np.array((0.70, 0.20, 0.13))        # cheek apples / nose rouge
COOL = np.array((0.36, 0.25, 0.25))        # purple-grey socket and stubble-shadow tone
OCHRE = np.array((0.70, 0.43, 0.22))       # warm light-catching planes (forehead, cheekbones)
FRECK = np.array((0.42, 0.18, 0.09))
CREASE = np.array((0.30, 0.12, 0.08))


def _grid(n):
    xx, zz = np.meshgrid((np.arange(n)/n - 0.5)*0.31, 1.535 + np.arange(n)/n*0.30)
    return xx, zz


def _blob(xx, zz, x, z, w, h, mirror=True):
    X = np.abs(xx) if mirror else xx
    return np.exp(-((X - x)/w)**2 - ((zz - z)/h)**2)


def _line(xx, zz, pts, width, mirror=True):
    """Soft painted stroke along a polyline [(x,z),...]: 1 on the line, gaussian falloff of `width`."""
    X = np.abs(xx) if mirror else xx
    d = np.full(xx.shape, 1e9)
    t_at = np.zeros(xx.shape)
    L = 0.0; segs = []
    for (ax, az), (bx, bz) in zip(pts, pts[1:]):
        l = np.hypot(bx-ax, bz-az); segs.append((ax, az, bx, bz, l, L)); L += l
    for ax, az, bx, bz, l, L0 in segs:
        t = np.clip(((X-ax)*(bx-ax) + (zz-az)*(bz-az))/(l*l), 0, 1)
        dd = np.hypot(X-(ax+t*(bx-ax)), zz-(az+t*(bz-az)))
        better = dd < d; d = np.where(better, dd, d); t_at = np.where(better, (L0 + t*l)/L, t_at)
    taper = np.sin(np.pi*np.clip(t_at, 0, 1))**0.7          # brush strokes taper at both ends
    return np.exp(-(d/width)**2)*taper


def face_maps(n=512):
    """Returns (colour, roughness, height, ao) arrays for the face skin."""
    xx, zz = _grid(n)
    warm = TX.pnoise(n, 2.2, 211); cool = TX.pnoise(n, 1.9, 212); mot = TX.pnoise(n, 1.4, 213)
    pore = TX.pnoise(n, 0.55, 214, lo=40); sweat = np.clip((TX.pnoise(n, 1.6, 215) - 0.5)*2.4, 0, 1)
    brush = TX.pnoise(n, 1.1, 217, lo=6)                      # painterly mid-frequency mottling
    mx, mz, mc = MOUTH
    mouth_r = (xx/mx)**2 + ((zz-mc)/mz)**2
    keep = np.clip((mouth_r - 1.0)/0.8, 0, 1)                # nothing painted inside the lip aperture

    # ---- base: warm tan with painterly warm/cool temperature shifts
    col = BASE[None, None, :]*(0.92 + 0.14*mot[..., None]) + (brush[..., None]-0.5)*np.array((0.06, 0.03, 0.01))
    col += np.clip(warm-0.45, 0, 1)[..., None]*np.array((0.10, 0.00, -0.03))
    col += np.clip(cool-0.55, 0, 1)[..., None]*np.array((-0.05, -0.005, 0.03))
    # warm light planes: forehead, cheekbones, nose bridge pick up ochre
    planes = _blob(xx, zz, 0.0, 1.745, 0.07, 0.03, False)*0.5 + _blob(xx, zz, 0.062, 1.668, 0.018, 0.010)*0.6 \
        + _blob(xx, zz, 0.0, 1.668, 0.008, 0.014, False)*0.5
    col = col*(1-planes[..., None]*0.35) + OCHRE*planes[..., None]*0.35

    # ---- rosy cheek apples, nose rouge, ear/forehead flush
    apple = _blob(xx, zz, CHEEK[0], CHEEK[1], 0.026, 0.020)
    rouge = _blob(xx, zz, 0.0, NOSE_TIP[1], 0.016, 0.012, False) + 0.8*_blob(xx, zz, ALA[0], ALA[1], 0.008, 0.007)
    flush = 0.35*_blob(xx, zz, 0.0, 1.735, 0.06, 0.02, False) + 0.5*_blob(xx, zz, 0.095, 1.67, 0.02, 0.04)  # brow & ear
    blush = np.clip(apple*0.62 + rouge*0.70 + flush, 0, 1)*(0.85 + 0.3*warm)
    col = col*(1-blush[..., None]*0.70) + ROSE*blush[..., None]*0.70

    # ---- eye sockets: cool, slightly purple, darker toward the inner corner; under-eye bag shadow
    socket = _blob(xx, zz, EYE[0]-0.002, EYE[1]+0.002, 0.024, 0.015)
    inner = _blob(xx, zz, 0.018, 1.682, 0.007, 0.010)
    bag = _line(xx, zz, [(0.024, 1.674), (0.040, 1.669), (0.056, 1.674)], 0.0028)
    cs = np.clip(socket*0.45 + inner*0.35 + bag*0.35, 0, 1)
    col = col*(1-cs[..., None]*0.45) + COOL*cs[..., None]*0.45*0.8

    # ---- line work: brow creases, crow's feet smile wrinkles, laugh lines, nose accents
    lines = np.zeros_like(xx); heights = np.zeros_like(xx)
    def stroke(pts, w, ink, depth, mirror=True):
        s = _line(xx, zz, pts, w, mirror); nonlocal_add(s, ink, depth)
    acc = {'l': lines, 'h': heights}
    def nonlocal_add(s, ink, depth):
        acc['l'] += s*ink; acc['h'] -= s*depth
    # forehead: three expressive, slightly wavy horizontal furrows, broken in the middle
    for i, z0 in enumerate((1.722, 1.734, 1.747)):
        wob = 0.002*(i-1)
        stroke([(0.006, z0+0.001), (0.022, z0+wob), (0.040, z0+0.002-wob), (0.058, z0-0.002)], 0.0016, 0.50, 0.9)
    # glabella: two short vertical worry creases + one between-brow bump crease
    stroke([(0.006, 1.694), (0.008, 1.709)], 0.0013, 0.45, 0.8)
    # brow-top crease following the heavy brow ridge
    stroke([(0.016, 1.717), (0.036, 1.720), (0.058, 1.712)], 0.0020, 0.30, 0.7)
    # crow's feet: individual fanned smile wrinkles at the outer eye corner, different lengths
    for a, ln, ink in ((-0.55, 0.016, 0.55), (-0.18, 0.019, 0.65), (0.18, 0.017, 0.55), (0.52, 0.013, 0.45), (-0.85, 0.011, 0.35)):
        x0, z0 = 0.060, 1.684 + 0.6*a*0.004
        stroke([(x0, z0), (x0+ln*np.cos(a)*0.55, z0+ln*np.sin(a)*0.5), (x0+ln*np.cos(a), z0+ln*np.sin(a)*0.8)], 0.0013, ink, 0.9)
    # lower-lid smile creases (the "smiling eyes" of the concept)
    stroke([(0.026, 1.670), (0.040, 1.664), (0.054, 1.669)], 0.0015, 0.45, 0.8)
    stroke([(0.030, 1.662), (0.044, 1.657), (0.056, 1.661)], 0.0013, 0.30, 0.6)
    # laugh lines: from the alar crease down and out around the mouth corner (outside the hole)
    stroke([(0.023, 1.641), (0.034, 1.628), (0.044, 1.614), (0.050, 1.598)], 0.0022, 0.60, 1.2)
    stroke([(0.044, 1.632), (0.054, 1.620), (0.060, 1.606)], 0.0015, 0.30, 0.6)            # secondary cheek fold
    # alar crease and nostril accent, nose-bridge side shading
    stroke([(0.013, 1.645), (0.021, 1.643), (0.024, 1.636), (0.019, 1.631)], 0.0016, 0.70, 1.0)
    stroke([(0.004, 1.632), (0.011, 1.633), (0.016, 1.635)], 0.0018, 0.80, 0.4)              # nostril shadow
    lines = np.clip(acc['l'], 0, 1)*keep
    col = col*(1-lines[..., None]*0.70) + CREASE*lines[..., None]*0.70

    # ---- freckles: dense on nose bridge and cheek apples, sparse elsewhere; individually sized
    rng = np.random.default_rng(216); fr = np.zeros((n, n)); yy, kx = np.mgrid[-4:5, -4:5]
    dens = 0.25 + 1.6*np.clip(apple*1.2 + _blob(xx, zz, 0.0, 1.660, 0.03, 0.02, False), 0, 1)
    cdf = (dens/dens.sum()).ravel().cumsum()
    for idx in np.searchsorted(cdf, rng.random(900)):
        y, x = divmod(int(min(idx, n*n-1)), n); r = rng.uniform(0.9, 2.4)
        fr[np.ix_((y+np.arange(-4, 5)) % n, (x+np.arange(-4, 5)) % n)] += np.exp(-(kx*kx+yy*yy)/(r*r))*rng.uniform(0.25, 0.8)
    fr = np.clip(fr, 0, 1)*0.55*keep
    col = col*(1-fr[..., None]) + FRECK*fr[..., None]

    # ---- subtle painted AO: under brow, nose sides, alar groove, mouth corners, under cheeks, around ears
    ao = 1.0 - (0.22*_blob(xx, zz, 0.030, 1.694, 0.020, 0.006)
                + 0.24*_blob(xx, zz, 0.014, 1.660, 0.006, 0.016)
                + 0.30*_blob(xx, zz, 0.023, 1.637, 0.005, 0.006)
                + 0.18*_blob(xx, zz, 0.047, 1.606, 0.008, 0.010)*keep
                + 0.12*_blob(xx, zz, 0.075, 1.635, 0.012, 0.025)
                + 0.22*_blob(xx, zz, 0.088, 1.672, 0.006, 0.030))
    col *= ao[..., None]**1.2

    # ---- height (normal map): wrinkles + sculpted pores + soft skin undulation
    h = acc['h']*keep*0.6 + pore*0.35 + mot*0.25 + 0.4*apple
    rough = 0.58 + 0.08*pore - 0.14*sweat - 0.10*_blob(xx, zz, 0.0, NOSE_TIP[1], 0.014, 0.012, False) \
        - 0.06*_blob(xx, zz, 0.0, 1.74, 0.06, 0.02, False) + 0.08*lines           # oily nose tip & forehead sheen
    return np.clip(col, 0, 1), np.clip(rough, 0.32, 0.9), h, ao


def face_skin(n=512):
    """Painterly warm face skin: (base colour, roughness, normal) for tmat(). Signature unchanged."""
    col, rough, h, _ = face_maps(n)
    return col, rough, TX.normal_from(h, 2.6)
