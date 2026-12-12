# Copperpot homecoming gate - forge_yard
# Deterministic Blender 4.5 build script. Run:
#   blender -b -t 2 --factory-startup --python-exit-code 1 -P src/build_forge_yard.py
# All geometry authored in GODOT coordinates (X right, Y up, +Z to viewer), converted to Blender (x,-z,y).
import bpy, bmesh, math, random, os, json, tempfile, struct
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'output')
os.makedirs(OUT, exist_ok=True)
texture_dir = tempfile.TemporaryDirectory(prefix='forge_yard_', dir=OUT)
TMP = texture_dir.name
GLB = os.path.join(OUT, 'forge_yard.glb')
pi = math.pi
rng = random.Random(1213)

bpy.ops.wm.read_factory_settings(use_empty=True)

# ------------------------------------------------------------------ textures
def vnoise(S, cx, cy, seed):
    r = np.random.default_rng(seed)
    g = r.random((cy, cx))
    xs = np.arange(S) / S * cx; ys = np.arange(S) / S * cy
    x0 = np.floor(xs).astype(int); fx = xs - x0; fx = fx * fx * (3 - 2 * fx); x1 = (x0 + 1) % cx
    y0 = np.floor(ys).astype(int); fy = ys - y0; fy = fy * fy * (3 - 2 * fy); y1 = (y0 + 1) % cy
    a = g[np.ix_(y0, x0)]; b = g[np.ix_(y0, x1)]; c = g[np.ix_(y1, x0)]; d = g[np.ix_(y1, x1)]
    FX = fx[None, :]; FY = fy[:, None]
    return (a * (1 - FX) + b * FX) * (1 - FY) + (c * (1 - FX) + d * FX) * FY

def fbm(S, cx, cy, octs, seed, gain=0.5):
    s = np.zeros((S, S)); amp = 1.0; tot = 0.0
    for o in range(octs):
        s += amp * vnoise(S, cx * 2 ** o, cy * 2 ** o, seed + o * 17); tot += amp; amp *= gain
    return s / tot

def lerp3(a, b, t):
    t = np.clip(t, 0, 1)[..., None]
    return np.array(a)[None, None, :] * (1 - t) + np.array(b)[None, None, :] * t

def sstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1); return t * t * (3 - 2 * t)

def normal_from_h(h, s):
    dx = np.roll(h, -1, 1) - np.roll(h, 1, 1); dy = np.roll(h, -1, 0) - np.roll(h, 1, 0)
    n = np.dstack((-dx * s, -dy * s, np.ones_like(h)))
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return n * 0.5 + 0.5

IMG = {}
def make_image(name, arr, noncolor=False):
    h, w, _ = arr.shape
    img = bpy.data.images.new(name, w, h, alpha=False)
    rgba = np.ones((h, w, 4), np.float32); rgba[..., :3] = np.clip(arr, 0, 1)
    img.pixels.foreach_set(rgba.ravel())
    p = os.path.join(TMP, name + '.png')
    img.filepath_raw = p; img.file_format = 'PNG'; img.save()
    if noncolor:
        img.colorspace_settings.name = 'Non-Color'
    IMG[name] = img

def build_textures():
    S = 512
    u = np.linspace(0, 1, S, endpoint=False)[None, :]
    warp = fbm(S, 3, 2, 3, 11)
    streak = fbm(S, 40, 3, 3, 21)
    rings = np.sin(2 * pi * (u * 7 + warp * 2.2))
    t = 0.5 + 0.22 * rings + 0.5 * (streak - 0.5) + 0.25 * (warp - 0.5)
    make_image('FY_tex_oak_albedo', lerp3((0.42, 0.23, 0.10), (0.80, 0.53, 0.27), t))
    make_image('FY_tex_oak_stained_albedo', lerp3((0.12, 0.055, 0.035), (0.36, 0.18, 0.09), t))
    make_image('FY_tex_wood_normal', normal_from_h(0.35 * rings + 1.2 * streak, 3.0), True)
    base = fbm(S, 6, 6, 5, 31)
    crack = np.abs(fbm(S, 5, 5, 3, 41) - 0.5)
    c = sstep(0.0, 0.035, crack)
    col = lerp3((0.34, 0.27, 0.21), (0.64, 0.55, 0.43), base) * (0.5 + 0.5 * c)[..., None]
    moss = np.clip((fbm(S, 3, 3, 3, 51) - 0.56) * 4, 0, 1) * 0.45
    col = col * (1 - moss[..., None]) + np.array((0.26, 0.33, 0.15))[None, None, :] * moss[..., None]
    make_image('FY_tex_stone_albedo', col)
    make_image('FY_tex_stone_normal', normal_from_h(base * 0.8 + c * 0.5, 5.0), True)
    S2 = 256
    b2 = fbm(S2, 4, 4, 4, 61)
    pat = sstep(0.56, 0.72, fbm(S2, 3, 3, 4, 63))
    cu = lerp3((0.62, 0.30, 0.16), (0.90, 0.52, 0.30), b2)
    cu = cu * (1 - pat[..., None]) + np.array((0.25, 0.56, 0.48))[None, None, :] * pat[..., None]
    make_image('FY_tex_copper_albedo', cu)
    g = fbm(S2, 4, 4, 4, 71); st = fbm(S2, 2, 20, 2, 73)
    make_image('FY_tex_peacock_glaze', lerp3((0.04, 0.27, 0.33), (0.18, 0.58, 0.56), 0.6 * g + 0.4 * st))
    uu = np.linspace(0, 1, S2, endpoint=False)
    weave = 0.5 + 0.5 * np.sin(2 * pi * uu[None, :] * 80) * np.sin(2 * pi * uu[:, None] * 80)
    make_image('FY_tex_crimson_cloth', lerp3((0.40, 0.025, 0.04), (0.74, 0.10, 0.09), 0.65 * fbm(S2, 4, 6, 3, 81) + 0.35 * weave))

build_textures()

# ------------------------------------------------------------------ materials
MATS = {}
UVSCALE = {}
def mat(name, base=(1, 1, 1), tex=None, nrm=None, rough=0.6, metal=0.0, emis=None, estr=0.0, nstr=0.6, uvs=1.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*base, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if tex:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = IMG[tex]
        nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
    if nrm:
        t2 = nt.nodes.new('ShaderNodeTexImage'); t2.image = IMG[nrm]
        nm = nt.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = nstr
        nt.links.new(t2.outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
    if emis:
        b.inputs['Emission Color'].default_value = (*emis, 1)
        b.inputs['Emission Strength'].default_value = estr
    MATS[name] = m; UVSCALE[name] = uvs

mat('FY_Oak_Carved', tex='FY_tex_oak_albedo', nrm='FY_tex_wood_normal', rough=0.62, uvs=1.1)
mat('FY_Oak_Stained', tex='FY_tex_oak_stained_albedo', nrm='FY_tex_wood_normal', rough=0.5, uvs=1.1)
mat('FY_Nameplate_Walnut', tex='FY_tex_oak_stained_albedo', nrm='FY_tex_wood_normal', rough=0.42, nstr=0.35, uvs=0.7)
mat('FY_Hearth_Stone', tex='FY_tex_stone_albedo', nrm='FY_tex_stone_normal', rough=0.86, nstr=0.9, uvs=0.8)
mat('FY_Copper_Flashing', tex='FY_tex_copper_albedo', rough=0.36, metal=0.85, uvs=1.6)
mat('FY_Peacock_Tile', tex='FY_tex_peacock_glaze', rough=0.26, metal=0.05, uvs=2.2)
mat('FY_Crimson_Pennant', tex='FY_tex_crimson_cloth', rough=0.82, uvs=3.0)
mat('FY_Wrought_Iron', base=(0.075, 0.06, 0.055), rough=0.5, metal=0.75)
mat('FY_Gilt_Brass', base=(0.86, 0.58, 0.24), rough=0.3, metal=1.0)
mat('FY_Bell_Bronze', base=(0.56, 0.34, 0.16), rough=0.3, metal=1.0)
mat('FY_Crimson_Enamel', base=(0.52, 0.03, 0.045), rough=0.18)
mat('FY_Sun_Enamel_Glow', base=(1.0, 0.62, 0.12), rough=0.2, emis=(1.0, 0.52, 0.10), estr=2.4)
mat('FY_Lantern_Glow', base=(1.0, 0.72, 0.36), rough=0.3, emis=(1.0, 0.56, 0.20), estr=3.2)
mat('FY_Rim_Ember_Glow', base=(1.0, 0.5, 0.16), rough=0.3, emis=(1.0, 0.40, 0.09), estr=2.6)
mat('FY_Millrace_Glow', base=(0.10, 0.42, 0.50), rough=0.08, emis=(0.12, 0.62, 0.72), estr=1.3)
GLOWS = {'FY_Sun_Enamel_Glow', 'FY_Lantern_Glow', 'FY_Rim_Ember_Glow', 'FY_Millrace_Glow'}

# ------------------------------------------------------------------ geometry store (Godot coords)
PARTS = {}
PIVOT = {}
PARENT = {}
def group(name, pivot, parent=None):
    PIVOT[name] = tuple(pivot); PARENT[name] = parent; PARTS.setdefault(name, [])

def add(g, m, vf, tint=(1, 1, 1), M=None, jit=0.05):
    verts, faces = vf
    if M is not None:
        verts = [tuple(M @ Vector(v)) for v in verts]
    j = 1 + rng.uniform(-jit, jit)
    col = (tint[0] * j, tint[1] * j, tint[2] * j)
    if g == 'static':
        g = 'Gate_' + m[3:]
        if g not in PIVOT: group(g, (0, 0, 0))
    PARTS[g].append((m, [tuple(v) for v in verts], faces, col))

def xf(vf, M):
    return [tuple(M @ Vector(v)) for v in vf[0]], vf[1]

def T(x, y, z): return Matrix.Translation((x, y, z))
def RX(a): return Matrix.Rotation(a, 4, 'X')
def RY(a): return Matrix.Rotation(a, 4, 'Y')
def RZ(a): return Matrix.Rotation(a, 4, 'Z')

def area(p): return 0.5 * sum(p[i - 1][0] * p[i][1] - p[i][0] * p[i - 1][1] for i in range(len(p)))

def poly_offset(pts, d):
    n = len(pts); out = []
    for i in range(n):
        p0 = pts[i - 1]; p1 = pts[i]; p2 = pts[(i + 1) % n]
        def nr(e):
            l = math.hypot(*e) or 1.0; return (e[1] / l, -e[0] / l)
        n1 = nr((p1[0] - p0[0], p1[1] - p0[1])); n2 = nr((p2[0] - p1[0], p2[1] - p1[1]))
        m = (n1[0] + n2[0], n1[1] + n2[1]); ml = math.hypot(*m) or 1.0; m = (m[0] / ml, m[1] / ml)
        c = max(m[0] * n1[0] + m[1] * n1[1], 0.4)
        out.append((p1[0] + m[0] * d / c, p1[1] + m[1] * d / c))
    return out

def prism(pts, z0, z1, bev=0.0):
    if area(pts) < 0: pts = pts[::-1]
    n = len(pts)
    if bev > 0:
        ins = poly_offset(pts, -bev)
        rings = [(ins, z0), (pts, z0 + bev), (pts, z1 - bev), (ins, z1)]
    else:
        rings = [(pts, z0), (pts, z1)]
    V = []; F = []
    for rp, z in rings: V += [(p[0], p[1], z) for p in rp]
    R = len(rings)
    for r in range(R - 1):
        for i in range(n):
            a = r * n + i; b = r * n + (i + 1) % n
            F.append((a, b, b + n, a + n))
    F.append(tuple(range(n))[::-1]); F.append(tuple(range((R - 1) * n, R * n)))
    return V, F

def box(c, s, bev=0.015, M=None):
    hx, hy = s[0] / 2, s[1] / 2
    b = min(bev, hx * 0.4, hy * 0.4)
    if b > 0.0005:
        pts = [(-hx + b, -hy), (hx - b, -hy), (hx, -hy + b), (hx, hy - b), (hx - b, hy), (-hx + b, hy), (-hx, hy - b), (-hx, -hy + b)]
    else:
        pts = [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]
    vf = prism(pts, -s[2] / 2, s[2] / 2, min(bev, s[2] * 0.4))
    TT = Matrix.Translation(c)
    if M is not None: TT = TT @ M
    return xf(vf, TT)

def lathe(prof, n=16, M=None, caps=True):
    V = []; F = []
    for (r, y) in prof:
        for i in range(n):
            a = 2 * pi * i / n; V.append((r * math.cos(a), y, r * math.sin(a)))
    P = len(prof)
    for j in range(P - 1):
        for i in range(n):
            a = j * n + i; b = j * n + (i + 1) % n; F.append((a, b, b + n, a + n))
    if caps:
        if prof[0][0] > 1e-4: F.append(tuple(range(n)))
        if prof[-1][0] > 1e-4: F.append(tuple(range((P - 1) * n, P * n)))
    if M is not None: return xf((V, F), M)
    return V, F

def cyl_between(p0, p1, r, n=8):
    p0 = Vector(p0); p1 = Vector(p1); d = p1 - p0; L = d.length
    q = Vector((0, 1, 0)).rotation_difference(d.normalized()).to_matrix().to_4x4()
    return lathe([(r, 0), (r, L)], n, Matrix.Translation(p0) @ q)

def sweep2(path, nrms, prof, closed=False, M=None, caps=True):
    P = len(prof); V = []; F = []
    for p, nr in zip(path, nrms):
        for (a, b) in prof: V.append((p[0] + nr[0] * a, p[1] + nr[1] * a, b))
    N = len(path); segs = N if closed else N - 1
    for i in range(segs):
        i2 = (i + 1) % N
        for j in range(P):
            a = i * P + j; b = i * P + (j + 1) % P; c = i2 * P + (j + 1) % P; d = i2 * P + j
            F.append((a, b, c, d))
    if caps and not closed:
        F.append(tuple(range(P))); F.append(tuple(range((N - 1) * P, N * P)))
    if M is not None: return xf((V, F), M)
    return V, F

def circ(cx, cy, r, n, a0=0.0, a1=2 * pi, closed=True):
    cnt = n if closed else n + 1
    path = []; nr = []
    for i in range(cnt):
        a = a0 + (a1 - a0) * i / n
        path.append((cx + r * math.cos(a), cy + r * math.sin(a))); nr.append((math.cos(a), math.sin(a)))
    return path, nr

def ring(cx, cy, r0, r1, z0, z1, n=32, M=None):
    p, nr = circ(cx, cy, r0, n)
    return sweep2(p, nr, [(0, z0), (r1 - r0, z0), (r1 - r0, z1), (0, z1)], closed=True, M=M)

def rect_prof(a0, a1, b0, b1, ch=0.0):
    if ch <= 0: return [(a0, b0), (a1, b0), (a1, b1), (a0, b1)]
    return [(a0 + ch, b0), (a1 - ch, b0), (a1, b0 + ch), (a1, b1 - ch), (a1 - ch, b1), (a0 + ch, b1), (a0, b1 - ch), (a0, b0 + ch)]

def lobed(r, amp, lobes, n, cx=0, cy=0):
    return [(cx + (r + amp * math.cos(lobes * 2 * pi * i / n)) * math.cos(2 * pi * i / n),
             cy + (r + amp * math.cos(lobes * 2 * pi * i / n)) * math.sin(2 * pi * i / n)) for i in range(n)]

def hexa(c):  # 8 corners: c[i] for i bits (u,v,w)
    F = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return list(c), F

def dome_z(cx, cy, z, r, h, n=8):
    return lathe([(r, 0), (r * 0.75, h * 0.7), (r * 0.2, h)], n, T(cx, cy, z) @ RX(pi / 2))

# tints
OAK = (1.0, 0.97, 0.93); STONE = (1.0, 0.97, 0.94); CU = (1, 1, 1); IRON = (1, 1, 1)

# ================================================================== CONSTANTS
R = 0.84; SPR = 1.94; Y0 = 0.44

# ------------------------------------------------------------------ threshold + plinth
add('static', 'FY_Hearth_Stone', box((0, 0.0175, 0.03), (1.66, 0.035, 0.66), 0.012), STONE)
for s in (-1, 1):
    for course, (y0, y1) in enumerate([(0.0, 0.205), (0.205, 0.385)]):
        zsplit = (0.04 if course == 0 else -0.14) + rng.uniform(-0.06, 0.06)
        for (z0, z1) in ((-0.46, zsplit), (zsplit, 0.48)):
            x1 = 1.36 + rng.uniform(-0.015, 0.015)
            add('static', 'FY_Hearth_Stone', box((s * (0.84 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2),
                                                 (x1 - 0.84, y1 - y0 - 0.008, z1 - z0 - 0.012), 0.028), STONE, jit=0.09)
    add('static', 'FY_Hearth_Stone', box((s * 1.115, 0.412, 0.01), (0.55, 0.055, 1.0), 0.025), (1.03, 1.0, 0.95))

# ------------------------------------------------------------------ arch frame sweep
def arch_path(y0, seg_leg=7, seg_arc=30, r=R):
    pts = []; nr = []
    for i in range(seg_leg + 1):
        pts.append((-r, y0 + (SPR - y0) * i / seg_leg)); nr.append((-1, 0))
    for i in range(1, seg_arc):
        a = pi - pi * i / seg_arc; pts.append((r * math.cos(a), SPR + r * math.sin(a))); nr.append((math.cos(a), math.sin(a)))
    for i in range(seg_leg + 1):
        pts.append((r, SPR + (y0 - SPR) * i / seg_leg)); nr.append((1, 0))
    return pts, nr

FR = [(0.0, -0.19), (0.0, 0.19), (0.035, 0.235), (0.09, 0.235), (0.105, 0.212), (0.135, 0.212), (0.15, 0.235),
      (0.24, 0.235), (0.28, 0.20), (0.30, 0.12), (0.30, -0.12), (0.28, -0.20), (0.24, -0.235), (0.15, -0.235),
      (0.135, -0.212), (0.105, -0.212), (0.09, -0.235), (0.035, -0.235)]
ap, an = arch_path(Y0)
add('static', 'FY_Oak_Carved', sweep2(ap, an, FR), OAK, jit=0)
for zs in (1, -1):
    trim = [(0.031 + 0.027 * math.cos(2 * pi * k / 8), zs * (0.222 + 0.027 * math.sin(2 * pi * k / 8))) for k in range(8)]
    add('static', 'FY_Rim_Ember_Glow', sweep2(ap, an, trim), jit=0)

# copper straps with iron rivets
STRP = [(0.015, -0.252), (0.015, 0.252), (0.30, 0.252), (0.318, 0.235), (0.318, -0.235), (0.30, -0.252)]
strap_locs = []
for s in (-1, 1):
    for y in (0.95, 1.62):
        strap_locs.append(([(s * R, y - 0.035), (s * R, y + 0.035)], [(s, 0), (s, 0)]))
for adeg in (150, 118, 62, 30):
    a = math.radians(adeg); p, nr = circ(0, SPR, R, 2, a - 0.04, a + 0.04, closed=False)
    strap_locs.append((p, nr))
for p, nr in strap_locs:
    add('static', 'FY_Copper_Flashing', sweep2(p, nr, STRP), CU)
    mx = (p[0][0] + p[-1][0]) / 2; my = (p[0][1] + p[-1][1]) / 2; nx, ny = nr[0]
    for k in (0.08, 0.235):
        for zs in (1, -1):
            add('static', 'FY_Wrought_Iron', dome_z(mx + nx * k, my + ny * k, zs * 0.252, 0.014, 0.012 * zs, 6), IRON)

# painted crimson diamonds in the carved groove
def diamond(px, py, nx, ny, z0, z1):
    tx, ty = -ny, nx
    pts = [(px + tx * 0.036, py + ty * 0.036), (px + nx * 0.012, py + ny * 0.012), (px - tx * 0.036, py - ty * 0.036), (px - nx * 0.012, py - ny * 0.012)]
    return prism(pts, z0, z1, 0.004)
sites = []
for s in (-1, 1):
    for y in np.arange(0.62, 1.93, 0.17):
        if min(abs(y - 0.95), abs(y - 1.62)) > 0.08: sites.append((s * R, y, s, 0))
for adeg in range(175, 0, -9):
    if min(abs(adeg - q) for q in (150, 118, 62, 30, 90)) > 5:
        a = math.radians(adeg); sites.append((R * math.cos(a), SPR + R * math.sin(a), math.cos(a), math.sin(a)))
for (px, py, nx, ny) in sites:
    for zs in (1, -1):
        z0, z1 = (0.205, 0.226) if zs > 0 else (-0.226, -0.205)
        add('static', 'FY_Crimson_Enamel', diamond(px + nx * 0.12, py + ny * 0.12, nx, ny, z0, z1), jit=0.02)

# keystone
add('static', 'FY_Oak_Stained', prism([(-0.13, 2.79), (0.13, 2.79), (0.21, 3.12), (-0.21, 3.12)], -0.28, 0.30, 0.02), OAK)

# ------------------------------------------------------------------ posts, rails, beams, braces
PX = 1.24; ZF = 0.30; ZB = -0.38
for s in (-1, 1):
    for zc in (ZF, ZB):
        add('static', 'FY_Oak_Carved', box((s * PX, (Y0 + 3.10) / 2, zc), (0.18, 3.10 - Y0, 0.18), 0.022), OAK)
        add('static', 'FY_Oak_Stained', box((s * PX, 0.52, zc), (0.25, 0.16, 0.25), 0.03), OAK)
        add('static', 'FY_Oak_Stained', box((s * PX, 3.0, zc), (0.24, 0.12, 0.24), 0.03), OAK)
        add('static', 'FY_Copper_Flashing', box((s * PX, 0.64, zc), (0.196, 0.035, 0.196), 0.008), CU)
        add('static', 'FY_Copper_Flashing', box((s * PX, 2.90, zc), (0.196, 0.035, 0.196), 0.008), CU)
    for y in (1.15, 1.85):  # carved rosettes on front posts
        add('static', 'FY_Oak_Stained', prism(lobed(0.06, 0.014, 8, 32, s * PX, y), 0.385, 0.418, 0.006), OAK)
        add('static', 'FY_Crimson_Enamel', dome_z(s * PX, y, 0.416, 0.026, 0.018, 10))
    for y in (0.74, 2.24):
        add('static', 'FY_Oak_Carved', box((s * PX, y, -0.04), (0.11, 0.11, 0.62), 0.015), OAK)
    for sg in (1, -1):
        L = math.hypot(0.52, 1.38); ang = math.atan2(0.52, 1.38) * sg
        add('static', 'FY_Oak_Stained', box((s * PX, 1.49, -0.04), (0.06, L, 0.065), 0.01, RX(ang)), OAK)
    add('static', 'FY_Oak_Carved', box((s * PX, 3.20, -0.04), (0.16, 0.20, 0.86), 0.02), OAK)
for zc in (ZF, ZB):
    add('static', 'FY_Oak_Carved', box((0, 3.20, zc), (3.0, 0.20, 0.20), 0.025), OAK)
for x in np.arange(-1.44, 1.45, 0.12):
    add('static', 'FY_Oak_Stained', box((x, 3.075, 0.34), (0.055, 0.05, 0.11), 0.01), OAK)
# curved knee braces (leave negative space above the arch)
for s in (-1, 1):
    pts = []; nr = []
    for i in range(11):
        a = (pi / 2) * i / 10
        pts.append((s * (0.70 + 0.45 * math.cos(a)), 2.45 + 0.65 * math.sin(a)))
        v = Vector((s * math.cos(a) / 0.45, math.sin(a) / 0.65)).normalized(); nr.append((v.x, v.y))
    for zc in (ZF, ZB):
        add('static', 'FY_Oak_Carved', sweep2(pts, nr, rect_prof(-0.045, 0.045, zc - 0.065, zc + 0.065, 0.012)), OAK)

# ------------------------------------------------------------------ nameplate + reveal
add('static', 'FY_Nameplate_Walnut', box((0, 2.995, 0.51), (1.68, 0.30, 0.06), 0.012), (0.75, 0.72, 0.72), jit=0)
for (c, s_) in [((0, 3.1225, 0.5525), (1.66, 0.025, 0.025)), ((0, 2.8675, 0.5525), (1.66, 0.025, 0.025)),
                ((-0.7975, 2.995, 0.5525), (0.025, 0.28, 0.025)), ((0.7975, 2.995, 0.5525), (0.025, 0.28, 0.025))]:
    add('static', 'FY_Copper_Flashing', box(c, s_, 0.008), CU)
for s in (-1, 1):
    add('static', 'FY_Oak_Stained', prism(lobed(0.10, 0.012, 7, 28, s * 0.93, 2.995), 0.46, 0.56, 0.012), OAK)
    add('static', 'FY_Copper_Flashing', ring(s * 0.93, 2.995, 0.05, 0.072, 0.555, 0.575, 20), CU)
    add('static', 'FY_Crimson_Enamel', dome_z(s * 0.93, 2.995, 0.555, 0.045, 0.02, 12))
    add('static', 'FY_Oak_Stained', box((s * 0.55, 3.10, 0.44), (0.10, 0.18, 0.10), 0.015), OAK)
    add('static', 'FY_Oak_Stained', box((s * 0.72, 2.775, 0.50), (0.07, 0.07, 0.11), 0.012), OAK)
hood = [(-0.94, 3.25), (0.94, 3.25)]
for i in range(48, -1, -1):
    x = -0.94 + 1.88 * i / 48
    hood.append((x, 3.155 + 0.022 * abs(math.sin(pi * x / 0.188))))
add('static', 'FY_Oak_Stained', prism(hood, 0.43, 0.60, 0.01), OAK)
add('static', 'FY_Copper_Flashing', box((0, 3.255, 0.515), (1.92, 0.02, 0.19), 0.006), CU)
add('static', 'FY_Oak_Stained', box((0, 2.8225, 0.51), (1.80, 0.045, 0.14), 0.012), OAK)

# ------------------------------------------------------------------ gables
def gable_top(x): return 4.26 - 0.706 * abs(x)
for (z0, z1, bz0, bz1) in ((0.36, 0.42, 0.42, 0.445), (-0.48, -0.42, -0.505, -0.48)):
    add('static', 'FY_Oak_Stained', prism([(-1.36, 3.30), (1.36, 3.30), (0, 4.26)], z0, z1, 0.0), OAK, jit=0)
    for x in np.arange(-1.20, 1.21, 0.15):
        if z0 > 0 and abs(x) < 0.4: continue
        top = gable_top(x) - 0.02
        add('static', 'FY_Oak_Carved', box((x, (3.30 + top) / 2, (bz0 + bz1) / 2), (0.045, top - 3.30, bz1 - bz0), 0.006), OAK)
for s in (-1, 1):
    add('static', 'FY_Lantern_Glow', prism(lobed(0.088, 0, 1, 16, s * 0.80, 3.50), 0.40, 0.44), jit=0)
    add('static', 'FY_Copper_Flashing', ring(s * 0.80, 3.50, 0.085, 0.112, 0.42, 0.47, 20), CU)
    add('static', 'FY_Wrought_Iron', box((s * 0.80, 3.50, 0.45), (0.014, 0.18, 0.014), 0.0))
    add('static', 'FY_Wrought_Iron', box((s * 0.80, 3.50, 0.45), (0.18, 0.014, 0.014), 0.0))
# back gable sun roundel + window
add('static', 'FY_Copper_Flashing', prism(lobed(0.20, 0.02, 14, 56, 0, 3.72), -0.53, -0.49, 0.008), CU)
add('static', 'FY_Lantern_Glow', prism(lobed(0.075, 0, 1, 16, 0, 3.72), -0.545, -0.52), jit=0)

# ------------------------------------------------------------------ roof
RID = 4.48; EAVE_X = 1.555; EAVE_Y = 3.30
LR = math.hypot(EAVE_X, RID - EAVE_Y)
ZR0, ZR1 = -0.58, 0.73
def rp(s, u, v, z):
    dx, dy = s * EAVE_X / LR, -(RID - EAVE_Y) / LR
    nx, ny = s * (RID - EAVE_Y) / LR, EAVE_X / LR
    return (dx * u + nx * v, RID + dy * u + ny * v, z)
ULEN = LR + 0.03
PEA = [(0.72, 0.92, 1.0), (0.95, 1.0, 0.86), (1.0, 0.92, 0.66), (0.68, 0.84, 1.0), (0.9, 1.0, 1.0), (0.82, 1.0, 0.92)]
for s in (-1, 1):
    add('static', 'FY_Oak_Stained', hexa([rp(s, u, v, z) for u in (0, ULEN) for v in (-0.05, 0) for z in (ZR0, ZR1)]), OAK, jit=0)
    tw, th, ex = 0.1625, 0.20, 0.13
    outline = [(-tw / 2, 0), (tw / 2, 0), (tw / 2, th - tw / 2)]
    for k in range(1, 8):
        t = pi * k / 8; outline.append((tw / 2 * math.cos(t), th - tw / 2 + tw / 2 * math.sin(t)))
    outline.append((-tw / 2, th - tw / 2))
    row = 0; utop = ULEN + 0.01 - th
    while utop > -0.06:
        u0 = max(utop, 0.0)
        offs = 0 if row % 2 == 0 else tw / 2
        ncol = 8 if row % 2 == 0 else 7
        for ci in range(ncol):
            zc = ZR0 + tw / 2 + offs + ci * tw
            tint = PEA[rng.randrange(len(PEA))]
            V = []
            for layer in (0.0, 0.016):
                for (a, b) in outline:
                    lift = 0.004 + 0.024 * (b / th) + 0.007 * math.cos(pi * a / tw) + layer
                    V.append(rp(s, u0 + b, lift, zc + a))
            n = len(outline)
            F = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))] + [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
            add('static', 'FY_Peacock_Tile', (V, F), tint, jit=0.07)
        row += 1; utop -= ex
    # verge copper flashing (front/back) and eave roll
    for (z0, z1) in ((0.635, ZR1), (ZR0, ZR0 + 0.095)):
        add('static', 'FY_Copper_Flashing', hexa([rp(s, u, v, z) for u in (0, ULEN) for v in (-0.03, 0.055) for z in (z0, z1)]), CU, jit=0)
    ex_, ey_, _ = rp(s, ULEN - 0.012, 0.0, 0)
    add('static', 'FY_Copper_Flashing', cyl_between((ex_, ey_, ZR0), (ex_, ey_, ZR1), 0.022, 8), CU)
    # carved scalloped bargeboards
    poly = [(0.0, -0.02), (ULEN, -0.02)]
    N = 74
    for i in range(N, -1, -1):
        u = ULEN * i / N
        poly.append((u, -0.19 - 0.05 * abs(math.sin(pi * u / 0.16))))
    pts2 = [rp(s, u, v, 0)[:2] for (u, v) in poly]
    for (z0, z1) in ((0.52, 0.60), (-0.58, -0.50)):
        add('static', 'FY_Oak_Carved', prism(pts2, z0, z1, 0.008), OAK, jit=0)
add('static', 'FY_Copper_Flashing', cyl_between((0, RID + 0.012, ZR0), (0, RID + 0.012, ZR1), 0.056, 12), CU, jit=0)
for z in (ZR0 + 0.01, ZR1 - 0.01):
    add('static', 'FY_Copper_Flashing', lathe([(0.066, -0.01), (0.066, 0.01)], 12, T(0, RID + 0.012, z) @ RX(pi / 2)), CU)
add('static', 'FY_Copper_Flashing', lathe([(0.03, 0), (0.042, 0.02), (0.02, 0.05), (0.028, 0.068), (0.003, 0.094)], 10, T(0, 4.50, 0.66)), CU)
add('static', 'FY_Oak_Stained', lathe([(0.012, 0.0), (0.045, 0.03), (0.03, 0.08), (0.05, 0.12), (0.035, 0.17), (0.02, 0.19)], 10, T(0, 4.235, 0.56)), OAK)

# chimney
for k, (y0, y1) in enumerate([(3.62, 3.90), (3.90, 4.16), (4.16, 4.40)]):
    add('static', 'FY_Hearth_Stone', box((0.80 + rng.uniform(-0.01, 0.01), (y0 + y1) / 2, -0.25 + rng.uniform(-0.01, 0.01)),
                                          (0.30 + rng.uniform(-0.01, 0.02), y1 - y0 - 0.01, 0.30 + rng.uniform(-0.01, 0.02)), 0.025), STONE, jit=0.1)
add('static', 'FY_Copper_Flashing', box((0.80, 3.99, -0.25), (0.36, 0.05, 0.36), 0.01), CU)
add('static', 'FY_Copper_Flashing', box((0.80, 4.42, -0.25), (0.38, 0.04, 0.38), 0.012), CU)
add('static', 'FY_Copper_Flashing', lathe([(0.09, 0.0), (0.075, 0.03), (0.066, 0.06)], 12, T(0.80, 4.44, -0.25), caps=False), CU)
add('static', 'FY_Lantern_Glow', lathe([(0.064, 0.045), (0.002, 0.05)], 12, T(0.80, 4.44, -0.25)), jit=0)

# ------------------------------------------------------------------ sun crest (focal crown)
CX, CY = 0.0, 3.80
add('static', 'FY_Oak_Stained', prism(lobed(0.30, 0.02, 20, 80, CX, CY), 0.42, 0.612, 0.012), OAK, jit=0)
add('static', 'FY_Copper_Flashing', ring(CX, CY, 0.305, 0.33, 0.55, 0.585, 40), CU)
add('static', 'FY_Gilt_Brass', ring(CX, CY, 0.222, 0.255, 0.648, 0.70, 40), jit=0)
add('static', 'FY_Sun_Enamel_Glow', lathe([(0.225, 0), (0.22, 0.025), (0.19, 0.05), (0.12, 0.068), (0.002, 0.075)], 32, T(CX, CY, 0.645) @ RX(pi / 2)), jit=0)
add('static', 'FY_Crimson_Enamel', ring(CX, CY, 0.13, 0.155, 0.695, 0.718, 32), jit=0)
add('static', 'FY_Gilt_Brass', lathe([(0.05, 0), (0.04, 0.01), (0.002, 0.016)], 16, T(CX, CY, 0.716) @ RX(pi / 2)), jit=0)
# rotating ray halo
group('Sun_Rays', (CX, CY, 0.62))
for k in range(16):
    a = 2 * pi * k / 16 + pi / 2
    long = (k % 2 == 0)
    rt = 0.44 if long else 0.355; w = 0.042 if long else 0.032
    pts = [(0.235, -w), (0.235, w), (0.31, w * 0.62), (rt, 0.0), (0.31, -w * 0.62)]
    vf = prism(pts, 0.615, 0.645, 0.008)
    add('Sun_Rays', 'FY_Gilt_Brass' if long else 'FY_Crimson_Enamel', vf, M=T(CX, CY, 0) @ RZ(a), jit=0.02)
# crossed smith tools beneath the sun
XC, YC = 0.0, 3.48
ah = math.radians(145); at = math.radians(35)
dh = Vector((math.cos(ah), math.sin(ah), 0)); dt = Vector((math.cos(at), math.sin(at), 0))
C0 = Vector((XC, YC, 0.675))
add('static', 'FY_Oak_Carved', cyl_between(C0 - dh * 0.44, C0 + dh * 0.36, 0.017, 8), OAK)
add('static', 'FY_Copper_Flashing', cyl_between(C0 + dh * 0.30, C0 + dh * 0.345, 0.022, 8), CU)
hp = C0 + dh * 0.39
add('static', 'FY_Wrought_Iron', box(tuple(hp), (0.075, 0.19, 0.062), 0.012, RZ(ah)))
add('static', 'FY_Gilt_Brass', box(tuple(hp + Vector((-math.sin(ah), math.cos(ah), 0)) * 0.098), (0.06, 0.012, 0.05), 0.004, RZ(ah)), jit=0)
pn = Vector((-math.sin(at), math.cos(at), 0))
for sg in (1, -1):
    a0 = C0 - dt * 0.44 + pn * 0.012 * sg; a1 = C0 + dt * 0.26 + pn * 0.004 * sg
    add('static', 'FY_Wrought_Iron', cyl_between(a0, a1, 0.011, 6))
    jaw = a1 + (dt + pn * sg * 0.45).normalized() * 0.09
    add('static', 'FY_Wrought_Iron', cyl_between(a1, jaw, 0.012, 6))
    add('static', 'FY_Wrought_Iron', cyl_between(jaw, jaw + (dt - pn * sg * 0.5).normalized() * 0.075, 0.012, 6))
add('static', 'FY_Copper_Flashing', dome_z(*(C0 + dt * 0.26).xy, 0.69, 0.022, 0.012, 8), CU)

# ------------------------------------------------------------------ lanterns
for s, nm in ((-1, 'Lantern_L'), (1, 'Lantern_R')):
    lx = s * PX
    add('static', 'FY_Wrought_Iron', box((lx, 2.68, 0.50), (0.032, 0.032, 0.24), 0.006))
    add('static', 'FY_Wrought_Iron', box((lx, 2.58, 0.47), (0.022, 0.26, 0.022), 0.004, RX(-0.85)))
    add('static', 'FY_Wrought_Iron', box((lx, 2.63, 0.605), (0.012, 0.09, 0.012), 0.0))
    add('static', 'FY_Copper_Flashing', dome_z(lx, 2.68, 0.62, 0.02, 0.014, 8), CU)
    group(nm, (lx, 2.58, 0.605))
    P = T(lx, 2.58, 0.605)
    add(nm, 'FY_Wrought_Iron', ring(0, -0.012, 0.012, 0.02, -0.004, 0.004, 10, P @ RY(pi / 2)))
    add(nm, 'FY_Copper_Flashing', lathe([(0.10, -0.115), (0.078, -0.09), (0.035, -0.05), (0.014, -0.025)], 6, P), CU)
    add(nm, 'FY_Lantern_Glow', lathe([(0.055, -0.30), (0.066, -0.22), (0.058, -0.12)], 6, P), jit=0)
    for k in range(6):
        a = 2 * pi * k / 6
        add(nm, 'FY_Wrought_Iron', cyl_between((lx + 0.072 * math.cos(a), 2.58 - 0.305, 0.605 + 0.072 * math.sin(a)),
                                                (lx + 0.07 * math.cos(a), 2.58 - 0.11, 0.605 + 0.07 * math.sin(a)), 0.007, 4))
    add(nm, 'FY_Wrought_Iron', lathe([(0.05, -0.34), (0.088, -0.315), (0.088, -0.30), (0.062, -0.295)], 6, P))
    add(nm, 'FY_Copper_Flashing', lathe([(0.004, -0.39), (0.02, -0.36), (0.03, -0.34)], 6, P), CU)

# ------------------------------------------------------------------ pennants (crimson swallowtails)
def pennant_geo(px, py, pz):
    I, J = 4, 12; W = 0.12
    def pos(i, j, side):
        x = -W + 2 * W * i / I
        yb = -0.48 + 0.11 * (1 - abs(x) / W)
        y = -0.02 + (yb + 0.02) * j / J
        z = 0.022 * math.sin(2.6 + y * 11 + x * 5) * (-y / 0.48) + side * 0.005
        return (px + x, py + y, pz + z)
    V = []; F = []
    for side in (1, -1):
        for j in range(J + 1):
            for i in range(I + 1): V.append(pos(i, j, side))
    o = (I + 1) * (J + 1)
    idx = lambda i, j, sd: sd * o + j * (I + 1) + i
    for j in range(J):
        for i in range(I):
            F.append((idx(i, j, 0), idx(i + 1, j, 0), idx(i + 1, j + 1, 0), idx(i, j + 1, 0)))
            F.append((idx(i, j + 1, 1), idx(i + 1, j + 1, 1), idx(i + 1, j, 1), idx(i, j, 1)))
    per = [(i, 0) for i in range(I)] + [(I, j) for j in range(J)] + [(i, J) for i in range(I, 0, -1)] + [(0, j) for j in range(J, 0, -1)]
    for k in range(len(per)):
        (i0, j0), (i1, j1) = per[k], per[(k + 1) % len(per)]
        F.append((idx(i0, j0, 0), idx(i0, j0, 1), idx(i1, j1, 1), idx(i1, j1, 0)))
    return V, F, pos
for s, nm in ((-1, 'Pennant_L'), (1, 'Pennant_R')):
    px = s * 1.46; py = 3.18; pz = 0.64
    add('static', 'FY_Wrought_Iron', cyl_between((s * 1.30, py, pz), (s * 1.60, py, pz), 0.010, 6))
    add('static', 'FY_Wrought_Iron', box((s * 1.31, 3.26, 0.61), (0.024, 0.18, 0.024), 0.004))
    add('static', 'FY_Copper_Flashing', dome_z(s * 1.60, py, pz, 0.016, 0.01, 6), CU)
    group(nm, (px, py, pz))
    V, F, pos = pennant_geo(px, py, pz)
    add(nm, 'FY_Crimson_Pennant', (V, F), jit=0.03)
    add(nm, 'FY_Crimson_Pennant', cyl_between((px - 0.13, py, pz), (px + 0.13, py, pz), 0.02, 8), jit=0)
    ex_ = pos(2, 4, 1)
    add(nm, 'FY_Gilt_Brass', prism(lobed(0.045, 0.012, 10, 30, ex_[0], ex_[1]), ex_[2] - 0.002, ex_[2] + 0.008, 0.003), jit=0)

# ------------------------------------------------------------------ counterweight bell (right)
add('static', 'FY_Oak_Carved', box((1.40, 2.63, 0.30), (0.43, 0.10, 0.10), 0.015), OAK)
L = math.hypot(0.25, 0.22)
add('static', 'FY_Wrought_Iron', box((1.455, 2.79, 0.30), (0.03, L, 0.022), 0.004, RZ(math.atan2(0.25, 0.22))))
for x in (1.345, 1.595):
    add('static', 'FY_Wrought_Iron', box((x, 2.52, 0.30), (0.02, 0.16, 0.03), 0.004))
    add('static', 'FY_Wrought_Iron', box((x, 2.44, 0.30), (0.024, 0.05, 0.05), 0.006))
group('Bell_Yoke', (1.47, 2.44, 0.30))
BP = T(1.47, 2.44, 0.30)
add('Bell_Yoke', 'FY_Oak_Stained', box((1.47, 2.435, 0.30), (0.22, 0.085, 0.10), 0.014), OAK)
add('Bell_Yoke', 'FY_Wrought_Iron', cyl_between((1.335, 2.44, 0.30), (1.605, 2.44, 0.30), 0.014, 8))
add('Bell_Yoke', 'FY_Wrought_Iron', box((1.47, 2.40, 0.30), (0.20, 0.012, 0.106), 0.0))
BELL = [(0.04, -0.15), (0.064, -0.24), (0.086, -0.34), (0.104, -0.392), (0.125, -0.405), (0.129, -0.39),
        (0.118, -0.36), (0.103, -0.33), (0.108, -0.318), (0.096, -0.30), (0.085, -0.24), (0.078, -0.17),
        (0.062, -0.125), (0.03, -0.098), (0.012, -0.094)]
add('Bell_Yoke', 'FY_Bell_Bronze', lathe(BELL, 20, BP), jit=0)
add('Bell_Yoke', 'FY_Bell_Bronze', ring(0, 0, 0.012, 0.024, -0.005, 0.005, 8, BP @ T(0, -0.085, 0) @ RY(pi / 2)), jit=0)
add('Bell_Yoke', 'FY_Wrought_Iron', box((1.47, 2.455, 0.17), (0.03, 0.03, 0.24), 0.006))
add('Bell_Yoke', 'FY_Hearth_Stone', box((1.47, 2.455, 0.04), (0.15, 0.13, 0.09), 0.02), STONE)
add('Bell_Yoke', 'FY_Copper_Flashing', box((1.47, 2.455, 0.04), (0.158, 0.03, 0.098), 0.006), CU)
group('Bell_Clapper', (1.47, 2.34, 0.30), parent='Bell_Yoke')
add('Bell_Clapper', 'FY_Wrought_Iron', box((1.47, 2.23, 0.30), (0.016, 0.21, 0.016), 0.003))
add('Bell_Clapper', 'FY_Wrought_Iron', lathe([(0.01, -0.03), (0.03, -0.018), (0.035, 0.0), (0.03, 0.018), (0.01, 0.03)], 8, T(1.47, 2.11, 0.30)))

# ------------------------------------------------------------------ waterwheel (left)
WX, WY, WZ = -1.50, 0.92, 0.06
group('Waterwheel', (WX, WY, WZ))
MW = T(WX, WY, WZ) @ RY(pi / 2)   # local wheel plane XY, axle local Z -> Godot X
for zl in (-0.075, 0.075):
    add('Waterwheel', 'FY_Oak_Stained', ring(0, 0, 0.49, 0.545, zl - 0.016, zl + 0.016, 36, MW), OAK)
    add('Waterwheel', 'FY_Wrought_Iron', ring(0, 0, 0.545, 0.555, zl - 0.018, zl + 0.018, 36, MW))
    for k in range(8):
        a = 2 * pi * k / 8 + (0.2 if zl > 0 else 0.2)
        add('Waterwheel', 'FY_Oak_Carved', box((0.29 * math.cos(a), 0.29 * math.sin(a), zl), (0.42, 0.036, 0.03), 0.008, RZ(a)), OAK, M=MW)
for k in range(12):
    a = 2 * pi * k / 12
    add('Waterwheel', 'FY_Oak_Carved', box((0.425 * math.cos(a), 0.425 * math.sin(a), 0), (0.27, 0.022, 0.20), 0.006, RZ(a + 0.18)), OAK, M=MW)
add('Waterwheel', 'FY_Oak_Stained', lathe([(0.095, -0.11), (0.095, 0.11)], 12, MW @ RX(pi / 2) @ T(0, -0.11, 0) @ T(0, 0.11, 0)), OAK)
for zl in (-0.06, 0.06):
    add('Waterwheel', 'FY_Wrought_Iron', lathe([(0.101, zl - 0.012), (0.101, zl + 0.012)], 12, MW @ RX(pi / 2)))
add('Waterwheel', 'FY_Wrought_Iron', lathe([(0.028, -0.11), (0.028, 0.17)], 8, MW @ RX(pi / 2)))
add('Waterwheel', 'FY_Copper_Flashing', lathe([(0.04, 0.10), (0.04, 0.12)], 8, MW @ RX(-pi / 2)), CU)
# support, trough, flume
add('static', 'FY_Oak_Carved', box((-1.36, 0.92, -0.04), (0.06, 0.10, 0.86), 0.012), OAK)
add('static', 'FY_Oak_Stained', box((-1.36, 0.92, 0.06), (0.07, 0.17, 0.15), 0.015), OAK)
add('static', 'FY_Wrought_Iron', box((-1.36, 0.92, 0.06), (0.076, 0.03, 0.156), 0.004))
for c, s_ in (((-1.49, 0.20, 0.65), (0.26, 0.40, 0.06)), ((-1.49, 0.20, -0.53), (0.26, 0.40, 0.06)),
              ((-1.59, 0.20, 0.06), (0.06, 0.40, 1.24)), ((-1.49, 0.04, 0.06), (0.26, 0.08, 1.24))):
    add('static', 'FY_Hearth_Stone', box(c, s_, 0.018), STONE, jit=0.08)
add('static', 'FY_Millrace_Glow', box((-1.46, 0.352, 0.06), (0.20, 0.02, 1.12), 0.0), jit=0)
add('static', 'FY_Oak_Stained', box((-1.50, 1.515, -0.35), (0.20, 0.03, 0.46), 0.006), OAK)
for x in (-1.59, -1.41):
    add('static', 'FY_Oak_Stained', box((x, 1.565, -0.35), (0.02, 0.10, 0.46), 0.004), OAK)
add('static', 'FY_Millrace_Glow', box((-1.50, 1.548, -0.345), (0.16, 0.04, 0.45), 0.0), jit=0)
add('static', 'FY_Oak_Carved', box((-1.50, 0.76, -0.53), (0.07, 1.48, 0.07), 0.01), OAK)
add('static', 'FY_Copper_Flashing', box((-1.50, 1.52, -0.12), (0.21, 0.012, 0.02), 0.0), CU)

# ------------------------------------------------------------------ chimney cowl (turning)
group('Chimney_Cowl', (0.80, 4.50, -0.25))
CP = T(0.80, 4.50, -0.25)
add('Chimney_Cowl', 'FY_Wrought_Iron', lathe([(0.012, -0.01), (0.012, 0.09)], 6, CP))
add('Chimney_Cowl', 'FY_Copper_Flashing', ring(0, 0, 0.135, 0.15, 0.0, 0.008, 24, CP @ RX(-pi / 2)), CU)
for k in range(6):
    a0 = 2 * pi * k / 6
    pts_in = []; pts_out = []
    for i in range(6):
        r = 0.025 + 0.12 * i / 5; ph = a0 + 1.1 * i / 5
        pts_in.append((r * math.cos(ph), r * math.sin(ph)))
        pts_out.append(((r) * math.cos(ph + 0.06), (r) * math.sin(ph + 0.06)))
    add('Chimney_Cowl', 'FY_Copper_Flashing', prism(pts_in + pts_out[::-1], 0.005, 0.065), CU, M=CP @ RX(-pi / 2))
add('Chimney_Cowl', 'FY_Copper_Flashing', lathe([(0.16, 0.062), (0.105, 0.078), (0.03, 0.09), (0.004, 0.095)], 16, CP), CU)

# ================================================================== build Blender objects
def g2b(v): return Vector((v[0], -v[2], v[1]))
BM = {}
order = [g for g in PARTS if PARENT.get(g) is None] + [g for g in PARTS if PARENT.get(g) is not None]
for g in order:
    parts = PARTS[g]
    if not parts: continue
    piv = Vector(PIVOT[g])
    bm = bmesh.new()
    col = bm.verts.layers.float_color.new('Col')
    mats = []
    for (m, verts, faces, c) in parts:
        if m not in mats: mats.append(m)
        mi = mats.index(m)
        bv = []
        for v in verts:
            nv = bm.verts.new(g2b(Vector(v) - piv)); nv[col] = (c[0], c[1], c[2], 1.0); bv.append(nv)
        for f in faces:
            try:
                fc = bm.faces.new([bv[i] for i in f]); fc.material_index = mi
            except ValueError:
                pass
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    BM[g] = (bm, mats, col)

# world-space BVH for AO
allv = []; allp = []
for g, (bm, mats, col) in BM.items():
    pb = g2b(Vector(PIVOT[g])); base = len(allv)
    bm.verts.index_update()
    allv += [v.co + pb for v in bm.verts]
    allp += [[base + v.index for v in f.verts] for f in bm.faces]
bvh = BVHTree.FromPolygons(allv, allp, all_triangles=False)
DIRS = []
for i in range(14):
    zz = 1 - (i + 0.5) / 14; rr = math.sqrt(max(0, 1 - zz * zz)); ph = i * 2.39996
    DIRS.append(Vector((rr * math.cos(ph), rr * math.sin(ph), max(zz, 0.08))).normalized())

stats = {'tris': 0, 'verts': 0}
objs = {}
for g in order:
    if g not in BM: continue
    bm, mats, col = BM[g]
    pb = g2b(Vector(PIVOT[g]))
    glow_idx = {i for i, m in enumerate(mats) if m in GLOWS}
    vglow = {}
    for f in bm.faces:
        if f.material_index in glow_idx:
            for v in f.verts: vglow[v.index] = True
    for v in bm.verts:
        if v.index in vglow:
            v[col] = (1, 1, 1, 1); continue
        n = v.normal
        if n.length < 0.5: continue
        q = Vector((0, 0, 1)).rotation_difference(n)
        o = v.co + pb + n * 0.004
        occ = 0.0
        for d in DIRS:
            hit = bvh.ray_cast(o, q @ d, 0.32)
            if hit[0] is not None:
                occ += 1.0 - hit[3] / 0.32 * 0.6
        ao = 1.0 - 0.8 * occ / len(DIRS)
        hgt = (v.co + pb).z
        grime = 0.78 + 0.22 * min(1.0, hgt / 0.9)
        c = v[col]
        k = ao * grime
        v[col] = (c[0] * k, c[1] * k, c[2] * k, 1.0)
    uv = bm.loops.layers.uv.new('UVMap')
    for f in bm.faces:
        sc = UVSCALE[mats[f.material_index]]
        n = f.normal; ax = max(range(3), key=lambda i: abs(n[i]))
        for l in f.loops:
            co = l.vert.co + pb
            if ax == 0: l[uv].uv = (co.y * sc, co.z * sc)
            elif ax == 1: l[uv].uv = (co.x * sc, co.z * sc)
            else: l[uv].uv = (co.x * sc, co.y * sc)
    me = bpy.data.meshes.new(g + '_mesh')
    bm.to_mesh(me); bm.free()
    for m in mats: me.materials.append(MATS[m])
    try:
        me.shade_smooth()
        me.set_sharp_from_angle(angle=math.radians(38))
    except Exception as e:
        print('smooth warn', e)
    ca = me.color_attributes.get('Col')
    if ca:
        me.color_attributes.active_color = ca
        try: me.color_attributes.render_color_index = list(me.color_attributes).index(ca)
        except Exception: pass
    ob = bpy.data.objects.new(g, me)
    bpy.context.scene.collection.objects.link(ob)
    par = PARENT.get(g)
    if par:
        ob.parent = objs[par]
        ob.location = g2b(Vector(PIVOT[g]) - Vector(PIVOT[par]))
    else:
        ob.location = pb
    objs[g] = ob
    me.calc_loop_triangles()
    stats['tris'] += len(me.loop_triangles); stats['verts'] += len(me.vertices)

# ================================================================== validation (Godot space)
mn = [1e9] * 3; mx = [-1e9] * 3; hole_hits = 0; walk_hits = 0
for g, parts in PARTS.items():
    for (m, verts, faces, c) in parts:
        for v in verts:
            for i in range(3): mn[i] = min(mn[i], v[i]); mx[i] = max(mx[i], v[i])
            x, y, z = v
            if y > 0.045:
                inside = abs(x) < 0.836 and (y < SPR or (x * x + (y - SPR) ** 2) < 0.836 ** 2)
                if inside: hole_hits += 1
                if abs(x) < 0.70 and y < 2.12: walk_hits += 1
# swept envelopes of moving parts
env = {}
for g in PARTS:
    if g.startswith('Gate_') or not PARTS[g]: continue
    p = Vector(PIVOT[g]); rmax = 0
    for (m, verts, faces, c) in PARTS[g]:
        for v in verts: rmax = max(rmax, (Vector(v) - p).length)
    env[g] = round(rmax, 3)
print('BOUNDS min', [round(a, 3) for a in mn], 'max', [round(a, 3) for a in mx])
print('HOLE_HITS', hole_hits, 'WALK_HITS', walk_hits, 'ENVELOPES', env)
print('STATS', stats, 'objects', len(objs))

# ================================================================== export
kw = dict(filepath=GLB, export_format='GLB', export_yup=True, export_apply=False, export_animations=False,
          export_materials='EXPORT', export_image_format='AUTO', export_extras=False, export_cameras=False,
          export_lights=False)
try:
    bpy.ops.export_scene.gltf(**kw, export_vertex_color='ACTIVE', export_all_vertex_colors=False)
except TypeError:
    bpy.ops.export_scene.gltf(**kw, export_colors=True)

texture_dir.cleanup()

# ================================================================== motion list
MOTION = [
    {"node": "Waterwheel", "kind": "turn", "axis": [1, 0, 0], "speed": 0.7, "amount": 1, "phase": 0, "boost": 1.6},
    {"node": "Sun_Rays", "kind": "turn", "axis": [0, 0, 1], "speed": 0.22, "amount": 1, "phase": 0, "boost": 3.0},
    {"node": "Sun_Rays", "kind": "pulse", "axis": [0, 0, 1], "speed": 1.4, "amount": 0.025, "phase": 0, "boost": 1.0},
    {"node": "Chimney_Cowl", "kind": "turn", "axis": [0, 1, 0], "speed": 1.1, "amount": 1, "phase": 0, "boost": 1.5},
    {"node": "Bell_Yoke", "kind": "open", "axis": [-1, 0, 0], "speed": 1.0, "amount": 0.42, "phase": 0},
    {"node": "Bell_Yoke", "kind": "swing", "axis": [1, 0, 0], "speed": 2.6, "amount": 0.16, "phase": 0, "boost": 2.0},
    {"node": "Bell_Clapper", "kind": "swing", "axis": [1, 0, 0], "speed": 2.6, "amount": 0.32, "phase": 1.3, "boost": 2.0},
    {"node": "Lantern_L", "kind": "swing", "axis": [1, 0, 0], "speed": 1.3, "amount": 0.06, "phase": 0, "boost": 0.6},
    {"node": "Lantern_R", "kind": "swing", "axis": [1, 0, 0], "speed": 1.3, "amount": 0.06, "phase": 1.7, "boost": 0.6},
    {"node": "Lantern_L", "kind": "swing", "axis": [0, 0, 1], "speed": 0.9, "amount": 0.035, "phase": 0.5},
    {"node": "Lantern_R", "kind": "swing", "axis": [0, 0, 1], "speed": 0.9, "amount": 0.035, "phase": 2.4},
    {"node": "Pennant_L", "kind": "swing", "axis": [1, 0, 0], "speed": 0.8, "amount": 0.13, "phase": 0, "boost": 0.8},
    {"node": "Pennant_R", "kind": "swing", "axis": [1, 0, 0], "speed": 0.8, "amount": 0.13, "phase": 2.1, "boost": 0.8},
    {"node": "Pennant_L", "kind": "swing", "axis": [0, 0, 1], "speed": 1.1, "amount": 0.06, "phase": 1.0},
    {"node": "Pennant_R", "kind": "swing", "axis": [0, 0, 1], "speed": 1.1, "amount": 0.06, "phase": 3.0},
    {"node": "FY_Sun_Enamel_Glow", "kind": "glow", "axis": [0, 1, 0], "speed": 0.9, "amount": 0.22, "phase": 0, "boost": 1.0},
    {"node": "FY_Rim_Ember_Glow", "kind": "glow", "axis": [0, 1, 0], "speed": 1.2, "amount": 0.25, "phase": 0.8, "boost": 1.0},
    {"node": "FY_Lantern_Glow", "kind": "glow", "axis": [0, 1, 0], "speed": 5.3, "amount": 0.10, "phase": 0},
    {"node": "FY_Millrace_Glow", "kind": "glow", "axis": [0, 1, 0], "speed": 2.0, "amount": 0.2, "phase": 0.4, "boost": 0.6},
]
with open(os.path.join(OUT, 'forge_yard.json'), 'w') as fh:
    json.dump(MOTION, fh, indent=1)

# ================================================================== GLB inspection
with open(GLB, 'rb') as fh:
    data = fh.read()
jl = struct.unpack('<I', data[12:16])[0]
gj = json.loads(data[20:20 + jl])
tri = 0; colp = 0
for m in gj['meshes']:
    for p in m['primitives']:
        tri += gj['accessors'][p['indices']]['count'] // 3
        if 'COLOR_0' in p['attributes']: colp += 1
print('GLB size', len(data), 'tris', tri, 'meshes', len(gj['meshes']), 'prims', sum(len(m['primitives']) for m in gj['meshes']),
      'prims_with_COLOR_0', colp, 'materials', len(gj.get('materials', [])), 'images', len(gj.get('images', [])))
print('NODES', [n['name'] for n in gj['nodes']])
with open(os.path.join(OUT, '_build_report.json'), 'w') as fh:
    json.dump({'glb_bytes': len(data), 'triangles': tri, 'draw_primitives': sum(len(m['primitives']) for m in gj['meshes']),
               'materials': [m['name'] for m in gj['materials']], 'nodes': [n['name'] for n in gj['nodes']],
               'bounds_godot_min': mn, 'bounds_godot_max': mx, 'hole_vertex_hits': hole_hits, 'walk_vertex_hits': walk_hits,
               'moving_envelopes_radius': env, 'prims_with_COLOR_0': colp}, fh, indent=1)
