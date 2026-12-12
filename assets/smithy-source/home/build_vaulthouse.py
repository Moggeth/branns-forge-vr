# Deterministic builder for hall_bay.glb + gallery_entry.glb (Brann's Forge armory vaulthouse).
# Run: blender -b -t 3 --factory-startup --python-exit-code 1 -P src/build_vaulthouse.py
# Authoring is in Godot metres (X right, Y up, +Z front); G() converts to Blender (X,-Z,Y).
import bpy, bmesh, math, os
import numpy as np
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "output")
os.makedirs(OUT, exist_ok=True)
PI = math.pi
I4 = Matrix.Identity(4)

def G(v):
    return Vector((v[0], -v[2], v[1]))

def TR(x=0, y=0, z=0):
    return Matrix.Translation((x, y, z))

def RX(a): return Matrix.Rotation(a, 4, 'X')
def RY(a): return Matrix.Rotation(a, 4, 'Y')
def RZ(a): return Matrix.Rotation(a, 4, 'Z')
def SX(): return Matrix.Diagonal((-1, 1, 1, 1))

# ------------------------------------------------------------------ textures
def vnoise(n, cells, seed):
    g = np.random.default_rng(seed).random((cells, cells))
    x = np.arange(n) * cells / n
    i = np.floor(x).astype(int); f = x - i; f = f * f * (3 - 2 * f); i1 = (i + 1) % cells
    a = g[np.ix_(i, i)]; b = g[np.ix_(i, i1)]; c = g[np.ix_(i1, i)]; d = g[np.ix_(i1, i1)]
    fy = f[:, None]; fx = f[None, :]
    return a * (1 - fx) * (1 - fy) + b * fx * (1 - fy) + c * (1 - fx) * fy + d * fx * fy

def fbm(n, seed, base=4, octs=4):
    s = np.zeros((n, n)); amp = 1.0; tot = 0
    for k in range(octs):
        s += vnoise(n, base * 2 ** k, seed + k) * amp; tot += amp; amp *= 0.5
    return s / tot

def hexc(h):
    h = h.lstrip('#'); return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])

def mix(a, b, t):
    t = np.clip(t, 0, 1)[..., None]; return a * (1 - t) + b * t

def sstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1); return t * t * (3 - 2 * t)

def make_image(name, rgb):
    n = rgb.shape[0]
    img = bpy.data.images.new(name, n, n, alpha=False)
    rgba = np.ones((n, n, 4), dtype=np.float32)
    rgba[..., :3] = np.clip(rgb, 0, 1)
    img.pixels.foreach_set(rgba[::-1].ravel())  # row 0 = top
    img.file_format = 'PNG'
    img.pack()
    return img

def tex_floor(N=1024):
    c = (np.arange(N) + 0.5) / N * 6 - 3
    X = c[None, :].repeat(N, 0); Z = c[:, None].repeat(N, 1)
    grit = fbm(N, 11, 16, 4)
    big = fbm(N, 21, 4, 3)
    # parquet: alternating blue-slate squares and honey-oak basketweave
    ix = np.floor((X + 3) / 0.5).astype(int); iz = np.floor((Z + 3) / 0.5).astype(int)
    fx = (X + 3) / 0.5 - ix; fz = (Z + 3) / 0.5 - iz
    h = ((ix * 73856093) ^ (iz * 19349663)) % 997 / 997.0
    slate = mix(hexc('3e4b58'), hexc('566778'), h * 0.7 + grit * 0.6)
    slate = mix(slate, hexc('2f3a45'), sstep(0.55, 0.8, big) * 0.5)
    vert = ((ix + iz) // 2) % 2 == 0
    pl = np.where(vert, fx, fz) * 4; plank = np.floor(pl); pf = pl - plank
    along = np.where(vert, fz, fx)
    grain = np.sin((along * 9 + fbm(N, 31, 8, 3) * 3 + plank * 1.7) * 2 * PI) * 0.5 + 0.5
    oak = mix(hexc('7a4c24'), hexc('b07a40'), 0.35 + 0.35 * grain + 0.3 * ((plank * 0.37 + h) % 1))
    oak = oak * (0.82 + 0.18 * sstep(0.0, 0.06, np.minimum(pf, 1 - pf)))[..., None]
    chk = (ix + iz) % 2 == 0
    col = np.where(chk[..., None], slate, oak)
    d = np.minimum(np.minimum(fx, 1 - fx), np.minimum(fz, 1 - fz)) * 0.5
    col = col * (0.62 + 0.38 * sstep(0.004, 0.03, d))[..., None]
    col = mix(col, hexc('1c1814'), 1 - sstep(0.003, 0.006, d))
    az = np.abs(Z)
    # brass inlay margins of the cabinet zone and the tile border band
    border = az > 2.9
    col = np.where(border[..., None], mix(hexc('2c3540'), hexc('3b4652'), grit), col)
    for z0, w in ((1.02, 0.025), (2.9, 0.022), (2.97, 0.012)):
        m = np.abs(az - z0) < w / 2
        col = np.where(m[..., None], mix(hexc('8a5e2a'), hexc('c08a45'), grit), col)
    # garnet runner along local X
    run = az < 0.9
    field = mix(hexc('5e1418'), hexc('8a2a2a'), grit * 0.7 + big * 0.3)
    mx = ((X + 3) % 1.5) - 0.75
    lz = np.abs(mx) / 0.62 + az / 0.62
    field = np.where((lz < 1.0)[..., None], mix(hexc('163c42'), hexc('245a5e'), grit), field)
    field = np.where((np.abs(lz - 1.0) < 0.05)[..., None], hexc('c9a463'), field)
    r = np.sqrt(mx ** 2 + Z ** 2); th = np.arctan2(Z, mx)
    star = r < 0.24 * (0.45 + 0.55 * np.abs(np.cos(4 * th)) ** 3)
    field = np.where(star[..., None], mix(hexc('d8c49a'), hexc('e3d2aa'), grit), field)
    field = np.where((r < 0.06)[..., None], hexc('a8642e'), field)
    dots = (np.abs(((X + 3) % 0.5) - 0.25) < 0.03) & (np.abs(az - 0.56) < 0.03) & (lz > 1.1)
    field = np.where(dots[..., None], hexc('c9a463'), field)
    bnd = (az > 0.74) & (az < 0.9)
    bm = (np.abs(((X + 3) % 0.25) - 0.125) / 0.08 + np.abs(az - 0.82) / 0.06) < 1
    bandc = np.where(bm[..., None], hexc('1f4a4f'), mix(hexc('b8925a'), hexc('cdb07a'), grit))
    field = np.where(bnd[..., None], bandc, field)
    field = np.where((np.abs(az - 0.72) < 0.012)[..., None], hexc('9a6630'), field)
    field = field * (0.88 + 0.12 * grit)[..., None]
    col = np.where(run[..., None], field, col)
    return col * (0.9 + 0.1 * grit)[..., None]

def tex_wood(N, dark, seed):
    y = np.arange(N)[:, None] / N
    w = fbm(N, seed, 4, 4)
    g = np.sin((y * 14 + w * 4) * 2 * PI) * 0.5 + 0.5
    g2 = fbm(N, seed + 9, 32, 2)
    a, b = (hexc('3a2412'), hexc('6a4422')) if dark else (hexc('7c4e26'), hexc('b88448'))
    return mix(a, b, 0.25 + 0.45 * g + 0.3 * g2) * (0.85 + 0.15 * w)[..., None]

def tex_slate(N, seed):
    w = fbm(N, seed, 4, 5); s = fbm(N, seed + 5, 32, 2)
    y = np.arange(N)[:, None] / N
    strata = np.sin((y * 6 + w * 2) * 2 * PI) * 0.5 + 0.5
    return mix(hexc('344150'), hexc('5d6e80'), 0.3 * w + 0.4 * s + 0.3 * strata)

def tex_shingle(N, seed):
    yy, xx = np.mgrid[0:N, 0:N] / N
    rows = 8; row = np.floor(yy * rows); fy = yy * rows - row
    off = (row % 2) * 0.5; fx = (xx * rows / 2 + off) % 1
    d = np.sqrt((fx - 0.5) ** 2 + (fy * 0.8) ** 2)
    edge = sstep(0.38, 0.5, d)
    w = fbm(N, seed, 4, 4); s = fbm(N, seed + 3, 32, 2)
    h = ((row * 31 + np.floor(xx * rows / 2 + off) * 17) % 7) / 7
    c = mix(hexc('163d42'), hexc('2c6366'), 0.4 * w + 0.3 * h + 0.3 * (1 - fy))
    c = mix(c, hexc('5a8a78'), sstep(0.7, 0.95, s) * 0.35)
    return c * (1 - 0.55 * edge)[..., None]

def tex_ceiling(N, seed):
    yy, xx = np.mgrid[0:N, 0:N] / N
    w = fbm(N, seed, 4, 4)
    c = mix(hexc('163236'), hexc('245055'), w)
    mx = (xx % 0.5) - 0.25; my = (yy % 0.5) - 0.25
    r = np.sqrt(mx ** 2 + my ** 2); th = np.arctan2(my, mx)
    star = r < 0.07 * (0.4 + 0.6 * np.abs(np.cos(4 * th)) ** 4)
    c = np.where(star[..., None], hexc('cdb88c'), c)
    return c

def tex_leaf(N, seed):
    w = fbm(N, seed, 8, 4); s = fbm(N, seed + 2, 32, 2)
    return mix(hexc('1f3a1c'), hexc('5a7a2a'), 0.5 * w + 0.5 * s)

MATS = {}
def material(name, color=None, img=None, rough=0.7, metal=0.0, emit=None, estr=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if img is not None:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = img
        nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
    else:
        c = hexc(color); b.inputs['Base Color'].default_value = (*[x ** 2.2 for x in c], 1)
    if emit:
        c = hexc(emit); b.inputs['Emission Color'].default_value = (*[x ** 2.2 for x in c], 1)
        b.inputs['Emission Strength'].default_value = estr
    m.use_backface_culling = False
    MATS[name] = m
    return m

def build_materials():
    material('floor_parquet', img=make_image('hall_floor_parquet', tex_floor()), rough=0.62)
    material('honey_oak', img=make_image('honey_oak', tex_wood(256, False, 41)), rough=0.6)
    material('dark_oak', img=make_image('dark_oak', tex_wood(256, True, 51)), rough=0.65)
    material('blue_slate', img=make_image('blue_slate', tex_slate(256, 61)), rough=0.75)
    material('teal_glaze_roof', img=make_image('teal_shingle', tex_shingle(256, 71)), rough=0.45)
    material('ceiling_paint', img=make_image('ceiling_stars', tex_ceiling(256, 81)), rough=0.8)
    material('beaten_copper', '#b06a34', rough=0.38, metal=0.85)
    material('wrought_iron', '#2a2420', rough=0.55, metal=0.6)
    material('garnet_cloth', '#7a1c22', rough=0.9)
    material('ivory_relief', '#dccb9f', rough=0.6)
    material('lamp_glass', '#f0b060', rough=0.25, emit='#ff9a40', estr=2.2)
    material('laurel', img=make_image('laurel', tex_leaf(128, 91)), rough=0.7)

# ------------------------------------------------------------------ geometry
BMS = {}
def bm_of(m):
    if m not in BMS: BMS[m] = bmesh.new()
    return BMS[m]

def add(m, verts, faces, M=I4, smooth=False):
    bm = bm_of(m)
    flip = M.to_3x3().determinant() < 0
    vs = [bm.verts.new(G(M @ Vector(v))) for v in verts]
    for f in faces:
        if flip: f = list(reversed(f))
        try:
            nf = bm.faces.new([vs[i] for i in f]); nf.smooth = smooth
        except ValueError:
            pass

def box(m, c, s, M=I4, bev=0.0):
    t = bmesh.new(); bmesh.ops.create_cube(t, size=1.0)
    for v in t.verts: v.co = Vector((v.co.x * s[0], v.co.y * s[1], v.co.z * s[2]))
    if bev > 0:
        bmesh.ops.bevel(t, geom=list(t.edges), offset=min(bev, min(s) * 0.45), offset_type='OFFSET',
                        segments=1, profile=0.5, affect='EDGES')
    vi = {v: i for i, v in enumerate(t.verts)}
    verts = [tuple(v.co) for v in t.verts]; faces = [[vi[v] for v in f.verts] for f in t.faces]
    t.free()
    add(m, verts, faces, M @ TR(*c))

def lathe(m, prof, c=(0, 0, 0), segs=12, M=I4, smooth=True, phase=0.0, sx=1.0, sz=1.0):
    verts = []; rings = []
    for r, y in prof:
        if r <= 1e-6:
            rings.append([len(verts)]); verts.append((0, y, 0))
        else:
            ring = []
            for i in range(segs):
                a = phase + 2 * PI * i / segs
                ring.append(len(verts)); verts.append((r * math.cos(a) * sx, y, r * math.sin(a) * sz))
            rings.append(ring)
    faces = []
    for A, B in zip(rings, rings[1:]):
        if len(A) == 1 and len(B) == 1: continue
        for i in range(segs):
            j = (i + 1) % segs
            if len(A) == 1: faces.append([A[0], B[i], B[j]])
            elif len(B) == 1: faces.append([B[0], A[j], A[i]])
            else: faces.append([A[i], B[i], B[j], A[j]])
    add(m, verts, faces, M @ TR(*c), smooth)

def tube(m, pts, radius, nrm=(0, 0, 1), sides=6, M=I4, smooth=True, sy=1.0, caps=True):
    """Sweep along pts; radius may be float or callable(t). sy scales the in-plane axis."""
    n = len(pts); P = [Vector(p) for p in pts]; N0 = Vector(nrm).normalized()
    verts = []; faces = []
    for k, p in enumerate(P):
        t = (P[min(k + 1, n - 1)] - P[max(k - 1, 0)]).normalized()
        a = N0 - t * N0.dot(t)
        if a.length < 1e-4: a = Vector((0, 1, 0)) - t * t.y
        a.normalize(); b = t.cross(a).normalized()
        r = radius(k / (n - 1)) if callable(radius) else radius
        for s in range(sides):
            ang = 2 * PI * s / sides + PI / sides
            q = p + a * math.cos(ang) * r + b * math.sin(ang) * r * sy
            verts.append(tuple(q))
    for k in range(n - 1):
        for s in range(sides):
            s2 = (s + 1) % sides
            faces.append([k * sides + s, k * sides + s2, (k + 1) * sides + s2, (k + 1) * sides + s])
    if caps:
        faces.append(list(reversed(range(sides))))
        faces.append([(n - 1) * sides + s for s in range(sides)])
    add(m, verts, faces, M, smooth)

def slab(m, pts, depth, M=I4):
    """2D polygon in local XY, extruded along +Z by depth."""
    area = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))
    if area < 0: pts = list(reversed(pts))
    n = len(pts)
    verts = [(x, y, 0) for x, y in pts] + [(x, y, depth) for x, y in pts]
    faces = [list(range(n, 2 * n)), list(reversed(range(n)))]
    for i in range(n):
        j = (i + 1) % n; faces.append([i, j, n + j, n + i])
    add(m, verts, faces, M)

def arc(cx, cy, r, a0, a1, n):
    return [(cx + r * math.cos(a0 + (a1 - a0) * i / n), cy + r * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]

def star_pts(r, ri, k=8, rot=PI / 2):
    return [((r if i % 2 == 0 else ri) * math.cos(rot + PI * i / k), (r if i % 2 == 0 else ri) * math.sin(rot + PI * i / k)) for i in range(2 * k)]

def sunburst(c, r, M=I4, rays=12, depth=0.03):
    """Ivory/copper sunburst facing local +Z at c."""
    T = M @ TR(*c)
    lathe('beaten_copper', [(0, 0), (r * 0.42, 0), (r * 0.42, depth), (r * 0.3, depth * 1.8), (0, depth * 2.2)],
          segs=16, M=T @ RX(PI / 2))
    slab('ivory_relief', star_pts(r * 0.3, r * 0.13), depth * 2.4, T)
    for i in range(rays):
        a = 2 * PI * i / rays; L = r if i % 2 == 0 else r * 0.72; w = 0.09 * r
        p = [(math.cos(a) * r * 0.44 - math.sin(a) * w, math.sin(a) * r * 0.44 + math.cos(a) * w),
             (math.cos(a) * L, math.sin(a) * L),
             (math.cos(a) * r * 0.44 + math.sin(a) * w, math.sin(a) * r * 0.44 - math.cos(a) * w)]
        slab('ivory_relief' if i % 2 == 0 else 'beaten_copper', p, depth, T)

def finial(c, h, M=I4, mat='beaten_copper', star=True):
    s = h
    lathe(mat, [(0, 0), (0.07 * s, 0), (0.09 * s, 0.05 * s), (0.05 * s, 0.12 * s), (0.11 * s, 0.25 * s),
                (0.09 * s, 0.34 * s), (0.03 * s, 0.4 * s), (0.02 * s, 0.75 * s), (0, 0.8 * s)], c, 10, M)
    if star:
        slab('ivory_relief', star_pts(0.12 * s, 0.05 * s, 8), 0.025, M @ TR(c[0], c[1] + 0.8 * s, c[2] - 0.0125))

def tassel(c, L, M=I4):
    lathe('beaten_copper', [(0, 0), (0.035, -0.01), (0.05, -0.06), (0.03, -0.1), (0, -0.11)], c, 8, M)
    lathe('garnet_cloth', [(0.025, -0.1), (0.05, -0.2), (0.08, -L), (0, -L - 0.01)], c, 8, M)

def bake_uvs(name_scale):
    for m, bm in BMS.items():
        uv = bm.loops.layers.uv.verify(); bm.normal_update()
        s = name_scale.get(m, 1.0)
        for f in bm.faces:
            if m == 'floor_parquet':
                for l in f.loops:
                    x, gz = l.vert.co.x, -l.vert.co.y
                    l[uv].uv = ((x + 3) / 6, (gz + 3) / 6)
                continue
            n = f.normal
            if abs(n.z) > 0.92: t1 = Vector((1, 0, 0))
            else: t1 = Vector((0, 0, 1)).cross(n).normalized()
            t2 = n.cross(t1)
            for l in f.loops:
                l[uv].uv = (l.vert.co.dot(t1) * s, l.vert.co.dot(t2) * s)

def export(name, scale):
    bake_uvs(scale)
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    tris = 0; objs = []
    for m, bm in BMS.items():
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        tris += len(bm.faces)
        me = bpy.data.meshes.new(f"{name}_{m}"); bm.to_mesh(me); bm.free()
        me.materials.append(MATS[m])
        ob = bpy.data.objects.new(f"{name}_{m}", me); bpy.context.scene.collection.objects.link(ob); objs.append(ob)
    BMS.clear()
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    path = os.path.join(OUT, name + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True,
                              export_yup=True, export_apply=True, export_materials='EXPORT')
    print(f"[vaulthouse] {name}: {tris} tris, {len(objs)} surfaces -> {path}")
    return tris, len(objs)

# ------------------------------------------------------------------ hall bay
def hall_bay():
    # inset floor, top y=0.032, exact 6x6
    box('floor_parquet', (0, 0.016, 0), (6.0, 0.032, 6.0))
    P = 2.84; EAVE = 3.95; APEX = 5.45
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * P, sz * P
            box('blue_slate', (x, 0.18, z), (0.32, 0.30, 0.32), bev=0.03)
            lathe('dark_oak', [(0.15, 0.33), (0.17, 0.36), (0.13, 0.42), (0.12, 0.5)], (x, 0, z), 8, phase=PI / 8, smooth=False)
            lathe('honey_oak', [(0.12, 0.5), (0.12, 2.95)], (x, 0, z), 8, phase=PI / 8, smooth=False)
            for yb in (0.95, 2.2):
                lathe('beaten_copper', [(0.125, yb), (0.135, yb + 0.02), (0.135, yb + 0.06), (0.125, yb + 0.08)], (x, 0, z), 8, phase=PI / 8)
            lathe('dark_oak', [(0.12, 2.95), (0.15, 3.02), (0.2, 3.14), (0.22, 3.2)], (x, 0, z), 8, phase=PI / 8, smooth=False)
            box('dark_oak', (x, 3.25, z), (0.4, 0.1, 0.4), bev=0.02)
            box('honey_oak', (x, 3.6, z), (0.2, 0.6, 0.2), bev=0.02)
            lathe('beaten_copper', [(0, 3.9), (0.06, 3.92), (0.03, 3.98)], (x - sx * 0.1, 0, z - sz * 0.1), 6)
    # ring beams + arch braces with coffered spandrels on all four edges
    for edge in range(4):
        R = RY(edge * PI / 2)  # edge plane z = +P in local frame
        box('dark_oak', (0, 3.85, P), (5.9, 0.2, 0.22), R, bev=0.025)
        box('beaten_copper', (0, 3.96, P + 0.0), (5.9, 0.03, 0.26), R)
        box('honey_oak', (0, 3.71, P), (5.5, 0.08, 0.16), R, bev=0.015)
        # segmental arch from posts (y 3.05) to crown (3.55)
        span = 2.72; rise = 0.5
        rr = (span ** 2 + rise ** 2) / (2 * rise); cy = 3.55 - rr
        a0 = math.acos(span / rr)
        pts = [(math.cos(a) * rr, cy + math.sin(a) * rr, P) for a in [a0 + (PI - 2 * a0) * i / 16 for i in range(17)]]
        tube('honey_oak', pts, 0.075, nrm=(0, 0, 1), sides=4, M=R, smooth=False, sy=1.0)
        tube('beaten_copper', [(x, y - 0.075, z + 0.0) for x, y, z in pts], 0.022, sides=4, M=R, smooth=False)
        # spandrel boards (two per edge) with coffer frames
        for side in (-1, 1):
            poly = [(side * 2.72, 3.12), (side * 2.72, 3.67)]
            arcp = [(math.cos(a) * rr, cy + math.sin(a) * rr + 0.07) for a in [a0 + (PI - 2 * a0) * i / 16 for i in range(17)]]
            arcp = [p for p in arcp if p[0] * side > 0.25]
            if side > 0: arcp = list(reversed(arcp))
            poly += [(side * 0.25, 3.67)] + list(reversed(arcp)) if side < 0 else [(side * 0.25, 3.67)] + arcp
            slab('dark_oak', [(x, y) for x, y in poly], 0.06, R @ TR(0, 0, P - 0.03))
            for fz in (P + 0.035, P - 0.035):
                for cxp in (1.1, 2.0):
                    yb = cy + math.sqrt(max(rr ** 2 - cxp ** 2, 0)) + 0.1
                    hgt = 3.63 - yb
                    if hgt > 0.08:
                        box('honey_oak', (side * cxp, yb + hgt / 2, fz), (0.62, hgt, 0.02), R)
                        box('dark_oak', (side * cxp, yb + hgt / 2, fz + math.copysign(0.012, fz - P)), (0.48, max(hgt - 0.08, 0.03), 0.02), R)
                lathe('beaten_copper', [(0, 0), (0.06, 0), (0.05, 0.03), (0, 0.04)], (side * 2.5, 3.52, fz), 8, R @ TR(0, 0, 0) @ TR(0, 0, 0), smooth=True)
        # keystone
        for fz in (P + 0.08, P - 0.08):
            slab('blue_slate', [(-0.12, 3.47), (0.12, 3.47), (0.16, 3.74), (-0.16, 3.74)], 0.04, R @ TR(0, 0, fz - 0.02))
    # textile crests on the cabinet walls (z edges), inner faces
    for sz in (-1, 1):
        R = RY(0 if sz > 0 else PI)
        zf = P - 0.15
        tube('beaten_copper', [(-0.48, 3.66, zf), (0.48, 3.66, zf)], 0.02, sides=6, M=R)
        for sx in (-1, 1): lathe('beaten_copper', [(0, 0), (0.03, 0), (0, 0.06)], (sx * 0.5, 3.66, zf), 6, R @ TR(sx * 0.5, 3.66, zf) @ RZ(-sx * PI / 2) @ TR(-sx * 0.5, -3.66, -zf))
        ban = [(-0.36, 3.64), (0.36, 3.64), (0.36, 3.05), (0.0, 2.9), (-0.36, 3.05)]
        slab('garnet_cloth', ban, 0.02, R @ TR(0, 0, zf - 0.03) @ RY(PI))
        slab('ivory_relief', [(-0.3, 3.6), (0.3, 3.6), (0.3, 3.57), (-0.3, 3.57)], 0.01, R @ TR(0, 0, zf - 0.035) @ RY(PI))
        slab('beaten_copper', [(-0.36, 3.05), (0.0, 2.9), (0.36, 3.05), (0.36, 3.08), (0.0, 2.935), (-0.36, 3.08)], 0.01, R @ TR(0, 0, zf - 0.035) @ RY(PI))
        sunburst((0, 3.3, -(zf - 0.04)), 0.22, R @ RY(PI), rays=12, depth=0.012)
    # pyramidal vault: teal shingle roof above, star-painted coffered ceiling below
    a_o, a_i = 3.0, 0.45; e_y, t_y = EAVE + 0.04, APEX + 0.16
    for k in range(4):
        R = RY(k * PI / 2)
        add('teal_glaze_roof', [(-a_o, e_y, a_o), (a_o, e_y, a_o), (a_i, t_y, a_i), (-a_i, t_y, a_i)], [[0, 1, 2, 3]], R)
        add('ceiling_paint', [(-2.86, EAVE + 0.0, 2.86), (-0.4, APEX, 0.4), (0.4, APEX, 0.4), (2.86, EAVE, 2.86)], [[0, 1, 2, 3]], R)
        box('beaten_copper', (0, EAVE + 0.0, 2.975), (6.0, 0.14, 0.05), R)
        # copper hip cap + oak ribs below (diagonal, midline, two coffer rings)
        tube('beaten_copper', [(a_o, e_y + 0.03, a_o), (a_i, t_y + 0.03, a_i)], 0.05, sides=5, M=R)
        tube('honey_oak', [(2.8, EAVE - 0.06, 2.8), (0.42, APEX - 0.06, 0.42)], 0.06, sides=4, M=R, smooth=False)
        tube('dark_oak', [(0, EAVE - 0.05, 2.86), (0, APEX - 0.05, 0.4)], 0.05, sides=4, M=R, smooth=False)
        for f in (0.36, 0.68):
            a = 2.86 + (0.4 - 2.86) * f; y = EAVE + (APEX - EAVE) * f - 0.05
            tube('dark_oak', [(-a, y, a), (a, y, a)], 0.045, sides=4, M=R, smooth=False)
            lathe('beaten_copper', [(0, y - 0.09), (0.07, y - 0.06), (0.05, y - 0.02)], (0, 0, a), 8, R)
    add('ceiling_paint', [(-0.4, APEX, -0.4), (-0.4, APEX, 0.4), (0.4, APEX, 0.4), (0.4, APEX, -0.4)], [[0, 1, 2, 3]])
    add('teal_glaze_roof', [(-a_i, t_y, -a_i), (a_i, t_y, -a_i), (a_i, t_y, a_i), (-a_i, t_y, a_i)], [[0, 3, 2, 1]])
    # cupola lantern
    for i in range(8):
        a = 2 * PI * i / 8 + PI / 8
        tube('wrought_iron', [(0.36 * math.cos(a), t_y, 0.36 * math.sin(a)), (0.36 * math.cos(a), t_y + 0.42, 0.36 * math.sin(a))], 0.025, sides=4)
    lathe('lamp_glass', [(0.3, t_y + 0.02), (0.3, t_y + 0.4)], segs=8, smooth=False, phase=PI / 8)
    lathe('beaten_copper', [(0.46, t_y + 0.4), (0.5, t_y + 0.44), (0.4, t_y + 0.52), (0.2, t_y + 0.66), (0.1, t_y + 0.8), (0.04, t_y + 0.9), (0, t_y + 0.92)], segs=8, phase=PI / 8)
    finial((0, t_y + 0.9, 0), 0.6)
    # chandelier (lowest point 3.46 > 2.85; bay omni light at y 3.28 stays clear)
    tube('wrought_iron', [(0, APEX, 0), (0, 3.78, 0)], 0.016, sides=5)
    lathe('beaten_copper', [(0, APEX - 0.02), (0.18, APEX - 0.02), (0.12, APEX - 0.08), (0, APEX - 0.1)], segs=12)
    lathe('beaten_copper', [(0, 3.86), (0.06, 3.82), (0.11, 3.74), (0.07, 3.64), (0.04, 3.56), (0, 3.48)], segs=10)
    ring = [(0.78 * math.cos(2 * PI * i / 24), 3.62, 0.78 * math.sin(2 * PI * i / 24)) for i in range(25)]
    tube('wrought_iron', ring, 0.022, nrm=(0, 1, 0), sides=5, caps=False)
    ring2 = [(0.42 * math.cos(2 * PI * i / 16), 3.92, 0.42 * math.sin(2 * PI * i / 16)) for i in range(17)]
    tube('beaten_copper', ring2, 0.016, nrm=(0, 1, 0), sides=4, caps=False)
    for i in range(6):
        a = 2 * PI * i / 6
        ca, sa = math.cos(a), math.sin(a)
        arm = [(ca * r, 3.72 + 0.12 * math.sin(r / 0.78 * PI) - 0.1 * r / 0.78, sa * r) for r in [0.05 + 0.73 * k / 10 for k in range(11)]]
        tube('wrought_iron', arm, 0.016, nrm=(0, 1, 0), sides=4)
        curl = [(ca * (0.5 + 0.09 * math.cos(t)), 3.8 + 0.09 * math.sin(t), sa * (0.5 + 0.09 * math.cos(t))) for t in [k * 0.5 for k in range(12)]]
        tube('wrought_iron', [(ca * (0.42 + 0.0), 3.92, sa * 0.42)] + curl, 0.012, sides=4)
        tube('wrought_iron', [(ca * 0.42, 3.92, sa * 0.42), (ca * 0.78, 3.62, sa * 0.78)], 0.012, sides=4)
        lc = (ca * 0.78, 0, sa * 0.78)
        lathe('beaten_copper', [(0, 3.5), (0.05, 3.53), (0.07, 3.6), (0.06, 3.63)], lc, 8)
        lathe('lamp_glass', [(0.05, 3.63), (0.065, 3.7), (0.04, 3.8), (0.03, 3.82)], lc, 8)
        lathe('beaten_copper', [(0.05, 3.82), (0.035, 3.86), (0, 3.9)], lc, 8)
    # path lantern under the +X aisle arch crown (one per junction)
    lc = (P, 0, 0)
    tube('wrought_iron', [(P, 3.48, 0), (P, 3.3, 0)], 0.012, sides=4)
    lathe('beaten_copper', [(0, 3.3), (0.12, 3.26), (0.06, 3.22)], lc, 6, smooth=False)
    lathe('lamp_glass', [(0.07, 3.22), (0.08, 3.08), (0.05, 3.02)], lc, 6, smooth=False)
    lathe('wrought_iron', [(0.06, 3.02), (0.03, 2.98), (0, 2.96)], lc, 6)
    return export('hall_bay', {'teal_glaze_roof': 1.0, 'ceiling_paint': 0.8, 'honey_oak': 1.2, 'dark_oak': 1.2, 'blue_slate': 1.0})

# ------------------------------------------------------------------ gateway
def gallery_entry():
    PX, PZ = 2.84, -0.16
    SPR = 4.44; RIN = 2.48
    for sx in (-1, 1):
        x = sx * PX
        box('blue_slate', (x, 0.25, PZ), (0.94, 0.5, 1.04), bev=0.04)
        box('dark_oak', (x, 0.56, PZ), (0.84, 0.12, 0.96), bev=0.03)
        box('honey_oak', (x, 2.32, PZ), (0.72, 3.4, 0.84), bev=0.04)
        box('blue_slate', (x, 2.3, PZ + 0.42), (0.4, 2.9, 0.04), bev=0.01)
        for cx in (-0.36, 0.36):
            for cz in (-0.42, 0.42):
                lathe('dark_oak', [(0.075, 0.62), (0.06, 0.7), (0.06, 3.95), (0.08, 4.02)], (x + cx, 0, PZ + cz), 8, smooth=True)
                for yb in (1.4, 2.6):
                    lathe('beaten_copper', [(0.065, yb), (0.075, yb + 0.03), (0.065, yb + 0.06)], (x + cx, 0, PZ + cz), 8)
        box('beaten_copper', (x, 4.04, PZ), (0.8, 0.05, 0.92))
        box('dark_oak', (x, 4.12, PZ), (0.86, 0.12, 0.98), bev=0.03)
        box('honey_oak', (x, 4.25, PZ), (0.98, 0.14, 1.1), bev=0.03)
        box('blue_slate', (x, 4.39, PZ), (1.08, 0.12, 1.18), bev=0.03)
        box('honey_oak', (x, 5.6, PZ), (0.66, 2.3, 0.78), bev=0.04)
        box('dark_oak', (x, 6.8, PZ), (0.86, 0.14, 0.98), bev=0.03)
        box('beaten_copper', (x, 6.89, PZ), (0.9, 0.04, 1.02))
        # pinnacle spire
        lathe('dark_oak', [(0.36, 6.91), (0.36, 7.25), (0.4, 7.3), (0.3, 7.36)], (x, 0, PZ), 8, phase=PI / 8, smooth=False)
        lathe('teal_glaze_roof', [(0.33, 7.36), (0.0, 9.1)], (x, 0, PZ), 8, phase=PI / 8, smooth=False)
        for i in range(8):
            a = 2 * PI * i / 8 + PI / 8 + PI / 8
            tube('beaten_copper', [(x + 0.33 * math.cos(a) * 1.02, 7.36, PZ + 0.33 * math.sin(a) * 1.02), (x, 9.1, PZ)], 0.018, sides=4)
        finial((x, 9.0, PZ), 0.9)
        # heraldic shield on tower face
        T = TR(x, 5.55, PZ + 0.39)
        sh = [(-0.27, 0.32), (0.27, 0.32), (0.27, 0.0)] + [(0.27 * math.cos(a), -0.38 * math.sin(a) * 1.0) for a in [PI * k / 8 for k in range(1, 8)]] + [(-0.27, 0.0)]
        slab('beaten_copper', [(px * 1.15, py * 1.12) for px, py in sh], 0.03, T)
        slab('garnet_cloth', sh, 0.05, T)
        slab('ivory_relief', [(-0.27, -0.12), (0.0, 0.12), (0.27, -0.12), (0.27, -0.0), (0.0, 0.24), (-0.27, 0.0)], 0.065, T)
        slab('ivory_relief', star_pts(0.08, 0.035, 8), 0.07, T @ TR(0, -0.2, 0))
        slab('beaten_copper', star_pts(0.14, 0.06, 6), 0.03, T @ TR(0, 0.55, 0))
        # pier banner (front face) with sunburst
        zb = PZ + 0.45
        tube('beaten_copper', [(x - 0.36, 4.0, zb), (x + 0.36, 4.0, zb)], 0.022, sides=6)
        for e in (-1, 1): lathe('beaten_copper', [(0, 0), (0.035, 0.02), (0, 0.07)], (0, 0, 0), 6, TR(x + e * 0.38, 4.0, zb) @ RZ(-e * PI / 2))
        ban = [(-0.3, 0.0), (0.3, 0.0), (0.3, -2.35), (0.0, -2.1), (-0.3, -2.35)]
        slab('garnet_cloth', ban, 0.02, TR(x, 3.98, zb))
        for yy in (-0.08, -1.9):
            slab('ivory_relief', [(-0.26, yy), (0.26, yy), (0.26, yy - 0.03), (-0.26, yy - 0.03)], 0.03, TR(x, 3.98, zb))
        sunburst((x, 3.0, zb + 0.02), 0.24, rays=12, depth=0.012)
        tassel((x - 0.3, 1.63, zb + 0.02), 0.18); tassel((x + 0.3, 1.63, zb + 0.02), 0.18)
        # outer-flank iron lantern brackets (not in the passage)
        xo = x + sx * 0.36
        brk = [(xo, 3.2, PZ), (xo + sx * 0.25, 3.3, PZ), (xo + sx * 0.42, 3.26, PZ)]
        tube('wrought_iron', brk, 0.022, nrm=(0, 0, 1), sides=4)
        curl = [(xo + sx * (0.12 + 0.08 * math.cos(t)), 3.1 + 0.08 * math.sin(t), PZ) for t in [k * 0.55 for k in range(12)]]
        tube('wrought_iron', [(xo, 3.0, PZ)] + curl, 0.014, sides=4)
        lc = (xo + sx * 0.42, 0, PZ)
        lathe('beaten_copper', [(0, 3.24), (0.14, 3.18), (0.07, 3.12)], lc, 6, smooth=False)
        lathe('lamp_glass', [(0.08, 3.12), (0.09, 2.92), (0.05, 2.86)], lc, 6, smooth=False)
        lathe('wrought_iron', [(0.06, 2.86), (0.03, 2.8), (0, 2.76)], lc, 6)
    # archivolt
    pts = [(math.cos(a) * (RIN + 0.18), SPR + math.sin(a) * (RIN + 0.18), PZ) for a in [PI * i / 32 for i in range(33)]]
    tube('honey_oak', pts, 0.255, nrm=(0, 0, 1), sides=4, smooth=False, sy=1.65)
    for zf in (PZ + 0.44, PZ - 0.44):
        pr = [(math.cos(a) * (RIN + 0.02), SPR + math.sin(a) * (RIN + 0.02), zf) for a in [PI * i / 32 for i in range(33)]]
        tube('beaten_copper', pr, 0.03, nrm=(0, 0, 1), sides=4, smooth=False)
    nv = 15
    for i in range(nv):
        a = PI * (i + 0.5) / nv
        Mv = TR(math.cos(a) * (RIN + 0.22), SPR + math.sin(a) * (RIN + 0.22), PZ) @ RZ(a)
        big = i == nv // 2
        box('blue_slate' if i % 2 == 0 else 'dark_oak', (0, 0, 0), (0.5 if big else 0.42, 0.34 if big else 0.27, 0.96), Mv, bev=0.03)
    slab('ivory_relief', star_pts(0.16, 0.07, 8), 0.04, TR(0, SPR + RIN + 0.22, PZ + 0.48))
    # spandrel walls
    RO = RIN + 0.3
    for side in (-1, 1):
        ap = arc(0, SPR, RO, PI if side < 0 else 0, PI / 2, 14)
        poly = [(side * 2.6, SPR)] + ap + [(0, 7.36), (side * 2.6, 7.36)]
        slab('blue_slate', poly, 0.62, TR(0, 0, PZ - 0.42))
        for cx, cy in ((side * 2.0, 6.55),):
            lathe('beaten_copper', [(0, 0), (0.24, 0), (0.24, 0.03), (0.18, 0.06), (0, 0.07)], (0, 0, 0), 16, TR(cx, cy, PZ + 0.2) @ RX(PI / 2))
            slab('ivory_relief', star_pts(0.16, 0.06, 8), 0.09, TR(cx, cy, PZ + 0.2))
    # frieze, dentils and cornice
    box('dark_oak', (0, 7.62, PZ), (5.9, 0.52, 0.96), bev=0.03)
    box('beaten_copper', (0, 7.37, PZ + 0.02), (5.94, 0.04, 1.0))
    for i in range(30):
        box('honey_oak', (-2.9 + 0.2 * i + 0.1, 7.84, PZ + 0.5), (0.09, 0.09, 0.08))
    box('honey_oak', (0, 7.96, PZ), (6.3, 0.14, 1.12), bev=0.03)
    box('beaten_copper', (0, 8.04, PZ), (6.34, 0.03, 1.16))
    # garnet festoons across the frieze with copper rosettes
    for i in range(4):
        x0 = -2.7 + 1.35 * i; x1 = x0 + 1.35
        sw = [(x0 + (x1 - x0) * t, 7.74 - 0.3 * math.sin(PI * t), PZ + 0.56) for t in [k / 14 for k in range(15)]]
        tube('garnet_cloth', sw, lambda t: 0.035 + 0.06 * math.sin(PI * t) * (1 + 0.18 * math.sin(t * 40)), nrm=(0, 0, 1), sides=6, sy=0.5)
    for i in range(5):
        x0 = -2.7 + 1.35 * i
        lathe('beaten_copper', [(0, 0), (0.08, 0), (0.06, 0.04), (0, 0.05)], (0, 0, 0), 10, TR(x0, 7.74, PZ + 0.54) @ RX(PI / 2))
        tassel((x0, 7.7, PZ + 0.58), 0.22)
    # laurel garlands draped along the arch with garnet bows
    for side in (-1, 1):
        A = Vector((side * 2.35, SPR + 0.25, PZ + 0.62)); B = Vector((0, SPR + RIN + 0.05, PZ + 0.62))
        gl = []
        for k in range(21):
            t = k / 20; p = A.lerp(B, t); p.y -= 0.75 * math.sin(PI * t); gl.append(tuple(p))
        tube('laurel', gl, lambda t: 0.06 + 0.07 * math.sin(PI * t) * (0.8 + 0.3 * math.sin(t * 55)), nrm=(0, 0, 1), sides=6)
        tassel((side * 2.35, SPR + 0.2, PZ + 0.64), 0.42)
        slab('garnet_cloth', [(-0.14, 0.09), (0, 0), (-0.14, -0.09)], 0.03, TR(side * 2.35, SPR + 0.25, PZ + 0.66))
        slab('garnet_cloth', [(0.14, 0.09), (0, 0), (0.14, -0.09)], 0.03, TR(side * 2.35, SPR + 0.25, PZ + 0.66))
    tassel((0, SPR + RIN + 0.02, PZ + 0.66), 0.55)
    # alpine gable with sunburst field and winged sun
    GY = 8.06; GA = 10.55; GW = 3.15
    slab('honey_oak', [(-GW, GY), (GW, GY), (0, GA)], 0.7, TR(0, 0, PZ - 0.5))
    for i in range(13):
        a = PI * (i + 0.5) / 13; L = 1.5 if i % 2 == 0 else 1.05
        w = 0.07
        cx, cy = 0, 8.75
        p = [(cx - math.sin(a) * w, cy + math.cos(a) * w * 0), (cx + math.cos(a) * L, cy + math.sin(a) * L), (cx + math.sin(a) * w, cy)]
        p = [(0.55 * math.cos(a) - math.sin(a) * 0.1, cy + 0.55 * math.sin(a) + math.cos(a) * 0.1), (math.cos(a) * L, cy + math.sin(a) * L), (0.55 * math.cos(a) + math.sin(a) * 0.1, cy + 0.55 * math.sin(a) - math.cos(a) * 0.1)]
        slab('ivory_relief' if i % 2 == 0 else 'beaten_copper', p, 0.03, TR(0, 0, PZ + 0.2))
    sun = (0, 8.75, PZ + 0.24)
    lathe('beaten_copper', [(0, 0), (0.56, 0), (0.56, 0.06), (0.48, 0.12), (0.3, 0.17), (0, 0.19)], (0, 0, 0), 20, TR(*sun) @ RX(PI / 2))
    slab('ivory_relief', star_pts(0.32, 0.14, 8), 0.22, TR(*sun))
    lathe('beaten_copper', [(0, 0), (0.09, 0), (0.07, 0.25), (0, 0.27)], (0, 0, 0), 10, TR(*sun) @ RX(PI / 2))
    for sx in (-1, 1):
        W = TR(sun[0], sun[1], sun[2]) @ (SX() if sx < 0 else I4)
        for k in range(7):  # primaries fanning upward (sweeping silhouette)
            L = 1.15 + 0.22 * k; th = math.radians(-12 + 11 * k)
            fp = [(0, -0.09), (L * 0.45, -0.13), (L * 0.92, -0.05), (L, 0.04), (L * 0.6, 0.12), (0, 0.09)]
            slab('ivory_relief' if k % 2 == 0 else 'beaten_copper', fp, 0.025, W @ TR(0.45, 0.0, 0.02 + 0.012 * k) @ RZ(th))
        for k in range(5):  # coverts
            L = 0.65 + 0.12 * k; th = math.radians(8 + 13 * k)
            fp = [(0, -0.07), (L * 0.55, -0.09), (L, 0.02), (L * 0.5, 0.09), (0, 0.07)]
            slab('beaten_copper', fp, 0.025, W @ TR(0.42, 0.06, 0.12 + 0.012 * k) @ RZ(th))
    # steep teal roof with copper bargeboards and scalloped drops
    ang = math.atan2(GA - GY, GW); Lr = math.hypot(GW, GA - GY) + 0.45
    for sx in (-1, 1):
        Mr = TR(0, GA + 0.12, PZ - 0.2) @ RZ(-sx * ang if sx > 0 else PI + ang) if False else None
        Mr = TR(0, GA + 0.1, PZ - 0.15) @ RZ(sx * -ang if sx > 0 else ang) @ TR(sx * Lr / 2, 0, 0)
        box('teal_glaze_roof', (0, 0, 0), (Lr, 0.14, 1.5), Mr, bev=0.02)
        box('beaten_copper', (0, -0.1, 0.74), (Lr, 0.24, 0.05), Mr)
        box('dark_oak', (0, -0.21, 0.6), (Lr - 0.2, 0.12, 0.1), Mr)
        for k in range(11):
            u = -Lr / 2 + 0.25 + k * (Lr - 0.5) / 10
            lathe('beaten_copper', [(0, 0), (0.04, -0.02), (0.05, -0.08), (0.02, -0.14), (0, -0.16)], (u, -0.26, 0.62), 6, Mr)
    tube('beaten_copper', [(0, GA + 0.2, PZ - 0.9), (0, GA + 0.2, PZ + 0.6)], 0.06, nrm=(0, 1, 0), sides=6)
    lathe('dark_oak', [(0.14, GA), (0.14, GA + 0.45), (0.2, GA + 0.5)], (0, 0, PZ + 0.45), 8, smooth=False)
    finial((0, GA + 0.5, PZ + 0.45), 1.4)
    return export('gallery_entry', {'teal_glaze_roof': 1.0, 'honey_oak': 1.2, 'dark_oak': 1.2, 'blue_slate': 1.0, 'laurel': 3.0})

if __name__ == '__main__':
    build_materials()
    a = hall_bay()
    b = gallery_entry()
    with open(os.path.join(OUT, 'metrics.txt'), 'w') as f:
        f.write(f"hall_bay tris={a[0]} surfaces={a[1]}\ngallery_entry tris={b[0]} surfaces={b[1]}\n")
