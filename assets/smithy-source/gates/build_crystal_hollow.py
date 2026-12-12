# Crystal Hollow gateway - deterministic Blender build script.
# Run: blender -b -t 2 --factory-startup --python-exit-code 1 -P src/build_crystal_hollow.py
# Authored in Godot coordinates (X right, Y up, +Z to viewer); converted to Blender (x,-z,y).
import bpy, bmesh, math, random, json, os, struct
import numpy as np
from mathutils import Vector, noise

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, 'output')
os.makedirs(OUT, exist_ok=True)
RNG = random.Random(1213)
TAU = math.tau
BOX = (-1.62, 1.62, -0.025, 4.6, -0.58, 0.74)


def gb(p):
    return (p[0], -p[2], p[1])


def smooth(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def bump(x, c, s):
    return math.exp(-((x - c) / s) ** 2)


# ------------------------------------------------------------------ textures
def vnoise(size, cells, rng):
    g = rng.random((cells, cells))
    xs = np.arange(size) * cells / size
    i0 = np.floor(xs).astype(int)
    f = xs - i0
    i1 = (i0 + 1) % cells
    f = f * f * (3 - 2 * f)
    a = g[i0][:, i0]; b = g[i0][:, i1]; c = g[i1][:, i0]; d = g[i1][:, i1]
    fx = f[None, :]; fy = f[:, None]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def fbm(size, cells, octaves, rng):
    acc = np.zeros((size, size)); amp = 1.0; tot = 0.0
    for o in range(octaves):
        acc += vnoise(size, cells * (2 ** o), rng) * amp
        tot += amp; amp *= 0.5
    return acc / tot


def make_image(name, arr, noncolor=False):
    h, w, _ = arr.shape
    img = bpy.data.images.new(name, w, h, alpha=False)
    px = np.ones((h, w, 4), np.float32)
    px[..., :3] = np.clip(arr, 0, 1)
    img.pixels.foreach_set(px.ravel())
    if noncolor:
        img.colorspace_settings.name = 'Non-Color'
    img.file_format = 'PNG'
    img.pack()
    return img


def grad(b, stops):
    xs = [s[0] for s in stops]
    out = np.zeros(b.shape + (3,))
    for ch in range(3):
        out[..., ch] = np.interp(b, xs, [s[1][ch] for s in stops])
    return out


def build_textures():
    nr = np.random.default_rng(1213)
    S = 512
    yy, xx = np.mgrid[0:S, 0:S] / S
    # --- obsidian: conchoidal ripples
    n1 = fbm(S, 4, 5, nr)
    rip = np.zeros((S, S))
    for k in range(7):
        cx, cy = nr.random(2)
        dx = np.abs(xx - cx); dx = np.minimum(dx, 1 - dx)
        dy = np.abs(yy - cy); dy = np.minimum(dy, 1 - dy)
        r = np.sqrt(dx * dx + dy * dy)
        rip += np.sin(r * 70 + n1 * 7) * np.exp(-r * 4)
    h = 0.5 + 0.5 * np.tanh(rip * 1.4)
    dark = np.array([0.055, 0.045, 0.085]); lite = np.array([0.20, 0.17, 0.30])
    t = (h * 0.55 + n1 * 0.45)[..., None]
    alb = dark * (1 - t) + lite * t
    sheen = np.clip((n1 - 0.55) * 3, 0, 1)[..., None]
    alb = alb + sheen * np.array([0.02, 0.06, 0.10])
    obs_alb = make_image('T_CH_Obsidian_Albedo', alb)
    hgt = rip * 0.35 + n1 * 2.0
    gx = (np.roll(hgt, -1, 1) - np.roll(hgt, 1, 1)) * 2.5
    gy = (np.roll(hgt, -1, 0) - np.roll(hgt, 1, 0)) * 2.5
    nz = np.ones_like(gx)
    ln = np.sqrt(gx * gx + gy * gy + 1)
    nrm = np.stack([-gx / ln, -gy / ln, nz / ln], -1) * 0.5 + 0.5
    obs_nrm = make_image('T_CH_Obsidian_Normal', nrm, True)
    # --- agate bands: u = depth into geode wall (0 inner -> 1 rind)
    n2 = fbm(S, 4, 4, nr); w2 = fbm(S, 8, 3, nr)
    b = np.clip(xx + 0.07 * (n2 - 0.5) + 0.02 * np.sin(yy * TAU * 3), 0, 1)
    stops = [(0.0, (0.80, 0.95, 0.97)), (0.10, (0.58, 0.90, 0.93)), (0.26, (0.22, 0.70, 0.78)),
             (0.44, (0.07, 0.42, 0.60)), (0.62, (0.06, 0.22, 0.56)), (0.80, (0.05, 0.09, 0.28)),
             (1.0, (0.03, 0.03, 0.10))]
    col = grad(b, stops)
    fine = 0.5 + 0.5 * np.sin(b * TAU * 30 + w2 * 4)
    col = col * (0.80 + 0.20 * fine)[..., None]
    fr = (b * 9) % 1.0
    lines = np.exp(-((fr - 0.5) ** 2) / 0.0006)
    col = col + lines[..., None] * np.array([0.22, 0.30, 0.32]) * (1 - b)[..., None]
    ag_alb = make_image('T_CH_Agate_Bands', col)
    em = col * ((1 - b) ** 1.6)[..., None] * 0.9 + lines[..., None] * np.array([0.10, 0.35, 0.40])
    ag_em = make_image('T_CH_Agate_Glow', em)
    # --- crystal: milky clouds and fracture planes
    m = fbm(S, 3, 5, nr); n3 = fbm(S, 6, 3, nr)
    cr = np.zeros((S, S))
    for k in range(5):
        a = nr.random() * TAU
        f = 3 + k * 2
        v = np.sin((xx * math.cos(a) + yy * math.sin(a)) * TAU * f + n3 * 3)
        cr = np.maximum(cr, np.exp(-(v ** 2) / 0.004))
    milk = np.clip(m * 1.3 - 0.25, 0, 1)
    c0 = np.array([0.55, 0.74, 0.92]); c1 = np.array([0.93, 0.99, 1.0])
    calb = c0 * (1 - milk[..., None]) + c1 * milk[..., None]
    calb = np.minimum(calb + cr[..., None] * 0.15, 1)
    cr_alb = make_image('T_CH_Crystal_Milk', calb)
    cem = (milk ** 2)[..., None] * np.array([0.10, 0.42, 0.55]) + cr[..., None] * np.array([0.25, 0.65, 0.75])
    cr_em = make_image('T_CH_Crystal_Glow', cem)
    return dict(obs_alb=obs_alb, obs_nrm=obs_nrm, ag_alb=ag_alb, ag_em=ag_em, cr_alb=cr_alb, cr_em=cr_em)


# ------------------------------------------------------------------ materials
def make_mat(name, base=(1, 1, 1), metal=0.0, rough=0.5, tex=None, nrm=None, nstr=1.0,
             emit=None, emit_tex=None, estr=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*base, 1)
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    if tex:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = tex
        nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
    if nrm:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = nrm
        nm = nt.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = nstr
        nt.links.new(t.outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
    if emit_tex:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = emit_tex
        nt.links.new(t.outputs['Color'], b.inputs['Emission Color'])
        b.inputs['Emission Strength'].default_value = estr
    elif emit:
        b.inputs['Emission Color'].default_value = (*emit, 1)
        b.inputs['Emission Strength'].default_value = estr
    return m


# ------------------------------------------------------------------ mesh builder
class MB:
    def __init__(self):
        self.V = []; self.C = []; self.F = []

    def v(self, p, c=(1, 1, 1)):
        self.V.append(Vector(p)); self.C.append(tuple(c)); return len(self.V) - 1

    def f(self, idx, mat, uv=None, smooth=False):
        self.F.append((tuple(idx), mat, uv, smooth))


def to_object(name, mb, mats, location=(0, 0, 0), sharp_angle=None):
    verts = [gb(p) for p in mb.V]
    me = bpy.data.meshes.new(name + '_Mesh')
    me.from_pydata(verts, [], [f[0] for f in mb.F])
    used = []
    for f in mb.F:
        if f[1] not in used:
            used.append(f[1])
    for u in used:
        me.materials.append(mats[u])
    me.polygons.foreach_set('material_index', [used.index(f[1]) for f in mb.F])
    me.polygons.foreach_set('use_smooth', [bool(f[3]) for f in mb.F])
    ca = me.color_attributes.new('COLOR_0', 'BYTE_COLOR', 'POINT')
    flat = []
    for c in mb.C:
        flat += [c[0], c[1], c[2], 1.0]
    ca.data.foreach_set('color', flat)
    me.color_attributes.active_color = ca
    try:
        me.color_attributes.render_color_index = 0
    except Exception:
        pass
    uvl = me.uv_layers.new(name='UVMap')
    uvs = []
    for (idx, mat, uv, sm) in mb.F:
        if uv is not None:
            for q in uv:
                uvs += [q[0], q[1]]
            continue
        p0, p1, p2 = mb.V[idx[0]], mb.V[idx[1]], mb.V[idx[2]]
        n = (p1 - p0).cross(p2 - p0)
        ax = max(range(3), key=lambda i: abs(n[i]))
        for i in idx:
            p = mb.V[i]
            if ax == 0: uvs += [p.z * 1.1, p.y * 1.1]
            elif ax == 1: uvs += [p.x * 1.1, p.z * 1.1]
            else: uvs += [p.x * 1.1, p.y * 1.1]
    uvl.data.foreach_set('uv', uvs)
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    if sharp_angle:
        try:
            me.set_sharp_from_angle(angle=math.radians(sharp_angle))
        except Exception:
            pass
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = gb(location)
    return ob


# ------------------------------------------------------------------ primitives
PAL_SAPH = [(0.04, 0.06, 0.26), (0.12, 0.30, 0.88), (0.62, 0.86, 1.0)]
PAL_AQUA = [(0.04, 0.16, 0.28), (0.18, 0.72, 0.80), (0.82, 0.98, 0.96)]
PAL_INK = [(0.03, 0.035, 0.14), (0.10, 0.17, 0.55), (0.42, 0.70, 0.96)]
PALS = [PAL_SAPH, PAL_AQUA, PAL_INK, PAL_SAPH]

HOLE_R = 0.84; SPRING = 1.94


def in_hole(p, m=0.0):
    x, y = p[0], p[1]
    if y < -0.1:
        return False
    if y <= SPRING:
        return abs(x) < HOLE_R - m
    return math.hypot(x, y - SPRING) < HOLE_R - m


def in_box(p):
    return BOX[0] <= p[0] <= BOX[1] and BOX[2] <= p[1] <= BOX[3] and BOX[4] <= p[2] <= BOX[5]


def static_ok(p):
    if not in_box(p) or in_hole(p, -0.004):
        return False
    if abs(p[0]) < 1.05 and 2.78 < p[1] < 3.22 and p[2] > 0.40:   # nameplate zone
        return False
    if math.hypot(p[0], p[1] - 3.98) < 0.66 and p[2] > -0.05:    # halo + star zone
        return False
    return True


def shard(mb, base, d, length, radius, rng, mat='CH_Sapphire', pal=None, sides=None,
          check=None, double=False, tipf=None, ao=0.55):
    d = Vector(d).normalized(); base = Vector(base)
    a = Vector((0, 1, 0)) if abs(d.y) < 0.9 else Vector((1, 0, 0))
    u = d.cross(a).normalized(); w = d.cross(u)
    sides = sides or rng.choice((5, 6, 6, 7))
    tipf = tipf if tipf is not None else rng.uniform(0.22, 0.42)
    rot = rng.random() * TAU
    radii = [radius * rng.uniform(0.72, 1.18) for _ in range(sides)]
    def ring(h, sc):
        pts = []
        for k in range(sides):
            ang = rot + TAU * k / sides + rng.uniform(-0.12, 0.12)
            pts.append(base + d * h + (u * math.cos(ang) + w * math.sin(ang)) * radii[k] * sc)
        return pts
    h0 = -length * 0.18
    r0 = ring(h0 if not double else length * tipf * 0.8, 0.86 if not double else 1.0)
    r1 = ring(length * (1 - tipf), 1.0)
    tip = base + d * length + (u * rng.uniform(-1, 1) + w * rng.uniform(-1, 1)) * radius * 0.25
    btm = base + d * (-length * 0.02) if double else None
    pts = r0 + r1 + [tip] + ([btm] if double else [])
    if check is not None:
        for p in pts:
            if not check(p):
                return False
    pal = pal or rng.choice(PALS)
    c0 = tuple(x * ao for x in pal[0]); c1 = pal[1]; c2 = pal[2]
    i0 = [mb.v(p, c0 if not double else c1) for p in r0]
    i1 = [mb.v(p, c1) for p in r1]
    it = mb.v(tip, c2)
    for k in range(sides):
        k2 = (k + 1) % sides
        mb.f((i0[k], i0[k2], i1[k2], i1[k]), mat)
        mb.f((i1[k], i1[k2], it), mat)
    if double:
        ib = mb.v(btm, c2)
        for k in range(sides):
            mb.f((i0[(k + 1) % sides], i0[k], ib), mat)
    else:
        mb.f(tuple(reversed(i0)), mat)
    return True


def tube(mb, pts, r, mat, col=(1, 1, 1), sides=4, closed=False, ref=(0, 0, 1), ru=None, cols=None):
    n = len(pts); rings = []
    ru = ru if ru is not None else r
    for i, p in enumerate(pts):
        p = Vector(p)
        if closed:
            t = Vector(pts[(i + 1) % n]) - Vector(pts[i - 1])
        else:
            t = Vector(pts[min(i + 1, n - 1)]) - Vector(pts[max(i - 1, 0)])
        t.normalize()
        rv = Vector(ref(i) if callable(ref) else ref)
        s = t.cross(rv)
        if s.length < 1e-6:
            s = t.orthogonal()
        s.normalize(); u = s.cross(t).normalized()
        c = cols[i] if cols else col
        rings.append([mb.v(p + s * math.cos(TAU * k / sides + math.pi / sides) * r
                           + u * math.sin(TAU * k / sides + math.pi / sides) * ru, c) for k in range(sides)])
    seg = n if closed else n - 1
    for i in range(seg):
        j = (i + 1) % n
        for k in range(sides):
            k2 = (k + 1) % sides
            mb.f((rings[i][k], rings[i][k2], rings[j][k2], rings[j][k]), mat, smooth=True)
    if not closed:
        mb.f(tuple(reversed(rings[0])), mat); mb.f(tuple(rings[-1]), mat)


def box(mb, c, ax, ay, az, mat, col=(1, 1, 1)):
    c = Vector(c); ax = Vector(ax); ay = Vector(ay); az = Vector(az)
    idx = {}
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                idx[(sx, sy, sz)] = mb.v(c + ax * sx + ay * sy + az * sz, col)
    F = [((-1, -1, -1), (-1, 1, -1), (1, 1, -1), (1, -1, -1)), ((-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)),
         ((-1, -1, -1), (1, -1, -1), (1, -1, 1), (-1, -1, 1)), ((-1, 1, -1), (-1, 1, 1), (1, 1, 1), (1, 1, -1)),
         ((-1, -1, -1), (-1, -1, 1), (-1, 1, 1), (-1, 1, -1)), ((1, -1, -1), (1, 1, -1), (1, 1, 1), (1, -1, 1))]
    for q in F:
        mb.f(tuple(idx[k] for k in q), mat)


def octa(mb, c, r, h, mat, col=(1, 1, 1), n=4, rot=0.0):
    c = Vector(c)
    ring = [mb.v(c + Vector((math.cos(rot + TAU * k / n) * r, 0, math.sin(rot + TAU * k / n) * r)), col) for k in range(n)]
    top = mb.v(c + Vector((0, h, 0)), col); bot = mb.v(c + Vector((0, -h, 0)), col)
    for k in range(n):
        k2 = (k + 1) % n
        mb.f((ring[k], ring[k2], top), mat); mb.f((ring[k2], ring[k], bot), mat)


# ------------------------------------------------------------------ frame sweep
def contour():
    S = []
    ns, na = 32, 88
    for i in range(ns):
        y = SPRING * (i / ns) ** 1.0
        S.append((Vector((-HOLE_R, y, 0)), Vector((-1, 0, 0)), ('L', y)))
    for j in range(na + 1):
        th = math.pi - math.pi * j / na
        S.append((Vector((HOLE_R * math.cos(th), SPRING + HOLE_R * math.sin(th), 0)),
                  Vector((math.cos(th), math.sin(th), 0)), ('A', th)))
    for i in range(1, ns + 1):
        y = SPRING * (1 - i / ns)
        S.append((Vector((HOLE_R, y, 0)), Vector((1, 0, 0)), ('R', y)))
    return S


def width(tag):
    k, v = tag
    if k == 'L':
        w = 0.42 + 0.20 * (1 - smooth(0, 0.5, v)) + 0.08 * bump(v, 1.15, 0.32) - 0.05 * bump(v, 0.75, 0.15)
    elif k == 'R':
        w = 0.40 + 0.20 * (1 - smooth(0, 0.5, v)) - 0.23 * bump(v, 1.62, 0.26)
    else:
        w = (0.42 + 0.12 * bump(v, math.pi / 2, 0.42) - 0.21 * bump(v, 2.40, 0.17)
             - 0.17 * bump(v, 0.55, 0.15) + 0.04 * bump(v, 1.05, 0.12))
    return min(w, 0.60)


BANDF = [0.0, 0.15, 0.33, 0.55, 0.78, 1.0]
BANDZ = [0.462, 0.447, 0.432, 0.418, 0.402]
BANDT = [0.010, -0.009, 0.007, -0.008, 0.012]
D0 = 0.045


def build_frame(st):
    smp = contour()
    N = len(smp)
    s_acc = [0.0]
    for i in range(1, N):
        s_acc.append(s_acc[-1] + (smp[i][0] - smp[i - 1][0]).length)
    rng = random.Random(77)
    info = []
    rings = []
    for i, (P, n, tag) in enumerate(smp):
        s = s_acc[i]
        w0 = width(tag)
        jag = rng.uniform(0, 0.055) * (w0 / 0.45)
        if rng.random() < 0.12:
            jag += 0.05 * (w0 / 0.45)
        w = min(w0 + jag, 0.60)
        pts = []  # (d, z, mat, u, ao)
        for z in (-0.30, -0.15, 0.0, 0.15):
            pts.append((0.0, z, 'A', 0.02, 0.9 - 0.15 * (abs(z) < 0.1)))
        pts.append((0.0, 0.30, 'A', 0.02, 0.85))
        pts.append((D0, 0.30, 'A', 0.03, 0.45))
        bands = []
        span = w - D0
        for b in range(5):
            fa = BANDF[b] + (0.02 * math.sin(s * 5 + b * 1.7) if b > 0 else 0)
            fb = BANDF[b + 1] + (0.02 * math.sin(s * 5 + (b + 1) * 1.7) if b < 4 else 0)
            za = BANDZ[b] + 0.005 * math.sin(s * 7 + b)
            zb = za + BANDT[b]
            da, db = D0 + fa * span, D0 + fb * span
            bands.append((da, za, db, zb))
            pts.append((da, za, 'A', fa, 0.62 if b > 0 else 0.7))
            pts.append((db, zb, 'A' if b < 4 else 'R', fb, 1.0))
        info.append(dict(P=P, n=n, s=s, w=w, bands=bands, tag=tag))
        # rind
        rp = [(0.06, 0.34, 0.75), (0.11, 0.18, 1.0), (0.13, 0.0, 0.95), (0.11, -0.18, 1.0), (0.06, -0.34, 0.8)]
        for (dd, z, ao) in rp:
            q = P + n * (w + dd)
            nn = noise.noise(Vector((q.x * 3.1, q.y * 3.1, z * 3.1)))
            pts.append((w + dd + 0.035 * nn + rng.uniform(0, 0.015), z + 0.02 * nn, 'R', 0, ao))
        # back face (fewer, broader agate bands)
        for (f, z, ao) in ((1.0, -0.385, 0.7), (0.62, -0.40, 1.0), (0.62, -0.415, 0.62), (0.28, -0.425, 1.0),
                           (0.28, -0.44, 0.62), (0.0, -0.45, 1.0)):
            pts.append((D0 + f * span, z, 'A', f, ao))
        pts.append((D0, -0.30, 'A', 0.03, 0.45))
        ylow = 0.62 + 0.38 * smooth(0.0, 0.7, P.y)
        ring = []
        for (d, z, m, u, ao) in pts:
            q = P + n * d
            q = Vector((q.x, q.y, z))
            if m == 'R':
                c = tuple(x * ao * ylow for x in (0.92, 0.88, 1.0))
            else:
                c = tuple(x * ao * ylow for x in (1.0, 1.0, 1.0))
            ring.append((st.v(q, c), m, u, d, z))
        rings.append(ring)
    K = len(rings[0])
    for i in range(N - 1):
        for k in range(K):
            k2 = (k + 1) % K
            a, b = rings[i], rings[i + 1]
            m = a[k][1] if a[k][1] == a[k2][1] else ('R' if 'R' in (a[k][1], a[k2][1]) and a[k][1] == 'R' else a[k2][1])
            m = a[k][1] if not (a[k][1] == 'A' and a[k2][1] == 'R') else 'R'
            if a[k][1] == 'R' and a[k2][1] == 'A':
                m = 'R'
            quad = (a[k][0], a[k2][0], b[k2][0], b[k][0])
            if m == 'A':
                v0, v1 = info[i]['s'] * 0.45, info[i + 1]['s'] * 0.45
                uv = ((a[k][2], v0), (a[k2][2], v0), (b[k2][2], v1), (b[k][2], v1))
                st.f(quad, 'CH_Agate', uv, smooth=False)
            else:
                v0, v1 = info[i]['s'] * 1.3, info[i + 1]['s'] * 1.3
                uv = ((a[k][4] * 2 + a[k][3], v0), (a[k2][4] * 2 + a[k2][3], v0),
                      (b[k2][4] * 2 + b[k2][3], v1), (b[k][4] * 2 + b[k][3], v1))
                st.f(quad, 'CH_Obsidian', uv, smooth=True)
    st.f(tuple(r[0] for r in rings[0]), 'CH_Obsidian')
    st.f(tuple(r[0] for r in reversed(rings[-1])), 'CH_Obsidian')
    return info


def surf_z(inf, d):
    for (da, za, db, zb) in inf['bands']:
        if da <= d <= db:
            t = (d - da) / max(db - da, 1e-6)
            return za + (zb - za) * t
    return inf['bands'][-1][3]


def build_trim(st, info):
    prof = [(0.002, 0.286), (0.050, 0.286), (0.050, 0.316), (0.038, 0.340), (0.014, 0.342), (0.002, 0.322)]
    for side in (1, -1):
        rings = []
        for i, inf in enumerate(info):
            setting = (i % 4 == 0)
            ring = []
            for (d, z) in prof:
                if setting and z > 0.3:
                    z += 0.012; d = d + 0.006 if d > 0.02 else d
                q = inf['P'] + inf['n'] * d
                zz = z * side
                ring.append(st.v((q.x, q.y, zz), (1, 1, 1)))
            rings.append(ring)
        K = len(prof)
        for i in range(len(rings) - 1):
            for k in range(K):
                k2 = (k + 1) % K
                st.f((rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k]), 'CH_RimGlow')
        st.f(tuple(rings[0]), 'CH_RimGlow'); st.f(tuple(reversed(rings[-1])), 'CH_RimGlow')


def build_filigree(st, info, rng):
    # vein lines along agate band boundaries, broken into delicate runs, with curls
    for (b, phase) in ((2, 0.0), (4, 1.3)):
        run = []
        for i, inf in enumerate(info):
            on = math.sin(inf['s'] * 2.3 + phase) + 0.35 * math.sin(inf['s'] * 6.1) > -0.35
            if on:
                da = inf['bands'][b][0] + 0.010 * math.sin(inf['s'] * 21 + phase)
                q = inf['P'] + inf['n'] * da
                z = surf_z(inf, da + 0.002) + 0.004
                p = Vector((q.x, q.y, z))
                if static_ok(p):
                    run.append(p); continue
            if len(run) > 2:
                tube(st, run, 0.0065, 'CH_RoseGold', (1, 1, 1), 4, ru=0.004)
            run = []
        if len(run) > 2:
            tube(st, run, 0.0065, 'CH_RoseGold', (1, 1, 1), 4, ru=0.004)
    # curls
    for i in range(3, len(info) - 3, 7):
        inf = info[i]
        d = inf['bands'][3][0] + 0.03
        q = inf['P'] + inf['n'] * d
        c = Vector((q.x, q.y, surf_z(inf, d) + 0.004))
        if not static_ok(c):
            continue
        pts = []
        a0 = rng.random() * TAU; dirn = rng.choice((-1, 1))
        for k in range(16):
            t = k / 15
            r = 0.04 * (1 - t * 0.85)
            a = a0 + dirn * t * TAU * 1.3
            pts.append(c + Vector((math.cos(a) * r, math.sin(a) * r, 0.0)))
        tube(st, pts, 0.005, 'CH_RoseGold', (1, 1, 1), 4, ru=0.0035)
    # kintsugi seams across rind
    for i in range(5, len(info) - 5, 11):
        inf = info[i]; P, n, w = inf['P'], inf['n'], inf['w']
        pts = []
        for k in range(9):
            z = 0.36 - 0.72 * k / 8
            dd = w + 0.02 + 0.115 * math.cos((z / 0.38) * math.pi / 2) + 0.012
            q = P + n * dd + Vector((-n.y, n.x, 0)) * 0.03 * math.sin(k * 1.9 + i)
            pts.append(Vector((q.x, q.y, z)))
        tube(st, pts, 0.008, 'CH_RoseGold', (0.8, 0.8, 0.8), 4, ref=(n.x, n.y, 0), ru=0.005)


def glyph(st, c, ta, tb, rng, scale=0.075):
    nz = Vector((0, 0, 1))
    strokes = [((0, -0.5), (0, 0.5))]
    for _ in range(rng.randint(2, 4)):
        y0 = rng.uniform(-0.45, 0.45); x1 = rng.choice((-0.42, 0.42)); y1 = y0 + rng.uniform(-0.35, 0.35)
        strokes.append(((0, y0), (x1, y1)))
    if rng.random() < 0.6:
        x = rng.choice((-0.3, 0.3)); strokes.append(((x, -0.5), (x, -0.1)))
    for (a, b) in strokes:
        pa = c + ta * a[1] * scale + tb * a[0] * scale
        pb = c + ta * b[1] * scale + tb * b[0] * scale
        mid = (pa + pb) * 0.5; ax = (pb - pa) * 0.5
        if ax.length < 1e-4:
            continue
        side = ax.cross(nz).normalized() * 0.0045
        box(st, mid, ax + ax.normalized() * 0.003, side, nz * 0.004, 'CH_GlyphGlow')
    dot = c + ta * 0.62 * scale
    octa(st, dot + Vector((0, 0, 0.002)), 0.008, 0.008, 'CH_GlyphGlow', n=4)


def build_glyphs(st, info, rng):
    for i, inf in enumerate(info):
        tag = inf['tag']
        if tag[0] == 'L' and 0.25 < tag[1] < 1.85 and i % 3 == 0:
            pass
        elif tag[0] == 'R' and 0.3 < tag[1] < 1.2 and i % 3 == 1:
            pass
        elif tag[0] == 'A' and (1.05 < tag[1] < 1.35 or 1.8 < tag[1] < 2.05) and i % 3 == 0:
            pass
        else:
            continue
        da, za, db, zb = inf['bands'][2]
        d = (da + db) * 0.5
        q = inf['P'] + inf['n'] * d
        c = Vector((q.x, q.y, surf_z(inf, d) + 0.001))
        if not static_ok(c):
            continue
        ta = Vector((-inf['n'].y, inf['n'].x, 0)); tb = Vector((inf['n'].x, inf['n'].y, 0))
        glyph(st, c, ta, tb, rng, scale=min(0.08, (db - da) * 0.75))


def build_druse(st, info, rng):
    cnt = 0
    for i, inf in enumerate(info):
        dens = 0.5 + 0.5 * math.sin(inf['s'] * 1.7 + 0.6) * math.cos(inf['s'] * 0.9)
        nshard = int(dens * 3.6 + rng.random())
        P, n = inf['P'], inf['n']
        t = Vector((-n.y, n.x, 0))
        for _ in range(nshard):
            d = rng.uniform(D0 + 0.01, inf['bands'][1][0] + 0.02)
            q = P + n * d
            base = Vector((q.x, q.y, surf_z(inf, d) - 0.01))
            dirv = n * rng.uniform(0.25, 0.9) + Vector((0, 0, 1)) + t * rng.uniform(-0.4, 0.4)
            L = rng.uniform(0.05, 0.13) * (0.6 + dens)
            if shard(st, base, dirv, L, L * rng.uniform(0.16, 0.26), rng, check=static_ok):
                cnt += 1
        # back druse, sparser
        if rng.random() < dens * 0.8:
            d = rng.uniform(D0 + 0.01, D0 + 0.08)
            q = P + n * d
            base = Vector((q.x, q.y, -0.44))
            dirv = n * rng.uniform(0.3, 0.9) + Vector((0, 0, -1)) + t * rng.uniform(-0.4, 0.4)
            if shard(st, base, dirv, rng.uniform(0.05, 0.10), 0.018, rng, check=static_ok):
                cnt += 1
    return cnt


def build_clusters(st, info, rng):
    cnt = 0
    # floor clusters at feet (asymmetric: left big, right modest)
    for side, num, big in ((-1, 14, 1.0), (1, 8, 0.7)):
        tries = 0; made = 0
        while made < num and tries < 300:
            tries += 1
            x = side * rng.uniform(1.05, 1.42); z = rng.uniform(-0.32, 0.42)
            base = Vector((x, 0.0, z))
            dirv = Vector((side * rng.uniform(0.15, 0.7), 1.0, rng.uniform(-0.3, 0.4)))
            L = rng.uniform(0.2, 0.75) * big * (1.0 if made < 4 else 0.6)
            if shard(st, base, dirv, L, L * rng.uniform(0.13, 0.2), rng, check=static_ok):
                made += 1
        cnt += made
    # crown eruption from rind top
    for i, inf in enumerate(info):
        if inf['tag'][0] != 'A':
            continue
        th = inf['tag'][1]
        if not (0.75 < th < 2.35):
            continue
        prob = 0.55 + 0.4 * bump(th, math.pi / 2, 0.5)
        if rng.random() > prob:
            continue
        P, n, w = inf['P'], inf['n'], inf['w']
        for _ in range(2):
            z = rng.uniform(-0.32, 0.25)
            q = P + n * (w + 0.06)
            base = Vector((q.x, q.y, z))
            dirv = n * 1.0 + Vector((0, 0.5, 0)) + Vector((rng.uniform(-0.3, 0.3), 0, rng.uniform(-0.4, 0.2)))
            L = rng.uniform(0.18, 0.5) * (0.6 + 0.6 * bump(th, math.pi / 2, 0.6))
            if shard(st, base, dirv, L, L * rng.uniform(0.14, 0.2), rng, check=static_ok):
                cnt += 1
    # rind side outcrops break silhouette
    for i, inf in enumerate(info):
        if rng.random() > 0.16:
            continue
        P, n, w = inf['P'], inf['n'], inf['w']
        z = rng.uniform(-0.3, 0.3)
        q = P + n * (w + 0.08)
        dirv = n + Vector((rng.uniform(-0.3, 0.3), rng.uniform(0.0, 0.5), z))
        L = rng.uniform(0.1, 0.24)
        if shard(st, Vector((q.x, q.y, z)), dirv, L, L * 0.2, rng, check=static_ok):
            cnt += 1
    # crown spires behind the halo
    spires = [((0.0, 3.15, -0.24), (0, 1, -0.04), 1.38, 0.115, PAL_SAPH),
              ((-0.2, 3.2, -0.16), (-0.18, 1, -0.05), 1.02, 0.085, PAL_AQUA),
              ((0.21, 3.2, -0.18), (0.2, 1, -0.06), 0.92, 0.08, PAL_INK),
              ((-0.12, 3.2, -0.36), (-0.35, 1, -0.2), 0.75, 0.07, PAL_INK),
              ((0.14, 3.2, -0.34), (0.42, 1, -0.15), 0.70, 0.065, PAL_SAPH)]
    for (b, d, L, r, pal) in spires:
        ok = shard(st, b, d, L, r, rng, pal=pal, sides=6, tipf=0.3,
                   check=lambda p: in_box(p) and not in_hole(p))
        cnt += ok
    return cnt


def build_nameplate(st):
    cx, cy = 0.0, 2.995
    # backer: elongated faceted obsidian shield with points
    out = [(-1.06, 0.0), (-0.95, 0.15), (-0.55, 0.205), (0.0, 0.215), (0.55, 0.205), (0.95, 0.15),
           (1.06, 0.0), (0.95, -0.15), (0.55, -0.20), (0.0, -0.215), (-0.55, -0.20), (-0.95, -0.15)]
    zf, zb = 0.49, 0.44
    ft = [st.v((cx + x, cy + y, zf), (0.75, 0.75, 0.85)) for x, y in out]
    bk = [st.v((cx + x * 0.97, cy + y * 0.97, zb), (0.5, 0.5, 0.6)) for x, y in out]
    st.f(tuple(ft), 'CH_Obsidian'); st.f(tuple(reversed(bk)), 'CH_Obsidian')
    for k in range(len(out)):
        k2 = (k + 1) % len(out)
        st.f((ft[k], bk[k], bk[k2], ft[k2]), 'CH_Obsidian')
    # plate with chamfer: front 0.54
    hx, hy, ch = 0.85, 0.15, 0.014
    def rect(hx_, hy_, z, col):
        return [st.v((cx + sx * hx_, cy + sy * hy_, z), col) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    fr = rect(hx - ch, hy - ch, 0.54, (0.55, 0.55, 0.65))
    md = rect(hx, hy, 0.54 - ch, (0.8, 0.8, 0.9))
    bb = rect(hx, hy, 0.488, (0.4, 0.4, 0.5))
    st.f(tuple(fr), 'CH_Plate')
    for k in range(4):
        k2 = (k + 1) % 4
        st.f((fr[k], md[k], md[k2], fr[k2]), 'CH_Plate')
        st.f((md[k], bb[k], bb[k2], md[k2]), 'CH_Plate')
    st.f(tuple(reversed(bb)), 'CH_Plate')
    # rose-gold molding in the margin (outside 1.52 x 0.19 writing area)
    mx, my = 0.795, 0.122
    path = []
    for (sx, sy) in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
        for k in range(5):
            a = math.atan2(sy, sx) - math.pi / 4 + (math.pi / 2) * k / 4 * 1.0
            path.append(Vector((cx + sx * mx + math.cos(a + math.pi) * 0.0 * sx, cy + sy * my, 0.546)))
    rpath = []
    c4 = [(1, 1), (-1, 1), (-1, -1), (1, -1)]
    for ci, (sx, sy) in enumerate(c4):
        ccx, ccy = cx + sx * (mx - 0.02), cy + sy * (my - 0.02)
        a0 = math.atan2(sy, sx) - math.pi / 4
        for k in range(5):
            a = a0 + (math.pi / 2) * k / 4
            rpath.append(Vector((ccx + math.cos(a) * 0.02, ccy + math.sin(a) * 0.02, 0.546)))
    tube(st, rpath, 0.0075, 'CH_RoseGold', (1, 1, 1), 4, closed=True, ru=0.006)
    # luminous reveal line between plate and backer
    rev = []
    for (sx, sy) in c4:
        rev.append(Vector((cx + sx * (hx + 0.03), cy + sy * (hy + 0.03), 0.495)))
    rv2 = []
    for i in range(4):
        a, b = rev[i], rev[(i + 1) % 4]
        for k in range(6):
            rv2.append(a.lerp(b, k / 6))
    tube(st, rv2, 0.008, 'CH_RimGlow', (1, 1, 1), 4, closed=True, ru=0.005)
    # end clasps: horizontal double crystal in rose-gold collar
    rng = random.Random(5)
    for sx in (-1, 1):
        shard(st, (cx + sx * 0.88, cy, 0.515), (sx, 0, 0), 0.2, 0.034, rng, pal=PAL_AQUA, sides=6, tipf=0.4)
        tube(st, [Vector((cx + sx * 0.905, cy + 0.045 * math.cos(a), 0.515 + 0.045 * math.sin(a))) for a in
                  [TAU * k / 10 for k in range(10)]], 0.008, 'CH_RoseGold', (1, 1, 1), 4, closed=True, ref=(1, 0, 0))
        # glyph medallion dot
        octa(st, (cx + sx * 0.66, cy - 0.17, 0.495), 0.012, 0.016, 'CH_GlyphGlow', n=4)
    # supports: rose-gold brackets into the frame front
    for sx in (-0.55, 0.0, 0.55):
        box(st, (sx, 2.93 if sx else 3.06, 0.415), (0.03, 0, 0), (0, 0.03, 0), (0, 0, 0.035), 'CH_RoseGold')
    # crescent cradle beneath the levitating halo
    pts = []
    for k in range(25):
        a = math.radians(208 + 124 * k / 24)
        r = 0.67 + 0.015 * math.sin(k * 0.9)
        pts.append(Vector((math.cos(a) * r, 3.98 + math.sin(a) * r, 0.12 - 0.05 * math.sin(math.pi * k / 24))))
    tube(st, pts, 0.016, 'CH_RoseGold', (1, 1, 1), 6, ref=(0, 0, 1), ru=0.011)
    for sx in (-1, 1):
        end = pts[0] if sx < 0 else pts[-1]
        curl = []
        a0 = math.atan2(end.y - 3.98, end.x)
        for k in range(12):
            t = k / 11
            a = a0 + sx * t * 4.0
            r = 0.05 * (1 - 0.8 * t)
            curl.append(end + Vector((math.cos(a) * r - math.cos(a0) * 0.05, math.sin(a) * r - math.sin(a0) * 0.05, 0)))
        tube(st, curl, 0.009, 'CH_RoseGold', (1, 1, 1), 4, ru=0.006)
        octa(st, end + Vector((0, 0.02, 0.0)), 0.022, 0.04, 'CH_GlyphGlow', n=4)
    octa(st, (0, 3.98 - 0.69, 0.07), 0.03, 0.05, 'CH_GlyphGlow', n=6)


# ------------------------------------------------------------------ movers
HALO_C = Vector((0.0, 3.98, 0.12))


def build_star():
    mb = MB()
    K = 12; H = 0.36
    def ring(y, sc, rot):
        out = []
        for k in range(K):
            r = (0.17 if k % 2 == 0 else 0.075) * sc
            a = TAU * k / K + rot
            out.append(mb.v((math.cos(a) * r, y, math.sin(a) * r), (1, 1, 1)))
        return out
    g1 = ring(0.028, 1.0, 0.0); g0 = ring(-0.028, 1.0, 0.0)
    t1 = ring(0.15, 0.52, TAU / 24); b1 = ring(-0.15, 0.52, TAU / 24)
    top = mb.v((0, H, 0), (1, 1, 1)); bot = mb.v((0, -H, 0), (1, 1, 1))
    for k in range(K):
        k2 = (k + 1) % K
        mb.f((g0[k], g0[k2], g1[k2], g1[k]), 'CH_StarCore')
        mb.f((g1[k], g1[k2], t1[k]), 'CH_StarCore'); mb.f((t1[k], g1[k2], t1[k2]), 'CH_StarCore')
        mb.f((t1[k], t1[k2], top), 'CH_StarCore')
        mb.f((g0[k2], g0[k], b1[k]), 'CH_StarCore'); mb.f((g0[k2], b1[k], b1[k2]), 'CH_StarCore')
        mb.f((b1[k2], b1[k], bot), 'CH_StarCore')
    return mb


def build_halo(rng):
    mb = MB(); R = 0.46
    pts = [Vector((math.cos(TAU * k / 48) * R, math.sin(TAU * k / 48) * R, 0)) for k in range(48)]
    tube(mb, pts, 0.014, 'CH_RoseGold', (1, 1, 1), 6, closed=True, ref=(0, 0, 1))
    pts2 = [Vector((math.cos(TAU * k / 48) * (R - 0.035), math.sin(TAU * k / 48) * (R - 0.035), 0)) for k in range(48)]
    tube(mb, pts2, 0.006, 'CH_RoseGold', (0.8, 0.8, 0.8), 4, closed=True, ref=(0, 0, 1))
    for k in range(20):
        a = TAU * k / 20
        rad = Vector((math.cos(a), math.sin(a), 0)); tan = Vector((-math.sin(a), math.cos(a), 0))
        L = 0.105 if k % 2 == 0 else 0.065
        d = rad + tan * 0.25 + Vector((0, 0, rng.uniform(-0.15, 0.15)))
        shard(mb, rad * (R - 0.01), d, L, 0.02 if k % 2 == 0 else 0.014, rng, pal=PALS[k % 3], sides=5,
              double=True, tipf=0.35)
    return mb


def build_inner_halo():
    mb = MB(); R = 0.29
    pts = [Vector((math.cos(TAU * k / 40) * R, 0, math.sin(TAU * k / 40) * R)) for k in range(40)]
    tube(mb, pts, 0.006, 'CH_RoseGold', (1, 1, 1), 4, closed=True, ref=(0, 1, 0))
    for k in range(10):
        a = TAU * k / 10
        octa(mb, (math.cos(a) * R, 0, math.sin(a) * R), 0.022, 0.034, 'CH_StarCore', n=4, rot=a)
    return mb


def build_fragment(r, fd, rng):
    fd = Vector(fd).normalized()
    e1 = fd.orthogonal().normalized(); e2 = fd.cross(e1)
    c = 0.12
    pts = []
    radmax = math.sqrt(1 - c * c) * 0.95
    for k in range(11):
        a = TAU * k / 11 + rng.uniform(-0.15, 0.15)
        rr = radmax * rng.uniform(0.75, 1.0)
        pts.append(fd * c + (e1 * math.cos(a) + e2 * math.sin(a)) * rr)
    while len(pts) < 34:
        v = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized() * rng.uniform(0.72, 1.0)
        if v.dot(fd) < c - 0.04:
            pts.append(v)
    bm = bmesh.new()
    for p in pts:
        bm.verts.new(p)
    bmesh.ops.convex_hull(bm, input=list(bm.verts))
    bm.normal_update()
    mb = MB()
    for f in bm.faces:
        vs = [v.co.copy() for v in f.verts]
        if f.normal.dot(fd) > 0.97:
            ids = []; uvs = []
            for p in vs:
                q = p - fd * p.dot(fd)
                ids.append(mb.v(p, (1, 1, 1)))
                uvs.append((min(q.length / radmax, 1.0) * 0.92, (math.atan2(q.dot(e2), q.dot(e1)) / TAU) % 1.0))
            mb.f(ids, 'CH_Agate', uvs)
        else:
            ids = []
            for p in vs:
                ao = 0.65 + 0.35 * min(1, max(0, -p.dot(fd) + 0.3))
                ids.append(mb.v(p, (0.9 * ao, 0.86 * ao, 1.0 * ao)))
            mb.f(ids, 'CH_Obsidian', smooth=False)
    bm.free()
    for _ in range(rng.randint(5, 7)):
        a = rng.random() * TAU; rr = rng.uniform(0, 0.45)
        base = fd * (c - 0.02) + (e1 * math.cos(a) + e2 * math.sin(a)) * rr
        d = fd + (e1 * math.cos(a) + e2 * math.sin(a)) * rng.uniform(0.1, 0.5)
        L = rng.uniform(0.35, 0.8)
        shard(mb, base, d, L, L * 0.2, rng)
    mx = max(p.length for p in mb.V)
    for i in range(len(mb.V)):
        mb.V[i] = mb.V[i] * (r / mx)
    return mb


def build_wing(side, rng):
    mb = MB()
    for (ang, L, rad, pal) in ((25, 0.74, 0.07, PAL_SAPH), (40, 0.58, 0.058, PAL_AQUA), (56, 0.42, 0.048, PAL_INK)):
        a = math.radians(ang)
        d = Vector((side * math.sin(a), math.cos(a), -0.08))
        shard(mb, (side * 0.02 * ang / 25, 0, rng.uniform(-0.03, 0.03)), d, L, rad, rng, pal=pal, sides=6, tipf=0.3)
    return mb


# ------------------------------------------------------------------ main
def main():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    T = build_textures()
    M = {
        'CH_Obsidian': make_mat('CH_Obsidian', tex=T['obs_alb'], nrm=T['obs_nrm'], nstr=0.8, rough=0.28),
        'CH_Plate': make_mat('CH_Plate', base=(0.022, 0.024, 0.045), rough=0.22, metal=0.1),
        'CH_Agate': make_mat('CH_Agate', tex=T['ag_alb'], rough=0.18, emit_tex=T['ag_em'], estr=0.55),
        'CH_Sapphire': make_mat('CH_Sapphire', tex=T['cr_alb'], rough=0.07, emit_tex=T['cr_em'], estr=0.9),
        'CH_RoseGold': make_mat('CH_RoseGold', base=(0.80, 0.45, 0.38), metal=1.0, rough=0.3),
        'CH_RimGlow': make_mat('CH_RimGlow', base=(0.4, 0.85, 0.95), rough=0.2, emit=(0.45, 0.92, 1.0), estr=4.0),
        'CH_GlyphGlow': make_mat('CH_GlyphGlow', base=(0.3, 0.9, 0.85), rough=0.3, emit=(0.35, 1.0, 0.86), estr=3.2),
        'CH_StarCore': make_mat('CH_StarCore', base=(0.72, 0.92, 1.0), rough=0.04, emit=(0.50, 0.84, 1.0), estr=2.6),
    }
    rng = random.Random(1213)
    st = MB()
    info = build_frame(st)
    build_trim(st, info)
    build_filigree(st, info, rng)
    build_glyphs(st, info, rng)
    nd = build_druse(st, info, rng)
    nc = build_clusters(st, info, rng)
    build_nameplate(st)
    print('shards druse', nd, 'clusters', nc)
    objs = {}
    objs['Hollow_Static'] = to_object('Hollow_Static', st, M, sharp_angle=40)

    movers = []
    star = to_object('Star_Prism', build_star(), M, HALO_C); objs['Star_Prism'] = star
    objs['Crystal_Halo'] = to_object('Crystal_Halo', build_halo(random.Random(9)), M, HALO_C)
    objs['Crystal_Halo_Inner'] = to_object('Crystal_Halo_Inner', build_inner_halo(), M, HALO_C)
    frags = [
        ('Frag_Right_Low', Vector((1.40, 1.62, 0.15)), 0.14, (-0.6, 0.0, 0.8), (0.6, 0.1, 0.8), 0.12),
        ('Frag_Left_Upper', Vector((-0.737 * 1.45, SPRING + 0.675 * 1.45, 0.12)), 0.19, (0.55, -0.5, 0.67),
         (-0.737, 0.675, 0.25), 0.11),
        ('Frag_Right_Upper', Vector((0.853 * 1.47, SPRING + 0.523 * 1.47, 0.1)), 0.135, (-0.5, -0.3, 0.8),
         (0.85, 0.52, 0.3), 0.09),
    ]
    for i, (nm, c, r, fd, sl, amt) in enumerate(frags):
        objs[nm] = to_object(nm, build_fragment(r, fd, random.Random(100 + i)), M, c)
    for side, nm in ((-1, 'Crown_Wing_L'), (1, 'Crown_Wing_R')):
        objs[nm] = to_object(nm, build_wing(side, random.Random(200 + side)), M, (side * 0.38, 3.28, -0.1))

    def n3(v):
        v = Vector(v).normalized(); return [round(v.x, 4), round(v.y, 4), round(v.z, 4)]
    motion = [
        {"node": "Star_Prism", "kind": "turn", "axis": [0, 1, 0], "speed": 0.55, "amount": 1, "phase": 0, "boost": 2.0},
        {"node": "Star_Prism", "kind": "bob", "axis": [0, 1, 0], "speed": 1.1, "amount": 0.025, "phase": 0},
        {"node": "Crystal_Halo", "kind": "turn", "axis": [0, 0, 1], "speed": 0.22, "amount": 1, "phase": 0, "boost": 1.6},
        {"node": "Crystal_Halo_Inner", "kind": "turn", "axis": [0, -1, 0], "speed": 0.7, "amount": 1, "phase": 0, "boost": 1.2},
        {"node": "Crystal_Halo_Inner", "kind": "swing", "axis": [1, 0, 0], "speed": 0.6, "amount": 0.12, "phase": 0.7},
        {"node": "Crown_Wing_L", "kind": "open", "axis": [0, 0, 1], "speed": 1.0, "amount": 0.28, "phase": 0},
        {"node": "Crown_Wing_R", "kind": "open", "axis": [0, 0, 1], "speed": 1.0, "amount": -0.28, "phase": 0},
        {"node": "Crown_Wing_L", "kind": "swing", "axis": [0, 0, 1], "speed": 0.7, "amount": 0.025, "phase": 0},
        {"node": "Crown_Wing_R", "kind": "swing", "axis": [0, 0, 1], "speed": 0.7, "amount": 0.025, "phase": 1.6},
        {"node": "CH_RimGlow", "kind": "glow", "axis": [0, 0, 0], "speed": 1.3, "amount": 0.35, "phase": 0, "boost": 0.8},
        {"node": "CH_GlyphGlow", "kind": "glow", "axis": [0, 0, 0], "speed": 0.8, "amount": 0.5, "phase": 1.0, "boost": 1.0},
        {"node": "CH_StarCore", "kind": "glow", "axis": [0, 0, 0], "speed": 2.1, "amount": 0.3, "phase": 0.4, "boost": 1.5},
    ]
    spin = [((0.3, 1, 0.2), 'swing', 0.45, 0.6), ((0.2, 0.4, 1.0), 'turn', 0.3, 1), ((1, 0.6, 0.3), 'turn', 0.42, 1)]
    for i, (nm, c, r, fd, sl, amt) in enumerate(frags):
        motion.append({"node": nm, "kind": "slide", "axis": n3(sl), "speed": 1.0, "amount": amt, "phase": 0})
        ax, kind, sp, am = spin[i]
        motion.append({"node": nm, "kind": kind, "axis": n3(ax), "speed": sp, "amount": am, "phase": i * 1.1, "boost": 1.4})
        motion.append({"node": nm, "kind": "bob", "axis": [0, 1, 0], "speed": 0.8 + 0.15 * i, "amount": 0.03, "phase": i * 2.0})
    with open(os.path.join(OUT, 'crystal_hollow.json'), 'w') as f:
        json.dump(motion, f, indent=1)

    # ---- validation
    report = []
    viol = 0; clear = 0
    for p in st.V:
        if not in_box(p): viol += 1
        if abs(p[0]) < 0.70 and p[1] < 2.12 and -0.6 < p[2] < 0.8: clear += 1
        if in_hole(p, 0.003): clear += 1
    mn = [min(p[i] for p in st.V) for i in range(3)]; mx = [max(p[i] for p in st.V) for i in range(3)]
    report.append('static bbox min %s max %s out-of-box %d clear-zone hits %d' % (
        [round(x, 3) for x in mn], [round(x, 3) for x in mx], viol, clear))
    for (nm, c, r, fd, sl, amt) in frags:
        e = Vector(sl).normalized() * amt
        lo = [c[i] + min(0, e[i]) - r - (0.03 if i == 1 else 0) for i in range(3)]
        hi = [c[i] + max(0, e[i]) + r + (0.03 if i == 1 else 0) for i in range(3)]
        report.append('%s swept lo %s hi %s ok=%s' % (nm, [round(x, 3) for x in lo], [round(x, 3) for x in hi],
                                                    in_box(lo) and in_box(hi)))
    tris = 0
    for ob in objs.values():
        ob.data.calc_loop_triangles(); tris += len(ob.data.loop_triangles)
    report.append('triangles %d' % tris)

    path = os.path.join(OUT, 'crystal_hollow.glb')
    kw = dict(filepath=path, export_format='GLB', export_yup=True, export_apply=False, export_texcoords=True,
              export_normals=True, export_materials='EXPORT', export_vertex_color='ACTIVE',
              export_animations=False, export_lights=False, export_cameras=False, export_extras=False,
              export_image_format='AUTO')
    try:
        bpy.ops.export_scene.gltf(**kw)
    except TypeError:
        kw.pop('export_vertex_color'); kw['export_colors'] = True
        bpy.ops.export_scene.gltf(**kw)
    size = os.path.getsize(path)
    with open(path, 'rb') as f:
        data = f.read()
    jl = struct.unpack('<I', data[12:16])[0]
    gj = json.loads(data[20:20 + jl])
    prims = sum(len(m['primitives']) for m in gj['meshes'])
    has_col = all('COLOR_0' in p['attributes'] for m in gj['meshes'] for p in m['primitives'])
    report.append('glb %.2f MB nodes %s draws(primitives) %d images %d COLOR_0 on all %s' % (
        size / 1e6, [n['name'] for n in gj['nodes']], prims, len(gj.get('images', [])), has_col))
    report.append('materials %s' % [m['name'] for m in gj['materials']])
    for line in report:
        print('[CH]', line)
    with open(os.path.join(OUT, 'build_report.txt'), 'w') as f:
        f.write('\n'.join(report) + '\n')


main()
