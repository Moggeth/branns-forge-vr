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
ALA = (0.018, 1.642)        # alar corners lifted ~8 mm in face_sculpt third pass
CHEEK = (0.050, 1.652)
BROW = (0.040, 1.706)
MOUTH = (0.052, 0.020, 1.613)       # mirrors widened PA_X/PA_Z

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


def _soft(a, n):
    """Cheap separable blur (~6 px at 1024) for colour halos around painted creases."""
    k = max(2, int(6*n/1024)); g = np.exp(-(np.arange(-2*k, 2*k+1)/k)**2); g /= g.sum()
    a = np.apply_along_axis(lambda r: np.convolve(r, g, 'same'), 0, a)
    return np.apply_along_axis(lambda r: np.convolve(r, g, 'same'), 1, a)


def face_maps(n=1024):
    """Returns (colour, roughness, height, ao) arrays for the face skin."""
    xx, zz = _grid(n)
    warm = TX.pnoise(n, 2.2, 211); cool = TX.pnoise(n, 1.9, 212); mot = TX.pnoise(n, 1.4, 213)
    pore = TX.pnoise(n, 0.55, 214, lo=40*n/512); pore2 = TX.pnoise(n, 0.35, 218, lo=120*n/512); sweat = np.clip((TX.pnoise(n, 1.6, 215) - 0.5)*2.4, 0, 1)
    brush = TX.pnoise(n, 1.1, 217, lo=6*n/512)                     # painterly mid-frequency mottling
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
    # LIKENESS pass (matches the resculpted broad bulb + flared alae): wing rim, nostril openings, deep smile folds,
    # chin dimple, extra crow's-feet fan and fine under-eye texture.
    stroke([(0.020, 1.648), (0.030, 1.644), (0.032, 1.636), (0.026, 1.629)], 0.0020, 0.75, 1.3)    # alar crease
    stroke([(0.005, 1.629), (0.012, 1.630), (0.019, 1.632)], 0.0020, 0.35, 0.6)                    # nostril rim (soft)
    stroke([(0.031, 1.638), (0.040, 1.626), (0.049, 1.612), (0.055, 1.596)], 0.0024, 0.65, 1.4)    # laugh line
    stroke([(0.0, 1.570), (0.0, 1.580)], 0.0020, 0.35, 1.0, mirror=False)                            # chin dimple
    stroke([(0.012, 1.588), (0.022, 1.590)], 0.0022, 0.25, 0.6)                                     # mentolabial
    for a, ln in ((-0.35, 0.021), (0.0, 0.024), (0.35, 0.020), (0.70, 0.014)):
        x0, z0 = 0.063, 1.683 + 0.004*a
        stroke([(x0, z0), (x0+ln*np.cos(a)*0.5, z0+ln*np.sin(a)*0.45), (x0+ln*np.cos(a), z0+ln*np.sin(a)*0.7)], 0.0011, 0.45, 1.0)
    for z0 in (1.676, 1.6715):                                                                     # lower-lid fine lines
        stroke([(0.027, z0), (0.040, z0-0.003), (0.053, z0+0.001)], 0.0009, 0.25, 0.5)
    lines = np.clip(acc['l'], 0, 1)*keep
    col = col*(1-lines[..., None]*0.70) + CREASE*lines[..., None]*0.70
    # crease warmth: blood-red halo around every fold (living skin, not ink lines)
    halo = np.clip(acc['l']*0.0 + _soft(np.clip(acc['l'], 0, 1), n), 0, 1)*keep
    col = col*(1-halo[..., None]*0.25) + ROSE*halo[..., None]*0.25
    # SECOND PASS ---- dropped round bulb (5 mm lower): blush across the bridge, two soft oval nostrils under the ball
    bridge = _blob(xx, zz, 0.0, 1.662, 0.020, 0.007, False)*0.55 + _blob(xx, zz, 0.024, 1.662, 0.012, 0.006)*0.35
    col = col*(1-bridge[..., None]*0.35) + ROSE*bridge[..., None]*0.35
    col = col*(1-0.25*_blob(xx, zz, 0.0, 1.627, 0.004, 0.0020, False)[..., None]) \
        + np.array((0.55, 0.20, 0.13))*0.25*_blob(xx, zz, 0.0, 1.627, 0.004, 0.0020, False)[..., None]   # columella warm
    # warm darker eyelids (upper lid skin + lid crease) with fine detail, plus socket depth
    lid = _blob(xx, zz, EYE[0], EYE[1]+0.007, 0.017, 0.006)
    crease = _line(xx, zz, [(0.024, 1.6945), (0.039, 1.6985), (0.055, 1.693)], 0.0014)
    lidc = np.clip(lid*0.55 + crease*0.6 + (TX.pnoise(n, 0.4, 219)-0.5)*0.15*lid, 0, 1)
    col = col*(1-lidc[..., None]*0.40) + np.array((0.56, 0.24, 0.15))*lidc[..., None]*0.40   # warm rosy lids
    # chin: natural darker skin around the chin, fading into stubble directly under the mouth (beard goes over it)
    chin = np.clip(_blob(xx, zz, 0.0, 1.578, 0.040, 0.022, False)*keep, 0, 1)
    col = col*(1-chin[..., None]*0.30) + np.array((0.40, 0.21, 0.15))*chin[..., None]*0.30
    stub_mask = np.clip(_blob(xx, zz, 0.0, 1.586, 0.034, 0.014, False)*keep, 0, 1)
    stub = np.clip((TX.pnoise(n, 0.18, 220, lo=160*n/512) - 0.45)*3.0, 0, 1)*stub_mask
    col = col*(1-stub[..., None]*0.45) + np.array((0.17, 0.085, 0.055))*stub[..., None]*0.45
    # bulb form shading: warm sub-surface red on the tip and wings, soft terminator under the bulb
    tipred = _blob(xx, zz, 0.0, 1.641, 0.022, 0.014, False) + 0.9*_blob(xx, zz, 0.021, 1.634, 0.010, 0.008)
    col = col*(1-np.clip(tipred, 0, 1)[..., None]*0.30) + np.array((0.74, 0.24, 0.15))*np.clip(tipred, 0, 1)[..., None]*0.30
    under = _blob(xx, zz, 0.0, 1.626, 0.020, 0.004, False)*keep
    col *= (1 - 0.28*under)[..., None]
    # HERO PASS: two dark nostril recesses on the lifted bulb underside (above the moustache), alar rim shadow,
    # and brow shadow pooled over the upper lid for a deeper, warmer gaze.
    nos = np.clip(_blob(xx, zz, 0.0085, 1.6370, 0.0034, 0.0021) + 0.5*_blob(xx, zz, 0.0100, 1.6390, 0.0048, 0.0030), 0, 1)
    col = col*(1-0.80*nos[..., None]) + np.array((0.09, 0.030, 0.020))*0.80*nos[..., None]
    alrim = _line(xx, zz, [(0.012, 1.6345), (0.019, 1.6365), (0.023, 1.6420)], 0.0013)
    col *= (1 - 0.35*alrim)[..., None]
    bshade = np.clip(_blob(xx, zz, 0.038, 1.6935, 0.022, 0.0055) + 0.6*_blob(xx, zz, 0.020, 1.690, 0.007, 0.008), 0, 1)
    col = col*(1-0.38*bshade[..., None]) + np.array((0.24, 0.10, 0.07))*0.38*bshade[..., None]

    # ---- freckles: dense on nose bridge and cheek apples, sparse elsewhere; individually sized
    rng = np.random.default_rng(216); fr = np.zeros((n, n)); K = int(4*n/512); yy, kx = np.mgrid[-K:K+1, -K:K+1]
    dens = 0.25 + 1.6*np.clip(apple*1.2 + _blob(xx, zz, 0.0, 1.660, 0.03, 0.02, False), 0, 1)
    cdf = (dens/dens.sum()).ravel().cumsum()
    for idx in np.searchsorted(cdf, rng.random(520)):   # restrained, like the hero face
        y, x = divmod(int(min(idx, n*n-1)), n); r = rng.uniform(0.9, 2.4)*n/512
        fr[np.ix_((y+np.arange(-K, K+1)) % n, (x+np.arange(-K, K+1)) % n)] += np.exp(-(kx*kx+yy*yy)/(r*r))*rng.uniform(0.25, 0.8)
    fr = np.clip(fr, 0, 1)*0.40*keep
    col = col*(1-fr[..., None]) + FRECK*fr[..., None]

    # ---- subtle painted AO: under brow, nose sides, alar groove, mouth corners, under cheeks, around ears
    ao = 1.0 - (0.22*_blob(xx, zz, 0.030, 1.694, 0.020, 0.006)
                + 0.24*_blob(xx, zz, 0.014, 1.660, 0.006, 0.016)
                + 0.30*_blob(xx, zz, 0.023, 1.637, 0.005, 0.006)
                + 0.18*_blob(xx, zz, 0.047, 1.606, 0.008, 0.010)*keep
                + 0.12*_blob(xx, zz, 0.075, 1.635, 0.012, 0.025)
                + 0.22*_blob(xx, zz, 0.088, 1.672, 0.006, 0.030))
    col *= ao[..., None]**1.2
    # under-beard: darker warm-brown skin along the jaw and under the chin so the beard hairline melts in (profile)
    jaw = np.clip(_line(xx, zz, [(0.0, 1.556), (0.040, 1.566), (0.068, 1.592), (0.080, 1.625)], 0.012)
                  + 0.8*_blob(xx, zz, 0.0, 1.552, 0.05, 0.012, False), 0, 1)*keep
    col = col*(1-jaw[..., None]*0.55) + np.array((0.22, 0.10, 0.06))*jaw[..., None]*0.55
    # neck seam: the bottom rows of the face plane fade to the flat body base tone (no visible paint edge)
    fade = np.clip((zz - 1.540)/0.022, 0, 1)[..., None]
    col = col*fade + BASE*(1-fade)

    # ---- height (normal map): wrinkles + sculpted pores + soft skin undulation
    h = acc['h']*keep*0.6 + pore*0.30 + pore2*0.18 + mot*0.25 + 0.4*apple
    rough = 0.58 + 0.08*pore - 0.14*sweat - 0.10*_blob(xx, zz, 0.0, NOSE_TIP[1], 0.014, 0.012, False) \
        - 0.06*_blob(xx, zz, 0.0, 1.74, 0.06, 0.02, False) + 0.08*lines           # oily nose tip & forehead sheen
    return np.clip(col, 0, 1), np.clip(rough, 0.32, 0.9), h, ao


def face_skin(n=1024):
    """Painterly warm face skin: (base colour, roughness, normal) for tmat(). Signature unchanged."""
    col, rough, h, _ = face_maps(n)
    return col, rough, TX.normal_from(h, 2.6)
