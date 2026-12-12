# Orchard Highlands hero gate -- deterministic Blender 4.5 build script.
# Run: blender -b -t 2 --factory-startup --python-exit-code 1 -P src/build_orchard_highlands.py
# All geometry is authored in GODOT coordinates (X right, Y up, +Z to viewer) and converted
# to Blender (x, -z, y) at mesh creation. Export uses glTF export_yup=True.
import bpy, math, random, json, os, struct, time
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

T0 = time.time()
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, 'output')
os.makedirs(OUT, exist_ok=True)
GLB = os.path.join(OUT, 'orchard_highlands.glb')
R = random.Random(1213)
PI = math.pi
TAU = 2 * PI


def V(*a):
    if len(a) == 1:
        a = a[0]
    return Vector((float(a[0]), float(a[1]), float(a[2])))


def lerp(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def mulc(a, s):
    return tuple(min(1.0, a[i] * s) for i in range(3))


# ---------------------------------------------------------------- palette (sRGB)
CREAM = (0.96, 0.86, 0.62)
CREAM2 = (0.92, 0.80, 0.55)
OCHRE = (0.88, 0.62, 0.25)
DOCHRE = (0.68, 0.40, 0.15)
RED = (0.80, 0.14, 0.09)
DRED = (0.52, 0.08, 0.06)
SPRING = (0.62, 0.84, 0.28)
GREENP = (0.30, 0.58, 0.36)
BUTTER = (1.0, 0.86, 0.40)
TEAL = (0.20, 0.50, 0.46)
WALNUT = (0.30, 0.20, 0.13)
BRASS = (0.78, 0.58, 0.26)
IRONC = (0.22, 0.20, 0.19)

# ---------------------------------------------------------------- materials ids
STONE = 'M_OH_Terrace_Ochre_Stone'
BARK = 'M_OH_Twisted_Apple_Bark'
LEAF = 'M_OH_Spring_Leaf'
TURF = 'M_OH_Highland_Turf'
FRUIT = 'M_OH_Apple_Gloss'
WICKER = 'M_OH_Straw_Wicker'
WOOD = 'M_OH_Painted_Mill_Wood'
LINEN = 'M_OH_Sail_Linen'
PLATE = 'M_OH_Nameplate_Walnut'
IRON = 'M_OH_Brass_Iron'
GLOW_RIM = 'M_OH_Glow_Rim'
GLOW_WIN = 'M_OH_Glow_Window'
GLOW_HIVE = 'M_OH_Glow_Hive'


# ---------------------------------------------------------------- mesh builder
class MB:
    def __init__(s):
        s.V = []
        s.C = []
        s.F = []
        s.FUV = []

    def add(s, p, c):
        s.V.append((p[0], p[1], p[2]))
        c = tuple(c)
        s.C.append(c[:3])
        return len(s.V) - 1

    def face(s, idx, uvs=None):
        s.F.append(tuple(idx))
        s.FUV.append(uvs)


BINS = {}
PIVOTS = {'static': (0.0, 0.0, 0.0)}


def mb(group, mat):
    k = (group, mat)
    if k not in BINS:
        BINS[k] = MB()
    return BINS[k]


def solid(c):
    return lambda *a: c


def surf(m, fn, nu, vs, colf, pole0=False, pole1=False, us=1.0, vsc=1.0, uvmode='param'):
    rows = []
    nv = len(vs) - 1
    for i, v in enumerate(vs):
        if (i == 0 and pole0) or (i == nv and pole1):
            p = fn(0.0, v)
            k = m.add(p, colf(0.0, v, p))
            rows.append([k] * (nu + 1))
            continue
        row = []
        for j in range(nu):
            u = j / nu
            p = fn(u, v)
            row.append(m.add(p, colf(u, v, p)))
        row.append(row[0])
        rows.append(row)
    for i in range(nv):
        for j in range(nu):
            a, b, c, d = rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]
            ua, ub = j / nu * us, (j + 1) / nu * us
            va, vb = vs[i] * vsc, vs[i + 1] * vsc
            box = uvmode == 'box'
            if a == b:
                m.face((a, c, d), None if box else [(ua, va), (ub, vb), (ua, vb)])
            elif c == d:
                m.face((a, b, c), None if box else [(ua, va), (ub, va), (ub, vb)])
            else:
                m.face((a, b, c, d), None if box else [(ua, va), (ub, va), (ub, vb), (ua, vb)])


def sgnp(t, e):
    return math.copysign(abs(t) ** e, t)


def sell(m, c, h, colf, e1=0.3, e2=0.3, nu=12, nv=8, axes=None, disp=None, uvmode='box'):
    X, Y, Z = axes or (V(1, 0, 0), V(0, 1, 0), V(0, 0, 1))
    c = V(c)

    def fn(u, v):
        th = TAU * u
        ph = -PI / 2 + PI * v
        cp = math.cos(ph)
        p = V(h[0] * sgnp(cp, e1) * sgnp(math.sin(th), e2), h[1] * sgnp(math.sin(ph), e1),
              h[2] * sgnp(cp, e1) * sgnp(math.cos(th), e2))
        if disp:
            p = disp(p, u, v)
        return c + X * p.x + Y * p.y + Z * p.z
    surf(m, fn, nu, [i / nv for i in range(nv + 1)], colf, True, True, uvmode=uvmode)


def lathe(m, prof, colf, nu=10, xf=None, us=1.0, vsc=1.0, uvmode='param'):
    n = len(prof)

    def fn(u, v):
        i = int(round(v * (n - 1)))
        r, y = prof[i]
        th = TAU * u
        p = V(r * math.sin(th), y, r * math.cos(th))
        return xf(p) if xf else p
    surf(m, fn, nu, [i / (n - 1) for i in range(n)], colf, prof[0][0] == 0, prof[-1][0] == 0,
         us=us, vsc=vsc, uvmode=uvmode)


def XF(t, rot=None, s=1.0):
    t = V(t)
    if rot is None:
        return lambda p: p * s + t
    return lambda p: rot @ (p * s) + t


def frames(pts):
    n = len(pts)
    T = []
    for i in range(n):
        a = pts[max(i - 1, 0)]
        b = pts[min(i + 1, n - 1)]
        T.append((b - a).normalized())
    up = V(0, 1, 0) if abs(T[0].y) < 0.9 else V(1, 0, 0)
    N = T[0].cross(up).normalized()
    F = []
    for i in range(n):
        if i > 0:
            ax = T[i - 1].cross(T[i])
            if ax.length > 1e-8:
                N = Matrix.Rotation(T[i - 1].angle(T[i]), 3, ax.normalized()) @ N
        B = T[i].cross(N).normalized()
        N = B.cross(T[i]).normalized()
        F.append((T[i], N, B))
    return F


def tube(m, pts, rf, colf, sides=7, disp=None, cap0=False, cap1=True, us=1.0, vsc=1.0, uvmode='param'):
    pts = [V(p) for p in pts]
    F = frames(pts)
    n = len(pts)
    L = [0.0]
    for i in range(1, n):
        L.append(L[-1] + (pts[i] - pts[i - 1]).length)
    rings = []
    for i in range(n):
        T, N, B = F[i]
        t = i / (n - 1)
        ring = []
        for j in range(sides):
            a = TAU * j / sides
            r = rf(t)
            if disp:
                r *= disp(t, a, L[i])
            p = pts[i] + (N * math.cos(a) + B * math.sin(a)) * r
            ring.append(m.add(p, colf(t, a, p)))
        ring.append(ring[0])
        rings.append(ring)
    for i in range(n - 1):
        for j in range(sides):
            uvs = None if uvmode == 'box' else [(j / sides * us, L[i] * vsc), ((j + 1) / sides * us, L[i] * vsc),
                                                ((j + 1) / sides * us, L[i + 1] * vsc), (j / sides * us, L[i + 1] * vsc)]
            m.face((rings[i][j], rings[i][j + 1], rings[i + 1][j + 1], rings[i + 1][j]), uvs)
    if cap1:
        c = m.add(pts[-1] + F[-1][0] * rf(1.0) * 0.5, colf(1.0, 0.0, pts[-1]))
        for j in range(sides):
            m.face((c, rings[-1][j], rings[-1][j + 1]), None)
    if cap0:
        c = m.add(pts[0] - F[0][0] * rf(0.0) * 0.4, colf(0.0, 0.0, pts[0]))
        for j in range(sides):
            m.face((c, rings[0][j + 1], rings[0][j]), None)
    return pts


def catmull(ctrl, n):
    pts = [V(c) for c in ctrl]
    P = [pts[0]] + pts + [pts[-1]]
    segs = len(pts) - 1
    out = []
    for i in range(n):
        t = i / (n - 1) * segs
        k = min(int(t), segs - 1)
        f = t - k
        p0, p1, p2, p3 = P[k], P[k + 1], P[k + 2], P[k + 3]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * f + (2 * p0 - 5 * p1 + 4 * p2 - p3) * f * f +
                          (-p0 + 3 * p1 - 3 * p2 + p3) * f ** 3))
    return out


def obox(m, c, X, Y, h, colf, e=0.18, nu=12, nv=8):
    X = V(X).normalized()
    Y = V(Y)
    Y = (Y - X * Y.dot(X)).normalized()
    Z = X.cross(Y)
    sell(m, c, h, colf, e, e, nu, nv, axes=(X, Y, Z))


# ---------------------------------------------------------------- clearance helpers
HOLE_R = 0.84
SPRING_Y = 1.94


def hole_top(x):
    x = min(abs(x), HOLE_R)
    return SPRING_Y + math.sqrt(max(0.0, HOLE_R ** 2 - x * x))


HUB = V(-0.35, 3.92, 0.54)
HIVE_L = V(-1.42, 2.20, 0.18)
HIVE_R = V(1.40, 1.72, 0.20)


def blocked(p, m=0.03):
    x, y, z = p
    if abs(x) < HOLE_R + m and y < hole_top(x) + m:
        return True
    if abs(x) > 1.60 or y > 4.55 or z > 0.72 or z < -0.56:
        return True
    if (Vector((x - HUB.x, y - HUB.y)).length < 0.74) and z > 0.36:
        return True
    if abs(x) < 0.98 and 2.80 < y < 3.20 and z > 0.30:
        return True
    if 0.12 < x < 0.86 and 3.40 < y < 4.10 and z > -0.30:
        return True
    if -0.66 < x < -0.04 and 3.25 < y < 4.15 and -0.25 < z:
        return True
    for H in (HIVE_L, HIVE_R):
        if abs(x - H.x) < 0.22 and H.y - 0.48 < y < H.y + 0.06 and abs(z - H.z) < 0.24:
            return True
    if 0.0 < x < 0.6 and y > 3.95 and z > -0.3:
        return True
    return False


# ---------------------------------------------------------------- textures (numpy, tileable)
def vnoise(n, fx, fy, seed):
    rng = np.random.RandomState(seed)
    g = rng.rand(fy, fx)
    xs = np.arange(n) * fx / n
    x0 = np.floor(xs).astype(int)
    tx = xs - x0
    x1 = (x0 + 1) % fx
    ys = np.arange(n) * fy / n
    y0 = np.floor(ys).astype(int)
    ty = ys - y0
    y1 = (y0 + 1) % fy
    tx = (tx * tx * (3 - 2 * tx))[None, :]
    ty = (ty * ty * (3 - 2 * ty))[:, None]
    a = g[np.ix_(y0, x0)]
    b = g[np.ix_(y0, x1)]
    c = g[np.ix_(y1, x0)]
    d = g[np.ix_(y1, x1)]
    return (a * (1 - tx) + b * tx) * (1 - ty) + (c * (1 - tx) + d * tx) * ty


def fbm(n, fx, fy, octv, seed):
    s = 0
    amp = 1.0
    tot = 0
    for o in range(octv):
        s = s + amp * vnoise(n, fx * 2 ** o, fy * 2 ** o, seed + o * 17)
        tot += amp
        amp *= 0.5
    return s / tot


def nmap(h, k):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k
    n = np.dstack([-dx, -dy, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return n * 0.5 + 0.5


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix3(a, b, t):
    a = np.array(a)[None, None, :]
    b = np.array(b)[None, None, :]
    return a * (1 - t[..., None]) + b * t[..., None]


IM = {}


def mkimg(name, arr, noncolor=False):
    h, w, _ = arr.shape
    img = bpy.data.images.new(name, w, h, alpha=False)
    rgba = np.ones((h, w, 4), np.float32)
    rgba[..., :3] = np.clip(arr, 0, 1)
    img.pixels.foreach_set(rgba.ravel())
    if noncolor:
        img.colorspace_settings.name = 'Non-Color'
    img.file_format = 'PNG'
    try:
        img.pack()
    except Exception:
        pass
    IM[name] = img


def build_textures():
    n = 512
    U, Vv = np.meshgrid(np.arange(n) / n, np.arange(n) / n)
    # carved terrace stone: staggered ashlar + wavy vine relief + rosettes
    row = np.floor(Vv * 4)
    off = (row % 2) * 0.5
    bx = (U * 3 + off) % 1.0
    by = (Vv * 4) % 1.0
    ex = np.minimum(bx, 1 - bx) / 3
    ey = np.minimum(by, 1 - by) / 4
    e = np.minimum(ex, ey)
    joint = sstep(0.0, 0.010, e)
    f1 = fbm(n, 8, 8, 5, 11)
    f2 = fbm(n, 32, 32, 3, 23)
    vine = np.exp(-((by - 0.5 - 0.22 * np.sin(TAU * bx * 2)) / 0.07) ** 2) * (row % 2)
    rx = (bx * 2) % 1.0 - 0.5
    ry = by - 0.5
    rr = np.sqrt((rx * 1.5) ** 2 + ry ** 2)
    ang = np.arctan2(ry, rx)
    ros = sstep(0.30, 0.18, rr * (1 + 0.25 * np.cos(5 * ang))) * (1 - row % 2)
    chips = sstep(0.72, 0.80, fbm(n, 16, 16, 3, 5)) * (1 - joint * 0.5)
    h = 0.55 * joint + 0.25 * vine + 0.22 * ros + 0.12 * f1 + 0.05 * f2 - 0.15 * chips
    lum = (0.78 + 0.22 * f1 + 0.06 * f2) * (0.42 + 0.58 * joint) * (0.9 + 0.1 * (vine + ros)) * (1 - 0.18 * chips)
    alb = np.dstack([lum * 1.0, lum * 0.95, lum * 0.86])
    mkimg('T_OH_Stone_Albedo', alb)
    mkimg('T_OH_Stone_Normal', nmap(h, 6.0), True)
    # twisted bark: vertical fissured plates, mossy crevices, lichen
    fb = fbm(n, 10, 2, 5, 41)
    plates = np.abs(fb - 0.5) * 2
    hb = sstep(0.05, 0.6, plates) * 0.8 + 0.2 * fbm(n, 24, 6, 3, 43)
    moss = sstep(0.55, 0.75, fbm(n, 6, 4, 4, 47)) * (1 - hb)
    lich = sstep(0.74, 0.80, fbm(n, 12, 12, 3, 53))
    col = mix3((0.17, 0.12, 0.08), (0.58, 0.44, 0.31), hb)
    col = col * (1 - moss[..., None]) + np.array((0.30, 0.42, 0.12))[None, None, :] * moss[..., None]
    col = col * (1 - lich[..., None] * 0.7) + np.array((0.72, 0.76, 0.48))[None, None, :] * lich[..., None] * 0.7
    mkimg('T_OH_Bark_Albedo', col)
    mkimg('T_OH_Bark_Normal', nmap(hb, 9.0), True)
    n = 256
    U, Vv = np.meshgrid(np.arange(n) / n, np.arange(n) / n)
    # leaf: midrib + lateral veins, sunlit tip
    d = np.abs(U - 0.5)
    mid = np.exp(-(d / 0.018) ** 2)
    vein = sstep(0.82, 0.97, np.sin(TAU * (Vv * 6 - d * 2.2))) * sstep(0.45, 0.05, d)
    fl = fbm(n, 8, 8, 3, 61)
    base = mix3((0.30, 0.55, 0.13), (0.58, 0.80, 0.24), np.clip(Vv * 0.6 + fl * 0.5 - d * 0.6 + 0.2, 0, 1))
    base = base + (mid + vein * 0.6)[..., None] * np.array((0.22, 0.16, 0.06))[None, None, :]
    mkimg('T_OH_Leaf_Albedo', base)
    # turf: speckled grass mass
    g1 = fbm(n, 16, 16, 4, 71)
    g2 = sstep(0.6, 0.9, vnoise(n, 64, 64, 73))
    tc = mix3((0.30, 0.52, 0.14), (0.62, 0.82, 0.28), g1)
    tc = tc + g2[..., None] * np.array((0.16, 0.12, 0.02))[None, None, :]
    mkimg('T_OH_Turf_Albedo', tc)
    # wicker / straw: over-under weave
    cell = (np.floor(U * 10) + np.floor(Vv * 10)) % 2
    sv = np.abs(np.sin(PI * Vv * 10)) ** 0.5
    su = np.abs(np.sin(PI * U * 10)) ** 0.5
    hw = np.where(cell > 0, sv, su) * 0.8 + 0.2 * fbm(n, 32, 4, 3, 81)
    fib = fbm(n, 64, 8, 2, 83)
    wc = mix3((0.36, 0.22, 0.08), (0.93, 0.74, 0.38), hw * (0.8 + 0.2 * fib))
    mkimg('T_OH_Wicker_Albedo', wc)
    mkimg('T_OH_Wicker_Normal', nmap(hw, 4.0), True)
    # linen: fine weave, seams, patch
    lw = 0.93 + 0.04 * np.sin(TAU * U * 64) * np.sin(TAU * Vv * 64) + 0.07 * (fbm(n, 8, 8, 3, 91) - 0.5)
    seam = 1 - 0.18 * (np.exp(-((U - 0.34) / 0.006) ** 2) + np.exp(-((U - 0.67) / 0.006) ** 2))
    lw = lw * seam
    mkimg('T_OH_Linen_Albedo', np.dstack([lw * 1.0, lw * 0.95, lw * 0.84]))
    # painted wood: grain with worn paint flecks
    gr = fbm(n, 4, 24, 4, 101)
    grain = 0.5 + 0.5 * np.sin(TAU * (U * 6 + gr * 3))
    wear = sstep(0.62, 0.72, fbm(n, 12, 12, 4, 103))
    lumw = (0.86 + 0.1 * grain) * (1 - 0.35 * wear)
    wd = np.dstack([lumw, lumw * 0.94 - wear * 0.08, lumw * 0.86 - wear * 0.15])
    mkimg('T_OH_Wood_Albedo', wd)


# ---------------------------------------------------------------- materials
MATS = {}


def make_mat(name, tex=None, nrm=None, rough=0.7, metal=0.0, emit=None, strength=0.0, double=False,
             use_vc=True, base=(1, 1, 1), spec=0.5):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get('Principled BSDF')
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['Metallic'].default_value = metal
    try:
        bsdf.inputs['Specular IOR Level'].default_value = spec
    except Exception:
        pass
    src = None
    if tex:
        it = nt.nodes.new('ShaderNodeTexImage')
        it.image = IM[tex]
        src = it.outputs['Color']
    if use_vc:
        va = nt.nodes.new('ShaderNodeVertexColor')
        va.layer_name = 'Color'
        if src is not None:
            mx = nt.nodes.new('ShaderNodeMix')
            mx.data_type = 'RGBA'
            mx.blend_type = 'MULTIPLY'
            mx.inputs['Factor'].default_value = 1.0
            nt.links.new(src, mx.inputs[6])
            nt.links.new(va.outputs['Color'], mx.inputs[7])
            nt.links.new(mx.outputs[2], bsdf.inputs['Base Color'])
        else:
            nt.links.new(va.outputs['Color'], bsdf.inputs['Base Color'])
    elif src is not None:
        nt.links.new(src, bsdf.inputs['Base Color'])
    else:
        bsdf.inputs['Base Color'].default_value = (*srgb2lin(base), 1)
    if nrm:
        ni = nt.nodes.new('ShaderNodeTexImage')
        ni.image = IM[nrm]
        nm = nt.nodes.new('ShaderNodeNormalMap')
        nm.inputs['Strength'].default_value = 1.0
        nt.links.new(ni.outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])
    if emit:
        bsdf.inputs['Emission Color'].default_value = (*srgb2lin(emit), 1)
        bsdf.inputs['Emission Strength'].default_value = strength
    mat.use_backface_culling = not double
    MATS[name] = mat
    return mat


def srgb2lin(c):
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c)


def build_materials():
    make_mat(STONE, 'T_OH_Stone_Albedo', 'T_OH_Stone_Normal', rough=0.86)
    make_mat(BARK, 'T_OH_Bark_Albedo', 'T_OH_Bark_Normal', rough=0.9)
    make_mat(LEAF, 'T_OH_Leaf_Albedo', None, rough=0.62, double=True, spec=0.45)
    make_mat(TURF, 'T_OH_Turf_Albedo', None, rough=0.92)
    make_mat(FRUIT, None, None, rough=0.32, spec=0.6)
    make_mat(WICKER, 'T_OH_Wicker_Albedo', 'T_OH_Wicker_Normal', rough=0.88)
    make_mat(WOOD, 'T_OH_Wood_Albedo', None, rough=0.66)
    make_mat(LINEN, 'T_OH_Linen_Albedo', None, rough=0.9, double=True)
    make_mat(PLATE, 'T_OH_Wood_Albedo', None, rough=0.45, spec=0.55)
    make_mat(IRON, None, None, rough=0.38, metal=0.85)
    make_mat(GLOW_RIM, None, None, rough=0.4, use_vc=False, base=(0.98, 0.88, 0.50), emit=(1.0, 0.86, 0.42), strength=3.2)
    make_mat(GLOW_WIN, None, None, rough=0.4, use_vc=False, base=(1.0, 0.72, 0.30), emit=(1.0, 0.62, 0.22), strength=4.0)
    make_mat(GLOW_HIVE, None, None, rough=0.4, use_vc=False, base=(1.0, 0.76, 0.25), emit=(1.0, 0.70, 0.18), strength=3.0)


# ---------------------------------------------------------------- organic helpers
APPLE_PROF = [(0, 0.05), (0.30, 0.0), (0.50, 0.30), (0.47, 0.68), (0.28, 0.90), (0.10, 0.85), (0, 0.79)]


def apple(group, c, r, kind=None, stem=True):
    c = V(c)
    if kind is None:
        kind = 'red' if R.random() < 0.62 else 'gold'
    tilt = Matrix.Rotation(R.uniform(-0.35, 0.35), 3, 'X') @ Matrix.Rotation(R.uniform(-0.35, 0.35), 3, 'Z')
    sw = R.uniform(0, TAU)
    s = 2 * r

    def colf(u, v, p, kind=kind, sw=sw):
        th = TAU * u
        streak = 0.5 + 0.5 * math.sin(th * 5 + sw)
        side = 0.5 + 0.5 * math.cos(th - sw)
        if kind == 'red':
            cc = lerp((0.62, 0.05, 0.05), (0.92, 0.18, 0.08), side * 0.7 + streak * 0.3)
            if v > 0.8:
                cc = lerp(cc, (0.85, 0.62, 0.15), 0.4)
        else:
            cc = lerp((0.98, 0.80, 0.26), (0.86, 0.30, 0.08), max(0, side - 0.45) * 1.3 * (0.7 + 0.3 * streak))
        return cc
    lathe(mb(group, FRUIT), [(a, b - 0.45) for a, b in APPLE_PROF], colf, nu=7,
          xf=lambda p, c=c, s=s, tilt=tilt: tilt @ (p * s) + c, uvmode='box')
    if stem:
        top = c + tilt @ V(0, 0.40 * s, 0)
        tube(mb(group, BARK), [top - tilt @ V(0, 0.08 * s, 0), top + tilt @ V(0.05 * s, 0.25 * s, 0)],
             lambda t: 0.006, solid((0.45, 0.32, 0.18)), sides=3, uvmode='box')


LEAF_TINTS = [(1.0, 1.0, 0.86), (0.94, 1.0, 0.80), (0.82, 0.94, 0.76), (0.72, 0.86, 0.80),
              (1.0, 0.94, 0.62), (1.0, 1.0, 0.70), (0.86, 0.98, 0.62)]


def leaf(group, base, d, length, width, tint=None):
    m = mb(group, LEAF)
    base = V(base)
    d = V(d).normalized()
    up = V(0, 1, 0)
    s = d.cross(up)
    if s.length < 1e-3:
        s = V(1, 0, 0)
    s = s.normalized()
    s = (Matrix.Rotation(R.uniform(-0.9, 0.9), 3, d) @ s).normalized()
    nrm = s.cross(d).normalized()
    tint = tint or R.choice(LEAF_TINTS)
    tip_t = lerp(tint, (1.0, 1.0, 0.78), 0.3)
    droop = V(0, -0.18 * length, 0)
    b = m.add(base, mulc(tint, 0.85))
    lm = m.add(base + d * 0.45 * length - s * width, tint)
    t = m.add(base + d * length + droop, tip_t)
    rm = m.add(base + d * 0.45 * length + s * width, tint)
    c = m.add(base + d * 0.45 * length + nrm * 0.10 * width + droop * 0.3, tip_t)
    m.face((b, rm, c), [(0.5, 0), (1, 0.45), (0.5, 0.45)])
    m.face((b, c, lm), [(0.5, 0), (0.5, 0.45), (0, 0.45)])
    m.face((c, rm, t), [(0.5, 0.45), (1, 0.45), (0.5, 1)])
    m.face((c, t, lm), [(0.5, 0.45), (0.5, 1), (0, 0.45)])


def flower(group, mat, c, n, size, petal, centre, raise_=0.25):
    m = mb(group, mat)
    c = V(c)
    n = V(n).normalized()
    a = n.cross(V(0.3, 0.1, 0.9))
    if a.length < 1e-3:
        a = n.cross(V(1, 0, 0))
    a = a.normalized()
    b = n.cross(a)
    ci = m.add(c + n * size * raise_, centre)
    ring = []
    rot0 = R.uniform(0, TAU)
    for k in range(10):
        al = rot0 + TAU * k / 10
        rr = size if k % 2 == 0 else size * 0.42
        p = c + (a * math.cos(al) + b * math.sin(al)) * rr + n * (size * 0.12 if k % 2 == 0 else 0)
        ring.append(m.add(p, petal if k % 2 == 0 else lerp(petal, centre, 0.3)))
    for k in range(10):
        m.face((ci, ring[k], ring[(k + 1) % 10]), None)


def blob(group, c, r, tint):
    def disp(p, u, v, sd=R.uniform(0, 10)):
        k = 1 + 0.16 * math.sin(u * TAU * 3 + sd) * math.sin(v * PI * 3 + sd * 0.7) + 0.08 * math.sin(u * TAU * 7 + v * 9)
        return p * k

    def colf(u, v, p, tint=tint):
        return lerp(mulc(tint, 0.55), tint, min(1, v * 1.2))
    sell(mb(group, TURF), c, (r, r * 0.85, r), colf, 0.9, 0.9, nu=10, nv=6, disp=disp)


def cluster(group, c, r, nleaves, napples, leaf_len=0.11):
    c = V(c)
    if not blocked(c, 0.0):
        c = V(max(-1.6 + r * 0.72, min(1.6 - r * 0.72, c.x)), c.y, max(-0.56 + r * 0.72, c.z))
        blob(group, c, r * 0.72, R.choice([(0.72, 0.88, 0.55), (0.82, 0.92, 0.56), (0.66, 0.84, 0.6)]))
    placed = 0
    tries = 0
    while placed < nleaves and tries < nleaves * 4:
        tries += 1
        d = V(R.gauss(0, 1), R.gauss(0, 1) + 0.25, R.gauss(0, 1)).normalized()
        p = c + d * r * R.uniform(0.55, 1.0)
        if blocked(p, 0.04):
            continue
        dirv = (d + V(R.gauss(0, 0.4), R.gauss(0, 0.4) - 0.2, R.gauss(0, 0.4))).normalized()
        if blocked(p + dirv * leaf_len, 0.03):
            continue
        L = leaf_len * R.uniform(0.75, 1.2)
        leaf(group, p, dirv, L, L * 0.30)
        placed += 1
    a = 0
    tries = 0
    while a < napples and tries < 40:
        tries += 1
        d = V(R.gauss(0, 1), R.uniform(-1.2, 0.2), R.gauss(0, 1)).normalized()
        p = c + d * r * R.uniform(0.7, 0.95)
        ar = R.uniform(0.042, 0.055)
        if blocked(p, ar + 0.03):
            continue
        apple(group, p, ar)
        a += 1


# ---------------------------------------------------------------- the gate
def arch_path():
    pts = []
    nrm = []
    for i in range(10):
        y = SPRING_Y * i / 9
        pts.append(V(-HOLE_R, y, 0))
        nrm.append(V(-1, 0, 0))
    for i in range(1, 36):
        th = PI - PI * i / 36
        pts.append(V(HOLE_R * math.cos(th), SPRING_Y + HOLE_R * math.sin(th), 0))
        nrm.append(V(math.cos(th), math.sin(th), 0))
    for i in range(10):
        y = SPRING_Y * (1 - i / 9)
        pts.append(V(HOLE_R, y, 0))
        nrm.append(V(1, 0, 0))
    S = [0.0]
    for i in range(1, len(pts)):
        S.append(S[-1] + (pts[i] - pts[i - 1]).length)
    return pts, nrm, S


def psweep(m, path, norms, S, prof, cols, sdisp=None):
    K = len(prof)
    rings = []
    for i, (P, n) in enumerate(zip(path, norms)):
        ring = []
        for k, (d, z) in enumerate(prof):
            dd = sdisp(S[i], d, z) if sdisp else d
            ring.append(m.add(P + n * dd + V(0, 0, z), cols[k]))
        ring.append(ring[0])
        rings.append(ring)
    for i in range(len(path) - 1):
        for k in range(K):
            m.face((rings[i][k], rings[i][k + 1], rings[i + 1][k + 1], rings[i + 1][k]), None)


def build_frame():
    path, nrm, S = arch_path()
    # CCW profile in (d outward, z)
    prof = [(0.0, -0.24), (0.15, -0.26), (0.20, -0.21), (0.21, 0.06), (0.18, 0.12), (0.18, 0.20),
            (0.14, 0.24), (0.13, 0.30), (0.09, 0.33), (0.065, 0.315), (0.045, 0.30), (0.025, 0.315),
            (0.012, 0.34), (0.0, 0.33)]
    cols = [CREAM2, CREAM2, CREAM, OCHRE, OCHRE, DOCHRE, OCHRE, CREAM, CREAM, DOCHRE, DRED, DOCHRE, CREAM, CREAM]

    def sdisp(s, d, z):
        if d >= 0.12:
            return d + 0.03 * max(0.0, math.sin(s * TAU / 0.26)) ** 0.7
        return d
    psweep(mb('static', STONE), path, nrm, S, prof, cols, sdisp)
    # luminous contoured trim in the rim groove
    tpath = [p + n * 0.045 + V(0, 0, 0.312) for p, n in zip(path, nrm)]
    tube(mb('static', GLOW_RIM), tpath, lambda t: 0.017, solid((1, 1, 1)), sides=6, cap0=False, cap1=False,
         uvmode='box')
    # carved apple-blossom rosettes along the moulding
    for i in range(0, len(path), 5):
        p = path[i] + nrm[i] * 0.165 + V(0, 0, 0.23)
        if p.y < 0.5:
            continue
        flower('static', STONE, p, V(0, 0, 1) + nrm[i] * 0.4, 0.05, CREAM, RED, raise_=0.45)
    # threshold flagstone (top y=0.032 < 0.045)
    sell(mb('static', STONE), (0, 0.012, 0.03), (0.86, 0.02, 0.34), solid(CREAM2), 0.15, 0.25, nu=16, nv=6)


def build_terraces():
    for sx in (-1, 1):
        x = 1.23 * sx
        def stripe(u, v, p):
            yb = p.y
            if yb < 0.07:
                return DOCHRE
            return OCHRE if (int(yb * 18) % 3 == 0) else CREAM
        sell(mb('static', STONE), (x, 0.165, 0.10), (0.37, 0.17, 0.52), stripe, 0.2, 0.22, nu=20, nv=12)
        sell(mb('static', STONE), (1.22 * sx, 0.07, 0.53), (0.33, 0.075, 0.15), solid(CREAM2), 0.25, 0.3, nu=14, nv=6)
        sell(mb('static', STONE), (1.26 * sx, 0.43, -0.06), (0.32, 0.12, 0.31),
             lambda u, v, p: OCHRE if v < 0.7 else DOCHRE, 0.25, 0.22, nu=16, nv=8)
        sell(mb('static', TURF), (1.26 * sx, 0.55, -0.06), (0.34, 0.045, 0.33),
             lambda u, v, p: (0.95, 1.0, 0.72) if v > 0.5 else (0.75, 0.85, 0.6), 0.5, 0.4, nu=16, nv=6)
        # turf lip on tier1 front
        sell(mb('static', TURF), (1.20 * sx, 0.335, 0.44), (0.30, 0.03, 0.14),
             solid((0.92, 1.0, 0.70)), 0.6, 0.5, nu=12, nv=5)
        for k in range(16):
            px = 1.26 * sx + R.uniform(-0.28, 0.28)
            pz = R.uniform(-0.3, 0.22)
            if blocked(V(px, 0.6, pz), 0.0):
                continue
            col = R.choice([BUTTER, BUTTER, (1.0, 0.95, 0.70), RED])
            flower('static', FRUIT, (px, 0.592, pz), (R.uniform(-.2, .2), 1, R.uniform(-.2, .2)), R.uniform(0.022, 0.032),
                   col, (0.9, 0.45, 0.08))
        for k in range(8):
            px = 1.20 * sx + R.uniform(-0.25, 0.25)
            pz = R.uniform(0.34, 0.56)
            flower('static', FRUIT, (px, 0.362, pz), (0, 1, 0.2), R.uniform(0.02, 0.03),
                   R.choice([BUTTER, (1.0, 0.95, 0.7)]), (0.9, 0.45, 0.08))
        # grass tufts
        for k in range(10):
            px = 1.26 * sx + R.uniform(-0.3, 0.3)
            pz = R.uniform(-0.3, 0.24)
            base = V(px, 0.58, pz)
            for b in range(4):
                a = R.uniform(0, TAU)
                d = V(math.cos(a) * 0.35, 1, math.sin(a) * 0.35).normalized()
                leaf('static', base, d, R.uniform(0.07, 0.11), 0.008, (0.9, 1.0, 0.6))


def basket(c, kind, nap, rot=0.0):
    c = V(c)
    rm = Matrix.Rotation(rot, 3, 'Y')
    prof = [(0, 0.0), (0.12, 0.0), (0.15, 0.04), (0.17, 0.10), (0.185, 0.155), (0.20, 0.17), (0.19, 0.18),
            (0.17, 0.165), (0.15, 0.09), (0, 0.04)]
    lathe(mb('static', WICKER), prof, lambda u, v, p: lerp((0.9, 0.75, 0.55), (1.0, 0.92, 0.75), v), nu=14,
          xf=XF(c, rm), us=4, vsc=2)
    # handle
    hp = [c + rm @ V(math.cos(a) * 0.18, 0.17 + math.sin(a) * 0.17, 0) for a in np.linspace(0, PI, 11)]
    tube(mb('static', WICKER), hp, lambda t: 0.012, solid((1, 0.9, 0.7)), sides=5, uvmode='box', cap1=False)
    k = 0
    for ring, cnt, h in ((0.11, 7, 0.17), (0.055, 4, 0.22), (0.0, 1, 0.26)):
        for i in range(cnt):
            if k >= nap:
                break
            a = TAU * i / max(cnt, 1) + R.uniform(-0.2, 0.2)
            apple('static', c + V(math.cos(a) * ring, h, math.sin(a) * ring), 0.05, kind if R.random() < 0.85 else None)
            k += 1


def hive(name, pivot):
    PIVOTS[name] = tuple(pivot)
    m = mb(name, WICKER)
    prof = [(0, -0.42)]
    ys = np.linspace(-0.40, -0.13, 16)
    for i, y in enumerate(ys):
        t = (y + 0.40) / 0.27
        r = 0.13 * math.sqrt(max(0.0, 1 - max(0, t - 0.25) ** 2 / 0.75 ** 2 * 0.92))
        r *= 1.0 + (0.05 if i % 2 == 0 else -0.02)
        prof.append((max(r, 0.025), y))
    prof.append((0.02, -0.12))
    prof.append((0, -0.115))
    lathe(m, prof, lambda u, v, p: lerp((0.95, 0.82, 0.6), (1.0, 0.95, 0.75), v), nu=12, xf=XF(pivot),
          us=3, vsc=3)
    # floor board
    sell(m, pivot + V(0, -0.415, 0), (0.15, 0.012, 0.15), solid((0.8, 0.6, 0.4)), 0.5, 0.5, nu=10, nv=4)
    # rope
    tube(m, [pivot + V(0, 0.02, 0), pivot + V(0, -0.125, 0)], lambda t: 0.008, solid((0.9, 0.8, 0.6)), sides=4,
         uvmode='box')
    # glowing entrance
    g = mb(name, GLOW_HIVE)
    sell(g, pivot + V(0, -0.385, 0.128), (0.035, 0.022, 0.012), solid((1, 1, 1)), 0.6, 0.6, nu=8, nv=4)
    # bees orbit node
    bname = 'Bees_' + name[-1]
    bc = pivot + V(0, -0.27, 0)
    PIVOTS[bname] = tuple(bc)
    for k in range(4):
        a = TAU * k / 4 + 0.4
        p = bc + V(math.cos(a) * 0.17, R.uniform(-0.08, 0.08), math.sin(a) * 0.17)
        sell(mb(bname, GLOW_HIVE), p, (0.011, 0.009, 0.016), solid((1, 1, 1)), 0.8, 0.8, nu=6, nv=4)
        for side in (-1, 1):
            leaf(bname, p + V(0, 0.006, 0), V(side * 0.7, 0.6, 0), 0.02, 0.008, (1.0, 1.0, 0.9))


def strand_tree(ctrl, twist, seed):
    C = catmull(ctrl, 38)
    F = frames(C)
    n = len(C)
    for k in range(3):
        pts = []
        for i in range(n):
            t = i / (n - 1)
            T, N, B = F[i]
            th = TAU * k / 3 + twist * t + seed
            rr = 0.075 - 0.035 * t + 0.05 * max(0, 1 - t / 0.08)
            pts.append(C[i] + (N * math.cos(th) + B * math.sin(th)) * rr)

        def rf(t, k=k):
            return (0.078 - 0.040 * t + 0.07 * max(0, 1 - t / 0.07) ** 2) * (1 - 0.08 * k)

        def disp(t, a, L, k=k):
            return 1 + 0.13 * math.sin(5 * a + L * 13 + k) + 0.05 * math.sin(11 * a - L * 29)
        tube(mb('static', BARK), pts, rf, lambda t, a, p: lerp((0.92, 0.85, 0.80), (1.0, 0.98, 0.9), t),
             sides=7, disp=disp, us=1.0, vsc=1.2, cap0=False, cap1=True)
    # roots
    b = C[0]
    for k in range(5):
        a = TAU * k / 5 + seed
        d = V(math.cos(a), 0, math.sin(a))
        rp = [b + d * 0.06 + V(0, 0.10, 0), b + d * 0.18 + V(0, 0.05, 0), b + d * 0.30 + V(0, 0.07, 0) * 0]
        rp = [p if not blocked(p, 0.0) else p - d * 0.1 for p in rp]
        tube(mb('static', BARK), rp, lambda t: 0.06 * (1 - t) + 0.015, solid((0.9, 0.82, 0.76)), sides=6,
             disp=lambda t, a, L: 1 + 0.1 * math.sin(4 * a + L * 20), vsc=1.2)
    return C


def limb(pts, r0=0.04, r1=0.014):
    pts = catmull(pts, 14)
    tube(mb('static', BARK), pts, lambda t: r0 * (1 - t) + r1 * t, solid((0.95, 0.88, 0.8)), sides=6,
         disp=lambda t, a, L: 1 + 0.12 * math.sin(4 * a + L * 17), vsc=1.2)
    return pts


def point_at_y(C, y):
    best = min(C, key=lambda p: abs(p.y - y))
    return best.copy()


def build_trees():
    L = [(-1.18, 0.48, 0.02), (-1.27, 0.95, 0.07), (-1.15, 1.45, 0.11), (-1.27, 1.95, 0.07), (-1.23, 2.45, 0.05),
         (-1.05, 2.88, 0.01), (-0.74, 3.12, -0.05), (-0.36, 3.22, -0.08), (0.10, 3.24, -0.03)]
    Rr = [(1.18, 0.48, 0.0), (1.26, 0.92, 0.09), (1.17, 1.40, 0.04), (1.28, 1.92, 0.11), (1.21, 2.42, 0.03),
          (1.02, 2.86, -0.01), (0.70, 3.14, 0.03), (0.32, 3.26, 0.05), (-0.10, 3.22, 0.01)]
    CL = strand_tree(L, 7.5, 0.3)
    CR = strand_tree(Rr, -7.0, 1.4)
    # espalier tiers: left (outward + gently forward/back)
    for side, C, heights in ((-1, CL, (1.05, 1.62, 2.30)), (1, CR, (1.02, 1.80, 2.40))):
        for hi, y in enumerate(heights):
            P = point_at_y(C, y)
            zf = (0.18, -0.05, 0.14)[hi]
            pts = [P, P + V(side * 0.12, 0.02, zf * 0.4), V(side * 1.44, y + 0.0, zf), V(side * 1.54, y + 0.07, zf),
                   V(side * 1.56, y + 0.20, zf * 0.8)]
            lp = limb(pts)
            for t in (0.45, 0.8, 1.0):
                q = lp[int(t * (len(lp) - 1))]
                cluster('static', q + V(-side * 0.04 * t, 0.03, 0), 0.16, 30, 1 if t < 1 else 3)
            # backward espalier limb for 360 reading
            pb = [P, P + V(side * 0.06, 0.03, -0.12), P + V(side * 0.12, 0.1, -0.36), P + V(side * 0.10, 0.22, -0.48)]
            lb = limb(pb, 0.032, 0.012)
            cluster('static', lb[-1] + V(0, 0.03, 0.04), 0.15, 22, 2)
    # crown branches rising beside the windmill and cottage
    for C, ctrl in ((CL, [(-1.22, 2.55, 0.05), (-1.30, 3.2, 0.0), (-1.22, 3.75, -0.08), (-1.02, 4.12, -0.14)]),
                    (CL, [(-0.72, 3.13, -0.06), (-0.82, 3.6, -0.32), (-0.56, 4.05, -0.40)]),
                    (CR, [(1.20, 2.5, 0.03), (1.30, 3.15, 0.02), (1.22, 3.68, -0.05), (1.06, 4.02, -0.1)]),
                    (CR, [(0.70, 3.15, 0.02), (0.98, 3.52, -0.3), (0.82, 3.98, -0.42)])):
        lp = limb(ctrl, 0.05, 0.018)
        for t in (0.35, 0.65, 1.0):
            q = lp[int(t * (len(lp) - 1))]
            cluster('static', q + V(0, 0.04, 0), 0.24, 52, 2)
    # extra crown masses that frame the cottage top and back
    for c in ((-1.38, 2.75, 0.12), (1.38, 2.8, 0.1), (-0.95, 3.35, 0.15), (1.0, 3.3, 0.16), (0.0, 3.62, -0.38),
              (-1.1, 3.0, -0.25), (1.12, 2.95, -0.28), (0.55, 3.9, -0.42), (-1.32, 4.1, 0.0)):
        cluster('static', c, 0.22, 46, 2)
    # small fruiting spurs along the trunks
    for C in (CL, CR):
        for t in (0.18, 0.32, 0.48):
            P = C[int(t * (len(C) - 1))]
            d = V(P.x, 0, 0).normalized()
            cluster('static', P + d * 0.18 + V(0, 0.02, 0.18), 0.12, 16, 2)


def build_mound():
    def disp(p, u, v):
        k = 1 + 0.05 * math.sin(u * TAU * 4 + 1.3) * math.sin(v * PI * 4) + 0.03 * math.sin(u * TAU * 9)
        return p * k

    def colf(u, v, p):
        return lerp((0.70, 0.86, 0.58), (1.0, 1.0, 0.74), max(0, min(1, (p.y - 3.05) / 0.5)))
    sell(mb('static', TURF), (0.05, 3.27, -0.05), (1.06, 0.33, 0.46), colf, 0.7, 0.75, nu=24, nv=12, disp=disp)
    # curved terrace walls (ochre / cream ashlar) on the hillside
    for y, rx, rz, n, h in ((3.21, 0.98, 0.47, 15, 0.055), (3.40, 0.78, 0.38, 11, 0.05)):
        for i in range(n):
            a = -PI * 0.42 + PI * 0.84 * i / (n - 1)
            x = rx * math.sin(a)
            z = -0.05 + rz * math.cos(a)
            p = V(x, y, z)
            tang = V(rx * math.cos(a), 0, -rz * math.sin(a)).normalized()
            obox(mb('static', STONE), p, tang, V(0, 1, 0), (0.062, h, 0.05),
                 solid(OCHRE if i % 2 else CREAM), e=0.3, nu=8, nv=6)
        # turf lip
    # flowers on the hillside
    k = 0
    tries = 0
    while k < 46 and tries < 400:
        tries += 1
        u = R.uniform(-0.45, 0.45)
        v = R.uniform(0.55, 0.95)
        th = TAU * u
        ph = -PI / 2 + PI * v
        cp = math.cos(ph)
        p = V(0.05 + 1.06 * sgnp(cp, 0.7) * sgnp(math.sin(th), 0.75), 3.27 + 0.33 * sgnp(math.sin(ph), 0.7),
              -0.05 + 0.46 * sgnp(cp, 0.7) * sgnp(math.cos(th), 0.75))
        if blocked(p, 0.02) or p.z < 0.0:
            continue
        col = R.choice([BUTTER, BUTTER, BUTTER, (1.0, 0.95, 0.72), RED, (0.98, 0.62, 0.7)])
        flower('static', FRUIT, p + V(0, 0.012, 0), V(0, 1, 0.5), R.uniform(0.024, 0.034), col, (0.92, 0.5, 0.08))
        k += 1


def build_cottage_and_mill():
    W = mb('static', WOOD)
    # cottage: butter plaster walls, red timbering, thatch loaf roof
    cc = V(0.48, 3.62, 0.02)
    sell(W, cc, (0.28, 0.17, 0.20), lambda u, v, p: lerp((0.96, 0.80, 0.42), (1.0, 0.90, 0.56), v), 0.12, 0.14, nu=16, nv=8)
    for x in (0.205, 0.755):
        for z in (0.21, -0.17):
            obox(W, (x, 3.62, z), (1, 0, 0), (0, 1, 0), (0.022, 0.175, 0.022), solid(RED), e=0.3, nu=6, nv=4)
    obox(W, (0.48, 3.465, 0.215), (1, 0, 0), (0, 1, 0), (0.28, 0.02, 0.02), solid(DRED), e=0.3, nu=8, nv=4)
    for sx in (-1, 1):
        obox(W, (0.48 + sx * 0.17, 3.60, 0.218), (sx * 0.6, 1, 0), (0, 0, 1), (0.015, 0.11, 0.012), solid(RED), e=0.3, nu=6, nv=4)
    # window frame + glow pane
    sell(mb('static', GLOW_WIN), (0.48, 3.63, 0.214), (0.066, 0.072, 0.012), solid((1, 1, 1)), 0.2, 0.2, nu=10, nv=6)
    for dx, dy, hx, hy in ((0, 0.078, 0.085, 0.012), (0, -0.078, 0.09, 0.014), (-0.074, 0, 0.012, 0.08), (0.074, 0, 0.012, 0.08),
                           (0, 0, 0.006, 0.07), (0, 0, 0.066, 0.006)):
        obox(W, (0.48 + dx, 3.63 + dy, 0.226), (1, 0, 0), (0, 1, 0), (hx, hy, 0.01), solid(CREAM), e=0.3, nu=6, nv=4)
    # flower box under window
    obox(W, (0.48, 3.535, 0.25), (1, 0, 0), (0, 1, 0), (0.10, 0.022, 0.035), solid(TEAL), e=0.3, nu=8, nv=4)
    for i in range(6):
        flower('static', FRUIT, (0.40 + i * 0.032, 3.565, 0.25 + R.uniform(-0.02, 0.02)), (0, 1, 0.6), 0.018,
               R.choice([RED, BUTTER, RED]), (0.95, 0.75, 0.2))
    # shutters (articulated, hinge pivots)
    for name, hx, sgn in (('Shutter_L', 0.48 - 0.072, 1), ('Shutter_R', 0.48 + 0.072, -1)):
        piv = V(hx, 3.63, 0.244)
        PIVOTS[name] = tuple(piv)
        S = mb(name, WOOD)
        obox(S, piv + V(sgn * 0.036, 0, 0), (1, 0, 0), (0, 1, 0), (0.035, 0.074, 0.007),
             lambda u, v, p: GREENP if v > 0.12 else TEAL, e=0.2, nu=8, nv=6)
        for dy in (-0.045, 0.045):
            obox(S, piv + V(sgn * 0.036, dy, 0.008), (1, 0, 0), (0, 1, 0), (0.033, 0.008, 0.003), solid(CREAM), e=0.4, nu=6, nv=4)
        flower(name, FRUIT, piv + V(sgn * 0.036, 0, 0.009), (0, 0, 1), 0.016, RED, BUTTER, raise_=0.3)
        obox(mb(name, IRON), piv + V(sgn * 0.012, 0.045, 0.009), (1, 0, 0), (0, 1, 0), (0.014, 0.005, 0.003), solid(IRONC), e=0.4, nu=6, nv=4)
    # thatch loaf roof + ridge
    sell(mb('static', WICKER), (0.48, 3.86, 0.02), (0.35, 0.15, 0.28), lambda u, v, p: lerp((0.85, 0.7, 0.5), (1.0, 0.95, 0.78), v),
         0.55, 0.25, nu=20, nv=10)
    obox(W, (0.48, 3.99, 0.02), (1, 0, 0), (0, 1, 0), (0.30, 0.025, 0.035), solid(RED), e=0.4, nu=10, nv=4)
    # chimney
    obox(mb('static', STONE), (0.70, 3.98, -0.10), (1, 0, 0), (0, 1, 0), (0.05, 0.11, 0.05), solid(OCHRE), e=0.25, nu=8, nv=6)
    obox(mb('static', STONE), (0.70, 4.09, -0.10), (1, 0, 0), (0, 1, 0), (0.065, 0.018, 0.065), solid(CREAM), e=0.3, nu=8, nv=4)
    # windmill tower (octagonal smock mill, red with cream bands)
    tc = V(-0.35, 0, 0.04)
    ys = [3.26, 3.38, 3.43, 3.46, 3.50, 3.66, 3.69, 3.72, 3.80, 3.82, 3.86]
    prof = [(0.27 - (y - 3.26) * 0.15, y) for y in ys] + [(0.0, 3.86)]
    prof[-2] = (0.235, 3.86)

    def tcol(u, v, p):
        y = p.y
        if 3.42 < y < 3.475 or 3.675 < y < 3.725:
            return CREAM
        if y > 3.80:
            return CREAM2
        return RED
    lathe(W, prof, tcol, nu=8, xf=XF(tc), uvmode='box')
    cap = [(0.245, 3.84), (0.24, 3.90), (0.20, 3.98), (0.13, 4.05), (0.05, 4.09), (0, 4.10)]
    lathe(W, cap, lambda u, v, p: lerp(GREENP, SPRING, v), nu=12, xf=XF(tc), uvmode='box')
    obox(W, (-0.35, 4.12, 0.04), (1, 0, 0), (0, 1, 0), (0.02, 0.03, 0.02), solid(RED), e=0.5, nu=6, nv=4)
    # door + porthole
    obox(W, (-0.35, 3.33, 0.305), (1, 0, 0), (0, 1, 0), (0.06, 0.07, 0.012), solid(TEAL), e=0.25, nu=8, nv=6)
    sell(mb('static', GLOW_WIN), (-0.35, 3.57, 0.272), (0.045, 0.045, 0.01), solid((1, 1, 1)), 0.9, 0.9, nu=10, nv=6)
    tube(mb('static', WOOD), [V(-0.35 + 0.052 * math.cos(a), 3.57 + 0.052 * math.sin(a), 0.276) for a in np.linspace(0, TAU, 13)],
         lambda t: 0.01, solid(CREAM), sides=5, uvmode='box', cap1=False)
    # gallery rail
    tube(W, [V(-0.35 + 0.27 * math.sin(a), 3.80, 0.04 + 0.27 * math.cos(a)) for a in np.linspace(-1.2, 1.2, 15)],
         lambda t: 0.012, solid(CREAM), sides=5, uvmode='box')
    for a in np.linspace(-1.2, 1.2, 7):
        p = V(-0.35 + 0.27 * math.sin(a), 3.77, 0.04 + 0.27 * math.cos(a))
        tube(W, [p, p + V(0, 0.06, 0)], lambda t: 0.007, solid(CREAM), sides=4, uvmode='box')
    obox(W, (-0.35, 3.765, 0.20), (1, 0, 0), (0, 1, 0), (0.24, 0.012, 0.13), solid(DRED), e=0.4, nu=8, nv=4)
    # static hub shaft / collar
    rot = Matrix.Rotation(PI / 2, 3, 'X')
    lathe(mb('static', IRON), [(0, 0), (0.05, 0.0), (0.05, 0.03), (0.035, 0.05), (0.035, 0.30), (0, 0.30)],
          lambda u, v, p: lerp(IRONC, BRASS, 0.3 if v < 0.4 else 0.1), nu=10, xf=XF((-0.35, 3.92, 0.22), rot), uvmode='box')
    obox(W, (-0.35, 3.92, 0.24), (1, 0, 0), (0, 1, 0), (0.09, 0.09, 0.06), solid(GREENP), e=0.3, nu=8, nv=6)


def build_sails():
    name = 'Windmill_Sails'
    PIVOTS[name] = tuple(HUB)
    Wd = mb(name, WOOD)
    Ln = mb(name, LINEN)
    rot = Matrix.Rotation(PI / 2, 3, 'X')
    lathe(mb(name, IRON), [(0, 0), (0.075, 0.0), (0.08, 0.03), (0.065, 0.07), (0.035, 0.11), (0, 0.12)],
          lambda u, v, p: lerp(IRONC, BRASS, v), nu=12, xf=XF(HUB, rot), uvmode='box')
    sell(mb(name, GLOW_RIM), HUB + V(0, 0, 0.115), (0.022, 0.022, 0.012), solid((1, 1, 1)), 0.7, 0.7, nu=8, nv=4)
    for k in range(4):
        a = 0.35 + k * PI / 2
        d = V(math.cos(a), math.sin(a), 0)
        pv = V(-math.sin(a), math.cos(a), 0)
        # stock (bevelled, painted red with cream tip)
        obox(Wd, HUB + d * 0.32 + V(0, 0, 0.05), d, pv, (0.29, 0.022, 0.018),
             lambda u, v, p: RED if (p - HUB).length < 0.56 else CREAM, e=0.3, nu=10, nv=6)
        r0, r1, w = 0.13, 0.585, 0.165
        # lattice: outer rail + cross bars
        obox(Wd, HUB + d * (r0 + r1) / 2 + pv * w + V(0, 0, 0.045), d, pv, ((r1 - r0) / 2, 0.01, 0.01), solid(CREAM2),
             e=0.35, nu=8, nv=4)
        for i in range(6):
            r = r0 + (r1 - r0) * i / 5
            obox(Wd, HUB + d * r + pv * (w / 2) + V(0, 0, 0.044), pv, d, (w / 2 + 0.01, 0.007, 0.008),
                 solid(CREAM2 if i % 2 else OCHRE), e=0.35, nu=6, nv=4)
        # billowed linen cloth (double sided)
        nu_, nv_ = 4, 6
        idx = []
        for i in range(nv_ + 1):
            rowi = []
            for j in range(nu_ + 1):
                rr = r0 + (r1 - r0) * i / nv_
                ww = 0.012 + (w - 0.012) * j / nu_
                bil = 0.03 * math.sin(PI * j / nu_) * math.sin(PI * i / nv_)
                p = HUB + d * rr + pv * ww + V(0, 0, 0.032 - bil)
                stripe = (k % 2 == 0) and (0.38 < (rr - r0) / (r1 - r0) < 0.52)
                col = (0.86, 0.22, 0.12) if stripe else lerp((0.98, 0.92, 0.78), (1.0, 0.96, 0.84), j / nu_)
                rowi.append(Ln.add(p, col))
            idx.append(rowi)
        for i in range(nv_):
            for j in range(nu_):
                Ln.face((idx[i][j], idx[i][j + 1], idx[i + 1][j + 1], idx[i + 1][j]),
                        [(j / nu_, i / nv_ * 2), ((j + 1) / nu_, i / nv_ * 2), ((j + 1) / nu_, (i + 1) / nv_ * 2), (j / nu_, (i + 1) / nv_ * 2)])


def build_vane():
    name = 'Wind_Vane'
    piv = V(0.27, 4.0, 0.02)
    PIVOTS[name] = tuple(piv)
    I = mb(name, IRON)
    tube(I, [piv, piv + V(0, 0.40, 0)], lambda t: 0.009 - 0.004 * t, solid(IRONC), sides=6, uvmode='box')
    tube(I, [piv + V(-0.15, 0.29, 0), piv + V(0.17, 0.29, 0)], lambda t: 0.006, solid(IRONC), sides=5, uvmode='box', cap0=True)
    sell(I, piv + V(0, 0.29, 0), (0.016, 0.016, 0.016), solid(BRASS), 0.8, 0.8, nu=8, nv=6)
    # arrowhead (ochre) and apple-leaf tail fin (red), both thin bevelled plates
    obox(mb(name, WOOD), piv + V(0.17, 0.29, 0), (1, 0, 0), (0, 1, 0), (0.035, 0.03, 0.006), solid(OCHRE), e=0.9, nu=8, nv=6)
    obox(mb(name, WOOD), piv + V(-0.13, 0.30, 0), (1, 0.25, 0), (0, 1, 0), (0.06, 0.045, 0.006), solid(RED), e=0.7, nu=10, nv=6)
    leaf(name, piv + V(-0.03, 0.29, 0), V(-1, 0.8, 0), 0.06, 0.02, (1, 1, 0.8))
    apple(name, piv + V(0, 0.42, 0), 0.03, 'red', stem=False)
    leaf(name, piv + V(0, 0.445, 0), V(0.6, 0.6, 0.2), 0.04, 0.014, (1, 1, 0.8))


def build_nameplate():
    # dark walnut slab, flat writing face at z=0.54
    P = mb('static', PLATE)
    cx, cy = 0.0, 2.995
    hx, hy, rad = 0.84, 0.150, 0.05

    def outline(hx, hy, r, nc=5):
        pts = []
        for ccx, ccy, a0 in ((hx - r, hy - r, 0), (-hx + r, hy - r, 90), (-hx + r, -hy + r, 180), (hx - r, -hy + r, 270)):
            for k in range(nc + 1):
                a = math.radians(a0 + 90 * k / nc)
                pts.append((ccx + r * math.cos(a), ccy + r * math.sin(a)))
        return pts
    o = outline(hx, hy, rad)
    inn = outline(hx - 0.012, hy - 0.012, rad - 0.012)
    z0, z1 = 0.43, 0.54
    back = [P.add((cx + x, cy + y, z0), WALNUT) for x, y in o]
    mid = [P.add((cx + x, cy + y, z1 - 0.012), mulc(WALNUT, 1.15)) for x, y in o]
    front = [P.add((cx + x, cy + y, z1), mulc(WALNUT, 0.9)) for x, y in inn]
    n = len(o)
    for j in range(n):
        j2 = (j + 1) % n
        P.face((back[j], back[j2], mid[j2], mid[j]), None)
        P.face((mid[j], mid[j2], front[j2], front[j]), None)
    cf = P.add((cx, cy, z1), mulc(WALNUT, 0.85))
    cb = P.add((cx, cy, z0), WALNUT)
    for j in range(n):
        j2 = (j + 1) % n
        P.face((cf, front[j], front[j2]), None)
        P.face((cb, back[j2], back[j]), None)
    # twisted rope rim (red painted) just outside writing area
    rp = [V(cx + x, cy + y, 0.545) for x, y in outline(0.808, 0.137, 0.04, 6)]
    rp.append(rp[0])
    dense = []
    for i in range(len(rp) - 1):
        a, b = rp[i], rp[i + 1]
        m = max(1, int((b - a).length / 0.03))
        for s in range(m):
            dense.append(a.lerp(b, s / m))
    dense.append(rp[0])
    tube(mb('static', WOOD), dense, lambda t: 0.013, lambda t, a, p: RED if math.sin(a * 2) > -0.2 else DRED, sides=5,
         disp=lambda t, a, L: 1 + 0.25 * math.sin(2 * a + L * 95), uvmode='box', cap1=False)
    # carved stone reveal surround behind plate
    S = mb('static', STONE)
    sp = [V(cx + x, cy + y, 0.455) for x, y in outline(0.90, 0.205, 0.09, 6)]
    sp.append(sp[0])
    tube(S, sp, lambda t: 0.05, lambda t, a, p: OCHRE if math.cos(a) > 0 else CREAM, sides=8,
         disp=lambda t, a, L: 1 + 0.12 * max(0, math.sin(L * 38)), uvmode='box', cap1=False)
    sell(S, (0, 2.99, 0.34), (0.86, 0.19, 0.12), solid(DOCHRE), 0.2, 0.2, nu=16, nv=8)
    # keystone support block + consoles
    sell(S, (0, 3.0, 0.20), (0.36, 0.18, 0.16), solid(CREAM), 0.25, 0.25, nu=12, nv=8)
    for sx in (-1, 1):
        obox(S, (sx * 0.66, 2.83, 0.38), (1, 0, 0), (0, 1, 0), (0.07, 0.07, 0.12),
             lambda u, v, p: OCHRE if v > 0.5 else DOCHRE, e=0.3, nu=10, nv=6)
        # volutes / scrolls at plate ends
        sc = []
        for i in range(30):
            th = 3.2 * PI * i / 29
            r = 0.10 * math.exp(-0.17 * th)
            sc.append(V(sx * (1.02 + r * math.cos(th) * -sx * -1), 2.995 + r * math.sin(th), 0.47 + 0.02 * i / 29))
        tube(S, sc, lambda t: 0.032 * (1 - t) + 0.012, lambda t, a, p: lerp(CREAM, OCHRE, t), sides=7, uvmode='box')
        # brass boss + apple pair crowning each end of the reveal
        sell(mb('static', IRON), (sx * 0.875, 2.995, 0.525), (0.022, 0.022, 0.014), solid(BRASS), 0.6, 0.6, nu=8, nv=6)
        apple('static', (sx * 0.98, 3.20, 0.50), 0.05, 'red')
        apple('static', (sx * 1.06, 3.16, 0.44), 0.046, 'gold')
        for k in range(4):
            a = R.uniform(0, TAU)
            leaf('static', V(sx * 1.0, 3.2, 0.47), V(math.cos(a), 0.4, math.sin(a) * 0.6 + 0.3), 0.10, 0.03)


def build_baskets():
    basket((-1.27, 0.335, 0.43), 'red', 12, 0.3)
    basket((1.25, 0.335, 0.42), 'gold', 10, -0.5)
    for p in ((1.02, 0.38, 0.56), (1.46, 0.38, 0.58)):
        apple('static', p, 0.05, 'gold')
    apple('static', (-1.52, 0.38, 0.55), 0.05, 'red')


def soft_limit():
    # gently compress any foliage/organic overshoot back inside the contract box
    def lim(c, lo, hi, knee=0.05):
        if c > hi - knee:
            return hi - knee + knee * math.tanh((c - (hi - knee)) / knee)
        if c < lo + knee:
            return lo + knee - knee * math.tanh(((lo + knee) - c) / knee)
        return c
    for (g, mat), m in BINS.items():
        m.V = [(lim(x, -1.612, 1.612), y, lim(z, -0.572, 0.732)) for x, y, z in m.V]


# ---------------------------------------------------------------- blender object creation
def to_bl(p):
    return (p[0], -p[2], p[1])


def create_objects():
    root = bpy.data.objects.new('Orchard_Highlands_Gate', None)
    bpy.context.scene.collection.objects.link(root)
    pivot_objs = {}
    for g, p in PIVOTS.items():
        if g == 'static':
            continue
        e = bpy.data.objects.new(g, None)
        e.empty_display_size = 0.1
        e.location = to_bl(p)
        e.parent = root
        bpy.context.scene.collection.objects.link(e)
        pivot_objs[g] = e
    objs = []
    for (g, mat), m in sorted(BINS.items()):
        if not m.F:
            continue
        piv = PIVOTS[g]
        short = mat.replace('M_OH_', '')
        name = ('OH_Static_' + short) if g == 'static' else (g + '_' + short)
        verts = [to_bl((x - piv[0], y - piv[1], z - piv[2])) for x, y, z in m.V]
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], m.F)
        me.validate(clean_customdata=False)
        uvl = me.uv_layers.new(name='UVMap')
        uvd = [0.0] * (len(me.loops) * 2)
        sc = 1.0
        for pi_, poly in enumerate(me.polygons):
            uvs = m.FUV[pi_] if pi_ < len(m.FUV) else None
            li = list(poly.loop_indices)
            if uvs is not None and len(uvs) == len(li):
                for k, l in enumerate(li):
                    uvd[l * 2] = uvs[k][0]
                    uvd[l * 2 + 1] = uvs[k][1]
            else:
                nb = poly.normal  # blender space
                ax = max(range(3), key=lambda i: abs(nb[i]))
                for l in li:
                    co = me.vertices[me.loops[l].vertex_index].co
                    gx, gy, gz = co.x + piv[0], co.z + piv[1], -co.y + piv[2]
                    if ax == 0:
                        u, v = gz, gy
                    elif ax == 1:
                        u, v = gx, gy
                    else:
                        u, v = gx, gz
                    uvd[l * 2] = u * sc
                    uvd[l * 2 + 1] = v * sc
        uvl.data.foreach_set('uv', uvd)
        ca = me.color_attributes.new('Color', 'BYTE_COLOR', 'POINT')
        me.color_attributes.active_color = ca
        try:
            me.color_attributes.render_color_index = 0
        except Exception:
            pass
        for poly in me.polygons:
            poly.use_smooth = True
        try:
            me.set_sharp_from_angle(angle=math.radians(50))
        except Exception:
            pass
        me.materials.append(MATS[mat])
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        ob.parent = pivot_objs.get(g, root)
        objs.append((ob, m, g))
    bpy.context.view_layer.update()
    return root, objs


def bake_vertex_ao(objs):
    t0 = time.time()
    allv = []
    allf = []
    for ob, m, g in objs:
        mw = ob.matrix_world
        base = len(allv)
        for v in ob.data.vertices:
            allv.append(mw @ v.co)
        for p in ob.data.polygons:
            allf.append([base + i for i in p.vertices])
    bvh = BVHTree.FromPolygons(allv, allf, epsilon=0.0)
    dirs = []
    nray = 12
    ga = PI * (3 - math.sqrt(5))
    for i in range(nray):
        z = 1 - (i + 0.5) / nray
        r = math.sqrt(1 - z * z)
        dirs.append(Vector((math.cos(ga * i) * r, math.sin(ga * i) * r, max(z, 0.08))).normalized())
    for ob, m, g in objs:
        me = ob.data
        mw = ob.matrix_world
        nm = mw.to_3x3()
        glow = any(x in me.materials[0].name for x in ('Glow',))
        cols = []
        for i, v in enumerate(me.vertices):
            c = m.C[i]
            if glow:
                cols.extend((1, 1, 1, 1))
                continue
            p = mw @ v.co
            n = (nm @ v.normal).normalized()
            t = n.cross(Vector((0, 0, 1)) if abs(n.z) < 0.9 else Vector((1, 0, 0))).normalized()
            b = n.cross(t)
            occ = 0.0
            o = p + n * 0.004
            for d in dirs:
                w = t * d.x + b * d.y + n * d.z
                hit = bvh.ray_cast(o, w, 0.45)
                if hit[0] is not None:
                    occ += 1.0 - min(1.0, hit[3] / 0.45) * 0.6
            ao = 1.0 - 0.78 * occ / nray
            sun = 0.92 + 0.14 * max(0.0, n.z) + 0.04 * max(0.0, -n.y)  # blender z = godot up, -y = godot +z
            k = max(0.18, ao) * sun
            cols.extend((min(1, c[0] * k), min(1, c[1] * k), min(1, c[2] * k * (0.96 + 0.04 * ao)), 1.0))
        ca = me.color_attributes['Color']
        try:
            ca.data.foreach_set('color_srgb', cols)
        except Exception:
            ca.data.foreach_set('color', [x ** 2.2 if (i % 4) != 3 else x for i, x in enumerate(cols)])
    print('AO_BAKE %.1fs on %d verts' % (time.time() - t0, len(allv)))


# ---------------------------------------------------------------- checks / export / inspect
def checks(objs):
    bad_hole = 0
    bad_plate = 0
    mn = [1e9] * 3
    mx = [-1e9] * 3
    for ob, m, g in objs:
        mw = ob.matrix_world
        for v in ob.data.vertices:
            w = mw @ v.co
            x, y, z = w.x, w.z, -w.y
            for i, c in enumerate((x, y, z)):
                mn[i] = min(mn[i], c)
                mx[i] = max(mx[i], c)
            if abs(x) < HOLE_R - 0.004 and 0.045 < y < hole_top(x) - 0.004:
                bad_hole += 1
            if abs(x) < 0.76 and 2.90 < y < 3.09 and z > 0.5405:
                bad_plate += 1
    return dict(hole_violations=bad_hole, writing_area_violations=bad_plate,
                bounds_min=[round(c, 4) for c in mn], bounds_max=[round(c, 4) for c in mx])


def export():
    props = bpy.ops.export_scene.gltf.get_rna_type().properties.keys()
    kw = dict(filepath=GLB, export_format='GLB', export_yup=True, export_apply=True, export_texcoords=True,
              export_normals=True, export_materials='EXPORT', export_animations=False, export_cameras=False,
              export_lights=False, use_selection=False, export_extras=False, export_vertex_color='ACTIVE',
              export_all_vertex_colors=False, export_active_vertex_color_when_no_material=True,
              export_image_format='AUTO', export_tangents=False)
    kw = {k: v for k, v in kw.items() if k == 'filepath' or k in props}
    bpy.ops.export_scene.gltf(**kw)


def inspect():
    with open(GLB, 'rb') as f:
        data = f.read()
    ln = struct.unpack('<I', data[12:16])[0]
    js = json.loads(data[20:20 + ln])
    tris = 0
    has_col = 0
    prims = 0
    for me in js['meshes']:
        for p in me['primitives']:
            prims += 1
            idx = p.get('indices')
            cnt = js['accessors'][idx]['count'] if idx is not None else js['accessors'][p['attributes']['POSITION']]['count']
            tris += cnt // 3
            if 'COLOR_0' in p['attributes']:
                has_col += 1
    return dict(file_bytes=len(data), triangles=tris, primitives=prims, primitives_with_COLOR_0=has_col,
                nodes=[n.get('name') for n in js['nodes']], materials=[m['name'] for m in js['materials']],
                images=len(js.get('images', [])))


MOTIONS = [
    {"node": "Windmill_Sails", "kind": "turn", "axis": [0, 0, 1], "speed": 0.55, "amount": 1, "phase": 0, "boost": 2.4},
    {"node": "Wind_Vane", "kind": "swing", "axis": [0, 1, 0], "speed": 0.42, "amount": 0.55, "phase": 0.6, "boost": 1.2},
    {"node": "Wind_Vane", "kind": "swing", "axis": [0, 1, 0], "speed": 1.7, "amount": 0.08, "phase": 1.3},
    {"node": "Hive_L", "kind": "swing", "axis": [0, 0, 1], "speed": 1.15, "amount": 0.09, "phase": 0.0, "boost": 0.8},
    {"node": "Hive_L", "kind": "swing", "axis": [1, 0, 0], "speed": 0.83, "amount": 0.05, "phase": 1.1},
    {"node": "Hive_R", "kind": "swing", "axis": [0, 0, 1], "speed": 1.05, "amount": 0.08, "phase": 2.1, "boost": 0.8},
    {"node": "Hive_R", "kind": "swing", "axis": [1, 0, 0], "speed": 0.77, "amount": 0.05, "phase": 0.4},
    {"node": "Bees_L", "kind": "turn", "axis": [0, 1, 0], "speed": 1.3, "amount": 1, "phase": 0, "boost": 1.5},
    {"node": "Bees_L", "kind": "bob", "axis": [0, 1, 0], "speed": 3.1, "amount": 0.025, "phase": 0.0},
    {"node": "Bees_R", "kind": "turn", "axis": [0, 1, 0], "speed": -1.1, "amount": 1, "phase": 0, "boost": 1.5},
    {"node": "Bees_R", "kind": "bob", "axis": [0, 1, 0], "speed": 2.7, "amount": 0.025, "phase": 1.6},
    {"node": "Shutter_L", "kind": "open", "axis": [0, 1, 0], "speed": 1.0, "amount": -1.75, "phase": 0},
    {"node": "Shutter_R", "kind": "open", "axis": [0, 1, 0], "speed": 1.0, "amount": 1.75, "phase": 0},
    {"node": GLOW_RIM, "kind": "glow", "axis": [0, 1, 0], "speed": 0.9, "amount": 0.35, "phase": 0, "boost": 1.5},
    {"node": GLOW_WIN, "kind": "glow", "axis": [0, 1, 0], "speed": 1.6, "amount": 0.22, "phase": 0.7},
    {"node": GLOW_HIVE, "kind": "glow", "axis": [0, 1, 0], "speed": 2.3, "amount": 0.4, "phase": 1.9, "boost": 1.0},
]


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    build_textures()
    build_materials()
    build_frame()
    build_terraces()
    build_trees()
    build_mound()
    build_cottage_and_mill()
    build_sails()
    build_vane()
    hive('Hive_L', HIVE_L)
    hive('Hive_R', HIVE_R)
    build_nameplate()
    build_baskets()
    soft_limit()
    for (g, mat), m in sorted(BINS.items()):
        t = sum(len(f) - 2 for f in m.F)
        print('BIN %-16s %-28s tris=%d' % (g, mat, t))
    root, objs = create_objects()
    bake_vertex_ao(objs)
    chk = checks(objs)
    print('CHECKS', chk)
    export()
    info = inspect()
    info.update(chk)
    info['build_seconds'] = round(time.time() - T0, 1)
    with open(os.path.join(OUT, 'orchard_highlands.json'), 'w') as f:
        json.dump(MOTIONS, f, indent=1)
    with open(os.path.join(OUT, 'metrics.json'), 'w') as f:
        json.dump(info, f, indent=1)
    print('METRICS', json.dumps({k: v for k, v in info.items() if k != 'nodes'}))
    print('NODES', info['nodes'])


main()
