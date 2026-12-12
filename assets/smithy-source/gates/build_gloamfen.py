# Gloamfen hero gateway - deterministic Blender build script.
# Run: blender -b -t 2 --factory-startup --python-exit-code 1 -P src/build_gloamfen.py
# All geometry authored in GODOT coordinates (X right, Y up, +Z to viewer), converted to Blender (x,-z,y).
import bpy, math, json, os, random, time
import numpy as np
from mathutils import Vector, Matrix, noise
from mathutils.bvhtree import BVHTree

T0 = time.time()
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, 'output')
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
R = random.Random(1213)

def V(x, y, z): return Vector((x, y, z))
def nz(p, s=1.0, o=0.0): return noise.noise(Vector(p) * s + V(o, o * 0.7, o * 1.3), noise_basis='PERLIN_ORIGINAL')
def lerp(a, b, t): return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))
def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def to_b(p): return (p[0], -p[2], p[1])

# ------------------------------------------------------------------ mesh builder
class MB:
    def __init__(s, name, pivot, parent):
        s.name = name; s.pivot = Vector(pivot); s.parent = parent
        s.v = []; s.uv = []; s.c = []; s.f = []
    def add(s, pts, uvs, cols, faces, mat):
        b = len(s.v); s.v += pts; s.uv += uvs; s.c += cols
        for fc in faces: s.f.append((tuple(b + i for i in fc), mat))
        return b

GR = {}; ORDER = []
def group(name, pivot=(0, 0, 0), parent=None):
    g = MB(name, pivot, parent); GR[name] = g; ORDER.append(name); return g

def colv(col, p, t):
    c = col(p, t) if callable(col) else col
    return (float(c[0]), float(c[1]), float(c[2]))

def skin(g, mat, rings, col=(1, 1, 1), caps=(True, True), urep=1.0, uper=None, vscale=1.0, vnorm=False):
    n = len(rings); m = len(rings[0])
    cen = [sum(r, Vector()) / m for r in rings]
    L = [0.0]
    for i in range(1, n): L.append(L[-1] + (cen[i] - cen[i - 1]).length)
    tot = max(L[-1], 1e-6)
    pts = []; uvs = []; cols = []
    for i, r in enumerate(rings):
        t = L[i] / tot; v = t * vscale if vnorm else L[i] * vscale
        if uper is not None:
            us = [0.0]
            for j in range(1, m + 1): us.append(us[-1] + (r[j % m] - r[j - 1]).length * uper)
        else:
            us = [j / m * urep for j in range(m + 1)]
        for j in range(m + 1):
            p = r[j % m]; pts.append(p.copy()); uvs.append((us[j], v)); cols.append(colv(col, p, t))
    W = m + 1; faces = []
    for i in range(n - 1):
        for j in range(m):
            a = i * W + j; faces.append((a, a + 1, a + W + 1, a + W))
    b = g.add(pts, uvs, cols, faces, mat)
    if caps[0]:
        ci = g.add([cen[0].copy()], [(0.5, 0.0)], [colv(col, cen[0], 0.0)], [], mat)
        for j in range(m): g.f.append(((ci, b + j + 1, b + j), mat))
    if caps[1]:
        ci = g.add([cen[-1].copy()], [(0.5, 1.0)], [colv(col, cen[-1], 1.0)], [], mat)
        o = b + (n - 1) * W
        for j in range(m): g.f.append(((ci, o + j, o + j + 1), mat))

def frames(pts, up=None, closed=False):
    n = len(pts); T = []
    for i in range(n):
        if closed: t = pts[(i + 1) % n] - pts[i - 1]
        elif i == 0: t = pts[1] - pts[0]
        elif i == n - 1: t = pts[-1] - pts[-2]
        else: t = pts[i + 1] - pts[i - 1]
        if t.length < 1e-9: t = V(0, 1, 0)
        T.append(t.normalized())
    out = []
    if up is None:
        N = T[0].orthogonal().normalized()
        for i in range(n):
            if i > 0:
                N = N - T[i] * N.dot(T[i])
                if N.length < 1e-8: N = T[i].orthogonal()
                N.normalize()
            out.append((T[i], N, T[i].cross(N)))
    else:
        for i in range(n):
            u = up(i) if callable(up) else up
            N = u - T[i] * u.dot(T[i])
            if N.length < 1e-6: N = T[i].orthogonal()
            N.normalize(); out.append((T[i], N, T[i].cross(N)))
    return out

def loft(g, mat, pts, rad, ry=None, sides=8, up=None, col=(1, 1, 1), caps=(True, True), urep=1.0,
         vscale=1.0, vnorm=False, camber=0.0, closed=False):
    n = len(pts); fr = frames(pts, up, closed); rings = []
    for i, (T, N, B) in enumerate(fr):
        t = i / (n - 1) if n > 1 else 0.0
        rx = rad(t) if callable(rad) else rad
        r2 = (ry(t) if callable(ry) else ry) if ry is not None else rx
        ring = []
        for j in range(sides):
            a = 2 * math.pi * j / sides; ca, sa = math.cos(a), math.sin(a)
            ring.append(pts[i] + N * (rx * ca + camber * r2 * ca * ca) + B * (r2 * sa))
        rings.append(ring)
    if closed: rings.append(rings[0]); caps = (False, False)
    skin(g, mat, rings, col, caps, urep=urep, vscale=vscale, vnorm=vnorm)

def bez1(p0, p1, p2, p3, t):
    u = 1 - t
    return p0 * (u * u * u) + p1 * (3 * u * u * t) + p2 * (3 * u * t * t) + p3 * (t * t * t)
def bez(p0, p1, p2, p3, n): return [bez1(p0, p1, p2, p3, i / (n - 1)) for i in range(n)]
def qbez(p0, p1, p2, n):
    out = []
    for i in range(n):
        t = i / (n - 1); u = 1 - t
        out.append(p0 * (u * u) + p1 * (2 * u * t) + p2 * (t * t))
    return out

def ellipsoid(g, mat, c, r, nu=24, nv=14, col=(1, 1, 1), disp=None, urep=2, vrep=1, lat0=-90, lat1=90,
              cap_bottom=False, floor=None, xmin=None, rot=None):
    c = Vector(c); la0 = math.radians(lat0); la1 = math.radians(lat1)
    fb = lat0 <= -89.9; ft = lat1 >= 89.9
    def P(la, lo):
        d = V(math.cos(la) * math.sin(lo), math.sin(la), math.cos(la) * math.cos(lo))
        p = V(d.x * r[0], d.y * r[1], d.z * r[2])
        if disp:
            nrm = V(d.x / r[0], d.y / r[1], d.z / r[2]).normalized(); p = p + nrm * disp(c + p)
        if rot: p = rot @ p
        p = c + p
        if floor is not None and p.y < floor: p.y = floor
        if xmin is not None and abs(p.x) < xmin: p.x = math.copysign(xmin, p.x if p.x != 0 else 1)
        return p
    i0 = 1 if fb else 0; i1 = nv - 1 if ft else nv
    pts = []; uvs = []; cols = []; rows = []
    for i in range(i0, i1 + 1):
        la = la0 + (la1 - la0) * i / nv; row = []
        for j in range(nu + 1):
            p = P(la, 2 * math.pi * j / nu)
            row.append(len(pts)); pts.append(p); uvs.append((j / nu * urep, i / nv * vrep)); cols.append(colv(col, p, i / nv))
        rows.append(row)
    faces = []
    for a in range(len(rows) - 1):
        for j in range(nu):
            faces.append((rows[a][j], rows[a][j + 1], rows[a + 1][j + 1], rows[a + 1][j]))
    if fb:
        for j in range(nu):
            p = P(-math.pi / 2, 0); k = len(pts); pts.append(p); uvs.append(((j + 0.5) / nu * urep, 0)); cols.append(colv(col, p, 0))
            faces.append((k, rows[0][j + 1], rows[0][j]))
    elif cap_bottom:
        cc = sum((pts[q] for q in rows[0][:-1]), Vector()) / nu; k = len(pts)
        pts.append(cc); uvs.append((0.5, 0)); cols.append(colv(col, cc, 0))
        for j in range(nu): faces.append((k, rows[0][j + 1], rows[0][j]))
    if ft:
        for j in range(nu):
            p = P(math.pi / 2, 0); k = len(pts); pts.append(p); uvs.append(((j + 0.5) / nu * urep, vrep)); cols.append(colv(col, p, 1))
            faces.append((rows[-1][j], rows[-1][j + 1], k))
    g.add(pts, uvs, cols, faces, mat)

def lathe(g, mat, c, prof, nu=24, col=(1, 1, 1), caps=(True, True), urep=2):
    c = Vector(c)
    rings = [[c + V(r * math.sin(2 * math.pi * j / nu), y, r * math.cos(2 * math.pi * j / nu)) for j in range(nu)] for r, y in prof]
    skin(g, mat, rings, col, caps, urep=urep, vscale=2.0)

def disc(g, mat, c, r, nu, col, notch=0.0, a0=0.0, cup=0.0):
    c = Vector(c); pts = [c.copy()]; uvs = [(0.5, 0.5)]; cols = [colv(col, c, 0)]
    span = 2 * math.pi - notch; k = nu + 1 if notch > 0 else nu
    for j in range(k):
        a = a0 + notch / 2 + span * j / nu
        pts.append(c + V(r * math.sin(a), cup, r * math.cos(a))); uvs.append((0.5 + 0.5 * math.sin(a), 0.5 + 0.5 * math.cos(a))); cols.append(colv(col, c, 1))
    faces = []
    for j in range(nu):
        nxt = j + 2 if (notch > 0 or j + 2 <= nu) else 1
        faces.append((0, j + 1, nxt))
    g.add(pts, uvs, cols, faces, mat)

def rrect(cx, cy, w, h, r, nc=6):
    pts = []
    for (x, y, a0) in [(cx + w / 2 - r, cy - h / 2 + r, -90), (cx + w / 2 - r, cy + h / 2 - r, 0),
                       (cx - w / 2 + r, cy + h / 2 - r, 90), (cx - w / 2 + r, cy - h / 2 + r, 180)]:
        for k in range(nc + 1):
            a = math.radians(a0 + 90 * k / nc); pts.append((x + r * math.cos(a), y + r * math.sin(a)))
    return pts

def slab(g, mat, cx, cy, w, h, r, z0, z1, bev, col, nc=5):
    o = rrect(cx, cy, w, h, r, nc); i = rrect(cx, cy, w - 2 * bev, h - 2 * bev, max(r - bev, 0.004), nc)
    rings = [[V(x, y, z0) for x, y in i], [V(x, y, z0 + bev) for x, y in o],
             [V(x, y, z1 - bev) for x, y in o], [V(x, y, z1) for x, y in i]]
    skin(g, mat, rings, col, (True, True), uper=1.5, vscale=1.5)

def feather(g, mat, p0, ctrl, p1, width, thick, col, n=8, sides=6, up=V(0, 0, 1), camber=0.22):
    pts = qbez(p0, ctrl, p1, n)
    wf = lambda t: width * (0.3 + 0.7 * math.sin(math.pi * (0.15 + 0.75 * t))) * (1 - 0.85 * t ** 6)
    tf = lambda t: thick * (1 - 0.6 * t)
    loft(g, mat, pts, tf, wf, sides=sides, up=up, col=col, vnorm=True, vscale=1.0, camber=camber)

# ------------------------------------------------------------------ textures
S = 512
nrng = np.random.default_rng(1213)
UU, VV = np.meshgrid(np.arange(S) / S, np.arange(S) / S)
def vnoise(cells):
    gg = nrng.random((cells, cells))
    x = np.arange(S) * cells / S; i0 = np.floor(x).astype(int); f = x - i0; i1 = (i0 + 1) % cells; f = f * f * (3 - 2 * f)
    a = gg[np.ix_(i0, i0)]; b = gg[np.ix_(i0, i1)]; c = gg[np.ix_(i1, i0)]; d = gg[np.ix_(i1, i1)]
    fy = f[:, None]; fx = f[None, :]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy
def fbm(base, octv=5, gain=0.5):
    s = np.zeros((S, S)); amp = 1.0; tot = 0.0
    for o in range(octv):
        s += amp * vnoise(min(base * 2 ** o, S)); tot += amp; amp *= gain
    return s / tot
def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def mix(c0, c1, t):
    t = t[..., None]; return np.array(c0)[None, None, :] * (1 - t) + np.array(c1)[None, None, :] * t
def nmap(h, strength):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 * strength * S / 64
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5 * strength * S / 64
    n = np.dstack([-dx, -dy, np.ones_like(h)]); n /= np.linalg.norm(n, axis=2, keepdims=True)
    return n * 0.5 + 0.5
IM = {}
def mkimg(name, rgb, nonc=False):
    img = bpy.data.images.new(name, S, S, alpha=False)
    a = np.ones((S, S, 4), dtype=np.float32); a[..., :3] = np.clip(rgb, 0, 1)
    img.pixels.foreach_set(a.ravel())
    if nonc: img.colorspace_settings.name = 'Non-Color'
    img.pack()
    IM[name] = img; return img

def make_textures():
    # swamp stone: dark jade with cracks and lichen
    h1 = fbm(4); h2 = fbm(8, 4); cr = 1 - np.abs(fbm(6, 4) * 2 - 1); cracks = ss(0.86, 0.97, cr)
    lich = ss(0.55, 0.64, fbm(5, 5))
    col = mix((0.12, 0.18, 0.17), (0.30, 0.37, 0.33), h1)
    col = col * (1 - 0.7 * cracks[..., None])
    col = col * (1 - lich[..., None] * 0.7) + np.array((0.50, 0.55, 0.28)) * lich[..., None] * 0.7
    mkimg('T_GF_Stone_Albedo', col); mkimg('T_GF_Stone_Normal', nmap(h1 * 0.6 + h2 * 0.4 - cracks * 0.5 + lich * 0.12, 3.0), True)
    # root bark: twisting furrows
    w = fbm(4)
    fur = (0.5 + 0.5 * np.sin(2 * np.pi * (UU * 14 + w * 2.5))) ** 2
    moss = ss(0.58, 0.68, fbm(4, 4))
    col = mix((0.06, 0.065, 0.055), (0.25, 0.22, 0.17), fur * (0.6 + 0.4 * h2))
    col = col * (1 - moss[..., None] * 0.6) + np.array((0.20, 0.30, 0.12)) * moss[..., None] * 0.6
    mkimg('T_GF_Bark_Albedo', col); mkimg('T_GF_Bark_Normal', nmap(fur * 0.8 + h2 * 0.3, 2.5), True)
    # cypress feather: weathered grain + barbs chevrons + quill
    d = np.abs(((UU + 0.25) % 0.5) - 0.25) * 4
    barbs = 0.5 + 0.5 * np.sin(2 * np.pi * (VV * 18 - d * 3.0 + fbm(6, 3) * 0.6))
    grain = 0.5 + 0.5 * np.sin(2 * np.pi * (UU * 8 + fbm(4) * 2.0))
    quill = ss(0.08, 0.0, d)
    col = mix((0.19, 0.17, 0.15), (0.45, 0.41, 0.34), 0.55 * barbs + 0.45 * grain * h1)
    col = col * (1 - quill[..., None]) + np.array((0.56, 0.52, 0.40)) * quill[..., None]
    col = col * (0.75 + 0.25 * (1 - d))[..., None]
    mkimg('T_GF_Feather_Albedo', col); mkimg('T_GF_Feather_Normal', nmap(barbs * 0.35 + quill * 0.5 + grain * 0.15, 2.5), True)
    # verdigris bronze feathers
    p = fbm(6)
    col = mix((0.45, 0.30, 0.14), (0.27, 0.60, 0.52), ss(0.36, 0.52, p))
    col = col * (1 - ss(0.62, 0.75, p)[..., None] * 0.4) + np.array((0.10, 0.32, 0.33)) * ss(0.62, 0.75, p)[..., None] * 0.4
    col = col * (0.72 + 0.28 * barbs)[..., None]
    mkimg('T_GF_Verdigris_Albedo', col); mkimg('T_GF_Verdigris_Normal', nmap(barbs * 0.5 + p * 0.3 + quill * 0.4, 2.0), True)
    # owl plumage: scalloped feather rows with pale lichen edges and spots
    Rr, Cc = 8, 8
    vv = VV * Rr; row = np.floor(vv); fv = vv - row
    uu = UU * Cc + 0.5 * (row % 2); fu = (uu % 1) - 0.5
    edge = 0.12 + 1.6 * fu ** 2; ins = fv - edge
    h = np.where(ins >= 0, np.clip(ins * 3, 0, 1), np.clip(1.0 + ins * 2.5, 0, 1))
    band = np.where(ins >= 0, ss(0.10, 0.0, ins), 0.0)
    shaft = np.where(ins > 0, ss(0.03, 0.0, np.abs(fu)), 0.0)
    spot = ss(0.075, 0.04, np.sqrt(fu ** 2 + (fv - 0.55) ** 2)) * ((np.floor(uu) + row) % 3 == 0)
    var = fbm(3, 3)
    col = mix((0.09, 0.19, 0.22), (0.10, 0.26, 0.21), var)
    col = col * (1 - band[..., None]) + np.array((0.46, 0.52, 0.38)) * band[..., None]
    col = col * (1 - 0.35 * shaft[..., None])
    col = col * (1 - spot[..., None]) + np.array((0.55, 0.56, 0.42)) * spot[..., None]
    col = col * (0.65 + 0.35 * h)[..., None]
    mkimg('T_GF_Plumage_Albedo', col); mkimg('T_GF_Plumage_Normal', nmap(h * 0.7 + shaft * 0.15 + var * 0.1, 2.2), True)

# ------------------------------------------------------------------ materials
MAT = {}
MSPEC = {
    'GF_SwampStone': dict(tex='Stone', rough=0.9),
    'GF_RootBark': dict(tex='Bark', rough=0.82),
    'GF_CypressFeather': dict(tex='Feather', rough=0.7),
    'GF_VerdigrisFeather': dict(tex='Verdigris', rough=0.48, metal=0.35),
    'GF_OwlPlumage': dict(tex='Plumage', rough=0.85),
    'GF_Nameplate': dict(color=(0.016, 0.03, 0.036), rough=0.36),
    'GF_WroughtIron': dict(color=(0.045, 0.055, 0.052), rough=0.55, metal=0.85),
    'GF_MarshFoliage': dict(color=(0.14, 0.27, 0.15), rough=0.7, cull=False),
    'GF_RimGlow': dict(color=(0.04, 0.16, 0.08), emit=(0.30, 1.0, 0.50), es=3.0),
    'GF_EyeGlow': dict(color=(0.30, 0.20, 0.02), emit=(1.0, 0.72, 0.08), es=6.0),
    'GF_PoolGlow': dict(color=(0.02, 0.10, 0.09), emit=(0.10, 0.65, 0.55), es=2.2, rough=0.08),
    'GF_WispGlow': dict(color=(0.20, 0.35, 0.25), emit=(0.55, 1.0, 0.70), es=5.0),
    'GF_DragonflyGlow': dict(color=(0.05, 0.20, 0.25), emit=(0.35, 0.90, 1.0), es=4.0, cull=False),
}
EMISSIVE = {k for k, v in MSPEC.items() if 'emit' in v}
def make_materials():
    for name, sp in MSPEC.items():
        m = bpy.data.materials.new(name); m.use_nodes = True
        nt = m.node_tree; b = nt.nodes.get('Principled BSDF')
        b.inputs['Roughness'].default_value = sp.get('rough', 0.6)
        b.inputs['Metallic'].default_value = sp.get('metal', 0.0)
        if 'tex' in sp:
            t = nt.nodes.new('ShaderNodeTexImage'); t.image = IM['T_GF_%s_Albedo' % sp['tex']]
            nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
            tn = nt.nodes.new('ShaderNodeTexImage'); tn.image = IM['T_GF_%s_Normal' % sp['tex']]
            nm = nt.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = 1.0
            nt.links.new(tn.outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
        else:
            b.inputs['Base Color'].default_value = (*sp['color'], 1)
        if 'emit' in sp:
            b.inputs['Emission Color'].default_value = (*sp['emit'], 1)
            b.inputs['Emission Strength'].default_value = sp['es']
        m.use_backface_culling = sp.get('cull', True)
        MAT[name] = m

# ------------------------------------------------------------------ tints
def stone_col(p, t=0):
    base = (0.82, 0.90, 0.86)
    m = clamp(1 - p.y / 0.9) * 0.55
    c = lerp(base, (0.60, 0.82, 0.50), m)
    l = clamp((nz(p, 3.1) - 0.2) * 3) * 0.45
    c = lerp(c, (0.96, 0.95, 0.62), l)
    v = 0.9 + 0.1 * nz(p, 7.0, 3.3)
    return (c[0] * v, c[1] * v, c[2] * v)
def wood_tip(p, t): return lerp((0.92, 0.86, 0.80), (0.55, 0.95, 0.85), clamp(t) ** 2.5)
VERD = (0.90, 0.97, 0.95)
def root_col(p, t): return lerp((0.55, 0.58, 0.50), (0.45, 0.62, 0.38), clamp(1 - p.y / 0.35) * 0.7)
IRON = (0.80, 0.86, 0.85)
GLOWC = (0.92, 1.0, 0.92)

# ------------------------------------------------------------------ build: frame
ST = group('Gloamfen_Static')
def frame_W(P):
    h = P.y
    W = 0.35 + 0.17 * max(0.0, 1 - h / 1.7) ** 1.6 + 0.035 * nz(P, 1.7)
    if h > 2.4: W += 0.07 * math.exp(-(P.x / 0.45) ** 2)
    if P.x < 0: W += 0.02
    return W
def frame_z(P): return 0.345 - 0.045 * min(max(P.y, 0) / 2.78, 1)
def rim_path(nj=16, na=48, y0=-0.02):
    path = []
    for i in range(nj): path.append((V(-0.84, y0 + (1.94 - y0) * i / nj, 0), V(-1, 0, 0)))
    for i in range(na + 1):
        a = math.pi * (1 - i / na); path.append((V(0.84 * math.cos(a), 1.94 + 0.84 * math.sin(a), 0), V(math.cos(a), math.sin(a), 0)))
    for i in range(1, nj + 1): path.append((V(0.84, 1.94 - (1.94 - y0) * i / nj, 0), V(1, 0, 0)))
    return path
def build_frame():
    rings = []; s = 0.0; prev = None
    for (P, N) in rim_path():
        if prev is not None: s += (P - prev).length
        prev = P
        W = frame_W(P); zf = frame_z(P); zb = zf
        joint = 1.0 - 0.06 * max(0.0, math.cos(s * 2 * math.pi / 0.52)) ** 10
        prof = [(W, -0.3 * zb), (W, 0.0), (W * 0.985, 0.55 * zf), (W * 0.93, 0.86 * zf), (W * 0.82, 0.97 * zf),
                (0.25, zf - 0.025), (0.222, zf - 0.058), (0.194, zf - 0.025),
                (0.165, zf), (0.06, zf), (0.02, zf - 0.016), (0.0, zf - 0.05),
                (0.0, -(zb - 0.05)), (0.02, -(zb - 0.016)), (0.06, -zb), (0.2, -zb),
                (W * 0.82, -0.97 * zb), (W * 0.93, -0.86 * zb), (W * 0.985, -0.6 * zb)]
        ring = []
        for j, (d, z) in enumerate(prof):
            if d > 0.255:
                d = d * joint + 0.028 * nz(P, 3.0, j * 0.31)
                z = z * (1 - 0.5 * (1 - joint))
            ring.append(P + N * d + V(0, 0, z))
        rings.append(ring)
    skin(ST, 'GF_SwampStone', rings, stone_col, (True, True), uper=0.9, vscale=0.9)
    # luminous contoured rim trims (front beaded, back plain) + rune channel glow
    pts_f = []; pts_b = []; pts_g = []
    path = rim_path(40, 90, 0.02)
    for (P, N) in path:
        zf = frame_z(P)
        pts_f.append(P + N * 0.034 + V(0, 0, zf - 0.034))
        pts_b.append(P + N * 0.034 + V(0, 0, -(zf - 0.034)))
        pts_g.append(P + N * 0.222 + V(0, 0, zf - 0.05))
    loft(ST, 'GF_RimGlow', pts_f, lambda t: 0.016 + 0.007 * abs(math.sin(math.pi * t * 54)), sides=6, up=V(0, 0, 1), col=GLOWC)
    loft(ST, 'GF_RimGlow', pts_b[::2], 0.013, sides=5, up=V(0, 0, 1), col=GLOWC)
    loft(ST, 'GF_RimGlow', pts_g[::2], 0.011, sides=5, up=V(0, 0, 1), col=GLOWC)

# ------------------------------------------------------------------ nameplate, talons
def build_nameplate():
    cy = 2.995
    slab(ST, 'GF_SwampStone', 0, cy, 1.62, 0.22, 0.08, 0.16, 0.47, 0.02, stone_col)          # backing block on crown
    slab(ST, 'GF_VerdigrisFeather', 0, cy, 1.98, 0.40, 0.12, 0.40, 0.50, 0.025, VERD)         # reveal frame
    slab(ST, 'GF_Nameplate', 0, cy, 1.70, 0.27, 0.06, 0.46, 0.54, 0.014, (0.85, 0.92, 0.95))  # dark writing plate
    mould = [V(x, y, 0.505) for x, y in rrect(0, cy, 1.80, 0.34, 0.10, 8)]
    loft(ST, 'GF_VerdigrisFeather', mould, 0.021, sides=7, up=V(0, 0, 1), col=VERD, closed=True)
    for s in (-1, 1):
        base = V(s * 0.955, cy, 0.47)
        for k, a in enumerate((-28, 0, 28)):
            ar = math.radians(a); L = 0.24 if a == 0 else 0.2
            tip = base + V(s * L * math.cos(ar), L * math.sin(ar), 0.02)
            feather(ST, 'GF_VerdigrisFeather', base, (base + tip) * 0.5 + V(0, 0, 0.04), tip, 0.075, 0.018, VERD, n=7, sides=6)
        ellipsoid(ST, 'GF_EyeGlow', (s * 0.955, cy, 0.505), (0.034, 0.034, 0.03), 12, 8, GLOWC)
        # bronze brackets under the plate down into the crown stone
        loft(ST, 'GF_VerdigrisFeather', bez(V(s * 0.80, 2.86, 0.45), V(s * 0.86, 2.80, 0.44), V(s * 0.90, 2.70, 0.38), V(s * 0.93, 2.62, 0.30), 10),
             lambda t: 0.028 - 0.01 * t, sides=6, col=VERD)
        # legs + talons gripping the reveal top
        loft(ST, 'GF_OwlPlumage', bez(V(s * 0.20, 3.52, 0.10), V(s * 0.21, 3.45, 0.22), V(s * 0.22, 3.38, 0.28), V(s * 0.22, 3.33, 0.31), 7),
             lambda t: 0.065 - 0.02 * t, sides=8, col=(0.75, 0.85, 0.85), urep=2)
        for k, dx in enumerate((-0.065, 0.0, 0.065)):
            x = s * 0.22 + dx
            pts = bez(V(x, 3.33, 0.30), V(x + dx * 0.4, 3.30, 0.47), V(x + dx * 0.6, 3.23, 0.585), V(x + dx * 0.6, 3.155, 0.583), 9)
            loft(ST, 'GF_VerdigrisFeather', pts, lambda t: 0.024 * (1 - t) + 0.004, sides=6, col=VERD)

# ------------------------------------------------------------------ owl
def build_owl():
    body = group('Owl_Body', (0, 3.15, -0.05), 'Gloamfen')
    bump = lambda p: 0.018 * nz(p, 4.0, 1.1)
    ellipsoid(body, 'GF_OwlPlumage', (0, 3.53, -0.12), (0.60, 0.62, 0.42), 36, 22, (0.70, 0.84, 0.88), bump, urep=7, vrep=4)
    ellipsoid(body, 'GF_OwlPlumage', (0, 3.45, 0.10), (0.40, 0.42, 0.25), 24, 14, (0.92, 0.96, 0.86), bump, urep=5, vrep=3)
    # radiant crest halo behind the head (the crown)
    base = V(0, 3.86, -0.30)
    for k in range(9):
        a = math.radians(18 + 18 * k); L = 0.50 + 0.12 * math.sin(a)
        tip = base + V(L * math.cos(a), L * math.sin(a), -0.07)
        mat = 'GF_VerdigrisFeather' if k % 2 == 0 else 'GF_CypressFeather'
        feather(body, mat, base + V(0.05 * math.cos(a), 0.05 * math.sin(a), 0), base + V(L * 0.55 * math.cos(a), L * 0.55 * math.sin(a), 0.02),
                tip, 0.12, 0.02, VERD if k % 2 == 0 else wood_tip)
        ellipsoid(body, 'GF_RimGlow', tip + V(-0.012 * math.cos(a), -0.012 * math.sin(a), 0.02), (0.018, 0.018, 0.018), 8, 6, GLOWC)
    head = group('Owl_Head', (0, 3.72, 0.0), 'Owl_Body')
    ellipsoid(head, 'GF_OwlPlumage', (0, 4.02, 0.04), (0.47, 0.40, 0.37), 32, 18, (0.78, 0.90, 0.90), bump, urep=6, vrep=3)
    for s in (-1, 1):
        ellipsoid(head, 'GF_OwlPlumage', (s * 0.18, 3.97, 0.24), (0.21, 0.23, 0.13), 24, 14, (1.0, 1.0, 0.86), urep=3, vrep=2)
        ellipsoid(head, 'GF_EyeGlow', (s * 0.185, 3.99, 0.35), (0.105, 0.105, 0.105), 20, 12, GLOWC)
        ellipsoid(head, 'GF_Nameplate', (s * 0.185, 3.99, 0.447), (0.05, 0.056, 0.022), 14, 8, (0.8, 0.85, 0.85))
        feather(head, 'GF_VerdigrisFeather', V(s * 0.03, 3.95, 0.44), V(s * 0.18, 4.17, 0.46), V(s * 0.40, 4.17, 0.30), 0.06, 0.022, VERD, n=8, sides=6)
        feather(head, 'GF_CypressFeather', V(s * 0.25, 4.27, 0.02), V(s * 0.33, 4.42, 0.0), V(s * 0.43, 4.49, -0.07), 0.10, 0.022, wood_tip)
        feather(head, 'GF_VerdigrisFeather', V(s * 0.30, 4.22, -0.05), V(s * 0.38, 4.32, -0.07), V(s * 0.47, 4.38, -0.12), 0.08, 0.02, VERD)
        lid = group('Eyelid_' + ('L' if s < 0 else 'R'), (s * 0.185, 3.99, 0.35), 'Owl_Head')
        ellipsoid(lid, 'GF_OwlPlumage', (s * 0.185, 3.99, 0.35), (0.118, 0.118, 0.118), 18, 8, (0.55, 0.66, 0.68),
                  lat0=-8, lat1=90, cap_bottom=True, rot=Matrix.Rotation(0.2, 3, 'X'), urep=2, vrep=1)
    # heart-shaped bronze ruff ring around facial disc
    ruff = []
    for i in range(48):
        t = 2 * math.pi * i / 48
        y = 3.95 + 0.27 * math.cos(t) + 0.04 * math.cos(2 * t) - 0.09 * math.exp(-((((t + math.pi) % (2 * math.pi)) - math.pi) / 0.45) ** 2)
        ruff.append(V(0.41 * math.sin(t), y, 0.27 + 0.05 * math.cos(t) * 0.0 - 0.04 * abs(math.sin(t))))
    loft(head, 'GF_VerdigrisFeather', ruff, 0.028, sides=7, up=V(0, 0, 1), col=VERD, closed=True)
    loft(head, 'GF_VerdigrisFeather', qbez(V(0, 3.95, 0.38), V(0, 3.92, 0.50), V(0, 3.77, 0.49), 9),
         lambda t: 0.05 * (1 - t) + 0.004, lambda t: 0.042 * (1 - t) + 0.004, sides=8, col=VERD)

def build_wing(s):
    g = group('Wing_R' if s > 0 else 'Wing_L', (0.45 * s, 3.5, -0.02), 'Gloamfen')
    M = lambda x, y, z: V(x * s, y, z)
    b0, b1, b2, b3 = M(0.42, 3.55, -0.04), M(0.78, 3.56, 0.06), M(1.12, 3.30, 0.16), M(1.25, 2.86, 0.22)
    B = lambda t: bez1(b0, b1, b2, b3, t)
    loft(g, 'GF_VerdigrisFeather', bez(b0, b1, b2, b3, 14), lambda t: 0.075 * (1 - 0.5 * t), sides=8, col=VERD)
    for k in range(6):  # primaries
        t = 0.55 + 0.09 * k; P = B(t) + V(0, 0, 0.02)
        tip = M(1.00 + 0.066 * k, 2.36 - 0.09 * k, 0.40 + 0.012 * k)
        feather(g, 'GF_CypressFeather', P, (P + tip) * 0.5 + M(0.07, 0, 0.10), tip, 0.115, 0.022, wood_tip, n=9, sides=8)
    sec = []
    for k in range(6):  # secondaries draping the crown shoulder
        t = 0.10 + 0.10 * k; P = B(t) + V(0, 0, 0.06)
        a = math.radians(64 - 7.5 * k); tip = V(s * 1.40 * math.cos(a), 1.94 + 1.40 * math.sin(a), 0.36)
        feather(g, 'GF_CypressFeather', P, (P + tip) * 0.5 + V(0, 0, 0.05) + M(0.05, 0, 0), tip, 0.12, 0.022, wood_tip, n=9, sides=8)
    for k in range(8):  # verdigris coverts on top
        t = 0.02 + 0.115 * k; P = B(t) + V(0, 0, 0.10)
        a = math.radians(64 - 75 * (t - 0.1)); tgt = V(s * 1.40 * math.cos(a), 1.94 + 1.40 * math.sin(a), 0.38)
        tip = P.lerp(tgt, 0.5); tip.z = 0.40
        feather(g, 'GF_VerdigrisFeather', P, (P + tip) * 0.5 + V(0, 0, 0.04), tip, 0.10, 0.02, VERD, n=8)

# ------------------------------------------------------------------ marsh: boulders, roots, pools, reeds, willow
def build_marsh():
    for s in (-1, 1):
        dsp = lambda p: 0.05 * nz(p, 2.5, 5.0) + 0.02 * nz(p, 7.0, 2.0)
        ellipsoid(ST, 'GF_SwampStone', (s * 1.19, 0.28, -0.04), (0.35, 0.40, 0.46), 24, 14, stone_col, dsp, urep=3, vrep=2, floor=-0.02, xmin=0.845)
        ellipsoid(ST, 'GF_SwampStone', (s * 1.40, 0.13, -0.36), (0.15, 0.17, 0.17), 16, 10, stone_col, dsp, urep=2, vrep=1, floor=-0.02)
        # lily pool basin
        c = V(s * 1.17, 0, 0.42)
        lathe(ST, 'GF_SwampStone', c, [(0.20, -0.01), (0.26, 0.03), (0.285, 0.12), (0.275, 0.20), (0.255, 0.225), (0.232, 0.205), (0.225, 0.16), (0.18, 0.13)], 28, stone_col)
        disc(ST, 'GF_PoolGlow', c + V(0, 0.165, 0), 0.229, 28, GLOWC)
        for k, (ox, oz, rr) in enumerate([(-0.09, 0.07, 0.068), (0.07, -0.08, 0.055), (0.10, 0.09, 0.045)]):
            disc(ST, 'GF_MarshFoliage', c + V(s * ox, 0.171, oz), rr, 12, (0.70, 0.95, 0.65), notch=0.55, a0=k * 2.1 + s, cup=0.004)
        lc = c + V(s * 0.02, 0.172, -0.01)
        for k in range(7):
            a = 2 * math.pi * k / 7
            feather(ST, 'GF_WispGlow', lc, lc + V(0.03 * math.cos(a), 0.035, 0.03 * math.sin(a)), lc + V(0.06 * math.cos(a), 0.06, 0.06 * math.sin(a)), 0.03, 0.005, GLOWC, n=5, sides=6, up=V(0, 1, 0))
        for k in range(4):
            a = 2 * math.pi * k / 4 + 0.4
            feather(ST, 'GF_WispGlow', lc, lc + V(0.012 * math.cos(a), 0.05, 0.012 * math.sin(a)), lc + V(0.03 * math.cos(a), 0.085, 0.03 * math.sin(a)), 0.026, 0.005, GLOWC, n=5, sides=6, up=V(0, 1, 0))
        # reeds and cattails
        for k in range(11):
            bx = s * (1.47 + 0.09 * R.random()); bz = 0.18 + 0.42 * R.random(); hh = 0.6 + 0.45 * R.random()
            b = V(bx, 0.0, bz)
            pts = qbez(b, b + V(0, hh * 0.5, 0.02), b + V(-s * 0.06 * R.random(), hh, 0.08 * (R.random() - 0.3)), 8)
            gcol = lerp((0.75, 0.85, 0.55), (0.95, 0.9, 0.5), R.random())
            loft(ST, 'GF_MarshFoliage', pts, lambda t: 0.003, lambda t: 0.014 * (1 - t) + 0.002, sides=4, up=V(0, 0, 1), col=gcol)
            if k % 4 == 0:
                ellipsoid(ST, 'GF_RootBark', pts[-1] - V(0, 0.06, 0), (0.016, 0.06, 0.016), 8, 6, (0.5, 0.42, 0.35))
        # roots twisting out of the stone
        for k in range(8):
            st = V(s * R.uniform(0.95, 1.25), R.uniform(0.35, 1.3), R.uniform(0.22, 0.36))
            if k < 2: en = V(s * R.uniform(1.50, 1.56), 0.012, R.uniform(0.48, 0.62))
            else: en = V(s * R.uniform(0.98, 1.55), 0.012, R.uniform(-0.48, 0.10))
            pts = bez(st, st + V(s * 0.12, -0.15, 0.15), en + V(0, 0.28, 0.05), en, 18)
            out = []
            for i, p in enumerate(pts):
                w = math.sin(math.pi * i / 17)
                q = p + V(nz(p, 4.0, k) * 0.05 * w, 0, nz(p, 4.0, k + 9) * 0.05 * w)
                q.x = s * min(max(abs(q.x), 0.92), 1.56); q.y = max(q.y, 0.01); q.z = min(max(q.z, -0.5), 0.66)
                out.append(q)
            loft(ST, 'GF_RootBark', out, lambda t: 0.064 * (1 - t) ** 0.8 + 0.011, sides=7, col=root_col, vscale=1.5, urep=1)
        for k in range(2):  # climbing roots over the jamb face
            pts = []
            for i in range(22):
                y = 0.45 + 1.4 * i / 21
                pts.append(V(s * (1.06 + 0.08 * math.sin(y * 5.2 + k * 2.1 + s)), y, frame_z(V(0, y, 0)) + 0.018))
            loft(ST, 'GF_RootBark', pts, lambda t: 0.034 * (1 - t) + 0.008, sides=6, col=root_col, vscale=1.5)
        # willow branch (static) and hanging tresses (swinging)
        br = bez(V(s * 0.35, 3.50, -0.33), V(s * 0.8, 3.84, -0.38), V(s * 1.15, 3.72, -0.34), V(s * 1.44, 3.48, -0.30), 14)
        loft(ST, 'GF_RootBark', br, lambda t: 0.055 * (1 - t) + 0.016, sides=7, col=root_col)
        wg = group('Willow_' + ('L' if s < 0 else 'R'), (s * 1.2, 3.62, -0.32), 'Gloamfen')
        for k in range(10):
            x = 1.27 + 0.022 * k; tb = (x - 0.35 * 0 - 1.15) / 0.29
            top = bez1(br[0], V(s * 0.8, 3.84, -0.38), V(s * 1.15, 3.72, -0.34), V(s * 1.44, 3.48, -0.30), clamp(0.72 + 0.28 * (x - 1.27) / 0.2))
            top = V(s * x, top.y - 0.01, -0.30 - 0.05 * ((k * 7) % 3) / 2)
            L = 1.45 + 0.6 * ((math.sin(k * 12.9898) * 43758.5453) % 1)
            pts = qbez(top, top + V(s * 0.05, -L * 0.5, -0.03), top + V(s * 0.02 * (k % 2), -L, 0.04), 12)
            loft(wg, 'GF_MarshFoliage', pts, 0.006, sides=4, col=(0.6, 0.7, 0.5), caps=(False, True))
            nl = int(L / 0.055)
            for i in range(2, nl):
                t = i / nl; p = qbez(top, top + V(s * 0.05, -L * 0.5, -0.03), top + V(s * 0.02 * (k % 2), -L, 0.04), 3)
                p = p[0] * ((1 - t) ** 2) + p[1] * (2 * t * (1 - t)) + p[2] * (t * t)
                side = 1 if i % 2 else -1
                d = V(side * 0.55, -1, 0.3 * side * s).normalized()
                w = d.cross(V(0, 0, 1)).normalized() * 0.013
                ln = 0.07 * (1 - 0.4 * t)
                lc = lerp((0.62, 0.95, 0.55), (0.95, 0.92, 0.45), ((i * 31 + k * 17) % 11) / 18.0)
                q = [p, p + d * (ln * 0.45) + w + V(0, 0, 0.004), p + d * ln, p + d * (ln * 0.45) - w + V(0, 0, 0.004)]
                wg.add(q, [(0, 0), (1, 0.5), (0, 1), (-1, 0.5)], [lc] * 4, [(0, 1, 2, 3)], 'GF_MarshFoliage')

# ------------------------------------------------------------------ wisp cages, dragonflies
def build_cages():
    for s in (-1, 1):
        sd = 'L' if s < 0 else 'R'
        H = V(s * 1.33, 1.66, 0.56)
        loft(ST, 'GF_WroughtIron', bez(V(s * 1.0, 1.60, 0.30), V(s * 1.12, 1.76, 0.36), V(s * 1.28, 1.78, 0.50), H + V(0, 0.02, 0), 14),
             lambda t: 0.022 - 0.01 * t, sides=6, col=IRON)
        sp = []
        for i in range(24):
            a = 2.6 * math.pi * i / 23; r = 0.075 * (1 - i / 26)
            sp.append(V(s * (1.10 + r * math.cos(a)), 1.56 + r * math.sin(a), 0.33))
        loft(ST, 'GF_WroughtIron', sp, lambda t: 0.013 - 0.007 * t, sides=5, col=IRON)
        ellipsoid(ST, 'GF_WroughtIron', (s * 1.0, 1.60, 0.30), (0.06, 0.09, 0.03), 12, 8, IRON)
        cg = group('Cage_' + sd, H, 'Gloamfen')
        C = H - V(0, 0.34, 0)
        loft(cg, 'GF_WroughtIron', [H + V(0, 0.02, 0), H - V(0, 0.10, 0)], 0.008, sides=5, col=IRON)
        loft(cg, 'GF_WroughtIron', [H + V(0.025 * math.cos(2 * math.pi * i / 12), 0.025 * math.sin(2 * math.pi * i / 12), 0) for i in range(12)], 0.006, sides=5, up=V(0, 0, 1), col=IRON, closed=True)
        ellipsoid(cg, 'GF_WroughtIron', C + V(0, 0.13, 0), (0.075, 0.05, 0.075), 16, 6, IRON, lat0=0, cap_bottom=True)
        loft(cg, 'GF_WroughtIron', [C + V(0, 0.17, 0), C + V(0, 0.24, 0)], lambda t: 0.012 * (1 - t) + 0.004, sides=6, col=IRON)
        for yy, rr in ((0.13, 0.065), (-0.12, 0.085)):
            loft(cg, 'GF_WroughtIron', [C + V(rr * math.sin(2 * math.pi * i / 20), yy, rr * math.cos(2 * math.pi * i / 20)) for i in range(20)], 0.008, sides=5, up=V(0, 1, 0), col=IRON, closed=True)
        for k in range(6):
            a = 2 * math.pi * k / 6 + 0.26
            dv = V(math.sin(a), 0, math.cos(a))
            pts = bez(C + dv * 0.065 + V(0, 0.13, 0), C + dv * 0.125 + V(0, 0.06, 0), C + dv * 0.125 - V(0, 0.06, 0), C + dv * 0.085 - V(0, 0.12, 0), 10)
            loft(cg, 'GF_WroughtIron', pts, 0.0065, sides=5, col=IRON)
            curl = [C + dv * (0.085 + 0.025 * math.sin(math.pi * i / 7)) - V(0, 0.12 + 0.03 * (1 - math.cos(math.pi * i / 7)), 0) for i in range(8)]
            loft(cg, 'GF_WroughtIron', curl, 0.005, sides=4, col=IRON)
        loft(cg, 'GF_WroughtIron', [C - V(0, 0.12, 0), C - V(0, 0.21, 0)], lambda t: 0.014 * (1 - t) + 0.002, sides=6, col=IRON)
        wi = group('Wisp_' + sd, C, 'Cage_' + sd)
        ellipsoid(wi, 'GF_WispGlow', C, (0.045, 0.05, 0.045), 16, 10, GLOWC)
        for k in range(3):
            a = 2 * math.pi * k / 3
            ellipsoid(wi, 'GF_WispGlow', C + V(0.05 * math.cos(a), 0.035 * math.sin(a * 2), 0.05 * math.sin(a)), (0.011, 0.011, 0.011), 6, 4, GLOWC)
    for s, oy in ((-1, 0.80), (1, 0.93)):
        sd = 'L' if s < 0 else 'R'
        O = V(s * 1.24, oy, 0.44)
        og = group('Dragonfly_Orbit_' + sd, O, 'Gloamfen')
        for k in range(2):
            a = math.pi * k + 0.5 * s
            p = O + V(0.17 * math.cos(a), 0.03 * k, 0.17 * math.sin(a))
            tg = V(-math.sin(a), 0, math.cos(a))
            loft(og, 'GF_DragonflyGlow', [p - tg * 0.04, p, p + tg * 0.035], lambda t: 0.004 + 0.003 * math.sin(math.pi * t), sides=5, col=GLOWC)
            sdv = tg.cross(V(0, 1, 0)).normalized()
            for sg in (-1, 1):
                for off in (0.012, -0.002):
                    w0 = p + tg * off
                    wd = (sdv * sg + tg * (0.25 if off > 0 else -0.15)).normalized()
                    loft(og, 'GF_DragonflyGlow', [w0, w0 + wd * 0.025 + V(0, 0.004, 0), w0 + wd * 0.048 + V(0, 0.006, 0)],
                         0.0012, lambda t: 0.003 + 0.007 * math.sin(math.pi * min(t, 0.95)), sides=4, up=V(0, 1, 0), col=GLOWC)

# ------------------------------------------------------------------ run build
make_textures(); make_materials()
build_frame(); build_nameplate(); build_owl(); build_wing(-1); build_wing(1); build_marsh(); build_cages()
print('geometry built %.1fs' % (time.time() - T0))

# ------------------------------------------------------------------ real ray-cast AO baked into vertex colour
def vertex_normals(g):
    nr = [Vector() for _ in g.v]
    for fc, _ in g.f:
        p0 = g.v[fc[0]]
        for k in range(1, len(fc) - 1):
            n = (g.v[fc[k]] - p0).cross(g.v[fc[k + 1]] - p0)
            for q in (fc[0], fc[k], fc[k + 1]): nr[q] += n
    return [n.normalized() if n.length > 1e-12 else V(0, 1, 0) for n in nr]
allv = []; allf = []
for name in ORDER:
    g = GR[name]; b = len(allv); allv += [tuple(p) for p in g.v]
    allf += [tuple(b + i for i in fc) for fc, _ in g.f]
allv.append((0, -0.02, 0)); allv.append((40, -0.02, 40)); allv.append((-40, -0.02, 40)); allv.append((0, -0.02, -40))
n0 = len(allv) - 4; allf += [(n0 + 1, n0 + 3, n0 + 2)]  # ground plane for contact shadowing
bvh = BVHTree.FromPolygons(allv, allf, all_triangles=False, epsilon=0.0)
DIRS = []
for i in range(14):
    z = (i + 0.5) / 14; r = math.sqrt(1 - z * z); a = i * 2.39996
    DIRS.append(V(r * math.cos(a), r * math.sin(a), z))
Z = V(0, 0, 1)
for name in ORDER:
    g = GR[name]; nrm = vertex_normals(g)
    emissive_v = set()
    for fc, m in g.f:
        if m in EMISSIVE: emissive_v.update(fc)
    newc = []
    for i, p in enumerate(g.v):
        c = g.c[i]
        if i in emissive_v: newc.append(c); continue
        n = nrm[i]; q = Z.rotation_difference(n); o = p + n * 0.004
        occ = 0.0; tot = 0.0
        for d in DIRS:
            dd = q @ d; wgt = d.z
            hit = bvh.ray_cast(o, dd, 0.55)
            if hit[0] is not None: occ += wgt * (1 - hit[3] / 0.55) ** 0.5
            tot += wgt
        ao = 1 - occ / tot
        k = 0.28 + 0.72 * ao ** 1.3
        newc.append((c[0] * k, c[1] * k, c[2] * k))
    g.c = newc
print('AO baked %.1fs' % (time.time() - T0))

# ------------------------------------------------------------------ objects
root = bpy.data.objects.new('Gloamfen', None); bpy.context.scene.collection.objects.link(root)
OBJ = {'Gloamfen': root}
tri_total = 0; draws = 0
for name in ORDER:
    g = GR[name]
    mats = []
    for _, m in g.f:
        if m not in mats: mats.append(m)
    me = bpy.data.meshes.new(name + '_Mesh')
    piv = g.pivot
    me.from_pydata([to_b(p - piv) for p in g.v], [], [fc for fc, _ in g.f])
    for m in mats: me.materials.append(MAT[m])
    me.polygons.foreach_set('material_index', [mats.index(m) for _, m in g.f])
    lv = np.zeros(len(me.loops), dtype=np.int32); me.loops.foreach_get('vertex_index', lv)
    uv = np.array(g.uv, dtype=np.float32)[lv]
    ul = me.uv_layers.new(name='UVMap'); ul.data.foreach_set('uv', uv.ravel())
    ca = me.color_attributes.new('COLOR_0', 'FLOAT_COLOR', 'POINT')
    cc = np.ones((len(g.v), 4), dtype=np.float32); cc[:, :3] = np.array(g.c, dtype=np.float32)
    ca.data.foreach_set('color', cc.ravel())
    me.color_attributes.active_color = ca
    try: me.color_attributes.render_color_index = me.color_attributes.active_color_index
    except Exception: pass
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    try: me.set_sharp_from_angle(angle=math.radians(55))
    except Exception: pass
    me.validate(clean_customdata=False); me.update()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    par = g.parent or 'Gloamfen'
    ob.parent = OBJ[par]
    ppiv = GR[par].pivot if par in GR else Vector((0, 0, 0))
    ob.location = to_b(piv - ppiv)
    OBJ[name] = ob
    tri_total += sum(len(fc) - 2 for fc, _ in g.f); draws += len(mats)

# ------------------------------------------------------------------ motion list
MOT = [
    {"node": "Owl_Body", "kind": "open", "axis": [1, 0, 0], "speed": 1.1, "amount": 0.13, "phase": 0},
    {"node": "Owl_Body", "kind": "swing", "axis": [1, 0, 0], "speed": 0.9, "amount": 0.015, "phase": 0, "boost": 0.6},
    {"node": "Owl_Head", "kind": "swing", "axis": [0, 1, 0], "speed": 0.32, "amount": 0.16, "phase": 0.7, "boost": 0.8},
    {"node": "Owl_Head", "kind": "open", "axis": [0, 0, 1], "speed": 1.0, "amount": 0.10, "phase": 0},
    {"node": "Eyelid_L", "kind": "open", "axis": [1, 0, 0], "speed": 2.0, "amount": -1.0, "phase": 0},
    {"node": "Eyelid_L", "kind": "swing", "axis": [1, 0, 0], "speed": 0.55, "amount": 0.07, "phase": 0},
    {"node": "Eyelid_R", "kind": "open", "axis": [1, 0, 0], "speed": 2.0, "amount": -1.0, "phase": 0},
    {"node": "Eyelid_R", "kind": "swing", "axis": [1, 0, 0], "speed": 0.55, "amount": 0.07, "phase": 0},
    {"node": "Wing_L", "kind": "open", "axis": [0, 0, 1], "speed": 0.9, "amount": -0.12, "phase": 0},
    {"node": "Wing_R", "kind": "open", "axis": [0, 0, 1], "speed": 0.9, "amount": 0.12, "phase": 0},
    {"node": "Wing_L", "kind": "swing", "axis": [0, 0, 1], "speed": 0.7, "amount": -0.012, "phase": 0, "boost": 1.0},
    {"node": "Wing_R", "kind": "swing", "axis": [0, 0, 1], "speed": 0.7, "amount": 0.012, "phase": 0, "boost": 1.0},
    {"node": "Willow_L", "kind": "swing", "axis": [0, 0, 1], "speed": 0.6, "amount": 0.02, "phase": 0.0, "boost": 0.8},
    {"node": "Willow_L", "kind": "swing", "axis": [1, 0, 0], "speed": 0.45, "amount": 0.025, "phase": 1.1},
    {"node": "Willow_R", "kind": "swing", "axis": [0, 0, 1], "speed": 0.6, "amount": 0.02, "phase": 2.0, "boost": 0.8},
    {"node": "Willow_R", "kind": "swing", "axis": [1, 0, 0], "speed": 0.45, "amount": 0.025, "phase": 3.0},
    {"node": "Cage_L", "kind": "swing", "axis": [0, 0, 1], "speed": 1.1, "amount": 0.07, "phase": 0.0, "boost": 1.0},
    {"node": "Cage_L", "kind": "swing", "axis": [1, 0, 0], "speed": 0.8, "amount": 0.04, "phase": 1.3},
    {"node": "Cage_R", "kind": "swing", "axis": [0, 0, 1], "speed": 1.1, "amount": 0.07, "phase": 1.9, "boost": 1.0},
    {"node": "Cage_R", "kind": "swing", "axis": [1, 0, 0], "speed": 0.8, "amount": 0.04, "phase": 0.4},
    {"node": "Wisp_L", "kind": "bob", "axis": [0, 1, 0], "speed": 1.7, "amount": 0.025, "phase": 0.0, "boost": 1.0},
    {"node": "Wisp_L", "kind": "pulse", "axis": [1, 1, 1], "speed": 2.6, "amount": 0.12, "phase": 0.0, "boost": 1.0},
    {"node": "Wisp_R", "kind": "bob", "axis": [0, 1, 0], "speed": 1.7, "amount": 0.025, "phase": 2.2, "boost": 1.0},
    {"node": "Wisp_R", "kind": "pulse", "axis": [1, 1, 1], "speed": 2.6, "amount": 0.12, "phase": 1.0, "boost": 1.0},
    {"node": "Dragonfly_Orbit_L", "kind": "turn", "axis": [0, 1, 0], "speed": 1.3, "amount": 1, "phase": 0, "boost": 1.5},
    {"node": "Dragonfly_Orbit_L", "kind": "bob", "axis": [0, 1, 0], "speed": 2.1, "amount": 0.04, "phase": 0},
    {"node": "Dragonfly_Orbit_R", "kind": "turn", "axis": [0, -1, 0], "speed": 1.1, "amount": 1, "phase": 0, "boost": 1.5},
    {"node": "Dragonfly_Orbit_R", "kind": "bob", "axis": [0, 1, 0], "speed": 1.8, "amount": 0.035, "phase": 1.5},
    {"node": "GF_EyeGlow", "kind": "glow", "axis": [0, 1, 0], "speed": 1.4, "amount": 0.3, "phase": 0, "boost": 1.5},
    {"node": "GF_RimGlow", "kind": "glow", "axis": [0, 1, 0], "speed": 0.7, "amount": 0.25, "phase": 0, "boost": 1.2},
    {"node": "GF_WispGlow", "kind": "glow", "axis": [0, 1, 0], "speed": 2.2, "amount": 0.35, "phase": 0.5, "boost": 1.0},
    {"node": "GF_PoolGlow", "kind": "glow", "axis": [0, 1, 0], "speed": 0.5, "amount": 0.2, "phase": 1.0},
    {"node": "GF_DragonflyGlow", "kind": "glow", "axis": [0, 1, 0], "speed": 5.0, "amount": 0.4, "phase": 0},
]
with open(os.path.join(OUT, 'gloamfen.json'), 'w') as f: json.dump(MOT, f, indent=1)

# ------------------------------------------------------------------ contract checks (Godot coords)
def chain(name):
    out = []
    while name in GR:
        out.append(name); name = GR[name].parent
    return out
def in_hole(p, tol=0.003):
    x, y = abs(p.x), p.y
    if y < 1.94: return x < 0.84 - tol and y > 0.045
    return x * x + (y - 1.94) ** 2 < (0.84 - tol) ** 2
VG = {}
lo = V(9, 9, 9); hi = V(-9, -9, -9); viol = 0; walk = 0
for name in ORDER:
    g = GR[name]; ch = chain(name) if name != 'Gloamfen_Static' else []
    states = [(0, 1), (1, 1), (1, -1), (0, -1)]
    for sa, sk in states:
        mats = []
        for nd in ch:
            Mx = Matrix.Identity(3)
            for mo in MOT:
                if mo['node'] != nd or mo['kind'] not in ('open', 'swing'): continue
                ang = mo['amount'] * (sa if mo['kind'] == 'open' else sk)
                Mx = Matrix.Rotation(ang, 3, Vector(mo['axis'])) @ Mx
            mats.append((GR[nd].pivot, Mx))
        for p in g.v:
            q = p.copy()
            for piv, Mx in mats: q = piv + Mx @ (q - piv)
            for a in range(3): lo[a] = min(lo[a], q[a]); hi[a] = max(hi[a], q[a])
            if in_hole(q):
                viol += 1; VG[name] = VG.get(name, 0) + 1
            if abs(q.x) < 0.70 and q.y < 2.12 and q.y > 0.045: walk += 1
        if not ch: break
size = os.path.getsize
print('BOUNDS lo', tuple(round(v, 3) for v in lo), 'hi', tuple(round(v, 3) for v in hi))
print('HOLE violations', viol, VG, 'walk violations', walk)
print('TRIS', tri_total, 'DRAWS', draws, 'NODES', len(ORDER))

# ------------------------------------------------------------------ export
path = os.path.join(OUT, 'gloamfen.glb')
kw = dict(filepath=path, export_format='GLB', export_yup=True, export_apply=False, export_animations=False,
          export_cameras=False, export_lights=False, export_image_format='JPEG', export_jpeg_quality=88,
          export_vertex_color='ACTIVE', export_normals=True, export_texcoords=True, export_materials='EXPORT')
try:
    bpy.ops.export_scene.gltf(**kw)
except TypeError as e:
    print('export fallback', e)
    for k in ('export_vertex_color', 'export_jpeg_quality'): kw.pop(k, None)
    bpy.ops.export_scene.gltf(**kw)
print('GLB bytes', size(path), 'time %.1fs' % (time.time() - T0))
with open(os.path.join(OUT, 'build_stats.json'), 'w') as f:
    json.dump({'triangles': tri_total, 'draw_primitives': draws, 'bounds_lo': list(lo), 'bounds_hi': list(hi),
               'hole_violations': viol, 'walk_violations': walk, 'glb_bytes': size(path), 'nodes': ORDER}, f, indent=1)
