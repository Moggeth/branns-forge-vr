# Brann's Forge hero props: anvil.glb, furnace.glb, sign.glb. Blender 4.5 headless:
#   blender -b --factory-startup --python-exit-code 1 -P build_hearth.py
# Reuses the texture/material/helper prelude of build_smithy.py (same folder, same seeds) and
# exports to logs/hero-hearth for review before promotion. Godot coords: x right, y up, +z to player.
# Set HEARTH_PREVIEW=1 for a small Cycles CPU studio preview (_hearth_preview.png).
import os, math
HERE = os.path.dirname(os.path.abspath(__file__))
_src = open(os.path.join(HERE, 'build_smithy.py'), encoding='utf-8').read()
OUT = os.path.normpath(os.path.join(HERE, '..', '..', '..', 'logs', 'hero-hearth'))
exec(_src.split('ASSETS = []')[0], globals())   # textures, mats, box/cyl/sph/rivet/arc, Asset
import bpy, bmesh, numpy as np, random
from mathutils import Vector
R = random.Random(2026); RNG = np.random.default_rng(2026)
# ------------------------------------------------------------ hero textures
def tex_bark():
    warp = fbm(N, 4, 2) * 2.0
    ridge = np.abs(np.sin((uu * 14 + warp) * math.pi))
    plates = fbm(N, 10, 28, 3)
    h = ss(0.15, 0.9, ridge) * 0.7 + plates * 0.4
    col = mix(C(0.07, 0.05, 0.035), C(0.36, 0.27, 0.19), h)
    col = mix(col, C(0.20, 0.24, 0.11), ss(0.62, 0.8, fbm(N, 3, 3)) * ss(0.4, 0.0, vv) * 0.7)  # moss at root
    return save_img('T_Bark_Oak', col), save_img('T_Bark_Oak_n', nrm(h, 4.0), True)
def tex_endgrain():
    x, y = uu - 0.5, vv - 0.5; r = np.hypot(x, y) * 2; ang = np.arctan2(y, x)
    w = fbm(N, 6, 6)
    rings = 0.5 + 0.5 * np.sin(r * 70 + w * 7)
    checks = ss(0.965, 0.995, np.abs(np.sin(ang * 3.5 + w * 2.5))) * ss(0.15, 0.5, r) * ss(0.97, 0.8, r)
    col = mix(C(0.40, 0.26, 0.14), C(0.66, 0.50, 0.33), rings * 0.6 + fbm(N, 24, 24, 2) * 0.4)
    col = mix(col, C(0.30, 0.18, 0.09), ss(0.5, 0.0, r) * 0.45)                    # heartwood
    col = mix(col, C(0.74, 0.60, 0.42), ss(0.80, 0.88, r) * ss(0.95, 0.9, r) * 0.6)  # sapwood
    col = mix(col, C(0.12, 0.08, 0.05), ss(0.93, 0.98, r))                          # bark lip
    col = mix(col, C(0.16, 0.12, 0.09), ss(0.55, 0.75, fbm(N, 5, 5)) * 0.55)        # scale & soot from work
    col = mix(col, C(0.05, 0.03, 0.02), checks)
    return save_img('T_Oak_Endgrain', col), save_img('T_Oak_Endgrain_n', nrm(rings * 0.25 - checks * 0.8, 3.0), True)
def tex_char():
    rows = 3; row = np.floor(vv * rows).astype(int); fr = vv * rows - row
    bx = uu * 2 + 0.5 * (row % 2); fb = bx % 1.0; bi = np.floor(bx).astype(int) % 2
    mort = ss(0.0, 0.06, fr) * ss(1.0, 0.94, fr) * ss(0.0, 0.04, fb) * ss(1.0, 0.96, fb)
    sf = fbm(N, 8, 8)
    col = mix(C(0.16, 0.13, 0.11), C(0.42, 0.36, 0.31), RNG.random((rows, 2))[row, bi] * 0.5 + sf * 0.5)
    col = mix(col, C(0.02, 0.018, 0.016), ss(0.35, 0.85, fbm(N, 3, 3) * 0.6 + (1 - fr) * 0.4))  # smoke tongues
    col = mix(C(0.03, 0.02, 0.015), col, mort)
    emit = mix(C(0, 0, 0), C(1.0, 0.32, 0.04), (1 - mort) * ss(0.45, 0.75, fbm(N, 4, 4)))
    return (save_img('T_Stone_Charred', col), save_img('T_Stone_Charred_n', nrm(mort * 0.9 + sf * 0.5, 3.0), True),
            save_img('T_Stone_Charred_e', emit))
bark = tex_bark(); endg = tex_endgrain(); char = tex_char()
forged = tex_metal('T_Iron_Forged', (0.085, 0.08, 0.085), (0.12, 0.06, 0.03), hammer=1.0, patina=(0.20, 0.10, 0.05))
burn = tex_metal('T_Steel_Burnished', (0.70, 0.56, 0.42), (0.12, 0.06, 0.0), hammer=0.25)
pol = tex_metal('T_Steel_Polished', (0.74, 0.74, 0.76), (0.05, 0.05, 0.06))
IRONF = mat('M_Iron_Forged', forged[0], 0.48, 0.9, forged[1], 0.24)
BURN = mat('M_Steel_Burnished', burn[0], 0.26, 1.0, burn[1], 0.5)
POL = mat('M_Steel_Polished', pol[0], 0.16, 1.0, pol[1], 0.25)
BARK = mat('M_Bark_Oak', bark[0], 0.92, 0, bark[1], 1.2)
ENDG = mat('M_Oak_Endgrain', endg[0], 0.8, 0, endg[1], 1.0)
CHAR = mat('M_Stone_Charred', char[0], 0.88, 0, char[1], 1.2, char[2], 3.0)
EMBER = mat('M_Ember_Core', (0.9, 0.35, 0.05), 0.6, 0, None, 0, None, 9.0, (1.0, 0.42, 0.08))
RUNE = mat('M_Rune_Glow', (1.0, 0.55, 0.15), 0.3, 0, None, 0, None, 7.0, (1.0, 0.5, 0.12))

# ------------------------------------------------------------ mesh helpers (godot coords in, custom UVs)
def addmesh(A, V, F, m, uvm='box', tile=1.0, group=None, bev=0.0, seg=2, closed=True, uvoff=(0.0, 0.0), circ=1.0):
    bm = bmesh.new(); vs = [bm.verts.new(Vector(p)) for p in V]
    for f in F: bm.faces.new([vs[i] for i in f])
    if closed: bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    if bev: _bevel(bm, bev, seg)
    bm.normal_update(); bm.verts.index_update()
    G = A.groups.setdefault(group or A.name + '_Body', {'v': [], 'f': [], 'uv': [], 'mi': [], 'mats': []})
    base = len(G['v']); G['v'].extend(g2b(v.co) for v in bm.verts)
    for f in bm.faces:
        n = f.normal; mm = m(f) if callable(m) else m
        if mm not in G['mats']: G['mats'].append(mm)
        G['f'].append([base + v.index for v in f.verts]); G['mi'].append(G['mats'].index(mm))
        cs = [l.vert.co for l in f.loops]
        if uvm == 'cyl' and abs(n.y) < 0.6:
            us = [math.atan2(c.z, c.x) / (2 * math.pi) for c in cs]
            if max(us) - min(us) > 0.5: us = [u + 1 if u < 0 else u for u in us]
            G['uv'].extend((u * circ + uvoff[0], c.y / tile + uvoff[1]) for u, c in zip(us, cs))
        elif uvm in ('top', 'cyl'):
            G['uv'].extend((c.x / tile + 0.5, -c.z / tile + 0.5) for c in cs)
        else:
            k = max(range(3), key=lambda i: abs(n[i])); ax = [i for i in range(3) if i != k]
            G['uv'].extend((c[ax[0]] / tile + uvoff[0], c[ax[1]] / tile + uvoff[1]) for c in cs)
    bm.free()

def loft(rings, cap0=True, cap1=True):
    n = len(rings[0]); V = [p for r in rings for p in r]; F = []
    for k in range(len(rings) - 1):
        for i in range(n):
            j = (i + 1) % n; F.append((k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i))
    if cap0: F.append(tuple(range(n)))
    if cap1: F.append(tuple(range((len(rings) - 1) * n, len(rings) * n)))
    return V, F

def rrect(y, x0, x1, hz, r, k=4):
    pts = []
    for cx, cz, a0 in ((x1 - r, hz - r, 0), (x0 + r, hz - r, 0.5), (x0 + r, -hz + r, 1), (x1 - r, -hz + r, 1.5)):
        for i in range(k + 1):
            a = (a0 + 0.5 * i / k) * math.pi; pts.append((cx + r * math.cos(a), y, cz + r * math.sin(a)))
    return pts

def link(A, p, t, roll, m, L=0.034, Rr=0.021, rw=0.0085, group=None):
    t = Vector(t).normalized(); up = Vector((0, 1, 0)) if abs(t.y) < 0.9 else Vector((1, 0, 0))
    s = t.cross(up).normalized(); w = t.cross(s); s, w = s * math.cos(roll) + w * math.sin(roll), w * math.cos(roll) - s * math.sin(roll)
    p = Vector(p); rings = []
    path = []
    for i in range(14):            # stadium centre-line
        a = i / 14 * 2 * math.pi; ca, sa = math.cos(a), math.sin(a)
        path.append((t * (math.copysign(L / 2, ca) + Rr * ca) + s * (Rr * sa), Vector((ca, 0, sa))))
    V = []; F = []
    for i, (c, _) in enumerate(path):
        nxt = path[(i + 1) % 14][0]; prv = path[i - 1][0]; tg = (nxt - prv).normalized()
        nr = (c - t * c.dot(t)).normalized() if (c - t * c.dot(t)).length > 1e-6 else s
        b = tg.cross(nr).normalized(); nr = b.cross(tg)
        for j in range(6):
            a = j / 6 * 2 * math.pi; V.append(tuple(p + c + (nr * math.cos(a) + b * math.sin(a)) * rw))
    for i in range(14):
        for j in range(6):
            F.append((i * 6 + j, i * 6 + (j + 1) % 6, ((i + 1) % 14) * 6 + (j + 1) % 6, ((i + 1) % 14) * 6 + j))
    addmesh(A, V, F, m, tile=0.1, group=group)

def chain(A, pts, m, pitch=0.052):
    P = [Vector(q) for q in pts]; seglen = [(P[i + 1] - P[i]).length for i in range(len(P) - 1)]
    tot = sum(seglen); k = 0; d = pitch / 2
    while d < tot:
        acc = 0
        for i, sl in enumerate(seglen):
            if acc + sl >= d:
                f = (d - acc) / sl; c = P[i].lerp(P[i + 1], f); link(A, c, P[i + 1] - P[i], (k % 2) * math.pi / 2 + 0.2, m); break
            acc += sl
        d += pitch; k += 1

ASSETS = []
# ================================================================ ANVIL (London pattern, horn +X, face y=1.22)
A = Asset('Anvil'); ASSETS.append(A)
def stump_r(y, a):
    r = 0.45 + 0.045 * math.exp(-y / 0.07) + 0.03 * math.exp(-y / 0.16) * max(0.0, math.cos(3 * a + 0.7)) ** 3
    r *= 1 + 0.022 * math.sin(13 * a + 2.0 * math.sin(3 * a + y * 4)) + 0.01 * math.sin(29 * a + 1.3)
    da = math.atan2(math.sin(a - 0.55), math.cos(a - 0.55))                  # the split, front-right
    r -= 0.11 * ss(0.22, 0.70, y) * math.exp(-(da / 0.045) ** 2)
    return r
SY = (0.0, 0.025, 0.06, 0.11, 0.18, 0.27, 0.36, 0.45, 0.53, 0.60, 0.66, 0.688, 0.70)
NA = 48; rings = []
for y in SY:
    ring = []
    for i in range(NA):
        a = i / NA * 2 * math.pi; r = stump_r(y, a) - (0.014 if y >= 0.70 else 0.0)
        yy = y + (0.004 * math.sin(a * 2 + 1) if y >= 0.70 else 0)              # hand-sawn, very slightly off level
        ring.append((r * math.cos(a), min(yy, 0.70), r * math.sin(a)))
    rings.append(ring)
V, F = loft(rings)
addmesh(A, V, F, lambda f: ENDG if f.normal.y > 0.55 else BARK, 'cyl', tile=0.98, circ=2.0, group='Anvil_Stump')
for y, ph in ((0.15, 0.0), (0.57, 0.3)):                                       # dark shrunk-on hoops bridge the split
    rr = max(stump_r(y, i / NA * 2 * math.pi) for i in range(NA)) + 0.006
    cyl(A, rr, 0.075, (0, y, 0), IRONF, segs=NA, bev=0.008, seg=2, group='Anvil_Stump', tile=0.3)
    cyl(A, rr + 0.004, 0.018, (0, y + 0.028, 0), IRON, segs=NA, bev=0.004, group='Anvil_Stump')
    for k in range(10):
        a = ph + k * math.pi / 5
        sph(A, 0.014, ((rr + 0.004) * math.cos(a), y - 0.01, (rr + 0.004) * math.sin(a)), IRONF, (1.0, 0.7, 1.0), 8, 5, group='Anvil_Stump', tile=0.1)
ac = 0.55                                                                       # iron wedges driven in the split
for k, y in enumerate((0.70, 0.62)):
    r0 = 0.43 - k * 0.02
    box(A, (0.012, 0.07, 0.07), (r0 * math.cos(ac), y - 0.02, r0 * math.sin(ac)), IRONF, (0, -ac, 0.1 * k), 0.004, group='Anvil_Stump')

# forged body: lofted rounded sections (feet -> waist -> heel sweep -> face seat)
S = ((0.700, -0.370, 0.370, 0.280, 0.05), (0.735, -0.365, 0.365, 0.275, 0.05), (0.760, -0.300, 0.300, 0.215, 0.05),
     (0.800, -0.225, 0.225, 0.160, 0.045), (0.870, -0.170, 0.180, 0.124, 0.04), (0.940, -0.190, 0.215, 0.128, 0.036),
     (1.010, -0.290, 0.290, 0.142, 0.03), (1.070, -0.430, 0.350, 0.152, 0.025), (1.120, -0.500, 0.385, 0.157, 0.02),
     (1.2005, -0.505, 0.390, 0.157, 0.016))
V, F = loft([rrect(*s, k=4) for s in S])
addmesh(A, V, F, lambda f: BURN if (f.calc_center_median().y > 1.15 and f.normal.y < 0.5) else IRONF, tile=0.35)
for sx in (-1, 1):                                                              # four splayed toes
    for sz in (-1, 1):
        box(A, (0.16, 0.035, 0.12), (sx * 0.30, 0.7175, sz * 0.215), IRONF, (0, sx * sz * 0.35, 0), 0.012, group=None, tile=0.35)
# hardened face plate with real hardy + pritchel holes, polished top, warm burnished bevels
xs = (-0.508, -0.425, -0.375, -0.31, -0.288, 0.29); zs = (-0.16, -0.025, -0.011, 0.011, 0.025, 0.16)
holes = {(1, 1), (1, 2), (1, 3), (3, 2)}
bm = bmesh.new(); gv = {}
for i, x in enumerate(xs):
    for j, z in enumerate(zs): gv[i, j] = bm.verts.new(g2b((x, 1.19, z)))
for i in range(len(xs) - 1):
    for j in range(len(zs) - 1):
        if (i, j) not in holes: bm.faces.new((gv[i, j], gv[i + 1, j], gv[i + 1, j + 1], gv[i, j + 1]))
bm.normal_update(); bm.faces.ensure_lookup_table()
if bm.faces[0].normal.z < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)
ex = bmesh.ops.extrude_face_region(bm, geom=list(bm.faces))
bmesh.ops.translate(bm, verts=[v for v in ex['geom'] if isinstance(v, bmesh.types.BMVert)], vec=Vector((0, 0, 0.03)))
bm.normal_update(); _bevel(bm, 0.007, 3); bm.normal_update()
V = [(v.co.x, v.co.z, -v.co.y) for v in bm.verts]; bm.verts.index_update(); F = [[v.index for v in f.verts] for f in bm.faces]; bm.free()
def plate_mat(f):
    c = f.calc_center_median()
    if f.normal.y > 0.95: return POL
    if -0.43 < c.x < -0.28 and abs(c.z) < 0.03 and abs(f.normal.y) < 0.5: return SOOT
    return BURN
addmesh(A, V, F, plate_mat, tile=0.45, closed=False)
box(A, (0.05, 0.03, 0.05), (-0.40, 1.175, 0), SOOT, bev=0); box(A, (0.022, 0.03, 0.022), (-0.299, 1.175, 0), SOOT, bev=0)
# tapered, gently drooping horn with polished crown
NH = 16; rings = []
for i in range(NH + 1):
    t = i / NH; x = 0.36 + 0.40 * t; r = 0.098 * (1 - t) ** 0.9 + 0.007
    ty = 1.201 - 0.014 * t * t; cy = ty - r * 1.12
    rings.append([(x, cy + r * 1.12 * math.sin(j / 14 * 2 * math.pi), r * math.cos(j / 14 * 2 * math.pi)) for j in range(14)])
V, F = loft(rings)
addmesh(A, V, F, lambda f: BURN if f.normal.y > 0.5 else IRONF, tile=0.3)
box(A, (0.085, 0.012, 0.30), (0.34, 1.195, 0), BURN, bev=0.005)               # chipping table
# copper maker's mark on the front waist: hammer-over-flame roundel
EZ = 0.137; EY = 0.95
cyl(A, 0.062, 0.014, (0.012, EY, EZ), COP, axis='z', segs=24, rot=(-0.12, 0, 0), bev=0.004, seg=2, tile=0.15)
cyl(A, 0.046, 0.006, (0.012, EY, EZ + 0.008), IRON, axis='z', segs=24, rot=(-0.12, 0, 0))
cyl(A, 0.017, 0.05, (0.012, EY - 0.012, EZ + 0.013), COP, r2=0.002, segs=8, rot=(-0.12, 0, 0), tile=0.1)   # flame
box(A, (0.05, 0.016, 0.008), (0.012, EY + 0.024, EZ + 0.013), COP, (-0.12, 0, 0), 0.003)                       # hammer head
box(A, (0.008, 0.04, 0.006), (0.012, EY + 0.0, EZ + 0.012), COP, (-0.12, 0, 0.0), 0.002)
for k in range(6):
    a = k * math.pi / 3 + 0.26; rivet(A, (0.012 + 0.054 * math.cos(a), EY + 0.054 * math.sin(a), EZ + 0.007), r=0.006, m=COP)
for d in (-0.02, 0.0, 0.02): box(A, (0.008, 0.012, 0.004), (-0.10 + d, 1.06, 0.153), SOOT, bev=0.001)          # weight stamp marks
# structural chain over the heel foot, stapled into both sides of the stump
ZC = (0.33, 0.33, 0.32, 0.28, 0.215, 0.14, 0.05)
YC = (0.40, 0.55, 0.66, 0.735, 0.785, 0.806, 0.812)
pts = [(-0.27, y, z) for y, z in zip(YC, ZC)] + [(-0.27, y, -z) for y, z in reversed(list(zip(YC, ZC)))]
chain(A, pts, IRONF)
for sz in (-1, 1):
    box(A, (0.11, 0.022, 0.022), (-0.27, 0.385, sz * 0.345), IRONF, (0, 0, 0), 0.006)
    for dx in (-0.045, 0.045): box(A, (0.02, 0.07, 0.03), (-0.27 + dx, 0.40, sz * 0.335), IRONF, bev=0.006)
# hold-down dogs over the horn-side feet
for sz in (-1, 1):
    box(A, (0.13, 0.026, 0.036), (0.355, 0.751, sz * 0.17), IRONF, (0, 0, -0.06), 0.007)
    box(A, (0.03, 0.10, 0.036), (0.415, 0.705, sz * 0.17), IRONF, (0, 0, 0), 0.007)
    rivet(A, (0.30, 0.766, sz * 0.17), 'y', 0.013, IRON)
A.build()

# ================================================================ FURNACE (1.9 w x 1.84 h x 1.16 d, mouth at z +0.58)
A = Asset('Furnace'); ASSETS.append(A)
box(A, (1.90, 0.14, 1.16), (0, 0.07, 0), STONE, bev=0.035)
box(A, (1.84, 0.16, 1.10), (0, 0.22, -0.01), STONE, bev=0.03)
box(A, (1.78, 1.32, 0.76), (0, 0.96, -0.17), STONE, bev=0.03)                  # back mass (recess back z=0.21)
for sx in (-1, 1): box(A, (0.54, 1.32, 0.38), (sx * 0.62, 0.96, 0.38), STONE, bev=0.03)
box(A, (0.70, 0.62, 0.38), (0, 0.61, 0.38), STONE, bev=0.02)
box(A, (0.72, 0.12, 0.30), (0, 1.56, 0.36), CHAR, bev=0.01)                     # mouth roof
box(A, (0.72, 0.58, 0.02), (0, 1.22, 0.215), SOOT, bev=0)
for sx in (-1, 1): box(A, (0.02, 0.66, 0.36), (sx * 0.355, 1.24, 0.39), CHAR, bev=0, tile=0.5)
for y in np.arange(0.36, 1.56, 0.2):                                            # alternating quoins
    for sx in (-1, 1):
        w = 0.26 if int(round(y * 5)) % 2 else 0.17
        box(A, (w, 0.18, 0.06), (sx * (0.91 - w / 2), y, 0.575), STONE, (0, 0, R.uniform(-0.015, 0.015)), 0.03)
        box(A, (0.06, 0.18, w), (sx * 0.91, y, 0.57 - w / 2), STONE, bev=0.03)
# smoke-charred voussoir arch, deep enough to read as a tunnel, glowing joints
NV = 11; a0, a1 = 0.0, math.pi
for i in range(NV):
    a = a0 + (a1 - a0) * (i + 0.5) / NV; L = 2 * 0.44 * math.sin(math.pi / NV / 2) + 0.004
    rr = 0.44 + R.uniform(-0.006, 0.006)
    box(A, (L, 0.16 + R.uniform(0, 0.03), 0.36), (rr * math.cos(a), 1.13 + rr * math.sin(a), 0.42 + R.uniform(0.0, 0.025)),
        CHAR, (0, 0, a + math.pi / 2), 0.022, tile=0.45)
for sx in (-1, 1):
    box(A, (0.18, 0.25, 0.38), (sx * 0.45, 1.02, 0.40), CHAR, bev=0.025, tile=0.45)        # springers / jamb stones
    box(A, (0.20, 0.08, 0.40), (sx * 0.46, 1.17, 0.40), CHAR, bev=0.02, tile=0.45)
box(A, (0.17, 0.24, 0.42), (0, 1.66, 0.43), CHAR, bev=0.03, tile=0.45)                   # keystone
cyl(A, 0.055, 0.02, (0, 1.665, 0.645), COP, axis='z', segs=16, bev=0.005)
sph(A, 0.03, (0, 1.665, 0.655), RUNE, (1, 1.3, 0.6), 8, 6)                               # ember gem
# hearth sill, rune band, cast-iron grate
box(A, (0.86, 0.05, 0.12), (0, 0.915, 0.56), COP, bev=0.012)
box(A, (1.78, 0.07, 0.03), (0, 0.66, 0.585), COP, bev=0.01)
for k in range(9):
    x = -0.72 + k * 0.18; box(A, (0.05, 0.05, 0.01), (x, 0.66, 0.60), RUNE, (0, 0, math.pi / 4), 0.004)
    rivet(A, (x + 0.09, 0.66, 0.60), r=0.01, m=IRON) if k < 8 else None
for x in np.arange(-0.30, 0.31, 0.075):
    cyl(A, 0.011, 0.13, (x, 1.0, 0.585), IRONF, segs=8)
    sph(A, 0.018, (x, 1.07, 0.585), IRONF, segs=8, rings=5)
for y in (0.955, 1.035): box(A, (0.70, 0.022, 0.022), (0, y, 0.585), IRONF, bev=0.006)
for x in np.arange(-0.30, 0.31, 0.1): box(A, (0.02, 0.02, 0.34), (x, 0.92, 0.39), IRONF, bev=0.004)
# copper crown: cornice, raked hood, corner finials, flue collar (top 3.26)
box(A, (1.90, 0.07, 1.16), (0, 1.655, 0), COP, bev=0.015)
box(A, (1.84, 0.03, 1.10), (0, 1.61, 0), IRON, bev=0.006)
for x in np.arange(-0.84, 0.85, 0.12): rivet(A, (x, 1.61, 0.555), r=0.009)
# copper hood, iron bands, chimney collar seated in the 3.25 m main hall flue
cyl(A, 0.92 * math.sqrt(2), 0.95, (0, 2.16, -0.03), COP, r2=0.30 * math.sqrt(2), segs=4, spin=math.pi / 4, sz=1.10 / 1.84, bev=0.015)
for k in range(1, 4):
    f = k / 4; w = 1.84 - (1.84 - 0.6) * f; d = 1.10 - (1.10 - 0.36) * f
    box(A, (w + 0.02, 0.025, 0.03), (0, 1.685 + 0.95 * f, -0.03 + d / 2 - 0.01), COP, (-0.62, 0, 0), 0.006)
box(A, (0.62, 0.06, 0.40), (0, 2.65, -0.03), IRON, bev=0.01)
box(A, (0.56, 0.535, 0.50), (0, 2.94, -0.03), STONE, bev=0.025)
box(A, (0.70, 0.08, 0.64), (0, 3.22, -0.03), COP, bev=0.012)
box(A, (0.44, 0.01, 0.38), (0, 3.251, -0.03), SOOT, bev=0)
for x in (-0.3, -0.1, 0.1, 0.3): rivet(A, (x, 3.22, 0.29), r=0.012)
for sx in (-1, 1):
    for sz in (-1, 1):
        cyl(A, 0.05, 0.06, (sx * 0.88, 1.72, sz * 0.52), COP, r2=0.03, segs=8, bev=0.006)
        sph(A, 0.035, (sx * 0.88, 1.785, sz * 0.52), COP, (1, 1.4, 1), 10, 6)
# Furnace_Fire: dimensional coal heap, white-hot core, braided flame, back heat sheet
G = 'Furnace_Fire'
for i in range(46):
    x = R.uniform(-0.31, 0.31); z = R.uniform(0.25, 0.54); hgt = 0.075 * (1 - (x / 0.36) ** 2) * (1 - abs(z - 0.40) * 1.6)
    rr = R.uniform(0.026, 0.05); hot = abs(x) < 0.16 and R.random() < 0.45
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=rr)
    for v in bm.verts: v.co *= R.uniform(0.75, 1.2)
    bm.verts.ensure_lookup_table(); bm.normal_update()
    A.emit(bm, EMBER if hot else COAL, G, 0.25, None, grot(R.uniform(0, 3), R.uniform(0, 3), 0) @ Matrix.Diagonal((1, 0.7, 1)), g2b((x, 0.945 + hgt, z)))
for x, h, rr, z in ((-0.22, 0.22, 0.06, 0.38), (-0.11, 0.33, 0.08, 0.43), (0.0, 0.40, 0.09, 0.40), (0.1, 0.31, 0.08, 0.36),
                    (0.21, 0.24, 0.06, 0.43), (-0.04, 0.26, 0.06, 0.32), (0.06, 0.2, 0.05, 0.48)):
    for b, tw in ((-1, 0.2), (1, -0.16)):
        cyl(A, rr * 0.8, h, (x + b * 0.018, 0.99 + h / 2, z), FIRE, r2=0.003, segs=8,
            rot=(0.06, 0, tw + R.uniform(-0.08, 0.08)), group=G, tile=h, uvoff=(0.5, 0.5), axial_cuts=8)
box(A, (0.68, 0.40, 0.01), (0, 1.17, 0.225), FIRE, group=G, tile=0.42, uvoff=(0.5, 0.5))
A.build()
fire = bpy.data.objects['Furnace_Fire']; piv = g2b((0, 0.95, 0.40))           # pivot at coal bed for script scaling
fire.data.transform(Matrix.Translation(-piv)); fire.location = piv

# ================================================================ SIGN (1 x 1 x 0.08 centred; LetterField kept)
A = Asset('Sign'); ASSETS.append(A)
for (w, h, x, y) in ((1, 0.09, 0, 0.455), (1, 0.09, 0, -0.455), (0.09, 0.82, -0.455, 0), (0.09, 0.82, 0.455, 0)):
    box(A, (w, h, 0.08), (x, y, 0), OAKD, bev=0.02, seg=3)
box(A, (0.84, 0.84, 0.05), (0, 0, -0.005), OAK, bev=0)
box(A, (0.80, 0.80, 0.02), (0, 0, 0.025), SLATEF, bev=0.006, group='Sign_LetterField')
for (w, h, x, y) in ((0.82, 0.012, 0, 0.408), (0.82, 0.012, 0, -0.408), (0.012, 0.82, -0.408, 0), (0.012, 0.82, 0.408, 0)):
    box(A, (w, h, 0.012), (x, y, 0.042), COP, bev=0.004)                          # copper bead
for sx in (-1, 1):                                                                # forged iron scroll corners
    for sy in (-1, 1):
        cx, cy = sx * 0.40, sy * 0.40
        arc(A, (cx - sx * 0.06, cy - sy * 0.06), 0.085, 0, 2 * math.pi * 0.75, 9, 0.016, 0.012, IRONF, 'xy', 0.046)
        arc(A, (cx - sx * 0.06, cy - sy * 0.06), 0.045, 0, 2 * math.pi * 0.8, 6, 0.013, 0.012, IRONF, 'xy', 0.048)
        cyl(A, 0.028, 0.016, (cx, cy, 0.05), COP, axis='z', segs=12, bev=0.005)
        rivet(A, (cx, cy, 0.06), r=0.012, m=IRONF)
# copper anvil cartouche breaking the top rail + iron hanging eyes + copper drop
box(A, (0.30, 0.13, 0.03), (0, 0.50, 0.035), COP, bev=0.012, seg=2)
box(A, (0.16, 0.035, 0.012), (0, 0.525, 0.056), IRONF, bev=0.004)
box(A, (0.06, 0.04, 0.012), (0, 0.49, 0.056), IRONF, bev=0.004)
box(A, (0.12, 0.018, 0.012), (0, 0.463, 0.056), IRONF, bev=0.004)
sph(A, 0.012, (0.0, 0.552, 0.058), RUNE, (1, 1.3, 0.6), 8, 5)
for sx in (-1, 1):
    link(A, (sx * 0.36, 0.535, 0.0), (0, 1, 0), 0.0, IRONF, L=0.02, Rr=0.03, rw=0.008)
    box(A, (0.05, 0.05, 0.10), (sx * 0.36, 0.49, 0), IRONF, bev=0.01)
cyl(A, 0.05, 0.10, (0, -0.55, 0.0), COP, r2=0.004, segs=10, rot=(math.pi, 0, 0), bev=0.0)
sph(A, 0.035, (0, -0.505, 0), COP, segs=10, rings=6)
A.build()

# ------------------------------------------------------------ export
os.makedirs(OUT, exist_ok=True)
def select_tree(root):
    bpy.ops.object.select_all(action='DESELECT')
    def rec(o): o.select_set(True); [rec(c) for c in o.children]
    rec(root); bpy.context.view_layer.objects.active = root
for a in ASSETS:
    select_tree(a.root)
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, a.name.lower() + '.glb'), export_format='GLB', use_selection=True,
                                  export_yup=True, export_apply=True, export_cameras=False, export_lights=False)
    print('EXPORTED', a.name.lower())

if not os.environ.get('HEARTH_PREVIEW'): raise SystemExit
roots = {a.name: a.root for a in ASSETS}
roots['Furnace'].location = g2b((-2.3, 0, -0.6)); roots['Sign'].location = g2b((2.0, 1.4, -0.5)); roots['Sign'].scale = (0.8,) * 3
sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 3
try: sc.cycles.use_denoising = True
except Exception: pass
sc.render.resolution_x, sc.render.resolution_y = 880, 520
sc.view_settings.view_transform = 'AgX'
w = bpy.data.worlds.new('W'); w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (0.25, 0.27, 0.32, 1); sc.world = w
bpy.ops.mesh.primitive_plane_add(size=20); bpy.context.object.data.materials.append(FLAG)
for nm, p, e, c in (('Key', (2.5, 3.5, 4.0), 900, (1, 0.9, 0.8)), ('Fill', (-3, 2, 3), 300, (0.6, 0.7, 1.0)), ('Fire', (-2.3, 1.2, 0.4), 120, (1, 0.5, 0.15))):
    l = bpy.data.objects.new(nm, bpy.data.lights.new(nm, 'POINT')); l.data.energy = e; l.data.color = c; l.location = g2b(p); sc.collection.objects.link(l)
cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam')); sc.collection.objects.link(cam); sc.camera = cam
view = os.environ.get('HEARTH_PREVIEW')
p, tgt, lens = {'anvil': ((0.9, 1.55, 1.7), (0, 0.85, 0), 35)}.get(view, ((1.2, 2.2, 5.2), (-0.3, 1.0, -0.4), 30))
cam.location = g2b(p); cam.data.lens = lens; cam.rotation_euler = (g2b(tgt) - g2b(p)).to_track_quat('-Z', 'Y').to_euler()
sc.render.filepath = os.path.join(OUT, '_hearth_preview_%s.png' % view); bpy.ops.render.render(write_still=True)
print('PREVIEW DONE')
