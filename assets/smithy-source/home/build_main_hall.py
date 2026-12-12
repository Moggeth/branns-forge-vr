"""Brann's Forge - main lodge hero rebuild. Deterministic. Blender 4.5 background.
Reads ../input/main_hall.glb, writes ../output/main_hall.glb (identity, Y-up)."""
import bpy, os, math, random
import numpy as np
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, 'output'); os.makedirs(OUT, exist_ok=True)
rng = random.Random(1212); nrng = np.random.default_rng(1212)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, 'input', 'main_hall.glb'))
objs = {o.name: o for o in bpy.data.objects}

# ---------------- measure the load-bearing shell before removing the old roof
def world_pts(o):
    return np.array([tuple(o.matrix_world @ v.co) for v in o.data.vertices])
P = world_pts(objs['Shell_Roof_Tiles'])
def envelope_fit(sel):
    ys = sel[:, 1]; bins = np.floor(ys / 0.2)
    pts = [(sel[bins == b][:, 1].mean(), sel[bins == b][:, 2].max()) for b in np.unique(bins)]
    pts = np.array(pts); return np.polyfit(pts[:, 0], pts[:, 2 - 1], 1)
FA = envelope_fit(P[(P[:, 1] > 0.3) & (P[:, 1] < 3.3)])
BA = envelope_fit(P[(P[:, 1] > 4.6) & (P[:, 1] < 7.4)])
YR = (BA[1] - FA[1]) / (FA[0] - BA[0]); ZR = FA[0] * YR + FA[1]
zf = lambda y: FA[0] * y + FA[1]; zb = lambda y: BA[0] * y + BA[1]
print('ROOF front', FA, 'back', BA, 'ridge', YR, ZR)
YF, YB, XE = -0.40, 7.85, 8.95          # eave lines / gable ends (within old footprint)
W = 3.31; ZE = zf(0.04); S = (ZR - ZE) / W   # cross gable half width, eave z, slope
hw = lambda z: (ZR - z) / S
YCF = -0.44                              # cross gable front rake plane
CH = (-3.85, -2.35, 4.27, 5.53)          # chimney footprint (flue x-3.1 z-4.9 Godot)

po = objs['Shell_Posts']; mid = [p for p in world_pts(po) if 3.0 < p[2] < 4.05]
cl = []
for p in mid:
    for c in cl:
        if abs(c[0] - p[0]) < 0.9 and abs(c[1] - p[1]) < 0.9: c[2].append(p); break
    else: cl.append([p[0], p[1], [p]])
posts = []
for c in cl:
    a = np.array(c[2]); posts.append((a[:, 0].mean(), a[:, 1].mean(), np.ptp(a[:, 0]) / 2, np.ptp(a[:, 1]) / 2))
print('POSTS', [(round(p[0], 2), round(p[1], 2)) for p in posts])

# ---------------- remove: spawn arch, flags, candy roof, old crest/gable/finials
for n in ['Kit_EntryArch', 'Kit_Banner_East', 'Kit_Banner_West', 'Shell_Roof_Tiles', 'HH_Roof_GlazedRolls',
          'HH_Carved_Bargeboards_Crests', 'Shell_Ridge_Finials', 'Shell_FrontGable', 'Kit_ForgeCrest', 'Polish_GableBadge']:
    bpy.data.objects.remove(objs.pop(n), do_unlink=True)

# ---------------- procedural textures (256px, packed)
N = 256
def up(g, n):
    s = g.shape[0]; x = np.arange(n) * s / n; i = np.floor(x).astype(int); t = x - i; t = t * t * (3 - 2 * t); j = (i + 1) % s
    r = g[i] * (1 - t)[:, None] + g[j] * t[:, None]
    return r[:, i] * (1 - t)[None, :] + r[:, j] * t[None, :]
def fbm(oct=(4, 8, 16, 32, 64, 128)):
    o = np.zeros((N, N)); a = 1; tt = 0
    for s in oct: o += a * up(nrng.random((s, s)), N); tt += a; a *= 0.6
    return o / tt
YY, XX = np.mgrid[0:N, 0:N] / N
def rgb(c, k): return np.stack([c[0] * k, c[1] * k, c[2] * k], -1)
def lerp(a, b, t): return a * (1 - t[..., None]) + b * t[..., None]
def grain(base, dark, freq=34, warp=10):
    n = fbm(); g = 0.5 + 0.5 * np.sin(XX * freq * 2 * np.pi + n * warp + fbm((8, 32, 64)) * 4)
    g = g ** 3; col = lerp(rgb(base, 1.0), rgb(dark, 1.0), g * 0.45)
    return col * (0.82 + 0.3 * fbm())[..., None]
def tex_slate():
    col = np.zeros((N, N, 3)); cs = N // 4
    pal = [(0.035, 0.19, 0.23), (0.045, 0.24, 0.28), (0.03, 0.16, 0.21), (0.055, 0.26, 0.29),
           (0.04, 0.21, 0.27), (0.06, 0.15, 0.21), (0.03, 0.22, 0.24), (0.05, 0.20, 0.30)]
    n = fbm(); n2 = fbm((16, 32, 64, 128))
    for cy in range(4):
        for cx in range(4):
            base = np.array(pal[(cx * 3 + cy * 5) % len(pal)]) * (0.9 + 0.2 * rng.random())
            sl = (slice(cy * cs, (cy + 1) * cs), slice(cx * cs, (cx + 1) * cs))
            cu = (XX[sl] - cx / 4) * 4; cv = (YY[sl] - cy / 4) * 4
            r, L = 0.07, 0.41
            curve = (r - r * np.sin(np.pi * np.clip(cu, 0, 1))) / (L + r)
            d = cv - curve
            k = 0.62 + 0.55 * np.exp(-((cv - 0.33) / 0.18) ** 2)        # glaze pooling sheen band
            k *= np.clip(d / 0.07, 0.35, 1.0)                           # crevice under scallop lip
            k *= np.clip((1.0 - cv) / 0.35, 0.45, 1.0)                  # shadow under next course
            k *= np.clip(np.minimum(cu, 1 - cu) / 0.06, 0.55, 1.0)      # joint darkening
            c = rgb(base, 1.0) * k[..., None] * (0.8 + 0.4 * n[sl])[..., None]
            bronze = np.clip((n2[sl] - 0.62) * 5, 0, 1) * 0.5          # weathered bronze bloom
            c = lerp(c, rgb((0.22, 0.16, 0.08), 1.0) * k[..., None], bronze)
            col[sl] = c
    return col
def tex_gilt():
    n = fbm(); return lerp(rgb((0.80, 0.56, 0.20), 1), rgb((0.33, 0.20, 0.07), 1), np.clip((n - 0.45) * 2.2, 0, 1))
def tex_copper():
    n = fbm(); m = np.clip((fbm() - 0.48) * 4, 0, 1)
    c = rgb((0.55, 0.26, 0.12), 1) * (0.75 + 0.45 * n)[..., None]
    return lerp(c, rgb((0.17, 0.42, 0.36), 1) * (0.8 + 0.3 * n)[..., None], m)
def tex_panel():
    n = fbm(); boards = (np.abs(((XX * 6) % 1) - 0.5) > 0.47).astype(float)
    c = rgb((0.13, 0.18, 0.24), 1) * (0.8 + 0.35 * n)[..., None] * (1 - 0.55 * boards)[..., None]
    a = np.arctan2(YY - 0.5, XX - 0.5); rr = np.hypot(XX - 0.5, YY - 0.5)
    star = rr < 0.11 + 0.09 * np.abs(np.cos(4 * a)) ** 6
    ring = np.abs(rr - 0.29) < 0.012
    m = (star | ring).astype(float) * (0.7 + 0.3 * n)
    return lerp(c, rgb((0.78, 0.71, 0.55), 1), m * 0.45)
def tex_planks(base, dark):
    c = grain(base, dark, freq=8, warp=3); seams = (np.abs(((YY * 5) % 1) - 0.5) > 0.48).astype(float)
    return c * (1 - 0.6 * seams)[..., None]
def tex_flat(c, amt=0.25):
    return rgb(c, 1) * (1 - amt / 2 + amt * fbm())[..., None]

def make_mat(name, col=None, rough=0.7, metal=0.0, emit=None, double=False):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if col is not None:
        img = bpy.data.images.new('T_' + name, N, N, alpha=False)
        px = np.concatenate([np.clip(col, 0, 1) ** (1 / 2.2), np.ones((N, N, 1))], -1)  # store sRGB
        img.pixels.foreach_set(px.astype(np.float32).ravel()); img.file_format = 'PNG'; img.pack()
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = img
        nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
    if emit:
        b.inputs['Base Color'].default_value = (*emit, 1)
        b.inputs['Emission Color'].default_value = (*emit, 1); b.inputs['Emission Strength'].default_value = 1.6
    m.use_backface_culling = not double
    return m

MAT = {
    'slate': make_mat('Lodge_Slate_Peacock', tex_slate(), 0.38),
    'dark': make_mat('Lodge_Oak_Dark', grain((0.17, 0.095, 0.05), (0.06, 0.03, 0.018)), 0.75),
    'carved': make_mat('Lodge_Oak_Carved', grain((0.48, 0.28, 0.12), (0.22, 0.11, 0.045), freq=22), 0.62),
    'gilt': make_mat('Lodge_Gilt', tex_gilt(), 0.42, 0.85),
    'copper': make_mat('Lodge_Copper_Aged', tex_copper(), 0.5, 0.55),
    'panel': make_mat('Lodge_Panel_Slate', tex_panel(), 0.8, double=True),
    'deck': make_mat('Lodge_Underdeck', tex_planks((0.22, 0.12, 0.055), (0.10, 0.05, 0.025)), 0.8),
    'garnet': make_mat('Lodge_Garnet', tex_flat((0.40, 0.045, 0.05)), 0.55),
    'ivory': make_mat('Lodge_Ivory', tex_flat((0.80, 0.73, 0.58), 0.15), 0.5),
    'glow': make_mat('Lodge_Clerestory_Glow', None, 0.4, emit=(1.0, 0.70, 0.36), double=True),
}

# remap kept geometry: pale plaster -> slate-blue star panels, terracotta -> aged copper, trusses -> dark grain
def remap(o, old, new):
    for s in o.material_slots:
        if s.material and s.material.name == old: s.material = new
for o in objs.values():
    if o.type != 'MESH': continue
    remap(o, 'Plaster_Lime', MAT['panel']); remap(o, 'Roof_Terracotta', MAT['copper'])
    if o.name in ('Shell_Trusses', 'Shell_Rafters_Purlins'):
        remap(o, 'Timber_Oak', MAT['dark']); remap(o, 'Timber_Pine', MAT['dark'])
    if o.name == 'Shell_Braces_Joinery': remap(o, 'Timber_Pine', MAT['carved'])

# ---------------- mesh builder
class MB:
    def __init__(s): s.v = []; s.f = []; s.uv = []; s.m = []
    def face(s, pts, uvs, mat):
        i = len(s.v); s.v += [tuple(p) for p in pts]; s.f.append(list(range(i, i + len(pts)))); s.uv.append(uvs); s.m.append(mat)
mb = MB(); V3 = lambda *a: Vector(a)

def quad(a, b, c, d, mat, sc=1.0):
    e1 = (b - a).length; e2 = (d - a).length
    mb.face([a, b, c, d], [(0, 0), (e1 * sc, 0), (e1 * sc, e2 * sc), (0, e2 * sc)], mat)
def obox(c, ax, ay, az, hx, hy, hz, mat):
    X, Y, Z = ax * hx, ay * hy, az * hz
    p = [c - X - Y - Z, c + X - Y - Z, c + X + Y - Z, c - X + Y - Z, c - X - Y + Z, c + X - Y + Z, c + X + Y + Z, c - X + Y + Z]
    for i in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (3, 0, 4, 7)]:
        quad(*[p[k] for k in i], mat)
def beam(a, b, w, h, mat, up=V3(0, 0, 1)):
    d = (b - a); L = d.length; ax = d.normalized()
    side = ax.cross(up); side = side.normalized() if side.length > 1e-4 else V3(1, 0, 0)
    obox((a + b) / 2, ax, side, side.cross(ax).normalized(), L / 2, w / 2, h / 2, mat)
def prism(poly, O, ex, ey, ez, depth, mat, sc=1.0):
    f = [O + ex * x + ey * y for x, y in poly]; bk = [p - ez * depth for p in f]
    mb.face(f, [(x * sc, y * sc) for x, y in poly], mat)
    mb.face(bk[::-1], [(x * sc, y * sc) for x, y in poly[::-1]], mat)
    n = len(f)
    for i in range(n):
        j = (i + 1) % n; quad(f[j], f[i], bk[i], bk[j], mat, 2.0)
def lathe(c, prof, mat, seg=10, ax=None):
    R = ax or Matrix.Identity(3)
    for i in range(seg):
        a0 = 2 * math.pi * i / seg; a1 = 2 * math.pi * (i + 1) / seg
        for k in range(len(prof) - 1):
            (r0, z0), (r1, z1) = prof[k], prof[k + 1]
            p = [c + R @ V3(r0 * math.cos(a0), r0 * math.sin(a0), z0), c + R @ V3(r0 * math.cos(a1), r0 * math.sin(a1), z0),
                 c + R @ V3(r1 * math.cos(a1), r1 * math.sin(a1), z1), c + R @ V3(r1 * math.cos(a0), r1 * math.sin(a0), z1)]
            if r0 < 1e-5: mb.face([p[0], p[2], p[3]], [(0, 0), (1, 1), (0, 1)], mat)
            elif r1 < 1e-5: mb.face(p[:3], [(0, 0), (1, 0), (1, 1)], mat)
            else: mb.face(p, [(i / seg, k / 8), ((i + 1) / seg, k / 8), ((i + 1) / seg, (k + 1) / 8), (i / seg, (k + 1) / 8)], mat)
ROT_X = Matrix(((0, 0, 1), (0, 1, 0), (-1, 0, 0)))  # lathe axis -> +X
ROT_Y = Matrix(((1, 0, 0), (0, 0, 1), (0, -1, 0)))  # lathe axis -> -Y (toward front)

# ---------------- scalloped peacock slate courses
STEP, TW, TL, R, LIFT, TH = 0.235, 0.31, 0.235 * 1.75, 0.07, 0.05, 0.035
def slope(O, U, Vd, Nn, vmax, urange, keep, deck=True):
    nc = int(math.ceil(vmax / STEP))
    for c in range(nc):
        v0 = c * STEP; off = (TW / 2) * (c % 2)
        u = urange[0] - off
        while u < urange[1]:
            u0, u1 = u + 0.006, u + TW - 0.006; uc = (u0 + u1) / 2
            ctr = O + U * uc + Vd * (v0 + STEP / 2)
            if keep(ctr):
                cell = rng.randrange(16); cx, cy = cell % 4, cell // 4
                top = min(v0 + TL, vmax + 0.06)
                def pt(uu, vv, lift): return O + U * uu + Vd * vv + Nn * lift
                def uvm(cu, vv): return ((cx + 0.02 + 0.96 * cu) / 4, (cy + 0.02 + 0.96 * (vv - (v0 - R)) / (TL + R)) / 4)
                curve = [(u0 + (u1 - u0) * k / 4, v0 - R * math.sin(math.pi * k / 4)) for k in range(5)]
                jit = LIFT + rng.uniform(-0.008, 0.012)
                pts = [pt(uu, vv, jit) for uu, vv in curve] + [pt(u1, top, 0.012), pt(u0, top, 0.012)]
                uvs = [uvm(k / 4, vv) for k, (uu, vv) in enumerate(curve)] + [uvm(1, top), uvm(0, top)]
                mb.face(pts, uvs, MAT['slate'])
                for k in range(4):
                    a, b = pts[k], pts[k + 1]
                    mb.face([a, a - Nn * TH, b - Nn * TH, b], [uvs[k], (uvs[k][0], uvs[k][1] - 0.004), (uvs[k + 1][0], uvs[k + 1][1] - 0.004), uvs[k + 1]], MAT['slate'])
                if deck:
                    d0, d1 = O + U * u + Vd * v0 - Nn * 0.02, O + U * (u + TW) + Vd * v0 - Nn * 0.02
                    d2, d3 = d1 + Vd * STEP, d0 + Vd * STEP
                    mb.face([d0, d3, d2, d1], [(u * 0.5, v0 * 0.5), (u * 0.5, (v0 + STEP) * 0.5), ((u + TW) * 0.5, (v0 + STEP) * 0.5), ((u + TW) * 0.5, v0 * 0.5)], MAT['deck'])
            u += TW
def in_chimney(p): return CH[0] - 0.05 < p.x < CH[1] + 0.05 and CH[2] - 0.05 < p.y < CH[3] + 0.05
yval = lambda ax: (ZR - S * ax - FA[1]) / FA[0]   # valley: cross plane meets main front plane

a = FA[0]; Vf = V3(0, 1, a).normalized(); Nf = V3(0, -a, 1).normalized()
Of = V3(0, YF, zf(YF)) + Nf * 0.0
slope(Of, Vf.cross(Nf).normalized(), Vf, Nf, (YR - YF) / Vf.y, (-XE, XE),
      lambda p: not (abs(p.x) < hw(zf(p.y)) - 0.12) and abs(p.x) < XE)
b_ = -BA[0]; Vb = V3(0, -1, b_).normalized(); Nb = V3(0, b_, 1).normalized()
Ob = V3(0, YB, zb(YB))
slope(Ob, Vb.cross(Nb).normalized(), Vb, Nb, (YB - YR) / -Vb.y, (-XE, XE), lambda p: not in_chimney(p))
for sgn in (1, -1):
    Vc = V3(-sgn, 0, S).normalized(); Nc = V3(sgn * S, 0, 1).normalized(); Uc = Vc.cross(Nc).normalized()
    xe = W + 0.25; Oc = V3(sgn * xe, 0, ZR - S * xe)
    slope(Oc, Uc, Vc, Nc, xe / abs(Vc.x), (-8, 8),
          lambda p: YCF < p.y < yval(abs(p.x)) + 0.22)

# ---------------- ridges, valleys, flashing (aged copper with gilt bands)
def roll(a, b, r, mat, seg=10):
    d = b - a; L = d.length; z = d.normalized(); x = z.orthogonal().normalized(); y = z.cross(x)
    lathe(a, [(0, 0), (r, 0), (r, L), (0, L)], mat, seg, Matrix((x, y, z)).transposed())
roll(V3(-XE - 0.05, YR, ZR + 0.05), V3(XE + 0.05, YR, ZR + 0.05), 0.12, MAT['copper'])
roll(V3(0, YCF - 0.04, ZR + 0.05), V3(0, YR, ZR + 0.05), 0.12, MAT['copper'])
for x in np.arange(-XE + 0.3, XE, 1.4):
    roll(V3(x - 0.04, YR, ZR + 0.05), V3(x + 0.04, YR, ZR + 0.05), 0.145, MAT['gilt'], 12)
for y in np.arange(YCF + 0.3, YR - 0.2, 1.1):
    roll(V3(0, y - 0.04, ZR + 0.05), V3(0, y + 0.04, ZR + 0.05), 0.145, MAT['gilt'], 12)
for sgn in (1, -1):
    beam(V3(sgn * (W + 0.05), 0.04, ZE + LIFT + 0.02), V3(0, YR, ZR + 0.06), 0.30, 0.05, MAT['copper'])
# cresting: small gilt sunburst finials along main ridge
for x in np.arange(-XE + 1.0, XE - 0.5, 1.4):
    if abs(x) < 0.5: continue
    c = V3(x + 0.7, YR, ZR + 0.16)
    if abs(c.x) > XE - 0.4: continue
    lathe(c, [(0.0, 0), (0.05, 0), (0.035, 0.08), (0.07, 0.14), (0.0, 0.30)], MAT['gilt'], 8)
# chimney collar
cz = zb(CH[3]) - 0.05
for (p, q) in [((CH[0] - .04, CH[2] - .04), (CH[1] + .04, CH[2] - .04)), ((CH[1] + .04, CH[2] - .04), (CH[1] + .04, CH[3] + .04)),
               ((CH[1] + .04, CH[3] + .04), (CH[0] - .04, CH[3] + .04)), ((CH[0] - .04, CH[3] + .04), (CH[0] - .04, CH[2] - .04))]:
    za, zb_ = max(zb(p[1]), cz) + 0.06, max(zb(q[1]), cz) + 0.06
    beam(V3(p[0], p[1], za), V3(q[0], q[1], zb_), 0.08, 0.22, MAT['copper'])

# ---------------- carved bargeboards with gilt edges + pendants
def bargeboard(p0, p1, out, depth=0.34, amp=0.12, period=0.42, th=0.09):
    d = p1 - p0; L = d.length; ex = d.normalized(); ez = out.normalized(); ey = ez.cross(ex).normalized()
    if ey.z < 0: ey = -ey
    poly = [(0, 0.06), (L, 0.06)]
    n = int(L / 0.05)
    for i in range(n, -1, -1):
        t = L * i / n; ph = (t / period) % 1.0
        poly.append((t, -(depth - amp + amp * (1 - math.sin(math.pi * ph)) ** 0.6)))
    prism(poly, p0 + ez * th, ex, ey, ez, th, MAT['carved'], 0.8)
    beam(p0 + ey * 0.08 + ez * 0.02, p1 + ey * 0.08 + ez * 0.02, 0.05, 0.06, MAT['gilt'], ey)
    # pegs (bosses) along the board
    for t in np.arange(period / 2, L - 0.1, period * 2):
        c = p0 + ex * t - ey * (depth * 0.45) + ez * (th + 0.005)
        lathe(c, [(0, 0.035), (0.045, 0.0), (0.0, -0.01)], MAT['gilt'], 6, Matrix((ex, ey, ez)).transposed())
def pendant(c, s=1.0):
    lathe(c, [(0, 0.15 * s), (0.09 * s, 0.12 * s), (0.06 * s, 0.0), (0.11 * s, -0.18 * s), (0.04 * s, -0.36 * s), (0.07 * s, -0.46 * s), (0, -0.62 * s)], MAT['carved'], 10)
    lathe(c + V3(0, 0, -0.62 * s), [(0, 0), (0.04 * s, -0.04 * s), (0, -0.12 * s)], MAT['gilt'], 8)
def finial(c, s=1.0):
    lathe(c, [(0.16 * s, 0), (0.12 * s, 0.10 * s), (0.06 * s, 0.14 * s), (0.10 * s, 0.30 * s), (0.04 * s, 0.42 * s), (0.08 * s, 0.52 * s), (0.0, 0.62 * s)], MAT['copper'], 10)
    lathe(c + V3(0, 0, 0.6 * s), [(0, 0), (0.06 * s, 0.05 * s), (0.08 * s, 0.13 * s), (0.05 * s, 0.22 * s), (0.0, 0.5 * s)], MAT['gilt'], 10)
for sx in (1, -1):
    gx = sx * (XE + 0.04); out = V3(sx, 0, 0)
    bargeboard(V3(gx, YF - 0.05, zf(YF - 0.05) + 0.06), V3(gx, YR, ZR + 0.06), out)
    bargeboard(V3(gx, YR, ZR + 0.06), V3(gx, YB + 0.05, zb(YB + 0.05) + 0.06), out)
    pendant(V3(gx + sx * 0.05, YR, ZR - 0.25)); finial(V3(gx - sx * 0.05, YR, ZR + 0.12))
    bargeboard(V3(sx * (W + 0.30), YCF, ZR - S * (W + 0.30) + 0.06), V3(0, YCF, ZR + 0.06), V3(0, -1, 0))
pendant(V3(0, YCF - 0.07, ZR - 0.28), 1.15)

# eave fascias: dark oak board, gilt bead, copper dentils
def fascia(a, b, outward):
    beam(a, b, 0.07, 0.24, MAT['dark']); d = (b - a)
    beam(a + outward * 0.045 - V3(0, 0, 0.11), b + outward * 0.045 - V3(0, 0, 0.11), 0.04, 0.04, MAT['gilt'])
    n = int(d.length / 0.28)
    for i in range(n):
        c = a + d * ((i + 0.5) / n) + outward * 0.05 + V3(0, 0, 0.03)
        obox(c, d.normalized(), outward, V3(0, 0, 1), 0.05, 0.025, 0.05, MAT['copper'])
zfe = zf(YF) - 0.04
for sx in (1, -1):
    fascia(V3(sx * XE, YF - 0.01, zfe), V3(sx * (W + 0.55), YF - 0.01, zfe), V3(0, -1, 0))
    zce = ZR - S * (W + 0.25) - 0.04
    fascia(V3(sx * (W + 0.27), YCF, zce), V3(sx * (W + 0.27), 0.05, zce), V3(sx, 0, 0))
fascia(V3(-XE, YB + 0.01, zb(YB) - 0.04), V3(XE, YB + 0.01, zb(YB) - 0.04), V3(0, 1, 0))

# ---------------- front cross gable face: clerestory band + slate star panel + guild crest
GY = YCF + 0.16
beam(V3(-W, GY, ZE + 0.02), V3(W, GY, ZE + 0.02), 0.2, 0.16, MAT['dark'])
ZH = ZE + 0.82   # clerestory head
beam(V3(-hw(ZH) + 0.05, GY, ZH), V3(hw(ZH) - 0.05, GY, ZH), 0.18, 0.13, MAT['dark'])
xs = np.linspace(-hw(ZH) + 0.12, hw(ZH) - 0.12, 8)
for i, x in enumerate(xs):
    beam(V3(x, GY, ZE + 0.1), V3(x, GY, ZH - 0.06), 0.12, 0.1, MAT['carved'])
    if i < len(xs) - 1:
        x0, x1 = x + 0.07, xs[i + 1] - 0.07; w2 = (x1 - x0) / 2; zt = ZH - 0.08 - w2
        poly = [(x0, ZE + 0.1), (x1, ZE + 0.1), (x1, zt)] + [((x0 + x1) / 2 + w2 * math.cos(t), zt + w2 * math.sin(t) * 0.8) for t in np.linspace(0, math.pi, 9)[1:-1]] + [(x0, zt)]
        mb.face([V3(px, GY + 0.02, pz) for px, pz in poly], [(px * 0.2, pz * 0.2) for px, pz in poly], MAT['glow'])
# slate panel triangle above clerestory (double-sided material)
mb.face([V3(-hw(ZH), GY + 0.04, ZH), V3(hw(ZH), GY + 0.04, ZH), V3(0, GY + 0.04, ZR - 0.02)],
        [(0, 0), (1, 0), (0.5, 0.75)], MAT['panel'])
mb.face([V3(-hw(ZE), GY + 0.06, ZE), V3(-hw(ZH), GY + 0.06, ZH), V3(hw(ZH), GY + 0.06, ZH), V3(hw(ZE), GY + 0.06, ZE)][::1],
        [(0, 0), (0, 1), (1, 1), (1, 0)], MAT['dark'])  # inner backing behind clerestory frame (interior side)
# crest medallion
CC = V3(0, GY - 0.06, ZH + 0.68); RC = 0.5
def inside_tri(x, z): return z > ZH + 0.12 and abs(x) < hw(z) - 0.14
for k in range(16):
    t = 2 * math.pi * k / 16 + math.pi / 16; L = RC + 0.04
    while inside_tri(CC.x + math.cos(t) * (L + 0.04), CC.z + math.sin(t) * (L + 0.04)) and L < RC + 0.55: L += 0.03
    if L < RC + 0.12: continue
    w = 0.07 if k % 2 else 0.045; d, nrm = V3(math.cos(t), 0, math.sin(t)), V3(-math.sin(t), 0, math.cos(t))
    poly = [(RC - 0.02, -w), (L, 0), (RC - 0.02, w)]
    prism(poly, CC + V3(0, -0.01, 0), d, nrm, V3(0, -1, 0), 0.03, MAT['ivory'])
lathe(CC, [(RC - 0.08, 0.0), (RC + 0.02, -0.02), (RC + 0.04, -0.09), (RC - 0.06, -0.10), (RC - 0.08, 0.0)], MAT['gilt'], 24, ROT_Y)
shield = [(-0.30, 0.30), (0.30, 0.30), (0.30, 0.02), (0.22, -0.18), (0.0, -0.36), (-0.22, -0.18), (-0.30, 0.02)]
prism([(x * 1.15, y * 1.15) for x, y in shield], CC + V3(0, -0.10, 0.02), V3(1, 0, 0), V3(0, 0, 1), V3(0, -1, 0), 0.05, MAT['gilt'])
prism(shield, CC + V3(0, -0.15, 0.02), V3(1, 0, 0), V3(0, 0, 1), V3(0, -1, 0), 0.05, MAT['garnet'])
anvil = [(-0.22, 0.10), (0.10, 0.10), (0.24, 0.07), (0.10, 0.03), (0.06, -0.01), (0.05, -0.06), (0.11, -0.10), (-0.13, -0.10), (-0.07, -0.06), (-0.08, -0.01), (-0.14, 0.03)]
prism(anvil, CC + V3(0, -0.20, -0.04), V3(1, 0, 0), V3(0, 0, 1), V3(0, -1, 0), 0.04, MAT['gilt'])
for sg in (1, -1):  # crossed hammers above anvil
    ax_ = V3(sg * 0.6, 0, 0.8).normalized(); nx = V3(-ax_.z, 0, ax_.x)
    base = CC + V3(-sg * 0.13, -0.21, 0.02)
    prism([(0, -0.015), (0.27, -0.015), (0.27, 0.015), (0, 0.015)], base, ax_, nx, V3(0, -1, 0), 0.03, MAT['ivory'])
    prism([(0.25, -0.06), (0.31, -0.06), (0.31, 0.06), (0.25, 0.06)], base, ax_, nx, V3(0, -1, 0), 0.04, MAT['gilt'])
# forge-motif apex silhouette: anvil + flame sunburst on the cross ridge end
apx = V3(0, YCF - 0.02, ZR + 0.14)
prism([(x * 1.6, y * 1.6 + 0.17) for x, y in anvil], apx, V3(1, 0, 0), V3(0, 0, 1), V3(0, -1, 0), -0.06, MAT['copper'])
flame = []
for i in range(15):
    t = math.pi * i / 14; rr = 0.34 if i % 2 == 0 else 0.2
    flame.append((math.cos(t) * rr * 0.8, 0.36 + math.sin(t) * rr))
prism([(-0.26, 0.36)] + flame[1:-1] + [(0.26, 0.36)], apx, V3(1, 0, 0), V3(0, 0, 1), V3(0, -1, 0), -0.05, MAT['gilt'])

# ---------------- carved corbels at posts + interior arched braces
def corbel(top, outdir, s=1.0, width=0.15):
    prof = [(0.0, 0.0), (0.0, -0.78 * s)]
    for i in range(11):
        t = i / 10; prof.append((0.06 * s + 0.44 * s * t, -0.78 * s + 0.62 * s * t ** 0.55 + 0.06 * s * math.sin(t * math.pi * 2)))
    prof.append((0.52 * s, 0.0))
    ex = outdir.normalized(); ez = ex.cross(V3(0, 0, 1)).normalized()
    prism(prof, top + ez * (width / 2), ex, V3(0, 0, 1), ez, width, MAT['carved'], 1.0)
    lathe(top + ex * 0.2 * s - V3(0, 0, 0.3 * s) + ez * (width / 2), [(0, 0.03), (0.06, 0.0), (0, -0.01)], MAT['gilt'], 8, Matrix((ex, V3(0, 0, 1), ez)).transposed())
ZTOP = 4.0
for (px, py, hx, hy) in posts:
    if py < 1.5:  # front row: outward scroll to the eave + inward brace
        corbel(V3(px, py - hy, ZTOP), V3(0, -1, 0), 0.9)
        corbel(V3(px, py + hy, ZTOP), V3(0, 1, 0), 0.75)
    elif py > 6.0:
        corbel(V3(px, py - hy, ZTOP), V3(0, -1, 0), 0.75)
    else:
        corbel(V3(px, py, ZTOP), V3(0, 1, 0) if True else None, 0.6)
# interior arched collar truss under the cross gable (honey carved, gilt boss)
for yy in (0.35, 2.1):
    zc = ZE + 0.15
    pts = []
    for i in range(13):
        t = i / 12; x = -W + 0.15 + (2 * W - 0.3) * t
        pts.append(V3(x, yy, min(ZR - S * abs(x) - 0.22, zc + 1.35 * math.sin(math.pi * t))))
    for i in range(12):
        beam(pts[i], pts[i + 1], 0.16, 0.18, MAT['dark'])
    beam(V3(-W + 0.2, yy, ZE + 0.05), V3(W - 0.2, yy, ZE + 0.05), 0.2, 0.22, MAT['dark'])
    beam(V3(0, yy, ZE + 0.05), V3(0, yy, ZR - 0.15), 0.16, 0.16, MAT['carved'])
    lathe(V3(0, yy - 0.09, ZE + 0.85), [(0, 0.04), (0.12, 0.0), (0.06, -0.03), (0, -0.04)], MAT['gilt'], 12, Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0))))

# ---------------- ornamental lanterns hung from the cross-gable eave corners
def lantern(top):
    beam(top, top - V3(0, 0, 0.25), 0.025, 0.025, MAT['copper'])
    c = top - V3(0, 0, 0.25)
    lathe(c, [(0, 0), (0.05, -0.02), (0.17, -0.12), (0.12, -0.16)], MAT['copper'], 8)
    lathe(c - V3(0, 0, 0.16), [(0.11, 0), (0.095, -0.30), (0.12, -0.33)], MAT['glow'], 8)
    for k in range(4):
        t = math.pi / 4 + k * math.pi / 2
        beam(c + V3(math.cos(t) * 0.12, math.sin(t) * 0.12, -0.15), c + V3(math.cos(t) * 0.125, math.sin(t) * 0.125, -0.50), 0.025, 0.025, MAT['gilt'])
    lathe(c - V3(0, 0, 0.49), [(0.13, 0), (0.08, -0.06), (0.03, -0.12), (0, -0.2)], MAT['copper'], 8)
for sx in (1, -1):
    lantern(V3(sx * (W + 0.15), YCF + 0.05, ZE - 0.05))

# ---------------- assemble one batched mesh
mats = list(MAT.values()); idx = {m.name: i for i, m in enumerate(mats)}
me = bpy.data.meshes.new('Lodge_Hero'); me.from_pydata(mb.v, [], mb.f); me.update()
uvl = me.uv_layers.new(name='UVMap')
li = 0
for pi, poly in enumerate(me.polygons):
    poly.material_index = idx[mb.m[pi].name]
    for k, l in enumerate(poly.loop_indices): uvl.data[l].uv = mb.uv[pi][k]
for m in mats: me.materials.append(m)
new = bpy.data.objects.new('Lodge_Hero', me); bpy.context.scene.collection.objects.link(new)
root = objs['MainHall']; new.parent = root

meshes = [o for o in bpy.data.objects if o.type == 'MESH']
for o in bpy.data.objects: o.select_set(o.type == 'MESH')
bpy.context.view_layer.objects.active = new
bpy.ops.object.join()
new.name = 'MainHall_Lodge'; new.data.name = 'MainHall_Lodge'
# merge duplicate material slots
seen = {}
for i, s in enumerate(new.material_slots): seen.setdefault(s.material.name, i)
remapi = [seen[s.material.name] for s in new.material_slots]
for p in new.data.polygons: p.material_index = remapi[p.material_index]
bpy.ops.object.mode_set(mode='OBJECT')
new.active_material_index = 0
bpy.ops.object.material_slot_remove_unused()
for a in list(new.data.attributes):
    if a.name == 'custom_normal': new.data.attributes.remove(a)

tris = sum(len(p.vertices) - 2 for p in new.data.polygons)
bb = [new.matrix_world @ Vector(c) for c in new.bound_box]
print('RESULT tris', tris, 'materials', [s.material.name for s in new.material_slots])
print('BOUNDS', [round(min(v[i] for v in bb), 2) for i in range(3)], [round(max(v[i] for v in bb), 2) for i in range(3)])
out = os.path.join(OUT, 'main_hall.glb')
bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', export_yup=True, export_apply=False,
                          export_image_format='AUTO', export_materials='EXPORT', export_vertex_color='NONE')
print('EXPORTED', out, os.path.getsize(out))
