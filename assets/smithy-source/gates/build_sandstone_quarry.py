# Sandstone Quarry gateway: "The Sun Scarab"
# Deterministic Blender 4.5 build script. Generates output/sandstone_quarry.glb + .json
# All geometry authored in GODOT coordinates (x right, y up, +z to viewer), converted to Blender (x,-z,y).
import bpy, bmesh, math, os, json, random, sys
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "output")
os.makedirs(OUT, exist_ok=True)
random.seed(1213)
RNG = random.Random(1213)
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)

def lin(c):
    return tuple(max(0.0, x) ** 2.2 for x in c)

# ---------------------------------------------------------------- mesh builder
TINT = [(1.0, 1.0, 1.0)]

class MB:
    def __init__(self):
        self.v = []; self.c = []; self.uv = []; self.f = []; self.m = []
    def av(self, p, c=None, uv=None):
        self.v.append((float(p[0]), float(p[1]), float(p[2])))
        self.c.append(c if c is not None else TINT[-1])
        self.uv.append(uv)
        return len(self.v) - 1
    def af(self, ids, mat):
        if len(set(ids)) < 3:
            return
        self.f.append(list(ids)); self.m.append(mat)

STATIC = MB()
PARTS = {}  # name -> (MB, pivot)

def loft(mb, rings, mat, closed=True, cap0=False, cap1=False, matfn=None, cols=None, uvs=None):
    idx = []
    for i, r in enumerate(rings):
        row = []
        for j, p in enumerate(r):
            c = cols[i][j] if cols else None
            u = uvs[i][j] if uvs else None
            row.append(mb.av(p, c, u))
        idx.append(row)
    for i in range(len(idx) - 1):
        a, b = idx[i], idx[i + 1]
        mt = mat
        if len(a) == 1 and len(b) == 1:
            continue
        if len(a) == 1 or len(b) == 1:
            ring = b if len(a) == 1 else a
            pt = a[0] if len(a) == 1 else b[0]
            m = len(ring)
            for j in range(m if closed else m - 1):
                mt = matfn(i, j) if matfn else mat
                if len(a) == 1:
                    mb.af([pt, ring[(j + 1) % m], ring[j]], mt)
                else:
                    mb.af([ring[j], ring[(j + 1) % m], pt], mt)
            continue
        m = len(a)
        for j in range(m if closed else m - 1):
            mt = matfn(i, j) if matfn else mat
            mb.af([a[j], a[(j + 1) % m], b[(j + 1) % m], b[j]], mt)
    if cap0 and len(idx[0]) > 2:
        mb.af(idx[0][::-1], mat)
    if cap1 and len(idx[-1]) > 2:
        mb.af(idx[-1], mat)
    return idx

def lathe(mb, prof, xf, mat, segs=16, matfn=None, rfn=None, cols=None):
    rings = []
    for k, (r, h) in enumerate(prof):
        if r < 1e-6:
            rings.append([xf(0.0, h, 0.0)])
        else:
            ring = []
            for s in range(segs):
                a = 2 * math.pi * s / segs
                rr = r * (rfn(a, k) if rfn else 1.0)
                ring.append(xf(rr * math.cos(a), h, rr * math.sin(a)))
            rings.append(ring)
    loft(mb, rings, mat, closed=True, cap0=True, cap1=True, matfn=matfn)

def XF(c, s=(1, 1, 1), axis='y'):
    if axis == 'y':
        return lambda x, y, z: (c[0] + x * s[0], c[1] + y * s[1], c[2] + z * s[2])
    if axis == 'z':  # lathe axis along +z (facing viewer)
        return lambda x, y, z: (c[0] + x * s[0], c[1] + z * s[1], c[2] + y * s[2])
    if axis == 'x':
        return lambda x, y, z: (c[0] + y * s[0], c[1] + x * s[1], c[2] + z * s[2])

def ellipsoid(mb, c, s, mat, segs=20, rings=12, rfn=None):
    prof = [(math.sin(math.pi * i / rings), -math.cos(math.pi * i / rings)) for i in range(rings + 1)]
    lathe(mb, prof, XF(c, s), mat, segs, rfn=rfn)

def crect(x0, x1, z0, z1, y, ch):
    if ch <= 0:
        return [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)]
    return [(x0 + ch, y, z0), (x1 - ch, y, z0), (x1, y, z0 + ch), (x1, y, z1 - ch),
            (x1 - ch, y, z1), (x0 + ch, y, z1), (x0, y, z1 - ch), (x0, y, z0 + ch)]

def bbox(mb, x0, x1, y0, y1, z0, z1, mat, ch=0.0, F=None):
    if ch > 0:
        rings = [crect(x0 + ch, x1 - ch, z0 + ch, z1 - ch, y0, ch * 0.6), crect(x0, x1, z0, z1, y0 + ch, ch),
                 crect(x0, x1, z0, z1, y1 - ch, ch), crect(x0 + ch, x1 - ch, z0 + ch, z1 - ch, y1, ch * 0.6)]
        # inset rings have 8 pts as well
    else:
        rings = [crect(x0, x1, z0, z1, y0, 0), crect(x0, x1, z0, z1, y1, 0)]
    if F:
        rings = [[F(*p) for p in r] for r in rings]
    loft(mb, rings, mat, cap0=True, cap1=True)

def rrect(x0, x1, z0, z1, y, r, nf=3, ns=3, cs=3):
    C = [((x1 - r, z1 - r), 0), ((x1 - r, z0 + r), -90), ((x0 + r, z0 + r), -180), ((x0 + r, z1 - r), -270)]
    pts = []
    for i, ((cx, cz), a0) in enumerate(C):
        arc = []
        for k in range(cs + 1):
            a = math.radians(a0 + 90 - 90 * k / cs)
            arc.append((cx + r * math.cos(a), y, cz + r * math.sin(a)))
        pts += arc
        n = ns if i % 2 == 0 else nf
        (ncx, ncz), na0 = C[(i + 1) % 4]
        a = math.radians(na0 + 90)
        nxt = (ncx + r * math.cos(a), y, ncz + r * math.sin(a))
        last = arc[-1]
        for k in range(1, n):
            t = k / n
            pts.append((last[0] + (nxt[0] - last[0]) * t, y, last[2] + (nxt[2] - last[2]) * t))
    return pts

def tube(mb, path, rad, mat, segs=8, cap=True, cols=None):
    n = len(path)
    rings = []
    P = [Vector(p) for p in path]
    prev_n = None
    for i in range(n):
        t = (P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized()
        ref = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
        nn = ref.cross(t).normalized()
        if prev_n is not None and nn.dot(prev_n) < 0:
            nn = -nn
        prev_n = nn
        bb = t.cross(nn)
        r = rad(i / max(1, n - 1)) if callable(rad) else rad
        rings.append([tuple(P[i] + (nn * math.cos(2 * math.pi * s / segs) + bb * math.sin(2 * math.pi * s / segs)) * r)
                      for s in range(segs)])
    loft(mb, rings, mat, cap0=cap, cap1=cap, cols=cols)

def sweep2(mb, path, prof, mat, closed_path=False, nsign=1.0, matfn=None):
    """path: list of (x,y) in XY plane; prof: closed list of (n, z); n offset along in-plane normal."""
    n = len(path)
    rings = []
    for i in range(n):
        if closed_path:
            a = path[(i - 1) % n]; b = path[(i + 1) % n]
        else:
            a = path[max(i - 1, 0)]; b = path[min(i + 1, n - 1)]
        tx, ty = b[0] - a[0], b[1] - a[1]
        L = math.hypot(tx, ty) or 1.0
        nx, ny = ty / L * nsign, -tx / L * nsign
        x, y = path[i]
        rings.append([(x + nx * o, y + ny * o, z) for (o, z) in prof])
    if closed_path:
        rings.append(rings[0])
    # loft over path; prof closed
    idx = [[mb.av(p) for p in r] for r in rings]
    m = len(prof)
    for i in range(len(idx) - 1):
        for j in range(m):
            mt = matfn(i, j) if matfn else mat
            mb.af([idx[i][j], idx[i][(j + 1) % m], idx[i + 1][(j + 1) % m], idx[i + 1][j]], mt)
    if not closed_path:
        mb.af(idx[0][::-1], mat); mb.af(idx[-1], mat)
    return rings

def prism(mb, poly, F, h, mat, inset=0.12):
    cx = sum(p[0] for p in poly) / len(poly); cy = sum(p[1] for p in poly) / len(poly)
    r0 = [F(u, v, -0.004) for u, v in poly]
    r1 = [F(u, v, h * 0.65) for u, v in poly]
    r2 = [F(cx + (u - cx) * (1 - inset), cy + (v - cy) * (1 - inset), h) for u, v in poly]
    loft(mb, [r0, r1, r2], mat, cap1=True)

def fbox(mb, F, u0, u1, v0, v1, h0, h1, mat):
    rings = [[F(u0, v0, h0), F(u1, v0, h0), F(u1, v1, h0), F(u0, v1, h0)],
             [F(u0 + 0.004, v0 + 0.004, h1), F(u1 - 0.004, v0 + 0.004, h1), F(u1 - 0.004, v1 - 0.004, h1), F(u0 + 0.004, v1 - 0.004, h1)]]
    loft(mb, rings, mat, cap0=True, cap1=True)

def circ(r, n=16, cx=0.0, cy=0.0, sx=1.0, sy=1.0):
    return [(cx + r * sx * math.cos(2 * math.pi * i / n), cy + r * sy * math.sin(2 * math.pi * i / n)) for i in range(n)]

# material names
M_SAND = "SQ_Sandstone_Banded"
M_FAI = "SQ_Faience_Turquoise"
M_LAP = "SQ_Lapis_Tesserae"
M_GOLD = "SQ_Gold_Burnished"
M_CARA = "SQ_Scarab_Carapace"
M_PLATE = "SQ_Nameplate_Basalt"
M_DUNE = "SQ_Desert_Sand"
M_RIM = "SQ_Glow_Rim_Sunlight"
M_HONEY = "SQ_Glow_Honey"
M_SUN = "SQ_Glow_Sun_Disc"
M_FEATH = "SQ_Wing_Feathers_Jewelled"

UV_TQ = (0.89, 0.25)   # turquoise jewel in atlas
UV_CN = (0.89, 0.75)   # carnelian jewel

def jewel(mb, c, r, axis_dir='z', carnelian=False, F=None):
    uv = UV_CN if carnelian else UV_TQ
    prof = [(r, 0.0), (r * 0.92, r * 0.35), (r * 0.6, r * 0.7), (0.0, r * 0.82)]
    rings = []
    for (rr, h) in prof:
        if rr < 1e-6:
            rings.append([(c[0], c[1], c[2] + h)])
        else:
            rings.append([(c[0] + rr * math.cos(2 * math.pi * s / 8), c[1] + rr * math.sin(2 * math.pi * s / 8), c[2] + h) for s in range(8)])
    if F:
        rings = [[F(*p) for p in r] for r in rings]
    uvs = [[uv] * len(r) for r in rings]
    loft(mb, rings, M_FEATH, cap0=True, uvs=uvs)

# ---------------------------------------------------------------- dimensions
H = 3.40
XI = 1.08
def xo(y): return 1.60 - 0.14 * min(max(y, 0), H) / H
def zf(y): return 0.50 - 0.10 * min(max(y, 0), H) / H

def jit(seed, a=0.004):
    r = random.Random(seed)
    return (r.uniform(-a, a), r.uniform(-a, a))

# ---------------------------------------------------------------- glyph vocabulary (abstract, unreadable)
POLY = {
    'reed': [(0.0, -0.48), (0.10, -0.30), (0.13, 0.0), (0.09, 0.26), (0.02, 0.44), (0.14, 0.40), (-0.02, 0.50), (-0.08, 0.30), (-0.10, 0.0), (-0.08, -0.30)],
    'bird': [(-0.30, -0.45), (0.05, -0.45), (0.10, -0.25), (0.28, -0.05), (0.36, 0.18), (0.30, 0.38), (0.18, 0.45), (0.06, 0.36), (0.12, 0.20), (-0.02, 0.06), (-0.26, -0.04), (-0.42, -0.30)],
    'feather': [(-0.05, -0.48), (0.03, -0.48), (0.05, -0.1), (0.10, 0.22), (0.18, 0.40), (0.10, 0.48), (-0.04, 0.40), (-0.11, 0.10), (-0.08, -0.2)],
    'hand': [(-0.40, -0.10), (0.25, -0.12), (0.42, -0.02), (0.40, 0.06), (0.20, 0.10), (0.30, 0.16), (0.10, 0.18), (-0.40, 0.10)],
    'snake': [(-0.45, -0.05), (-0.30, 0.05), (-0.15, -0.05), (0.0, 0.05), (0.15, -0.05), (0.30, 0.05), (0.42, 0.0), (0.46, 0.08), (0.30, 0.13), (0.15, 0.03), (0.0, 0.13), (-0.15, 0.03), (-0.30, 0.13), (-0.46, 0.03)],
}

def glyph(mb, kind, F, s, mat):
    S = lambda pts: [(u * s, v * s) for u, v in pts]
    h = 0.016
    if kind in POLY:
        prism(mb, S(POLY[kind]), F, h, mat)
    elif kind == 'sun':
        prism(mb, S(circ(0.36, 16)), F, h, mat)
        prism(mb, S(circ(0.13, 10)), lambda u, v, w: F(u, v, w + h), 0.012, mat)
    elif kind == 'water':
        for row in (-0.25, 0.0, 0.25):
            pts = []
            for k in range(9):
                pts.append((-0.42 + 0.105 * k, row + (0.05 if k % 2 else -0.05) + 0.035))
            for k in range(8, -1, -1):
                pts.append((-0.42 + 0.105 * k, row + (0.05 if k % 2 else -0.05) - 0.035))
            prism(mb, S(pts), F, h * 0.8, mat, inset=0.03)
    elif kind == 'eye':
        pts = [(0.44 * math.cos(t), 0.17 * math.sin(t) * (1.0 + 0.25 * math.cos(t))) for t in [2 * math.pi * i / 16 for i in range(16)]]
        prism(mb, S([(u, v + 0.08) for u, v in pts]), F, h, mat)
        prism(mb, S(circ(0.09, 10, 0.0, 0.08)), lambda u, v, w: F(u, v, w + h), 0.012, mat)
        prism(mb, S([(-0.05, -0.08), (0.03, -0.08), (0.0, -0.42), (-0.08, -0.40)]), F, h, mat)
        prism(mb, S([(0.10, -0.06), (0.30, -0.10), (0.36, -0.30), (0.28, -0.32), (0.24, -0.16), (0.10, -0.14)]), F, h, mat)
    elif kind == 'ankh':
        loop = [(0.0 + 0.17 * math.cos(2 * math.pi * i / 14), 0.24 + 0.22 * math.sin(2 * math.pi * i / 14)) for i in range(15)]
        tube(mb, [F(u * s, v * s, 0.004) for u, v in loop], 0.011, mat, segs=6, cap=False)
        prism(mb, S([(-0.36, -0.06), (0.36, -0.06), (0.36, 0.04), (-0.36, 0.04)]), F, h, mat, 0.05)
        prism(mb, S([(-0.06, -0.48), (0.06, -0.48), (0.05, 0.03), (-0.05, 0.03)]), F, h, mat, 0.05)
    elif kind == 'djed':
        prism(mb, S([(-0.10, -0.48), (0.10, -0.48), (0.10, 0.10), (-0.10, 0.10)]), F, h, mat, 0.05)
        for k in range(4):
            y = 0.14 + 0.09 * k
            prism(mb, S([(-0.30, y), (0.30, y), (0.30, y + 0.055), (-0.30, y + 0.055)]), F, h * 1.2, mat, 0.05)
    elif kind == 'scarab':
        prism(mb, S(circ(0.28, 14, 0.0, -0.08, 0.85, 1.15)), F, h, mat)
        prism(mb, S(circ(0.14, 10, 0.0, 0.32, 1.2, 0.7)), F, h, mat)
        prism(mb, S(circ(0.12, 10, 0.0, 0.40)), lambda u, v, w: F(u, v, w), h * 0.6, mat)
    elif kind == 'lotus':
        for a in (-0.5, 0.0, 0.5):
            pts = [(0.0, -0.40), (0.10, -0.05), (0.06, 0.30), (0.0, 0.46), (-0.06, 0.30), (-0.10, -0.05)]
            ca, sa = math.cos(a), math.sin(a)
            prism(mb, S([(u * ca - (v + 0.4) * sa, u * sa + (v + 0.4) * ca - 0.4) for u, v in pts]), F, h, mat)

GLYPHS = ['sun', 'reed', 'bird', 'water', 'eye', 'ankh', 'feather', 'djed', 'scarab', 'lotus', 'hand', 'snake']

def glyph_mat(seed):
    r = random.Random(seed).random()
    if r < 0.5:
        TINT.append((1.0, 1.0, 1.0)); return M_SAND
    if r < 0.75:
        TINT.append(lin((0.75, 1.0, 0.95))); return M_FAI
    TINT.append((1.0, 1.0, 1.0)); return M_LAP

def glyph_column(mb, F, u0, u1, v0, v1, seed, s=0.15, frame=True):
    """Stack glyphs vertically within register u0..u1 x v0..v1 on frame F(u,v,h)."""
    r = random.Random(seed)
    if frame:
        TINT.append((0.92, 0.88, 0.84))
        fbox(mb, F, u0 - 0.02, u1 + 0.02, v0 - 0.025, v0, -0.01, 0.02, M_SAND)
        fbox(mb, F, u0 - 0.02, u1 + 0.02, v1, v1 + 0.025, -0.01, 0.02, M_SAND)
        fbox(mb, F, u0 - 0.02, u0, v0, v1, -0.01, 0.02, M_SAND)
        fbox(mb, F, u1, u1 + 0.02, v0, v1, -0.01, 0.02, M_SAND)
        TINT.pop()
    n = max(1, int((v1 - v0) / (s * 1.08)))
    step = (v1 - v0) / n
    cu = (u0 + u1) / 2
    for k in range(n):
        cv = v0 + step * (k + 0.5)
        kind = GLYPHS[r.randrange(len(GLYPHS))]
        mt = glyph_mat(seed * 31 + k)
        ss = min(s, (u1 - u0) * 0.9, step * 0.9)
        glyph(mb, kind, lambda u, v, w, cu=cu, cv=cv: F(cu + u, cv + v, w), ss, mt)
        TINT.pop()

# ================================================================ BUILD STATIC
mb = STATIC

# ---- floor threshold (<=0.045 in passage)
TINT.append(lin((0.95, 0.88, 0.80)))
bbox(mb, -0.84, 0.84, -0.02, 0.03, -0.44, 0.50, M_SAND, ch=0.008)
TINT.pop()
for k in range(15):
    x = -0.77 + k * 0.11
    TINT.append(lin((0.8, 1.0, 0.95)) if k % 2 else (1, 1, 1))
    bbox(mb, x - 0.045, x + 0.045, 0.028, 0.040, 0.36, 0.44, M_FAI if k % 2 else M_LAP, ch=0.004)
    TINT.pop()

# ---- pylons
for sx in (1, -1):
    # plinth
    bbox(mb, *(sorted((sx * 1.035, sx * 1.615))), -0.02, 0.15, -0.565, 0.58, M_SAND, ch=0.025)
    # battered body with rounded corners
    rings = []
    ny = 21
    for i in range(ny):
        y = 0.12 + (H - 0.12) * i / (ny - 1)
        ring = rrect(XI, xo(y), -zf(y), zf(y), y, 0.045, nf=4, ns=5, cs=3)
        jr = []
        for j, p in enumerate(ring):
            dx, dz = jit(i * 997 + j * 13 + (5 if sx > 0 else 77), 0.0035)
            if p[0] < XI + 0.01:
                dx = 0
            jr.append((sx * (p[0] + dx), p[1], p[2] + dz))
        rings.append(jr)
    loft(mb, rings, M_SAND, cap0=True)
    # corner torus rolls (front & back outer corners), with bindings
    for zs in (1, -1):
        path = []; radf = []
        N = 34
        for i in range(N + 1):
            y = 0.15 + (H - 0.15) * i / N
            path.append((sx * (xo(y) - 0.02), y, zs * (zf(y) - 0.02)))
        tube(mb, path, lambda t: 0.034 + (0.008 if int(t * 34) % 4 == 0 else 0.0), M_SAND, segs=8)
    # horizontal torus at top of batter
    yt = H + 0.005
    loop = rrect(XI - 0.01, xo(yt) + 0.012, -zf(yt) - 0.012, zf(yt) + 0.012, yt, 0.05, nf=2, ns=2, cs=3)
    loop = [(sx * p[0], p[1], p[2]) for p in loop]
    tube(mb, loop + [loop[0]], 0.034, M_SAND, segs=8, cap=False)
    # cavetto cornice with painted stripes
    rings = []
    NR = 7
    for i in range(NR + 1):
        t = i / NR
        y = H + 0.02 + 0.36 * t
        off = 0.012 + 0.10 * t * t
        ring = rrect(XI - 0.02 - off * 0.9, 1.46 + off, -0.40 - off, 0.40 + off, y, 0.03, nf=4, ns=14, cs=1)
        rings.append([(sx * p[0], p[1], p[2]) for p in ring])
    def cmat(i, j):
        if i < 1:
            return M_SAND
        k = (j // 2) % 3
        return (M_FAI, M_SAND, M_LAP)[k]
    loft(mb, rings, M_SAND, matfn=cmat)
    # abacus slab on top
    bbox(mb, *(sorted((sx * 0.955, sx * 1.60))), H + 0.38, H + 0.46, -0.53, 0.53, M_SAND, ch=0.018)
    # stone bands (lapis dado + faience) following the batter
    for (y0, y1, mt, tn) in ((0.30, 0.38, M_LAP, (1, 1, 1)), (0.40, 0.425, M_FAI, lin((0.8, 1, 0.95))),
                             (3.20, 3.235, M_FAI, lin((0.8, 1, 0.95))), (3.26, 3.33, M_LAP, (1, 1, 1))):
        TINT.append(tn)
        rs = []
        for y in (y0, y1):
            ring = rrect(XI - 0.002, xo(y) + 0.012, -zf(y) - 0.012, zf(y) + 0.012, y, 0.05, nf=2, ns=2, cs=3)
            rs.append([(sx * p[0], p[1], p[2]) for p in ring])
        loft(mb, rs, mt, cap0=True, cap1=True)
        TINT.pop()
    # front reliefs: registers of glyphs
    Ff = lambda u, v, h, sx=sx: (sx * u, v, zf(v) + h)
    Fb = lambda u, v, h, sx=sx: (sx * u, v, -zf(v) - h)
    Fs = lambda u, v, h, sx=sx: (sx * (xo(v) + h), v, u)
    for (v0, v1, sd) in ((0.55, 1.32, 1), (1.44, 2.24, 2), (2.86, 3.14, 3)):
        u1 = xo(v1) - 0.07
        glyph_column(mb, Ff, 1.245, u1, v0, v1, sd * 7 + (0 if sx > 0 else 100), s=0.15)
        glyph_column(mb, Fb, 1.17, u1, v0, v1, sd * 11 + (0 if sx > 0 else 200), s=0.15)
    for (u0, u1, sd) in ((-0.36, -0.06, 1), (0.06, 0.36, 2)):
        glyph_column(mb, Fs, u0, u1, 0.55, 1.85, 300 + sd + (0 if sx > 0 else 50), s=0.17)
        glyph_column(mb, Fs, u0, u1, 1.98, 3.12, 400 + sd + (0 if sx > 0 else 50), s=0.17)
    # sun rosette between registers (front)
    cx_ = sx * 1.37
    yr = 2.42
    TINT.append((1, 1, 1))
    lathe(mb, [(0.0, zf(yr) - 0.01), (0.085, zf(yr) - 0.01), (0.085, zf(yr) + 0.012), (0.07, zf(yr) + 0.03), (0.0, zf(yr) + 0.034)],
          XF((cx_, yr, 0.0), axis='z'), M_SAND, segs=20)
    for k in range(12):
        a = 2 * math.pi * k / 12
        pts = [(0.03, -0.012), (0.075, 0.0), (0.03, 0.012)]
        poly = [(cx_ + u * math.cos(a) - v * math.sin(a), yr + u * math.sin(a) + v * math.cos(a)) for u, v in pts]
        TINT.append(lin((0.8, 1, 0.95)) if k % 2 else (1, 1, 1))
        prism(mb, poly, lambda u, v, w, yr=yr: (u, v, zf(yr) + 0.03 + w), 0.01, M_FAI if k % 2 else M_LAP, 0.1)
        TINT.pop()
    TINT.pop()
    jewel(mb, (cx_, yr, zf(yr) + 0.035), 0.026, carnelian=True)
    # plumb bracket (carved corbel beam) at y 2.62..2.72
    yb = 2.67
    z0 = zf(yb) - 0.02
    rs = []
    for (z, sc) in ((z0, 1.0), (z0 + 0.12, 0.85), (0.66, 0.65), (0.675, 0.5)):
        rs.append(crect(cx_ - 0.05 * sc, cx_ + 0.05 * sc, yb - 0.06 * sc, yb + 0.05, 0, 0.01))
        rs[-1] = [(p[0], p[2], z) for p in rs[-1]]
    loft(mb, rs, M_SAND, cap0=True, cap1=True)
    tube(mb, [(cx_ + 0.018 * math.cos(2 * math.pi * k / 10), yb - 0.04 - 0.018 * math.sin(2 * math.pi * k / 10) - 0.018, 0.63) for k in range(11)],
         0.005, M_GOLD, segs=5, cap=False)
    # honey channel: lips, glowing stream, spout, bowl
    hx = 1.168
    for lx in (hx - 0.032, hx + 0.032):
        tube(mb, [(sx * lx, y, zf(y) + 0.004) for y in np.linspace(0.46, 3.31, 16)], 0.012, M_SAND, segs=6)
    path = []
    for k in range(60):
        y = 3.30 - (3.30 - 0.56) * k / 59
        path.append((sx * (hx + 0.003 * math.sin(y * 9.0 + sx)), y, zf(y) + 0.008))
    tube(mb, path, lambda t: 0.012 + 0.009 * max(0.0, math.sin(t * 37.0 + (1 if sx > 0 else 2))) ** 6, M_HONEY, segs=7)
    TINT.append(lin((0.8, 1, 0.95)))
    lathe(mb, [(0.0, -0.02), (0.035, -0.015), (0.05, 0.03), (0.06, 0.07), (0.045, 0.085), (0.0, 0.07)],
          XF((sx * hx, 3.30, zf(3.30) + 0.035)), M_FAI, segs=12)
    lathe(mb, [(0.0, 0.0), (0.03, 0.0), (0.045, 0.02), (0.075, 0.07), (0.085, 0.10), (0.07, 0.10), (0.05, 0.05), (0.0, 0.05)],
          XF((sx * hx, 0.36, zf(0.4) + 0.06)), M_FAI, segs=14)
    TINT.pop()
    lathe(mb, [(0.0, 0.0), (0.066, 0.0), (0.06, 0.012), (0.0, 0.012)], XF((sx * hx, 0.43, zf(0.4) + 0.06)), M_HONEY, segs=12)

# ---- arch frame: moulded sweep hugging the portal hole
hole = []
for y in np.linspace(0.0, 1.94, 9):
    hole.append((0.84, float(y)))
for k in range(1, 40):
    a = math.pi * k / 40
    hole.append((0.84 * math.cos(a), 1.94 + 0.84 * math.sin(a)))
for y in np.linspace(1.94, 0.0, 9):
    hole.append((-0.84, float(y)))
PROF = [(0.0, 0.30), (0.03, 0.335), (0.06, 0.335), (0.075, 0.355), (0.115, 0.38), (0.215, 0.38), (0.235, 0.355),
        (0.265, 0.355), (0.30, 0.32), (0.30, -0.32), (0.265, -0.355), (0.235, -0.355), (0.215, -0.38), (0.115, -0.38),
        (0.075, -0.355), (0.06, -0.335), (0.03, -0.335), (0.0, -0.30), (0.0, -0.15), (0.0, 0.0), (0.0, 0.15)]
def amat(i, j):
    if j == 4 or j == 12:
        return M_LAP
    return M_SAND
sweep2(mb, hole, PROF, M_SAND, matfn=amat)
# glowing contoured rim trim (front + back)
def offset_path(path, o, z):
    res = []
    n = len(path)
    for i in range(n):
        a = path[max(i - 1, 0)]; b = path[min(i + 1, n - 1)]
        tx, ty = b[0] - a[0], b[1] - a[1]; L = math.hypot(tx, ty)
        nx, ny = ty / L, -tx / L
        res.append((path[i][0] + nx * o, path[i][1] + ny * o, z))
    return res
tube(mb, offset_path(hole, 0.046, 0.347), 0.0155, M_RIM, segs=8)
tube(mb, offset_path(hole, 0.046, -0.347), 0.0155, M_RIM, segs=8)
# tesserae band (turquoise / celadon / teal tiles on lapis bed)
# resample hole path by arc length
def resample(path, step):
    out = [path[0]]; acc = 0.0
    pts = []
    d = [0.0]
    for i in range(1, len(path)):
        d.append(d[-1] + math.hypot(path[i][0] - path[i - 1][0], path[i][1] - path[i - 1][1]))
    total = d[-1]
    n = int(total / step)
    res = []
    j = 0
    for k in range(n + 1):
        s = k * total / n
        while j < len(d) - 2 and d[j + 1] < s:
            j += 1
        t = (s - d[j]) / max(1e-9, d[j + 1] - d[j])
        p = (path[j][0] + (path[j + 1][0] - path[j][0]) * t, path[j][1] + (path[j + 1][1] - path[j][1]) * t)
        tg = (path[j + 1][0] - path[j][0], path[j + 1][1] - path[j][1])
        L = math.hypot(*tg)
        res.append((p, (tg[0] / L, tg[1] / L)))
    return res
TILE_T = [lin((0.75, 1.0, 0.95)), lin((0.95, 1.0, 0.85)), lin((0.55, 0.85, 0.9))]
for zsg in (1, -1):
    for k, (p, tg) in enumerate(resample(hole, 0.062)):
        if p[1] < 0.18:
            continue
        nx, ny = tg[1], -tg[0]
        c = (p[0] + nx * 0.165, p[1] + ny * 0.165)
        TINT.append(TILE_T[(k * 7) % 3])
        F = lambda u, v, w, c=c, tg=tg, nx=nx, ny=ny, zsg=zsg: (c[0] + tg[0] * u + nx * v, c[1] + tg[1] * u + ny * v, zsg * (0.378 + w))
        bbox(mb, -0.025, 0.025, 0.0, 0.016, -0.04, 0.04, M_FAI, ch=0.0, F=lambda x, y, z, F=F: F(x, y, z) if False else F(x, z, y))
        TINT.pop()
# jamb base blocks
for sx in (1, -1):
    bbox(mb, *(sorted((sx * 0.84, sx * 1.17))), -0.02, 0.26, -0.40, 0.44, M_SAND, ch=0.025)
    TINT.append(lin((0.8, 1, 0.95)))
    bbox(mb, *(sorted((sx * 0.86, sx * 1.15))), 0.26, 0.29, -0.37, 0.41, M_FAI, ch=0.008)
    TINT.pop()

# ---- spandrel wall (lapis star field) between arch frame and rectangle
def ray_rect(a, xm, ytop, cy):
    dx, dy = math.cos(a), math.sin(a)
    ts = []
    if abs(dx) > 1e-9:
        ts.append(xm / abs(dx))
    if dy > 1e-9:
        ts.append((ytop - cy) / dy)
    t = min(ts)
    return (dx * t, cy + dy * t)
ca = math.atan2(3.10 - 1.94, 1.10)
angs = sorted(set([math.pi * k / 30 for k in range(31)] + [ca, math.pi - ca]))
inner = [(1.0 * math.cos(a), 1.94 + 1.0 * math.sin(a)) for a in angs]
outer = [ray_rect(a, 1.10, 3.10, 1.94) for a in angs]
for zz, zsg in ((0.22, 1), (-0.22, -1)):
    ids_i = [mb.av((x, y, zz)) for x, y in inner]
    ids_o = [mb.av((x, y, zz)) for x, y in outer]
    for k in range(len(angs) - 1):
        mb.af([ids_i[k], ids_o[k], ids_o[k + 1], ids_i[k + 1]], M_LAP)
for k in range(len(angs) - 1):
    a, b = outer[k], outer[k + 1]
    ids = [mb.av((a[0], a[1], -0.22)), mb.av((b[0], b[1], -0.22)), mb.av((b[0], b[1], 0.22)), mb.av((a[0], a[1], 0.22))]
    mb.af(ids, M_SAND)
# gold stars
for (x, y) in ((0.98, 2.95), (0.90, 2.75), (1.03, 2.55), (0.62, 3.0), (-0.98, 2.92), (-0.92, 2.70), (-1.02, 2.50), (-0.64, 3.02), (1.04, 2.35), (-1.05, 2.33)):
    pts = []
    for k in range(10):
        r = 0.032 if k % 2 == 0 else 0.013
        a = math.pi / 2 + math.pi * k / 5
        pts.append((x + r * math.cos(a), y + r * math.sin(a)))
    prism(mb, pts, lambda u, v, w: (u, v, 0.22 + w), 0.008, M_GOLD, 0.2)

# ---- lintel + central cavetto cornice
bbox(mb, -1.12, 1.12, 3.06, 3.42, -0.40, 0.40, M_SAND, ch=0.03)
rings = []
for i in range(6):
    t = i / 5
    off = 0.01 + 0.07 * t * t
    ring = rrect(-1.10 - off, 1.10 + off, -0.40 - off, 0.40 + off, 3.42 + 0.13 * t, 0.025, nf=40, ns=10, cs=1)
    rings.append(ring)
loft(mb, rings, M_SAND, matfn=lambda i, j: M_SAND if i < 1 else (M_LAP, M_SAND, M_FAI, M_SAND)[(j // 2) % 4], cap1=True)
# back frieze on lintel
Fl = lambda u, v, h: (u, v, -0.40 - h)
for k in range(9):
    cu = -0.88 + 0.22 * k
    mt = glyph_mat(900 + k)
    glyph(mb, GLYPHS[(k * 5) % len(GLYPHS)], lambda u, v, w, cu=cu: Fl(cu + u, 3.24 + v, w), 0.17, mt)
    TINT.pop()

# ---- cartouche nameplate (writing area 1.52 x 0.19 centred at (0,2.995), front plane z=0.54)
PY = 2.995
A, R = 0.80, 0.175
stad = []
for k in range(13):
    a = -math.pi / 2 + math.pi * k / 12
    stad.append((A + R * math.cos(a), PY + R * math.sin(a)))
for k in range(13):
    a = math.pi / 2 + math.pi * k / 12
    stad.append((-A + R * math.cos(a), PY + R * math.sin(a)))
def shrink(pts, d):
    res = []
    for x, y in pts:
        if abs(x) > A:
            cx = A if x > 0 else -A
            vx, vy = x - cx, y - PY; L = math.hypot(vx, vy)
            res.append((cx + vx * (L - d) / L, PY + vy * (L - d) / L))
        else:
            res.append((x, PY + (y - PY) * (R - d) / R))
    return res
TINT.append((1, 1, 1))
r0 = [(x, y, 0.36) for x, y in stad]
r1 = [(x, y, 0.528) for x, y in stad]
r2 = [(x, y, 0.54) for x, y in shrink(stad, 0.012)]
loft(mb, [r0, r1, r2], M_PLATE, cap0=True, cap1=True)
TINT.pop()
CPROF = [(0.0, 0.36), (0.0, 0.552), (0.012, 0.574), (0.035, 0.585), (0.055, 0.574), (0.066, 0.552), (0.066, 0.36)]
TINT.append(lin((0.8, 1.0, 0.95)))
sweep2(mb, stad, CPROF, M_FAI, closed_path=True, nsign=-1.0)
TINT.pop()
tube(mb, [(x, y, 0.587) for x, y in shrink(stad, -0.035)] + [(shrink(stad, -0.035)[0][0], shrink(stad, -0.035)[0][1], 0.587)], 0.0055, M_GOLD, segs=5, cap=False)
# cartouche tie bar (asymmetric knot at right end)
bbox(mb, 1.035, 1.072, 2.79, 3.20, 0.36, 0.585, M_GOLD, ch=0.008)
jewel(mb, (-1.0, PY, 0.56), 0.024, carnelian=True)
# corbels supporting the cartouche
for sx in (1, -1):
    rs = []
    for (y, sc) in ((2.62, 0.55), (2.70, 0.8), (2.76, 1.0), (2.80, 1.0)):
        rs.append([(sx * x, y, z) for (x, _, z) in crect(0.70, 0.70 + 0.16 * sc, 0.30, 0.30 + 0.22 * sc, 0, 0.012)])
    loft(mb, rs, M_SAND, cap0=True, cap1=True)
    TINT.append(lin((0.8, 1.0, 0.95)))
    bbox(mb, *(sorted((sx * 0.70, sx * 0.86))), 2.76, 2.79, 0.30, 0.525, M_FAI, ch=0.006)
    TINT.pop()

# ---- crown: disc saddle, solar disc, scarab
bbox(mb, -0.17, 0.17, 3.53, 3.74, 0.13, 0.30, M_SAND, ch=0.02)
DC = (0.0, 4.02)
DR = 0.33
disc_prof = [(0.0, 0.305), (0.09, 0.300), (0.11, 0.310), (0.13, 0.300), (0.20, 0.296), (0.22, 0.306), (0.24, 0.296),
             (0.295, 0.292), (0.31, 0.305), (0.33, 0.30), (0.335, 0.27), (0.335, 0.15), (0.32, 0.13), (0.22, 0.125), (0.20, 0.135), (0.0, 0.13)]
lathe(mb, disc_prof, lambda x, y, z: (DC[0] + x, DC[1] + z, y), M_SUN, segs=48,
      matfn=lambda i, j: M_SUN if i < 7 else M_GOLD)
# scarab carapace: two elytra, pronotum, head
TINT.append(lin((0.55, 0.9, 0.85)))
SC = (0.0, 3.48, 0.46)
for ex in (0.135, -0.135):
    ellipsoid(mb, (ex, SC[1], SC[2]), (0.148, 0.31, 0.21), M_CARA, segs=22, rings=14)
ellipsoid(mb, (0.0, 3.80, 0.47), (0.215, 0.115, 0.17), M_CARA, segs=22, rings=10)
ellipsoid(mb, (0.0, 3.915, 0.50), (0.135, 0.062, 0.11), M_CARA, segs=18, rings=8)
TINT.pop()
# elytra seam + inlay lines
def ely_z(x, y, ex):
    dx = (x - ex) / 0.148; dy = (y - SC[1]) / 0.31
    q = 1 - dx * dx - dy * dy
    return SC[2] + 0.21 * math.sqrt(max(q, 0.0))
seam = [(0.0, y, ely_z(0.0, y, 0.135) + 0.004) for y in np.linspace(3.215, 3.745, 14)]
tube(mb, seam, 0.008, M_GOLD, segs=6)
TINT.append(lin((0.75, 1.0, 0.95)))
for ex in (0.135, -0.135):
    for fx in (-0.42, 0.0, 0.45):
        x = ex + fx * 0.148
        ys = [y for y in np.linspace(SC[1] - 0.28, SC[1] + 0.28, 14) if 1 - fx * fx - ((y - SC[1]) / 0.31) ** 2 > 0.06]
        tube(mb, [(x, y, ely_z(x, y, ex) + 0.002) for y in ys], 0.0055, M_FAI, segs=5)
# pronotum faience collar
collar = [(0.205 * math.cos(a), 3.80 - 0.105 * math.sin(a) * 0.0 - 0.09 * math.sin(a), 0.47 + 0.10 * math.sin(a)) for a in np.linspace(0.15, math.pi - 0.15, 14)]
tube(mb, collar, 0.012, M_FAI, segs=6)
TINT.pop()
# clypeus teeth
for k in range(6):
    a = math.radians(40 + 100 * k / 5)
    base = (0.10 * math.cos(a), 3.935 + 0.04 * math.sin(a), 0.54)
    tip = (0.17 * math.cos(a), 3.935 + 0.11 * math.sin(a), 0.53)
    tube(mb, [base, ((base[0] + tip[0]) / 2, (base[1] + tip[1]) / 2, 0.545), tip], lambda t: 0.016 * (1 - 0.8 * t), M_GOLD, segs=6)
jewel(mb, (0.075, 3.925, 0.585), 0.018, carnelian=True)
jewel(mb, (-0.075, 3.925, 0.585), 0.018, carnelian=True)
# legs (gold), gripping disc rim, lintel and cartouche
LEGS = [
    [(0.10, 3.80, 0.50), (0.24, 3.86, 0.52), (0.32, 4.02, 0.42), (0.27, 4.20, 0.31)],
    [(0.18, 3.52, 0.45), (0.36, 3.50, 0.48), (0.46, 3.36, 0.42), (0.50, 3.28, 0.37)],
    [(0.12, 3.26, 0.45), (0.26, 3.22, 0.52), (0.36, 3.235, 0.55), (0.43, 3.25, 0.52)],
]
def smooth_path(pts, n=5):
    res = []
    for i in range(len(pts) - 1):
        a, b = Vector(pts[i]), Vector(pts[i + 1])
        for k in range(n):
            res.append(tuple(a.lerp(b, k / n)))
    res.append(pts[-1])
    return res
for sx in (1, -1):
    for leg in LEGS:
        p = [(sx * x, y, z) for x, y, z in leg]
        tube(mb, smooth_path(p, 4), lambda t: 0.024 * (1 - 0.55 * t) * (1.0 + 0.25 * max(0, math.cos(t * math.pi * 6)) ** 8), M_GOLD, segs=7)
    # shoulder hub for the wing fan
    lathe(mb, [(0.0, 0.55), (0.06, 0.55), (0.065, 0.69), (0.05, 0.71), (0.0, 0.715)], XF((sx * 0.20, 3.70, 0.0), axis='z'), M_GOLD, segs=16)
    jewel(mb, (sx * 0.20, 3.70, 0.712), 0.03)

# ---- desert sand drifts + rubble
def drift(c, s, seed):
    r = random.Random(seed)
    ph = [r.uniform(0, 6.28) for _ in range(4)]
    ellipsoid(mb, c, s, M_DUNE, segs=18, rings=8,
              rfn=lambda a, k: 1.0 + 0.10 * math.sin(3 * a + ph[0]) + 0.06 * math.sin(5 * a + ph[1] + k) + 0.05 * math.sin(2 * a + ph[2]))
drift((1.40, -0.04, 0.50), (0.16, 0.15, 0.15), 1)
drift((-1.41, -0.05, 0.50), (0.16, 0.13, 0.15), 2)
drift((1.38, -0.05, -0.44), (0.17, 0.12, 0.10), 3)
drift((-1.02, -0.05, 0.52), (0.13, 0.10, 0.10), 4)
for k in range(9):
    r = random.Random(50 + k)
    sx = 1 if k % 2 else -1
    x = sx * r.uniform(1.0, 1.5); z = r.choice([1, -1]) * r.uniform(0.45, 0.55)
    s = r.uniform(0.025, 0.05)
    TINT.append(lin((r.uniform(0.85, 1), r.uniform(0.8, 0.95), r.uniform(0.75, 0.9))))
    bbox(mb, x - s, x + s * 1.3, -0.01, s * 1.2, z - s, z + s * 0.9, M_SAND, ch=s * 0.3)
    TINT.pop()

STATIC.v = [(x, max(y, -0.02), z) for (x, y, z) in STATIC.v]
# ================================================================ MOVING PARTS
def part(name, pivot):
    m = MB(); PARTS[name] = (m, pivot); return m

# wing feather fans: 3 panels per side, all pivot on the shoulder hub
WL = [1.05, 1.25, 1.18]
WA = [36.0, 33.0, 30.0]
WZ = [0.655, 0.625, 0.595]
FEATHER_COLS = [
    [(lin((0.25, 0.78, 0.74)), lin((0.98, 0.80, 0.40))), (lin((0.80, 0.30, 0.17)), lin((0.98, 0.72, 0.40)))],
    [(lin((0.20, 0.32, 0.80)), lin((0.45, 0.85, 0.85))), (lin((0.25, 0.78, 0.74)), lin((0.30, 0.40, 0.85)))],
    [(lin((0.22, 0.72, 0.70)), lin((0.18, 0.26, 0.70))), (lin((0.18, 0.28, 0.75)), lin((0.85, 0.40, 0.20)))],
]
for side, sname in ((1, "R"), (-1, "L")):
    for k in range(3):
        L = WL[k]; a = math.radians(WA[k]); zc = WZ[k]
        piv = (side * 0.20, 3.70, zc)
        m = part("Wing_%s_%d" % (sname, k), piv)
        ca_, sa_ = math.cos(a), math.sin(a)
        def W(u, v, w, piv=piv, ca_=ca_, sa_=sa_, side=side):
            x = u * ca_ - v * sa_; y = u * sa_ + v * ca_
            return (piv[0] + side * x, piv[1] + y, piv[2] + w)
        # spine bar
        rings = []; cols = []; uvs = []
        for i in range(14):
            t = i / 13; u = 0.05 + t * (L - 0.05)
            hh = 0.034 * (1 - 0.5 * t); th = 0.014 * (1 - 0.3 * t)
            sec = [(hh, 0), (hh * 0.5, th), (-hh * 0.5, th), (-hh, 0), (-hh * 0.5, -th), (hh * 0.5, -th)]
            rings.append([W(u, v, w) for v, w in sec])
            cols.append([lin((0.95, 0.70, 0.32))] * 6)
            uvs.append([(0.70 * (u % 0.5) / 0.5, 0.5 + v * 4) for v, w in sec])
        rings.append([W(L + 0.03, 0, 0)]); cols.append([lin((0.95, 0.70, 0.32))]); uvs.append([(0.6, 0.5)])
        loft(m, rings, M_FEATH, cap0=True, cols=cols, uvs=uvs)
        # feathers
        nfe = int((L - 0.12) / 0.068)
        for i in range(nfe + 1):
            u = 0.11 + i * 0.068
            t = u / L
            fl = (0.15 + 0.11 * t) * (1.0 if k < 2 else 1.25)
            bw = 0.078
            sh = 0.03
            outline = [(-bw / 2, 0.0), (bw / 2, 0.0), (bw / 2 * 0.95, -fl * 0.5), (bw / 2 * 0.65 - sh * 0.7, -fl * 0.86),
                       (-sh, -fl), (-bw / 2 * 0.75 - sh * 0.8, -fl * 0.84), (-bw / 2 * 0.98 - sh * 0.4, -fl * 0.5)]
            base_c, tip_c = FEATHER_COLS[k][i % 2]
            w0 = -0.006 - 0.0035 * (i % 2)
            rr = []; cc = []; uu = []
            for (lev, w, ins) in ((0, w0 - 0.006, 0.0), (1, w0, 0.0), (2, w0 + 0.004, 0.12)):
                ring = []; cr = []; ur = []
                for (du, dv) in outline:
                    fu = du * (1 - ins) + (-sh * 0.4) * ins
                    fv = dv * (1 - ins) + (-fl * 0.5) * ins
                    ring.append(W(u + fu, -0.012 + fv, w))
                    tt = min(1.0, -dv / fl)
                    cr.append(tuple(base_c[c] * (1 - tt ** 1.5) + tip_c[c] * tt ** 1.5 for c in range(3)))
                    ur.append((0.05 + 0.62 * (du / bw + 0.5), 0.05 + 0.9 * tt))
                rr.append(ring); cc.append(cr); uu.append(ur)
            loft(m, rr, M_FEATH, cap0=True, cap1=True, cols=cc, uvs=uu)
        # jewels along spine
        for i, u in enumerate(np.arange(0.17, L - 0.06, 0.15)):
            jw = MB()
            jewel(m, (0, 0, 0), 0.017 * (1 - 0.3 * u / L), carnelian=(i % 3 == 1),
                  F=lambda x, y, z, u=u, W=W: W(u + x, y, 0.010 + z))

# solar ray crown (turning)
SR = part("Sun_Rays", (0.0, 4.02, 0.07))
for k in range(24):
    a = 2 * math.pi * k / 24 + math.pi / 2
    Lr = 0.43 if k % 2 == 0 else 0.385
    d = (math.cos(a), math.sin(a)); pn = (-d[1], d[0])
    def P(r, wv, z):
        return (DC[0] + d[0] * r + pn[0] * wv, DC[1] + d[1] * r + pn[1] * wv, z)
    rings = [[P(0.27, 0, 0.04), P(0.27, 0.036, 0.07), P(0.27, 0, 0.10), P(0.27, -0.036, 0.07)],
             [P(Lr - 0.07, 0, 0.045), P(Lr - 0.07, 0.022, 0.07), P(Lr - 0.07, 0, 0.095), P(Lr - 0.07, -0.022, 0.07)],
             [P(Lr, 0, 0.07)]]
    TINT.append(lin((0.75, 1.0, 0.95)) if k % 2 == 0 else lin((0.45, 0.6, 0.95)))
    loft(SR, rings, M_FAI, cap0=True)
    TINT.pop()
ring_path = [(DC[0] + 0.30 * math.cos(2 * math.pi * k / 40), DC[1] + 0.30 * math.sin(2 * math.pi * k / 40), 0.07) for k in range(41)]
tube(SR, ring_path, 0.022, M_GOLD, segs=6, cap=False)

# plumb bobs (swinging pendulums)
for sx, nm in ((1, "Plumb_R"), (-1, "Plumb_L")):
    piv = (sx * 1.37, 2.612, 0.63)
    m = part(nm, piv)
    tube(m, [(piv[0], piv[1] - 0.0, piv[2]), (piv[0], piv[1] - 0.86, piv[2])], 0.0045, M_GOLD, segs=5)
    by = piv[1] - 0.86
    lathe(m, [(0.0, 0.0), (0.014, 0.0), (0.016, -0.02), (0.05, -0.035), (0.058, -0.06), (0.058, -0.085), (0.05, -0.10), (0.012, -0.21), (0.0, -0.215)],
          XF((piv[0], by, piv[2])), M_GOLD, segs=14)
    jewel(m, (piv[0], by - 0.07, piv[2] + 0.057), 0.014)

# honey drops (bobbing)
for sx, nm in ((1, "Honey_Drop_R"), (-1, "Honey_Drop_L")):
    piv = (sx * 1.168, 0.60, zf(0.6) + 0.06)
    m = part(nm, piv)
    lathe(m, [(0.0, 0.035), (0.006, 0.02), (0.016, -0.005), (0.019, -0.02), (0.014, -0.035), (0.0, -0.04)], XF(piv), M_HONEY, segs=10)

# ================================================================ TEXTURES (numpy, tileable)
def pnoise(n, scale, seed):
    rng = np.random.default_rng(seed)
    w = rng.standard_normal((n, n))
    fx = np.fft.fftfreq(n)[:, None]; fy = np.fft.fftfreq(n)[None, :]
    f = np.sqrt(fx ** 2 + fy ** 2)
    filt = np.exp(-(f * scale) ** 2 * 4.0)
    r = np.real(np.fft.ifft2(np.fft.fft2(w) * filt))
    return (r - r.mean()) / (r.std() + 1e-9)

def make_image(name, rgb, noncolor=False):
    n = rgb.shape[0]
    img = bpy.data.images.new(name, n, n, alpha=False)
    px = np.ones((n, n, 4), dtype=np.float32)
    px[:, :, :3] = np.clip(rgb, 0, 1)
    img.pixels.foreach_set(px.ravel())
    if noncolor:
        img.colorspace_settings.name = 'Non-Color'
    img.file_format = 'PNG'
    img.pack()
    return img

def normal_from_height(h, strength):
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * strength
    nz = np.ones_like(h)
    L = np.sqrt(gx ** 2 + gy ** 2 + 1)
    return np.stack([(-gx / L) * 0.5 + 0.5, (-gy / L) * 0.5 + 0.5, (nz / L) * 0.5 + 0.5], -1)

def tex_sandstone():
    n = 1024
    Y = (np.arange(n) / n)[:, None] * np.ones((1, n)); X = np.ones((n, 1)) * (np.arange(n) / n)[None, :]
    warp = 0.035 * pnoise(n, 90, 1) + 0.008 * pnoise(n, 20, 2)
    Yw = Y + warp
    b = (0.45 * np.sin(2 * np.pi * 6 * Yw) + 0.30 * np.sin(2 * np.pi * 13 * Yw + 1.0) + 0.18 * np.sin(2 * np.pi * 29 * Yw + 2.0)
         + 0.2 * np.sin(2 * np.pi * 2 * Yw + 0.5) + 0.12 * pnoise(n, 60, 3))
    b = np.clip(b, -1.2, 1.2)
    pal_t = [-1.2, -0.6, -0.15, 0.25, 0.65, 1.2]
    pal = np.array([(0.42, 0.17, 0.10), (0.62, 0.28, 0.15), (0.80, 0.48, 0.27), (0.88, 0.62, 0.36), (0.74, 0.40, 0.24), (0.93, 0.72, 0.46)])
    rgb = np.stack([np.interp(b, pal_t, pal[:, c]) for c in range(3)], -1)
    grain = 0.05 * pnoise(n, 1.2, 4) + 0.05 * pnoise(n, 5, 5) + 0.04 * pnoise(n, 30, 6)
    xbed = 0.025 * np.sin(2 * np.pi * (X * 4 + Yw * 37))
    rgb *= (1 + grain + xbed)[:, :, None]
    chips = pnoise(n, 7, 7)
    fresh = np.clip((chips - 1.9) * 2.0, 0, 1)[:, :, None]
    rgb = rgb * (1 - fresh) + np.array([0.95, 0.76, 0.52]) * fresh
    pits = np.clip((pnoise(n, 2.5, 8) - 2.3) * 2.0, 0, 1)[:, :, None]
    rgb *= (1 - 0.45 * pits)
    stain = pnoise(n, 160, 9)[:, :, None]
    rgb *= (1 + 0.07 * stain)
    hgt = 0.6 * np.abs(np.sin(2 * np.pi * 13 * Yw)) + 0.5 * pnoise(n, 1.5, 4) * 0.3 + 0.4 * pnoise(n, 5, 5) * 0.3 - 1.2 * fresh[:, :, 0] - 0.8 * pits[:, :, 0]
    return rgb, normal_from_height(hgt, 1.6)

def tex_faience():
    n = 512
    base = pnoise(n, 25, 11)
    rgb = np.stack([0.10 + 0.04 * base, 0.60 + 0.08 * base, 0.62 + 0.05 * base], -1)
    crack = np.clip(1 - np.abs(pnoise(n, 9, 12)) / 0.07, 0, 1) * np.clip(pnoise(n, 40, 13) + 0.6, 0, 1)
    rgb = rgb * (1 - 0.55 * crack[:, :, None])
    pool = np.clip(pnoise(n, 50, 14), 0, 2)[:, :, None]
    rgb = rgb * (1 - 0.25 * pool) + np.array([0.02, 0.25, 0.35]) * 0.25 * pool
    rgb *= (1 + 0.03 * pnoise(n, 1.5, 15))[:, :, None]
    hgt = -crack * 1.0 + 0.3 * pnoise(n, 20, 16)
    return rgb, normal_from_height(hgt, 1.2)

def tex_lapis():
    n = 512
    m = pnoise(n, 30, 21) + 0.5 * pnoise(n, 8, 22)
    t = np.clip(m * 0.35 + 0.5, 0, 1)[:, :, None]
    rgb = np.array([0.03, 0.06, 0.26]) * (1 - t) + np.array([0.10, 0.18, 0.55]) * t
    vein = np.clip(1 - np.abs(pnoise(n, 35, 23)) / 0.05, 0, 1)[:, :, None] * 0.5
    rgb = rgb * (1 - vein) + np.array([0.38, 0.45, 0.62]) * vein
    fleck = np.clip((pnoise(n, 1.0, 24) - 2.6) * 3, 0, 1)[:, :, None]
    rgb = rgb * (1 - fleck) + np.array([0.92, 0.72, 0.32]) * fleck
    return rgb

def tex_dune():
    n = 256
    Y = (np.arange(n) / n)[:, None] * np.ones((1, n)); X = np.ones((n, 1)) * (np.arange(n) / n)[None, :]
    rip = 0.5 + 0.5 * np.sin(2 * np.pi * (Y * 9 + 0.08 * pnoise(n, 40, 31) + X * 1))
    g = 0.08 * pnoise(n, 0.8, 32) + 0.05 * pnoise(n, 3, 33)
    rgb = np.array([0.86, 0.64, 0.38])[None, None, :] * (0.9 + 0.12 * rip + g)[:, :, None]
    return rgb, normal_from_height(rip * 0.8 + g * 3, 1.5)

def tex_basalt():
    n = 256
    g = pnoise(n, 1.0, 41) * 0.5 + pnoise(n, 12, 42)
    rgb = np.array([0.055, 0.065, 0.06])[None, None, :] * (1 + 0.18 * g)[:, :, None]
    sp = np.clip((pnoise(n, 0.8, 43) - 2.5) * 3, 0, 1)[:, :, None]
    rgb = rgb * (1 - sp) + np.array([0.35, 0.28, 0.16]) * sp * 0.6
    return rgb

def tex_feathers():
    n = 512
    V = (np.arange(n) / n)[:, None] * np.ones((1, n)); U = np.ones((n, 1)) * (np.arange(n) / n)[None, :]
    barbs = 0.5 + 0.5 * np.sin(2 * np.pi * (U * 3 + V * 70 + np.abs(U * 1.39 - 0.5) * 60))
    rib = np.clip(1 - np.abs((U % 0.72) / 0.72 - 0.5) / 0.02, 0, 1)
    val = 0.80 + 0.12 * barbs + 0.06 * pnoise(n, 6, 51) + 0.1 * rib
    rgb = np.stack([val * 0.98, val * 0.93, val * 0.84], -1)
    jewel = U > 0.76
    tq = jewel & (V < 0.5); cn = jewel & (V >= 0.5)
    rgb[tq] = (0.15, 0.85, 0.80); rgb[cn] = (0.95, 0.32, 0.10)
    em = np.zeros_like(rgb)
    em[tq] = (0.2, 1.0, 0.85); em[cn] = (1.0, 0.35, 0.08)
    return rgb, em

print("[SQ] generating textures")
s_alb, s_nrm = tex_sandstone()
f_alb, f_nrm = tex_faience()
d_alb, d_nrm = tex_dune()
fe_alb, fe_em = tex_feathers()
IMG = {
    'sand_alb': make_image("SQ_tex_sandstone_albedo", s_alb),
    'sand_nrm': make_image("SQ_tex_sandstone_normal", s_nrm, True),
    'fai_alb': make_image("SQ_tex_faience_albedo", f_alb),
    'fai_nrm': make_image("SQ_tex_faience_normal", f_nrm, True),
    'lap_alb': make_image("SQ_tex_lapis_albedo", tex_lapis()),
    'dune_alb': make_image("SQ_tex_dune_albedo", d_alb),
    'dune_nrm': make_image("SQ_tex_dune_normal", d_nrm, True),
    'bas_alb': make_image("SQ_tex_basalt_albedo", tex_basalt()),
    'fe_alb': make_image("SQ_tex_feathers_albedo", fe_alb),
    'fe_em': make_image("SQ_tex_feathers_emission", fe_em),
}

# ================================================================ MATERIALS
def mat(name, color=(0.8, 0.8, 0.8), rough=0.8, metal=0.0, alb=None, nrm=None, nstr=1.0, emis=None, estr=0.0, emtex=None, double=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if alb:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = IMG[alb]
        nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    if nrm:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = IMG[nrm]
        nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = nstr
        nt.links.new(t.outputs["Color"], nm.inputs["Color"]); nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    if emis is not None or emtex:
        b.inputs["Emission Color"].default_value = (*(emis or (1, 1, 1)), 1)
        b.inputs["Emission Strength"].default_value = estr
        if emtex:
            t = nt.nodes.new("ShaderNodeTexImage"); t.image = IMG[emtex]
            nt.links.new(t.outputs["Color"], b.inputs["Emission Color"])
    m.use_backface_culling = not double
    return m

MATS = {
    M_SAND: mat(M_SAND, rough=0.88, alb='sand_alb', nrm='sand_nrm', nstr=1.0),
    M_FAI: mat(M_FAI, rough=0.28, alb='fai_alb', nrm='fai_nrm', nstr=0.6),
    M_LAP: mat(M_LAP, rough=0.38, alb='lap_alb', nrm='fai_nrm', nstr=0.4),
    M_GOLD: mat(M_GOLD, color=(0.80, 0.55, 0.22), rough=0.32, metal=1.0),
    M_CARA: mat(M_CARA, rough=0.24, metal=0.55, alb='lap_alb', nrm='fai_nrm', nstr=0.3),
    M_PLATE: mat(M_PLATE, rough=0.42, alb='bas_alb'),
    M_DUNE: mat(M_DUNE, rough=0.95, alb='dune_alb', nrm='dune_nrm', nstr=0.8),
    M_RIM: mat(M_RIM, color=(1.0, 0.72, 0.35), rough=0.3, emis=(1.0, 0.62, 0.22), estr=4.0),
    M_HONEY: mat(M_HONEY, color=(0.85, 0.50, 0.10), rough=0.12, emis=(1.0, 0.55, 0.08), estr=3.0),
    M_SUN: mat(M_SUN, color=(1.0, 0.72, 0.28), rough=0.25, metal=0.6, emis=(1.0, 0.70, 0.28), estr=2.5),
    M_FEATH: mat(M_FEATH, rough=0.45, alb='fe_alb', emtex='fe_em', estr=3.0, double=True),
}
UVSCALE = {M_SAND: 1 / 1.6, M_FAI: 1 / 0.35, M_LAP: 1 / 0.5, M_GOLD: 1.0, M_CARA: 1 / 0.4, M_PLATE: 1 / 0.6,
           M_DUNE: 1 / 0.8, M_RIM: 1.0, M_HONEY: 1.0, M_SUN: 1.0, M_FEATH: 1.0}

# ================================================================ BLENDER OBJECTS
def G2B(p):
    return (p[0], -p[2], p[1])

ROOTOBJ = bpy.data.objects.new("SandstoneQuarry_Gate", None)
bpy.context.scene.collection.objects.link(ROOTOBJ)

def newell(pts):
    nx = ny = nz = 0.0
    for i in range(len(pts)):
        a = pts[i]; b = pts[(i + 1) % len(pts)]
        nx += (a[1] - b[1]) * (a[2] + b[2]); ny += (a[2] - b[2]) * (a[0] + b[0]); nz += (a[0] - b[0]) * (a[1] + b[1])
    return nx, ny, nz

def build_object(name, mbx, pivot, faces_sel=None):
    fids = range(len(mbx.f)) if faces_sel is None else faces_sel
    used = {}
    verts = []; cols = []; remap = {}; faces = []; fmat = []; loop_uv = []
    mats = []
    for fi in fids:
        f = mbx.f[fi]; mname = mbx.m[fi]
        if mname not in used:
            used[mname] = len(mats); mats.append(mname)
        nf = []
        for vi in f:
            if vi not in remap:
                remap[vi] = len(verts)
                p = mbx.v[vi]
                verts.append(G2B((p[0] - pivot[0], p[1] - pivot[1], p[2] - pivot[2])))
                cols.append(mbx.c[vi])
            nf.append(remap[vi])
        faces.append(nf); fmat.append(used[mname])
        # uv per loop
        pts = [mbx.v[vi] for vi in f]
        nx, ny, nz = newell(pts)
        ax, ay, az = abs(nx), abs(ny), abs(nz)
        sc = UVSCALE[mname]
        for vi in f:
            if mbx.uv[vi] is not None:
                loop_uv.append(mbx.uv[vi]); continue
            x, y, z = mbx.v[vi]
            if ay >= ax and ay >= az:
                loop_uv.append((x * sc, z * sc))
            elif ax >= az:
                loop_uv.append((z * sc, y * sc))
            else:
                loop_uv.append((x * sc, y * sc))
    me = bpy.data.meshes.new(name + "_mesh")
    me.from_pydata(verts, [], faces)
    me.update()
    for mname in mats:
        me.materials.append(MATS[mname])
    me.polygons.foreach_set("material_index", fmat)
    uvl = me.uv_layers.new(name="UVMap")
    flat = [c for uv in loop_uv for c in uv]
    uvl.data.foreach_set("uv", flat)
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    try:
        me.set_sharp_from_angle(angle=math.radians(34))
    except Exception as e:
        print("sharp fail", e)
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = ROOTOBJ
    ob.location = G2B(pivot)
    ob["sq_tints"] = 0
    return ob, cols

objs = []
# static: consolidate by material
by_mat = {}
for fi, mname in enumerate(STATIC.m):
    by_mat.setdefault(mname, []).append(fi)
STATIC_NAMES = {M_SAND: "SQ_Static_Sandstone", M_FAI: "SQ_Static_Faience", M_LAP: "SQ_Static_Lapis", M_GOLD: "SQ_Static_Gold",
                M_CARA: "SQ_Static_Scarab_Carapace", M_PLATE: "SQ_Nameplate", M_DUNE: "SQ_Static_Sand_Drifts", M_RIM: "SQ_Static_Rim_Trim",
                M_HONEY: "SQ_Static_Honey_Streams", M_SUN: "SQ_Static_Sun_Disc", M_FEATH: "SQ_Static_Jewels"}
for mname, fl in by_mat.items():
    objs.append(build_object(STATIC_NAMES[mname], STATIC, (0, 0, 0), fl))
for pname, (pm, piv) in PARTS.items():
    objs.append(build_object(pname, pm, piv))
bpy.context.view_layer.update()

# ================================================================ AO bake to vertex colours (ray traced against whole gate)
print("[SQ] baking AO")
allv = []; allp = []
for ob, _ in objs:
    mw = ob.matrix_world; base = len(allv)
    allv += [mw @ v.co for v in ob.data.vertices]
    allp += [[base + i for i in p.vertices] for p in ob.data.polygons]
bvh = BVHTree.FromPolygons(allv, allp, epsilon=0.0)
DIRS = []
for i in range(10):
    u = (i + 0.5) / 10; phi = i * 2.399963
    r = math.sqrt(u); DIRS.append((r * math.cos(phi), r * math.sin(phi), math.sqrt(1 - u)))
for ob, cols in objs:
    me = ob.data; mw = ob.matrix_world; m3 = mw.to_3x3()
    out = []
    for i, v in enumerate(me.vertices):
        p = mw @ v.co; n = (m3 @ v.normal).normalized()
        t = n.orthogonal().normalized(); b = n.cross(t)
        occ = 0.0
        org = p + n * 0.004
        for dx, dy, dz in DIRS:
            d = (t * dx + b * dy + n * dz)
            hit = bvh.ray_cast(org, d, 0.45)
            if hit[0] is not None:
                occ += 1.0 - min(1.0, hit[3] / 0.45) * 0.6
        ao = 1.0 - 0.75 * (occ / len(DIRS))
        gy = p.z  # godot y
        grime = 0.82 + 0.18 * min(1.0, max(0.0, gy / 0.6))
        c = cols[i]
        out += [c[0] * ao * grime, c[1] * ao * (grime * 0.97 + 0.03), c[2] * ao * (grime * 0.92 + 0.08), 1.0]
    ca_ = me.color_attributes.new(name="Color", type='FLOAT_COLOR', domain='POINT')
    ca_.data.foreach_set("color", out)
    me.color_attributes.active_color = ca_
    try:
        me.color_attributes.render_color_index = 0
    except Exception:
        pass

# ================================================================ VALIDATION
def rot_z(p, piv, ang):
    x, y = p[0] - piv[0], p[1] - piv[1]
    return (piv[0] + x * math.cos(ang) - y * math.sin(ang), piv[1] + x * math.sin(ang) + y * math.cos(ang), p[2])

OPEN = {"Wing_R_0": 0.07, "Wing_R_1": -0.332, "Wing_R_2": -0.733, "Wing_L_0": -0.07, "Wing_L_1": 0.332, "Wing_L_2": 0.733}
lo = [1e9] * 3; hi = [-1e9] * 3
def acc(p):
    for c in range(3):
        lo[c] = min(lo[c], p[c]); hi[c] = max(hi[c], p[c])
bad_hole = 0
def in_hole(p):
    x, y, z = p
    if y < 0.045 or y > 2.78:
        return False
    if y <= 1.94:
        return abs(x) < 0.84 - 1e-3
    return math.hypot(x, y - 1.94) < 0.84 - 1e-3
for p in STATIC.v:
    acc(p); bad_hole += in_hole(p)
for pname, (pm, piv) in PARTS.items():
    for p in pm.v:
        acc(p); bad_hole += in_hole(p)
        if pname in OPEN:
            q = rot_z(p, piv, OPEN[pname] * 1.15); acc(q); bad_hole += in_hole(q)
        if pname.startswith("Plumb"):
            for s in (-1, 1):
                acc(rot_z(p, piv, s * 0.12))
tris = sum(len(p.vertices) - 2 for ob, _ in objs for p in ob.data.polygons)
print("[SQ] bounds lo", [round(v, 3) for v in lo], "hi", [round(v, 3) for v in hi])
for ob, _ in objs:
    print("   ", ob.name, sum(len(p.vertices) - 2 for p in ob.data.polygons))
print("[SQ] hole violations", bad_hole, "tris", tris, "objects", len(objs))

# ================================================================ EXPORT
bpy.ops.object.select_all(action='DESELECT')
glb = os.path.join(OUT, "sandstone_quarry.glb")
kw = dict(filepath=glb, export_format='GLB', export_yup=True, export_apply=True, export_animations=False,
          export_cameras=False, export_lights=False, export_vertex_color='ACTIVE', export_image_format='JPEG',
          export_image_quality=88, export_materials='EXPORT')
for attempt in range(6):
    try:
        bpy.ops.export_scene.gltf(**kw)
        break
    except TypeError as e:
        msg = str(e)
        print("export retry:", msg)
        bad = [k for k in list(kw) if k in msg and k not in ('filepath', 'export_format')]
        if not bad:
            raise
        for k in bad:
            kw.pop(k)

motions = []
for side, s in (("R", 1), ("L", -1)):
    for k in range(3):
        nm = "Wing_%s_%d" % (side, k)
        motions.append({"node": nm, "kind": "open", "axis": [0, 0, 1], "speed": 1.4, "amount": OPEN[nm], "phase": 0})
        motions.append({"node": nm, "kind": "swing", "axis": [0, 0, s], "speed": 0.9 + 0.15 * k, "amount": 0.022, "phase": 0.7 * k, "boost": 1.2})
motions += [
    {"node": "Sun_Rays", "kind": "turn", "axis": [0, 0, 1], "speed": 0.22, "amount": 1, "phase": 0, "boost": 2.5},
    {"node": "Plumb_R", "kind": "swing", "axis": [0, 0, 1], "speed": 2.3, "amount": 0.06, "phase": 0, "boost": 0.8},
    {"node": "Plumb_R", "kind": "swing", "axis": [1, 0, 0], "speed": 2.3, "amount": 0.025, "phase": 1.57},
    {"node": "Plumb_L", "kind": "swing", "axis": [0, 0, 1], "speed": 2.2, "amount": 0.06, "phase": 2.1, "boost": 0.8},
    {"node": "Plumb_L", "kind": "swing", "axis": [1, 0, 0], "speed": 2.2, "amount": 0.025, "phase": 3.6},
    {"node": "Honey_Drop_R", "kind": "bob", "axis": [0, 1, 0], "speed": 2.6, "amount": 0.022, "phase": 0, "boost": 0.6},
    {"node": "Honey_Drop_R", "kind": "pulse", "axis": [0, 1, 0], "speed": 2.6, "amount": 0.12, "phase": 1.2},
    {"node": "Honey_Drop_L", "kind": "bob", "axis": [0, 1, 0], "speed": 2.4, "amount": 0.022, "phase": 1.7, "boost": 0.6},
    {"node": "Honey_Drop_L", "kind": "pulse", "axis": [0, 1, 0], "speed": 2.4, "amount": 0.12, "phase": 2.9},
    {"node": M_SUN, "kind": "glow", "axis": [0, 0, 1], "speed": 1.1, "amount": 0.25, "phase": 0, "boost": 1.0},
    {"node": M_RIM, "kind": "glow", "axis": [0, 0, 1], "speed": 0.8, "amount": 0.3, "phase": 0.5, "boost": 1.5},
    {"node": M_HONEY, "kind": "glow", "axis": [0, 0, 1], "speed": 1.7, "amount": 0.35, "phase": 1.0, "boost": 0.8},
    {"node": M_FEATH, "kind": "glow", "axis": [0, 0, 1], "speed": 2.0, "amount": 0.4, "phase": 2.0, "boost": 1.5},
]
with open(os.path.join(OUT, "sandstone_quarry.json"), "w") as fh:
    json.dump(motions, fh, indent=1)
stats = {"triangles": tris, "objects": len(objs), "bounds_lo": lo, "bounds_hi": hi, "hole_violations": bad_hole,
         "glb_bytes": os.path.getsize(glb)}
with open(os.path.join(OUT, "build_stats.json"), "w") as fh:
    json.dump(stats, fh, indent=1)
print("[SQ] done", stats)
