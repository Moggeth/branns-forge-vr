# The Living Museum gateway - deterministic Blender build script.
# Run: blender -b -t 2 --factory-startup --python-exit-code 1 -P src/build_museum.py
# All modelling is authored in GODOT coordinates (X right, Y up, +Z to viewer) and
# converted to Blender (x, -z, y) at object creation. Exported with export_yup=True.
import bpy, bmesh, math, os, json, random
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "output")
os.makedirs(OUT, exist_ok=True)
random.seed(7)
RNG = np.random.default_rng(1213)

def g2b(v):
    return Vector((v[0], -v[2], v[1]))

def b2g(v):
    return Vector((v[0], v[2], -v[1]))

V = Vector
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))

# ---------------------------------------------------------------- parts
PARTS = {}

def part(name, pivot=(0, 0, 0), parent=None):
    if name not in PARTS:
        PARTS[name] = {"pivot": V(pivot), "parent": parent, "geo": {}}
    return PARTS[name]

def add(pname, mat, verts, faces):
    p = PARTS[pname]
    g = p["geo"].setdefault(mat, [[], []])
    o = len(g[0])
    g[0].extend([V(v) for v in verts])
    g[1].extend([tuple(i + o for i in f) for f in faces])

def S(mat):
    n = "Static_" + mat.replace("Museum_", "")
    part(n)
    return n

def add_bm(pname, mat, bm, M=Matrix.Identity(4)):
    verts = [M @ v.co for v in bm.verts]
    idx = {v: i for i, v in enumerate(bm.verts)}
    faces = [tuple(idx[v] for v in f.verts) for f in bm.faces]
    add(pname, mat, verts, faces)
    bm.free()

def box(pname, mat, c, s, bev=0.012, seg=2, rot=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=V(s), verts=bm.verts)
    if bev > 0:
        bmesh.ops.bevel(bm, geom=list(bm.verts) + list(bm.edges), offset=min(bev, min(s) * 0.45),
                        offset_type='OFFSET', segments=seg, profile=0.5, affect='EDGES', clamp_overlap=True)
    M = Matrix.Translation(V(c))
    if rot is not None:
        M = M @ rot
    add_bm(pname, mat, bm, M)

def box2(pname, mat, lo, hi, bev=0.012, seg=2):
    c = [(a + b) / 2 for a, b in zip(lo, hi)]
    s = [abs(b - a) for a, b in zip(lo, hi)]
    box(pname, mat, c, s, bev, seg)

def frames(pts):
    """parallel transport frames along polyline"""
    T = []
    n = len(pts)
    for i in range(n):
        a = pts[max(i - 1, 0)]; b = pts[min(i + 1, n - 1)]
        t = (b - a)
        T.append(t.normalized() if t.length > 1e-9 else V((0, 1, 0)))
    ref = Z if abs(T[0].dot(Z)) < 0.9 else X
    N = [(ref - T[0] * ref.dot(T[0])).normalized()]
    for i in range(1, n):
        nprev = N[-1]
        nn = nprev - T[i] * nprev.dot(T[i])
        if nn.length < 1e-6:
            nn = nprev
        N.append(nn.normalized())
    B = [T[i].cross(N[i]) for i in range(n)]
    return T, N, B

def tube(pname, mat, pts, radii, seg=8, cap=True, flat=1.0, closed=False, up=None):
    pts = [V(p) for p in pts]
    if closed:
        ext = [pts[-1]] + pts + [pts[0]]
        T, N, B = frames(ext)
        T, N, B = T[1:-1], N[1:-1], B[1:-1]
    else:
        T, N, B = frames(pts)
    if up is not None:
        N = []; B = []
        for t in T:
            n = (V(up) - t * V(up).dot(t))
            n = n.normalized() if n.length > 1e-6 else X
            N.append(n); B.append(t.cross(n))
    verts, faces = [], []
    for i, p in enumerate(pts):
        r = radii[i] if hasattr(radii, "__len__") else radii
        for k in range(seg):
            a = 2 * math.pi * k / seg
            verts.append(p + N[i] * (math.cos(a) * r) + B[i] * (math.sin(a) * r * flat))
    n = len(pts)
    rng_ = range(n) if closed else range(n - 1)
    for i in rng_:
        j = (i + 1) % n
        for k in range(seg):
            k2 = (k + 1) % seg
            faces.append((i * seg + k, i * seg + k2, j * seg + k2, j * seg + k))
    if cap and not closed:
        verts.append(pts[0]); c0 = len(verts) - 1
        verts.append(pts[-1]); c1 = len(verts) - 1
        for k in range(seg):
            k2 = (k + 1) % seg
            faces.append((c0, k2, k))
            faces.append((c1, (n - 1) * seg + k, (n - 1) * seg + k2))
    add(pname, mat, verts, faces)

def lathe(pname, mat, prof, seg, M):
    """prof: list of (r, y) from bottom pole to top pole; revolved around local Y"""
    verts, faces = [], []
    rows = []
    for (r, y) in prof:
        if r < 1e-6:
            verts.append(M @ V((0, y, 0))); rows.append([len(verts) - 1] * seg)
        else:
            row = []
            for k in range(seg):
                a = 2 * math.pi * k / seg
                verts.append(M @ V((math.cos(a) * r, y, -math.sin(a) * r))); row.append(len(verts) - 1)
            rows.append(row)
    for i in range(len(rows) - 1):
        r0, r1 = rows[i], rows[i + 1]
        for k in range(seg):
            k2 = (k + 1) % seg
            f = [r0[k], r0[k2], r1[k2], r1[k]]
            ff = []
            for x in f:
                if x not in ff:
                    ff.append(x)
            if len(ff) >= 3:
                faces.append(tuple(ff))
    add(pname, mat, verts, faces)

def orient(origin, fwd, upv):
    """matrix whose local Y = upv, local Z = fwd"""
    f = V(fwd).normalized(); u = V(upv)
    u = (u - f * u.dot(f)).normalized()
    r = u.cross(f)
    M = Matrix(((r.x, u.x, f.x, origin[0]), (r.y, u.y, f.y, origin[1]),
                (r.z, u.z, f.z, origin[2]), (0, 0, 0, 1)))
    return M

def sphere(pname, mat, c, r, seg=10, rings=6, scale=(1, 1, 1), M=None):
    prof = [(math.sin(math.pi * i / rings) * r, -math.cos(math.pi * i / rings) * r) for i in range(rings + 1)]
    prof[0] = (0, -r); prof[-1] = (0, r)
    if M is not None:
        MM = M @ Matrix.Diagonal(V(scale)).to_4x4()
    else:
        MM = Matrix.Translation(V(c)) @ Matrix.Diagonal(V(scale)).to_4x4()
    lathe(pname, mat, prof, seg, MM)

def ammonite(pname, mat, M, R1, turns=3.3, per_turn=30, ring=9, rib_mat=None):
    """log-spiral shell in local XY plane facing local +Z"""
    b = math.log(2.0) / (2 * math.pi)
    th_max = turns * 2 * math.pi
    n = int(turns * per_turn)
    pts, rad = [], []
    for i in range(n + 1):
        th = th_max * i / n
        R = R1 * math.exp(b * (th - th_max))
        rib = 1.0 + 0.10 * max(0.0, math.sin(th * 7.0)) ** 3
        pts.append(M @ V((R * math.cos(th), R * math.sin(th), 0)))
        rad.append(R * 0.355 * rib)
    tube(pname, mat, pts, rad, seg=ring, cap=True, flat=0.62, up=(M.to_3x3() @ Z))
    # keel / boss
    sphere(pname, rib_mat or mat, None, R1 * 0.12, seg=8, rings=4, scale=(1, 1, 0.5),
           M=M @ Matrix.Translation(V((0, 0, 0.0))) @ Matrix.Rotation(math.pi / 2, 4, 'X'))

def catmull(ctrl, n):
    ctrl = [V(c) for c in ctrl]
    pts = []
    P = [ctrl[0]] + ctrl + [ctrl[-1]]
    segs = len(ctrl) - 1
    for i in range(n + 1):
        t = i / n * segs
        k = min(int(t), segs - 1); u = t - k
        p0, p1, p2, p3 = P[k], P[k + 1], P[k + 2], P[k + 3]
        pts.append(0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (-p0 + 3 * p1 - 3 * p2 + p3) * u ** 3))
    return pts

# ---------------------------------------------------------------- materials / textures
def tile_noise(n, f, rng):
    g = rng.random((f, f)).astype(np.float32)
    c = np.arange(n) * f / n
    i0 = np.floor(c).astype(int); t = c - i0; t = t * t * (3 - 2 * t)
    i1 = (i0 + 1) % f; i0 = i0 % f
    a = g[i0][:, i0]; b_ = g[i0][:, i1]; c_ = g[i1][:, i0]; d = g[i1][:, i1]
    tx = t[None, :]; ty = t[:, None]
    return (a * (1 - tx) + b_ * tx) * (1 - ty) + (c_ * (1 - tx) + d * tx) * ty

def fbm(n, base, octaves, rng, gain=0.5):
    s = np.zeros((n, n), np.float32); amp = 1.0; tot = 0
    for o in range(octaves):
        s += tile_noise(n, base * 2 ** o, rng) * amp; tot += amp; amp *= gain
    return s / tot

def lerp(a, b, t):
    t = t[..., None]
    return np.array(a, np.float32) * (1 - t) + np.array(b, np.float32) * t

def make_image(name, rgb, noncolor=False):
    n = rgb.shape[0]
    img = bpy.data.images.new(name, n, n, alpha=False)
    if noncolor:
        img.colorspace_settings.name = 'Non-Color'
    px = np.ones((n, n, 4), np.float32)
    px[..., :3] = np.clip(rgb, 0, 1)
    img.pixels.foreach_set(px.ravel())
    img.file_format = 'PNG'
    try:
        img.pack()
    except Exception:
        pass
    return img

def normal_from_height(h, strength):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * strength
    nz = np.ones_like(h)
    l = np.sqrt(dx * dx + dy * dy + 1)
    return np.stack([(-dx / l) * 0.5 + 0.5, (-dy / l) * 0.5 + 0.5, (nz / l) * 0.5 + 0.5], -1)

def gen_textures():
    T = {}
    n = 512
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) / n
    # atlas teal / jade marble
    w = fbm(n, 4, 6, RNG)
    w2 = fbm(n, 3, 5, RNG)
    v = np.abs(np.sin((xx * 2 + yy * 1 + w * 3.2) * math.pi * 2))
    vein = (1 - v) ** 14
    v2 = np.abs(np.sin((xx * 1 - yy * 3 + w2 * 4.0) * math.pi * 3))
    vein2 = (1 - v2) ** 30
    col = lerp((0.035, 0.17, 0.165), (0.12, 0.36, 0.27), np.clip(w2 * 1.6 - 0.3, 0, 1))
    col = col * (0.85 + 0.3 * w[..., None])
    col = col * (1 - vein[..., None] * 0.75) + np.array((0.82, 0.74, 0.55)) * vein[..., None] * 0.75
    col = col * (1 - vein2[..., None] * 0.6) + np.array((0.62, 0.48, 0.2)) * vein2[..., None] * 0.6
    T["marble"] = make_image("TX_Museum_AtlasMarble", col)
    T["marble_n"] = make_image("TX_Museum_AtlasMarble_N", normal_from_height(vein * 0.6 + w * 0.2, 2.0), True)
    # mahogany
    wn = fbm(n, 4, 5, RNG)
    gr = np.sin((xx * 22 + wn * 6 + fbm(n, 2, 3, RNG) * 3) * math.pi * 2) * 0.5 + 0.5
    fine = fbm(n, 64, 2, RNG)
    col = lerp((0.16, 0.04, 0.025), (0.42, 0.13, 0.06), gr ** 1.5 * 0.8 + fine * 0.2)
    T["wood"] = make_image("TX_Museum_Mahogany", col)
    T["wood_n"] = make_image("TX_Museum_Mahogany_N", normal_from_height(gr * 0.4 + fine * 0.6, 1.5), True)
    # ivory bone
    m1 = fbm(n, 5, 6, RNG); m2 = fbm(n, 24, 3, RNG)
    cr = np.abs(fbm(n, 6, 5, RNG) - 0.5)
    crack = np.clip(1 - cr * 40, 0, 1) ** 2
    col = lerp((0.62, 0.50, 0.33), (0.90, 0.82, 0.62), np.clip(m1 * 1.8 - 0.4, 0, 1))
    col = col * (0.92 + 0.12 * m2[..., None])
    col = col * (1 - crack[..., None] * 0.45)
    T["bone"] = make_image("TX_Museum_FossilIvory", col)
    T["bone_n"] = make_image("TX_Museum_FossilIvory_N", normal_from_height(m2 * 0.5 - crack * 0.4 + m1 * 0.4, 2.5), True)
    # ebony-green nameplate stone
    e = fbm(n, 6, 5, RNG)
    ev = (1 - np.abs(np.sin((xx * 3 + e * 3) * math.pi * 2))) ** 20
    col = lerp((0.018, 0.035, 0.03), (0.05, 0.08, 0.065), e) + ev[..., None] * np.array((0.12, 0.10, 0.05))
    T["ebony"] = make_image("TX_Museum_NameplateStone", col)
    return T

def make_mat(name, base, rough=0.5, metal=0.0, tex=None, ntex=None, emis=None, estr=0.0, nstr=0.6):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*base, 1)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if tex is not None:
        tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = tex
        nt.links.new(tn.outputs["Color"], bsdf.inputs["Base Color"])
    if ntex is not None:
        tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = ntex
        nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = nstr
        nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    if emis is not None:
        bsdf.inputs["Emission Color"].default_value = (*emis, 1)
        bsdf.inputs["Emission Strength"].default_value = estr
    return m

# ---------------------------------------------------------------- material names
M_MARBLE = "Museum_AtlasMarble"
M_WOOD = "Museum_MahoganyCabinet"
M_BRASS = "Museum_AgedBrass"
M_GOLD = "Museum_GoldClasp"
M_BONE = "Museum_FossilIvory"
M_JADE = "Museum_JadeInlay"
M_EBONY = "Museum_NameplateStone"
M_SHELL = "Museum_AmmoniteNacre"
M_AMBER = "Museum_AmberGlow"
M_RIM = "Museum_RimGlow"
UVSCALE = {M_MARBLE: 1.1, M_WOOD: 1.4, M_BONE: 1.6, M_EBONY: 0.9}

# ================================================================= ARCHIVOLT
HOLE_R, SPRING = 0.84, 1.94

def rim_path(n_leg=8, n_arc=40):
    pts, nrm = [], []
    for i in range(n_leg + 1):
        pts.append(V((-HOLE_R, SPRING * i / n_leg, 0))); nrm.append(V((-1, 0, 0)))
    for i in range(1, n_arc):
        a = math.pi - math.pi * i / n_arc
        pts.append(V((HOLE_R * math.cos(a), SPRING + HOLE_R * math.sin(a), 0)))
        nrm.append(V((math.cos(a), math.sin(a), 0)))
    for i in range(n_leg + 1):
        pts.append(V((HOLE_R, SPRING * (1 - i / n_leg), 0))); nrm.append(V((1, 0, 0)))
    return pts, nrm

def sweep(pname, mat, pts, nrm, prof, cap=True):
    verts, faces = [], []
    m = len(prof)
    for p, n in zip(pts, nrm):
        for (d, z) in prof:
            verts.append(p + n * d + Z * z)
    for i in range(len(pts) - 1):
        for k in range(m):
            k2 = (k + 1) % m
            faces.append((i * m + k, i * m + k2, (i + 1) * m + k2, (i + 1) * m + k))
    if cap:
        faces.append(tuple(range(m))[::-1])
        L = (len(pts) - 1) * m
        faces.append(tuple(L + k for k in range(m)))
    add(pname, mat, verts, faces)

def build_archivolt():
    pts, nrm = rim_path()
    # stepped marble archivolt, closed profile (d outward, z depth)
    prof = [(0.0, -0.30), (0.0, 0.25), (0.035, 0.25), (0.05, 0.30), (0.09, 0.30), (0.10, 0.33),
            (0.15, 0.33), (0.165, 0.36), (0.195, 0.36), (0.21, 0.32), (0.21, -0.32), (0.18, -0.36),
            (0.04, -0.36), (0.01, -0.33)]
    sweep(S(M_MARBLE), M_MARBLE, pts, nrm, prof)
    # luminous contoured inner trim (hugs rim, 1 cm max intrusion)
    trim = [(-0.01, 0.255), (-0.01, 0.30), (0.0, 0.33), (0.02, 0.345), (0.04, 0.33), (0.045, 0.30), (0.04, 0.255)]
    sweep(S(M_RIM), M_RIM, pts, nrm, trim)
    # brass fillet bead in the step
    tube(S(M_BRASS), M_BRASS, [p + n * 0.095 + Z * 0.335 for p, n in zip(pts, nrm)], 0.014, seg=6)
    # back luminous-free brass fillet
    tube(S(M_BRASS), M_BRASS, [p + n * 0.10 + Z * -0.36 for p, n in zip(pts, nrm)], 0.012, seg=6)
    # ivory vertebral bead pattern along outer front edge, alternating jade pips
    L = 0.0; acc = []
    for i in range(1, len(pts)):
        L += (pts[i] - pts[i - 1]).length
    step = 0.115; cur = 0.06; s = 0.0; i = 1; k = 0
    while i < len(pts):
        seglen = (pts[i] - pts[i - 1]).length
        while cur <= s + seglen and cur < L - 0.05:
            t = (cur - s) / seglen
            p = pts[i - 1].lerp(pts[i], t); n = nrm[i - 1].lerp(nrm[i], t).normalized()
            tang = (pts[i] - pts[i - 1]).normalized()
            c = p + n * 0.18 + Z * 0.365
            if p.y > 0.25:
                Mo = orient(c, Z, tang)
                if k % 2 == 0:
                    sphere(S(M_BONE), M_BONE, None, 0.03, seg=8, rings=5, scale=(0.9, 1.5, 0.8), M=Mo)
                else:
                    sphere(S(M_JADE), M_JADE, None, 0.016, seg=6, rings=4, scale=(1, 1, 0.8), M=Mo)
            k += 1
            cur += step
        s += seglen; i += 1
    # jade plinths and capitals at both legs
    for sx in (-1, 1):
        box2(S(M_JADE), M_JADE, (sx * 0.845, 0.0, -0.40), (sx * 1.07, 0.24, 0.42), 0.02)
        box2(S(M_BRASS), M_BRASS, (sx * 0.845, 0.24, -0.38), (sx * 1.06, 0.27, 0.40), 0.008)
        box2(S(M_JADE), M_JADE, (sx * 0.845, 1.80, -0.40), (sx * 1.08, 1.95, 0.42), 0.025)
        box2(S(M_BRASS), M_BRASS, (sx * 0.845, 1.77, -0.39), (sx * 1.07, 1.80, 0.41), 0.008)

# ================================================================= CABINETS
DRAWERS_ANIM = {("L", 0, 3): 0.10, ("L", 1, 1): 0.07, ("R", 1, 3): 0.09, ("R", 0, 0): 0.06}

def drawer_geo(pname, cx, cy, zf, sgn, anim):
    w, h = 0.245, 0.27
    box(pname, M_WOOD, (cx, cy, zf + sgn * 0.017), (w, h, 0.034), 0.008, 2)
    # raised fielded panel
    box(pname, M_WOOD, (cx, cy - 0.01, zf + sgn * 0.038), (w - 0.06, h - 0.09, 0.012), 0.006, 1)
    if anim:
        box(pname, M_WOOD, (cx, cy, zf - sgn * 0.14), (w - 0.03, h - 0.03, 0.28), 0.005, 1)
    # brass bail pull
    pts = [V((cx + math.cos(a) * 0.055, cy - 0.06 - math.sin(a) * 0.02, zf + sgn * (0.05 + math.sin(a) * 0.022)))
           for a in np.linspace(0, math.pi, 9)]
    tube(pname, M_BRASS, pts, 0.006, seg=6)
    for ex in (-0.055, 0.055):
        sphere(pname, M_BRASS, (cx + ex, cy - 0.06, zf + sgn * 0.048), 0.012, seg=6, rings=4)
    # gold label clasp frame (blank)
    box(pname, M_GOLD, (cx, cy + 0.07, zf + sgn * 0.047), (0.085, 0.04, 0.006), 0.003, 1)
    box(pname, M_EBONY, (cx, cy + 0.07, zf + sgn * 0.0505), (0.068, 0.026, 0.004), 0.001, 1)

def build_cabinets():
    for side, sx in (("L", -1), ("R", 1)):
        x0, x1 = 1.07, 1.58
        lo = lambda a, b: (min(sx * a, sx * b), max(sx * a, sx * b))
        xa, xb = lo(x0, x1)
        # marble plinth
        pa, pb = lo(1.05, 1.62)
        box2(S(M_MARBLE), M_MARBLE, (pa, 0.0, -0.50), (pb, 0.13, 0.64), 0.025, 2)
        box2(S(M_BRASS), M_BRASS, (pa + 0.01, 0.13, -0.48), (pb - 0.01, 0.15, 0.62), 0.006, 1)
        # mahogany carcass
        box2(S(M_WOOD), M_WOOD, (xa, 0.15, -0.44), (xb, 1.70, 0.56), 0.02, 2)
        # corner pilasters
        for zz in (0.56, -0.44):
            for xx in (x0, x1):
                box(S(M_WOOD), M_WOOD, (sx * xx, 0.92, zz), (0.045, 1.54, 0.045), 0.012, 2)
                box(S(M_BRASS), M_BRASS, (sx * xx, 0.20, zz), (0.055, 0.05, 0.055), 0.01, 1)
                box(S(M_BRASS), M_BRASS, (sx * xx, 1.64, zz), (0.055, 0.05, 0.055), 0.01, 1)
        # cornice + marble top
        box2(S(M_WOOD), M_WOOD, (pa + 0.005, 1.70, -0.47), (pb - 0.005, 1.76, 0.60), 0.02, 2)
        box2(S(M_MARBLE), M_MARBLE, (pa, 1.76, -0.50), (pb, 1.84, 0.63), 0.022, 2)
        # drawers front (animated subset) and back
        for zf, sgn, face in ((0.56, 1, "F"), (-0.44, -1, "B")):
            for col in range(2):
                for row in range(5):
                    cx = sx * (x0 + 0.02 + 0.125 + col * 0.25) if True else 0
                    cx = sx * (1.075 + 0.1275 + col * 0.25)
                    cy = 0.32 + row * 0.29
                    key = (side, col, row)
                    if face == "F" and key in DRAWERS_ANIM:
                        nm = "Drawer_%s%d%d" % (side, col, row)
                        part(nm, (cx, cy, zf), "Museum_Gateway")
                        drawer_geo(nm, cx, cy, zf, sgn, True)
                    elif face == "F":
                        drawer_geo_static(cx, cy, zf, sgn)
                    else:
                        box(S(M_WOOD), M_WOOD, (cx, cy, zf + sgn * 0.017), (0.245, 0.27, 0.034), 0.008, 1)
                        box(S(M_GOLD), M_GOLD, (cx, cy + 0.07, zf + sgn * 0.037), (0.07, 0.03, 0.006), 0.002, 1)
        # framed specimen on outer side face
        fx = sx * 1.565
        Mf = orient((fx, 1.05, 0.06), V((sx, 0, 0)), Y)
        for (a, b, c_, d) in ((-0.2, 0.25, 0.2, 0.3), ):
            pass
        frame_specimen(Mf, 0.42, 0.56)
        Mf2 = orient((sx * 1.33, 0.95, -0.44), V((0, 0, -1)), Y)

def drawer_geo_static(cx, cy, zf, sgn):
    w, h = 0.245, 0.27
    box(S(M_WOOD), M_WOOD, (cx, cy, zf + sgn * 0.017), (w, h, 0.034), 0.008, 2)
    box(S(M_WOOD), M_WOOD, (cx, cy - 0.01, zf + sgn * 0.038), (w - 0.06, h - 0.09, 0.012), 0.006, 1)
    pts = [V((cx + math.cos(a) * 0.055, cy - 0.06 - math.sin(a) * 0.02, zf + sgn * (0.05 + math.sin(a) * 0.022)))
           for a in np.linspace(0, math.pi, 6)]
    tube(S(M_BRASS), M_BRASS, pts, 0.006, seg=6)
    for ex in (-0.055, 0.055):
        sphere(S(M_BRASS), M_BRASS, (cx + ex, cy - 0.06, zf + sgn * 0.048), 0.012, seg=6, rings=4)
    box(S(M_GOLD), M_GOLD, (cx, cy + 0.07, zf + sgn * 0.047), (0.085, 0.04, 0.006), 0.003, 1)
    box(S(M_EBONY), M_EBONY, (cx, cy + 0.07, zf + sgn * 0.0505), (0.068, 0.026, 0.004), 0.001, 1)

def frame_specimen(M, w, h):
    """brass frame with jade backing and an embedded ammonite + fern spiral; local +Z out"""
    def loc(x, y, z):
        return M @ V((x, y, z))
    # backing
    lo = (-w / 2, -h / 2, 0.0); hi = (w / 2, h / 2, 0.012)
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=V((w, h, 0.012)), verts=bm.verts)
    bmesh.ops.translate(bm, vec=V((0, 0, 0.006)), verts=bm.verts)
    add_bm(S(M_JADE), M_JADE, bm, M)
    # frame bars
    for (cx, cy, sw, sh) in ((0, h / 2, w + 0.04, 0.035), (0, -h / 2, w + 0.04, 0.035),
                             (w / 2, 0, 0.035, h), (-w / 2, 0, 0.035, h)):
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=V((sw, sh, 0.024)), verts=bm.verts)
        bmesh.ops.bevel(bm, geom=list(bm.verts) + list(bm.edges), offset=0.006, offset_type='OFFSET', segments=2,
                        profile=0.5, affect='EDGES', clamp_overlap=True)
        bmesh.ops.translate(bm, vec=V((cx, cy, 0.012)), verts=bm.verts)
        add_bm(S(M_BRASS), M_BRASS, bm, M)
    for cx in (-w / 2, w / 2):
        for cy in (-h / 2, h / 2):
            sphere(S(M_GOLD), M_GOLD, loc(cx, cy, 0.026), 0.012, seg=6, rings=4)
    ammonite(S(M_SHELL), M_SHELL, M @ Matrix.Translation(V((0, 0.06, 0.018))), w * 0.24, turns=3.0, per_turn=22, ring=7)
    # fossil fern frond (ivory relief)
    stem = [loc(0.0 + 0.03 * math.sin(t * 2), -h / 2 + 0.05 + t * 0.16, 0.016) for t in np.linspace(0, 1, 6)]
    tube(S(M_BONE), M_BONE, stem, [0.006, 0.006, 0.005, 0.004, 0.003, 0.002], seg=5, flat=0.6)

# ================================================================= NAMEPLATE
def build_nameplate():
    # reveal: stepped mahogany surround + keystone core reaching back to the skull mount
    box2(S(M_WOOD), M_WOOD, (-1.0, 2.82, 0.22), (1.0, 3.27, 0.45), 0.03, 3)
    box2(S(M_WOOD), M_WOOD, (-0.55, 2.86, -0.30), (0.55, 3.34, 0.25), 0.03, 2)
    box2(S(M_MARBLE), M_MARBLE, (-1.04, 3.24, 0.18), (1.04, 3.32, 0.48), 0.02, 2)
    # dark stone plate, front plane exactly z=0.54
    box2(S(M_EBONY), M_EBONY, (-0.90, 2.85, 0.44), (0.90, 3.14, 0.54), 0.004, 1)
    # brass frame outside writing area (x +/-0.76, y 2.90..3.09)
    for (lo, hi) in (((-0.92, 3.105, 0.44), (0.92, 3.16, 0.565)), ((-0.92, 2.83, 0.44), (0.92, 2.885, 0.565)),
                     ((0.785, 2.83, 0.44), (0.92, 3.16, 0.565)), ((-0.92, 2.83, 0.44), (-0.785, 3.16, 0.565))):
        box2(S(M_BRASS), M_BRASS, lo, hi, 0.01, 2)
    for cx in (-0.85, 0.85):
        for cy in (2.857, 3.132):
            sphere(S(M_GOLD), M_GOLD, (cx, cy, 0.57), 0.013, seg=8, rings=4)
    # ammonite rosettes on the plate ends
    for sx in (-1, 1):
        M = Matrix.Translation(V((sx * 0.955, 2.995, 0.5))) @ Matrix.Diagonal(V((-sx, 1, 1))).to_4x4()
        ammonite(S(M_SHELL), M_SHELL, Matrix.Translation(V((sx * 0.955, 2.995, 0.50))) @ Matrix.Rotation(sx * 0.6, 4, 'Z'),
                 0.075, turns=3.0, per_turn=24, ring=7)
        sphere(S(M_AMBER), M_AMBER, (sx * 0.955, 2.995, 0.505), 0.016, seg=8, rings=4)

# ================================================================= SKULL
SK_X0, SK_X1 = -0.95, 1.56
HINGE = V((-0.80, 3.43, 0.0))

def sk_top(s):
    return 3.80 + 0.60 * (1 - s) ** 1.4 + 0.06 * math.exp(-((s - 0.29) / 0.05) ** 2) + 0.015 * math.sin(s * 40) * s
def sk_bot(s):
    return 3.515 - 0.035 * math.sin(math.pi * s * 0.9) - 0.09 * math.exp(-(s / 0.07) ** 2)
def sk_w(s):
    return 0.075 + 0.285 * (1 - s) ** 0.9

def loft(sections, ring):
    verts, faces = [], []
    for sec in sections:
        verts.extend(sec)
    n = len(sections)
    for i in range(n - 1):
        for k in range(ring):
            k2 = (k + 1) % ring
            faces.append((i * ring + k, i * ring + k2, (i + 1) * ring + k2, (i + 1) * ring + k))
    c0 = sum(sections[0], V()) / ring; c1 = sum(sections[-1], V()) / ring
    verts.append(c0); verts.append(c1)
    a, b = len(verts) - 2, len(verts) - 1
    for k in range(ring):
        k2 = (k + 1) % ring
        faces.append((a, k2, k))
        faces.append((b, (n - 1) * ring + k, (n - 1) * ring + k2))
    return verts, faces

def ring_section(x, yt, yb, w, ring, topnarrow=0.3, endf=1.0):
    cy = (yt + yb) / 2; hy = (yt - yb) / 2 * endf; w *= endf
    out = []
    for k in range(ring):
        a = 2 * math.pi * k / ring
        sa, ca = math.sin(a), math.cos(a)
        sy = math.copysign(abs(sa) ** 0.75, sa)
        sz = math.copysign(abs(ca) ** 0.8, ca)
        out.append(V((x, cy + hy * sy, w * sz * (1 - topnarrow * max(0, sa)))))
    return out

def endfac(s):
    f = 1.0
    if s < 0.05:
        f = math.sqrt(max(0.0, 1 - ((0.05 - s) / 0.055) ** 2))
    if s > 0.93:
        f = math.sqrt(max(0.0, 1 - ((s - 0.93) / 0.075) ** 2))
    return max(f, 0.12)

def blender_boolean(verts, faces, cutters):
    """verts in godot coords; cutters list of (verts, faces) godot; returns new godot verts, faces"""
    me = bpy.data.meshes.new("tmp_skull"); me.from_pydata([g2b(v) for v in verts], [], faces)
    ob = bpy.data.objects.new("tmp_skull", me); bpy.context.scene.collection.objects.link(ob)
    cv, cf = [], []
    for (vv, ff) in cutters:
        o = len(cv); cv.extend([g2b(v) for v in vv]); cf.extend([tuple(i + o for i in f) for f in ff])
    me2 = bpy.data.meshes.new("tmp_cut"); me2.from_pydata(cv, [], cf)
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    bm = bmesh.new(); bm.from_mesh(me2); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me2); bm.free()
    cob = bpy.data.objects.new("tmp_cut", me2); bpy.context.scene.collection.objects.link(cob)
    mod = ob.modifiers.new("cut", 'BOOLEAN'); mod.operation = 'DIFFERENCE'; mod.object = cob; mod.solver = 'EXACT'
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg); m = ev.to_mesh()
    nv = [b2g(v.co) for v in m.vertices]; nf = [tuple(p.vertices) for p in m.polygons]
    ev.to_mesh_clear()
    bpy.data.objects.remove(ob); bpy.data.objects.remove(cob)
    return nv, nf

def ell_prism(cx, cy, rx, ry, z0=-0.7, z1=0.7, seg=18, tilt=0.0):
    vv, ff = [], []
    for k in range(seg):
        a = 2 * math.pi * k / seg
        x = rx * math.cos(a); y = ry * math.sin(a)
        xr = x * math.cos(tilt) - y * math.sin(tilt); yr = x * math.sin(tilt) + y * math.cos(tilt)
        vv.append(V((cx + xr, cy + yr, z0))); vv.append(V((cx + xr, cy + yr, z1)))
    for k in range(seg):
        k2 = (k + 1) % seg
        ff.append((2 * k, 2 * k2, 2 * k2 + 1, 2 * k + 1))
    ff.append(tuple(2 * k for k in range(seg))[::-1]); ff.append(tuple(2 * k + 1 for k in range(seg)))
    return vv, ff

def tooth(pname, root, length, down, back, r):
    d = -1 if down else 1
    pts = [root + V((-back * (t ** 2) * length, d * t * length, 0)) for t in (0.0, 0.35, 0.7, 1.0)]
    tube(pname, M_BONE, pts, [r, r * 0.85, r * 0.5, r * 0.08], seg=6, cap=True, flat=0.75)

def build_skull():
    ring = 18; N = 34
    secs = []
    for i in range(N + 1):
        s = i / N
        x = SK_X0 + (SK_X1 - SK_X0) * s
        secs.append(ring_section(x, sk_top(s), sk_bot(s), sk_w(s), ring, 0.35, endfac(s)))
    vv, ff = loft(secs, ring)
    cutters = [ell_prism(-0.38, 4.02, 0.105, 0.13, tilt=0.3), ell_prism(-0.72, 3.88, 0.085, 0.19, tilt=-0.15),
               ell_prism(0.12, 3.79, 0.30, 0.115, tilt=0.12), ell_prism(1.30, 3.70, 0.075, 0.035, tilt=0.2),
               ell_prism(-0.60, 3.60, 0.08, 0.05, tilt=0.4)]
    try:
        vv, ff = blender_boolean(vv, ff, cutters)
    except Exception as e:
        print("boolean failed", e)
    add(S(M_BONE), M_BONE, vv, ff)
    # brow horn bosses, nasal rugosity
    sphere(S(M_BONE), M_BONE, (-0.36, 4.17, 0.0), 0.075, seg=10, rings=6, scale=(1.4, 0.9, 2.6))
    for i, s in enumerate(np.linspace(0.45, 0.88, 6)):
        x = SK_X0 + (SK_X1 - SK_X0) * s
        sphere(S(M_BONE), M_BONE, (x, sk_top(s) - 0.005, 0.0), 0.035, seg=8, rings=4, scale=(1.3, 0.6, 1.4))
    # glowing amber eye (relic) floating in the orbit
    sphere(S(M_AMBER), M_AMBER, (-0.38, 4.02, 0.0), 0.07, seg=12, rings=8, scale=(1, 1, 2.8))
    # upper teeth (static)
    for side in (-1, 1):
        for j, s in enumerate(np.linspace(0.16, 0.95, 13)):
            x = SK_X0 + (SK_X1 - SK_X0) * s
            L = 0.07 + 0.10 * math.sin(math.pi * min(1, (s - 0.08) / 0.8)) + 0.012 * ((j * 7) % 3)
            tooth(S(M_BONE), V((x, sk_bot(s) + 0.02, side * sk_w(s) * 0.72 * endfac(s))), L, True, 0.25, 0.022)
    # mandible (articulated)
    jp = part("Jaw_Mandible", tuple(HINGE), "Museum_Gateway")
    mx0, mx1 = -0.93, 1.44
    def mt(s): return 3.475 - 0.02 * s
    def mb(s): return mt(s) - (0.085 + 0.17 * (1 - s) ** 1.2 + 0.06 * math.exp(-((s - 0.18) / 0.1) ** 2))
    def mw(s): return 0.055 + 0.165 * (1 - s) ** 0.8
    secs = []
    Nm = 26; ringm = 14
    for i in range(Nm + 1):
        s = i / Nm
        x = mx0 + (mx1 - mx0) * s
        secs.append(ring_section(x, mt(s), mb(s), mw(s), ringm, 0.1, endfac(s)))
    vv, ff = loft(secs, ringm)
    try:
        vv, ff = blender_boolean(vv, ff, [ell_prism(-0.42, 3.34, 0.13, 0.045, tilt=0.05)])
    except Exception as e:
        print("boolean failed", e)
    add("Jaw_Mandible", M_BONE, vv, ff)
    for side in (-1, 1):
        for j, s in enumerate(np.linspace(0.2, 0.93, 12)):
            x = mx0 + (mx1 - mx0) * s
            L = 0.06 + 0.07 * math.sin(math.pi * min(1, (s - 0.12) / 0.8))
            tooth("Jaw_Mandible", V((x, mt(s) - 0.02, side * mw(s) * 0.55 * endfac(s))), L, False, 0.2, 0.018)
    # brass hinge pin
    tube("Jaw_Mandible", M_BRASS, [HINGE + V((0, 0, -0.30)), HINGE + V((0, 0, 0.30))], 0.028, seg=10)

# ================================================================= SPINE + RIBS
COL_C = V((0.0, 2.90, -0.30)); COL_R = 1.33

def column_path(n_leg=8, n_arc=34):
    pts, nrm, tng = [], [], []
    for i in range(n_leg + 1):
        pts.append(V((-COL_R, 1.84 + (2.90 - 1.84) * i / n_leg, -0.30))); nrm.append(V((-1, 0, 0))); tng.append(Y.copy())
    for i in range(1, n_arc):
        a = math.pi - math.pi * i / n_arc
        pts.append(COL_C + V((COL_R * math.cos(a), COL_R * math.sin(a), 0)))
        nrm.append(V((math.cos(a), math.sin(a), 0))); tng.append(V((math.sin(a), -math.cos(a), 0)))
    for i in range(n_leg + 1):
        pts.append(V((COL_R, 2.90 - (2.90 - 1.84) * i / n_leg, -0.30))); nrm.append(V((1, 0, 0))); tng.append(-Y)
    return pts, nrm, tng

def rib_points(C, n, scale):
    out = []
    for u in np.linspace(0, 1, 13):
        p = C + (-n) * (0.24 * scale * u ** 1.3) + n * (0.07 * math.sin(math.pi * u)) \
            + Z * (0.80 * scale * math.sin(u * math.pi / 2)) - Y * (0.12 * u * u)
        out.append(p)
    return out

PENDANT_PIVOTS = {}

def build_spine():
    pts, nrm, tng = column_path()
    # brass museum armature rod
    tube(S(M_BRASS), M_BRASS, [p - nrm[i] * 0.02 for i, p in enumerate(pts)], 0.013, seg=6)
    # resample at fixed spacing
    dense = catmull(pts, 400)
    L = [0.0]
    for i in range(1, len(dense)):
        L.append(L[-1] + (dense[i] - dense[i - 1]).length)
    total = L[-1]
    count = int(total / 0.165)
    j = 0; vi = 0
    rib_side_count = {-1: 0, 1: 0}
    for k in range(count + 1):
        target = 0.05 + k * (total - 0.1) / count
        while j < len(dense) - 2 and L[j + 1] < target:
            j += 1
        p = dense[j]
        t = (dense[j + 1] - dense[j]).normalized()
        n = V((p.x - COL_C.x, p.y - COL_C.y, 0))
        if p.y < 2.9:
            n = V((math.copysign(1, p.x), 0, 0))
        n.normalize()
        hidden = (abs(p.x) < 0.75 and p.y > 3.9)
        scale = 1.0 - 0.25 * (p.y - 1.84) / 2.5
        # centrum
        tube(S(M_BONE), M_BONE, [p - t * 0.06, p - t * 0.02, p + t * 0.02, p + t * 0.06],
             [0.058 * scale, 0.047 * scale, 0.047 * scale, 0.058 * scale], seg=8)
        if not hidden:
            # neural spine, swept back
            q = [p + n * 0.05, p + n * 0.13 * scale - t * 0.03, p + n * (0.17 + 0.03 * (k % 2)) * scale - t * 0.07]
            tube(S(M_BONE), M_BONE, q, [0.03 * scale, 0.02 * scale, 0.008], seg=6, flat=0.45)
            for sz in (-1, 1):
                q = [p, p + Z * sz * 0.07 + n * 0.02, p + Z * sz * 0.12 * scale + n * 0.045]
                tube(S(M_BONE), M_BONE, q, [0.022 * scale, 0.016, 0.007], seg=5, flat=0.7)
        # dark intervertebral spacer (jade disc)
        tube(S(M_JADE), M_JADE, [p + t * 0.07, p + t * 0.095], 0.04 * scale, seg=8)
        # ribs on the lower flanks only
        if 2.6 < p.y < 3.32 and k % 1 == 0:
            side = 1 if p.x > 0 else -1
            idx = rib_side_count[side]; rib_side_count[side] += 1
            sc = 1.0 - 0.08 * idx + (0.06 if (idx + (side > 0)) % 2 else 0.0)
            rp = rib_points(p + Z * 0.0, n, sc)
            tube(S(M_BONE), M_BONE, rp, list(np.linspace(0.036, 0.012, len(rp))), seg=7, flat=0.65)
            tip = rp[-1]
            if p.y > 3.0:
                PENDANT_PIVOTS[side] = tip
    # spine tail curl at right foot: small descending vertebrae chain on cabinet top
    for i in range(5):
        p = V((1.42 - i * 0.0, 1.84 + 0.0, -0.30 + 0.0))

# ================================================================= KINETICS
def build_kinetics():
    # --- left: ammonite gear wheel on a brass stand
    WC = V((-1.30, 2.13, 0.33))
    part("Ammonite_Wheel", tuple(WC), "Museum_Gateway")
    ammonite("Ammonite_Wheel", M_SHELL, Matrix.Translation(WC), 0.205, turns=3.4, per_turn=26, ring=9, rib_mat=M_AMBER)
    # toothed brass rim
    rim = [WC + V((math.cos(a) * 0.225, math.sin(a) * 0.225, 0)) for a in np.linspace(0, 2 * math.pi, 41)[:-1]]
    tube("Ammonite_Wheel", M_BRASS, rim, 0.016, seg=6, closed=True)
    for k in range(24):
        a = 2 * math.pi * k / 24
        box("Ammonite_Wheel", M_BRASS, WC + V((math.cos(a) * 0.245, math.sin(a) * 0.245, 0)), (0.03, 0.022, 0.026), 0.005, 1,
            rot=Matrix.Rotation(a, 4, 'Z'))
    for k in range(3):
        a = 2 * math.pi * k / 3 + 0.4
        tube("Ammonite_Wheel", M_BRASS, [WC + V((math.cos(a) * 0.05, math.sin(a) * 0.05, -0.03)),
                                         WC + V((math.cos(a) * 0.215, math.sin(a) * 0.215, -0.02))], 0.007, seg=5)
    # stand + axle (static)
    tube(S(M_BRASS), M_BRASS, [V((-1.30, 1.84, 0.26)), V((-1.30, 2.13, 0.26))], 0.02, seg=8)
    tube(S(M_BRASS), M_BRASS, [V((-1.30, 2.13, 0.22)), V((-1.30, 2.13, 0.36))], 0.018, seg=8)
    lathe(S(M_BRASS), M_BRASS, [(0, 0), (0.09, 0), (0.08, 0.025), (0.035, 0.05), (0, 0.05)], 12, Matrix.Translation(V((-1.30, 1.84, 0.26))))
    # pinion (meshing, counter-rotating)
    PC = WC + V((math.cos(0.8) * 0.335, math.sin(0.8) * 0.335, 0))
    part("Ammonite_Pinion", tuple(PC), "Museum_Gateway")
    lathe("Ammonite_Pinion", M_BRASS, [(0, -0.02), (0.07, -0.02), (0.075, 0.0), (0.07, 0.02), (0, 0.02)], 14,
          Matrix.Translation(PC) @ Matrix.Rotation(math.pi / 2, 4, 'X'))
    for k in range(10):
        a = 2 * math.pi * k / 10
        box("Ammonite_Pinion", M_BRASS, PC + V((math.cos(a) * 0.085, math.sin(a) * 0.085, 0)), (0.024, 0.018, 0.034), 0.004, 1,
            rot=Matrix.Rotation(a, 4, 'Z'))
    sphere("Ammonite_Pinion", M_JADE, PC + V((0, 0, 0.025)), 0.025, seg=8, rings=4, scale=(1, 1, 0.6))
    # pinion bracket to archivolt
    tube(S(M_BRASS), M_BRASS, [PC + V((0, 0, -0.03)), PC + V((0, 0, -0.08)), V((-1.0, PC.y - 0.05, 0.0))], 0.012, seg=6)

    # --- right: amber orrery gimbal
    OC = V((1.32, 2.16, 0.20))
    lathe(S(M_BRASS), M_BRASS, [(0, 0), (0.1, 0), (0.09, 0.03), (0.03, 0.06), (0.025, 0.12), (0.04, 0.13), (0, 0.13)], 12,
          Matrix.Translation(V((OC.x, 1.84, OC.z))))
    # fork
    tube(S(M_BRASS), M_BRASS, [V((OC.x - 0.215, OC.y, OC.z)), V((OC.x - 0.215, 1.99, OC.z)), V((OC.x, 1.97, OC.z)),
                               V((OC.x + 0.215, 1.99, OC.z)), V((OC.x + 0.215, OC.y, OC.z))], 0.011, seg=6)
    part("Orrery_Outer", tuple(OC), "Museum_Gateway")
    ringpts = [OC + V((math.cos(a) * 0.2, math.sin(a) * 0.2, 0)) for a in np.linspace(0, 2 * math.pi, 33)[:-1]]
    tube("Orrery_Outer", M_BRASS, ringpts, 0.012, seg=6, closed=True, flat=1.6)
    for a in np.linspace(0, 2 * math.pi, 13)[:-1]:
        sphere("Orrery_Outer", M_GOLD, OC + V((math.cos(a) * 0.2, math.sin(a) * 0.2, 0.012)), 0.008, seg=6, rings=3)
    part("Orrery_Inner", tuple(OC), "Orrery_Outer")
    ringpts = [OC + V((0, math.sin(a) * 0.16, math.cos(a) * 0.16)) for a in np.linspace(0, 2 * math.pi, 29)[:-1]]
    tube("Orrery_Inner", M_JADE, ringpts, 0.011, seg=6, closed=True)
    tube("Orrery_Inner", M_BRASS, [OC + V((0, -0.16, 0)), OC + V((0, -0.2, 0))], 0.008, seg=5)
    tube("Orrery_Inner", M_BRASS, [OC + V((0, 0.16, 0)), OC + V((0, 0.2, 0))], 0.008, seg=5)
    sphere("Orrery_Inner", M_AMBER, OC, 0.085, seg=14, rings=9, scale=(1, 1.15, 1))
    tube("Orrery_Inner", M_BRASS, [OC + V((0, 0, -0.16)), OC + V((0, 0, 0.16))], 0.006, seg=5)
    # inner insect silhouette inside amber? keep amber clean; little satellite ammonite
    ammonite("Orrery_Inner", M_SHELL, Matrix.Translation(OC + V((0, 0, 0.16))) , 0.035, turns=2.6, per_turn=18, ring=6)

    # --- amber relic domes on the cabinet tops (front inner corners)
    for sx in (-1, 1):
        c = V((sx * 1.14, 1.84, 0.50))
        lathe(S(M_BRASS), M_BRASS, [(0, 0), (0.06, 0), (0.055, 0.02), (0.045, 0.03), (0, 0.03)], 10, Matrix.Translation(c))
        sphere(S(M_AMBER), M_AMBER, c + V((0, 0.085, 0)), 0.045, seg=10, rings=6, scale=(1, 1.35, 1))
        for a in (0.4, 2.5, 4.6):
            tube(S(M_BRASS), M_BRASS, [c + V((math.cos(a) * 0.05, 0.03, math.sin(a) * 0.05)),
                                       c + V((math.cos(a) * 0.052, 0.09, math.sin(a) * 0.052)),
                                       c + V((0, 0.16, 0))], 0.004, seg=4)
        sphere(S(M_GOLD), M_GOLD, c + V((0, 0.165, 0)), 0.01, seg=6, rings=3)

    # --- hanging fossils from the upper ribs
    for side, nm in ((-1, "Pendant_L"), (1, "Pendant_R")):
        piv = PENDANT_PIVOTS.get(side, V((side * 1.15, 3.1, 0.45)))
        part(nm, tuple(piv), "Museum_Gateway")
        top = piv; bot = piv - Y * 0.20
        tube(nm, M_BRASS, [top, bot], 0.005, seg=5)
        for i in range(4):
            sphere(nm, M_BRASS, top - Y * (0.03 + i * 0.05), 0.01, seg=6, rings=3, scale=(0.6, 1.4, 0.6))
        sphere(nm, M_GOLD, top, 0.018, seg=8, rings=4)
        if side < 0:
            # amber teardrop relic in brass cage
            c = bot - Y * 0.09
            sphere(nm, M_AMBER, c, 0.055, seg=12, rings=8, scale=(1, 1.5, 1))
            for a in np.linspace(0, 2 * math.pi, 5)[:-1]:
                tube(nm, M_BRASS, [bot] + [c + V((math.cos(a) * 0.058 * math.sin(t), -math.cos(t) * 0.085, math.sin(a) * 0.058 * math.sin(t)))
                                           for t in np.linspace(0.3, math.pi, 6)], 0.003, seg=4, cap=False)
        else:
            # articulated trilobite fossil
            c = bot - Y * 0.11
            sphere(nm, M_BONE, c + Y * 0.06, 0.05, seg=10, rings=5, scale=(1.3, 0.8, 0.45))
            for i in range(7):
                yy = c.y + 0.02 - i * 0.022
                wdt = 0.05 - i * 0.005
                tube(nm, M_BONE, [V((c.x - wdt, yy, c.z)), V((c.x, yy + 0.004, c.z + 0.012)), V((c.x + wdt, yy, c.z))],
                     0.008, seg=5, flat=0.7)
            sphere(nm, M_AMBER, c + V((-0.022, 0.07, 0.018)), 0.008, seg=6, rings=3)
            sphere(nm, M_AMBER, c + V((0.022, 0.07, 0.018)), 0.008, seg=6, rings=3)

# ================================================================= BUILD SCENE
def box_uvs(me, verts_g, scale):
    uvl = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        n = b2g(poly.normal)
        ax = max(range(3), key=lambda i: abs(n[i]))
        for li in poly.loop_indices:
            v = verts_g[me.loops[li].vertex_index]
            if ax == 0:
                uv = (v[2], v[1])
            elif ax == 1:
                uv = (v[0], v[2])
            else:
                uv = (v[0], v[1])
            uvl.data[li].uv = (uv[0] * scale, uv[1] * scale)

def create_objects(mats):
    root = bpy.data.objects.new("Museum_Gateway", None)
    bpy.context.scene.collection.objects.link(root)
    objs = {"Museum_Gateway": root}
    order = sorted(PARTS.keys(), key=lambda k: (0 if PARTS[k]["parent"] in (None, "Museum_Gateway") else 1, k))
    for name in order:
        p = PARTS[name]
        if not p["geo"]:
            continue
        piv = p["pivot"]
        allv, allf, fm, matlist = [], [], [], []
        for mi, (mat, (vv, ff)) in enumerate(sorted(p["geo"].items())):
            o = len(allv)
            allv.extend(vv); allf.extend([tuple(i + o for i in f) for f in ff]); fm.extend([mi] * len(ff)); matlist.append(mat)
        me = bpy.data.meshes.new(name + "_Mesh")
        me.from_pydata([g2b(v - piv) for v in allv], [], allf)
        me.validate(clean_customdata=False)
        bm = bmesh.new(); bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0004)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me); bm.free()
        for m in matlist:
            me.materials.append(mats[m])
        # material indices survive remove_doubles via polygon order? re-assign by stored attribute
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        par = objs.get(p["parent"] or "Museum_Gateway", root)
        ob.parent = par
        ppiv = PARTS[p["parent"]]["pivot"] if p["parent"] in PARTS else V((0, 0, 0))
        ob.location = g2b(piv - ppiv)
        objs[name] = ob
    return objs

def assign_material_indices():
    pass

def main():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    tex = gen_textures()
    mats = {
        M_MARBLE: make_mat(M_MARBLE, (0.1, 0.3, 0.26), 0.28, 0.0, tex["marble"], tex["marble_n"], nstr=0.35),
        M_WOOD: make_mat(M_WOOD, (0.3, 0.09, 0.05), 0.42, 0.0, tex["wood"], tex["wood_n"], nstr=0.4),
        M_BRASS: make_mat(M_BRASS, (0.72, 0.50, 0.24), 0.38, 1.0),
        M_GOLD: make_mat(M_GOLD, (1.0, 0.74, 0.32), 0.22, 1.0),
        M_BONE: make_mat(M_BONE, (0.85, 0.76, 0.58), 0.62, 0.0, tex["bone"], tex["bone_n"], nstr=0.8),
        M_JADE: make_mat(M_JADE, (0.10, 0.42, 0.30), 0.22, 0.0),
        M_EBONY: make_mat(M_EBONY, (0.03, 0.05, 0.045), 0.3, 0.0, tex["ebony"]),
        M_SHELL: make_mat(M_SHELL, (0.62, 0.36, 0.17), 0.3, 0.25, emis=(0.25, 0.12, 0.04), estr=0.15),
        M_AMBER: make_mat(M_AMBER, (1.0, 0.52, 0.10), 0.18, 0.0, emis=(1.0, 0.45, 0.08), estr=3.5),
        M_RIM: make_mat(M_RIM, (1.0, 0.80, 0.48), 0.3, 0.0, emis=(1.0, 0.72, 0.38), estr=2.6),
    }
    part("Museum_Gateway")
    build_archivolt()
    build_cabinets()
    build_nameplate()
    build_skull()
    build_spine()
    build_kinetics()
    PARTS.pop("_tmp", None)
    objs = create_objects_with_mats(mats)
    bake_ao(objs)
    report(objs)
    export(objs)

def create_objects_with_mats(mats):
    root = bpy.data.objects.new("Museum_Gateway", None)
    bpy.context.scene.collection.objects.link(root)
    objs = {"Museum_Gateway": root}
    def depth(k):
        d = 0; p = PARTS[k]["parent"]
        while p and p != "Museum_Gateway" and p in PARTS:
            d += 1; p = PARTS[p]["parent"]
        return d
    for name in sorted(PARTS.keys(), key=lambda k: (depth(k), k)):
        p = PARTS[name]
        if not p["geo"] or name == "Museum_Gateway":
            continue
        piv = p["pivot"]
        bm = bmesh.new()
        uvscale_list = []
        matlist = sorted(p["geo"].keys())
        for mi, mat in enumerate(matlist):
            vv, ff = p["geo"][mat]
            bv = [bm.verts.new(g2b(v - piv)) for v in vv]
            for f in ff:
                try:
                    face = bm.faces.new([bv[i] for i in f])
                    face.material_index = mi
                except ValueError:
                    pass
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0003)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        # box-projected UVs in godot space (world-ish)
        uvl = bm.loops.layers.uv.new("UVMap")
        for f in bm.faces:
            n = b2g(f.normal); ax = max(range(3), key=lambda i: abs(n[i]))
            sc = UVSCALE.get(matlist[f.material_index], 1.0)
            for l in f.loops:
                g = b2g(l.vert.co) + piv
                uv = (g.z, g.y) if ax == 0 else ((g.x, g.z) if ax == 1 else (g.x, g.y))
                l[uvl].uv = (uv[0] * sc, uv[1] * sc)
        me = bpy.data.meshes.new(name + "_Mesh")
        bm.to_mesh(me); bm.free()
        for m in matlist:
            me.materials.append(mats[m])
        for poly in me.polygons:
            poly.use_smooth = True
        try:
            me.set_sharp_from_angle(angle=math.radians(42))
        except Exception:
            pass
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        par_name = p["parent"] if p["parent"] in objs else "Museum_Gateway"
        ob.parent = objs[par_name]
        ppiv = PARTS[par_name]["pivot"] if par_name in PARTS else V((0, 0, 0))
        ob.location = g2b(piv - ppiv)
        objs[name] = ob
    return objs

def bake_ao(objs):
    """ray-traced vertex AO over the whole assembly -> COLOR_0 ('Col'), warm crevice tint"""
    bpy.context.view_layer.update()
    allv, allf = [], []
    for nm, ob in objs.items():
        if ob.type != 'MESH':
            continue
        mw = ob.matrix_world
        o = len(allv)
        allv.extend([mw @ v.co for v in ob.data.vertices])
        allf.extend([tuple(i + o for i in p.vertices) for p in ob.data.polygons])
    bvh = BVHTree.FromPolygons(allv, allf, epsilon=0.0)
    rnd = random.Random(5)
    dirs = []
    for i in range(14):
        u = (i + 0.5) / 14; phi = i * 2.399963
        r = math.sqrt(u); dirs.append((r * math.cos(phi), r * math.sin(phi), math.sqrt(1 - u)))
    for nm, ob in objs.items():
        if ob.type != 'MESH':
            continue
        me = ob.data
        mw = ob.matrix_world; mn = mw.to_3x3()
        ca = me.color_attributes.new("Col", 'BYTE_COLOR', 'POINT')
        glow_v = set()
        for poly in me.polygons:
            if me.materials[poly.material_index].name in (M_AMBER, M_RIM):
                glow_v.update(poly.vertices)
        cols = []
        for v in me.vertices:
            if v.index in glow_v:
                cols.extend((1, 1, 1, 1)); continue
            n = (mn @ v.normal).normalized()
            p = mw @ v.co + n * 0.004
            t = n.orthogonal().normalized(); b = n.cross(t)
            hit = 0.0
            for (dx, dy, dz) in dirs:
                d = t * dx + b * dy + n * dz
                loc, nor, idx, dist = bvh.ray_cast(p, d, 0.32)
                if loc is not None:
                    hit += 1.0 - dist / 0.32 * 0.6
            ao = max(0.0, 1.0 - hit / len(dirs) * 1.15)
            ao = 0.28 + 0.72 * ao
            # height-based subtle warm grade, worn top edges
            gz = (mw @ v.co).z
            c = (ao * (1.0), ao * (0.94 + 0.06 * ao), ao * (0.86 + 0.14 * ao))
            cols.extend((c[0], c[1], c[2], 1.0))
        ca.data.foreach_set("color", cols)
        me.color_attributes.active_color = ca
        try:
            me.color_attributes.render_color_index = 0
        except Exception:
            pass

STATS = {}

def report(objs):
    tris = 0; per = {}
    lo = V((1e9, 1e9, 1e9)); hi = V((-1e9, -1e9, -1e9))
    for nm, ob in objs.items():
        if ob.type != 'MESH':
            continue
        me = ob.data; me.calc_loop_triangles()
        t = len(me.loop_triangles); tris += t; per[nm] = t
        for v in me.vertices:
            g = b2g(ob.matrix_world @ v.co)
            for i in range(3):
                lo[i] = min(lo[i], g[i]); hi[i] = max(hi[i], g[i])
    STATS.update(tris=tris, per=per, lo=list(lo), hi=list(hi))
    print("TRIS", tris)
    print("BOUNDS", tuple(round(a, 3) for a in lo), tuple(round(a, 3) for a in hi))
    for k, v in sorted(per.items()):
        print("  ", k, v)
    # clearance check: passage box x +/-0.70, y 0.045..2.12, any z
    bad = 0
    for nm, ob in objs.items():
        if ob.type != 'MESH':
            continue
        for v in ob.data.vertices:
            g = b2g(ob.matrix_world @ v.co)
            if abs(g.x) < 0.70 and 0.045 < g.y < 2.12:
                bad += 1; print('VIOL', nm, tuple(round(a,3) for a in g))
            elif g.y >= 1.94 and abs(g.x) < 0.83:
                if (g.x ** 2 + (g.y - 1.94) ** 2) < 0.825 ** 2 and abs(g.z) < 0.5:
                    bad += 1; print('VIOL', nm, tuple(round(a,3) for a in g))
    print("APERTURE_VIOLATIONS", bad)
    STATS["aperture_violations"] = bad

def export(objs):
    bpy.ops.object.select_all(action='DESELECT')
    path = os.path.join(OUT, "museum.glb")
    kw = dict(filepath=path, export_format='GLB', export_yup=True, export_apply=True, export_animations=False,
              export_lights=False, export_cameras=False, export_materials='EXPORT', export_normals=True,
              export_texcoords=True)
    try:
        bpy.ops.export_scene.gltf(**kw, export_vertex_color='ACTIVE', export_all_vertex_colors=False)
    except TypeError:
        try:
            bpy.ops.export_scene.gltf(**kw, export_vertex_color='ACTIVE')
        except TypeError:
            bpy.ops.export_scene.gltf(**kw, export_colors=True)
    print("SIZE", os.path.getsize(path))
    STATS["size"] = os.path.getsize(path)
    motions = [
        {"node": "Jaw_Mandible", "kind": "open", "axis": [0, 0, -1], "speed": 2.4, "amount": 0.30, "phase": 0},
        {"node": "Jaw_Mandible", "kind": "swing", "axis": [0, 0, -1], "speed": 1.15, "amount": 0.025, "phase": 0, "boost": 1.2},
        {"node": "Ammonite_Wheel", "kind": "turn", "axis": [0, 0, 1], "speed": 0.32, "amount": 1, "phase": 0, "boost": 2.5},
        {"node": "Ammonite_Pinion", "kind": "turn", "axis": [0, 0, -1], "speed": 0.32 * 0.245 / 0.085, "amount": 1, "phase": 0.13, "boost": 2.5},
        {"node": "Orrery_Outer", "kind": "turn", "axis": [0, 1, 0], "speed": 0.45, "amount": 1, "phase": 0, "boost": 1.8},
        {"node": "Orrery_Inner", "kind": "turn", "axis": [1, 0, 0], "speed": 0.7, "amount": 1, "phase": 0, "boost": 1.8},
        {"node": "Pendant_L", "kind": "swing", "axis": [0, 0, 1], "speed": 1.35, "amount": 0.09, "phase": 0, "boost": 0.9},
        {"node": "Pendant_L", "kind": "swing", "axis": [1, 0, 0], "speed": 0.9, "amount": 0.05, "phase": 1.1},
        {"node": "Pendant_R", "kind": "swing", "axis": [0, 0, 1], "speed": 1.2, "amount": 0.09, "phase": 1.7, "boost": 0.9},
        {"node": "Pendant_R", "kind": "swing", "axis": [0, 1, 0], "speed": 0.6, "amount": 0.25, "phase": 0.4},
        {"node": "Museum_AmberGlow", "kind": "glow", "axis": [0, 0, 1], "speed": 1.6, "amount": 0.35, "phase": 0, "boost": 1.0},
        {"node": "Museum_RimGlow", "kind": "glow", "axis": [0, 0, 1], "speed": 0.8, "amount": 0.2, "phase": 1.0, "boost": 0.5},
    ]
    for (side, col, row), amt in sorted(DRAWERS_ANIM.items()):
        motions.append({"node": "Drawer_%s%d%d" % (side, col, row), "kind": "slide", "axis": [0, 0, 1],
                        "speed": 1.2 + 0.3 * row, "amount": amt, "phase": 0})
    with open(os.path.join(OUT, "museum.json"), "w") as f:
        json.dump(motions, f, indent=1)
    with open(os.path.join(OUT, "build_stats.json"), "w") as f:
        json.dump({k: v for k, v in STATS.items()}, f, indent=1)

main()
