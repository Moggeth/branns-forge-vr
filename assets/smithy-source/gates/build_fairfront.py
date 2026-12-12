# Bellworks Fair - carnival music-box proscenium backdrop.
# Deterministic Blender 4.5 script. Writes output/fairfront.glb + output/fairfront.json
# Authoring is done in Godot coordinates (x across, y up, +z toward viewer) and converted.
import bpy, bmesh, math, random, json, os
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "output")
os.makedirs(OUT, exist_ok=True)
GLB = os.path.join(OUT, "fairfront.glb")
JSN = os.path.join(OUT, "fairfront.json")
PI = math.pi
rng = random.Random(1213)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def G(x, y, z):  # Godot -> Blender (proper rotation, keeps winding)
    return (x, -z, y)


# ---------------------------------------------------------------- textures
def fbm(n, seed, base=4, octaves=5, persist=0.5):
    rs = np.random.RandomState(seed)
    out = np.zeros((n, n))
    amp, tot, f = 1.0, 0.0, base
    for _ in range(octaves):
        g = rs.rand(f + 1, f + 1)
        g[-1, :] = g[0, :]
        g[:, -1] = g[:, 0]
        x = np.linspace(0, f, n, endpoint=False)
        i0 = np.floor(x).astype(int)
        t = x - i0
        t = t * t * (3 - 2 * t)
        a = g[i0][:, i0]; b = g[i0][:, i0 + 1]; c = g[i0 + 1][:, i0]; d = g[i0 + 1][:, i0 + 1]
        ty = t[:, None]; tx = t[None, :]
        out += ((a * (1 - tx) + b * tx) * (1 - ty) + (c * (1 - tx) + d * tx) * ty) * amp
        tot += amp; amp *= persist; f *= 2
    return out / tot


def mkimg(name, rgb, nonc=False):
    n = rgb.shape[0]
    img = bpy.data.images.new(name, n, n, alpha=False)
    if nonc:
        img.colorspace_settings.name = "Non-Color"
    px = np.ones((n, n, 4), np.float32)
    px[..., :3] = np.clip(rgb, 0, 1)
    img.pixels.foreach_set(px.ravel())
    img.file_format = "PNG"
    img.pack()
    return img


def nrm(h, s):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * s
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * s
    n = np.dstack([-dx, -dy, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return n * 0.5 + 0.5


def lerpc(a, b, t):
    a = np.array(a); b = np.array(b)
    return a[None, None, :] * (1 - t[..., None]) + b[None, None, :] * t[..., None]


def sstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


N = 512
yy, xx = np.mgrid[0:N, 0:N] / N
# blue cloisonne enamel: diamond lattice of gold wires, glowing cells, sparkles
n1 = fbm(N, 11, 4, 6)
p = (xx + yy) * 2; q = (xx - yy) * 2
fp = p - np.floor(p); fq = q - np.floor(q)
dl = np.minimum(np.minimum(fp, 1 - fp), np.minimum(fq, 1 - fq))
cell = sstep(0.0, 0.22, dl)
blue = lerpc((0.03, 0.10, 0.48), (0.16, 0.42, 1.0), np.clip(cell * 0.75 + n1 * 0.5 - 0.1, 0, 1))
rs = np.random.RandomState(5)
spark = (rs.rand(N, N) > 0.9975).astype(float)
spark = np.maximum(spark, np.roll(spark, 1, 0) * 0.5)
blue += spark[..., None] * np.array([0.6, 0.7, 0.5])
wire = sstep(0.028, 0.012, dl)
blue = blue * (1 - wire[..., None]) + lerpc((0.75, 0.5, 0.15), (1.0, 0.85, 0.4), n1)[...] * wire[..., None]
IMG_BLUE = mkimg("T_BlueEnamel", blue)
IMG_BLUE_N = mkimg("T_BlueEnamel_N", nrm(wire * 1.0 + fbm(N, 12, 16, 4) * 0.15 - cell * 0.2, 3.0), True)

ng = fbm(N, 21, 8, 6)
gold = lerpc((0.55, 0.33, 0.08), (1.0, 0.80, 0.38), np.clip(ng * 1.4 - 0.2, 0, 1))
IMG_GOLD = mkimg("T_Gold", gold)
IMG_GOLD_N = mkimg("T_Gold_N", nrm(fbm(N, 22, 24, 4), 2.5), True)

nb = fbm(256, 31, 6, 5)
IMG_BRONZE = mkimg("T_Bronze", lerpc((0.28, 0.16, 0.06), (0.72, 0.48, 0.2), np.clip(nb * 1.5 - 0.25, 0, 1)))

nr = fbm(N, 41, 3, 6)
streak = fbm(N, 42, 16, 3)
red = lerpc((0.42, 0.02, 0.04), (0.80, 0.08, 0.10), np.clip(nr * 1.2 - 0.1 + streak * 0.2, 0, 1))
IMG_RED = mkimg("T_RedLacquer", red)

# canopy: red | ivory | raspberry | ivory stripes, fold shading, weave, gold pinstripe
u4 = xx * 4
k = np.floor(u4).astype(int) % 4
fr = u4 - np.floor(u4)
cols = np.array([(0.80, 0.06, 0.08), (0.97, 0.91, 0.76), (0.86, 0.12, 0.40), (0.97, 0.91, 0.76)])
can = cols[k]
fold = 0.68 + 0.32 * np.sin(PI * fr)
weave = 0.93 + 0.07 * (np.sin(xx * N * PI * 0.9) * np.sin(yy * N * PI * 0.9))
can = can * (fold * weave * (0.9 + 0.2 * fbm(N, 51, 4, 4)))[..., None]
pin = sstep(0.025, 0.008, np.minimum(fr, 1 - fr))
can = can * (1 - pin[..., None]) + np.array([1.0, 0.78, 0.3]) * pin[..., None]
IMG_CAN = mkimg("T_CanopyStripes", can)

ni = fbm(256, 61, 4, 5)
IMG_IVORY = mkimg("T_Ivory", lerpc((0.78, 0.68, 0.50), (0.98, 0.93, 0.80), np.clip(ni * 1.3 - 0.1, 0, 1)))

# damask teal back wall: gold star lattice
nd = fbm(N, 71, 4, 5)
dam = lerpc((0.02, 0.20, 0.25), (0.05, 0.38, 0.42), nd)
for cx, cy, r in [(0.25, 0.25, 0.11), (0.75, 0.75, 0.11), (0.75, 0.25, 0.06), (0.25, 0.75, 0.06)]:
    dx = xx - cx; dy = yy - cy
    ang = np.arctan2(dy, dx); rad = np.hypot(dx, dy)
    star = rad < r * (0.45 + 0.55 * np.abs(np.cos(ang * 4)) ** 3)
    dam[star] = np.array([0.95, 0.75, 0.32]) * (0.8 + 0.2 * nd[star][:, None])
dd = np.abs(((xx + yy) * 2) % 1 - 0.5)
dam[(dd < 0.006)] = (0.7, 0.55, 0.25)
dd2 = np.abs(((xx - yy) * 2) % 1 - 0.5)
dam[(dd2 < 0.006)] = (0.7, 0.55, 0.25)
IMG_DAM = mkimg("T_Damask", dam)

# banner: raspberry field, gold border, gold star medallion
nbn = fbm(N, 81, 4, 5)
ban = lerpc((0.62, 0.04, 0.20), (0.90, 0.14, 0.34), nbn)
bord = (xx < 0.08) | (xx > 0.92) | (yy > 0.93)
ban[bord] = (0.98, 0.78, 0.32)
inner = ((np.abs(xx - 0.12) < 0.012) | (np.abs(xx - 0.88) < 0.012)) & (yy < 0.9)
ban[inner] = (0.97, 0.9, 0.75)
dx = xx - 0.5; dy = yy - 0.62
ang = np.arctan2(dy, dx); rad = np.hypot(dx, dy)
ban[rad < 0.2] = (0.97, 0.90, 0.76)
starm = rad < 0.17 * (0.42 + 0.58 * np.abs(np.cos(ang * 2.5 + PI / 2)) ** 2)
ban[starm] = (1.0, 0.75, 0.25)
IMG_BAN = mkimg("T_Banner", ban)


# ---------------------------------------------------------------- materials
def mat(name, img=None, color=(1, 1, 1), metal=0.0, rough=0.5, nimg=None, nstr=1.0, emis=None, estr=1.0, emis_tex=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    tex = None
    if img:
        tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = img
        nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    else:
        b.inputs["Base Color"].default_value = (*color, 1)
    if nimg:
        t2 = nt.nodes.new("ShaderNodeTexImage"); t2.image = nimg
        nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = nstr
        nt.links.new(t2.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    if emis is not None:
        b.inputs["Emission Color"].default_value = (*emis, 1)
        b.inputs["Emission Strength"].default_value = estr
        if emis_tex and tex:
            nt.links.new(tex.outputs["Color"], b.inputs["Emission Color"])
    return m


M = {
    "blue": mat("M_BlueEnamel", IMG_BLUE, rough=0.18, nimg=IMG_BLUE_N, nstr=0.8, emis=(1, 1, 1), estr=0.35, emis_tex=True),
    "gold": mat("M_Gilt", IMG_GOLD, metal=1.0, rough=0.28, nimg=IMG_GOLD_N, nstr=0.5),
    "bronze": mat("M_GearBrass", IMG_BRONZE, metal=1.0, rough=0.38, nimg=IMG_GOLD_N, nstr=0.7),
    "red": mat("M_RedLacquer", IMG_RED, rough=0.16),
    "canopy": mat("M_CanopyStripes", IMG_CAN, rough=0.72),
    "ivory": mat("M_Ivory", IMG_IVORY, rough=0.45),
    "damask": mat("M_TealDamask", IMG_DAM, rough=0.55),
    "banner": mat("M_Banner", IMG_BAN, rough=0.65),
    "lamp": mat("M_MarqueeLamp", color=(1.0, 0.82, 0.5), rough=0.2, emis=(1.0, 0.78, 0.42), estr=3.0),
    "ruby": mat("M_Ruby", color=(0.75, 0.01, 0.06), rough=0.05, emis=(0.5, 0.0, 0.03), estr=0.6),
    "emerald": mat("M_Emerald", color=(0.02, 0.6, 0.35), rough=0.05, emis=(0.0, 0.3, 0.15), estr=0.6),
    "pearl": mat("M_PearlJewel", color=(0.85, 0.92, 1.0), rough=0.08, emis=(0.35, 0.5, 0.8), estr=0.7),
}

# ---------------------------------------------------------------- geometry helpers
class Geo:
    def __init__(self):
        self.v = []; self.f = []; self.uv = None

    def add(self, o, fn=None):
        b = len(self.v)
        self.v += [fn(p) if fn else p for p in o.v]
        self.f += [tuple(i + b for i in f) for f in o.f]
        return self

    def xf(self, fn):
        self.v = [fn(p) for p in self.v]
        return self


def T(dx=0, dy=0, dz=0, rz=0.0, s=1.0, ry=0.0, rx=0.0):
    cz, sz = math.cos(rz), math.sin(rz)
    cy, sy = math.cos(ry), math.sin(ry)
    cx, sx = math.cos(rx), math.sin(rx)
    def f(p):
        x, y, z = p[0] * s, p[1] * s, p[2] * s
        y, z = y * cx - z * sx, y * sx + z * cx
        x, z = x * cy + z * sy, -x * sy + z * cy
        x, y = x * cz - y * sz, x * sz + y * cz
        return (x + dx, y + dy, z + dz)
    return f


def lathe(prof, segs, flutes=0, fdepth=0.0, twist=0.0, phase=0.0):
    g = Geo()
    for pr in prof:
        r, y = pr[0], pr[1]
        fm = pr[2] if len(pr) > 2 else 0.0
        for i in range(segs):
            a = 2 * PI * i / segs + phase
            rr = r
            if flutes and fm:
                rr = r * (1 - fdepth * fm * (0.5 + 0.5 * math.cos(flutes * (a + twist * y))))
            g.v.append((rr * math.cos(a), y, rr * math.sin(a)))
    for j in range(len(prof) - 1):
        for i in range(segs):
            a = j * segs + i; b = j * segs + (i + 1) % segs
            g.f.append((a, a + segs, b + segs, b))
    return g


def ccw(P):
    n = len(P)
    ar = sum(P[i][0] * P[(i + 1) % n][1] - P[(i + 1) % n][0] * P[i][1] for i in range(n))
    return P if ar > 0 else P[::-1]


def inset(P, d):
    n = len(P); out = []
    for i in range(n):
        a, b, c = P[i - 1], P[i], P[(i + 1) % n]
        t1 = (b[0] - a[0], b[1] - a[1]); t2 = (c[0] - b[0], c[1] - b[1])
        l1 = math.hypot(*t1) or 1; l2 = math.hypot(*t2) or 1
        n1 = (-t1[1] / l1, t1[0] / l1); n2 = (-t2[1] / l2, t2[0] / l2)
        bx, by = n1[0] + n2[0], n1[1] + n2[1]
        bl = math.hypot(bx, by) or 1
        bx /= bl; by /= bl
        k = d / max(0.35, bx * n1[0] + by * n1[1])
        out.append((b[0] + bx * k, b[1] + by * k))
    return out


def pextrude(P, z0, z1, bev=0.01, apex=None, back=False):
    """bevelled extrusion of 2D polygon in XY; optional faceted apex (point at centre)"""
    P = ccw(P); n = len(P)
    g = Geo()
    Pi = inset(P, bev) if bev > 0 else P
    for pts, z in ((P, z0), (P, z1 - bev), (Pi, z1)):
        g.v += [(x, y, z) for x, y in pts]
    for k in range(2):
        for i in range(n):
            a = k * n + i; b = k * n + (i + 1) % n
            g.f.append((a, b, b + n, a + n))
    if apex is None:
        g.f.append(tuple(range(2 * n, 3 * n)))
    else:
        g.v.append((apex[0], apex[1], z1 + apex[2])); c = len(g.v) - 1
        for i in range(n):
            g.f.append((2 * n + i, 2 * n + (i + 1) % n, c))
    if back:
        g.f.append(tuple(reversed(range(0, n))))
    return g


def sweep(path, prof, closed_prof=True, scales=None):
    """path: list of (x,y,z) in a roughly XY plane; prof: list of (dn, dz)"""
    g = Geo(); n = len(path); m = len(prof)
    for i, p in enumerate(path):
        a = path[max(i - 1, 0)]; b = path[min(i + 1, n - 1)]
        tx, ty = b[0] - a[0], b[1] - a[1]
        l = math.hypot(tx, ty) or 1
        nx, ny = -ty / l, tx / l
        s = scales[i] if scales else 1.0
        for dn, dz in prof:
            g.v.append((p[0] + nx * dn * s, p[1] + ny * dn * s, p[2] + dz * s))
    mm = m if closed_prof else m - 1
    for i in range(n - 1):
        for j in range(mm):
            a = i * m + j; b = i * m + (j + 1) % m
            g.f.append((a, b, b + m, a + m))
    return g


def tube(r, k=6):
    return [(r * math.cos(2 * PI * i / k), r * math.sin(2 * PI * i / k)) for i in range(k)]


def gem(r, h, segs=8):
    g = Geo()
    g.v += [(r * math.cos(2 * PI * i / segs), r * math.sin(2 * PI * i / segs), 0) for i in range(segs)]
    g.v += [(0.55 * r * math.cos(2 * PI * (i + 0.5) / segs), 0.55 * r * math.sin(2 * PI * (i + 0.5) / segs), h) for i in range(segs)]
    g.v.append((0, 0, -h * 0.6))
    for i in range(segs):
        j = (i + 1) % segs
        g.f.append((i, j, segs + i)); g.f.append((j, segs + j, segs + i))
        g.f.append((j, i, 2 * segs))
    g.f.append(tuple(range(segs, 2 * segs)))
    return g


def star_pts(n, ro, ri, rot=PI / 2):
    return [((ro if i % 2 == 0 else ri) * math.cos(rot + PI * i / n), (ro if i % 2 == 0 else ri) * math.sin(rot + PI * i / n)) for i in range(2 * n)]


def bulb(r):
    return lathe([(0.0, -1.3 * r), (0.8 * r, -0.9 * r), (r, 0.1 * r), (0.6 * r, 0.75 * r), (0.0, 0.85 * r)], 6)


def socket(r):
    return lathe([(0.0, 0.7 * r), (1.0 * r, 0.9 * r), (0.6 * r, 1.6 * r), (0.0, 1.7 * r)], 6)


def gear(N, p, th, phase=0.0, spokes=5):
    rp = N * p / (2 * PI)
    rt, rr = rp + p * 0.32, rp - p * 0.36
    rin = rr - p * 0.55
    ap = 2 * PI / N
    outer, angs = [], []
    for k in range(N):
        a0 = k * ap + phase - ap * 0.3
        for fa, r in ((0.0, rr), (0.12, rt), (0.48, rt), (0.6, rr)):
            outer.append(r); angs.append(a0 + fa * ap)
    M_ = len(outer)
    g = Geo()
    bev = min(0.012, p * 0.15)
    rings = [(1.0, 0.0, 0.0), (1.0, th - bev, 0.0), (1.0, th, bev)]
    for _, z, b in rings:
        for r, a in zip(outer, angs):
            rr2 = r - b
            g.v.append((rr2 * math.cos(a), rr2 * math.sin(a), z))
    for k in range(2):
        for i in range(M_):
            a = k * M_ + i; b = k * M_ + (i + 1) % M_
            g.f.append((a, b, b + M_, a + M_))
    base = len(g.v)
    for z in (0.0, th):
        for a in angs:
            g.v.append((rin * math.cos(a), rin * math.sin(a), z))
    for i in range(M_):  # front ring face and inner wall
        j = (i + 1) % M_
        g.f.append((2 * M_ + i, 2 * M_ + j, base + M_ + j, base + M_ + i))
        g.f.append((base + j, base + i, base + M_ + i, base + M_ + j))
    hub = lathe([(0, th + 0.03), (rin * 0.22, th + 0.03), (rin * 0.3, th + 0.01), (rin * 0.3, -0.005), (0, -0.005)], 8)
    hub.xf(lambda q: (q[0], q[2], q[1]))
    g.add(hub)
    for s_ in range(spokes):
        a = phase + 2 * PI * s_ / spokes
        w = rin * 0.12
        rect = [(rin * 0.25, -w), (rin * 1.02, -w * 1.3), (rin * 1.02, w * 1.3), (rin * 0.25, w)]
        sp = pextrude(rect, th * 0.2, th * 0.85, bev=0.004)
        g.add(sp, T(rz=a))
    return g, rp


# ---------------------------------------------------------------- object creation
root = bpy.data.objects.new("Fairfront", None)
scene.collection.objects.link(root)
OBJS = []
MOVERS = []


def box_uv(me, piv, s):
    uvl = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        nx, ny, nz = poly.normal  # blender
        ax = max(range(3), key=lambda i: abs((nx, ny, nz)[i]))
        for li in poly.loop_indices:
            vx, vy, vz = me.vertices[me.loops[li].vertex_index].co
            bx, by, bz = vx + piv[0], vy + piv[1], vz + piv[2]
            if ax == 0:
                uv = (-by * s, bz * s)
            elif ax == 1:
                uv = (bx * s, bz * s)
            else:
                uv = (bx * s, by * s)
            uvl.data[li].uv = uv


def make(name, geo, mkey, pivot=(0, 0, 0), uvs=1.0, smooth=True, sharp=40, local=False):
    px, py, pz = pivot
    if local:
        verts = [G(x, y, z) for x, y, z in geo.v]
    else:
        verts = [G(x - px, y - py, z - pz) for x, y, z in geo.v]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], geo.f)
    me.validate(clean_customdata=False)
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
    bm.to_mesh(me); bm.free()
    piv = G(px, py, pz)
    if geo.uv is not None:
        uvl = me.uv_layers.new(name="UVMap")
        for li, lp in enumerate(me.loops):
            uvl.data[li].uv = geo.uv[lp.vertex_index]
    else:
        box_uv(me, piv, uvs)
    finish_shading(me, smooth, sharp)
    ob = bpy.data.objects.new(name, me)
    ob.location = piv
    ob.parent = root
    scene.collection.objects.link(ob)
    me.materials.append(M[mkey])
    OBJS.append(ob)
    return ob


def finish_shading(me, smooth, sharp):
    for pl in me.polygons:
        pl.use_smooth = smooth
    if smooth and sharp:
        bm = bmesh.new(); bm.from_mesh(me)
        lim = math.radians(sharp)
        for e in bm.edges:
            if len(e.link_faces) == 2 and e.calc_face_angle(0) > lim:
                e.smooth = False
        bm.to_mesh(me); bm.free()


def mover(ob, axis, kind, speed, amount=None):
    d = {"node": ob.name, "axis": axis, "kind": kind, "speed": round(speed, 4)}
    if amount is not None:
        d["amount"] = amount
    MOVERS.append(d)


# ---------------------------------------------------------------- layout constants
PX, PY0, SPRING, ATOP = 3.9, 0.42, 3.4, 4.45
ZB = -0.36  # blue panel plane


def arch_y(x):
    t = max(0.0, 1 - (x / PX) ** 2)
    return SPRING + (ATOP - SPRING) * math.sqrt(t)


def outline(step=0.25):
    pts = []
    ny = int((SPRING - PY0) / step)
    for i in range(ny):
        pts.append((-PX, PY0 + (SPRING - PY0) * i / ny))
    na = 48
    for i in range(na + 1):
        th = PI - PI * i / na
        pts.append((PX * math.cos(th), SPRING + (ATOP - SPRING) * math.sin(th)))
    for i in range(1, ny + 1):
        pts.append((PX, SPRING - (SPRING - PY0) * i / ny))
    return pts


OUT2 = outline()


def path_len_points(path, spacing, margin=0.2):
    L = [0.0]
    for i in range(1, len(path)):
        L.append(L[-1] + math.hypot(path[i][0] - path[i - 1][0], path[i][1] - path[i - 1][1]))
    res = []; s = margin
    while s < L[-1] - margin:
        for i in range(1, len(L)):
            if L[i] >= s:
                t = (s - L[i - 1]) / ((L[i] - L[i - 1]) or 1)
                a, b = path[i - 1], path[i]
                tx, ty = b[0] - a[0], b[1] - a[1]; l = math.hypot(tx, ty) or 1
                res.append((a[0] + tx * t, a[1] + ty * t, -ty / l, tx / l))
                break
        s += spacing
    return res


# ---------------------------------------------------------------- back wall + blue panel
g = Geo()
nxw, nyw = 8, 4
for j in range(nyw + 1):
    for i in range(nxw + 1):
        g.v.append((-6.2 + 12.4 * i / nxw, PY0 - 0.02 + (5.05 - PY0) * j / nyw, -0.392))
for j in range(nyw):
    for i in range(nxw):
        a = j * (nxw + 1) + i
        g.f.append((a, a + 1, a + nxw + 2, a + nxw + 1))
make("BackWall_Damask", g, "damask", uvs=1 / 1.6, smooth=False)

g = Geo()
cols_ = 48
for i in range(cols_ + 1):
    x = -PX - 0.04 + (2 * PX + 0.08) * i / cols_
    top = arch_y(max(-PX, min(PX, x))) + 0.04
    for j in range(5):
        y = PY0 + (top - PY0) * j / 4
        dome = 0.04 * (1 - (x / PX) ** 2) * math.sin(PI * j / 4)
        g.v.append((x, y, ZB + dome))
for i in range(cols_):
    for j in range(4):
        a = i * 5 + j
        g.f.append((a, a + 5, a + 6, a + 1))
make("BluePanel_Enamel", g, "blue", uvs=1 / 1.6)

# lattice jewels on blue panel (at enamel wire crossings: x=0.4(a+b), y=0.4(a-b))
staff_c = lambda x: 2.45 + 0.32 * math.sin(0.85 * x + 0.4)
jg, jg2 = Geo(), Geo()
for i in range(-10, 11):
    for j in range(1, 12):
        if (i + j) % 2:
            continue
        x, y = 0.4 * i, 0.4 * j
        if abs(x) > PX - 0.25 or y < PY0 + 0.15 or y > arch_y(x) - 0.22:
            continue
        if abs(y - staff_c(x)) < 0.42:
            continue
        if abs(x) > 2.75 and y < 1.75:
            continue
        gm = gem(0.035, 0.02, 6)
        (jg if (i // 2 + j) % 3 else jg2).add(gm, T(x, y, ZB + 0.04 * (1 - (x / PX) ** 2) * 0.8 + 0.004))
make("PanelJewels_Pearl", jg, "pearl", smooth=False)
make("PanelJewels_Ruby", jg2, "ruby", smooth=False)

# ---------------------------------------------------------------- arch mouldings
ogee = [(-0.05, 0.0), (-0.05, 0.035), (-0.02, 0.06), (0.02, 0.07), (0.06, 0.1), (0.1, 0.1), (0.13, 0.07), (0.16, 0.05), (0.16, 0.0)]
ogee_c = ogee + [(0.16, -0.02), (-0.05, -0.02)]
pth = [(x, y, ZB + 0.01) for x, y in OUT2]
make("Arch_GiltMoulding", sweep(pth, ogee_c), "gold", sharp=50)
band = [(0.16, 0.0), (0.16, 0.06), (0.18, 0.085), (0.36, 0.085), (0.38, 0.06), (0.38, 0.0)]
make("Arch_LacquerBand", sweep(pth, band + [(0.38, -0.02), (0.16, -0.02)]), "red", sharp=50)
bead = sweep([(x, y, ZB + 0.11) for x, y in OUT2], [(0.4 + 0.022 * math.cos(a), 0.022 * math.sin(a)) for a in [2 * PI * i / 5 for i in range(5)]])
make("Arch_GiltBead", bead, "gold")

lampg, sockg, rubyg, emg = Geo(), Geo(), Geo(), Geo()
for idx, (x, y, nx_, ny_) in enumerate(path_len_points(OUT2, 0.42, 0.15)):
    lx, ly = x + nx_ * 0.27, y + ny_ * 0.27
    lampg.add(bulb(0.045), lambda q, lx=lx, ly=ly: (q[0] + lx, q[2] + ly, q[1] + ZB + 0.13))
    sockg.add(socket(0.045), lambda q, lx=lx, ly=ly: (q[0] + lx, -q[2] + ly, -q[1] + ZB + 0.175))
for idx, (x, y, nx_, ny_) in enumerate(path_len_points(OUT2, 0.3, 0.1)):
    gx, gy = x + nx_ * 0.06, y + ny_ * 0.06
    (rubyg if idx % 2 else emg).add(gem(0.026, 0.018, 6), T(gx, gy, ZB + 0.11))

# ---------------------------------------------------------------- musical staff, notes, stars
staffg = Geo()
for i in range(5):
    pts = []
    for k in range(47):
        x = -3.45 + 6.9 * k / 46
        pts.append((x, staff_c(x) + (i - 2) * 0.085, ZB + 0.06))
    staffg.add(sweep(pts, tube(0.011, 4)))
# bar lines
for bx in (-3.45, -1.6, 0.3, 2.0, 3.45):
    c = staff_c(bx)
    staffg.add(pextrude([(-0.012, -0.19), (0.012, -0.19), (0.012, 0.19), (-0.012, 0.19)], 0, 0.02, 0.004), T(bx, c, ZB + 0.05))
make("Staff_GiltLines", staffg, "gold")

noteg = Geo()
oval = [(0.06 * math.cos(2 * PI * i / 14), 0.042 * math.sin(2 * PI * i / 14)) for i in range(14)]
xs = [-3.05, -2.7, -2.25, -1.2, -0.85, -0.45, 0.75, 1.1, 1.55, 2.45, 2.8, 3.15]
steps = [0, 2, 4, 1, 3, 5, -1, 2, 6, 3, 1, 4]
stem_tops = []
for x, st in zip(xs, steps):
    y = staff_c(x) + (st - 4) * 0.0425
    noteg.add(pextrude(oval, 0, 0.035, 0.012, apex=(0, 0, 0.012)), T(x, y, ZB + 0.05, rz=0.4))
    sx = x + 0.052
    noteg.add(pextrude([(-0.011, 0), (0.011, 0), (0.011, 0.3), (-0.011, 0.3)], 0, 0.022, 0.005), T(sx, y, ZB + 0.05))
    stem_tops.append((sx, y + 0.3))
for a, b in ((0, 1), (3, 4), (6, 7), (9, 10)):
    (x1, y1), (x2, y2) = stem_tops[a], stem_tops[b]
    noteg.add(pextrude([(x1 - 0.011, y1 - 0.05), (x2 + 0.011, y2 - 0.05), (x2 + 0.011, y2), (x1 - 0.011, y1)], 0, 0.03, 0.008), T(0, 0, ZB + 0.05))
for i in (2, 5, 8, 11):  # flags
    x, y = stem_tops[i]
    flag = [(x, y), (x + 0.02, y - 0.02), (x + 0.1, y - 0.12), (x + 0.08, y - 0.2), (x + 0.06, y - 0.12), (x, y - 0.08)]
    noteg.add(pextrude(flag, 0, 0.022, 0.006), T(0, 0, ZB + 0.05))
make("Staff_GiltNotes", noteg, "gold", sharp=35)

# stars: static scatter + rotating feature stars
placed = []
def free(x, y, r):
    if abs(x) > PX - 0.3 - r or y < PY0 + 0.25 + r or y > arch_y(x) - 0.25 - r:
        return False
    if abs(y - staff_c(x)) < 0.34 + r:
        return False
    if abs(x) > 2.7 and y < 1.75:
        return False
    return all(math.hypot(x - a, y - b) > r + c + 0.08 for a, b, c in placed)

feature = [(-1.9, 3.55, 0.2), (0.0, 3.75, 0.26), (1.9, 3.55, 0.2), (-1.2, 1.25, 0.18), (1.2, 1.25, 0.18), (0.0, 0.95, 0.15)]
for i, (x, y, r) in enumerate(feature):
    placed.append((x, y, r))
    sg = pextrude(star_pts(5, r, r * 0.45), 0, 0.03, 0.008, apex=(0, 0, r * 0.25))
    sg.add(gem(r * 0.22, r * 0.12, 8), T(0, 0, 0.03 + r * 0.2))
    ob = make("Star_Spin_%d" % i, sg, "gold", pivot=(x, y, ZB + 0.06), sharp=30, local=True)
    mover(ob, [0, 0, 1], "turn", (0.35 + 0.1 * i) * (1 if i % 2 else -1))
stg = Geo(); tries = 0
while tries < 1500 and len(placed) < 42:
    tries += 1
    x = rng.uniform(-PX, PX); y = rng.uniform(PY0, ATOP); r = rng.uniform(0.045, 0.11)
    if free(x, y, r):
        placed.append((x, y, r))
        n = 5 if rng.random() < 0.7 else 4
        stg.add(pextrude(star_pts(n, r, r * (0.45 if n == 5 else 0.35), rng.uniform(0, PI)), 0, 0.02, 0.006, apex=(0, 0, r * 0.3)), T(x, y, ZB + 0.045))
make("Stars_Gilt", stg, "gold", sharp=30)

# ---------------------------------------------------------------- gears
GEAR_P = 0.075
def gear_train(prefix, specs, z0, th, w0, mkey="bronze"):
    """specs: list of (N, angle_from_prev or None, x,y for first)"""
    prev = None; out = []
    for idx, sp in enumerate(specs):
        Nn = sp[0]
        rp = Nn * GEAR_P / (2 * PI)
        if prev is None:
            cx, cy = sp[2], sp[3]; phase = 0.0; w = w0; frac = 0.0
        else:
            pN, pcx, pcy, prp, pphase, pw = prev
            alpha = sp[1]
            cx = pcx + (prp + rp) * math.cos(alpha); cy = pcy + (prp + rp) * math.sin(alpha)
            f1 = ((alpha - pphase) * pN / (2 * PI)) % 1.0
            phase = alpha + PI - (0.5 - f1) * 2 * PI / Nn
            w = -pw * pN / Nn
        gg, _ = gear(Nn, GEAR_P, th, phase, spokes=5 if Nn > 14 else 4)
        ob = make("%s_%d" % (prefix, idx), gg, mkey, pivot=(cx, cy, z0), uvs=2.0, sharp=35, local=True)
        mover(ob, [0, 0, 1], "turn", w)
        prev = (Nn, cx, cy, rp, phase, w)
        out.append((cx, cy, rp))
    return out

gear_train("Gear_CornerL", [(28, None, -3.3, 0.95), (16, math.radians(62)), (12, math.radians(150))], ZB + 0.015, 0.035, 0.3)
gear_train("Gear_CornerR", [(28, None, 3.3, 0.95), (16, math.radians(118)), (12, math.radians(30))], ZB + 0.015, 0.035, -0.3)
gear_train("Gear_SpandrelL", [(18, None, -3.75, 4.32), (12, math.radians(20))], -0.385, 0.03, 0.45, "gold")
gear_train("Gear_SpandrelR", [(18, None, 3.75, 4.32), (12, math.radians(160))], -0.385, 0.03, -0.45, "gold")
GEAR_P = 0.05
gear_train("Gear_Stage", [(14, None, -0.9, 0.21), (10, 0.0), (14, 0.0), (10, 0.0), (14, 0.0)], 0.47, 0.03, 0.5)

# ---------------------------------------------------------------- stage / plinth
prof = [(-0.38, 0.0), (0.5, 0.0), (0.5, 0.05), (0.45, 0.075), (0.45, 0.345), (0.52, 0.37), (0.52, 0.42), (-0.38, 0.42)]
st = pextrude(prof, -6.2, 6.2, bev=0.0, back=True)
st.xf(lambda q: (-q[2], q[1], q[0]))
make("Stage_Lacquer", st, "red", uvs=1.0, smooth=False)
# merge stage panels into single objects
ivp, gfr = Geo(), Geo()
for sx in (-1, 1):
    for cx in (2.15, 3.55, 4.95):
        ivp.add(pextrude([(-0.55, 0.11), (0.55, 0.11), (0.55, 0.31), (-0.55, 0.31)], 0.45, 0.47, 0.012), T(sx * cx))
        gfr.add(sweep([(sx * cx + x, y, 0.475) for x, y in [(-0.58, 0.09), (0.58, 0.09), (0.58, 0.33), (-0.58, 0.33), (-0.58, 0.09)]], tube(0.014, 5)))
        gfr.add(pextrude(star_pts(4, 0.08, 0.025), 0, 0.02, 0.005, apex=(0, 0, 0.02)), T(sx * cx, 0.21, 0.47))
        (rubyg if cx != 3.55 else emg).add(gem(0.03, 0.02, 8), T(sx * cx, 0.21, 0.495))
gfr.add(sweep([(x, 0.42, 0.5) for x in np.linspace(-6.2, 6.2, 3)], tube(0.02, 6)))
gfr.add(sweep([(x, 0.05, 0.5) for x in np.linspace(-6.2, 6.2, 3)], tube(0.018, 6)))
gfr.add(sweep([(x, 0.21, 0.455) for x in (-1.35, -1.35 + 0.001, 1.35)], [(0, 0.0), (0.16, 0.0), (0.16, 0.012), (-0.16, 0.012), (-0.16, 0.0)]))
make("Stage_IvoryPanels", ivp, "ivory", uvs=1.5)
make("Stage_GiltTrim", gfr, "gold")
for x in np.linspace(-6.0, 6.0, 17):
    if abs(x) < 1.5:
        continue
    lampg.add(bulb(0.035), lambda q, x=x: (q[0] + x, q[1] + 0.47 + 0.045, q[2] + 0.46))
    sockg.add(socket(0.035), lambda q, x=x: (q[0] + x, -q[1] + 0.47 + 0.06, q[2] + 0.46))

# ---------------------------------------------------------------- posts
def post(x, z, r, top, tag):
    shaft = [(0, 0.78)]
    ny = 18
    for j in range(ny + 1):
        y = 0.8 + (top - 0.8) * j / ny
        ent = 1 + 0.08 * math.sin(PI * j / ny)
        shaft.append((r * ent, y, 1.0))
    shaft.append((0, top))
    sh = lathe(shaft, 16, flutes=8, fdepth=0.16, twist=1.4)
    ob = make("Post_%s_Lacquer" % tag, sh.xf(T(x, 0, z)), "red", smooth=True, sharp=0)
    gl = Geo()
    gl.add(lathe([(0, PY0), (r * 1.55, PY0), (r * 1.55, PY0 + 0.1), (r * 1.35, PY0 + 0.13), (r * 1.45, PY0 + 0.19), (r * 1.15, PY0 + 0.26), (r * 1.25, PY0 + 0.32), (r * 1.0, 0.8), (0, 0.8)], 4, phase=PI / 4), T(x, 0, z))
    gl.add(lathe([(0, PY0 + 0.1), (r * 1.4, PY0 + 0.1), (r * 1.5, 0.6), (r * 1.25, 0.66), (r * 1.18, 0.72), (r * 1.05, 0.82), (0, 0.82)], 14), T(x, 0, z))
    for by in np.linspace(0.8, top, 5)[1:-1]:
        gl.add(lathe([(0, by - 0.04), (r * 1.12, by - 0.04), (r * 1.22, by), (r * 1.12, by + 0.04), (0, by + 0.04)], 14), T(x, 0, z))
    cap = [(0, top - 0.04), (r * 1.15, top - 0.04), (r * 1.3, top), (r * 1.05, top + 0.06), (r * 1.2, top + 0.14), (r * 1.6, top + 0.3), (r * 1.75, top + 0.36), (r * 1.5, top + 0.42), (r * 1.6, top + 0.5), (0, top + 0.5)]
    gl.add(lathe(cap, 14), T(x, 0, z))
    make("Post_%s_Gilt" % tag, gl, "gold", sharp=50)

post(-4.15, 0.0, 0.135, 4.3, "InL")
post(4.15, 0.0, 0.135, 4.3, "InR")
post(-6.0, 0.15, 0.115, 4.3, "OutL")
post(6.0, 0.15, 0.115, 4.3, "OutR")

# ---------------------------------------------------------------- rococo C-scrolls
def cscroll(cx, cy, z, size, mirror, rot, turns=1.6, tail=0.9):
    pts, sc = [], []
    nn = 30
    for i in range(nn):
        t = i / (nn - 1)
        ang = turns * 2 * PI * t
        rad = size * math.exp(-1.25 * ang / PI) if True else 0
        x = rad * math.cos(ang); y = rad * math.sin(ang)
        pts.append((x, y)); sc.append(1.0 - 0.75 * t)
    # leading tail
    tl = [(size + tail * size * (1 - i / 8), -tail * size * 0.9 * (1 - i / 8) ** 1.5) for i in range(8)]
    pts = tl + pts; sc = [1.0] * 8 + sc
    out = []
    for x, y in pts:
        x *= mirror
        c, s = math.cos(rot), math.sin(rot)
        out.append((cx + x * c - y * s, cy + x * s + y * c, z))
    return sweep(out, [(0.032 * math.cos(2 * PI * i / 5), 0.032 * math.sin(2 * PI * i / 5)) for i in range(5)], scales=sc)

scg = Geo()
for m_ in (-1, 1):
    scg.add(cscroll(m_ * 3.95, 3.75, -0.12, 0.2, -m_, m_ * 0.4))
    scg.add(cscroll(m_ * 0.75, 5.62, 0.16, 0.16, m_, 0.0))
    scg.add(cscroll(m_ * 1.05, 5.5, 0.16, 0.11, -m_, PI))
make("Rococo_Scrolls", scg, "gold")

# ---------------------------------------------------------------- canopy tiers
def canopy(name, X, yf, zf, yb, zb, w, valdrop, valscal, uvscale=1.0):
    g = Geo(); cols = int(round(2 * X / w)) * 3
    rows = 5
    for j in range(rows + 1):
        s = j / rows
        for i in range(cols + 1):
            x = -X + 2 * X * i / cols
            pleat = abs(math.sin(PI * (x + X) / w))
            y = yf + (yb - yf) * (1 - (1 - s) ** 1.7) + 0.035 * pleat * (1 - 0.6 * s)
            z = zf + (zb - zf) * s
            g.v.append((x, y, z))
    for j in range(rows):
        for i in range(cols):
            a = j * (cols + 1) + i
            g.f.append((a, a + 1, a + cols + 2, a + cols + 1))
    make(name + "_Roof", g, "canopy", uvs=uvscale)
    # valance with deep scallops
    v = Geo(); vrows = 4; trim = []; tips = []
    ws = 2 * w
    for j in range(vrows + 1):
        s = j / vrows
        for i in range(cols + 1):
            x = -X + 2 * X * i / cols
            t = ((x + X) / ws) % 1.0
            bot = yf - valdrop - valscal * math.sqrt(max(0.0, math.sin(PI * t)))
            y = yf + 0.02 + (bot - yf - 0.02) * s
            z = zf + 0.03 * abs(math.sin(PI * (x + X) / w)) + 0.01 * s
            v.v.append((x, y, z))
            if j == vrows:
                trim.append((x, bot - 0.012, z + 0.012))
    for j in range(vrows):
        for i in range(cols):
            a = j * (cols + 1) + i
            v.f.append((a, a + cols + 1, a + cols + 2, a + 1))
    make(name + "_Valance", v, "canopy", uvs=uvscale)
    tg = sweep(trim[::2] + ([trim[-1]] if len(trim) % 2 == 0 else []), tube(0.018, 5))
    tg.add(sweep([(x, yf + 0.02, zf + 0.04) for x in np.linspace(-X, X, 3)], [(0.035, 0), (0.035, 0.03), (0.0, 0.05), (-0.035, 0.03), (-0.035, 0)]))
    nsc = int(round(2 * X / ws))
    for k in range(nsc):
        x = -X + ws * (k + 0.5)
        tips.append((x, yf - valdrop - valscal - 0.02, zf + 0.04))
        cx = -X + ws * k
        if k > 0:
            tg.add(lathe([(0, 0.0), (0.025, 0.02), (0.03, 0.06), (0.0, 0.09)], 6), T(cx, yf - valdrop - 0.09, zf + 0.04))
    make(name + "_GiltTrim", tg, "gold")
    return tips

tips1 = canopy("Canopy_Tier1", 6.22, 5.0, 0.48, 5.45, 0.0, 0.25, 0.1, 0.26)
for x, y, z in tips1:
    lampg.add(bulb(0.04), lambda q, x=x, y=y, z=z: (q[0] + x, q[1] + y - 0.05, q[2] + z))
    sockg.add(socket(0.04), lambda q, x=x, y=y, z=z: (q[0] + x, -q[1] + y - 0.05 + 0.04, q[2] + z))
tips2 = canopy("Canopy_Tier2", 4.9, 5.48, 0.06, 5.86, -0.36, 0.25, 0.06, 0.16)
for x, y, z in tips2:
    rubyg.add(gem(0.025, 0.018, 6), T(x, y + 0.04, z + 0.01))
# ridge crest moulding
ridge = sweep([(x, 5.87, -0.36) for x in np.linspace(-4.95, 4.95, 3)], [(0.0, -0.03), (0.05, -0.03), (0.06, 0.02), (0.0, 0.06), (-0.05, 0.02)])
for x in np.linspace(-4.5, 4.5, 10):
    ridge.add(lathe([(0, 0), (0.03, 0.01), (0.045, 0.05), (0.02, 0.09), (0, 0.12)], 6), T(x, 5.86, -0.36))
make("Canopy_Ridge", ridge, "gold")

# crest sunburst medallion (turning)
cg = pextrude(star_pts(14, 0.4, 0.22), 0, 0.03, 0.01, apex=(0, 0, 0.06))
cg.add(pextrude(star_pts(7, 0.22, 0.14, 0.2), 0, 0.03, 0.008), T(0, 0, 0.05))
ob = make("Crest_Sunburst", cg, "gold", pivot=(0, 5.55, 0.12), sharp=30, local=True)
mover(ob, [0, 0, 1], "turn", 0.25)
make("Crest_Jewel", gem(0.1, 0.06, 10), "ruby", pivot=(0, 5.55, 0.22), smooth=False, local=True)

# ---------------------------------------------------------------- horses (metaball sculpt)
CH = {
    "body": [(-0.38, 1.18, 0, 0.25), (-0.18, 1.33, 0, 0.27), (0.04, 1.5, 0, 0.27), (0.24, 1.68, 0, 0.26)],
    "neck": [(0.3, 1.82, 0, 0.19), (0.4, 2.02, 0, 0.15), (0.48, 2.2, 0, 0.13)],
    "head": [(0.53, 2.3, 0, 0.12), (0.66, 2.29, 0, 0.1), (0.78, 2.22, 0, 0.085)],
    "earA": [(0.5, 2.4, 0.05, 0.04), (0.5, 2.5, 0.05, 0.03)],
    "earB": [(0.5, 2.4, -0.05, 0.04), (0.5, 2.5, -0.05, 0.03)],
    "mane": [(0.22, 1.95, 0, 0.08), (0.31, 2.14, 0, 0.08), (0.4, 2.33, 0, 0.07)],
    "hindA": [(-0.4, 1.05, 0.1, 0.16), (-0.32, 0.75, 0.1, 0.09), (-0.38, 0.45, 0.1, 0.065), (-0.32, 0.15, 0.1, 0.06), (-0.28, 0.04, 0.1, 0.07)],
    "hindB": [(-0.46, 1.05, -0.1, 0.16), (-0.4, 0.75, -0.1, 0.09), (-0.46, 0.45, -0.1, 0.065), (-0.42, 0.15, -0.1, 0.06), (-0.38, 0.04, -0.1, 0.07)],
    "foreA": [(0.3, 1.55, 0.1, 0.1), (0.48, 1.45, 0.1, 0.075), (0.62, 1.38, 0.1, 0.065), (0.6, 1.18, 0.1, 0.06), (0.64, 1.08, 0.1, 0.065)],
    "foreB": [(0.28, 1.62, -0.1, 0.1), (0.5, 1.64, -0.1, 0.075), (0.68, 1.6, -0.1, 0.065), (0.74, 1.42, -0.1, 0.06), (0.78, 1.33, -0.1, 0.065)],
    "tail": [(-0.56, 1.25, 0, 0.09), (-0.72, 1.05, 0, 0.085), (-0.8, 0.8, 0, 0.075), (-0.76, 0.55, 0, 0.055)],
}

def horse(name, cx, base_y, cz, facing, s=0.88):
    mb = bpy.data.metaballs.new(name + "MB")
    mb.resolution = 0.035; mb.render_resolution = 0.035; mb.threshold = 0.6
    hoof = (cx + facing * s * -0.33, base_y, cz)
    for chain in CH.values():
        for (a, b) in zip(chain[:-1], chain[1:]):
            d = math.dist(a[:3], b[:3]); n = max(1, int(d / 0.05))
            for k in range(n):
                t = k / n
                u = a[0] + (b[0] - a[0]) * t; v = a[1] + (b[1] - a[1]) * t; w = a[2] + (b[2] - a[2]) * t
                r = a[3] + (b[3] - a[3]) * t
                el = mb.elements.new(); el.type = "BALL"
                el.co = G(cx + facing * s * u - hoof[0], base_y + s * v - hoof[1], cz + s * w - hoof[2])
                el.radius = r * s * 1.75
        if len(chain) == 1:
            pass
        last = chain[-1]
        el = mb.elements.new(); el.type = "BALL"
        el.co = G(cx + facing * s * last[0] - hoof[0], base_y + s * last[1] - hoof[1], cz + s * last[2] - hoof[2])
        el.radius = last[3] * s * 1.75
    ob = bpy.data.objects.new(name + "MBObj", mb)
    scene.collection.objects.link(ob)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob); bpy.data.metaballs.remove(mb)
    tmp = bpy.data.objects.new(name, me); scene.collection.objects.link(tmp)
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    dec = tmp.modifiers.new("dec", "DECIMATE"); dec.ratio = min(1.0, 2200.0 / max(1, tris))
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me2 = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp); bpy.data.meshes.remove(me)
    me2.name = name
    box_uv(me2, G(*hoof), 1.5)
    finish_shading(me2, True, 0)
    ob = bpy.data.objects.new(name, me2); ob.location = G(*hoof); ob.parent = root
    scene.collection.objects.link(ob); me2.materials.append(M["gold"]); OBJS.append(ob)
    # saddle blanket, bridle jewels and plume belong to horse node (move with it)
    return ob, hoof

for side, cx, f in (("L", -5.08, 1), ("R", 5.08, -1)):
    py = PY0 + 0.3
    hob, hoof = horse("Horse_" + side, cx, py, 0.12, f)
    mover(hob, [0, 0, 1], "swing", 0.9 if side == "L" else 1.05, amount=0.045)
    s = 0.88
    sad = pextrude([(-0.17, -0.05), (0.17, -0.05), (0.2, 0.06), (0.0, 0.1), (-0.2, 0.06)], -0.27, 0.27, 0.03)
    sad.xf(T(cx + f * s * 0.02, py + s * 1.62, 0.12, rz=math.radians(40) * f))
    sob = make("Horse_%s_Saddle" % side, sad, "red", pivot=hoof, sharp=45)
    sob.parent = hob; sob.location = (0, 0, 0)
    pl = Geo()
    px_, py_ = cx + f * s * 0.5, py + s * 2.45 + 0.04
    pl.add(pextrude(star_pts(6, 0.09, 0.04), 0, 0.02, 0.006, apex=(0, 0, 0.03)), T(px_, py_, 0.24))
    pl.add(pextrude(star_pts(6, 0.09, 0.04), 0, 0.02, 0.006, apex=(0, 0, 0.03)), T(px_, py_, 0.0, ry=PI))
    pob = make("Horse_%s_Plume" % side, pl, "ruby", pivot=hoof, smooth=False)
    pob.parent = hob; pob.location = (0, 0, 0)
    # pedestal & barley-twist pole (static)
    pg = lathe([(0, PY0), (0.42, PY0), (0.42, PY0 + 0.2), (0.36, PY0 + 0.24), (0.36, PY0 + 0.3), (0, PY0 + 0.3)], 4, phase=PI / 4)
    make("Horse_%s_Pedestal" % side, pg.xf(T(cx, 0, 0.12, s=1.0)), "red", smooth=False)
    pp = Geo()
    pp.add(lathe([(0, PY0 + 0.29), (0.46, PY0 + 0.29), (0.46, PY0 + 0.31), (0.4, PY0 + 0.33), (0, PY0 + 0.33)], 4, phase=PI / 4), T(cx, 0, 0.12))
    polx = cx + f * s * -0.06
    pole = [(0, py)] + [(0.032, py + (4.95 - py) * j / 24, 1.0) for j in range(25)] + [(0, 4.95)]
    pp.add(lathe(pole, 8, flutes=3, fdepth=0.45, twist=5.0), T(polx, 0, 0.12))
    pp.add(lathe([(0, 4.5), (0.06, 4.5), (0.08, 4.58), (0.05, 4.66), (0, 4.7)], 8), T(polx, 0, 0.12))
    make("Horse_%s_PoleGilt" % side, pp, "gold", sharp=50)

# ---------------------------------------------------------------- victory banners
def banner_geo(w, h, fork, nx=6, ny=8, wave=0.025):
    g = Geo(); uv = []
    for j in range(ny + 1):
        t = j / ny
        for i in range(nx + 1):
            s = i / nx
            yb = -h + fork * (1 - abs(2 * s - 1)) if True else -h
            y = yb * t if j else 0.0
            y = -h * t if t < 0.75 else (-h * 0.75 + (yb + h * 0.75) * (t - 0.75) / 0.25)
            x = -w / 2 + w * s
            z = wave * math.sin(s * PI * 2.2 + t * 1.5) * min(1.0, t * 3)
            g.v.append((x, y, z)); uv.append((s, 1 - t))
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i
            g.f.append((a, a + nx + 1, a + nx + 2, a + 1))
    g.uv = uv
    return g

for side, x in (("L", -4.15), ("R", 4.15)):
    bg = banner_geo(0.46, 1.35, 0.32)
    ob = make("Banner_%s" % side, bg, "banner", pivot=(0, 0, 0))
    ob.location = G(x, 4.12, 0.2)
    mover(ob, [0, 0, 1], "swing", 1.2 if side == "L" else 1.35, amount=0.06)
    rod = Geo()
    rod.add(sweep([(x - 0.3, 4.14, 0.2), (x, 4.14, 0.2), (x + 0.3, 4.14, 0.2)], tube(0.016, 6)))
    for e in (-1, 1):
        rod.add(lathe([(0, -0.05), (0.035, -0.03), (0.04, 0.0), (0.0, 0.05)], 6), lambda q, e=e: (q[1] * e + x + e * 0.32, q[0] + 4.14, q[2] + 0.2))
    make("Banner_%s_Rod" % side, rod, "gold")

for side, x, d in (("L1", -5.15, -1), ("L2", -3.0, -1), ("R1", 5.15, 1), ("R2", 3.0, 1)):
    zf = 0.22
    pole = lathe([(0, 5.25), (0.022, 5.25), (0.02, 5.9), (0, 5.9)], 6)
    pole.add(lathe([(0, 5.88), (0.03, 5.9), (0.045, 5.94), (0.02, 5.985), (0, 5.99)], 8))
    make("Flagpole_%s" % side, pole.xf(T(x, 0, zf)), "gold")
    fg = banner_geo(0.3, 0.46, 0.16, 5, 6, 0.03)
    fg.xf(lambda q: (-q[1] * d, q[0], q[2]))  # flag extends sideways from pole
    ob = make("Flag_%s" % side, fg, "banner")
    ob.location = G(x, 5.73, zf)
    for vtx in ob.data.vertices:
        pass
    mover(ob, [0, 1, 0], "swing", 1.4 + 0.12 * (len(MOVERS) % 3), amount=0.28)

# ---------------------------------------------------------------- bunting under the arch
bun, buns = Geo(), Geo()
bun.uv = []
pts = []
for i in range(25):
    t = i / 24
    x = -3.0 + 6.0 * t
    pts.append((x, 4.12 - 0.28 * math.sin(PI * t), 0.02))
buns.add(sweep(pts, tube(0.008, 4)))
for i in range(23):
    t = (i + 0.5) / 23
    x = -2.95 + 5.9 * t
    y = 4.12 - 0.28 * math.sin(PI * t)
    b = len(bun.v)
    uc = ((i % 4) + 0.5) / 4
    bun.v += [(x - 0.1, y, 0.02), (x + 0.1, y, 0.02), (x, y - 0.24, 0.035)]
    bun.uv += [(uc, 0.9), (uc + 0.01, 0.9), (uc, 0.2)]
    bun.f.append((b, b + 2, b + 1))
make("Bunting_Pennants", bun, "canopy", smooth=False)
make("Bunting_Cord", buns, "gold")

# ---------------------------------------------------------------- gathered lamps & jewels
make("Marquee_Lamps", lampg, "lamp", sharp=0)
make("Marquee_Sockets", sockg, "gold")
make("Jewels_Ruby", rubyg, "ruby", smooth=False)
make("Jewels_Emerald", emg, "emerald", smooth=False)

# ---------------------------------------------------------------- report & export
bpy.context.view_layer.update()
tris = 0
bbmin = [1e9] * 3; bbmax = [-1e9] * 3
dg = bpy.context.evaluated_depsgraph_get()
for ob in scene.objects:
    if ob.type != "MESH":
        continue
    me = ob.data
    me.calc_loop_triangles()
    tris += len(me.loop_triangles)
    mw = ob.matrix_world
    ws = [mw @ vv.co for vv in me.vertices]
    print("OBJ %-28s tris=%6d ymin=%.3f zmax=%.3f zmin=%.3f" % (ob.name, len(me.loop_triangles), min(w[2] for w in ws), max(-w[1] for w in ws), min(-w[1] for w in ws)))
    for vtx in me.vertices:
        w = mw @ vtx.co
        gx, gy, gz = w[0], w[2], -w[1]
        for i, c in enumerate((gx, gy, gz)):
            bbmin[i] = min(bbmin[i], c); bbmax[i] = max(bbmax[i], c)

kw = dict(filepath=GLB, export_format="GLB", export_yup=True, export_apply=True, use_selection=False,
          export_image_format="JPEG", export_cameras=False, export_lights=False, export_animations=False)
try:
    bpy.ops.export_scene.gltf(export_vertex_color="NONE", export_jpeg_quality=88, **kw)
except TypeError:
    bpy.ops.export_scene.gltf(**kw)

with open(JSN, "w") as fh:
    json.dump(MOVERS, fh, indent=1)

nmat = len(M)
print("FAIRFRONT_STATS tris=%d materials=%d objects=%d movers=%d size=%d" % (tris, nmat, len(OBJS), len(MOVERS), os.path.getsize(GLB)))
print("FAIRFRONT_BBOX_GODOT min=(%.3f,%.3f,%.3f) max=(%.3f,%.3f,%.3f)" % (*bbmin, *bbmax))
