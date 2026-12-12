"""Brann's Forge: builds output/apse.glb (armory END SCREEN rose window) and output/easel.glb.
Deterministic. Run: blender -b -t 3 --factory-startup --python-exit-code 1 -P src/build_screen.py
Godot coords (x right, y up, +z toward viewer) are authored; Blender = (x, -z, y); exported with export_yup.
"""
import bpy, bmesh, math, os
import numpy as np
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "output")
TEX = os.path.join(ROOT, "build", "tex")
os.makedirs(OUT, exist_ok=True); os.makedirs(TEX, exist_ok=True)
TAU = 2 * math.pi
PARTS = []
MATS = {}

def B(x, y, z): return Vector((x, -z, y))

# ---------------------------------------------------------------- textures
def upsample(g, n):
    k = g.shape[0]; x = np.linspace(0, k - 1, n); i0 = np.floor(x).astype(int); i1 = np.minimum(i0 + 1, k - 1); f = x - i0
    rows = g[i0] * (1 - f)[:, None] + g[i1] * f[:, None]
    return rows[:, i0] * (1 - f)[None, :] + rows[:, i1] * f[None, :]

def fbm(n, seed, oct=(4, 8, 16, 32), amp=(0.5, 0.25, 0.15, 0.1)):
    rng = np.random.default_rng(seed); out = np.zeros((n, n))
    for o, a in zip(oct, amp): out += a * upsample(rng.random((o + 1, o + 1)), n)
    return (out - out.min()) / (np.ptp(out) + 1e-9)

def save_img(name, rgb):
    h, w, _ = rgb.shape
    rgba = np.concatenate([np.clip(rgb, 0, 1), np.ones((h, w, 1))], axis=2).astype(np.float32)
    img = bpy.data.images.new(name, w, h, alpha=False)
    img.pixels.foreach_set(rgba.ravel())
    path = os.path.join(TEX, name + ".png")
    img.filepath_raw = path; img.file_format = "PNG"; img.save()
    bpy.data.images.remove(img)
    return bpy.data.images.load(path)

def tex_oak(n=256):
    ys, xs = np.mgrid[0:n, 0:n] / n
    warp = fbm(n, 3, (3, 6, 12, 24))
    g = np.sin((xs * 38 + warp * 9) * TAU / 2) * 0.5 + 0.5
    fine = fbm(n, 4, (32, 64, 128, 128), (0.4, 0.3, 0.2, 0.1))
    t = np.clip(0.55 * g ** 3 + 0.45 * fine, 0, 1)[..., None]
    light = np.array([0.50, 0.30, 0.13]); dark = np.array([0.24, 0.12, 0.05])
    return dark + (light - dark) * (1 - t)

def tex_mottle(base, var, seed, n=256, scale=(4, 8, 16, 64)):
    m = fbm(n, seed, scale)[..., None]
    return np.array(base) * (1 - var) + np.array(base) * 2 * var * m

def tex_gilt(n=256):
    rng = np.random.default_rng(9); m = np.zeros((n, n))
    ys, xs = np.mgrid[0:n, 0:n]
    for cx, cy, r in zip(rng.integers(0, n, 160), rng.integers(0, n, 160), rng.integers(6, 18, 160)):
        d = np.hypot(xs - cx, ys - cy); m += np.clip(1 - d / r, 0, 1) ** 2 * 0.5
    m = np.clip(m, 0, 1)[..., None]; f = fbm(n, 11)[..., None]
    gold = np.array([0.80, 0.55, 0.22]); bronze = np.array([0.52, 0.30, 0.13])
    return bronze + (gold - bronze) * np.clip(0.35 + 0.5 * f + 0.3 * m, 0, 1)

def grad(t, stops):
    out = np.zeros(t.shape + (3,))
    for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
        k = np.clip((t - t0) / (t1 - t0), 0, 1)[..., None]
        sel = ((t >= t0) & (t <= t1))[..., None]
        out = np.where(sel, np.array(c0) + (np.array(c1) - np.array(c0)) * k, out)
    return out

def mix(col, mask, c, a=1.0):
    m = (mask.astype(float) * a)[..., None]
    return col * (1 - m) + np.array(c) * m

def tex_glass(N=768):
    ys, xs = np.mgrid[0:N, 0:N]
    u = (xs + 0.5) / N * 2 - 1; v = (ys + 0.5) / N * 2 - 1
    r = np.hypot(u, v); ang = np.arctan2(v, u)
    t = np.clip((v + 0.12) / 1.0, 0, 1)
    col = grad(t, [(0, (1.0, 0.70, 0.24)), (0.22, (0.98, 0.47, 0.20)), (0.45, (0.86, 0.30, 0.36)),
                   (0.7, (0.48, 0.24, 0.56)), (1.0, (0.14, 0.20, 0.50))])
    rays = 0.5 + 0.5 * np.cos(ang * 32)
    col *= (0.88 + 0.16 * rays)[..., None]
    d = np.hypot(u, v)
    col = mix(col, d < 0.36, (1.0, 0.78, 0.34), np.clip((0.36 - d) / 0.08, 0, 1) * 0.8)
    col = mix(col, d < 0.28, (1.0, 0.86, 0.46))
    # far snowy range
    far = -0.16 + np.maximum.reduce([0.62 - 1.55 * np.abs(u + 0.6), 0.52 - 1.5 * np.abs(u - 0.64),
                                     0.20 - 1.6 * np.abs(u + 0.12), 0.32 - 1.9 * np.abs(u - 0.30)]) \
        + 0.025 * np.sin(u * 41) + 0.015 * np.sin(u * 97)
    far = np.maximum(far, -0.2)
    m_far = v < far
    shade = np.where(np.sin(u * 23 + v * 9) > 0.2, 1.0, 0.82)
    fc = np.array((0.40, 0.36, 0.64)) * shade[..., None]
    col = np.where(m_far[..., None], fc, col)
    snow = m_far & (v > far - 0.11) & (far > 0.08)
    col = mix(col, snow, (0.96, 0.76, 0.68))
    col = mix(col, snow & (u > -0.6) & (u < 0.0) & (u > 0.64 - 1.0), (0.99, 0.62, 0.48), 0.5)
    # pine ridge
    saw = 1 - np.abs(((u * 15) % 1) * 2 - 1)
    pine = -0.30 + 0.16 * np.abs(u) ** 1.2 + 0.06 * saw + 0.02 * np.sin(u * 5)
    col = mix(col, v < pine, (0.08, 0.27, 0.22))
    col = mix(col, (v < pine) & (v > pine - 0.025), (0.14, 0.40, 0.30))
    # meadow
    mead = -0.40 + 0.12 * u * u + 0.03 * np.sin(u * 7)
    mc = grad(np.clip((mead - v) / 0.6, 0, 1), [(0, (0.52, 0.72, 0.20)), (0.5, (0.30, 0.56, 0.16)), (1.0, (0.16, 0.40, 0.14))])
    col = np.where((v < mead)[..., None], mc, col)
    # river reflecting sunset
    cx = 0.10 * np.sin(v * 8 + 1.0); w = 0.012 + np.clip(-v - 0.38, 0, 1) * 0.16
    riv = (v < mead + 0.005) & (np.abs(u - cx) < w)
    col = mix(col, riv, (0.98, 0.70, 0.36))
    col = mix(col, riv & (np.abs(u - cx) > w * 0.55), (0.30, 0.62, 0.78))
    # autumn trees
    rng = np.random.default_rng(21)
    tc = [(0.96, 0.44, 0.10), (0.82, 0.15, 0.10), (1.0, 0.72, 0.14), (0.92, 0.32, 0.08)]
    for i in range(46):
        tu = rng.uniform(-0.8, 0.8); tv = rng.uniform(-0.78, -0.32)
        if abs(tu - 0.10 * math.sin(tv * 8 + 1.0)) < 0.12: continue
        rad = rng.uniform(0.035, 0.07) * (1.2 if tv < -0.55 else 0.9)
        dd = np.hypot((u - tu) * 1.0, (v - tv) * 1.15)
        col = mix(col, (dd < rad) & (r < 0.86), tc[i % 4])
        col = mix(col, (dd < rad * 0.5) & (r < 0.86) & ((u - tu) < 0), (1.0, 0.80, 0.30), 0.45)
    for i in range(18):  # dark pines in foreground
        tu = rng.uniform(-0.85, 0.85); tv = rng.uniform(-0.82, -0.45)
        if abs(tu - 0.10 * math.sin(tv * 8 + 1.0)) < 0.12: continue
        h = 0.16; tri = (v > tv) & (v < tv + h) & (np.abs(u - tu) < (tv + h - v) * 0.32)
        col = mix(col, tri, (0.05, 0.25, 0.17))
    # jewel border
    seg = np.floor((ang + math.pi) / TAU * 32).astype(int)
    jew = np.array([(0.72, 0.07, 0.12), (1.0, 0.70, 0.18), (0.04, 0.50, 0.56), (0.13, 0.55, 0.22), (0.98, 0.70, 0.18), (0.16, 0.24, 0.72)])
    bc = jew[seg % 6]
    border = r >= 0.86
    col = np.where(border[..., None], bc, col)
    a_c = (seg + 0.5) / 32 * TAU - math.pi
    pd = np.hypot(u - 0.93 * np.cos(a_c), v - 0.93 * np.sin(a_c))
    col = mix(col, border & (pd < 0.028), (0.95, 0.88, 0.70))
    # voronoi glass cuts inside picture
    pts = rng.uniform(-0.9, 0.9, (190, 2))
    d1 = np.full(u.shape, 9.0); d2 = np.full(u.shape, 9.0); idx = np.zeros(u.shape, int)
    for k, (px, py) in enumerate(pts):
        dk = np.hypot(u - px, v - py)
        nd2 = np.where(dk < d1, d1, np.minimum(d2, dk)); idx = np.where(dk < d1, k, idx)
        d1 = np.minimum(d1, dk); d2 = nd2
    edge = d2 - d1
    sector = np.floor((ang + math.pi) / TAU * 16).astype(int)
    cell = np.where(border, seg + 500, idx * 16 + sector)
    jit = np.random.default_rng(5).uniform(0.84, 1.10, 5000)[cell % 5000]
    glow = 0.78 + 0.26 * np.clip(np.where(border, 1, edge / 0.06), 0, 1)
    mott = 0.93 + 0.12 * fbm(N, 33, (8, 16, 48, 96))
    col = col * (jit * glow * mott)[..., None]
    # leads
    a16 = ang / (TAU / 16); fr = np.abs(a16 - np.round(a16)) * (TAU / 16) * r
    a32 = (ang + math.pi) / (TAU / 32); f32 = np.abs(a32 - np.round(a32)) * (TAU / 32) * r
    lead = (np.abs(r - 0.30) < 0.016) | (np.abs(r - 0.86) < 0.018) | ((fr < 0.013) & (r > 0.30) & (r < 0.86)) \
        | ((f32 < 0.010) & border) | ((edge < 0.009) & (r > 0.31) & (r < 0.85)) | (r > 0.985)
    col = mix(col, lead, (0.07, 0.05, 0.035))
    return np.clip(col, 0, 0.97)

# ---------------------------------------------------------------- materials
def make_mat(name, color=None, img=None, metal=0.0, rough=0.6, emit=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; p = nt.nodes["Principled BSDF"]
    p.inputs["Metallic"].default_value = metal; p.inputs["Roughness"].default_value = rough
    if img is not None:
        tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = img
        nt.links.new(tn.outputs["Color"], p.inputs["Base Color"])
        if emit > 0:
            nt.links.new(tn.outputs["Color"], p.inputs["Emission Color"])
    else:
        p.inputs["Base Color"].default_value = (*color, 1)
    if emit > 0: p.inputs["Emission Strength"].default_value = emit
    MATS[name] = m
    return m

# ---------------------------------------------------------------- geometry helpers
def box_uv(bm, s=1.0):
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal; a = max(range(3), key=lambda i: abs(n[i]))
        for l in f.loops:
            c = l.vert.co
            l[uv].uv = (c.y * s, c.z * s) if a == 0 else ((c.x * s, c.z * s) if a == 1 else (c.x * s, c.y * s))

def emit(bm, mat, smooth=False, uv=True, recalc=True):
    if recalc: bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    if uv: box_uv(bm)
    me = bpy.data.meshes.new("m"); bm.to_mesh(me); bm.free()
    me.materials.append(MATS[mat])
    if smooth:
        for p in me.polygons: p.use_smooth = True
    ob = bpy.data.objects.new("o", me); bpy.context.collection.objects.link(ob); PARTS.append(ob)
    return ob

def xf(bm, loc, rotz=0.0, rotx=0.0, scale=(1, 1, 1)):
    """scale given in Godot (x,y,z); rotz about Godot z (CCW seen by viewer); rotx about Godot x."""
    S = Matrix.Diagonal((scale[0], scale[2], scale[1], 1))
    R = Matrix.Rotation(-rotz, 4, "Y") @ Matrix.Rotation(rotx, 4, "X")
    bmesh.ops.transform(bm, matrix=Matrix.Translation(B(*loc)) @ R @ S, verts=bm.verts[:])

def box(c, s, mat, bev=0.008, seg=1, rotz=0.0):
    seg = min(seg, 1)
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts: v.co = Vector((v.co.x * s[0], v.co.y * s[2], v.co.z * s[1]))
    if bev > 0: bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bev, segments=seg, affect="EDGES", profile=0.5)
    xf(bm, c, rotz); return emit(bm, mat)

def ellip(c, rad, mat, rotz=0.0, us=10, vs=6):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=us, v_segments=vs, radius=1.0)
    xf(bm, c, rotz, scale=rad); return emit(bm, mat, smooth=True)

def cyl(c, r1, r2, h, mat, segs=12, facing=False, rotz=0.0):
    """cylinder along Godot y (or along Godot z if facing)."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=h)
    if facing: bmesh.ops.rotate(bm, verts=bm.verts[:], cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2, 3, "X"))
    xf(bm, c, rotz); return emit(bm, mat, smooth=not facing)

def lathe(c, prof, mat, segs=12):
    """prof: [(radius, height)] around Godot y axis."""
    bm = bmesh.new(); rings = []
    for r, h in prof:
        rings.append([bm.verts.new((r * math.cos(TAU * i / segs), r * math.sin(TAU * i / segs), h)) for i in range(segs)])
    for a, b in zip(rings, rings[1:]):
        for i in range(segs):
            j = (i + 1) % segs; bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(list(reversed(rings[0]))); bm.faces.new(rings[-1])
    xf(bm, c); return emit(bm, mat, smooth=True)

def revolve_z(c, prof, mat, segs=64, a0=0.0, a1=TAU, smooth=True):
    """closed cross-section prof [(r, z)] revolved about Godot z axis through c."""
    full = abs(a1 - a0 - TAU) < 1e-6
    n = segs if full else segs + 1
    bm = bmesh.new(); rings = []
    for i in range(n):
        a = a0 + (a1 - a0) * i / segs
        rings.append([bm.verts.new(B(c[0] + r * math.cos(a), c[1] + r * math.sin(a), c[2] + z)) for r, z in prof])
    P = len(prof)
    for i in range(segs):
        A = rings[i]; Bn = rings[(i + 1) % n]
        for k in range(P):
            kk = (k + 1) % P; bm.faces.new((A[k], A[kk], Bn[kk], Bn[k]))
    if not full:
        bm.faces.new(rings[0]); bm.faces.new(list(reversed(rings[-1])))
    return emit(bm, mat, smooth=smooth)

def tube(pts, radii, mat, segs=6, caps=True):
    pts = [Vector(p) for p in pts]; bm = bmesh.new(); rings = []
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        ref = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
        n1 = t.cross(ref).normalized(); n2 = t.cross(n1).normalized()
        r = radii[i] if isinstance(radii, (list, tuple)) else radii
        ring = []
        for k in range(segs):
            a = TAU * k / segs; q = p + (n1 * math.cos(a) + n2 * math.sin(a)) * r
            ring.append(bm.verts.new(B(q.x, q.y, q.z)))
        rings.append(ring)
    for A, Bn in zip(rings, rings[1:]):
        for k in range(segs):
            kk = (k + 1) % segs; bm.faces.new((A[k], A[kk], Bn[kk], Bn[k]))
    if caps: bm.faces.new(rings[0]); bm.faces.new(list(reversed(rings[-1])))
    return emit(bm, mat, smooth=True)

def prism(pts2, z0, z1, mat, bev=0.0):
    """fan-triangulated star-convex polygon (Godot xy) extruded z0..z1."""
    bm = bmesh.new()
    cx = sum(p[0] for p in pts2) / len(pts2); cy = sum(p[1] for p in pts2) / len(pts2)
    F = [bm.verts.new(B(x, y, z1)) for x, y in pts2]; Bk = [bm.verts.new(B(x, y, z0)) for x, y in pts2]
    cf = bm.verts.new(B(cx, cy, z1)); cb = bm.verts.new(B(cx, cy, z0)); n = len(pts2)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((cf, F[i], F[j])); bm.faces.new((cb, Bk[j], Bk[i])); bm.faces.new((F[i], Bk[i], Bk[j], F[j]))
    return emit(bm, mat)

def star(cx, cy, ro, ri, pts, z0, z1, mat, rot=math.pi / 2):
    P = [(cx + (ro if k % 2 == 0 else ri) * math.cos(rot + math.pi * k / pts),
          cy + (ro if k % 2 == 0 else ri) * math.sin(rot + math.pi * k / pts)) for k in range(2 * pts)]
    return prism(P, z0, z1, mat)

def finish(name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in PARTS: o.select_set(True)
    bpy.context.view_layer.objects.active = PARTS[0]
    bpy.ops.object.join()
    ob = bpy.context.active_object; ob.name = name; ob.data.name = name
    tris = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    path = os.path.join(OUT, name + ".glb")
    kw = dict(filepath=path, export_format="GLB", use_selection=True, export_yup=True, export_apply=True,
              export_materials="EXPORT", export_cameras=False, export_lights=False)
    try: bpy.ops.export_scene.gltf(**kw, export_vertex_color="NONE")
    except TypeError: bpy.ops.export_scene.gltf(**kw)
    co = np.array([v.co[:] for v in ob.data.vertices])
    g = np.stack([co[:, 0], co[:, 2], -co[:, 1]], 1)
    print(f"[BUILD] {name}: tris={tris} mats={len(ob.data.materials)} min={g.min(0).round(4)} max={g.max(0).round(4)}")
    PARTS.clear()
    return ob, tris, g.min(0), g.max(0)

# ---------------------------------------------------------------- APSE (end screen)
W2 = 2.68; Y0 = 0.03; Y1 = 3.68; RAIL = 0.95
WC = (0.0, 2.27); RG = 1.18; RF = 1.32

def wheatsheaf(cx, cy, s, mat="Gilt", z=0.03):
    rng = np.random.default_rng(int(abs(cx) * 100))
    for k in range(9):
        f = (k - 4) / 4.0
        top = (cx + f * 0.30 * s, cy + (0.36 - 0.10 * f * f) * s, z + 0.01 * (k % 3))
        tie = (cx + f * 0.025 * s, cy, z + 0.02)
        bot = (cx + f * 0.16 * s, cy - 0.46 * s, z)
        mid = ((tie[0] + top[0]) / 2, (tie[1] + top[1]) / 2 + 0.02 * s, z + 0.01)
        tube([bot, tie, mid, top], [0.010 * s, 0.012 * s, 0.009 * s, 0.007 * s], mat, segs=4)
        ang = math.atan2(top[1] - mid[1], top[0] - mid[0])
        ec = (top[0] + math.cos(ang) * 0.07 * s, top[1] + math.sin(ang) * 0.07 * s, top[2])
        ellip(ec, (0.085 * s, 0.026 * s, 0.022 * s), mat, rotz=ang, us=6, vs=4)
        # grains as ridges
        for gsd in ():
            ellip((ec[0] - math.sin(ang) * gsd * 0.018 * s, ec[1] + math.cos(ang) * gsd * 0.018 * s, ec[2] + 0.004),
                  (0.06 * s, 0.014 * s, 0.014 * s), mat, rotz=ang + gsd * 0.15, us=5, vs=3)
        tip = (ec[0] + math.cos(ang) * 0.17 * s, ec[1] + math.sin(ang) * 0.17 * s, ec[2])
        tube([ec, tip], [0.004 * s, 0.002 * s], mat, segs=3)
    # garnet ribbon band and bow
    revolve_z((cx, cy, z + 0.02), [(0.0, 0.0)], "Garnet") if False else None
    box((cx, cy, z + 0.035), (0.20 * s, 0.05 * s, 0.05), "Garnet", bev=0.012, seg=2)
    for sd in (-1, 1):
        ellip((cx + sd * 0.09 * s, cy + 0.03 * s, z + 0.06), (0.07 * s, 0.035 * s, 0.02), "Garnet", rotz=sd * 0.5)
        tube([(cx + sd * 0.02 * s, cy - 0.01 * s, z + 0.06), (cx + sd * 0.08 * s, cy - 0.12 * s, z + 0.06),
              (cx + sd * 0.06 * s, cy - 0.24 * s, z + 0.05)], [0.016 * s, 0.014 * s, 0.01 * s], "Garnet", segs=5)

def peacock(px, sd):
    """sd=+1: bird on left facing +x (toward window)."""
    by = RAIL + 0.36; z = 0.03
    X = lambda dx: px + sd * dx
    # tail fan behind
    base = (X(-0.12), by + 0.02)
    for row, (n, L, a0, a1, zz) in enumerate([(10, 0.70, 62, 172, -0.005), (6, 0.50, 76, 156, 0.012)]):
        for i in range(n):
            a = math.radians(a0 + (a1 - a0) * i / (n - 1))
            dx, dy = math.cos(a), math.sin(a)
            ux = dx * sd  # fan opens up and away from the window
            tip = (base[0] + ux * L, base[1] + dy * L, zz)
            ang = math.atan2(dy, ux)
            tube([(base[0], base[1], zz), (base[0] + ux * L * 0.6, base[1] + dy * L * 0.6, zz), tip],
                 [0.010, 0.007, 0.004], "Gilt", segs=4)
            vc = (base[0] + ux * L * 0.72, base[1] + dy * L * 0.72, zz + 0.006)
            ellip(vc, (L * 0.30, 0.085 if row == 0 else 0.07, 0.014), "Teal", rotz=ang, us=8, vs=4)
            ec = (base[0] + ux * L * 0.86, base[1] + dy * L * 0.86, zz + 0.02)
            cyl(ec, 0.052, 0.052, 0.012, "Gilt", segs=8, facing=True)
            cyl((ec[0], ec[1], ec[2] + 0.009), 0.032, 0.032, 0.010, "Garnet", segs=6, facing=True)
    # body
    ellip((X(0.0), by, z), (0.21, 0.15, 0.10), "Teal", rotz=sd * 0.35)
    ellip((X(0.12), by + 0.07, z + 0.01), (0.11, 0.12, 0.085), "Teal")
    ellip((X(-0.03), by + 0.02, z + 0.07), (0.17, 0.085, 0.03), "Gilt", rotz=sd * 0.25)   # wing
    ellip((X(-0.07), by - 0.01, z + 0.09), (0.11, 0.055, 0.02), "Gilt", rotz=sd * 0.15)
    tube([(X(0.13), by + 0.10, z), (X(0.20), by + 0.26, z), (X(0.18), by + 0.40, z), (X(0.23), by + 0.50, z)],
         [0.075, 0.055, 0.042, 0.038], "Teal", segs=8)
    hx, hy = X(0.25), by + 0.53
    ellip((hx, hy, z), (0.062, 0.05, 0.045), "Teal")
    cyl((X(0.31), hy - 0.005, z), 0.018, 0.002, 0.07, "Gilt", segs=6, rotz=-sd * math.pi / 2)
    ellip((X(0.268), hy + 0.01, z + 0.04), (0.012, 0.012, 0.008), "Ivory", us=6, vs=4)
    for k in range(5):
        a = math.radians(70 + 12 * k) if sd > 0 else math.radians(110 - 12 * k)
        tip = (hx + math.cos(a) * 0.15, hy + math.sin(a) * 0.15, z)
        tube([(hx, hy + 0.03, z), tip], [0.004, 0.003], "Gilt", segs=3, caps=False)
        ellip(tip, (0.016, 0.022, 0.008), "Gilt", us=6, vs=4)
    for lx in (0.02, 0.08):
        tube([(X(lx), by - 0.10, z), (X(lx + 0.01), RAIL + 0.13, z), (X(lx), RAIL + 0.03, z)], [0.013, 0.010, 0.010], "Gilt", segs=5)
        for t in (-0.6, 0, 0.6):
            ftp = (X(lx) + math.sin(t) * 0.05 * sd, RAIL + 0.012, z + math.cos(t) * 0.05)
            tube([(X(lx), RAIL + 0.02, z), ftp], [0.008, 0.005], "Gilt", segs=4)

def build_apse():
    # back slab: glazed peacock-teal plaster
    box((0, (Y0 + Y1) / 2, -0.10), (2 * W2, Y1 - Y0, 0.10), "Teal", bev=0.0)
    # ---- wainscot
    box((0, (Y0 + RAIL) / 2, -0.03), (2 * W2 - 0.02, RAIL - Y0, 0.04), "Oak", bev=0.004)
    box((0, Y0 + 0.07, 0.04), (2 * W2, 0.14, 0.22), "Oak", bev=0.02, seg=2)                 # plinth
    box((0, Y0 + 0.155, 0.02), (2 * W2 - 0.02, 0.03, 0.22), "Gilt", bev=0.008, seg=2)     # bronze base bead
    box((0, RAIL - 0.02, 0.02), (2 * W2, 0.06, 0.22), "Oak", bev=0.022, seg=2)            # cap rail
    box((0, RAIL - 0.065, 0.02), (2 * W2 - 0.04, 0.025, 0.18), "Gilt", bev=0.008, seg=2)  # gilt bead under rail
    npan = 6; pw = (2 * W2 - 0.24) / npan
    for i in range(npan):
        x = -W2 + 0.12 + pw * (i + 0.5); pc = (Y0 + 0.19 + RAIL - 0.09) / 2; ph = RAIL - 0.09 - (Y0 + 0.19)
        box((x, pc, 0.0), (pw - 0.10, ph, 0.03), "Oak", bev=0.03, seg=2)
        box((x, pc, 0.03), (pw - 0.24, ph - 0.14, 0.025), "Oak", bev=0.012, seg=1)
        prism([(x, pc + 0.20), (x + 0.15, pc), (x, pc - 0.20), (x - 0.15, pc)], 0.04, 0.05, "Teal")
        star(x, pc, 0.13, 0.05, 8, 0.05, 0.064, "Ivory", rot=math.pi / 2)
        cyl((x, pc, 0.07), 0.035, 0.035, 0.02, "Gilt", segs=12, facing=True)
    for i in range(npan + 1):  # muntins with gilt studs
        x = -W2 + 0.12 + pw * i
        box((x, (Y0 + 0.19 + RAIL - 0.09) / 2, 0.035), (0.07, RAIL - 0.28, 0.05), "Oak", bev=0.012)
        for yy in (0.32, RAIL - 0.2):
            ellip((x, yy, 0.065), (0.018, 0.018, 0.012), "Gilt", us=6, vs=4)
    # ---- pilasters & cornice
    for sx in (-1, 1):
        x = sx * (W2 - 0.10)
        box((x, (RAIL + 3.50) / 2, 0.0), (0.20, 3.50 - RAIL, 0.10), "Oak", bev=0.02, seg=2)
        box((x, (RAIL + 3.50) / 2, 0.055), (0.08, 3.50 - RAIL - 0.36, 0.02), "Teal", bev=0.006)
        for yy in (RAIL + 0.10, 3.40):
            box((x, yy, 0.03), (0.20, 0.05, 0.14), "Gilt", bev=0.012, seg=2)
        for k in range(4):
            ellip((x, RAIL + 0.45 + k * 0.55, 0.075), (0.026, 0.026, 0.016), "Gilt", us=8, vs=5)
    box((0, 3.60, 0.04), (2 * W2, 0.16, 0.22), "Oak", bev=0.025, seg=2)
    box((0, 3.505, 0.03), (2 * W2 - 0.03, 0.035, 0.18), "Gilt", bev=0.01, seg=2)
    for k in range(27):  # dentils
        box((-W2 + 0.10 + k * (2 * W2 - 0.2) / 26, 3.46, 0.0), (0.05, 0.05, 0.08), "Oak", bev=0.0)
    # garnet banner band under cornice with ivory stars
    box((0, 3.39, -0.045), (2 * W2 - 0.44, 0.10, 0.012), "Garnet", bev=0.0)
    # ---- garnet niches behind peacocks
    for sx in (-1, 1):
        nx = sx * 1.92; P = []
        for k in range(17): a = math.pi * k / 16; P.append((nx + 0.48 * math.cos(a), 2.36 + 0.48 * math.sin(a)))
        P += [(nx - 0.48, RAIL + 0.01), (nx + 0.48, RAIL + 0.01)]
        prism(P, -0.05, -0.035, "Garnet")
        revolve_z((nx, 2.36, -0.03), [(0.47, -0.01), (0.52, -0.01), (0.52, 0.015), (0.47, 0.015)], "Gilt", segs=24, a0=0, a1=math.pi)
        for sy in (-1, 1):
            box((nx + sy * 0.495, (RAIL + 2.36) / 2, -0.028), (0.05, 2.36 - RAIL, 0.025), "Gilt", bev=0.006)
    # ---- rose window
    cx, cy = WC
    bm = bmesh.new(); seg = 64
    ctr = bm.verts.new(B(cx, cy, -0.03))
    ring = [bm.verts.new(B(cx + RG * math.cos(TAU * i / seg), cy + RG * math.sin(TAU * i / seg), -0.03)) for i in range(seg)]
    for i in range(seg): bm.faces.new((ctr, ring[i], ring[(i + 1) % seg]))
    uvl = bm.loops.layers.uv.verify()
    for f in bm.faces:
        for l in f.loops:
            co = l.vert.co; l[uvl].uv = ((co.x - cx) / RG * 0.5 + 0.5, (co.z - cy) / RG * 0.5 + 0.5)
    emit(bm, "Glass", uv=False, recalc=False)
    # oak moulded frame, gilt lips
    revolve_z((cx, cy, 0), [(RG - 0.03, -0.04), (RF, -0.04), (RF, 0.05), (RF - 0.04, 0.10), (RG + 0.05, 0.10), (RG - 0.03, 0.03)], "Oak", segs=56)
    revolve_z((cx, cy, 0), [(RF - 0.02, 0.0), (RF + 0.06, 0.0), (RF + 0.06, 0.035), (RF - 0.02, 0.035)], "Gilt", segs=56, smooth=False)
    revolve_z((cx, cy, 0.07), [(RG + 0.018 * math.cos(a), 0.018 * math.sin(a)) for a in np.linspace(0, TAU, 5)[:-1]], "Gilt", segs=56)
    for k in range(16):
        a = TAU * (k + 0.5) / 16
        ellip((cx + (RF - 0.07) * math.cos(a), cy + (RF - 0.07) * math.sin(a), 0.105), (0.022, 0.022, 0.014), "Gilt", us=6, vs=4)
    # gilt sun-wheel tracery (matches leads painted at r=.30, .86 and 16 spokes)
    for rr in (0.30, 0.86):
        revolve_z((cx, cy, -0.012), [(RG * rr + 0.018 * math.cos(a), 0.016 * math.sin(a)) for a in np.linspace(0, TAU, 5)[:-1]], "Gilt", segs=48)
    for k in range(16):
        a = TAU * k / 16; rm = RG * (0.30 + 0.86) / 2
        box((cx + rm * math.cos(a), cy + rm * math.sin(a), -0.012), (RG * 0.56, 0.026, 0.026), "Gilt", bev=0.008, rotz=a)
        ellip((cx + RG * 0.86 * math.cos(a), cy + RG * 0.86 * math.sin(a), -0.0), (0.028, 0.028, 0.018), "Gilt", us=6, vs=4)
    lathe((cx, cy, -0.012), [(0.001, 0), (0.001, 0.001)], "Gilt") if False else None
    # ivory sunburst rays radiating from the frame
    for k in range(40):
        a = TAU * k / 40; L = 0.30 if k % 2 == 0 else 0.17
        ex, ey = cx + (RF + 0.06 + L) * math.cos(a), cy + (RF + 0.06 + L) * math.sin(a)
        if ey > 3.36: L = max(0.0, (3.36 - cy) / max(math.sin(a), 1e-3) - RF - 0.06)
        if ey < RAIL + 0.08 or L < 0.05: continue
        if abs(ex) > 1.40 and ey < 2.85: continue  # leave room for niches
        r0 = RF + 0.06; w = 0.035 if k % 2 == 0 else 0.025
        pa = (cx + r0 * math.cos(a - w / r0 * 1.0), cy + r0 * math.sin(a - w / r0))
        pb = (cx + r0 * math.cos(a + w / r0), cy + r0 * math.sin(a + w / r0))
        pt = (cx + (r0 + L) * math.cos(a), cy + (r0 + L) * math.sin(a))
        prism([pa, pt, pb], -0.05, -0.035, "Ivory")
    # scattered ivory stars on the teal wall (echo of the starry hall ceiling)
    for (sx_, sy_, r) in [(-2.25, 3.10, 0.07), (2.25, 3.10, 0.07), (-1.55, 3.22, 0.05), (1.55, 3.22, 0.05),
                          (-2.32, 1.30, 0.045), (2.32, 1.30, 0.045)]:
        star(sx_, sy_, r, r * 0.38, 8, -0.05, -0.035, "Ivory")
    # ---- peacocks & wheatsheaves
    peacock(-1.80, +1); peacock(1.80, -1)
    for sx in (-1, 1):
        wheatsheaf(sx * 1.92, 2.98, 0.78)
        # keystone sun medallion between upper stars
    cyl((cx, 3.47, 0.10), 0.11, 0.11, 0.05, "Gilt", segs=20, facing=True)
    star(cx, 3.47, 0.10, 0.05, 12, 0.12, 0.135, "Ivory")
    cyl((cx, 3.47, 0.14), 0.035, 0.035, 0.02, "Garnet", segs=12, facing=True)
    box((cx, RAIL + 0.03, 0.03), (0.6, 0.05, 0.16), "Gilt", bev=0.015, seg=2)  # sill under window
    return finish("apse")

# ---------------------------------------------------------------- EASEL
def build_easel():
    for sx in (-1, 1):
        x = sx * 0.70
        # sled foot, carved with stepped top
        box((x, 0.045, -0.075), (0.25, 0.09, 0.36), "Oak", bev=0.025, seg=2)
        box((x, 0.105, -0.075), (0.19, 0.04, 0.28), "Oak", bev=0.015, seg=2)
        for zz in (-0.235, 0.085):  # bronze sabots
            box((x, 0.03, zz), (0.25, 0.06, 0.04), "Gilt", bev=0.008, seg=1)
        # post
        box((x, 0.96, -0.075), (0.13, 1.66, 0.15), "Oak", bev=0.018, seg=2)
        box((x, 0.20, -0.075), (0.17, 0.08, 0.17), "Gilt", bev=0.012, seg=2)  # bronze shoe
        for yy in (0.62, 1.30):
            box((x, yy, -0.075), (0.15, 0.04, 0.17), "Oak", bev=0.012, seg=2)
        for side in (-1, 1):  # gilt fluting relief on outer/inner faces
            box((x + side * 0.067, 0.96, -0.075), (0.012, 1.10, 0.05), "Gilt", bev=0.004)
            cyl((x + side * 0.072, 1.62, -0.075), 0.045, 0.045, 0.018, "Gilt", segs=14, rotz=math.pi / 2) if False else None
            bm = bmesh.new()
            bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=14, radius1=0.045, radius2=0.04, depth=0.016)
            bmesh.ops.rotate(bm, verts=bm.verts[:], cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2, 3, "Y"))
            xf(bm, (x + side * 0.072, 1.60, -0.075)); emit(bm, "Gilt", smooth=True)
            star(0, 0, 1, 1, 1, 0, 0, "Gilt") if False else None
            ellip((x + side * 0.082, 1.60, -0.075), (0.012, 0.028, 0.028), "Teal", us=8, vs=6)
            ellip((x + side * 0.072, 0.40, -0.075), (0.012, 0.035, 0.035), "Gilt", us=8, vs=6)
        # finial cap (top at 1.82)
        box((x, 1.80, -0.075), (0.16, 0.04, 0.17), "Oak", bev=0.012, seg=2)
        lathe((x, 1.79, -0.075), [(0.05, 0.0), (0.035, 0.0), (0.03, 0.0)][:1] + [(0.05, 0.0)], "Gilt") if False else None
        # rear raking leg (second leg) and front scroll
        tube([(x, 1.12, -0.15), (x, 0.70, -0.19), (x, 0.13, -0.215)], [0.032, 0.03, 0.028], "Oak", segs=8)
        cyl((x, 0.13, -0.215), 0.034, 0.034, 0.03, "Gilt", segs=10)
        pts = []
        for i in range(14):  # volute curl at the foot front (below y .22)
            t = i / 13; a = math.pi * 0.5 + t * math.pi * 1.6; rr = 0.07 * (1 - 0.55 * t)
            pts.append((x, 0.135 + 0.0 + rr * math.sin(a) * 0.9 + 0.02, 0.02 + rr * math.cos(a) * -1))
        tube([(x, 0.205, -0.06)] + pts, 0.017, "Oak", segs=6)
        for side in (-1, 1):
            tube([(x + side * 0.05, 0.12, -0.06), (x + side * 0.05, 0.17, -0.11), (x + side * 0.05, 0.20, -0.14)], 0.012, "Gilt", segs=5)
    # stretchers (all behind z=0)
    box((0, 0.36, -0.10), (1.27, 0.08, 0.06), "Oak", bev=0.02, seg=2)
    box((0, 0.36, -0.066), (1.10, 0.025, 0.012), "Gilt", bev=0.004)
    cyl((0, 0.36, -0.065), 0.075, 0.075, 0.02, "Gilt", segs=20, facing=True)
    star(0, 0.36, 0.07, 0.03, 12, -0.062, -0.05, "Teal")
    box((0, 1.04, -0.12), (1.27, 0.05, 0.04), "Oak", bev=0.012)
    # crest rail with arched gilt sun at the top
    box((0, 1.745, -0.10), (1.27, 0.07, 0.06), "Oak", bev=0.018, seg=2)
    revolve_z((0, 1.62, -0.10), [(0.17, -0.02), (0.20, -0.02), (0.20, 0.02), (0.17, 0.02)], "Oak", segs=20, a0=0.25, a1=math.pi - 0.25)
    cyl((0, 1.70, -0.068), 0.10, 0.10, 0.02, "Gilt", segs=24, facing=True)
    star(0, 1.70, 0.115, 0.06, 12, -0.07, -0.056, "Gilt")
    cyl((0, 1.70, -0.054), 0.04, 0.04, 0.012, "Garnet", segs=14, facing=True)
    for sx in (-1, 1):
        # scrolling acanthus on crest
        pts = []
        for i in range(12):
            t = i / 11; a = t * math.pi * 1.5; rr = 0.06 * (1 - 0.5 * t)
            pts.append((sx * (0.32 + 0.20 * t) + sx * rr * math.sin(a) * 0.4, 1.70 + rr * math.cos(a) * 0.9, -0.07))
        tube([(sx * 0.12, 1.70, -0.07)] + pts, 0.014, "Gilt", segs=5)
    return finish("easel")

def reset():
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)

def main():
    reset()
    oak = save_img("oak", tex_oak()); teal = save_img("teal_glaze", tex_mottle((0.05, 0.30, 0.33), 0.35, 7, scale=(4, 8, 32, 96)))
    gilt = save_img("gilt", tex_gilt()); glass = save_img("rose_glass", tex_glass())
    garnet = save_img("garnet", tex_mottle((0.40, 0.05, 0.07), 0.25, 13, scale=(8, 32, 64, 128)))
    make_mat("Oak", img=oak, rough=0.62); make_mat("Teal", img=teal, rough=0.45)
    make_mat("Gilt", img=gilt, metal=0.9, rough=0.38); make_mat("Garnet", img=garnet, rough=0.75)
    make_mat("Ivory", color=(0.84, 0.78, 0.64), rough=0.55)
    make_mat("Glass", img=glass, rough=0.18, emit=2.2)
    a = build_apse()
    reset()
    e = build_easel()
    with open(os.path.join(ROOT, "build", "metrics.txt"), "w") as f:
        for n, r in (("apse", a), ("easel", e)):
            f.write(f"{n} tris={r[1]} min={r[2].round(4).tolist()} max={r[3].round(4).tolist()}\n")

main()
