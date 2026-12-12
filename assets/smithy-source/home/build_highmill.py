# Deterministic builder for output/highmill.glb (Brann's Forge high mill landmark).
# Blender coords: X right, Y = -Godot Z (front of mill faces Blender +Y), Z up.
# Usage: blender -b -t 3 --factory-startup --python-exit-code 1 -P src/build_highmill.py [-- --render]
import bpy, bmesh, math, random, sys, os
import numpy as np
from mathutils import Matrix, Euler, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "output")
os.makedirs(OUT, exist_ok=True)
RNG = random.Random(1212)

bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------------------------------------------------------------- textures
def tex_image(name, arr):
    h, w = arr.shape
    img = bpy.data.images.new(name, w, h, alpha=False)
    rgba = np.ones((h, w, 4), np.float32)
    rgba[..., 0] = rgba[..., 1] = rgba[..., 2] = np.clip(arr, 0, 1)
    img.pixels.foreach_set(rgba.ravel())
    img.file_format = 'PNG'
    img.pack()
    return img

def noise2(n, freq, seed):
    r = np.random.RandomState(seed)
    g = r.rand(freq + 1, freq + 1).astype(np.float32)
    g[-1, :] = g[0, :]; g[:, -1] = g[:, 0]
    x = np.linspace(0, freq, n, endpoint=False)
    i = x.astype(int); f = x - i; f = f * f * (3 - 2 * f)
    a = g[i][:, i]; b = g[i][:, i + 1]; c = g[i + 1][:, i]; d = g[i + 1][:, i + 1]
    fx = f[None, :]; fy = f[:, None]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy

N = 256
yy, xx = np.mgrid[0:N, 0:N].astype(np.float32) / N
fbm = noise2(N, 8, 1) * 0.5 + noise2(N, 16, 2) * 0.3 + noise2(N, 32, 3) * 0.2

# stone: running-bond blocks with dark mortar crevices
rows = 6
ry = yy * rows; row = ry.astype(int); fy = ry - row
bx = xx * 3 + (row % 2) * 0.5; col = bx.astype(int); fx = bx - col
rs = np.random.RandomState(7); bval = rs.rand(rows, 8).astype(np.float32)
blockv = 0.72 + 0.28 * bval[row % rows, col % 8]
edge = np.minimum(np.minimum(fx, 1 - fx) * 3.0, np.minimum(fy, 1 - fy) * 1.0) * 6
mortar = np.clip(edge, 0, 1)
stone = (0.42 + (blockv - 0.42) * mortar) * (0.85 + 0.15 * fbm)
stone = stone * (0.92 + 0.08 * np.clip(edge * 0.25, 0, 1))
# wood: planks with grain
pw = xx * 4; pk = pw.astype(int); pf = pw - pk
gr = noise2(N, 32, 5)
grain = 0.8 + 0.12 * np.sin((yy * 3 + gr * 2.5 + pk * 0.37) * 40) * 0.5 + 0.1 * noise2(N, 16, 6)
plank_edge = np.clip(np.minimum(pf, 1 - pf) * 30, 0, 1)
wood = grain * (0.55 + 0.45 * plank_edge) * (0.9 + 0.1 * rs.rand(1, 4)[0][pk % 4])
# roof: scalloped shingles, dark under-lip crevices
srows = 8
sy = yy * srows; sr = sy.astype(int); sfy = sy - sr
sx = xx * 6 + (sr % 2) * 0.5; sc = sx.astype(int); sfx = sx - sc
d = np.sqrt((sfx - 0.5) ** 2 * 1.2 + (sfy * 0.9) ** 2)
lip = np.clip((0.62 - d) * 10, 0, 1)
sv = 0.78 + 0.22 * np.random.RandomState(9).rand(srows, 8)[sr % srows, sc % 8]
roof = (0.45 + 0.55 * lip * (0.6 + 0.4 * sfy)) * sv * (0.88 + 0.12 * fbm)
# plaster
plaster = 0.86 + 0.14 * fbm
IMG = {
    'stone': tex_image("hm_stone", stone.astype(np.float32)),
    'wood': tex_image("hm_wood", wood.astype(np.float32)),
    'roof': tex_image("hm_roof", roof.astype(np.float32)),
    'plaster': tex_image("hm_plaster", plaster.astype(np.float32)),
}

# ---------------------------------------------------------------- materials
def srgb(c):
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c)

MATDEF = {
    # key: (base sRGB, metallic, roughness, texture, uvscale, emission sRGB, emis strength)
    'slate':   ((0.46, 0.52, 0.58), 0.0, 0.88, 'stone', 0.55, None, 0),
    'rock':    ((0.50, 0.47, 0.43), 0.0, 0.92, 'stone', 0.35, None, 0),
    'oak':     ((0.40, 0.25, 0.14), 0.0, 0.78, 'wood', 0.7, None, 0),
    'plaster': ((0.90, 0.83, 0.68), 0.0, 0.9, 'plaster', 0.4, None, 0),
    'roof':    ((0.10, 0.44, 0.46), 0.1, 0.45, 'roof', 0.7, None, 0),
    'copper':  ((0.78, 0.42, 0.24), 0.85, 0.38, 'wood', 0.5, None, 0),
    'gold':    ((0.86, 0.66, 0.30), 0.9, 0.32, None, 1, None, 0),
    'ivory':   ((0.90, 0.85, 0.72), 0.0, 0.6, None, 1, None, 0),
    'garnet':  ((0.52, 0.08, 0.10), 0.0, 0.7, 'plaster', 0.8, None, 0),
    'teal':    ((0.07, 0.36, 0.40), 0.0, 0.55, 'wood', 0.9, None, 0),
    'moss':    ((0.30, 0.48, 0.16), 0.0, 0.9, 'plaster', 0.6, None, 0),
    'autumn':  ((0.86, 0.42, 0.10), 0.0, 0.85, 'plaster', 0.6, None, 0),
    'glow_window':  ((0.95, 0.66, 0.28), 0.0, 0.6, None, 1, (1.0, 0.62, 0.22), 2.2),
    'glow_lantern': ((1.0, 0.78, 0.40), 0.0, 0.5, None, 1, (1.0, 0.70, 0.32), 3.5),
    'wheel_oak':    ((0.42, 0.27, 0.15), 0.0, 0.75, 'wood', 0.8, None, 0),
    'wheel_copper': ((0.80, 0.45, 0.25), 0.85, 0.36, None, 1, None, 0),
    'water':   ((0.16, 0.45, 0.52), 0.0, 0.12, None, 1, None, 0),
}
MATS = {}
for k, (col, met, rough, tex, sc, em, es) in MATDEF.items():
    m = bpy.data.materials.new("HM_" + k)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    lin = srgb(col)
    bsdf.inputs["Metallic"].default_value = met
    bsdf.inputs["Roughness"].default_value = rough
    if k != 'water':
        vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "Col"
        mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'
        mix.inputs[0].default_value = 1.0
        mix.inputs[7].default_value = (*lin, 1)
        if tex:
            ti = nt.nodes.new("ShaderNodeTexImage"); ti.image = IMG[tex]
            mix2 = nt.nodes.new("ShaderNodeMix"); mix2.data_type = 'RGBA'; mix2.blend_type = 'MULTIPLY'
            mix2.inputs[0].default_value = 1.0
            mix2.inputs[6].default_value = (*lin, 1)
            nt.links.new(ti.outputs[0], mix2.inputs[7])
            nt.links.new(mix2.outputs[2], mix.inputs[6])
        else:
            mix.inputs[6].default_value = (*lin, 1)
        nt.links.new(vc.outputs[0], mix.inputs[7])
        nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = (*lin, 1)
        bsdf.inputs["Alpha"].default_value = 0.75
        m.surface_render_method = 'BLENDED'
    if em:
        bsdf.inputs["Emission Color"].default_value = (*srgb(em), 1)
        bsdf.inputs["Emission Strength"].default_value = es
    MATS[k] = m

# ---------------------------------------------------------------- builder
class Builder:
    def __init__(self, name, origin=(0, 0, 0)):
        self.name = name; self.bm = bmesh.new(); self.origin = Vector(origin)
        self.col = self.bm.loops.layers.color.new("Col")
        self.uv = self.bm.loops.layers.uv.new("UVMap")
        self.mats = []
        self.tris = 0

    def mi(self, key):
        if key not in self.mats: self.mats.append(key)
        return self.mats.index(key)

    def _finish(self, verts, key, shade, tint):
        faces = {f for v in verts for f in v.link_faces}
        idx = self.mi(key)
        zs = [v.co.z for v in verts]; z0, z1 = min(zs), max(zs); dz = max(z1 - z0, 1e-4)
        lo, hi = shade
        for f in faces:
            f.material_index = idx
            for l in f.loops:
                t = (l.vert.co.z - z0) / dz
                s = (lo + (hi - lo) * t) * tint
                wz = l.vert.co.z + self.origin.z
                ao = min(1.0, 0.62 + 0.38 * max(0.0, wz + 0.7) / 1.6)
                s = min(1.0, s * ao)
                l[self.col] = (s, s, s * 0.97, 1.0)
        return faces

    @staticmethod
    def M(loc, rot=(0, 0, 0), scale=(1, 1, 1)):
        return Matrix.Translation(Vector(loc)) @ Euler(rot).to_matrix().to_4x4() @ Matrix.Diagonal((*scale, 1))

    def box(self, key, loc, size, rot=(0, 0, 0), shade=(0.78, 1.0), tint=None):
        r = bmesh.ops.create_cube(self.bm, size=1.0, matrix=self.M(loc, rot, size))
        self._finish(r['verts'], key, shade, tint or RNG.uniform(0.88, 1.0))

    def cyl(self, key, loc, r1, depth, segs=12, rot=(0, 0, 0), r2=None, shade=(0.8, 1.0), caps=True, scale=(1, 1, 1)):
        r = bmesh.ops.create_cone(self.bm, cap_ends=caps, cap_tris=False, segments=segs, radius1=r1,
                                  radius2=r1 if r2 is None else r2, depth=depth,
                                  matrix=self.M(loc, rot, scale))
        self._finish(r['verts'], key, shade, RNG.uniform(0.9, 1.0))

    def rock(self, key, loc, size, rot_z=0.0, sub=2, rough=0.22, shade=(0.6, 1.0)):
        r = bmesh.ops.create_icosphere(self.bm, subdivisions=sub, radius=1.0,
                                       matrix=self.M(loc, (RNG.uniform(-.2, .2), RNG.uniform(-.2, .2), rot_z), size))
        c = Vector(loc); seed = RNG.random() * 100
        for v in r['verts']:
            d = v.co - c
            n = math.sin(d.x * 2.1 + seed) * math.sin(d.y * 2.7 + seed * 1.3) * math.sin(d.z * 1.9 + seed * 0.7)
            # flatten tops/fronts a bit for chiselled ledge reads
            k = 1.0 + rough * n + RNG.uniform(-rough, rough) * 0.35
            v.co = c + d * k
            if v.co.z > c.z + size[2] * 0.55: v.co.z = c.z + size[2] * 0.55 + (v.co.z - c.z - size[2] * 0.55) * 0.3
        self._finish(r['verts'], key, shade, RNG.uniform(0.85, 1.0))

    def prism(self, key, pts, y0, y1, shade=(0.8, 1.0)):
        """Extrude XZ polygon pts between y0..y1."""
        bm = self.bm
        a = [bm.verts.new((x, y0, z)) for x, z in pts]
        b = [bm.verts.new((x, y1, z)) for x, z in pts]
        bm.faces.new(list(reversed(a))); bm.faces.new(b)
        n = len(pts)
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
        self._finish(a + b, key, shade, RNG.uniform(0.9, 1.0))

    def quad_strip(self, key, rows, shade=(1, 1)):
        """rows: list of [v0, v1, ...] across; builds grid with UV u=across, v=along (index)."""
        bm = self.bm
        V = [[bm.verts.new(p) for p in r] for r in rows]
        faces = []
        for i in range(len(V) - 1):
            for j in range(len(V[i]) - 1):
                f = bm.faces.new((V[i][j], V[i][j + 1], V[i + 1][j + 1], V[i + 1][j]))
                faces.append((f, i, j))
        idx = self.mi(key)
        nr = len(V) - 1; nc = len(V[0]) - 1
        for f, i, j in faces:
            f.material_index = idx
            for l, (di, dj) in zip(f.loops, ((0, 0), (0, 1), (1, 1), (1, 0))):
                l[self.uv] = ((j + dj) / nc, (i + di) / max(nr, 1) * self.vlen.get(id(rows), 1.0))
                l[self.col] = (1, 1, 1, 1)
        return faces

    def finalize(self, box_uv=True):
        bm = self.bm
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if box_uv:
            for f in bm.faces:
                key = self.mats[f.material_index]
                sc = MATDEF[key][4]
                n = f.normal
                ax = max(range(3), key=lambda i: abs(n[i]))
                for l in f.loops:
                    p = l.vert.co + self.origin
                    if key == 'roof':
                        u = p.y if abs(n.x) > abs(n.y) else p.x
                        uv = (u * sc, p.z * sc * 1.5)
                    elif ax == 0: uv = (p.y * sc, p.z * sc)
                    elif ax == 1: uv = (p.x * sc, p.z * sc)
                    else: uv = (p.x * sc, p.y * sc)
                    l[self.uv].uv = uv
        me = bpy.data.meshes.new(self.name)
        bm.to_mesh(me); self.tris = sum(len(p.vertices) - 2 for p in me.polygons)
        for k in self.mats: me.materials.append(MATS[k])
        ob = bpy.data.objects.new(self.name, me)
        ob.location = self.origin
        bpy.context.scene.collection.objects.link(ob)
        for p in me.polygons: p.use_smooth = False
        if me.color_attributes:
            me.color_attributes.active_color_index = 0
            me.color_attributes.render_color_index = 0
        return ob

S = Builder("MillStatic")
B = S

# ================================================================ LAYOUT
HX0, HX1, HY0, HY1 = -0.9, 4.1, -3.8, 0.6   # house footprint
HCX = (HX0 + HX1) / 2
G1 = 2.8          # top of stone storey
G2 = 6.4          # eave height
RIDGE = 10.5
WCX, WCY, WCZ, WR = -1.9, 1.6, 4.0, 3.3      # wheel
POOL_Z = 0.22

# ---------------- rock ledge / base
for i in range(14):   # base boulders under house and pier, front lip
    x = -1.2 + i * 0.5 + RNG.uniform(-.2, .2)
    B.rock('rock', (x, HY1 + 0.15, -0.25), (0.55, 0.45, 0.6), RNG.uniform(0, 3))
B.box('slate', (HCX, (HY0 + HY1) / 2, -0.35), (HX1 - HX0 + 0.5, HY1 - HY0 + 0.5, 0.7), shade=(0.55, 0.85))
# cliff mass (waterfall ledge) at right-hand X+ side
for i, (x, y, z, sx, sy, sz) in enumerate([
        (4.85, -3.9, 0.6, 0.9, 0.9, 1.5), (4.9, -2.4, 0.9, 0.8, 1.1, 1.9), (4.75, -0.9, 0.8, 0.9, 1.0, 1.8),
        (4.95, -3.2, 2.6, 0.7, 1.2, 1.3), (4.9, -1.6, 2.9, 0.75, 1.2, 1.4), (4.8, -0.1, 2.3, 0.8, 0.8, 1.6),
        (5.0, -2.6, 4.1, 0.6, 1.4, 0.8), (4.9, -0.8, 4.0, 0.7, 1.0, 0.9), (4.4, 0.55, 1.2, 0.7, 0.6, 1.4),
        (5.1, 0.6, 3.4, 0.45, 0.45, 1.2), (4.3, 0.75, 3.3, 0.35, 0.4, 1.1), (5.15, -4.4, 3.6, 0.45, 0.5, 0.9)]):
    B.rock('rock', (x, y, z), (sx, sy, sz), RNG.uniform(0, 6), sub=2, rough=0.18)
# mossy caps on cliff top
for (x, y) in [(4.9, -3.0), (4.95, -1.4), (4.7, -0.2), (5.15, -4.3)]:
    B.rock('moss', (x, y, 4.75), (0.55, 0.65, 0.18), RNG.uniform(0, 6), sub=1, rough=0.1, shade=(0.75, 1.0))

# pool rim (stone kerb) around catch pool
PX0, PX1, PY0, PY1 = -5.4, 5.45, 0.75, 4.75
def kerb(x0, y0, x1, y1, n):
    for i in range(n):
        t = (i + 0.5) / n
        x = x0 + (x1 - x0) * t; y = y0 + (y1 - y0) * t
        ang = math.atan2(y1 - y0, x1 - x0)
        B.box('slate', (x, y, 0.08 + RNG.uniform(-0.03, 0.04)), ((math.hypot(x1 - x0, y1 - y0) / n) * 0.96, 0.42, 0.42),
              rot=(0, 0, ang + RNG.uniform(-0.04, 0.04)), shade=(0.6, 1.0))
kerb(PX0 + 0.2, PY1 - 0.2, PX1 - 0.2, PY1 - 0.2, 16)
kerb(PX0 + 0.2, PY0 + 0.1, PX0 + 0.2, PY1 - 0.2, 6)
kerb(PX1 - 0.2, PY0 + 0.6, PX1 - 0.2, PY1 - 0.2, 5)
B.box('slate', ((PX0 + PX1) / 2, (PY0 + PY1) / 2, -0.55), (PX1 - PX0, PY1 - PY0, 0.3), shade=(0.4, 0.5))  # pool bed
for i in range(9):  # boulders breaking the kerb line, moss, ferns
    x = RNG.uniform(PX0 + 0.2, PX1 - 0.2); y = PY1 - 0.15 + RNG.uniform(-0.1, 0.15)
    B.rock('rock', (x, y, 0.2), (RNG.uniform(.3, .5), .35, RNG.uniform(.3, .5)), RNG.uniform(0, 6), sub=1)
for (x, y) in [(PX0 + 0.25, 1.2), (PX0 + 0.3, 3.4), (PX1 - 0.3, 3.0), (3.6, PY1 - 0.2)]:
    B.rock('moss', (x, y, 0.35), (0.42, 0.38, 0.22), RNG.uniform(0, 6), sub=1, rough=0.12)
# tailrace boulders under the waterfall
for (x, y, s) in [(4.5, 1.35, 0.45), (5.1, 1.7, 0.4), (4.0, 1.25, 0.3)]:
    B.rock('rock', (x, y, 0.15), (s, s, s * 0.7), RNG.uniform(0, 6), sub=1)

# ---------------- wheel pier (stone tower carrying axle + aqueduct end)
PXa, PXb, PYa, PYb = -2.65, -0.65, -0.9, 0.95
B.box('slate', ((PXa + PXb) / 2, (PYa + PYb) / 2, 3.25), (PXb - PXa, PYb - PYa, 7.9), shade=(0.6, 1.0))
for z in (0.4, 2.6, 5.0, 7.25):   # string courses
    B.box('slate', ((PXa + PXb) / 2, (PYa + PYb) / 2, z), (PXb - PXa + 0.16, PYb - PYa + 0.16, 0.2), shade=(0.7, 1.0))
# bearing block + copper bearing plate at axle
B.box('oak', (WCX, PYb + 0.08, WCZ), (0.9, 0.18, 0.9))
B.cyl('copper', (WCX, PYb + 0.2, WCZ), 0.34, 0.1, 16, rot=(math.pi / 2, 0, 0))
# arched niche sunburst plaque on pier front above
B.cyl('ivory', (WCX, PYb + 0.02, 6.4), 0.35, 0.06, 16, rot=(math.pi / 2, 0, 0))

# ---------------- house: stone ground storey
B.box('slate', (HCX, (HY0 + HY1) / 2, (G1 - 0.7) / 2), (HX1 - HX0, HY1 - HY0, G1 + 0.7), shade=(0.62, 1.0))
# corner quoins
for cx in (HX0, HX1):
    for cy in (HY0, HY1):
        for k in range(5):
            w = 0.5 if k % 2 == 0 else 0.34
            B.box('slate', (cx + (0.02 if cx > HCX else -0.02), cy + (0.02 if cy > 0 else -0.02), -0.2 + k * 0.6),
                  (w, w, 0.5), tint=1.0, shade=(0.8, 1.0))
B.box('slate', (HCX, (HY0 + HY1) / 2, G1), (HX1 - HX0 + 0.2, HY1 - HY0 + 0.2, 0.18))
# door: arched oak door with stone arch, copper straps
DX = HCX + 0.6
B.box('oak', (DX, HY1 + 0.02, 0.95), (1.1, 0.1, 1.9))
B.cyl('oak', (DX, HY1 + 0.02, 1.9), 0.55, 0.1, 14, rot=(math.pi / 2, 0, 0))
for i in range(9):   # voussoirs
    a = math.pi * (i + 0.5) / 9
    B.box('slate', (DX + math.cos(a) * 0.72, HY1 + 0.06, 1.9 + math.sin(a) * 0.72), (0.22, 0.16, 0.3),
          rot=(0, -a + math.pi / 2, 0), shade=(0.85, 1.0))
B.box('ivory', (DX, HY1 + 0.09, 2.62), (0.26, 0.12, 0.3))   # keystone
for z in (0.5, 1.4):
    B.box('copper', (DX - 0.15, HY1 + 0.08, z), (0.7, 0.03, 0.08))
B.cyl('gold', (DX + 0.35, HY1 + 0.1, 1.05), 0.06, 0.05, 10, rot=(math.pi / 2, 0, 0))
B.box('slate', (DX, HY1 + 0.25, 0.04), (1.5, 0.5, 0.12))  # step
# ground-floor arched glowing windows
def arch_window(x, y, zc, w, h, face=1):
    B.box('glow_window', (x, y + 0.01 * face, zc), (w, 0.06, h))
    B.cyl('glow_window', (x, y + 0.01 * face, zc + h / 2), w / 2, 0.06, 10, rot=(math.pi / 2, 0, 0))
    B.box('oak', (x, y + 0.06 * face, zc), (0.06, 0.06, h + w / 2))
    B.box('oak', (x, y + 0.06 * face, zc + h * 0.1), (w, 0.06, 0.06))
    B.box('slate', (x, y + 0.08 * face, zc - h / 2 - 0.06), (w + 0.3, 0.2, 0.12))
    for i in range(7):
        a = math.pi * (i + 0.5) / 7
        B.box('slate', (x + math.cos(a) * (w / 2 + 0.1), y + 0.04 * face, zc + h / 2 + math.sin(a) * (w / 2 + 0.1)),
              (0.14, 0.12, 0.2), rot=(0, -a + math.pi / 2, 0))
arch_window(HCX - 1.0, HY1, 1.4, 0.7, 1.0)
arch_window(HX1 - 0.45, HY1, 1.4, 0.55, 0.9)
# side windows (X+ face visible, X- face)
for y in (-2.8, -1.0):
    B.box('glow_window', (HX1 + 0.01, y, 1.5), (0.06, 0.6, 0.9))
    B.box('oak', (HX1 + 0.05, y, 1.5), (0.06, 0.08, 0.95))

# ---------------- timber upper storey (jettied)
J = 0.28
UX0, UX1, UY0, UY1 = HX0 - J, HX1 + J, HY0 - J, HY1 + J
B.box('plaster', (HCX, (UY0 + UY1) / 2, (G1 + G2) / 2 + 0.1), (UX1 - UX0 - 0.1, UY1 - UY0 - 0.1, G2 - G1 - 0.2), shade=(0.82, 1.0))
# jetty joist ends + carved brackets
for i in range(11):
    x = UX0 + 0.2 + i * (UX1 - UX0 - 0.4) / 10
    B.box('oak', (x, UY1 - 0.05, G1 + 0.12), (0.16, 0.5, 0.18))
for x in (UX0 + 0.25, HCX - 0.8, HCX + 1.6, UX1 - 0.25):
    B.box('oak', (x, HY1 + 0.12, G1 - 0.35), (0.14, 0.3, 0.6), rot=(0.6, 0, 0))
# frame: sole + head plates, posts, braces on each face
def frame_face(axis, fixed, a0, a1, posts, braced=True):
    def P(a, z, off=0.0):
        return (a, fixed + off, z) if axis == 'x' else (fixed + off, a, z)
    def S(la, sz):
        return (la, 0.16, sz) if axis == 'x' else (0.16, la, sz)
    out = 0.07 if fixed > 0 or (axis == 'y' and fixed > HCX) else -0.07
    if axis == 'y': out = 0.07 if fixed > HCX else -0.07
    for z in (G1 + 0.32, G2 - 0.08, (G1 + G2) / 2 + 0.25):
        B.box('oak', P((a0 + a1) / 2, z, out), S(a1 - a0, 0.2))
    xs = [a0 + (a1 - a0) * i / (posts - 1) for i in range(posts)]
    for a in xs:
        B.box('oak', P(a, (G1 + G2) / 2 + 0.1, out), S(0.2, G2 - G1 - 0.2))
    if braced:
        for i in range(posts - 1):
            if i % 2 == 0: continue
            pa, pb = xs[i], xs[i + 1]; mid = (pa + pb) / 2; w = pb - pa
            zl = G1 + 0.4; zh = (G1 + G2) / 2 + 0.2
            ln = math.hypot(w, zh - zl); ang = math.atan2(zh - zl, w)
            for sgn in (1, -1):
                rot = (0, -ang * sgn, 0) if axis == 'x' else (ang * sgn, 0, 0)
                B.box('oak', P(mid, (zl + zh) / 2, out * 1.1), S(ln, 0.13) if axis == 'x' else (0.13, ln, 0.13), rot=rot)
frame_face('x', UY1, UX0 + 0.08, UX1 - 0.08, 7)
frame_face('x', UY0, UX0 + 0.08, UX1 - 0.08, 5)
frame_face('y', UX1, UY0 + 0.08, UY1 - 0.08, 6)
frame_face('y', UX0, UY0 + 0.08, UY1 - 0.08, 6)
# upper windows with teal shutters + flower boxes
def upper_window(x, y, z=4.9, w=0.7, h=0.95):
    B.box('glow_window', (x, y + 0.02, z), (w, 0.06, h))
    B.box('oak', (x, y + 0.1, z), (0.07, 0.06, h)); B.box('oak', (x, y + 0.1, z + 0.1), (w, 0.06, 0.07))
    B.box('oak', (x, y + 0.11, z + h / 2 + 0.06), (w + 0.25, 0.14, 0.12))
    for s in (-1, 1):
        B.box('teal', (x + s * (w / 2 + 0.2), y + 0.11, z), (0.36, 0.05, h + 0.05))
        B.box('ivory', (x + s * (w / 2 + 0.2), y + 0.15, z + 0.15), (0.12, 0.02, 0.12), rot=(0, 0.785, 0))
    B.box('oak', (x, y + 0.24, z - h / 2 - 0.12), (w + 0.2, 0.28, 0.2))
    for i in range(5):
        B.rock('garnet' if i % 2 else 'autumn', (x - w / 2 + 0.05 + i * (w / 4.2), y + 0.27, z - h / 2 + 0.02),
               (0.11, 0.11, 0.1), 0, sub=1, rough=0.2, shade=(0.8, 1.0))
    B.rock('moss', (x, y + 0.3, z - h / 2 - 0.05), (w / 2 + 0.08, 0.14, 0.09), 0, sub=1, rough=0.2)
upper_window(UX0 + 1.15, UY1, w=0.6)
upper_window(HCX + 0.2, UY1)
upper_window(UX1 - 0.75, UY1, w=0.55)
for y in (-2.9, -0.8):
    B.box('glow_window', (UX1 + 0.02, y, 4.8), (0.06, 0.6, 0.9))
    for s in (-1, 1): B.box('teal', (UX1 + 0.08, y + s * 0.5, 4.8), (0.05, 0.34, 0.95))

# garnet banners with ivory star hanging below the front eave
def banner(x, y, ztop, h=1.7):
    B.cyl('gold', (x, y, ztop), 0.04, 0.9, 8, rot=(0, math.pi / 2, 0))
    for s in (-1, 1): B.cyl('gold', (x + s * 0.47, y, ztop), 0.07, 0.07, 8)
    pts = [(-0.36, 0), (0.36, 0), (0.36, -h), (0, -h - 0.3), (-0.36, -h)]
    B.prism('garnet', [(x + px, ztop + pz) for px, pz in pts], y - 0.02, y + 0.02, shade=(0.7, 1.0))
    B.box('gold', (x, y + 0.03, ztop - 0.12), (0.72, 0.02, 0.06))
    B.box('gold', (x, y + 0.03, ztop - h + 0.05), (0.72, 0.02, 0.05))
    for k in range(4):   # 8-point ivory star
        B.box('ivory', (x, y + 0.035, ztop - h * 0.5), (0.36 if k % 2 == 0 else 0.24, 0.02, 0.07), rot=(0, k * math.pi / 4, 0))
banner(UX0 + 0.35, UY1 + 0.2, G2 - 0.25, 1.9)
banner(UX1 - 0.15, UY1 + 0.2, G2 - 0.25, 1.9)

# ---------------- main roof: front gable (ridge along Y), sweeping kick at eaves
OH = 0.55
RX0, RX1 = UX0 - OH, UX1 + OH
RY0, RY1 = UY0 - 0.45, UY1 + 0.75
half = (RX1 - RX0) / 2; RC = (RX0 + RX1) / 2
def slope_z(x):
    return G2 - 0.15 + (RIDGE - (G2 - 0.15)) * (1 - abs(x - RC) / half)
# shingle courses: overlapping slabs per side, with a flared bottom course
NC = 9
for side in (-1, 1):
    for c in range(NC):
        t0 = c / NC; t1 = (c + 1.25) / NC
        xa = RC + side * half * (1 - t0); xb = RC + side * half * (1 - min(t1, 1.0))
        za = slope_z(xa) - (0.25 if c == 0 else 0); zb = slope_z(xb)
        mx = (xa + xb) / 2; mz = (za + zb) / 2 + 0.06
        ln = math.hypot(xa - xb, za - zb); ang = math.atan2(zb - za, xb - xa)
        B.box('roof', (mx, (RY0 + RY1) / 2, mz), (ln, RY1 - RY0 - (0 if c else -0.1), 0.16),
              rot=(0, -ang, 0), shade=(0.62, 1.0), tint=0.86 + 0.14 * (c % 2))
# ridge cap + copper cresting + finials
B.box('copper', (RC, (RY0 + RY1) / 2, RIDGE + 0.12), (0.34, RY1 - RY0, 0.22), rot=(0, 0, 0))
for i in range(12):
    y = RY0 + 0.3 + i * (RY1 - RY0 - 0.6) / 11
    B.cyl('copper', (RC, y, RIDGE + 0.33), 0.09, 0.22, 6, r2=0.0)
for y in (RY1 - 0.05, RY0 + 0.05):
    B.cyl('copper', (RC, y, RIDGE + 0.55), 0.13, 0.5, 8)
    B.cyl('gold', (RC, y, RIDGE + 1.05), 0.12, 0.5, 8, r2=0.0)
    B.rock('gold', (RC, y, RIDGE + 0.85), (0.14, 0.14, 0.14), 0, sub=1, rough=0.0)
# gable walls (front and back) - plaster with timber king post and sunburst
for gy, s in ((UY1, 1), (UY0, -1)):
    B.prism('plaster', [(UX0, G2), (UX1, G2), (RC, slope_z(RC) - 0.25)], gy - 0.1 * s, gy, shade=(0.85, 1.0))
    B.box('oak', (RC, gy + 0.06 * s, G2 + 0.1), (UX1 - UX0, 0.18, 0.22))
    B.box('oak', (RC, gy + 0.06 * s, (G2 + RIDGE) / 2), (0.2, 0.16, RIDGE - G2 - 0.4))
    for sg in (-1, 1):  # raking braces
        xa = RC + sg * 1.4; za = G2 + 0.2; zb = G2 + 2.3
        B.box('oak', ((RC + xa) / 2, gy + 0.06 * s, (za + zb) / 2), (math.hypot(1.4, zb - za), 0.14, 0.14),
              rot=(0, sg * math.atan2(zb - za, 1.4), 0))
# front gable sunburst medallion & round window
SBZ = 8.2
B.cyl('gold', (RC, UY1 + 0.1, SBZ), 0.78, 0.07, 24, rot=(math.pi / 2, 0, 0))
B.cyl('glow_window', (RC, UY1 + 0.15, SBZ), 0.58, 0.06, 20, rot=(math.pi / 2, 0, 0))
for k in range(16):
    a = k * math.pi / 8
    ln = 0.55 if k % 2 == 0 else 0.35
    B.box('ivory', (RC + math.cos(a) * (0.82 + ln / 2), UY1 + 0.08, SBZ + math.sin(a) * (0.82 + ln / 2)),
          (ln, 0.05, 0.1 if k % 2 == 0 else 0.07), rot=(0, -a, 0))
for k in range(4):
    B.box('oak', (RC, UY1 + 0.19, SBZ), (1.16, 0.05, 0.06), rot=(0, k * math.pi / 4, 0))
# bargeboards with drop pendants and ivory edge band
for gy in (RY1 - 0.02, RY0 + 0.02):
    for side in (-1, 1):
        xa = RC + side * (half + 0.02); za = slope_z(xa) - 0.3
        xb = RC; zb = RIDGE - 0.05
        ln = math.hypot(xa - xb, za - zb); ang = math.atan2(zb - za, xb - xa)
        B.box('oak', ((xa + xb) / 2, gy, (za + zb) / 2 - 0.05), (ln, 0.12, 0.38), rot=(0, -ang, 0))
        B.box('ivory', ((xa + xb) / 2, gy + 0.07 * (1 if gy > 0 else -1), (za + zb) / 2 - 0.22), (ln * 0.98, 0.03, 0.06), rot=(0, -ang, 0))
        for i in range(1, 9):
            t = i / 9.0
            x = xa + (xb - xa) * t; z = za + (zb - za) * t - 0.32
            B.cyl('oak', (x, gy, z), 0.07, 0.28, 6, r2=0.01)
# eave fascia boards + copper drip edge along sides
for side in (-1, 1):
    x = RC + side * (half + 0.03)
    B.box('oak', (x, (RY0 + RY1) / 2, slope_z(x) - 0.33), (0.12, RY1 - RY0, 0.22))
    B.box('copper', (x + side * 0.04, (RY0 + RY1) / 2, slope_z(x) - 0.47), (0.12, RY1 - RY0, 0.08))
    for i in range(7):  # carved rafter brackets
        y = UY0 + 0.3 + i * (UY1 - UY0 - 0.6) / 6
        B.box('oak', (UX1 + 0.25 if side > 0 else UX0 - 0.25, y, G2 - 0.25), (0.6, 0.14, 0.16), rot=(0, side * 0.5, 0))

# ---------------- dormers on both slopes
def dormer(side, y):
    x = RC + side * half * 0.48; zb = slope_z(x)
    w = 1.25; dep = 1.6
    xo = x + side * 0.55
    B.box('plaster', (x, y, zb + 0.4), (1.3, w, 1.2), shade=(0.85, 1.0))
    B.box('glow_window', (xo + side * 0.11, y, zb + 0.45), (0.06, 0.62, 0.72))
    B.box('oak', (xo + side * 0.15, y, zb + 0.45), (0.06, 0.06, 0.75)); B.box('oak', (xo + side * 0.15, y, zb + 0.5), (0.06, 0.66, 0.06))
    B.box('oak', (xo + side * 0.12, y, zb + 0.02), (0.2, w + 0.1, 0.14))
    for s in (-1, 1):
        B.box('roof', (x, y + s * 0.42, zb + 1.3), (dep, 0.95, 0.14), rot=(s * 0.62, 0, 0), shade=(0.65, 1.0))
    B.box('copper', (x, y, zb + 1.62), (dep, 0.14, 0.12))
    B.cyl('gold', (xo + side * 0.25, y, zb + 1.85), 0.07, 0.4, 6, r2=0.0)
dormer(1, -1.4)
dormer(-1, -2.2)

# ---------------- chimney (stone, copper cowl) on X+ slope
CHX, CHY = RC + half * 0.55, -3.0
B.box('slate', (CHX, CHY, 9.0), (0.9, 0.8, 4.4), shade=(0.6, 1.0))
B.box('slate', (CHX, CHY, 11.05), (1.08, 0.98, 0.2))
for s in (-1, 1): B.cyl('copper', (CHX + s * 0.2, CHY, 11.45), 0.15, 0.6, 8, r2=0.12)
B.cyl('copper', (CHX, CHY, 11.85), 0.45, 0.18, 8, r2=0.05)

# ---------------- turret at back X- corner (asymmetric, tallest point)
TX, TY = HX0 + 0.2, HY0 + 0.4
B.cyl('slate', (TX, TY, 3.0), 1.05, 7.4, 10, shade=(0.6, 1.0))
B.cyl('slate', (TX, TY, 6.75), 1.18, 0.2, 10)
B.cyl('plaster', (TX, TY, 7.75), 1.08, 1.8, 10, shade=(0.85, 1.0))
for k in range(10):
    a = (k + 0.5) * 2 * math.pi / 10
    B.box('oak', (TX + math.cos(a) * 1.1, TY + math.sin(a) * 1.1, 7.75), (0.14, 0.14, 1.8), rot=(0, 0, a))
    if k in (2, 3, 4):
        B.box('glow_window', (TX + math.cos(a + 0.31) * 1.09, TY + math.sin(a + 0.31) * 1.09, 7.8), (0.06, 0.38, 0.7), rot=(0, 0, a + 0.31))
B.cyl('oak', (TX, TY, 8.7), 1.25, 0.16, 10)
B.cyl('roof', (TX, TY, 10.5), 1.5, 3.6, 10, r2=0.06, shade=(0.6, 1.0))
B.cyl('roof', (TX, TY, 8.95), 1.62, 0.5, 10, r2=1.38, shade=(0.6, 0.9))
B.cyl('copper', (TX, TY, 12.4), 0.06, 0.6, 6)
B.rock('gold', (TX, TY, 12.15), (0.14, 0.14, 0.14), 0, sub=1, rough=0.0)
B.prism('garnet', [(TX + 0.05, 12.65), (TX + 0.85, 12.5), (TX + 0.65, 12.38), (TX + 0.85, 12.25), (TX + 0.05, 12.2)], TY - 0.015, TY + 0.015)

# ---------------- lanterns by door (copper cage, glowing core)
LAMPS = []
for lx in (DX - 0.95, DX + 0.95):
    ly = HY1 + 0.38; lz = 2.25
    B.box('oak', (lx, HY1 + 0.2, lz + 0.42), (0.06, 0.4, 0.06))
    B.box('copper', (lx, ly, lz + 0.28), (0.3, 0.3, 0.06))
    B.cyl('copper', (lx, ly, lz + 0.4), 0.2, 0.18, 4, r2=0.02, rot=(0, 0, math.pi / 4))
    B.cyl('glow_lantern', (lx, ly, lz), 0.11, 0.42, 6)
    for s in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        B.box('copper', (lx + s[0] * 0.13, ly + s[1] * 0.13, lz), (0.035, 0.035, 0.5))
    B.box('copper', (lx, ly, lz - 0.27), (0.3, 0.3, 0.05))
    LAMPS.append((lx, ly, lz))
# pier lantern under aqueduct
B.cyl('glow_lantern', (PXa - 0.25, PYb - 0.3, 3.0), 0.1, 0.38, 6)
B.cyl('copper', (PXa - 0.25, PYb - 0.3, 3.25), 0.18, 0.15, 4, r2=0.02, rot=(0, 0, math.pi / 4))
B.box('oak', (PXa - 0.12, PYb - 0.3, 3.38), (0.3, 0.06, 0.06))
LAMPS.append((PXa - 0.25, PYb - 0.3, 3.0))

# ---------------- aqueduct (timber trough on trestles, copper bands)
AX = WCX + 0.9          # pour lands on descending (X+) side of wheel top
AZ = 7.75               # trough floor
AY0, AY1 = -4.75, WCY + 0.35
B.box('oak', (AX, (AY0 + AY1) / 2, AZ - 0.08), (0.8, AY1 - AY0, 0.14))
for s in (-1, 1):
    B.box('oak', (AX + s * 0.36, (AY0 + AY1) / 2, AZ + 0.2), (0.1, AY1 - AY0, 0.5))
B.box('copper', (AX, AY1 + 0.02, AZ - 0.02), (0.72, 0.18, 0.04))   # copper pour lip
for i in range(9):
    y = AY0 + 0.3 + i * (AY1 - AY0 - 0.6) / 8
    B.box('copper', (AX, y, AZ + 0.12), (0.86, 0.08, 0.62))
    B.box('oak', (AX, y, AZ - 0.22), (0.95, 0.14, 0.14))
# back trestle (tall A-frame behind the house)
TYB = -4.45
for s in (-1, 1):
    B.box('oak', (AX + s * 0.55, TYB, AZ / 2 - 0.2), (0.2, 0.2, AZ - 0.1), rot=(0, s * 0.06, 0))
for z in (1.5, 4.0, 6.6):
    B.box('oak', (AX, TYB, z), (1.5, 0.16, 0.16))
for z0, z1 in ((1.5, 4.0), (4.0, 6.6)):
    ln = math.hypot(1.1, z1 - z0); ang = math.atan2(z1 - z0, 1.1)
    B.box('oak', (AX, TYB, (z0 + z1) / 2), (ln, 0.12, 0.12), rot=(0, -ang, 0))
B.box('slate', (AX, TYB, -0.25), (1.7, 0.6, 0.5))
# raking struts from pier cap and eave brackets
for y in (-1.7, -3.1):
    B.box('oak', (AX, y, AZ - 0.45), (0.14, 0.14, 0.8))
B.box('slate', (AX - 0.15, 0.0, 7.35), (1.25, 1.2, 0.5), shade=(0.7, 1.0))

# ---------------- cliff-top channel lining (stone runnel feeding waterfall)
for i in range(6):
    y = -4.6 + i * 0.9
    for s in (-1, 1):
        B.box('slate', (4.9 + s * 0.42, y, 4.95), (0.22, 0.92, 0.3), rot=(0, 0, RNG.uniform(-.05, .05)))
B.box('slate', (4.9, -2.2, 4.75), (0.7, 5.3, 0.12))

# ---------------- foliage: autumn shrubs and conifers framing the mill
def shrub(x, y, z, s, key):
    for k in range(3):
        B.rock(key, (x + RNG.uniform(-.25, .25) * s, y + RNG.uniform(-.25, .25) * s, z + k * 0.18 * s),
               (s * RNG.uniform(.5, .7), s * RNG.uniform(.5, .7), s * RNG.uniform(.4, .55)), RNG.uniform(0, 6), sub=1, rough=0.25, shade=(0.55, 1.0))
def conifer(x, y, z, h):
    B.cyl('oak', (x, y, z + 0.4), 0.12, 0.8, 6)
    for k in range(4):
        r = h * (0.32 - k * 0.06); zz = z + 0.7 + k * h * 0.2
        B.cyl('moss', (x, y, zz + h * 0.15), r, h * 0.32, 8, r2=0.02, shade=(0.5, 1.0))
shrub(5.0, -4.2, 5.0, 0.9, 'autumn')
shrub(4.75, 0.25, 4.9, 0.7, 'garnet')
shrub(-4.6, 0.3, 0.3, 1.0, 'autumn')
shrub(-5.0, -2.5, 0.4, 1.1, 'moss')
shrub(3.6, 4.4, 0.35, 0.6, 'autumn')
shrub(-0.4, 4.45, 0.3, 0.55, 'moss')
conifer(-4.6, -4.2, 0.0, 4.2)
conifer(5.1, -3.3, 4.6, 3.0)
conifer(-3.5, -3.9, 0.0, 3.0)

static = S.finalize()

# ================================================================ WHEEL
W = Builder("Wheel", origin=(WCX, WCY, WCZ))
NB = 24
def ring(builder, key, r0, r1, y0, y1, segs=48):
    bm = builder.bm; vs = []
    for i in range(segs):
        a = 2 * math.pi * i / segs; c, s = math.cos(a), math.sin(a)
        vs.append([bm.verts.new((c * r, y, s * r)) for r, y in ((r0, y0), (r1, y0), (r1, y1), (r0, y1))])
    for i in range(segs):
        A, Bv = vs[i], vs[(i + 1) % segs]
        for k in range(4):
            bm.faces.new((A[k], A[(k + 1) % 4], Bv[(k + 1) % 4], Bv[k]))
    builder._finish([v for q in vs for v in q], key, (0.85, 1.0), 1.0)
HW = 0.62
for s in (-1, 1):
    ring(W, 'wheel_oak', WR - 0.42, WR - 0.02, s * HW - 0.07, s * HW + 0.07)    # timber shrouds
    ring(W, 'wheel_copper', WR - 0.06, WR + 0.04, s * HW - 0.09, s * HW + 0.09)   # copper tyre
    ring(W, 'wheel_copper', WR - 0.47, WR - 0.4, s * HW - 0.085, s * HW + 0.085)   # inner band
    ring(W, 'wheel_copper', 1.25, 1.38, s * HW - 0.08, s * HW + 0.08, 32)          # mid ring
ring(W, 'wheel_oak', WR - 0.45, WR - 0.4, -HW, HW)                                 # sole boards
for i in range(NB):   # buckets
    a = 2 * math.pi * i / NB
    W.box('wheel_oak', (math.cos(a) * (WR - 0.2), 0, math.sin(a) * (WR - 0.2)), (0.42, 2 * HW - 0.1, 0.05),
          rot=(0, -(a + 0.55), 0), shade=(0.75, 1.0), tint=1.0)
    W.box('wheel_copper', (math.cos(a) * (WR + 0.0), s * 0, math.sin(a) * WR), (0.05, 2 * HW + 0.22, 0.07), rot=(0, -a, 0))
for s in (-1, 1):
    for k in range(8):
        a = 2 * math.pi * k / 8 + 0.2
        mid = (WR - 0.4 + 0.45) / 2
        W.box('wheel_oak', (math.cos(a) * mid, s * HW, math.sin(a) * mid), (WR - 0.85, 0.16, 0.2), rot=(0, -a, 0), tint=1.0)
        W.box('wheel_copper', (math.cos(a) * mid, s * (HW + 0.09), math.sin(a) * mid), (WR - 0.9, 0.02, 0.08), rot=(0, -a, 0))
    W.cyl('wheel_copper', (0, s * HW, 0), 0.55, 0.3, 16, rot=(math.pi / 2, 0, 0))
W.cyl('wheel_oak', (0, 0, 0), 0.2, 2.8, 12, rot=(math.pi / 2, 0, 0), shade=(1, 1))   # axle into pier
W.cyl('wheel_oak', (0, 0, 0), 0.42, 2 * HW, 12, rot=(math.pi / 2, 0, 0))
# front hub sunburst rosette
W.cyl('wheel_copper', (0, HW + 0.2, 0), 0.32, 0.12, 16, rot=(math.pi / 2, 0, 0))
for k in range(12):
    a = k * math.pi / 6
    W.box('wheel_copper', (math.cos(a) * 0.48, HW + 0.18, math.sin(a) * 0.48), (0.3 if k % 2 == 0 else 0.2, 0.04, 0.07), rot=(0, -a, 0))
wheel = W.finalize()

# ================================================================ WATER (UV v = along flow)
def water_obj(name, strips, mode_tag):
    bm = bmesh.new(); uv = bm.loops.layers.uv.new("UVMap")
    for rows, vlen in strips:
        V = [[bm.verts.new(p) for p in r] for r in rows]
        nr = len(V) - 1; nc = len(V[0]) - 1
        for i in range(nr):
            for j in range(nc):
                f = bm.faces.new((V[i][j], V[i][j + 1], V[i + 1][j + 1], V[i + 1][j]))
                for l, (di, dj) in zip(f.loops, ((0, 0), (0, 1), (1, 1), (1, 0))):
                    l[uv].uv = ((j + dj) / nc, (i + di) / nr * vlen)
    me = bpy.data.meshes.new(name); bm.to_mesh(me)
    me.materials.append(MATS['water'])
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    ob["hm_water_mode"] = mode_tag
    return ob

def path_strip(pts, width, axis_dir, cols=3):
    """pts: list of centre points; width across along axis_dir vector."""
    rows = []
    ad = Vector(axis_dir)
    for p in pts:
        p = Vector(p)
        rows.append([tuple(p + ad * (width * (j / cols - 0.5))) for j in range(cols + 1)])
    length = sum((Vector(pts[i + 1]) - Vector(pts[i])).length for i in range(len(pts) - 1))
    return rows, length / 1.5

flows = []
# aqueduct race (in trough, flowing toward +Y)
flows.append(path_strip([(AX, y, AZ + 0.12) for y in np.linspace(AY0 + 0.05, AY1, 8)], 0.62, (1, 0, 0)))
# pour off the lip onto the wheel top (parabolic arc to bucket at rim)
rim_z = WCZ + math.sqrt(WR ** 2 - (AX - WCX) ** 2)
pour = []
for t in np.linspace(0, 1, 7):
    pour.append((AX, AY1 + 0.08 + 0.35 * t - 0.25 * t * t, AZ + 0.12 - (AZ + 0.12 - rim_z + 0.05) * t * t))
flows.append(path_strip(pour, 0.56, (1, 0, 0)))
# spill streaming down off the wheel's descending side into the pool
spill = []
for t in np.linspace(0, 1, 9):
    a = math.radians(55 - 85 * t)
    r = WR + 0.06 + 0.25 * t
    spill.append((WCX + math.cos(a) * r, WCY + 0.0, WCZ + math.sin(a) * r))
spill.append((WCX + 1.9, WCY + 0.15, POOL_Z + 0.02))
flows.append(path_strip(spill, 1.0, (0, 1, 0)))
# cliff-top stream to the lip, then the waterfall sheet curving down into the pool
WFX = 4.9
stream = [(WFX, y, 4.88) for y in np.linspace(-4.7, 0.55, 7)]
fall = []
for t in np.linspace(0, 1, 12):
    fall.append((WFX - 0.15 * t, 0.62 + 0.55 * math.sqrt(t) + 0.15 * t, 4.88 - (4.88 - POOL_Z - 0.02) * t ** 1.4))
flows.append(path_strip(stream + fall[1:], 0.78, (1, 0, 0), cols=4))
waterflow = water_obj("HM_WaterFlow", flows, 0)

# pool surface (grid, v = radial-ish via coords)
prow = []
for i in range(7):
    y = PY0 + 0.05 + (PY1 - 0.35 - PY0) * i / 6
    prow.append([(PX0 + 0.35 + (PX1 - PX0 - 0.7) * j / 10, y, POOL_Z) for j in range(11)])
pool = water_obj("HM_Pool", [(prow, 1.0)], 1)
# fix pool UVs to world XY metres/4 so ripple centres are addressable
for l in (l for p in pool.data.polygons for l in p.loop_indices):
    v = pool.data.vertices[pool.data.loops[l].vertex_index].co
    pool.data.uv_layers[0].data[l].uv = (v.x / 4.0, v.y / 4.0)

# splash crowns: crossed curved sheets (UV v = height) at waterfall base & wheel tail
def crown(cx, cy, r, h, n=6):
    strips = []
    for k in range(n):
        a = math.pi * k / n
        d = Vector((math.cos(a), math.sin(a), 0))
        rows = []
        for t in np.linspace(0, 1, 4):
            rr = r * (0.4 + 0.8 * t)
            rows.append([(cx + d.x * rr * (j - 1), cy + d.y * rr * (j - 1), POOL_Z + h * math.sin(t * math.pi * 0.85)) for j in range(3)])
        strips.append((rows, 1.0))
    return strips
spl = crown(WFX - 0.2, 1.55, 0.6, 0.9) + crown(WCX + 1.9, WCY + 0.2, 0.5, 0.6)
splash = water_obj("HM_Splash", spl, 2)

# lights as empties with names the script reads (Godot creates OmniLights)
for i, p in enumerate(LAMPS):
    e = bpy.data.objects.new("HM_LampPoint_%d" % i, None); e.location = p
    bpy.context.scene.collection.objects.link(e)

# ================================================================ export
root = bpy.data.objects.new("HighMill", None)
bpy.context.scene.collection.objects.link(root)
for ob in list(bpy.context.scene.collection.objects):
    if ob is not root: ob.parent = root

tri = 0
for ob in bpy.context.scene.objects:
    if ob.type == 'MESH':
        me = ob.data; me.calc_loop_triangles(); tri += len(me.loop_triangles)
surfaces = len(static.data.materials) + len(wheel.data.materials) + 3
print("HM_STATS tris=%d surfaces=%d static_mats=%d" % (tri, surfaces, len(static.data.materials)))
with open(os.path.join(OUT, "highmill_stats.txt"), "w") as f:
    f.write("tris=%d\nsurfaces=%d\nstatic_materials=%s\n" % (tri, surfaces, ",".join(static.data.materials.keys())))

path = os.path.join(OUT, "highmill.glb")
kw = dict(filepath=path, export_format='GLB', export_yup=True, export_apply=True, export_materials='EXPORT',
          export_image_format='AUTO', export_texcoords=True, export_normals=True, use_selection=False,
          export_extras=True, export_lights=False, export_cameras=False)
try:
    bpy.ops.export_scene.gltf(**kw, export_vertex_color='ACTIVE')
except TypeError:
    bpy.ops.export_scene.gltf(**kw, export_colors=True)
print("HM_EXPORTED", path)

# ================================================================ optional preview render
if "--render" in sys.argv:
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE_NEXT'
    sc.render.resolution_x, sc.render.resolution_y = 960, 720
    world = bpy.data.worlds.new("w"); sc.world = world; world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.45, 0.6, 0.8, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.8
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", 'SUN')); sun.data.energy = 3.5
    sun.rotation_euler = (math.radians(50), 0, math.radians(200)); sc.collection.objects.link(sun)
    gp = bpy.data.meshes.new("g"); gp.from_pydata([(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)], [], [(0, 1, 2, 3)])
    gm = bpy.data.materials.new("gm"); gm.use_nodes = True
    gm.node_tree.nodes["Principled BSDF"].inputs[0].default_value = (0.2, 0.35, 0.1, 1)
    gp.materials.append(gm); g = bpy.data.objects.new("g", gp); sc.collection.objects.link(g); g.location.z = -0.01
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); cam.data.lens = 28
    sc.collection.objects.link(cam); sc.camera = cam
    views = {"front": ((2.0, 19.0, 2.2), (0, 0, 4.5)), "oblique": ((-11.0, 13.0, 4.0), (0, 0, 4.5))}
    for nm, (loc, tgt) in views.items():
        cam.location = loc
        cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = os.path.join(ROOT, "src", "preview_%s.png" % nm)
        bpy.ops.render.render(write_still=True)
    print("HM_RENDERED")
