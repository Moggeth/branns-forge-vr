# Brann's Forge VR - hero gateway "mushroom_glade" (fairy ring at midnight)
# Deterministic Blender 4.5 build script. Run:
#   blender -b -t 2 --factory-startup --python-exit-code 1 -P src/build_mushroom_glade.py
# Authoring is done in GODOT coordinates (X right, Y up, +Z toward viewer, metres).
# Conversion to Blender happens only when meshes are created: (x, y, z)_godot -> (x, -z, y)_blender.
import bpy, math, os, json, random
import numpy as np
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "output")
os.makedirs(OUT, exist_ok=True)
GLB = os.path.join(OUT, "mushroom_glade.glb")
JSN = os.path.join(OUT, "mushroom_glade.json")

RNG = random.Random(1213)
PI = math.pi
TAU = 2 * PI

# ----------------------------------------------------------------- materials (names)
CAP = "M_Mulberry_Velvet_Cap"
GILL = "M_Peach_Gill_Glow"
STEM = "M_Ivory_Stem"
ROOT_M = "M_Mossy_Root"
DEW = "M_Dew_Spot_Glow"
GLASS = "M_Glass_Bell"
WIN = "M_Fairy_Window_Glow"
WING = "M_Moth_Wing_Glow"
MBODY = "M_Moth_Body"
RIM = "M_Rim_Mycelium_Glow"
PLATE = "M_Plum_Nameplate"
SPORE = "M_Spore_Glow"
NO_AO = {GILL, DEW, GLASS, WIN, WING, RIM, SPORE}


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def lerp(a, b, t):
    return a + (b - a) * t


def lerpc(c1, c2, t):
    return tuple(lerp(c1[i], c2[i], t) for i in range(3))


def smooth(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def snoise(p, s=1.0):
    x, y, z = p.x * s, p.y * s, p.z * s
    return (math.sin(x * 1.7 + math.sin(y * 2.3 + 0.5) * 1.3 + z * 0.7) * 0.5
            + math.sin(y * 1.9 - z * 2.1 + math.sin(x * 1.1) * 1.7) * 0.3
            + math.sin(z * 2.9 + x * 1.3 - y * 0.9 + 1.7) * 0.2)


def cmul(c, k):
    return tuple(clamp(ci * k) for ci in c)


# ----------------------------------------------------------------- geometry buffers
class Geo:
    def __init__(s):
        s.v, s.f, s.uv, s.c = [], [], [], []

    def vert(s, p, uv=(0, 0), c=(1, 1, 1)):
        s.v.append(V(p))
        s.uv.append(uv)
        s.c.append(c)
        return len(s.v) - 1

    def grid(s, rows, flip=False):
        idx = [[s.vert(*x) for x in row] for row in rows]
        for i in range(len(idx) - 1):
            a, b = idx[i], idx[i + 1]
            for j in range(len(a) - 1):
                q = (a[j], b[j], b[j + 1], a[j + 1])
                s.f.append(q[::-1] if flip else q)
        return idx

    def fan(s, cidx, ring, rev=False):
        for j in range(len(ring) - 1):
            t = (cidx, ring[j], ring[j + 1])
            s.f.append(t[::-1] if rev else t)


class Part:
    def __init__(s, name, pivot, parent):
        s.name, s.pivot, s.parent = name, V(pivot), parent
        s.buckets = {}
        s.motions = []

    def g(s, m):
        return s.buckets.setdefault(m, Geo())


PARTS = {}
ORDER = []


def part(name, pivot=(0, 0, 0), parent=None):
    if name not in PARTS:
        PARTS[name] = Part(name, pivot, parent)
        ORDER.append(name)
    return PARTS[name]


def spline(ctrl, n):
    P = [V(c) for c in ctrl]
    P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    segs = len(ctrl) - 1
    out = []
    for k in range(n):
        t = k / (n - 1) * segs
        i = min(int(t), segs - 1)
        u = t - i
        p0, p1, p2, p3 = P[i], P[i + 1], P[i + 2], P[i + 3]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u
                          + (-p0 + 3 * p1 - 3 * p2 + p3) * u * u * u))
    return out


def frames(pts, closed=False):
    n = len(pts)
    T = []
    for i in range(n):
        if closed:
            d = pts[(i + 1) % (n - 1)] - pts[(i - 1) % (n - 1)] if i not in (0, n - 1) else pts[1] - pts[n - 2]
        else:
            d = pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]
        T.append(d.normalized())
    up = V((0, 1, 0)) if abs(T[0].y) < 0.9 else V((1, 0, 0))
    N = (up - T[0] * up.dot(T[0])).normalized()
    Ns = []
    for i in range(n):
        N = N - T[i] * N.dot(T[i])
        if N.length < 1e-7:
            N = T[i].orthogonal()
        N.normalize()
        Ns.append(N.copy())
    Bs = [T[i].cross(Ns[i]) for i in range(n)]
    return T, Ns, Bs


def tube(g, pts, radius, sides=8, col=None, vscale=1.0, cap0=False, cap1=False, closed=False, uoff=0.0):
    T, N, B = frames(pts, closed)
    rows = []
    L = 0.0
    n = len(pts)
    for i, p in enumerate(pts):
        if i > 0:
            L += (pts[i] - pts[i - 1]).length
        t = i / (n - 1)
        r = radius(t) if callable(radius) else radius
        row = []
        for j in range(sides + 1):
            a = TAU * j / sides
            d = N[i] * math.cos(a) + B[i] * math.sin(a)
            q = p + d * r
            c = col(q, d, t) if col else (1, 1, 1)
            row.append((q, (j / sides + uoff, L * vscale), c))
        rows.append(row)
    idx = g.grid(rows, flip=True)
    if cap0:
        c = g.vert(pts[0], (0.5, 0), rows[0][0][2])
        g.fan(c, idx[0], rev=True)
    if cap1:
        c = g.vert(pts[-1], (0.5, L * vscale), rows[-1][0][2])
        g.fan(c, idx[-1], rev=False)
    return idx


def lathe(g, prof, sides, center, rot, warp=None, col=None, vs=None, flip=False):
    rows = []
    L = 0.0
    for i, (r, y) in enumerate(prof):
        if i > 0:
            L += math.hypot(r - prof[i - 1][0], y - prof[i - 1][1])
        row = []
        for j in range(sides + 1):
            a = TAU * j / sides
            lp = warp(r, y, a) if warp else V((r * math.sin(a), y, r * math.cos(a)))
            wp = center + rot @ lp
            c = col(lp, r, y, a, i) if col else (1, 1, 1)
            row.append((wp, (j / sides, (vs[i] if vs else L)), c))
        rows.append(row)
    return g.grid(rows, flip)


def sphere(g, c, r, col=(1, 1, 1), sides=6, rings=4, sy=1.0):
    prof = [(r * math.sin(PI * k / rings), r * sy * math.cos(PI * k / rings)) for k in range(rings + 1)]
    lathe(g, prof, sides, V(c), Matrix.Identity(3), col=lambda *a: col)


def dome(g, p, n, s, h, col=(1, 1, 1), sides=6):
    n = n.normalized()
    t1 = n.orthogonal().normalized()
    t2 = n.cross(t1)
    ring0, ring1 = [], []
    for j in range(sides + 1):
        a = TAU * j / sides
        d = t1 * math.cos(a) + t2 * math.sin(a)
        ring0.append(g.vert(p + d * s - n * 0.004, (j / sides, 0), col))
        ring1.append(g.vert(p + d * s * 0.62 + n * h * 0.62, (j / sides, 0.6), col))
    apex = g.vert(p + n * h, (0.5, 1), col)
    # ordering t1 -> t2 is CCW around n, rows ring0 -> ring1 move toward apex
    for j in range(sides):
        g.f.append((ring0[j], ring0[j + 1], ring1[j + 1], ring1[j]))
        g.f.append((ring1[j], ring1[j + 1], apex))


# ----------------------------------------------------------------- portal contour
HR = 0.84
SPRING = 1.94
L_SIDE = SPRING
L_ARC = PI * HR
L_TOT = 2 * L_SIDE + L_ARC


def hole_pn(s):
    """s = arc length (m) along hole edge from bottom-left, may slightly exceed [0, L_TOT]."""
    if s < L_SIDE:
        return V((-HR, s, 0)), V((-1, 0, 0))
    if s < L_SIDE + L_ARC:
        ph = PI - (s - L_SIDE) / HR
        return V((HR * math.cos(ph), SPRING + HR * math.sin(ph), 0)), V((math.cos(ph), math.sin(ph), 0))
    return V((HR, L_TOT - s, 0)), V((1, 0, 0))


def contour_samples(n, ext=0.02):
    return [lerp(-ext, L_TOT + ext, k / (n - 1)) for k in range(n)]


def inside_hole(x, y, m=0.0):
    if y < SPRING:
        return abs(x) < HR + m
    return math.hypot(x, y - SPRING) < HR + m


# ----------------------------------------------------------------- colour helpers
IVORY = (0.97, 0.90, 0.78)
IVORY_BLUSH = (1.0, 0.84, 0.76)
EARTH = (0.55, 0.52, 0.36)
BARK = (0.66, 0.45, 0.32)
MOSS = (0.38, 0.66, 0.24)
MOSS_DK = (0.24, 0.42, 0.18)


def stem_col(base_t=0.12, top_t=0.85):
    def f(q, d, t):
        c = IVORY
        c = lerpc(c, IVORY_BLUSH, smooth((t - top_t) / (1 - top_t + 1e-6)))
        if base_t > 0:
            c = lerpc(c, EARTH, (1 - smooth(t / base_t)) * 0.8)
        k = 0.93 + 0.07 * snoise(q, 7.0)
        return cmul(c, k)
    return f


def root_col(q, d, t=0.0):
    m = d.y * 0.75 + snoise(q, 5.0) * 0.45 + 0.05 - max(0, q.y - 1.2) * 0.25
    m = smooth((m + 0.05) / 0.5)
    c = lerpc(BARK, lerpc(MOSS, MOSS_DK, 0.5 + 0.5 * snoise(q, 11.0)), m)
    return cmul(c, 0.92 + 0.08 * snoise(q, 17.0))


# ----------------------------------------------------------------- mushroom caps
TOP_RR = [0, .07, .15, .24, .34, .45, .56, .67, .77, .86, .93, .98]
LIP = [(1.015, -0.04), (1.03, -0.10), (1.015, -0.155), (0.98, -0.185)]
UND_RR = [.92, .82, .70, .56, .42, .28, .16, .10]


def top_y(rr):
    return max(0.0, math.cos(min(rr, 1.0) * PI / 2)) ** 0.75


def under_y(rr):
    return -0.19 + (0.98 - rr) * 0.13


CAP_PROFILE = [(r, top_y(r)) for r in TOP_RR] + LIP + [(r, under_y(r)) for r in UND_RR]
N_TOP = len(TOP_RR)
TOP_LO = [0, .15, .34, .56, .77, .93]
LIP_LO = [(1.03, -0.10), (0.98, -0.185)]
UND_LO = [.82, .56, .28, .10]
CAP_PROFILE_LO = [(r, top_y(r)) for r in TOP_LO] + LIP_LO + [(r, under_y(r)) for r in UND_LO]


def make_cap(p, center, rot, R, H, ell=(1, 1), lobes=(), droop=None, hue=None, ngill=48,
             nspots=20, sides=40, spot_scale=1.0, ripple=0.035, seed=0):
    rng = random.Random(seed)
    center = V(center)

    def rho(a):
        e = 1 / math.sqrt((math.sin(a) / ell[0]) ** 2 + (math.cos(a) / ell[1]) ** 2)
        return e * (1 + sum(am * math.sin(k * a + ph) for k, am, ph in lobes))

    def warp(rr, y, a):
        rad = rr * R * rho(a)
        yy = y * H + (droop(a) if droop else 0) * rr * rr + ripple * H * math.sin(7 * a + 1.3) * rr ** 4
        return V((rad * math.sin(a), yy, rad * math.cos(a)))

    lo = R < 0.3
    prof = CAP_PROFILE_LO if lo else CAP_PROFILE
    ntop = len(TOP_LO) if lo else N_TOP
    nlip = len(LIP_LO) if lo else len(LIP)

    def col(lp, rr, y, a, i):
        n = snoise(lp, 9.0) * 0.06
        if i < ntop:
            t = rr
            c = lerpc(hue['c'], hue['m'], smooth(t / 0.55))
            c = lerpc(c, hue['r'], smooth((t - 0.5) / 0.45))
        elif i < ntop + nlip:
            c = lerpc(hue['r'], hue['e'], 0.8 if i < ntop + 2 else 0.5)
        else:
            c = lerpc(hue['u'], hue['r'], smooth((rr - 0.6) / 0.4) * 0.5)
        return cmul(c, 1 + n)

    lathe(p.g(CAP), prof, sides, center, rot, warp=warp, col=col)
    # gill fans
    gg = p.g(GILL)
    for k in range(ngill):
        a = TAU * (k + 0.5) / ngill + rng.uniform(-0.015, 0.015)
        rr0 = 0.15 if k % 2 == 0 else (0.5 if k % 4 == 1 else 0.68)
        rows = []
        m = 6 if not lo else 4
        for s in range(m + 1):
            rr = lerp(rr0, 0.95, s / m)
            u = (rr - rr0) / (0.95 - rr0)
            topp = warp(rr, under_y(rr) + 0.02, a)
            depth = H * 0.20 * math.sin(PI * min(u, 0.999)) ** 0.6 + 0.004
            tang = V((math.cos(a), 0, -math.sin(a))) * (0.010 * R * math.sin(rr * 17 + k))
            bot = topp + V((0, -depth, 0)) + tang
            rows.append([(center + rot @ topp, (rr, 0.0), (1, 1, 1)),
                         (center + rot @ bot, (rr, 1.0), (1, 1, 1))])
        gg.grid(rows)
    # luminous dew spots on the velvet
    dg = p.g(DEW)
    for k in range(nspots):
        rr = math.sqrt(rng.uniform(0.004, 0.78))
        a = rng.uniform(0, TAU)
        y0 = top_y(rr) + 0.01
        pc = warp(rr, y0, a)
        pr = warp(rr + 0.01, top_y(rr + 0.01), a) - warp(rr - 0.01, top_y(max(rr - 0.01, 0)), a)
        pa = warp(rr, y0, a + 0.02) - warp(rr, y0, a - 0.02)
        nrm = pa.cross(pr)
        if nrm.y < 0:
            nrm = -nrm
        s = rng.uniform(0.010, 0.032) * spot_scale * (1.3 - 0.5 * rr)
        dome(dg, center + rot @ pc, rot @ nrm, s, s * 0.55)
    return warp


# ----------------------------------------------------------------- textures (numpy, deterministic)
def fbm(n, beta, seed, ax=1.0, ay=1.0):
    rng = np.random.default_rng(seed)
    w = rng.standard_normal((n, n))
    F = np.fft.fft2(w)
    fx = np.fft.fftfreq(n)[None, :] * n
    fy = np.fft.fftfreq(n)[:, None] * n
    k = np.sqrt((fx * ax) ** 2 + (fy * ay) ** 2)
    k[0, 0] = 1.0
    F = F * k ** (-beta / 2.0)
    F[0, 0] = 0
    r = np.real(np.fft.ifft2(F))
    r = (r - r.min()) / (r.max() - r.min() + 1e-9)
    return r


def ramp(c0, c1, t):
    c0 = np.array(c0)[None, None, :]
    c1 = np.array(c1)[None, None, :]
    return c0 + (c1 - c0) * t[..., None]


def normal_from_h(h, strength):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5 * strength
    n = np.stack([-dx, -dy, np.ones_like(h)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return n * 0.5 + 0.5


def mk_img(name, arr, noncolor=False):
    h, w = arr.shape[:2]
    img = bpy.data.images.new(name, w, h, alpha=False)
    rgba = np.ones((h, w, 4), np.float32)
    rgba[..., :3] = np.clip(arr[..., :3], 0, 1)
    img.pixels.foreach_set(rgba.ravel())
    if noncolor:
        img.colorspace_settings.name = 'Non-Color'
    img.file_format = 'PNG'
    try:
        img.pack()
    except Exception as e:
        print("pack failed", name, e)
    return img


def build_textures():
    T = {}
    n = 512
    m1, st, fine = fbm(n, 3.0, 1), fbm(n, 2.2, 2, 1, 7), fbm(n, 1.4, 3)
    val = 0.45 * m1 + 0.4 * st + 0.15 * fine
    T['cap_a'] = mk_img("T_Cap_Velvet_Albedo", ramp((0.60, 0.48, 0.66), (0.93, 0.85, 0.95), val))
    T['cap_n'] = mk_img("T_Cap_Velvet_Normal", normal_from_h(0.6 * st + 0.3 * fine + 0.1 * m1, 6.0), True)
    s1, s2 = fbm(n, 2.0, 4, 1, 9), fbm(n, 2.8, 5)
    val = 0.65 * s1 + 0.35 * s2
    T['stem_a'] = mk_img("T_Ivory_Stem_Albedo", ramp((0.80, 0.71, 0.60), (1.0, 0.95, 0.86), val))
    T['stem_n'] = mk_img("T_Ivory_Stem_Normal", normal_from_h(s1 * 0.8 + s2 * 0.2, 7.0), True)
    r1, r2 = fbm(n, 2.3, 6, 1, 6), fbm(n, 3.0, 7)
    val = 0.6 * r1 + 0.4 * r2
    T['root_a'] = mk_img("T_Mossy_Root_Albedo", ramp((0.42, 0.34, 0.27), (0.86, 0.78, 0.66), val ** 1.2))
    T['root_n'] = mk_img("T_Mossy_Root_Normal", normal_from_h(r1 * 0.7 + r2 * 0.3, 9.0), True)
    n2 = 256
    yy, xx = np.mgrid[0:n2, 0:n2] / (n2 - 1.0)
    lines = fbm(n2, 1.8, 8, 9, 1)
    gv = (1 - yy)  # v=0 -> cap side (row 0 bottom), so edges (v=1) at top rows
    g = ramp((1.0, 0.74, 0.52), (0.70, 0.27, 0.24), gv ** 0.8) * (0.82 + 0.18 * lines)[..., None]
    T['gill'] = mk_img("T_Peach_Gill_Fan", g)
    # moth wing: u = span (x), v = chord (y)
    u, v = xx, yy
    base = ramp((0.03, 0.10, 0.42), (0.28, 0.72, 1.0), np.clip(u ** 0.8, 0, 1))
    d = np.sqrt((u - 0.62) ** 2 + (v - 0.42) ** 2)
    ring = np.exp(-((d - 0.11) / 0.03) ** 2)
    eye = np.exp(-(d / 0.045) ** 2)
    ang = np.arctan2(v - 0.5, u + 0.05)
    veins = np.clip(np.abs(np.sin(ang * 11)) ** 18, 0, 1) * (u > 0.08)
    edge = np.clip((u - 0.9) / 0.1, 0, 1)
    w = base * (1 - 0.45 * veins)[..., None]
    w = w + ring[..., None] * np.array([0.6, 0.85, 0.75]) - eye[..., None] * np.array([0.1, 0.3, 0.5])
    w = w * (1 - 0.6 * edge)[..., None] + edge[..., None] * np.array([0.05, 0.12, 0.35])
    T['wing'] = mk_img("T_Moth_Wing", w)
    gr = fbm(n2, 2.6, 9)
    rings = 0.5 + 0.5 * np.sin((xx * 2.0 + gr * 3.0) * TAU * 2.5)
    T['plate'] = mk_img("T_Plum_Nameplate_Wood", ramp((0.10, 0.04, 0.075), (0.21, 0.10, 0.15), rings * 0.7 + gr * 0.3))
    sm = fbm(64, 2.0, 10)
    T['flat'] = mk_img("T_Soft_Glow_Flat", ramp((0.88, 0.88, 0.88), (1.0, 1.0, 1.0), sm))
    T['glass'] = mk_img("T_Glass_Bell_Tint", ramp((0.62, 0.92, 0.90), (0.85, 1.0, 0.97), sm))
    T['mbody'] = mk_img("T_Moth_Body_Fur", ramp((0.05, 0.07, 0.20), (0.20, 0.26, 0.48), fbm(64, 1.5, 11)))
    return T


MATS = {}


def make_mat(name, img, normal=None, rough=0.6, emis=None, emis_img=False, estr=0.0,
             alpha=1.0, double=False, sheen=0.0, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = img
    vc = nt.nodes.new('ShaderNodeVertexColor')
    vc.layer_name = "Col"
    mix = nt.nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    mix.blend_type = 'MULTIPLY'
    mix.inputs['Factor'].default_value = 1.0
    nt.links.new(tex.outputs['Color'], mix.inputs[6])
    nt.links.new(vc.outputs['Color'], mix.inputs[7])
    nt.links.new(mix.outputs[2], p.inputs['Base Color'])
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    if normal is not None:
        nt2 = nt.nodes.new('ShaderNodeTexImage')
        nt2.image = normal
        nm = nt.nodes.new('ShaderNodeNormalMap')
        nm.inputs['Strength'].default_value = 1.0
        nt.links.new(nt2.outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], p.inputs['Normal'])
    if emis is not None:
        if emis_img:
            nt.links.new(tex.outputs['Color'], p.inputs['Emission Color'])
        else:
            p.inputs['Emission Color'].default_value = (*emis, 1.0)
        p.inputs['Emission Strength'].default_value = estr
    if sheen > 0:
        try:
            p.inputs['Sheen Weight'].default_value = sheen
            p.inputs['Sheen Tint'].default_value = (0.95, 0.75, 1.0, 1.0)
            p.inputs['Sheen Roughness'].default_value = 0.45
        except Exception:
            pass
    if alpha < 1.0:
        p.inputs['Alpha'].default_value = alpha
        for attr, val in (("blend_method", 'BLEND'), ("surface_render_method", 'BLENDED')):
            try:
                setattr(m, attr, val)
            except Exception:
                pass
    m.use_backface_culling = not double
    MATS[name] = m
    return m


def build_materials(T):
    make_mat(CAP, T['cap_a'], T['cap_n'], rough=0.72, sheen=0.7)
    make_mat(GILL, T['gill'], rough=0.55, emis=(1, 1, 1), emis_img=True, estr=2.2, double=True)
    make_mat(STEM, T['stem_a'], T['stem_n'], rough=0.62)
    make_mat(ROOT_M, T['root_a'], T['root_n'], rough=0.85)
    make_mat(DEW, T['flat'], rough=0.15, emis=(0.55, 1.0, 0.86), estr=3.2)
    make_mat(GLASS, T['glass'], rough=0.06, emis=(0.18, 0.62, 0.66), estr=1.4, alpha=0.42, double=True)
    make_mat(WIN, T['flat'], rough=0.4, emis=(1.0, 0.58, 0.20), estr=4.0)
    make_mat(WING, T['wing'], rough=0.5, emis=(1, 1, 1), emis_img=True, estr=3.0, double=True)
    make_mat(MBODY, T['mbody'], rough=0.8, sheen=0.5)
    make_mat(RIM, T['flat'], rough=0.3, emis=(0.36, 0.95, 0.98), estr=2.6)
    make_mat(PLATE, T['plate'], rough=0.55)
    make_mat(SPORE, T['flat'], rough=0.3, emis=(0.75, 0.95, 1.0), estr=4.5)


# =================================================================== BUILD SCENE
S = part("Glade_Static")

# ---------- 1. grown reveal lining (exactly hugs portal hole at z=0)
LP = [(0.30, -0.28), (0.12, -0.30), (0.04, -0.29), (0.0, -0.25), (0.0, -0.12), (0.0, 0.0), (0.0, 0.12),
      (0.0, 0.25), (0.04, 0.29), (0.12, 0.30), (0.30, 0.28), (0.37, 0.15), (0.39, 0.0), (0.37, -0.15),
      (0.30, -0.28)]
svals = contour_samples(112)
rows = []
for i, (o, z) in enumerate(LP):
    row = []
    for s in svals:
        bp, n = hole_pn(s)
        oo = o * (1 + 0.16 * math.sin(s * 2.3 + 0.7) + 0.08 * math.sin(s * 6.1)) if o > 0.05 else o
        q = bp + n * oo + V((0, 0, z * (1 + 0.06 * math.sin(s * 3.1)) if o > 0.05 else z))
        d = (n * (1 if o > 0.2 else -0.2) + V((0, 0, z))).normalized()
        row.append((q, (i / len(LP) * 1.6, s * 0.9), root_col(q, d)))
    rows.append(row)
S.g(ROOT_M).grid(rows, flip=True)

# ---------- 2. luminous contoured mycelium trim on the inner rim (front + back)
for zz, nm in ((0.285, 0), (-0.285, 1)):
    sv = contour_samples(118, 0.0)
    rad = lambda t: 0.020 + 0.012 * max(0.0, math.sin(t * TAU * 27)) ** 6
    pts = []
    for k, s in enumerate(sv):
        t = k / (len(sv) - 1)
        bp, n = hole_pn(s)
        pts.append(bp + n * (rad(t) + 0.004) + V((0, 0, zz)))
    tube(S.g(RIM), pts, rad, sides=5)

# ---------- 3. braided root / mycelium cords wrapping the arch
for i in range(3):
    ph = TAU * i / 3
    sv = contour_samples(108, 0.0)
    pts, rr = [], []
    for k, s in enumerate(sv):
        t = k / (len(sv) - 1)
        bp, n = hole_pn(s)
        sp = t * TAU * 6.5 + ph
        end = max(1 - smooth(t / 0.06), 1 - smooth((1 - t) / 0.06))
        off = 0.30 + 0.06 * math.cos(sp) + end * 0.12
        z = 0.22 * math.sin(sp) * (1 - 0.3 * end)
        q = bp + n * off + V((0, 0, z))
        if k == 0 or k == len(sv) - 1:
            q.y = -0.02
        pts.append(q)
    rad = (lambda ii: (lambda t: 0.082 + 0.014 * math.sin(t * TAU * 3 + ii)
                       + 0.06 * max(1 - smooth(t / 0.07), 1 - smooth((1 - t) / 0.07))))(i)
    if i == 1:
        tube(S.g(ROOT_M), pts, rad, sides=7, col=root_col, vscale=0.8)
    else:
        tube(S.g(STEM), pts, rad, sides=7, col=stem_col(0.08, 0.99), vscale=0.8)

# ---------- 4. main bending ivory stem (left) + frilled annulus skirt
STEM_CTRL = [(-1.20, -0.02, -0.06), (-1.25, 0.7, 0.0), (-1.22, 1.5, 0.03), (-1.12, 2.3, 0.0),
             (-0.88, 2.95, -0.06), (-0.52, 3.38, -0.06), (-0.20, 3.60, 0.0)]
mpts = spline(STEM_CTRL, 60)
mrad = lambda t: (0.135 + 0.17 * math.exp(-(t / 0.05) ** 2) + 0.05 * math.exp(-((t - 0.07) / 0.05) ** 2)
                  - 0.02 * smooth((t - 0.3) / 0.5) + 0.07 * smooth((t - 0.9) / 0.1) + 0.006 * math.sin(t * 47))
tube(S.g(STEM), mpts, mrad, sides=14, col=stem_col(0.08, 0.82), vscale=0.7, cap0=True)
ki = int(0.55 * 59)
T_, N_, B_ = frames(mpts)
skirt_rot = T_[ki].to_track_quat('Y', 'Z').to_matrix()
SK = [(0.12, 0.03), (0.17, 0.0), (0.23, -0.05), (0.27, -0.12), (0.265, -0.145), (0.245, -0.13),
      (0.20, -0.07), (0.15, -0.025), (0.12, -0.01)]


def skirt_warp(r, y, a):
    f = smooth((r - 0.15) / 0.12)
    rr = r * (1 + 0.09 * f * math.sin(9 * a + 0.4))
    return V((rr * math.sin(a), y + 0.025 * f * math.sin(9 * a + 1.9), rr * math.cos(a)))


lathe(S.g(STEM), SK, 36, mpts[ki], skirt_rot, warp=skirt_warp,
      col=lambda lp, r, y, a, i: cmul(IVORY_BLUSH, 0.9 + 0.1 * math.sin(9 * a)))
CROWN_PIVOT = mpts[-1].copy()

# ---------- 5. CROWN: giant asymmetric velvet canopy (articulated)
CR = part("Crown_Cap", pivot=CROWN_PIVOT)
crown_center = CROWN_PIVOT + V((0.05, 0.035, 0.06))
crown_rot = (Matrix.Rotation(0.07, 3, 'Z') @ Matrix.Rotation(-0.10, 3, 'X'))
make_cap(CR, crown_center, crown_rot, R=1.34, H=0.64, ell=(1.0, 0.43),
         lobes=((3, 0.04, 0.5), (5, 0.03, 1.9), (8, 0.015, 0.2)),
         droop=lambda a: -0.20 * max(0.0, -math.sin(a)) ** 1.5 - 0.04 * max(0.0, -math.cos(a)),
         hue=dict(c=(0.40, 0.09, 0.29), m=(0.55, 0.17, 0.45), r=(0.66, 0.38, 0.82),
                  u=(0.38, 0.15, 0.30), e=(0.80, 0.56, 0.88)),
         ngill=96, nspots=62, sides=60, spot_scale=1.5, seed=11)

# ---------- 6. right cluster: two static caps on bending stems
R1_CTRL = [(1.25, -0.02, -0.26), (1.30, 0.8, -0.22), (1.22, 1.6, -0.12), (1.13, 2.3, -0.02)]
r1 = spline(R1_CTRL, 36)
tube(S.g(STEM), r1, lambda t: 0.085 + 0.09 * math.exp(-(t / 0.06) ** 2) - 0.015 * t + 0.03 * smooth((t - 0.9) / 0.1),
     sides=12, col=stem_col(0.1, 0.8), vscale=0.7)
make_cap(S, r1[-1] + V((0.0, 0.03, 0.0)), Matrix.Rotation(-0.24, 3, 'Z') @ Matrix.Rotation(-0.12, 3, 'X'),
         R=0.37, H=0.23, ell=(1.0, 0.82), lobes=((4, 0.05, 0.3), (7, 0.03, 1.0)),
         hue=dict(c=(0.34, 0.12, 0.42), m=(0.46, 0.22, 0.62), r=(0.62, 0.44, 0.88),
                  u=(0.34, 0.16, 0.34), e=(0.82, 0.66, 0.96)), ngill=40, nspots=14, sides=30, seed=21)
R2_CTRL = [(1.42, -0.02, 0.08), (1.45, 0.6, 0.05), (1.40, 1.2, 0.04), (1.40, 1.55, 0.06)]
r2 = spline(R2_CTRL, 22)
tube(S.g(STEM), r2, lambda t: 0.06 + 0.06 * math.exp(-(t / 0.07) ** 2) + 0.02 * smooth((t - 0.88) / 0.12),
     sides=10, col=stem_col(0.12, 0.8), vscale=0.7)
make_cap(S, r2[-1] + V((0.0, 0.02, 0.0)), Matrix.Rotation(-0.30, 3, 'Z'),
         R=0.19, H=0.13, ell=(1.0, 0.9), lobes=((5, 0.05, 0.7),),
         hue=dict(c=(0.48, 0.12, 0.36), m=(0.60, 0.22, 0.52), r=(0.70, 0.42, 0.84),
                  u=(0.40, 0.16, 0.32), e=(0.84, 0.62, 0.92)), ngill=30, nspots=8, sides=28, seed=22)
# little left-base cluster (static)
LB_CTRL = [(-1.42, -0.02, -0.30), (-1.45, 0.25, -0.32), (-1.46, 0.48, -0.30)]
lb = spline(LB_CTRL, 10)
tube(S.g(STEM), lb, lambda t: 0.05 + 0.03 * math.exp(-(t / 0.15) ** 2), sides=8, col=stem_col(0.2, 0.8))
make_cap(S, lb[-1] + V((0, 0.01, 0)), Matrix.Rotation(0.25, 3, 'Z'), R=0.15, H=0.10, lobes=((5, 0.05, 0.2),),
         hue=dict(c=(0.42, 0.10, 0.34), m=(0.56, 0.18, 0.50), r=(0.68, 0.40, 0.84),
                  u=(0.38, 0.16, 0.32), e=(0.84, 0.62, 0.92)), ngill=24, nspots=6, sides=24, seed=23)


# ---------- 7. caps that lift and unfurl when greeted (articulated)
def lift_cap(name, ctrl, R, H, droop_a, stem_r, hue, seed):
    pts = spline(ctrl, 16)
    tube(S.g(STEM), pts, lambda t: stem_r * (1.0 + 0.8 * math.exp(-(t / 0.12) ** 2)) + 0.01 * smooth((t - 0.85) / 0.15),
         sides=9, col=stem_col(0.15, 0.75))
    top = pts[-1]
    P = part(name, pivot=top)
    rot = Matrix.Rotation(droop_a, 3, 'X')
    make_cap(P, top + rot @ V((0, 0.08 * H, 0)), rot, R=R, H=H, lobes=((5, 0.05, seed * 0.3), (3, 0.03, 1.0)),
             hue=hue, ngill=28, nspots=7, sides=28, seed=seed)
    return P


PINK = dict(c=(0.55, 0.12, 0.34), m=(0.66, 0.22, 0.50), r=(0.76, 0.44, 0.84), u=(0.42, 0.16, 0.32), e=(0.88, 0.66, 0.94))
LIFT = [
    ("Cap_Lift_A", [(1.06, -0.02, 0.16), (1.10, 0.6, 0.20), (1.08, 1.05, 0.28), (1.12, 1.28, 0.32)], 0.19, 0.12, 0.62, 0.03, 31),
    ("Cap_Lift_B", [(-1.02, -0.02, 0.42), (-1.06, 0.35, 0.46), (-1.10, 0.62, 0.50)], 0.16, 0.10, 0.55, 0.028, 32),
    ("Cap_Lift_C", [(-1.18, 1.45, 0.08), (-1.28, 1.58, 0.25), (-1.36, 1.74, 0.38)], 0.15, 0.10, 0.6, 0.025, 33),
]
for nm_, ctrl, R_, H_, da, sr, sd in LIFT:
    P = lift_cap(nm_, ctrl, R_, H_, da, sr, PINK, sd)
    P.motions += [
        dict(kind="open", axis=[-1, 0, 0], speed=2.2, amount=round(da, 3), phase=0.0),
        dict(kind="slide", axis=[0, 1, 0], speed=2.2, amount=0.09, phase=0.0),
        dict(kind="swing", axis=[0, 0, 1], speed=1.1 + sd * 0.02, amount=0.05, phase=sd * 0.7, boost=0.8),
    ]

# ---------- 8. curled mossy roots at the feet (fiddlehead curls)
ROOTS = [((-1.00, 0.25), (-0.25, 1.0), 0.28, 0.07, 0.075), ((-1.22, -0.18), (-0.35, -1.0), 0.20, 0.06, 0.07),
         ((-1.30, 0.06), (-1.0, 0.25), 0.10, 0.05, 0.06), ((1.02, -0.26), (0.3, -1.0), 0.18, 0.06, 0.07),
         ((1.36, -0.05), (1.0, -0.35), 0.06, 0.045, 0.055), ((0.96, 0.30), (0.05, 1.0), 0.22, 0.06, 0.06),
         ((-0.98, -0.28), (0.1, -1.0), 0.16, 0.05, 0.055)]
for (sx, sz), (dx, dz), length, Rc, r0 in ROOTS:
    d = V((dx, 0, dz)).normalized()
    up = V((0, 1, 0))
    start = V((sx, 0, sz))
    pts = []
    nrun = 10
    for k in range(nrun):
        t = k / (nrun - 1)
        p = start + d * (length * t)
        p.y = r0 * 0.8 * (1 - t) + 0.03 * t + 0.02 * math.sin(t * 5)
        pts.append(p)
    end = pts[-1]
    ctr = end + up * Rc
    ncurl = 20
    for k in range(1, ncurl):
        t = k / (ncurl - 1)
        th = -PI / 2 + t * TAU * 1.15
        rc = Rc * (1 - 0.72 * t)
        pts.append(ctr + (d * math.cos(th) + up * math.sin(th)) * rc + d * (Rc * 0.0))
    nt = len(pts)
    tube(S.g(ROOT_M), pts, lambda t, r0=r0: r0 * (1 - 0.82 * smooth(t)) + 0.006, sides=7, col=root_col,
         vscale=1.5, cap1=True)

# ---------- 9. fairy home among the roots (right front)
FH = V((1.22, 0.0, 0.36))
BODY = [(0.0, 0.40), (0.09, 0.40), (0.125, 0.375), (0.14, 0.31), (0.145, 0.22), (0.155, 0.12), (0.175, 0.04),
        (0.20, 0.0), (0.20, -0.02)]
lathe(S.g(STEM), BODY, 16, FH, Matrix.Identity(3),
      col=lambda lp, r, y, a, i: lerpc(cmul(IVORY_BLUSH, 0.95 + 0.05 * snoise(lp, 30)), EARTH, 1 - smooth(y / 0.12)))


def body_r(y):
    for i in range(len(BODY) - 1):
        (r0, y0), (r1_, y1) = BODY[i], BODY[i + 1]
        if y1 <= y <= y0:
            return lerp(r0, r1_, (y0 - y) / (y0 - y1 + 1e-9))
    return 0.15


# door (arched, dark plum wood)
rows = []
for m in range(7):
    fy = m / 6
    row = []
    for k in range(7):
        a = lerp(-0.34, 0.34, k / 6)
        ytop = 0.15 + 0.065 * math.sqrt(max(0, 1 - (a / 0.34) ** 2))
        y = lerp(0.005, ytop, fy)
        rr = body_r(y) + 0.012
        row.append((FH + V((rr * math.sin(a), y, rr * math.cos(a))), (k / 6, fy), (0.95, 0.88, 0.92)))
    rows.append(row)
S.g(PLATE).grid(rows, flip=True)
arch = []
for k in range(15):
    a = lerp(-0.36, 0.36, k / 14)
    ytop = 0.155 + 0.07 * math.sqrt(max(0, 1 - (a / 0.36) ** 2))
    if k in (0, 14):
        ytop = 0.0
    rr = body_r(min(ytop, 0.39)) + 0.016
    arch.append(FH + V((rr * math.sin(a), ytop, rr * math.cos(a))))
arch = [arch[0] + V((0, 0.0, 0))] + [arch[0] + (arch[1] - arch[0]) * 0.0 + V((0, 0.08, 0))] + arch[1:-1] + \
       [arch[-1] + V((0, 0.08, 0)), arch[-1]]
tube(S.g(ROOT_M), spline(arch, 30), 0.011, sides=6, col=root_col)
sphere(S.g(SPORE), FH + V((0.05, 0.095, body_r(0.095) + 0.018)), 0.009)
# round glowing windows with root frames
for a in (-0.85, 0.80, 2.6):
    y = 0.27 if a != 2.6 else 0.22
    rr = body_r(y) + 0.006
    c = FH + V((rr * math.sin(a), y, rr * math.cos(a)))
    n = V((math.sin(a), 0, math.cos(a)))
    t1 = V((math.cos(a), 0, -math.sin(a)))
    t2 = V((0, 1, 0))
    ring = []
    g = S.g(WIN)
    ci = g.vert(c + n * 0.002, (0.5, 0.5))
    for j in range(11):
        th = TAU * j / 10
        ring.append(g.vert(c + (t1 * math.cos(th) + t2 * math.sin(th)) * 0.034, (0.5, 0.5)))
    g.fan(ci, ring, rev=True)
    fr = [c + (t1 * math.cos(TAU * j / 16) + t2 * math.sin(TAU * j / 16)) * 0.038 + n * 0.004 for j in range(17)]
    tube(S.g(ROOT_M), fr, 0.008, sides=5, col=root_col, closed=True)
    # mullion cross
    tube(S.g(ROOT_M), [c - t1 * 0.034 + n * 0.006, c + t1 * 0.034 + n * 0.006], 0.004, sides=4, col=root_col)
    tube(S.g(ROOT_M), [c - t2 * 0.034 + n * 0.006, c + t2 * 0.034 + n * 0.006], 0.004, sides=4, col=root_col)
# roof cap
make_cap(S, FH + V((0, 0.385, 0)), Matrix.Rotation(0.12, 3, 'Z') @ Matrix.Rotation(-0.08, 3, 'X'),
         R=0.25, H=0.17, ell=(1.0, 0.88), lobes=((4, 0.05, 0.4), (7, 0.025, 1.3)),
         droop=lambda a: -0.02 * max(0, math.sin(a)),
         hue=dict(c=(0.62, 0.14, 0.30), m=(0.72, 0.24, 0.42), r=(0.82, 0.46, 0.66),
                  u=(0.44, 0.18, 0.30), e=(0.94, 0.72, 0.84)), ngill=28, nspots=10, sides=26, spot_scale=0.9, seed=41)
# curly chimney with glowing ember spore
ch = spline([FH + V((0.10, 0.47, -0.08)), FH + V((0.12, 0.57, -0.09)), FH + V((0.10, 0.65, -0.06)),
             FH + V((0.15, 0.70, -0.05)), FH + V((0.18, 0.67, -0.05))], 18)
tube(S.g(STEM), ch, lambda t: 0.022 * (1 - 0.5 * t) + 0.004, sides=7, col=stem_col(0.0, 0.5), cap1=True)
sphere(S.g(SPORE), ch[-1] + V((0.01, 0.035, 0)), 0.014)
# stepping shelf fungi
for k, (dx, dy, dz, rs) in enumerate(((0.02, 0.03, 0.27, 0.07), (-0.10, 0.05, 0.22, 0.05))):
    make_cap(S, FH + V((dx, dy, dz)), Matrix.Identity(3), R=rs, H=0.025, ell=(1, 0.7),
             hue=dict(c=(0.70, 0.50, 0.42), m=(0.78, 0.56, 0.46), r=(0.88, 0.70, 0.60),
                      u=(0.5, 0.36, 0.3), e=(0.96, 0.84, 0.76)), ngill=12, nspots=0, sides=16, seed=50 + k)


# ---------- 10. glass bell fungi
def bell(g, base, axis_rot, R, h, inner_glow=True):
    prof = [(0.0, h), (0.25 * R, h * 0.98), (0.6 * R, h * 0.84), (0.85 * R, h * 0.5), (0.97 * R, h * 0.16),
            (1.12 * R, 0.0), (0.95 * R, 0.03 * h), (0.74 * R, 0.42 * h), (0.42 * R, 0.76 * h), (0.0, 0.84 * h)]
    lathe(g, prof, 8, base, axis_rot,
          warp=lambda r, y, a: V((r * math.sin(a) * (1 + 0.06 * math.sin(5 * a) * (r > 0.9 * R)), y,
                                  r * math.cos(a) * (1 + 0.06 * math.sin(5 * a) * (r > 0.9 * R)))),
          col=lambda lp, r, y, a, i: (0.85 + 0.15 * (y / h), 1.0, 0.95))


def upright_bells(origin, n, seed, spread=0.12, hmax=0.30):
    rng = random.Random(seed)
    for k in range(n):
        a = rng.uniform(0, TAU)
        tip = origin + V((math.cos(a) * spread * rng.uniform(0.3, 1), hmax * rng.uniform(0.55, 1.0),
                          math.sin(a) * spread * rng.uniform(0.3, 1)))
        mid = (origin + tip) * 0.5 + V((rng.uniform(-0.03, 0.03), 0, rng.uniform(-0.03, 0.03)))
        pts = spline([origin, mid, tip], 8)
        tube(S.g(STEM), pts, lambda t: 0.007 * (1 - 0.4 * t), sides=5, col=stem_col(0.1, 0.6))
        Rb = rng.uniform(0.028, 0.045)
        T_, _, _ = frames(pts)
        rot = T_[-1].to_track_quat('Y', 'Z').to_matrix()
        bell(S.g(GLASS), tip - T_[-1] * 0.03, rot, Rb, Rb * 1.5)
        sphere(S.g(SPORE), tip - T_[-1] * 0.012, Rb * 0.28, sides=5, rings=3)


upright_bells(V((-0.98, 2.62, 0.22)), 5, 61, 0.10, 0.30)
upright_bells(V((0.98, 0.0, 0.58)), 3, 62, 0.06, 0.18)
upright_bells(V((-1.15, 0.0, -0.42)), 4, 63, 0.08, 0.26)
upright_bells(V((1.10, 2.85, -0.25)), 3, 64, 0.07, 0.22)


def hanging_cluster(name, pivot, n, seed, anchor_pts):
    P = part(name, pivot=pivot)
    if anchor_pts:
        tube(S.g(STEM), spline(anchor_pts, 14), lambda t: 0.03 * (1 - 0.5 * t) + 0.008, sides=8,
             col=stem_col(0.0, 0.6), cap1=True)
    rng = random.Random(seed)
    pv = V(pivot)
    for k in range(n):
        a = TAU * k / n + rng.uniform(-0.3, 0.3)
        Lh = rng.uniform(0.16, 0.38)
        end = pv + V((math.cos(a) * 0.08, -Lh, math.sin(a) * 0.08))
        mid = pv + V((math.cos(a) * 0.05, -Lh * 0.45, math.sin(a) * 0.05))
        pts = spline([pv, mid, end], 8)
        tube(P.g(STEM), pts, 0.0045, sides=4, col=stem_col(0.0, 0.5))
        Rb = rng.uniform(0.03, 0.05)
        rot = Matrix.Rotation(PI, 3, 'X')  # bell hangs mouth-down
        bell(P.g(GLASS), end + V((0, 0.0, 0)), Matrix.Rotation(PI, 3, 'Z') @ rot.inverted() @ Matrix.Identity(3), Rb, Rb * 1.5)
        sphere(P.g(SPORE), end + V((0, -Rb * 0.9, 0)), Rb * 0.3, sides=5, rings=3)
    P.motions += [dict(kind="swing", axis=[0, 0, 1], speed=1.25 + seed * 0.01, amount=0.10, phase=seed * 0.5, boost=1.2),
                  dict(kind="swing", axis=[1, 0, 0], speed=0.85, amount=0.06, phase=seed * 0.3 + 1.0, boost=1.2)]
    return P


hanging_cluster("Bell_Cluster_L", (-1.32, 2.86, 0.22), 4, 71,
                [mpts[int(0.66 * 59)] + V((0, 0, 0.05)), V((-1.25, 2.90, 0.15)), V((-1.32, 2.88, 0.22))])
hanging_cluster("Bell_Cluster_R", (1.33, 2.30, 0.10), 4, 72, None)

# ---------- 11. ornate dark nameplate (bracket-fungus slab) + reveal + supports
NP = part("Nameplate", pivot=(0, 2.995, 0.54))
PC = V((0, 2.995, 0.0))
W, Hh, NOUT = 0.93, 0.19, 88
outline = []
for k in range(NOUT + 1):
    th = TAU * k / NOUT
    c, s_ = math.cos(th), math.sin(th)
    x = W * math.copysign(abs(c) ** (2 / 5), c)
    y = Hh * math.copysign(abs(s_) ** (2 / 5), s_)
    wob = 0.012 * math.sin(th * 6 + 0.5) * smooth((abs(x) - 0.62) / 0.3)
    outline.append((x, y, wob))
onorm = []
for k in range(NOUT + 1):
    x0, y0, _ = outline[(k - 1) % NOUT]
    x1, y1, _ = outline[(k + 1) % NOUT]
    tx, ty = x1 - x0, y1 - y0
    l = math.hypot(tx, ty)
    onorm.append((ty / l, -tx / l))
PROF = [(-0.06, 0.54), (-0.022, 0.54), (-0.006, 0.535), (0.0, 0.522), (0.0, 0.50), (-0.01, 0.486), (-0.04, 0.48)]
rows = []
for i, (ins, z) in enumerate(PROF):
    row = []
    for k in range(NOUT + 1):
        x, y, wob = outline[k]
        nx, ny = onorm[k]
        o = ins + wob * (1 if ins > -0.03 else 0.3)
        q = V((x + nx * o, PC.y + y + ny * o, z))
        row.append((q, (x / 1.9 + 0.5, y / 0.4 + 0.5 + i * 0.03), (0.92, 0.86, 0.9)))
    rows.append(row)
idx = NP.g(PLATE).grid(rows, flip=False)
cf = NP.g(PLATE).vert(V((0, PC.y, 0.54)), (0.5, 0.5), (0.92, 0.86, 0.9))
NP.g(PLATE).fan(cf, idx[0], rev=False)
cb = NP.g(PLATE).vert(V((0, PC.y, 0.48)), (0.5, 0.5), (0.7, 0.62, 0.68))
NP.g(PLATE).fan(cb, idx[-1], rev=True)
# carved ivory reveal rim, nodular
rimpts = []
for k in range(81):
    th = TAU * k / 80
    c, s_ = math.cos(th), math.sin(th)
    rimpts.append(V((0.848 * math.copysign(abs(c) ** (2 / 6), c), PC.y + 0.152 * math.copysign(abs(s_) ** (2 / 6), s_), 0.536)))
tube(NP.g(STEM), rimpts, lambda t: 0.014 + 0.005 * max(0, math.sin(t * TAU * 20)) ** 4, sides=6,
     col=lambda q, d, t: cmul(IVORY_BLUSH, 0.92), closed=True)
# end scrolls (fiddlehead volutes) and glowing dew beads, all outside the writing area
for sg in (-1, 1):
    sp = []
    for k in range(30):
        t = k / 29
        th = PI * 0.5 + sg * (-t * TAU * 1.1)
        r = 0.10 * (1 - 0.75 * t)
        sp.append(V((sg * 0.965 + r * math.cos(th), PC.y + r * math.sin(th), 0.51)))
    sp = [V((sg * 0.86, PC.y + 0.10, 0.51))] + sp
    tube(NP.g(STEM), sp, lambda t: 0.024 * (1 - 0.6 * t) + 0.006, sides=7, col=lambda q, d, t: cmul(IVORY, 0.95), cap1=True)
    dome(NP.g(DEW), V((sg * 0.885, PC.y, 0.536)), V((0, 0, 1)), 0.020, 0.016)
    dome(NP.g(DEW), V((sg * 0.815, PC.y + 0.172, 0.53)), V((0, 0.4, 1)), 0.012, 0.01)
    dome(NP.g(DEW), V((sg * 0.815, PC.y - 0.172, 0.53)), V((0, -0.4, 1)), 0.012, 0.01)
    # supports: ivory tendrils from plate back into the braid
    sup = spline([V((sg * 0.52, PC.y + 0.02, 0.49)), V((sg * 0.56, PC.y + 0.06, 0.34)),
                  V((sg * 0.60, PC.y + 0.02, 0.16)), V((sg * 0.62, PC.y - 0.06, 0.02))], 12)
    tube(NP.g(STEM), sup, lambda t: 0.035 + 0.012 * t, sides=8, col=stem_col(0.0, 0.5))
    # small shelf bracket under each end
    make_cap(NP, V((sg * 0.80, PC.y - 0.215, 0.43)), Matrix.Rotation(-0.25, 3, 'X'), R=0.11, H=0.035, ell=(1, 0.6),
             hue=dict(c=(0.36, 0.13, 0.30), m=(0.48, 0.20, 0.42), r=(0.64, 0.40, 0.78), u=(0.34, 0.14, 0.28),
                      e=(0.80, 0.60, 0.88)), ngill=12, nspots=2, sides=14, seed=80 + sg)
# crown jewel cluster above plate (just below cap): glowing dew beads
for k, (x, y, z, s) in enumerate(((0.0, 3.235, 0.47, 0.03), (-0.07, 3.22, 0.45, 0.018), (0.075, 3.225, 0.45, 0.02))):
    dome(NP.g(DEW), V((x, y, z)), V((0, 0.5, 1)), s, s * 0.8)
tube(NP.g(STEM), spline([V((-0.18, 3.19, 0.48)), V((-0.08, 3.25, 0.44)), V((0.0, 3.215, 0.42)),
                          V((0.09, 3.25, 0.44)), V((0.19, 3.19, 0.48))], 20),
     lambda t: 0.012 + 0.008 * math.sin(t * PI), sides=6, col=lambda q, d, t: IVORY_BLUSH)


# ---------- 12. bioluminescent blue moths in orbit (articulated)
def moth(k, center, r, speed, axis, start, bob_phase):
    center = V(center)
    orb = part(f"Moth_Orbit_{k}", pivot=center)
    rotY = Matrix.Rotation(start, 3, 'Y')
    bp = center + rotY @ V((r, 0, 0))
    body = part(f"Moth_{k}", pivot=bp, parent=orb.name)
    wl = part(f"Moth_{k}_Wing_L", pivot=bp, parent=body.name)
    wr = part(f"Moth_{k}_Wing_R", pivot=bp, parent=body.name)
    S_ = 1.0 + 0.15 * math.sin(k * 2.1)

    def L(v):
        return bp + rotY @ (V(v) * S_)
    bpts = [L((0, 0, 0.034)), L((0, 0.002, 0.018)), L((0, 0.003, 0.0)), L((0, 0.003, -0.016)), L((0, 0.002, -0.026))]
    tube(body.g(MBODY), bpts, lambda t: 0.004 + 0.008 * math.sin(PI * (0.15 + 0.8 * t)), sides=6, cap0=True, cap1=True)
    sphere(body.g(MBODY), L((0, 0.003, -0.032)), 0.0075 * S_, sides=6, rings=4)
    for sg in (-1, 1):
        ant = [L((sg * 0.003, 0.006, -0.035)), L((sg * 0.012, 0.016, -0.045)), L((sg * 0.022, 0.020, -0.05))]
        tube(body.g(MBODY), spline(ant, 5), 0.0012, sides=3)
        sphere(body.g(WING), ant[-1], 0.0028, sides=4, rings=3)
    # wings: outline in local (x>0) then mirrored
    OUTL = [(0.004, -0.012), (0.020, -0.022), (0.045, -0.028), (0.070, -0.030), (0.080, -0.022), (0.075, -0.008),
            (0.058, 0.004), (0.050, 0.012), (0.052, 0.026), (0.040, 0.040), (0.022, 0.040), (0.008, 0.024), (0.004, 0.010)]
    for wp, sg in ((wr, 1), (wl, -1)):
        g = wp.g(WING)
        ci = g.vert(L((sg * 0.004, 0.004, 0.0)), (0.0, 0.5))
        ring = []
        for (x, z) in OUTL:
            y = 0.004 + 0.007 * math.sin(PI * x / 0.08)
            ring.append(g.vert(L((sg * x, y, z)), (x / 0.08, (z + 0.03) / 0.07)))
        for j in range(len(ring) - 1):
            g.f.append((ci, ring[j], ring[j + 1]) if sg > 0 else (ci, ring[j + 1], ring[j]))
        fwd = rotY @ V((0, 0, -1))
        ax = [round(c, 4) for c in (fwd * (-sg))]
        # +X wing raised by rotating about -Z (fwd=-Z => -sg*fwd = +Z for sg=1)
        ax = [round(c, 4) for c in (rotY @ V((0, 0, sg)))]
        wp.motions.append(dict(kind="swing", axis=ax, speed=17.0 + k, amount=0.75, phase=0.0, boost=0.5))
    orb.motions.append(dict(kind="turn", axis=axis, speed=speed, amount=1.0, phase=0.0, boost=1.4))
    body.motions.append(dict(kind="bob", axis=[0, 1, 0], speed=2.3 + 0.2 * k, amount=0.035, phase=bob_phase, boost=0.6))


moth(1, (-1.27, 1.15, 0.12), 0.25, 0.72, [0, 1, 0], 0.4, 0.0)
moth(2, (1.18, 1.98, 0.14), 0.29, 0.61, [0, 1, 0], 2.2, 1.3)
moth(3, (0.05, 4.40, 0.07), 0.46, 0.44, [0.0797, 0.9968, 0.0], 3.9, 2.1)
moth(4, (1.22, 0.80, 0.36), 0.27, 0.85, [0, 1, 0], 5.0, 3.4)
moth(5, (-1.25, 0.58, -0.24), 0.24, 0.66, [0, 1, 0], 1.6, 4.4)


# ---------- 13. drifting luminous spores (articulated groups)
def spore_group(name, pivot, box, n, seed, amp, speed, phase):
    P = part(name, pivot=pivot)
    rng = random.Random(seed)
    made = 0
    tries = 0
    while made < n and tries < 2000:
        tries += 1
        x = rng.uniform(box[0], box[1]); y = rng.uniform(box[2], box[3]); z = rng.uniform(box[4], box[5])
        if inside_hole(x, y, 0.14) and y < 3.0:
            continue
        if abs(x) < 1.0 and 2.72 < y < 3.32 and z > 0.30:
            continue
        # avoid inside crown cap volume
        dxc = (x - crown_center.x) / 1.45; dzc = (z - crown_center.z) / 0.66; dyc = (y - crown_center.y - 0.15) / 0.75
        if dxc * dxc + dzc * dzc + dyc * dyc < 1.0 and y > crown_center.y - 0.25:
            continue
        sphere(P.g(SPORE), (x, y, z), rng.uniform(0.006, 0.013), sides=5, rings=3)
        made += 1
    P.motions.append(dict(kind="bob", axis=[0, 1, 0], speed=speed, amount=amp, phase=phase, boost=0.7))


spore_group("Spore_Drift_L", (-1.25, 1.6, 0.1), (-1.56, -0.95, 0.25, 3.1, -0.45, 0.62), 16, 91, 0.06, 0.8, 0.0)
spore_group("Spore_Drift_R", (1.25, 1.5, 0.1), (0.95, 1.56, 0.25, 2.9, -0.45, 0.66), 16, 92, 0.05, 0.95, 1.9)
spore_group("Spore_Drift_Crown", (0.0, 3.9, 0.0), (-1.5, 1.5, 3.3, 4.5, -0.5, 0.66), 16, 93, 0.035, 0.7, 3.1)

# ---------- motions on crown + glow channels
CR.motions += [
    dict(kind="swing", axis=[0, 0, 1], speed=0.55, amount=0.016, phase=0.0, boost=0.8),
    dict(kind="slide", axis=[0, 1, 0], speed=1.6, amount=0.04, phase=0.0),
    dict(kind="pulse", axis=[0, 1, 0], speed=0.9, amount=0.008, phase=0.4, boost=0.8),
]
GLOWS = [(GILL, 1.1, 0.30, 0.0, 1.0), (DEW, 1.7, 0.35, 1.2, 1.0), (RIM, 0.8, 0.25, 0.6, 1.5),
         (WING, 3.0, 0.30, 0.0, 0.8), (WIN, 2.2, 0.12, 2.0, 0.5), (SPORE, 1.4, 0.40, 0.9, 1.0)]


# keep everything grounded: flatten anything sunk below the floor tolerance
for _n in ORDER:
    for _g in PARTS[_n].buckets.values():
        for _v in _g.v:
            if _v.y < -0.022:
                _v.y = -0.022

# =================================================================== VALIDATION (Godot space)
def motion_matrix(ms, k):
    M = Matrix.Identity(4)
    th = TAU * k / 24
    for m in ms:
        ax = V(m["axis"]).normalized()
        kd = m["kind"]
        if kd == "turn":
            M = M @ Matrix.Rotation(th, 4, ax)
        elif kd == "swing":
            M = M @ Matrix.Rotation(m["amount"] * math.sin(th + m["phase"]), 4, ax)
        elif kd == "open":
            M = M @ Matrix.Rotation(m["amount"] * (k % 2), 4, ax)
        elif kd == "bob":
            M = M @ Matrix.Translation(ax * m["amount"] * math.sin(th + m["phase"]))
        elif kd == "slide":
            M = M @ Matrix.Translation(ax * m["amount"] * (k % 2))
        elif kd == "pulse":
            M = M @ Matrix.Scale(1 + m["amount"] * math.sin(th + m["phase"]), 4)
    return M


def world_mat(name, k, cache):
    if name in cache:
        return cache[name]
    p = PARTS[name]
    par = p.parent
    ppiv = PARTS[par].pivot if par else V((0, 0, 0))
    base = world_mat(par, k, cache) if par else Matrix.Identity(4)
    M = base @ Matrix.Translation(p.pivot - ppiv) @ motion_matrix(p.motions, k)
    cache[name] = M
    return M


def validate():
    lo = V((1e9, 1e9, 1e9)); hi = V((-1e9, -1e9, -1e9))
    hole_bad = []; text_bad = []; oob = []
    for k in range(24):
        cache = {}
        for name in ORDER:
            p = PARTS[name]
            if not p.motions and k > 0 and not any(PARTS[a].motions for a in ancestors(name)):
                continue
            M = world_mat(name, k, cache)
            for mname, g in p.buckets.items():
                for v in g.v:
                    w = M @ (v - p.pivot)
                    for i in range(3):
                        lo[i] = min(lo[i], w[i]); hi[i] = max(hi[i], w[i])
                    if 0.045 < w.y < 2.78 and inside_hole(w.x, w.y, -0.002):
                        hole_bad.append((name, mname, tuple(round(c, 3) for c in w)))
                    if abs(w.x) < 0.76 and abs(w.y - 2.995) < 0.095 and w.z > 0.5415:
                        text_bad.append((name, mname, tuple(round(c, 3) for c in w)))
                    if not (-1.62 <= w.x <= 1.62 and -0.025 <= w.y <= 4.6 and -0.58 <= w.z <= 0.74):
                        oob.append((name, mname, tuple(round(c, 3) for c in w)))
    return lo, hi, hole_bad, text_bad, oob


def ancestors(name):
    out = []
    p = PARTS[name].parent
    while p:
        out.append(p)
        p = PARTS[p].parent
    return out


# =================================================================== BLENDER OBJECTS
def g2b(v):
    return (v[0], -v[2], v[1])


def build_objects():
    objs = {}
    for name in ORDER:
        p = PARTS[name]
        if p.buckets:
            verts, faces, uvs, cols, midx = [], [], [], [], []
            names = sorted(p.buckets.keys())
            ranges = []
            for mi, mname in enumerate(names):
                g = p.buckets[mname]
                off = len(verts)
                for v in g.v:
                    verts.append(g2b(v - p.pivot))
                faces += [tuple(i + off for i in f) for f in g.f]
                midx += [mi] * len(g.f)
                uvs += g.uv
                cols += g.c
                ranges.append((mname, off, len(verts)))
            me = bpy.data.meshes.new(name + "_Mesh")
            me.from_pydata(verts, [], faces)
            for mname in names:
                me.materials.append(MATS[mname])
            me.polygons.foreach_set("material_index", midx)
            li = [0] * len(me.loops)
            me.loops.foreach_get("vertex_index", li)
            uvl = me.uv_layers.new(name="UVMap")
            flat = []
            for i in li:
                flat += [uvs[i][0], uvs[i][1]]
            uvl.data.foreach_set("uv", flat)
            ca = me.color_attributes.new("Col", 'FLOAT_COLOR', 'POINT')
            cf = []
            for c in cols:
                cf += [c[0], c[1], c[2], 1.0]
            ca.data.foreach_set("color", cf)
            try:
                me.color_attributes.active_color = ca
                me.color_attributes.render_color_index = 0
            except Exception:
                pass
            me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
            me.update()
            ob = bpy.data.objects.new(name, me)
            ob["_ranges"] = json.dumps(ranges)
        else:
            ob = bpy.data.objects.new(name, None)
            ob.empty_display_size = 0.1
        bpy.context.scene.collection.objects.link(ob)
        objs[name] = ob
    for name in ORDER:
        p = PARTS[name]
        ob = objs[name]
        if p.parent:
            ob.parent = objs[p.parent]
            ob.location = g2b(p.pivot - PARTS[p.parent].pivot)
        else:
            ob.location = g2b(p.pivot)
    bpy.context.view_layer.update()
    return objs


def bake_ao(objs):
    allv, allf = [], []
    for ob in objs.values():
        if ob.type != 'MESH':
            continue
        mw = ob.matrix_world
        off = len(allv)
        allv += [mw @ v.co for v in ob.data.vertices]
        allf += [tuple(i + off for i in pl.vertices) for pl in ob.data.polygons]
    bvh = BVHTree.FromPolygons(allv, allf, epsilon=0.0)
    rng = random.Random(5)
    dirs = []
    for k in range(14):
        u1 = (k + 0.5) / 14
        u2 = (k * 0.618034) % 1.0
        r = math.sqrt(u1)
        th = TAU * u2
        dirs.append(V((r * math.cos(th), r * math.sin(th), math.sqrt(max(0, 1 - u1)))))
    for ob in objs.values():
        if ob.type != 'MESH':
            continue
        me = ob.data
        mw = ob.matrix_world
        ranges = json.loads(ob["_ranges"])
        ca = me.color_attributes["Col"]
        cols = [0.0] * (len(me.vertices) * 4)
        ca.data.foreach_get("color", cols)
        for mname, a, b in ranges:
            if mname in NO_AO:
                continue
            for vi in range(a, b):
                v = me.vertices[vi]
                n = v.normal
                if n.length < 0.5:
                    continue
                o = mw @ v.co + n * 0.006
                t1 = n.orthogonal().normalized()
                t2 = n.cross(t1)
                occ = 0.0
                for d in dirs:
                    w = t1 * d.x + t2 * d.y + n * d.z
                    hit = bvh.ray_cast(o, w, 0.5)
                    if hit[0] is not None:
                        occ += 1.0 - (hit[3] / 0.5) ** 0.7 * 0.6
                ao = 1.0 - occ / len(dirs)
                f = 0.30 + 0.70 * ao ** 1.3
                for c in range(3):
                    cols[vi * 4 + c] *= f
        ca.data.foreach_set("color", cols)
        del ob["_ranges"]


def export():
    kw = dict(filepath=GLB, export_format='GLB', export_yup=True, export_apply=False, export_animations=False,
              export_materials='EXPORT', export_normals=True, export_texcoords=True, export_cameras=False,
              export_lights=False, export_extras=False, export_image_format='AUTO', use_selection=False,
              export_vertex_color='ACTIVE')
    try:
        bpy.ops.export_scene.gltf(**kw)
    except TypeError as e:
        print("retry export without vertex color kw:", e)
        kw.pop('export_vertex_color')
        bpy.ops.export_scene.gltf(**kw)


def main():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.images):
        for d in list(coll):
            coll.remove(d)
    T = build_textures()
    build_materials(T)
    lo, hi, hb, tb, oob = validate()
    print("BOUNDS lo", tuple(round(c, 3) for c in lo), "hi", tuple(round(c, 3) for c in hi))
    print("HOLE violations", len(hb), hb[:8])
    print("TEXT violations", len(tb), tb[:8])
    print("OOB violations", len(oob), sorted(set((o[0], o[1]) for o in oob))[:20], oob[:6])
    objs = build_objects()
    bake_ao(objs)
    tris = 0
    for ob in objs.values():
        if ob.type == 'MESH':
            ob.data.calc_loop_triangles()
            tris += len(ob.data.loop_triangles)
    print("TRIANGLES", tris, "OBJECTS", len(objs))
    export()
    motions = []
    for name in ORDER:
        for m in PARTS[name].motions:
            e = {"node": name, "kind": m["kind"], "axis": [round(float(c), 4) for c in m["axis"]],
                 "speed": m["speed"], "amount": m["amount"], "phase": round(m["phase"], 3)}
            if "boost" in m:
                e["boost"] = m["boost"]
            motions.append(e)
    for mname, sp, am, ph, bo in GLOWS:
        motions.append({"node": mname, "kind": "glow", "axis": [0, 1, 0], "speed": sp, "amount": am,
                        "phase": ph, "boost": bo})
    with open(JSN, "w") as f:
        json.dump(motions, f, indent=1)
    stats = dict(triangles=tris, bounds_lo=[round(c, 3) for c in lo], bounds_hi=[round(c, 3) for c in hi],
                 hole_violations=len(hb), text_violations=len(tb), oob=len(oob),
                 glb_bytes=os.path.getsize(GLB), nodes=ORDER, materials=sorted(MATS.keys()))
    with open(os.path.join(OUT, "build_stats.json"), "w") as f:
        json.dump(stats, f, indent=1)
    print("GLB bytes", stats["glb_bytes"])


main()
