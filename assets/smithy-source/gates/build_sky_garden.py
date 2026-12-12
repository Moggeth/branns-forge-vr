# Sky Garden hero gateway for Brann's Forge (Godot 4.7 VR).
# Deterministic Blender 4.5 build script -> output/sky_garden.glb + output/sky_garden.json
# All geometry is authored in GODOT coordinates (x right, y up, +z to viewer) and
# converted to Blender with (x, -z, y); exported with export_yup=True.
import bpy, bmesh, math, json, os, random
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "output")
os.makedirs(OUT, exist_ok=True)
pi, sin, cos = math.pi, math.sin, math.cos
RNG = random.Random(1213)

# ---------------------------------------------------------------- scene reset
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.images, bpy.data.lights, bpy.data.cameras):
    for d in list(coll):
        coll.remove(d)
SCN = bpy.context.scene
COL = SCN.collection

def g2b(p):
    return (p[0], -p[2], p[1])

# ---------------------------------------------------------------- geometry store
GEO = {}
CAPTURE = [None]

def add(grp, mat, verts, faces, uvs=None, cols=None):
    verts = [tuple(v) for v in verts]
    if uvs is None:
        uvs = [(0.0, 0.0)] * len(verts)
    if cols is None:
        cols = [(1.0, 1.0, 1.0)] * len(verts)
    elif len(cols) == 3 and isinstance(cols[0], (int, float)):
        cols = [tuple(cols)] * len(verts)
    if CAPTURE[0] is not None:
        CAPTURE[0].append((grp, mat, verts, faces, uvs, cols))
        return
    g = GEO.setdefault((grp, mat), {"v": [], "f": [], "uv": [], "c": []})
    b = len(g["v"])
    g["v"].extend(verts)
    g["f"].extend([tuple(i + b for i in f) for f in faces])
    g["uv"].extend(uvs)
    g["c"].extend(cols)

def loft(grp, mat, rings, uvs=None, cols=None, cap0=True, cap1=True):
    n = len(rings); m = len(rings[0])
    verts = [tuple(p) for r in rings for p in r]
    if uvs is None:
        uvs = [[(j / (m - 1), i / max(1, n - 1)) for j in range(m)] for i in range(n)]
    uvf = [uv for r in uvs for uv in r]
    if cols is None:
        colf = [(1.0, 1.0, 1.0)] * len(verts)
    elif callable(cols):
        colf = [cols(i, j, rings[i][j]) for i in range(n) for j in range(m)]
    elif len(cols) == 3 and isinstance(cols[0], (int, float)):
        colf = [tuple(cols)] * len(verts)
    else:
        colf = [c for r in cols for c in r]
    faces = []
    for i in range(n - 1):
        for j in range(m - 1):
            a = i * m + j
            faces.append((a, a + 1, a + m + 1, a + m))
    for cap, ri in ((cap0, 0), (cap1, n - 1)):
        if cap:
            ring = rings[ri]
            ctr = Vector((0, 0, 0))
            for p in ring[:-1]:
                ctr += Vector(p)
            ctr /= (m - 1)
            ci = len(verts)
            verts.append(tuple(ctr)); uvf.append(uvs[ri][0]); colf.append(colf[ri * m])
            for j in range(m - 1):
                faces.append((ri * m + j, ri * m + j + 1, ci))
    add(grp, mat, verts, faces, uvf, colf)

def tube(grp, mat, pts, rfn, sides=8, up=(0, 0, 1), sx=1.0, sy=1.0, twist=None,
         col=(1, 1, 1), uscale=1.0, cap=True):
    pts = [Vector(p) for p in pts]
    n = len(pts); upv = Vector(up)
    rings, uvs, cols = [], [], []
    acc = 0.0; prevN = None
    for i in range(n):
        if i == 0:
            T = pts[1] - pts[0]
        elif i == n - 1:
            T = pts[-1] - pts[-2]
        else:
            T = pts[i + 1] - pts[i - 1]
        T.normalize()
        N = upv.cross(T)
        if N.length < 1e-6:
            N = prevN.copy() if prevN is not None else T.orthogonal()
        N.normalize(); B = T.cross(N); prevN = N
        if i > 0:
            acc += (pts[i] - pts[i - 1]).length
        t = i / (n - 1)
        r = rfn(t); tw = twist(t) if twist else 0.0
        ring, uvr, cr = [], [], []
        c = col(t) if callable(col) else col
        for k in range(sides + 1):
            a = 2 * pi * k / sides + tw
            ring.append(tuple(pts[i] + N * (cos(a) * r * sx) + B * (sin(a) * r * sy)))
            uvr.append((k / sides * 0.25, acc * uscale)); cr.append(c)
        rings.append(ring); uvs.append(uvr); cols.append(cr)
    loft(grp, mat, rings, uvs, cols, cap, cap)

def blob(grp, mat, c, rad, nu=14, nv=9, e=1.0, shape=None, colf=None, uvscale=1.0, clampy=None):
    rings, uvs, cols = [], [], []
    def se(v):
        return math.copysign(abs(v) ** e, v)
    for i in range(nv + 1):
        ph = -pi / 2 + pi * i / nv
        ring, uvr, cr = [], [], []
        for j in range(nu + 1):
            th = 2 * pi * j / nu
            d = Vector((se(cos(ph)) * se(cos(th)), se(sin(ph)), se(cos(ph)) * se(sin(th))))
            if shape:
                d = shape(d, ph, th)
            p = Vector((c[0] + d.x * rad[0], c[1] + d.y * rad[1], c[2] + d.z * rad[2]))
            if clampy is not None and p.y < clampy:
                p.y = clampy
            ring.append(tuple(p))
            uvr.append((j / nu * uvscale, i / nv * uvscale * 0.5))
            cr.append(colf(d, p) if colf else (1, 1, 1))
        rings.append(ring); uvs.append(uvr); cols.append(cr)
    loft(grp, mat, rings, uvs, cols, False, False)

def spiral_pts(c, p0, turns, k, handed=1, n=36, z=None):
    c = Vector(c); p0 = Vector(p0)
    r0 = (p0.xy - c.xy).length
    a0 = math.atan2(p0.y - c.y, p0.x - c.x)
    zz = p0.z if z is None else z
    out = []
    for i in range(n + 1):
        th = turns * 2 * pi * i / n
        r = r0 * math.exp(-k * th)
        a = a0 + handed * th
        out.append((c.x + r * cos(a), c.y + r * sin(a), zz))
    return out

def lerp3(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))

def bez(P, t):
    u = 1 - t
    return P[0] * u ** 3 + P[1] * 3 * u * u * t + P[2] * 3 * u * t * t + P[3] * t ** 3

def catmull(ctrl, per=8):
    c = [Vector(p) for p in ctrl]
    c = [c[0]] + c + [c[-1]]
    out = []
    for i in range(1, len(c) - 2):
        p0, p1, p2, p3 = c[i - 1], c[i], c[i + 1], c[i + 2]
        for s in range(per):
            t = s / per
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(c[-2])
    return out

# ---------------------------------------------------------------- palette
IVORY = (0.97, 0.94, 0.88)
TURQ = (0.62, 0.90, 0.88)
AZURE = (0.30, 0.62, 0.92)
GOLD = (1.0, 0.92, 0.80)

# ---------------------------------------------------------------- textures
def make_image(name, arr, noncolor=False):
    h, w = arr.shape[:2]
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(arr, 0, 1)
    img = bpy.data.images.new(name, width=w, height=h, alpha=False)
    img.pixels.foreach_set(rgba.ravel())
    if noncolor:
        img.colorspace_settings.name = "Non-Color"
    try:
        img.pack()
    except Exception:
        pass
    return img

def tnoise(X, Y, rng, freqs, amps):
    out = np.zeros_like(X)
    for f, a in zip(freqs, amps):
        for _ in range(4):
            kx = rng.randint(-f, f + 1); ky = rng.randint(-f, f + 1)
            if kx == 0 and ky == 0:
                ky = f
            out += a * np.sin(2 * pi * (kx * X + ky * Y) + rng.uniform(0, 2 * pi))
    return out

def tex_marble():
    n = 512
    rng = np.random.RandomState(7)
    y, x = np.mgrid[0:n, 0:n].astype(np.float32) / n
    f1 = tnoise(x, y, rng, [1, 2, 3, 5, 8], [1.0, 0.6, 0.35, 0.2, 0.1])
    f2 = tnoise(x, y, rng, [2, 4, 7, 11], [0.5, 0.3, 0.15, 0.08])
    vein = 1 - np.abs(np.sin(2 * pi * (x * 1 + y * 2) + 2.6 * f1))
    vein = vein ** 26
    vein2 = (1 - np.abs(np.sin(2 * pi * (x * 3 - y * 1) + 3.0 * f2))) ** 40
    cloud = 0.5 + 0.5 * np.tanh(f2)
    base = np.array(IVORY, np.float32)
    warm = np.array((0.99, 0.93, 0.84), np.float32)
    veinc = np.array((0.55, 0.72, 0.76), np.float32)
    goldc = np.array((0.86, 0.70, 0.42), np.float32)
    col = base[None, None] * (1 - cloud[..., None] * 0.35) + warm[None, None] * cloud[..., None] * 0.35
    col = col * (1 - vein[..., None] * 0.55) + veinc[None, None] * vein[..., None] * 0.55
    col = col * (1 - vein2[..., None] * 0.45) + goldc[None, None] * vein2[..., None] * 0.45
    h = 0.4 * f2 - 0.6 * vein - 0.3 * vein2
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 2.2
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 2.2
    nrm = np.stack([-gx, -gy, np.ones_like(gx)], -1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    return make_image("SG_Tex_Marble_Color", col), make_image("SG_Tex_Marble_Normal", nrm * 0.5 + 0.5, True)

def tex_feather():
    W, H = 1024, 512
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    U = (x + 0.5) / W; v = (y + 0.5) / H
    pea = U < 0.5
    off = np.where(pea, 0.0, 0.5)
    u = np.clip(((U - off) / 0.5 - 0.02) / 0.96, 0, 1)
    au = np.abs(u - 0.5)
    col = np.zeros((H, W, 3), np.float32)
    emi = np.zeros((H, W, 3), np.float32)
    def C(c):
        return np.array(c, np.float32)[None, None]
    def mix(a, b, t):
        t = np.clip(t, 0, 1)[..., None]
        return a * (1 - t) + b * t
    barb = 0.86 + 0.14 * np.sin(2 * pi * (v * 46 + au * 22)) ** 2
    # peacock primary
    pc = mix(C((0.97, 0.94, 0.86)), C((0.60, 0.88, 0.86)), (v - 0.30) / 0.25)
    pc = mix(pc, C((0.08, 0.42, 0.62)), (v - 0.55) / 0.15)
    q = np.sqrt(((u - 0.5) / 0.34) ** 2 + ((v - 0.80) / 0.13) ** 2)
    ring = np.where(q < 0.34, 0, np.where(q < 0.55, 1, np.where(q < 0.76, 2, np.where(q < 1.0, 3, 4))))
    eye_cols = [C((0.05, 0.09, 0.36)), C((0.0, 0.66, 0.72)), C((0.86, 0.64, 0.30)), C((0.10, 0.52, 0.40))]
    for i, ec in enumerate(eye_cols):
        pc = np.where((ring == i)[..., None], ec, pc)
    pc = pc * np.where(q < 1.0, 1.0, barb)[..., None]
    pc = mix(pc, C((0.98, 0.90, 0.66)), (au < 0.014) * (v < 0.72) * 0.9)
    pc = mix(pc, C((0.88, 0.70, 0.36)), (au - 0.44) / 0.06 * 0.6)
    pe = np.where((ring == 1)[..., None], C((0.0, 0.75, 0.85)), 0) + np.where((ring == 0)[..., None], C((0.1, 0.2, 0.9)), 0) * 0.6
    # ivory covert with blue chevron tip and gilt edge
    band = v - (0.66 + 0.22 * au)
    cc = mix(C((0.97, 0.94, 0.87)), C((0.80, 0.93, 0.92)), (v - 0.45) / 0.2)
    cc = mix(cc, C((0.16, 0.55, 0.74)), band / 0.06)
    cc = mix(cc, C((0.05, 0.28, 0.52)), (band - 0.16) / 0.05)
    cc = cc * barb[..., None]
    cc = mix(cc, C((0.90, 0.74, 0.40)), (band > 0.25) * 1.0)
    cc = mix(cc, C((0.97, 0.90, 0.70)), (au < 0.012) * 0.8)
    ce = np.where(((band > 0.02) & (band < 0.10))[..., None], C((0.0, 0.35, 0.45)), 0)
    col = np.where(pea[..., None], pc, cc)
    emi = np.where(pea[..., None], pe, ce)
    return make_image("SG_Tex_Feather_Color", col), make_image("SG_Tex_Feather_Emission", emi)

MARBLE_C, MARBLE_N = tex_marble()
FEATHER_C, FEATHER_E = tex_feather()

# ---------------------------------------------------------------- materials
MATS = {}
def material(name, color, metal=0.0, rough=0.5, tex=None, ntex=None, emit=None, estr=0.0, etex=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = rough
    if tex:
        tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = tex
        nt.links.new(tn.outputs["Color"], bsdf.inputs["Base Color"])
    if ntex:
        tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = ntex
        nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 0.6
        nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    if emit:
        bsdf.inputs["Emission Color"].default_value = (*emit, 1)
        bsdf.inputs["Emission Strength"].default_value = estr
    if etex:
        tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = etex
        nt.links.new(tn.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = estr
    MATS[name] = m
    return name

M_POR = material("SG_Porcelain_Marble", (1, 1, 1), 0.0, 0.32, MARBLE_C, MARBLE_N)
M_GLD = material("SG_Gilt_Edge", (0.93, 0.72, 0.38), 1.0, 0.30)
M_GLOW = material("SG_Rim_Glow", (0.55, 0.95, 0.95), 0.0, 0.25, emit=(0.30, 0.95, 1.0), estr=3.0)
M_NAME = material("SG_Nameplate_Lacquer", (0.05, 0.13, 0.19), 0.25, 0.30)
M_CLD = material("SG_Cloud_Puff", (0.96, 0.98, 1.0), 0.0, 0.85)
M_FTH = material("SG_Feather_Plume", (1, 1, 1), 0.0, 0.55, FEATHER_C, etex=FEATHER_E, estr=2.0)
M_ROCK = material("SG_Earth_Rock", (1, 1, 1), 0.0, 0.85)
M_GRS = material("SG_Grass_Moss", (1, 1, 1), 0.0, 0.8)
M_WIS = material("SG_Wisteria_Bloom", (1, 1, 1), 0.0, 0.6, emit=(0.35, 0.22, 0.6), estr=0.35)
M_RIB = material("SG_Azure_Ribbon", (0.25, 0.58, 0.92), 0.1, 0.35)
M_PET = material("SG_Blossom_Petal", (1, 1, 1), 0.0, 0.5)
M_BGL = material("SG_Blossom_Glow", (1.0, 0.75, 0.6), 0.0, 0.4, emit=(1.0, 0.55, 0.6), estr=3.0)
M_SUN = material("SG_Sun_Glow", (1.0, 0.86, 0.55), 0.3, 0.3, emit=(1.0, 0.78, 0.42), estr=2.5)
SHORT = {M_POR: "Porcelain", M_GLD: "Gilt", M_GLOW: "Glow", M_NAME: "Lacquer", M_CLD: "Cloud",
         M_FTH: "Feathers", M_ROCK: "Rock", M_GRS: "Grass", M_WIS: "Wisteria", M_RIB: "Ribbon",
         M_PET: "Petals", M_BGL: "BlossomGlow", M_SUN: "SunGlow"}

# ---------------------------------------------------------------- pivots
SUN_C = (0.0, 3.95, 0.10)
SH = (0.60, 3.02, -0.36)
PIVOTS = {}   # name -> (world pos godot, parent)
def pivot(name, pos, parent=None):
    PIVOTS[name] = (tuple(pos), parent)

# ================================================================ FRAME
HR, SPRING = 0.84, 1.94
LJ = SPRING; LA = pi * HR; LTOT = 2 * LJ + LA

def hole(s):
    if s <= LJ:
        return Vector((-HR, s, 0)), Vector((-1, 0, 0))
    if s <= LJ + LA:
        th = pi - (s - LJ) / HR
        return Vector((HR * cos(th), SPRING + HR * sin(th), 0)), Vector((cos(th), sin(th), 0))
    return Vector((HR, SPRING - (s - LJ - LA), 0)), Vector((1, 0, 0))

def path_samples(jamb_n, arc_n):
    ss = [LJ * i / jamb_n for i in range(jamb_n)]
    ss += [LJ + LA * i / arc_n for i in range(arc_n)]
    ss += [LJ + LA + LJ * i / jamb_n for i in range(jamb_n + 1)]
    return ss

def sweep_frame(grp, mat, prof, ss, col=(1, 1, 1), dfn=None):
    loop = prof + [prof[0]]
    rings, uvs = [], []
    plen = [0.0]
    for i in range(1, len(loop)):
        plen.append(plen[-1] + math.hypot(loop[i][0] - loop[i - 1][0], loop[i][1] - loop[i - 1][1]))
    for s in ss:
        p, nrm = hole(s)
        k = dfn(s, p) if dfn else 1.0
        rings.append([tuple(p + nrm * (d * k if d > 0.05 else d) + Vector((0, 0, z))) for d, z in loop])
        uvs.append([(s * 0.9, plen[j] * 0.9) for j in range(len(loop))])
    loft(grp, mat, rings, uvs, col, True, True)

front = [(0.0, 0.19), (0.010, 0.212), (0.040, 0.222), (0.058, 0.242), (0.085, 0.268), (0.12, 0.284),
         (0.15, 0.298), (0.29, 0.298), (0.318, 0.288), (0.338, 0.262), (0.352, 0.225), (0.375, 0.205),
         (0.398, 0.182), (0.405, 0.15)]
PROF = front + [(d, -z) for d, z in reversed(front)]

def frame_width(s, p):
    # swell at the crown and at the jamb feet
    w = 1.0 + 0.10 * math.exp(-((p.x) ** 2) / 0.08) * (p.y > 2.5)
    w += 0.18 * max(0.0, 1 - p.y / 0.6)
    return w

def frame_col(i, j, p):
    return IVORY
sweep_frame("Static", M_POR, PROF, path_samples(6, 44), lambda i, j, p: (1.0, 0.985, 0.96), frame_width)

# luminous contoured inner trim (front beaded, back plain)
def trim(zsign, step, bead):
    ss = [i * LTOT / step for i in range(step + 1)]
    pts = []
    for s in ss:
        p, nrm = hole(s)
        pts.append(p + nrm * 0.032 + Vector((0, 0, 0.226 * zsign)))
    if bead:
        rf = lambda t: 0.013 + 0.012 * abs(sin(pi * t * LTOT / 0.13))
    else:
        rf = lambda t: 0.017
    tube("Static", M_GLOW, pts, rf, sides=6, up=(0, 0, 1))
trim(1, 220, True)
trim(-1, 90, False)

# gilt outer bead along the front outer edge
pts = []
for s in path_samples(4, 40):
    p, nrm = hole(s)
    pts.append(p + nrm * (0.40 * frame_width(s, p)) + Vector((0, 0, 0.19)))
tube("Static", M_GLD, pts, lambda t: 0.016, sides=6)

# turquoise inlay bosses along the front face
nb = 30
for i in range(nb):
    s = (i + 0.5) / nb * LTOT
    p, nrm = hole(s)
    big = i % 2 == 0
    c = p + nrm * (0.22 * frame_width(s, p)) + Vector((0, 0, 0.300))
    r = 0.05 if big else 0.032
    colr = (0.70, 0.93, 0.90) if big else (1.0, 0.93, 0.80)
    blob("Static", M_POR, c, (r, r, 0.03), nu=8, nv=5, colf=lambda d, pp, cc=colr: cc)
    if big:
        blob("Static", M_GLD, c + Vector((0, 0, 0.028)), (0.012, 0.012, 0.01), nu=6, nv=4)

# plinths with gilt bands
for sg in (-1, 1):
    blob("Static", M_POR, (sg * 1.15, 0.11, 0.0), (0.31, 0.11, 0.40), nu=20, nv=10, e=0.22,
         colf=lambda d, p: (0.93, 0.95, 0.95))
    blob("Static", M_POR, (sg * 1.10, 0.33, 0.0), (0.26, 0.12, 0.34), nu=20, nv=10, e=0.22)
    blob("Static", M_GLD, (sg * 1.135, 0.222, 0.0), (0.285, 0.016, 0.37), nu=20, nv=6, e=0.2)

# ---------------------------------------------------------------- open scrollwork
def scroll(p0, c, turns, handed, r0=0.035, r1=0.012, z=0.0, depth=1.7, gilt=True, mat=M_POR, k=0.16):
    c = (math.copysign(min(abs(c[0]), 1.40), c[0]), c[1])
    pts = spiral_pts(c, (p0[0], p0[1], z), turns, k, handed, n=int(22 * turns))
    mxx = max(abs(q[0]) for q in pts) + r0
    if mxx > 1.585:
        f = (1.585 - abs(p0[0])) / (mxx - abs(p0[0]))
        pts = [(p0[0] + (q[0] - p0[0]) * f, q[1], q[2]) for q in pts]
    tube("Static", mat, pts, lambda t: r0 + (r1 - r0) * t, sides=8, sx=1.0, sy=depth,
         col=lambda t: lerp3((1.0, 0.98, 0.95), (0.80, 0.94, 0.93), t))
    if gilt:
        e = Vector(pts[-1])
        blob("Static", M_GLD, e, (r1 * 2.2, r1 * 2.2, r1 * 2.2), nu=8, nv=6)
    return pts

for sg in (-1, 1):
    a = 1 if sg > 0 else -1
    scroll((sg * 1.24, 0.62), (sg * 1.40, 0.78), 1.15, a, 0.04, 0.014)
    scroll((sg * 1.24, 1.30), (sg * 1.41, 1.18), 1.10, -a, 0.036, 0.013)
    scroll((sg * 1.24, 1.62), (sg * 1.43, 1.78), 1.2, a, 0.034, 0.012)
    ang = math.radians(35)
    scroll((sg * 1.24 * cos(ang), SPRING + 1.24 * sin(ang)), (sg * 1.33, 2.86), 1.3, a, 0.04, 0.013, k=0.14)
    ang = math.radians(68)
    scroll((sg * 1.30 * cos(ang), SPRING + 1.30 * sin(ang)), (sg * 0.60, 3.38), 1.25, -a, 0.03, 0.011)
    # back face echoes
    scroll((sg * 1.24, 0.95), (sg * 1.38, 1.05), 1.0, -a, 0.03, 0.012, z=-0.20, depth=1.0, gilt=False)

# ================================================================ NAMEPLATE
def rrect(cx, cy, hw, hh, r, n=5):
    out = []
    corners = [(hw - r, hh - r, 0), (-hw + r, hh - r, 90), (-hw + r, -hh + r, 180), (hw - r, -hh + r, 270)]
    for x, y, a0 in corners:
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            out.append((cx + x + r * cos(a), cy + y + r * sin(a)))
    out.append(out[0])
    return out

def plate(grp, mat, cx, cy, hw, hh, r, z0, z1, bev, col):
    rings = []
    for (dz, ins) in ((z0, bev), (z0 + bev, 0.0), (z1 - bev, 0.0), (z1, bev)):
        rr = rrect(cx, cy, hw - ins, hh - ins, max(0.004, r - ins))
        rings.append([(x, y, dz) for x, y in rr])
    loft(grp, mat, rings, None, col, True, True)

NP = (0.0, 2.995, 0.54)
plate("Static", M_NAME, 0, NP[1], 0.93, 0.185, 0.06, 0.40, 0.47, 0.012, (0.55, 0.62, 0.70))
plate("Static", M_NAME, 0, NP[1], 0.83, 0.135, 0.03, 0.47, 0.54, 0.006, (1.0, 1.0, 1.0))
rim = [(x, y, 0.537) for x, y in rrect(0, NP[1], 0.815, 0.122, 0.03, 4)]
tube("Static", M_GLD, rim, lambda t: 0.013, sides=6)
rim2 = [(x, y, 0.472) for x, y in rrect(0, NP[1], 0.93, 0.185, 0.06, 4)]
tube("Static", M_GLD, rim2, lambda t: 0.011, sides=6)
for sg in (-1, 1):
    a = 1 if sg > 0 else -1
    pts = spiral_pts((sg * 0.97, 3.0, 0.5), (sg * 0.86, 2.94, 0.5), 1.35, 0.17, a, 30)
    tube("Static", M_GLD, pts, lambda t: 0.016 - 0.008 * t, sides=6, sy=1.6)
    pts = spiral_pts((sg * 0.99, 3.08, 0.45), (sg * 0.88, 3.15, 0.45), 1.1, 0.2, -a, 24)
    tube("Static", M_POR, pts, lambda t: 0.024 - 0.012 * t, sides=7, sy=1.4)
    # support consoles from frame front to the reveal back
    cp = catmull([(sg * 0.50, 2.86, 0.24), (sg * 0.52, 2.84, 0.33), (sg * 0.50, 2.93, 0.38), (sg * 0.48, 2.97, 0.43)], 5)
    tube("Static", M_POR, cp, lambda t: 0.045 - 0.012 * t, sides=8)
    blob("Static", M_GLD, (sg * 0.50, 2.85, 0.28), (0.03, 0.03, 0.03), nu=8, nv=6)
# crest gem above the plate
blob("Static", M_GLOW, (0, 3.215, 0.47), (0.03, 0.045, 0.025), nu=8, nv=7)
for sg in (-1, 1):
    pts = spiral_pts((sg * 0.12, 3.22, 0.46), (sg * 0.04, 3.20, 0.46), 1.2, 0.2, 1 if sg > 0 else -1, 22)
    tube("Static", M_GLD, pts, lambda t: 0.012 - 0.006 * t, sides=6)

# ================================================================ CLOUDS
def cloud_col(d, p):
    t = max(0.0, min(1.0, (d.y + 1) / 2))
    return lerp3((0.66, 0.84, 0.90), (1.0, 0.97, 0.93), t ** 0.8)

def puff(c, r, grp="Static", seed=0):
    ph0 = seed * 1.7
    def shp(d, ph, th):
        k = 1 + 0.10 * sin(3 * th + ph0) * cos(2 * ph) + 0.06 * sin(5 * th + 2 * ph + ph0)
        return d * k
    blob(grp, M_CLD, c, (r, r * 0.82, r), nu=12, nv=8, shape=shp, colf=cloud_col, clampy=-0.02)

PUFFS = [(1.05, 0.16, 0.52, 0.17), (1.30, 0.22, 0.50, 0.21), (1.46, 0.20, 0.26, 0.15), (1.42, 0.30, 0.00, 0.17),
         (1.40, 0.22, -0.30, 0.16), (1.12, 0.15, -0.46, 0.11), (1.24, 0.46, 0.40, 0.14), (1.06, 0.56, 0.22, 0.10),
         (1.45, 0.50, 0.12, 0.11), (1.00, 0.34, 0.44, 0.12)]
for idx, (x, y, z, r) in enumerate(PUFFS):
    for sg in (-1, 1):
        rr = r * (1.0 + (0.12 if sg < 0 and idx % 3 == 0 else 0.0))
        yy = y + (0.05 if sg < 0 and idx % 2 else 0.0)
        xx = min(max(x, 0.89 + rr), 1.59 - rr)
        zz = max(min(z, 0.72 - rr), -0.56 + rr)
        puff((sg * xx, yy, zz), rr, seed=idx * 2 + (sg > 0))
for c, p0, h, zz in (((1.20, 0.47, 0.0), (1.05, 0.38, 0.0), 1, 0.64), ((-1.12, 0.52, 0.0), (-0.98, 0.42, 0.0), -1, 0.62),
                     ((1.24, 0.40, 0.0), (1.38, 0.30, 0.0), -1, -0.50), ((-1.26, 0.44, 0.0), (-1.40, 0.36, 0.0), 1, -0.50)):
    pts = spiral_pts(c, (p0[0], p0[1], zz), 1.35, 0.15, h, 34)
    tube("Static", M_CLD, pts, lambda t: 0.05 - 0.035 * t, sides=8, sy=1.2,
         col=lambda t: lerp3((1.0, 0.97, 0.93), (0.70, 0.88, 0.92), t))
# crown cradle of cloud under the sun
for i, (x, y, z, r) in enumerate([(0, 3.24, 0.04, 0.13), (0.20, 3.21, 0.03, 0.11), (-0.20, 3.22, 0.02, 0.11),
                                   (0.34, 3.18, -0.02, 0.09), (-0.35, 3.17, 0.0, 0.085), (0.10, 3.34, 0.06, 0.09),
                                   (-0.12, 3.33, 0.05, 0.08)]):
    puff((x, y, z), r, seed=30 + i)
for sg in (-1, 1):
    pts = spiral_pts((sg * 0.30, 3.33, 0), (sg * 0.18, 3.38, 0.0), 1.3, 0.16, 1 if sg < 0 else -1, 28, z=0.14)
    tube("Static", M_CLD, pts, lambda t: 0.035 - 0.022 * t, sides=7, sy=1.2)

# ================================================================ SUN CROWN (kinetic)
pivot("Sun", SUN_C)
pivot("Sun_Core", SUN_C, "Sun")
pivot("Sun_Rays", SUN_C, "Sun")
pivot("Sun_Rays_Inner", SUN_C, "Sun")
S = Vector(SUN_C)
blob("Sun_Core", M_SUN, S, (0.17, 0.17, 0.075), nu=18, nv=10,
     colf=lambda d, p: lerp3((1.0, 0.98, 0.90), (1.0, 0.80, 0.55), abs(d.x) ** 2 + abs(d.y) ** 2))
ring = [(S.x + 0.205 * cos(2 * pi * i / 40), S.y + 0.205 * sin(2 * pi * i / 40), S.z + 0.02) for i in range(41)]
tube("Sun_Rays", M_GLD, ring, lambda t: 0.018, sides=6)
for i in range(12):
    a = 2 * pi * i / 12 + pi / 12
    dirv = Vector((cos(a), sin(a), 0)); perp = Vector((-sin(a), cos(a), 0))
    long = i % 2 == 0
    L = 0.46 if long else 0.34
    pts = []
    for k in range(15):
        t = k / 14
        r = 0.22 + (L - 0.22) * t
        w = (0.035 * sin(t * pi * 2.5) * t) if long else 0.0
        pts.append(S + dirv * r + perp * w + Vector((0, 0, 0.01 - 0.03 * t)))
    tube("Sun_Rays", M_GLD, pts, (lambda t: 0.03 * (1 - t) + 0.004) if long else (lambda t: 0.02 * (1 - t) + 0.003),
         sides=6, sy=0.45)
    if long:
        blob("Sun_Rays", M_GLOW, pts[-1], (0.018, 0.018, 0.018), nu=6, nv=5)
for i in range(16):
    a = 2 * pi * i / 16
    c = S + Vector((cos(a), sin(a), 0)) * 0.255 + Vector((0, 0, -0.02))
    blob("Sun_Rays_Inner", M_POR, c, (0.03, 0.03, 0.016), nu=8, nv=5,
         colf=lambda d, p, i=i: (0.72, 0.94, 0.92) if i % 2 else (1.0, 0.95, 0.85))

# ================================================================ WINGS (kinetic, unfurl on approach)
ARM = [Vector((0, 0, 0)), Vector((0.12, 0.35, 0)), Vector((0.30, 0.70, 0)), Vector((0.45, 0.95, 0))]
TW = 0.45
A_FOLD, B_FOLD = 0.30, 0.52

def feather(grp, base, ang, L, W, zoff, kind, curl=0.05, cup=0.10, nl=7, tint=(1, 1, 1)):
    d = Vector((cos(ang), sin(ang), 0)); pr = Vector((-d.y, d.x, 0)); Z = Vector((0, 0, 1))
    th = 0.008
    cross = [(-1, 1), (-0.5, 1), (0, 1), (0.5, 1), (1, 1), (0.5, -1), (0, -1), (-0.5, -1), (-1, 1)]
    off = 0.0 if kind == "pea" else 0.5
    rings, uvs, cols = [], [], []
    for i in range(nl + 1):
        t = i / nl
        w = W * (0.14 + 0.86 * sin(pi * min(t, 0.999) ** 0.75))
        c = base + d * (L * t) + pr * (curl * L * t * t) + Z * (zoff - cup * L * t * t)
        ring, uvr, cr = [], [], []
        for u, side in cross:
            zz = th * (1 - u * u) if side > 0 else -th * 0.5 * (1 - u * u)
            ring.append(tuple(c + pr * (w * u) + Z * zz))
            uvr.append((off + 0.5 * (0.02 + 0.96 * (u + 1) / 2), 0.01 + 0.98 * t))
            cr.append(tint)
        rings.append(ring); uvs.append(uvr); cols.append(cr)
    loft(grp, M_FTH, rings, uvs, cols, True, True)

def wing_design(sc):
    A = [p * sc for p in ARM]
    def ap(t):
        return bez(A, t)
    rr = random.Random(55)
    for i in range(10):
        k = i / 9; t = 0.04 + 0.40 * k
        feather("arm", ap(t) + Vector((0, 0, -0.03)), math.radians(-68 + 66 * k), sc * (0.42 + 0.12 * k),
                sc * 0.085, -0.03, "cov", nl=6, tint=lerp3((1, 1, 1), (0.92, 0.97, 1.0), rr.random()))
    for i in range(9):
        k = i / 8; t = 0.47 + 0.53 * k
        feather("fan", ap(t) + Vector((0, 0, -0.012)), math.radians(10 + 52 * k),
                sc * (0.46 + 0.18 * sin(pi * (0.2 + 0.7 * k))), sc * 0.08, -0.012, "pea",
                curl=0.07, tint=lerp3((1, 1, 1), (0.95, 1.0, 1.0), rr.random()))
    for i in range(13):
        k = i / 12; t = 0.03 + 0.92 * k
        feather("arm" if t < TW else "fan", ap(t) + Vector((0, 0, 0.02)), math.radians(-58 + 100 * k),
                sc * (0.25 + 0.07 * k), sc * 0.07, 0.02, "cov", cup=0.06, nl=6, tint=(1.0, 0.99, 0.96))
    for i in range(10):
        k = i / 9; t = 0.03 + 0.85 * k
        feather("arm" if t < TW else "fan", ap(t) + Vector((0, 0, 0.045)), math.radians(-40 + 85 * k),
                sc * 0.16, sc * 0.06, 0.045, "cov", cup=0.04, nl=5, tint=(1.0, 0.98, 0.93))
    n1 = [ap(TW * i / 10) + Vector((0, 0, 0.04)) for i in range(11)]
    tube("arm", M_POR, n1, lambda t: sc * (0.05 - 0.012 * t), sides=8, sy=0.8)
    n2 = [ap(TW + (1 - TW) * i / 10) + Vector((0, 0, 0.04)) for i in range(11)]
    tube("fan", M_POR, n2, lambda t: sc * (0.036 - 0.02 * t), sides=8, sy=0.8)
    blob("arm", M_POR, Vector((0, 0, 0.03)), (sc * 0.11, sc * 0.11, sc * 0.08), nu=12, nv=8,
         colf=lambda d, p: (0.95, 0.97, 0.98))
    blob("arm", M_GLD, ap(TW) + Vector((0, 0, 0.05)), (sc * 0.04,) * 3, nu=8, nv=6)
    blob("arm", M_GLD, Vector((0, 0, 0.10)), (sc * 0.045, sc * 0.045, sc * 0.03), nu=8, nv=6)
    blob("fan", M_POR, ap(1.0) + Vector((0, 0, 0.04)), (sc * 0.022,) * 3, nu=6, nv=5)
    return ap(TW)

def rotz(v, a):
    return Vector((v.x * cos(a) - v.y * sin(a), v.x * sin(a) + v.y * cos(a), v.z))

def capture_wing(sc):
    CAPTURE[0] = []
    wr = wing_design(sc)
    parts = CAPTURE[0]; CAPTURE[0] = None
    return parts, Vector((wr.x, wr.y, 0))

def rest_point(p, grp, wr, a, b):
    if grp == "fan":
        p = rotz(p - wr, b) + wr
    return rotz(p, a)

def fits(sc):
    parts, wr = capture_wing(sc)
    shv = Vector(SH)
    for t in (0.0, 0.25, 0.5, 0.75, 1.0):
        for sw in (-0.045, 0.0, 0.045):
            a = A_FOLD * (1 - t) + sw; b = B_FOLD * (1 - t)
            for grp, mat, verts, faces, uvs, cols in parts:
                for v in verts[::3]:
                    p = shv + rest_point(Vector(v), grp, wr, a, b)
                    if p.x > 1.595 or p.x < -1.595 or p.y > 4.585 or p.z < -0.57 or p.z > 0.73:
                        return False
    return True

WSC = 1.25
while WSC > 0.5 and not fits(WSC):
    WSC -= 0.025
print("WING SCALE", WSC)
parts, WR = capture_wing(WSC)
for sgn, side in ((1, "R"), (-1, "L")):
    wn, fn = "Wing_" + side, "Wing_" + side + "_Fan"
    shw = Vector((sgn * SH[0], SH[1], SH[2]))
    wr_rest = rotz(WR, A_FOLD)
    wr_w = shw + Vector((sgn * wr_rest.x, wr_rest.y, wr_rest.z))
    pivot(wn, shw)
    pivot(fn, wr_w, wn)
    for grp, mat, verts, faces, uvs, cols in parts:
        out = []
        for v in verts:
            p = rest_point(Vector(v), grp, WR, A_FOLD, B_FOLD)
            out.append(shw + Vector((sgn * p.x, p.y, p.z)))
        add(wn if grp == "arm" else fn, mat, out, faces, uvs, cols)

# ================================================================ FLOATING ISLANDS (kinetic)
def island(name, c, R, depth, nwis, wislen, seed):
    pivot(name, c)
    c = Vector(c)
    rr = random.Random(seed)
    def shp(d, ph, th):
        n = 1 + 0.09 * sin(5 * th + seed) + 0.05 * sin(11 * th + 2 * seed) + 0.04 * sin(3 * th + 7 * ph)
        if ph >= 0:
            return Vector((d.x * n, 0.10 * d.y, d.z * n))
        t = -d.y
        h = (1 - 0.82 * t ** 1.2) * n
        return Vector((d.x / max(1e-4, (abs(d.x) ** 2 + abs(d.z) ** 2) ** 0.5) * (1 - t * t) ** 0.5 * h if True else 0,
                       -(t ** 0.9) * depth / R, d.z / max(1e-4, (abs(d.x) ** 2 + abs(d.z) ** 2) ** 0.5) * (1 - t * t) ** 0.5 * h))
    def rcol(d, p):
        hgt = (p.y - c.y) / depth
        band = 0.5 + 0.5 * sin(hgt * 28 + seed)
        base = lerp3((0.80, 0.63, 0.50), (0.82, 0.58, 0.58), band)
        if hgt > -0.06:
            return (0.40, 0.28, 0.20)
        return lerp3(base, (0.50, 0.48, 0.58), min(1, -hgt))
    blob(name, M_ROCK, c, (R, R, R), nu=16, nv=10, shape=shp, colf=rcol)
    blob(name, M_GRS, c + Vector((0, 0.035, 0)), (R * 1.04, 0.045, R * 1.04), nu=16, nv=6,
         shape=lambda d, ph, th: Vector((d.x * (1 + 0.06 * sin(7 * th)), d.y if d.y > 0 else d.y * 0.5, d.z * (1 + 0.06 * sin(7 * th)))),
         colf=lambda d, p: lerp3((0.36, 0.60, 0.26), (0.66, 0.82, 0.38), max(0, d.y)))
    for i in range(int(R * 40)):
        a = rr.uniform(0, 2 * pi); rd = R * rr.uniform(0.1, 0.85)
        b = c + Vector((cos(a) * rd, 0.07, sin(a) * rd))
        h = rr.uniform(0.04, 0.09)
        tube(name, M_GRS, [b, b + Vector((rr.uniform(-0.02, 0.02), h, rr.uniform(-0.02, 0.02)))],
             lambda t: 0.012 * (1 - t) + 0.001, sides=3, col=lambda t: lerp3((0.40, 0.66, 0.28), (0.78, 0.88, 0.45), t))
    for i in range(nwis):
        a = -pi * 0.15 + (pi * 1.3) * (i + 0.5) / nwis + rr.uniform(-0.15, 0.15)
        top = c + Vector((cos(a) * R * 0.86, -0.02, sin(a) * R * 0.86))
        L = wislen * rr.uniform(0.7, 1.1)
        pts = [top + Vector((0.02 * sin(k * 0.9 + i), -L * k / 12, 0.015 * cos(k * 0.7 + i))) for k in range(13)]
        tube(name, M_WIS, pts, lambda t: 0.042 * (1 - t) ** 0.7 * (0.72 + 0.28 * abs(sin(t * pi * 6))) + 0.004,
             sides=7, col=lambda t: lerp3((0.55, 0.44, 0.86), (0.93, 0.86, 0.98), t))
    return c

def blossom(grp, c, n, r):
    c = Vector(c); n = Vector(n).normalized()
    t1 = n.orthogonal().normalized(); t2 = n.cross(t1)
    rim = []
    for k in range(10):
        a = 2 * pi * k / 10
        rad = r if k % 2 == 0 else r * 0.42
        rim.append(c + (t1 * cos(a) + t2 * sin(a)) * rad + n * (0.008 if k % 2 == 0 else 0.0))
    top = c + n * 0.007; bot = c - n * 0.006
    verts = [top, bot] + rim
    faces = []
    for k in range(10):
        a = 2 + k; b = 2 + (k + 1) % 10
        faces.append((0, a, b)); faces.append((1, b, a))
    cols = [(1.0, 0.93, 0.92), (0.95, 0.60, 0.72)] + [(0.96, 0.52, 0.68) if k % 2 == 0 else (1.0, 0.80, 0.84) for k in range(10)]
    add(grp, M_PET, verts, faces, [(0.5, 0.5)] * 12, cols)
    blob("Static" if grp == "Static" else grp, M_BGL if grp == "Static" else M_PET, c + n * 0.009, (0.007, 0.007, 0.007), nu=4, nv=3)

def spray(grp, ctrl, nbl, seed, rmin=0.022, rmax=0.036):
    rr = random.Random(seed)
    pts = catmull(ctrl, 6)
    tube(grp, M_ROCK, pts, lambda t: 0.012 * (1 - t) + 0.003, sides=5, col=(0.42, 0.28, 0.26))
    for i in range(nbl):
        k = rr.randint(len(pts) // 3, len(pts) - 1)
        c = Vector(pts[k]) + Vector((rr.uniform(-0.05, 0.05), rr.uniform(-0.05, 0.05), rr.uniform(0.0, 0.04)))
        blossom(grp, c, (rr.uniform(-0.4, 0.4), rr.uniform(-0.3, 0.5), 1.0), rr.uniform(rmin, rmax))

island("Island_A", (-1.24, 2.15, 0.36), 0.28, 0.42, 8, 0.55, 3)
island("Island_B", (1.30, 3.42, 0.28), 0.24, 0.36, 6, 0.42, 5)
island("Island_C", (1.36, 1.04, 0.46), 0.15, 0.22, 4, 0.20, 9)
spray("Island_A", [(-1.30, 2.20, 0.40), (-1.22, 2.30, 0.48), (-1.08, 2.36, 0.52)], 7, 11)
spray("Island_B", [(1.36, 3.47, 0.30), (1.26, 3.56, 0.36), (1.12, 3.60, 0.42)], 6, 12)
spray("Island_C", [(1.38, 1.08, 0.48), (1.30, 1.16, 0.52), (1.22, 1.20, 0.55)], 4, 13)
# frame-mounted blossom sprays (static)
spray("Static", [(-1.02, 0.70, 0.30), (-1.10, 0.85, 0.36), (-1.20, 1.02, 0.40), (-1.30, 1.12, 0.44)], 10, 21)
spray("Static", [(1.02, 1.62, 0.30), (1.10, 1.78, 0.36), (1.16, 1.95, 0.40), (1.12, 2.10, 0.44)], 9, 22)
spray("Static", [(-0.62, 3.10, 0.30), (-0.70, 3.24, 0.34), (-0.82, 3.33, 0.38)], 6, 23)

# ================================================================ AZURE RIBBONS (kinetic)
def ribbon(name, ctrl, w=0.05, turns=1.4):
    pivot(name, ctrl[0])
    pts = catmull(ctrl, 8)
    tube(name, M_RIB, pts, lambda t: w * (1 - 0.35 * t), sides=8, sx=1.0, sy=0.13,
         twist=lambda t: turns * pi * t, col=lambda t: lerp3((0.86, 0.96, 1.0), (0.62, 0.80, 1.0), t), uscale=0.5)
    blob("Static", M_GLD, ctrl[0], (0.035, 0.035, 0.03), nu=8, nv=6)
    blob("Static", M_GLOW, Vector(ctrl[0]) + Vector((0, 0, 0.03)), (0.014, 0.014, 0.01), nu=6, nv=4)
ribbon("Ribbon_R", [(1.02, 2.64, 0.36), (1.25, 2.46, 0.44), (1.42, 2.18, 0.40), (1.35, 1.90, 0.46), (1.48, 1.62, 0.38), (1.44, 1.42, 0.44)])
ribbon("Ribbon_L", [(-0.94, 3.12, 0.46), (-1.15, 3.38, 0.42), (-1.40, 3.34, 0.36), (-1.52, 3.05, 0.32), (-1.44, 2.80, 0.40), (-1.50, 2.58, 0.34)], turns=1.1)

# ================================================================ BUILD OBJECTS
ROOT_OBJ = bpy.data.objects.new("SkyGarden_Gate", None)
COL.objects.link(ROOT_OBJ)
PIV_OBJ = {}
def get_pivot(name):
    if name in PIV_OBJ:
        return PIV_OBJ[name]
    pos, parent = PIVOTS[name]
    o = bpy.data.objects.new(name, None)
    o.empty_display_size = 0.1
    COL.objects.link(o)
    if parent:
        po = get_pivot(parent)
        ppos = PIVOTS[parent][0]
        o.parent = po
        o.location = g2b(tuple(pos[i] - ppos[i] for i in range(3)))
    else:
        o.parent = ROOT_OBJ
        o.location = g2b(pos)
    PIV_OBJ[name] = o
    return o

MESH_OBJS = []
for (grp, mat), g in sorted(GEO.items(), key=lambda kv: (kv[0][0], kv[0][1])):
    off = PIVOTS[grp][0] if grp in PIVOTS else (0, 0, 0)
    verts = [g2b((v[0] - off[0], v[1] - off[1], v[2] - off[2])) for v in g["v"]]
    name = f"{grp}_{SHORT[mat]}"
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], g["f"])
    me.validate(clean_customdata=False)
    uvl = me.uv_layers.new(name="UVMap")
    lv = np.zeros(len(me.loops), dtype=np.int32)
    me.loops.foreach_get("vertex_index", lv)
    uvarr = np.array(g["uv"], dtype=np.float32)
    uvl.data.foreach_set("uv", uvarr[lv].ravel())
    ca = me.color_attributes.new(name="COLOR_0", type="FLOAT_COLOR", domain="POINT")
    carr = np.ones((len(verts), 4), dtype=np.float32)
    carr[:, :3] = np.array(g["c"], dtype=np.float32)[: len(verts)]
    ca.data.foreach_set("color", carr.ravel())
    me.color_attributes.active_color = ca
    me.color_attributes.render_color_index = 0
    me.materials.append(MATS[mat])
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=0.0002)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        if e.is_manifold and e.calc_face_angle(0.0) > math.radians(52):
            e.smooth = False
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me)
    COL.objects.link(ob)
    if grp in PIVOTS:
        ob.parent = get_pivot(grp)
    else:
        ob.parent = ROOT_OBJ
    MESH_OBJS.append(ob)
for name in PIVOTS:
    get_pivot(name)
bpy.context.view_layer.update()

# ---------------------------------------------------------------- AO bake into COLOR_0 (ray cast)
allv, allf = [], []
for ob in MESH_OBJS:
    mw = ob.matrix_world; b = len(allv)
    allv.extend([mw @ v.co for v in ob.data.vertices])
    allf.extend([[b + i for i in p.vertices] for p in ob.data.polygons])
bvh = BVHTree.FromPolygons(allv, allf, epsilon=0.0)
DIRS = []
for i in range(14):
    u = (i + 0.5) / 14
    r = math.sqrt(u); a = i * 2.39996
    DIRS.append((r * cos(a), r * sin(a), math.sqrt(max(0.0, 1 - u))))
for ob in MESH_OBJS:
    me = ob.data; mw = ob.matrix_world; rot = mw.to_3x3()
    ca = me.color_attributes["COLOR_0"]
    n = len(me.vertices)
    carr = np.zeros(n * 4, dtype=np.float32); ca.data.foreach_get("color", carr); carr = carr.reshape(n, 4)
    strength = 0.55 if SHORT[me.materials[0].name] in ("Glow", "SunGlow", "BlossomGlow") else 0.8
    for vi, v in enumerate(me.vertices):
        nrm = (rot @ v.normal).normalized()
        o = mw @ v.co + nrm * 0.004
        t1 = nrm.orthogonal().normalized(); t2 = nrm.cross(t1)
        occ = 0.0
        for dx, dy, dz in DIRS:
            d = t1 * dx + t2 * dy + nrm * dz
            hit = bvh.ray_cast(o, d, 0.45)
            if hit[0] is not None:
                occ += 1.0 - hit[3] / 0.45 * 0.5
        ao = 1.0 - strength * occ / len(DIRS)
        ao = max(0.28, ao) ** 1.1
        carr[vi, :3] *= ao
    ca.data.foreach_set("color", carr.ravel())

# ---------------------------------------------------------------- validation
tris = 0; draws = 0
mn = [1e9] * 3; mx = [-1e9] * 3
hole_hits = {}
for ob in MESH_OBJS:
    me = ob.data
    tris += sum(len(p.vertices) - 2 for p in me.polygons)
    draws += 1
    mw = ob.matrix_world
    for v in me.vertices:
        w = mw @ v.co
        g = (w.x, w.z, -w.y)
        for i in range(3):
            mn[i] = min(mn[i], g[i]); mx[i] = max(mx[i], g[i])
        x, y = g[0], g[1]
        inside = (abs(x) < HR - 0.002 and y < SPRING) or (y >= SPRING and x * x + (y - SPRING) ** 2 < (HR - 0.002) ** 2)
        if inside and y > -0.01:
            hole_hits[ob.name] = hole_hits.get(ob.name, 0) + 1
print("TRIS", tris, "DRAWS", draws)
print("BOUNDS min", [round(a, 3) for a in mn], "max", [round(a, 3) for a in mx])
print("HOLE INTRUSIONS", hole_hits)

# ---------------------------------------------------------------- export
glb = os.path.join(OUT, "sky_garden.glb")
kw = dict(filepath=glb, export_format="GLB", export_yup=True, use_selection=False, export_apply=False,
          export_animations=False, export_cameras=False, export_lights=False, export_extras=False,
          export_image_format="AUTO", export_texcoords=True, export_normals=True)
try:
    bpy.ops.export_scene.gltf(**kw, export_vertex_color="ACTIVE", export_all_vertex_colors=False)
except TypeError:
    bpy.ops.export_scene.gltf(**kw, export_colors=True)

# ---------------------------------------------------------------- motion list
M = []
for side, sg in (("L", -1), ("R", 1)):
    M.append({"node": f"Wing_{side}", "kind": "open", "axis": [0, 0, 1], "speed": 1.0, "amount": round(-sg * A_FOLD, 3), "phase": 0})
    M.append({"node": f"Wing_{side}_Fan", "kind": "open", "axis": [0, 0, 1], "speed": 1.0, "amount": round(-sg * B_FOLD, 3), "phase": 0})
    M.append({"node": f"Wing_{side}", "kind": "swing", "axis": [0, 0, 1], "speed": 0.9, "amount": round(-sg * 0.035, 3), "phase": 0, "boost": 0.8})
    M.append({"node": f"Wing_{side}_Fan", "kind": "swing", "axis": [0, 0, 1], "speed": 1.3, "amount": round(-sg * 0.03, 3), "phase": 0.7, "boost": 0.8})
M += [
    {"node": "Sun", "kind": "bob", "axis": [0, 1, 0], "speed": 1.1, "amount": 0.035, "phase": 0},
    {"node": "Sun_Core", "kind": "pulse", "axis": [0, 1, 0], "speed": 2.2, "amount": 0.035, "phase": 0},
    {"node": "Sun_Rays", "kind": "turn", "axis": [0, 0, 1], "speed": 0.32, "amount": 1, "phase": 0, "boost": 1.6},
    {"node": "Sun_Rays_Inner", "kind": "turn", "axis": [0, 0, 1], "speed": -0.55, "amount": 1, "phase": 0, "boost": 1.0},
    {"node": "Island_A", "kind": "bob", "axis": [0, 1, 0], "speed": 0.85, "amount": 0.045, "phase": 0, "boost": 0.5},
    {"node": "Island_A", "kind": "swing", "axis": [0, 1, 0], "speed": 0.35, "amount": 0.10, "phase": 0.5},
    {"node": "Island_B", "kind": "bob", "axis": [0, 1, 0], "speed": 0.75, "amount": 0.04, "phase": 2.1, "boost": 0.5},
    {"node": "Island_B", "kind": "swing", "axis": [0, 1, 0], "speed": 0.30, "amount": 0.12, "phase": 1.7},
    {"node": "Island_C", "kind": "bob", "axis": [0, 1, 0], "speed": 1.0, "amount": 0.035, "phase": 4.2, "boost": 0.5},
    {"node": "Island_C", "kind": "swing", "axis": [0, 1, 0], "speed": 0.42, "amount": 0.15, "phase": 3.0},
    {"node": "Ribbon_R", "kind": "swing", "axis": [0, 0, 1], "speed": 1.5, "amount": 0.05, "phase": 0, "boost": 0.7},
    {"node": "Ribbon_R", "kind": "swing", "axis": [1, 0, 0], "speed": 1.1, "amount": 0.03, "phase": 1.0},
    {"node": "Ribbon_L", "kind": "swing", "axis": [0, 0, 1], "speed": 1.3, "amount": 0.05, "phase": 1.3, "boost": 0.7},
    {"node": "Ribbon_L", "kind": "swing", "axis": [1, 0, 0], "speed": 0.9, "amount": 0.03, "phase": 2.2},
    {"node": "SG_Rim_Glow", "kind": "glow", "axis": [0, 1, 0], "speed": 1.4, "amount": 0.35, "phase": 0, "boost": 1.0},
    {"node": "SG_Sun_Glow", "kind": "glow", "axis": [0, 1, 0], "speed": 0.9, "amount": 0.25, "phase": 0.6},
    {"node": "SG_Feather_Plume", "kind": "glow", "axis": [0, 1, 0], "speed": 1.1, "amount": 0.4, "phase": 1.0, "boost": 1.0},
    {"node": "SG_Blossom_Glow", "kind": "glow", "axis": [0, 1, 0], "speed": 2.0, "amount": 0.5, "phase": 2.0},
]
with open(os.path.join(OUT, "sky_garden.json"), "w") as f:
    json.dump(M, f, indent=1)
with open(os.path.join(OUT, "build_metrics.json"), "w") as f:
    json.dump({"triangles": tris, "mesh_nodes": draws, "bounds_min": mn, "bounds_max": mx,
               "hole_intrusions": hole_hits, "wing_scale": WSC,
               "glb_bytes": os.path.getsize(glb)}, f, indent=1)
print("GLB", glb, os.path.getsize(glb))
