# Brann's Forge - hearthroom.glb builder (deterministic, Blender 4.5, background).
# All geometry is authored in Godot space (X right, Y up, +Z to gate garden) and
# converted to Blender space (x, -z, y) once at mesh build time.
import bpy, bmesh, math, random, os, sys, time
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

T0 = time.time()
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, 'output')
os.makedirs(OUT, exist_ok=True)
ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
RENDER = 'norender' not in ARGS
R = random.Random(1212)
NR = np.random.default_rng(1212)
PI = math.pi

def log(*a):
    print('[hearth %.1fs]' % (time.time() - T0), *a, flush=True)

# ------------------------------------------------------------------ textures
def vnoise(n, cells, rng):
    g = rng.random((cells, cells))
    c = np.arange(n) * cells / n
    i0 = np.floor(c).astype(int); f = c - i0; f = f * f * (3 - 2 * f); i1 = (i0 + 1) % cells
    a = g[i0][:, i0]; b = g[i0][:, i1]; cc = g[i1][:, i0]; d = g[i1][:, i1]
    fx = f[None, :]; fy = f[:, None]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (cc * (1 - fx) + d * fx) * fy

def fbm(n, base, octv, rng, gain=0.5):
    s = np.zeros((n, n)); t = 0; amp = 1.0
    for o in range(octv):
        s += vnoise(n, base * 2 ** o, rng) * amp; t += amp; amp *= gain
    return s / t

def worley(n, npts, rng):
    pts = rng.random((npts, 2))
    yy, xx = np.mgrid[0:n, 0:n] / n
    d1 = np.full((n, n), 9.0); d2 = np.full((n, n), 9.0)
    for p in pts:
        dx = np.abs(xx - p[0]); dx = np.minimum(dx, 1 - dx)
        dy = np.abs(yy - p[1]); dy = np.minimum(dy, 1 - dy)
        d = np.sqrt(dx * dx + dy * dy)
        d2 = np.where(d < d1, d1, np.minimum(d2, d)); d1 = np.minimum(d1, d)
    return d1, d2

def nrm_from_h(h, s):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * s
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * s
    n = np.stack([-dx, -dy, np.ones_like(h)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return n * 0.5 + 0.5

def img(name, arr, noncolor=False):
    arr = np.clip(arr, 0, 1)
    if arr.ndim == 2: arr = np.stack([arr] * 3, -1)
    h, w = arr.shape[:2]
    im = bpy.data.images.new(name, w, h, alpha=False)
    px = np.ones((h, w, 4), np.float32); px[..., :3] = arr
    im.pixels.foreach_set(px.ravel())
    if noncolor: im.colorspace_settings.name = 'Non-Color'
    im.file_format = 'PNG'
    try: im.pack()
    except Exception: pass
    return im

def lerp3(a, b, t):
    a = np.array(a); b = np.array(b)
    return a[None, None, :] * (1 - t[..., None]) + b[None, None, :] * t[..., None]

def make_textures():
    T = {}
    n = 512
    # blue-slate flagstone with mineral drift, pits and old stains
    h = fbm(n, 4, 6, NR); m = fbm(n, 3, 4, NR); st = fbm(n, 2, 5, NR)
    w1, w2 = worley(256, 30, NR); pit = np.kron(np.clip((w2 - w1) * 8, 0, 1), np.ones((2, 2)))
    alb = lerp3((0.25, 0.29, 0.33), (0.37, 0.36, 0.35), np.clip(m * 1.6 - 0.3, 0, 1))
    alb *= (0.82 + 0.3 * h)[..., None]
    alb *= (0.9 + 0.1 * pit)[..., None]
    speck = (NR.random((n, n)) > 0.985) * 0.12
    alb += speck[..., None]
    stain = np.clip((st - 0.58) * 5, 0, 1)
    alb = alb * (1 - 0.45 * stain[..., None]) + np.array([0.06, 0.04, 0.03]) * 0.45 * stain[..., None]
    T['stone_a'] = img('T_Flagstone_BaseColor', alb)
    T['stone_r'] = img('T_Flagstone_Rough', 0.82 - 0.25 * stain + 0.1 * (h - 0.5), True)
    T['stone_n'] = img('T_Flagstone_Normal', nrm_from_h(h * 1.2 + pit * 0.25, 6.0), True)
    # dark honey oak
    yy, xx = np.mgrid[0:n, 0:n] / n
    warp = fbm(n, 3, 4, NR)
    grain = np.sin((yy * 22 + warp * 3.5) * 2 * PI) * 0.5 + 0.5
    fine = vnoise(n, 128, NR) * 0.5 + fbm(n, 64, 2, NR) * 0.5
    gt = np.clip(grain ** 3 * 0.6 + fine * 0.4, 0, 1)
    alb = lerp3((0.42, 0.25, 0.11), (0.22, 0.12, 0.05), gt) * (0.85 + 0.3 * fbm(n, 2, 3, NR))[..., None]
    T['oak_a'] = img('T_Oak_BaseColor', alb)
    T['oak_r'] = img('T_Oak_Rough', 0.55 + 0.25 * gt, True)
    T['oak_n'] = img('T_Oak_Normal', nrm_from_h(gt * 0.6 + fine * 0.3, 3.0), True)
    k = 256
    # hammered metal (shared by copper, brass, iron)
    d1, d2 = worley(k, 70, NR)
    ham = np.sqrt(d1) + 0.15 * fbm(k, 8, 3, NR)
    T['metal_n'] = img('T_Hammered_Normal', nrm_from_h(ham, 9.0), True)
    T['metal_r'] = img('T_Hammered_Rough', 0.38 + 0.22 * fbm(k, 6, 4, NR), True)
    pat = fbm(k, 5, 5, NR); pt = np.clip((pat - 0.6) * 4, 0, 1)
    cu = lerp3((0.80, 0.42, 0.24), (0.55, 0.25, 0.14), np.clip(d1 * 6, 0, 1))
    cu = cu * (1 - pt[..., None] * 0.7) + np.array([0.18, 0.42, 0.38]) * pt[..., None] * 0.7
    T['copper_a'] = img('T_Copper_BaseColor', cu)
    T['brass_a'] = img('T_Brass_BaseColor', lerp3((0.86, 0.66, 0.30), (0.62, 0.43, 0.16), np.clip(pat * 1.4 - 0.2, 0, 1)))
    T['iron_a'] = img('T_Iron_BaseColor', lerp3((0.16, 0.17, 0.18), (0.30, 0.27, 0.24), fbm(k, 6, 5, NR)))
    # weathered peacock teal glaze with crackle and pooled depth
    c1, c2 = worley(k, 90, NR); crack = np.clip(1 - (c2 - c1) * 40, 0, 1)
    pool = fbm(k, 4, 5, NR)
    tg = lerp3((0.03, 0.30, 0.33), (0.07, 0.45, 0.43), pool) * (1 - 0.35 * crack[..., None])
    wear = np.clip((fbm(k, 3, 4, NR) - 0.66) * 5, 0, 1)
    tg = tg * (1 - wear[..., None]) + np.array([0.55, 0.42, 0.28]) * wear[..., None]
    T['glaze_a'] = img('T_TealGlaze_BaseColor', tg)
    T['glaze_n'] = img('T_Glaze_Normal', nrm_from_h(pool * 0.5 - crack * 0.15, 4.0), True)
    # garnet wool weave
    yy, xx = np.mgrid[0:k, 0:k] / k
    weave = (np.sin(xx * 2 * PI * 64) * np.sin(yy * 2 * PI * 64)) * 0.5 + 0.5
    fv = fbm(k, 8, 4, NR)
    T['garnet_a'] = img('T_Garnet_BaseColor', lerp3((0.30, 0.03, 0.05), (0.52, 0.07, 0.09), fv * 0.7 + weave * 0.3))
    T['fabric_n'] = img('T_Weave_Normal', nrm_from_h(weave * 0.5 + fv * 0.5, 2.0), True)
    T['ivory_a'] = img('T_Ivory_BaseColor', lerp3((0.80, 0.72, 0.56), (0.93, 0.87, 0.72), fbm(k, 6, 4, NR)))
    T['neutral_a'] = img('T_Organic_BaseColor', lerp3((0.55, 0.52, 0.45), (0.92, 0.90, 0.82), fbm(k, 16, 3, NR)))
    # amber bullseye glass rondel (one pane per UV tile)
    q = 128
    yy, xx = np.mgrid[0:q, 0:q] / q
    rr = np.sqrt((xx - 0.5) ** 2 + (yy - 0.5) ** 2) * 2
    ring = 0.5 + 0.5 * np.cos(rr * 18 + fbm(q, 4, 3, NR) * 3)
    t = np.clip(1 - rr * 0.75, 0, 1) * 0.75 + ring * 0.15
    edge = np.clip((np.maximum(np.abs(xx - 0.5), np.abs(yy - 0.5)) - 0.44) * 16, 0, 1)
    ga = lerp3((0.55, 0.18, 0.03), (0.98, 0.58, 0.18), t) * (1 - 0.6 * edge[..., None])
    T['glass_e'] = img('T_AmberRondel_Emission', ga)
    return T

# ------------------------------------------------------------------ materials
MATS = {}
def material(name, base=(0.8, 0.8, 0.8), metal=0.0, rough=0.6, alb=None, nrm=None, nstr=1.0, rgh=None,
             emit=None, emit_tex=None, estr=0.0, double=False):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nodes = nt.nodes; links = nt.links
    bsdf = nodes.get('Principled BSDF')
    bsdf.inputs['Metallic'].default_value = metal
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['Base Color'].default_value = (*base, 1)
    if alb is not None:
        t = nodes.new('ShaderNodeTexImage'); t.image = alb; t.location = (-600, 300)
        links.new(t.outputs['Color'], bsdf.inputs['Base Color'])
    if rgh is not None:
        t = nodes.new('ShaderNodeTexImage'); t.image = rgh; t.location = (-800, 0)
        sp = nodes.new('ShaderNodeSeparateColor'); sp.location = (-500, 0)
        links.new(t.outputs['Color'], sp.inputs[0]); links.new(sp.outputs['Green'], bsdf.inputs['Roughness'])
    if nrm is not None:
        t = nodes.new('ShaderNodeTexImage'); t.image = nrm; t.location = (-800, -300)
        nm = nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = nstr; nm.location = (-400, -300)
        links.new(t.outputs['Color'], nm.inputs['Color']); links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])
    if emit_tex is not None:
        t = nodes.new('ShaderNodeTexImage'); t.image = emit_tex; t.location = (-600, -600)
        links.new(t.outputs['Color'], bsdf.inputs['Emission Color'])
        bsdf.inputs['Emission Strength'].default_value = estr
    elif emit is not None:
        bsdf.inputs['Emission Color'].default_value = (*emit, 1)
        bsdf.inputs['Emission Strength'].default_value = estr
    m.use_backface_culling = not double
    MATS[name] = m
    return m

def make_materials(T):
    material('M_Flagstone', alb=T['stone_a'], rgh=T['stone_r'], nrm=T['stone_n'], nstr=1.0)
    material('M_Grout', base=(0.075, 0.068, 0.062), rough=0.95)
    material('M_Copper', metal=1.0, alb=T['copper_a'], rgh=T['metal_r'], nrm=T['metal_n'], nstr=0.6)
    material('M_Brass', metal=1.0, alb=T['brass_a'], rgh=T['metal_r'], nrm=T['metal_n'], nstr=0.5)
    material('M_Iron', metal=0.85, alb=T['iron_a'], rgh=T['metal_r'], nrm=T['metal_n'], nstr=0.8)
    material('M_Oak', alb=T['oak_a'], rgh=T['oak_r'], nrm=T['oak_n'], nstr=0.7)
    material('M_TealGlaze', alb=T['glaze_a'], rough=0.32, nrm=T['glaze_n'], nstr=0.5)
    material('M_Garnet', alb=T['garnet_a'], rough=0.88, nrm=T['fabric_n'], nstr=0.6, double=True)
    material('M_Ivory', alb=T['ivory_a'], rough=0.55, nrm=T['glaze_n'], nstr=0.2)
    material('M_Ceramic', alb=T['neutral_a'], rough=0.42, nrm=T['glaze_n'], nstr=0.35)
    material('M_Herb', alb=T['neutral_a'], rough=0.9, double=True)
    material('M_Mosaic', alb=T['ivory_a'], metal=0.45, rough=0.38, nrm=T['metal_n'], nstr=0.3)
    material('M_AmberGlass', base=(0.35, 0.16, 0.04), rough=0.2, emit_tex=T['glass_e'], estr=2.2, double=True)
    material('M_Flame', base=(1.0, 0.6, 0.2), rough=0.5, emit=(1.0, 0.52, 0.16), estr=4.0)
    material('M_GlowBottle', base=(0.1, 0.35, 0.3), rough=0.12, emit=(0.16, 0.85, 0.62), estr=1.6)

# ------------------------------------------------------------------ geometry accumulators
G = {}
def acc(m):
    if m not in G: G[m] = {'v': [], 'f': [], 'c': [], 'fuv': []}
    return G[m]

def add(m, verts, faces, tint=(1, 1, 1), M=None, fuv=None):
    a = acc(m); o = len(a['v'])
    if M is not None: verts = [tuple(M @ Vector(v)) for v in verts]
    a['v'].extend(tuple(v) for v in verts)
    if callable(tint): a['c'].extend(tint(v) for v in verts)
    else: a['c'].extend([tuple(tint)] * len(verts))
    for i, f in enumerate(faces):
        a['f'].append([o + k for k in f]); a['fuv'].append(fuv[i] if fuv else None)

def T(x, y, z): return Matrix.Translation((x, y, z))
def RY(a): return Matrix.Rotation(a, 4, 'Y')
def RX(a): return Matrix.Rotation(a, 4, 'X')
def RZ(a): return Matrix.Rotation(a, 4, 'Z')
def S(x, y, z): return Matrix.Diagonal((x, y, z, 1))
I4 = Matrix.Identity(4)

def box(m, c, size, M=I4, bev=0.0, tint=(1, 1, 1)):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts: v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    if bev > 0:
        b = min(bev, min(size) * 0.45)
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=b, segments=1, affect='EDGES', profile=0.5)
    bm.verts.index_update()
    vs = [tuple(v.co) for v in bm.verts]; fs = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    add(m, vs, fs, tint, M @ T(*c))

def lathe(m, prof, segs, M=I4, tint=(1, 1, 1), cap0=True, cap1=True, a0=0.0):
    segs = segs if segs >= 40 else max(6, int(round(segs * 0.56)))
    vs = []; rings = []
    for (r, y) in prof:
        if r < 1e-5:
            rings.append([len(vs)] * segs); vs.append((0, y, 0))
        else:
            ring = []
            for j in range(segs):
                a = a0 + 2 * PI * j / segs
                ring.append(len(vs)); vs.append((r * math.cos(a), y, r * math.sin(a)))
            rings.append(ring)
    fs = []
    for i in range(len(rings) - 1):
        A, B = rings[i], rings[i + 1]
        for j in range(segs):
            q = [A[j], B[j], B[(j + 1) % segs], A[(j + 1) % segs]]
            qq = []
            for x in q:
                if x not in qq: qq.append(x)
            if len(qq) >= 3: fs.append(qq)
    if cap0 and prof[0][0] >= 1e-5: fs.append(rings[0][::-1])
    if cap1 and prof[-1][0] >= 1e-5: fs.append(rings[-1])
    add(m, vs, fs, tint, M)

def sphere(m, r, c, segs=10, rings=6, M=I4, tint=(1, 1, 1), sc=(1, 1, 1)):
    prof = [(r * math.sin(PI * i / rings), -r * math.cos(PI * i / rings)) for i in range(rings + 1)]
    lathe(m, prof, segs, M @ T(*c) @ S(*sc), tint)

def tube(m, pts, r, sides=6, M=I4, tint=(1, 1, 1), caps=True, rfun=None, n0=None, a0=0.0):
    pts = [Vector(p) for p in pts]
    if len(pts) < 2: return
    tans = []
    for i in range(len(pts)):
        if i == 0: t = pts[1] - pts[0]
        elif i == len(pts) - 1: t = pts[-1] - pts[-2]
        else: t = pts[i + 1] - pts[i - 1]
        tans.append(t.normalized())
    n = Vector(n0) if n0 else tans[0].orthogonal()
    n = (n - tans[0] * n.dot(tans[0])).normalized()
    vs = []; rings = []
    for i, p in enumerate(pts):
        if i > 0:
            q = tans[i - 1].rotation_difference(tans[i]); n = q @ n
            n = (n - tans[i] * n.dot(tans[i])).normalized()
        b = tans[i].cross(n)
        rr = rfun(i / (len(pts) - 1)) if rfun else r
        ring = []
        for j in range(sides):
            a = a0 + 2 * PI * j / sides
            ring.append(len(vs)); vs.append(tuple(p + (n * math.cos(a) + b * math.sin(a)) * rr))
        rings.append(ring)
    fs = []
    for i in range(len(rings) - 1):
        A, B = rings[i], rings[i + 1]
        for j in range(sides):
            fs.append([A[j], A[(j + 1) % sides], B[(j + 1) % sides], B[j]])
    if caps:
        fs.append(rings[0][::-1]); fs.append(rings[-1])
    add(m, vs, fs, tint, M)

def prism(m, poly, z0, z1, M=I4, tint=(1, 1, 1)):
    n = len(poly)
    vs = [(x, y, z0) for x, y in poly] + [(x, y, z1) for x, y in poly]
    fs = [list(range(n))[::-1], list(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        fs.append([i, j, n + j, n + i])
    add(m, vs, fs, tint, M)

def plan_prism(m, pts, y0, y1, M=I4, tint=(1, 1, 1)):
    # pts in (x,z); extrude along Y
    n = len(pts)
    vs = [(x, y0, z) for x, z in pts] + [(x, y1, z) for x, z in pts]
    fs = [list(range(n)), list(range(n, 2 * n))[::-1]]
    for i in range(n):
        j = (i + 1) % n
        fs.append([i, j, n + j, n + i])
    add(m, vs, fs, tint, M)

def torus(m, Rr, r, n1, n2, M=I4, tint=(1, 1, 1), arc=2 * PI):
    n1 = max(6, int(n1 * 0.7)); n2 = max(3, n2 - 1) if n2 > 4 else n2
    vs = []; full = arc >= 2 * PI - 1e-6
    cnt = n1 if full else n1 + 1
    for i in range(cnt):
        a = arc * i / n1
        for j in range(n2):
            b = 2 * PI * j / n2
            rr = Rr + r * math.cos(b)
            vs.append((rr * math.cos(a), r * math.sin(b), rr * math.sin(a)))
    fs = []
    for i in range(n1 if full else n1):
        i2 = (i + 1) % cnt
        for j in range(n2):
            j2 = (j + 1) % n2
            fs.append([i * n2 + j, i * n2 + j2, i2 * n2 + j2, i2 * n2 + j])
    add(m, vs, fs, tint, M)

def star2d(n, ro, ri, rot=0.0):
    return [((ro if k % 2 == 0 else ri) * math.cos(rot + PI * k / n), (ro if k % 2 == 0 else ri) * math.sin(rot + PI * k / n)) for k in range(2 * n)]

def sunburst(c, ro, M=I4, depth=0.012, rays=12):
    """Ivory sunburst medallion facing +Z at local point c."""
    prism('M_Ivory', star2d(rays, ro, ro * 0.55, PI / 2), 0, depth, M @ T(*c))
    lathe('M_Brass', [(0.0, depth + 0.008), (ro * 0.32, depth + 0.004), (ro * 0.36, 0.0)], 12, M @ T(*c) @ RX(PI / 2))

def chain(p0, p1, link=0.07, wire=0.008, m='M_Iron'):
    p0 = Vector(p0); p1 = Vector(p1); d = p1 - p0; L = d.length
    n = max(2, int(L / (link * 0.78)))
    z = d.normalized()
    rot = z.to_track_quat('Y', 'Z').to_matrix().to_4x4()
    for i in range(n):
        c = p0 + d * ((i + 0.5) / n)
        tw = RY(PI / 2 * (i % 2))
        torus(m, link * 0.5, wire, 8, 3, T(*c) @ rot @ tw @ RX(PI / 2) @ S(0.62, 1, 1))

# ------------------------------------------------------------------ floor
FX0, FX1, FZ0, FZ1 = -8.5, 8.5, -7.70, 0.10
RC = Vector((-0.35, 0, -2.9)); ROS_R = 1.64

def stone(poly, top, tint, off):
    # poly: list (x,z); ensure normal up
    A = sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly)))
    if A > 0: poly = poly[::-1]
    n = len(poly)
    cx = sum(p[0] for p in poly) / n; cz = sum(p[1] for p in poly) / n
    def ins(p, d):
        v = Vector((cx - p[0], cz - p[1])); L = v.length
        if L < 1e-6: return p
        k = min(d, L * 0.35)
        return (p[0] + v.x / L * k, p[1] + v.y / L * k)
    tilt = (R.uniform(-0.006, 0.006), R.uniform(-0.006, 0.006))
    vs = []
    for p in poly:
        q = ins(p, 0.016)
        y = top + tilt[0] * (q[0] - cx) + tilt[1] * (q[1] - cz) + R.uniform(-0.0015, 0.0015)
        vs.append((q[0], min(0.025, max(-0.01, y)), q[1]))
    for p in poly: vs.append((p[0], -0.03, p[1]))
    fs = [list(range(n))]
    for i in range(n):
        j = (i + 1) % n
        fs.append([j, i, n + i, n + j])
    fuv = [[((v[0] + off[0]) * 0.42, (v[2] + off[1]) * 0.42) for v in (vs[k] for k in f)] for f in fs]
    add('M_Flagstone', vs, fs, tint, fuv=fuv)

STONE_TINTS = [(0.80, 0.84, 0.92), (0.70, 0.74, 0.80), (0.92, 0.86, 0.78), (0.62, 0.66, 0.72), (0.86, 0.82, 0.80), (0.74, 0.80, 0.86)]

def build_floor():
    # grout bed (subdivided so AO/contact shading reads)
    nx, nz = 24, 10; vs = []; fs = []
    for j in range(nz + 1):
        for i in range(nx + 1):
            vs.append((FX0 + (FX1 - FX0) * i / nx, 0.002, FZ0 + (FZ1 - FZ0) * j / nz))
    for j in range(nz):
        for i in range(nx):
            a = j * (nx + 1) + i
            fs.append([a, a + nx + 1, a + nx + 2, a + 1])
    add('M_Grout', vs, fs)
    # running-bond irregular rows
    z = FZ0; rows = []
    while z < FZ1 - 0.05:
        h = R.uniform(0.44, 0.72)
        if FZ1 - (z + h) < 0.3: h = FZ1 - z
        rows.append((z, z + h)); z += h
    count = 0
    for (z0, z1) in rows:
        x = FX0
        cuts = [x]
        x += R.uniform(0.2, 0.9)
        while x < FX1 - 0.3:
            cuts.append(x); x += R.uniform(0.48, 1.05)
        cuts.append(FX1)
        for i in range(len(cuts) - 1):
            x0, x1 = cuts[i], cuts[i + 1]
            g = lambda: R.uniform(0.010, 0.022)
            pts = [(x0 + g(), z0 + g()), ((x0 + x1) / 2 + R.uniform(-0.08, 0.08), z0 + R.uniform(0.004, 0.03)),
                   (x1 - g(), z0 + g()), (x1 - R.uniform(0.004, 0.03), (z0 + z1) / 2 + R.uniform(-0.06, 0.06)),
                   (x1 - g(), z1 - g()), ((x0 + x1) / 2 + R.uniform(-0.08, 0.08), z1 - R.uniform(0.004, 0.03)),
                   (x0 + g(), z1 - g()), (x0 + R.uniform(0.004, 0.03), (z0 + z1) / 2 + R.uniform(-0.06, 0.06))]
            # Reject inner stones before radial projection. Otherwise an inner
            # row folds into a large fan that masks the inlaid mosaic.
            if all(math.hypot(x - RC.x, z - RC.z) <= ROS_R for x, z in pts):
                continue
            # push into rosette ring boundary
            out = []
            for p in pts:
                d = Vector((p[0] - RC.x, p[1] - RC.z)); L = d.length
                if L < ROS_R:
                    d = d / max(L, 1e-4) * ROS_R; p = (RC.x + d.x, RC.z + d.y)
                out.append(p)
            ar = abs(sum(out[k][0] * out[(k + 1) % 8][1] - out[(k + 1) % 8][0] * out[k][1] for k in range(8))) / 2
            if ar < 0.02: continue
            t = R.choice(STONE_TINTS); b = R.uniform(0.85, 1.08)
            stone(out, R.uniform(0.004, 0.022), tuple(min(1, c * b) for c in t), (R.uniform(0, 9), R.uniform(0, 9)))
            count += 1
    # copper inlay strips along two row joints
    for target in (-6.30, -0.70):
        zj = min((r[1] for r in rows), key=lambda v: abs(v - target))
        dz = zj - RC.z
        segs = [(FX0 + 0.05, FX1 - 0.05)]
        if abs(dz) < ROS_R + 0.05:
            hx = math.sqrt(max(0, (ROS_R + 0.05) ** 2 - dz * dz))
            segs = [(FX0 + 0.05, RC.x - hx), (RC.x + hx, FX1 - 0.05)]
        for a, b in segs:
            box('M_Copper', ((a + b) / 2, -0.012, zj), (b - a, 0.036, 0.018))
    # rosette: copper rims, gilded mosaic annulus, voussoir stones, gold star
    C = T(RC.x, 0, RC.z)
    for ri, ro in ((1.075, 1.11), (1.555, 1.60)):
        lathe('M_Copper', [(ri, -0.03), (ri, 0.016), (ro, 0.017), (ro, -0.03)], 112, C, cap0=False, cap1=False)
    GOLD = (1.0, 0.80, 0.42); AMBER = (0.95, 0.52, 0.18); TEAL = (0.10, 0.42, 0.42)
    GARNET = (0.52, 0.06, 0.08); IVORY = (0.96, 0.90, 0.76)
    for k, rr in enumerate((1.155, 1.245, 1.335, 1.425, 1.515)):
        n = int(2 * PI * rr / 0.088)
        for i in range(n):
            a = 2 * PI * (i + 0.5) / n
            f = (a * 16 / (2 * PI)) % 1.0
            if k in (0, 4): col = GOLD if i % 3 == 0 else TEAL
            else:
                w = 0.42 - 0.12 * (k - 1)
                col = GOLD if abs(f - 0.5) < w else AMBER
                if k == 2 and abs(f) < 0.07 or k == 2 and abs(f - 1) < 0.07: col = GARNET
                if k == 3 and abs(f - 0.5) < 0.05: col = IVORY
            j = R.uniform(0.9, 1.0)
            tile = tuple(c * j for c in col)
            top = R.uniform(0.012, 0.017)
            box('M_Mosaic', (0, (top - 0.03) / 2, 0), (2 * PI * rr / n - 0.011, top + 0.03, 0.078),
                C @ T(rr * math.cos(a), 0, rr * math.sin(a)) @ RY(-a - PI / 2), tint=tile)
    for (r0, r1, nseg) in ((0.56, 1.07, 14), (0.0, 0.55, 1)):
        for s in range(nseg):
            if nseg == 1:
                poly = [(RC.x + r1 * math.cos(2 * PI * k / 16), RC.z + r1 * math.sin(2 * PI * k / 16)) for k in range(16)]
            else:
                a0 = 2 * PI * s / nseg; a1 = 2 * PI * (s + 1) / nseg
                arc0 = [(RC.x + r1 * math.cos(a0 + (a1 - a0) * k / 3), RC.z + r1 * math.sin(a0 + (a1 - a0) * k / 3)) for k in range(4)]
                arc1 = [(RC.x + r0 * math.cos(a1 - (a1 - a0) * k / 2), RC.z + r0 * math.sin(a1 - (a1 - a0) * k / 2)) for k in range(3)]
                poly = arc0 + arc1
            stone(poly, R.uniform(0.006, 0.014), (0.6, 0.62, 0.68), (R.uniform(0, 9), R.uniform(0, 9)))
    prism('M_Brass', star2d(8, 0.47, 0.2, 0.0), 0.0, 0.006, T(RC.x, 0.016, RC.z) @ RX(-PI / 2))
    log('floor stones', count)

# ------------------------------------------------------------------ hanging canopy + candelabra
def build_canopy():
    O = T(0, 0, -3.9)
    # central finial, globe and cage
    lathe('M_Brass', [(0.0, 2.865), (0.018, 2.88), (0.03, 2.93), (0.02, 2.96), (0.05, 2.99), (0.085, 3.02),
                      (0.09, 3.04), (0.06, 3.06), (0.045, 3.07)], 14, O)
    sphere('M_Flame', 0.12, (0, 3.19, 0), 14, 9, O)
    for k in range(8):
        a = 2 * PI * k / 8
        pts = []
        for i in range(9):
            t = i / 8; y = 3.06 + 0.27 * t; r = 0.05 + 0.115 * math.sin(PI * t) ** 0.8
            pts.append((r * math.cos(a), y, r * math.sin(a)))
        tube('M_Iron', pts, 0.007, 5, O)
    torus('M_Iron', 0.155, 0.009, 24, 5, O @ T(0, 3.19, 0))
    lathe('M_Brass', [(0.045, 3.33), (0.09, 3.35), (0.10, 3.38), (0.06, 3.42), (0.035, 3.46), (0.03, 3.5)], 14, O)
    # main candle ring and outer filigree ring
    torus('M_Brass', 0.92, 0.028, 72, 8, O @ T(0, 3.02, 0))
    torus('M_Copper', 0.99, 0.012, 72, 6, O @ T(0, 3.07, 0))
    torus('M_Brass', 0.62, 0.016, 56, 6, O @ T(0, 3.22, 0))
    for k in range(6):
        a = 2 * PI * k / 6 + PI / 6
        pts = []
        for i in range(13):
            t = i / 12; r = 0.07 + 0.85 * t; y = 3.40 + 0.10 * math.sin(PI * t) - 0.38 * t
            pts.append((r * math.cos(a), y, r * math.sin(a)))
        tube('M_Brass', pts, 0.02, 7, O, rfun=lambda t: 0.024 - 0.008 * t)
    # filigree C-scrolls between ring tiers
    for k in range(12):
        a = 2 * PI * k / 12
        ca, sa = math.cos(a), math.sin(a)
        for side in ((-1,) if k % 2 else (1,)):
            pts = []
            for i in range(15):
                t = i / 14; ang = t * 1.7 * 2 * PI; rad = 0.095 * (1 - t * 0.82)
                lx = 0.77 + side * 0.0 + rad * math.cos(ang) * 0.9
                ly = 3.12 + side * 0.0 + rad * math.sin(ang) * side
                lt = side * 0.07 * (1 - t)
                pts.append((lx * ca - lt * sa, ly, lx * sa + lt * ca))
            tube('M_Brass', pts, 0.0065, 4, O)
    # candle cups, candles, flames, pendants
    for k in range(12):
        a = 2 * PI * k / 12
        x, z = 0.92 * math.cos(a), 0.92 * math.sin(a)
        P = O @ T(x, 0, z)
        lathe('M_Brass', [(0.0, 2.99), (0.02, 2.995), (0.045, 3.035), (0.068, 3.05), (0.07, 3.06), (0.032, 3.065)], 12, P)
        h = 0.11 + 0.08 * ((k * 7) % 5) / 4
        lathe('M_Ivory', [(0.0, 3.06), (0.027, 3.06), (0.029, 3.06 + h * 0.6), (0.027, 3.06 + h), (0.012, 3.06 + h + 0.006), (0.0, 3.06 + h + 0.004)], 10, P)
        sphere('M_Ivory', 0.012, (0.026, 3.06 + h * 0.75, 0), 6, 4, P, sc=(1, 2.2, 1))
        top = 3.06 + h + 0.006
        lathe('M_Flame', [(0.0, top), (0.011, top + 0.014), (0.013, top + 0.028), (0.007, top + 0.05), (0.0, top + 0.072)], 8, P)
        b = a + PI / 12
        Pb = O @ T(0.92 * math.cos(b), 0, 0.92 * math.sin(b))
        lathe('M_Brass', [(0.0, 2.87), (0.012, 2.885), (0.02, 2.92), (0.008, 2.965), (0.006, 2.995)], 8, Pb)
    # firelight crown: octagonal teal-glazed band with copper rims, garnet pennants, ivory stars
    RCR = 1.18; N8 = 8
    corners = [(RCR * math.cos(2 * PI * k / N8 + PI / 8), RCR * math.sin(2 * PI * k / N8 + PI / 8)) for k in range(N8)]
    for k in range(N8):
        (x0, z0), (x1, z1) = corners[k], corners[(k + 1) % N8]
        mx, mz = (x0 + x1) / 2, (z0 + z1) / 2
        L = math.hypot(x1 - x0, z1 - z0); ang = math.atan2(z1 - z0, x1 - x0)
        P = O @ T(mx, 0, mz) @ RY(-ang)
        box('M_TealGlaze', (0, 3.70, 0), (L - 0.02, 0.26, 0.035), P, bev=0.008)
        for yy in (3.565, 3.835):
            box('M_Copper', (0, yy, 0), (L + 0.02, 0.03, 0.06), P, bev=0.008)
        # outward face (local -Z or +Z depending on winding): place medallion both sides
        for sd in (1, -1):
            Q = P @ RY(0 if sd > 0 else PI)
            sunburst((0, 3.70, 0.02), 0.085, Q, rays=8)
            for u in (-0.3, 0.3):
                prism('M_Brass', star2d(4, 0.035, 0.012), 0, 0.006, Q @ T(u, 3.70, 0.02))
        for p in range(3):
            u = -L / 3 + p * L / 3
            tri = [(-L / 6 + 0.01, 0.0), (L / 6 - 0.01, 0.0), (L / 6 - 0.01, -0.12), (0, -0.19), (-L / 6 + 0.01, -0.12)]
            prism('M_Garnet', tri, -0.004, 0.004, P @ T(u, 3.55, 0.0))
            sphere('M_Brass', 0.012, (u, 3.37, 0.0), 6, 4, P)
    # dome ribs and finial
    for k in range(N8):
        x, z = corners[k]
        pts = []
        for i in range(10):
            t = i / 9; pts.append((x * (1 - t), 3.85 + 0.55 * math.sin(PI / 2 * t) ** 1.4, z * (1 - t)))
        tube('M_Copper', pts, 0.018, 6, O)
    lathe('M_Brass', [(0.0, 4.36), (0.09, 4.38), (0.11, 4.42), (0.06, 4.47), (0.08, 4.52), (0.03, 4.58), (0.0, 4.62)], 14, O)
    tube('M_Brass', [(0, 3.48, 0), (0, 4.38, 0)], 0.02, 8, O)
    for y in (3.7, 4.0):
        sphere('M_Brass', 0.045, (0, y, 0), 10, 6, O)
    sunburst((0, 0, 0), 0.32, O @ T(0, 3.54, 0) @ RX(PI / 2), depth=0.01, rays=16)
    # chains up to a ceiling rose (trim in-engine if the ridge sits lower)
    top = Vector((0, 4.95, -3.9))
    for k in range(0, N8, 2):
        x, z = corners[k]
        chain((x * 0.98, 3.86, -3.9 + z * 0.98), top)
    chain((0, 4.62, -3.9), top)
    lathe('M_Copper', [(0.0, 4.93), (0.16, 4.95), (0.15, 4.98), (0.0, 4.99)], 16, I4 @ T(0, 0, -3.9))

# ------------------------------------------------------------------ hanging produce rack behind Brann
def herb_bundle(top, L, tint, M=I4, sprigs=3):
    x, y, z = top
    torus('M_Herb', 0.026, 0.008, 10, 4, M @ T(x, y - 0.03, z), (0.75, 0.6, 0.38))
    prof = []
    for i in range(9):
        t = i / 8
        r = 0.022 + 0.085 * math.sin(PI * min(1, t * 1.25)) ** 0.7 * (1 - 0.45 * t)
        prof.append((max(0.006, r * R.uniform(0.85, 1.12)), y - 0.03 - L * t))
    prof.append((0.0, y - 0.03 - L * 1.04))
    lathe('M_Herb', prof, 9, M @ T(x, 0, z), tint, a0=R.uniform(0, 1))
    for s in range(sprigs):
        a = R.uniform(0, 2 * PI); tl = L * R.uniform(0.6, 1.05)
        pts = [(x + math.cos(a) * 0.02, y - 0.05, z + math.sin(a) * 0.02)]
        for i in range(1, 5):
            t = i / 4
            pts.append((x + math.cos(a) * (0.02 + 0.09 * t), y - 0.05 - tl * t, z + math.sin(a) * (0.02 + 0.09 * t)))
        tube('M_Herb', pts, 0.005, 4, M, tint)
        for i in (2, 4):
            p = pts[i]
            sphere('M_Herb', 0.026, p, 5, 3, M, tint, sc=(0.8, 1.6, 0.5))

def braid(top, n, bulb, tint, M=I4):
    x, y, z = top
    for s in range(3):
        pts = [(x + 0.012 * math.cos(s * 2.1 + i * 1.3), y - 0.025 * i, z + 0.012 * math.sin(s * 2.1 + i * 1.3)) for i in range(n * 3 + 3)]
        tube('M_Herb', pts, 0.006, 4, M, (0.80, 0.66, 0.42), caps=False)
    for i in range(n):
        side = 1 if i % 2 else -1
        yy = y - 0.08 - i * 0.075 * bulb / 0.05
        sphere('M_Herb', bulb, (x + side * bulb * 0.9, yy, z + 0.02 * (i % 3 - 1)), 8, 6, M, tint, sc=(1, 0.92, 1))
        lathe('M_Herb', [(bulb * 0.3, yy + bulb * 0.8), (0.0, yy + bulb * 1.5)], 6, M @ T(x + side * bulb * 0.9, 0, z), tint)

def pan(center, r, M=I4):
    x, y, z = center
    P = M @ T(x, y, z) @ RX(PI / 2)
    lathe('M_Copper', [(0.0, 0.0), (r * 0.8, 0.0), (r, r * 0.32), (r * 1.02, r * 0.36), (r * 0.97, r * 0.36), (r * 0.78, 0.008), (0.0, 0.008)], 20, P)
    tube('M_Iron', [(x, y + r * 0.95, z + 0.02), (x, y + r * 1.9, z + 0.025)], 0.013, 6, M, rfun=lambda t: 0.014 - 0.004 * t)
    torus('M_Iron', 0.025, 0.006, 10, 4, M @ T(x, y + r * 1.9 + 0.025, z + 0.025) @ RX(PI / 2))

def build_rack():
    zb, yb = -4.98, 3.02
    tube('M_Iron', [(-1.62, yb, zb), (1.62, yb, zb)], 0.018, 8)
    for sd in (-1, 1):
        pts = []
        for i in range(18):
            t = i / 17; a = t * 1.6 * 2 * PI; rad = 0.09 * (1 - 0.75 * t)
            pts.append((sd * (1.62 + 0.09 - rad * math.cos(a)), yb + rad * math.sin(a), zb))
        tube('M_Iron', pts, 0.012, 6, rfun=lambda t: 0.016 - 0.008 * t)
        sphere('M_Brass', 0.03, (sd * 1.62, yb, zb), 8, 6)
        chain((sd * 1.2, yb + 0.02, zb), (sd * 1.2, 4.93, zb))
        lathe('M_Copper', [(0.0, 4.92), (0.07, 4.93), (0.06, 4.96), (0.0, 4.97)], 10, T(sd * 1.2, 0, zb))
    def hook(x, z):
        tube('M_Iron', [(x, yb + 0.02, zb), (x, yb - 0.06, z), (x, yb - 0.09, z)], 0.006, 5)
        return yb - 0.09
    # left side (near furnace): herbs, pan, garlic
    y = hook(-0.95, zb + 0.03); herb_bundle((-0.95, y, zb + 0.03), 0.5, (0.45, 0.58, 0.32))
    y = hook(-1.18, zb - 0.02); pan((-1.18, y - 0.30, zb - 0.02 + 0.01), 0.13)
    y = hook(-1.40, zb + 0.04); braid((-1.40, y, zb + 0.04), 7, 0.038, (0.96, 0.90, 0.80))
    y = hook(-1.60, zb - 0.03); herb_bundle((-1.60, y, zb - 0.03), 0.46, (0.90, 0.56, 0.22))
    # right side (toward bench): lavender, onions, big pan, rust herbs, chilli string
    y = hook(0.95, zb + 0.03); herb_bundle((0.95, y, zb + 0.03), 0.48, (0.62, 0.50, 0.78))
    y = hook(1.16, zb - 0.03); braid((1.16, y, zb - 0.03), 6, 0.046, (0.82, 0.42, 0.20))
    y = hook(1.40, zb + 0.03); pan((1.40, y - 0.36, zb + 0.04), 0.16)
    y = hook(1.62, zb - 0.02); herb_bundle((1.62, y, zb - 0.02), 0.52, (0.72, 0.30, 0.12))

# ------------------------------------------------------------------ back-wall alcoves
XA, XB, ZBACK, ZWALL = 3.0, 7.85, -7.34, -7.58
def zfront(x):
    t = min(1, max(0, (x - XA) / (XB - XA)))
    return -6.84 + 0.13 * math.sin(PI * t)

def plan_poly(off, xin):
    rc = 0.22
    pts = [(xin, ZBACK), (XB, ZBACK)]
    cx = xin + rc
    xs = [XB - (XB - cx) * i / 20 for i in range(21)]
    for x in xs: pts.append((x, zfront(x) + off))
    cz = zfront(cx) + off - rc
    for i in range(1, 7):
        a = PI / 2 + PI / 2 * i / 6
        pts.append((cx + rc * math.cos(a), cz + rc * math.sin(a)))
    return pts

def jar(M, x, y, z, h, r, mat, tint=(1, 1, 1), lid=True):
    prof = [(0.0, 0), (r * 0.7, 0), (r * 0.9, h * 0.08), (r, h * 0.4), (r * 0.85, h * 0.75), (r * 0.55, h * 0.88),
            (r * 0.6, h * 0.95), (r * 0.58, h)]
    lathe(mat, prof, 14, M @ T(x, y, z), tint)
    if lid:
        lathe('M_Brass', [(r * 0.62, h), (r * 0.62, h + 0.012), (r * 0.3, h + 0.03), (r * 0.12, h + 0.035), (0.0, h + 0.05)], 12, M @ T(x, y, z))

def vase(M, x, y, z, h, r, mat, tint=(1, 1, 1)):
    prof = [(0.0, 0), (r * 0.55, 0), (r, h * 0.3), (r * 0.8, h * 0.55), (r * 0.32, h * 0.78), (r * 0.3, h * 0.9), (r * 0.48, h), (r * 0.4, h)]
    lathe(mat, prof, 14, M @ T(x, y, z), tint, cap1=False)

def bottle(M, x, y, z, h, r, mat='M_GlowBottle'):
    prof = [(0.0, 0), (r * 0.9, 0), (r, h * 0.1), (r, h * 0.55), (r * 0.4, h * 0.72), (r * 0.25, h * 0.8), (r * 0.25, h * 0.9)]
    lathe(mat, prof, 12, M @ T(x, y, z))
    lathe('M_Oak', [(r * 0.27, h * 0.88), (r * 0.3, h * 1.0), (0.0, h * 1.0)], 8, M @ T(x, y, z))
    torus('M_Brass', r * 0.28, 0.004, 10, 4, M @ T(x, y + h * 0.82, z))

def scrolls(M, x, y, z, n=3, L=0.28):
    for i in range(n):
        lx = x + (i - (n - 1) / 2) * 0.062 if i < 2 or n == 2 else x
        ly = y + 0.03 + (0.052 if i == 2 else 0)
        lx = x + (-0.031 if i == 0 else 0.031 if i == 1 else 0)
        Q = M @ T(lx, ly, z) @ RZ(PI / 2)
        lathe('M_Ivory', [(0.0, -L / 2), (0.03, -L / 2), (0.03, L / 2), (0.0, L / 2)], 12, Q, (0.98, 0.93, 0.82))
        for e in (-L / 2 - 0.012, L / 2 + 0.012):
            lathe('M_Oak', [(0.0, e - 0.01), (0.012, e - 0.01), (0.012, e + 0.01), (0.0, e + 0.01)], 8, Q)
        torus('M_Garnet', 0.031, 0.006, 14, 4, Q @ T(0, 0.03 * (1 if i % 2 else -1), 0))

def books(M, x, y, z, n=4):
    xx = x
    cols = [(0.62, 0.16, 0.14), (0.20, 0.42, 0.40), (0.55, 0.35, 0.16), (0.42, 0.08, 0.10), (0.25, 0.30, 0.38)]
    for i in range(n):
        w = R.uniform(0.035, 0.055); h = R.uniform(0.20, 0.27); d = R.uniform(0.15, 0.19)
        lean = -0.12 if i == n - 1 else 0.0
        Q = M @ T(xx + w / 2, y, z) @ RZ(lean)
        box('M_Garnet', (0, h / 2, 0), (w, h, d), Q, bev=0.006, tint=cols[(i + int(x * 10)) % len(cols)])
        box('M_Ivory', (0.0, h / 2, 0.006), (w - 0.012, h - 0.016, d - 0.006), Q)
        box('M_Brass', (0, h * 0.82, d / 2 - 0.002), (w + 0.002, 0.012, 0.006), Q)
        xx += w + 0.004 + (0.05 if lean else 0)

def plate(M, x, y, z, r, tint):
    Q = M @ T(x, y + r, z) @ RX(PI / 2 - 0.22)
    lathe('M_Ceramic', [(0.0, 0.0), (r * 0.55, 0.0), (r * 0.6, 0.008), (r, 0.022), (r, 0.03), (r * 0.95, 0.03), (r * 0.55, 0.014), (0.0, 0.014)], 18, Q, tint)
    prism('M_TealGlaze', star2d(8, r * 0.42, r * 0.2), 0, 0.002, Q @ T(0, 0.0145, 0) @ RX(-PI / 2))

def lantern(M, x, y, z, s=1.0):
    Q = M @ T(x, y, z) @ S(s, s, s)
    lathe('M_Brass', [(0.0, 0.0), (0.075, 0.0), (0.08, 0.02), (0.065, 0.035), (0.06, 0.045)], 8, Q, a0=PI / 8)
    for k in range(4):
        a = PI / 4 + k * PI / 2
        tube('M_Iron', [(0.06 * math.cos(a), 0.04, 0.06 * math.sin(a)), (0.06 * math.cos(a), 0.30, 0.06 * math.sin(a))], 0.007, 4, Q)
    box('M_AmberGlass', (0, 0.17, 0), (0.078, 0.25, 0.078), Q @ RY(0))
    sphere('M_Flame', 0.022, (0, 0.14, 0), 8, 5, Q, sc=(1, 1.8, 1))
    lathe('M_Brass', [(0.07, 0.30), (0.08, 0.31), (0.05, 0.36), (0.025, 0.39), (0.03, 0.41), (0.0, 0.43)], 8, Q, a0=PI / 8)
    torus('M_Brass', 0.03, 0.005, 12, 4, Q @ T(0, 0.46, 0) @ RX(PI / 2))

def build_side(sd):
    M = S(sd, 1, 1)
    rr = random.Random(77 + sd)
    # carcass: plinth, body, counter with bowed front and curved inner end
    plan_prism('M_Oak', plan_poly(-0.05, XA + 0.07), -0.02, 0.10, M, (0.55, 0.5, 0.48))
    plan_prism('M_Oak', plan_poly(0.0, XA + 0.03), 0.10, 0.88, M, (0.85, 0.82, 0.8))
    plan_prism('M_Oak', plan_poly(0.06, XA), 0.88, 0.952, M)
    cp = plan_poly(0.065, XA)[2:]
    tube('M_Copper', [(p[0], 0.952, p[1]) for p in cp], 0.011, 6, M, caps=True)
    tube('M_Copper', [(p[0], 0.884, p[1]) for p in cp], 0.008, 6, M, caps=True)
    cp2 = plan_poly(-0.048, XA + 0.07)[2:]
    tube('M_Brass', [(p[0], 0.10, p[1]) for p in cp2], 0.009, 5, M)
    # doors and drawers on the bowed face
    bays = [(3.30, 4.36), (4.42, 5.40), (5.46, 6.44), (6.50, 7.62)]
    for (x0, x1) in bays:
        xc = (x0 + x1) / 2; w = x1 - x0
        sl = (zfront(xc + 0.01) - zfront(xc - 0.01)) / 0.02
        P = M @ T(xc, 0, zfront(xc) + 0.012) @ RY(-math.atan(sl))
        box('M_Oak', (0, 0.40, 0), (w, 0.52, 0.03), P, bev=0.01)
        box('M_TealGlaze', (0, 0.40, 0.016), (w - 0.20, 0.36, 0.02), P, bev=0.006)
        for (cx, cy, sx, sy) in ((0, 0.585, w - 0.17, 0.012), (0, 0.215, w - 0.17, 0.012), (-(w - 0.18) / 2, 0.40, 0.012, 0.38), ((w - 0.18) / 2, 0.40, 0.012, 0.38)):
            box('M_Copper', (cx, cy, 0.028), (sx, sy, 0.012), P)
        sunburst((0, 0.40, 0.026), 0.07, P, rays=8)
        lathe('M_Brass', [(0.0, 0.0), (0.012, 0.0), (0.008, 0.02), (0.02, 0.035), (0.0, 0.045)], 8, P @ T(w / 2 - 0.12 if xc < 5.4 else -w / 2 + 0.12, 0.42, 0.016) @ RX(PI / 2))
        box('M_Oak', (0, 0.77, 0), (w, 0.15, 0.03), P, bev=0.01)
        torus('M_Brass', 0.05, 0.006, 12, 4, P @ T(0, 0.75, 0.032) @ RX(PI / 2), arc=PI)
        lathe('M_Copper', [(0.0, 0.0), (0.03, 0.0), (0.025, 0.006), (0.0, 0.008)], 10, P @ T(0, 0.77, 0.015) @ RX(PI / 2))
    for xp in (3.27, 4.39, 5.43, 6.47, 7.65):
        sl = (zfront(xp + 0.01) - zfront(xp - 0.01)) / 0.02
        P = M @ T(xp, 0, zfront(xp) + 0.02) @ RY(-math.atan(sl))
        box('M_Oak', (0, 0.48, 0), (0.06, 0.76, 0.045), P, bev=0.012, tint=(0.8, 0.75, 0.7))
        box('M_Brass', (0, 0.84, 0.0), (0.075, 0.03, 0.055), P, bev=0.006)
    # hutches
    for hi, (x0, x1) in enumerate(((3.10, 4.42), (6.43, 7.80))):
        xm = (x0 + x1) / 2; w = x1 - x0; zf = -6.99
        for xs in (x0 + 0.025, x1 - 0.025):
            box('M_Oak', (xs, 1.86, (ZBACK + zf) / 2), (0.05, 1.82, ZBACK - zf if False else zf - ZBACK), M, bev=0.008)
            box('M_Copper', (xs, 1.86, zf + 0.004), (0.054, 1.80, 0.012), M)
        box('M_TealGlaze', (xm, 1.86, ZBACK + 0.012), (w - 0.06, 1.82, 0.02), M)
        for k, ys in enumerate((1.36, 1.83, 2.30)):
            box('M_Oak', (xm, ys, (ZBACK + zf) / 2), (w - 0.09, 0.035, zf - ZBACK - 0.01), M, bev=0.006)
            box('M_Copper', (xm, ys + 0.004, zf - 0.002), (w - 0.09, 0.03, 0.012), M)
            # scalloped garnet shelf valance
            pts = [(-(w - 0.1) / 2, 0)]
            for i in range(13):
                t = i / 12; pts.append((-(w - 0.1) / 2 + (w - 0.1) * t, -0.035 - 0.022 * abs(math.sin(t * PI * 6))))
            pts.append(((w - 0.1) / 2, 0))
            prism('M_Garnet', pts[::-1], -0.003, 0.003, M @ T(xm, ys - 0.016, zf + 0.004))
        box('M_Oak', (xm, 2.80, (ZBACK + zf) / 2 + 0.02), (w + 0.08, 0.06, zf - ZBACK + 0.06), M, bev=0.012)
        box('M_Oak', (xm, 2.85, (ZBACK + zf) / 2 + 0.01), (w + 0.02, 0.04, zf - ZBACK + 0.03), M, bev=0.01, tint=(0.8, 0.76, 0.72))
        arch = [(-w / 2 + 0.02, 0)] + [((w / 2 - 0.02) * math.cos(PI - PI * i / 16), 0.30 * math.sin(PI * i / 16)) for i in range(17)]
        prism('M_Oak', arch, -0.03, 0.03, M @ T(xm, 2.87, zf - 0.05))
        tube('M_Copper', [(xm + (w / 2 - 0.01) * math.cos(PI - PI * i / 16), 2.87 + 0.31 * math.sin(PI * i / 16), zf - 0.015) for i in range(17)], 0.012, 6, M)
        # medallions are placed without the mirror so they keep facing +Z
        sunburst((0, 0, 0), 0.12, T(sd * xm, 2.99, zf - 0.016), rays=12)
        for i in range(9):
            a = PI * (i + 0.5) / 9
            prism('M_Brass', [(-0.008, 0.14), (0.008, 0.14), (0.0, 0.26)], 0, 0.004, T(sd * xm, 2.95, zf - 0.016) @ RZ(a - PI / 2))
    # window between hutches
    cx = (XA + XB) / 2 + 0.0; cx = 5.425; hw = 0.72; ys = 1.12; ysp = 2.30
    zw = -7.50
    path = [(cx - hw - 0.055, ys, zw)] + [(cx - hw - 0.055, ysp, zw)]
    for i in range(1, 24):
        a = PI - PI * i / 24
        path.append((cx + (hw + 0.055) * math.cos(a), ysp + (hw + 0.055) * math.sin(a), zw))
    path += [(cx + hw + 0.055, ysp, zw), (cx + hw + 0.055, ys, zw)]
    tube('M_Oak', path, 0.08, 4, M, n0=(0, 0, 1), a0=PI / 4)
    outer = [(p[0] + (0 if abs(p[0] - cx) < 1e-6 else 0), p[1], -7.43) for p in path]
    po = [(cx - hw - 0.15, ys, -7.44), (cx - hw - 0.15, ysp, -7.44)] + [(cx + (hw + 0.15) * math.cos(PI - PI * i / 28), ysp + (hw + 0.15) * math.sin(PI - PI * i / 28), -7.44) for i in range(1, 28)] + [(cx + hw + 0.15, ysp, -7.44), (cx + hw + 0.15, ys, -7.44)]
    tube('M_Copper', po, 0.014, 6, M)
    pi_ = [(cx - hw + 0.01, ys + 0.02, -7.43), (cx - hw + 0.01, ysp, -7.43)] + [(cx + (hw - 0.01) * math.cos(PI - PI * i / 28), ysp + (hw - 0.01) * math.sin(PI - PI * i / 28), -7.43) for i in range(1, 28)] + [(cx + hw - 0.01, ysp, -7.43), (cx + hw - 0.01, ys + 0.02, -7.43)]
    tube('M_Brass', pi_, 0.009, 5, M)
    # glass
    gpoly = [(cx - hw, ys)] + [(cx + hw * math.cos(PI - PI * i / 32), ysp + hw * math.sin(PI - PI * i / 32)) for i in range(33)] + [(cx + hw, ys)]
    pw = 2 * hw / 8; ph = 0.19
    gv = [(x, y, -7.545) for x, y in gpoly]
    gf = [list(range(len(gv)))]
    gfuv = [[((x - (cx - hw)) / pw, (y - ys) / ph) for x, y in gpoly]]
    add('M_AmberGlass', gv, gf, M=M, fuv=gfuv)
    for i in range(1, 8):
        x = cx - hw + i * pw
        top = ysp + math.sqrt(max(0, hw * hw - (x - cx) ** 2))
        box('M_Iron', (x, (ys + top) / 2, -7.525), (0.014, top - ys, 0.022), M)
    y = ys + ph
    while y < ysp + hw - 0.05:
        half = hw if y <= ysp else math.sqrt(hw * hw - (y - ysp) ** 2)
        box('M_Iron', (cx, y, -7.525), (2 * half, 0.014, 0.022), M)
        y += ph
    box('M_Oak', (cx, ysp, -7.50), (2 * hw, 0.05, 0.07), M, bev=0.01)
    box('M_Oak', (cx, ys - 0.03, -7.45), (2 * hw + 0.36, 0.06, 0.26), M, bev=0.012)
    box('M_Copper', (cx, ys - 0.03, -7.315), (2 * hw + 0.36, 0.05, 0.012), M)
    for k in range(3):
        box('M_Oak', (cx - 0.45 + k * 0.45, ys - 0.12, -7.52), (0.05, 0.14, 0.10), M, bev=0.01, tint=(0.75, 0.7, 0.66))
    box('M_Oak', (cx, ysp + hw + 0.08, -7.44), (0.16, 0.22, 0.08), M, bev=0.015)
    sunburst((0, 0, 0), 0.06, T(sd * cx, ysp + hw + 0.08, -7.395), rays=8)
    # curtains (garnet), rod and tie-backs
    tube('M_Brass', [(cx - 0.96, 3.13, -7.40), (cx + 0.96, 3.13, -7.40)], 0.014, 8, M)
    for e in (-0.99, 0.99):
        sphere('M_Brass', 0.03, (cx + e, 3.13, -7.40), 10, 6, M)
        box('M_Brass', (cx + e * 0.95, 3.16, -7.49), (0.02, 0.06, 0.18), M)
    for side in (-1, 1):
        xo = cx + side * 0.93
        nu, nv = 11, 16; vs = []
        for j in range(nv + 1):
            t = j / nv; yv = 3.10 - (3.10 - 1.16) * t
            tt = abs(yv - 1.78)
            wv = 0.10 + (0.24 if yv > 1.78 else 0.12) * min(1, tt / (1.32 if yv > 1.78 else 0.6)) ** 1.3
            for i in range(nu + 1):
                u = i / nu
                x = xo - side * wv * u
                zz = -7.405 + 0.03 * math.sin(u * 5 * 2 * PI) * (0.4 + 0.6 * wv / 0.34) + 0.03 * u * (1 - t)
                vs.append((x, yv, zz))
        fs = []; fu = []
        for j in range(nv):
            for i in range(nu):
                a = j * (nu + 1) + i
                fs.append([a, a + 1, a + nu + 2, a + nu + 1])
                fu.append([(i / nu * 2, -j / nv * 4), ((i + 1) / nu * 2, -j / nv * 4), ((i + 1) / nu * 2, -(j + 1) / nv * 4), (i / nu * 2, -(j + 1) / nv * 4)])
        add('M_Garnet', vs, fs, M=M, fuv=fu)
        torus('M_Brass', 0.065, 0.01, 16, 5, M @ T(xo - side * 0.06, 1.78, -7.39) @ S(1.0, 1, 0.5))
        for i in range(5):
            sphere('M_Brass', 0.012, (xo - side * (0.02 + i * 0.03), 1.16, -7.40 + 0.01 * (i % 2)), 6, 4, M)
    # herb rail across the window glow
    tube('M_Oak', [(cx - 0.62, 2.56, -7.30), (cx + 0.62, 2.56, -7.30)], 0.018, 8, M)
    for e in (-0.64, 0.64):
        box('M_Brass', (cx + e, 2.56, -7.40), (0.025, 0.04, 0.22), M)
    herbs = [(0.45, 0.58, 0.32), (0.92, 0.62, 0.22), (0.58, 0.48, 0.76), (0.40, 0.52, 0.28), (0.78, 0.36, 0.14)]
    for k in range(5):
        hx = cx - 0.48 + k * 0.24
        herb_bundle((sd * hx, 2.545, -7.30), rr.uniform(0.32, 0.44), herbs[(k + (sd > 0) * 2) % 5], sprigs=3)
    # props on counter (y=0.952)
    yc = 0.952
    lantern(M, cx - 0.55, yc, -7.08, 1.05)
    box('M_Oak', (cx + 0.02, yc + 0.02, -7.05), (0.44, 0.04, 0.24), M, bev=0.012)
    box('M_Brass', (cx + 0.02, yc + 0.03, -6.928), (0.44, 0.02, 0.006), M)
    for k, (bh, br) in enumerate(((0.22, 0.045), (0.28, 0.05), (0.18, 0.04))):
        bottle(M, cx - 0.12 + k * 0.14, yc + 0.04, -7.06 + 0.03 * (k % 2), bh, br, 'M_GlowBottle' if k != 1 else 'M_AmberGlass')
    jar(M, cx + 0.48, yc, -7.10, 0.13, 0.085, 'M_TealGlaze', lid=False)
    tube('M_Oak', [(cx + 0.48, yc + 0.06, -7.10), (cx + 0.56, yc + 0.22, -7.05)], 0.012, 6, M, rfun=lambda t: 0.018 - 0.008 * t)
    scrolls(M, cx + 0.40, yc, -6.86)
    # in front of hutches on counter
    hx0 = 3.76; hx1 = 7.12
    books(M, hx0 - 0.24, yc, -6.86, 4) if sd > 0 else jar(M, hx0, yc, -6.86, 0.24, 0.08, 'M_Ceramic', (0.78, 0.40, 0.24))
    lantern(M, hx1, yc, -6.86, 0.8) if sd > 0 else books(M, hx1 - 0.2, yc, -6.86, 5)
    # hutch shelves
    shelf_y = (0.97, 1.38, 1.85, 2.32)
    for hi, (x0, x1) in enumerate(((3.10, 4.42), (6.43, 7.80))):
        for k, ys_ in enumerate(shelf_y):
            y0 = ys_ + (0.0175 if k else 0.0)
            pick = (hi * 4 + k + (0 if sd > 0 else 3)) % 8
            xa = x0 + 0.16; xb = x1 - 0.16; zc = -7.18
            if pick == 0:
                jar(M, xa + 0.05, y0, zc, 0.24, 0.085, 'M_TealGlaze'); jar(M, xa + 0.30, y0, zc, 0.17, 0.07, 'M_Ceramic', (0.95, 0.88, 0.72))
                plate(M, xb - 0.1, y0, -7.24, 0.14, (0.95, 0.88, 0.72))
            elif pick == 1:
                for i in range(4):
                    bottle(M, xa + i * 0.13, y0, zc + 0.03 * (i % 2), 0.17 + 0.05 * (i % 3), 0.04, 'M_GlowBottle' if i % 2 == 0 else 'M_AmberGlass')
                vase(M, xb - 0.05, y0, zc, 0.30, 0.08, 'M_Ceramic', (0.80, 0.42, 0.25))
            elif pick == 2:
                books(M, xa - 0.06, y0, zc, 5); scrolls(M, xb - 0.12, y0, zc + 0.03)
            elif pick == 3:
                plate(M, xa + 0.12, y0, -7.24, 0.16, (0.78, 0.40, 0.24)); vase(M, xa + 0.45, y0, zc + 0.03, 0.26, 0.075, 'M_TealGlaze')
                jar(M, xb - 0.06, y0, zc, 0.15, 0.065, 'M_Ceramic', (0.95, 0.88, 0.72))
            elif pick == 4:
                lantern(M, xa + 0.08, y0, zc, 0.75); jar(M, xa + 0.38, y0, zc, 0.2, 0.08, 'M_Ceramic', (0.70, 0.36, 0.22))
                bottle(M, xb - 0.04, y0, zc, 0.24, 0.05)
            elif pick == 5:
                scrolls(M, xa + 0.12, y0, zc); vase(M, xb - 0.12, y0, zc, 0.22, 0.07, 'M_Ceramic', (0.95, 0.88, 0.72))
                bottle(M, xa + 0.45, y0, zc, 0.2, 0.045, 'M_AmberGlass')
            elif pick == 6:
                for i in range(3):
                    jar(M, xa + 0.04 + i * 0.2, y0, zc, 0.14 + 0.03 * i, 0.06 + 0.01 * i, 'M_TealGlaze' if i != 1 else 'M_Ceramic', (0.95, 0.88, 0.72))
                plate(M, xb - 0.08, y0, -7.24, 0.12, (0.78, 0.40, 0.24))
            else:
                books(M, xa - 0.05, y0, zc, 3); bottle(M, xa + 0.32, y0, zc, 0.22, 0.05); jar(M, xb - 0.08, y0, zc, 0.2, 0.08, 'M_TealGlaze')

# ------------------------------------------------------------------ mesh build, UVs, AO, export
def conv(v): return (v[0], -v[2], v[1])

def build_objects():
    root = bpy.data.objects.new('HearthRoom', None); bpy.context.scene.collection.objects.link(root)
    objs = []
    for name in MATS:
        if name not in G: continue
        a = G[name]
        me = bpy.data.meshes.new('Hearth_' + name[2:])
        me.from_pydata([conv(v) for v in a['v']], [], a['f'])
        me.validate(clean_customdata=False)
        me.materials.append(MATS[name])
        ob = bpy.data.objects.new('Hearth_' + name[2:], me)
        bpy.context.scene.collection.objects.link(ob); ob.parent = root
        bm = bmesh.new(); bm.from_mesh(me)
        if name not in ('M_Flagstone', 'M_Grout', 'M_AmberGlass', 'M_Garnet', 'M_Herb'):
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me); bm.free()
        smooth = name in ('M_Brass', 'M_Copper', 'M_Iron', 'M_Ceramic', 'M_Herb', 'M_Flame', 'M_GlowBottle', 'M_Ivory', 'M_Garnet')
        # UVs: authored fuv where given, else box projection in Godot metres
        uvl = me.uv_layers.new(name='UVMap')
        sc = {'M_Oak': 0.9, 'M_TealGlaze': 1.6, 'M_Garnet': 2.5, 'M_Ivory': 2.0, 'M_Ceramic': 3.0, 'M_Herb': 3.0}.get(name, 2.0)
        fuv = a['fuv']; uv = [0.0] * (len(me.loops) * 2)
        for p in me.polygons:
            p.use_smooth = smooth
            given = fuv[p.index] if p.index < len(fuv) else None
            n = p.normal
            for k, li in enumerate(p.loop_indices):
                if given is not None and k < len(given):
                    u, v = given[k]
                else:
                    co = me.vertices[me.loops[li].vertex_index].co
                    ax = max(range(3), key=lambda i: abs(n[i]))
                    if ax == 0: u, v = co.y * sc, co.z * sc
                    elif ax == 1: u, v = co.x * sc, co.z * sc
                    else: u, v = co.x * sc, co.y * sc
                uv[li * 2] = u; uv[li * 2 + 1] = v
        uvl.data.foreach_set('uv', uv)
        objs.append((name, ob))
    return root, objs

EMISSIVE = ('M_AmberGlass', 'M_Flame', 'M_GlowBottle')

def contact(x, y, z):
    """Authored ground shading near the permanent assemblies of the hall (Godot coords)."""
    if y > 0.06: return 1.0
    k = 1.0
    def rect(cx, cz, hx, hz, rad, amt):
        dx = max(0, abs(x - cx) - hx); dz = max(0, abs(z - cz) - hz)
        d = math.hypot(dx, dz)
        return 1 - amt * max(0, 1 - d / rad) ** 1.5
    k *= rect(-3.1, -4.7, 0.95, 0.58, 0.55, 0.55)       # furnace
    k *= rect(-0.35, -2.9, 0.32, 0.32, 0.35, 0.45)      # anvil stump
    k *= rect(2.0, -2.85, 0.65, 0.4, 0.3, 0.25)         # bench
    d = math.hypot(x + 3.1, z + 3.9)                    # soot fan before the forge mouth
    k *= 1 - 0.35 * max(0, 1 - d / 1.4) ** 2
    return k

def bake_ao(objs):
    allv = []; allf = []
    for name, ob in objs:
        if name in ('M_AmberGlass',): continue
        me = ob.data; o = len(allv)
        allv.extend(v.co.copy() for v in me.vertices)
        allf.extend([o + i for i in p.vertices] for p in me.polygons)
    bvh = BVHTree.FromPolygons(allv, allf, epsilon=0.0)
    N = 12; dirs = []
    for i in range(N):
        u = (i + 0.5) / N; r = math.sqrt(u); ph = i * 2.399963
        dirs.append((r * math.cos(ph), r * math.sin(ph), math.sqrt(1 - u)))
    maxd = 0.45; nver = 0
    for name, ob in objs:
        me = ob.data; a = G[name]
        cols = []
        for vi, v in enumerate(me.vertices):
            tint = a['c'][vi]
            if name in EMISSIVE:
                cols.extend((1, 1, 1, 1)); continue
            n = v.normal
            if n.length < 0.5: n = Vector((0, 0, 1))
            t = n.orthogonal().normalized(); b = n.cross(t)
            o = v.co + n * 0.003
            occ = 0.0
            for dx, dy, dz in dirs:
                d = t * dx + b * dy + n * dz
                hit = bvh.ray_cast(o, d, maxd)
                if hit[0] is not None: occ += (1 - hit[3] / maxd) ** 0.6
            ao = max(0.3, 1 - 0.9 * occ / N)
            g = a['v'][vi]; ao *= contact(*g)
            cols.extend((tint[0] * ao, tint[1] * ao, tint[2] * ao, 1.0))
            nver += 1
        ca = me.color_attributes.new('COLOR_0', 'FLOAT_COLOR', 'POINT')
        ca.data.foreach_set('color', cols)
        me.color_attributes.active_color = ca
        try: me.color_attributes.render_color_index = 0
        except Exception: pass
    log('AO rays on', nver, 'verts')

def export(path):
    props = bpy.ops.export_scene.gltf.get_rna_type().properties
    kw = dict(filepath=path, export_format='GLB', export_yup=True, export_apply=True, export_texcoords=True,
              export_normals=True, export_materials='EXPORT', use_selection=False, export_cameras=False,
              export_lights=False, export_extras=False)
    keys = props.keys()
    if 'export_vertex_color' in keys:
        items = [e.identifier for e in props['export_vertex_color'].enum_items]
        if 'NAME' in items and 'export_vertex_color_name' in keys:
            kw['export_vertex_color'] = 'NAME'; kw['export_vertex_color_name'] = 'COLOR_0'
        elif 'ACTIVE' in items: kw['export_vertex_color'] = 'ACTIVE'
        if 'export_all_vertex_colors' in keys: kw['export_all_vertex_colors'] = False
        if 'export_active_vertex_color_when_no_material' in keys: kw['export_active_vertex_color_when_no_material'] = True
    elif 'export_colors' in keys:
        kw['export_colors'] = True
    if 'export_image_format' in keys: kw['export_image_format'] = 'AUTO'
    log('export kwargs', {k: v for k, v in kw.items() if 'color' in k})
    bpy.ops.export_scene.gltf(**kw)

def stats(objs):
    tris = 0; lines = []
    for name, ob in objs:
        me = ob.data; me.calc_loop_triangles(); t = len(me.loop_triangles); tris += t
        bb = [Vector(c) for c in ob.bound_box]
        lines.append((name, t, len(me.vertices)))
    return tris, lines

def preview(objs):
    sc = bpy.context.scene
    for eng in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE'):
        try: sc.render.engine = eng; break
        except Exception: pass
    try: sc.eevee.taa_render_samples = 24
    except Exception: pass
    sc.render.resolution_x = 1120; sc.render.resolution_y = 700
    sc.view_settings.view_transform = 'AgX' if 'AgX' in [i.identifier for i in sc.view_settings.bl_rna.properties['view_transform'].enum_items] else 'Filmic'
    w = bpy.data.worlds.new('W'); sc.world = w; w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (0.20, 0.24, 0.30, 1)
    w.node_tree.nodes['Background'].inputs[1].default_value = 0.35
    # vertex colour into preview shading
    for name, ob in objs:
        m = MATS[name]; nt = m.node_tree; b = nt.nodes.get('Principled BSDF')
        src = b.inputs['Base Color'].links[0].from_socket if b.inputs['Base Color'].links else None
        ca = nt.nodes.new('ShaderNodeVertexColor'); ca.layer_name = 'COLOR_0'
        mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs[0].default_value = 1
        if src: nt.links.new(src, mx.inputs[6])
        else: mx.inputs[6].default_value = b.inputs['Base Color'].default_value
        nt.links.new(ca.outputs['Color'], mx.inputs[7]); nt.links.new(mx.outputs[2], b.inputs['Base Color'])
    def mk(name, col, loc, size):
        bpy.ops.mesh.primitive_cube_add(size=1, location=conv(loc)); o = bpy.context.object
        o.scale = (size[0], size[2], size[1]); m = bpy.data.materials.new(name)
        m.diffuse_color = (*col, 1); m.use_nodes = True
        m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (*col, 1)
        o.data.materials.append(m)
    mk('wall', (0.62, 0.58, 0.50), (0, 2.4, -7.62), (17, 4.8, 0.06))
    mk('door', (0.05, 0.12, 0.12), (0, 1.4, -7.55), (3.1, 2.8, 0.06))
    mk('furnace', (0.12, 0.11, 0.11), (-3.1, 0.92, -4.7), (1.9, 1.84, 1.16))
    mk('chimney', (0.35, 0.36, 0.38), (-3.1, 3.5, -4.7), (0.9, 3.3, 0.7))
    mk('anvil', (0.20, 0.13, 0.08), (-0.35, 0.45, -2.9), (0.8, 0.9, 0.8))
    mk('brann', (0.18, 0.32, 0.30), (0, 0.8, -4), (0.6, 1.6, 0.4))
    mk('bench', (0.30, 0.18, 0.09), (2.0, 0.45, -2.85), (1.4, 0.9, 0.8))
    def light(loc, col, power, r=0.1):
        ld = bpy.data.lights.new('L', 'POINT'); ld.energy = power; ld.color = col; ld.shadow_soft_size = r
        o = bpy.data.objects.new('L', ld); o.location = conv(loc); sc.collection.objects.link(o)
    light((0, 3.1, -3.9), (1.0, 0.7, 0.4), 260, 0.4)
    light((-3.1, 0.9, -3.9), (1.0, 0.5, 0.2), 160, 0.3)
    light((5.4, 2.0, -6.6), (1.0, 0.65, 0.35), 70, 0.5)
    light((-5.4, 2.0, -6.6), (1.0, 0.65, 0.35), 70, 0.5)
    light((0, 3.5, 0.5), (0.8, 0.88, 1.0), 300, 1.0)
    sun = bpy.data.lights.new('S', 'SUN'); sun.energy = 1.2; so = bpy.data.objects.new('S', sun)
    so.rotation_euler = (math.radians(50), 0, math.radians(-30)); sc.collection.objects.link(so)
    cam = bpy.data.cameras.new('C'); cam.lens = 16; co = bpy.data.objects.new('C', cam); sc.collection.objects.link(co)
    sc.camera = co
    for tag, eye, tgt in (('eye', (0, 1.65, 1.1), (0, 1.75, -4.5)), ('right', (1.6, 1.65, -3.2), (5.6, 1.7, -7.3)), ('floor', (0.5, 4.5, 1.5), (-0.3, 0, -3.5))):
        e = Vector(conv(eye)); t = Vector(conv(tgt))
        co.location = e; co.rotation_euler = (t - e).to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = os.path.join(OUT, 'preview_%s.png' % tag)
        bpy.ops.render.render(write_still=True)
        log('rendered', tag)

def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    Tx = make_textures(); log('textures')
    make_materials(Tx)
    build_floor(); log('floor')
    build_canopy(); log('canopy')
    build_rack(); log('rack')
    build_side(1); build_side(-1); log('alcoves')
    root, objs = build_objects(); log('objects')
    bake_ao(objs)
    tris, lines = stats(objs)
    for l in lines: log('  %-14s tris %6d verts %6d' % l)
    log('TOTAL tris', tris, 'surfaces', len(objs))
    path = os.path.join(OUT, 'hearthroom.glb')
    export(path); log('exported', path, os.path.getsize(path))
    with open(os.path.join(OUT, 'metrics.txt'), 'w') as f:
        f.write('total_tris %d\nsurfaces %d\n' % (tris, len(objs)))
        for l in lines: f.write('%s tris %d verts %d\n' % l)
    if RENDER: preview(objs)

main()
