# Brann's Forge - garden bower / verge / orchard tree generator (deterministic).
# Run: blender.exe -b -t 3 --factory-startup --python-exit-code 1 -P src/build_garden.py
# Authored in Blender coords (Z up). Godot = (bx, bz, -by). Exported with export_yup=True.
import bpy, bmesh, math, random, os
from math import pi, sin, cos
from mathutils import Vector, noise

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "output")
os.makedirs(OUT, exist_ok=True)

def lin(c):
    return tuple((x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in c)

def mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))

def C(rgb, ao=1.0, sway=0.0):
    r, g, b = lin(rgb)
    return (r * ao, g * ao, b * ao, max(0.0, min(1.0, sway)))

def jit(rgb, rnd, amt=0.06):
    return tuple(max(0, min(1, x * (1 + rnd.uniform(-amt, amt)))) for x in rgb)

class Asset:
    def __init__(self, name, mats):
        self.name, self.mats = name, mats
        self.V, self.F, self.FM, self.VC = [], [], [], []
    def add(self, mat, verts, faces, cols):
        o = len(self.V)
        self.V.extend(Vector(v) for v in verts); self.VC.extend(cols)
        mi = self.mats.index(mat)
        for f in faces:
            self.F.append(tuple(o + i for i in f)); self.FM.append(mi)
    def tris(self):
        return sum(len(f) - 2 for f in self.F)

# ---------------------------------------------------------------- primitives
def frames(pts):
    n = len(pts); T = []
    for i in range(n):
        a = pts[max(i - 1, 0)]; b = pts[min(i + 1, n - 1)]
        T.append((b - a).normalized())
    up = Vector((0, 0, 1)) if abs(T[0].z) < 0.9 else Vector((1, 0, 0))
    N = [T[0].cross(up).normalized()]
    for i in range(1, n):
        v = N[-1] - T[i] * N[-1].dot(T[i])
        N.append(v.normalized() if v.length > 1e-6 else N[-1])
    B = [T[i].cross(N[i]) for i in range(n)]
    return T, N, B

def tube(A, mat, pts, radii, sides, colfn, cap=True, start_cap=False, rough=0.0, seed=0.0, capcol=None):
    pts = [Vector(p) for p in pts]
    T, N, B = frames(pts); verts, cols, faces = [], [], []
    n = len(pts)
    for i, p in enumerate(pts):
        for j in range(sides):
            a = 2 * pi * j / sides
            d = N[i] * cos(a) + B[i] * sin(a)
            r = radii[i] * (1 + rough * noise.noise(p * 4.0 + d * 1.3 + Vector((seed, 0, 0))))
            verts.append(p + d * r); cols.append(colfn(i / (n - 1), j, d, p))
    for i in range(n - 1):
        for j in range(sides):
            k = (j + 1) % sides
            faces.append((i * sides + j, i * sides + k, (i + 1) * sides + k, (i + 1) * sides + j))
    if cap:
        verts.append(pts[-1] + T[-1] * radii[-1] * 0.45)
        cols.append(capcol if capcol else colfn(1.0, 0, T[-1], pts[-1])); t = len(verts) - 1
        for j in range(sides):
            faces.append(((n - 1) * sides + j, (n - 1) * sides + (j + 1) % sides, t))
    if start_cap:
        verts.append(pts[0] - T[0] * radii[0] * 0.2)
        cols.append(capcol if capcol else colfn(0.0, 0, -T[0], pts[0])); t = len(verts) - 1
        for j in range(sides):
            faces.append(((j + 1) % sides, j, t))
    A.add(mat, verts, faces, cols)

def horiz_side(d):
    s = d.cross(Vector((0, 0, 1)))
    return s.normalized() if s.length > 1e-4 else Vector((1, 0, 0))

def leaf(A, mat, base, d, length, width, cb, ct, sw0, sw1, droop=0.25, fold=0.18, twist=0.0):
    base = Vector(base); d = Vector(d).normalized()
    side = horiz_side(d)
    if twist:
        up0 = side.cross(d)
        side = (side * cos(twist) + up0 * sin(twist)).normalized()
    up = side.cross(d).normalized()
    g = Vector((0, 0, -1))
    tip = base + d * length + g * droop * length
    mid = base + d * length * 0.48 + g * droop * length * 0.25 + up * width * fold
    l = base + d * length * 0.42 + g * droop * length * 0.2 - side * width * 0.5
    r = base + d * length * 0.42 + g * droop * length * 0.2 + side * width * 0.5
    cm = mix(cb, ct, 0.55)
    A.add(mat, [base, l, mid, r, tip], [(0, 2, 1), (0, 3, 2), (1, 2, 4), (2, 3, 4)],
          [C(cb, 0.7, sw0), C(cm, 0.9, (sw0 + sw1) / 2), C(mix(cb, ct, 0.4), 0.85, (sw0 + sw1) / 2),
           C(cm, 0.9, (sw0 + sw1) / 2), C(ct, 1.0, sw1)])

def blade(A, mat, base, d, length, width, cb, ct, bend, segs=3, sw=1.0, ao0=0.45):
    base = Vector(base); d = Vector(d).normalized(); bend = Vector(bend)
    side = horiz_side(d)
    verts, cols, faces = [], [], []
    for s in range(segs):
        t = s / segs
        p = base + d * length * t + bend * length * t * t
        w = width * (1 - t * 0.85) * 0.5
        verts += [p - side * w, p + side * w]
        c = C(mix(cb, ct, t), ao0 + (1 - ao0) * t, sw * t * t)
        cols += [c, c]
    verts.append(base + d * length + bend * length); cols.append(C(ct, 1.0, sw))
    for s in range(segs - 1):
        a = 2 * s
        faces.append((a, a + 1, a + 3, a + 2))
    a = 2 * (segs - 1)
    faces.append((a, a + 1, len(verts) - 1))
    A.add(mat, verts, faces, cols)

def basis(nrm):
    nrm = Vector(nrm).normalized()
    a = Vector((1, 0, 0)) if abs(nrm.x) < 0.8 else Vector((0, 1, 0))
    u = nrm.cross(a).normalized(); v = nrm.cross(u)
    return nrm, u, v

def flower(A, mat, c, nrm, R, n, pc, pt, cc, sw, cup=0.25, rot=0.0):
    c = Vector(c); nrm, u, v = basis(nrm)
    verts, cols, faces = [], [], []
    def dirv(a): return u * cos(a) + v * sin(a)
    for k in range(n):
        a = rot + 2 * pi * k / n; o = len(verts)
        verts += [c + dirv(a) * R * 0.1,
                  c + dirv(a - 0.45) * R * 0.6 + nrm * R * cup * 0.35,
                  c + dirv(a) * R + nrm * R * cup,
                  c + dirv(a + 0.45) * R * 0.6 + nrm * R * cup * 0.35]
        cols += [C(pc, 0.75, sw), C(mix(pc, pt, 0.5), 0.95, sw), C(pt, 1.0, sw), C(mix(pc, pt, 0.5), 0.95, sw)]
        faces += [(o, o + 1, o + 2), (o, o + 2, o + 3)]
    o = len(verts); m = 5
    verts.append(c + nrm * R * 0.22); cols.append(C(cc, 1.0, sw))
    for k in range(m):
        verts.append(c + dirv(2 * pi * k / m) * R * 0.2 + nrm * R * 0.05); cols.append(C(cc, 0.7, sw))
    for k in range(m):
        faces.append((o, o + 1 + k, o + 1 + (k + 1) % m))
    A.add(mat, verts, faces, cols)

def blob(A, mat, center, rad, subdiv, seed, amp, colfn, flatten_below=None):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    center = Vector(center); sv = Vector((seed * 3.1, seed * 1.7, seed * 0.9))
    verts, cols = [], []
    for vtx in bm.verts:
        d = vtx.co.normalized()
        nn = noise.noise(d * 1.6 + sv) * amp + noise.noise(d * 4.2 + sv) * amp * 0.45
        p = center + Vector((d.x * rad[0], d.y * rad[1], d.z * rad[2])) * (1 + nn)
        if flatten_below is not None and p.z < flatten_below:
            p.z = flatten_below + (p.z - flatten_below) * 0.15
        verts.append(p); cols.append(colfn(d, p))
    faces = [tuple(vv.index for vv in f.verts) for f in bm.faces]
    bm.free()
    A.add(mat, verts, faces, cols)
    return verts

def bez(p0, p1, p2, t):
    return p0 * (1 - t) ** 2 + p1 * 2 * (1 - t) * t + p2 * t * t

def gnarl_path(p0, p1, p2, n, amp, seed):
    pts = []
    for i in range(n):
        t = i / (n - 1)
        p = bez(p0, p1, p2, t)
        w = sin(pi * t) * amp
        p = p + Vector((noise.noise(Vector((t * 3, seed, 0))), noise.noise(Vector((seed, t * 3, 1))),
                        noise.noise(Vector((2, seed, t * 3))) * 0.4)) * w
        pts.append(p)
    return pts

# ---------------------------------------------------------------- export
def make_material(name, kind):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; bsdf = nt.nodes.get("Principled BSDF")
    ca = nt.nodes.new("ShaderNodeVertexColor"); ca.layer_name = "Color"
    nt.links.new(ca.outputs["Color"], bsdf.inputs["Base Color"])
    rough = {"stone": 0.92, "foliage": 0.78, "bloom": 0.72, "bronze": 0.38, "glow": 0.5, "bark": 0.9}[kind]
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = 0.85 if kind == "bronze" else 0.0
    try:
        bsdf.inputs["Specular IOR Level"].default_value = 0.3 if kind in ("foliage", "bloom", "bark", "stone") else 0.5
    except Exception:
        pass
    if kind in ("foliage", "bloom"):
        m.use_backface_culling = False
    else:
        m.use_backface_culling = True
    if kind == "glow":
        bsdf.inputs["Emission Color"].default_value = (1.0, 0.52, 0.16, 1.0)
        bsdf.inputs["Emission Strength"].default_value = 3.0
    return m

def build_object(A, kinds):
    me = bpy.data.meshes.new(A.name)
    me.from_pydata([tuple(v) for v in A.V], [], A.F)
    me.update()
    for p, mi in zip(me.polygons, A.FM):
        p.material_index = mi
        p.use_smooth = True
    attr = me.color_attributes.new("Color", "FLOAT_COLOR", "CORNER")
    lv = [0] * len(me.loops); me.loops.foreach_get("vertex_index", lv)
    flat = []
    for vi in lv:
        flat.extend(A.VC[vi])
    attr.data.foreach_set("color", flat)
    me.color_attributes.active_color = attr
    me.color_attributes.render_color_index = me.color_attributes.find("Color")
    ob = bpy.data.objects.new(A.name, me)
    bpy.context.scene.collection.objects.link(ob)
    for mname, kind in zip(A.mats, kinds):
        me.materials.append(bpy.data.materials.get(mname) or make_material(mname, kind))
    return ob

def export(ob, fname):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    path = os.path.join(OUT, fname)
    kw = dict(filepath=path, export_format="GLB", use_selection=True, export_yup=True,
              export_apply=True, export_materials="EXPORT", export_normals=True)
    try:
        bpy.ops.export_scene.gltf(**kw, export_vertex_color="NAME", export_vertex_color_name="Color",
                                  export_all_vertex_colors=False)
    except TypeError:
        try:
            bpy.ops.export_scene.gltf(**kw, export_vertex_color="ACTIVE")
        except TypeError:
            bpy.ops.export_scene.gltf(**kw, export_colors=True)
    return path

def bounds(A):
    xs = [v.x for v in A.V]; ys = [v.y for v in A.V]; zs = [v.z for v in A.V]
    # report in Godot axes
    return dict(x=(min(xs), max(xs)), y=(min(zs), max(zs)), z=(-max(ys), -min(ys)))

# palette (sRGB)
SLATE = (0.40, 0.45, 0.50); WARMSTONE = (0.56, 0.52, 0.46); MOSS = (0.33, 0.46, 0.16); MOSS2 = (0.52, 0.60, 0.22)
SOIL = (0.22, 0.15, 0.10); SOIL2 = (0.30, 0.21, 0.13)
GRASS0 = (0.14, 0.30, 0.10); GRASS1 = (0.56, 0.70, 0.26)
FERN0 = (0.17, 0.38, 0.13); FERN1 = (0.46, 0.64, 0.20)
LAV0 = (0.36, 0.27, 0.60); LAV1 = (0.66, 0.55, 0.88)
GOLD = (0.97, 0.70, 0.16); GARNET = (0.66, 0.06, 0.09); RED = (0.86, 0.16, 0.08)
HOSTA0 = (0.12, 0.30, 0.28); HOSTA1 = (0.30, 0.52, 0.42); COPPERLEAF0 = (0.36, 0.12, 0.08); COPPERLEAF1 = (0.78, 0.36, 0.16)
BRONZE = (0.66, 0.44, 0.20); BRONZE_D = (0.28, 0.18, 0.09); PATINA = (0.16, 0.44, 0.42)
IVORY = (0.95, 0.89, 0.74)

# ================================================================ BOWER BED
def build_bower():
    rnd = random.Random(1212)
    A = Asset("bower", ["BW_Stone", "BW_Foliage", "BW_Bloom", "BW_Bronze", "BW_Glow"])
    L2, W2 = 1.225, 0.61
    # egg outline (tip toward +Y blender == -Z godot, toward viewer)
    raw = []
    N = 72
    for i in range(N):
        th = 2 * pi * i / N
        y = L2 * sin(th); x = cos(th)
        s = (y / L2 + 1) / 2
        x *= (1 - 0.62 * s ** 1.6)
        raw.append(Vector((x, y)))
    mx = max(abs(p.x) for p in raw)
    raw = [Vector((p.x / mx * W2, p.y)) for p in raw]
    # resample uniform arc length
    per = [0.0]
    for i in range(1, N + 1):
        per.append(per[-1] + (raw[i % N] - raw[i - 1]).length)
    outline = []
    for k in range(N):
        target = per[-1] * k / N; j = 0
        while per[j + 1] < target: j += 1
        t = (target - per[j]) / (per[j + 1] - per[j])
        outline.append(raw[j].lerp(raw[(j + 1) % N], t))
    cw = 0.095
    cen = []
    for i in range(N):
        a = outline[i - 1]; b = outline[(i + 1) % N]
        tng = (b - a).normalized(); nrm = Vector((tng.y, -tng.x))
        if nrm.dot(outline[i]) < 0: nrm = -nrm
        cen.append((outline[i] - nrm * cw, nrm))
    # --- curb sweep
    prof = [(-0.088, 0.0), (-0.092, 0.07), (-0.078, 0.128), (-0.042, 0.163), (0.0, 0.176),
            (0.046, 0.166), (0.08, 0.13), (0.094, 0.065), (0.096, 0.0)]
    P = len(prof); verts, cols, faces = [], [], []
    for i, (c, nrm) in enumerate(cen):
        blk = i // 3; seam = (i % 3 == 0)
        br = random.Random(blk * 7 + 3)
        hs = br.uniform(0.9, 1.07); stone = mix(SLATE, WARMSTONE, br.random())
        for j, (u, z) in enumerate(prof):
            sc = 0.9 if seam else 1.0
            uu = u * sc; zz = (z * hs) * (0.9 if seam else 1.0)
            p3 = Vector((c.x + nrm.x * uu, c.y + nrm.y * uu, zz))
            nz = noise.noise(p3 * 9.0)
            p3 += Vector((nrm.x, nrm.y, 0)) * nz * 0.008 * (z > 0.01)
            verts.append(p3)
            ao = 0.55 + 0.45 * min(1, zz / 0.12)
            if seam: ao *= 0.6
            col = mix(stone, SLATE, 0.3 * (nz + 0.5))
            mz = noise.noise(p3 * 6.0 + Vector((5, 1, 2)))
            if z > 0.12 and mz > -0.15:
                col = mix(col, mix(MOSS, MOSS2, mz + 0.5), 0.75)
            elif z < 0.06 and mz > 0.1:
                col = mix(col, MOSS, 0.55)
            cols.append(C(col, ao, 0.0))
    for i in range(N):
        k = (i + 1) % N
        for j in range(P - 1):
            faces.append((i * P + j, k * P + j, k * P + j + 1, i * P + j + 1))
    A.add("BW_Stone", verts, faces, cols)

    # --- scroll volutes (carved stone scrolls flanking tip and broad end)
    def volute(cx, cy, r0, turns, a0, hand, z0, tr):
        pts, rads = [], []
        n = 15
        for i in range(n):
            t = i / (n - 1)
            a = a0 + hand * turns * 2 * pi * t
            r = r0 * (1 - 0.72 * t)
            pts.append(Vector((cx + r * cos(a), cy + r * sin(a), z0 + tr * (1 - 0.45 * t) * 0.6)))
            rads.append(tr * (1 - 0.5 * t))
        def cf(t, j, d, p):
            ao = 0.5 + 0.5 * max(0, d.z)
            col = mix(SLATE, WARMSTONE, 0.4 + 0.3 * t)
            if d.z > 0.4: col = mix(col, MOSS, 0.45)
            return C(col, ao, 0.0)
        tube(A, "BW_Stone", pts, rads, 6, cf, cap=True)
    tipy = L2 - 0.13
    volute(0.15, tipy - 0.02, 0.10, 1.2, pi, -1, 0.0, 0.055)
    volute(-0.15, tipy - 0.02, 0.10, 1.2, 0.0, 1, 0.0, 0.055)
    volute(0.40, -0.98, 0.11, 1.15, 0.3, 1, 0.0, 0.06)
    volute(-0.40, -0.98, 0.11, 1.15, pi - 0.3, -1, 0.0, 0.06)

    # --- soil mound
    cy = -0.05
    ks = [0.99, 0.82, 0.62, 0.42, 0.22]; zs = [0.125, 0.168, 0.195, 0.208, 0.214]
    verts, cols, faces = [], [], []
    for ri, (k, z) in enumerate(zip(ks, zs)):
        for i, (c, nrm) in enumerate(cen):
            q = Vector((c.x - nrm.x * 0.085, c.y - nrm.y * 0.085))
            p = Vector((q.x * k, cy + (q.y - cy) * k, z))
            p.z += noise.noise(p * 5) * 0.012
            verts.append(p)
            m = noise.noise(p * 7 + Vector((3, 3, 3)))
            cols.append(C(mix(SOIL, SOIL2, m + 0.5) if m < 0.25 else mix(SOIL2, MOSS, 0.6), 0.6 + 0.4 * ri / 4, 0.0))
    verts.append(Vector((0, cy, 0.216))); cols.append(C(SOIL2, 1.0, 0))
    R = len(ks)
    for ri in range(R - 1):
        for i in range(N):
            k = (i + 1) % N
            faces.append((ri * N + i, ri * N + k, (ri + 1) * N + k, (ri + 1) * N + i))
    ce = len(verts) - 1
    for i in range(N):
        faces.append(((R - 1) * N + i, (R - 1) * N + (i + 1) % N, ce))
    A.add("BW_Stone", verts, faces, cols)

    poly = [c for c, _ in cen]
    def inside(x, y, shrink=0.88):
        px, py = x / shrink, cy + (y - cy) / shrink
        res = False
        for i in range(len(poly)):
            a, b = poly[i - 1], poly[i]
            if (a.y > py) != (b.y > py):
                xi = a.x + (py - a.y) * (b.x - a.x) / (b.y - a.y)
                if xi > px: res = not res
        return res
    def soil(x, y):
        return 0.19
    def sample(shrink, cond=lambda x, y: True, tries=200):
        for _ in range(tries):
            x = rnd.uniform(-W2, W2); y = rnd.uniform(-L2, L2)
            if inside(x, y, shrink) and cond(x, y): return x, y
        return 0.0, 0.0

    LANT = Vector((0.0, 0.80))
    def clear_lantern(x, y): return (Vector((x, y)) - LANT).length > 0.17

    # --- low layered foliage mounds (hosta / heuchera) under everything
    for mi in range(7):
        x, y = sample(0.8, clear_lantern)
        copper = mi % 3 == 2
        c0, c1 = (COPPERLEAF0, COPPERLEAF1) if copper else (HOSTA0, HOSTA1)
        nl = 9
        for k in range(nl):
            a = 2 * pi * k / nl + rnd.uniform(-0.2, 0.2)
            d = Vector((cos(a), sin(a), rnd.uniform(0.35, 0.8)))
            leaf(A, "BW_Foliage", (x, y, 0.2), d, rnd.uniform(0.16, 0.24), rnd.uniform(0.11, 0.15),
                 c0, jit(c1, rnd), 0.0, 0.35, droop=0.35, fold=0.22)

    # --- ferns spilling over the curb edges
    def fern(x, y, z, nf, ln):
        for k in range(nf):
            a = 2 * pi * k / nf + rnd.uniform(-0.3, 0.3)
            out = Vector((cos(a), sin(a), 0))
            p0 = Vector((x, y, z)); L = ln * rnd.uniform(0.8, 1.15)
            p1 = p0 + out * L * 0.35 + Vector((0, 0, L * 0.55))
            p2 = p0 + out * L * 0.95 + Vector((0, 0, L * 0.05))
            pts = [bez(p0, p1, p2, i / 7) for i in range(8)]
            for i in range(1, 7):
                t = i / 7; tg = (pts[i + 1] - pts[i - 1]).normalized()
                sd = horiz_side(tg); pl = L * 0.2 * sin(pi * min(1, t * 1.15)) + 0.02
                for s in (-1, 1):
                    dd = (sd * s + tg * 0.45).normalized() + Vector((0, 0, -0.15))
                    leaf(A, "BW_Foliage", pts[i], dd, pl, pl * 0.38, FERN0, jit(FERN1, rnd), t * t * 0.8, t * 0.9 + 0.1,
                         droop=0.15, fold=0.1)
    for (fx, fy) in [(-0.22, -0.55), (0.23, -0.2), (-0.2, 0.22), (0.17, 0.45), (0.0, -0.72)]:
        fern(fx, fy, 0.19, 5, 0.34)

    # --- grass tufts
    for gi in range(16):
        x, y = sample(0.8, clear_lantern)
        for b in range(6):
            a = rnd.uniform(0, 2 * pi)
            d = Vector((cos(a) * 0.35, sin(a) * 0.35, 1))
            bendv = Vector((cos(a), sin(a), -0.5)) * rnd.uniform(0.3, 0.6)
            blade(A, "BW_Foliage", (x, y, 0.19), d, rnd.uniform(0.22, 0.42), 0.022, GRASS0, jit(GRASS1, rnd),
                  bendv, segs=3, sw=1.0)

    # --- lavender spikes (drifts)
    def spike(x, y, h, c0, c1, sides=5, rings=6, rad=0.017, stem_col=GRASS0):
        lean = Vector((rnd.uniform(-0.12, 0.12), rnd.uniform(-0.12, 0.12), 1)).normalized()
        base = Vector((x, y, 0.19)); top0 = base + lean * h * 0.55
        blade(A, "BW_Foliage", base, lean, h * 0.58, 0.012, stem_col, GRASS1, Vector((0, 0, 0)), segs=2, sw=0.5)
        pts = [top0 + lean * h * 0.45 * i / (rings - 1) for i in range(rings)]
        radii = [rad * (0.75 + 0.6 * (i % 2)) * (1 - 0.6 * (i / (rings - 1)) ** 2) for i in range(rings)]
        def cf(t, j, d, p): return C(mix(c0, c1, t), 0.65 + 0.35 * t, 0.5 + 0.5 * t)
        tube(A, "BW_Bloom", pts, radii, sides, cf, cap=True, start_cap=True)
    for li in range(18):
        x, y = sample(0.85, lambda x, y: clear_lantern(x, y) and y < 0.55)
        spike(x, y, rnd.uniform(0.45, 0.68), jit(LAV0, rnd), jit(LAV1, rnd))
    # --- red & gold plumes (celosia / torch-lily) in heart of bed
    for ri in range(13):
        x, y = sample(0.6, lambda x, y: clear_lantern(x, y) and y < 0.3)
        h = rnd.uniform(0.6, 0.85)
        lean = Vector((rnd.uniform(-0.08, 0.08), rnd.uniform(-0.08, 0.08), 1)).normalized()
        base = Vector((x, y, 0.19))
        blade(A, "BW_Foliage", base, lean, h * 0.6, 0.014, GRASS0, FERN1, Vector((0, 0, 0)), segs=2, sw=0.4)
        for k in range(3):
            a = rnd.uniform(0, 2 * pi)
            leaf(A, "BW_Foliage", base + lean * 0.05, Vector((cos(a), sin(a), 1.2)), 0.22, 0.06, FERN0, FERN1, 0, 0.5,
                 droop=0.3)
        pts = [base + lean * h * (0.55 + 0.45 * i / 6) for i in range(7)]
        prof = [0.018, 0.036, 0.026, 0.034, 0.02, 0.022, 0.006]
        flip = rnd.random() < 0.5
        def cf(t, j, d, p, flip=flip):
            c = mix(GOLD, GARNET, t) if not flip else mix(GARNET, GOLD, t * 1.2)
            if j % 2: c = mix(c, RED, 0.35)
            return C(c, 0.7 + 0.3 * t, 0.5 + 0.5 * t)
        tube(A, "BW_Bloom", pts, prof, 6, cf, cap=True, start_cap=True, rough=0.25, seed=ri)
    # --- little ivory star flowers scattered low (sunburst motif)
    for si in range(9):
        x, y = sample(0.9, clear_lantern)
        flower(A, "BW_Bloom", (x, y, rnd.uniform(0.24, 0.3)), (rnd.uniform(-.3, .3), rnd.uniform(-.3, .3), 1),
               0.035, 6, IVORY, (1.0, 0.95, 0.82), GOLD, 0.4, cup=0.15, rot=rnd.uniform(0, 6))

    # --- bronze lantern post
    lx, ly = LANT.x, LANT.y
    def bz(t, j, d, p):
        crev = 0.5 + 0.5 * sin(j * 2.0 + p.z * 40)
        col = mix(BRONZE_D, BRONZE, 0.55 + 0.45 * crev)
        if d.z < -0.3 or (p.z < 0.3 and noise.noise(p * 30) > 0.2): col = mix(col, PATINA, 0.6)
        return C(col, 0.6 + 0.4 * crev, 0.0)
    zs_post = [0.16, 0.2, 0.24, 0.26, 0.30, 0.5, 0.52, 0.55, 0.57, 0.75, 0.78, 0.80]
    rs_post = [0.06, 0.055, 0.035, 0.034, 0.024, 0.021, 0.03, 0.03, 0.021, 0.02, 0.028, 0.03]
    tube(A, "BW_Bronze", [(lx, ly, z) for z in zs_post], rs_post, 8, bz, cap=False)
    # flared cup under lantern
    zc = [0.80, 0.82, 0.835, 0.845]; rc = [0.03, 0.06, 0.085, 0.088]
    tube(A, "BW_Bronze", [(lx, ly, z) for z in zc], rc, 8, bz, cap=False)
    # scroll brackets (two curls under cup)
    for s in (-1, 1):
        pts = []
        for i in range(9):
            t = i / 8; a = pi * 1.6 * t
            r = 0.07 * (1 - 0.6 * t)
            pts.append(Vector((lx + s * (0.02 + 0.07 * t - r * sin(a) * 0.5), ly, 0.70 + 0.12 * t + r * cos(a) * 0.4)))
        tube(A, "BW_Bronze", pts, [0.009 * (1 - 0.5 * i / 8) for i in range(9)], 5, bz, cap=True)
    # glass core (glow)
    zg = [0.845, 0.87, 0.95, 1.0, 1.02]; rg = [0.045, 0.06, 0.066, 0.055, 0.04]
    def gl(t, j, d, p): return C((1.0, 0.78 - 0.15 * t, 0.42 - 0.2 * t), 1.0, 0.0)
    tube(A, "BW_Glow", [(lx, ly, z) for z in zg], rg, 8, gl, cap=True, start_cap=True)
    # frame bars
    for k in range(8):
        a = 2 * pi * (k + 0.5) / 8
        pts = [Vector((lx + cos(a) * r * 1.12, ly + sin(a) * r * 1.12, z)) for z, r in zip(zg, rg)]
        tube(A, "BW_Bronze", pts, [0.006] * len(pts), 3, bz, cap=False)
    # pagoda roof + finial ring
    zr = [1.015, 1.03, 1.045, 1.065, 1.085, 1.10, 1.112]
    rr = [0.06, 0.098, 0.09, 0.06, 0.03, 0.016, 0.012]
    tube(A, "BW_Bronze", [(lx, ly, z) for z in zr], rr, 8, bz, cap=True, start_cap=True)
    ring = [Vector((lx + 0.013 * cos(2 * pi * i / 10), ly, 1.117 + 0.009 * sin(2 * pi * i / 10) + 0.0)) for i in range(11)]
    tube(A, "BW_Bronze", ring, [0.003] * 11, 3, bz, cap=False)
    # small garnet/ivory sunburst plaque tips on roof edge (8 tiny points)
    for k in range(8):
        a = 2 * pi * k / 8
        c0 = Vector((lx + cos(a) * 0.098, ly + sin(a) * 0.098, 1.03))
        tube(A, "BW_Bronze", [c0, c0 + Vector((cos(a) * 0.02, sin(a) * 0.02, -0.012))], [0.008, 0.004], 3,
             lambda t, j, d, p: C(GOLD, 0.9, 0), cap=True)
    for v in A.V:
        v.x = max(-0.605, min(0.605, v.x)); v.y = max(-1.22, min(1.22, v.y)); v.z = min(v.z, 1.13)
    return A

# ================================================================ VERGE
def build_verge():
    rnd = random.Random(77)
    A = Asset("verge", ["VG_Ground", "VG_Foliage", "VG_Bloom"])
    HX, HY = 0.4, 0.95
    # ragged mossy soil mat (hedge side -X, path side +X)
    nx, ny = 8, 19; verts, cols, faces = [], [], []
    for j in range(ny + 1):
        for i in range(nx + 1):
            u = i / nx; v = j / ny
            y = -HY + 2 * HY * v
            rag = noise.noise(Vector((y * 3, 1.3, 0))) * 0.05
            x = -HX + 2 * HX * u + (rag if i in (0, nx) else 0)
            yy = y + (noise.noise(Vector((x * 4, 7, 0))) * 0.04 if j in (0, ny) else 0)
            edge = min(u, 1 - u, v * 2.4, (1 - v) * 2.4)
            z = 0.004 + 0.05 * min(1, edge * 3) * (1.2 - 0.6 * u)
            p = Vector((x, yy, z)); verts.append(p)
            m = noise.noise(p * 6)
            cols.append(C(mix(SOIL, MOSS, 0.5 + m) if m > -0.1 else SOIL2, 0.65 + 0.35 * min(1, edge * 4), 0))
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i
            faces.append((a, a + 1, a + nx + 2, a + nx + 1))
    A.add("VG_Ground", verts, faces, cols)
    def gz(x, y): return 0.045
    # foliage masses (hedgerow side)
    LEAF0 = (0.12, 0.28, 0.12); LEAF1 = (0.38, 0.58, 0.22); AUT1 = (0.85, 0.48, 0.15)
    for bi, (bx, by, r) in enumerate([(-0.24, -0.6, 0.22), (-0.26, 0.05, 0.25), (-0.22, 0.62, 0.21), (0.05, -0.2, 0.13)]):
        def cf(d, p): return C(mix(LEAF0, LEAF1, 0.5 + 0.4 * d.z + 0.3 * noise.noise(p * 12)), 0.65 + 0.35 * max(0, d.z), 0.15)
        bv = blob(A, "VG_Foliage", (bx, by, r * 0.7), (r * 0.9, r * 1.25, r), 1, bi + 1, 0.22, cf, flatten_below=0.03)
        for k in range(38):
            p = rnd.choice(bv)
            if p.z < 0.06: continue
            d = (p - Vector((bx, by, 0.05))).normalized()
            c1 = AUT1 if rnd.random() < 0.18 else jit(LEAF1, rnd, 0.12)
            leaf(A, "VG_Foliage", p, d + Vector((0, 0, 0.4)), rnd.uniform(0.09, 0.14), 0.07, LEAF0, c1, 0.2, 0.7,
                 droop=0.25)
    # grasses
    for gi in range(16):
        x = rnd.uniform(-HX, HX * 0.8); y = rnd.uniform(-HY * 0.95, HY * 0.95)
        for b in range(5):
            a = rnd.uniform(0, 2 * pi)
            blade(A, "VG_Foliage", (x, y, 0.03), (cos(a) * 0.4, sin(a) * 0.4, 1), rnd.uniform(0.18, 0.34), 0.018,
                  GRASS0, jit(GRASS1, rnd), Vector((cos(a) + 0.6, sin(a), -0.4)) * 0.4, segs=3)
    # herb clumps (thyme/sage/oregano) - small rounded leaves
    SAGE0 = (0.22, 0.34, 0.26); SAGE1 = (0.52, 0.62, 0.50)
    for hi in range(11):
        x = rnd.uniform(0.0, HX * 0.95); y = rnd.uniform(-HY * 0.9, HY * 0.9)
        c1 = SAGE1 if hi % 2 else (0.45, 0.6, 0.22)
        for k in range(12):
            a = rnd.uniform(0, 2 * pi); h = rnd.uniform(0.01, 0.06)
            leaf(A, "VG_Foliage", (x + cos(a) * 0.03, y + sin(a) * 0.03, 0.04 + h), (cos(a), sin(a), 0.6),
                 rnd.uniform(0.045, 0.07), 0.035, SAGE0, jit(c1, rnd), 0.2, 0.6, droop=0.3, fold=0.3)
    # wildflowers - twisted stems, tumbling toward path (+X)
    PAL = [((0.80, 0.10, 0.08), (0.95, 0.30, 0.12), (0.12, 0.08, 0.06)),   # poppy
           ((0.20, 0.34, 0.78), (0.42, 0.58, 0.95), (0.25, 0.2, 0.5)),     # cornflower
           ((0.92, 0.68, 0.10), (1.0, 0.86, 0.30), (0.75, 0.45, 0.08)),    # buttercup
           ((0.90, 0.84, 0.70), IVORY, GOLD),                              # daisy
           ((0.80, 0.36, 0.56), (0.95, 0.62, 0.74), (0.9, 0.8, 0.3)),      # campion pink
           ((0.48, 0.24, 0.66), (0.70, 0.48, 0.86), (0.95, 0.85, 0.4)),    # violet
           ((0.92, 0.46, 0.12), (1.0, 0.66, 0.30), (0.5, 0.2, 0.05))]      # marigold
    for fi in range(64):
        u = rnd.random() ** 0.8
        x = -HX * 0.8 + 1.65 * HX * u; y = rnd.uniform(-HY * 0.95, HY * 0.95)
        h = 0.32 - 0.22 * u + rnd.uniform(-0.04, 0.06)
        lean = Vector((0.5 * u + rnd.uniform(-0.2, 0.3), rnd.uniform(-0.3, 0.3), 1)).normalized()
        base = Vector((x, y, 0.03)); ph = rnd.uniform(0, 6)
        pts = []
        for i in range(5):
            t = i / 4
            p = base + lean * h * t + Vector((cos(ph + t * 5) * 0.015, sin(ph + t * 5) * 0.015, 0)) * sin(pi * t) \
                + Vector((0.08 * u * t * t, 0, -0.04 * u * t * t))
            pts.append(p)
        def scf(t, j, d, p): return C(mix(GRASS0, (0.35, 0.5, 0.18), t), 0.5 + 0.5 * t, t * t)
        tube(A, "VG_Foliage", pts, [0.005, 0.0045, 0.004, 0.0035, 0.003], 3, scf, cap=False)
        for k in range(2):
            t = 0.25 + 0.3 * k; p = pts[int(t * 4)]
            a = rnd.uniform(0, 2 * pi)
            leaf(A, "VG_Foliage", p, (cos(a), sin(a), 0.5), 0.06, 0.022, GRASS0, (0.4, 0.58, 0.2), t * t, t, droop=0.3)
        pc, pt, cc = PAL[fi % len(PAL)] if rnd.random() < 0.8 else rnd.choice(PAL)
        nrm = (pts[-1] - pts[-2]).normalized() + Vector((rnd.uniform(-.4, .4), rnd.uniform(-.4, .4), 0.3))
        flower(A, "VG_Bloom", pts[-1], nrm, rnd.uniform(0.022, 0.04), rnd.choice((5, 5, 6, 8)), jit(pc, rnd), pt, cc, 1.0,
               cup=rnd.uniform(0.1, 0.45), rot=rnd.uniform(0, 6))
    # foxglove / lupin spikes at hedge side
    for si in range(6):
        x = rnd.uniform(-HX * 0.9, -HX * 0.3); y = rnd.uniform(-HY * 0.85, HY * 0.85)
        h = rnd.uniform(0.38, 0.52); base = Vector((x, y, 0.03))
        c0, c1 = [((0.62, 0.22, 0.52), (0.92, 0.62, 0.82)), ((0.30, 0.30, 0.72), (0.62, 0.62, 0.95))][si % 2]
        pts = [base + Vector((0.02 * sin(i), 0, h * i / 7)) for i in range(8)]
        rad = [0.006, 0.006, 0.006, 0.024, 0.014, 0.022, 0.011, 0.005]
        def cf(t, j, d, p, c0=c0, c1=c1):
            if t < 0.35: return C(GRASS0, 0.6, t)
            return C(mix(c0, c1, (t - 0.35) * 1.6) if j % 2 else c0, 0.7 + 0.3 * t, t)
        tube(A, "VG_Bloom", pts, rad, 6, cf, cap=True, rough=0.3, seed=si)
    # tiny mushrooms
    for mi in range(10):
        x = rnd.uniform(-HX * 0.7, HX * 0.6); y = rnd.uniform(-HY * 0.9, HY * 0.9)
        s = rnd.uniform(0.6, 1.2); red = mi % 3 == 0
        base = Vector((x, y, 0.02)); h = 0.05 * s
        lean = Vector((rnd.uniform(-.2, .2), rnd.uniform(-.2, .2), 1)).normalized()
        st = [base + lean * h * t for t in (0, 0.5, 1.0)]
        tube(A, "VG_Bloom", st, [0.009 * s, 0.007 * s, 0.006 * s], 5, lambda t, j, d, p: C(IVORY, 0.55 + 0.4 * t, 0), cap=False)
        top = st[-1]
        cr = 0.03 * s
        cpts = [top - lean * 0.004, top + lean * 0.006, top + lean * cr * 0.6, top + lean * cr * 0.95]
        crad = [cr * 0.35, cr, cr * 0.8, cr * 0.35]
        capc = (0.78, 0.14, 0.08) if red else (0.58, 0.36, 0.18)
        def mcf(t, j, d, p, capc=capc, red=red):
            if t < 0.2: return C((0.85, 0.78, 0.62), 0.6, 0)
            c = capc
            if red and j % 3 == 0 and t > 0.5: c = IVORY
            return C(c, 0.8 + 0.2 * t, 0)
        tube(A, "VG_Bloom", cpts, crad, 7, mcf, cap=True, start_cap=True)
    return A

# ================================================================ ORCHARD TREE
def build_tree():
    rnd = random.Random(4242)
    A = Asset("orchard_tree", ["TR_Bark", "TR_Leaf", "TR_Bloom"])
    BARK = (0.34, 0.24, 0.17); BARK_D = (0.14, 0.10, 0.08); BARK_L = (0.50, 0.40, 0.30)
    def barkcol(t, j, d, p, sw=0.0):
        f = 0.5 + 0.5 * sin(j * 2.3 + p.z * 2.5 + noise.noise(p * 2) * 3)
        col = mix(BARK_D, mix(BARK, BARK_L, max(0, d.z)), f)
        if p.z < 0.7 and noise.noise(p * 5) > 0.15 and d.z > -0.3:
            col = mix(col, MOSS, 0.6)
        ao = (0.45 + 0.55 * f) * (0.7 + 0.3 * min(1, p.z / 0.8))
        return C(col, ao, sw * t)
    # crown lobes (center, radius)
    lobes = [(Vector((0.1, 0.0, 5.0)), 1.0)]
    for k in range(5):
        a = 2 * pi * k / 5 + 0.3
        lobes.append((Vector((cos(a) * 1.35, sin(a) * 1.35, 4.25 + 0.15 * sin(k * 2))), 0.92))
    for k in range(4):
        a = 2 * pi * k / 4 + 0.9
        lobes.append((Vector((cos(a) * 1.55, sin(a) * 1.55, 3.2)), 0.9))
    # trunk
    tp = []
    for i in range(13):
        t = i / 12; z = 2.05 * t
        tp.append(Vector((0.18 * sin(t * 2.4) + 0.05 * noise.noise(Vector((t * 4, 0, 0))),
                          0.1 * sin(t * 3.4 + 1), z)))
    tr = [0.46, 0.36, 0.29, 0.26, 0.245, 0.235, 0.23, 0.225, 0.225, 0.23, 0.24, 0.25, 0.24]
    tube(A, "TR_Bark", tp, tr, 11, barkcol, cap=True, rough=0.22, seed=1)
    # roots
    for k in range(6):
        a = 2 * pi * k / 6 + rnd.uniform(-0.3, 0.3)
        d = Vector((cos(a), sin(a), 0))
        p0 = Vector((0, 0, 0.55)) + d * 0.08; p2 = d * rnd.uniform(0.75, 1.0) + Vector((0, 0, -0.06))
        p1 = d * 0.35 + Vector((0, 0, 0.12))
        pts = gnarl_path(p0, p1, p2, 6, 0.06, k + 10)
        tube(A, "TR_Bark", pts, [0.2, 0.17, 0.12, 0.08, 0.05, 0.03], 6, barkcol, cap=True, rough=0.2, seed=k)
    fork = tp[-1]
    limb_paths = []
    # leader + limbs to lower lobes and top
    targets = [lobes[0]] + lobes[6:]
    for li, (c, r) in enumerate(targets):
        start = tp[9 + (li % 3)] if li else fork
        end = c - Vector((0, 0, r * 0.25))
        mid = start.lerp(end, 0.45) + Vector((0, 0, 0.35 if li else 0.2)) + Vector((rnd.uniform(-.2, .2), rnd.uniform(-.2, .2), 0))
        pts = gnarl_path(start, mid, end, 9, 0.18, li * 3.3)
        r0 = 0.17 if li == 0 else 0.15
        tube(A, "TR_Bark", pts, [r0 * (1 - 0.72 * i / 8) for i in range(9)], 8, lambda t, j, d, p: barkcol(t, j, d, p, 0.15),
             cap=True, rough=0.18, seed=li + 5)
        limb_paths.append(pts)
    # branches from limbs to mid lobes
    for k in range(1, 6):
        c, r = lobes[k]
        best = min(limb_paths, key=lambda pp: (pp[4] - c).length)
        start = best[rnd.choice((3, 4, 5))]
        end = c - Vector((0, 0, r * 0.2))
        mid = start.lerp(end, 0.5) + Vector((0, 0, 0.25))
        pts = gnarl_path(start, mid, end, 7, 0.15, k * 7.7)
        tube(A, "TR_Bark", pts, [0.085 * (1 - 0.65 * i / 6) for i in range(7)], 6,
             lambda t, j, d, p: barkcol(t, j, d, p, 0.25), cap=True, rough=0.15, seed=k + 20)
    # a few bare twigs peeking below crown (silhouette)
    for k in range(5):
        lp = limb_paths[1 + k % 4]; s = lp[5]
        d = (Vector((s.x, s.y, 0)).normalized() + Vector((rnd.uniform(-.5, .5), rnd.uniform(-.5, .5), 0.3))).normalized()
        pts = gnarl_path(s, s + d * 0.35 + Vector((0, 0, 0.1)), s + d * 0.75 + Vector((0, 0, 0.25)), 4, 0.06, k + 40)
        tube(A, "TR_Bark", pts, [0.035, 0.025, 0.016, 0.008], 4, lambda t, j, d, p: barkcol(t, j, d, p, 0.4), cap=True)
    # leaf masses
    LEAFC = [(0.85, 0.36, 0.10), (0.98, 0.66, 0.32), (0.93, 0.52, 0.14), (0.72, 0.18, 0.07), (0.72, 0.62, 0.20), (0.99, 0.76, 0.45)]
    LW = [0.25, 0.22, 0.24, 0.1, 0.07, 0.12]
    INNER = (0.66, 0.30, 0.09)
    leaf_budget = 1260
    total_r2 = sum(r * r for _, r in lobes)
    blossom_pts, fruit_pts = [], []
    for li, (c, r) in enumerate(lobes):
        hue = rnd.uniform(-0.12, 0.12)
        def cf(d, p, hue=hue):
            ao = 0.6 + 0.4 * max(0, d.z * 0.5 + 0.5)
            col = mix(INNER, (0.92, 0.55, 0.2), 0.45 + hue + 0.35 * d.z)
            return C(col, ao, 0.3)
        bv = blob(A, "TR_Leaf", c, (r, r, r * 0.8), 2, li * 1.9 + 0.5, 0.2, cf)
        nleaf = int(leaf_budget * r * r / total_r2)
        for k in range(nleaf):
            d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1) + 0.35)).normalized()
            sv = Vector((li * 1.9 * 3.1 + 0.5 * 3.1, 0, 0))
            p = c + Vector((d.x * r, d.y * r, d.z * r * 0.8)) * (0.93 + 0.2 * noise.noise(d * 1.6))
            idx = rnd.choices(range(len(LEAFC)), LW)[0]
            col = jit(mix(LEAFC[idx], (1.0, 0.7, 0.3), hue), rnd, 0.08)
            ao_h = 0.55 + 0.45 * min(1, max(0, (p.z - 2.3) / 3.4))
            ao_o = 0.7 + 0.3 * max(0, d.dot((p - Vector((0, 0, 4.2))).normalized()))
            dirv = d + Vector((rnd.uniform(-.6, .6), rnd.uniform(-.6, .6), rnd.uniform(-.2, .5)))
            L = rnd.uniform(0.27, 0.38)
            leaf(A, "TR_Leaf", p - d * 0.05, dirv, L, L * 0.62, mix(INNER, col, 0.45), col, 0.55, 1.0,
                 droop=0.2, fold=0.2, twist=rnd.uniform(-0.6, 0.6))
            # apply AO multiplier to last 5 verts
            for q in range(len(A.VC) - 5, len(A.VC)):
                r_, g_, b_, a_ = A.VC[q]; m = ao_h * ao_o
                A.VC[q] = (r_ * m, g_ * m, b_ * m, a_)
            if d.z > -0.2 and rnd.random() < 0.055: blossom_pts.append((p + d * 0.06, d))
            elif d.z < 0.3 and rnd.random() < 0.03: fruit_pts.append((p + d * 0.02, d))
    for (p, d) in blossom_pts:
        for k in range(2):
            q = p + Vector((rnd.uniform(-.07, .07), rnd.uniform(-.07, .07), rnd.uniform(-.03, .05)))
            flower(A, "TR_Bloom", q, d + Vector((0, 0, 0.6)), rnd.uniform(0.05, 0.075), 5,
                   (0.96, 0.62, 0.52), (0.99, 0.86, 0.74), (0.85, 0.55, 0.15), 1.0, cup=0.3, rot=rnd.uniform(0, 6))
    for (p, d) in fruit_pts:
        for k in range(rnd.choice((1, 2, 3))):
            q = p + Vector((rnd.uniform(-.06, .06), rnd.uniform(-.06, .06), -0.06 - 0.04 * k))
            s = rnd.uniform(0.85, 1.15)
            ap = [q + Vector((0, 0, z * s)) for z in (-0.04, -0.03, 0.0, 0.03, 0.04)]
            ar = [0.012 * s, 0.035 * s, 0.045 * s, 0.038 * s, 0.014 * s]
            gold = rnd.random() < 0.35
            def acf(t, j, d, pp, gold=gold):
                c = mix((0.62, 0.08, 0.05), (0.88, 0.25, 0.08), t) if not gold else mix((0.8, 0.45, 0.1), (0.95, 0.72, 0.25), t)
                if j % 3 == 0 and not gold: c = mix(c, (0.95, 0.6, 0.15), 0.35)
                return C(c, 0.6 + 0.4 * t, 0.8)
            tube(A, "TR_Bloom", ap, ar, 6, acf, cap=True, start_cap=True)
            tube(A, "TR_Bark", [ap[-1], ap[-1] + Vector((0.005, 0, 0.03))], [0.003, 0.002], 3,
                 lambda t, j, d, pp: C(BARK, 0.7, 0.8), cap=False)
    return A

def main():
    for ob in list(bpy.data.objects): bpy.data.objects.remove(ob)
    results = []
    for builder, fname, kinds, budget in [
            (build_bower, "bower.glb", ["stone", "foliage", "bloom", "bronze", "glow"], 8000),
            (build_verge, "verge.glb", ["stone", "foliage", "bloom"], 8000),
            (build_tree, "orchard_tree.glb", ["bark", "foliage", "bloom"], 14000)]:
        A = builder(); ob = build_object(A, kinds)
        nt = len(ob.data.loop_triangles) if False else A.tris()
        path = export(ob, fname)
        b = bounds(A)
        line = "%s tris=%d verts=%d mats=%d budget=%d  godot bounds x[%.3f,%.3f] y[%.3f,%.3f] z[%.3f,%.3f]" % (
            fname, nt, len(A.V), len(A.mats), budget, *b["x"], *b["y"], *b["z"])
        print("METRIC", line); results.append(line)
        if nt > budget: raise RuntimeError("over budget: " + line)
    with open(os.path.join(OUT, "metrics.txt"), "w") as f:
        f.write("\n".join(results) + "\n")

main()
