# Brann's Forge VR - hero gateway: enchanted_kitchen ("The Great Enchanted Tea Kettle")
# Deterministic Blender 4.5 build script. Run:
#   blender.exe -b -t 2 --factory-startup --python-exit-code 1 -P src/build_enchanted_kitchen.py
# Authoring is done in GODOT coordinates (X right, Y up, +Z to viewer) and converted to
# Blender (x, -z, y) on mesh creation. Exported with export_yup=True.
import bpy, bmesh, math, json, os
import numpy as np
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "output")
os.makedirs(OUT, exist_ok=True)
GLB = os.path.join(OUT, "enchanted_kitchen.glb")
JSN = os.path.join(OUT, "enchanted_kitchen.json")

bpy.ops.wm.read_factory_settings(use_empty=True)
PI = math.pi


def g2b(p):
    return V((p[0], -p[2], p[1]))


# ------------------------------------------------------------------ textures
TEX = {}


def vnoise(n, g, seed):
    r = np.random.default_rng(seed).random((g, g))
    c = np.arange(n) * g / n
    i0 = np.floor(c).astype(int)
    f = c - i0
    f = f * f * (3 - 2 * f)
    i1 = (i0 + 1) % g
    a = r[i0][:, i0]; b = r[i0][:, i1]; cc = r[i1][:, i0]; d = r[i1][:, i1]
    fx = f[None, :]; fy = f[:, None]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (cc * (1 - fx) + d * fx) * fy


def fbm(n, g, octv, seed):
    s = np.zeros((n, n)); amp = 1.0; tot = 0
    for o in range(octv):
        s += vnoise(n, g * 2 ** o, seed + o) * amp
        tot += amp; amp *= 0.5
    return s / tot


def voronoi(n, count, seed):
    rr = np.random.default_rng(seed)
    pts = rr.random((count, 2))
    yy, xx = np.mgrid[0:n, 0:n] / n
    d1 = np.full((n, n), 9.0); d2 = np.full((n, n), 9.0)
    for px, py in pts:
        dx = np.abs(xx - px); dx = np.minimum(dx, 1 - dx)
        dy = np.abs(yy - py); dy = np.minimum(dy, 1 - dy)
        d = np.sqrt(dx * dx + dy * dy)
        d2 = np.where(d < d1, d1, np.minimum(d2, d))
        d1 = np.minimum(d1, d)
    return d1, d2


def nmap(h, strength):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * strength
    n = np.dstack([-dx, -dy, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return n * 0.5 + 0.5


def mkimg(name, arr, noncolor=False):
    n = arr.shape[0]
    img = bpy.data.images.new(name, n, n, alpha=False)
    if noncolor:
        img.colorspace_settings.name = 'Non-Color'
    px = np.ones((n, n, 4), np.float32)
    px[..., :3] = np.clip(arr, 0, 1)
    img.pixels.foreach_set(px.ravel())
    img.file_format = 'PNG'
    img.pack()
    TEX[name] = img
    return img


def tint(base, var):
    return np.dstack([base[i] * var for i in range(3)])


def build_textures():
    # hammered copper
    n = 256
    d1, d2 = voronoi(n, 70, 11)
    h = d1 * 6 + fbm(n, 8, 3, 3) * 0.3
    var = 0.82 + 0.3 * fbm(n, 6, 4, 5) + 0.12 * (d1 * 8)
    col = tint((0.80, 0.40, 0.21), var)
    pat = np.clip((fbm(n, 10, 3, 9) - 0.62) * 4, 0, 1)[..., None]
    col = col * (1 - pat * 0.6) + np.array([0.36, 0.62, 0.52]) * pat * 0.6
    mkimg("T_Copper_Albedo", col)
    mkimg("T_Copper_Normal", nmap(h, 1.6), True)
    # raspberry speckled enamel
    for nm, base, spk in (("T_Enamel_Raspberry", (0.62, 0.08, 0.22), (0.98, 0.86, 0.78)),
                          ("T_Enamel_Mint", (0.47, 0.78, 0.66), (0.98, 0.90, 0.82))):
        var = 0.9 + 0.16 * fbm(n, 4, 4, len(nm))
        col = tint(base, var)
        rr = np.random.default_rng(len(nm) * 7).random((n, n))
        sp = (rr > 0.993)[..., None]
        col = np.where(sp, np.array(spk), col)
        dk = (rr < 0.004)[..., None]
        col = np.where(dk, col * 0.45, col)
        mkimg(nm, col)
    # glazed tiles (one tile per UV square)
    yy, xx = np.mgrid[0:n, 0:n] / n
    e = np.minimum(np.minimum(xx, 1 - xx), np.minimum(yy, 1 - yy))
    cx, cy = xx - 0.5, yy - 0.5
    rad = np.sqrt(cx * cx + cy * cy); ang = np.arctan2(cy, cx)
    c1, c2 = voronoi(n, 40, 21)
    crack = np.clip(1 - (c2 - c1) * 60, 0, 1)
    for nm, glaze, deep, motif, dot in (
            ("T_Tile_Mint", (0.42, 0.78, 0.66), (0.17, 0.46, 0.42), (0.98, 0.88, 0.78), (0.78, 0.16, 0.32)),
            ("T_Tile_Blush", (0.95, 0.60, 0.64), (0.66, 0.24, 0.34), (0.99, 0.90, 0.80), (0.30, 0.66, 0.56))):
        pool = np.clip(e * 7, 0, 1)
        var = 0.92 + 0.12 * fbm(n, 4, 3, 31 + len(nm))
        col = tint(glaze, var) * pool[..., None] + np.array(deep) * (1 - pool[..., None])
        petal = rad < (0.20 * (0.55 + 0.45 * np.abs(np.cos(2 * ang))))
        col = np.where(petal[..., None], np.array(motif) * 0.95, col)
        col = np.where((rad < 0.055)[..., None], np.array(dot), col)
        ring = (np.abs(rad - 0.33) < 0.012)
        col = np.where(ring[..., None], np.array(motif) * 0.9, col)
        col = col * (1 - 0.18 * crack[..., None])
        mkimg(nm, col)
    hb = np.clip(e * 9, 0, 1) ** 0.6 + 0.02 * fbm(n, 6, 2, 41) - 0.03 * crack
    mkimg("T_Tile_Normal", nmap(hb, 2.2), True)
    # rose porcelain 512
    n = 512
    yy, xx = np.mgrid[0:n, 0:n] / n
    col = tint((0.97, 0.90, 0.80), 0.96 + 0.05 * fbm(n, 4, 3, 51))
    rasp = np.array([0.72, 0.11, 0.30]); deepr = np.array([0.46, 0.05, 0.18])
    mint = np.array([0.36, 0.68, 0.56]); blush = np.array([0.95, 0.62, 0.66])
    for row in range(4):
        for k in range(4):
            px = (k + 0.5 * (row % 2) + 0.25) / 4; py = (row + 0.5) / 4
            dx = xx - px; dx = dx - np.round(dx)
            dy = yy - py; dy = dy - np.round(dy)
            r = np.sqrt(dx * dx + dy * dy); a = np.arctan2(dy, dx)
            for lk in (0.6, 2.2, 3.8, 5.2):
                lx = dx - np.cos(lk) * 0.075; ly = dy - np.sin(lk) * 0.075
                ca, sa = np.cos(-lk), np.sin(-lk)
                u = lx * ca - ly * sa; v = lx * sa + ly * ca
                leaf = (u / 0.042) ** 2 + (v / 0.017) ** 2 < 1
                col = np.where(leaf[..., None], mint, col)
            rose = r < 0.058 * (0.78 + 0.22 * np.cos(5 * a + row))
            col = np.where(rose[..., None], rasp, col)
            sw = (r < 0.04) & (np.sin(r * 260 - a * 2) > 0.35)
            col = np.where(sw[..., None], deepr, col)
            dots = (np.abs(r - 0.105) < 0.007) & (np.cos(a * 12) > 0.6)
            col = np.where(dots[..., None], blush * 0.9, col)
    band = (np.abs(yy - 0.0) < 0.012) | (np.abs(yy - 1.0) < 0.012) | (np.abs(yy - 0.5) < 0.004)
    col = np.where(band[..., None], rasp, col)
    mkimg("T_Porcelain_Rose", col)
    # awning stripes 256
    n = 256
    yy, xx = np.mgrid[0:n, 0:n] / n
    s = (xx * 14) % 1.0
    col = np.where((s < 0.5)[..., None], np.array([0.70, 0.10, 0.27]), np.array([0.97, 0.87, 0.76]))
    pin = (np.abs(s - 0.5) < 0.025) | (s < 0.025)
    col = np.where(pin[..., None], np.array([0.40, 0.72, 0.60]), col)
    weave = 0.93 + 0.05 * np.sin(xx * n * PI) * np.sin(yy * n * PI) + 0.06 * fbm(n, 6, 3, 61)
    mkimg("T_Awning_Stripe", col * weave[..., None])
    # icing, pastry, plate (128)
    n = 128
    rr = np.random.default_rng(71).random((n, n))
    col = tint((0.96, 0.62, 0.68), 0.93 + 0.1 * fbm(n, 4, 3, 72))
    col = np.where((rr > 0.985)[..., None], np.array([1.0, 0.9, 0.86]), col)
    mkimg("T_Icing_Blush", col)
    col = tint((0.80, 0.48, 0.20), 0.7 + 0.45 * fbm(n, 5, 4, 81))
    mkimg("T_Pastry_Crust", col)
    col = tint((0.17, 0.06, 0.10), 0.85 + 0.25 * fbm(n, 3, 4, 91))
    mkimg("T_Plate_Plum", col)


build_textures()

# ------------------------------------------------------------------ materials
MATS = {}
GLOWS = set()


def mat(name, color, rough=0.5, metal=0.0, tex=None, ntex=None, nstr=1.0, emit=None, estr=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if tex:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = TEX[tex]
        nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
    if ntex:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = TEX[ntex]
        nm = nt.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = nstr
        nt.links.new(t.outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
    if emit:
        b.inputs['Emission Color'].default_value = (*emit, 1)
        b.inputs['Emission Strength'].default_value = estr
        GLOWS.add(name)
    m.use_backface_culling = False
    m.diffuse_color = (*color, 1)
    MATS[name] = m
    return name


M_COP = mat("EK_Copper_Hammered", (0.80, 0.42, 0.24), 0.34, 1.0, "T_Copper_Albedo", "T_Copper_Normal", 0.6)
M_RAS = mat("EK_Enamel_Raspberry", (0.62, 0.08, 0.22), 0.24, 0.0, "T_Enamel_Raspberry")
M_MINT = mat("EK_Enamel_Mint", (0.47, 0.78, 0.66), 0.26, 0.0, "T_Enamel_Mint")
M_TILEM = mat("EK_Tile_Mint_Glaze", (0.42, 0.78, 0.66), 0.14, 0.0, "T_Tile_Mint", "T_Tile_Normal", 0.8)
M_TILEB = mat("EK_Tile_Blush_Glaze", (0.95, 0.60, 0.64), 0.14, 0.0, "T_Tile_Blush", "T_Tile_Normal", 0.8)
M_POR = mat("EK_Porcelain_Rose", (0.97, 0.90, 0.80), 0.18, 0.0, "T_Porcelain_Rose")
M_AWN = mat("EK_Awning_Stripe", (0.80, 0.45, 0.48), 0.75, 0.0, "T_Awning_Stripe")
M_ICE = mat("EK_Icing_Blush", (0.96, 0.62, 0.68), 0.38, 0.0, "T_Icing_Blush")
M_PAS = mat("EK_Pastry_Crust", (0.80, 0.48, 0.20), 0.55, 0.0, "T_Pastry_Crust")
M_PLT = mat("EK_Nameplate_Plum", (0.17, 0.06, 0.10), 0.35, 0.0, "T_Plate_Plum")
M_SIL = mat("EK_Spoon_Silver", (0.86, 0.80, 0.86), 0.22, 1.0)
M_IRON = mat("EK_Iron_Plum", (0.13, 0.08, 0.10), 0.55, 0.6)
M_GRIM = mat("EK_Glow_Rim", (1.0, 0.82, 0.52), 0.4, 0.0, emit=(1.0, 0.78, 0.45), estr=3.0)
M_GWIN = mat("EK_Glow_Window", (1.0, 0.74, 0.36), 0.5, 0.0, emit=(1.0, 0.70, 0.30), estr=4.0)
M_GTEA = mat("EK_Glow_Tea", (0.95, 0.42, 0.50), 0.2, 0.0, emit=(1.0, 0.45, 0.55), estr=3.5)
M_GSTM = mat("EK_Glow_Steam", (0.78, 0.96, 0.88), 0.6, 0.0, emit=(0.62, 0.95, 0.82), estr=1.4)


# ------------------------------------------------------------------ mesh builder
class MB:
    def __init__(s):
        s.v = []; s.f = []; s.uv = []

    def vert(s, p):
        s.v.append((float(p[0]), float(p[1]), float(p[2])))
        return len(s.v) - 1

    def face(s, ids, uv=None):
        s.f.append(list(ids)); s.uv.append(uv)


STATIC = {}


def S(m):
    if m not in STATIC:
        STATIC[m] = MB()
    return STATIC[m]


class Part(dict):
    def __missing__(self, k):
        self[k] = MB()
        return self[k]


def grid(mb, rows, ulen=1.0, vscale=1.0, box=False, cap0=False, cap1=False):
    R = len(rows); C = len(rows[0])
    idx = [[mb.vert(p) for p in row] for row in rows]
    mid = C // 2
    vc = [0.0]
    for i in range(1, R):
        vc.append(vc[-1] + (V(rows[i][mid]) - V(rows[i - 1][mid])).length)
    for i in range(R - 1):
        for j in range(C - 1):
            f = [idx[i][j], idx[i][j + 1], idx[i + 1][j + 1], idx[i + 1][j]]
            if box:
                mb.face(f)
            else:
                u0 = j / (C - 1) * ulen; u1 = (j + 1) / (C - 1) * ulen
                mb.face(f, [(u0, vc[i] * vscale), (u1, vc[i] * vscale), (u1, vc[i + 1] * vscale), (u0, vc[i + 1] * vscale)])
    if cap0:
        mb.face(list(reversed(idx[0][:-1])))
    if cap1:
        mb.face(idx[-1][:-1])


def frame_m(x, y, z):
    return Matrix(((x[0], y[0], z[0]), (x[1], y[1], z[1]), (x[2], y[2], z[2])))


IDM = Matrix.Identity(3)


def lathe(mb, prof, c, M=IDM, seg=24, urep=None, vscale=2.0, cap0=False, cap1=False, a0=0.0, a1=2 * PI, rmod=None):
    c = V(c)
    rows = []
    for (r, h) in prof:
        row = []
        for k in range(seg + 1):
            a = a0 + (a1 - a0) * k / seg
            rr = r * (rmod(a) if rmod else 1.0)
            row.append(c + M @ V((rr * math.cos(a), h, rr * math.sin(a))))
        rows.append(row)
    if urep is None:
        urep = max(1, round(max(p[0] for p in prof) * 2 * PI * 1.6))
    grid(mb, rows, ulen=urep, vscale=vscale, cap0=cap0, cap1=cap1)


def tube(mb, pts, r, seg=8, cap=True, closed=False, vscale=2.0):
    pts = [V(p) for p in pts]
    n = len(pts)
    rows = []
    prevN = None
    for i in range(n):
        if closed:
            T = (pts[(i + 1) % n] - pts[i - 1])
        else:
            T = pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]
        T.normalize()
        if prevN is None:
            N = T.orthogonal().normalized()
        else:
            N = (prevN - T * prevN.dot(T)).normalized()
        prevN = N
        B = T.cross(N)
        rad = r(i / (n - 1)) if callable(r) else r
        rows.append([pts[i] + (N * math.cos(2 * PI * k / seg) + B * math.sin(2 * PI * k / seg)) * rad for k in range(seg + 1)])
    if closed:
        rows.append(rows[0])
    grid(mb, rows, ulen=1.0, vscale=vscale, cap0=cap and not closed, cap1=cap and not closed)


_RB = None


def rbox(mb, c, hx, hy, hz, b, ax=(1, 0, 0), ay=(0, 1, 0), az=(0, 0, 1), uvlocal=False):
    global _RB
    if _RB is None:
        lats = [math.radians(a) for a in (-67.5, -22.5, 22.5, 67.5)]
        lons = [(k + 0.5) * PI / 4 for k in range(8)]
        ns = [V((math.cos(la) * math.cos(lo), math.sin(la), math.cos(la) * math.sin(lo))) for la in lats for lo in lons]
        mx = [max(abs(n[i]) for n in ns) for i in range(3)]
        _RB = [V((n[0] / mx[0], n[1] / mx[1], n[2] / mx[2])) for n in ns]
    c = V(c); ax = V(ax); ay = V(ay); az = V(az)
    h = (hx, hy, hz)
    ids = []
    for n in _RB:
        l = [(h[i] - b) * (1 if n[i] > 0 else -1) + b * n[i] for i in range(3)]
        ids.append(mb.vert(c + ax * l[0] + ay * l[1] + az * l[2]))
        if uvlocal:
            pass
    def uvof(i):
        n = _RB[i]
        l0 = (h[0] - b) * (1 if n[0] > 0 else -1) + b * n[0]
        l2 = (h[2] - b) * (1 if n[2] > 0 else -1) + b * n[2]
        return (l0 / (2 * hx) + 0.5, l2 / (2 * hz) + 0.5)
    for r in range(3):
        for k in range(8):
            q = [r * 8 + k, r * 8 + (k + 1) % 8, (r + 1) * 8 + (k + 1) % 8, (r + 1) * 8 + k]
            mb.face([ids[i] for i in q], [uvof(i) for i in q] if uvlocal else None)
    bot = [k for k in range(8)][::-1]
    top = [24 + k for k in range(8)]
    mb.face([ids[i] for i in bot], [uvof(i) for i in bot] if uvlocal else None)
    mb.face([ids[i] for i in top], [uvof(i) for i in top] if uvlocal else None)


def sphere(mb, c, r, seg=12, rings=7, M=IDM):
    prof = [(r * math.sin(PI * k / rings) + 1e-4, -r * math.cos(PI * k / rings)) for k in range(rings + 1)]
    lathe(mb, prof, c, M, seg=seg)


def ring(mb, c, R, r, M=IDM, seg=24, rs=8):
    # torus in local xz plane (axis local y)
    prof = [(R + r * math.cos(2 * PI * k / rs), r * math.sin(2 * PI * k / rs)) for k in range(rs + 1)]
    lathe(mb, prof, c, M, seg=seg)


MZ = frame_m((1, 0, 0), (0, 0, 1), (0, -1, 0))   # lathe axis -> +Z (faces viewer)
MX = frame_m((0, 1, 0), (1, 0, 0), (0, 0, -1))   # lathe axis -> +X
MXn = frame_m((0, 1, 0), (-1, 0, 0), (0, 0, 1))  # lathe axis -> -X

# ------------------------------------------------------------------ arch helpers
R0 = 0.84; SP = 1.94
ZV = V((0, 0, 1))


def arch_stations(n_arc=48, legs=(0.0, 0.4, 0.8, 1.2, 1.6)):
    st = []
    for y in legs:
        st.append((V((-R0, y, 0)), V((-1, 0, 0))))
    for k in range(n_arc + 1):
        a = PI * (1 - k / n_arc)
        N = V((math.cos(a), math.sin(a), 0))
        st.append((V((0, SP, 0)) + N * R0, N))
    for y in reversed(legs):
        st.append((V((R0, y, 0)), V((1, 0, 0))))
    return st


def arch_sweep(mb, prof, n_arc=48):
    rows = [[P + N * a + ZV * b for (a, b) in prof] for (P, N) in arch_stations(n_arc)]
    grid(mb, rows, box=True)


def arch_at(s, o):
    R = R0 + o
    La = PI * R
    if s < SP:
        return V((-R, s, 0)), V((-1, 0, 0)), V((0, 1, 0))
    if s < SP + La:
        a = PI - (s - SP) / R
        N = V((math.cos(a), math.sin(a), 0))
        return V((0, SP, 0)) + N * R, N, V((math.sin(a), -math.cos(a), 0))
    y = SP - (s - SP - La)
    return V((R, y, 0)), V((1, 0, 0)), V((0, -1, 0))


# ================================================================== HEARTH (static)
# mint enamel inner jamb - inner face exactly on the portal edge (o=0)
arch_sweep(S(M_MINT), [(0.11, -0.415), (0.04, -0.395), (0.006, -0.35), (0.0, -0.3), (0.0, 0.3), (0.006, 0.35), (0.04, 0.392), (0.11, 0.412)])
# copper bead lip around the jamb
arch_sweep(S(M_COP), [(0.07, 0.40), (0.085, 0.43), (0.11, 0.448), (0.14, 0.448), (0.165, 0.43), (0.175, 0.405)])
arch_sweep(S(M_COP), [(0.175, -0.405), (0.165, -0.43), (0.14, -0.448), (0.11, -0.448), (0.085, -0.43), (0.07, -0.40)])
# raspberry enamel hearth body (bulging rounded shell)
arch_sweep(S(M_RAS), [(0.16, 0.41), (0.20, 0.42), (0.44, 0.42), (0.50, 0.40), (0.545, 0.345), (0.57, 0.22), (0.58, 0.0),
                      (0.57, -0.22), (0.545, -0.345), (0.50, -0.40), (0.44, -0.42), (0.20, -0.42), (0.16, -0.41)])
# copper strap around the silhouette
tube(S(M_COP), [P + N * 0.592 for (P, N) in arch_stations(56)], 0.018, seg=8)
for (P, N) in arch_stations(24)[2:-2]:
    sphere(S(M_COP), P + N * 0.585 + ZV * 0.20, 0.016, seg=8, rings=4)
    sphere(S(M_COP), P + N * 0.585 - ZV * 0.20, 0.016, seg=8, rings=4)

# luminous contoured rim (beaded light rope following the inner rim)
rim_pts = []
for (P, N) in arch_stations(72, legs=(0.06, 0.3, 0.6, 0.9, 1.2, 1.5, 1.8)):
    rim_pts.append(P + N * 0.032 + ZV * 0.405)
L_acc = [0.0]
for i in range(1, len(rim_pts)):
    L_acc.append(L_acc[-1] + (rim_pts[i] - rim_pts[i - 1]).length)
# densify for beads
dense = []
for i in range(len(rim_pts) - 1):
    a, b = rim_pts[i], rim_pts[i + 1]
    m = max(1, int((b - a).length / 0.03))
    for k in range(m):
        dense.append(a.lerp(b, k / m))
dense.append(rim_pts[-1])
tube(S(M_GRIM), dense, lambda t: 0.015 + 0.008 * abs(math.sin(t * 130 * PI)), seg=6)

# icing cap with drips over the crown of the hearth
ic_rows = []
for k in range(61):
    a = math.radians(14 + 152 * k / 60)
    N = V((math.cos(a), math.sin(a), 0)); P = V((0, SP, 0)) + N * R0
    drip = 0.035 + 0.17 * max(0.0, math.sin(9 * a + 0.7)) ** 3 + 0.05 * max(0.0, math.sin(23 * a)) ** 4
    oe = 0.44 - drip
    prof = [(0.44, -0.432), (0.505, -0.41), (0.56, -0.355), (0.59, -0.23), (0.602, 0.0), (0.59, 0.23), (0.56, 0.355),
            (0.505, 0.415), (0.44, 0.436), (oe + 0.03, 0.437), (oe + 0.006, 0.433), (oe - 0.004, 0.424)]
    ic_rows.append([P + N * o + ZV * z for (o, z) in prof])
grid(S(M_ICE), ic_rows, box=True)

# windows (glowing butter portholes) on the legs
WINS = [(-1.14, 0.62), (-1.14, 1.32), (1.14, 0.62), (1.14, 1.32)]
for (wx, wy) in WINS:
    ring(S(M_COP), (wx, wy, 0.44), 0.125, 0.022, MZ, seg=24, rs=8)
    lathe(S(M_GWIN), [(0.0001, 0.012), (0.06, 0.008), (0.112, 0.0)], (wx, wy, 0.428), MZ, seg=20)
    rbox(S(M_IRON), (wx, wy, 0.443), 0.11, 0.008, 0.006, 0.004)
    rbox(S(M_IRON), (wx, wy, 0.443), 0.006, 0.11, 0.008, 0.004)
    # tiny copper sill with a pastry
    rbox(S(M_COP), (wx, wy - 0.16, 0.45), 0.10, 0.012, 0.04, 0.008)

# glazed tiles along the front band
tile_count = 0
for (o, m, diam) in ((0.215, M_TILEM, False), (0.315, M_TILEB, True), (0.415, M_TILEM, False)):
    L = 2 * SP + PI * (R0 + o)
    n = int(L / 0.112)
    for k in range(n):
        s = (k + 0.5) * L / n
        P, N, T = arch_at(s, o)
        if P.y < 0.17:
            continue
        if abs(P.x) < 0.95 and P.y > 2.78:
            continue
        if any((P - V((wx, wy, 0))).length < 0.185 for wx, wy in WINS):
            continue
        c = V((P.x, P.y, 0.432))
        if diam:
            T2 = (T + N).normalized(); N2 = (N - T).normalized()
            rbox(S(m), c, 0.036, 0.013, 0.036, 0.011, T2, ZV, N2, uvlocal=True)
        else:
            rbox(S(m), c, 0.047, 0.014, 0.047, 0.012, T, ZV, N, uvlocal=True)
        tile_count += 1
# back tile row
L = 2 * SP + PI * (R0 + 0.30)
n = int(L / 0.15)
for k in range(n):
    P, N, T = arch_at((k + 0.5) * L / n, 0.30)
    if P.y < 0.17:
        continue
    rbox(S(M_TILEM), V((P.x, P.y, -0.432)), 0.06, 0.014, 0.06, 0.012, T, -ZV, N, uvlocal=True)
    tile_count += 1

# copper plinth feet
for sx in (-1, 1):
    rbox(S(M_COP), (sx * 1.16, 0.07, 0.0), 0.31, 0.07, 0.50, 0.035)
    rbox(S(M_RAS), (sx * 1.16, 0.165, 0.0), 0.28, 0.03, 0.46, 0.02)

# ================================================================== NAMEPLATE (centre 0,2.995 ; front z=0.54)
PY = 2.995
rbox(S(M_PLT), (0, PY, 0.51), 0.89, 0.03, 0.19, 0.022, (1, 0, 0), (0, 0, 1), (0, 1, 0))
# copper rope frame around the writing area
rr_pts = []
hx, hy, cr = 0.845, 0.168, 0.06
for q, (cx, cy, a0) in enumerate(((hx - cr, hy - cr, 0), (-hx + cr, hy - cr, PI / 2), (-hx + cr, -hy + cr, PI), (hx - cr, -hy + cr, 1.5 * PI))):
    for k in range(7):
        a = a0 + (PI / 2) * k / 6
        rr_pts.append(V((cx + cr * math.cos(a), PY + cy + cr * math.sin(a), 0.548)))
dense = []
for i in range(len(rr_pts)):
    a, b = rr_pts[i], rr_pts[(i + 1) % len(rr_pts)]
    m = max(1, int((b - a).length / 0.025))
    for k in range(m):
        dense.append(a.lerp(b, k / m))
tube(S(M_COP), dense, lambda t: 0.016 + 0.005 * abs(math.sin(t * 90 * PI)), seg=7, cap=False, closed=True)
# scalloped icing beads under the plate (outside writing area)
for k in range(15):
    x = -0.77 + k * 0.11
    sphere(S(M_ICE), (x, 2.818, 0.515), 0.028, seg=10, rings=5)
# end medallions (teacup-saucer rosettes) with glowing jewels
for sx in (-1, 1):
    lathe(S(M_COP), [(0.0001, 0.05), (0.07, 0.045), (0.092, 0.025), (0.095, 0.0), (0.0001, 0.0)], (sx * 0.975, PY, 0.49), MZ, seg=20,
          rmod=lambda a: 1.0 + 0.07 * math.cos(8 * a))
    lathe(S(M_MINT), [(0.0001, 0.034), (0.045, 0.02), (0.058, 0.0)], (sx * 0.975, PY, 0.535), MZ, seg=16)
    sphere(S(M_GRIM), (sx * 0.975, PY, 0.572), 0.018, seg=10, rings=5)
    # brackets behind the plate
    rbox(S(M_COP), (sx * 0.55, PY, 0.455), 0.05, 0.08, 0.04, 0.015)
    tube(S(M_COP), [(sx * 0.62, PY - 0.17, 0.43), (sx * 0.66, PY - 0.24, 0.45), (sx * 0.60, PY - 0.27, 0.47), (sx * 0.56, PY - 0.22, 0.48)], 0.012, seg=6)

# ================================================================== AWNING (striped scalloped cafe awning)
AW = 0.98
NJ = 57
aw_rows = []
for i in range(7):
    t = i / 6
    row = []
    for j in range(NJ):
        u = -1 + 2 * j / (NJ - 1)
        zf = 0.70 - 0.07 * u * u
        yb, zb = 3.40, 0.385
        yf = 3.245
        y = yb + (yf - yb) * t + 0.035 * math.sin(PI * t)
        z = zb + (zf - zb) * t
        row.append(V((u * AW, y, z)))
    aw_rows.append(row)
mb = S(M_AWN)
idx = [[mb.vert(p) for p in row] for row in aw_rows]
for i in range(6):
    for j in range(NJ - 1):
        u0 = j / (NJ - 1); u1 = (j + 1) / (NJ - 1)
        mb.face([idx[i][j], idx[i][j + 1], idx[i + 1][j + 1], idx[i + 1][j]],
                [(u0, i / 6), (u1, i / 6), (u1, (i + 1) / 6), (u0, (i + 1) / 6)])
# valance with scallops: one scallop per stripe (14 stripes -> 28 half stripes)
vt = []; vb = []
NV = 113
for j in range(NV):
    u = -1 + 2 * j / (NV - 1)
    zf = 0.70 - 0.07 * u * u
    f = ((u + 1) / 2 * 14) % 1.0
    d = 0.042 * math.sqrt(max(0.0, 1 - (2 * f - 1) ** 2))
    vt.append(V((u * AW, 3.245, zf)))
    vb.append(V((u * AW, 3.205 - d, zf + 0.004)))
it = [mb.vert(p) for p in vt]; ib = [mb.vert(p) for p in vb]
for j in range(NV - 1):
    u0 = j / (NV - 1); u1 = (j + 1) / (NV - 1)
    mb.face([ib[j], ib[j + 1], it[j + 1], it[j]], [(u0, 0.0), (u1, 0.0), (u1, 0.2), (u0, 0.2)])
tube(S(M_COP), [V((p.x, p.y + 0.004, p.z + 0.004)) for p in vt[::4]], 0.013, seg=6)
tube(S(M_COP), [V((u * AW, 3.40, 0.385)) for u in np.linspace(-1, 1, 15)], 0.016, seg=6)
for sx in (-1, 1):
    tube(S(M_COP), [(sx * AW, 2.90, 0.38), (sx * AW, 3.40, 0.385)], 0.02, seg=8)
    tube(S(M_COP), [(sx * (AW - 0.03), 2.97, 0.40), (sx * (AW - 0.02), 3.12, 0.58), (sx * (AW - 0.06), 3.23, 0.66)], 0.012, seg=6)
    sphere(S(M_COP), (sx * AW, 3.42, 0.385), 0.03, seg=10, rings=5)

# ================================================================== TEAPOT CRADLE (static machinery)
A = V((-0.15, 3.93, -0.06))     # teapot axle
TH = 0.50                       # rest tilt (clockwise)
for zz, zf in ((0.425, 0.22), (-0.525, -0.30)):
    sgn = 1 if zz > 0 else -1
    tube(S(M_COP), [(A.x, A.y, zz), (A.x - 0.03, A.y - 0.2, zz + sgn * 0.01), (A.x - 0.02, 3.50, zz - sgn * 0.04),
                    (A.x, 3.42, zz - sgn * 0.10), (A.x, 3.37, zf)], 0.026, seg=8)
    lathe(S(M_COP), [(0.0001, 0.03), (0.05, 0.03), (0.06, 0.0), (0.05, -0.03), (0.0001, -0.03)], (A.x, A.y, zz), MZ, seg=16)
tube(S(M_COP), [(A.x + 0.30 * math.cos(a), 3.37, -0.04 + 0.26 * math.sin(a)) for a in np.linspace(0, 2 * PI, 25)], 0.022, seg=7, cap=False)
for a in (0.4, 2.0, 3.6, 5.2):
    sphere(S(M_COP), (A.x + 0.30 * math.cos(a), 3.36, -0.04 + 0.26 * math.sin(a)), 0.035, seg=10, rings=5)

# chimney with copper cap (steam vent) behind the spoon wheel
tube(S(M_COP), [(-0.90, 2.95, -0.28), (-0.90, 3.48, -0.28)], 0.06, seg=12)
lathe(S(M_RAS), [(0.075, 0.0), (0.085, 0.03), (0.07, 0.05), (0.05, 0.06)], (-0.90, 3.46, -0.28), seg=14)

# teacup on its copper column (static) -------------------------------------------
CUP = V((1.16, 2.96, 0.0))
tube(S(M_COP), [(CUP.x, 2.70, CUP.z), (CUP.x, CUP.y, CUP.z)], 0.035, seg=10)
tube(S(M_COP), [(CUP.x - 0.03, 2.72, CUP.z), (CUP.x - 0.12, 2.82, CUP.z), (CUP.x - 0.14, 2.92, CUP.z), (CUP.x - 0.08, 2.96, CUP.z)], 0.012, seg=6)
lathe(S(M_POR), [(0.0001, 0.0), (0.09, 0.0), (0.18, 0.012), (0.205, 0.03), (0.19, 0.034), (0.09, 0.02), (0.0001, 0.02)], CUP, seg=24, urep=3)
lathe(S(M_POR), [(0.06, 0.02), (0.075, 0.04), (0.12, 0.08), (0.16, 0.15), (0.175, 0.24), (0.168, 0.245), (0.15, 0.16), (0.11, 0.09), (0.0001, 0.07)],
      CUP, seg=24, urep=3)
ring(S(M_RAS), CUP + V((0, 0.215, 0)), 0.172, 0.008, seg=24, rs=6)
ring(S(M_COP), CUP + V((0, 0.03, 0)), 0.07, 0.01, seg=16, rs=6)
lathe(S(M_GTEA), [(0.0001, 0.212), (0.16, 0.205)], CUP, seg=20)
tube(S(M_POR), [CUP + V((0.165, 0.20, 0)), CUP + V((0.25, 0.20, 0)), CUP + V((0.27, 0.14, 0)), CUP + V((0.16, 0.09, 0))], 0.02, seg=7)

# spoon wheel post
WC = V((-1.12, 3.42, 0.08))
tube(S(M_COP), [(WC.x, 2.76, 0.01), (WC.x, WC.y, 0.01)], 0.03, seg=10)
tube(S(M_COP), [(WC.x, WC.y, 0.0), (WC.x, WC.y, 0.06)], 0.02, seg=8)

# side shelves, hooks, patisserie
def macaron(mb_shell, mb_fill, c, r=0.05):
    c = V(c)
    lathe(mb_shell, [(0.0001, 0.0), (r * 0.9, 0.002), (r, 0.012), (r * 0.8, 0.022), (0.0001, 0.026)], c + V((0, 0.0, 0)), seg=14)
    lathe(mb_fill, [(r * 0.88, 0.024), (r * 0.9, 0.034)], c, seg=14)
    lathe(mb_shell, [(0.0001, 0.034), (r * 0.8, 0.036), (r, 0.046), (r * 0.9, 0.056), (0.0001, 0.06)], c, seg=14)


def cupcake(P, c):
    c = V(c)
    lathe(P[M_MINT], [(0.0001, 0.0), (0.045, 0.0), (0.06, 0.07), (0.0001, 0.07)], c, seg=16, rmod=lambda a: 1 + 0.06 * math.cos(16 * a))
    lathe(P[M_ICE], [(0.065, 0.065), (0.07, 0.09), (0.05, 0.11), (0.055, 0.125), (0.035, 0.14), (0.03, 0.155), (0.012, 0.175), (0.0001, 0.18)],
          c, seg=16, rmod=lambda a: 1 + 0.08 * math.cos(6 * a))
    sphere(P[M_RAS], c + V((0, 0.195, 0)), 0.02, seg=10, rings=5)


SP_static = Part()
for sx in (-1, 1):
    x0 = sx * 1.51
    rbox(S(M_COP), (x0, 0.43, 0.0), 0.09, 0.014, 0.22, 0.008)
    tube(S(M_COP), [(sx * 1.43, 0.30, -0.15), (sx * 1.56, 0.42, -0.15)], 0.01, seg=6)
    tube(S(M_COP), [(sx * 1.43, 0.30, 0.15), (sx * 1.56, 0.42, 0.15)], 0.01, seg=6)
    for zi, (shell, fill) in enumerate(((M_RAS, M_ICE), (M_MINT, M_ICE), (M_ICE, M_RAS))):
        macaron(S(shell), S(fill), (x0, 0.445 + zi * 0.061, 0.09 * sx))
    if sx < 0:
        cupcake(STATIC_P := Part(), (x0, 0.445, -0.10))
        for k, v in STATIC_P.items():
            o = S(k); off = len(o.v); o.v += v.v
            for f, uv in zip(v.f, v.uv):
                o.face([i + off for i in f], uv)
    else:
        # croissant
        pts = [V((x0 + 0.02 * math.sin(a), 0.475 + 0.01 * math.sin(a * 2), -0.10 + 0.08 * math.cos(a))) for a in np.linspace(-1.2, 1.2, 15)]
        pts = [V((x0 - 0.05 * math.cos(a * 0.9) + 0.03, 0.47, -0.10 + 0.09 * math.sin(a))) for a in np.linspace(-1.3, 1.3, 17)]
        tube(S(M_PAS), pts, lambda t: 0.012 + 0.03 * math.sin(PI * t) * (0.75 + 0.25 * abs(math.cos(t * 5 * PI))), seg=10)
    # pan hooks (static pegs)
    for (py, pz) in ((1.55 + 0.33, 0.12 if sx < 0 else -0.15), (0.95 + 0.33, -0.18 if sx < 0 else 0.15)):
        tube(S(M_IRON), [(sx * 1.41, py, pz), (sx * 1.50, py, pz), (sx * 1.51, py + 0.03, pz)], 0.012, seg=6)

# ================================================================== MOVING PARTS
MOVERS = []   # (name, Part, origin, parent_name)


def mover(name, part, origin, parent=None):
    MOVERS.append((name, part, V(origin), parent))


ct, st_ = math.cos(TH), math.sin(TH)
XT = V((ct, -st_, 0)); UT = V((st_, ct, 0))
MT = frame_m(XT, UT, ZV)


def tp(x, y, z=0.0):
    return A + XT * x + UT * y + ZV * z


# --- Teapot (pivot on its axle, tilted)
TP = Part()
lathe(TP[M_POR], [(0.0001, -0.265), (0.22, -0.265), (0.235, -0.245), (0.30, -0.20), (0.38, -0.12), (0.43, -0.02), (0.44, 0.05),
                  (0.42, 0.13), (0.36, 0.21), (0.28, 0.265), (0.225, 0.285), (0.215, 0.30)], A, MT, seg=32, urep=5, vscale=1.6)
ring(TP[M_RAS], tp(0, -0.02), 0.432, 0.016, MT, seg=32, rs=6)
ring(TP[M_RAS], tp(0, 0.215), 0.355, 0.012, MT, seg=32, rs=6)
ring(TP[M_COP], tp(0, -0.25), 0.235, 0.018, MT, seg=28, rs=6)
ring(TP[M_COP], tp(0, 0.295), 0.222, 0.014, MT, seg=28, rs=6)
spout_l = [(0.30, -0.10), (0.40, -0.07), (0.50, -0.01), (0.58, 0.08), (0.64, 0.18), (0.69, 0.26), (0.72, 0.30)]
tube(TP[M_POR], [tp(x, y) for x, y in spout_l], lambda t: 0.09 * (1 - t) + 0.036 * t, seg=12, cap=False)
d_loc = V((0.72 - 0.69, 0.30 - 0.26, 0)).normalized()
SPDIR = (XT * d_loc.x + UT * d_loc.y).normalized()
TIP = tp(0.72, 0.30)
sdM = frame_m(SPDIR.orthogonal().normalized(), SPDIR, SPDIR.cross(SPDIR.orthogonal().normalized()))
ring(TP[M_COP], TIP, 0.04, 0.009, sdM, seg=14, rs=6)
handle_l = [(-0.36, 0.20), (-0.50, 0.24), (-0.60, 0.17), (-0.62, 0.05), (-0.55, -0.08), (-0.40, -0.14)]
tube(TP[M_POR], [tp(x, y) for x, y in handle_l], 0.034, seg=10)
for (x, y) in ((-0.58, 0.20), (-0.59, -0.03)):
    ring(TP[M_RAS], tp(x, y), 0.036, 0.008, frame_m(XT, UT, ZV), seg=10, rs=5)
tube(TP[M_COP], [A + ZV * -0.51, A + ZV * 0.41], 0.022, seg=10)
mover("Teapot_Pivot", TP, A)

LID = Part()
lid_o = tp(0, 0.30)
lathe(LID[M_POR], [(0.226, 0.29), (0.222, 0.33), (0.19, 0.38), (0.12, 0.425), (0.06, 0.442), (0.0001, 0.445)], A, MT, seg=28, urep=3)
lathe(LID[M_COP], [(0.05, 0.44), (0.055, 0.46), (0.035, 0.475), (0.0001, 0.48)], A, MT, seg=14)
sphere(LID[M_GTEA], tp(0, 0.51), 0.036, seg=12, rings=6)
ring(LID[M_RAS], tp(0, 0.36), 0.205, 0.01, MT, seg=28, rs=5)
mover("Teapot_Lid", LID, lid_o, "Teapot_Pivot")

# --- Enchanted tea stream (world-fixed, rises from the spout into the cup)
STR = Part()
E = CUP + V((-0.02, 0.21, 0.0))
C1 = TIP + SPDIR * 0.32
spts = [TIP - SPDIR * 0.08]
for k in range(25):
    t = k / 24
    spts.append(TIP * (1 - t) ** 2 + C1 * 2 * t * (1 - t) + E * t * t)
tube(STR[M_GTEA], spts, lambda t: 0.034 * (1 - t) + 0.018 * t + 0.004 * math.sin(t * 40), seg=10)
for k, t in enumerate((0.35, 0.55, 0.72, 0.86)):
    p = TIP * (1 - t) ** 2 + C1 * 2 * t * (1 - t) + E * t * t
    sphere(STR[M_GTEA], p + V((0.04 * (-1) ** k, 0.02, 0.03 * (-1) ** k)), 0.012, seg=8, rings=4)
ring(STR[M_GTEA], E + V((0.0, 0.005, 0)), 0.05, 0.008, seg=16, rs=5)
mover("Tea_Stream", STR, E)

# --- Spoon wheel (kinetic sculpture)
def spoon(P, base, d, up, L=0.30, mat_=M_SIL):
    base = V(base); d = V(d).normalized(); up = V(up).normalized(); side = d.cross(up)
    tube(P[mat_], [base + d * (L * t) for t in np.linspace(0, 0.66, 6)], lambda t: 0.011 - 0.004 * t, seg=6)
    lathe(P[mat_], [(0.0001, -1), (0.6, -0.8), (0.95, -0.3), (1.0, 0.0), (0.85, 0.4), (0.0001, 0.55)],
          base + d * (L * 0.82), frame_m(side * 0.033, up * 0.02, d * 0.06), seg=12)


def whisk(P, base, d, up, L=0.30):
    base = V(base); d = V(d).normalized(); up = V(up).normalized(); side = d.cross(up)
    tube(P[M_RAS], [base, base + d * (L * 0.45)], 0.016, seg=8)
    hb = base + d * (L * 0.45)
    for k in range(4):
        lat = side * math.cos(k * PI / 4) + up * math.sin(k * PI / 4)
        pts = [hb + d * (0.17 * (0.5 - 0.5 * math.cos(f))) + lat * (0.05 * math.sin(f) * (1 - 0.25 * math.cos(f)))
               for f in np.linspace(0, 2 * PI, 17)]
        tube(P[M_SIL], pts, 0.0035, seg=4, cap=False)


WH = Part()
ring(WH[M_COP], WC + V((0, 0, 0.09)), 0.30, 0.02, MZ, seg=36, rs=7)
ring(WH[M_MINT], WC + V((0, 0, 0.09)), 0.255, 0.01, MZ, seg=36, rs=5)
lathe(WH[M_MINT], [(0.0001, 0.0), (0.07, 0.0), (0.085, 0.03), (0.06, 0.06), (0.0001, 0.065)], WC + V((0, 0, 0.05)), MZ, seg=18,
      rmod=lambda a: 1 + 0.08 * math.cos(6 * a))
sphere(WH[M_RAS], WC + V((0, 0, 0.115)), 0.035, seg=12, rings=6)
for k in range(6):
    a = k * PI / 3
    d = V((math.cos(a), math.sin(a), 0))
    tube(WH[M_COP], [WC + V((0, 0, 0.09)) + d * 0.06, WC + V((0, 0, 0.09)) + d * 0.30], 0.009, seg=6)
    if k % 2 == 0:
        spoon(WH, WC + V((0, 0, 0.09)) + d * 0.16, d, ZV, 0.26)
    else:
        whisk(WH, WC + V((0, 0, 0.09)) + d * 0.18, d, ZV, 0.30)
mover("Spoon_Wheel", WH, WC)

# --- Flying spoons, whisk, cupcake
for nm, o, d in (("Spoon_Fly_1", (1.30, 4.15, 0.22), (0.5, -0.8, 0.25)), ("Spoon_Fly_2", (1.42, 3.62, 0.30), (-0.3, -0.9, 0.2))):
    P = Part(); dv = V(d).normalized()
    spoon(P, V(o) - dv * 0.15, dv, V((0.2, 0.3, 1)), 0.30)
    mover(nm, P, o)
P = Part(); dv = V((0.35, 0.9, -0.1)).normalized()
whisk(P, V((-1.30, 4.12, 0.22)) - dv * 0.15, dv, ZV, 0.30)
mover("Whisk_Fly", P, (-1.30, 4.12, 0.22))
P = Part(); cupcake(P, (0.95, 4.22, 0.25)); mover("Cupcake_Float", P, (0.95, 4.30, 0.25))

# --- Steam curls
def steam(P, base, h=0.5, turns=2.0, r0=0.03, r1=0.10, ph=0.0):
    base = V(base)
    pts = []
    for k in range(40):
        t = k / 39
        a = ph + turns * 2 * PI * t
        rr = r0 + (r1 - r0) * t
        pts.append(base + V((rr * math.cos(a), h * t, rr * math.sin(a) * 0.7)))
    tube(P[M_GSTM], pts, lambda t: 0.026 * (1 - t) ** 0.7 + 0.004, seg=7)


P = Part(); steam(P, (1.22, 3.22, 0.03), 0.48, 1.6, 0.02, 0.08); mover("Steam_Curl_1", P, (1.22, 3.22, 0.03))
P = Part(); steam(P, (-0.90, 3.50, -0.28), 0.55, 2.0, 0.02, 0.10); mover("Steam_Curl_2", P, (-0.90, 3.50, -0.28))
P = Part(); steam(P, (-0.90, 3.52, -0.28), 0.45, 1.5, 0.03, 0.08, ph=PI); mover("Steam_Curl_3", P, (-0.90, 3.52, -0.28))

# --- Copper pans (swing on hooks)
for nm, sx, py, pz in (("Pan_L1", -1, 1.55, 0.12), ("Pan_L2", -1, 0.95, -0.18), ("Pan_R1", 1, 1.55, -0.15), ("Pan_R2", 1, 0.95, 0.15)):
    P = Part()
    M = MX if sx > 0 else MXn
    c = V((sx * 1.432, py, pz))
    lathe(P[M_COP], [(0.0001, 0.0), (0.10, 0.0), (0.12, 0.02), (0.128, 0.058), (0.122, 0.062)], c, M, seg=24)
    lathe(P[M_COP], [(0.118, 0.06), (0.11, 0.024), (0.095, 0.012), (0.0001, 0.01)], c, M, seg=24)
    tube(P[M_COP], [c + V((sx * 0.03, 0.12, 0)), c + V((sx * 0.035, 0.30, 0))], 0.014, seg=6)
    ring(P[M_COP], c + V((sx * 0.035, 0.33, 0)), 0.025, 0.006, MX, seg=12, rs=5)
    mover(nm, P, (sx * 1.47, py + 0.33, pz))

# --- Window shutters (open on approach)
for k, (wx, wy) in enumerate(WINS):
    sx = -1 if wx < 0 else 1
    hinge = V((wx + sx * 0.125, wy, 0.485))
    P = Part()
    cc = V((wx, wy, 0.485))
    ring(P[M_COP], cc, 0.105, 0.013, MZ, seg=24, rs=6)
    for a in (0.0, PI / 2, PI / 4, -PI / 4):
        d = V((math.cos(a), math.sin(a), 0))
        tube(P[M_COP], [cc - d * 0.1, cc + d * 0.1], 0.006, seg=5)
    sphere(P[M_COP], cc + V((0, 0, 0.012)), 0.022, seg=10, rings=5)
    tube(P[M_COP], [hinge + V((0, -0.06, 0)), hinge + V((0, 0.06, 0))], 0.012, seg=8)
    tube(P[M_COP], [hinge, cc + V((-sx * 0.0, 0, 0))], 0.008, seg=5)
    nm = "Shutter_%s%d" % ("L" if sx < 0 else "R", 1 if wy < 1 else 2)
    mover(nm, P, hinge)

# ================================================================== BUILD OBJECTS
root = bpy.data.objects.new("EnchantedKitchen_Gate", None)
bpy.context.scene.collection.objects.link(root)
ORIG = {"EnchantedKitchen_Gate": V((0, 0, 0))}
OBJ = {}
DENS = 1.6


def build(name, parts, origin, parent):
    me = bpy.data.meshes.new(name + "_Mesh")
    verts = []; faces = []; mids = []; uvl = []; emis = []
    o = V(origin)
    slots = []
    for (m, mb) in parts:
        if not mb.f:
            continue
        mi = len(slots); slots.append(m)
        off = len(verts)
        verts += [g2b(V(p) - o) for p in mb.v]
        for f, uv in zip(mb.f, mb.uv):
            faces.append([off + i for i in f]); mids.append(mi); emis.append(m in GLOWS)
            if uv is None:
                pts = [V(mb.v[i]) for i in f]
                n = V((0, 0, 0))
                for k in range(len(pts)):
                    a = pts[k]; b = pts[(k + 1) % len(pts)]
                    n += V(((a.y - b.y) * (a.z + b.z), (a.z - b.z) * (a.x + b.x), (a.x - b.x) * (a.y + b.y)))
                ax = max(range(3), key=lambda q: abs(n[q]))
                if ax == 0:
                    uv = [(p.z * DENS, p.y * DENS) for p in pts]
                elif ax == 1:
                    uv = [(p.x * DENS, p.z * DENS) for p in pts]
                else:
                    uv = [(p.x * DENS, p.y * DENS) for p in pts]
            uvl.extend(uv)
    me.from_pydata(verts, [], faces)
    uvlay = me.uv_layers.new(name="UVMap")
    uvlay.data.foreach_set("uv", [c for uv in uvl for c in uv])
    for m in slots:
        me.materials.append(MATS[m])
    me.polygons.foreach_set("material_index", mids)
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    me.shade_smooth()
    try:
        me.set_sharp_from_angle(angle=math.radians(50))
    except Exception:
        pass
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = OBJ.get(parent, root)
    ob.location = g2b(o) - g2b(ORIG[parent or "EnchantedKitchen_Gate"])
    ORIG[name] = o
    OBJ[name] = ob
    ob["emis"] = emis
    return ob


STATIC_NAMES = {M_COP: "Hearth_Copper", M_RAS: "Hearth_Enamel_Raspberry", M_MINT: "Hearth_Enamel_Mint", M_TILEM: "Hearth_Tiles_Mint",
                M_TILEB: "Hearth_Tiles_Blush", M_POR: "Teacup_Porcelain", M_AWN: "Awning_Canopy", M_ICE: "Hearth_Icing",
                M_PAS: "Patisserie_Pastry", M_PLT: "Nameplate_Board", M_IRON: "Hearth_Ironwork", M_GRIM: "Glow_Rim_Trim",
                M_GWIN: "Glow_Windows", M_GTEA: "Glow_Teacup_Tea"}
for m, mb in STATIC.items():
    build("Static_" + STATIC_NAMES.get(m, m), [(m, mb)], (0, 0, 0), None)
for (nm, part, o, par) in MOVERS:
    build(nm, list(part.items()), o, par)

bpy.context.view_layer.update()

# ================================================================== vertex AO (COLOR_0)
meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
allv = []; allf = []
for ob in meshes:
    mw = ob.matrix_world
    off = len(allv)
    allv += [mw @ v.co for v in ob.data.vertices]
    allf += [[off + i for i in p.vertices] for p in ob.data.polygons]
bvh = BVHTree.FromPolygons(allv, allf, epsilon=0.0)
DIRS = []
NR = 14
for i in range(NR):
    z = math.sqrt(1 - (i + 0.5) / NR)
    r = math.sqrt(max(0, 1 - z * z)); a = i * 2.39996
    DIRS.append((r * math.cos(a), r * math.sin(a), z))
MAXD = 0.32
tot_tris = 0
for ob in meshes:
    me = ob.data
    mw = ob.matrix_world
    emis = list(ob["emis"])
    ao = []
    for v in me.vertices:
        p = mw @ v.co
        n = v.normal.copy()
        if n.length < 0.5:
            ao.append(1.0); continue
        t = n.orthogonal().normalized(); b = n.cross(t)
        occ = 0.0
        org = p + n * 0.004
        for dx, dy, dz in DIRS:
            hit = bvh.ray_cast(org, t * dx + b * dy + n * dz, MAXD)
            if hit[0] is not None:
                occ += 1.0 - 0.55 * hit[3] / MAXD
        a = 1.0 - occ / NR
        g = p  # gentle low-frequency hand-painted value variation
        var = 0.95 + 0.05 * math.sin(g.x * 7.1 + g.z * 3.3) * math.cos(g.y * 5.7 - g.x * 2.1)
        ao.append(max(0.22, min(1.0, (0.25 + 0.75 * a ** 1.4) * var)))
    cols = []
    for pi_, poly in enumerate(me.polygons):
        for li in poly.loop_indices:
            if emis[pi_]:
                cols += (1.0, 1.0, 1.0, 1.0)
            else:
                c = ao[me.loops[li].vertex_index]
                cols += (c, c, c, 1.0)
    ca = me.color_attributes.new(name="Col", type='BYTE_COLOR', domain='CORNER')
    ca.data.foreach_set("color", cols)
    me.color_attributes.active_color = ca
    try:
        me.color_attributes.render_color_index = 0
    except Exception:
        pass
    del ob["emis"]
    me.calc_loop_triangles()
    tot_tris += len(me.loop_triangles)

# ================================================================== checks
mn = [9, 9, 9]; mx = [-9, -9, -9]; viol = 0
for ob in meshes:
    mw = ob.matrix_world
    for v in ob.data.vertices:
        w = mw @ v.co
        g = (w.x, w.z, -w.y)
        for i in range(3):
            mn[i] = min(mn[i], g[i]); mx[i] = max(mx[i], g[i])
        x, y = g[0], g[1]
        if y > 0.045 and abs(x) < 0.839 and (y < SP or x * x + (y - SP) ** 2 < 0.839 ** 2):
            viol += 1
draws = sum(len(o.data.materials) for o in meshes)
print("BOUNDS min", [round(a, 3) for a in mn], "max", [round(a, 3) for a in mx])
print("TRIS", tot_tris, "DRAWS", draws, "OBJECTS", len(meshes), "TILES", tile_count, "APERTURE_VIOLATIONS", viol)

# ================================================================== export
for img in bpy.data.images:
    if not img.packed_file:
        try:
            img.pack()
        except Exception:
            pass
kw = dict(filepath=GLB, export_format='GLB', export_yup=True, export_apply=True, export_animations=False,
          export_cameras=False, export_lights=False, export_extras=False, export_image_format='AUTO')
try:
    bpy.ops.export_scene.gltf(export_vertex_color='ACTIVE', **kw)
except TypeError:
    bpy.ops.export_scene.gltf(export_colors=True, **kw)
print("GLB_BYTES", os.path.getsize(GLB))

# ================================================================== motion list
tilt_up = [round(st_, 4), round(ct, 4), 0.0]
motions = [
    {"node": "Spoon_Wheel", "kind": "turn", "axis": [0, 0, 1], "speed": 0.75, "amount": 1, "phase": 0, "boost": 2.2},
    {"node": "Teapot_Pivot", "kind": "open", "axis": [0, 0, -1], "speed": 1.0, "amount": 0.14, "phase": 0},
    {"node": "Teapot_Pivot", "kind": "swing", "axis": [0, 0, 1], "speed": 1.3, "amount": 0.025, "phase": 0, "boost": 0.8},
    {"node": "Teapot_Lid", "kind": "bob", "axis": tilt_up, "speed": 21.0, "amount": 0.01, "phase": 0, "boost": 1.5},
    {"node": "Teapot_Lid", "kind": "swing", "axis": [0, 0, 1], "speed": 17.0, "amount": 0.05, "phase": 0.7, "boost": 1.5},
    {"node": "Tea_Stream", "kind": "pulse", "axis": [0, 1, 0], "speed": 7.0, "amount": 0.03, "phase": 0, "boost": 1.0},
    {"node": "EK_Glow_Tea", "kind": "glow", "axis": [0, 0, 1], "speed": 3.0, "amount": 0.35, "phase": 0, "boost": 1.0},
    {"node": "EK_Glow_Window", "kind": "glow", "axis": [0, 0, 1], "speed": 1.1, "amount": 0.25, "phase": 1.0},
    {"node": "EK_Glow_Rim", "kind": "glow", "axis": [0, 0, 1], "speed": 0.8, "amount": 0.2, "phase": 0.5, "boost": 0.8},
    {"node": "EK_Glow_Steam", "kind": "glow", "axis": [0, 0, 1], "speed": 1.7, "amount": 0.3, "phase": 2.0},
    {"node": "Shutter_L1", "kind": "open", "axis": [0, -1, 0], "speed": 1.0, "amount": 1.25, "phase": 0},
    {"node": "Shutter_L2", "kind": "open", "axis": [0, -1, 0], "speed": 1.0, "amount": 1.25, "phase": 0},
    {"node": "Shutter_R1", "kind": "open", "axis": [0, 1, 0], "speed": 1.0, "amount": 1.25, "phase": 0},
    {"node": "Shutter_R2", "kind": "open", "axis": [0, 1, 0], "speed": 1.0, "amount": 1.25, "phase": 0},
    {"node": "Spoon_Fly_1", "kind": "bob", "axis": [0, 1, 0], "speed": 1.6, "amount": 0.05, "phase": 0, "boost": 0.8},
    {"node": "Spoon_Fly_1", "kind": "swing", "axis": [0, 0, 1], "speed": 1.1, "amount": 0.25, "phase": 0.4},
    {"node": "Spoon_Fly_2", "kind": "bob", "axis": [0, 1, 0], "speed": 1.9, "amount": 0.04, "phase": 1.7, "boost": 0.8},
    {"node": "Spoon_Fly_2", "kind": "swing", "axis": [0, 0, 1], "speed": 1.3, "amount": 0.3, "phase": 2.1},
    {"node": "Whisk_Fly", "kind": "bob", "axis": [0, 1, 0], "speed": 1.4, "amount": 0.05, "phase": 3.0, "boost": 0.8},
    {"node": "Whisk_Fly", "kind": "turn", "axis": [0, 1, 0], "speed": 0.9, "amount": 1, "phase": 0, "boost": 1.5},
    {"node": "Cupcake_Float", "kind": "bob", "axis": [0, 1, 0], "speed": 1.2, "amount": 0.04, "phase": 0.9},
    {"node": "Cupcake_Float", "kind": "turn", "axis": [0, 1, 0], "speed": 0.5, "amount": 1, "phase": 0},
    {"node": "Steam_Curl_1", "kind": "turn", "axis": [0, 1, 0], "speed": 0.9, "amount": 1, "phase": 0, "boost": 1.0},
    {"node": "Steam_Curl_1", "kind": "pulse", "axis": [0, 1, 0], "speed": 2.1, "amount": 0.06, "phase": 0},
    {"node": "Steam_Curl_2", "kind": "turn", "axis": [0, 1, 0], "speed": -0.7, "amount": 1, "phase": 0},
    {"node": "Steam_Curl_2", "kind": "bob", "axis": [0, 1, 0], "speed": 1.5, "amount": 0.025, "phase": 0.3},
    {"node": "Steam_Curl_3", "kind": "turn", "axis": [0, 1, 0], "speed": 1.1, "amount": 1, "phase": 0},
    {"node": "Steam_Curl_3", "kind": "pulse", "axis": [0, 1, 0], "speed": 1.8, "amount": 0.06, "phase": 1.4},
]
for i, nm in enumerate(("Pan_L1", "Pan_L2", "Pan_R1", "Pan_R2")):
    motions.append({"node": nm, "kind": "swing", "axis": [1, 0, 0], "speed": 1.4 + 0.2 * i, "amount": 0.09, "phase": i * 1.3, "boost": 1.2})
with open(JSN, "w") as fh:
    json.dump(motions, fh, indent=1)
print("DONE")
