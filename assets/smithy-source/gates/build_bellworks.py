# Bellworks Fair gateway - deterministic Blender build script.
# Run: blender -b -t 2 --factory-startup --python-exit-code 1 -P src/build_bellworks.py
# All geometry is authored in GODOT coordinates (x right, y up, +z toward viewer) and
# converted to Blender with B(p) = (x, -z, y). Exported with export_yup=True.
import bpy, math, os, json, time
import numpy as np
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree

T0 = time.time()
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, 'output')
os.makedirs(OUT, exist_ok=True)
TAU = 2 * math.pi

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
COLL = bpy.context.scene.collection


def B(p):
    return (p[0], -p[2], p[1])


# ---------------------------------------------------------------- textures
def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def make_img(name, rgb, noncolor=False):
    h, w, _ = rgb.shape
    a = np.ones((h, w, 4), np.float32)
    a[..., :3] = np.clip(rgb, 0, 1)
    im = bpy.data.images.new(name, w, h, alpha=False)
    if noncolor:
        im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(a.ravel())
    try:
        im.pack()
    except Exception as e:
        print('pack failed', name, e)
    return im


def C3(c):
    return np.array(c, np.float32)


def tex_pepper(n=512):
    y, x = np.mgrid[0:n, 0:n] / n
    s = (x * 8) % 1.0
    idx = np.floor(x * 8) % 2
    red, cream, gold = C3([0.80, 0.06, 0.13]), C3([0.98, 0.86, 0.70]), C3([0.95, 0.64, 0.20])
    col = np.where(idx[..., None] < 0.5, red, cream)
    e = np.minimum(s, 1 - s)
    col = col * (0.84 + 0.16 * ss(0.025, 0.22, e))[..., None]
    col = np.where((e < 0.02)[..., None], gold, col)
    lf = 1 + 0.035 * np.sin(TAU * (3 * x + 2 * y)) * np.sin(TAU * 5 * y + 1.3) + 0.02 * np.sin(TAU * (16 * y + x))
    weave = 1 + 0.015 * np.sin(TAU * x * 128) * np.sin(TAU * y * 128)
    return col * (lf * weave)[..., None]


def tex_diamond(n=512):
    y, x = np.mgrid[0:n, 0:n] / n
    a = 4 * x + 2 * y
    b = 4 * x - 2 * y
    fa, fb = a % 1, b % 1
    ia, ib = np.floor(a), np.floor(b)
    d = np.minimum(np.minimum(fa, 1 - fa), np.minimum(fb, 1 - fb))
    par = (ia + ib) % 2
    teal = ((ia - ib) % 4 == 0) & (par < 0.5)
    cherry, burg, tealc = C3([0.74, 0.06, 0.12]), C3([0.33, 0.035, 0.09]), C3([0.04, 0.50, 0.52])
    gold = C3([0.96, 0.70, 0.26])
    col = np.where(par[..., None] < 0.5, cherry, burg)
    col = np.where(teal[..., None], tealc, col)
    col = col * (1 + 0.07 * np.sin(TAU * (x + y)) * np.cos(TAU * (2 * y - x)))[..., None]
    col = col * (0.66 + 0.34 * ss(0.025, 0.16, d))[..., None]  # crevice darkening at the painted seams
    col = np.where((d < 0.02)[..., None], gold * (0.85 + 0.15 * np.sin(TAU * 8 * x))[..., None], col)
    dot = (np.hypot(fa - 0.5, fb - 0.5) < 0.075) & (par > 0.5)
    col = np.where(dot[..., None], gold, col)
    brush = 1 + 0.03 * np.sin(TAU * (6 * x + 3 * y) + 2 * np.sin(TAU * 2 * y))
    return col * brush[..., None]


def tex_wood(w=256, h=512):
    y, x = np.mgrid[0:h, 0:w]
    x = x / w
    y = y / h
    g = np.sin(TAU * (12 * x + 0.8 * np.sin(TAU * (2 * y + x)) + 0.3 * np.sin(TAU * 5 * y)))
    g2 = np.sin(TAU * (37 * x + 0.5 * np.sin(TAU * 3 * y)))
    t = np.clip(0.5 + 0.33 * g + 0.17 * g2, 0, 1)[..., None]
    light, dark = C3([0.97, 0.72, 0.30]), C3([0.66, 0.36, 0.10])
    return dark + (light - dark) * t


# palette swatches 4x4
PAL = [
    (0.05, 0.62, 0.62), (0.62, 0.54, 0.93), (0.99, 0.64, 0.42), (0.42, 0.88, 0.64),
    (1.00, 0.78, 0.16), (0.30, 0.64, 0.98), (0.93, 0.22, 0.58), (1.00, 0.45, 0.12),
    (0.78, 0.06, 0.12), (0.97, 0.87, 0.70), (0.93, 0.66, 0.24), (0.16, 0.17, 0.26),
    (0.32, 0.07, 0.20), (1.00, 0.80, 0.42), (1.00, 0.46, 0.56), (1.00, 0.30, 0.72),
]
PAL_RM = {10: (0.28, 0.85), 11: (0.38, 0.75), 13: (0.3, 0.0), 14: (0.3, 0.0), 15: (0.3, 0.0)}
PAL_EMIT = {13: (1.0, 0.78, 0.38), 14: (1.0, 0.42, 0.52), 15: (1.0, 0.25, 0.70)}
TEAL, LAV, PEACH, MINT, SUN, SKY, MAG, ORANGE, CHERRY, CREAM, GOLDS, IRON, PLUM, BULBW, BULBR, HUB = range(16)


def pal_uv(i):
    return ((i % 4 + 0.5) / 4.0, (i // 4 + 0.5) / 4.0)


def tex_palette(n=256):
    s = n // 4
    col = np.zeros((n, n, 3), np.float32)
    orm = np.zeros((n, n, 3), np.float32)
    em = np.zeros((n, n, 3), np.float32)
    yy = (np.arange(s) / s)[:, None]
    for i, c in enumerate(PAL):
        r0, c0 = (i // 4) * s, (i % 4) * s
        grad = (0.9 + 0.12 * yy)[..., None]
        col[r0:r0 + s, c0:c0 + s] = np.clip(C3(c) * grad, 0, 1)
        rough, metal = PAL_RM.get(i, (0.30, 0.08))
        orm[r0:r0 + s, c0:c0 + s] = (1.0, rough, metal)
        if i in PAL_EMIT:
            em[r0:r0 + s, c0:c0 + s] = PAL_EMIT[i]
    return col, orm, em


def tex_lacquer_orm(n=256):
    y, x = np.mgrid[0:n, 0:n] / n
    r = 0.30 + 0.08 * np.sin(TAU * (3 * x + y)) * np.sin(TAU * 4 * y) + 0.05 * np.sin(TAU * 11 * (x - y))
    o = np.zeros((n, n, 3), np.float32)
    o[..., 0] = 1
    o[..., 1] = r
    o[..., 2] = 0.0
    return o


IMG_PEP = make_img('T_Bellworks_Peppermint', tex_pepper())
IMG_DIA = make_img('T_Bellworks_HarlequinDiamond', tex_diamond())
IMG_WOOD = make_img('T_Bellworks_GoldWoodGrain', tex_wood())
pc, po, pe = tex_palette()
IMG_PAL = make_img('T_Bellworks_EnamelPalette', pc)
IMG_PAL_ORM = make_img('T_Bellworks_EnamelPalette_MR', po, True)
IMG_PAL_EM = make_img('T_Bellworks_EnamelPalette_Emit', pe)
IMG_LAQ = make_img('T_Bellworks_Lacquer_MR', tex_lacquer_orm(), True)
print('textures', round(time.time() - T0, 2))


# ---------------------------------------------------------------- materials
def lin(c):
    return tuple((x / 12.92) if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


MATS = {}
EMISSIVE = set()


def mk(name, color=(1, 1, 1), tex=None, metal=0.0, rough=0.5, emit=None, estr=0.0, orm=None, emtex=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*lin(color), 1)
    p.inputs['Metallic'].default_value = metal
    p.inputs['Roughness'].default_value = rough
    if tex is not None:
        t = nt.nodes.new('ShaderNodeTexImage')
        t.image = tex
        nt.links.new(t.outputs['Color'], p.inputs['Base Color'])
    if orm is not None:
        t2 = nt.nodes.new('ShaderNodeTexImage')
        t2.image = orm
        sep = nt.nodes.new('ShaderNodeSeparateColor')
        nt.links.new(t2.outputs['Color'], sep.inputs['Color'])
        nt.links.new(sep.outputs['Green'], p.inputs['Roughness'])
        nt.links.new(sep.outputs['Blue'], p.inputs['Metallic'])
    if emit is not None:
        p.inputs['Emission Color'].default_value = (*lin(emit), 1)
        p.inputs['Emission Strength'].default_value = estr
        EMISSIVE.add(name)
    if emtex is not None:
        t3 = nt.nodes.new('ShaderNodeTexImage')
        t3.image = emtex
        nt.links.new(t3.outputs['Color'], p.inputs['Emission Color'])
        p.inputs['Emission Strength'].default_value = estr
    m.use_backface_culling = False
    MATS[name] = m
    return name


D = mk('BW_CherryDiamond_Painted', tex=IMG_DIA, orm=IMG_LAQ)
PP = mk('BW_Peppermint_Canvas', tex=IMG_PEP, rough=0.62)
G = mk('BW_GoldTurned_LacquerWood', tex=IMG_WOOD, metal=0.55, rough=0.32)
C = mk('BW_CherryLacquer', color=(0.66, 0.05, 0.10), orm=IMG_LAQ)
R = mk('BW_BurgundyShade_Wood', color=(0.30, 0.05, 0.09), rough=0.55)
PL = mk('BW_EnamelPalette', tex=IMG_PAL, orm=IMG_PAL_ORM, emtex=IMG_PAL_EM, estr=4.0)
NP = mk('BW_Nameplate_PlumLacquer', color=(0.15, 0.035, 0.09), metal=0.1, rough=0.28)
TR = mk('BW_PortalTrim_Emit', color=(1.0, 0.55, 0.62), emit=(1.0, 0.42, 0.55), estr=4.5, rough=0.3)
BA = mk('BW_BulbA_Emit', color=(1.0, 0.85, 0.55), emit=(1.0, 0.76, 0.36), estr=5.0, rough=0.2)
BB = mk('BW_BulbB_Emit', color=(1.0, 0.62, 0.66), emit=(1.0, 0.40, 0.50), estr=5.0, rough=0.2)
EMISSIVE.add(PL)  # palette has emissive swatches; AO not applied there anyway is fine


# ---------------------------------------------------------------- mesh builder
class Part:
    def __init__(s, name, pivot=(0, 0, 0)):
        s.name = name
        s.pivot = V(pivot)
        s.m = {}

    def g(s, mat):
        if mat not in s.m:
            s.m[mat] = dict(v=[], f=[], uv=[], sm=[])
        return s.m[mat]

    def grid(s, mat, rows, uvs, smooth=True):
        d = s.g(mat)
        base = len(d['v'])
        n = len(rows[0])
        for r, ur in zip(rows, uvs):
            d['v'].extend([V(p) for p in r])
            d['uv'].extend(ur)
        vv = d['v']
        for i in range(len(rows) - 1):
            for j in range(n - 1):
                a = base + i * n + j
                out = []
                for k in (a, a + 1, a + n + 1, a + n):
                    if not any((vv[k] - vv[m]).length < 1e-7 for m in out):
                        out.append(k)
                if len(out) >= 3:
                    d['f'].append(out)
                    d['sm'].append(smooth)

    def poly(s, mat, pts, uvs, smooth=False):
        d = s.g(mat)
        base = len(d['v'])
        d['v'].extend([V(p) for p in pts])
        d['uv'].extend(uvs)
        d['f'].append(list(range(base, base + len(pts))))
        d['sm'].append(smooth)


def axis_frame(w):
    w = V(w).normalized()
    ref = V((0, 0, 1)) if abs(w.z) < 0.9 else V((1, 0, 0))
    u = (ref - w * ref.dot(w)).normalized()
    v = w.cross(u)
    return u, v, w


def lathe(P, mat, prof, c, axis=(0, 1, 0), seg=12, us=1.0, vs=1.0, twist=0.0, uvfix=None, rf=None, hf=None, rot0=0.0):
    u, v, w = axis_frame(axis)
    c = V(c)
    L = [0.0]
    for i in range(1, len(prof)):
        L.append(L[-1] + math.hypot(prof[i][0] - prof[i - 1][0], prof[i][1] - prof[i - 1][1]))
    rows, uvs = [], []
    for i, (r, h) in enumerate(prof):
        row, ur = [], []
        for j in range(seg + 1):
            th = rot0 + TAU * j / seg
            rr = r * (rf(th, i) if rf else 1.0)
            hh = h + (hf(th, i) if hf else 0.0)
            row.append(c + u * (rr * math.cos(th)) + v * (rr * math.sin(th)) + w * hh)
            ur.append(uvfix if uvfix else (j / seg * us + twist * h, L[i] * vs))
        rows.append(row)
        uvs.append(ur)
    P.grid(mat, rows, uvs)


def sweep(P, mat, path, nrms, prof, binorm=None, closed=False, us=1.0, vs=1.0, uvfix=None, smooth=True):
    path = [V(p) for p in path]
    nrms = [V(n) for n in nrms]
    bins = [V(b) for b in binorm] if binorm else [V((0, 0, 1))] * len(path)
    if closed:
        path = path + [path[0]]
        nrms = nrms + [nrms[0]]
        bins = bins + [bins[0]]
    s = [0.0]
    for k in range(1, len(path)):
        s.append(s[-1] + (path[k] - path[k - 1]).length)
    L = [0.0]
    for i in range(1, len(prof)):
        L.append(L[-1] + math.hypot(prof[i][0] - prof[i - 1][0], prof[i][1] - prof[i - 1][1]))
    rows, uvs = [], []
    for i, (d, z) in enumerate(prof):
        rows.append([path[j] + nrms[j] * d + bins[j] * z for j in range(len(path))])
        uvs.append([uvfix if uvfix else (s[j] * us, L[i] * vs) for j in range(len(path))])
    P.grid(mat, rows, uvs, smooth)


def tube(P, mat, pts, r, seg=6, us=1.0, uvfix=None):
    pts = [V(p) for p in pts]
    n = len(pts)
    tans = []
    for k in range(n):
        a = pts[max(k - 1, 0)]
        b = pts[min(k + 1, n - 1)]
        tans.append((b - a).normalized())
    u, _, _ = axis_frame(tans[0])
    nr, bn = [], []
    cur = u
    for t in tans:
        cur = (cur - t * cur.dot(t)).normalized()
        nr.append(cur)
        bn.append(t.cross(cur))
    prof = [(r * math.cos(-TAU * k / seg), r * math.sin(-TAU * k / seg)) for k in range(seg + 1)]
    sweep(P, mat, pts, nr, prof, binorm=bn, us=us, vs=1.0, uvfix=uvfix)


def rod(P, mat, a, b, r, seg=8, uvfix=None, caps=True):
    a, b = V(a), V(b)
    L = (b - a).length
    prof = [(0, 0), (r, 0), (r, L), (0, L)] if caps else [(r, 0), (r, L)]
    lathe(P, mat, prof, a, axis=(b - a), seg=seg, us=1, vs=1, uvfix=uvfix)


def ball(P, mat, c, r, seg=12, rows=6, uvfix=None, axis=(0, 1, 0)):
    prof = [(r * math.sin(math.pi * k / rows), -r * math.cos(math.pi * k / rows)) for k in range(rows + 1)]
    lathe(P, mat, prof, c, axis=axis, seg=seg, uvfix=uvfix)


BULB_COUNT = [0]


def bulb(P, mat, p, dirn=(0, 0, 1), r=0.021, socket=G, uvfix=None, suv=None):
    dn = V(dirn).normalized()
    p = V(p)
    lathe(P, socket, [(0, -0.004), (r * 0.62, -0.004), (r * 0.72, 0.006), (r * 0.5, 0.012), (0, 0.012)], p, axis=dn, seg=6, uvfix=suv)
    c = p + dn * (0.010 + r * 0.9)
    prof = [(0, -r), (0.72 * r, -0.7 * r), (r, 0), (0.8 * r, 0.6 * r), (0.35 * r, 0.95 * r), (0, r)]
    lathe(P, mat, prof, c, axis=dn, seg=8, uvfix=uvfix if uvfix else (0.5, 0.5))
    BULB_COUNT[0] += 1


def newell(pts):
    n = V((0, 0, 0))
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        n.x += (a.y - b.y) * (a.z + b.z)
        n.y += (a.z - b.z) * (a.x + b.x)
        n.z += (a.x - b.x) * (a.y + b.y)
    return n


def cbox(P, mat, c, size, bev=0.01, rot=None, us=1 / 0.6, uvfix=None):
    h = [x / 2 for x in size]
    b = min(bev, h[0] * 0.45, h[1] * 0.45, h[2] * 0.45)
    c = V(c)
    signs = [(sx, sy, sz) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]

    def cp(sg, k):
        p = [sg[0] * (h[0] - b), sg[1] * (h[1] - b), sg[2] * (h[2] - b)]
        p[k] = sg[k] * h[k]
        return V(p)

    faces = []
    for k in range(3):
        for s_ in (-1, 1):
            faces.append([cp(sg, k) for sg in signs if sg[k] == s_])
    for k in range(3):
        for l in range(k + 1, 3):
            m = 3 - k - l
            for sk in (-1, 1):
                for sl in (-1, 1):
                    s1 = [0, 0, 0]
                    s1[k], s1[l], s1[m] = sk, sl, -1
                    s2 = list(s1)
                    s2[m] = 1
                    faces.append([cp(s1, k), cp(s1, l), cp(s2, l), cp(s2, k)])
    for sg in signs:
        faces.append([cp(sg, 0), cp(sg, 1), cp(sg, 2)])
    for pts in faces:
        ctr = sum(pts, V()) / len(pts)
        n = ctr.normalized()
        t1, t2, _ = axis_frame(n)
        pts = sorted(pts, key=lambda p: math.atan2((p - ctr).dot(t2), (p - ctr).dot(t1)))
        if newell(pts).dot(ctr) < 0:
            pts.reverse()
        wp = [c + (rot @ p if rot else p) for p in pts]
        wn = rot @ n if rot else n
        k = max(range(3), key=lambda i: abs(wn[i]))
        if uvfix:
            uvs = [uvfix] * len(wp)
        elif k == 0:
            uvs = [(q.z * us, q.y * us) for q in wp]
        elif k == 1:
            uvs = [(q.x * us, q.z * us) for q in wp]
        else:
            uvs = [(q.x * us, q.y * us) for q in wp]
        P.poly(mat, wp, uvs)


def resample(pts, nrs, spacing, start=0.0):
    pts = [V(p) for p in pts]
    cum = [0.0]
    for k in range(1, len(pts)):
        cum.append(cum[-1] + (pts[k] - pts[k - 1]).length)
    out = []
    s = start
    k = 0
    while s <= cum[-1] + 1e-9:
        while k < len(pts) - 2 and cum[k + 1] < s:
            k += 1
        seg = max(cum[k + 1] - cum[k], 1e-9)
        t = (s - cum[k]) / seg
        out.append((pts[k].lerp(pts[k + 1], t), V(nrs[k]).lerp(V(nrs[k + 1]), t).normalized()))
        s += spacing
    return out


# ---------------------------------------------------------------- portal contour
HX, SPRING, AR = 0.84, 1.94, 0.84


def portal_path(y0=0.0, n_arc=44, n_jamb=10):
    pts, nr = [], []
    for k in range(n_jamb + 1):
        pts.append(V((-HX, y0 + (SPRING - y0) * k / n_jamb, 0)))
        nr.append(V((-1, 0, 0)))
    for k in range(1, n_arc):
        a = math.pi - math.pi * k / n_arc
        pts.append(V((AR * math.cos(a), SPRING + AR * math.sin(a), 0)))
        nr.append(V((math.cos(a), math.sin(a), 0)))
    for k in range(n_jamb + 1):
        pts.append(V((HX, SPRING - (SPRING - y0) * k / n_jamb, 0)))
        nr.append(V((1, 0, 0)))
    return pts, nr


def arc_prof(cd, cz, r, a0, a1, n=6):
    return [(cd + r * math.cos(a0 + (a1 - a0) * k / n), cz + r * math.sin(a0 + (a1 - a0) * k / n)) for k in range(n + 1)]


S = Part('Bellworks_Frame')
UVS = 1 / 0.6

# --- archivolt (stepped, layered) ---
pp, pn = portal_path(0.0)
sweep(S, D, pp, pn, [(0, -0.22), (0, 0.2), (0.058, 0.2), (0.064, 0.245), (0.17, 0.245), (0.176, 0.215)], us=UVS, vs=UVS)
sweep(S, G, pp, pn, arc_prof(0.196, 0.215, 0.021, math.pi, 0.0, 6), us=2, vs=2)
sweep(S, C, pp, pn, [(0.217, 0.215), (0.24, 0.215), (0.262, 0.195), (0.262, -0.2), (0.245, -0.22), (0.0, -0.22)], us=UVS, vs=UVS)
tp, tn = portal_path(0.05)
sweep(S, TR, tp, tn, arc_prof(0.03, 0.2, 0.026, math.pi, 0.0, 6), uvfix=(0.5, 0.5))
sweep(S, TR, tp, tn, arc_prof(0.03, -0.22, 0.026, 0.0, -math.pi, 6), uvfix=(0.5, 0.5))
# marquee bulbs around the arch band
bp = [p + n * 0.117 + V((0, 0, 0.245)) for p, n in zip(pp, pn)]
k = 0
for p, n in resample(bp, pn, 0.168, 0.40):
    if p.y < 0.40 or p.y > 2.74:
        continue
    bulb(S, BA if k % 2 == 0 else BB, p, (0, 0, 1))
    k += 1
# imposts at the springing
for sx in (-1, 1):
    cbox(S, G, (sx * 0.985, SPRING, 0.0), (0.27, 0.075, 0.54), bev=0.015)
    cbox(S, C, (sx * 0.985, SPRING - 0.06, 0.0), (0.24, 0.05, 0.5), bev=0.01)
    ball(S, PL, (sx * 0.985, SPRING + 0.0, 0.285), 0.03, uvfix=pal_uv(TEAL), axis=(0, 0, 1))

# --- plinths ---
for sx in (-1, 1):
    xc = sx * 1.235
    cbox(S, R, (xc, 0.15, 0.02), (0.75, 0.30, 0.80), bev=0.025)
    cbox(S, G, (xc, 0.32, 0.02), (0.77, 0.04, 0.84), bev=0.012)
    cbox(S, D, (xc, 0.15, 0.425), (0.58, 0.18, 0.012), bev=0.003)
    cbox(S, D, (xc, 0.15, -0.385), (0.58, 0.18, 0.012), bev=0.003)
    for i, bx in enumerate((-0.2, 0.0, 0.2)):
        bulb(S, BA if i % 2 else BB, (xc + bx, 0.15, 0.431), (0, 0, 1), r=0.018)
    cbox(S, C, (xc, 0.012, 0.02), (0.77, 0.024, 0.84), bev=0.008)


# --- towers ---
def panel(face, lat_c, cy, w, h, axis, sgn):
    t, fr = 0.012, 0.022
    if axis == 'z':
        P3 = lambda la, up, out: V((la, up, face + sgn * out))
        sz = lambda a, b, c: (a, b, c)
    else:
        P3 = lambda la, up, out: V((face + sgn * out, up, la))
        sz = lambda a, b, c: (c, b, a)
    cbox(S, D, P3(lat_c, cy, t / 2), sz(w, h, t), bev=0.003)
    for dy in (-1, 1):
        cbox(S, G, P3(lat_c, cy + dy * (h / 2 + fr / 2), 0.012), sz(w + 2 * fr, fr, 0.024), bev=0.006)
    for dx in (-1, 1):
        cbox(S, G, P3(lat_c + dx * (w / 2 + fr / 2), cy, 0.012), sz(fr, h, 0.024), bev=0.006)


def post(x, z, y0, y1, r=0.038):
    L = y1 - y0
    c = (x, y0, z)
    lathe(S, G, [(0, 0), (r * 1.3, 0), (r * 1.3, 0.05), (r * 1.05, 0.07), (r * 1.2, 0.09), (r * 0.8, 0.12), (0, 0.12)], c, seg=10, vs=2)
    lathe(S, PP, [(0, 0.12), (r * 0.8, 0.12), (r * 0.82, L - 0.14), (0, L - 0.14)], c, seg=10, vs=0, twist=1.5)
    for f in (0.36, 0.68):
        hh = f * L
        lathe(S, G, [(r * 0.8, hh - 0.03), (r * 1.15, hh - 0.018), (r * 1.25, hh), (r * 1.15, hh + 0.018), (r * 0.8, hh + 0.03)], c, seg=10, vs=2)
    lathe(S, G, [(0, L - 0.14), (r * 0.82, L - 0.14), (r * 1.2, L - 0.09), (r * 1.0, L - 0.06), (r * 1.35, L - 0.03), (r * 1.35, L), (0, L)], c, seg=10, vs=2)


def tower_block(x0, x1, y0, y1, panels=True):
    xc, w = (x0 + x1) / 2, x1 - x0
    cbox(S, R, (xc, (y0 + y1) / 2, 0), (w, y1 - y0, 0.56), bev=0.014)
    if panels:
        ph = y1 - y0 - 0.16
        for sg in (1, -1):
            panel(sg * 0.28, xc, (y0 + y1) / 2, w - 0.12, ph, 'z', sg)
        side = x0 if x0 < 0 else x1
        sgx = -1 if x0 < 0 else 1
        panel(side, 0.0, (y0 + y1) / 2, 0.40, ph, 'x', sgx)


for sx in (-1, 1):
    x0, x1 = (-1.58, -1.12) if sx < 0 else (1.12, 1.58)
    for px in (x0 + 0.015, x1 - 0.015):
        for pz in (0.27, -0.27):
            yt = 2.62 if sx < 0 else 2.95
            post(px, pz, 0.34, yt)

# left tower: tall cabinet
tower_block(-1.58, -1.12, 0.34, 1.32)
tower_block(-1.58, -1.12, 1.32, 2.62)
cbox(S, G, (-1.35, 2.65, 0), (0.50, 0.06, 0.62), bev=0.014)
cbox(S, C, (-1.35, 2.71, 0), (0.46, 0.06, 0.58), bev=0.014)
for i, bx in enumerate((-0.15, 0.0, 0.15)):
    bulb(S, BA if i % 2 else BB, (-1.35 + bx, 2.65, 0.312), (0, 0, 1), r=0.018)
# left turret: octagonal painted drum, striped tent cone with scalloped hem, finial
TX = -1.344
lathe(S, D, [(0, 2.74), (0.215, 2.74), (0.215, 3.06), (0, 3.06)], (TX, 0, 0), seg=8, us=1.2, vs=UVS, rot0=math.pi / 8)
lathe(S, G, [(0.2, 2.735), (0.235, 2.745), (0.238, 2.77), (0.21, 2.78)], (TX, 0, 0), seg=16, vs=2)
lathe(S, G, [(0.2, 3.02), (0.235, 3.03), (0.238, 3.06), (0.2, 3.07)], (TX, 0, 0), seg=16, vs=2)
for i in range(8):
    a = TAU * i / 8 + math.pi / 8
    d = V((math.cos(a), 0, math.sin(a)))
    p = V((TX, 2.9, 0)) + d * 0.199
    if p.x - 0.03 > -1.62:
        bulb(S, BA if i % 2 else BB, p, d, r=0.018)
cone = [(0, 3.07), (0.255, 3.07), (0.262, 3.10)]
for k in range(1, 11):
    t = k / 10
    cone.append((0.262 * (1 - t) ** 1.55 + 0.012 * (1 - t), 3.10 + 0.85 * t))
cone[-1] = (0, 3.95)
lathe(S, PP, cone, (TX, 0, 0), seg=16, us=1, vs=0)
lathe(S, PP, [(0.264, 2.98), (0.262, 3.10)], (TX, 0, 0), seg=32, us=2, vs=0, hf=lambda th, i: 0.04 * abs(math.sin(4 * th)) if i == 0 else 0.0)
tube(S, G, [(TX + 0.264 * math.cos(TAU * k / 32), 3.098, 0.264 * math.sin(TAU * k / 32)) for k in range(33)], 0.008, seg=6, us=4)
lathe(S, G, [(0, 3.93), (0.03, 3.94), (0.048, 3.985), (0.04, 4.03), (0.012, 4.06), (0, 4.07)], (TX, 0, 0), seg=12, vs=2)
rod(S, G, (TX, 4.05, 0), (TX, 4.31, 0), 0.008, seg=6)
ball(S, G, (TX, 4.315, 0), 0.016, seg=8, rows=4)

# right tower: lower cabinet, clockwork window, upper cabinet, music box
tower_block(1.12, 1.58, 0.34, 1.10)
tower_block(1.12, 1.58, 2.40, 2.95)
cbox(S, D, (1.35, 1.75, -0.14), (0.44, 1.30, 0.28), bev=0.01)  # back plate (painted)
for px in (1.14, 1.56):
    cbox(S, C, (px, 1.75, 0.0), (0.04, 1.30, 0.56), bev=0.01)
cbox(S, G, (1.35, 1.12, 0.0), (0.48, 0.04, 0.60), bev=0.01)
cbox(S, G, (1.35, 2.38, 0.0), (0.48, 0.04, 0.60), bev=0.01)
# clock medallion on upper cabinet
lathe(S, G, [(0.06, 0.29), (0.10, 0.29), (0.11, 0.305), (0.095, 0.318), (0.06, 0.312)], (1.35, 2.67, 0), axis=(0, 0, 1), seg=24, vs=2)
lathe(S, PL, [(0, 0.29), (0.065, 0.29), (0.06, 0.305), (0, 0.31)], (1.35, 2.67, 0), axis=(0, 0, 1), seg=24, uvfix=pal_uv(TEAL))
lathe(S, PL, [(0, 0.309), (0.05, 0.309), (0, 0.318)], (1.35, 2.67, 0), axis=(0, 0, 1), seg=40, uvfix=pal_uv(SUN),
      rf=lambda th, i: 0.45 + 0.55 * abs(math.cos(4 * th)) ** 3 if i == 1 else 1.0)
cbox(S, G, (1.35, 2.97, 0), (0.50, 0.05, 0.62), bev=0.014)
for i, bx in enumerate((-0.15, 0.0, 0.15)):
    bulb(S, BA if i % 2 else BB, (1.35 + bx, 2.97, 0.312), (0, 0, 1), r=0.018)
# gear axles
rod(S, G, (1.27, 2.08, 0.0), (1.27, 2.08, 0.30), 0.016, seg=8)
rod(S, G, (1.443, 1.780, 0.0), (1.443, 1.780, 0.30), 0.012, seg=8)  # final pass: re-centred for tooth clearance
rod(S, G, (1.33, 1.62, 0.0), (1.33, 1.62, 0.18), 0.012, seg=8)  # final pass: pendulum axle moved off cabinet post
# music box shell (open top)
MB_Y0, MB_Y1 = 2.995, 3.31
cbox(S, C, (1.365, MB_Y0 + 0.02, 0.01), (0.44, 0.04, 0.50), bev=0.01)
cbox(S, D, (1.365, (MB_Y0 + MB_Y1) / 2, 0.245), (0.44, MB_Y1 - MB_Y0, 0.03), bev=0.008)
cbox(S, D, (1.365, (MB_Y0 + MB_Y1) / 2, -0.225), (0.44, MB_Y1 - MB_Y0, 0.03), bev=0.008)
for px in (1.16, 1.57):
    cbox(S, D, (px, (MB_Y0 + MB_Y1) / 2, 0.01), (0.03, MB_Y1 - MB_Y0, 0.50), bev=0.008)
for px in (1.16, 1.57):
    for pz in (-0.225, 0.245):
        ball(S, G, (px, MB_Y1 + 0.005, pz), 0.022, seg=8, rows=4)
cbox(S, G, (1.365, MB_Y1 - 0.012, 0.262), (0.44, 0.022, 0.012), bev=0.004)
cbox(S, G, (1.365, MB_Y0 + 0.05, 0.262), (0.44, 0.022, 0.012), bev=0.004)

# --- spandrel wall (painted), with gold scrolls ---
YF = lambda xa: 3.66 - (xa - 0.66) / (1.13 - 0.66) * 0.26


def wall(xs, top):
    rows_f, uv_f = [], []
    for i in range(5):
        rowp, rowu = [], []
        for x in xs:
            xa = abs(x)
            yb = SPRING + math.sqrt(max(0.0, 1.07 ** 2 - x * x)) if xa < 1.07 else SPRING
            yt = top(xa)
            y = yb + (yt - yb) * i / 4
            rowp.append(V((x, y, 0.10)))
            rowu.append((x * UVS, y * UVS))
        rows_f.append(rowp)
        uv_f.append(rowu)
    S.grid(D, rows_f, uv_f, smooth=False)
    rows_b = [[V((p.x, p.y, -0.17)) for p in reversed(r)] for r in rows_f]
    uv_b = [[(-u[0], u[1]) for u in reversed(r)] for r in uv_f]
    S.grid(R, rows_b, uv_b, smooth=False)


wall([-0.66 + 1.32 * k / 30 for k in range(31)], lambda xa: 3.095)
wall([-1.13 + 0.47 * k / 10 for k in range(11)], lambda xa: YF(xa) + 0.05)
wall([0.66 + 0.47 * k / 10 for k in range(11)], lambda xa: YF(xa) + 0.05)
cbox(S, G, (0, 3.105, -0.035), (1.34, 0.035, 0.30), bev=0.01)
for sx in (-1, 1):
    pts = []
    for k in range(46):
        t = k / 45
        a = sx * (TAU * 2.1 * t) + (math.pi if sx < 0 else 0)
        rr = 0.075 * (1 - 0.85 * t)
        pts.append((sx * 0.975 + rr * math.cos(a) * 1.0, 2.6 + rr * math.sin(a), 0.115))
    tube(S, G, pts, 0.008, seg=6, us=4)
    ball(S, G, pts[-1], 0.014, seg=8, rows=4)

# --- awnings: striped tent wings either side of the wheel, scalloped valance with bulbs ---
for sx in (-1, 1):
    xa_list = [0.66 + 0.47 * k / 16 for k in range(17)]
    xs = sorted([sx * xa for xa in xa_list])
    zf, zb = 0.38, -0.22
    rows, uvs = [], []
    for i in range(5):
        z = zf + (zb - zf) * i / 4
        rp, ru = [], []
        for x in xs:
            xa = abs(x)
            front = 1 - i / 4
            sag = 0.018 * math.sin(math.pi * (xa - 0.66) / 0.235) ** 2 * front
            y = YF(xa) + (zf - z) / (zf - zb) * 0.10 - sag
            rp.append(V((x, y, z)))
            ru.append((x / 0.47, z))
        rows.append(rp)
        uvs.append(ru)
    S.grid(PP, rows, uvs)
    under = [[p + V((0, -0.012, 0)) for p in reversed(r)] for r in reversed(rows)]
    uu = [list(reversed(r)) for r in reversed(uvs)]
    S.grid(PP, under, uu)
    # valance
    hw = 0.47 / 8
    xv = [0.66 + 0.47 * k / 32 for k in range(33)]
    xvs = sorted([sx * xa for xa in xv])
    vr, vu = [], []
    for i in range(4):
        rp, ru = [], []
        for x in xvs:
            xa = abs(x)
            kk = min(int((xa - 0.66) / (2 * hw)), 3)
            xc = 0.66 + hw * (2 * kk + 1)
            q = (xa - xc) / hw
            yb = YF(xa) - 0.11 - 0.035 * math.sqrt(max(0.0, 1 - q * q))
            yt = YF(xa) + 0.005
            y = yb + (yt - yb) * i / 3
            z = 0.40 + 0.012 * math.cos(math.pi * q) * (1 - i / 3)
            rp.append(V((x, y, z)))
            ru.append((x / 0.47, y))
        vr.append(rp)
        vu.append(ru)
    S.grid(PP, vr, vu)
    vb = [[p + V((0, 0, -0.006)) for p in reversed(r)] for r in vr]
    S.grid(PP, vb, [list(reversed(r)) for r in vu])
    for kk in range(4):
        xc = 0.66 + hw * (2 * kk + 1)
        bulb(S, BA if kk % 2 else BB, (sx * xc, YF(xc) - 0.148, 0.41), (0, -1, 0), r=0.018)
    tube(S, G, [(sx * xa, YF(xa) + 0.008, 0.405) for xa in xv[::2]], 0.011, seg=6, us=4)
    # inner tent pole + finial
    post(sx * 0.66, 0.38, 2.80, YF(0.66) + 0.03, r=0.026)
    ball(S, G, (sx * 0.66, YF(0.66) + 0.075, 0.38), 0.032, seg=10, rows=5)
    bulb(S, BA, (sx * 0.66, YF(0.66) + 0.105, 0.38), (0, 1, 0), r=0.02)

# --- Ferris wheel support legs + axle (static) ---
HUBC = V((0, 3.86, 0.0))
for zl in (0.17, -0.17):
    for sx in (-1, 1):
        rod(S, C, (sx * 0.42, 3.11, zl), (sx * 0.03, HUBC.y, zl), 0.022, seg=8)
        lathe(S, G, [(0.02, -0.025), (0.032, -0.012), (0.034, 0.0), (0.032, 0.012), (0.02, 0.025)],
              V((sx * 0.42, 3.11, zl)).lerp(V((sx * 0.03, HUBC.y, zl)), 0.5), axis=(V((sx * 0.03, HUBC.y, zl)) - V((sx * 0.42, 3.11, zl))), seg=8, vs=2)
    rod(S, C, (-0.27, 3.42, zl), (0.27, 3.42, zl), 0.013, seg=6)
lathe(S, G, [(0, -0.21), (0.035, -0.21), (0.045, -0.19), (0.028, -0.17), (0.028, 0.17), (0.045, 0.19), (0.035, 0.215), (0, 0.215)], HUBC, axis=(0, 0, 1), seg=12, vs=2)

# --- nameplate: plum lacquer board, gold frame, painted marquee backing with bulbs, brackets ---
NCX, NCY = 0.0, 2.995


def stadium(a, R_, n_arc=12, n_edge=10):
    pts, nr = [], []
    for k in range(n_edge):
        x = -a + 2 * a * k / n_edge
        pts.append(V((NCX + x, NCY + R_, 0)))
        nr.append(V((0, 1, 0)))
    for k in range(n_arc + 1):
        t = math.pi / 2 - math.pi * k / n_arc
        pts.append(V((NCX + a + R_ * math.cos(t), NCY + R_ * math.sin(t), 0)))
        nr.append(V((math.cos(t), math.sin(t), 0)))
    for k in range(1, n_edge):
        x = a - 2 * a * k / n_edge
        pts.append(V((NCX + x, NCY - R_, 0)))
        nr.append(V((0, -1, 0)))
    for k in range(n_arc):
        t = -math.pi / 2 - math.pi * k / n_arc
        pts.append(V((NCX - a + R_ * math.cos(t), NCY + R_ * math.sin(t), 0)))
        nr.append(V((math.cos(t), math.sin(t), 0)))
    return pts, nr


def slab(mat_face, mat_side, a, R_, zb, zf, us=UVS):
    pts, nr = stadium(a, R_)
    front = [p + V((0, 0, zf)) for p in reversed(pts)]
    S.poly(mat_face, front, [(p.x * us, p.y * us) for p in front])
    back = [p + V((0, 0, zb)) for p in pts]
    S.poly(mat_side, back, [(p.x * us, p.y * us) for p in back])
    sweep(S, mat_side, pts, nr, [(0, zf), (0, zb)], closed=True, us=us, vs=us)
    return pts, nr


bp_, bn_ = slab(D, C, 0.84, 0.205, 0.44, 0.47)
sweep(S, G, bp_, bn_, arc_prof(-0.003, 0.47, 0.011, math.pi, 0.0, 4) + [(0.008, 0.44)], closed=True, us=3, vs=3)
ring = [p + n * -0.026 + V((0, 0, 0.47)) for p, n in zip(bp_ + [bp_[0]], bn_ + [bn_[0]])]
for i, (p, n) in enumerate(resample(ring, bn_ + [bn_[0]], 0.172, 0.05)):
    if i >= 27:
        break
    bulb(S, BA if i % 2 else BB, p, (0, 0, 1), r=0.017)
np_, nn_ = slab(NP, NP, 0.80, 0.16, 0.47, 0.54, us=1.0)
sweep(S, G, np_, nn_, [(-0.048, 0.54), (-0.044, 0.553), (-0.035, 0.562), (-0.025, 0.566), (-0.015, 0.562), (-0.006, 0.553), (-0.002, 0.542), (0.0, 0.47)], closed=True, us=3, vs=3)
for sx in (-1, 1):
    mc = (sx * 0.885, NCY, 0)
    lathe(S, G, [(0, 0.54), (0.056, 0.54), (0.06, 0.55), (0.046, 0.561), (0.028, 0.566), (0, 0.567)], mc, axis=(0, 0, 1), seg=32, vs=2,
          rf=lambda th, i: 0.82 + 0.18 * abs(math.cos(3 * th)) if i in (1, 2, 3) else 1.0)
    bulb(S, BA, (sx * 0.885, NCY, 0.562), (0, 0, 1), r=0.02)
    for by in (2.87, 3.12):
        cbox(S, G, (sx * 0.52, by, 0.27), (0.035, 0.035, 0.36), bev=0.008)
    rod(S, G, (sx * 0.60, YF(0.66) - 0.13, 0.30), (sx * 0.60, 3.20, 0.45), 0.007, seg=6)

# ---------------------------------------------------------------- animated parts
ANIM = []  # (part, parent_name)

# Ferris wheel
W = Part('Ferris_Wheel', HUBC)
RIM_R = 0.55
for zr in (0.08, -0.08):
    cp_, cn_, cb_ = [], [], []
    for k in range(64):
        a = -TAU * k / 64
        cp_.append(HUBC + V((RIM_R * math.cos(a), RIM_R * math.sin(a), zr)))
        cn_.append(V((math.cos(a), math.sin(a), 0)))
    rprof = [(-0.018, -0.010), (-0.018, 0.010), (-0.010, 0.016), (0.010, 0.016), (0.018, 0.010), (0.018, -0.010), (0.010, -0.016), (-0.010, -0.016), (-0.018, -0.010)]
    sweep(W, PL, cp_, cn_, rprof, closed=True, uvfix=pal_uv(CHERRY))
    ip = [HUBC + V((0.30 * math.cos(-TAU * k / 40), 0.30 * math.sin(-TAU * k / 40), zr)) for k in range(41)]
    tube(W, PL, ip, 0.009, seg=6, uvfix=pal_uv(GOLDS))
    for k in range(16):
        a = TAU * k / 16
        off = 0.22 if k % 2 else -0.22
        h0 = HUBC + V((0.075 * math.cos(a + off), 0.075 * math.sin(a + off), zr * 0.9))
        h1 = HUBC + V(((RIM_R - 0.015) * math.cos(a), (RIM_R - 0.015) * math.sin(a), zr))
        rod(W, PL, h0, h1, 0.0065, seg=5, uvfix=pal_uv(CREAM), caps=False)
    nb = 24 if zr > 0 else 8
    for k in range(nb):
        a = TAU * (k + 0.5) / nb
        sg = 1 if zr > 0 else -1
        bulb(W, PL, HUBC + V(((RIM_R) * math.cos(a), RIM_R * math.sin(a), zr + sg * 0.014)), (0, 0, sg), r=0.017,
             uvfix=pal_uv(BULBW if k % 2 else BULBR), socket=PL, suv=pal_uv(GOLDS))
# zig-zag cross ties and cabin axles
for k in range(8):
    a = TAU * k / 8 + math.pi / 2
    p = HUBC + V((0.52 * math.cos(a), 0.52 * math.sin(a), 0))
    rod(W, PL, p + V((0, 0, -0.085)), p + V((0, 0, 0.085)), 0.008, seg=6, uvfix=pal_uv(GOLDS))
    a2 = a + TAU / 16
    q = HUBC + V((RIM_R * math.cos(a2), RIM_R * math.sin(a2), 0))
    rod(W, PL, q + V((0, 0, -0.08)), q + V((0, 0, 0.08)), 0.006, seg=5, uvfix=pal_uv(CHERRY))
lathe(W, PL, [(0, -0.10), (0.06, -0.10), (0.075, -0.085), (0.075, 0.085), (0.06, 0.10), (0, 0.10)], HUBC, axis=(0, 0, 1), seg=16, uvfix=pal_uv(GOLDS))
lathe(W, PL, [(0, 0.10), (0.13, 0.10), (0.10, 0.118), (0.04, 0.13), (0, 0.134)], HUBC, axis=(0, 0, 1), seg=48, uvfix=pal_uv(HUB),
      rf=lambda th, i: (0.45 + 0.55 * max(0.0, math.cos(4 * th)) ** 2) if i in (1, 2) else 1.0)
lathe(W, PL, [(0, -0.10), (0.04, -0.13), (0.10, -0.118), (0.13, -0.10), (0, -0.10)][::-1], HUBC, axis=(0, 0, 1), seg=24, uvfix=pal_uv(MAG))
ANIM.append((W, None))

CAB_COL = [TEAL, PEACH, LAV, SUN, MINT, MAG, SKY, ORANGE]
CABINS = []
for k in range(8):
    a = TAU * k / 8 + math.pi / 2
    piv = HUBC + V((0.52 * math.cos(a), 0.52 * math.sin(a), 0))
    cb = Part('Cabin_%02d' % (k + 1), piv)
    o = piv
    lathe(cb, PL, [(0.006, -0.012), (0.014, -0.012), (0.014, 0.012), (0.006, 0.012)], o, axis=(0, 0, 1), seg=8, uvfix=pal_uv(GOLDS))
    rod(cb, PL, o + V((0, -0.012, 0)), o + V((0, -0.04, 0)), 0.005, seg=5, uvfix=pal_uv(GOLDS))
    rc = CHERRY if k % 2 == 0 else CREAM
    lathe(cb, PL, [(0, -0.074), (0.058, -0.074), (0.062, -0.068), (0.05, -0.056), (0.026, -0.045), (0, -0.038)], o, seg=10, uvfix=pal_uv(rc),
          hf=lambda th, i: 0.006 * math.cos(5 * th) if i in (1, 2) else 0.0)
    ball(cb, PL, o + V((0, -0.036, 0)), 0.009, seg=6, rows=3, uvfix=pal_uv(GOLDS))
    for j in range(4):
        aa = TAU * j / 4 + math.pi / 4
        rod(cb, PL, o + V((0.04 * math.cos(aa), -0.072, 0.04 * math.sin(aa))), o + V((0.044 * math.cos(aa), -0.102, 0.044 * math.sin(aa))), 0.0035, seg=4, uvfix=pal_uv(GOLDS), caps=False)
    lathe(cb, PL, [(0, -0.148), (0.038, -0.148), (0.052, -0.138), (0.056, -0.112), (0.058, -0.100), (0.044, -0.104), (0, -0.104)], o, seg=12, uvfix=pal_uv(CAB_COL[k]))
    lathe(cb, PL, [(0.052, -0.106), (0.061, -0.104), (0.062, -0.097), (0.052, -0.096)], o, seg=12, uvfix=pal_uv(GOLDS))
    bulb(cb, PL, o + V((0, -0.147, 0)), (0, -1, 0), r=0.011, uvfix=pal_uv(BULBW if k % 2 else BULBR), socket=PL, suv=pal_uv(GOLDS))
    ANIM.append((cb, 'Ferris_Wheel'))
    CABINS.append(cb.name)

# Bells (left gallery)
BAR_Y, BAR_Z = 2.575, 0.56
rod(S, G, (-1.575, BAR_Y, BAR_Z), (-1.125, BAR_Y, BAR_Z), 0.013, seg=8)
for bx in (-1.575, -1.125):
    ball(S, G, (bx, BAR_Y, BAR_Z), 0.022, seg=8, rows=4)
for bx in (-1.54, -1.16):
    cbox(S, C, (bx, BAR_Y + 0.02, 0.43), (0.03, 0.03, 0.27), bev=0.008)
    tube(S, G, [(bx, 2.36, 0.285), (bx, 2.42, 0.36), (bx, 2.50, 0.47), (bx, 2.56, 0.545)], 0.009, seg=6)
BELLS = []
for k, (bx, Rb, col, ln) in enumerate([(-1.47, 0.080, TEAL, 0.05), (-1.335, 0.064, LAV, 0.09), (-1.215, 0.054, PEACH, 0.03)]):
    piv = V((bx, BAR_Y, BAR_Z))
    bl = Part('Bell_%d' % (k + 1), piv)
    lathe(bl, PL, [(0.005, -0.016), (0.019, -0.016), (0.019, 0.016), (0.005, 0.016)], piv, axis=(1, 0, 0), seg=8, uvfix=pal_uv(GOLDS))
    top = -0.016 - ln
    rod(bl, PL, piv + V((0, -0.014, 0)), piv + V((0, top, 0)), 0.006, seg=6, uvfix=pal_uv(GOLDS))
    Hb = 1.25 * Rb
    outer = [(0.92, 1.0), (0.72, 0.9), (0.58, 0.62), (0.52, 0.35), (0.5, 0.12), (0.42, 0.02), (0.0, 0.0)]
    prof = [(0.0, top - 0.12 * Hb), (0.44 * Rb, top - 0.14 * Hb), (0.5 * Rb, top - 0.5 * Hb), (0.62 * Rb, top - 0.8 * Hb), (0.86 * Rb, top - 0.97 * Hb),
            (1.0 * Rb, top - 1.03 * Hb)]
    prof += [(r * Rb, top - h * Hb) for r, h in outer]
    lathe(bl, PL, prof, piv, seg=16, uvfix=pal_uv(col))
    lathe(bl, PL, [(0.9 * Rb, top - 0.9 * Hb), (1.04 * Rb, top - 0.94 * Hb), (1.06 * Rb, top - 1.0 * Hb), (1.0 * Rb, top - 1.05 * Hb), (0.86 * Rb, top - 0.99 * Hb)][::-1],
          piv, seg=16, uvfix=pal_uv(GOLDS))
    ball(bl, PL, piv + V((0, top + 0.006, 0)), 0.016, seg=8, rows=4, uvfix=pal_uv(GOLDS))
    rod(bl, PL, piv + V((0, top - 0.1 * Hb, 0)), piv + V((0, top - 0.95 * Hb, 0)), 0.004, seg=4, uvfix=pal_uv(GOLDS))
    ball(bl, PL, piv + V((0, top - 1.02 * Hb, 0)), 0.22 * Rb, seg=8, rows=4, uvfix=pal_uv(GOLDS))
    ANIM.append((bl, None))
    BELLS.append(bl.name)

# Clockwork gears + pendulum
GB = Part('Clock_Gear_Big', (1.27, 2.08, 0.33))


def gear(P, c, r_root, r_tip, r_in, N, th, sw):
    def rf(t, i):
        if i in (1, 2):
            s = math.sin(N * t)
            x = min(1.0, max(0.0, (s + 0.3) / 0.6))
            return (r_root + (r_tip - r_root) * x * x * (3 - 2 * x)) / r_root
        return 1.0
    lathe(P, PL, [(r_in, -th), (r_root, -th), (r_root, th), (r_in, th), (r_in, -th)], c, axis=(0, 0, 1), seg=N * 8, rf=rf, uvfix=pal_uv(sw))


gear(GB, GB.pivot, 0.215, 0.242, 0.17, 18, 0.028, IRON)
for k in range(6):
    a = TAU * k / 6
    cbox(GB, PL, GB.pivot + V((0.115 * math.cos(a), 0.115 * math.sin(a), 0)), (0.13, 0.026, 0.03), bev=0.006, rot=Matrix.Rotation(a, 3, 'Z'), uvfix=pal_uv(IRON))
lathe(GB, PL, [(0, -0.035), (0.05, -0.035), (0.058, -0.02), (0.058, 0.02), (0.045, 0.04), (0, 0.045)], GB.pivot, axis=(0, 0, 1), seg=16, uvfix=pal_uv(GOLDS))
lathe(GB, PL, [(0.172, 0.03), (0.182, 0.034), (0.192, 0.03)], GB.pivot, axis=(0, 0, 1), seg=48, uvfix=pal_uv(GOLDS))
ANIM.append((GB, None))
GS = Part('Clock_Gear_Small', (1.443, 1.780, 0.33))  # centre distance 0.346: >=4mm tooth clearance at all rotation phases
gear(GS, GS.pivot, 0.098, 0.124, 0.02, 9, 0.024, GOLDS)
lathe(GS, PL, [(0, -0.03), (0.035, -0.03), (0.04, 0.0), (0.03, 0.034), (0, 0.04)], GS.pivot, axis=(0, 0, 1), seg=12, uvfix=pal_uv(CHERRY))
for k in range(5):
    a = TAU * k / 5
    ball(GS, PL, GS.pivot + V((0.065 * math.cos(a), 0.065 * math.sin(a), 0.026)), 0.011, seg=6, rows=3, uvfix=pal_uv(TEAL))
ANIM.append((GS, None))
PD = Part('Clock_Pendulum', (1.33, 1.62, 0.18))  # bob clears x=1.16 post at full +/-0.22 swing
rod(PD, PL, PD.pivot + V((0, 0.02, 0)), PD.pivot + V((0, -0.36, 0)), 0.007, seg=6, uvfix=pal_uv(GOLDS))
lathe(PD, PL, [(0, -0.016), (0.052, -0.016), (0.062, 0.0), (0.052, 0.016), (0, 0.016)], PD.pivot + V((0, -0.37, 0)), axis=(0, 0, 1), seg=20, uvfix=pal_uv(GOLDS))
lathe(PD, PL, [(0, 0.016), (0.04, 0.016), (0, 0.024)], PD.pivot + V((0, -0.37, 0)), axis=(0, 0, 1), seg=20, uvfix=pal_uv(MAG))
lathe(PD, PL, [(0, -0.02), (0.022, -0.02), (0.022, 0.02), (0, 0.02)], PD.pivot, axis=(0, 0, 1), seg=10, uvfix=pal_uv(CHERRY))
ANIM.append((PD, None))

# Music box lid (hinged at back) and rising carousel
LID = Part('MusicBox_Lid', (1.365, MB_Y1, -0.245))
lp = LID.pivot
cbox(LID, PL, lp + V((0, 0.025, 0.265)), (0.45, 0.04, 0.53), bev=0.01, uvfix=pal_uv(CHERRY))
cbox(LID, PL, lp + V((0, 0.003, 0.265)), (0.40, 0.006, 0.48), bev=0.002, uvfix=pal_uv(TEAL))
cbox(LID, PL, lp + V((0, 0.048, 0.265)), (0.39, 0.012, 0.47), bev=0.004, uvfix=pal_uv(GOLDS))
lathe(LID, PL, [(0, 0.054), (0.13, 0.054), (0.12, 0.08), (0.08, 0.105), (0.03, 0.118), (0, 0.12)], lp + V((0, 0, 0.265)), seg=16, uvfix=pal_uv(CREAM),
      hf=lambda th, i: 0.01 * math.cos(8 * th) if i in (1, 2) else 0.0)
lathe(LID, PL, [(0, 0.118), (0.02, 0.12), (0.03, 0.14), (0.015, 0.16), (0, 0.165)], lp + V((0, 0, 0.265)), seg=10, uvfix=pal_uv(GOLDS))
for cx in (-0.18, 0.18):
    for cz in (0.06, 0.47):
        bulb(LID, PL, lp + V((cx, 0.054, cz)), (0, 1, 0), r=0.014, uvfix=pal_uv(BULBW if cz > 0.2 else BULBR), socket=PL, suv=pal_uv(GOLDS))
ANIM.append((LID, None))

CAR = Part('MusicBox_Carousel', (1.365, 3.02, 0.01))
cp0 = CAR.pivot
lathe(CAR, PL, [(0, 0.0), (0.15, 0.0), (0.155, 0.015), (0.14, 0.025), (0, 0.025)], cp0, seg=20, uvfix=pal_uv(GOLDS))
rod(CAR, PL, cp0, cp0 + V((0, 0.24, 0)), 0.012, seg=8, uvfix=pal_uv(GOLDS))
lathe(CAR, PL, [(0, 0.195), (0.16, 0.195), (0.165, 0.205), (0.06, 0.25), (0.0, 0.272)], cp0, seg=16, uvfix=pal_uv(CHERRY),
      hf=lambda th, i: -0.008 * abs(math.sin(4 * th)) if i == 1 else 0.0)
ball(CAR, PL, cp0 + V((0, 0.275, 0)), 0.014, seg=8, rows=4, uvfix=pal_uv(BULBW))
for j in range(4):
    a = TAU * j / 4
    q = cp0 + V((0.105 * math.cos(a), 0, 0.105 * math.sin(a)))
    rod(CAR, PL, q + V((0, 0.025, 0)), q + V((0, 0.195, 0)), 0.004, seg=4, uvfix=pal_uv(GOLDS), caps=False)
    tdir = V((-math.sin(a), 0, math.cos(a)))
    hc = q + V((0, 0.09 + 0.02 * (j % 2), 0))
    lathe(CAR, PL, [(0, -0.035), (0.016, -0.03), (0.02, 0.0), (0.016, 0.03), (0, 0.035)], hc, axis=tdir, seg=8, uvfix=pal_uv([TEAL, LAV, PEACH, MINT][j]))
    ball(CAR, PL, hc + tdir * 0.038 + V((0, 0.022, 0)), 0.013, seg=6, rows=3, uvfix=pal_uv([TEAL, LAV, PEACH, MINT][j]))
ANIM.append((CAR, None))

# turret pennant
PN = Part('Turret_Pennant', (TX, 4.13, 0.0))
pv = PN.pivot
pts = [pv + V((0.0, 0.17, 0)), pv + V((0.23, 0.115, 0)), pv + V((0.0, 0.05, 0))]
for zz, order in ((0.004, pts), (-0.004, pts[::-1])):
    PN.poly(PL, [p + V((0, 0, zz)) for p in order], [pal_uv(MAG)] * 3)
lathe(PN, PL, [(0.009, 0.04), (0.014, 0.045), (0.014, 0.175), (0.009, 0.18)], pv, seg=6, uvfix=pal_uv(GOLDS))
ANIM.append((PN, None))

print('geometry', round(time.time() - T0, 2))

# ---------------------------------------------------------------- objects
root = bpy.data.objects.new('Bellworks', None)
COLL.objects.link(root)
OBJS = {}


def make_obj(part, parent_obj, parent_pivot):
    names = list(part.m.keys())
    verts, faces, uvs, mi, sm = [], [], [], [], []
    for k, mn in enumerate(names):
        d = part.m[mn]
        off = len(verts)
        verts += [B(p - part.pivot) for p in d['v']]
        uvs += d['uv']
        faces += [[i + off for i in f] for f in d['f']]
        mi += [k] * len(d['f'])
        sm += d['sm']
    me = bpy.data.meshes.new(part.name + '_Mesh')
    me.from_pydata(verts, [], faces)
    for mn in names:
        me.materials.append(MATS[mn])
    me.polygons.foreach_set('material_index', mi)
    me.polygons.foreach_set('use_smooth', sm)
    uvl = me.uv_layers.new(name='UVMap')
    lv = np.zeros(len(me.loops), np.int64)
    me.loops.foreach_get('vertex_index', lv)
    uva = np.array(uvs, np.float32)[lv]
    uvl.data.foreach_set('uv', uva.ravel())
    try:
        me.set_sharp_from_angle(angle=math.radians(46))
    except Exception:
        pass
    me.update()
    ob = bpy.data.objects.new(part.name, me)
    COLL.objects.link(ob)
    ob.parent = parent_obj
    ob.location = B(part.pivot - V(parent_pivot))
    OBJS[part.name] = (ob, part)
    return ob


make_obj(S, root, (0, 0, 0))
for part, parent in ANIM:
    if parent:
        pob, ppart = OBJS[parent]
        make_obj(part, pob, ppart.pivot)
    else:
        make_obj(part, root, (0, 0, 0))
bpy.context.view_layer.update()
print('objects', round(time.time() - T0, 2))

# ---------------------------------------------------------------- AO -> COLOR_0
allv, allf = [], []
for name, (ob, part) in OBJS.items():
    mw = ob.matrix_world
    base = len(allv)
    allv += [mw @ v.co for v in ob.data.vertices]
    allf += [[base + i for i in p.vertices] for p in ob.data.polygons]
bvh = BVHTree.FromPolygons(allv, allf, epsilon=0.0)
NR = 10
DIRS = []
for k in range(NR):
    u1 = (k + 0.5) / NR
    r = math.sqrt(u1)
    ph = k * 2.399963
    DIRS.append(V((r * math.cos(ph), r * math.sin(ph), math.sqrt(max(0.0, 1 - u1)))))
MAXD = 0.45
for name, (ob, part) in OBJS.items():
    me = ob.data
    mw = ob.matrix_world
    m3 = mw.to_3x3()
    nv = len(me.vertices)
    emis = np.zeros(nv, bool)
    for p in me.polygons:
        if me.materials[p.material_index].name in EMISSIVE and me.materials[p.material_index].name != PL:
            for vi in p.vertices:
                emis[vi] = True
    cols = np.ones((nv, 4), np.float32)
    for i, v in enumerate(me.vertices):
        if emis[i]:
            continue
        p = mw @ v.co
        n = (m3 @ v.normal).normalized()
        t1, t2, _ = axis_frame(n)
        occ = 0.0
        o = p + n * 0.004
        for d in DIRS:
            wd = t1 * d.x + t2 * d.y + n * d.z
            hit = bvh.ray_cast(o, wd, MAXD)
            if hit[0] is not None:
                occ += 1.0 - 0.5 * (hit[3] / MAXD)
        ao = max(0.28, 1.0 - 0.95 * occ / NR)
        hgt = 0.74 + 0.26 * min(1.0, p.z / 1.1)  # blender z == godot y
        a = ao * hgt
        cols[i, 0] = a
        cols[i, 1] = a ** 1.18
        cols[i, 2] = a ** 1.3
    attr = me.color_attributes.new('COLOR_0', 'FLOAT_COLOR', 'POINT')
    attr.data.foreach_set('color', cols.ravel())
    me.color_attributes.active_color = attr
    try:
        me.color_attributes.render_color_index = me.color_attributes.active_color_index
    except Exception:
        pass
print('ao', round(time.time() - T0, 2))

# ---------------------------------------------------------------- validation metrics
tris = 0
mn_ = V((1e9, 1e9, 1e9))
mx_ = V((-1e9, -1e9, -1e9))
hole_viol = 0
walk_viol = 0
for name, (ob, part) in OBJS.items():
    me = ob.data
    for p in me.polygons:
        tris += len(p.vertices) - 2
    mw = ob.matrix_world
    for v in me.vertices:
        w = mw @ v.co
        g = V((w.x, w.z, -w.y))  # godot
        mn_ = V((min(mn_.x, g.x), min(mn_.y, g.y), min(mn_.z, g.z)))
        mx_ = V((max(mx_.x, g.x), max(mx_.y, g.y), max(mx_.z, g.z)))
        inside = (abs(g.x) < HX - 0.002 and 0.045 < g.y < SPRING) or (g.y >= SPRING and math.hypot(g.x, g.y - SPRING) < AR - 0.002)
        if inside and -0.6 < g.z < 0.75:
            hole_viol += 1
            print('HOLE', name, tuple(round(c, 3) for c in g))
        if abs(g.x) < 0.70 and 0.045 < g.y < 2.12:
            walk_viol += 1
print('tris', tris, 'bounds', tuple(round(c, 3) for c in mn_), tuple(round(c, 3) for c in mx_), 'hole_viol', hole_viol, 'walk_viol', walk_viol)

# ---------------------------------------------------------------- export
glb = os.path.join(OUT, 'bellworks.glb')
kw = dict(filepath=glb, export_format='GLB', export_yup=True, use_selection=False, export_apply=False,
          export_animations=False, export_lights=False, export_cameras=False, export_materials='EXPORT',
          export_texcoords=True, export_normals=True, export_image_format='AUTO')
try:
    bpy.ops.export_scene.gltf(**kw, export_vertex_color='ACTIVE')
except TypeError:
    bpy.ops.export_scene.gltf(**kw, export_colors=True)
size = os.path.getsize(glb)
print('glb bytes', size, 'time', round(time.time() - T0, 2))

# ---------------------------------------------------------------- motion list
M = []
WS, WB = 0.32, 1.8
M.append({"node": "Ferris_Wheel", "kind": "turn", "axis": [0, 0, 1], "speed": WS, "amount": 1, "phase": 0, "boost": WB})
for k, n in enumerate(CABINS):
    M.append({"node": n, "kind": "turn", "axis": [0, 0, 1], "speed": -WS, "amount": 1, "phase": 0, "boost": WB})
    M.append({"node": n, "kind": "swing", "axis": [0, 0, 1], "speed": 1.6 + 0.13 * k, "amount": 0.07, "phase": round(k * 0.79, 3), "boost": 0.8})
for k, n in enumerate(BELLS):
    M.append({"node": n, "kind": "swing", "axis": [1, 0, 0], "speed": [2.4, 2.9, 3.4][k], "amount": [0.16, 0.2, 0.24][k], "phase": round(k * 1.9, 3), "boost": 2.5})
    M.append({"node": n, "kind": "open", "axis": [1, 0, 0], "speed": 1.0, "amount": -0.12, "phase": 0})
M.append({"node": "Clock_Gear_Big", "kind": "turn", "axis": [0, 0, 1], "speed": 0.45, "amount": 1, "phase": 0, "boost": 2.0})
M.append({"node": "Clock_Gear_Small", "kind": "turn", "axis": [0, 0, 1], "speed": -0.90, "amount": 1, "phase": 0, "boost": 2.0})  # phase 0 = verified tooth interleave
M.append({"node": "Clock_Pendulum", "kind": "swing", "axis": [0, 0, 1], "speed": 2.2, "amount": 0.22, "phase": 0, "boost": 0.6})
M.append({"node": "MusicBox_Lid", "kind": "open", "axis": [-1, 0, 0], "speed": 1.0, "amount": 1.5, "phase": 0})
M.append({"node": "MusicBox_Carousel", "kind": "slide", "axis": [0, 1, 0], "speed": 1.0, "amount": 0.2, "phase": 0})
M.append({"node": "MusicBox_Carousel", "kind": "turn", "axis": [0, 1, 0], "speed": 0.9, "amount": 1, "phase": 0, "boost": 1.5})
M.append({"node": "Turret_Pennant", "kind": "swing", "axis": [0, 1, 0], "speed": 2.0, "amount": 0.35, "phase": 0, "boost": 0.7})
M.append({"node": BA, "kind": "glow", "axis": [0, 0, 1], "speed": 3.6, "amount": 0.45, "phase": 0, "boost": 1.0})
M.append({"node": BB, "kind": "glow", "axis": [0, 0, 1], "speed": 3.6, "amount": 0.45, "phase": 3.14159, "boost": 1.0})
M.append({"node": TR, "kind": "glow", "axis": [0, 0, 1], "speed": 1.3, "amount": 0.25, "phase": 0, "boost": 1.0})
M.append({"node": PL, "kind": "glow", "axis": [0, 0, 1], "speed": 2.4, "amount": 0.3, "phase": 1.0, "boost": 1.0})
with open(os.path.join(OUT, 'bellworks.json'), 'w') as f:
    json.dump(M, f, indent=1)

nodes = sorted(OBJS.keys())
draws = sum(len(ob.data.materials) for ob, _ in OBJS.values())
with open(os.path.join(OUT, 'metrics.json'), 'w') as f:
    json.dump({"triangles": tris, "glb_bytes": size, "bulbs": BULB_COUNT[0], "draw_primitives": draws,
               "bounds_min_godot": list(mn_), "bounds_max_godot": list(mx_), "hole_vertex_violations": hole_viol,
               "walk_zone_vertex_violations": walk_viol, "nodes": nodes, "materials": sorted(MATS.keys())}, f, indent=1)
print('done', round(time.time() - T0, 2))
