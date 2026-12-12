# Cloudbreak Keep hero gateway -- deterministic Blender 4.5 build script.
# Run: blender -b -t 2 --factory-startup --python-exit-code 1 -P src/build_cloudbreak_keep.py
# All geometry is authored in GODOT space (X right, Y up, +Z toward viewer), metres,
# then rotated into Blender space (x,-z,y) per mesh; glTF export uses export_yup=True.
import bpy, bmesh, math, random, json, os, struct
import numpy as np
from mathutils import Vector, Matrix, Euler
from mathutils.bvhtree import BVHTree

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'output')
os.makedirs(OUT, exist_ok=True)
GLB = os.path.join(OUT, 'cloudbreak_keep.glb')
random.seed(1213)
RNG = np.random.default_rng(1213)

bpy.ops.wm.read_factory_settings(use_empty=True)
R90 = Matrix.Rotation(math.pi / 2, 4, 'X')   # Godot -> Blender


def conv(v):
    return Vector((v[0], -v[2], v[1]))


def MX(t=(0, 0, 0), r=(0, 0, 0), s=(1, 1, 1)):
    return (Matrix.Translation(Vector(t)) @ Euler(r, 'XYZ').to_matrix().to_4x4()
            @ Matrix.Diagonal(Vector((s[0], s[1], s[2], 1.0))))

# ---------------------------------------------------------------- textures
def pnoise(n, cells):
    g = RNG.random((cells, cells))
    x = np.arange(n) * cells / n
    i0 = np.floor(x).astype(int); f = x - i0; i1 = (i0 + 1) % cells
    f = f * f * (3 - 2 * f)
    a = g[i0][:, i0]; b = g[i0][:, i1]; c = g[i1][:, i0]; d = g[i1][:, i1]
    fx = f[None, :]; fy = f[:, None]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def fbm(n, base, octv, gain=0.5):
    s = np.zeros((n, n)); amp = 1.0; tot = 0.0
    for o in range(octv):
        s += amp * pnoise(n, base * 2 ** o); tot += amp; amp *= gain
    return s / tot


def nmap(h, k):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k
    n = np.dstack([-dx, -dy, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return n * 0.5 + 0.5


def mkimg(name, rgb, noncolor=False):
    h, w, _ = rgb.shape
    img = bpy.data.images.new(name, w, h, alpha=False)
    px = np.ones((h, w, 4), dtype=np.float32)
    px[..., :3] = np.clip(rgb, 0, 1)
    img.pixels.foreach_set(px.ravel())
    if noncolor:
        img.colorspace_settings.name = 'Non-Color'
    img.file_format = 'PNG'
    img.pack()
    return img


def lerp3(a, b, t):
    a = np.array(a); b = np.array(b)
    return a[None, None, :] * (1 - t[..., None]) + b[None, None, :] * t[..., None]


def pip(px, py, poly):
    inside = np.zeros(px.shape, bool)
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]; x2, y2 = poly[(i + 1) % n]
        c = ((y1 > py) != (y2 > py)) & (px < (x2 - x1) * (py - y1) / (y2 - y1 + 1e-12) + x1)
        inside ^= c
    return inside


def tex_stone():
    N = 1024
    h = fbm(N, 4, 6)
    fine = fbm(N, 32, 3)
    yy, xx = np.mgrid[0:N, 0:N] / N
    chisel = 0.5 + 0.5 * np.sin((xx * 0.6 + yy) * 2 * math.pi * 26 + fine * 5.0)
    pits = (RNG.random((N, N)) > 0.992).astype(float)
    hgt = 0.65 * h + 0.2 * fine + 0.06 * chisel - 0.25 * pits
    col = lerp3((0.20, 0.24, 0.31), (0.47, 0.51, 0.57), np.clip((h - 0.3) * 2.0, 0, 1))
    tint = fbm(N, 3, 3)
    col = col * (1 - 0.12 * tint[..., None]) + np.array([0.04, 0.02, 0.07]) * tint[..., None]
    col *= (0.92 + 0.08 * chisel[..., None]) * (1 - 0.35 * pits[..., None])
    spark = (RNG.random((N, N)) > 0.997)[..., None] * np.array([0.12, 0.12, 0.16])
    col += spark
    rough = 0.62 + 0.3 * fine
    orm = np.dstack([np.ones_like(h), rough, np.zeros_like(h)])
    return mkimg('CBK_tex_ashlar_albedo', col), mkimg('CBK_tex_ashlar_normal', nmap(hgt, 6.0), True), \
        mkimg('CBK_tex_ashlar_orm', orm, True)


def tex_slate():
    N = 512; rows = 8; cols = 8
    yy, xx = np.mgrid[0:N, 0:N] / N
    v = yy * rows; row = np.floor(v); fv = v - row
    u = xx * cols + 0.5 * (row % 2); colid = np.floor(u); fu = u - colid
    thr = 0.32 * (1 - np.sqrt(np.clip(1 - (2 * fu - 1) ** 2, 0, 1)))
    below = fv < thr
    row2 = np.where(below, row - 1, row)
    fv2 = np.where(below, fv + 1, fv)
    u2 = xx * cols + 0.5 * (row2 % 2); col2 = np.floor(u2)
    rid = (row2 * 13.0 + col2 * 7.0) % 17 / 17.0
    noise = fbm(N, 8, 4)
    hgt = 1.0 - 0.55 * fv2 + 0.15 * noise
    edge = np.clip(np.abs(fv - thr) * 25, 0, 1)
    col = lerp3((0.07, 0.10, 0.20), (0.17, 0.22, 0.36), np.clip(rid * 0.8 + noise * 0.4, 0, 1))
    col *= (0.65 + 0.35 * edge)[..., None] * (1.05 - 0.35 * np.clip(fv2 - 0.6, 0, 1))[..., None]
    col += np.array([0.03, 0.02, 0.05]) * (noise > 0.62)[..., None]
    rough = 0.45 + 0.3 * noise + 0.2 * (1 - edge)
    orm = np.dstack([np.ones_like(noise), rough, np.zeros_like(noise)])
    return mkimg('CBK_tex_slate_albedo', col), mkimg('CBK_tex_slate_normal', nmap(hgt * edge, 3.0), True), \
        mkimg('CBK_tex_slate_orm', orm, True)


def tex_banner():
    W, H = 256, 512
    yy, xx = np.mgrid[0:H, 0:W]
    u = xx / W; v = yy / H
    weave = 0.5 + 0.25 * np.sin(xx * 1.7) * np.sin(yy * 1.7)
    folds = fbm(512, 3, 3)[:H, :W]
    col = lerp3((0.30, 0.02, 0.04), (0.62, 0.06, 0.08), np.clip(folds * 1.3 - 0.1, 0, 1))
    col *= (0.93 + 0.07 * weave)[..., None]
    gold = np.array([0.86, 0.62, 0.20]); navy = np.array([0.06, 0.08, 0.22]); vio = np.array([0.42, 0.22, 0.75])
    chief = v > 0.84
    col[chief] = navy * (0.9 + 0.1 * weave[chief])[..., None]
    for cx in (0.3, 0.5, 0.7):
        d = np.abs(u - cx) + np.abs(v - 0.92) * 0.8
        col[d < 0.035] = gold
    border = (u < 0.05) | (u > 0.95) | (v > 0.965) | ((v > 0.83) & (v < 0.845))
    col[border] = gold * 0.9
    crown = [(0.28, 0.58), (0.72, 0.58), (0.74, 0.74), (0.64, 0.66), (0.58, 0.78), (0.5, 0.68),
             (0.42, 0.78), (0.36, 0.66), (0.26, 0.74)]
    col[pip(u, v, crown)] = gold
    bolt = [(0.56, 0.55), (0.40, 0.40), (0.50, 0.40), (0.38, 0.18), (0.64, 0.44), (0.53, 0.44), (0.64, 0.55)]
    big = [((x - 0.51) * 1.25 + 0.51, (y - 0.37) * 1.2 + 0.37) for x, y in bolt]
    col[pip(u, v, big)] = vio
    col[pip(u, v, bolt)] = gold
    return mkimg('CBK_tex_banner_albedo', col)


def tex_metal(name, c0, c1, base):
    N = 256
    h = fbm(N, base, 4)
    ham = fbm(N, 24, 2)
    col = lerp3(c0, c1, np.clip(h * 1.4 - 0.2 + (ham - 0.5) * 0.4, 0, 1))
    return mkimg(name, col)


print('CBK: generating textures')
IMG_ST, IMG_STN, IMG_STO = tex_stone()
IMG_SL, IMG_SLN, IMG_SLO = tex_slate()
IMG_BAN = tex_banner()
IMG_GOLD = tex_metal('CBK_tex_gold_albedo', (0.55, 0.33, 0.09), (0.95, 0.74, 0.34), 6)
IMG_IRON = tex_metal('CBK_tex_iron_albedo', (0.07, 0.08, 0.11), (0.20, 0.23, 0.30), 5)

# ---------------------------------------------------------------- materials
MATS = {}


def material(name, color=(1, 1, 1), img=None, nrm=None, orm=None, metal=0.0, rough=0.7,
             emis=None, estr=0.0, double=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*color, 1)
    p.inputs['Metallic'].default_value = metal
    p.inputs['Roughness'].default_value = rough
    if img:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = img
        if color != (1, 1, 1):
            mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'
            mix.inputs['Factor'].default_value = 1.0
            nt.links.new(t.outputs['Color'], mix.inputs[6])
            mix.inputs[7].default_value = (*color, 1)
            nt.links.new(mix.outputs[2], p.inputs['Base Color'])
        else:
            nt.links.new(t.outputs['Color'], p.inputs['Base Color'])
    if orm:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = orm
        sep = nt.nodes.new('ShaderNodeSeparateColor')
        nt.links.new(t.outputs['Color'], sep.inputs['Color'])
        nt.links.new(sep.outputs['Green'], p.inputs['Roughness'])
        nt.links.new(sep.outputs['Blue'], p.inputs['Metallic'])
    if nrm:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = nrm
        nm = nt.nodes.new('ShaderNodeNormalMap')
        nt.links.new(t.outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], p.inputs['Normal'])
    if emis:
        p.inputs['Emission Color'].default_value = (*emis, 1)
        p.inputs['Emission Strength'].default_value = estr
    m.use_backface_culling = not double
    MATS[name] = m
    return name


M_STONE = material('CBK_Ashlar_Gunmetal', img=IMG_ST, nrm=IMG_STN, orm=IMG_STO)
M_GARG = material('CBK_Gargoyle_Stormstone', color=(0.62, 0.66, 0.80), img=IMG_ST, nrm=IMG_STN, orm=IMG_STO)
M_SLATE = material('CBK_Slate_Navy_Shingle', img=IMG_SL, nrm=IMG_SLN, orm=IMG_SLO)
M_GOLD = material('CBK_Crown_Gold', img=IMG_GOLD, metal=1.0, rough=0.33)
M_IRON = material('CBK_Wrought_Iron_Blued', img=IMG_IRON, metal=0.85, rough=0.48)
M_PLATE = material('CBK_Nameplate_Nightslate', color=(0.30, 0.33, 0.48), img=IMG_ST, nrm=IMG_STN, rough=0.42)
M_BAN = material('CBK_Heraldic_Crimson', img=IMG_BAN, rough=0.8, double=True)
M_VIO = material('CBK_Storm_Violet_Glow', color=(0.25, 0.12, 0.45), emis=(0.62, 0.36, 1.0), estr=6.0, rough=0.3)
M_RIM = material('CBK_Rim_Trim_Glow', color=(0.18, 0.16, 0.42), emis=(0.45, 0.42, 1.0), estr=3.5, rough=0.3)
M_WIN = material('CBK_Window_Amber_Glow', color=(0.5, 0.3, 0.08), emis=(1.0, 0.62, 0.22), estr=3.0, rough=0.4)
M_NICHE = material('CBK_Niche_Violet_Glow', color=(0.10, 0.05, 0.2), emis=(0.42, 0.18, 0.85), estr=1.6, rough=0.5)

# ---------------------------------------------------------------- parts
PARTS = []


class Part:
    def __init__(self, name, pivot=(0, 0, 0), parent=None):
        self.name = name; self.pivot = Vector(pivot); self.parent = parent
        self.bm = bmesh.new(); self.mats = []
        self.uv = self.bm.loops.layers.uv.new('UVMap')
        self.col = self.bm.loops.layers.color.new('COLOR_0')
        PARTS.append(self)

    def mi(self, mat):
        if mat not in self.mats:
            self.mats.append(mat)
        return self.mats.index(mat)


STATIC = {}


def S(mat):
    if mat not in STATIC:
        STATIC[mat] = Part('Keep_' + mat.replace('CBK_', ''))
    return STATIC[mat]


TINTS = [(0.86, 0.90, 1.0), (0.80, 0.84, 0.94), (0.92, 0.93, 0.97), (0.74, 0.79, 0.90),
         (0.88, 0.85, 0.95), (0.83, 0.88, 0.93)]


def add(part, tmp, mat, mtx=None, uvs=1.0, tint=None, jitter=0.05, uvoff=True):
    if mtx is not None:
        tmp.transform(mtx)
    tmp.normal_update()
    mi = part.mi(mat)
    bm = part.bm
    tuv = tmp.loops.layers.uv.active
    if tint is None:
        tint = random.choice(TINTS) if mat in (M_STONE, M_GARG) else (0.95, 0.95, 0.95)
    j = 1 + (random.random() * 2 - 1) * jitter
    base = (min(1, tint[0] * j), min(1, tint[1] * j), min(1, tint[2] * j), 1.0)
    off = (random.random() * 5, random.random() * 5) if uvoff else (0, 0)
    vmap = {v: bm.verts.new(v.co - part.pivot) for v in tmp.verts}
    for f in tmp.faces:
        try:
            nf = bm.faces.new([vmap[v] for v in f.verts])
        except ValueError:
            continue
        nf.material_index = mi; nf.smooth = True
        n = f.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for lo, ln in zip(f.loops, nf.loops):
            co = lo.vert.co
            if tuv:
                uv = lo[tuv].uv; ln[part.uv].uv = (uv[0] * uvs + off[0], uv[1] * uvs + off[1])
            else:
                if ax == 0:
                    a, b = co.z, co.y
                elif ax == 1:
                    a, b = co.x, co.z
                else:
                    a, b = co.x, co.y
                ln[part.uv].uv = (a * uvs + off[0], b * uvs + off[1])
            ln[part.col] = base
    tmp.free()


def bevel(bm, w, seg=1):
    if w > 0:
        bmesh.ops.bevel(bm, geom=list(bm.verts) + list(bm.edges), offset=w, offset_type='OFFSET',
                        segments=seg, profile=0.5, affect='EDGES', clamp_overlap=True)
    return bm


def bm_box(sx, sy, sz, bev=0.0, seg=2):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    return bevel(bm, bev, seg)


def bm_hexa(p, bev=0.0, seg=2):
    bm = bmesh.new(); v = [bm.verts.new(x) for x in p]
    for f in ((0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)):
        bm.faces.new([v[i] for i in f])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bevel(bm, bev, seg)


def bm_prism(poly, z0, z1, bev=0.0, seg=1):
    bm = bmesh.new()
    f = [bm.verts.new((x, y, z0)) for x, y in poly]
    b = [bm.verts.new((x, y, z1)) for x, y in poly]
    bm.faces.new(f); bm.faces.new(b)
    n = len(poly)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([f[i], f[j], b[j], b[i]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bevel(bm, bev, seg)


def bm_annulus(outer, inner, z0, z1):
    bm = bmesh.new(); n = len(outer)
    of = [bm.verts.new((x, y, z1)) for x, y in outer]; ob = [bm.verts.new((x, y, z0)) for x, y in outer]
    inf = [bm.verts.new((x, y, z1)) for x, y in inner]; inb = [bm.verts.new((x, y, z0)) for x, y in inner]
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([of[i], of[j], inf[j], inf[i]]); bm.faces.new([ob[j], ob[i], inb[i], inb[j]])
        bm.faces.new([ob[i], ob[j], of[j], of[i]]); bm.faces.new([inf[i], inf[j], inb[j], inb[i]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def bm_lathe(prof, segs=16, ang0=0.0, cap=True, closed=False):
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new('uv')
    rings = []
    for (r, y) in prof:
        if r < 1e-6:
            v = bm.verts.new((0, y, 0)); rings.append([v] * segs)
        else:
            rings.append([bm.verts.new((r * math.sin(ang0 + 2 * math.pi * j / segs), y,
                                        r * math.cos(ang0 + 2 * math.pi * j / segs))) for j in range(segs)])
    vs = [0.0]
    for i in range(1, len(prof)):
        vs.append(vs[-1] + math.hypot(prof[i][0] - prof[i - 1][0], prof[i][1] - prof[i - 1][1]))
    circ = 2 * math.pi * max(p[0] for p in prof)
    n = len(prof)
    last = n if closed else n - 1
    for i in range(last):
        i2 = (i + 1) % n
        v2 = vs[i2] if i2 > i else vs[i] + 0.05
        for j in range(segs):
            j2 = (j + 1) % segs
            cs = [(rings[i][j], j, vs[i]), (rings[i][j2], j + 1, vs[i]),
                  (rings[i2][j2], j + 1, v2), (rings[i2][j], j, v2)]
            seen = []; out = []
            for c in cs:
                if c[0] not in seen:
                    seen.append(c[0]); out.append(c)
            if len(out) < 3:
                continue
            try:
                f = bm.faces.new([c[0] for c in out])
            except ValueError:
                continue
            for l, c in zip(f.loops, out):
                l[uvl].uv = (c[1] / segs * circ, c[2])
    if cap and not closed:
        for idx, want in ((0, -1), (n - 1, 1)):
            if prof[idx][0] > 1e-6:
                f = bm.faces.new(rings[idx])
                f.normal_update()
                if f.normal.y * want < 0:
                    f.normal_flip()
                for l in f.loops:
                    l[uvl].uv = (l.vert.co.x, l.vert.co.z)
    return bm


def bm_tube(pts, rad, sides=8, cap=True, closed=False):
    pts = [Vector(p) for p in pts]; n = len(pts)
    rads = list(rad) if isinstance(rad, (list, tuple)) else [rad] * n
    bm = bmesh.new()
    rings = []
    nrm = None
    for i in range(n):
        if closed:
            t = (pts[(i + 1) % n] - pts[(i - 1) % n])
        else:
            t = pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]
        t.normalize()
        if nrm is None:
            up = Vector((0, 1, 0)) if abs(t.y) < 0.9 else Vector((1, 0, 0))
            nrm = t.cross(up).normalized()
        else:
            nrm = (nrm - t * nrm.dot(t)).normalized()
        b = t.cross(nrm)
        rings.append([bm.verts.new(pts[i] + (nrm * math.cos(2 * math.pi * k / sides) +
                                             b * math.sin(2 * math.pi * k / sides)) * rads[i]) for k in range(sides)])
    last = n if closed else n - 1
    for i in range(last):
        i2 = (i + 1) % n
        for k in range(sides):
            k2 = (k + 1) % sides
            bm.faces.new([rings[i][k], rings[i][k2], rings[i2][k2], rings[i2][k]])
    if cap and not closed:
        bm.faces.new(rings[0]); bm.faces.new(list(reversed(rings[-1])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def bm_ell(rx, ry, rz, us=12, vs=8):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=us, v_segments=vs, radius=1.0)
    bmesh.ops.scale(bm, vec=(rx, rz, ry), verts=bm.verts)   # sphere poles on Z -> rotate to Y
    bm.transform(Matrix.Rotation(-math.pi / 2, 4, 'X'))
    return bm


def arc(cx, cy, r, a0, a1, n):
    return [(cx + r * math.cos(a0 + (a1 - a0) * i / (n - 1)), cy + r * math.sin(a0 + (a1 - a0) * i / (n - 1)))
            for i in range(n)]


def lancet(w, h, n=6):
    ys = h - w * 1.5
    right = [(w, 0.0), (w, ys)]
    for i in range(1, n + 1):
        t = i / n
        x = (1 - t) ** 2 * w + 2 * (1 - t) * t * w + t * t * 0
        y = (1 - t) ** 2 * ys + 2 * (1 - t) * t * (ys + (h - ys) * 0.7) + t * t * h
        right.append((x, y))
    left = [(-x, y) for x, y in reversed(right[:-1])]
    return right + left


def jag(p0, p1, n, amp, seed):
    rr = random.Random(seed)
    p0 = Vector(p0); p1 = Vector(p1); out = []
    for i in range(n):
        t = i / (n - 1)
        p = p0.lerp(p1, t)
        if 0 < i < n - 1:
            p += Vector((rr.uniform(-1, 1), rr.uniform(-1, 1), rr.uniform(-0.5, 0.5))) * amp * math.sin(math.pi * t) ** 0.5
        out.append(p)
    return out

# ================================================================ BUILD
print('CBK: building geometry')
FR = 0.36
# --- threshold & plinths
add(S(M_STONE), bm_box(1.68, 0.025, 0.74, 0.006, 1), M_STONE, MX((0, 0.0125, 0.03)), tint=(0.78, 0.8, 0.86))
for s in (-1, 1):
    add(S(M_STONE), bm_box(0.48, 0.17, 0.88, 0.03, 2), M_STONE, MX((s * 1.08, 0.085, 0.03)))
    add(S(M_STONE), bm_box(0.44, 0.05, 0.82, 0.015, 1), M_STONE, MX((s * 1.07, 0.195, 0.03)))
# --- jamb courses
heights = [0.27, 0.23, 0.29, 0.24, 0.27, 0.22, 0.25]
for s in (-1, 1):
    y = 0.22; k = 0
    while y < 1.94 - 0.01:
        h = heights[(k + (s > 0) * 3) % len(heights)]
        if y + h > 1.94 - 0.1:
            h = 1.94 - y
        w = 0.36 if k % 2 == 0 else 0.27
        x0 = 0.84; x1 = 0.84 + w
        zf = 0.40 if k % 2 == 0 else 0.385
        add(S(M_STONE), bm_box(x1 - x0, h - 0.008, zf + 0.36, 0.022, 2), M_STONE,
            MX((s * (x0 + x1) / 2, y + h / 2, (zf - 0.36) / 2)))
        add(S(M_STONE), bm_box(1.24 - x1, h - 0.008, 0.66, 0.018, 1), M_STONE,
            MX((s * (x1 + 1.24) / 2, y + h / 2, 0.0)))
        y += h; k += 1
# --- voussoirs
NV = 13
for i in range(NV):
    a0 = math.pi * i / NV + 0.004; a1 = math.pi * (i + 1) / NV - 0.004
    key = (i == NV // 2)
    ro = 1.24 if key else (1.17 if i % 2 == 0 else 1.12)
    zf = 0.45 if key else 0.38
    pts = []
    for z in (-0.35, zf):
        for (r, a) in ((0.84, a0), (ro, a0), (ro, a1), (0.84, a1)):
            pts.append((r * math.cos(a), 1.94 + r * math.sin(a), z))
    add(S(M_STONE), bm_hexa(pts, 0.018, 2), M_STONE, tint=(0.90, 0.92, 0.99) if key else None)
# --- spandrel wall + cornice
# Split the concave spandrel into strips, so the glTF triangulation cannot
# bridge the arch. Reuse the same block for a continuous stone finish.
curve = [(-1.25, 1.94)] + arc(0, 1.94, 1.08, math.pi, 0, 24) + [(1.25, 1.94)]
wall = bmesh.new()
last = None
for x, y in curve:
    section = [wall.verts.new((x, h, z)) for h, z in ((y,-.30),(y,.30),(3.2,.30),(3.2,-.30))]
    if last:
        for i in range(4):
            wall.faces.new([last[i-1], last[i], section[i], section[i-1]])
    else:
        wall.faces.new(section)
    last = section
wall.faces.new(last)
bmesh.ops.recalc_face_normals(wall, faces=wall.faces[:])
add(S(M_STONE), wall, M_STONE, tint=(0.80, 0.84, 0.92))
# coursing reliefs on spandrels
for s in (-1, 1):
    for yy in (2.30, 2.62, 2.94):
        xin = math.sqrt(max(0, 1.18 ** 2 - (yy - 1.94) ** 2)) + 0.03 if yy < 3.12 else 0.0
        xin = max(xin, 0.95 if yy > 2.85 else xin)
        if 1.22 - xin > 0.08:
            add(S(M_STONE), bm_box(1.22 - xin, 0.30, 0.035, 0.012, 1), M_STONE,
                MX((s * (xin + 1.22) / 2, yy + 0.0, 0.315)))
add(S(M_STONE), bm_box(2.54, 0.07, 0.72, 0.02, 2), M_STONE, MX((0, 3.235, 0.0)), tint=(0.86, 0.88, 0.95))
# --- hood moulding
hp = [(x, y, 0.345) for x, y in arc(0, 1.94, 1.215, -0.06, math.pi + 0.06, 40)]
add(S(M_STONE), bm_tube(list(reversed(hp)), 0.035, 8), M_STONE, tint=(0.9, 0.92, 0.98))
for s in (-1, 1):   # label stops: carved storm-buds
    add(S(M_GARG), bm_ell(0.05, 0.06, 0.05), M_GARG, MX((s * 1.21, 1.86, 0.36)))
    add(S(M_GOLD), bm_ell(0.018, 0.018, 0.018, 8, 6), M_GOLD, MX((s * 1.21, 1.86, 0.41)))
# --- luminous rim trim + gold beading
def rimpath(r, z, n_arc=44):
    p = [(-r, 0.05 + (1.89 * i / 6), z) for i in range(6)]
    p += [(x, y, z) for x, y in arc(0, 1.94, r, math.pi, 0, n_arc)]
    p += [(r, 1.94 - (1.89 * i / 6), z) for i in range(1, 7)]
    return p
add(S(M_RIM), bm_tube(rimpath(0.866, 0.405), 0.022, 8), M_RIM, uvoff=False)
add(S(M_RIM), bm_tube(rimpath(0.862, -0.365), 0.018, 6), M_RIM, uvoff=False)
add(S(M_GOLD), bm_tube(rimpath(0.912, 0.392), 0.011, 6), M_GOLD)
for i in range(9):   # gold studs on arch trim
    a = math.pi * (i + 0.5) / 9
    add(S(M_GOLD), bm_ell(0.016, 0.016, 0.012, 8, 6), M_GOLD, MX((0.94 * math.cos(a), 1.94 + 0.94 * math.sin(a), 0.395)))

# --- nameplate (writing area 1.52 x 0.19 centred (0,2.995), front z=0.54)
PY = 2.995
add(S(M_PLATE), bm_box(1.74, 0.30, 0.08, 0.012, 2), M_PLATE, MX((0, PY, 0.50)), tint=(0.9, 0.9, 0.95))
for (cx, cy, sx, sy) in ((0, PY + 0.172, 1.86, 0.045), (0, PY - 0.172, 1.86, 0.045),
                         (-0.905, PY, 0.05, 0.39), (0.905, PY, 0.05, 0.39)):
    add(S(M_IRON), bm_box(sx, sy, 0.10, 0.012, 2), M_IRON, MX((cx, cy, 0.505)))
for s in (-1, 1):
    tip = [(0, 0.13), (0.10, 0.02), (0.13, 0.0), (0.10, -0.02), (0, -0.13), (0.03, 0)]
    add(S(M_IRON), bm_prism([(s * x, y) for x, y in tip], -0.03, 0.03, 0.006), M_IRON, MX((s * 0.93, PY, 0.50)))
    add(S(M_GOLD), bm_ell(0.022, 0.022, 0.016, 10, 6), M_GOLD, MX((s * 1.02, PY, 0.52)))
    for yy in (PY + 0.172, PY - 0.172):
        add(S(M_GOLD), bm_ell(0.014, 0.014, 0.01, 8, 6), M_GOLD, MX((s * 0.905, yy, 0.553)))
    # scroll console brackets supporting the plate
    prof = [(0.29, 2.80), (0.30, 2.62)] + [(0.30 + 0.17 * (1 - math.cos(t)), 2.62 + 0.18 * math.sin(t))
                                           for t in np.linspace(0.15, math.pi / 2, 7)] + [(0.47, 2.80)]
    bm = bm_prism([(z, y) for z, y in prof], -0.035, 0.035, 0.008)
    add(S(M_STONE), bm, M_STONE, MX((s * 0.66, 0, 0), (0, -math.pi / 2, 0)) if False else
        Matrix.Translation((s * 0.66, 0, 0)) @ Matrix(((0, 0, 1, 0), (0, 1, 0, 0), (1, 0, 0, 0), (0, 0, 0, 1))))
    add(S(M_GOLD), bm_ell(0.02, 0.02, 0.02, 8, 6), M_GOLD, MX((s * 0.66, 2.70, 0.44)))

# --- gable with niche
GB, GA, GW = 3.27, 4.02, 1.0
add(S(M_STONE), bm_prism([(-GW, GB), (GW, GB), (0, GA)], -0.27, 0.26), M_STONE, tint=(0.82, 0.86, 0.95))
L = math.hypot(GW, GA - GB); ang = math.atan2(GA - GB, GW)
for s in (-1, 1):
    for i in range(6):
        t = (i + 0.5) / 6
        x = s * GW * (1 - t); y = GB + (GA - GB) * t
        nx, ny = s * math.sin(ang), math.cos(ang)
        add(S(M_STONE), bm_box(L / 6 - 0.012, 0.09, 0.62, 0.015, 2), M_STONE,
            MX((x + nx * 0.035, y + ny * 0.035, 0), (0, 0, -s * ang)))
        if i < 5:   # crockets: curled stone leaves
            bx = x - s * 0.5 * GW / 6 * 1.0 + nx * 0.08; by = y + (GA - GB) / 12 + ny * 0.08
            cp = [(bx, by, 0.12), (bx + nx * 0.06, by + ny * 0.07, 0.16), (bx + nx * 0.09 - s * 0.02, by + ny * 0.06, 0.22),
                  (bx + nx * 0.06 - s * 0.03, by + ny * 0.02, 0.24)]
            add(S(M_STONE), bm_tube(cp, [0.03, 0.026, 0.02, 0.012], 6), M_STONE)
NICHE = [(-0.22, 3.30), (0.22, 3.30), (0.22, 3.78)] + [(0.22 * (1 - t) ** 1.2 * (1 if True else 1), 3.78 + 0.10 * math.sin(t * math.pi / 2))
                                                      for t in (0.35, 0.7)] + [(0, 3.89)]
NICHE = NICHE + [(-x, y) for x, y in reversed(NICHE[2:-1])]
add(S(M_NICHE), bm_prism(NICHE, 0.255, 0.268), M_NICHE, uvoff=False)
add(S(M_STONE), bm_tube([(x, y, 0.315) for x, y in NICHE] + [(NICHE[0][0], NICHE[0][1], 0.315)], 0.03, 6),
    M_STONE, tint=(0.9, 0.92, 0.98))
add(S(M_STONE), bm_box(0.56, 0.05, 0.16, 0.012, 2), M_STONE, MX((0, 3.285, 0.30)))
for s in (-1, 1):   # winch axle brackets
    add(S(M_IRON), bm_box(0.06, 0.06, 0.08, 0.01, 1), M_IRON, MX((s * 0.40, 3.40, 0.29)))

# --- crown lightning conductor (focal point)
add(S(M_STONE), bm_lathe([(0.14, 3.95), (0.14, 3.99), (0.11, 4.02), (0.09, 4.06), (0.11, 4.075), (0.11, 4.09)], 16),
    M_STONE, tint=(0.88, 0.9, 0.98))
add(S(M_GOLD), bm_lathe([(0.118, 4.08), (0.152, 4.08), (0.162, 4.11), (0.152, 4.145), (0.118, 4.145)], 24, closed=True), M_GOLD)
for k in range(8):
    a = 2 * math.pi * k / 8
    tall = k % 2 == 0
    h = 0.20 if tall else 0.12
    pt = [(-0.045, 0), (0.045, 0), (0.03, h * 0.45), (0.012, h * 0.6), (0.02, h * 0.8), (0, h), (-0.02, h * 0.8),
          (-0.012, h * 0.6), (-0.03, h * 0.45)]
    m = Matrix.Translation((0.148 * math.sin(a), 4.14, 0.148 * math.cos(a))) @ Matrix.Rotation(a, 4, 'Y')
    add(S(M_GOLD), bm_prism(pt, -0.008, 0.008, 0.003), M_GOLD, m)
    add(S(M_VIO), bm_ell(0.013, 0.013, 0.013, 8, 6), M_VIO, MX((0.165 * math.sin(a + 0.39), 4.112, 0.165 * math.cos(a + 0.39))))
    if tall:
        add(S(M_GOLD), bm_ell(0.014, 0.014, 0.014, 8, 6), M_GOLD, MX((0.148 * math.sin(a), 4.14 + h + 0.01, 0.148 * math.cos(a))))
add(S(M_IRON), bm_lathe([(0.022, 4.06), (0.022, 4.30), (0.016, 4.36), (0.0, 4.36)], 10), M_IRON)
add(S(M_GOLD), bm_lathe([(0.0, 4.13), (0.06, 4.15), (0.05, 4.19), (0.0, 4.21)], 12), M_GOLD)
add(S(M_GOLD), bm_lathe([(0.016, 4.34), (0.03, 4.36), (0.012, 4.40), (0.005, 4.43), (0.0, 4.45)], 10), M_GOLD)
add(S(M_VIO), bm_ell(0.028, 0.028, 0.028, 10, 8), M_VIO, MX((0, 4.375, 0)))

# --- turrets
def turret_shaft(cx, cz, r, y0, y1):
    add(S(M_STONE), bm_lathe([(r + 0.05, y0), (r + 0.05, y0 + 0.16), (r + 0.02, y0 + 0.2), (r + 0.02, y0 + 0.24)], 16),
        M_STONE, MX((cx, 0, cz)), tint=(0.80, 0.84, 0.92))
    y = y0 + 0.24; k = 0
    while y < y1 - 0.02:
        h = min(0.21 + 0.02 * (k % 3), y1 - y)
        add(S(M_STONE), bm_lathe([(r - 0.006, y), (r, y + 0.012), (r, y + h - 0.012), (r - 0.006, y + h)], 16,
                                 ang0=0.3 * k, cap=False), M_STONE, MX((cx, 0, cz)))
        y += h; k += 1


def window(cx, cy, cz, w=0.045, h=0.24):
    o = lancet(w, h)
    add(S(M_WIN), bm_prism(o, -0.012, 0.004), M_WIN, MX((cx, cy, cz)), uvoff=False)
    add(S(M_STONE), bm_tube([(x, y, 0.006) for x, y in o] + [(o[0][0], o[0][1], 0.006)], 0.014, 5), M_STONE,
        MX((cx, cy, cz)), tint=(0.9, 0.92, 0.98))
    add(S(M_STONE), bm_box(w * 2 + 0.05, 0.03, 0.05, 0.008, 1), M_STONE, MX((cx, cy - 0.015, cz + 0.01)))
    add(S(M_IRON), bm_box(0.008, h * 0.8, 0.008), M_IRON, MX((cx, cy + h * 0.42, cz + 0.004)))


def slate_roof(prof, cx, cz, segs=8, part=None, base=(0, 0, 0)):
    P = part or S(M_SLATE)
    a0 = math.pi / segs
    add(P, bm_lathe(prof, segs, ang0=a0), M_SLATE, MX((cx, 0, cz)), uvs=2.2)
    for k in range(segs):
        a = a0 + 2 * math.pi * k / segs
        pts = [(cx + (r + 0.008) * math.sin(a), y + 0.006, cz + (r + 0.008) * math.cos(a)) for r, y in prof[1:]]
        add(P, bm_tube(pts, 0.008, 4), M_IRON)


# left turret (tall, intact)
LX, LZ, LR = -1.32, 0.10, 0.22
turret_shaft(LX, LZ, LR, 0.0, 3.06)
add(S(M_STONE), bm_lathe([(LR, 3.04), (0.25, 3.10), (0.275, 3.17), (0.275, 3.40), (0.20, 3.40)], 16), M_STONE,
    MX((LX, 0, LZ)), tint=(0.86, 0.88, 0.96))
for k in range(12):
    a = 2 * math.pi * k / 12
    add(S(M_STONE), bm_box(0.05, 0.09, 0.07, 0.01, 1), M_STONE,
        MX((LX + 0.245 * math.sin(a), 3.08, LZ + 0.245 * math.cos(a)), (0, a, 0)))
slate_roof([(0.20, 3.43), (0.285, 3.385), (0.272, 3.41), (0.22, 3.48), (0.17, 3.62), (0.12, 3.80), (0.07, 3.98), (0.0, 4.17)], LX, LZ)
add(S(M_IRON), bm_lathe([(0.02, 4.12), (0.026, 4.18), (0.01, 4.22), (0.0, 4.30)], 8), M_IRON, MX((LX, 0, LZ)))
add(S(M_GOLD), bm_ell(0.02, 0.02, 0.02, 10, 6), M_GOLD, MX((LX, 4.215, LZ)))
for wy in (1.15, 2.86):
    window(LX, wy, LZ + LR - 0.002)
# dormer on the left roof
dz = LZ + 0.18
add(S(M_STONE), bm_box(0.11, 0.15, 0.12, 0.01, 1), M_STONE, MX((LX, 3.60, dz)))
window(LX, 3.54, dz + 0.062, 0.026, 0.12)
add(S(M_SLATE), bm_prism([(-0.075, 0), (0.075, 0), (0, 0.10)], -0.08, 0.08, 0.005), M_SLATE, MX((LX, 3.67, dz)), uvs=2.2)

# right turret (broken, cap floating)
RX, RZ, RR = 1.34, 0.08, 0.20
turret_shaft(RX, RZ, RR, 0.0, 2.60)
add(S(M_STONE), bm_lathe([(RR, 2.58), (RR, 2.60), (0.0, 2.62)], 16), M_STONE, MX((RX, 0, RZ)), tint=(0.6, 0.62, 0.7))
rr = random.Random(7)
for k in range(8):
    a = 2 * math.pi * k / 8 + 0.2
    h = rr.uniform(0.08, 0.32)
    add(S(M_STONE), bm_box(0.15, h, 0.09, 0.012, 1), M_STONE,
        MX((RX + 0.17 * math.sin(a), 2.60 + h / 2 - 0.02, RZ + 0.17 * math.cos(a)), (rr.uniform(-0.15, 0.15), a, rr.uniform(-0.1, 0.1))))
window(RX, 1.12, RZ + RR - 0.002)
window(RX, 2.18, RZ + RR - 0.002, 0.035, 0.18)
add(S(M_VIO), bm_lathe([(0.10, 2.63), (0.13, 2.64), (0.0, 2.66)], 12), M_VIO, MX((RX, 0, RZ)))

# banner crossbars (static)
for (bx, by, bz) in ((LX, 2.72, 0.44), (RX, 2.36, 0.42)):
    add(S(M_IRON), bm_tube([(bx - 0.23, by, bz), (bx + 0.23, by, bz)], 0.012, 6), M_IRON)
    add(S(M_IRON), bm_tube([(bx, by, bz), (bx, by - 0.05, bz - 0.06), (bx, by - 0.10, bz - 0.13)], 0.014, 6), M_IRON)
    for s in (-1, 1):
        add(S(M_GOLD), bm_ell(0.022, 0.022, 0.022, 8, 6), M_GOLD, MX((bx + s * 0.245, by, bz)))

# gargoyle corbels
for s in (-1, 1):
    prof = [(0.24, 3.27), (0.24, 3.10), (0.30, 3.12)] + [(0.30 + 0.22 * math.sin(t), 3.12 + 0.12 * (1 - math.cos(t)))
                                                         for t in np.linspace(0.2, math.pi / 2, 6)] + [(0.53, 3.27)]
    bm = bm_prism([(z, y) for z, y in prof], -0.10, 0.10, 0.012)
    add(S(M_STONE), bm, M_STONE, Matrix.Translation((s * 1.06, 0, 0)) @ Matrix(((0, 0, 1, 0), (0, 1, 0, 0), (1, 0, 0, 0), (0, 0, 0, 1))))

# ================================================================ MOVING PARTS
ROOTP = None
# --- portcullis grille
PG = Part('Portcullis_Grille', (0, 3.36, 0.29))
for i in range(7):
    x = -0.18 + 0.06 * i
    add(PG, bm_box(0.020, 0.24, 0.020, 0.004, 1), M_IRON, MX((x, 3.36 + 0.12, 0.29)))
    add(PG, bm_lathe([(0.0, 3.30), (0.013, 3.355), (0.0, 3.36)], 6), M_GOLD)
for yy in (3.40, 3.49, 3.575):
    add(PG, bm_box(0.41, 0.022, 0.018, 0.004, 1), M_IRON, MX((0, yy, 0.298)))
    for i in range(7):
        add(PG, bm_box(0.012, 0.012, 0.008), M_GOLD, MX((-0.18 + 0.06 * i, yy, 0.309)))
# --- winch wheels
for s, nm in ((-1, 'Winch_Wheel_L'), (1, 'Winch_Wheel_R')):
    P = Part(nm, (s * 0.40, 3.40, 0.33))
    N = 12; p = 2 * math.pi / N
    outer = []; inner = []
    for k in range(N):
        a = k * p
        for f, r in ((-0.25, 0.096), (-0.12, 0.12), (0.12, 0.12), (0.25, 0.096)):
            outer.append((r * math.cos(a + f * p), r * math.sin(a + f * p)))
            inner.append((0.072 * math.cos(a + f * p), 0.072 * math.sin(a + f * p)))
    add(P, bm_annulus(outer, inner, -0.018, 0.018), M_IRON, MX((s * 0.40, 3.40, 0.33)))
    for k in range(4):
        add(P, bm_box(0.15, 0.018, 0.022, 0.004, 1), M_IRON, MX((s * 0.40, 3.40, 0.33), (0, 0, k * math.pi / 4)))
    hub = bm_lathe([(0.0, -0.035), (0.032, -0.03), (0.035, 0.0), (0.03, 0.03), (0.0, 0.04)], 12)
    add(P, hub, M_GOLD, MX((s * 0.40, 3.40, 0.33), (math.pi / 2, 0, 0)))
    for k in range(6):
        a = 2 * math.pi * k / 6
        add(P, bm_ell(0.008, 0.008, 0.008, 6, 4), M_VIO, MX((s * 0.40 + 0.084 * math.cos(a), 3.40 + 0.084 * math.sin(a), 0.35)))
# --- gargoyles
WINGS = []
for s, nm in ((-1, 'Gargoyle_L'), (1, 'Gargoyle_R')):
    gx, gy, gz = s * 1.06, 3.27, 0.40
    G = Part(nm, (gx, gy, gz))
    T = lambda x, y, z: MX((gx + x, gy + y, gz + z))
    add(G, bm_ell(0.085, 0.11, 0.095), M_GARG, MX((gx, gy + 0.12, gz - 0.01), (0.35, 0, 0)))
    add(G, bm_ell(0.075, 0.08, 0.075), M_GARG, T(0, 0.21, 0.05))
    add(G, bm_ell(0.062, 0.055, 0.065), M_GARG, T(0, 0.29, 0.11))
    add(G, bm_ell(0.038, 0.03, 0.055), M_GARG, T(0, 0.277, 0.175))
    add(G, bm_ell(0.03, 0.014, 0.045), M_GARG, T(0, 0.248, 0.16))
    for e in (-1, 1):
        add(G, bm_ell(0.011, 0.011, 0.011, 8, 6), M_VIO, T(e * 0.029, 0.305, 0.163))
        add(G, bm_tube([(gx + e * 0.035, gy + 0.33, gz + 0.10), (gx + e * 0.06, gy + 0.37, gz + 0.06),
                        (gx + e * 0.07, gy + 0.39, gz + 0.0), (gx + e * 0.06, gy + 0.38, gz - 0.04)],
                       [0.016, 0.012, 0.008, 0.003], 6), M_GARG)
        add(G, bm_ell(0.05, 0.065, 0.075), M_GARG, T(e * 0.075, 0.06, 0.0))
        add(G, bm_tube([(gx + e * 0.055, gy + 0.20, gz + 0.08), (gx + e * 0.06, gy + 0.10, gz + 0.12),
                        (gx + e * 0.058, gy + 0.02, gz + 0.13)], [0.024, 0.02, 0.018], 6), M_GARG)
        for c in (-1, 0, 1):
            add(G, bm_lathe([(0.008, 0.0), (0.0, 0.035)], 5), M_GOLD,
                MX((gx + e * 0.058 + c * 0.012, gy + 0.012, gz + 0.15), (math.pi / 2 - 0.3, 0, 0)))
    add(G, bm_tube([(gx, gy + 0.05, gz - 0.09), (gx + s * 0.02, gy - 0.04, gz - 0.13), (gx + s * 0.08, gy - 0.10, gz - 0.10),
                    (gx + s * 0.11, gy - 0.08, gz - 0.04)], [0.03, 0.022, 0.014, 0.004], 6), M_GARG)
    for side, length, wn in ((s, 0.52, 'Outer'), (-s, 0.38, 'Inner')):
        sh = (gx + side * 0.06, gy + 0.22, gz - 0.035)
        W = Part('%s_Wing_%s' % (nm, wn), sh, G)
        sc = length / 0.5
        tips = [(0.10, 0.50), (0.24, 0.40), (0.31, 0.24), (0.30, 0.08)]
        outl = [(0.0, -0.02), (0.035, 0.18)]
        for i, (tx, ty) in enumerate(tips):
            outl.append((tx, ty))
            if i < len(tips) - 1:
                nx_, ny_ = tips[i + 1]
                outl.append(((tx + nx_) / 2 * 0.80, (ty + ny_) / 2 * 0.86))
        outl.append((0.12, 0.02))
        tilt = 0.18 * side
        rot = Matrix.Rotation(-tilt, 4, 'Z')
        base = Matrix.Translation(sh) @ rot @ Matrix.Diagonal(Vector((side * sc, sc, 1, 1)))
        add(W, bm_prism(outl, -0.006, 0.006), M_GARG, base, tint=(0.62, 0.62, 0.78))
        for (tx, ty) in tips:
            pts = [base @ Vector((0, 0, 0)), base @ Vector((tx * 0.5, ty * 0.6, 0.008)), base @ Vector((tx, ty, 0.004))]
            add(W, bm_tube(pts, [0.016, 0.011, 0.004], 5), M_GARG)
        add(W, bm_lathe([(0.009, 0.0), (0.0, 0.05)], 5), M_GOLD, base @ MX((0.10, 0.50, 0), (0, 0, -0.2)))
        WINGS.append((W.name, side))
# --- banners
def banner(name, px, py, pz, w, Lb, seed):
    B = Part(name, (px, py, pz))
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new('uv')
    nu, nv = 8, 18
    grid = []
    for iv in range(nv + 1):
        row = []
        t = iv / nv
        for iu in range(nu + 1):
            u = iu / nu
            yb = Lb - 0.24 * (1 - abs(2 * u - 1))
            y = -yb * t
            z = 0.03 * math.sin(u * math.pi * 2.2 + t * 2.6 + seed) * t + 0.012 * math.sin(t * 7 + u * 3)
            row.append((bm.verts.new((px + (u - 0.5) * w * (1 + 0.08 * t), py - 0.02 + y, pz + z)), (u, 1 + y / Lb)))
        grid.append(row)
    for iv in range(nv):
        for iu in range(nu):
            c = [grid[iv][iu], grid[iv + 1][iu], grid[iv + 1][iu + 1], grid[iv][iu + 1]]
            f = bm.faces.new([x[0] for x in c])
            for l, x in zip(f.loops, c):
                l[uvl].uv = x[1]
    add(B, bm, M_BAN, tint=(0.95, 0.93, 0.93), uvoff=False)
    for k in range(3):
        add(B, bm_tube([(px - w / 2 + w * (0.2 + 0.3 * k), py - 0.012, pz), (px - w / 2 + w * (0.2 + 0.3 * k), py + 0.004, pz)],
                       0.016, 6), M_GOLD)
    return B
banner('Banner_L', LX, 2.72, 0.44, 0.36, 1.0, 0.0)
banner('Banner_R', RX, 2.36, 0.42, 0.32, 0.78, 1.7)
# --- crown storm halo (turning, tilted)
H = Part('Crown_Storm_Halo', (0, 4.23, 0))
hm = MX((0, 4.23, 0), (0.22, 0, 0.12))
ring = [hm @ Vector((0.21 * math.cos(a), 0, 0.21 * math.sin(a))) for a in np.linspace(0, 2 * math.pi, 33)[:-1]]
add(H, bm_tube(ring, 0.011, 6, closed=True), M_GOLD)
for k in range(4):
    a = k * math.pi / 2
    p0 = hm @ Vector((0.21 * math.cos(a), 0, 0.21 * math.sin(a)))
    p1 = hm @ Vector((0.27 * math.cos(a), 0.03, 0.27 * math.sin(a)))
    add(H, bm_tube([p0, p1], [0.012, 0.002], 5), M_GOLD)
    bolt = jag(p0, (0.0, 4.33 + 0.02 * (k % 2), 0.0), 7, 0.035, 50 + k)
    add(H, bm_tube(bolt, [0.007, 0.006, 0.006, 0.005, 0.005, 0.004, 0.003], 5), M_VIO)
# --- storm arcs reaching to the turret finials
SA = Part('Storm_Arcs', (0, 4.375, 0))
for k, (p0, p1) in enumerate((((-0.03, 4.375, 0.0), (LX, 4.24, LZ)), ((0.03, 4.375, 0.0), (RX, 4.09, RZ)))):
    pts = jag(p0, p1, 16, 0.07, 90 + k)
    n = len(pts)
    add(SA, bm_tube(pts, [0.011 * (1 - 0.6 * i / n) for i in range(n)], 5), M_VIO)
    br = jag(pts[6], (pts[6].x * 0.8, pts[6].y + 0.09, 0.15), 6, 0.03, 120 + k)
    add(SA, bm_tube(br, [0.006, 0.005, 0.004, 0.003, 0.002, 0.001], 4), M_VIO)
# --- floating turret cap
FC = Part('Floating_Turret_Cap', (RX, 3.30, RZ))
add(FC, bm_lathe([(0.12, 3.30), (0.19, 3.30), (0.25, 3.36), (0.255, 3.48), (0.17, 3.48)], 16), M_STONE, MX((RX, 0, RZ)))
for k in range(10):
    a = 2 * math.pi * k / 10
    add(FC, bm_box(0.045, 0.07, 0.06, 0.008, 1), M_STONE, MX((RX + 0.225 * math.sin(a), 3.33, RZ + 0.225 * math.cos(a)), (0, a, 0)))
add(FC, bm_lathe([(0.0, 3.27), (0.15, 3.30), (0.10, 3.305)], 12), M_VIO, MX((RX, 0, RZ)))
slate_roof([(0.17, 3.51), (0.265, 3.465), (0.25, 3.49), (0.19, 3.58), (0.13, 3.72), (0.07, 3.86), (0.0, 3.99)], RX, RZ, part=FC)
add(FC, bm_lathe([(0.018, 3.95), (0.022, 4.0), (0.008, 4.03), (0.0, 4.09)], 8), M_IRON, MX((RX, 0, RZ)))
add(FC, bm_prism(lancet(0.025, 0.08), -0.01, 0.004), M_WIN, MX((RX, 3.37, RZ + 0.255)), uvoff=False)
# --- floating buttress stones
STONES = [('Float_Stone_A', (1.21, 2.86, 0.52), 0.15), ('Float_Stone_B', (1.50, 3.04, 0.36), 0.12),
          ('Float_Stone_C', (1.42, 2.78, -0.30), 0.14), ('Float_Stone_D', (1.12, 3.06, -0.28), 0.11)]
for i, (nm, c, sz) in enumerate(STONES):
    P = Part(nm, c)
    rr = random.Random(300 + i)
    bm = bm_box(sz, sz * 0.75, sz * 0.9)
    for v in bm.verts:
        v.co += Vector((rr.uniform(-1, 1), rr.uniform(-1, 1), rr.uniform(-1, 1))) * sz * 0.12
    bevel(bm, sz * 0.08, 2)
    add(P, bm, M_STONE, MX(c, (rr.uniform(-0.5, 0.5), rr.uniform(0, 3), rr.uniform(-0.4, 0.4))))
    add(P, bm_lathe([(0.0, -0.01), (sz * 0.35, 0.0), (0.0, 0.006)], 8), M_VIO, MX((c[0], c[1] - sz * 0.42, c[2])))

# ================================================================ OBJECTS
print('CBK: creating objects')
root = bpy.data.objects.new('Cloudbreak_Keep', None)
bpy.context.scene.collection.objects.link(root)
OBJ = {}
for P in PARTS:
    P.bm.transform(R90)
    bmesh.ops.triangulate(P.bm, faces=P.bm.faces[:], quad_method='BEAUTY', ngon_method='BEAUTY')
    me = bpy.data.meshes.new(P.name + '_mesh')
    P.bm.to_mesh(me); P.bm.free()
    for m in P.mats:
        me.materials.append(MATS[m])
    try:
        me.set_sharp_from_angle(angle=math.radians(34))
    except Exception as e:
        print('sharp fail', e)
    try:
        me.color_attributes.active_color_name = 'COLOR_0'
        me.color_attributes.render_color_index = 0
    except Exception:
        pass
    ob = bpy.data.objects.new(P.name, me)
    bpy.context.scene.collection.objects.link(ob)
    par = OBJ[P.parent.name] if P.parent else root
    ob.parent = par
    rel = P.pivot - (P.parent.pivot if P.parent else Vector((0, 0, 0)))
    ob.location = conv(rel)
    OBJ[P.name] = ob
bpy.context.view_layer.update()

# ---------------------------------------------------------------- AO bake into COLOR_0
print('CBK: baking vertex AO')
allv = []; allp = []
for ob in OBJ.values():
    mw = ob.matrix_world
    base = len(allv)
    allv.extend([mw @ v.co for v in ob.data.vertices])
    allp.extend([tuple(base + i for i in p.vertices) for p in ob.data.polygons])
bvh = BVHTree.FromPolygons(allv, allp, all_triangles=False, epsilon=0.0)
DIRS = []
K = 14
for i in range(K):
    z = math.sqrt((i + 0.5) / K); r = math.sqrt(1 - z * z); a = i * 2.39996
    DIRS.append(Vector((r * math.cos(a), r * math.sin(a), z)))
for ob in OBJ.values():
    me = ob.data; mw = ob.matrix_world; m3 = mw.to_3x3()
    ao = np.ones(len(me.vertices))
    for v in me.vertices:
        p = mw @ v.co; n = (m3 @ v.normal).normalized()
        t = n.orthogonal().normalized(); b = n.cross(t)
        occ = 0.0
        o = p + n * 0.004
        for d in DIRS:
            w = t * d.x + b * d.y + n * d.z
            hit = bvh.ray_cast(o, w, 0.45)
            if hit[0] is not None:
                occ += 1.0 - hit[3] / 0.45 * 0.6
        a = 1.0 - 0.85 * occ / K
        zup = p.z  # blender Z = Godot Y
        grime = 0.72 + 0.28 * min(1.0, zup / 0.6)
        ao[v.index] = max(0.18, a * grime)
    attr = me.color_attributes.get('COLOR_0')
    if attr is None:
        continue
    nl = len(me.loops)
    cols = np.zeros(nl * 4, dtype=np.float32)
    attr.data.foreach_get('color', cols)
    cols = cols.reshape(nl, 4)
    vidx = np.zeros(nl, dtype=np.int64)
    me.loops.foreach_get('vertex_index', vidx)
    cols[:, :3] *= ao[vidx][:, None]
    attr.data.foreach_set('color', cols.ravel())

# ---------------------------------------------------------------- checks (Godot space)
def gpt(v):
    return (v.x, v.z, -v.y)
mn = [9, 9, 9]; mx_ = [-9, -9, -9]; viol = 0; tris = 0
for ob in OBJ.values():
    mw = ob.matrix_world
    for v in ob.data.vertices:
        x, y, z = gpt(mw @ v.co)
        for i, c in enumerate((x, y, z)):
            mn[i] = min(mn[i], c); mx_[i] = max(mx_[i], c)
        inhole = (abs(x) < 0.835 and 0.045 < y < 1.94) or (y >= 1.94 and x * x + (y - 1.94) ** 2 < 0.835 ** 2)
        if inhole and -0.6 < z < 0.75:
            viol += 1
    me = ob.data
    me.calc_loop_triangles()
    tris += len(me.loop_triangles)
print('CBK bounds godot min', [round(c, 3) for c in mn], 'max', [round(c, 3) for c in mx_])
print('CBK aperture violations', viol, 'triangles', tris)

# ---------------------------------------------------------------- export
print('CBK: exporting')
kw = dict(filepath=GLB, export_format='GLB', export_yup=True, export_apply=False, export_animations=False,
          export_cameras=False, export_lights=False, export_normals=True, export_tangents=True,
          export_texcoords=True, export_materials='EXPORT', export_image_format='AUTO', use_selection=False)
try:
    bpy.ops.export_scene.gltf(**kw, export_vertex_color='ACTIVE')
except TypeError:
    bpy.ops.export_scene.gltf(**kw, export_colors=True)

# ---------------------------------------------------------------- motion list
motions = [
    {"node": "Portcullis_Grille", "kind": "slide", "axis": [0, 1, 0], "speed": 1.0, "amount": 0.18, "phase": 0},
    {"node": "Portcullis_Grille", "kind": "bob", "axis": [0, 1, 0], "speed": 2.2, "amount": 0.006, "phase": 0, "boost": 1.5},
    {"node": "Winch_Wheel_L", "kind": "turn", "axis": [0, 0, 1], "speed": -0.45, "amount": 1, "phase": 0, "boost": 3.0},
    {"node": "Winch_Wheel_R", "kind": "turn", "axis": [0, 0, 1], "speed": 0.45, "amount": 1, "phase": 0, "boost": 3.0},
    {"node": "Gargoyle_L", "kind": "open", "axis": [0, 1, 0], "speed": 1.0, "amount": 0.38, "phase": 0},
    {"node": "Gargoyle_R", "kind": "open", "axis": [0, 1, 0], "speed": 1.0, "amount": -0.38, "phase": 0},
    {"node": "Gargoyle_L", "kind": "swing", "axis": [1, 0, 0], "speed": 0.9, "amount": 0.035, "phase": 0, "boost": 0.6},
    {"node": "Gargoyle_R", "kind": "swing", "axis": [1, 0, 0], "speed": 0.9, "amount": 0.035, "phase": 1.6, "boost": 0.6},
    {"node": "Crown_Storm_Halo", "kind": "turn", "axis": [0, 1, 0], "speed": 0.55, "amount": 1, "phase": 0, "boost": 2.0},
    {"node": "Banner_L", "kind": "swing", "axis": [1, 0, 0], "speed": 1.1, "amount": 0.07, "phase": 0, "boost": 0.8},
    {"node": "Banner_L", "kind": "swing", "axis": [0, 0, 1], "speed": 0.7, "amount": 0.03, "phase": 1.0},
    {"node": "Banner_R", "kind": "swing", "axis": [1, 0, 0], "speed": 1.25, "amount": 0.08, "phase": 2.1, "boost": 0.8},
    {"node": "Banner_R", "kind": "swing", "axis": [0, 0, 1], "speed": 0.8, "amount": 0.03, "phase": 0.4},
    {"node": "Floating_Turret_Cap", "kind": "bob", "axis": [0, 1, 0], "speed": 0.8, "amount": 0.035, "phase": 0, "boost": 0.5},
    {"node": "Floating_Turret_Cap", "kind": "slide", "axis": [0, 1, 0], "speed": 1.0, "amount": 0.08, "phase": 0},
    {"node": "Floating_Turret_Cap", "kind": "swing", "axis": [0, 1, 0], "speed": 0.35, "amount": 0.12, "phase": 0.7},
    {"node": "Storm_Arcs", "kind": "pulse", "axis": [0, 1, 0], "speed": 9.0, "amount": 0.025, "phase": 0, "boost": 1.0},
    {"node": "CBK_Storm_Violet_Glow", "kind": "glow", "speed": 3.1, "amount": 0.45, "phase": 0, "boost": 1.5},
    {"node": "CBK_Rim_Trim_Glow", "kind": "glow", "speed": 1.3, "amount": 0.25, "phase": 0.5, "boost": 1.0},
    {"node": "CBK_Window_Amber_Glow", "kind": "glow", "speed": 0.7, "amount": 0.12, "phase": 1.2},
    {"node": "CBK_Niche_Violet_Glow", "kind": "glow", "speed": 1.9, "amount": 0.35, "phase": 2.0, "boost": 1.2},
]
for name, side in WINGS:
    outer = name.endswith('Outer')
    amt = (0.95 if outer else 0.45) * (-side)
    motions.append({"node": name, "kind": "open", "axis": [0, 0, 1], "speed": 1.0, "amount": round(amt, 3), "phase": 0})
    motions.append({"node": name, "kind": "swing", "axis": [0, 0, 1], "speed": 1.4, "amount": 0.05 * (-side),
                    "phase": 0.0 if outer else 1.2, "boost": 1.0})
for i, (nm, c, sz) in enumerate(STONES):
    motions.append({"node": nm, "kind": "bob", "axis": [0, 1, 0], "speed": 0.7 + 0.13 * i, "amount": 0.04 + 0.01 * (i % 2),
                    "phase": 1.3 * i, "boost": 0.8})
    motions.append({"node": nm, "kind": "turn", "axis": [0, 1, 0], "speed": 0.12 * (1 if i % 2 else -1), "amount": 1,
                    "phase": 0, "boost": 1.5})
with open(os.path.join(OUT, 'cloudbreak_keep.json'), 'w') as f:
    json.dump(motions, f, indent=1)

# ---------------------------------------------------------------- GLB inspection
with open(GLB, 'rb') as f:
    data = f.read()
jl = struct.unpack('<I', data[12:16])[0]
gj = json.loads(data[20:20 + jl])
gt = 0
for m in gj['meshes']:
    for pr in m['primitives']:
        gt += gj['accessors'][pr['indices']]['count'] // 3
prims = sum(len(m['primitives']) for m in gj['meshes'])
has_col = all('COLOR_0' in pr['attributes'] for m in gj['meshes'] for pr in m['primitives'])
print('CBK GLB bytes', len(data), 'tris', gt, 'draw primitives', prims, 'nodes', len(gj['nodes']),
      'images', len(gj.get('images', [])), 'COLOR_0 everywhere', has_col)
print('CBK materials', [m['name'] for m in gj['materials']])
print('CBK nodes', [n['name'] for n in gj['nodes']])
