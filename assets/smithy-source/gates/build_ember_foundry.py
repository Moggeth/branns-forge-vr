# Ember Foundry hero gateway - deterministic Blender 4.5 build script.
# Builds in GODOT coordinates (X right, Y up, +Z toward viewer), converts to Blender (x,-z,y)
# at the end and exports output/ember_foundry.glb (+Y up) and output/ember_foundry.json.
import bpy, bmesh, math, random, json, os, sys
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "output")
os.makedirs(OUT, exist_ok=True)
RNG = random.Random(1213)
TAU = math.tau

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for m in list(bpy.data.meshes):
    bpy.data.meshes.remove(m)
for m in list(bpy.data.materials):
    bpy.data.materials.remove(m)
for im in list(bpy.data.images):
    bpy.data.images.remove(im)

# ----------------------------------------------------------------------------- textures
def _grid(grid, size):
    f = grid.shape[0]
    c = np.arange(size) * f / size
    i0 = np.floor(c).astype(int); t = c - i0; i1 = (i0 + 1) % f
    t = t * t * (3 - 2 * t)
    ty = t[:, None]; tx = t[None, :]
    g00 = grid[np.ix_(i0, i0)]; g01 = grid[np.ix_(i0, i1)]
    g10 = grid[np.ix_(i1, i0)]; g11 = grid[np.ix_(i1, i1)]
    return (g00 * (1 - tx) + g01 * tx) * (1 - ty) + (g10 * (1 - tx) + g11 * tx) * ty

def fbm(size, base, octaves, seed, gain=0.5):
    rs = np.random.RandomState(seed)
    out = np.zeros((size, size)); amp = 1.0; tot = 0.0; f = base
    for _ in range(octaves):
        if f > size: break
        out += amp * _grid(rs.rand(f, f), size); tot += amp; amp *= gain; f *= 2
    out /= tot
    return (out - out.min()) / (out.max() - out.min() + 1e-9)

def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)

def voronoi(size, n, seed):
    rs = np.random.RandomState(seed)
    pts = rs.rand(n, 2)
    yy, xx = np.mgrid[0:size, 0:size] / size
    f1 = np.full((size, size), 9.0); f2 = np.full((size, size), 9.0); idx = np.zeros((size, size), int)
    for i, (px, py) in enumerate(pts):
        dx = np.abs(xx - px); dx = np.minimum(dx, 1 - dx)
        dy = np.abs(yy - py); dy = np.minimum(dy, 1 - dy)
        d = np.sqrt(dx * dx + dy * dy)
        m1 = d < f1
        f2 = np.where(m1, f1, np.minimum(f2, d))
        idx = np.where(m1, i, idx)
        f1 = np.where(m1, d, f1)
    return f1, f2, idx

def nrm_from_h(h, strength):
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    n = np.dstack([-dx, -dy, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return n * 0.5 + 0.5

def mix(a, b, t):
    t = t[..., None]
    return np.asarray(a) * (1 - t) + np.asarray(b) * t

def make_image(name, rgb, noncolor=False):
    h, w, _ = rgb.shape
    img = bpy.data.images.new(name, w, h, alpha=False)
    if noncolor:
        img.colorspace_settings.name = "Non-Color"
    rgba = np.concatenate([np.clip(rgb, 0, 1), np.ones((h, w, 1))], axis=2).astype(np.float32)
    img.pixels.foreach_set(rgba.ravel())
    img.file_format = "PNG"
    try:
        img.pack()
    except Exception as e:
        print("pack warn", name, e)
    return img

S = 512
# Oxidized blued iron with rust blooms and heat tint
big = fbm(S, 4, 5, 11); mid = fbm(S, 16, 4, 12); fine = fbm(S, 64, 3, 13)
rust = sstep(0.58, 0.78, big * 0.65 + mid * 0.35)
heat = sstep(0.55, 0.8, fbm(S, 6, 4, 14))
steel = mix((0.25, 0.25, 0.29), (0.30, 0.25, 0.36), heat)
steel = steel * (0.85 + 0.3 * mid[..., None])
iron_alb = mix(steel, mix((0.40, 0.19, 0.08), (0.26, 0.12, 0.06), fine), rust)
iron_orm = np.dstack([np.ones((S, S)), 0.42 + 0.4 * rust + 0.12 * fine, 0.9 - 0.6 * rust])
iron_h = 0.45 * mid + 0.25 * fine - 0.35 * rust * fine
IMG_IRON_A = make_image("EF_tex_iron_albedo", iron_alb)
IMG_IRON_M = make_image("EF_tex_iron_orm", iron_orm, True)
IMG_IRON_N = make_image("EF_tex_iron_normal", nrm_from_h(iron_h, 5.0), True)

# Basalt: columnar facets with incandescent crack network (emission map)
f1, f2, idx = voronoi(S, 26, 21)
edge = f2 - f1
crk = 1 - sstep(0.004, 0.02, edge)
cellr = np.random.RandomState(22).rand(26)[idx]
glowsel = sstep(0.45, 0.62, fbm(S, 4, 3, 23))
glow = crk * glowsel * (0.6 + 0.4 * fbm(S, 32, 2, 24))
bas = np.dstack([0.10 + 0.05 * cellr, 0.09 + 0.035 * cellr, 0.095 + 0.04 * cellr]) * (0.8 + 0.4 * fbm(S, 24, 3, 25))[..., None]
bas = mix(bas, (0.30, 0.07, 0.02), glow)
bas = mix(bas, (0.05, 0.04, 0.04), crk * (1 - glowsel) * 0.8)
bas_h = sstep(0.0, 0.07, edge) * 0.7 + 0.3 * fbm(S, 48, 3, 26)
IMG_BAS_A = make_image("EF_tex_basalt_albedo", bas)
IMG_BAS_N = make_image("EF_tex_basalt_normal", nrm_from_h(bas_h, 7.0), True)
IMG_BAS_E = make_image("EF_tex_basalt_emit", np.dstack([glow, glow * 0.36, glow * 0.06]))

# Dragon hide: overlapping forged iron scales with ember-rust crevices and teal patina
yy, xx = np.mgrid[0:S, 0:S] / S * 8.0
row = np.floor(yy); shift = (row % 2) * 0.5
cx = xx + shift; fu = cx - np.floor(cx) - 0.5; fv = yy - row
r = np.sqrt((fu * 2.0) ** 2 + (1.0 - fv) ** 2)
scale_h = np.clip(1 - r, 0, 1) ** 0.6
groove = 1 - sstep(0.0, 0.12, 1 - r)
hn = fbm(S, 16, 3, 31)
hide = mix((0.24, 0.22, 0.23), (0.31, 0.27, 0.26), scale_h)
hide = hide * (0.8 + 0.35 * hn[..., None])
hide = mix(hide, (0.42, 0.15, 0.05), groove * sstep(0.4, 0.7, fbm(S, 8, 3, 32)))
hide = mix(hide, (0.16, 0.30, 0.30), sstep(0.7, 0.9, fbm(S, 8, 3, 33)) * (1 - scale_h) * 0.7)
IMG_HIDE_A = make_image("EF_tex_hide_albedo", hide)
IMG_HIDE_N = make_image("EF_tex_hide_normal", nrm_from_h(scale_h * 0.8 + 0.2 * hn, 6.0), True)

# Antique bronze with oxidised bands
S2 = 256
bb = fbm(S2, 4, 5, 41)
bands = 0.5 + 0.5 * np.sin(np.mgrid[0:S2, 0:S2][0] / S2 * TAU * 6 + bb * 4)
bron = mix((0.46, 0.29, 0.14), (0.20, 0.14, 0.09), sstep(0.5, 0.85, bb * 0.7 + bands * 0.3))
bron = mix(bron, (0.18, 0.28, 0.22), sstep(0.78, 0.95, fbm(S2, 8, 3, 42)) * 0.8)
IMG_BRONZE_A = make_image("EF_tex_bronze_albedo", bron)

# ----------------------------------------------------------------------------- materials
def lin(c):
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c)

def material(name, base=(0.5, 0.5, 0.5), metal=0.0, rough=0.5, albedo=None, normal=None, orm=None,
             emis_img=None, emis_col=None, emis_str=0.0, nstr=1.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; p = nt.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*lin(base), 1)
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rough
    if albedo:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = albedo
        nt.links.new(t.outputs["Color"], p.inputs["Base Color"])
    if orm:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = orm
        sp = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(t.outputs["Color"], sp.inputs["Color"])
        nt.links.new(sp.outputs["Green"], p.inputs["Roughness"])
        nt.links.new(sp.outputs["Blue"], p.inputs["Metallic"])
    if normal:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = normal
        nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = nstr
        nt.links.new(t.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], p.inputs["Normal"])
    if emis_img:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = emis_img
        nt.links.new(t.outputs["Color"], p.inputs["Emission Color"])
        p.inputs["Emission Strength"].default_value = emis_str
    elif emis_col:
        p.inputs["Emission Color"].default_value = (*lin(emis_col), 1)
        p.inputs["Emission Strength"].default_value = emis_str
    return m

IRON = "EF_OxidizedIron"; BASALT = "EF_BasaltEmber"; HIDE = "EF_DragonHide"; BRONZE = "EF_HornBronze"
BONE = "EF_ToothBone"; PLATE = "EF_NameplateIron"
EYE = "EF_EyeGlow"; MUZZLE = "EF_MuzzleGlow"; MAGMA = "EF_MagmaGlow"; RIM = "EF_RimGlow"
GLOWS = {EYE, MUZZLE, MAGMA, RIM}
MATS = {
    IRON: material(IRON, albedo=IMG_IRON_A, orm=IMG_IRON_M, normal=IMG_IRON_N, nstr=0.8),
    BASALT: material(BASALT, rough=0.82, albedo=IMG_BAS_A, normal=IMG_BAS_N, emis_img=IMG_BAS_E, emis_str=3.0),
    HIDE: material(HIDE, metal=0.7, rough=0.48, albedo=IMG_HIDE_A, normal=IMG_HIDE_N),
    BRONZE: material(BRONZE, metal=0.9, rough=0.36, albedo=IMG_BRONZE_A, normal=IMG_IRON_N, nstr=0.4),
    BONE: material(BONE, base=(0.56, 0.47, 0.36), rough=0.55),
    PLATE: material(PLATE, base=(0.10, 0.08, 0.075), metal=0.65, rough=0.5, normal=IMG_IRON_N, nstr=0.35),
    EYE: material(EYE, base=(0.3, 0.12, 0.02), emis_col=(1.0, 0.62, 0.12), emis_str=9.0),
    MUZZLE: material(MUZZLE, base=(0.25, 0.06, 0.01), emis_col=(1.0, 0.36, 0.05), emis_str=6.0),
    MAGMA: material(MAGMA, base=(0.25, 0.06, 0.01), emis_col=(1.0, 0.42, 0.07), emis_str=5.0),
    RIM: material(RIM, base=(0.3, 0.12, 0.03), emis_col=(1.0, 0.55, 0.20), emis_str=4.0),
}
UVSCALE = {IRON: 1.0, BASALT: 0.9, HIDE: 2.2, BRONZE: 2.0, PLATE: 1.0}

# ----------------------------------------------------------------------------- mesh builder
class B:
    def __init__(s, name, pivot=(0, 0, 0), parent=None):
        s.name = name; s.pivot = Vector(pivot); s.parent = parent
        s.v = []; s.f = []; s.fm = []; s.tint = []; s.mats = []
    def mi(s, m):
        if m not in s.mats: s.mats.append(m)
        return s.mats.index(m)
    def addv(s, p, t=1.0):
        s.v.append(Vector(p)); s.tint.append(t); return len(s.v) - 1
    def face(s, idx, m):
        s.f.append(tuple(idx)); s.fm.append(s.mi(m))

BUILDERS = []
def builder(name, pivot=(0, 0, 0), parent=None):
    b = B(name, pivot, parent); BUILDERS.append(b); return b

def cap(b, ring, mat):
    c = sum((b.v[i] for i in ring), Vector()) / len(ring)
    ci = b.addv(c, b.tint[ring[0]])
    for j in range(len(ring)):
        b.face((ci, ring[j], ring[(j + 1) % len(ring)]), mat)

def loft(b, rings, mat, closed=True, cap0=False, cap1=False, mat_fn=None, tint=1.0, wrap=False):
    base = [[b.addv(p, tint) for p in r] for r in rings]
    n = len(base)
    pairs = [(i, i + 1) for i in range(n - 1)]
    if wrap: pairs.append((n - 1, 0))
    for i, i2 in pairs:
        A = base[i]; Bv = base[i2]
        if len(A) == 1 or len(Bv) == 1:
            ring = Bv if len(A) == 1 else A
            apex = A[0] if len(A) == 1 else Bv[0]
            m = len(ring)
            for j in range(m if closed else m - 1):
                b.face((apex, ring[j], ring[(j + 1) % m]), mat_fn(i, j) if mat_fn else mat)
            continue
        m = len(A)
        for j in range(m if closed else m - 1):
            k = (j + 1) % m
            b.face((A[j], A[k], Bv[k], Bv[j]), mat_fn(i, j) if mat_fn else mat)
    if cap0 and len(base[0]) > 2: cap(b, base[0], mat)
    if cap1 and len(base[-1]) > 2: cap(b, base[-1], mat)

def circle(n, phase=0.0):
    return [(math.cos(TAU * j / n + phase), math.sin(TAU * j / n + phase)) for j in range(n)]

def frames(pts, up=None):
    n = len(pts); T = []
    for i in range(n):
        t = pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]
        T.append(t.normalized())
    N = []
    if up is not None:
        u = Vector(up).normalized()
        for t in T:
            nn = u - t * u.dot(t)
            if nn.length < 1e-5:
                nn = Vector((1, 0, 0)) - t * t.x
            N.append(nn.normalized())
    else:
        t0 = T[0]; ref = Vector((0, 0, 1)) if abs(t0.z) < 0.9 else Vector((1, 0, 0))
        N.append((ref - t0 * ref.dot(t0)).normalized())
        for i in range(1, n):
            q = T[i - 1].rotation_difference(T[i])
            nn = q @ N[-1]; nn = (nn - T[i] * nn.dot(T[i])).normalized(); N.append(nn)
    Bn = [T[i].cross(N[i]).normalized() for i in range(n)]
    return T, N, Bn

def tube(b, pts, radii, mat, seg=12, up=None, prof=None, cap0=True, cap1=True, apex1=False, tint=1.0, mat_fn=None):
    pts = [Vector(p) for p in pts]
    prof = prof or circle(seg)
    T, N, Bn = frames(pts, up)
    rings = []
    for i, p in enumerate(pts):
        r = radii[i]
        rx, ry = (r, r) if not isinstance(r, tuple) else r
        rings.append([p + Bn[i] * (px * rx) + N[i] * (py * ry) for px, py in prof])
    if apex1: rings[-1] = [pts[-1]]
    loft(b, rings, mat, cap0=cap0, cap1=(cap1 and not apex1), tint=tint, mat_fn=mat_fn)

def spline(ctrl, n):
    P = [Vector(c) for c in ctrl]
    P = [P[0] + (P[0] - P[1])] + P + [P[-1] + (P[-1] - P[-2])]
    segs = len(ctrl) - 1; out = []
    for k in range(n):
        u = k / (n - 1) * segs; i = min(int(u), segs - 1); t = u - i
        p0, p1, p2, p3 = P[i], P[i + 1], P[i + 2], P[i + 3]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    return out

def add_bm(b, bm, mat, tint=1.0):
    bm.verts.index_update()
    base = len(b.v)
    for v in bm.verts: b.addv(v.co.copy(), tint)
    for f in bm.faces: b.face([base + v.index for v in f.verts], mat)
    bm.free()

def box(b, c, size, mat, bevel=0.0, segs=1, rot=None, tint=1.0, cuts=0, jitter=0.0, clamp=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    if cuts:
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cuts, use_grid_fill=True)
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=bm.verts[:] + bm.edges[:], offset=bevel, segments=segs, affect="EDGES", profile=0.5, clamp_overlap=True)
    R = rot.to_4x4() if rot is not None else Matrix.Identity(4)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(c)) @ R, verts=bm.verts)
    if jitter:
        for v in bm.verts:
            v.co += Vector((RNG.uniform(-1, 1), RNG.uniform(-1, 1) * 0.6, RNG.uniform(-1, 1))) * jitter
            if clamp: v.co = clamp(v.co)
    add_bm(b, bm, mat, tint)

def ellipsoid(b, c, r, mat, nu=12, nv=8, rot=None, tint=1.0):
    q = rot if rot is not None else Matrix.Identity(3)
    c = Vector(c); rings = []
    for i in range(1, nv):
        th = math.pi * i / nv - math.pi / 2
        rings.append([c + q @ Vector((math.cos(th) * math.cos(TAU * j / nu) * r[0], math.sin(th) * r[1],
                                       math.cos(th) * math.sin(TAU * j / nu) * r[2])) for j in range(nu)])
    loft(b, [[c + q @ Vector((0, -r[1], 0))]] + rings + [[c + q @ Vector((0, r[1], 0))]], mat, tint=tint)

def rivet(b, p, n, r=0.016, mat=IRON):
    n = Vector(n).normalized(); p = Vector(p)
    q = Vector((0, 1, 0)).rotation_difference(n).to_matrix()
    rings = []
    for h, rr in ((-0.006, 1.0), (0.0, 1.0), (0.38, 0.88), (0.66, 0.55)):
        rings.append([p + q @ Vector((math.cos(TAU * j / 8) * rr * r, h * r, math.sin(TAU * j / 8) * rr * r)) for j in range(8)])
    rings.append([p + q @ Vector((0, 0.78 * r, 0))])
    loft(b, rings, mat, cap0=True)

def rot_from(axis_y, hint=(0, 0, 1)):
    """3x3 matrix mapping local +Y to axis_y"""
    return Vector((0, 1, 0)).rotation_difference(Vector(axis_y).normalized()).to_matrix()

def annulus(b, c, r0, r1, z0, z1, mat, n=36, chamfer=0.01, tint=1.0, axis="z"):
    c = Vector(c)
    prof = [(r0, z0), (r1 - chamfer, z0), (r1, z0 + chamfer), (r1, z1 - chamfer), (r1 - chamfer, z1), (r0, z1)]
    rings = []
    for k in range(n):
        a = TAU * k / n; ca, sa = math.cos(a), math.sin(a)
        if axis == "z":
            rings.append([c + Vector((ca * rr, sa * rr, zz)) for rr, zz in prof])
        else:
            rings.append([c + Vector((zz, ca * rr, sa * rr)) for rr, zz in prof])
    loft(b, rings, mat, wrap=True, tint=tint)

# ----------------------------------------------------------------------------- portal rim path
R_IN = 0.84; SPRING = 1.94
L_STR = SPRING; L_ARC = math.pi * R_IN; L_TOT = 2 * L_STR + L_ARC

def rim_pt(s):
    if s <= L_STR:
        return Vector((-R_IN, s, 0)), Vector((-1, 0, 0))
    if s <= L_STR + L_ARC:
        th = math.pi - (s - L_STR) / R_IN
        n = Vector((math.cos(th), math.sin(th), 0))
        return Vector((0, SPRING, 0)) + n * R_IN, n
    return Vector((R_IN, SPRING - (s - L_STR - L_ARC), 0)), Vector((1, 0, 0))

def svals(s0, s1, step_str=0.2, step_arc=0.06):
    out = [s0]; s = s0
    while s < s1 - 1e-6:
        st = step_arc if (L_STR - 1e-6 < s < L_STR + L_ARC - 1e-6) else step_str
        nxt = s + st
        for brk in (L_STR, L_STR + L_ARC):
            if s < brk - 1e-6 < nxt: nxt = brk
        s = min(nxt, s1); out.append(s)
    return out

def rim_sweep(b, ss, prof, mat, jit=None, tint=1.0, caps=True):
    rings = []
    for k, s in enumerate(ss):
        p, n = rim_pt(s)
        ring = []
        for idx, (d, z) in enumerate(prof):
            if jit: d, z = jit(k, idx, d, z)
            ring.append(Vector((p.x + n.x * d, p.y + n.y * d, z)))
        rings.append(ring)
    loft(b, rings, mat, cap0=caps, cap1=caps, tint=tint)

# ============================================================================= STATIC
ST = builder("EF_Static")

# --- iron liner hugging the hole (no gap at z=0), luminous contoured rim trim front and back
liner_ss = svals(0.0, L_TOT, 0.25, 0.055)
rim_sweep(ST, liner_ss, [(0.0, -0.28), (0.02, -0.30), (0.11, -0.30), (0.11, 0.30), (0.02, 0.30), (0.0, 0.28)], IRON, tint=0.92)
for zz in (0.305, -0.305):
    pts = []
    for s in svals(0.0, L_TOT, 0.12, 0.05):
        p, n = rim_pt(s); pts.append(p + n * 0.036 + Vector((0, 0, zz)))
    tube(ST, pts, [(0.021, 0.012)] * len(pts), RIM, seg=10, up=(0, 0, 1))
s = 0.12
while s < L_TOT - 0.05:
    p, n = rim_pt(s)
    rivet(ST, p + n * 0.08 + Vector((0, 0, 0.30)), (0, 0, 1), 0.015)
    rivet(ST, p + n * 0.08 + Vector((0, 0, -0.30)), (0, 0, -1), 0.015)
    s += 0.21

# --- voussoir blocks: jagged basalt alternating with riveted iron, incandescent seams between
blocks = []
def layout(s0, s1, n):
    L = (s1 - s0) / n
    return [(s0 + i * L, s0 + (i + 1) * L) for i in range(n)]
segs = layout(0.50, L_STR, 4) + layout(L_STR, L_STR + L_ARC, 9) + layout(L_STR + L_ARC, L_TOT - 0.50, 4)
GAP = 0.028
for bi, (a, c) in enumerate(segs):
    a2 = a + GAP / 2; c2 = c - GAP / 2
    mid_s = (a + c) / 2
    keystone = abs(mid_s - (L_STR + L_ARC / 2)) < 0.05
    iron = keystone or (bi % 3 == 1)
    D = 0.46 if keystone else (0.36 if iron else RNG.uniform(0.34, 0.42))
    zf = 0.29 if keystone else 0.255
    prof = [(0.11, -0.25), (D - 0.03, -0.25), (D, -0.21), (D, zf - 0.065), (D - 0.05, zf), (0.15, zf), (0.11, zf - 0.03)]
    steps = max(2, int((c2 - a2) / 0.05))
    ss = [a2 + (c2 - a2) * k / steps for k in range(steps + 1)]
    if iron:
        rim_sweep(ST, ss, prof, IRON, tint=RNG.uniform(0.85, 1.0))
        for fr in (0.22, 0.78):
            p, n = rim_pt(a2 + (c2 - a2) * fr)
            for dd in (0.2, D - 0.08):
                rivet(ST, p + n * dd + Vector((0, 0, zf)), (0, 0, 1), 0.02)
    else:
        jt = [[RNG.uniform(-0.035, 0.035) for _ in prof] for _ in ss]
        def jit(k, idx, d, z, jt=jt, D=D):
            if d >= D - 0.06 and 0 < k < len(jt) - 1:
                d += jt[k][idx]
            if idx in (3, 4, 5): z += jt[k][idx] * 0.4
            return d, z
        rim_sweep(ST, ss, prof, BASALT, jit=jit, tint=RNG.uniform(0.8, 1.0))
    blocks.append((a2, c2, D))
for i in range(len(blocks) - 1):
    a = blocks[i][1] - 0.01; c = blocks[i + 1][0] + 0.01
    Dm = min(blocks[i][2], blocks[i + 1][2])
    rim_sweep(ST, [a, (a + c) / 2, c], [(0.13, -0.20), (Dm - 0.045, -0.20), (Dm - 0.045, 0.215), (0.13, 0.215)], MAGMA)

# --- threshold plate (below sill limit)
box(ST, (0, 0.005, 0), (1.86, 0.05, 0.64), IRON, bevel=0.012, tint=0.8)
for x in (-0.78, -0.4, 0.0, 0.4, 0.78):
    for z in (-0.26, 0.26):
        rivet(ST, (x, 0.03, z), (0, 1, 0), 0.012)

# --- basalt plinths with columnar shards
def clampx(sx):
    def f(co):
        x = max(0.945, min(1.605, abs(co.x))) * sx
        return Vector((x, max(-0.02, min(co.y, 0.62)), max(-0.56, min(0.72, co.z))))
    return f
def hexcol(b, base, d, L, r, mat=BASALT, tint=1.0):
    base = Vector(base); d = Vector(d).normalized()
    T, N, Bn = frames([base, base + d * L], up=(0, 0, 1) if abs(d.z) < 0.9 else (1, 0, 0))
    ph = RNG.uniform(0, 1)
    r0 = [base + (Bn[0] * px + N[0] * py) * r for px, py in circle(6, ph)]
    r1 = [base + d * (L - 0.05) + (Bn[0] * px + N[0] * py) * r * 0.97 for px, py in circle(6, ph)]
    tilt = Vector((RNG.uniform(-1, 1), 0, RNG.uniform(-1, 1)))
    r2 = [p + d * (0.05 + 0.06 * tilt.dot((p - base - d * L).normalized())) - (p - base - d * (L - 0.05)) * 0.12 for p in r1]
    loft(b, [r0, r1, r2], mat, cap0=True, cap1=True, tint=tint)

for sx in (-1, 1):
    box(ST, (sx * 1.275, 0.27, 0.07), (0.66, 0.58, 1.22), BASALT, cuts=3, jitter=0.035, clamp=clampx(sx), tint=0.85)
    for (x, z, h, r) in ((1.47, -0.44, 1.05, 0.085), (1.38, -0.47, 0.82, 0.075), (1.50, -0.30, 0.74, 0.07),
                         (1.49, 0.60, 0.95 if sx < 0 else 0.70, 0.075), (1.40, 0.63, 0.62, 0.065), (1.04, 0.62, 0.70, 0.06)):
        hexcol(ST, (sx * x, 0.3, z), (sx * 0.03, 1, 0), h, r, tint=RNG.uniform(0.75, 1.0))

# --- furnace columns, pistons housings, ports, gutters, basins
for sx in (-1, 1):
    X = sx * 1.36; Z = -0.08
    ys = [(0.46, 0.235), (0.56, 0.235), (0.60, 0.20)]
    for yh in (0.95, 1.45, 1.95, 2.42):
        ys += [(yh - 0.05, 0.195), (yh - 0.038, 0.225), (yh + 0.038, 0.225), (yh + 0.05, 0.19)]
    ys += [(2.62, 0.19), (2.66, 0.225), (2.74, 0.24), (2.80, 0.24), (2.86, 0.20), (2.90, 0.17)]
    tube(ST, [(X, y, Z) for y, _ in ys], [r for _, r in ys], IRON, seg=16, up=(0, 0, 1), tint=0.9)
    for yh in (0.95, 1.45, 1.95, 2.42):
        for k in range(7):
            a = math.pi * (0.1 + 0.8 * k / 6)
            rivet(ST, (X + math.cos(a) * 0.226, yh, Z + math.sin(a) * 0.226), (math.cos(a), 0, math.sin(a)), 0.014)
    # piston housing (static)
    PX, PZ = sx * 1.36, 0.27
    hs = [(0.60, 0.10), (0.67, 0.10), (0.675, 0.082), (1.0, 0.082), (1.005, 0.098), (1.06, 0.098), (1.065, 0.082), (1.34, 0.082), (1.345, 0.10), (1.42, 0.10)]
    tube(ST, [(PX, y, PZ) for y, _ in hs], [r for _, r in hs], IRON, seg=14, up=(0, 0, 1))
    for y in (0.82, 1.24):
        box(ST, (PX, y, 0.15), (0.07, 0.06, 0.18), IRON, bevel=0.01)
    for k in range(6):
        a = TAU * k / 6
        rivet(ST, (PX + math.cos(a) * 0.1, 1.42, PZ + math.sin(a) * 0.1), (0, 1, 0), 0.011)
    # furnace port feeding the gutter
    tube(ST, [(X, 2.55, 0.06), (X, 2.55, 0.16)], [0.085, 0.085], IRON, seg=14, up=(0, 1, 0))
    annulus(ST, (X, 2.55, 0.0), 0.045, 0.085, 0.16, 0.19, IRON, n=14)
    ellipsoid(ST, (X, 2.55, 0.165), (0.05, 0.05, 0.015), MAGMA, rot=Matrix.Rotation(math.pi / 2, 3, "X"))
    # magma gutter
    GX, GZ = sx * 1.17, 0.34
    gprof = [(-0.06, -0.04), (0.06, -0.04), (0.06, 0.04), (0.04, 0.04), (0.04, -0.02), (-0.04, -0.02), (-0.04, 0.04), (-0.06, 0.04)]
    rings = [[Vector((GX + px, y, GZ + pz)) for px, pz in gprof] for y in (2.52, 1.6, 0.70)]
    loft(ST, rings, IRON, cap0=True, cap1=True)
    box(ST, (GX, 1.61, GZ - 0.002), (0.078, 1.80, 0.034), MAGMA)
    for y in (1.0, 1.6, 2.2):
        box(ST, (GX, y, GZ - 0.01), (0.15, 0.035, 0.11), IRON, bevel=0.008)
    tube(ST, spline([(sx * 1.32, 2.62, 0.10), (sx * 1.22, 2.60, 0.28), (GX, 2.50, GZ + 0.01)], 8), [0.04] * 8, IRON, seg=10)
    bs = [(0.50, 0.10), (0.56, 0.12), (0.68, 0.125), (0.72, 0.10)]
    tube(ST, [(GX, y, 0.40) for y, _ in bs], [r for _, r in bs], IRON, seg=16, up=(0, 0, 1))
    ellipsoid(ST, (GX, 0.70, 0.40), (0.095, 0.012, 0.095), MAGMA)
    # shoulder basalt clusters flanking the crown
    for k in range(6):
        bx = sx * RNG.uniform(0.98, 1.22); bz = RNG.uniform(-0.40, 0.16)
        h = RNG.uniform(0.45, 0.85)
        d = Vector((sx * RNG.uniform(0.04, 0.2), 1, RNG.uniform(-0.15, 0.05)))
        hexcol(ST, (bx, 2.80, bz), d, h, RNG.uniform(0.07, 0.11), tint=RNG.uniform(0.75, 1.0))
    box(ST, (sx * 1.18, 2.98, -0.12), (0.52, 0.30, 0.58), BASALT, cuts=2, jitter=0.03, tint=0.8)

# chain bracket (left) and gear axle (right)
box(ST, (-1.41, 3.36, 0.22), (0.07, 0.06, 0.50), IRON, bevel=0.012)
annulus(ST, (-1.46, 3.33, 0.44), 0.018, 0.034, -0.012, 0.012, IRON, n=12, chamfer=0.004, axis="x")
tube(ST, [(1.30, 2.95, 0.05), (1.30, 2.95, 0.33)], [0.035, 0.035], IRON, seg=12)
tube(ST, [(1.30, 2.95, 0.30), (1.30, 2.95, 0.44), (1.30, 2.95, 0.46)], [0.045, 0.045, 0.03], IRON, seg=12)

# --- crown mass behind the nameplate, nameplate and its reveal
box(ST, (0, 3.24, -0.03), (1.80, 0.42, 0.56), BASALT, cuts=3, jitter=0.025, tint=0.85)
box(ST, (0, 3.02, -0.03), (1.30, 0.20, 0.62), IRON, bevel=0.02, segs=2, tint=0.8)
box(ST, (0, 2.995, 0.475), (1.80, 0.39, 0.07), PLATE, bevel=0.012, segs=2)
box(ST, (0, 2.995, 0.52), (1.66, 0.26, 0.04), PLATE, bevel=0.004)
for yc in (3.1575, 2.8325):
    box(ST, (0, yc, 0.545), (1.80, 0.065, 0.06), PLATE, bevel=0.012, segs=2)
for xc in (-0.865, 0.865):
    box(ST, (xc, 2.995, 0.545), (0.07, 0.26, 0.06), PLATE, bevel=0.012, segs=2)
for (c, sz) in (((0, 3.121, 0.541), (1.64, 0.008, 0.007)), ((0, 2.869, 0.541), (1.64, 0.008, 0.007)),
                ((-0.826, 2.995, 0.541), (0.008, 0.25, 0.007)), ((0.826, 2.995, 0.541), (0.008, 0.25, 0.007))):
    box(ST, c, sz, MAGMA)
for sx in (-1, 1):
    tube(ST, [(sx * 0.88, 2.995, 0.49), (sx * 0.94, 2.995, 0.49), (sx * 1.0, 2.995, 0.49)], [(0.17, 0.045), (0.14, 0.04), (0.02, 0.01)],
         PLATE, prof=circle(8), up=(0, 0, 1), apex1=True)
    for yc in (3.1575, 2.8325):
        rivet(ST, (sx * 0.865, yc, 0.575), (0, 0, 1), 0.02)
    for k in range(5):
        x = sx * (0.12 + 0.15 * k)
        rivet(ST, (x, 3.1575, 0.575), (0, 0, 1), 0.011); rivet(ST, (x, 2.8325, 0.575), (0, 0, 1), 0.011)
    box(ST, (sx * 0.55, 2.97, 0.37), (0.08, 0.12, 0.16), IRON, bevel=0.01)
    box(ST, (sx * 0.62, 3.26, 0.48), (0.07, 0.16, 0.04), IRON, bevel=0.008)
    # dragon fore-claws gripping the plate corners
    ellipsoid(ST, (sx * 0.88, 3.33, 0.26), (0.17, 0.09, 0.14), HIDE, nu=14, nv=8)
    for k, x in enumerate((0.80, 0.88, 0.96)):
        x *= sx
        pts = spline([(x, 3.36, 0.24), (x, 3.32, 0.46), (x, 3.22, 0.61), (x, 3.135, 0.60)], 10)
        rr = [0.05 * (1 - i / 9) + 0.006 for i in range(10)]
        tube(ST, pts[:4], rr[:4], HIDE, seg=10, cap1=False)
        tube(ST, pts[3:], rr[3:], BONE, seg=10, apex1=True, cap0=False)

# --- neck and halo axle
tube(ST, spline([(0, 3.98, -0.16), (0, 3.86, -0.30), (0, 3.74, -0.38)], 6), [0.30, 0.29, 0.27, 0.24, 0.21, 0.18], HIDE, seg=18)
tube(ST, [(0, 3.70, -0.575), (0, 3.70, -0.34)], [0.075, 0.075], IRON, seg=14)
annulus(ST, (0, 3.70, 0), 0.07, 0.12, -0.36, -0.33, IRON, n=14)

# ============================================================================= DRAGON HEAD
HEAD = builder("Dragon_Head", pivot=(0, 3.90, -0.15))
JAW = builder("Dragon_Jaw", pivot=(0, 3.86, -0.15), parent=HEAD)

def cr1(tab, t):
    ts = [a for a, _ in tab]; vs = [b for _, b in tab]
    i = max(0, min(len(ts) - 2, next((k for k in range(len(ts) - 1) if t <= ts[k + 1]), len(ts) - 2)))
    u = (t - ts[i]) / (ts[i + 1] - ts[i])
    v0 = vs[max(i - 1, 0)]; v1 = vs[i]; v2 = vs[i + 1]; v3 = vs[min(i + 2, len(vs) - 1)]
    return 0.5 * (2 * v1 + (-v0 + v2) * u + (2 * v0 - 5 * v1 + 4 * v2 - v3) * u * u + (-v0 + 3 * v1 - 3 * v2 + v3) * u ** 3)

WT = [(0, 0.40), (0.15, 0.50), (0.35, 0.49), (0.5, 0.43), (0.65, 0.31), (0.8, 0.255), (0.92, 0.235), (1.0, 0.20)]
HT = [(0, 0.30), (0.15, 0.36), (0.35, 0.34), (0.5, 0.28), (0.65, 0.22), (0.8, 0.18), (0.92, 0.16), (1.0, 0.13)]
CY = [(0, 4.02), (0.15, 4.04), (0.35, 4.00), (0.5, 3.93), (0.65, 3.85), (0.8, 3.79), (0.92, 3.76), (1.0, 3.74)]
def gauss(x, m, s): return math.exp(-((x - m) / s) ** 2)
def zt(t): return -0.28 + 0.99 * t
def fround(t):
    f = 1.0
    if t > 0.86: f = math.sqrt(max(0.0, 1 - ((t - 0.86) / 0.142) ** 2))
    if t < 0.06: f = math.sqrt(max(0.0, 1 - ((0.06 - t) / 0.065) ** 2))
    return max(f, 0.18)
def whc(t):
    f = fround(t)
    return cr1(WT, t) * f, cr1(HT, t) * f, cr1(CY, t)
def ybot(t):
    w, h, cy = whc(t); return cy - 0.5 * h

def skull_pt(t, th):
    w, h, cy = whc(t)
    c, s = math.cos(th), math.sin(th)
    px = math.copysign(abs(c) ** 0.8, c); py = math.copysign(abs(s) ** 0.8, s)
    x = w * px; y = h * py
    if py < 0: y *= 0.5
    a = abs(((th + math.pi) % TAU) - math.pi - math.pi / 2) if s > 0 else 9
    if s > 0:
        y += h * 0.13 * math.exp(-((th - math.pi / 2) / 0.22) ** 2) * max(0, min(1, (t - 0.45) / 0.2))
        y += 0.075 * math.exp(-((a - 0.78) / 0.3) ** 2) * gauss(t, 0.40, 0.12)
    side = math.exp(-(math.sin(th) / 0.45) ** 2)
    x *= 1 + 0.16 * side * gauss(t, 0.22, 0.1)
    # eye sockets
    for e in (0.62, math.pi - 0.62):
        da = (th - e + math.pi) % TAU - math.pi
        k = math.exp(-(da / 0.28) ** 2) * gauss(t, 0.45, 0.06)
        x *= 1 - 0.10 * k; y -= 0.03 * k
    return Vector((x, cy + y, zt(t)))

NT, NR = 36, 40
tvals = [0.5 - 0.5 * math.cos(math.pi * k / (NT - 1)) for k in range(NT)]
tvals = [0.5 * a + 0.5 * (k / (NT - 1)) for k, a in enumerate(tvals)]
rings = [[skull_pt(t, TAU * j / NR) for j in range(NR)] for t in tvals]
def skull_mat(i, j):
    t = tvals[i]; th = TAU * (j + 0.5) / NR
    if t > 0.955: return MUZZLE
    if math.pi + 0.55 < th < TAU - 0.55 and 0.2 < t < 0.97: return MUZZLE
    return HIDE
loft(HEAD, rings, HIDE, cap0=True, cap1=True, mat_fn=skull_mat)

def surf_n(t, th):
    p = skull_pt(t, th)
    a = skull_pt(t, th + 0.02) - skull_pt(t, th - 0.02)
    b2 = skull_pt(min(1, t + 0.01), th) - skull_pt(max(0, t - 0.01), th)
    n = b2.cross(a).normalized()
    if n.dot(p - Vector((0, whc(t)[2], p.z))) < 0: n = -n
    return p, n

for sx in (-1, 1):
    th_e = 0.62 if sx > 0 else math.pi - 0.62
    P, Nn = surf_n(0.45, th_e)
    E = P - Nn * 0.012
    q = (Matrix.Rotation(sx * 0.55, 3, "Y") @ Matrix.Rotation(-sx * 0.35, 3, "Z"))
    ellipsoid(HEAD, E, (0.085, 0.042, 0.06), EYE, nu=14, nv=8, rot=q)
    box(HEAD, E + Nn * 0.035, (0.012, 0.06, 0.012), PLATE, rot=q)
    # layered brow plates
    for k in range(3):
        ex = abs(E.x)
        ctrl = [(sx * (0.10 + 0.05 * k), E.y + 0.085 + 0.05 * k, E.z + 0.17 - 0.07 * k),
                (sx * (ex + 0.03 + 0.04 * k), E.y + 0.12 + 0.055 * k, E.z - 0.02 - 0.08 * k),
                (sx * (ex + 0.22 + 0.06 * k), E.y + 0.20 + 0.06 * k, E.z - 0.26 - 0.08 * k)]
        pts = spline(ctrl, 12)
        rr = [(0.095 * (1 - (i / 11) ** 1.5) + 0.01, 0.032 * (1 - (i / 11)) + 0.006) for i in range(12)]
        tube(HEAD, pts, rr, IRON if k != 1 else HIDE, prof=circle(10), up=(sx * 0.25, 1, 0.35), apex1=True, tint=0.95 - 0.07 * k)
        rivet(HEAD, pts[3] + Vector((0, 0.03, 0)), (sx * 0.2, 1, 0.3), 0.014)
    # gill vents with louvres along the snout
    for k, t in enumerate((0.58, 0.655, 0.73)):
        th = 0.12 if sx > 0 else math.pi - 0.12
        P, Nn = surf_n(t, th)
        q2 = rot_from((sx * 0.35 * 0, 1, -0.5)) if False else Matrix.Rotation(-0.45, 3, "X")
        box(HEAD, P - Nn * 0.006, (0.02, 0.10 - 0.012 * k, 0.022), MUZZLE, rot=q2)
        box(HEAD, P + Nn * 0.008 + Vector((0, 0.018, 0.012)), (0.024, 0.11 - 0.012 * k, 0.012), IRON, rot=q2, bevel=0.003)
    # nostrils
    th_n = math.pi / 2 - sx * 0.45
    P, Nn = surf_n(0.925, th_n)
    q3 = Matrix.Rotation(sx * 0.5, 3, "Y")
    ellipsoid(HEAD, P - Nn * 0.004, (0.045, 0.016, 0.03), MUZZLE, rot=q3)
    tube(HEAD, [P + Vector((sx * 0.05 * math.cos(a), 0.012, 0.035 * math.sin(a))) for a in [TAU * i / 12 for i in range(12)]] + [P + Vector((sx * 0.05, 0.012, 0))],
         [0.011] * 13, IRON, seg=6, cap0=True, cap1=True)
    # horns (asymmetric: left ram curl, right up-swept)
    if sx < 0:
        ctrl = [(-0.28, 4.16, -0.10), (-0.55, 4.31, -0.22), (-0.88, 4.40, -0.25), (-1.18, 4.30, -0.14), (-1.32, 4.06, 0.04), (-1.26, 3.86, 0.18), (-1.10, 3.82, 0.24)]
    else:
        ctrl = [(0.28, 4.16, -0.10), (0.55, 4.32, -0.22), (0.84, 4.43, -0.22), (1.07, 4.45, -0.08), (1.22, 4.34, 0.06), (1.22, 4.18, 0.12), (1.10, 4.12, 0.10)]
    pts = spline(ctrl, 44)
    rr = []
    for i in range(44):
        u = i / 43
        rr.append((0.135 * (1 - u) ** 0.85 + 0.008) * (1 + 0.07 * max(0, math.sin(u * TAU * 10))))
    tube(HEAD, pts, rr, BRONZE, seg=14, apex1=True)
    for i0 in (5, 14):
        tube(HEAD, pts[i0:i0 + 3], [rr[i0] + 0.018] * 3, IRON, seg=14)
    # cheek spikes
    for k, t in enumerate((0.12, 0.2, 0.28)):
        th = (0.05 - 0.12 * k) if sx > 0 else math.pi - (0.05 - 0.12 * k)
        P, Nn = surf_n(t, th)
        d = Vector((sx * 0.85, -0.12 + 0.12 * k, -0.55)).normalized()
        pts = [P - Nn * 0.03 + d * (0.26 - 0.04 * k) * (i / 5) ** 1.1 for i in range(6)]
        tube(HEAD, pts, [(0.05 * (1 - i / 5) + 0.006, 0.018) for i in range(6)], IRON, prof=circle(8), up=(0, 1, 0), apex1=True)

# dorsal crest blades
for k, t in enumerate((0.05, 0.13, 0.21, 0.29, 0.37)):
    P, Nn = surf_n(t, math.pi / 2)
    d = Vector((0, 0.45, -0.9)).normalized()
    L = 0.30 - 0.04 * k
    pts = [P - Vector((0, 0.04, 0)) + d * L * (i / 6) for i in range(7)]
    pts = [p + Vector((0, 0.05 * math.sin(math.pi * i / 6), 0)) for i, p in enumerate(pts)]
    tube(HEAD, pts, [(0.016, 0.085 * (1 - i / 6) + 0.008) for i in range(7)], IRON if k % 2 == 0 else HIDE, prof=circle(8), up=(1, 0, 0), apex1=True)

# upper teeth and fangs
for sx in (-1, 1):
    for k, t in enumerate([0.40 + 0.075 * i for i in range(8)]):
        w, h, cy = whc(t)
        fang = (k == 6)
        L = 0.17 if fang else 0.07 + 0.02 * (k % 2)
        r0 = 0.032 if fang else 0.021
        base = Vector((sx * 0.93 * w, cy - 0.3 * h, zt(t)))
        d = Vector((sx * 0.08, -1, 0.18)).normalized()
        pts = [base + d * L * i / 4 + Vector((0, 0, -0.03 * (i / 4) ** 2)) for i in range(5)]
        tube(HEAD, pts, [r0 * (1 - i / 4) + 0.004 for i in range(5)], BONE, seg=8, apex1=True)

# --- jaw
JT = 34
jt = [0.12 + (0.975 - 0.12) * k / (JT - 1) for k in range(JT)]
jrings = []
NA = 18
for t in jt:
    w, h, cy = whc(t)
    wj = 0.86 * w
    yt = ybot(t) - 0.004
    hj = (0.17 + (0.10 - 0.17) * t + 0.035 * gauss(t, 0.82, 0.08)) * max(0.35, fround(t))
    ring = []
    for i in range(NA + 1):
        a = -math.pi * i / NA
        c, s = math.cos(a), math.sin(a)
        ring.append(Vector((wj * math.copysign(abs(c) ** 0.8, c), yt - hj * abs(s) ** 0.9, zt(t))))
    for i in range(1, 6):
        ring.append(Vector((-wj + 2 * wj * i / 6, yt + 0.004, zt(t))))
    jrings.append(ring)
def jaw_mat(i, j):
    return MUZZLE if (j >= NA and 0.18 < jt[i] < 0.95) else HIDE
loft(JAW, jrings, HIDE, cap0=True, cap1=True, mat_fn=jaw_mat)
for sx in (-1, 1):
    for k, t in enumerate([0.44 + 0.085 * i for i in range(6)]):
        w, h, cy = whc(t)
        base = Vector((sx * 0.74 * w, ybot(t) - 0.01, zt(t)))
        L = 0.075 if k != 4 else 0.12
        pts = [base + Vector((0, 1, 0.12)).normalized() * L * i / 3 for i in range(4)]
        tube(JAW, pts, [0.02 * (1 - i / 3) + 0.004 for i in range(4)], BONE, seg=8, apex1=True)
    for k, t in enumerate((0.45, 0.62)):
        w, h, cy = whc(t)
        yb = ybot(t) - 0.12
        P = Vector((sx * 0.80 * w, yb, zt(t)))
        d = Vector((sx * 0.7, -0.5, -0.5)).normalized()
        tube(JAW, [P + d * 0.15 * i / 4 for i in range(5)], [(0.035 * (1 - i / 4) + 0.005, 0.014) for i in range(5)], IRON, prof=circle(8), up=(0, 0, 1), apex1=True)
for k, t in enumerate((0.5, 0.62, 0.74, 0.86)):
    w, h, cy = whc(t)
    hj = (0.17 + (0.10 - 0.17) * t + 0.035 * gauss(t, 0.82, 0.08)) * max(0.35, fround(t))
    P = Vector((0, ybot(t) - hj + 0.02, zt(t)))
    d = Vector((0, -1, -0.45)).normalized()
    tube(JAW, [P + d * (0.12 - 0.01 * k) * i / 4 for i in range(5)], [(0.016, 0.045 * (1 - i / 4) + 0.006) for i in range(5)], IRON, prof=circle(8), up=(0, 0, 1), apex1=True)

# ============================================================================= KINETIC PARTS
CG = builder("Crown_Gear", pivot=(0, 3.70, -0.44))
C0 = Vector((0, 3.70, 0))
annulus(CG, C0, 0.64, 0.78, -0.49, -0.39, IRON, n=48, chamfer=0.015)
annulus(CG, C0, 0.695, 0.725, -0.392, -0.380, MAGMA, n=48, chamfer=0.003)
annulus(CG, C0, 0.075, 0.17, -0.50, -0.37, IRON, n=20)
for k in range(30):
    a = TAU * k / 30
    box(CG, C0 + Vector((math.cos(a) * 0.805, math.sin(a) * 0.805, -0.44)), (0.07, 0.07, 0.085), IRON,
        rot=Matrix.Rotation(a - math.pi / 2, 3, "Z"), bevel=0.008)
for k in range(7):
    a = TAU * k / 7 + 0.2
    mid = C0 + Vector((math.cos(a), math.sin(a), 0)) * 0.41 + Vector((0, 0, -0.44))
    box(CG, mid, (0.07, 0.50, 0.05), IRON, rot=Matrix.Rotation(a - math.pi / 2, 3, "Z"), bevel=0.01, tint=0.9)
    rivet(CG, C0 + Vector((math.cos(a) * 0.71, math.sin(a) * 0.71, -0.385)), (0, 0, 1), 0.016)

GR = builder("Side_Gear_R", pivot=(1.30, 2.95, 0.37))
G0 = Vector((1.30, 2.95, 0))
annulus(GR, G0, 0.18, 0.235, 0.33, 0.41, IRON, n=40, chamfer=0.01)
annulus(GR, G0, 0.035, 0.07, 0.32, 0.43, IRON, n=14)
annulus(GR, G0, 0.198, 0.214, 0.409, 0.415, MAGMA, n=40, chamfer=0.002)
for k in range(16):
    a = TAU * k / 16
    box(GR, G0 + Vector((math.cos(a) * 0.255, math.sin(a) * 0.255, 0.37)), (0.05, 0.05, 0.07), IRON,
        rot=Matrix.Rotation(a - math.pi / 2, 3, "Z"), bevel=0.006)
for k in range(5):
    a = TAU * k / 5
    box(GR, G0 + Vector((math.cos(a) * 0.125, math.sin(a) * 0.125, 0.37)), (0.04, 0.12, 0.035), IRON, rot=Matrix.Rotation(a - math.pi / 2, 3, "Z"), bevel=0.006)

for sx, nm in ((-1, "Piston_L"), (1, "Piston_R")):
    PB = builder(nm, pivot=(sx * 1.36, 1.42, 0.27))
    X = sx * 1.36
    tube(PB, [(X, 1.25, 0.27), (X, 2.12, 0.27)], [0.036, 0.036], IRON, seg=12, up=(0, 0, 1), tint=1.0)
    tube(PB, [(X, 1.43, 0.27), (X, 1.48, 0.27)], [0.055, 0.055], IRON, seg=12, up=(0, 0, 1))
    box(PB, (X, 2.17, 0.27), (0.17, 0.10, 0.12), IRON, bevel=0.015, segs=2)
    tube(PB, [(X - 0.12, 2.17, 0.27), (X + 0.12, 2.17, 0.27)], [0.032, 0.032], IRON, seg=12)
    for dx in (-0.05, 0.05):
        rivet(PB, (X + dx, 2.17, 0.33), (0, 0, 1), 0.013)
    ellipsoid(PB, (X, 2.225, 0.27), (0.04, 0.012, 0.04), MAGMA)

CH = builder("Chain_L", pivot=(-1.46, 3.32, 0.44))
A0 = Vector((-1.46, 3.32, 0.44))
for i in range(14):
    c = A0 + Vector((0, -0.05 - i * 0.098, 0))
    ax = Vector((1, 0, 0)) if i % 2 == 0 else Vector((0, 0, 1))
    path = []; tang = []; outw = []
    a_h, rr = 0.03, 0.034
    for k in range(16):
        u = TAU * k / 16
        if k < 8:
            ang = math.pi * k / 7 if False else math.pi * (k / 8.0)
        cyc = Vector((0, 1 if math.sin(u) >= 0 else -1, 0)) * a_h
        o = ax * math.cos(u) + Vector((0, math.sin(u), 0))
        path.append(c + cyc + o * rr); outw.append(o.normalized())
    nrm_plane = ax.cross(Vector((0, 1, 0))).normalized()
    rings = [[p + (outw[k] * math.cos(TAU * j / 6) + nrm_plane * math.sin(TAU * j / 6)) * 0.011 for j in range(6)] for k, p in enumerate(path)]
    loft(CH, rings, IRON, wrap=True, tint=0.95)
cc = A0 + Vector((0, -1.52, 0))
annulus(CH, cc + Vector((0, 0.11, 0)), 0.0, 0.0, 0, 0, IRON, n=3) if False else None
for yy2 in (0.11, -0.11):
    tube(CH, [cc + Vector((0.085 * math.cos(TAU * k / 12), yy2, 0.085 * math.sin(TAU * k / 12))) for k in range(13)], [0.012] * 13, IRON, seg=6)
for k in range(6):
    a = TAU * k / 6
    pts = [cc + Vector((math.cos(a) * 0.085 * (0.75 + 0.25 * math.sin(math.pi * i / 6)), 0.11 - 0.22 * i / 6, math.sin(a) * 0.085 * (0.75 + 0.25 * math.sin(math.pi * i / 6)))) for i in range(7)]
    tube(CH, pts, [0.01] * 7, IRON, seg=6)
ellipsoid(CH, cc, (0.055, 0.075, 0.055), MAGMA, nu=12, nv=8)
tube(CH, [cc + Vector((0, 0.11, 0)), cc + Vector((0, 0.19, 0))], [0.014, 0.014], IRON, seg=8)
box(CH, cc + Vector((0, -0.13, 0)), (0.06, 0.04, 0.06), IRON, bevel=0.01)

# ============================================================================= mesh creation
MCONV = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
OBJS = {}
for b in BUILDERS:
    me = bpy.data.meshes.new(b.name + "_mesh")
    me.from_pydata([tuple(v) for v in b.v], [], b.f)
    me.validate(clean_customdata=False)
    for m in b.mats: me.materials.append(MATS[m])
    for i, p in enumerate(me.polygons):
        p.material_index = b.fm[i] if i < len(b.fm) else 0
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(b.name, me)
    bpy.context.scene.collection.objects.link(ob)
    OBJS[b.name] = (ob, b)

# box-projected UVs (world-space, Godot coords)
for name, (ob, b) in OBJS.items():
    me = ob.data
    uv = me.uv_layers.new(name="UVMap")
    co = [v.co for v in me.vertices]
    for p in me.polygons:
        n = p.normal; ax = max(range(3), key=lambda i: abs(n[i]))
        sc = UVSCALE.get(b.mats[p.material_index], 1.0)
        for li in p.loop_indices:
            v = co[me.loops[li].vertex_index]
            if ax == 0: u, w = v.z * math.copysign(1, n.x), v.y
            elif ax == 1: u, w = v.x, v.z * math.copysign(1, n.y)
            else: u, w = v.x * math.copysign(1, n.z), v.y
            uv.data[li].uv = (u * sc, w * sc)

# ambient occlusion + cavity / wear vertex colours (COLOR_0)
allv = []; allp = []
for name, (ob, b) in OBJS.items():
    off = len(allv)
    allv += [v.co.copy() for v in ob.data.vertices]
    allp += [[off + i for i in p.vertices] for p in ob.data.polygons]
BVH = BVHTree.FromPolygons(allv, allp)
DIRS = []
for k in range(10):
    z = 0.25 + 0.7 * (k % 5) / 4
    a = k * 2.399
    rr = math.sqrt(1 - z * z)
    DIRS.append((rr * math.cos(a), rr * math.sin(a), z))
for name, (ob, b) in OBJS.items():
    me = ob.data
    nv = len(me.vertices)
    glowv = [False] * nv
    for p in me.polygons:
        if b.mats[p.material_index] in GLOWS:
            for vi in p.vertices: glowv[vi] = True
    cav = [0.0] * nv; cnt = [0] * nv
    for e in me.edges:
        i0, i1 = e.vertices
        p0 = me.vertices[i0].co; p1 = me.vertices[i1].co
        d = (p1 - p0)
        if d.length < 1e-7: continue
        d.normalize()
        cav[i0] += me.vertices[i0].normal.dot(d); cnt[i0] += 1
        cav[i1] -= me.vertices[i1].normal.dot(d); cnt[i1] += 1
    attr = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    cols = []
    for i, v in enumerate(me.vertices):
        if glowv[i]:
            cols += [1.0, 1.0, 1.0, 1.0]; continue
        n = v.normal
        t1 = n.orthogonal().normalized(); t2 = n.cross(t1)
        org = v.co + n * 0.004
        hits = 0.0
        for dx, dy, dz in DIRS:
            d = t1 * dx + t2 * dy + n * dz
            h = BVH.ray_cast(org, d, 0.45)
            if h[0] is not None:
                hits += 1.0 - (h[3] / 0.45) * 0.5
        ao = 1.0 - 0.8 * hits / len(DIRS)
        c = cav[i] / max(cnt[i], 1)
        conc = max(0.0, min(1.0, c * 3.0)); wear = max(0.0, min(1.0, -c * 3.0))
        base = b.tint[i] if i < len(b.tint) else 1.0
        val = 0.86 * base * ao * (1 - 0.4 * conc)
        soot = max(0.0, min(1.0, (v.co.y - 3.4) / 1.2)) * 0.12
        r_ = min(1.0, val + wear * 0.16); g_ = min(1.0, val * (1 - soot) + wear * 0.11); b_ = min(1.0, val * (1 - soot * 1.4) + wear * 0.06)
        cols += [r_, g_, b_, 1.0]
    attr.data.foreach_set("color", cols)
    me.color_attributes.active_color = attr
    try:
        me.color_attributes.render_color_index = me.color_attributes.active_color_index
    except Exception:
        pass

# validation in Godot space (rest pose)
def hole_top(x): return SPRING + math.sqrt(max(0.0, R_IN * R_IN - x * x))
mn = Vector((9, 9, 9)); mx = Vector((-9, -9, -9)); viol = {}; clear_v = {}
for name, (ob, b) in OBJS.items():
    for v in ob.data.vertices:
        c = v.co
        for i in range(3): mn[i] = min(mn[i], c[i]); mx[i] = max(mx[i], c[i])
        if abs(c.x) < R_IN - 0.003 and 0.045 < c.y < hole_top(c.x) - 0.003:
            viol[name] = viol.get(name, 0) + 1
        if abs(c.x) < 0.70 and c.y < 2.12 and c.y > 0.045:
            clear_v[name] = clear_v.get(name, 0) + 1
print("BOUNDS godot min", tuple(round(x, 3) for x in mn), "max", tuple(round(x, 3) for x in mx))
print("HOLE VIOLATIONS", viol, "CLEARANCE", clear_v)
for name, (ob, b) in OBJS.items():
    xs = [v.co.x for v in ob.data.vertices]; ys = [v.co.y for v in ob.data.vertices]; zs = [v.co.z for v in ob.data.vertices]
    print("OBJ", name, "x", round(min(xs), 3), round(max(xs), 3), "y", round(min(ys), 3), round(max(ys), 3), "z", round(min(zs), 3), round(max(zs), 3), "verts", len(xs))

# convert to Blender space with pivots
root = bpy.data.objects.new("EmberFoundry_Gate", None)
bpy.context.scene.collection.objects.link(root)
tris = 0
for name, (ob, b) in OBJS.items():
    me = ob.data
    me.transform(MCONV @ Matrix.Translation(-b.pivot))
    try:
        me.shade_smooth()
        me.set_sharp_from_angle(angle=math.radians(40))
    except Exception as e:
        print("smooth warn", e)
    me.calc_loop_triangles(); tris += len(me.loop_triangles)
    if b.parent is not None:
        ob.parent = OBJS[b.parent.name][0]
        ob.location = (MCONV @ (b.pivot - b.parent.pivot).to_4d()).to_3d()
    else:
        ob.parent = root
        ob.location = (MCONV @ b.pivot.to_4d()).to_3d()
print("TRIANGLES", tris)

# ============================================================================= export
glb = os.path.join(OUT, "ember_foundry.glb")
kw = dict(filepath=glb, export_format="GLB", export_yup=True, export_apply=True, use_selection=False,
          export_materials="EXPORT", export_image_format="JPEG", export_jpeg_quality=90,
          export_vertex_color="ACTIVE", export_all_vertex_colors=False, export_animations=False,
          export_cameras=False, export_lights=False, export_extras=False)
for _ in range(12):
    try:
        bpy.ops.export_scene.gltf(**kw); break
    except TypeError as e:
        msg = str(e); bad = [k for k in list(kw) if k in msg and k != "filepath"]
        if not bad: raise
        print("drop export kw", bad[0]); kw.pop(bad[0])

motions = [
    {"node": "Dragon_Jaw", "kind": "open", "axis": [1, 0, 0], "speed": 1.6, "amount": 0.30, "phase": 0.0},
    {"node": "Dragon_Jaw", "kind": "swing", "axis": [1, 0, 0], "speed": 1.9, "amount": 0.025, "phase": 0.0, "boost": 1.5},
    {"node": "Dragon_Head", "kind": "pulse", "axis": [0, 1, 0], "speed": 1.25, "amount": 0.012, "phase": 0.0, "boost": 1.2},
    {"node": "Dragon_Head", "kind": "swing", "axis": [1, 0, 0], "speed": 0.55, "amount": 0.02, "phase": 1.1},
    {"node": "Crown_Gear", "kind": "turn", "axis": [0, 0, 1], "speed": 0.16, "amount": 1, "phase": 0.0, "boost": 2.5},
    {"node": "Side_Gear_R", "kind": "turn", "axis": [0, 0, 1], "speed": -0.55, "amount": 1, "phase": 0.0, "boost": 2.0},
    {"node": "Piston_L", "kind": "bob", "axis": [0, 1, 0], "speed": 2.2, "amount": 0.085, "phase": 0.0, "boost": 1.2},
    {"node": "Piston_R", "kind": "bob", "axis": [0, 1, 0], "speed": 2.2, "amount": 0.085, "phase": 3.1416, "boost": 1.2},
    {"node": "Piston_L", "kind": "slide", "axis": [0, 1, 0], "speed": 1.4, "amount": 0.06, "phase": 0.0},
    {"node": "Piston_R", "kind": "slide", "axis": [0, 1, 0], "speed": 1.4, "amount": 0.06, "phase": 0.0},
    {"node": "Chain_L", "kind": "swing", "axis": [0, 0, 1], "speed": 1.1, "amount": 0.03, "phase": 0.4, "boost": 0.8},
    {"node": "EF_EyeGlow", "kind": "glow", "axis": [0, 1, 0], "speed": 2.1, "amount": 0.35, "phase": 0.0, "boost": 2.5},
    {"node": "EF_MuzzleGlow", "kind": "glow", "axis": [0, 1, 0], "speed": 1.25, "amount": 0.55, "phase": 0.0, "boost": 3.0},
    {"node": "EF_MagmaGlow", "kind": "glow", "axis": [0, 1, 0], "speed": 0.9, "amount": 0.25, "phase": 0.8, "boost": 1.0},
    {"node": "EF_RimGlow", "kind": "glow", "axis": [0, 1, 0], "speed": 0.7, "amount": 0.2, "phase": 0.0, "boost": 1.5},
    {"node": "EF_BasaltEmber", "kind": "glow", "axis": [0, 1, 0], "speed": 0.5, "amount": 0.3, "phase": 2.0, "boost": 0.8},
]
with open(os.path.join(OUT, "ember_foundry.json"), "w") as f:
    json.dump(motions, f, indent=1)
with open(os.path.join(OUT, "build_metrics.json"), "w") as f:
    json.dump({"triangles": tris, "bounds_min": list(mn), "bounds_max": list(mx), "hole_violations": viol,
               "clearance_violations": clear_v, "glb_bytes": os.path.getsize(glb)}, f, indent=1)
print("DONE", glb, os.path.getsize(glb))
