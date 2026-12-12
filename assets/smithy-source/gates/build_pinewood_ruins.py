# Pinewood Ruins hero gateway - deterministic Blender 4.5 build script.
# Authoring is done in GODOT coordinates (X right, Y up, +Z toward viewer) and
# converted to Blender (x, -z, y) at mesh creation; glTF export uses export_yup.
# Run: blender -b -t 2 --factory-startup --python-exit-code 1 -P src/build_pinewood_ruins.py
import bpy, bmesh, math, os, json, random, struct, time
import numpy as np
from mathutils import Vector as V, Matrix, noise
from mathutils.bvhtree import BVHTree

T0 = time.time()
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, '..', 'output'))
os.makedirs(OUT, exist_ok=True)
GLB = os.path.join(OUT, 'pinewood_ruins.glb')
JSN = os.path.join(OUT, 'pinewood_ruins.json')
RNG = random.Random(1213)

# ---------------------------------------------------------------- helpers
def clamp(x, a=0.0, b=1.0): return a if x < a else (b if x > b else x)
def smooth(e0, e1, x):
    t = clamp((x - e0) / (e1 - e0)); return t * t * (3 - 2 * t)
def mix(a, b, t): return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))
def nz(x, y, z): return noise.noise(V((x, y, z)))
def lin(c): return tuple(pow(max(0.0, x), 2.2) for x in c)

# palette (sRGB)
RUSSET = (0.52, 0.30, 0.17); BARK_D = (0.22, 0.13, 0.085); MOSS = (0.36, 0.48, 0.17)
FOREST = (0.19, 0.36, 0.17); SAGE = (0.70, 0.77, 0.62); STONE = (0.56, 0.59, 0.53)
NEEDLE = (0.13, 0.30, 0.16); NEEDLE_T = (0.50, 0.64, 0.36); LICHEN = (0.80, 0.84, 0.66)

def crs_list(P, n):
    out = []; m = len(P)
    for i in range(m - 1):
        p0 = P[max(i - 1, 0)]; p1 = P[i]; p2 = P[i + 1]; p3 = P[min(i + 2, m - 1)]
        for k in range(n):
            t = k / n; t2 = t * t; t3 = t2 * t
            out.append([0.5 * (2 * b + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t2 + (-a + 3 * b - 3 * c + d) * t3)
                        for a, b, c, d in zip(p0, p1, p2, p3)])
    out.append(list(P[-1]))
    return out
def crs(P, n): return [V(q) for q in crs_list([list(p) for p in P], n)]

class Geo:
    def __init__(s): s.parts = {}
    def add(s, mat, verts, faces, uvs=None, cols=None, solid=True):
        if not verts: return
        verts = [V(v) for v in verts]
        faces = [tuple(f) for f in faces]
        if solid:  # orient outward via signed volume about centroid
            c = sum(verts, V((0, 0, 0))) / len(verts); vol = 0.0
            for f in faces:
                a = verts[f[0]] - c
                for k in range(1, len(f) - 1):
                    vol += a.dot((verts[f[k]] - c).cross(verts[f[k + 1]] - c))
            if vol < 0: faces = [tuple(reversed(f)) for f in faces]
        P = s.parts.setdefault(mat, [[], [], [], []])
        o = len(P[0])
        P[0].extend(verts); P[1].extend([tuple(i + o for i in f) for f in faces])
        P[2].extend(uvs if uvs else [(0.0, 0.0)] * len(verts))
        P[3].extend(cols if cols else [(1.0, 1.0, 1.0)] * len(verts))

def frames(pts, up=None):
    n = len(pts); T = []
    for i in range(n):
        t = pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]
        T.append(t.normalized() if t.length > 1e-9 else V((0, 1, 0)))
    u = V(up) if up is not None else (V((0, 1, 0)) if abs(T[0].y) < 0.9 else V((1, 0, 0)))
    n0 = u - T[0] * u.dot(T[0])
    if n0.length < 1e-6: n0 = T[0].orthogonal()
    N = [n0.normalized()]
    for i in range(1, n):
        m = N[-1] - T[i] * N[-1].dot(T[i])
        N.append(m.normalized() if m.length > 1e-6 else N[-1].copy())
    B = [T[i].cross(N[i]) for i in range(n)]
    return T, N, B

def tube(geo, mat, pts, radii, sides=10, disp=None, colf=None, cap0=True, cap1=True,
         uvs=(1.0, 1.0), sx=1.0, sy=1.0, up=None):
    pts = [V(p) for p in pts]; n = len(pts)
    if callable(radii): radii = [radii(i / (n - 1)) for i in range(n)]
    elif isinstance(radii, (int, float)): radii = [float(radii)] * n
    T, N, B = frames(pts, up)
    s = [0.0]
    for i in range(1, n): s.append(s[-1] + (pts[i] - pts[i - 1]).length)
    verts, uv, col = [], [], []
    for i in range(n):
        t = i / (n - 1)
        for j in range(sides + 1):
            a = 2 * math.pi * (j % sides) / sides
            f, g = (disp(a, s[i], t, radii[i]) if disp else (0.0, 0.5))
            r = radii[i] * (1 + f)
            verts.append(pts[i] + (N[i] * (math.cos(a) * sx) + B[i] * (math.sin(a) * sy)) * r)
            uv.append((j / sides * uvs[0], s[i] * uvs[1]))
            col.append(colf(t, a, g) if colf else (1, 1, 1))
    W = sides + 1; faces = []
    for i in range(n - 1):
        for j in range(sides):
            a = i * W + j; faces.append((a, a + 1, a + 1 + W, a + W))
    if cap1:
        c = len(verts); verts.append(pts[-1] + T[-1] * radii[-1] * 0.3); uv.append((0.5, s[-1] * uvs[1])); col.append(col[-1])
        b = (n - 1) * W
        for j in range(sides): faces.append((c, b + j, b + j + 1))
    if cap0:
        c = len(verts); verts.append(pts[0] - T[0] * radii[0] * 0.3); uv.append((0.5, 0.0)); col.append(col[0])
        for j in range(sides): faces.append((c, j + 1, j))
    geo.add(mat, verts, faces, uv, col)
    return pts

def ellipsoid(geo, mat, c, X, Y, Z, rx, ry, rz, sides=10, rings=7, col=(1, 1, 1)):
    c = V(c); Z = V(Z).normalized()
    pts = []; rad = []
    for i in range(rings + 1):
        th = math.pi * (1 - i / rings)
        pts.append(c + Z * (rz * math.cos(th))); rad.append(max(1e-4, math.sin(th)))
    tube(geo, mat, pts, rad, sides=sides, cap0=False, cap1=False, sx=rx, sy=ry, up=V(X),
         colf=lambda t, a, g: col)

def needles(geo, c, d, length, n, rng, spread=1.0, colA=NEEDLE, colB=NEEDLE_T, thick=0.0042, mat='PW_Pine_Needles'):
    d = V(d).normalized(); c = V(c)
    t1 = d.cross(V((0, 1, 0)))
    if t1.length < 1e-3: t1 = d.cross(V((1, 0, 0)))
    t1.normalize(); t2 = d.cross(t1)
    verts, faces, uv, col = [], [], [], []
    for k in range(n):
        ang = rng.random() * 2 * math.pi; el = spread * (0.2 + 0.8 * math.sqrt(rng.random()))
        rd = t1 * math.cos(ang) + t2 * math.sin(ang)
        v = (d * math.cos(el * 0.9) + rd * math.sin(el * 0.9)).normalized()
        L = length * (0.65 + 0.35 * rng.random())
        root = c + rd * 0.012 * rng.random()
        tip = root + v * L + V((0, -0.18 * L * math.sin(el), 0))
        p1 = v.cross(t1 if abs(v.dot(t1)) < 0.9 else t2).normalized(); p2 = v.cross(p1)
        o = len(verts); jit = rng.random()
        for q in range(3):
            aa = q * 2.0944
            verts.append(root + (p1 * math.cos(aa) + p2 * math.sin(aa)) * thick)
            uv.append((q / 3, 0)); col.append(mix(colA, FOREST, jit * 0.4))
        verts.append(tip); uv.append((0.5, 1)); col.append(mix(colB, colA, jit * 0.3))
        faces += [(o, o + 1, o + 3), (o + 1, o + 2, o + 3), (o + 2, o, o + 3)]
    geo.add(mat, verts, faces, uv, col, solid=False)

def cone(geo, top, dirv, L=0.10, R=0.034, mat='PW_Pine_Cone'):
    d = V(dirv).normalized(); top = V(top)
    pts = [top + d * (L * i / 9) for i in range(10)]
    rad = lambda t: R * (math.sin(math.pi * min(1.0, 0.12 + t)) ** 0.7) * (1 - 0.35 * t) + 0.002
    def dsp(a, s, t, r):
        sc = max(0.0, math.sin(a * 5 + t * 22)) ** 2; return 0.38 * sc - 0.12, sc
    tube(geo, mat, pts, rad, sides=10, disp=dsp,
         colf=lambda t, a, g: mix((0.28, 0.15, 0.09), (0.74, 0.53, 0.32), g * 0.85))

def fern(geo, base, dirh, L, rng):
    base = V(base); dh = V((dirh[0], 0, dirh[1])).normalized(); up = V((0, 1, 0))
    rise = 0.55 + 0.25 * rng.random()
    pts = [base + dh * (L * t) + up * (L * rise * (1.6 * t - 1.25 * t * t)) for t in [i / 12 for i in range(13)]]
    sp = crs(pts, 1)
    tube(geo, 'PW_Pine_Needles', sp, lambda t: 0.007 * (1 - t) + 0.002, sides=4, cap0=False,
         colf=lambda t, a, g: mix(FOREST, MOSS, t))
    verts, faces, uv, col = [], [], [], []
    for k in range(15):
        t = 0.1 + 0.85 * k / 14
        fi = t * (len(sp) - 1); i0 = int(fi); i1 = min(i0 + 1, len(sp) - 1)
        p = sp[i0].lerp(sp[i1], fi - i0); tg = (sp[i1] - sp[max(i0 - 1, 0)]).normalized()
        side = tg.cross(up)
        side = side.normalized() if side.length > 1e-4 else V((1, 0, 0))
        ll = L * 0.21 * (math.sin(math.pi * min(1.0, t * 1.1)) ** 0.6) * (1 - 0.35 * t) + 0.01
        dap = 0.5 + 0.5 * nz(p.x * 6, p.y * 6, p.z * 6)
        for sg in (-1, 1):
            o = len(verts)
            tipp = p + side * sg * ll + tg * ll * 0.35 - up * ll * 0.28
            m1 = p + side * sg * ll * 0.5 + tg * ll * 0.17 + up * 0.008
            m2 = p + side * sg * ll * 0.45 - tg * ll * 0.06
            verts += [p, m1, tipp, m2]; uv += [(0, 0), (0.5, 0.2), (1, 0), (0.5, -0.2)]
            cA = mix(FOREST, MOSS, t * 0.7 * dap); cB = mix(MOSS, SAGE, 0.25 + 0.4 * t)
            col += [cA, cB, cB, cA]
            faces += [(o, o + 1, o + 2), (o, o + 2, o + 3)]
    geo.add('PW_Pine_Needles', verts, faces, uv, col, solid=False)

def bar(geo, mat, a, b, w, dz, Rm, center, col=(1, 1, 1)):
    a = V(a); b = V(b); d = b - a; d.normalize(); s = V((-d.y, d.x, 0)) * w * 0.5; z = V((0, 0, dz))
    a2 = a - d * w * 0.3; b2 = b + d * w * 0.3
    P = [a2 - s - z, a2 + s - z, b2 + s - z, b2 - s - z, a2 - s + z, a2 + s + z, b2 + s + z, b2 - s + z]
    P = [Rm @ p + V(center) for p in P]
    F = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    geo.add(mat, P, F, [(0, 0)] * 8, [col] * 8)

def glyphs(geo, Rm, center, face_z, spots, rng, h=0.13):
    for (gx, gy) in spots:
        bar(geo, 'PW_Rune_Glow', (gx, gy - h / 2, face_z), (gx, gy + h / 2, face_z), 0.02, 0.007, Rm, center)
        for k in range(rng.randint(2, 3)):
            yy = gy - h * 0.35 + k * h * 0.33; sg = rng.choice((-1, 1))
            bar(geo, 'PW_Rune_Glow', (gx, yy, face_z), (gx + sg * 0.045, yy + 0.035 * rng.choice((-1, 1)), face_z),
                0.016, 0.006, Rm, center)

def stone(geo, center, size, rot=0.0, lean=0.0, seed=0.0, broken='top', runes=None, rng=None, mat='PW_Rune_Stone'):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=2.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=6, use_grid_fill=True)
    bm.verts.index_update()
    sx, sy, sz = size; rb = 0.32
    Rm = Matrix.Rotation(rot, 3, 'Y') @ Matrix.Rotation(lean, 3, 'Z')
    verts, uv, col = [], [], []
    for v in bm.verts:
        p = v.co.copy()
        pc = V((clamp(p.x, -1 + rb, 1 - rb), clamp(p.y, -1 + rb, 1 - rb), clamp(p.z, -1 + rb, 1 - rb)))
        dv = p - pc
        if dv.length < 1e-6: dv = V((0, 1, 0))
        q = pc + dv.normalized() * rb
        nr = V((dv.x / sx, dv.y / sy, dv.z / sz)).normalized()
        loc = V((q.x * sx, q.y * sy, q.z * sz))
        amp = 0.032 * (1 - 0.85 * max(0.0, nr.z)) if runes else 0.032
        nn = nz(loc.x * 5 + seed, loc.y * 5, loc.z * 5) * 0.7 + nz(loc.x * 13, loc.y * 13 + seed, loc.z * 13) * 0.3
        loc += nr * amp * nn
        brk = 0
        if broken == 'top':
            cut = sy * (0.58 + 0.16 * nz(loc.x * 4 + seed, loc.z * 4, seed * 0.3)) + 0.35 * loc.x * math.sin(seed * 2.1)
            if loc.y > cut: loc.y = cut + (loc.y - cut) * 0.12; brk = 1
        elif broken == 'bottom':
            cut = -sy * (0.5 + 0.2 * nz(loc.x * 5 + seed, loc.z * 5, 1.0))
            if loc.y < cut: loc.y = cut + (loc.y - cut) * 0.12; brk = 1
        w = Rm @ loc + V(center)
        c = mix(STONE, SAGE, 0.5 + 0.5 * nz(w.x * 3, w.y * 3, w.z * 3))
        c = mix(c, (0.46, 0.40, 0.31), clamp(0.6 * nz(w.x * 7, w.y * 2, w.z * 7)))
        if brk: c = mix(c, LICHEN, 0.55)
        verts.append(w); col.append(c)
        an = (abs(nr.x), abs(nr.y), abs(nr.z))
        if an[1] >= an[0] and an[1] >= an[2]: uv.append((w.x * 1.3, w.z * 1.3))
        elif an[0] >= an[2]: uv.append((w.z * 1.3, w.y * 1.3))
        else: uv.append((w.x * 1.3, w.y * 1.3))
    faces = [tuple(v.index for v in f.verts) for f in bm.faces]
    bm.free()
    geo.add(mat, verts, faces, uv, col)
    if runes: glyphs(geo, Rm, center, sz + 0.004, runes, rng)
    return Rm

def bevel_box(geo, mat, center, half, bev=0.012, seg=2, col=(1, 1, 1), uvs=1.0):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=V(half) * 2, verts=bm.verts)
    bmesh.ops.bevel(bm, geom=bm.edges[:] + bm.verts[:], offset=bev, segments=seg, profile=0.5, affect='EDGES')
    bm.verts.index_update()
    verts = [v.co + V(center) for v in bm.verts]
    faces = [tuple(v.index for v in f.verts) for f in bm.faces]
    bm.free()
    geo.add(mat, verts, faces, [(p.x * uvs, p.y * uvs) for p in verts], [col] * len(verts))

def bark_disp(k):
    def f(a, s, t, r):
        ridge = abs(math.sin(a * 5 + s * 2.6 + 2.0 * nz(s * 1.4, a, k)))
        plates = nz(a * 1.4, s * 4.0, k + 3)
        return 0.11 * (ridge - 0.5) + 0.07 * plates, ridge
    return f
def bark_col(t, a, g): return mix(BARK_D, RUSSET, 0.25 + 0.75 * g)

# ---------------------------------------------------------------- geometry containers
STATIC = Geo()
NODES = {}  # name -> dict(geo, pivot, parent)
def node(name, pivot, parent=None):
    NODES[name] = dict(geo=Geo(), pivot=V(pivot), parent=parent); return NODES[name]['geo']

# ---------------------------------------------------------------- 1. living bark arch frame
HR, SPRING, HTOP = 0.84, 1.94, 2.78
def hole_path(nj, na, d=0.0, y0=-0.02):
    pts, nrm = [], []
    for i in range(nj + 1):
        y = y0 + (SPRING - y0) * i / nj; pts.append((-HR - d, y)); nrm.append((-1.0, 0.0))
    for i in range(1, na):
        a = math.pi - math.pi * i / na
        pts.append((math.cos(a) * (HR + d), SPRING + math.sin(a) * (HR + d))); nrm.append((math.cos(a), math.sin(a)))
    for i in range(nj + 1):
        y = SPRING - (SPRING - y0) * i / nj; pts.append((HR + d, y)); nrm.append((1.0, 0.0))
    s = [0.0]
    for i in range(1, len(pts)): s.append(s[-1] + math.dist(pts[i], pts[i - 1]))
    return pts, nrm, s

PROF0 = [(0.0, -0.30), (0.0, -0.10), (0.0, 0.10), (0.0, 0.30), (0.025, 0.385), (0.09, 0.43), (0.18, 0.445),
         (0.27, 0.42), (0.35, 0.36), (0.42, 0.25), (0.46, 0.10), (0.47, -0.05), (0.45, -0.18), (0.39, -0.28),
         (0.29, -0.34), (0.17, -0.36), (0.07, -0.35), (0.015, -0.33)]
PROF = []
for i in range(len(PROF0)):
    a = PROF0[i]; b = PROF0[(i + 1) % len(PROF0)]
    PROF.append(a)
    if not (a[0] == 0.0 and b[0] == 0.0): PROF.append(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))
NP = len(PROF)
PN = []
for i in range(NP):
    a = PROF[(i - 1) % NP]; b = PROF[(i + 1) % NP]
    td, tz = b[0] - a[0], b[1] - a[1]; L = math.hypot(td, tz) or 1
    PN.append((-tz / L, td / L))

def frame_xform(b, nrm, dd, z, s, y, u, pn, rough=True):
    flare = 1 + 0.42 * smooth(0.6, 0.0, y)
    bul = 1 + 0.08 * nz(s * 0.9, 0.3, 1.7)
    zs = 1 + 0.3 * (flare - 1)
    g = 0.5; disp = 0.0
    if dd > 0.001 and rough:
        ridge = abs(math.sin(u * 2 * math.pi * 4 + s * 2.2 + 1.5 * nz(s * 0.7, u * 3, 0.0)))
        sm = s % 1.15
        band = math.exp(-((sm - 0.57) ** 2) / 0.0035)
        chev = abs(math.sin(u * 2 * math.pi * 9 + (sm - 0.57) * 70)) if band > 0.2 else 0.5
        disp = 0.032 * (ridge - 0.5) + 0.026 * nz(s * 2.5, u * 6, 2.0)
        disp = disp * (1 - band) + band * (0.03 + 0.012 * chev)
        g = ridge * (1 - band) + band * (0.6 + 0.4 * chev)
        disp *= min(1.0, dd / 0.05)
    if dd > 0.001:
        d2 = max(0.004, dd * flare * bul + pn[0] * disp); z2 = z * zs + pn[1] * disp
    else:
        d2 = 0.0; z2 = z * zs
    return V((b[0] + nrm[0] * d2, b[1] + nrm[1] * d2, z2)), g, (1 if dd > 0.001 and rough and abs(((s % 1.15) - 0.57)) < 0.06 else 0)

def build_frame():
    pts, nrms, ss = hole_path(22, 52)
    verts, uv, col, faces = [], [], [], []
    W = NP + 1
    for k, (b, nr, s) in enumerate(zip(pts, nrms, ss)):
        y = b[1]; up = 0.0
        for j in range(W):
            jj = j % NP; dd, z = PROF[jj]
            u = j / NP
            p, g, band = frame_xform(b, nr, dd, z, s, y, u, PN[jj])
            verts.append(p); uv.append((u * 3.0, s * 0.9))
            c = mix(BARK_D, RUSSET, 0.25 + 0.75 * g)
            lich = nz(p.x * 2.3, p.y * 2.3, p.z * 2.3)
            if lich > 0.35: c = mix(c, SAGE, smooth(0.35, 0.6, lich) * 0.6)
            if band: c = mix(c, SAGE, 0.55 * g + 0.2)
            if dd < 0.001: c = mix(c, BARK_D, 0.35)
            col.append(c)
    for k in range(len(pts) - 1):
        for j in range(NP):
            a = k * W + j; faces.append((a, a + 1, a + 1 + W, a + W))
    STATIC.add('PW_Bark_Living', verts, faces, uv, col)
    # luminous contoured rim trims (front + back), hugging the inner rim
    for (dd, z, pnx) in ((0.03, 0.392, (-0.6, 0.8)), (0.03, -0.338, (-0.6, -0.8))):
        tp, tn, ts = hole_path(28, 72, 0.0, 0.06)
        cps = []
        for b, nr, s in zip(tp, tn, ts):
            p, _, _ = frame_xform(b, nr, dd, z, s, b[1], 0.0, pnx, rough=False)
            cps.append(p)
        trad = lambda t, n=len(cps), L=ts[-1]: 0.017 * (1 + 0.45 * abs(math.sin(t * L * 16)) ** 3)
        tube(STATIC, 'PW_Rim_Glow', cps, trad, sides=7, colf=lambda t, a, g: (1, 1, 1))
    # elfin fissure veins running through the bark front & back
    fz = [(0.025, 0.385), (0.09, 0.43), (0.18, 0.445), (0.27, 0.42), (0.35, 0.36)]
    def zf(d):
        for i in range(len(fz) - 1):
            if fz[i][0] <= d <= fz[i + 1][0]:
                t = (d - fz[i][0]) / (fz[i + 1][0] - fz[i][0]); return fz[i][1] + (fz[i + 1][1] - fz[i][1]) * t
        return fz[-1][1]
    for (s0, s1, kk, back) in ((0.3, 2.3, 0.0, 1), (2.6, 4.2, 1.7, 1), (4.4, 6.3, 3.1, 1), (1.0, 5.6, 4.4, -1)):
        tp, tn, ts = hole_path(40, 80)
        cps = []
        for b, nr, s in zip(tp, tn, ts):
            if s0 <= s <= s1:
                d = 0.17 + 0.07 * math.sin(s * 3.3 + kk) + 0.02 * math.sin(s * 11 + kk)
                z = zf(d) if back > 0 else -0.355
                p, _, _ = frame_xform(b, nr, d, z, s, b[1], 0.0, (0, back), rough=False)
                cps.append(p)
        tube(STATIC, 'PW_Fissure_Glow', cps, lambda t: 0.015 * (0.4 + 0.6 * math.sin(math.pi * t)), sides=5)
build_frame()

# ---------------------------------------------------------------- 2. twisting pine trunks, roots, boughs
def trunk(cx, cz, y1, r0, r1, turns, hr, phase, k, lean):
    n = 40
    for st in range(2):
        pts, rad, vein = [], [], []
        for i in range(n + 1):
            t = i / n; y = -0.02 + (y1 + 0.02) * t
            a = phase + st * math.pi + turns * 2 * math.pi * t
            h = hr * (1 - 0.35 * t)
            pts.append(V((cx + h * math.cos(a) + lean * t * t, y, cz + h * math.sin(a))))
            rad.append((r0 + (r1 - r0) * t) * (1 + 0.35 * smooth(0.25, 0.0, t)) * (1 - 0.18 * st))
        tube(STATIC, 'PW_Bark_Living', pts, rad, sides=11, disp=bark_disp(k + st), colf=bark_col, uvs=(2.0, 0.7))
        T, N, B = frames(pts)
        vp = []
        for i, p in enumerate(pts):
            a = st * 2.1 + k + i * 0.11
            vp.append(p + (N[i] * math.cos(a) + B[i] * math.sin(a)) * rad[i] * 0.93)
        tube(STATIC, 'PW_Fissure_Glow', vp[3:-4], lambda t: 0.017 * (0.3 + 0.7 * math.sin(math.pi * t)), sides=5)
trunk(-1.20, -0.10, 3.55, 0.21, 0.09, 0.85, 0.15, 0.4, 10, -0.12)
trunk(1.22, -0.12, 3.15, 0.22, 0.11, -0.75, 0.15, 2.0, 20, 0.10)

def root(cx, cz, dx, dz, r0, k):
    pts = crs([(cx + 0.08 * dx, 0.42, cz + 0.08 * dz), (cx + 0.45 * dx, 0.17, cz + 0.45 * dz + 0.03),
               (cx + 0.8 * dx, 0.05, cz + 0.8 * dz), (cx + dx, 0.0, cz + dz)], 5)
    tube(STATIC, 'PW_Bark_Living', pts, lambda t: r0 * (1 - 0.85 * t) + 0.012, sides=8,
         disp=bark_disp(k), colf=lambda t, a, g: mix(bark_col(t, a, g), MOSS, 0.35 * t), uvs=(1.5, 1.0))
for (dx, dz, r, k) in ((-0.36, 0.62, 0.13, 1), (-0.38, -0.42, 0.12, 2), (0.27, 0.72, 0.11, 3), (0.24, -0.40, 0.10, 4), (-0.30, 0.15, 0.12, 5)):
    root(-1.20, -0.10, dx, dz, r, k)
for (dx, dz, r, k) in ((0.36, 0.66, 0.13, 6), (0.37, -0.40, 0.12, 7), (-0.30, 0.70, 0.11, 8), (-0.26, -0.38, 0.10, 9), (0.33, 0.12, 0.11, 11)):
    root(1.22, -0.12, dx, dz, r, k)

BOUGHS = [
    [(-1.20, 3.40, -0.10), (-1.36, 3.62, 0.0), (-1.48, 3.82, 0.10), (-1.54, 3.98, 0.18)],
    [(-1.22, 2.90, -0.05), (-1.40, 3.04, 0.22), (-1.50, 3.08, 0.42)],
    [(-1.15, 2.55, -0.20), (-1.38, 2.70, -0.38), (-1.52, 2.80, -0.50)],
    [(1.22, 3.05, -0.12), (1.38, 3.32, -0.05), (1.50, 3.58, 0.05), (1.54, 3.78, 0.0)],
    [(1.25, 2.48, 0.0), (1.42, 2.60, 0.28), (1.50, 2.64, 0.47)],
    [(1.18, 3.05, -0.20), (1.36, 3.22, -0.40), (1.50, 3.28, -0.50)],
]
rb = random.Random(77)
for bi, bpts in enumerate(BOUGHS):
    pts = crs(bpts, 5)
    tube(STATIC, 'PW_Bark_Living', pts, lambda t: 0.075 * (1 - 0.75 * t) + 0.01, sides=7,
         disp=bark_disp(30 + bi), colf=bark_col)
    for fr in (0.35, 0.55, 0.75, 0.97):
        i = int(fr * (len(pts) - 1)); p = pts[i]
        tg = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        d = (tg * 0.7 + V((0, 0.55, 0)) + V((rb.uniform(-.3, .3), 0, rb.uniform(-.3, .3)))).normalized()
        needles(STATIC, p, d, 0.17 + 0.05 * rb.random(), 32, rb, spread=1.15)
    if bi in (0, 3, 2, 5):
        i = int(0.6 * (len(pts) - 1)); cone(STATIC, pts[i] - V((0, 0.03, 0)), (0.1, -1, 0.15))
        cone(STATIC, pts[i] + V((0.04, -0.02, 0.03)), (-0.2, -1, 0.05), L=0.085, R=0.03)

# ---------------------------------------------------------------- 3. broken mossy rune stones + ferns
rr = random.Random(5)
stone(STATIC, (-1.34, 0.53, 0.40), (0.21, 0.55, 0.15), rot=0.25, lean=-0.05, seed=1.3, runes=[(0, -0.28), (0.0, -0.02), (0.0, 0.22)], rng=rr)
stone(STATIC, (-1.12, 0.11, 0.58), (0.15, 0.12, 0.11), rot=0.7, lean=0.2, seed=2.2)
stone(STATIC, (1.32, 0.21, 0.42), (0.24, 0.22, 0.16), rot=-0.3, lean=0.03, seed=3.1, runes=[(-0.08, 0.0), (0.09, -0.02)], rng=rr)
stone(STATIC, (1.29, 0.47, 0.38), (0.17, 0.12, 0.13), rot=-0.75, lean=-0.12, seed=4.4)
stone(STATIC, (-1.25, 0.30, -0.42), (0.22, 0.30, 0.12), rot=0.1, lean=0.06, seed=5.7)
stone(STATIC, (1.30, 0.18, -0.42), (0.20, 0.18, 0.12), rot=-0.15, lean=-0.1, seed=6.2, runes=[(0.0, 0.0)], rng=rr)

rf = random.Random(9)
FERNS = [(-1.50, 0.62, (-0.4, 1.0)), (-1.05, 0.68, (0.15, 1.0)), (-1.58, 0.15, (-1.0, 0.3)), (-1.48, -0.50, (-0.6, -1.0)),
         (-1.00, -0.48, (0.0, -1.0)), (-1.20, 0.30, (-0.5, 0.8)), (1.52, 0.64, (0.4, 1.0)), (1.06, 0.68, (-0.1, 1.0)),
         (1.58, 0.18, (1.0, 0.2)), (1.45, -0.50, (0.6, -1.0)), (1.02, -0.50, (0.05, -1.0)), (1.10, 0.25, (0.3, 1.0)),
         (-1.42, 0.05, (-0.8, 0.6)), (1.44, 0.02, (0.9, 0.5))]
for (x, z, d) in FERNS:
    for kk in range(2):
        dd = (d[0] + rf.uniform(-0.35, 0.35), d[1] + rf.uniform(-0.35, 0.35))
        fern(STATIC, (x + rf.uniform(-.04, .04), 0.0, z + rf.uniform(-.04, .04)), dd, 0.38 + 0.18 * rf.random(), rf)

# ---------------------------------------------------------------- 4. nameplate with reveal
PLATE_C = V((0, 2.995, 0.54))
bevel_box(STATIC, 'PW_Bark_Living', (0, 2.995, 0.43), (0.95, 0.19, 0.04), bev=0.03, seg=3, col=mix(RUSSET, SAGE, 0.25), uvs=1.0)
bevel_box(STATIC, 'PW_Plate_DarkWood', (0, 2.995, 0.47), (0.86, 0.15, 0.07), bev=0.014, seg=2, col=(0.62, 0.58, 0.50), uvs=0.8)
def rrect(cx, cy, hx, hy, r, n=5):
    pts = []
    for (qx, qy, a0) in ((hx - r, hy - r, 0), (-hx + r, hy - r, 90), (-hx + r, -hy + r, 180), (hx - r, -hy + r, 270)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n); pts.append(V((cx + qx + r * math.cos(a), cy + qy + r * math.sin(a), 0)))
    return pts
bp = rrect(0, 2.995, 0.825, 0.115, 0.03)
bp = [p + V((0, 0, 0.545)) for p in bp] + [bp[0] + V((0, 0, 0.545))]
dense = []
for i in range(len(bp) - 1):
    for k in range(4): dense.append(bp[i].lerp(bp[i + 1], k / 4))
dense.append(bp[-1])
tube(STATIC, 'PW_Patina_Bronze', dense, 0.015, sides=8, colf=lambda t, a, g: mix((0.75, 0.85, 0.72), (1, 0.92, 0.75), 0.5 + 0.5 * math.sin(t * 60)))
for sg in (-1, 1):
    for (a0, dirn, rs, zo) in ((150, -1, 0.13, 0.49), (-150, 1, 0.09, 0.47)):
        cpts = []; cx = sg * 0.99
        for i in range(40):
            t = i / 39; th = math.radians(a0) + dirn * t * 2.0 * 2 * math.pi
            r = rs * math.exp(-1.5 * t)
            cpts.append(V((cx + sg * r * math.cos(th) * (1 if sg > 0 else 1), 2.995 + r * math.sin(th), zo + 0.02 * math.sin(t * 6))))
        if sg < 0: cpts = [V((-abs(p.x) if True else p.x, p.y, p.z)) if False else p for p in cpts]
        tube(STATIC, 'PW_Patina_Bronze', cpts, lambda t: 0.022 * (1 - t) + 0.007, sides=7,
             colf=lambda t, a, g: mix((0.7, 0.82, 0.70), (1.0, 0.9, 0.7), t))
    ellipsoid(STATIC, 'PW_Pine_Cone', V((sg * 0.88, 2.995, 0.55)), (0, 1, 0), (1, 0, 0), (0, 0, 1), 0.028, 0.045, 0.02, col=(0.8, 0.6, 0.4))
    tube(STATIC, 'PW_Bark_Living', crs([(sg * 0.56, 2.70, 0.34), (sg * 0.53, 2.78, 0.43), (sg * 0.48, 2.86, 0.45)], 4),
         lambda t: 0.045 - 0.012 * t, sides=8, disp=bark_disp(50), colf=bark_col)

# ---------------------------------------------------------------- 5. neck, crown halo of boughs
neck = crs([(0, 2.98, -0.24), (0, 3.18, -0.20), (0, 3.36, -0.13), (0, 3.46, -0.09)], 4)
tube(STATIC, 'PW_Bark_Living', neck, lambda t: 0.30 - 0.10 * t, sides=14, sx=1.0, sy=0.78,
     disp=bark_disp(60), colf=lambda t, a, g: mix(bark_col(t, a, g), SAGE, 0.25 * t), up=(1, 0, 0))
rh = random.Random(31)
froot = V((0, 3.30, -0.30))
for k in range(11):
    th = math.radians(14 + k * 15.2) + rh.uniform(-0.05, 0.05)
    ln = 0.50 + 0.38 * math.sin(th) + rh.uniform(-0.04, 0.04)
    d = V((math.cos(th), math.sin(th), 0))
    pts = crs([froot + d * 0.15, froot + d * ln * 0.5 + V((0, 0, -0.05)), froot + d * ln * 0.85 + V((0, 0.03, -0.12)),
               froot + d * ln + V((0, -0.02, -0.16))], 3)
    tube(STATIC, 'PW_Bark_Living', pts, lambda t: 0.032 * (1 - 0.7 * t) + 0.006, sides=6, disp=bark_disp(70 + k),
         colf=lambda t, a, g: mix(bark_col(t, a, g), SAGE, 0.4 * t))
    for fr in (0.45, 0.72, 0.97):
        i = int(fr * (len(pts) - 1))
        needles(STATIC, pts[i], (d + V((0, 0, 0.45))).normalized(), 0.15, 30, rh, spread=1.1, colA=FOREST, colB=SAGE)

# ---------------------------------------------------------------- 6. stag head (articulated)
HP = V((0, 3.40, -0.05)); S = 1.35
HEAD = node('Stag_Head', HP)
ST = [(0.11, -0.11, 0.05, 0.05, 0.0), (0.135, -0.075, 0.14, 0.15, 0.08), (0.15, 0.0, 0.155, 0.165, 0.18),
      (0.155, 0.07, 0.16, 0.16, 0.30), (0.145, 0.13, 0.15, 0.15, 0.42), (0.11, 0.21, 0.125, 0.14, 0.54),
      (0.07, 0.29, 0.10, 0.125, 0.66), (0.03, 0.37, 0.085, 0.11, 0.78), (0.0, 0.43, 0.08, 0.10, 0.88),
      (-0.02, 0.475, 0.07, 0.085, 0.95), (-0.03, 0.495, 0.035, 0.045, 1.0)]
EYES = [HP + V((sg * 0.188, 0.298, 0.135)) for sg in (-1, 1)]
def head_surface(row, ph, grain=True):
    cy, cz, w, h, t = row
    c = math.cos(ph); s = math.sin(ph)
    x = w * math.copysign(abs(c) ** 0.85, c); y = h * math.copysign(abs(s) ** 0.9, s)
    if s < 0:
        y *= 0.82; x *= 1 + 0.22 * max(0.0, -s) * smooth(0.25, 0.4, t) * smooth(0.65, 0.5, t)
    brow = math.exp(-((abs(ph - math.pi / 2) - 0.75) ** 2) / 0.06) * smooth(0.25, 0.33, t) * smooth(0.5, 0.4, t)
    y += h * 0.14 * brow; x *= 1 + 0.05 * brow
    g = 0.5 + 0.5 * math.sin(ph * 11 + t * 9 + 2.2 * nz(ph, t * 4, 1.0))
    f = 1 + 0.022 * (g - 0.5) if grain else 1.0
    return HP + V((x * f, cy + y * f, cz)) * S, g
def build_head():
    rows = crs_list([list(s) for s in ST], 3); M = 26
    verts, uv, col, faces = [], [], [], []
    for ri, row in enumerate(rows):
        t = row[4]
        for j in range(M + 1):
            ph = 2 * math.pi * (j % M) / M
            p, g = head_surface(row, ph)
            s = math.sin(ph)
            c = mix(BARK_D, RUSSET, 0.35 + 0.65 * g)
            c = mix(c, SAGE, smooth(0.55, 0.85, t) * (0.55 + 0.35 * s))
            blaze = math.exp(-((ph - math.pi / 2) ** 2) / 0.08) * smooth(0.28, 0.4, t) * smooth(0.8, 0.6, t)
            c = mix(c, SAGE, 0.6 * blaze)
            if s < -0.45: c = mix(c, BARK_D, 0.4)
            c = mix(c, (0.10, 0.08, 0.07), smooth(0.92, 0.98, t))
            for e in EYES:
                de = (p - e).length
                c = mix(c, (0.12, 0.09, 0.07), smooth(0.075, 0.035, de) * 0.8)
            verts.append(p); uv.append((j / M * 2, t * 3)); col.append(c)
    W = M + 1
    for r in range(len(rows) - 1):
        for j in range(M):
            a = r * W + j; faces.append((a, a + 1, a + 1 + W, a + W))
    c0 = len(verts); verts.append(HP + V((0, rows[0][0], rows[0][1] - 0.01)) * S); uv.append((0, 0)); col.append(col[0])
    for j in range(M): faces.append((c0, j + 1, j))
    c1 = len(verts); last = (len(rows) - 1) * W
    verts.append(HP + V((0, rows[-1][0], rows[-1][1] + 0.008)) * S); uv.append((0, 3)); col.append((0.1, 0.08, 0.07))
    for j in range(M): faces.append((c1, last + j, last + j + 1))
    HEAD.add('PW_Stag_Bark', verts, faces, uv, col)
    for sg, e in zip((-1, 1), EYES):
        X = V((sg * math.cos(0.35), 0, math.sin(0.35))); Z = V((-sg * math.sin(0.35), 0, math.cos(0.35))); Y = V((0, 1, 0))
        ellipsoid(HEAD, 'PW_Stag_Eye', e - X * 0.004, X, Y, Z, 0.024, 0.031, 0.049, sides=12, rings=8)
        for (hy, rr_, lo) in ((0.036, 0.012, 1), (-0.027, 0.0075, -1)):
            lp = [e + Z * (-math.cos(th) * 0.06) + Y * (lo * math.sin(th) * abs(hy) + 0.004 * lo) + X * 0.006
                  for th in [math.pi * i / 10 for i in range(11)]]
            tube(HEAD, 'PW_Stag_Bark', lp, lambda t, r=rr_: r * (0.4 + 0.6 * math.sin(math.pi * t)), sides=6,
                 colf=lambda t, a, g: mix(BARK_D, SAGE, 0.35))
        # leaf ears
        eb = HP + V((sg * 0.148, 0.355, -0.02)); ed = V((sg * 0.88, 0.40, -0.25)).normalized()
        ep = [eb + ed * 0.30 * (i / 10) + V((0, -0.08 * (i / 10) ** 2, 0)) for i in range(11)]
        tube(HEAD, 'PW_Stag_Bark', ep, lambda t: 0.075 * (math.sin(math.pi * (0.12 + 0.88 * t)) ** 0.7) + 0.004,
             sides=12, sx=1.0, sy=0.25, up=(0, 1, 0),
             colf=lambda t, a, g, sg=sg: mix(RUSSET, SAGE, 0.75) if math.sin(a) * sg > 0.2 else mix(BARK_D, RUSSET, 0.6))
    # forehead fissure glowing sigil line
    rows2 = crs_list([list(s) for s in ST], 6)
    fp = []
    for row in rows2:
        if 0.30 <= row[4] <= 0.64:
            p, _ = head_surface(row, math.pi / 2, grain=False)
            fp.append(p + V((0.012 * math.sin(row[4] * 45), -0.004, 0)))
    tube(HEAD, 'PW_Fissure_Glow', fp, lambda t: 0.010 * (0.3 + 0.7 * math.sin(math.pi * t)), sides=5)
build_head()

# ---------------------------------------------------------------- 7. antlers (articulated, children of head)
MB = [(0, 0, 0), (0.10, 0.08, -0.03), (0.26, 0.13, -0.07), (0.45, 0.17, -0.06), (0.64, 0.25, -0.02), (0.80, 0.38, 0.02),
      (0.90, 0.53, 0.03), (0.93, 0.66, -0.01), (0.88, 0.75, -0.05), (0.80, 0.79, -0.07)]
TINES = [(0.08, (0.15, 0.35, 0.9), 0.30), (0.24, (0.1, 0.8, 0.5), 0.28), (0.44, (-0.2, 0.95, 0.2), 0.34),
         (0.62, (0.05, 1.0, -0.1), 0.28), (0.80, (0.45, 0.9, 0.1), 0.20), (0.91, (-0.35, 0.9, 0.25), 0.16)]
ANT = {}
for sg, seed in ((-1, 101), (1, 202)):
    rng = random.Random(seed)
    base = HP + V((sg * 0.15, 0.405, 0.055))
    var = 1.0 if sg > 0 else 0.95
    beam = crs([base + V((sg * p[0] * var, p[1] * (2 - var), p[2])) for p in MB], 4)
    curves = [[beam, 0.058, 0.012, 0.66, 'beam']]
    for (tt, dv, ln) in TINES:
        idx = int(tt * (len(beam) - 1)); b = beam[idx]
        dvv = V((sg * dv[0] + rng.uniform(-0.08, 0.08), dv[1], dv[2] + rng.uniform(-0.08, 0.08))).normalized()
        ln *= 0.9 + 0.2 * rng.random()
        inward = V((-sg, 0, 0))
        cps = [b, b + dvv * ln * 0.35, b + dvv * ln * 0.7 + inward * 0.03 * ln, b + dvv * ln + inward * 0.10 * ln + V((0, 0.02, 0))]
        rb0 = 0.058 + (0.012 - 0.058) * tt
        curves.append([crs(cps, 3), rb0 * 0.72, 0.006, 0.45, 'tine'])
        if ln > 0.26:
            tp = curves[-1][0]; q = tp[6]
            td = (dvv + V((sg * 0.7, 0.3, 0.2))).normalized()
            curves.append([crs([q, q + td * 0.06, q + td * 0.12 + V((0, 0.03, 0))], 3), 0.012, 0.004, 0.3, 'twig'])
    ANT[sg] = (base, curves)
ymax = max(p.y for sg in ANT for c in ANT[sg][1] for p in c[0]) + 0.02
YCAP = 4.33
if ymax > YCAP:
    kf = (YCAP - 3.95) / (ymax - 3.95)
    for sg in ANT:
        for c in ANT[sg][1]:
            c[0] = [V((p.x, 3.95 + (p.y - 3.95) * kf, p.z)) if p.y > 3.95 else p for p in c[0]]
def adisp(beam):
    def f(a, s, t, r):
        g = abs(math.sin(a * 3 + s * 14 + 1.3 * nz(s * 3, a, 0)))
        v = 0.09 * (g - 0.5) + 0.05 * nz(s * 9, a * 1.3, 7)
        if beam and t < 0.07: v += 0.12 + 0.45 * max(0.0, nz(a * 2.5, s * 40, 3)) * smooth(0.07, 0.0, t)
        return v, g
    return f
for sg, name in ((-1, 'Antler_L'), (1, 'Antler_R')):
    base, curves = ANT[sg]
    G = node(name, base, parent='Stag_Head')
    ra = random.Random(sg + 900)
    for (pts, r0, r1, gt, kind) in curves:
        n = len(pts); k = max(1, min(n - 2, int(gt * (n - 1))))
        radf = lambda t, r0=r0, r1=r1: r0 + (r1 - r0) * t ** 0.9
        dfun = adisp(kind == 'beam')
        tube(G, 'PW_Antler_Bark', pts[:k + 1], [radf(i / (n - 1)) for i in range(k + 1)], sides=10 if kind == 'beam' else 8,
             disp=lambda a, s, t, r, kk=k / (n - 1), d=dfun: d(a, s, t * kk, r), cap1=False,
             colf=lambda t, a, g: mix(mix(BARK_D, RUSSET, 0.3 + 0.7 * g), SAGE, 0.35 * t))
        tube(G, 'PW_Antler_Gilt', pts[k:], [radf(i / (n - 1)) for i in range(k, n)], sides=10 if kind == 'beam' else 8,
             disp=lambda a, s, t, r, d=dfun: (d(a, s, 0.5, r)[0] * 0.35, d(a, s, 0.5, r)[1]), cap0=False,
             colf=lambda t, a, g: mix((0.55, 0.47, 0.38), (1.0, 0.95, 0.86), 0.4 + 0.6 * g))
        tip = pts[-1]; td = (pts[-1] - pts[-2]).normalized()
        if kind == 'twig':
            needles(G, tip, td + V((0, 0.4, 0)), 0.065, 12, ra, spread=1.2, colA=FOREST, colB=NEEDLE_T)
        elif kind == 'tine' and ra.random() < 0.7:
            ellipsoid(G, 'PW_Fissure_Glow', tip + td * 0.008, td.orthogonal(), td.cross(td.orthogonal()), td, 0.011, 0.011, 0.02, sides=6, rings=4)

# ---------------------------------------------------------------- 8. floating rune shards + cone pendulums (articulated)
for name, c, size, rot, seed, spots in (('Rune_Shard_L', (-1.34, 1.18, 0.40), (0.17, 0.13, 0.12), 0.35, 8.1, [(0.0, 0.0)]),
                                        ('Rune_Shard_R', (1.31, 0.88, 0.41), (0.15, 0.11, 0.11), -0.4, 9.3, [(0.0, 0.0)])):
    G = node(name, c)
    stone(G, c, size, rot=rot, seed=seed, broken='bottom', runes=spots, rng=random.Random(int(seed * 10)))
    for k in range(3):  # glowing seeds drifting under the shard
        a = k * 2.1 + seed
        ellipsoid(G, 'PW_Rune_Glow', V(c) + V((math.cos(a) * 0.09, -0.16 - 0.03 * k, math.sin(a) * 0.07)),
                  (1, 0, 0), (0, 0, 1), (0, 1, 0), 0.012, 0.012, 0.018, sides=6, rings=4)
for name, pv, ln in (('Cone_Swing_L', (-1.46, 3.06, 0.40), 0.34), ('Cone_Swing_R', (1.46, 2.62, 0.45), 0.30)):
    G = node(name, pv); pv = V(pv)
    cord = [pv + V((0.01 * math.sin(i), -ln * i / 8, 0)) for i in range(9)]
    tube(G, 'PW_Bark_Living', cord, 0.008, sides=5, colf=lambda t, a, g: mix(BARK_D, MOSS, t))
    bot = pv + V((0, -ln, 0))
    for k in range(3):
        a = k * 2.094
        cone(G, bot + V((math.cos(a) * 0.025, 0.01, math.sin(a) * 0.025)), (math.cos(a) * 0.35, -1, math.sin(a) * 0.35), L=0.10, R=0.034)
    needles(G, pv + V((0, -0.02, 0)), (0, 1, 0.2), 0.10, 18, random.Random(4), spread=1.3)

# ---------------------------------------------------------------- 9. contract enforcement on static geometry
def inside_hole(x, y, tol=0.002):
    r = HR - tol
    if abs(x) >= r or y >= HTOP - tol: return False
    if y <= SPRING: return True
    return x * x + (y - SPRING) ** 2 < r * r
pushed = 0
for mat, P in STATIC.parts.items():
    for i, p in enumerate(P[0]):
        x = clamp(p.x, -1.615, 1.615); y = clamp(p.y, -0.024, 4.595); z = clamp(p.z, -0.575, 0.735)
        if inside_hole(x, y):
            pushed += 1
            if y <= SPRING: x = math.copysign(HR + 0.002, x if x != 0 else 1)
            else:
                d = V((x, y - SPRING)); d = d.normalized() * (HR + 0.002); x, y = d.x, SPRING + d.y
        P[0][i] = V((x, y, z))

# ---------------------------------------------------------------- 10. normals, real AO, moss, final colours
EMISSIVE = {'PW_Rim_Glow', 'PW_Fissure_Glow', 'PW_Rune_Glow', 'PW_Stag_Eye'}
MOSS_AMT = {'PW_Bark_Living': 0.75, 'PW_Rune_Stone': 0.9, 'PW_Stag_Bark': 0.25, 'PW_Antler_Bark': 0.2}
ALL = [('STATIC', STATIC)] + [(n, NODES[n]['geo']) for n in NODES]
def calc_normals(P, F):
    Pn = np.array([tuple(p) for p in P], dtype=np.float64)
    tris = []
    for f in F:
        for k in range(1, len(f) - 1): tris.append((f[0], f[k], f[k + 1]))
    tris = np.array(tris, dtype=np.int64)
    fn = np.cross(Pn[tris[:, 1]] - Pn[tris[:, 0]], Pn[tris[:, 2]] - Pn[tris[:, 0]])
    vn = np.zeros_like(Pn)
    for k in range(3): np.add.at(vn, tris[:, k], fn)
    key = np.round(Pn / 2e-4).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.ravel()
    acc = np.zeros((inv.max() + 1, 3)); np.add.at(acc, inv, vn)
    vn = acc[inv]
    ln = np.linalg.norm(vn, axis=1, keepdims=True); ln[ln < 1e-12] = 1
    return Pn, vn / ln, len(tris)
bv, bp_ = [], []
NORMS = {}
tri_total = 0
for gname, g in ALL:
    for mat, P in g.parts.items():
        Pn, Nn, nt = calc_normals(P[0], P[1]); NORMS[(gname, mat)] = (Pn, Nn); tri_total += nt
        o = len(bv); bv.extend([tuple(p) for p in P[0]])
        for f in P[1]:
            for k in range(1, len(f) - 1): bp_.append((f[0] + o, f[k] + o, f[k + 1] + o))
o = len(bv); bv += [(-6, -0.001, -6), (6, -0.001, -6), (6, -0.001, 6), (-6, -0.001, 6)]; bp_ += [(o, o + 1, o + 2), (o, o + 2, o + 3)]
bvh = BVHTree.FromPolygons(bv, bp_, all_triangles=True)
DIRS = []
for k in range(12):
    r = math.sqrt((k + 0.5) / 12); th = k * 2.39996
    DIRS.append((r * math.cos(th), r * math.sin(th), math.sqrt(max(0.0, 1 - r * r))))
COLS = {}
for gname, g in ALL:
    for mat, P in g.parts.items():
        Pn, Nn = NORMS[(gname, mat)]
        out = np.ones((len(Pn), 3), dtype=np.float32)
        emis = mat in EMISSIVE
        for i in range(len(Pn)):
            c = P[3][i]
            if emis:
                out[i] = (1, 1, 1); continue
            p = V(Pn[i]); n = V(Nn[i])
            if mat in MOSS_AMT and n.y > 0.3:
                m = smooth(0.3, 0.85, n.y) * clamp(0.55 + 0.9 * nz(p.x * 2.7, p.y * 2.7, p.z * 2.7)) * MOSS_AMT[mat]
                c = mix(c, mix(MOSS, FOREST, 0.5 + 0.5 * nz(p.x * 6, p.y * 6, p.z * 6)), m)
            dap = 1.0 + 0.10 * nz(p.x * 1.3 + 7, p.y * 1.3, p.z * 1.3)
            t1 = n.orthogonal().normalized(); t2 = n.cross(t1); org = p + n * 0.006
            occ = 0.0
            for (a, b, cz) in DIRS:
                hit = bvh.ray_cast(org, t1 * a + t2 * b + n * cz, 0.42)
                if hit[0] is not None: occ += 1.0 - 0.55 * (hit[3] / 0.42)
            ao = 1.0 - occ / len(DIRS)
            floor = 0.55 + 0.45 * smooth(0.0, 0.5, p.y)
            k = (0.28 + 0.72 * ao) * (0.75 + 0.25 * floor) * dap
            if mat == 'PW_Pine_Needles': k = 0.45 + 0.55 * k
            l = lin(c); out[i] = (l[0] * k, l[1] * k, l[2] * k)
        COLS[(gname, mat)] = np.clip(out, 0, 1)
print('AO done %.1fs' % (time.time() - T0))

# ---------------------------------------------------------------- 11. textures + materials
def fft_noise(n, seed, fx=1.0, fy=1.0, power=1.8):
    rs = np.random.RandomState(seed); w = rs.standard_normal((n, n))
    F = np.fft.fft2(w); ky = np.fft.fftfreq(n)[:, None] * n; kx = np.fft.fftfreq(n)[None, :] * n
    k = np.sqrt((kx * fx) ** 2 + (ky * fy) ** 2); k[0, 0] = 1
    F = F / np.power(k, power); F[0, 0] = 0
    o = np.real(np.fft.ifft2(F)); o -= o.min(); o /= o.max(); return o
def ridged(x): return 1 - np.abs(2 * x - 1)
def nmap(h, st):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * st; dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * st
    n = np.stack([-dx, -dy, np.ones_like(h)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True); return n * 0.5 + 0.5
def make_img(name, rgb, noncolor=False):
    n = rgb.shape[0]; img = bpy.data.images.new(name, n, n, alpha=False)
    if noncolor: img.colorspace_settings.name = 'Non-Color'
    a = np.ones((n, n, 4), np.float32); a[:, :, :3] = np.clip(rgb, 0, 1); img.pixels.foreach_set(a.ravel())
    img.file_format = 'PNG'
    try: img.pack()
    except Exception as e: print('pack failed', name, e)
    return img
N_ = 512
hb = 0.62 * ridged(fft_noise(N_, 1, 1, 7, 1.5)) + 0.38 * fft_noise(N_, 2, 1, 2, 2.0); hb = hb ** 1.4
lic = smooth_arr = np.clip((fft_noise(N_, 3, 1, 1, 2.2) - 0.62) * 6, 0, 1)
bark_rgb = (0.30 + 0.62 * hb)[..., None] * np.array([1.0, 0.86, 0.74])[None, None, :]
bark_rgb = bark_rgb * (1 - lic[..., None] * 0.5) + lic[..., None] * 0.5 * np.array([0.82, 0.92, 0.74])
IMG_BARK = make_img('PW_Bark_Albedo', bark_rgb)
IMG_BARKN = make_img('PW_Bark_Normal', nmap(hb, 5.0), True)
hs = 0.6 * fft_noise(N_, 4, 1, 1, 2.0) + 0.4 * fft_noise(N_, 5, 1, 1, 1.4)
crack = np.clip(1 - ridged(fft_noise(N_, 6, 1, 1, 2.0)) * 9, 0, 1)
hs2 = hs - 0.25 * (1 - crack) * 0
spk = np.clip((fft_noise(N_, 7, 1, 1, 0.9) - 0.7) * 8, 0, 1)
stone_rgb = (0.62 + 0.35 * hs)[..., None] * np.array([0.95, 0.98, 0.92])[None, None, :]
stone_rgb *= (0.55 + 0.45 * crack)[..., None]
stone_rgb = stone_rgb * (1 - spk[..., None] * 0.6) + spk[..., None] * 0.6 * np.array([0.92, 0.80, 0.55])
IMG_STONE = make_img('PW_Stone_Albedo', stone_rgb)
IMG_STONEN = make_img('PW_Stone_Normal', nmap(hs * 0.7 + 0.3 * crack, 4.0), True)
W_ = 256
xx = np.linspace(0, 2 * np.pi * 6, W_)[None, :]
wg = 0.5 + 0.5 * np.sin(xx * 3 + fft_noise(W_, 8, 4, 1, 1.6) * 9)
wood_rgb = (0.55 + 0.45 * wg)[..., None] * np.array([0.30, 0.22, 0.16])[None, None, :]
IMG_WOOD = make_img('PW_Plate_Wood_Albedo', wood_rgb)

MATS = {}
def mat(name, base=(1, 1, 1), rough=0.8, metal=0.0, alb=None, nrm=None, nstr=1.0, emis=None, estr=0.0, double=False):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*lin(base), 1)
    b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if alb:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = alb; nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
    if nrm:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = nrm
        nm = nt.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = nstr
        nt.links.new(t.outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
    if emis:
        b.inputs['Emission Color'].default_value = (*lin(emis), 1); b.inputs['Emission Strength'].default_value = estr
    m.use_backface_culling = not double
    MATS[name] = m
mat('PW_Bark_Living', rough=0.86, alb=IMG_BARK, nrm=IMG_BARKN, nstr=1.0)
mat('PW_Stag_Bark', rough=0.72, alb=IMG_BARK, nrm=IMG_BARKN, nstr=0.6)
mat('PW_Antler_Bark', rough=0.7, alb=IMG_BARK, nrm=IMG_BARKN, nstr=0.8)
mat('PW_Antler_Gilt', base=(0.86, 0.66, 0.33), rough=0.34, metal=0.9)
mat('PW_Rune_Stone', rough=0.9, alb=IMG_STONE, nrm=IMG_STONEN, nstr=1.0)
mat('PW_Pine_Needles', base=(0.92, 1.0, 0.88), rough=0.75, double=True)
mat('PW_Pine_Cone', base=(0.95, 0.85, 0.75), rough=0.7)
mat('PW_Plate_DarkWood', rough=0.55, alb=IMG_WOOD)
mat('PW_Patina_Bronze', base=(0.42, 0.50, 0.36), rough=0.42, metal=0.75)
mat('PW_Rim_Glow', base=(0.25, 0.52, 0.30), rough=0.4, emis=(0.48, 1.0, 0.62), estr=3.5)
mat('PW_Fissure_Glow', base=(0.20, 0.45, 0.24), rough=0.5, emis=(0.36, 1.0, 0.45), estr=4.5)
mat('PW_Rune_Glow', base=(0.30, 0.55, 0.40), rough=0.4, emis=(0.55, 1.0, 0.78), estr=4.0)
mat('PW_Stag_Eye', base=(0.55, 0.75, 0.35), rough=0.15, emis=(0.85, 1.0, 0.52), estr=6.0)

# ---------------------------------------------------------------- 12. objects
for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
scn = bpy.context.scene
def to_bl(v): return (v[0], -v[2], v[1])
ROOT = bpy.data.objects.new('Pinewood_Ruins', None); scn.collection.objects.link(ROOT)
def make_obj(name, gname, g, pivot, parent, parent_pivot):
    allv, allf, alluv, allc, alln, midx, mats = [], [], [], [], [], [], []
    for mi, (m, P) in enumerate(sorted(g.parts.items())):
        o = len(allv); Pn, Nn = NORMS[(gname, m)]
        allv.extend([to_bl(p - pivot) for p in P[0]]); alluv.extend(P[2]); allc.append(COLS[(gname, m)])
        alln.extend([to_bl(n) for n in Nn])
        allf.extend([tuple(i + o for i in f) for f in P[1]]); midx.extend([mi] * len(P[1])); mats.append(m)
    me = bpy.data.meshes.new(name + '_Mesh'); me.from_pydata(allv, [], allf)
    for m in mats: me.materials.append(MATS[m])
    me.polygons.foreach_set('material_index', midx); me.polygons.foreach_set('use_smooth', [True] * len(allf))
    li = np.zeros(len(me.loops), dtype=np.int32); me.loops.foreach_get('vertex_index', li)
    uvl = me.uv_layers.new(name='UVMap'); uvl.data.foreach_set('uv', np.array(alluv, np.float32)[li].ravel())
    ca = me.color_attributes.new('Color', 'FLOAT_COLOR', 'CORNER')
    cc = np.ones((len(li), 4), np.float32); cc[:, :3] = np.concatenate(allc)[li]; ca.data.foreach_set('color', cc.ravel())
    me.color_attributes.active_color = ca
    try: me.color_attributes.render_color_index = 0
    except Exception: pass
    me.update()
    me.normals_split_custom_set_from_vertices(alln)
    ob = bpy.data.objects.new(name, me); scn.collection.objects.link(ob)
    ob.parent = parent; ob.location = to_bl(pivot - parent_pivot)
    return ob
OBJ = {}
for m in sorted(STATIC.parts):
    sub = Geo(); sub.parts = {m: STATIC.parts[m]}
    OBJ[m] = make_obj('Static_' + m[3:], 'STATIC', sub, V((0, 0, 0)), ROOT, V((0, 0, 0)))
for n in ['Stag_Head', 'Antler_L', 'Antler_R', 'Rune_Shard_L', 'Rune_Shard_R', 'Cone_Swing_L', 'Cone_Swing_R']:
    d = NODES[n]; par = d['parent']
    pobj = OBJ[par] if par else ROOT; ppiv = NODES[par]['pivot'] if par else V((0, 0, 0))
    OBJ[n] = make_obj(n, n, d['geo'], d['pivot'], pobj, ppiv)

# bounds report (rest pose)
def bounds(gs):
    a = np.concatenate([NORMS[k][0] for k in NORMS if k[0] in gs]); return a.min(0), a.max(0)
bmin, bmax = bounds(set(g for g, _ in ALL))
print('BOUNDS min', bmin.round(3), 'max', bmax.round(3), 'pushed', pushed, 'tris', tri_total)

# ---------------------------------------------------------------- 13. export + motion json
kw = dict(filepath=GLB, export_format='GLB', export_yup=True, use_selection=False, export_apply=False,
          export_animations=False, export_cameras=False, export_lights=False, export_materials='EXPORT',
          export_normals=True, export_texcoords=True, export_image_format='AUTO')
try:
    bpy.ops.export_scene.gltf(**kw, export_vertex_color='ACTIVE')
except TypeError:
    bpy.ops.export_scene.gltf(**kw, export_colors=True)

MOTION = [
    {"node": "Stag_Head", "kind": "swing", "axis": [0, 1, 0], "speed": 0.42, "amount": 0.13, "phase": 0.0, "boost": 0.8},
    {"node": "Stag_Head", "kind": "swing", "axis": [1, 0, 0], "speed": 0.27, "amount": 0.035, "phase": 1.3},
    {"node": "Stag_Head", "kind": "open", "axis": [1, 0, 0], "speed": 1.2, "amount": -0.14, "phase": 0.0},
    {"node": "Antler_L", "kind": "swing", "axis": [0, 0, 1], "speed": 0.55, "amount": 0.03, "phase": 0.0, "boost": 1.0},
    {"node": "Antler_L", "kind": "open", "axis": [0, 0, 1], "speed": 1.0, "amount": -0.12, "phase": 0.0},
    {"node": "Antler_R", "kind": "swing", "axis": [0, 0, 1], "speed": 0.55, "amount": 0.03, "phase": 2.1, "boost": 1.0},
    {"node": "Antler_R", "kind": "open", "axis": [0, 0, 1], "speed": 1.0, "amount": 0.12, "phase": 0.0},
    {"node": "Rune_Shard_L", "kind": "turn", "axis": [0, 1, 0], "speed": 0.35, "amount": 1, "phase": 0.0, "boost": 2.0},
    {"node": "Rune_Shard_L", "kind": "bob", "axis": [0, 1, 0], "speed": 1.1, "amount": 0.035, "phase": 0.0},
    {"node": "Rune_Shard_L", "kind": "slide", "axis": [0, 1, 0], "speed": 1.0, "amount": 0.14, "phase": 0.0},
    {"node": "Rune_Shard_R", "kind": "turn", "axis": [0, -1, 0], "speed": 0.30, "amount": 1, "phase": 0.0, "boost": 2.0},
    {"node": "Rune_Shard_R", "kind": "bob", "axis": [0, 1, 0], "speed": 0.95, "amount": 0.03, "phase": 1.7},
    {"node": "Rune_Shard_R", "kind": "slide", "axis": [0, 1, 0], "speed": 1.0, "amount": 0.12, "phase": 0.0},
    {"node": "Cone_Swing_L", "kind": "swing", "axis": [0, 0, 1], "speed": 1.3, "amount": 0.14, "phase": 0.0, "boost": 0.8},
    {"node": "Cone_Swing_L", "kind": "swing", "axis": [1, 0, 0], "speed": 0.9, "amount": 0.08, "phase": 1.0},
    {"node": "Cone_Swing_R", "kind": "swing", "axis": [0, 0, 1], "speed": 1.15, "amount": 0.13, "phase": 2.0, "boost": 0.8},
    {"node": "Cone_Swing_R", "kind": "swing", "axis": [1, 0, 0], "speed": 0.8, "amount": 0.07, "phase": 0.4},
    {"node": "PW_Stag_Eye", "kind": "glow", "axis": [0, 0, 0], "speed": 1.1, "amount": 0.35, "phase": 0.0, "boost": 1.0},
    {"node": "PW_Rim_Glow", "kind": "glow", "axis": [0, 0, 0], "speed": 0.9, "amount": 0.25, "phase": 0.5, "boost": 1.5},
    {"node": "PW_Rune_Glow", "kind": "glow", "axis": [0, 0, 0], "speed": 1.6, "amount": 0.5, "phase": 1.0, "boost": 1.2},
    {"node": "PW_Fissure_Glow", "kind": "glow", "axis": [0, 0, 0], "speed": 0.7, "amount": 0.3, "phase": 2.0, "boost": 1.0},
]
with open(JSN, 'w') as f: json.dump(MOTION, f, indent=1)

# ---------------------------------------------------------------- 14. inspect GLB
with open(GLB, 'rb') as f: data = f.read()
jl = struct.unpack('<I', data[12:16])[0]; gj = json.loads(data[20:20 + jl])
print('GLB bytes', len(data), 'nodes', [n.get('name') for n in gj['nodes']])
print('materials', [m['name'] for m in gj['materials']], 'images', len(gj.get('images', [])))
prims = sum(len(m['primitives']) for m in gj['meshes'])
col0 = all('COLOR_0' in p['attributes'] for m in gj['meshes'] for p in m['primitives'])
print('primitives(draws)', prims, 'COLOR_0 on all', col0, 'time %.1fs' % (time.time() - T0))
