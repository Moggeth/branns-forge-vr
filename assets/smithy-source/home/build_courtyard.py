# Brann's Forge courtyard ground. Deterministic. Blender 4.5 -b --factory-startup -P src/build_courtyard.py
# Godot coords (x, y, z) -> Blender (x, -z, y). All layout math is in Godot x/z metres.
import bpy, math, os, random, json
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "output")
TEX = os.path.join(ROOT, "build", "tex")
os.makedirs(OUT, exist_ok=True); os.makedirs(TEX, exist_ok=True)
R = random.Random(1212)
NP = np.random.default_rng(1212)

PLAZA_C = np.array([0.0, 4.0]); PLAZA_R = 3.5
Y_BED = 0.016

def gate(i):
    a = math.radians((i - 3) * 17.5)
    return np.array([15 * math.sin(a), 15 * math.cos(a) - 1.5])

# ---------------------------------------------------------------- zones
def seg_dist(P, A, B):
    # P (N,2); A,B (M,2) -> min distance (N,), and index of nearest segment
    AB = B - A
    L2 = np.maximum((AB ** 2).sum(1), 1e-9)
    AP = P[:, None, :] - A[None]
    t = np.clip((AP * AB[None]).sum(2) / L2[None], 0, 1)
    D = np.sqrt(((AP - t[..., None] * AB[None]) ** 2).sum(2))
    return D.min(1)

class Zone:
    def __init__(s, name, prio, kind, **kw):
        s.name, s.prio, s.kind = name, prio, kind; s.__dict__.update(kw)
    def f(s, P):
        if s.kind == "circle":
            return np.sqrt(((P - s.c) ** 2).sum(1)) - s.r
        if s.kind == "path":
            return seg_dist(P, s.pts[:-1], s.pts[1:]) - s.hw
        if s.kind == "funnel":
            x, z = P[:, 0], P[:, 1]
            t = np.clip((z - 0.1) / 2.5, 0, 1)
            hw = 2.0 + 6.5 * (1 - t) ** 2
            return np.maximum.reduce([np.abs(x) - hw, -1.0 - z, z - 2.6])
        if s.kind == "lead":
            return seg_dist(P, s.pts[:-1], s.pts[1:]) - 0.075

def bezier(p0, c, p1, n=48):
    t = np.linspace(0, 1, n)[:, None]
    return (1 - t) ** 2 * p0 + 2 * (1 - t) * t * c + t ** 2 * p1

zones = []
plaza = Zone("plaza", 0, "circle", c=PLAZA_C, r=PLAZA_R); zones.append(plaza)
pads, paths, leads = [], [], []
for i in range(7):
    g = gate(i)
    d = (g - PLAZA_C) / np.linalg.norm(g - PLAZA_C)
    pc = g - d * 0.15
    pads.append(Zone(f"pad_gate{i}", 1, "circle", c=pc, r=1.55, gate=i))
    a = math.radians((i - 3) * 17.5)
    mid = (PLAZA_C + pc) / 2; perp = np.array([d[1], -d[0]])
    ctrl = mid + perp * (0.9 * math.sin(a))
    pts = bezier(PLAZA_C, ctrl, pc)
    paths.append(Zone(f"path_gate{i}", 3, "path", pts=pts, hw=0.85))
    # bronze lead: centreline portion between plaza rim and pad rim
    dpl = np.sqrt(((pts - PLAZA_C) ** 2).sum(1)); dpd = np.sqrt(((pts - pc) ** 2).sum(1))
    sel = pts[(dpl > PLAZA_R + 0.02) & (dpd > 1.57)]
    leads.append(Zone(f"lead{i}", 2, "lead", pts=sel))
for sx in (-1, 1):
    pads.append(Zone("pad_" + ("fair" if sx > 0 else "museum"), 1, "circle", c=np.array([10.8 * sx, 1.0]), r=1.55))
    paths.append(Zone("cross_" + ("east" if sx > 0 else "west"), 3, "path",
                      pts=np.array([[3.0 * sx, 1.0], [10.8 * sx, 1.0]]), hw=0.8))
paths.append(Zone("armory", 3, "path", pts=np.array([[0.0, 4.0], [15.4, 4.0]]), hw=1.4))
funnel = Zone("funnel", 4, "funnel")
zones += pads + leads + paths + [funnel]

def F_all(P, exclude=None):
    return np.min([z.f(P) for z in zones if z is not exclude], axis=0)

def inside_yard(P):
    return (P[:, 1] >= 0.10) & (P[:, 0] <= 15.4) & (P[:, 0] >= -14.0) & (P[:, 1] <= 14.95)

# ---------------------------------------------------------------- mesh buckets
B = {}
def bucket(m):
    return B.setdefault(m, {"v": [], "f": [], "uv": []})

def to_b(x, y, z):
    return (x, -z, y)

def prism(mat, poly, ytop, ybot=Y_BED, inset=0.016, dome=0.0, uvoff=None, uvs=1.0):
    """poly: list of (x,z) convex. Beveled slab: bottom ring at ybot, top ring inset at ytop."""
    bk = bucket(mat); V = bk["v"]; base = len(V)
    poly = np.asarray(poly, float); c = poly.mean(0); n = len(poly)
    # orient CCW in blender XY ( bx=x, by=-z )
    bx, by = poly[:, 0], -poly[:, 1]
    area = 0.5 * np.sum(bx * np.roll(by, -1) - np.roll(bx, -1) * by)
    if area < 0: poly = poly[::-1]
    top = []
    for p in poly:
        v = p - c; L = np.linalg.norm(v) + 1e-9
        top.append(c + v * max(0.2, (L - inset) / L))
    if uvoff is None: uvoff = (R.random() * 7, R.random() * 7)
    def uv(p, y=0.0):
        return ((p[0] + uvoff[0]) * uvs, (p[1] + uvoff[1] + y * 3) * uvs)
    for p in poly: V.append(to_b(p[0], ybot, p[1])); bk["uv"].append(uv(p, -0.02))
    for p in top: V.append(to_b(p[0], ytop, p[1])); bk["uv"].append(uv(p))
    F = bk["f"]
    for k in range(n):
        k2 = (k + 1) % n
        F.append((base + k, base + k2, base + n + k2, base + n + k))
    if dome > 0:
        ci = len(V); V.append(to_b(c[0], ytop + dome, c[1])); bk["uv"].append(uv(c))
        for k in range(n):
            F.append((base + n + k, base + n + (k + 1) % n, ci))
    else:
        F.append(tuple(base + n + k for k in range(n)))

def shrink(q, g):
    c = q.mean(0); out = []
    for p in q:
        v = p - c; L = np.linalg.norm(v) + 1e-9
        out.append(c + v * max(0.3, (L - g) / L))
    return np.array(out)

# ---------------------------------------------------------------- cobble candidates
cands = []  # (zone, quad(4,2), mat)
def stone_mat(edge=False):
    if edge: return "slate"
    return "slate" if R.random() < 0.18 else "granite"

def frame(pts):
    seg = np.diff(pts, axis=0); L = np.sqrt((seg ** 2).sum(1))
    s = np.concatenate([[0], np.cumsum(L)])
    def at(sv):
        i = np.clip(np.searchsorted(s, sv) - 1, 0, len(L) - 1)
        t = (sv - s[i]) / L[i]
        p = pts[i] + seg[i] * t[..., None]
        tg = seg[i] / L[i][..., None]
        return p, np.stack([tg[..., 1], -tg[..., 0]], -1)
    return s[-1], at

def arc_paving(zone, pts, hw, step=0.25, segw=2.1, sstart=0.0):
    total, at = frame(pts)
    nseg = max(1, int(round(2 * hw / segw))); W = 2 * hw / nseg; Rr = 0.8 * W
    def c(t):
        k = np.clip(np.floor((t + hw) / W), 0, nseg - 1); tc = -hw + (k + 0.5) * W
        return Rr - np.sqrt(np.maximum(Rr ** 2 - (t - tc) ** 2, 0))
    nrow = int((total - sstart) / step) + 2
    for r in range(-2, nrow):
        s0 = sstart + r * step; s1 = s0 + step
        per = max(2, int(round(W / 0.25)))
        for k in range(nseg):
            off = 0.5 if r % 2 else 0.0
            ts = [-hw + k * W + (j + off) * W / per for j in range(-1, per + 1)]
            ts = np.clip(ts, -hw + k * W, -hw + (k + 1) * W); ts = sorted(set(np.round(ts, 5)))
            for j in range(len(ts) - 1):
                ta, tb = ts[j], ts[j + 1]
                if tb - ta < 0.08: continue
                st = np.array([[s0 + c(ta), ta], [s0 + c(tb), tb], [s1 + c(tb), tb], [s1 + c(ta), ta]])
                p, nrm = at(st[:, 0])
                q = p + nrm * st[:, 1:2]
                edge = abs(ta + hw) < 1e-3 or abs(tb - hw) < 1e-3
                cands.append((zone, q, stone_mat(edge and nseg == 1)))

def ring_paving(zone, c, r0, r1, step=0.24, slate_rings=()):
    r = r0; ri = 0
    while r + 0.12 < r1:
        ra, rb = r, min(r + step, r1); rm = (ra + rb) / 2
        n = max(8, int(round(2 * math.pi * rm / (0.25 if step > 0.2 else 0.17))))
        off = (0.5 if ri % 2 else 0.0) + R.random() * 0.2
        for k in range(n):
            a0 = 2 * math.pi * (k + off) / n; a1 = 2 * math.pi * (k + 1 + off) / n
            q = np.array([[c[0] + ra * math.sin(a0), c[1] + ra * math.cos(a0)],
                          [c[0] + ra * math.sin(a1), c[1] + ra * math.cos(a1)],
                          [c[0] + rb * math.sin(a1), c[1] + rb * math.cos(a1)],
                          [c[0] + rb * math.sin(a0), c[1] + rb * math.cos(a0)]])
            cands.append((zone, q, "slate" if ri in slate_rings else stone_mat()))
        r = rb; ri += 1

for z in paths:
    arc_paving(z, z.pts, z.hw)
arc_paving(funnel, np.array([[0.0, -1.0], [0.0, 2.7]]), 8.5, segw=2.2)
for p in pads:
    ring_paving(p, p.c, 0.60, 1.35, slate_rings=(0,))

# plaza: compass rays
def ang_of(p):
    v = p - PLAZA_C; return math.atan2(v[0], v[1])
long_angles = sorted([ang_of(gate(i)) for i in range(7)] + [math.pi / 2, -math.pi / 2, math.pi])
rays = []  # (angle, tip_r, halfw)
RAY0 = 1.66
for k, a in enumerate(long_angles):
    rays.append((a, 3.12, 0.19))
    nxt = long_angles[(k + 1) % len(long_angles)] + (2 * math.pi if k == len(long_angles) - 1 else 0)
    gap = nxt - a
    nshort = int(math.degrees(gap) // 21)
    if math.degrees(gap) < 20: nshort = 0
    for j in range(1, nshort + 1):
        aj = a + gap * j / (nshort + 1)
        rays.append((aj, 2.45 if nshort == 1 or j % 2 == 0 else 2.2, 0.1))

def ray_poly(a, tip, hw, grow=0.0):
    u = np.array([math.sin(a), math.cos(a)]); n = np.array([u[1], -u[0]])
    b = PLAZA_C + u * (RAY0 - grow); t = PLAZA_C + u * (tip + grow * 2)
    return b + n * (hw + grow), t, b - n * (hw + grow), b

def in_rays(P, grow=0.018):
    inside = np.zeros(len(P), bool)
    for a, tip, hw in rays:
        A, T, C, _ = ray_poly(a, tip, hw, grow)
        def side(p, q):
            return (q[0] - p[0]) * (P[:, 1] - p[1]) - (q[1] - p[1]) * (P[:, 0] - p[0])
        s1, s2, s3 = side(A, T), side(T, C), side(C, A)
        inside |= ((s1 >= 0) & (s2 >= 0) & (s3 >= 0)) | ((s1 <= 0) & (s2 <= 0) & (s3 <= 0))
    return inside

ring_paving(plaza, PLAZA_C, 1.70, 3.26, step=0.16)

# ---------------------------------------------------------------- filter candidates
allq = np.array([q for _, q, _ in cands]); K = len(cands)
P = allq.reshape(-1, 2)
fz = np.stack([z.f(P) for z in zones])  # (Z, K*4)
zi = {id(z): i for i, z in enumerate(zones)}
prio = np.array([z.prio for z in zones])
U = fz.min(0)
yard = inside_yard(P).reshape(K, 4).all(1)
inray = in_rays(P).reshape(K, 4).any(1)
kept = 0
OUTER_CURB = 0.20
for k, (z, q, m) in enumerate(cands):
    if not yard[k]: continue
    idx = slice(4 * k, 4 * k + 4); me = zi[id(z)]
    if z.kind == "circle":
        if np.any(fz[me, idx] > -0.20): continue  # inside own ring curb
        if z is plaza and inray[k]: continue
    else:
        if np.any(U[idx] > -OUTER_CURB): continue
        bad = False
        for j in range(len(zones)):
            if j == me: continue
            if prio[j] < z.prio and np.any(fz[j, idx] < 0.03): bad = True; break
            if prio[j] == z.prio and np.any(fz[j, idx] < fz[me, idx] - 0.02): bad = True; break
        if bad: continue
    qq = shrink(q, R.uniform(0.008, 0.016))
    ytop = R.uniform(0.031, 0.037)
    prism(m, qq, ytop, inset=R.uniform(0.012, 0.022), dome=R.uniform(0.002, 0.005))
    kept += 1
print("cobbles kept", kept, "of", K)

# ---------------------------------------------------------------- curbs
def place_curbs(bpts, bnrm, owner, full=False, w=0.18, seglen=0.42, mat="curb"):
    """bpts boundary points (closed or open polyline) with outward normals."""
    seg = np.sqrt((np.diff(bpts, axis=0) ** 2).sum(1)); s = np.concatenate([[0], np.cumsum(seg)])
    n = max(1, int(round(s[-1] / seglen)))
    for k in range(n):
        sa, sb = s[-1] * k / n, s[-1] * (k + 1) / n
        pa = np.array([np.interp(sa, s, bpts[:, 0]), np.interp(sa, s, bpts[:, 1])])
        pb = np.array([np.interp(sb, s, bpts[:, 0]), np.interp(sb, s, bpts[:, 1])])
        na = np.array([np.interp(sa, s, bnrm[:, 0]), np.interp(sa, s, bnrm[:, 1])]); na /= np.linalg.norm(na)
        nb = np.array([np.interp(sb, s, bnrm[:, 0]), np.interp(sb, s, bnrm[:, 1])]); nb /= np.linalg.norm(nb)
        q = np.array([pa, pb, pb - nb * w, pa - na * w])
        chk = np.array([pa, pb, (pa + pb) / 2])
        if not inside_yard(q).all() and not full: continue
        if not full:
            out = chk + np.array([na, nb, (na + nb) / 2]) * 0.04
            if (F_all(out, exclude=owner) < 0.0).any() and owner is not funnel: continue
            if owner is funnel and (F_all(out, exclude=owner) < 0.0).any(): continue
            inner = q.mean(0, keepdims=True)
            hi = [z for z in zones if z.prio < owner.prio]
            if hi and np.min([z.f(q) for z in hi]) < 0.02: continue
        else:
            if not inside_yard(q).all(): continue
        # taper shrink along tangent for a joint
        t = (pb - pa) / (np.linalg.norm(pb - pa) + 1e-9); g = 0.006
        q = np.array([pa + t * g, pb - t * g, pb - nb * w - t * g, pa - na * w + t * g])
        prism(mat, q, R.uniform(0.039, 0.042), inset=0.022, dome=0.0015)

def circle_b(c, r, n=None):
    n = n or max(24, int(2 * math.pi * r / 0.1))
    a = np.linspace(0, 2 * math.pi, n + 1)
    pts = np.stack([c[0] + r * np.sin(a), c[1] + r * np.cos(a)], 1)
    return pts, np.stack([np.sin(a), np.cos(a)], 1)

place_curbs(*circle_b(PLAZA_C, PLAZA_R), plaza, full=True, w=0.24, seglen=0.5)
for p in pads:
    place_curbs(*circle_b(p.c, p.r), p, full=True, w=0.18, seglen=0.4)
for z in paths:
    total, at = frame(z.pts)
    sv = np.linspace(0, total, max(8, int(total / 0.1)))
    pc, nrm = at(sv)
    for sgn in (1, -1):
        place_curbs(pc + nrm * z.hw * sgn, nrm * sgn, z)
zz = np.linspace(0.1, 2.6, 60)
for sgn in (1, -1):
    t = np.clip((zz - 0.1) / 2.5, 0, 1); hw = 2.0 + 6.5 * (1 - t) ** 2
    dhw = -13.0 * (1 - t) / 2.5
    pts = np.stack([sgn * hw, zz], 1)
    nrm = np.stack([sgn * np.ones_like(zz), -dhw], 1); nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
    place_curbs(pts, nrm, funnel)

# ---------------------------------------------------------------- bronze leads + studs
for i, ld in enumerate(leads):
    pts = ld.pts
    if len(pts) < 2: continue
    total, at = frame(pts)
    n = max(2, int(total / 0.35))
    sv = np.linspace(0, total, n + 1)
    pc, nrm = at(sv)
    for k in range(n):
        q = np.array([pc[k] - nrm[k] * 0.045, pc[k + 1] - nrm[k + 1] * 0.045,
                      pc[k + 1] + nrm[k + 1] * 0.045, pc[k] - nrm[k] * -0.045])
        prism("bronze", q, 0.038, inset=0.012, uvoff=(0, 0))
    # diamond studs (bronze frame + garnet / teal enamel)
    for frac in (0.33, 0.66):
        p, nn = at(np.array([total * frac])); p, nn = p[0], nn[0]; tg = np.array([-nn[1], nn[0]])
        dia = [p + tg * 0.2, p + nn * 0.12, p - tg * 0.2, p - nn * 0.12]
        prism("bronze", dia, 0.040, inset=0.03)
        inner = [p + tg * 0.12, p + nn * 0.065, p - tg * 0.12, p - nn * 0.065]
        prism("garnet" if i % 2 else "teal", inner, 0.042, ybot=0.040, inset=0.008)
# extend lead keep-out to studs so cobbles do not overlap: handled because studs lie on lead zone (hw .075) - widen:
# (studs are 0.12 wide; lead zone keeps cobbles 0.105 away -> slight overlap covered by stud bevel)

# ---------------------------------------------------------------- plaza compass rays
for a, tip, hw in rays:
    A, T, C, Bc = ray_poly(a, tip, hw)
    lightL = R.random() < 2  # left half ivory, right half slate (compass shading)
    prism("ivory", [A, T, Bc], 0.037, inset=0.012)
    prism("slate", [Bc, T, C], 0.0365, inset=0.012)

# ---------------------------------------------------------------- sun disc (centre x0 z4)
def ring_poly(c, r0, r1, a0, a1):
    return [c + r0 * np.array([math.sin(a0), math.cos(a0)]), c + r0 * np.array([math.sin(a1), math.cos(a1)]),
            c + r1 * np.array([math.sin(a1), math.cos(a1)]), c + r1 * np.array([math.sin(a0), math.cos(a0)])]
C0 = PLAZA_C
NS = 64
# enamel field (teal) r .56-1.42 recessed
for k in range(NS):
    a0, a1 = 2 * math.pi * k / NS, 2 * math.pi * (k + 1) / NS
    prism("teal", ring_poly(C0, 0.54, 1.42, a0, a1), 0.029, inset=0.0, uvoff=(0, 0))
# outer beaten bronze rim r 1.40-1.64 with bevel
for k in range(48):
    a0, a1 = 2 * math.pi * k / 48, 2 * math.pi * (k + 1) / 48
    prism("bronze", ring_poly(C0, 1.40, 1.64, a0, a1), 0.041, inset=0.0, uvoff=(0, 0))
# beads on rim
for k in range(32):
    a = 2 * math.pi * (k + 0.5) / 32; p = C0 + 1.52 * np.array([math.sin(a), math.cos(a)])
    oct_ = [p + 0.045 * np.array([math.sin(b), math.cos(b)]) for b in np.linspace(0, 2 * math.pi, 9)[:-1]]
    prism("ivory" if k % 4 == 0 else "bronze", oct_, 0.0425, ybot=0.041, inset=0.012, dome=0.0005)
# 24 sun rays: alternate straight wedge and flame (wavy) in bronze
for k in range(24):
    a = 2 * math.pi * k / 24; u = np.array([math.sin(a), math.cos(a)]); n = np.array([u[1], -u[0]])
    if k % 2 == 0:
        L0, L1, w = 0.56, 1.38, 0.085
        prism("bronze", [C0 + u * L0 + n * w, C0 + u * L1, C0 + u * L0 - n * w], 0.039, ybot=0.029, inset=0.014)
    else:
        L0, L1 = 0.56, 1.12
        m = 6
        for j in range(m):
            t0, t1 = j / m, (j + 1) / m
            def pt(t, side):
                r = L0 + (L1 - L0) * t
                wav = 0.03 * math.sin(t * math.pi * 3)
                w = 0.055 * (1 - t) + 0.008
                return C0 + u * r + n * (wav + side * w)
            prism("bronze", [pt(t0, 1), pt(t1, 1), pt(t1, -1), pt(t0, -1)], 0.0375, ybot=0.029, inset=0.006)
        # garnet enamel drop beyond each flame ray
        p = C0 + u * 1.26
        prism("garnet", [p + u * 0.07, p + n * 0.045, p - u * 0.07, p - n * 0.045], 0.0335, ybot=0.029, inset=0.008)
# inner bronze boss r .56 with relief rings
for k in range(32):
    a0, a1 = 2 * math.pi * k / 32, 2 * math.pi * (k + 1) / 32
    prism("bronze", ring_poly(C0, 0.44, 0.58, a0, a1), 0.041, ybot=0.016, inset=0.0, uvoff=(0, 0))
    prism("garnet", ring_poly(C0, 0.36, 0.44, a0, a1), 0.036, ybot=0.016, inset=0.0, uvoff=(0, 0))
    prism("bronze", ring_poly(C0, 0.0, 0.36, a0, a1)[1:], 0.038, ybot=0.016, inset=0.0, uvoff=(0, 0))
# ivory 8-point sunburst star on boss
for k in range(16):
    a = 2 * math.pi * k / 16; u = np.array([math.sin(a), math.cos(a)]); n = np.array([u[1], -u[0]])
    L = 0.33 if k % 2 == 0 else 0.22; w = math.tan(math.pi / 16) * 0.10
    prism("ivory" if k % 2 == 0 else "teal", [C0 + u * 0.10 + n * w, C0 + u * L, C0 + u * 0.10 - n * w], 0.0425, ybot=0.038, inset=0.01)
oct_ = [C0 + 0.105 * np.array([math.sin(b), math.cos(b)]) for b in np.linspace(0, 2 * math.pi, 17)[:-1]]
prism("bronze", oct_, 0.042, ybot=0.038, inset=0.03, dome=0.0005)

# ---------------------------------------------------------------- pad rosettes
for p in pads:
    c = p.c
    for k in range(24):
        a0, a1 = 2 * math.pi * k / 24, 2 * math.pi * (k + 1) / 24
        prism("bronze", ring_poly(c, 0.44, 0.56, a0, a1), 0.040, inset=0.0, uvoff=(0, 0))
        prism("teal", ring_poly(c, 0.0, 0.44, a0, a1)[1:], 0.030, inset=0.0, uvoff=(0, 0))
    for k in range(8):
        a = 2 * math.pi * k / 8 + math.pi / 8; u = np.array([math.sin(a), math.cos(a)]); n = np.array([u[1], -u[0]])
        L = 0.42 if k % 2 == 0 else 0.30; w = 0.07
        prism("ivory", [c + n * w * 0.2, c + u * L, c + u * 0.08 + n * w], 0.037, ybot=0.030, inset=0.008)
        prism("bronze", [c + u * 0.08 - n * w, c + u * L, c - n * w * 0.2], 0.0365, ybot=0.030, inset=0.008)
    oct_ = [c + 0.07 * np.array([math.sin(b), math.cos(b)]) for b in np.linspace(0, 2 * math.pi, 9)[:-1]]
    prism("garnet", oct_, 0.040, ybot=0.030, inset=0.02, dome=0.001)

# ---------------------------------------------------------------- bedding / joint surface (clipped grid)
def bed_sdf(P):
    return np.maximum.reduce([F_all(P), 0.10 - P[:, 1], P[:, 0] - 15.4, -14.0 - P[:, 0], P[:, 1] - 14.95])
h = 0.25
xs = np.arange(-14.0, 15.4 + h, h); zs = np.arange(0.10, 14.95 + h, h)
GX, GZ = np.meshgrid(xs, zs)
GP = np.stack([GX.ravel(), GZ.ravel()], 1)
GF = bed_sdf(GP).reshape(GX.shape)
bk = bucket("bed"); vmap = {}
def vid(p):
    key = (round(p[0], 5), round(p[1], 5))
    if key not in vmap:
        vmap[key] = len(bk["v"]); bk["v"].append(to_b(p[0], Y_BED, p[1])); bk["uv"].append((p[0] * 0.5, p[1] * 0.5))
    return vmap[key]
def clip_tri(tri):
    out = []
    n = len(tri)
    for k in range(n):
        (pa, fa), (pb, fb) = tri[k], tri[(k + 1) % n]
        if fa <= 0: out.append(pa)
        if (fa <= 0) != (fb <= 0):
            t = fa / (fa - fb); out.append(pa + (pb - pa) * t)
    return out
for iz in range(len(zs) - 1):
    for ix in range(len(xs) - 1):
        cs = [(np.array([xs[ix], zs[iz]]), GF[iz, ix]), (np.array([xs[ix + 1], zs[iz]]), GF[iz, ix + 1]),
              (np.array([xs[ix + 1], zs[iz + 1]]), GF[iz + 1, ix + 1]), (np.array([xs[ix], zs[iz + 1]]), GF[iz + 1, ix])]
        fs = [c[1] for c in cs]
        if min(fs) > 0: continue
        if max(fs) <= 0:
            ids = [vid(c[0]) for c in cs]; bk["f"].append(tuple(ids[::-1])); continue
        for tri in ((cs[0], cs[1], cs[2]), (cs[0], cs[2], cs[3])):
            poly = clip_tri(list(tri))
            if len(poly) >= 3:
                ids = [vid(p) for p in poly]
                ids = [x for j, x in enumerate(ids) if x != ids[j - 1]]
                if len(set(ids)) >= 3: bk["f"].append(tuple(ids[::-1]))

# ---------------------------------------------------------------- textures
def vnoise(size, cells, seed, octaves=4):
    rng = np.random.default_rng(seed); out = np.zeros((size, size)); amp = 1.0; tot = 0
    for o in range(octaves):
        c = cells * 2 ** o
        g = rng.random((c, c))
        x = np.arange(size) * c / size; i0 = np.floor(x).astype(int); f = x - i0; f = f * f * (3 - 2 * f)
        i1 = (i0 + 1) % c
        a = g[i0][:, i0] * (1 - f)[None] + g[i0][:, i1] * f[None]
        b = g[i1][:, i0] * (1 - f)[None] + g[i1][:, i1] * f[None]
        out += amp * (a * (1 - f)[:, None] + b * f[:, None]); tot += amp; amp *= 0.5
    return out / tot

def save_img(name, arr, noncolor=False):
    s = arr.shape[0]
    if arr.shape[2] == 3: arr = np.concatenate([arr, np.ones((s, s, 1))], 2)
    img = bpy.data.images.new(name, s, s, alpha=False)
    img.pixels.foreach_set(np.clip(arr, 0, 1).astype(np.float32).ravel())
    img.filepath_raw = os.path.join(TEX, name + ".png"); img.file_format = "PNG"; img.save()
    img.colorspace_settings.name = "Non-Color" if noncolor else "sRGB"
    img.pack()
    return img

def normal_from(hgt, strength):
    gy, gx = np.gradient(hgt * strength)
    n = np.stack([-gx, -gy, np.ones_like(hgt)], 2); n /= np.linalg.norm(n, axis=2, keepdims=True)
    return n * 0.5 + 0.5

S = 512
def make_set(name, seed, base, var, speck, rough, metal, nstr, moss=None, hammered=False, patina=None):
    lo = vnoise(S, 4, seed, 3); mid = vnoise(S, 16, seed + 1, 3); hi = vnoise(S, 64, seed + 2, 2)
    base = np.array(base) ** 2.2
    tone = 1 + var * (lo - 0.5) * 2 + 0.25 * var * (mid - 0.5)
    col = base[None, None] * tone[..., None]
    sp = (hi > 0.72).astype(float) * speck
    col = col * (1 - sp[..., None]) + col * 1.8 * sp[..., None] * (hi > 0.85)[..., None] + col * 0.5 * sp[..., None] * (hi <= 0.85)[..., None]
    hgt = 0.6 * mid + 0.4 * hi
    if hammered:
        d = vnoise(S, 48, seed + 9, 1)
        dim = d ** 1.5
        hgt = dim * 0.8 + 0.2 * mid
        col *= (0.85 + 0.3 * dim)[..., None]
    if patina is not None:
        pm = np.clip((vnoise(S, 8, seed + 5, 4) - 0.58) * 5, 0, 1) * (1 - hgt * 0.6)
        col = col * (1 - pm[..., None] * 0.7) + (np.array(patina) ** 2.2)[None, None] * pm[..., None] * 0.7
    if moss is not None:
        mm = np.clip((vnoise(S, 6, seed + 7, 4) - 0.42) * 3.5, 0, 1)
        col = col * (1 - mm[..., None]) + (np.array(moss) ** 2.2)[None, None] * (0.7 + 0.6 * hi[..., None]) * mm[..., None]
    col = np.clip(col, 0, 0.62) ** (1 / 2.2)
    r = np.clip(rough + 0.12 * (mid - 0.5), 0.05, 1)
    orm = np.stack([np.ones_like(r), r, np.full_like(r, metal)], 2)
    if patina is not None: orm[..., 2] = metal * (1 - pm * 0.85); orm[..., 1] = np.clip(r + pm * 0.4, 0, 1)
    return (save_img(name + "_albedo", col), save_img(name + "_orm", orm, True),
            save_img(name + "_normal", normal_from(hgt, nstr), True))

MATDEF = {
    "granite": dict(seed=11, base=(0.36, 0.31, 0.26), var=0.22, speck=0.5, rough=0.82, metal=0, nstr=6),
    "slate":   dict(seed=21, base=(0.25, 0.30, 0.35), var=0.18, speck=0.25, rough=0.72, metal=0, nstr=5),
    "curb":    dict(seed=31, base=(0.48, 0.41, 0.32), var=0.15, speck=0.45, rough=0.85, metal=0, nstr=6),
    "bed":     dict(seed=41, base=(0.15, 0.12, 0.09), var=0.25, speck=0.3, rough=0.95, metal=0, nstr=4, moss=(0.24, 0.33, 0.10)),
    "bronze":  dict(seed=51, base=(0.78, 0.52, 0.28), var=0.12, speck=0.0, rough=0.45, metal=1, nstr=3, hammered=True, patina=(0.17, 0.42, 0.40)),
    "teal":    dict(seed=61, base=(0.07, 0.40, 0.42), var=0.18, speck=0.1, rough=0.5, metal=0, nstr=2),
    "garnet":  dict(seed=71, base=(0.50, 0.08, 0.10), var=0.15, speck=0.1, rough=0.45, metal=0, nstr=2),
    "ivory":   dict(seed=81, base=(0.72, 0.65, 0.52), var=0.10, speck=0.2, rough=0.6, metal=0, nstr=3),
}

def make_mat(name):
    d = MATDEF[name]; alb, orm, nrm = make_set(name, **d)
    m = bpy.data.materials.new("courtyard_" + name); m.use_nodes = True
    nt = m.node_tree; bs = nt.nodes["Principled BSDF"]
    ta = nt.nodes.new("ShaderNodeTexImage"); ta.image = alb
    to = nt.nodes.new("ShaderNodeTexImage"); to.image = orm
    tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = nrm
    sep = nt.nodes.new("ShaderNodeSeparateColor"); nm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(ta.outputs["Color"], bs.inputs["Base Color"])
    nt.links.new(to.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bs.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bs.inputs["Metallic"])
    nt.links.new(tn.outputs["Color"], nm.inputs["Color"]); nt.links.new(nm.outputs["Normal"], bs.inputs["Normal"])
    return m

# ---------------------------------------------------------------- build objects
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
root = bpy.data.objects.new("Courtyard", None); bpy.context.scene.collection.objects.link(root)
tris = 0; stats = {}
for name, bk in B.items():
    me = bpy.data.meshes.new("courtyard_" + name)
    me.from_pydata(bk["v"], [], bk["f"])
    uvl = me.uv_layers.new(name="UVMap")
    uvs = np.array(bk["uv"], np.float32)
    li = np.zeros(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", li)
    uvl.data.foreach_set("uv", uvs[li].ravel())
    me.validate(); me.update()
    me.shade_smooth()
    try: me.set_sharp_from_angle(angle=math.radians(35))
    except Exception as e: print("sharp", e)
    me.materials.append(make_mat(name))
    ob = bpy.data.objects.new("courtyard_" + name, me); ob.parent = root
    bpy.context.scene.collection.objects.link(ob)
    t = sum(len(p.vertices) - 2 for p in me.polygons); tris += t; stats[name] = t
print("TRIS", tris, stats)

# vertical range check
ys = []
for name, bk in B.items():
    a = np.array(bk["v"]); ys += [a[:, 2].min(), a[:, 2].max()]
print("Y range", min(ys), max(ys))

out = os.path.join(OUT, "courtyard.glb")
kw = dict(filepath=out, export_format="GLB", export_yup=True, use_selection=False, export_apply=False,
          export_image_format="AUTO", export_materials="EXPORT")
try:
    bpy.ops.export_scene.gltf(**kw, export_vertex_color="NONE")
except TypeError:
    bpy.ops.export_scene.gltf(**kw)
print("EXPORTED", out, os.path.getsize(out))

# grass wedge seeds: points well clear of all paving inside the yard
wedges = []
cand = np.array([[x, z] for x in np.arange(-13.5, 14.0, 0.25) for z in np.arange(0.5, 14.6, 0.25)])
f = F_all(cand)
from collections import defaultdict
seeds = []
for i in range(6):
    a = (ang_of(gate(i)) + ang_of(gate(i + 1))) / 2
    for rr in (6.0, 8.5, 10.5):
        p = PLAZA_C + rr * np.array([math.sin(a), math.cos(a)])
        seeds.append(("between_gate%d_gate%d" % (i, i + 1), p))
for sx in (-1, 1):
    seeds.append(("corner_%s" % ("east" if sx > 0 else "west"), np.array([sx * 9.5, 3.7])))
    seeds.append(("corner_%s_low" % ("east" if sx > 0 else "west"), np.array([sx * 6.5, 2.6])))
for nm, p in seeds:
    d = float(F_all(p[None])[0])
    if d > 0.25 and inside_yard(p[None])[0]:
        wedges.append({"name": nm, "x": round(float(p[0]), 2), "z": round(float(p[1]), 2), "clear_radius_m": round(d, 2)})
meta = {"triangles": tris, "per_material": stats, "cobbles": kept, "grass_points": wedges,
        "pads": [{"name": p.name, "x": round(float(p.c[0]), 3), "z": round(float(p.c[1]), 3), "r": 1.55} for p in pads]}
with open(os.path.join(OUT, "courtyard_layout.json"), "w") as fh: json.dump(meta, fh, indent=1)
print("WEDGES", len(wedges))
