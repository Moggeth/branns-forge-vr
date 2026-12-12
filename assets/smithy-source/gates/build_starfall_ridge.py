# Starfall Ridge hero gateway - deterministic Blender build script.
# Run: blender -b -t 2 --factory-startup --python-exit-code 1 -P src/build_starfall_ridge.py
# Geometry is authored in GODOT coordinates (X right, Y up, +Z to viewer) and converted
# to Blender (x,-z,y) on finalize; glTF exported with export_yup=True.
import bpy, bmesh, math, random, json, os, struct, time
import numpy as np
from math import sin, cos, pi, radians, sqrt
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

T0 = time.time()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'output')
os.makedirs(OUT, exist_ok=True)
GLB = os.path.join(OUT, 'starfall_ridge.glb')
random.seed(1213)

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.images, bpy.data.lights, bpy.data.cameras):
    for d in list(coll):
        coll.remove(d)

def V(x, y, z):
    return Vector((x, y, z))

C = V(0.0, 3.84, 0.0)          # armillary centre
GB = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))  # godot->blender

# ------------------------------------------------------------------ textures
def up(grid, size):
    res = grid.shape[0]
    c = np.arange(size) * res / size
    i0 = np.floor(c).astype(int); f = c - i0; f = f * f * (3 - 2 * f); i1 = (i0 + 1) % res
    a = grid[i0][:, i0]; b = grid[i0][:, i1]; c_ = grid[i1][:, i0]; d = grid[i1][:, i1]
    fx = f[None, :]; fy = f[:, None]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c_ * (1 - fx) + d * fx) * fy

def fbm(size, base, octaves, seed, gain=0.5):
    r = np.random.default_rng(seed); out = np.zeros((size, size)); amp = 1.0; tot = 0.0
    for k in range(octaves):
        res = base * 2 ** k
        if res > size:
            break
        out += amp * up(r.random((res, res)), size); tot += amp; amp *= gain
    return out / tot

def nrm_from_h(h, strength):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * strength
    n = np.stack([-dx, -dy, np.ones_like(h)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return n * 0.5 + 0.5

def make_img(name, rgb, noncolor=False):
    s = rgb.shape[0]
    img = bpy.data.images.new(name, s, s, alpha=False)
    px = np.ones((s, s, 4), dtype=np.float32); px[..., :3] = np.clip(rgb, 0, 1)
    img.pixels.foreach_set(px.ravel())
    if noncolor:
        img.colorspace_settings.name = 'Non-Color'
    try:
        img.pack()
    except Exception as e:
        print('pack failed', name, e)
    return img

def flecks(S, prob, seed):
    r = np.random.default_rng(seed)
    m = r.random((S, S)) > prob
    m2 = m | np.roll(m, 1, 0) | np.roll(m, 1, 1)
    return m, m2

# Lapis (1024)
S = 1024
n1 = fbm(S, 4, 7, 11); n2 = fbm(S, 8, 6, 12)
vein = 1 - np.abs(2 * fbm(S, 3, 7, 13) - 1); vein = np.clip((vein - 0.88) / 0.12, 0, 1) ** 2
deep = np.array([0.06, 0.09, 0.40]); ultra = np.array([0.15, 0.24, 0.80]); violet = np.array([0.36, 0.16, 0.70])
t = np.clip((n1 - 0.3) * 2.2, 0, 1)[..., None]
lap = deep * (1 - t) + ultra * t
v = np.clip((n2 - 0.5) * 3.0, 0, 1)[..., None]
lap = lap * (1 - v * 0.55) + violet * v * 0.55
lap = lap * (1 - vein[..., None] * 0.55) + np.array([0.50, 0.58, 0.86]) * vein[..., None] * 0.55
fc, fc2 = flecks(S, 0.9978, 14)
star_c = np.array([0.80, 0.86, 1.0])
lap[fc2] = lap[fc2] * 0.35 + star_c * 0.65
lap[fc] = star_c
lap_h = n1 * 0.5 + n2 * 0.3 - vein * 0.3 + fc2 * 0.25
img_lap = make_img('SFR_tex_lapis_blue', lap)
lapv = np.clip(lap * np.array([1.55, 0.72, 0.92]) + np.array([0.04, 0.0, 0.03]), 0, 1)
lapv[fc] = np.array([0.88, 0.84, 1.0])
img_lapv = make_img('SFR_tex_lapis_violet', lapv)
img_lapn = make_img('SFR_tex_lapis_normal', nrm_from_h(lap_h[::2, ::2], 2.0), True)

# Meteor rock (512)
S = 512
r1 = fbm(S, 4, 6, 21); r2 = fbm(S, 16, 4, 22)
crack = 1 - np.abs(2 * fbm(S, 6, 5, 23) - 1); crack = np.clip((crack - 0.90) / 0.10, 0, 1)
rock = np.array([0.055, 0.05, 0.075]) + np.array([0.10, 0.08, 0.15]) * r1[..., None] + 0.04 * r2[..., None]
rock *= (1 - 0.65 * crack[..., None])
rf, rf2 = flecks(S, 0.996, 24)
rock[rf2] = rock[rf2] * 0.5 + np.array([0.40, 0.42, 0.58]) * 0.5
rock[rf] = np.array([0.55, 0.62, 0.85])
img_rock = make_img('SFR_tex_meteor_rock', rock)
img_rockn = make_img('SFR_tex_meteor_normal', nrm_from_h(r1 * 0.8 + r2 * 0.4 - crack * 0.6, 3.5), True)

# Engraved moon-silver (512): tiled star-chart guilloche
yy, xx = np.mgrid[0:S, 0:S] / S
tx = (xx * 4) % 1 - 0.5; ty = (yy * 4) % 1 - 0.5
rr = np.hypot(tx, ty); aa = np.arctan2(ty, tx)
eng = np.zeros((S, S))
for rad in (0.18, 0.31, 0.44):
    eng = np.maximum(eng, np.clip(1 - np.abs(rr - rad) / 0.012, 0, 1))
eng = np.maximum(eng, np.clip(1 - np.abs(np.sin(aa * 6)) * rr / 0.012, 0, 1) * (rr > 0.18) * (rr < 0.44))
eng = np.maximum(eng, np.clip(1 - np.abs(np.sin(rr * 60 + aa * 3)) / 0.15, 0, 1) * (rr < 0.17) * 0.6)
brush = fbm(S, 64, 3, 31)
sil = np.array([0.70, 0.74, 0.88]) * (0.88 + 0.12 * brush[..., None])
sil = sil * (1 - 0.55 * eng[..., None]) + np.array([0.12, 0.10, 0.22]) * 0.55 * eng[..., None] * 0
img_sil = make_img('SFR_tex_moon_silver', sil)
img_siln = make_img('SFR_tex_silver_normal', nrm_from_h(-eng * 0.6 + brush * 0.1, 3.0), True)
print('textures %.1fs' % (time.time() - T0))

# ------------------------------------------------------------------ materials
def mat(name, base=(0.5, 0.5, 0.5), img=None, nrm=None, metal=0.0, rough=0.5, emit=None, estr=0.0, nstr=1.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    if img:
        tx_ = nt.nodes.new('ShaderNodeTexImage'); tx_.image = img
        nt.links.new(tx_.outputs['Color'], b.inputs['Base Color'])
    else:
        b.inputs['Base Color'].default_value = (*base, 1)
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    if nrm:
        tn = nt.nodes.new('ShaderNodeTexImage'); tn.image = nrm
        nm = nt.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = nstr
        nt.links.new(tn.outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
    if emit:
        b.inputs['Emission Color'].default_value = (*emit, 1)
        b.inputs['Emission Strength'].default_value = estr
    return m

mat('SFR_Lapis_Ultramarine', img=img_lap, nrm=img_lapn, rough=0.32)
mat('SFR_Lapis_Violet', img=img_lapv, nrm=img_lapn, rough=0.30)
mat('SFR_MoonSilver', img=img_sil, nrm=img_siln, metal=1.0, rough=0.26)
mat('SFR_Silver_Blackened', base=(0.10, 0.09, 0.16), metal=0.9, rough=0.38)
mat('SFR_MeteorRock', img=img_rock, nrm=img_rockn, rough=0.78, nstr=1.4)
mat('SFR_Obsidian_Plate', base=(0.025, 0.018, 0.05), metal=0.2, rough=0.22)
mat('SFR_Ice_Crystal', base=(0.20, 0.55, 0.95), rough=0.12, emit=(0.25, 0.55, 1.0), estr=0.8)
mat('SFR_Starlight_Glow', base=(0.75, 0.80, 1.0), rough=0.3, emit=(0.70, 0.78, 1.0), estr=4.0)
mat('SFR_Violet_Ember', base=(0.45, 0.20, 0.85), rough=0.4, emit=(0.62, 0.25, 1.0), estr=3.5)
mat('SFR_Pearl_Core', base=(0.92, 0.90, 1.0), rough=0.15, emit=(0.92, 0.88, 1.0), estr=9.0)
GLOWS = {'SFR_Starlight_Glow', 'SFR_Violet_Ember', 'SFR_Pearl_Core', 'SFR_Ice_Crystal'}

# ------------------------------------------------------------------ parts
class Part:
    def __init__(self, name, mats, pivot=V(0, 0, 0), parent=None, flat=False):
        self.name = name; self.mats = list(mats); self.pivot = Vector(pivot); self.parent = parent
        self.bm = bmesh.new(); self.flat = flat
    def mi(self, m):
        return self.mats.index(m)

PARTS = []
def part(name, mats, pivot=V(0, 0, 0), parent=None, flat=False):
    p = Part(name, mats, pivot, parent, flat); PARTS.append(p); return p

STATIC_MATS = ['SFR_Lapis_Ultramarine', 'SFR_Lapis_Violet', 'SFR_MoonSilver', 'SFR_Silver_Blackened',
               'SFR_MeteorRock', 'SFR_Obsidian_Plate', 'SFR_Ice_Crystal', 'SFR_Starlight_Glow', 'SFR_Violet_Ember']
ST = {}
for m in STATIC_MATS:
    nm = 'Static_' + m[4:]
    ST[m] = part(nm, [m], flat=(m in ('SFR_MeteorRock', 'SFR_Ice_Crystal')))

class Tgt:
    """target = (bm, material index)"""
    def __init__(self, p, m):
        self.bm = p.bm; self.mi = p.mi(m)
def S_(m):
    return Tgt(ST[m], m)
def P_(p, m):
    return Tgt(p, m)

def track(tg, fn):
    before = set(tg.bm.faces)
    fn()
    for f in set(tg.bm.faces) - before:
        f.material_index = tg.mi

# ------------------------------------------------------------------ primitives
def grid(tg, P, cu=False, cv=False, cap=False):
    bm = tg.bm
    nI = len(P); nJ = len(P[0])
    Vs = [[bm.verts.new(p) for p in row] for row in P]
    I = nI if cu else nI - 1; J = nJ if cv else nJ - 1
    for i in range(I):
        for j in range(J):
            a = Vs[i][j]; b = Vs[(i + 1) % nI][j]; c = Vs[(i + 1) % nI][(j + 1) % nJ]; d = Vs[i][(j + 1) % nJ]
            try:
                f = bm.faces.new((a, b, c, d)); f.material_index = tg.mi
            except ValueError:
                pass
    if cap and not cu and cv:
        for row in (Vs[0], Vs[-1]):
            try:
                f = bm.faces.new(row); f.material_index = tg.mi
            except ValueError:
                pass
    return Vs

def sweep(tg, path, Ns, Bs, prof, closed=False, cap=True):
    P = []
    for k, p in enumerate(path):
        pr = prof(k) if callable(prof) else prof
        P.append([p + Ns[k] * a + Bs[k] * b for (a, b) in pr])
    return grid(tg, P, cu=closed, cv=True, cap=cap and not closed)

def ptframes(P, closed=False, upv=V(0, 1, 0)):
    n = len(P); T = []
    for i in range(n):
        if closed:
            d = P[(i + 1) % n] - P[i - 1]
        else:
            d = P[min(i + 1, n - 1)] - P[max(i - 1, 0)]
        T.append(d.normalized())
    a = upv if abs(T[0].dot(upv)) < 0.9 else V(1, 0, 0)
    N = [(a - T[0] * a.dot(T[0])).normalized()]
    for i in range(1, n):
        q = T[i - 1].rotation_difference(T[i]); N.append((q @ N[-1]).normalized())
    B = [T[i].cross(N[i]) for i in range(n)]
    return N, B

def circ(n, ra, rb=None, cx=0.0, cy=0.0, e=2.0):
    rb = ra if rb is None else rb; pts = []
    for i in range(n):
        t = 2 * pi * i / n; c = cos(t); s = sin(t)
        pts.append((cx + ra * math.copysign(abs(c) ** (2 / e), c), cy + rb * math.copysign(abs(s) ** (2 / e), s)))
    return pts

def tube(tg, path, r, n=8, closed=False, cap=True, upv=V(0, 1, 0)):
    N, B = ptframes(path, closed, upv)
    rs = r if isinstance(r, (list, tuple)) else [r] * len(path)
    def prof(k):
        return circ(n, rs[k])
    return sweep(tg, path, N, B, prof, closed, cap)

def revolve(tg, c, prof, n=24, axis='Y'):
    P = []
    for (r, h) in prof:
        row = []
        for j in range(n):
            a = 2 * pi * j / n
            if axis == 'Y':
                row.append(c + V(r * cos(a), h, r * sin(a)))
            else:
                row.append(c + V(r * cos(a), r * sin(a), h))
        P.append(row)
    return grid(tg, P, cv=True)

def bbox(tg, c, s, bev=0.02, seg=2):
    def fn():
        ret = bmesh.ops.create_cube(tg.bm, size=1.0, matrix=Matrix.Translation(c) @ Matrix.Diagonal((s[0], s[1], s[2], 1)))
        vs = ret['verts']; es = list({e for vv in vs for e in vv.link_edges})
        if bev > 0:
            bmesh.ops.bevel(tg.bm, geom=vs + es, offset=bev, offset_type='OFFSET', segments=seg,
                            profile=0.5, affect='EDGES', clamp_overlap=True)
    track(tg, fn)

def ico(tg, c, r, sub=2, deform=None, scale=(1, 1, 1)):
    def fn():
        ret = bmesh.ops.create_icosphere(tg.bm, subdivisions=sub, radius=r, matrix=Matrix.Translation(c))
        for vv in ret['verts']:
            d = vv.co - c
            if deform:
                d = d * deform(d.normalized())
            vv.co = c + V(d.x * scale[0], d.y * scale[1], d.z * scale[2])
    track(tg, fn)

def star(tg, c, w, u, R, r, n=4, depth=0.02, back=0.006):
    bm = tg.bm
    w = w.normalized(); u = (u - w * u.dot(w)).normalized(); vv = w.cross(u)
    ring = []
    for i in range(2 * n):
        a = pi * i / n; rad = R if i % 2 == 0 else r
        ring.append(bm.verts.new(c + u * (rad * cos(a)) + vv * (rad * sin(a))))
    f0 = bm.verts.new(c + w * depth); b0 = bm.verts.new(c - w * back)
    for i in range(2 * n):
        a = ring[i]; b = ring[(i + 1) % (2 * n)]
        bm.faces.new((a, b, f0)).material_index = tg.mi
        bm.faces.new((b, a, b0)).material_index = tg.mi

def mknoise(seed, n=6):
    r = random.Random(seed); terms = []
    for k in range(n):
        terms.append((r.randint(1, 3 + k), r.uniform(2, 6) * (1 + k * 0.6), r.uniform(0, 6.28), 1 / (1 + k * 0.7)))
    tot = sum(t_[3] for t_ in terms)
    def f(a, h):
        return sum(amp * sin(fa * a + fh * h + ph) for fa, fh, ph, amp in terms) / tot
    return f

def rock_column(tg, cx, cz, y0, y1, rx0, rz0, rx1, rz1, seed, lean=0.0, nu=18, nv=22, amp=0.26):
    f = mknoise(seed)
    def surf(a, t, off=0.0):
        h = y0 + (y1 - y0) * t
        rx = rx0 + (rx1 - rx0) * t; rz = rz0 + (rz1 - rz0) * t
        r = 1 + amp * f(a, h)
        # chisel facets: quantise radius slightly for meteor-cut planes
        r = r + 0.05 * math.floor(r * 6) / 6 - 0.05 * r
        return V(cx + lean * t * t + (rx * r + off) * cos(a), h, cz + (rz * r + off) * sin(a))
    rows = [[surf(2 * pi * i / nu, j / nv) for i in range(nu)] for j in range(nv + 1)]
    rows.append([V(cx + lean + rx1 * 0.55 * cos(2 * pi * i / nu), y1 + 0.06, cz + rz1 * 0.55 * sin(2 * pi * i / nu)) for i in range(nu)])
    rows.append([V(cx + lean, y1 + 0.10, cz)] * nu)
    grid(tg, rows, cv=True)
    return surf

def meteor(tg, c, r, seed, sub=2, scale=(1, 1, 1)):
    f = mknoise(seed, 5)
    def deform(d):
        a = math.atan2(d.z, d.x)
        return 1 + 0.30 * f(a * 1.0, d.y * 2.5) + 0.12 * f(a * 3 + 1, d.y * 6)
    ico(tg, c, r, sub, deform, scale)

def crystal(tg, base, direction, length, rad, sides=6):
    d = direction.normalized(); u = d.orthogonal().normalized(); w = d.cross(u)
    bm = tg.bm
    ring0 = [bm.verts.new(base + (u * cos(2 * pi * i / sides) + w * sin(2 * pi * i / sides)) * rad) for i in range(sides)]
    ring1 = [bm.verts.new(base + d * length * 0.78 + (u * cos(2 * pi * i / sides) + w * sin(2 * pi * i / sides)) * rad * 0.9) for i in range(sides)]
    tip = bm.verts.new(base + d * length)
    for i in range(sides):
        j = (i + 1) % sides
        bm.faces.new((ring0[i], ring0[j], ring1[j], ring1[i])).material_index = tg.mi
        bm.faces.new((ring1[i], ring1[j], tip)).material_index = tg.mi
    bm.faces.new(list(reversed(ring0))).material_index = tg.mi

def crystal_cluster(tg, base, up_dir, seed, n=5, size=0.22):
    r = random.Random(seed)
    for i in range(n):
        d = (up_dir + V(r.uniform(-0.6, 0.6), r.uniform(-0.2, 0.4), r.uniform(-0.5, 0.5))).normalized()
        crystal(tg, base + V(r.uniform(-0.04, 0.04), 0, r.uniform(-0.04, 0.04)), d, size * r.uniform(0.5, 1.0), size * r.uniform(0.10, 0.16))

# ------------------------------------------------------------------ portal rim path
RIM_L = 1.94 + pi * 0.84 + 1.94
def rim_at(s):
    R = 0.84
    if s < 1.94:
        return V(R, s, 0), V(1, 0, 0)
    if s < 1.94 + pi * R:
        a = (s - 1.94) / R
        return V(R * cos(a), 1.94 + R * sin(a), 0), V(cos(a), sin(a), 0)
    y = 1.94 - (s - 1.94 - pi * R)
    return V(-R, y, 0), V(-1, 0, 0)

def rim_samples(n, s0=-0.02, s1=RIM_L + 0.02):
    P = []; N = []; Ss = []
    for i in range(n + 1):
        s = s0 + (s1 - s0) * i / n
        if s < 0:
            p, nn = V(0.84, s, 0), V(1, 0, 0)
        elif s > RIM_L:
            p, nn = V(-0.84, RIM_L - s, 0), V(-1, 0, 0)
        else:
            p, nn = rim_at(s)
        P.append(p); N.append(nn); Ss.append(s)
    return P, N, Ss

ZB = V(0, 0, 1)
RP, RN, RS = rim_samples(110)
RP2, RN2, RS2 = rim_samples(150)
RP3, RN3, RS3 = rim_samples(60)
RB = [ZB] * len(RP)

# --- main jamb / archivolt (lapis ultramarine), built hard against the opening
J = [(0, -0.30), (0, 0.30), (0.03, 0.33), (0.07, 0.335), (0.09, 0.31), (0.11, 0.31), (0.13, 0.34), (0.17, 0.355),
     (0.21, 0.34), (0.23, 0.31), (0.27, 0.30), (0.295, 0.26), (0.295, -0.26), (0.27, -0.30), (0.23, -0.31),
     (0.17, -0.335), (0.11, -0.31), (0.07, -0.325), (0.03, -0.32)]
sweep(S_('SFR_Lapis_Ultramarine'), RP, RN, RB, J)
# outer roll (violet lapis) - big soft torus moulding
ROLL = circ(16, 0.10, 0.30, 0.38, 0.0, 2.6)
sweep(S_('SFR_Lapis_Violet'), RP, RN, RB, ROLL)
# silver beads: groove bead + outer corner beads (front and back)
for (o, z, r) in ((0.10, 0.316, 0.013), (0.10, -0.318, 0.013), (0.29, 0.29, 0.02), (0.29, -0.29, 0.02), (0.48, 0.0, 0.025)):
    sweep(S_('SFR_MoonSilver'), RP3, RN3, [ZB] * len(RP3), circ(5, r, r, o, z))
# luminous contoured inner trim - scalloped bead at front and back lip of the opening
for zc in (0.322, -0.318):
    def tprof(k, zc=zc):
        s = RS2[k]; sc = 1.0 + 0.45 * max(0.0, sin(s * 38.0)) ** 2
        return circ(6, 0.016, 0.014 * sc, 0.019, zc + (0.004 * sc if zc > 0 else -0.004 * sc))
    sweep(S_('SFR_Starlight_Glow'), RP2, RN2, [ZB] * len(RP2), tprof)

# silver vine tracery on the roll front/back with star blossoms
def roll_z(do):
    q = min(1.0, abs(do) / 0.10)
    return 0.30 * max(0.0, 1 - q ** 2.6) ** (1 / 2.6)
for side in (1, -1):
    VP, VN, VS = rim_samples(150, 0.25, RIM_L - 0.25)
    path = []
    for p, nn, s in zip(VP, VN, VS):
        do = 0.06 * sin(s * 11.0)
        path.append(p + nn * (0.38 + do) + ZB * side * (roll_z(do) + 0.004))
    tube(S_('SFR_MoonSilver'), path, 0.0075, n=4, upv=ZB)
    # stars at crests
    k = 0; s = 0.25
    while s < RIM_L - 0.3:
        s += pi / 11.0
        p, nn = rim_at(s)
        do = 0.06 * sin(s * 11.0)
        c = p + nn * (0.38 + do) + ZB * side * (roll_z(do) + 0.006)
        big = (k % 3 == 0)
        star(S_('SFR_Starlight_Glow' if big or side < 0 else 'SFR_Violet_Ember'), c, ZB * side, nn,
             0.042 if big else 0.024, 0.012 if big else 0.008, 4, 0.022 if big else 0.012)
        k += 1

# ------------------------------------------------------------------ plinths & threshold
for sg in (1, -1):
    bbox(S_('SFR_MeteorRock'), V(sg * 1.22, 0.09, 0.07), (0.76, 0.18, 1.02), 0.05, 2)
    bbox(S_('SFR_Lapis_Ultramarine'), V(sg * 1.215, 0.27, 0.05), (0.70, 0.18, 0.88), 0.04, 2)
    bbox(S_('SFR_MoonSilver'), V(sg * 1.215, 0.375, 0.05), (0.66, 0.035, 0.84), 0.012, 1)
    # silver base fillet band around plinth top
threshold = S_('SFR_Silver_Blackened')
bbox(threshold, V(0, 0.013, 0.0), (1.68, 0.026, 0.62), 0.008, 1)
# inlaid star compass on the floor (flat, y <= 0.04)
cp = [V(0.25 * cos(2 * pi * i / 48), 0.031, 0.25 * sin(2 * pi * i / 48)) for i in range(48)]
sweep(S_('SFR_Violet_Ember'), cp, [V(cos(2 * pi * i / 48), 0, sin(2 * pi * i / 48)) for i in range(48)],
      [V(0, 1, 0)] * 48, circ(6, 0.012, 0.006), closed=True)
star(S_('SFR_Starlight_Glow'), V(0, 0.028, 0), V(0, 1, 0), V(1, 0, 0), 0.20, 0.035, 8, 0.012, 0.002)

# ------------------------------------------------------------------ meteor piers
rock = S_('SFR_MeteorRock')
surfR = rock_column(rock, 1.36, -0.02, 0.30, 2.50, 0.17, 0.26, 0.12, 0.18, 7, lean=0.02)
surfL = rock_column(rock, -1.37, -0.03, 0.30, 3.50, 0.18, 0.26, 0.06, 0.08, 19, lean=-0.03, nv=30)
meteor(rock, V(1.36, 2.60, 0.0), 0.19, 41, sub=2, scale=(1.0, 0.8, 1.25))
meteor(rock, V(-1.08, 0.46, 0.42), 0.15, 42, sub=2, scale=(1.2, 0.8, 0.9))
meteor(rock, V(-1.25, 2.05, 0.20), 0.12, 43, sub=1)
meteor(rock, V(0.0, 3.18, -0.26), 0.20, 44, sub=2, scale=(1.3, 0.85, 1.0))
meteor(rock, V(1.12, 0.47, -0.36), 0.13, 45, sub=1)
crys = S_('SFR_Ice_Crystal')
crystal_cluster(crys, V(-1.08, 0.56, 0.50), V(0.3, 1, 0.5), 51, 5, 0.22)
crystal_cluster(crys, V(1.42, 2.70, 0.10), V(0.6, 1, 0.2), 52, 4, 0.18)
crystal_cluster(crys, V(1.20, 0.52, -0.40), V(0.4, 1, -0.6), 53, 4, 0.20)
crystal_cluster(crys, V(-1.28, 2.10, 0.28), V(-0.3, 0.6, 1), 54, 3, 0.12)

# silver straps around piers
for surf, ts in ((surfR, (0.08, 0.55, 0.93)), (surfL, (0.06, 0.42, 0.78, 0.95))):
    for t_ in ts:
        path = [surf(2 * pi * i / 32, t_, 0.012) for i in range(32)]
        tube(S_('SFR_MoonSilver'), path, 0.014, n=5, closed=True)
# ember veins wandering across rock
for surf, sd in ((surfR, 1.0), (surfL, 2.3), (surfL, 4.1)):
    path = []
    for i in range(60):
        t_ = 0.12 + 0.75 * i / 59
        a = pi / 2 + 0.9 * sin(t_ * 9 + sd) + 0.25 * sin(t_ * 23 + sd * 2) + (sd - 2) * 0.5
        path.append(surf(a, t_, 0.004))
    tube(S_('SFR_Violet_Ember'), path, 0.0065, n=5)
# engraved constellation chart traceries on the piers (silver lines + glowing stars)
CONST_L = [(1.45, 0.48), (1.75, 0.54), (1.55, 0.60), (1.30, 0.66), (1.70, 0.70), (1.95, 0.75), (1.60, 0.82)]
CONST_R = [(1.30, 0.25), (1.65, 0.30), (1.95, 0.22), (1.80, 0.40), (1.50, 0.47)]
for surf, pts in ((surfL, CONST_L), (surfR, CONST_R)):
    for i in range(len(pts) - 1):
        (a0, t0), (a1, t1) = pts[i], pts[i + 1]
        path = [surf(a0 + (a1 - a0) * k / 6, t0 + (t1 - t0) * k / 6, 0.012) for k in range(7)]
        tube(S_('SFR_MoonSilver'), path, 0.006, n=5)
    for i, (a, t_) in enumerate(pts):
        c = surf(a, t_, 0.016); w = (c - surf(a, t_, 0.0)).normalized()
        star(S_('SFR_Starlight_Glow'), c, w, V(0, 1, 0), 0.04 if i % 2 == 0 else 0.026, 0.01, 4, 0.02)

# ------------------------------------------------------------------ nameplate + reveal
def smooth(e0, e1, x):
    t_ = min(1, max(0, (x - e0) / (e1 - e0))); return t_ * t_ * (3 - 2 * t_)
def ptop(x): return 3.17 + 0.10 * (1 - min(1, abs(x) / 1.0)) ** 2
def pbot(x): return 2.80 - 0.10 * smooth(0.45, 0.95, abs(x))
outline = []
for i in range(41):
    x = -1.0 + 2.0 * i / 40; outline.append((x, pbot(x)))
yc = (ptop(1.0) + pbot(1.0)) / 2; ry = (ptop(1.0) - pbot(1.0)) / 2
for i in range(1, 12):
    a = -pi / 2 + pi * i / 12; outline.append((1.0 + 0.085 * cos(a), yc + ry * sin(a)))
for i in range(41):
    x = 1.0 - 2.0 * i / 40; outline.append((x, ptop(x)))
for i in range(1, 12):
    a = pi / 2 + pi * i / 12; outline.append((-1.0 + 0.085 * cos(a), yc + ry * sin(a)))
def outline_sweep(tg, pts2, prof, z0=0.0):
    n = len(pts2); P = []; N = []
    for i in range(n):
        x, y = pts2[i]; xa, ya = pts2[i - 1]; xb, yb = pts2[(i + 1) % n]
        tx_, ty_ = xb - xa, yb - ya; l = math.hypot(tx_, ty_)
        P.append(V(x, y, z0)); N.append(V(ty_ / l, -tx_ / l, 0))
    Vs = sweep(tg, P, N, [ZB] * n, prof, closed=True)
    return Vs
BACK_PROF = [(-0.045, 0.47), (-0.02, 0.468), (-0.004, 0.455), (0.0, 0.43), (0.0, 0.31), (-0.03, 0.30)]
bk = S_('SFR_Lapis_Ultramarine')
Vs = outline_sweep(bk, outline, BACK_PROF)
bk.bm.faces.new([row[0] for row in Vs]).material_index = bk.mi
bk.bm.faces.new([row[-1] for row in reversed(Vs)]).material_index = bk.mi
# silver bead on backing edge
obead = outline_sweep(S_('SFR_MoonSilver'), outline, circ(5, 0.014, 0.014, -0.006, 0.466))
# plate (dark obsidian), front plane z = 0.54
bbox(S_('SFR_Obsidian_Plate'), V(0, 2.995, 0.51), (1.78, 0.27, 0.06), 0.008, 2)
# reveal frame around the plate (outside the 1.52 x 0.19 writing area)
rr_pts = []
hx, hy, cr = 0.88, 0.13, 0.06
for (cx_, cy_, a0) in ((hx - cr, -hy + cr, -pi / 2), (hx - cr, hy - cr, 0), (-hx + cr, hy - cr, pi / 2), (-hx + cr, -hy + cr, pi)):
    for i in range(7):
        a = a0 + (pi / 2) * i / 6
        rr_pts.append((cx_ + cr * cos(a), 2.995 + cy_ + cr * sin(a)))
REV = [(0.0, 0.47), (0.0, 0.548), (0.012, 0.566), (0.035, 0.576), (0.056, 0.568), (0.07, 0.548), (0.07, 0.47)]
outline_sweep(S_('SFR_MoonSilver'), rr_pts, REV)
# corner stars + crescent moon end emblems on the backing
for sx in (1, -1):
    star(S_('SFR_Starlight_Glow'), V(sx * 0.93, 3.16, 0.585), ZB, V(1, 0, 0), 0.035, 0.009, 4, 0.02)
    star(S_('SFR_Starlight_Glow'), V(sx * 0.93, 2.83, 0.585), ZB, V(1, 0, 0), 0.028, 0.008, 4, 0.016)
    cpath = []; cr_ = []
    for i in range(17):
        a = radians(110 + 140 * i / 16) if sx > 0 else radians(-70 + 140 * i / 16)
        cpath.append(V(sx * 1.0 + 0.075 * cos(a) * (-1 if sx > 0 else 1) * -1, 2.985 + 0.075 * sin(a), 0.49))
        cr_.append(0.004 + 0.016 * sin(pi * i / 16))
    tube(S_('SFR_MoonSilver'), cpath, cr_, n=8, upv=ZB)
    star(S_('SFR_Violet_Ember'), V(sx * 1.0, 2.985, 0.48), ZB, V(0, 1, 0), 0.03, 0.012, 5, 0.018)
    # scroll consoles carrying the cartouche from the archivolt (outside the opening)
    path = []
    for i in range(18):
        t_ = i / 17; a = pi * 1.4 * t_
        path.append(V(sx * 0.66, 2.66 + 0.13 * t_ + 0.03 * sin(a), 0.33 + 0.12 * t_ + 0.03 * (1 - cos(a))))
    tube(S_('SFR_MoonSilver'), path, [0.03 - 0.014 * i / 17 for i in range(18)], n=8)

# ------------------------------------------------------------------ crown: crescent, axle, hub, finial
cre = S_('SFR_Lapis_Violet')
TH0, TH1 = radians(150), radians(390)
cpath = []; cN = []; cB = []; widths = []
NC = 72
for i in range(NC + 1):
    t_ = i / NC; th = TH0 + (TH1 - TH0) * t_
    w = 0.035 + 0.15 * sin(pi * t_) ** 0.8
    d = 0.05 + 0.075 * sin(pi * t_) ** 0.7
    rc = 0.78 - w / 2
    cpath.append(C + V(rc * cos(th), rc * sin(th), 0)); cN.append(V(cos(th), sin(th), 0)); cB.append(ZB)
    widths.append((w, d))
sweep(cre, cpath, cN, cB, lambda k: circ(16, widths[k][0] / 2, widths[k][1], 0, 0, 2.4))
# silver rim on outer edge and glowing studs on faces
opath = [C + V((0.78 + 0.004) * cos(TH0 + (TH1 - TH0) * i / NC), (0.784) * sin(TH0 + (TH1 - TH0) * i / NC), 0) for i in range(NC + 1)]
tube(S_('SFR_MoonSilver'), opath, [0.006 + 0.012 * sin(pi * i / NC) ** 0.6 for i in range(NC + 1)], n=6, upv=ZB)
ipath = []
for i in range(NC + 1):
    t_ = i / NC; th = TH0 + (TH1 - TH0) * t_; w = widths[i][0]
    ipath.append(C + V((0.78 - w) * cos(th), (0.78 - w) * sin(th), 0))
tube(S_('SFR_MoonSilver'), ipath, [0.004 + 0.007 * sin(pi * i / NC) ** 0.6 for i in range(NC + 1)], n=5, upv=ZB)
for k, t_ in enumerate((0.18, 0.32, 0.5, 0.68, 0.82)):
    th = TH0 + (TH1 - TH0) * t_; i = int(t_ * NC); w, d = widths[i]
    for side in (1, -1):
        c = C + V((0.78 - w / 2) * cos(th), (0.78 - w / 2) * sin(th), side * (d * 0.97))
        star(S_('SFR_Starlight_Glow' if k != 2 else 'SFR_Violet_Ember'), c, ZB * side, V(cos(th), sin(th), 0),
             0.05 if k == 2 else 0.032, 0.01, 4 if k != 2 else 8, 0.024)
# crescent tips: small silver knobs with hooks
TIPS = []
for th in (TH0, TH1):
    tp = C + V(0.76 * cos(th), 0.76 * sin(th), 0)
    ico(S_('SFR_MoonSilver'), tp, 0.022, 1)
    TIPS.append(tp + V(0, -0.035, 0))
    tube(S_('SFR_MoonSilver'), [tp + V(0, -0.01, 0), tp + V(0, -0.035, 0)], 0.006, n=6)
# polar axle (blackened) with pins at meridian contacts
sv = S_('SFR_Silver_Blackened')
revolve(sv, V(0, 0, 0), [(0.0, 3.04), (0.014, 3.04), (0.014, 4.39), (0.0, 4.39)], 12)
for yy_ in (C.y - 0.548, C.y + 0.548):
    revolve(S_('SFR_MoonSilver'), V(0, yy_, 0), [(0.0, -0.022), (0.03, -0.022), (0.034, 0.0), (0.03, 0.022), (0.0, 0.022)], 16)
# base socket on crown
revolve(S_('SFR_MoonSilver'), V(0, 0, 0), [(0.0, 3.08), (0.09, 3.08), (0.10, 3.12), (0.06, 3.17), (0.035, 3.22), (0.03, 3.28), (0.0, 3.28)], 20)
# petal hub cup
revolve(S_('SFR_MoonSilver'), C, [(0.0, -0.22), (0.02, -0.22), (0.03, -0.18), (0.075, -0.14), (0.098, -0.125), (0.09, -0.118), (0.0, -0.118)], 24)
# finial: star of the summit
revolve(S_('SFR_MoonSilver'), V(0, 0, 0), [(0.0, 4.37), (0.022, 4.375), (0.026, 4.39), (0.016, 4.405), (0.0, 4.41)], 12)
star(S_('SFR_Starlight_Glow'), V(0, 4.415, 0), ZB, V(0, 1, 0), 0.035, 0.009, 4, 0.012, 0.012)
star(S_('SFR_Starlight_Glow'), V(0, 4.415, 0), V(1, 0, 0), V(0, 1, 0), 0.035, 0.009, 4, 0.012, 0.012)

# ------------------------------------------------------------------ right-shoulder crook for hanging charms
crook = []
for i in range(10):
    crook.append(V(1.50, 2.55 + 0.37 * i / 9, 0.0))
for i in range(1, 25):
    a = pi * i / 24
    crook.append(V(1.36 + 0.14 * cos(a), 2.92 + 0.14 * sin(a), 0.0))
for i in range(1, 8):
    a = pi + 1.6 * pi * i / 7
    crook.append(V(1.25 + 0.03 * cos(a) - 0.0, 2.92 + 0.03 * sin(a) - 0.0, 0.0) + V(-0.08, 0, 0) * 0)
tube(S_('SFR_MoonSilver'), crook, [0.022 - 0.012 * i / (len(crook) - 1) for i in range(len(crook))], n=8, upv=ZB)
star(S_('SFR_Starlight_Glow'), V(1.50, 3.07, 0.0), ZB, V(0, 1, 0), 0.04, 0.01, 4, 0.018, 0.018)
HOOK_S = []
for x in (1.42, 1.28):
    a = math.acos((x - 1.36) / 0.14)
    HOOK_S.append(V(x, 2.92 + 0.14 * sin(a) - 0.016, 0.0))

# left spire summit cup for the orrery
O = V(-1.36, 3.70, 0.0)
revolve(S_('SFR_MoonSilver'), V(-1.40, 0, 0.0), [(0.0, 3.52), (0.07, 3.52), (0.085, 3.56), (0.05, 3.58), (0.018, 3.60), (0.014, 3.80), (0.0, 3.80)], 16)
ico(S_('SFR_Starlight_Glow'), V(-1.36, 3.80, 0.0), 0.04, 2)
# small connecting arm from spire post to orrery centre
tube(S_('SFR_MoonSilver'), [V(-1.40, 3.62, 0), V(-1.36, 3.62, 0)], 0.016, n=6)
revolve(S_('SFR_MoonSilver'), V(-1.36, 0, 0), [(0.0, 3.60), (0.014, 3.60), (0.014, 3.78), (0.0, 3.78)], 10)

# astrolabe mounting (static mater ring with teeth)
A = V(1.22, 1.55, 0.44)
mt = S_('SFR_Silver_Blackened')
cp = [A + V(0.29 * cos(2 * pi * i / 64), 0.29 * sin(2 * pi * i / 64), -0.03) for i in range(64)]
sweep(mt, cp, [V(cos(2 * pi * i / 64), sin(2 * pi * i / 64), 0) for i in range(64)], [ZB] * 64, circ(8, 0.018, 0.022, 0, 0, 3), closed=True)
for i in range(24):
    a = 2 * pi * i / 24
    star(mt, A + V(0.31 * cos(a), 0.31 * sin(a), -0.03), ZB, V(cos(a), sin(a), 0), 0.022 if i % 6 == 0 else 0.012, 0.008, 2, 0.02, 0.02)
for a in (radians(0), radians(180)):
    tube(S_('SFR_MoonSilver'), [A + V(0.29 * cos(a), 0.29 * sin(a), -0.03), A + V(0.29 * cos(a), 0.29 * sin(a), -0.20)], 0.018, n=8)
revolve(S_('SFR_MoonSilver'), A, [(0.0, -0.20), (0.05, -0.20), (0.04, -0.12), (0.025, -0.05), (0.02, -0.02), (0.0, -0.02)], 16, axis='Z')

# ------------------------------------------------------------------ MOVING PARTS
ROOT_NAME = 'StarfallRidge_Gate'
# Armillary gimbal: meridian (turn Y) > equator (swing X) > ecliptic (turn Y, tilted)
mer = part('Armillary_Meridian', ['SFR_MoonSilver', 'SFR_Starlight_Glow'], C)
cp = []; cn = []
for i in range(120):
    a = 2 * pi * i / 120; cp.append(C + V(0.52 * cos(a), 0.52 * sin(a), 0)); cn.append(V(cos(a), sin(a), 0))
def mprof(k):
    a = 2 * pi * k / 120; tooth = 1.0 + 0.5 * max(0.0, sin(a * 36)) ** 3
    return circ(8, 0.02 * tooth, 0.03, 0.0, 0.0, 3.0)
sweep(P_(mer, 'SFR_MoonSilver'), cp, cn, [ZB] * 120, mprof, closed=True)
for k in range(8):
    a = pi / 8 + pi * k / 4
    for side in (1, -1):
        star(P_(mer, 'SFR_Starlight_Glow'), C + V(0.52 * cos(a), 0.52 * sin(a), side * 0.031), ZB * side, V(cos(a), sin(a), 0),
             0.04 if k % 2 == 0 else 0.026, 0.009, 4, 0.016)
# meridian bearing eyes at poles
for sy in (1, -1):
    revolve(P_(mer, 'SFR_MoonSilver'), C + V(0, sy * 0.52, 0), [(0.016, -0.03), (0.04, -0.03), (0.045, 0.0), (0.04, 0.03), (0.016, 0.03)], 14)

equ = part('Armillary_Equator', ['SFR_Lapis_Violet', 'SFR_MoonSilver', 'SFR_Starlight_Glow'], C, parent=mer)
cp = []; cn = []
for i in range(112):
    a = 2 * pi * i / 112; cp.append(C + V(0.45 * cos(a), 0, 0.45 * sin(a))); cn.append(V(cos(a), 0, sin(a)))
sweep(P_(equ, 'SFR_Lapis_Violet'), cp, cn, [V(0, 1, 0)] * 112, circ(8, 0.03, 0.013, 0, 0, 4), closed=True)
for ro in (-0.03, 0.03):
    tube(P_(equ, 'SFR_MoonSilver'), [C + V((0.45 + ro) * cos(2 * pi * i / 80), 0, (0.45 + ro) * sin(2 * pi * i / 80)) for i in range(80)], 0.008, n=4, closed=True)
for k in range(12):
    a = 2 * pi * k / 12 + pi / 12
    for sy in (1, -1):
        star(P_(equ, 'SFR_Starlight_Glow'), C + V(0.45 * cos(a), sy * 0.013, 0.45 * sin(a)), V(0, sy, 0), V(cos(a), 0, sin(a)),
             0.022, 0.008, 4 if k % 3 else 8, 0.012)
for sx in (1, -1):
    revolve(P_(equ, 'SFR_MoonSilver'), C, [(0.0, sx * 0.47), (0.012, sx * 0.47), (0.012, sx * 0.505), (0.0, sx * 0.505)], 8, axis='Y') if False else None
    tube(P_(equ, 'SFR_MoonSilver'), [C + V(sx * 0.47, 0, 0), C + V(sx * 0.505, 0, 0)], 0.013, n=8)

ecl = part('Armillary_Ecliptic', ['SFR_MoonSilver', 'SFR_Lapis_Ultramarine', 'SFR_MeteorRock', 'SFR_Violet_Ember', 'SFR_Starlight_Glow'], C, parent=equ)
TILT = Matrix.Rotation(radians(23.4), 3, 'Z')
cp = []; cn = []
for i in range(96):
    a = 2 * pi * i / 96
    cp.append(C + TILT @ V(0.38 * cos(a), 0, 0.38 * sin(a))); cn.append(TILT @ V(cos(a), 0, sin(a)))
bn = [TILT @ V(0, 1, 0)] * 96
sweep(P_(ecl, 'SFR_MoonSilver'), cp, cn, bn, circ(8, 0.012, 0.02, 0, 0, 2.5), closed=True)
PLANETS = [(30, 0.03, 'SFR_Lapis_Ultramarine'), (120, 0.024, 'SFR_MeteorRock'), (205, 0.026, 'SFR_Violet_Ember'), (290, 0.02, 'SFR_Starlight_Glow')]
for deg, r, m in PLANETS:
    a = radians(deg); c = C + TILT @ V(0.38 * cos(a), 0, 0.38 * sin(a))
    ico(P_(ecl, m), c, r, 2)
    if deg == 30:   # tiny moon orbit loop
        nrm_ = (TILT @ V(cos(a), 0, sin(a)))
        lp = [c + (TILT @ V(0, 1, 0)) * (0.045 * cos(2 * pi * i / 24)) + nrm_.cross(TILT @ V(0, 1, 0)) * (0.045 * sin(2 * pi * i / 24)) for i in range(24)]
        tube(P_(ecl, 'SFR_MoonSilver'), lp, 0.003, n=4, closed=True)
        ico(P_(ecl, 'SFR_Starlight_Glow'), lp[6], 0.008, 1)

pearl = part('Starlight_Pearl', ['SFR_Pearl_Core'], C)
ico(P_(pearl, 'SFR_Pearl_Core'), C, 0.085, 3)

PETALS = []
for k in range(6):
    phc = radians(90 + 60 * k)
    hinge = C + V(0.150 * cos(radians(-62)) * cos(phc), 0.150 * sin(radians(-62)), 0.150 * cos(radians(-62)) * sin(phc))
    pt = part('Pearl_Petal_%d' % k, ['SFR_Lapis_Violet', 'SFR_MoonSilver'], hinge)
    nl, nw = 14, 6
    lat0, lat1 = radians(-62), radians(80)
    rows = []; rib = []
    for i in range(nl + 1):
        t_ = i / nl; lat = lat0 + (lat1 - lat0) * t_
        hw = radians(28) * (max(0.0, sin(pi * (0.08 + 0.92 * t_))) ** 0.55) + radians(1.5)
        Ro = 0.150 + 0.014 * sin(pi * t_); Ri = Ro - 0.011
        row = []
        for j in range(nw + 1):
            lon = phc - hw + 2 * hw * j / nw
            row.append(C + V(Ro * cos(lat) * cos(lon), Ro * sin(lat), Ro * cos(lat) * sin(lon)))
        for j in range(nw, -1, -1):
            lon = phc - hw + 2 * hw * j / nw
            row.append(C + V(Ri * cos(lat) * cos(lon), Ri * sin(lat), Ri * cos(lat) * sin(lon)))
        rows.append(row)
        rib.append(C + V((Ro + 0.003) * cos(lat) * cos(phc), (Ro + 0.003) * sin(lat), (Ro + 0.003) * cos(lat) * sin(phc)))
    grid(P_(pt, 'SFR_Lapis_Violet'), rows, cv=True, cap=True)
    tube(P_(pt, 'SFR_MoonSilver'), rib, [0.004 + 0.004 * sin(pi * i / nl) for i in range(nl + 1)], n=6)
    PETALS.append((pt.name, (round(sin(phc), 4), 0.0, round(-cos(phc), 4))))

# Astrolabe rete (turns about Z)
ast = part('Astrolabe_R', ['SFR_MoonSilver', 'SFR_Lapis_Violet', 'SFR_Starlight_Glow', 'SFR_Violet_Ember'], A)
revolve(P_(ast, 'SFR_Lapis_Violet'), A, [(0.0, -0.022), (0.235, -0.022), (0.24, -0.015), (0.235, -0.008), (0.0, -0.008)], 36, axis='Z')
cp = [A + V(0.25 * cos(2 * pi * i / 72), 0.25 * sin(2 * pi * i / 72), 0) for i in range(72)]
tube(P_(ast, 'SFR_MoonSilver'), cp, 0.016, n=6, closed=True, upv=ZB)
ec = [A + V(0.15 * cos(2 * pi * i / 48), 0.06 + 0.15 * sin(2 * pi * i / 48), 0.0) for i in range(48)]
tube(P_(ast, 'SFR_MoonSilver'), ec, 0.008, n=6, closed=True, upv=ZB)
tube(P_(ast, 'SFR_MoonSilver'), [A + V(0.085 * cos(2 * pi * i / 32), 0.085 * sin(2 * pi * i / 32), 0.0) for i in range(32)], 0.006, n=6, closed=True, upv=ZB)
rnd = random.Random(77)
tips = []
for k in range(9):
    a = 2 * pi * k / 9 + 0.2
    L = rnd.uniform(0.17, 0.23)
    pth = []; rad = []
    for i in range(10):
        t_ = i / 9
        rr_ = 0.085 + (L - 0.085) * t_
        aa_ = a + 0.35 * sin(pi * t_) * (1 if k % 2 else -1)
        pth.append(A + V(rr_ * cos(aa_), rr_ * sin(aa_), 0.004 + 0.008 * sin(pi * t_)))
        rad.append(0.011 * (1 - t_) + 0.003)
    tube(P_(ast, 'SFR_MoonSilver'), pth, rad, n=5, upv=ZB)
    tips.append(pth[-1])
    star(P_(ast, 'SFR_Starlight_Glow' if k % 3 else 'SFR_Violet_Ember'), pth[-1] + V(0, 0, 0.006), ZB, pth[-1] - A,
         0.024 if k % 3 == 0 else 0.016, 0.006, 4, 0.014)
for i in (0, 2, 4, 7):   # constellation tracery joining pointer stars
    j = (i + 2) % 9
    pth = [tips[i].lerp(tips[j], q / 8) + V(0, 0, 0.004) for q in range(9)]
    pth = [A + (p - A) * (1.0 - 0.18 * sin(pi * q / 8)) for q, p in enumerate(pth)]
    tube(P_(ast, 'SFR_MoonSilver'), pth, 0.0035, n=4, upv=ZB)
revolve(P_(ast, 'SFR_MoonSilver'), A, [(0.0, 0.045), (0.02, 0.04), (0.035, 0.025), (0.045, 0.005), (0.045, -0.008), (0.0, -0.008)], 20, axis='Z')
star(P_(ast, 'SFR_Starlight_Glow'), A + V(0, 0, 0.046), ZB, V(0, 1, 0), 0.03, 0.008, 4, 0.014)

# Orrery arms on the left spire
ORR = []
for k, (L, hy, pr, m) in enumerate(((0.10, -0.06, 0.022, 'SFR_Lapis_Ultramarine'), (0.16, -0.03, 0.026, 'SFR_Violet_Ember'), (0.21, 0.0, 0.03, 'SFR_MeteorRock'))):
    ar = part('Orrery_Arm_%d' % k, ['SFR_MoonSilver', m], O)
    revolve(P_(ar, 'SFR_MoonSilver'), O, [(0.016, hy - 0.012), (0.028, hy - 0.01), (0.028, hy + 0.01), (0.016, hy + 0.012)], 12)
    a0 = 0.0 + 2.1 * k
    d = V(cos(a0), 0, sin(a0))
    end = O + d * L + V(0, hy, 0)
    tube(P_(ar, 'SFR_MoonSilver'), [O + d * 0.026 + V(0, hy, 0), O + d * (L * 0.6) + V(0, hy + 0.012, 0), end + V(0, 0.0, 0)], 0.005, n=6)
    ico(P_(ar, m), end + V(0, 0.028, 0), pr, 2)
    tube(P_(ar, 'SFR_MoonSilver'), [end, end + V(0, 0.028 - pr, 0)], 0.004, n=4)
    if k == 2:
        ring_ = [end + V(0, 0.028, 0) + V(0.05 * cos(2 * pi * i / 24), 0.012 * sin(2 * pi * i / 24), 0.05 * sin(2 * pi * i / 24)) for i in range(24)]
        tube(P_(ar, 'SFR_MoonSilver'), ring_, 0.003, n=4, closed=True)
    ORR.append(ar.name)

# Hanging charms
def chain(tg, top, length, links=5):
    step = length / links
    for i in range(links):
        c = top - V(0, step * (i + 0.5), 0)
        if i % 2 == 0:
            lp = [c + V(0.006 * cos(2 * pi * q / 10), step * 0.55 * sin(2 * pi * q / 10), 0) for q in range(10)]
        else:
            lp = [c + V(0, step * 0.55 * sin(2 * pi * q / 10), 0.006 * cos(2 * pi * q / 10)) for q in range(10)]
        tube(tg, lp, 0.0028, n=4, closed=True)

CHARMS = []
for nm, hp in (('Charm_Crescent_L', TIPS[0]), ('Charm_Crescent_R', TIPS[1])):
    ch = part(nm, ['SFR_MoonSilver', 'SFR_Starlight_Glow', 'SFR_Lapis_Violet'], hp)
    chain(P_(ch, 'SFR_MoonSilver'), hp, 0.20, 6)
    sc = hp - V(0, 0.26, 0)
    hoop = [sc + V(0.062 * cos(2 * pi * q / 32), 0.062 * sin(2 * pi * q / 32), 0) for q in range(32)]
    tube(P_(ch, 'SFR_MoonSilver'), hoop, 0.0055, n=6, closed=True, upv=ZB)
    star(P_(ch, 'SFR_Starlight_Glow'), sc, ZB, V(0, 1, 0), 0.056, 0.022, 5, 0.02, 0.02)
    ico(P_(ch, 'SFR_Lapis_Violet'), sc - V(0, 0.09, 0), 0.02, 1, scale=(1, 1.6, 1))
    tube(P_(ch, 'SFR_MoonSilver'), [sc - V(0, 0.062, 0), sc - V(0, 0.075, 0)], 0.003, n=4)
    CHARMS.append(nm)
for k, hp in enumerate(HOOK_S):
    nm = 'Charm_Side_%d' % k
    ch = part(nm, ['SFR_MoonSilver', 'SFR_Violet_Ember', 'SFR_Lapis_Ultramarine'], hp)
    L = 0.16 if k == 0 else 0.24
    chain(P_(ch, 'SFR_MoonSilver'), hp, L, 5)
    sc = hp - V(0, L + 0.06, 0)
    # small sculpted crescent moon charm
    pth = []; rad = []
    for i in range(17):
        a = radians(-150 + 300 * i / 16)
        pth.append(sc + V(0.05 * sin(a), 0.05 * cos(a) * -1, 0)); rad.append(0.003 + 0.011 * sin(pi * i / 16))
    tube(P_(ch, 'SFR_MoonSilver'), pth, rad, n=6, upv=ZB)
    star(P_(ch, 'SFR_Violet_Ember'), sc + V(0, -0.005, 0), ZB, V(0, 1, 0), 0.022, 0.009, 4, 0.012, 0.012)
    tube(P_(ch, 'SFR_MoonSilver'), [hp - V(0, L, 0), sc + V(0, 0.05, 0)], 0.003, n=4)
    ico(P_(ch, 'SFR_Lapis_Ultramarine'), sc - V(0, 0.075, 0), 0.016, 1, scale=(1, 1.5, 1))
    CHARMS.append(nm)
print('geometry %.1fs' % (time.time() - T0))

# ------------------------------------------------------------------ finalize objects
root = bpy.data.objects.new(ROOT_NAME, None)
bpy.context.scene.collection.objects.link(root)
OBJ = {}
def gb(v):
    return Vector((v.x, -v.z, v.y))
for p in PARTS:
    bm = p.bm
    if len(bm.faces) == 0:
        bm.free(); continue
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-6, edges=bm.edges)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces, quad_method='BEAUTY', ngon_method='EAR_CLIP')
    print('PART', p.name, len(bm.faces))
    uvl = bm.loops.layers.uv.new('UVMap')
    for f in bm.faces:
        n = f.normal; ax = max(range(3), key=lambda i: abs(n[i]))
        for l in f.loops:
            q = l.vert.co
            if ax == 0: u_, v_ = q.z, q.y
            elif ax == 1: u_, v_ = q.x, q.z
            else: u_, v_ = q.x, q.y
            l[uvl].uv = (u_ * 1.4, v_ * 1.4)
    bmesh.ops.transform(bm, matrix=GB @ Matrix.Translation(-p.pivot), verts=bm.verts)
    me = bpy.data.meshes.new(p.name + '_mesh'); bm.to_mesh(me); bm.free()
    for m in p.mats:
        me.materials.append(bpy.data.materials[m])
    for poly in me.polygons:
        poly.use_smooth = not p.flat
    if not p.flat:
        try:
            me.set_sharp_from_angle(angle=radians(42))
        except Exception:
            pass
    ob = bpy.data.objects.new(p.name, me)
    bpy.context.scene.collection.objects.link(ob)
    OBJ[p.name] = (ob, p)
for name, (ob, p) in OBJ.items():
    par = OBJ[p.parent.name][0] if p.parent else root
    ppiv = p.parent.pivot if p.parent else V(0, 0, 0)
    ob.parent = par
    ob.location = gb(p.pivot - ppiv)
bpy.context.view_layer.update()

# ------------------------------------------------------------------ vertex colour: ray-traced AO + broad tint fields
TINT = {
    'SFR_Lapis_Ultramarine': ((0.80, 0.86, 1.00), (1.00, 0.90, 1.00)),
    'SFR_Lapis_Violet': ((1.00, 0.84, 1.00), (0.82, 0.88, 1.00)),
    'SFR_MoonSilver': ((0.88, 0.92, 1.00), (1.00, 0.96, 1.00)),
    'SFR_Silver_Blackened': ((1.0, 1.0, 1.0), (0.9, 0.85, 1.0)),
    'SFR_MeteorRock': ((1.00, 0.90, 1.00), (0.82, 0.86, 1.00)),
    'SFR_Obsidian_Plate': ((1.0, 1.0, 1.0), (1.0, 1.0, 1.0)),
}
def bvh_of(objs):
    verts = []; polys = []
    for ob in objs:
        mw = ob.matrix_world; off = len(verts)
        verts.extend([mw @ v.co for v in ob.data.vertices])
        polys.extend([[off + i for i in poly.vertices] for poly in ob.data.polygons])
    return BVHTree.FromPolygons(verts, polys)
static_objs = [OBJ[ST[m].name][0] for m in STATIC_MATS if ST[m].name in OBJ]
BV_STATIC = bvh_of(static_objs)
DIRS = []
NR = 14
for i in range(NR):
    z = sqrt((i + 0.5) / NR); r = sqrt(1 - z * z); ph = i * 2.39996
    DIRS.append((r * cos(ph), r * sin(ph), z))
MAXD = 0.5
for name, (ob, p) in OBJ.items():
    me = ob.data
    is_static = name.startswith('Static_')
    bvh = BV_STATIC if is_static else bvh_of([ob])
    mw = ob.matrix_world
    vmat = [None] * len(me.vertices)
    for poly in me.polygons:
        mname = p.mats[poly.material_index]
        for vi in poly.vertices:
            vmat[vi] = mname
    attr = me.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT')
    cols = np.ones((len(me.vertices), 4), dtype=np.float32)
    for i, v in enumerate(me.vertices):
        m = vmat[i]
        if m is None or m in GLOWS:
            continue
        pw = mw @ v.co; n = (mw.to_3x3() @ v.normal).normalized()
        t1 = n.orthogonal().normalized(); t2 = n.cross(t1)
        org = pw + n * 0.004
        occ = 0.0
        for dx, dy, dz in DIRS:
            d = t1 * dx + t2 * dy + n * dz
            hit = bvh.ray_cast(org, d, MAXD)
            if hit[0] is not None:
                occ += (1.0 - hit[3] / MAXD) ** 0.6
        ao = max(0.0, 1.0 - occ / NR)
        g = (pw.x * 1.3 + 0.7) , (pw.z * 0.9 + 1.1)
        fld = 0.5 + 0.5 * sin(g[0] * 1.7 + 0.4) * cos(g[1] * 1.3 - pw.y * 2.1)
        ta, tb = TINT.get(m, ((1, 1, 1), (1, 1, 1)))
        k = 0.22 + 0.78 * ao ** 1.35
        cols[i, :3] = [(ta[c] * (1 - fld) + tb[c] * fld) * k for c in range(3)]
    attr.data.foreach_set('color', cols.ravel())
    try:
        me.color_attributes.active_color = attr
        me.color_attributes.render_color_index = me.color_attributes.find('Col')
    except Exception:
        pass
print('AO %.1fs' % (time.time() - T0))

# ------------------------------------------------------------------ validation (Godot space)
def to_g(v):
    return Vector((v.x, v.z, -v.y))
mn = Vector((1e9, 1e9, 1e9)); mx = -mn
viol = []
tris = 0
for name, (ob, p) in OBJ.items():
    ob.data.calc_loop_triangles(); tris += len(ob.data.loop_triangles)
    mw = ob.matrix_world
    for v in ob.data.vertices:
        g = to_g(mw @ v.co)
        mn = Vector(map(min, mn, g)); mx = Vector(map(max, mx, g))
        ax_ = abs(g.x)
        if ax_ < 0.835 and g.y > 0.045:
            ytop = 1.94 + sqrt(max(0.0, 0.84 ** 2 - ax_ ** 2))
            if g.y < ytop - 0.003:
                viol.append((name, tuple(round(c, 3) for c in g)))
print('BOUNDS min', tuple(round(c, 3) for c in mn), 'max', tuple(round(c, 3) for c in mx))
print('TRIS', tris, 'HOLE VIOLATIONS', len(viol), viol[:10])

# ------------------------------------------------------------------ export
for o in bpy.context.scene.objects:
    o.select_set(True)
props = bpy.ops.export_scene.gltf.get_rna_type().properties.keys()
kw = dict(filepath=GLB, export_format='GLB', export_yup=True, export_apply=False, export_animations=False,
          export_cameras=False, export_lights=False, export_extras=False, export_image_format='JPEG',
          export_jpeg_quality=80, export_vertex_color='ACTIVE', export_all_vertex_colors=False,
          export_active_vertex_color_when_no_material=True, export_texcoords=True, export_normals=True,
          export_tangents=True, export_materials='EXPORT', use_selection=False, export_skins=False, export_morph=False)
kw = {k: v for k, v in kw.items() if k in props}
if 'export_vertex_color' not in props and 'export_colors' in props:
    kw['export_colors'] = True
bpy.ops.export_scene.gltf(**kw)
size = os.path.getsize(GLB)
print('GLB bytes', size)

# ------------------------------------------------------------------ inspect GLB
with open(GLB, 'rb') as fh:
    data = fh.read()
jlen = struct.unpack('<I', data[12:16])[0]
gj = json.loads(data[20:20 + jlen])
names = [n.get('name') for n in gj['nodes']]
col0 = sum(1 for m in gj['meshes'] for pr in m['primitives'] if 'COLOR_0' in pr['attributes'])
nprim = sum(len(m['primitives']) for m in gj['meshes'])
gtris = 0
for m in gj['meshes']:
    for pr in m['primitives']:
        gtris += gj['accessors'][pr['indices']]['count'] // 3
print('NODES', names)
print('prims', nprim, 'with COLOR_0', col0, 'images', len(gj.get('images', [])), 'materials', [m['name'] for m in gj['materials']], 'glb tris', gtris)

# ------------------------------------------------------------------ motion JSON
motion = [
    {"node": "Armillary_Meridian", "kind": "turn", "axis": [0, 1, 0], "speed": 0.22, "amount": 1, "phase": 0, "boost": 2.5},
    {"node": "Armillary_Equator", "kind": "swing", "axis": [1, 0, 0], "speed": 0.45, "amount": 0.38, "phase": 0.0, "boost": 1.5},
    {"node": "Armillary_Ecliptic", "kind": "turn", "axis": [0, -1, 0], "speed": 0.5, "amount": 1, "phase": 0, "boost": 2.0},
    {"node": "Starlight_Pearl", "kind": "pulse", "axis": [0, 1, 0], "speed": 2.2, "amount": 0.07, "phase": 0, "boost": 1.5},
    {"node": "Astrolabe_R", "kind": "turn", "axis": [0, 0, 1], "speed": 0.16, "amount": 1, "phase": 0, "boost": 3.0},
]
for i, (nm, ax_) in enumerate(PETALS):
    motion.append({"node": nm, "kind": "open", "axis": list(ax_), "speed": 1.0, "amount": 1.15, "phase": 0, "boost": 0})
    motion.append({"node": nm, "kind": "swing", "axis": list(ax_), "speed": 0.9, "amount": 0.035, "phase": round(i * 1.047, 3), "boost": 1.0})
for i, nm in enumerate(ORR):
    motion.append({"node": nm, "kind": "turn", "axis": [0, 1, 0], "speed": [0.9, 0.55, 0.32][i], "amount": 1, "phase": 0, "boost": 1.5})
for i, nm in enumerate(CHARMS):
    motion.append({"node": nm, "kind": "swing", "axis": [1, 0, 0], "speed": [1.2, 1.35, 1.05, 0.95][i], "amount": [0.16, 0.16, 0.2, 0.18][i], "phase": [0, 1.7, 0.6, 2.4][i], "boost": 1.0})
motion += [
    {"node": "SFR_Pearl_Core", "kind": "glow", "axis": [0, 1, 0], "speed": 1.8, "amount": 0.45, "phase": 0, "boost": 2.0},
    {"node": "SFR_Starlight_Glow", "kind": "glow", "axis": [0, 1, 0], "speed": 0.6, "amount": 0.2, "phase": 0, "boost": 1.0},
    {"node": "SFR_Violet_Ember", "kind": "glow", "axis": [0, 1, 0], "speed": 0.9, "amount": 0.3, "phase": 1.0, "boost": 1.0},
]
for mo in motion:
    assert mo['node'] in names or mo['node'] in [m['name'] for m in gj['materials']], mo['node']
with open(os.path.join(OUT, 'starfall_ridge.json'), 'w') as fh:
    json.dump(motion, fh, indent=1)

# ------------------------------------------------------------------ handoff
moving = [n for n in names if n and not n.startswith('Static_') and n != ROOT_NAME]
hand = f"""# Starfall Ridge gateway - handoff

Source: `src/build_starfall_ridge.py` (deterministic, no external inputs). Output: `output/starfall_ridge.glb`, `output/starfall_ridge.json`.

Rebuild:
```
blender.exe -b -t 2 --factory-startup --python-exit-code 1 -P src/build_starfall_ridge.py
```

## Mechanical contract
- Godot metres, +Y up, +Z toward viewer, origin = centre floor. Root node `{ROOT_NAME}`.
- Measured bounds (all parts, rest pose): min {tuple(round(c, 3) for c in mn)}, max {tuple(round(c, 3) for c in mx)}.
- Opening: inner edges x = +/-0.84 to spring y = 1.94, semicircle r = 0.84 to y = 2.78. The jamb surface sits on the rim with no gap at z = 0. Vertices inside the opening above y = 0.045: {len(viol)}. The threshold inlay is at y <= 0.04.
- Luminous scalloped trim (`SFR_Starlight_Glow`) follows the inner rim at the front and back lips.
- Nameplate: obsidian plate front plane z = 0.54, centre (0, 2.995). Plate is 1.78 x 0.27 m. The silver reveal frame's inner edge is at x = +/-0.88 and y = 2.865..3.125, so the 1.52 x 0.19 writing area is clear. The plate sits on a lapis cartouche backing that embeds into the archivolt crown, carried by two silver scroll consoles.
- Crown focal point: gimbal armillary centred at (0, 3.84, 0) inside a sculpted lapis crescent. The starlight pearl and petals are on the polar axle. Top finial is at about y = 4.43.

## Metrics
- Triangles: {gtris} (glTF). Primitives / draw calls: {nprim}. GLB size: {size / 1e6:.2f} MB. Images: {len(gj.get('images', []))} (embedded JPEG).
- Materials: {', '.join(m['name'] for m in gj['materials'])}.
- COLOR_0 is exported on every primitive (attribute `Col`). It holds ray-traced AO (14 rays, 0.5 m) times broad tint fields, and multiplies albedo. If your importer does not enable vertex-colour-as-albedo automatically, set `vertex_color_use_as_albedo = true` on non-emissive materials. Glow materials have white COLOR_0.

## Articulated nodes (identity rest rotation, origin at pivot)
{chr(10).join('- `' + n + '`' for n in moving)}

Hierarchy: `Armillary_Meridian` (turns about Y on polar pins) > `Armillary_Equator` (swings about X on side pins) > `Armillary_Ecliptic` (tilted 23.4 deg, turns about Y). Concentric shells r 0.52 / 0.45 / 0.38 never collide, and no ring plane ever contains the axle.
`Pearl_Petal_0..5` hinge at the hub cup rim. On approach, `open` 1.15 rad folds them outward to reveal the blinding `Starlight_Pearl`. The open petal reach is under 0.33 m, inside the ecliptic shell.
Motion axes in the JSON are in Godot parent space. Petal open axes are tangent to the hub.

## Limitations
- No renders were made. Tuning of colours and emission strengths still needs a pass in Godot.
- The ecliptic ring has no physical bearing pins; it reads as nested inside the equator.
- UVs are box-projected, so there are seams on noise textures, mostly hidden by tiling.
"""
with open(os.path.join(OUT, 'HANDOFF.md'), 'w') as fh:
    fh.write(hand)
print('DONE %.1fs' % (time.time() - T0))
