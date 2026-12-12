# Deterministic procedural build of the Hall of Inventions signature centrepiece:
# a brass pterosaur automaton soaring before a stained-glass star-map rose window.
# Coordinates are authored in Godot space (X across, Y up, +Z toward viewer) and
# converted to Blender (x, -z, y) so export_yup=True restores them exactly.
import bpy, math, os, json
import numpy as np
from mathutils import Vector, Matrix

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "output")
os.makedirs(OUT, exist_ok=True)
TAU = 2 * math.pi

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)

def to_b(v):
    return (v[0], -v[2], v[1])

# ---------------------------------------------------------------- textures
def fbm(h, w, base, octaves, rng):
    out = np.zeros((h, w))
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        c = base * (2 ** o)
        g = rng.random((c + 2, c + 2))
        ys = np.linspace(0, c, h, endpoint=False); xs = np.linspace(0, c, w, endpoint=False)
        y0 = ys.astype(int); x0 = xs.astype(int)
        fy = ys - y0; fx = xs - x0
        fy = fy * fy * (3 - 2 * fy); fx = fx * fx * (3 - 2 * fx)
        a = g[y0][:, x0]; b = g[y0][:, x0 + 1]; cc = g[y0 + 1][:, x0]; d = g[y0 + 1][:, x0 + 1]
        top = a + (b - a) * fx[None, :]; bot = cc + (d - cc) * fx[None, :]
        out += amp * (top + (bot - top) * fy[:, None]); tot += amp; amp *= 0.5
    return out / tot

def splat(col, px, py, rad, color, strength=1.0):
    h, w, _ = col.shape
    r = int(rad * 3) + 1
    x0, x1 = max(0, int(px) - r), min(w, int(px) + r + 1)
    y0, y1 = max(0, int(py) - r), min(h, int(py) + r + 1)
    if x0 >= x1 or y0 >= y1:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1]
    d2 = (xx - px) ** 2 + (yy - py) ** 2
    k = np.exp(-d2 / (2 * rad * rad)) * strength
    col[y0:y1, x0:x1] = col[y0:y1, x0:x1] * (1 - k[..., None]) + np.array(color) * k[..., None]

def line(col, p0, p1, color, rad=0.8, strength=0.7):
    n = int(max(abs(p1[0] - p0[0]), abs(p1[1] - p0[1])) / 0.7) + 1
    for i in range(n + 1):
        t = i / n
        splat(col, p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t, rad, color, strength)

def make_image(name, arr):
    h, w, _ = arr.shape
    im = bpy.data.images.new(name, w, h, alpha=False)
    rgba = np.ones((h, w, 4), np.float32)
    rgba[..., :3] = np.clip(arr, 0, 1)
    im.pixels.foreach_set(rgba.ravel())
    im.pack()
    return im

def tex_rose():
    rng = np.random.default_rng(11)
    N = 1024
    yy, xx = np.mgrid[0:N, 0:N]
    u = (xx + .5) / N - .5; v = (yy + .5) / N - .5
    r = np.hypot(u, v); a = np.mod(np.arctan2(v, u), TAU)
    B = [0.1175, 0.3175, 0.4475, 0.5]
    TEAL = np.array([0.02, 0.24, 0.28]); TURQ = np.array([0.10, 0.70, 0.66]); DEEP = np.array([0.05, 0.22, 0.42])
    AMBER = np.array([1.0, 0.60, 0.14]); GOLD = np.array([1.0, 0.82, 0.36]); PETROL = np.array([0.02, 0.11, 0.16])
    JADE = np.array([0.16, 0.60, 0.40]); RUST = np.array([0.80, 0.33, 0.08])
    col = np.zeros((N, N, 3))
    d = np.full((N, N), 1.0)
    for b in B:
        d = np.minimum(d, np.abs(r - b))
    # medallion: eight point gold compass star
    m0 = r < B[0]
    rs = B[0] * (0.40 + 0.56 * np.abs(np.cos(4 * a)) ** 5)
    star = r < rs
    col[m0] = TEAL
    g = np.clip(1 - r / B[0], 0, 1)[..., None]
    col = np.where((m0 & star)[..., None], GOLD * (0.55 + 0.6 * g), col)
    col = np.where((r < 0.03)[..., None], AMBER * 1.1, col)
    d = np.where(m0, np.minimum(d, np.abs(r - rs) * 0.8), d)
    d = np.where(m0, np.minimum(d, np.abs(r - 0.03)), d)
    # petals
    m1 = (r >= B[0]) & (r < B[1])
    sec = TAU / 12; k = np.floor(a / sec); la = a - (k + .5) * sec
    t = np.clip((r - B[0]) / (B[1] - B[0]), 0, 1)
    wv = sec / 2 * 0.9 * np.sin(np.pi * t) ** 0.6
    inpet = np.abs(la) < wv
    pc = np.where((k % 2 == 0)[..., None], TURQ, DEEP)
    pg = (1 - np.abs(la) / (wv + 1e-6))[..., None]
    pcol = pc * (0.6 + 0.6 * pg) + AMBER * 0.25 * (t[..., None] < 0.25)
    bg = RUST * (0.7 + 0.4 * t[..., None])
    col = np.where(m1[..., None], np.where(inpet[..., None], pcol, bg), col)
    ds = r * np.abs(np.abs(la) - sec / 2)
    dp = r * np.abs(np.abs(la) - wv)
    d = np.where(m1, np.minimum(d, np.minimum(ds, dp)), d)
    # star-map band
    m2 = (r >= B[1]) & (r < B[2])
    sec2 = TAU / 24; k2 = np.floor(a / sec2); la2 = a - (k2 + .5) * sec2
    col = np.where(m2[..., None], PETROL * (0.9 + 0.6 * ((B[2] - r) / (B[2] - B[1]))[..., None]), col)
    d = np.where(m2, np.minimum(d, r * np.abs(np.abs(la2) - sec2 / 2)), d)
    rm = 0.5 * (B[1] + B[2])
    cx = rm * np.cos((k2 + .5) * sec2); cy = rm * np.sin((k2 + .5) * sec2)
    dr = np.hypot(u - cx, v - cy)
    rnd = np.where(m2 & (dr < 0.028), True, False)
    rc = np.where((k2 % 2 == 0)[..., None], AMBER, JADE)
    col = np.where(rnd[..., None], rc * (1.1 - dr[..., None] * 12), col)
    d = np.where(m2, np.minimum(d, np.abs(dr - 0.028)), d)
    # outer jewel ring
    m3 = (r >= B[2]) & (r < B[3])
    sec3 = TAU / 48; k3 = np.floor(a / sec3); la3 = a - (k3 + .5) * sec3
    col = np.where(m3[..., None], np.where((k3 % 2 == 0)[..., None], AMBER, JADE), col)
    d = np.where(m3, np.minimum(d, r * np.abs(np.abs(la3) - sec3 / 2)), d)
    # painted occlusion and glass mottling
    occ = np.clip(d / 0.03, 0, 1) ** 0.6
    n = fbm(N, N, 6, 4, rng)
    col = col * (0.32 + 0.68 * occ)[..., None] * (0.8 + 0.4 * n)[..., None]
    # stars painted into band
    for i in range(260):
        rr = B[1] + 0.008 + rng.random() * (B[2] - B[1] - 0.016)
        aa = rng.random() * TAU
        px = (0.5 + rr * math.cos(aa)) * N; py = (0.5 + rr * math.sin(aa)) * N
        s = 0.6 + rng.random() * 1.4
        splat(col, px, py, s, (1.0, 0.86, 0.45), 0.95)
    lead = (d < 0.0032) | (r >= 0.5)
    col[lead] = (0.035, 0.03, 0.025)
    return col

def tex_starmap():
    rng = np.random.default_rng(23)
    W, H = 1024, 640
    yy, xx = np.mgrid[0:H, 0:W]
    X = -4.25 + (xx + .5) / W * 8.5; Y = 0.9 + (yy + .5) / H * 5.3
    dx = X; dy = Y - 3.6
    rr = np.hypot(dx, dy); aa = np.mod(np.arctan2(dy, dx), TAU)
    base = np.array([0.02, 0.17, 0.19]); deep = np.array([0.005, 0.06, 0.08])
    glow = np.clip(1 - (rr - 2.4) / 3.2, 0, 1)
    col = deep + (base - deep) * glow[..., None]
    n = fbm(H, W, 5, 4, rng)
    col *= (0.8 + 0.4 * n)[..., None]
    gold = np.array([0.95, 0.72, 0.30])
    for R, w, s in [(2.85, 0.012, 0.7), (3.35, 0.008, 0.5), (3.95, 0.008, 0.5), (4.6, 0.014, 0.6)]:
        m = np.clip(1 - np.abs(rr - R) / w, 0, 1) * s
        col = col * (1 - m[..., None]) + gold * m[..., None]
    # zodiac ticks
    tick = (np.abs(np.mod(aa, TAU / 72) - TAU / 144) > TAU / 144 - 0.006) & (rr > 3.35) & (rr < 3.55)
    col[tick] = col[tick] * 0.3 + gold * 0.7
    mer = (np.abs(np.mod(aa, TAU / 24) - TAU / 48) > TAU / 48 - 0.0022) & (rr > 2.85)
    col[mer] = col[mer] * 0.55 + gold * 0.45
    px_per_m = W / 8.5
    for i in range(650):
        x = rng.random() * W; y = rng.random() * H
        s = 0.5 + rng.random() ** 3 * 2.2
        c = (1.0, 0.9, 0.62) if rng.random() < 0.7 else (0.7, 0.95, 0.95)
        splat(col, x, y, s, c, 0.9)
    for cgrp in range(10):
        ang = rng.random() * TAU; rad = 2.9 + rng.random() * 1.6
        cxm = rad * math.cos(ang); cym = 3.6 + rad * math.sin(ang)
        pts = []
        for j in range(5):
            pts.append(((cxm + 4.25 + (rng.random() - .5) * 0.9) * px_per_m, (cym - 0.9 + (rng.random() - .5) * 0.9) * px_per_m))
        for j in range(4):
            line(col, pts[j], pts[j + 1], (0.95, 0.75, 0.35), 0.7, 0.55)
        for p in pts:
            splat(col, p[0], p[1], 2.2, (1.0, 0.9, 0.55), 1.0)
    # painted occlusion at panel borders
    edge = np.minimum.reduce([X + 4.25, 4.25 - X, Y - 0.9])
    top = 4.2 + 1.95 * np.sqrt(np.clip(1 - (X / 4.25) ** 2, 0, 1))
    edge = np.minimum(edge, top - Y)
    col *= (0.35 + 0.65 * np.clip(edge / 0.6, 0, 1))[..., None]
    return col

def tex_membrane():
    rng = np.random.default_rng(5)
    S = 512
    yy, xx = np.mgrid[0:S, 0:S]
    u = (xx + .5) / S; v = (yy + .5) / S
    dark = np.array([0.02, 0.30, 0.30]); light = np.array([0.36, 0.92, 0.78])
    gl = (np.sin(np.pi * v) ** 0.8) * (0.55 + 0.45 * np.sin(np.pi * np.clip(u, 0, 1)))
    n = fbm(S, S, 6, 4, rng)
    col = dark + (light - dark) * np.clip(gl * (0.8 + 0.35 * n), 0, 1)[..., None]
    fib = np.abs(np.sin((u * 34 + v * 7 + n * 0.8) * np.pi))
    col *= (0.72 + 0.28 * np.clip(fib / 0.25, 0, 1))[..., None]
    gold = np.array([0.88, 0.66, 0.26])
    wv = np.abs(np.mod(u * 7 + v * 0.6, 1.0) - 0.5) > 0.488
    col[wv] = gold
    col[v > 0.94] = np.array([0.35, 0.22, 0.08])
    col[(v > 0.92) & (v <= 0.94)] = gold
    col[v < 0.03] = gold
    return col

def tex_wood():
    rng = np.random.default_rng(3)
    S = 512
    yy, xx = np.mgrid[0:S, 0:S]
    n = fbm(S, S, 4, 5, rng)
    g = np.sin((xx / S * 46 + n * 7) * np.pi) * 0.5 + 0.5
    g = g ** 2.5
    a = np.array([0.26, 0.07, 0.035]); b = np.array([0.45, 0.15, 0.07])
    col = a + (b - a) * (0.55 * g + 0.45 * n)[..., None]
    return col

# ---------------------------------------------------------------- materials
def srgb2lin(c):
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c)

MATS = {}
def mat(name, color, metal=0.0, rough=0.5, img=None, emis=None, emis_strength=0.0, emis_img=False, double=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (*srgb2lin(color), 1)
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rough
    if img is not None:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = img
        nt.links.new(t.outputs["Color"], p.inputs["Base Color"])
        if emis_img:
            nt.links.new(t.outputs["Color"], p.inputs["Emission Color"])
    elif emis is not None:
        p.inputs["Emission Color"].default_value = (*srgb2lin(emis), 1)
    p.inputs["Emission Strength"].default_value = emis_strength
    m.use_backface_culling = not double
    MATS[name] = m
    return name

BRASS = mat("Brass", (0.86, 0.64, 0.30), 1.0, 0.30)
BRONZE = mat("ClockBronze", (0.55, 0.36, 0.16), 1.0, 0.42)
GOLD = mat("Gilt", (1.0, 0.80, 0.42), 1.0, 0.20)
BONE = mat("Bone", (0.88, 0.82, 0.68), 0.0, 0.58)
LACQ = mat("PetrolLacquer", (0.04, 0.26, 0.28), 0.1, 0.30)
AMBERG = mat("AmberGlow", (1.0, 0.62, 0.20), 0.0, 0.25, emis=(1.0, 0.55, 0.16), emis_strength=4.0)
EYE = mat("AmberEye", (1.0, 0.55, 0.10), 0.0, 0.04, emis=(1.0, 0.50, 0.08), emis_strength=3.0)
WOOD = mat("Mahogany", (1, 1, 1), 0.0, 0.42, img=make_image("mahogany", tex_wood()))
MEMB = mat("JadeEnamel", (1, 1, 1), 0.15, 0.18, img=make_image("jade_membrane", tex_membrane()), emis_img=True, emis_strength=0.45, double=True)
GLASS = mat("StainedGlass", (1, 1, 1), 0.0, 0.08, img=make_image("rose_window", tex_rose()), emis_img=True, emis_strength=1.8)
SKY = mat("StarMap", (1, 1, 1), 0.0, 0.55, img=make_image("star_map", tex_starmap()), emis_img=True, emis_strength=0.5)

# ---------------------------------------------------------------- geometry
class Geo:
    def __init__(self, name, origin, parent=None):
        self.name = name; self.origin = Vector(origin); self.parent = parent
        self.v = []; self.f = []; self.fm = []; self.fuv = []; self.fs = []
    def add(self, verts, faces, m, uvs, smooth=True):
        b = len(self.v)
        self.v.extend(Vector(p) for p in verts)
        for fc in faces:
            self.f.append(tuple(b + i for i in fc)); self.fm.append(m)
            self.fuv.append([uvs[i] for i in fc]); self.fs.append(smooth)

def ptf(pts):
    T = []
    n = len(pts)
    for i in range(n):
        t = pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]
        T.append(t.normalized())
    t0 = T[0]
    ref = Vector((0, 1, 0)) if abs(t0.y) < 0.9 else Vector((1, 0, 0))
    N = [(ref - t0 * ref.dot(t0)).normalized()]
    for i in range(1, n):
        nn = N[-1] - T[i] * N[-1].dot(T[i])
        N.append(nn.normalized() if nn.length > 1e-8 else N[-1])
    return T, N

def tube(g, pts, radii, segs, m, cap=True, rfn=None, sx=1.0, sy=1.0, uscale=1.0):
    pts = [Vector(p) for p in pts]; n = len(pts)
    if isinstance(radii, (int, float)):
        radii = [radii] * n
    T, N = ptf(pts)
    verts, uvs = [], []
    L = 0.0
    for i in range(n):
        if i:
            L += (pts[i] - pts[i - 1]).length
        Bn = T[i].cross(N[i])
        for j in range(segs + 1):
            a = TAU * j / segs
            rr = radii[i] * (rfn(a) if rfn else 1.0)
            verts.append(pts[i] + (N[i] * math.cos(a) * sx + Bn * math.sin(a) * sy) * rr)
            uvs.append((j / segs, L * uscale))
    faces = []
    for i in range(n - 1):
        for j in range(segs):
            a0 = i * (segs + 1) + j
            faces.append((a0, a0 + 1, a0 + segs + 2, a0 + segs + 1))
    g.add(verts, faces, m, uvs, True)
    if cap:
        for end, idx in ((0, 0), (1, n - 1)):
            if radii[idx] < 0.004:
                continue
            ring = [verts[idx * (segs + 1) + j] for j in range(segs)]
            cv = [pts[idx]] + ring
            cu = [(0.5, 0.5)] + [(0.5 + 0.5 * math.cos(TAU * j / segs), 0.5 + 0.5 * math.sin(TAU * j / segs)) for j in range(segs)]
            fc = []
            for j in range(segs):
                a, b = 1 + j, 1 + (j + 1) % segs
                fc.append((0, b, a) if end == 0 else (0, a, b))
            g.add(cv, fc, m, cu, False)

def cyl(g, p0, p1, r0, r1, segs, m, cap=True, **kw):
    tube(g, [p0, p1], [r0, r1], segs, m, cap, **kw)

def frame_m(center, axis):
    q = Vector((0, 0, 1)).rotation_difference(Vector(axis).normalized())
    M = q.to_matrix().to_4x4(); M.translation = Vector(center)
    return M

def torus(g, M, R, r, su, sv, m, arc=TAU, sx=1.0):
    full = abs(arc - TAU) < 1e-6
    verts, uvs = [], []
    for i in range(su + 1):
        uu = arc * i / su
        for j in range(sv + 1):
            vv = TAU * j / sv
            p = Vector(((R + r * math.cos(vv)) * math.cos(uu) * sx, (R + r * math.cos(vv)) * math.sin(uu), r * math.sin(vv)))
            verts.append(M @ p); uvs.append((i / su * R * 2, j / sv))
    faces = []
    for i in range(su):
        for j in range(sv):
            a0 = i * (sv + 1) + j
            faces.append((a0, a0 + sv + 1, a0 + sv + 2, a0 + 1))
    g.add(verts, faces, m, uvs, True)

def ellipsoid(g, M, rx, ry, rz, m, segs=16, rings=10):
    verts, uvs = [], []
    for i in range(1, rings):
        th = math.pi * i / rings
        for j in range(segs + 1):
            ph = TAU * j / segs
            verts.append(M @ Vector((rx * math.sin(th) * math.cos(ph), ry * math.sin(th) * math.sin(ph), rz * math.cos(th))))
            uvs.append((j / segs, 1 - i / rings))
    top = len(verts); verts.append(M @ Vector((0, 0, rz))); uvs.append((0.5, 1))
    bot = len(verts); verts.append(M @ Vector((0, 0, -rz))); uvs.append((0.5, 0))
    faces = []
    for i in range(rings - 2):
        for j in range(segs):
            a0 = i * (segs + 1) + j
            faces.append((a0, a0 + segs + 1, a0 + segs + 2, a0 + 1))
    last = (rings - 2) * (segs + 1)
    for j in range(segs):
        faces.append((top, j, j + 1))
        faces.append((bot, last + j + 1, last + j))
    g.add(verts, faces, m, uvs, True)

def sphere(g, c, r, m, segs=10, rings=6):
    ellipsoid(g, frame_m(c, (0, 0, 1)), r, r, r, m, segs, rings)

def box(g, c, s, m, M=None, uvs_scale=0.5):
    c = Vector(c); hx, hy, hz = s[0] / 2, s[1] / 2, s[2] / 2
    M = M or Matrix.Identity(4)
    corners = [Vector((x, y, z)) for x in (-hx, hx) for y in (-hy, hy) for z in (-hz, hz)]
    fl = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    for fc in fl:
        vs = [c + (M.to_3x3() @ corners[i]) for i in fc]
        nrm = (vs[1] - vs[0]).cross(vs[2] - vs[0])
        ax = max(range(3), key=lambda k: abs(nrm[k]))
        o = [k for k in range(3) if k != ax]
        uv = [(p[o[0]] * uvs_scale, p[o[1]] * uvs_scale) for p in vs]
        g.add(vs, [(0, 1, 2, 3)], m, uv, False)

def surface(g, fn, nu, nv, m, uvfn=None):
    verts, uvs = [], []
    for i in range(nu + 1):
        for j in range(nv + 1):
            uu, vv = i / nu, j / nv
            verts.append(fn(uu, vv)); uvs.append(uvfn(uu, vv) if uvfn else (uu, vv))
    faces = []
    for i in range(nu):
        for j in range(nv):
            a0 = i * (nv + 1) + j
            faces.append((a0, a0 + nv + 1, a0 + nv + 2, a0 + 1))
    g.add(verts, faces, m, uvs, True)

def gear(g, M, R, teeth, th, m, hub_m=None, spokes=5):
    teeth = max(8, int(teeth * 0.75))
    prof = []
    for k in range(teeth):
        a = TAU * k / teeth; da = TAU / teeth
        for frac, rr in ((0.0, R * 0.86), (0.18, R), (0.5, R), (0.68, R * 0.86)):
            prof.append((a + da * frac, rr))
    n = len(prof)
    rin = R * 0.70
    verts, uvs = [], []
    for z in (th / 2, -th / 2):
        for a, rr in prof:
            verts.append(M @ Vector((rr * math.cos(a), rr * math.sin(a), z))); uvs.append((0.5 + 0.5 * math.cos(a), 0.5 + 0.5 * math.sin(a)))
        for a, rr in prof:
            verts.append(M @ Vector((rin * math.cos(a), rin * math.sin(a), z))); uvs.append((0.5 + 0.35 * math.cos(a), 0.5 + 0.35 * math.sin(a)))
    faces = []
    F_o, F_i, B_o, B_i = 0, n, 2 * n, 3 * n
    for k in range(n):
        k1 = (k + 1) % n
        faces.append((F_o + k, F_o + k1, F_i + k1, F_i + k))
        faces.append((B_o + k1, B_o + k, B_i + k, B_i + k1))
        faces.append((F_o + k1, F_o + k, B_o + k, B_o + k1))
    g.add(verts, faces, m, uvs, False)
    hm = hub_m or m
    R3 = M.to_3x3()
    c = M.translation; ax = R3 @ Vector((0, 0, 1))
    cyl(g, c - ax * th * 0.9, c + ax * th * 0.9, R * 0.2, R * 0.2, 12, hm)
    for s in range(spokes):
        a = TAU * s / spokes + 0.3
        d = R3 @ Vector((math.cos(a), math.sin(a), 0))
        cyl(g, c + d * R * 0.18, c + d * R * 0.72, th * 0.35, th * 0.35, 5, m, cap=False)

def catmull(pts, n):
    P = [Vector(p) for p in pts]
    P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    out = []
    segs = len(P) - 3
    for s in range(segs):
        p0, p1, p2, p3 = P[s:s + 4]
        for i in range(n):
            t = i / n
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(P[-2])
    return out

def resample(pts, n):
    L = [0.0]
    for i in range(1, len(pts)):
        L.append(L[-1] + (pts[i] - pts[i - 1]).length)
    out = []
    for k in range(n + 1):
        t = L[-1] * k / n
        i = 1
        while i < len(L) - 1 and L[i] < t:
            i += 1
        f = (t - L[i - 1]) / max(L[i] - L[i - 1], 1e-9)
        out.append(pts[i - 1].lerp(pts[i], min(max(f, 0), 1)))
    return out

# ================================================================ FRAME / INSTALLATION
F = Geo("Installation", (0, 0, 0))
CY = 3.6  # rose window centre height
# star-map backdrop conforming to the elliptical arch
def back_fn(uu, vv):
    x = -4.25 + 8.5 * uu
    top = 4.2 + 1.95 * math.sqrt(max(0.0, 1 - (x / 4.25) ** 2))
    y = 0.9 + (top - 0.9) * vv
    return Vector((x, y, -0.15))
surface(F, back_fn, 40, 12, SKY, uvfn=lambda uu, vv: (uu, (back_fn(uu, vv).y - 0.9) / 5.3))
# backing slab (closes behind, sits on wall plane)
box(F, (0, 2.55, -0.18), (8.6, 3.3, 0.04), WOOD)
# rose window glass disc
RG = 2.3
verts, uvs, faces = [Vector((0, CY, -0.11))], [(0.5, 0.5)], []
NS, NR = 72, 7
for i in range(1, NR + 1):
    rr = RG * i / NR
    for j in range(NS):
        a = TAU * j / NS
        verts.append(Vector((rr * math.cos(a), CY + rr * math.sin(a), -0.11)))
        uvs.append((0.5 + rr * math.cos(a) / (2 * RG), 0.5 + rr * math.sin(a) / (2 * RG)))
for j in range(NS):
    faces.append((0, 1 + j, 1 + (j + 1) % NS))
for i in range(NR - 1):
    for j in range(NS):
        a0 = 1 + i * NS + j; a1 = 1 + i * NS + (j + 1) % NS
        faces.append((a0, a0 + NS, a1 + NS, a1))
F.add(verts, faces, GLASS, uvs, False)
# gilt tracery matching the painted leading
MR = frame_m((0, CY, -0.09), (0, 0, 1))
for rr in (0.54, 1.46, 2.06):
    torus(F, MR, rr, 0.035, 56, 5, GOLD)
for k in range(12):
    a = TAU * k / 12
    cyl(F, (0.54 * math.cos(a), CY + 0.54 * math.sin(a), -0.09), (1.46 * math.cos(a), CY + 1.46 * math.sin(a), -0.09), 0.026, 0.026, 6, GOLD, cap=False)
for k in range(24):
    a = TAU * k / 24
    cyl(F, (1.46 * math.cos(a), CY + 1.46 * math.sin(a), -0.09), (2.06 * math.cos(a), CY + 2.06 * math.sin(a), -0.09), 0.02, 0.02, 6, GOLD, cap=False)
gear(F, frame_m((0, CY, -0.06), (0, 0, 1)), 0.2, 16, 0.05, GOLD, BRASS)
sphere(F, (0, CY, -0.02), 0.07, AMBERG, 12, 8)
# carved mahogany molding + gilt bead + amber studs
torus(F, frame_m((0, CY, -0.06), (0, 0, 1)), 2.42, 0.14, 72, 8, WOOD)
torus(F, frame_m((0, CY, 0.04), (0, 0, 1)), 2.42, 0.05, 72, 5, GOLD)
torus(F, frame_m((0, CY, -0.08), (0, 0, 1)), 2.64, 0.06, 72, 4, BRONZE)
for k in range(24):
    a = TAU * (k + 0.5) / 24
    p = Vector((2.64 * math.cos(a), CY + 2.64 * math.sin(a), -0.04))
    cyl(F, p - Vector((0, 0, 0.04)), p + Vector((0, 0, 0.03)), 0.05, 0.065, 8, GOLD, cap=False)
    sphere(F, p + Vector((0, 0, 0.05)), 0.045, AMBERG, 8, 5)
# arch band (elliptical, mahogany) with gilt beads and amber lamps
AY = 4.2
def ell(a, b, t, z):
    return Vector((a * math.cos(t), AY + b * math.sin(t), z))
NA = 56
for i in range(NA):
    t0 = math.pi * i / NA; t1 = math.pi * (i + 1) / NA
    o0, o1 = ell(4.85, 2.25, t0, 0), ell(4.85, 2.25, t1, 0)
    i0, i1 = ell(4.25, 1.95, t0, 0), ell(4.25, 1.95, t1, 0)
    zf, zb = Vector((0, 0, 0.25)), Vector((0, 0, -0.2))
    quads = [(o0 + zf, o1 + zf, i1 + zf, i0 + zf), (o1 + zb, o0 + zb, i0 + zb, i1 + zb),
             (o0 + zb, o1 + zb, o1 + zf, o0 + zf), (i1 + zb, i0 + zb, i0 + zf, i1 + zf)]
    for q in quads:
        F.add(list(q), [(0, 1, 2, 3)], WOOD, [(p.x * 0.4, p.y * 0.4 + p.z) for p in q], False)
for (a, b, z, r) in ((4.25, 1.95, 0.25, 0.045), (4.85, 2.25, 0.25, 0.045), (4.55, 2.1, 0.25, 0.025)):
    pts = [ell(a, b, math.pi * i / 48, z) for i in range(49)]
    tube(F, pts, r, 5, GOLD, cap=True)
for i in range(1, 12):
    t = math.pi * i / 12
    p = ell(4.55, 2.1, t, 0.27)
    if i % 2:
        cyl(F, p - Vector((0, 0, 0.02)), p + Vector((0, 0, 0.06)), 0.07, 0.09, 10, GOLD)
        sphere(F, p + Vector((0, 0, 0.1)), 0.07, AMBERG, 10, 6)
    else:
        gear(F, frame_m(p + Vector((0, 0, 0.02)), (0, 0, 1)), 0.15, 12, 0.04, BRASS, GOLD)
# keystone
box(F, (0, 6.2, 0.07), (0.62, 0.52, 0.5), WOOD)
box(F, (0, 6.2, 0.33), (0.5, 0.4, 0.03), LACQ)
gear(F, frame_m((0, 6.2, 0.37), (0, 0, 1)), 0.18, 14, 0.04, GOLD)
sphere(F, (0, 6.2, 0.41), 0.055, AMBERG, 10, 6)
# piers, lacquer panels, fluted columns, capitals
for s in (-1, 1):
    box(F, (s * 4.55, 2.55, 0.025), (0.6, 3.3, 0.45), WOOD)
    box(F, (s * 4.58, 2.55, 0.26), (0.36, 2.6, 0.03), LACQ)
    for (yy, hh) in ((1.25, 0.03), (3.85, 0.03)):
        box(F, (s * 4.58, yy, 0.27), (0.4, hh, 0.04), GOLD)
    for xx in (4.38, 4.78):
        box(F, (s * xx, 2.55, 0.27), (0.03, 2.63, 0.04), GOLD)
    for k, yy in enumerate((1.7, 2.55, 3.4)):
        gear(F, frame_m((s * 4.58, yy, 0.29), (0, 0, 1)), 0.14 if k != 1 else 0.17, 12, 0.035, BRASS if k != 1 else GOLD, GOLD)
        sphere(F, (s * 4.58, yy, 0.32), 0.04, AMBERG, 8, 5)
    cx = s * 4.12
    box(F, (cx, 1.0, 0.18), (0.48, 0.2, 0.48), WOOD)
    torus(F, frame_m((cx, 1.13, 0.18), (0, 1, 0)), 0.19, 0.04, 24, 6, GOLD)
    flute = lambda a: 1.0 - 0.09 * max(0.0, math.cos(a * 12)) ** 2
    tube(F, [(cx, 1.12 + 0.55 * i, 0.18) for i in range(6)], [0.18 - 0.012 * i for i in range(6)], 40, WOOD, cap=False, rfn=flute)
    torus(F, frame_m((cx, 3.9, 0.18), (0, 1, 0)), 0.16, 0.035, 24, 6, GOLD)
    cyl(F, (cx, 3.9, 0.18), (cx, 4.05, 0.18), 0.17, 0.26, 16, GOLD)
    box(F, (cx, 4.12, 0.18), (0.5, 0.14, 0.5), WOOD)
    for zz in (0.18 + 0.25,):
        torus(F, frame_m((cx - 0.17, 4.0, zz), (0, 0, 1)), 0.07, 0.02, 16, 5, GOLD, arc=1.6 * math.pi)
        torus(F, frame_m((cx + 0.17, 4.0, zz), (0, 0, 1)), 0.07, 0.02, 16, 5, GOLD, arc=1.6 * math.pi)
    sphere(F, (cx, 4.28, 0.18), 0.08, AMBERG, 10, 6)
    cyl(F, (cx, 4.17, 0.18), (cx, 4.24, 0.18), 0.1, 0.07, 10, GOLD)
    # spandrel armillary and lower clockwork clusters on the backdrop
    am = (s * 3.15, 4.95, 0.02)
    torus(F, frame_m(am, (0, 0, 1)), 0.36, 0.025, 40, 5, GOLD)
    torus(F, frame_m(am, (0.25, 0.25, 1)), 0.32, 0.02, 40, 5, BRASS)
    torus(F, frame_m(am, (-0.25, 0.25, 1)), 0.32, 0.02, 40, 5, BRASS)
    gear(F, frame_m((am[0], am[1], -0.12), (0, 0, 1)), 0.22, 16, 0.03, BRONZE)
    sphere(F, am, 0.09, AMBERG, 10, 6)
    gear(F, frame_m((s * 3.25, 1.75, -0.12), (0, 0, 1)), 0.42, 24, 0.05, BRONZE, BRASS)
    gear(F, frame_m((s * 2.72, 1.32, -0.1), (0, 0, 1)), 0.26, 16, 0.05, BRASS, GOLD)
    gear(F, frame_m((s * 3.62, 2.42, -0.1), (0, 0, 1)), 0.2, 12, 0.05, GOLD)
# fluted mahogany base
box(F, (0, 0.075, 0.13), (9.9, 0.13, 0.66), WOOD)
box(F, (0, 0.44, 0.07), (9.7, 0.6, 0.54), WOOD)
box(F, (0, 0.76, 0.13), (9.9, 0.05, 0.62), GOLD)
box(F, (0, 0.84, 0.13), (9.95, 0.12, 0.66), WOOD)
box(F, (0, 0.16, 0.36), (9.75, 0.04, 0.22), GOLD)
for i in range(-21, 22):
    x = i * 0.22
    if abs(x) < 0.75:
        continue
    cyl(F, (x, 0.2, 0.34), (x, 0.7, 0.34), 0.055, 0.055, 8, WOOD, cap=False)
box(F, (0, 0.45, 0.35), (1.3, 0.5, 0.03), LACQ)
gear(F, frame_m((0, 0.45, 0.39), (0, 0, 1)), 0.22, 16, 0.04, GOLD, BRASS)
sphere(F, (0, 0.45, 0.41), 0.06, AMBERG, 10, 6)
for s in (-1, 1):
    box(F, (s * 0.63, 0.45, 0.37), (0.03, 0.5, 0.04), GOLD)
# rose pedestal tying molding to base
box(F, (0, 1.08, -0.05), (1.9, 0.36, 0.3), WOOD)
box(F, (0, 1.24, 0.1), (1.9, 0.04, 0.04), GOLD)
for s in (-1, 1):
    torus(F, frame_m((s * 0.6, 1.08, 0.11), (0, 0, 1)), 0.1, 0.025, 20, 5, GOLD)
    sphere(F, (s * 0.6, 1.08, 0.12), 0.045, AMBERG, 8, 5)

# ================================================================ PTEROSAUR
R0 = Vector((0, 4.05, 1.3))
P = Geo("Pterosaur", R0)
def r(x, y, z):
    return R0 + Vector((x, y, z))
ellipsoid(P, frame_m(r(0, 0, 0), (0, 0, 1)), 0.25, 0.27, 0.72, BRASS, 20, 12)
for k, z in enumerate((-0.38, -0.2, -0.02, 0.16, 0.34)):
    ez = math.sqrt(max(0.0, 1 - (z / 0.72) ** 2))
    torus(P, frame_m(r(0, 0, z), (0, 0, 1)), 0.255 * ez + 0.02, 0.026, 24, 6, BONE, sx=1.0)
for i in range(9):
    z = -0.55 + i * 0.14
    ez = math.sqrt(max(0.0, 1 - (z / 0.72) ** 2))
    box(P, r(0, 0.27 * ez + 0.03, z), (0.04, 0.09, 0.09), BONE, M=Matrix.Rotation(0.6, 4, 'X'))
gear(P, frame_m(r(0, -0.27, 0.0), (0, -1, 0)), 0.17, 16, 0.04, GOLD, BRONZE)
sphere(P, r(0, -0.3, 0.0), 0.04, AMBERG, 8, 5)
for s in (-1, 1):
    ellipsoid(P, frame_m(r(s * 0.2, 0.02, -0.05), (s, 0, 0)), 0.14, 0.3, 0.035, MEMB, 14, 6)
    gear(P, frame_m(r(s * 0.25, 0.12, 0.35), (s, 0, 0)), 0.13, 12, 0.04, GOLD, BRASS)
    # hind limbs trailing in flight
    leg = [r(s * 0.15, -0.14, -0.42), r(s * 0.27, -0.26, -0.75), r(s * 0.24, -0.27, -1.08)]
    tube(P, leg, [0.05, 0.04, 0.03], 8, BONE)
    sphere(P, leg[1], 0.055, BRASS, 10, 6)
    for c in (-0.06, 0, 0.06):
        cyl(P, leg[2], leg[2] + Vector((s * 0.03 + c, -0.04, -0.14)), 0.018, 0.004, 5, BRASS)
neck = catmull([r(0, 0.08, 0.6), r(0, 0.2, 0.82), r(0, 0.3, 1.05)], 6)
tube(P, neck, [0.11 - 0.03 * i / (len(neck) - 1) for i in range(len(neck))], 12, BRASS)
for i in range(1, len(neck) - 1, 2):
    T_ = (neck[i + 1] - neck[i - 1]).normalized()
    torus(P, frame_m(neck[i], T_), 0.105 - 0.03 * i / len(neck), 0.022, 16, 5, BONE)
tail = catmull([r(0, 0.0, -0.66), r(0, 0.04, -0.85), r(0, 0.1, -1.08)], 4)
tube(P, tail, [0.07 - 0.06 * i / (len(tail) - 1) for i in range(len(tail))], 8, BONE)

# Head pivot
H0 = r(0, 0.3, 1.05)
Hd = Geo("Head", H0, P)
def h(x, y, z):
    return H0 + Vector((x, y, z))
ellipsoid(Hd, frame_m(h(0, 0.03, 0.12), (0, -0.17, 1)), 0.12, 0.14, 0.27, BRASS, 16, 10)
cv = [h(0, 0.1, 0.05), h(0, 0.55, -0.38), h(0, 0.47, -0.5), h(0, 0.04, -0.1)]
crest_v, crest_uv, crest_f = [], [], []
for xo in (0.025, -0.025):
    for p in cv:
        crest_v.append(p + Vector((xo, 0, 0))); crest_uv.append((p.z, p.y))
crest_f = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
Hd.add(crest_v, crest_f, BONE, crest_uv, False)
tube(Hd, [cv[0], cv[1], cv[2]], [0.02, 0.016, 0.016], 6, GOLD)
ellipsoid(Hd, frame_m(h(0, 0.25, -0.2), (1, 0, 0)), 0.15, 0.05, 0.03, MEMB, 12, 5)
tube(Hd, catmull([h(0, 0.03, 0.3), h(0, -0.03, 0.62), h(0, -0.1, 0.98)], 4), [0.085, 0.06, 0.04, 0.03, 0.02, 0.015, 0.01, 0.006, 0.003][:9], 12, BRASS, sx=0.75)
tube(Hd, catmull([h(0, -0.07, 0.3), h(0, -0.1, 0.6), h(0, -0.13, 0.93)], 4), [0.06, 0.045, 0.034, 0.026, 0.02, 0.014, 0.009, 0.005, 0.003][:9], 10, BONE, sx=0.7)
for s in (-1, 1):
    sphere(Hd, h(s * 0.095, 0.07, 0.2), 0.045, EYE, 12, 8)
    torus(Hd, frame_m(h(s * 0.105, 0.07, 0.2), (s, 0, 0)), 0.05, 0.013, 16, 5, GOLD)
    gear(Hd, frame_m(h(s * 0.11, -0.05, 0.3), (s, 0, 0)), 0.05, 8, 0.02, BRONZE)
    for i in range(5):
        sphere(Hd, h(s * 0.07 * (1 - i * 0.12), 0.02 - i * 0.03, 0.42 + i * 0.12), 0.012, GOLD, 6, 4)

# Wings (separate shoulder pivots)
WINGS = []
for s, nm in ((1, "WingL"), (-1, "WingR")):
    S0 = r(s * 0.24, 0.12, 0.35)
    W = Geo(nm, S0, P)
    WINGS.append(W)
    def w(x, y, z, s=s, S0=S0):
        return S0 + Vector((s * x, y, z))
    bones = [w(0, 0, 0), w(0.75, 0.18, 0.12), w(1.55, 0.3, 0.32), w(2.45, 0.36, 0.18), w(3.3, 0.3, -0.2), w(3.9, 0.22, -0.6), w(4.3, 0.12, -1.0)]
    lead = resample(catmull(bones, 8), 36)
    trail = resample(catmull([w(-0.04, -0.17, -0.85), w(1.0, -0.06, -1.08), w(2.2, 0.04, -1.18), w(3.3, 0.08, -1.18), w(4.27, 0.1, -1.02)], 8), 36)
    def mfn(uu, vv, lead=lead, trail=trail):
        i = min(int(uu * 36), 35); f = uu * 36 - i
        L = lead[i].lerp(lead[i + 1], f); T_ = trail[i].lerp(trail[i + 1], f)
        p = L.lerp(T_, vv)
        p.y -= 0.02 + 0.09 * math.sin(math.pi * vv) * math.sin(math.pi * min(uu * 1.15, 1.0))
        return p
    surface(W, mfn, 36, 7, MEMB)
    # propatagium ahead of the arm
    surface(W, lambda uu, vv: bones[0].lerp(bones[2], uu).lerp(w(0.4 + 1.15 * uu, 0.24, 0.42 + 0.06 * math.sin(math.pi * uu)), vv * math.sin(math.pi * uu) ** 0.5), 10, 2, MEMB)
    # bone spar with brass knuckles, gear joints and pushrod
    spar = resample(catmull(bones, 8), 40)
    tube(W, spar, [0.085 - 0.068 * (i / 40) ** 0.8 for i in range(41)], 10, BONE)
    for j, b in enumerate(bones[1:-1]):
        sphere(W, b, 0.1 - 0.012 * j, BRASS, 12, 8)
        if j < 3:
            gear(W, frame_m(b + Vector((0, 0.0, 0.0)), (0, 1, 0)), 0.17 - 0.03 * j, 12, 0.035, GOLD, BRONZE)
    tube(W, [p + Vector((0, 0.08, 0.02)) for p in resample(catmull(bones[:5], 6), 18)], 0.022, 6, BRASS)
    gear(W, frame_m(w(0.02, 0.0, 0.0), (s, 0, 0)), 0.15, 14, 0.05, BRONZE, GOLD)
    # rivets along the leading spar
    for i in range(2, 38, 2):
        p = spar[i]
        sphere(W, p + Vector((0, 0.07 - 0.04 * i / 40, 0)), 0.018, GOLD, 6, 4)
    # wrist claws
    for c in range(3):
        b = bones[2]
        cyl(W, b, b + Vector((s * (0.05 + 0.04 * c), 0.02, 0.2 + 0.03 * c)), 0.025, 0.004, 6, BONE)
    # radiating ribs: alternating brass and bone, laid on the membrane
    for k in range(10):
        uu = 0.08 + 0.088 * k
        pts = [mfn(min(uu + 0.03 * vv, 1.0), vv) + Vector((0, 0.012, 0)) for vv in (0.0, 0.2, 0.4, 0.6, 0.8, 0.96)]
        tube(W, pts, 0.014, 5, BRASS if k % 2 else BONE, cap=False)
    tube(W, [mfn(i / 36, 0.985) + Vector((0, 0.005, 0)) for i in range(37)], 0.018, 5, GOLD)

# ---------------------------------------------------------------- build objects
root = bpy.data.objects.new("PterosaurExhibit", None)
bpy.context.scene.collection.objects.link(root)
order = list(MATS.keys())
objs = {}
def build(g, parent_obj, parent_origin):
    me = bpy.data.meshes.new(g.name + "Mesh")
    me.from_pydata([to_b(v - g.origin) for v in g.v], [], g.f)
    used = sorted(set(g.fm), key=order.index)
    for mn in used:
        me.materials.append(MATS[mn])
    me.polygons.foreach_set("material_index", [used.index(mn) for mn in g.fm])
    me.polygons.foreach_set("use_smooth", g.fs)
    uvl = me.uv_layers.new(name="UVMap")
    flat = [c for fuv in g.fuv for uv in fuv for c in uv]
    uvl.data.foreach_set("uv", flat)
    me.update()
    ob = bpy.data.objects.new(g.name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = parent_obj
    ob.location = to_b(g.origin - parent_origin)
    objs[g.name] = ob
    return ob

build(F, root, Vector((0, 0, 0)))
pob = build(P, root, Vector((0, 0, 0)))
build(Hd, pob, R0)
for W in WINGS:
    build(W, pob, R0)

# ---------------------------------------------------------------- checks
def bounds(vs):
    xs = [v.x for v in vs]; ys = [v.y for v in vs]; zs = [v.z for v in vs]
    return (min(xs), max(xs)), (min(ys), max(ys)), (min(zs), max(zs))
tri = 0
for ob in objs.values():
    ob.data.calc_loop_triangles(); tri += len(ob.data.loop_triangles)
FLAP = 0.16
fly = list(P.v) + list(Hd.v)
for W in WINGS:
    sgn = 1 if W.name == "WingL" else -1
    for ang in (-FLAP, FLAP):
        Mz = Matrix.Rotation(ang * sgn, 3, 'Z')
        fly += [W.origin + Mz @ (v - W.origin) for v in W.v]
print("INSTALL bounds", bounds(F.v))
print("FLYER bounds (incl. flap extremes)", bounds(fly))
print("PER", {k: len(o.data.loop_triangles) for k, o in objs.items()}); print("TRIANGLES", tri, "MATERIALS", len(MATS))

motion = [
    {"node": "WingL", "kind": "swing", "axis": [0, 0, 1], "speed": 0.9, "amount": FLAP, "phase": 0.0},
    {"node": "WingR", "kind": "swing", "axis": [0, 0, -1], "speed": 0.9, "amount": FLAP, "phase": 0.0},
    {"node": "Pterosaur", "kind": "swing", "axis": [1, 0, 0], "speed": 0.45, "amount": 0.03, "phase": 1.2},
    {"node": "Head", "kind": "swing", "axis": [0, 1, 0], "speed": 0.3, "amount": 0.07, "phase": 0.6},
]
with open(os.path.join(OUT, "exhibit.json"), "w") as fh:
    json.dump(motion, fh, indent=1)

path = os.path.join(OUT, "exhibit.glb")
bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', export_yup=True, use_selection=False,
                          export_apply=False, export_animations=False, export_cameras=False, export_lights=False)
print("GLB bytes", os.path.getsize(path))
