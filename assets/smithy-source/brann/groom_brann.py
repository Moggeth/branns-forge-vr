# Brann groom: hair, beard, plaits, moustache, brows and goggles as designed lock-cluster geometry.
# Imported by build_brann.py. Every root is placed by ray-casting the real (MakeHuman) head skin, so
# nothing depends on hard-coded depth. A lock is a flattened, tapered tube with longitudinal ridges on
# its outer face and UVs that run along its length (u across, v along), so the strand texture follows it.
import math, bmesh, numpy as np
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree

G = {}            # builder globals (bvh_body, B, SK, MZ, TX ...)
HC = V((0, 0.012, 1.700))   # skull centre used for radial scalp casts
def init(g): G.update(g)

# ------------------------------------------------------------------ surface sampling
def cast(o, d):
    h = G['bvh_body'].ray_cast(o, d, 1.0)
    return (h[0], h[1]) if h[0] else (None, None)
def scalp(az, el, c=HC):
    """Skin point + normal in direction (az from front -Y toward +X, el up), cast inward from outside."""
    a, e = math.radians(az), math.radians(el)
    d = V((math.sin(a)*math.cos(e), -math.cos(a)*math.cos(e), math.sin(e)))
    p, n = cast(c + d*0.35, -d)
    return (p, n) if p else (c + d*0.1, d)
def facept(x, z):
    """Front skin point + normal (ray along +Y), the same surface the builder's front(x,z) samples."""
    p, n = cast(V((x, -1.0, z)), V((0, 1, 0)))
    return (p, n) if p else (V((x, -0.1, z)), V((0, -1, 0)))
def push_out(p, n, clear):
    """Keep p at least `clear` outside the skin (nearest-point test), moving along n."""
    q = G['bvh_body'].find_nearest(p)
    if q[0] is None: return p
    d = (p - q[0]).dot(q[1])
    return p + n*(clear - d) if d < clear else p

# ------------------------------------------------------------------ the lock primitive
def lock(bm, pts, nrm, wid, thk, ridges=3, ridge=0.35, M=10, on_vert=None, mat=0, uvs=None, v0=0.0, cap_root=True, soft=0.0):
    """Flattened tapered tube along pts. nrm = outward normals, wid/thk half extents per point.
    The outer face (+n) carries `ridges` longitudinal ridges; the inner face is flat against the skin.
    soft > 0: feathered root - the first `soft` fraction of the lock grows out of the skin (thickness and
    width ramp from a hair-thin sliver), no root cap, so the growth line reads as staggered strokes."""
    rings = []; L = 0.0; vv = [v0]
    if soft: cap_root = False
    for i in range(1, len(pts)): L += (pts[i]-pts[i-1]).length; vv.append(v0 + L*12)
    for i, p in enumerate(pts):
        tg = (pts[min(i+1, len(pts)-1)] - pts[max(i-1, 0)]).normalized()
        n = (nrm[i] - tg*nrm[i].dot(tg)).normalized(); s = n.cross(tg).normalized(); ring = []
        sc = 1.0
        if soft:
            r = min(1.0, (i/(len(pts)-1))/soft); sc = 0.03 + 0.97*(r*r*(3 - 2*r))
        for j in range(M):
            a = 2*math.pi*j/M; u = math.cos(a)*(0.12 + 0.88*sc if soft else 1.0); up = math.sin(a)
            h = thk[i]*up*sc
            if up > 0: h *= 1 + ridge*math.cos(u*math.pi*ridges)          # ridged outer face
            else: h *= 0.45                                                # flattened under-side
            v = bm.verts.new(p + s*(u*wid[i]) + n*h)
            if on_vert: on_vert(v, i/(len(pts)-1))
            ring.append((v, (j/M, vv[i])))
        rings.append(ring)
    fs = []
    for i in range(len(rings)-1):
        for j in range(M):
            a, b = rings[i][j], rings[i][(j+1) % M]; c, d = rings[i+1][(j+1) % M], rings[i+1][j]
            f = bm.faces.new((a[0], b[0], c[0], d[0])); fs.append((f, (a[1], (a[1][0] + 1.0/M, a[1][1]), (c[1][0] if (j+1) % M else 1.0, c[1][1]), d[1])))
    tip = bm.verts.new(pts[-1] + (pts[-1]-pts[-2]).normalized()*wid[-1]*0.55)
    if on_vert: on_vert(tip, 1.0)
    for j in range(M):
        a, b = rings[-1][j], rings[-1][(j+1) % M]
        fs.append((bm.faces.new((a[0], b[0], tip)), (a[1], (a[1][0]+1.0/M, a[1][1]), (a[1][0], vv[-1]+0.2))))
    if cap_root: fs.append((bm.faces.new([r[0] for r in rings[0]][::-1]), tuple(r[1] for r in rings[0][::-1])))
    uvl = bm.loops.layers.uv.verify()
    for f, uv in fs:
        f.material_index = mat
        for l, t in zip(f.loops, uv): l[uvl].uv = t
    return [f for f, _ in fs]

def taper(n, w0, w1, p=1.0, root=0.6):
    """Width profile: swells from the root (rooted, not a cut tube) then tapers to the tip."""
    out = []
    for i in range(n):
        t = i/(n-1); out.append((w0 + (w1-w0)*t**p)*min(1.0, root + (1-root)*t*6))
    return out

def bez(a, b, c, t): return a*(1-t)**2 + b*2*t*(1-t) + c*t*t

# ------------------------------------------------------------------ scalp hair
# Concept mane: one continuous wavy BULK shell over the whole scalp (no holes from any angle), then layered
# heavy / mid / fine locks that ride ON that bulk: an asymmetric quiff swept from a side part (part on his
# right, -X), big curved side wings with wind-lifted curls, temple cascades and a heavy nape fall.
PART_AZ = -24.0
def _hairline(az):
    return float(np.interp(abs(az), [0, 27, 52, 66, 78, 96, 115, 145, 180], [37, 40, 44, 27, 3, 10, -18, -33, -37]))
def _wrap(az): return (az + 180.0) % 360.0 - 180.0
def _dir(az, el):
    a, e = math.radians(az), math.radians(el)
    return V((math.sin(a)*math.cos(e), -math.cos(a)*math.cos(e), math.sin(e)))
def _skin_r(az, el):
    """Skull radius along (az, el), cast from INSIDE the skull outward so ears/eyelids never catch the ray
    (the outside-in cast is what made locks above the ear kink out like bent pipe)."""
    d = _dir(az, el); h = G['bvh_body'].ray_cast(HC + d*0.01, d, 0.3)
    if h[0] is not None: return (h[0] - HC).length, d, h[1]
    p, n = scalp(az, el); return (p - HC).length, d, n
def _med(a, k=5):
    a = np.asarray(a, float); r = k//2; pad = np.pad(a, r, mode='edge')
    return np.array([np.median(pad[i:i+k]) for i in range(len(a))])
def _blur(a, passes, axis=0, wrap=False):
    a = np.array(a, float)
    for _ in range(passes):
        if wrap: a = (np.roll(a, 1, axis) + 2*a + np.roll(a, -1, axis))/4
        else:
            b = a.copy(); sl = [slice(None)]*a.ndim
            lo, mid, hi = list(sl), list(sl), list(sl); lo[axis] = slice(0, -2); mid[axis] = slice(1, -1); hi[axis] = slice(2, None)
            b[tuple(mid)] = (a[tuple(lo)] + 2*a[tuple(mid)] + a[tuple(hi)])/4; a = b
    return a
def _relax(pts, passes):
    for _ in range(passes):
        pts = [pts[0]] + [(pts[i-1] + pts[i]*2 + pts[i+1])/4 for i in range(1, len(pts)-1)] + [pts[-1]]
    return pts
def _resample(pts, nrm, m):
    """Even arc-length resample of a dense (already relaxed) polyline -> m points; normals follow."""
    L = [0.0]
    for i in range(1, len(pts)): L.append(L[-1] + (pts[i] - pts[i-1]).length)
    out, on = [], []; j = 0
    for k in range(m):
        s = L[-1]*k/(m-1)
        while j < len(pts) - 2 and L[j+1] < s: j += 1
        f = (s - L[j])/max(1e-9, L[j+1] - L[j]); f = min(1.0, max(0.0, f))
        out.append(pts[j].lerp(pts[j+1], f)); on.append(nrm[j].lerp(nrm[j+1], f).normalized())
    return out, on
def bulk_h(az, el):
    """Height of the bulk mass above the skin at (az, el): crown rise, asymmetric quiff, wings, part dip, waves."""
    if el > 90: az, el = 180 - az, 180 - el
    az = _wrap(az); a = abs(az); line = _hairline(az)
    t = max(0.0, min(1.0, (el - line)/max(1.0, 89.6 - line)))
    h = 0.009 + 0.011*math.sin(math.pi*min(1.0, t*1.3))**0.7                              # crown volume
    h += 0.020*math.exp(-((az - 14)/30)**2)*math.exp(-((t - 0.30)/0.26)**2)               # swept quiff (toward +X)
    h += (0.019 if az > 0 else 0.015)*math.exp(-((a - 96)/30)**2)*math.exp(-((t - 0.22)/0.36)**2)  # billowing side wings
    h += 0.011*math.exp(-((a - 155)/42)**2)*(1 - 0.6*t)                                   # heavy nape / occiput mass
    h -= 0.005*math.exp(-((az - PART_AZ)/7.0)**2)*math.exp(-((t - 0.3)/0.3)**2)           # soft side part
    r = math.radians(az)
    h += 0.0030*math.sin(r*5 + t*3.2) + 0.0016*math.sin(r*9 - t*4.0)                       # broad sculpted wave masses
    edge = min(1.0, 0.12 + t*7.0) if a < 100 else min(1.0, 0.55 + t*5.0)                   # thin forehead line, full nape ends
    return max(0.0010, h*edge)

def bulk(bm, NA=96, NT=30):
    """Continuous wavy hair bulk from the hairline to the crown; longitudinal UV (v runs hairline -> crown).
    Skull radius and bulk height are median-filtered and blurred on the grid so the shell is one smooth mass."""
    uvl = bm.loops.layers.uv.verify(); rows = []; vs = []
    R = np.zeros((NT, NA)); H = np.zeros((NT, NA)); D = []
    for j in range(NT):
        t = j/(NT-1)*0.985; drow = []
        for i in range(NA):
            az = -180 + i*360.0/NA; line = _hairline(az); e = line + (89.6 - line)*t
            r, d, _ = _skin_r(az, e); R[j, i] = r; H[j, i] = bulk_h(az, e); drow.append(d)
        D.append(drow); vs.append(t*5.0)
    st = np.stack([np.roll(R, s, 1) for s in (-2, -1, 0, 1, 2)]); R = np.median(st, 0)       # kill stray hits
    R = _blur(_blur(R, 3, 1, True), 2, 0); H = _blur(_blur(H, 3, 1, True), 2, 0)
    H[0] = 0.0006
    for j in range(NT):
        rows.append([bm.verts.new(HC + D[j][i]*(R[j, i] + H[j, i])) for i in range(NA)])
    fs = []
    for j in range(NT-1):
        for i in range(NA):
            ni = (i+1) % NA; f = bm.faces.new((rows[j][i], rows[j][ni], rows[j+1][ni], rows[j+1][i])); f.smooth = True
            u0, u1 = i*8.0/NA, (i+1)*8.0/NA
            for l, uv in zip(f.loops, ((u0, vs[j]), (u1, vs[j]), (u1, vs[j+1]), (u0, vs[j+1]))): l[uvl].uv = uv
    top = bm.verts.new(sum((v.co for v in rows[-1]), V()) / NA + V((0, 0, 0.0015)))
    for i in range(NA):
        ni = (i+1) % NA; f = bm.faces.new((rows[-1][i], rows[-1][ni], top)); f.smooth = True
        for l, uv in zip(f.loops, ((i*8.0/NA, vs[-1]), ((i+1)*8.0/NA, vs[-1]), ((i+0.5)*8.0/NA, 5.2))): l[uvl].uv = uv
    return fs

def _scalp_lock(bm, path, layer, w0, w1, lift=0.0, n=14, ridges=3, on_vert=None, flick=0.0, fat=1.0, curl=0.0, ride=0.85):
    """Scalp lock riding ON the bulk (`ride` x bulk height) plus `lift` (swept volume). `flick` throws the tip
    outward from the head; `curl` adds a wind-lift: the tip rolls up (+Z) and back along the travel direction."""
    # sample densely, filter the skull radius (median + blur), relax the 3D path, then resample evenly:
    # no kinks, no right angles, every lock reads as one smooth C/S sculpted arc.
    N = max(24, n*3); rs, ds, ns, offs = [], [], [], []
    for i in range(N):
        t = i/(N-1); az, el = path(t); r, d, nn = _skin_r(az, el)
        offs.append(0.0015 + ride*bulk_h(az, el) + layer*0.0026 + lift*math.sin(math.pi*min(1.0, t*1.15))
                    + flick*(0.5 - 0.5*math.cos(math.pi*max(0.0, (t - 0.45)/0.55))))
        rs.append(r); ds.append(d); ns.append(nn)
    rs = _blur(_med(rs, 7), 6); offs = _blur(offs, 4)
    pts, nrm = [], []
    for i in range(N):
        t = i/(N-1); nn = (ds[i]*0.65 + ns[i]*0.35).normalized()
        q = HC + ds[i]*rs[i] + nn*offs[i]
        if curl: q += V((0, 0, 1))*curl*(0.5 - 0.5*math.cos(math.pi*max(0.0, (t - 0.5)/0.5)))
        pts.append(q); nrm.append(nn)
    pts = _relax(pts, 4); nrm = [v.normalized() for v in _relax(nrm, 6)]
    m = n + 2; pts, nrm = _resample(pts, nrm, m)
    thk = [fat*(0.0028 + 0.0058*(1-t)*min(1, t*6 + 0.35)) for t in (i/(m-1) for i in range(m))]
    return lock(bm, pts, nrm, taper(m, w0, w1, p=1.3), thk, ridges=ridges, ridge=0.45, on_vert=on_vert, M=10, v0=layer*0.37 + w0*40)

def _over(az, ang):
    """Path helper: elevations past the crown continue down the back of the head."""
    return (180 - az, 180 - ang) if ang > 90 else (az, ang)

def hair_bm(rng):
    bm = bmesh.new()
    bulk(bm)
    U = lambda a, b: float(rng.uniform(a, b))
    # 1. QUIFF: heavy locks off the front hairline, rising high and rolling back + across to his left (+X)
    for i in range(9):
        s = i/8; az0 = PART_AZ + 4 + s*66 + U(-3, 3); el0 = _hairline(az0) + 1.5
        span = 92 + U(-10, 10); drift = 38 + 22*s + U(-6, 6); ph = U(0, 6.28)
        path = lambda t, az0=az0, el0=el0, span=span, drift=drift, ph=ph: _over(az0 + drift*t + 7*math.sin(ph + 4*t)*t, el0 + span*t)
        _scalp_lock(bm, path, 2 + (i % 2), 0.024 - 0.004*abs(s - 0.35), 0.005, lift=0.026*(1.15 - 0.5*abs(s - 0.3)),
                    flick=0.010 + U(0, 0.006), fat=1.6, n=16, curl=0.004)
    # 2. TOP SWEEP from the part across the crown to the +X wing (three layers, outer layers lift more)
    for layer in range(3):
        for i in range(9):
            el_r = 46 + 36*(i + 0.5*(layer % 2))/9; az_r = PART_AZ - 0.35*(el_r - 46) + U(-2, 2)
            reach = 110 + U(-14, 14); drop = el_r - (8 + U(-6, 10)); ph = U(0, 6.28)
            path = lambda t, az_r=az_r, el_r=el_r, reach=reach, drop=drop, ph=ph: \
                (az_r + reach*t + 6*math.sin(ph + 3.5*t)*t, el_r + 10*math.sin(math.pi*t*0.8) - drop*t**1.5)
            _scalp_lock(bm, path, layer, 0.020 - 0.003*layer, 0.004, lift=0.008 + 0.004*layer,
                        flick=0.014 + 0.006*layer + U(0, 0.006), fat=1.25 + 0.1*layer, n=16, curl=0.006*layer)
    # 3. SMALL SIDE of the part: shorter locks combed down/back to his right (-X)
    for i in range(7):
        el_r = 44 + 38*i/6; az_r = PART_AZ - 6 - 0.35*(el_r - 44) + U(-2, 2); reach = 70 + U(-8, 10)
        path = lambda t, az_r=az_r, el_r=el_r, reach=reach: (az_r - reach*t, el_r - (el_r - 16)*t**1.3)
        _scalp_lock(bm, path, i % 2, 0.019, 0.004, lift=0.006, flick=0.016 + U(0, 0.006), fat=1.2, n=15, curl=0.004)
    # 4. CROWN fall: locks radiating from the whorl down the back of the head
    for i in range(10):
        az0 = 115 + 130*i/9 + U(-4, 4); el0 = 84 + U(-3, 3)
        path = lambda t, az0=az0, el0=el0: (az0 + 10*math.sin(3*t), el0 - 92*t)
        _scalp_lock(bm, path, 1 + i % 2, 0.022, 0.005, lift=0.006, flick=0.016, fat=1.3, n=16)
    for k in (1, -1):
        big = 1.15 if k > 0 else 0.92                   # uneven: the swept (+X) side carries more volume
        # 5. WINGS: substantial curved locks from the temple sweeping back over the ear, curling up in the wind
        for j in range(8):
            el0 = 50 - j*4.5 + U(-2, 2); az0 = 50 + j*3 + U(-3, 3); ph = U(0, 6.28)
            path = lambda t, el0=el0, az0=az0, ph=ph, k=k: (k*(az0 + 78*t + 5*math.sin(ph + 4*t)), el0 - 30*t + 22*max(0.0, t - 0.72)**1.2)
            _scalp_lock(bm, path, j % 3, 0.026*big, 0.006, lift=0.013*big, n=16,
                        flick=(0.026 + 0.008*(j % 2))*big, fat=1.4, curl=(0.014 + 0.006*(j % 3))*big)
        # 6. TEMPLE CASCADES: thick locks spilling over the temples in front of the ear
        for j in range(4):
            az0 = 56 + 5*j; el0 = 46 - 3*j
            path = lambda t, az0=az0, el0=el0, k=k: (k*(az0 + 16*t), el0 - 48*t)
            _scalp_lock(bm, path, j % 2, 0.018*big, 0.006, lift=0.006, n=14, flick=0.010, fat=1.3, curl=-0.002)
        # 7. NAPE: heavy locks falling round the ears and down the nape, ends curling out
        for j in range(9):
            az0 = 98 + j*10 + U(-3, 3)
            path = lambda t, az0=az0, k=k: (k*(az0 + 14*t - 6*math.sin(math.pi*t)), 62 - 104*t)
            _scalp_lock(bm, path, j % 3, 0.025, 0.007, lift=0.010, n=16, flick=0.020*big, fat=1.45, curl=0.005)
        # 7b. NAPE UNDERLAYER: broad S-curved masses that close the back down to the base of the skull
        for j in range(4):
            az0 = 132 + j*13
            path = lambda t, az0=az0, k=k: (k*(az0 + 9*math.sin(math.pi*t*1.5)), 40 - 84*t)
            _scalp_lock(bm, path, j % 2, 0.030, 0.009, lift=0.004, n=14, flick=0.012, fat=1.5, curl=0.003, ride=0.6)
        # 8. sideburns: soft overlapping locks from the temple down the cheek into the beard
        for j in range(3):
            path = lambda t, j=j, k=k: (k*(78 - 7*t - 5*j), 30 - 50*t - 2*j)
            _scalp_lock(bm, path, j, 0.016 - 0.002*j, 0.011, lift=0.003, n=12, fat=1.2)
    # 9. FLYAWAYS: fine wisps with lit edges breaking the silhouette
    for i in range(12):
        az0 = U(-150, 160); el0 = U(48, 82); d = U(-1, 1); ln = U(30, 55)
        path = lambda t, az0=az0, el0=el0, d=d, ln=ln: _over(az0 + d*25*t, el0 + (ln if abs(az0) < 70 else -ln)*t)
        _scalp_lock(bm, path, 3, 0.006, 0.0012, lift=0.006, n=10, ridges=2, flick=0.010, fat=0.6, curl=0.005)
    return bm

# ------------------------------------------------------------------ beard + plaits
def plait_axis(k):
    B = G['B']; s = 'L' if k > 0 else 'R'
    surface,normal=beard_surface(0.54*k,0.93)
    a=surface-normal*0.004; b = V(B['Braid'+s+'2'][1]) + V((0.0, -0.016, 0.0))
    b = b + V((0.002*k, -0.055, 0.0))            # plaits hang forward and apart, clear of the bib (same footprint)
    a = a + V((0.000*k, -0.013, 0.0))
    full = (b - a).length; L = full - (0.010 if k > 0 else 0.007)
    return a, (b - a).normalized(), L

def _ring(bm, c, ax, r, l, seg=28, mat=1):
    """Broad chased bronze binding: burnished barrel sleeve, rolled lips, two incised chase grooves and a
    raised knurled bead at the waist (the bead row alternates radius so it reads as hammered chasing)."""
    ax = ax.normalized(); s = ax.orthogonal().normalized(); u = ax.cross(s); rows = []
    prof = [(0.0, 0.90), (0.05, 1.0), (0.12, 1.04), (0.20, 1.02), (0.24, 0.98), (0.28, 1.03), (0.40, 1.06),
            (0.45, 1.13), (0.50, 1.15), (0.55, 1.13), (0.60, 1.06), (0.72, 1.03), (0.76, 0.98), (0.80, 1.02),
            (0.88, 1.04), (0.95, 1.0), (1.0, 0.90)]
    for f, rr in prof:
        row = []
        for i in range(seg):
            a = 2*math.pi*i/seg; kn = 1.0 + (0.025 if (0.44 < f < 0.56 and i % 2) else 0.0)
            row.append(bm.verts.new(c + ax*(l*(f - 0.5)) + (s*math.cos(a) + u*math.sin(a))*r*rr*kn))
        rows.append(row)
    fs = []
    for A, Bv in zip(rows, rows[1:]):
        fs += [bm.faces.new((A[i], A[(i+1) % seg], Bv[(i+1) % seg], Bv[i])) for i in range(seg)]
    uvl = bm.loops.layers.uv.verify()
    for f in fs:
        f.material_index = mat; f.smooth = True
        for lp in f.loops: lp[uvl].uv = (0.5, 0.5)
    return fs

def _strand_rope(bm, path, n, w0, w1, th0, curl=0.0, twist=0.0, strands=3, v0=0.0, M=10, normal_fn=None, sep=0.55):
    """A chunky multi-strand lock: `strands` sub-locks twisting about a shared centre path, swelling
    from the root and tapering to separated curled tips (negative-curl silhouette)."""
    cs = [path(i/(n-1)) for i in range(n)]
    for st in range(strands):
        pts, nrm, wid, thk = [], [], [], []
        for i in range(n):
            t = i/(n-1); p, nn = cs[i]
            tg = (cs[min(i+1, n-1)][0] - cs[max(i-1, 0)][0]).normalized()
            sd = nn.cross(tg).normalized()
            ph = st*2*math.pi/strands + twist*t
            w = (w0 + (w1 - w0)*t**1.2)*min(1.0, 0.55 + 4.5*t)
            off = sd*math.cos(ph)*w*sep*(1 + 0.6*t) + nn*math.sin(ph)*w*0.35
            off += sd*curl*math.sin(ph + 1.0)*max(0.0, t - 0.6)**2*2.5 + nn*curl*max(0.0, t - 0.7)**2*3.0
            pts.append(p + off); nrm.append(nn)
            wid.append(w*0.62); thk.append(th0*(1 - 0.75*t**1.4)*min(1.0, 0.6 + 4*t))
        lock(bm, pts, nrm, wid, thk, ridges=3, ridge=0.45, M=M, v0=v0 + st*0.31)

def beard_bm(bm, rng, bands):
    for k in (1,-1):
        a, ax, L = plait_axis(k)
        asym = 1.0 if k > 0 else 0.92
        # 1) two layers of rolling locks over the whole jaw: under-layer combed down, outer layer S-swaying
        #    and gathering toward the plaits; tips lift off the surface so edges break into curls.
        for layer in range(2):
            cnt = 17 if layer == 0 else 13
            for i in range(cnt):
                u = k*(0.04 + 0.95*(i + 0.5*layer)/cnt)
                lo = rng.uniform(0.0, 0.03) + 0.02*layer; hi = rng.uniform(0.84, 1.0)
                phase = rng.uniform(0, math.tau); n = 15
                pts, normals, widths, depths = [], [], [], []
                for step in range(n):
                    f = step/(n-1); t = lo + (hi-lo)*f
                    gather = (1 - 0.42*t*t) if abs(u) < 0.8 else (1 - 0.25*t)
                    drift = u*gather + 0.05*math.sin(math.pi*t)*math.sin(phase + 3.8*t)
                    p, nn = beard_surface(drift, t)
                    full = math.sin(math.pi*f)**0.5
                    ramp = min(1.0, 0.25 + f*4.0)          # soft root: no 6mm step where the outer layer starts
                    lift = 0.0016 + (0.0035*full + 0.0045*layer)*ramp + 0.006*max(0.0, f - 0.75)**1.5*4
                    pts.append(p + nn*lift); normals.append(nn)
                    widths.append(0.0014 + (0.0098 - 0.0012*layer)*full)
                    depths.append(0.0012 + 0.0058*full)
                lock(bm, pts, normals, widths, depths, M=10, ridges=3, ridge=0.30, v0=phase, soft=0.14)
        # 2) lush sideburn bridge: soft locks from the temple-cheek down over the jaw, overlapping the scalp
        #    sideburns above and the beard mass below so the two read as one continuous growth.
        for j in range(5):
            u0 = k*(0.97 - 0.05*j); n = 13; pts, normals, widths, depths = [], [], [], []
            for step in range(n):
                f = step/(n-1); t = 0.62*f
                p, nn = beard_surface(u0 - k*0.10*f*f, t)
                top = p + V((0, 0.002*(1-f), 0.010*(1-f)**1.6))          # rise up into the scalp sideburn
                pts.append(top + nn*(0.0012 + (0.0018 + 0.004*math.sin(math.pi*f) + 0.0015*j)*min(1.0, f*3.5))); normals.append(nn)
                widths.append(0.006 + 0.008*math.sin(math.pi*min(1, f*1.3 + 0.15))); depths.append(0.002 + 0.004*math.sin(math.pi*f))
            lock(bm, pts, normals, widths, depths, M=10, ridges=3, ridge=0.4, v0=0.2*j, soft=0.3)
        # 3) broad cheek C-curls rolling forward, the negative-space curls of the painting
        for c in range(5):
            u0 = k*(0.58 + 0.08*c); t0 = 0.08 + 0.15*c; rad = 0.22 + 0.03*c
            pts, normals, widths, depths = [], [], [], []
            for step in range(16):
                f = step/15; th = math.pi*0.1 + f*math.pi*1.6
                uu = u0 - k*rad*0.55*(1 - math.cos(th))*0.6; tt = min(0.98, t0 + rad*0.9*f + 0.05*math.sin(th))
                p, n = beard_surface(uu, tt)
                roll = math.sin(math.pi*f)
                pts.append(p + n*(0.005 + 0.009*roll + 0.004*max(0, f-0.8)*5)); normals.append(n)
                widths.append(0.0022 + 0.0090*roll**0.6); depths.append(0.0018 + 0.0060*roll**0.6)
            lock(bm, pts, normals, widths, depths, M=10, ridges=3, ridge=0.40, v0=c*0.3)
        # 4) the two chunky tumbling multi-strand locks: from the full chin they fall, twist and feed the plait
        r0 = .026
        for m in range(2):
            ustart = k*(0.20 + 0.30*m); t_end = 0.80
            def path(t, ustart=ustart, m=m):
                tt = 0.10 + t*t_end
                p, nn = beard_surface(ustart*(1 - 0.5*t) + k*0.54*0.5*t + k*0.03*math.sin(3.0*t + m), tt)
                tumble = 0.010*math.sin(math.pi*t)*(1 + 0.4*m)
                q = p + nn*(0.007 + tumble)
                if t > 0.7: q = q.lerp(a + ax*0.02 - V((0, 0.004, 0)), ((t - 0.7)/0.3)**2*0.8)
                return q, nn
            _strand_rope(bm, path, 18, 0.019 - 0.002*m, 0.013, 0.0068, curl=0.004, twist=2.6 + m, strands=3, v0=0.5*m)
        # 5) looser 3-strand woven plait, individually scalloped asymmetric fronts, bound by chased bronze
        ns = 40; side = V((1, 0, 0)); fwd = ax.cross(side).normalized()
        if fwd.y > 0: fwd = -fwd
        pitch = 0.080 if k > 0 else 0.086
        for st in range(3):
            pts, nrm, wd, th = [], [], [], []
            for j in range(ns):
                t = j/(ns-1)*0.80; ph = 2*math.pi*(t*L/pitch) + st*2*math.pi/3; r = r0*(1 - 0.28*t)
                cc = a + ax*(t*L); off = side*math.sin(ph)*r*0.66 + fwd*math.sin(2*ph)*r*0.34
                scal = 0.82 + 0.30*max(0.0, math.cos(ph))**2*asym       # each crossing bulges into a scallop
                pts.append(cc + off + fwd*0.004); nrm.append((off + fwd*0.004).normalized() if off.length > 1e-6 else fwd)
                wd.append(r0*.64*(1 - 0.24*t)*scal); th.append(r0*.56*(1 - 0.24*t)*scal)
            lock(bm, pts, nrm, wd, th, ridges=4, ridge=0.38, M=12, v0=st*0.33)
        # bindings: broad chased bronze sleeves; the woven strands end inside the lower sleeve
        for tb, ln in ((.58,.026),(.80,.017)):
            cb = a + ax*(tb*L) + fwd*0.004; rb = r0*(1 - 0.28*tb)*1.30
            _ring(bm, cb, ax, rb, ln)
            bands.append((cb - ax*ln*0.5, ax, rb*0.95)); bands.append((cb + ax*ln*0.5, ax, rb*0.95))
        # thick tapered tuft: rooted inside the end sleeve, flaring then drawing to a point (painting)
        cb = a + ax*(0.80*L + 0.006) + fwd*0.004; rb = r0*0.78*0.85
        for tf in range(9):
            ang = tf*2*math.pi/9 + rng.uniform(-0.2, 0.2); d = side*math.cos(ang) + fwd*math.sin(ang)
            q0 = cb - ax*0.006 + d*rb*0.35; q2 = a + ax*(L + 0.010 + 0.004*math.sin(3*ang)) + d*0.003
            pts = [bez(q0, cb + ax*0.013 + d*rb*1.05, q2, j/10) for j in range(11)]
            lock(bm, pts, [d]*11, taper(11, 0.0068, 0.0009, root=1.0), [0.0036*(1 - 0.75*j/10) for j in range(11)], ridges=2, v0=tf*0.2)
    # centre: full, soft, deep round chin - stacked tumbling locks between the plaits
    for i, x in enumerate((-0.020, -0.007, 0.007, 0.020)):
        p0, n0 = facept(x, 1.578); tgt = V((x*0.7, -0.130, 1.470 + 0.005*(i % 2)))
        mid = V((x*1.15, p0.y - 0.040, 1.532)); n = 14; pts, nrm = [], []
        for j in range(n):
            t = j/(n-1); q = bez(p0, mid, tgt, t) + V((0.004*math.sin(2.5*math.pi*t + i), 0, 0))
            nn = V((x*4, -1, -0.25*t)).normalized()
            pts.append(push_out(q + nn*0.002, nn, 0.005 + 0.014*math.sin(math.pi*t))); nrm.append(nn)
        lock(bm, pts, nrm, taper(n, 0.013, 0.003), [0.0052*(1 - 0.65*j/(n-1)) for j in range(n)], ridges=3)
    beard_edges(bm, rng)
    beard_blanket(bm)

def _grow(bm, pts, nrm, w, th, n, M=6, soft=0.35, v0=0.0, ridges=2):
    """Fine feather stroke: hair-thin at the skin, swelling a little, whisper tip."""
    wid = [w*(0.10 + 0.90*math.sin(math.pi*min(1.0, 0.06 + 0.94*i/(n-1)))**0.7) for i in range(n)]
    thk = [th*(1 - 0.6*i/(n-1)) for i in range(n)]
    # bury the root: first point sinks ~1mm under the skin along -n so no stub edge shows
    pts = [pts[0] - nrm[0]*0.0012] + list(pts[1:])
    lock(bm, pts, nrm, wid, thk, ridges=ridges, ridge=0.45, M=M, v0=v0, soft=soft)

def beard_edges(bm, rng):
    """Feathered growth line: staggered fine strokes rooted on the skin just outside the beard mass,
    tracing chin -> upper cheek -> sideburn, plus mouth-corner ground, a ragged lower-lip fringe and
    a few light flyaways. Replaces the hard cliff / flat-root staircase with a soft painterly edge."""
    U = lambda a, b: float(rng.uniform(a, b)); MZ = G['MZ']
    for k in (1, -1):
        # a) cheek/jaw growth line: two staggered rows of strokes running down into the beard
        for row in range(0):
            cnt = 0
            for i in range(cnt):
                u = k*min(1.0, 0.10 + 0.90*(i + 0.5*row + U(-0.3, 0.3))/cnt); a = abs(u)
                rx = 0.086*u; rz = 1.593 + 0.068*a**1.6 + U(0.0, 0.007) + 0.004*row*(1 - row)
                t1 = U(0.16, 0.30) + 0.06*row; n = 8; pts, nrm = [], []
                p0, n0 = facept(rx*1.01, rz + 0.003 - 0.002*row)
                p1, n1 = beard_surface(u*0.97, t1)
                sway = U(-1, 1)*0.002
                for j in range(n):
                    f = j/(n-1); nn = n0.lerp(n1, f).normalized()
                    q = p0.lerp(p1, f) + V((sway*math.sin(math.pi*f), 0, 0))
                    pts.append(push_out(q, nn, 0.0005 + 0.0035*f**0.8)); nrm.append(nn)
                _grow(bm, pts, nrm, U(0.0020, 0.0032), U(0.0011, 0.0017), n, v0=U(0, 3))
        # b) sideburn feathering: fine strokes on the temple-cheek blending scalp sideburn into beard
        for i in range(12):
            az0 = k*(68 + U(0, 16)); el0 = 34 - 34*(i + U(-0.6, 0.6))/23; ln = U(12, 22); n = 8; pts, nrm = [], []
            for j in range(n):
                f = j/(n-1); p, nn = scalp(az0 - k*(2 + U(0, 3))*f, el0 - ln*f)
                pts.append(p + nn*(0.0004 + 0.0052*f**0.8)); nrm.append(nn)
            _grow(bm, pts, nrm, U(0.0026, 0.0040), U(0.0013, 0.0019), n, soft=0.45, v0=U(0, 3))
        # c) mouth-corner ground: thick soft locks from beside the corner sweeping down/out into the beard
        #    (roots at |x| >= 0.044 so the 0.035 grin half width stays clear)
        for i in range(9):
            x0 = k*(0.044 + 0.010*(i % 3)/2 + U(0, 0.003)); z0 = MZ + 0.006 - 0.0035*i + U(-0.001, 0.001)
            p0, n0 = facept(x0, z0); p1, n1 = beard_surface(k*(0.30 + 0.05*i), U(0.30, 0.45))
            mid = p0.lerp(p1, 0.5) + n0*0.006 + V((k*0.004, 0, 0)); n = 10; pts, nrm = [], []
            for j in range(n):
                f = j/(n-1); nn = n0.lerp(n1, f).normalized()
                pts.append(push_out(bez(p0, mid, p1, f), nn, 0.0008 + 0.0055*math.sin(math.pi*min(1, f*1.2))**0.8)); nrm.append(nn)
            _grow(bm, pts, nrm, U(0.0042, 0.0058), U(0.0026, 0.0034), n, M=8, soft=0.25, v0=U(0, 3), ridges=3)
        # d) light flyaways lifting off the cheek fans
        for i in range(4):
            u0 = k*U(0.40, 0.98); t0 = U(0.12, 0.55); n = 9; pts, nrm = [], []; ph = U(0, 6.28)
            sw = U(0.04, 0.10); ln = U(0.18, 0.30)
            for j in range(n):
                f = j/(n-1); p, nn = beard_surface(u0 + k*sw*f, min(0.8, t0 + ln*f))
                pts.append(p + nn*(0.003 + 0.012*f*f) + V((0.0025*math.sin(ph + 5*f), 0, 0))); nrm.append(nn)
            _grow(bm, pts, nrm, U(0.0008, 0.0013), 0.0006, n, M=5, soft=0.2, v0=U(0, 3))
    # f) chin/side bulk wisps: soft curled strokes riding just outside the fan exterior (light-catching edge)
    for i in range(8):
        u0 = U(-0.95, 0.95); t0 = U(0.35, 0.75); n = 9; pts, nrm = [], []; ph = U(0, 6.28); s = 1 if u0 >= 0 else -1
        for j in range(n):
            f = j/(n-1); p, nn = beard_surface(u0 + s*0.05*f, min(0.95, t0 + 0.20*f))
            pts.append(p + nn*(0.002 + 0.006*math.sin(math.pi*f)) + V((0.002*math.sin(ph + 4*f), 0, 0))); nrm.append(nn)
        _grow(bm, pts, nrm, U(0.0012, 0.0020), U(0.0008, 0.0012), n, M=5, soft=0.25, v0=U(0, 3))
    # g) crown flyaways: fine wisps lifting off the swept top, catching rim light
    for i in range(14):
        az0 = U(-60, 60); el0 = U(55, 80); n = 9; pts, nrm = [], []; ph = U(0, 6.28); sw = U(18, 34)
        for j in range(n):
            f = j/(n-1); az = az0 + sw*f*(1 if az0 >= -8 else -1); el = el0 - 6*f
            try: h = float(bulk_h(az, el))
            except Exception: h = 0.02
            p, nn = scalp(az, el)
            pts.append(p + nn*(h + 0.002 + 0.007*f*f + 0.0015*math.sin(ph + 6*f))); nrm.append(nn)
        _grow(bm, pts, nrm, U(0.0007, 0.0012), 0.0005, n, M=5, soft=0.2, v0=U(0, 3))
    # e) ragged lower-lip fringe: little curls from just under the lower lip (<= ~6mm skin gap) into the chin
    for i in range(0):
        x = -0.028 + 0.056*i/12 + U(-0.002, 0.002); z0 = MZ - 0.0125 - U(0.0, 0.0025)
        n = 9; pts, nrm = [], []; ph = U(0, 6.28); cl = U(0.002, 0.004)*(1 if x >= 0 else -1)
        for j in range(n):
            f = j/(n-1); z = z0 - (z0 - 1.586)*f; xx = x*(1 + 0.25*f) + cl*math.sin(math.pi*f*1.3 + ph*0.2)*f
            p, nn = facept(xx, z); pts.append(p + nn*(0.0007 + 0.0045*f**0.9 + 0.002*max(0.0, f - 0.7)/0.3)); nrm.append(nn)
        _grow(bm, pts, nrm, U(0.0026, 0.0036), U(0.0015, 0.0020), n, M=6, soft=0.3, v0=U(0, 3))

def beard_blanket(bm, NU=44, NS=9):
    """Smooth curved underlayer: one continuous sheet from the lower-lip / cheek growth line down over the
    roots of all the larger locks, so the beard blends up to the lip and cheeks with no stroke seams.
    Top edge is buried in the skin; grin corridor (|x|<0.046) held below MZ-0.012."""
    MZ = G['MZ']; uv = bm.loops.layers.uv.verify(); rows = []
    for j in range(NS):
        s = j/(NS-1); row = []
        for i in range(NU+1):
            u = -1 + 2*i/NU; a = abs(u)
            root_z = 1.593 + 0.068*a**1.6
            b = min(1.0, a/0.50); b = b*b*(3 - 2*b)
            x = 0.086*u*(0.92 + 0.08*b)
            zt = (MZ - 0.013)*(1 - b) + (root_z + 0.009)*b
            if abs(x) < 0.046: zt = min(zt, MZ - 0.012)
            elif abs(x) < 0.056: zt = min(zt, MZ - 0.012 + 1.6*(abs(x) - 0.046))
            pt, nt = facept(x, zt); pb, nb = beard_surface(u*0.98, 0.34)
            nn = nt.lerp(nb, s).normalized()
            q = pt.lerp(pb, s*s*(3 - 2*s)) - nt*0.0008*(1 - s)
            h = 0.0001 + 0.0062*s**0.75 + 0.0012*math.sin(math.pi*s)*(0.5 + 0.5*math.cos(23*u))
            row.append(bm.verts.new(push_out(q, nn, h) if s > 0 else q))
        rows.append(row)
    for j in range(NS-1):
        for i in range(NU):
            f = bm.faces.new((rows[j+1][i], rows[j+1][i+1], rows[j][i+1], rows[j][i])); f.smooth = True
            for l, (a_, b_) in zip(f.loops, ((i, j+1), (i+1, j+1), (i+1, j), (i, j))):
                l[uv].uv = (a_*0.35, b_*0.22)

def beard_surface(u,t):
    """Exterior of the paired, full chin fans before the braids are tied: a deep, rounded chin bowl."""
    a=min(1,abs(u))
    root_x=0.086*u
    root_z=1.593+0.068*a**1.6
    root,_=facept(root_x,root_z)
    tip=V((0.060*u,-0.134+0.064*a**2,1.481+.056*a**2.2+.034*math.exp(-(a/0.20)**2)))
    mid=V((0.118*u,-0.186+0.112*a**2,(root_z+tip.z)/2+0.002))
    pos=bez(root,mid,tip,t)
    n=V((u*0.92,-(1-0.62*a*a),-0.14*t)).normalized()
    relief=0.0014*math.sin(math.pi*t)*(1+math.cos(41*u+1.9*t))
    return pos+n*(0.0014+relief),n

def undercoat(bm):
    """Continuous hair mass beneath the combed locks, close to the skin at the hairline."""
    uv = bm.loops.layers.uv.verify()
    def surface(rows, closed, us=1.0, vs=1.0):
        count=len(rows[0])
        for j in range(len(rows)-1):
            for i in range(count if closed else count-1):
                ni=(i+1)%count
                f=bm.faces.new((rows[j][i],rows[j][ni],rows[j+1][ni],rows[j+1][i]))
                f.smooth=True
                for loop,co in zip(f.loops,((i/count,j/len(rows)),((i+1)/count,j/len(rows)),
                    ((i+1)/count,(j+1)/len(rows)),(i/count,(j+1)/len(rows)))):
                    loop[uv].uv=(co[0]*us,co[1]*vs)
    rows=[]
    for j in range(16):
        t=j/15;row=[]
        for i in range(72):
            az=-180+i*5
            line=np.interp(abs(az),[0,27,52,66,78,96,115,145,180],[37,40,44,27,3,10,-15,-26,-28])
            e=line+(89.6-line)*t
            p,n=scalp(az,e)
            wave=0.6+0.4*math.cos(math.radians(az)*24+t*1.4)
            h=0.0007+0.004*min(1,t*12)+0.0025*wave*math.sin(math.pi*t)
            row.append(bm.verts.new(p+n*h))
        rows.append(row)
    surface(rows,True,10.0,2.5)
    bm.faces.new(rows[-1])
    # The beard grows out of the cheek and chin as one deep mass. The underside now runs well back under
    # the jaw on the flanks, so after performance.fit's forward push the profile reads as a thick
    # continuous volume from cheek to plait rather than a thin wedge.
    rows=[]
    underside=[]
    for j in range(17):
        t=j/16
        outer=[]; inner=[]
        for i in range(61):
            u=-1+2*i/60
            p,n=beard_surface(u,t)
            outer.append(bm.verts.new(p))
            depth=0.004+(0.030*(1-u*u)+0.030*abs(u)**1.5*(1-abs(u))*3.0)*math.sin(t*math.pi/2)
            q=p-n*depth
            if q.z < 1.53: q.y=min(q.y,-0.066)       # lower body stays in the full-push zone (clear of torso)
            inner.append(bm.verts.new(q))
        rows.append(outer)
        underside.append(inner)
    surface(rows[::-1],False,7.0,2.0)
    surface(underside,False,7.0,2.0)
    for outer,inner in ((rows[-1],underside[-1]),(underside[0],rows[0]),
                        ([r[0] for r in rows],[r[0] for r in underside]),
                        ([r[-1] for r in underside],[r[-1] for r in rows])):
        surface([outer,inner],False)



def build_hair(seed=7):
    """Scalp hair, beard and plaits as one bmesh; returns (bm, bands) with bands = [(centre, axis, radius)]."""
    rng = np.random.default_rng(seed); bm = hair_bm(rng); bands = []
    beard_bm(bm, rng, bands)
    undercoat(bm)
    bm.normal_update(); return bm, bands

def hair_bvh(bm): return BVHTree.FromBMesh(bm)

# ------------------------------------------------------------------ moustache (into the face bmesh, role 'mu')
def _cr(P, t):
    """Uniform Catmull-Rom through P (clamped ends): smooth C1 spline, no kinks."""
    m = len(P) - 1; x = min(max(t, 0.0), 1.0)*m; i = min(int(x), m - 1); s = x - i
    p0 = P[max(i-1, 0)]; p1 = P[i]; p2 = P[i+1]; p3 = P[min(i+2, m)]
    return 0.5*((2*p1) + (-p0 + p2)*s + (2*p0 - 5*p1 + 4*p2 - p3)*s*s + (-p0 + 3*p1 - 3*p2 + p3)*s*s*s)

# Bushy copper moustache spine (x, dz above MZ): from under the nose, sweeping diagonally down and out
# over the mouth corners, then lifting into a soft upturned curl.
MU_SPINE = [(0.001, 0.0205), (0.013, 0.0198), (0.027, 0.0170), (0.041, 0.0132), (0.055, 0.0104),
            (0.067, 0.0106), (0.078, 0.0138), (0.087, 0.0190), (0.092, 0.0250), (0.090, 0.0300)]

def moustache(fb, ROLE, mat):
    made = []
    def rec(v, t): ROLE[v] = ('mu', None); made.append(v)
    MZ = G['MZ']; rng = np.random.default_rng(23)
    U = lambda a, b: float(rng.uniform(a, b))
    def place(k, t, fan, depth):
        c = _cr([V((k*x, 0, MZ + z)) for x, z in MU_SPINE], t)
        full = math.sin(math.pi*min(1.0, t*1.02 + 0.02))**0.5
        vol = math.exp(-((t - 0.30)/0.32)**2)                           # thick volume in the centre sweep
        x = c.x; z = c.z + fan*(0.0034 + 0.00545*vol)*full
        # Depth from the UPPER-LIP skin band (z <= MZ+0.012), never the nose tip: the stache nestles under
        # the nose and wraps the muzzle instead of riding forward on top of it.
        y = G['SK'](max(-0.066, min(0.066, x)), min(z, MZ + 0.011))
        nn = V((0.70*k*t, -1, 0.05)).normalized()
        out = 0.0022 + 0.0050*full + 0.0040*vol*(1 - 0.5*abs(fan)) + depth + 0.004*t*t
        return x, y, z, nn, out, full, vol
    for k in (1, -1):
        # 13 overlapping sub-locks per side fanned top->bottom and stacked in depth: a full, bushy mass
        # rather than one tube. Bottom edge held >= MZ+0.009+w inside |x|<0.047 (grin half width 0.035).
        for layer in range(13):
            fan = -1.0 + 2.0*layer/12 + U(-0.06, 0.06); depth = 0.0016*(layer % 3)
            t_end = U(0.86, 1.0) if abs(fan) > 0.4 else U(0.94, 1.0); t0 = U(0.0, 0.05)
            n = 22; pts, norms, widths, thickness = [], [], [], []
            for j in range(n):
                t = t0 + (t_end - t0)*j/(n-1)
                x, y, z, nn, out, full, vol = place(k, t, fan, depth)
                w = 0.0011 + (0.0050 + 0.0022*vol)*full*(1 - 0.25*abs(fan))
                z += 0.0006*math.sin(7*t + layer)*full                    # splined wave, no straight stick
                if abs(x) < 0.047: z = max(z, MZ + 0.009 + w)              # grin clearance
                pts.append(V((x, y, z)) + nn*out); norms.append(nn)
                widths.append(w); thickness.append(0.0010 + (0.0040 + 0.0026*vol)*full)
            lock(fb, pts, norms, widths, thickness, ridges=2, ridge=0.22, M=8, on_vert=rec, mat=mat, v0=layer*0.29)
        # tiny wisps curling off the body and the upturned end
        for w_i in range(4):
            t0 = 0.35 + 0.17*w_i + U(-0.04, 0.04); fan = U(-0.8, 0.8); n = 9; pts, norms = [], []
            for j in range(n):
                f = j/(n-1); t = min(1.0, t0 + 0.16*f)
                x, y, z, nn, out, full, vol = place(k, t, fan, 0.003)
                z += 0.004*f*f*(1 if w_i % 2 else -0.4); x += k*0.003*f*f
                if abs(x) < 0.047: z = max(z, MZ + 0.010)
                pts.append(V((x, y, z)) + nn*(out + 0.0015*f)); norms.append(nn)
            lock(fb, pts, norms, taper(n, 0.0011, 0.0003, root=0.7), [0.0007*(1 - 0.6*j/(n-1)) for j in range(n)],
                 ridges=2, ridge=0.4, M=5, on_vert=rec, mat=mat)
    for v in made: ROLE[v] = ('mu', v.co.copy())
    return made

# ------------------------------------------------------------------ eyebrows (into the face bmesh, BrowLift data)
def brows(fb, brow, mat, rng):
    for k in (1, -1):
        asym = 1.0 if k > 0 else 0.82
        # THICK heavy expressive brows: start close to the glabella, wide, low on the ridge, heavy head
        # with hairs angled up then combing out to a flicked tail; asym keeps the cocked expression.
        def zline(t): return 1.7020 + 0.0105*asym*math.sin(math.pi*min(1, t*1.08)) - 0.005*t + 0.002*max(0, t-0.85)/0.15 - (0 if k > 0 else 0.0010)
        specs=[(0.0,1.0,0.0,0.0,.0105,.0052),(0.0,0.75,0.0030,0.0,.0080,.0040)]
        for i in range(12):
            specs.append((0.0+i*0.07,0.20+i*0.075,0.0022*math.sin(i*1.9)-0.001,0.0042*(1-0.04*i),0.0040 - 0.00015*i,0.0026))
        for t0, t1, dz, rise, w0, th in specs:
            n = 10; pts, nrm, ts = [], [], []
            for j in range(n):
                u = j/(n-1); t = t0 + (min(t1, 1.0) - t0)*u
                x = 0.011 + 0.066*t; z = zline(t) + dz + rise*u*u*(0.4 + t)
                p, nn = facept(k*x, z); pts.append(p + nn*(0.0022 + 0.0016*(1 - t))); nrm.append(nn); ts.append(t)
            lock(fb, pts, nrm, taper(n, w0, 0.0007, p=1.2, root=0.5), [th*(1.0 - 0.55*j/(n-1)) for j in range(n)],
                 ridges=3, ridge=0.5, M=7, on_vert=lambda v, u, ts=ts, n=n: brow.__setitem__(v, (k, ts[min(n-1, int(u*(n-1)+0.5))]*4)), mat=mat)

# ------------------------------------------------------------------ goggles (into the gear bmesh)
def _tube(bm, c, ax, r0, r1, l, seg=28):
    ax = ax.normalized(); s = ax.orthogonal().normalized(); u = ax.cross(s)
    ra = [bm.verts.new(c + (s*math.cos(2*math.pi*i/seg) + u*math.sin(2*math.pi*i/seg))*r0) for i in range(seg)]
    rb = [bm.verts.new(c + ax*l + (s*math.cos(2*math.pi*i/seg) + u*math.sin(2*math.pi*i/seg))*r1) for i in range(seg)]
    return [bm.faces.new((ra[i], ra[(i+1) % seg], rb[(i+1) % seg], rb[i])) for i in range(seg)], ra, rb

def _sweep(bm, pts, nrm, hw, hh, seg=12, ex=0.55, cap=True):
    """Smooth lofted band/rod along pts: soft superellipse section (half width hw[i], half height hh[i])."""
    rings = []
    for i, p in enumerate(pts):
        tg = (pts[min(i+1, len(pts)-1)] - pts[max(i-1, 0)]).normalized()
        n = (nrm[i] - tg*nrm[i].dot(tg)).normalized(); w = n.cross(tg).normalized(); ring = []
        for j in range(seg):
            a = 2*math.pi*(j + 0.5)/seg; c, s = math.cos(a), math.sin(a)
            x = math.copysign(abs(c)**ex, c); y = math.copysign(abs(s)**ex, s)
            ring.append(bm.verts.new(p + w*x*hw[i] + n*y*hh[i]))
        rings.append(ring)
    fs = [bm.faces.new((A[j], A[(j+1) % seg], Bv[(j+1) % seg], Bv[j])) for A, Bv in zip(rings, rings[1:]) for j in range(seg)]
    for f in fs: f.smooth = True
    if cap: fs += [bm.faces.new(rings[0][::-1]), bm.faces.new(rings[-1])]
    return fs

def _dome(bm, c, ax, r, h, seg=32, rings=9):
    """Sculpted convex lens: spherical cap (rim radius r, crown height h) so it catches a clean highlight."""
    ax = ax.normalized(); s = ax.orthogonal().normalized(); u = ax.cross(s); rows = []
    for k in range(rings):
        f = k/rings; rr = r*math.cos(f*math.pi/2); hh = h*math.sin(f*math.pi/2)
        rows.append([bm.verts.new(c + ax*hh + (s*math.cos(2*math.pi*i/seg) + u*math.sin(2*math.pi*i/seg))*rr) for i in range(seg)])
    tip = bm.verts.new(c + ax*h); fs = []
    for A, Bv in zip(rows, rows[1:]): fs += [bm.faces.new((A[i], A[(i+1) % seg], Bv[(i+1) % seg], Bv[i])) for i in range(seg)]
    fs += [bm.faces.new((rows[-1][i], rows[-1][(i+1) % seg], tip)) for i in range(seg)]
    for f in fs: f.smooth = True
    return fs

def goggles(gear, tag, torus, box, cyl, hbvh):
    def outer(p, n):          # first hit from outside on hair or skin
        best = None
        for bv in (G['bvh_body'], hbvh):
            h = bv.ray_cast(p + n*0.2, -n, 0.4)
            if h[0] and (best is None or (h[0] - (p + n*0.2)).length < (best[0] - (p + n*0.2)).length): best = h
        return best if best else (p, n)
    cups = []; lugs = []
    for k in (1, -1):
        # pushed up onto the forehead at the hairline, clear above the brows; uneven like the painting
        sp, sn = facept(0.039*k, 1.758 + (0.002 if k > 0 else -0.001))
        ax = (sn + V((-.18*k, -.50, .12 + (0.03 if k > 0 else 0.0)))).normalized()
        hh = outer(sp, sn)
        lift = (hh[0] - sp).dot(sn) if hh[0] is not None else 0.0
        base = sp + sn*(min(max(lift, 0.0), 0.010) + 0.003); cups.append((base, ax))   # rest on skin/fringe, never float
        R = 0.0270
        fs, _, _ = _tube(gear, base, ax, R*0.88, R*1.02, 0.020); tag(fs, 'copper')            # chunky bronze cup wall
        for f in fs: f.smooth = True
        tag(torus(gear, base + ax*0.0105, ax, R*0.97 + 0.0005, 0.0011, seg=36, rs=6), 'copper')  # fine knurl line
        tag(torus(gear, base + ax*0.0055, ax, R*1.03, 0.0024, seg=32, rs=6), 'copper')        # lower bead
        tag(torus(gear, base + ax*0.0200, ax, R + 0.0006, 0.0052, seg=36, rs=10), 'copper')   # fat rolled bezel
        tag(torus(gear, base + ax*0.0236, ax, R - 0.0046, 0.0022, seg=36, rs=6), 'copper')    # inner bevel step
        tag(torus(gear, base + ax*0.0168, ax, R - 0.0062, 0.0014, seg=32, rs=6), 'copper')    # lens retaining ring
        tag(_dome(gear, base + ax*0.0160, ax, R - 0.0058, 0.0062), 'glass')                    # convex lens
        s0 = ax.orthogonal().normalized(); u0 = ax.cross(s0)
        for i in range(8):                                                                      # subtle rivets
            a0 = 2*math.pi*(i + 0.5)/8; d = s0*math.cos(a0) + u0*math.sin(a0)
            q = base + ax*0.0115 + d*(R*1.02 + 0.0004)
            tag(cyl(gear, q, d, 0.0013, 0.0011, 8), 'copper')
        tag(torus(gear, base + ax*0.0012, ax, R*0.92, 0.0034, seg=32, rs=6), 'band')         # leather eyecup seal
        side = (V((k, 0, 0)) - ax*ax.x*k).normalized()
        lug = base + ax*0.008 + side*(R + 0.004)
        lugs.append(lug)
        tag(box(gear, lug, (0.009, 0.010, 0.013)), 'copper')                                    # temple lug
        tag(cyl(gear, lug + side*0.0048, side, 0.0024, 0.0016, 10), 'copper')                  # lug rivet
    # bridge: arched bronze bar between the bezels with a central boss
    (b1, a1), (b2, a2) = cups; ps = []
    for j in range(9):
        t = j/8; p0 = b1.lerp(b2, .30 + .40*t)
        ps.append(p0 + a1.lerp(a2, t)*.017 + V((0, 0, .006*math.sin(math.pi*t))))
    bp = _relax([ps[0]] + [bez(ps[0], ps[4] + V((0, 0, 0.003)), ps[8], j/16) for j in range(1, 16)] + [ps[8]], 2)
    bn = [((p - HC).normalized()) for p in bp]
    tag(_sweep(gear, bp, bn, [0.0036]*len(bp), [0.0030]*len(bp), seg=12, ex=0.8), 'copper')    # swept bronze bridge rod
    for q, a in ((bp[0], a1), (bp[-1], a2), (bp[5], None), (bp[-6], None)):                    # collars
        tg = (bp[1] - bp[0]) if a is not None else (bp[9] - bp[7])
        tag(torus(gear, q, tg.normalized(), 0.0040, 0.0012, seg=16, rs=6), 'copper')
    tag(cyl(gear, bp[8], a1.lerp(a2, 0.5), 0.0040, 0.0034, 16), 'copper')                    # central boss
    tag(torus(gear, bp[8] + a1.lerp(a2, 0.5).normalized()*0.0034, a1.lerp(a2, 0.5), 0.0034, 0.0010, seg=16, rs=6), 'copper')
    # head strap: one continuous rounded leather band from lug to lug, angled up over the mane and round the
    # back, relaxed taut and re-seated with clearance ON TOP of hair/skin so it never sinks into the head.
    CLR = 0.0042
    def seat(p, d, keep=True):
        h = outer(p, d)
        if h[0] is None: return p
        return h[0] + d*CLR if (not keep or (p - h[0]).dot(d) < CLR) else p
    core, cn = [], []
    for j in range(49):
        f = j/48; az = 82 + 196*f; el = 33 - 13*math.sin(math.pi*f) + 5*(f - 0.5); d = _dir(az, el)
        core.append(seat(HC + d*0.08, d, keep=False)); cn.append(d)
    for _ in range(4):
        core = _relax(core, 3); core = [seat(p, (p - HC).normalized()) for p in core]
    def lead(lug, end, endn):     # curved run from the lug, bowing outward, blending into the seated strap
        seg, nn = [], []
        for i in range(8):
            t = i/8; p = bez(lug, lug.lerp(end, 0.5) + endn*0.006, end, t); d = (p - HC).normalized()
            seg.append(p if i == 0 else seat(p, d)); nn.append(d)
        return seg, nn
    s1, n1 = lead(lugs[0], core[0], cn[0]); s2, n2 = lead(lugs[1], core[-1], cn[-1])
    pts = s1 + core + s2[::-1]; nrm = n1 + cn + n2[::-1]
    pts = _relax(pts, 3); pts = [pts[0]] + [seat(p, (p - HC).normalized()) for p in pts[1:-1]] + [pts[-1]]
    pts, nrm = _resample(pts, nrm, 64)
    N = len(pts); taper_w = [0.0085*min(1.0, 0.55 + 0.45*min(i, N-1-i)/3) for i in range(N)]
    tag(_sweep(gear, pts, nrm, taper_w, [0.0017]*N, seg=10, ex=0.45), 'band')                 # rounded leather band
    for i in range(2, N-2, 2):                                                                  # stitched edges
        tg = (pts[i+1] - pts[i-1]).normalized(); w = nrm[i].cross(tg).normalized()
        for s in (-1, 1): tag(box(gear, pts[i] + w*s*taper_w[i]*0.78 + nrm[i]*0.0016, (0.0016, 0.0007, 0.0004)), 'copper')
    for i, lug in ((2, lugs[0]), (N-3, lugs[1])):                                              # bronze keepers at the lugs
        tg = (pts[i+1] - pts[i-1]).normalized()
        tag(torus(gear, pts[i], tg, 0.0072, 0.0012, seg=20, rs=6), 'copper')
    mid = N//2; tg = (pts[mid+1] - pts[mid-1]).normalized()                                     # rear buckle
    tag(torus(gear, pts[mid] + nrm[mid]*0.0012, nrm[mid], 0.0095, 0.0016, seg=24, rs=6), 'copper')
    tag(cyl(gear, pts[mid] + nrm[mid]*0.0016, nrm[mid], 0.0018, 0.0012, 10), 'copper')
    return pts

# ------------------------------------------------------------------ hair material: auburn/copper strand map
def _smooth_noise(rng, n, cu, cv):
    """Tileable low-frequency 2D value noise (cv rows along v, cu cols across u), bicubic-ish upsample."""
    g = rng.random((cv, cu))
    yv = np.arange(n)/n*cv; xu = np.arange(n)/n*cu
    y0 = np.floor(yv).astype(int); x0 = np.floor(xu).astype(int)
    fy = yv - y0; fx = xu - x0; fy = fy*fy*(3 - 2*fy); fx = fx*fx*(3 - 2*fx)
    y1 = (y0 + 1) % cv; x1 = (x0 + 1) % cu
    a = g[y0][:, x0]; b = g[y0][:, x1]; c = g[y1][:, x0]; d = g[y1][:, x1]
    top = a + (b - a)*fx[None, :]; bot = c + (d - c)*fx[None, :]
    return top + (bot - top)*fy[:, None]

def _strand_map(n, seed):
    """1024 painterly strand map: hundreds of individually coloured thin wavy hairs grouped into clumps,
    per-hair breaks along v, chestnut / deep auburn body with copper lowlights. Breaks up 'brown straws'."""
    rng = np.random.default_rng(seed)
    vv = (np.arange(n)/n)[:, None]; uu = (np.arange(n)/n)[None, :]
    warp = (_smooth_noise(rng, n, 4, 3) - 0.5)*0.09 + (_smooth_noise(rng, n, 11, 8) - 0.5)*0.022
    wave = 0.010*np.sin(2*np.pi*(vv*3.0 + _smooth_noise(rng, n, 6, 2)*1.5))   # gentle S-wave along the lock
    U0 = (uu + warp + wave) % 1.0
    clump = 0.5 - 0.5*np.cos(2*np.pi*3*U0)
    h = 0.30*clump**0.8; tone = np.zeros((n, n)); cov = np.zeros((n, n))
    for Nf, amp, wob in ((22, 0.36, 0.006), (46, 0.26, 0.010), (90, 0.16, 0.014)):
        Uf = (U0 + wob*np.sin(2*np.pi*(vv*rng.uniform(4, 9) + rng.random()))) % 1.0
        fx = Uf*Nf; fid = np.floor(fx).astype(np.int64) % Nf; fr = fx - np.floor(fx)
        prof = np.clip(1 - np.abs(2*fr - 1), 0, 1)**0.55                       # rounded single hair
        br = rng.uniform(0.35, 1.0, Nf); ln = rng.uniform(0.6, 2.2, Nf); ph = rng.random(Nf)
        gap = ((vv*ln[fid] + ph[fid]) % 1.0) > 0.10                              # hairs end / start
        s = prof*br[fid]*gap
        h += amp*s; cov += s*amp
        tone += amp*s*rng.random(Nf)[fid]
    h *= 0.85 + 0.15*_smooth_noise(rng, n, 29, 13)
    h = (h - h.min())/(np.ptp(h) + 1e-9)
    tone = np.clip(tone/(cov + 1e-6), 0, 1)                                     # per-hair colour pick
    drift = _smooth_noise(rng, n, 5, 2)
    deep = np.array((.16, .062, .022)); auburn = np.array((.40, .165, .055))
    chest = np.array((.50, .245, .085)); copper = np.array((.70, .340, .100)); hi = np.array((.88, .58, .24))
    t3 = tone[..., None]; d3 = drift[..., None]
    body = auburn*(1 - t3) + chest*t3
    body = body*(1 - 0.55*d3*t3) + copper*0.55*d3*t3                            # copper lowlight bands
    col = deep + (body - deep)*(h[..., None]**0.75)
    col += (h[..., None]**5)*(hi - body)*0.55                                   # amber sheen on crowns
    gold = (tone > 0.86)[..., None]*h[..., None]                                 # sparse golden strands
    col += gold*(np.array((.86, .62, .28)) - col)*0.55
    col *= 0.62 + 0.38*clump[..., None]**0.45                                   # clump crevices
    rough = 0.60 + 0.22*(1 - h) + 0.04*drift
    return np.clip(col, 0, 1), np.clip(rough, 0.45, 0.85), G['TX'].normal_from(h, 4.2)

def hair_maps(n=512, seed=81):
    """Painterly strand map. Rows = v (along the lock), cols = u (across). Strands are individual fibres
    whose u-position wanders with v (no ruler-straight stripes), grouped into clumps with dark roots between
    them, plus broad copper/auburn wisps that drift diagonally. seed 91 (brows) is a darker cinnamon."""
    brow = (seed == 91)
    if not brow: return _strand_map(max(n, 1024), seed)
    rng = np.random.default_rng(seed)
    vv = np.arange(n)/n; uu = np.arange(n)/n
    warp = (_smooth_noise(rng, n, 4, 3) - 0.5)*0.10 + (_smooth_noise(rng, n, 9, 7) - 0.5)*0.025
    U = (uu[None, :] + warp) % 1.0                                  # wandering across-coordinate
    # clumps: 6 per lock width, each a rounded hump with a dark crevice between (real depth)
    clump = 0.5 - 0.5*np.cos(2*np.pi*6*U)
    # fibres: many fine strands of random phase/width
    h = 0.55*clump**0.7
    for f, a in ((23, 0.16), (47, 0.11), (97, 0.07), (181, 0.05)):
        ph = _smooth_noise(rng, n, 3, 5)*6.28
        h += a*(0.5 + 0.5*np.sin(2*np.pi*f*U + ph))**2
    # breakup along v: strands ending/starting, so it never reads as parallel cardboard
    h *= 0.80 + 0.20*_smooth_noise(rng, n, 31, 11)
    h = (h - h.min())/(np.ptp(h) + 1e-9)
    wisp = _smooth_noise(rng, n, 5, 2)                             # broad copper <-> auburn drift
    wisp2 = np.clip((_smooth_noise(rng, n, 17, 9) - 0.62)*4, 0, 1) # bright stray copper wisps
    if brow:
        deep = np.array((.15, .052, .022)); mid = np.array((.30, .110, .045)); hi = np.array((.42, .19, .08))
    else:
        deep = np.array((.17, .045, .018)); mid = np.array((.36, .110, .038)); hi = np.array((.60, .27, .075))
    auburn = np.array((.27, .065, .040)); copper = np.array((.52, .20, .055))
    tone = (auburn[None, None, :]*(1 - wisp[..., None]) + copper[None, None, :]*wisp[..., None])
    col = deep[None, None, :] + (mid[None, None, :] - deep[None, None, :])*(h[..., None]**0.8)
    col = col*0.55 + tone*0.45*(0.35 + 0.65*h[..., None])
    col += (h[..., None]**4)*(hi - mid)[None, None, :]*0.9                 # amber sheen on strand crowns
    col += wisp2[..., None]*h[..., None]*np.array((.12, .05, .012))*(0.6 if brow else 1.0)
    col *= (0.55 + 0.45*clump[..., None]**0.5)                              # crevice occlusion = depth
    rough = 0.62 + 0.20*(1 - h) + 0.05*wisp
    TX = G['TX']
    return np.clip(col, 0, 1), np.clip(rough, 0.45, 0.85), TX.normal_from(h, 3.6)
