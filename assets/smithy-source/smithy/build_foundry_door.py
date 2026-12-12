# Foundry door: two ebonized blue-green board leaves in riveted black iron with
# botanical copper hinges at the outer edges. Quiet centre (Brann's head sits there).
# Blender 4.5, deterministic, standalone:
#   blender -b --factory-startup --python-exit-code 1 -P build_foundry_door.py
# Writes logs/forge-reredos/foundry_door.glb (+ preview_door.png unless DOOR_NO_PREVIEW=1).
# Contract kept from fixtures/build_fixtures.py build_door(): nodes door_leaf_L / door_leaf_R,
# origins (-/+0.73, 0, 1.4) Blender (Godot (+/-0.73, 1.4, 0)), no rotation, leaf 1.44 x 0.12 x 2.8,
# facing width 2.90 on 3.032 x 3.11 recessed backing, front = -Y Blender (+Z Godot).
import bpy, bmesh, math, os, json
from pathlib import Path
import numpy as np

OUT = Path(__file__).resolve().parents[3] / "logs/forge-reredos"
TEX = OUT / "textures"
TEX.mkdir(parents=True, exist_ok=True)
W, H, T = 2.9, 2.8, 0.12
LEAF_W = 1.44

# ---------------------------------------------------------------- textures (numpy, seeded)
def vnoise(n, cells, seed, cy=None):
    cy = cy or cells
    g = np.random.default_rng(seed).random((cy, cells))
    def axis(c):
        x = np.arange(n) / n * c; i0 = np.floor(x).astype(int) % c
        f = x - np.floor(x); return i0, (i0 + 1) % c, f * f * (3 - 2 * f)
    yi0, yi1, fy = axis(cy); xi0, xi1, fx = axis(cells)
    R = g[yi0, :] * (1 - fy)[:, None] + g[yi1, :] * fy[:, None]
    return R[:, xi0] * (1 - fx)[None, :] + R[:, xi1] * fx[None, :]

def fbm(n, base, octs, seed, cy=None):
    acc = np.zeros((n, n)); amp = 1.0; tot = 0.0
    for o in range(octs):
        acc += vnoise(n, base * 2 ** o, seed + o, (cy or base) * 2 ** o) * amp
        tot += amp; amp *= 0.5
    return acc / tot

def worley(n, npts, seed):
    p = np.random.default_rng(seed).random((npts, 2))
    yy, xx = np.mgrid[0:n, 0:n] / n
    d1 = np.full((n, n), 9.0)
    for px, py in p:
        dx = np.abs(xx - px); dx = np.minimum(dx, 1 - dx)
        dy = np.abs(yy - py); dy = np.minimum(dy, 1 - dy)
        d1 = np.minimum(d1, np.sqrt(dx * dx + dy * dy))
    return d1

def to_normal(h, k):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k
    l = np.sqrt(dx * dx + dy * dy + 1)
    return np.stack([-dx / l, -dy / l, 1 / l], -1) * 0.5 + 0.5

def save(name, rgb, cs="sRGB"):
    n = rgb.shape[0]
    a = np.concatenate([np.clip(rgb, 0, 1), np.ones((n, n, 1))], -1).astype(np.float32)
    img = bpy.data.images.new(name, n, n, alpha=False); img.colorspace_settings.name = cs
    img.pixels.foreach_set(a.ravel()); img.filepath_raw = str(TEX / (name + ".png"))
    img.file_format = "PNG"; img.save(); return img

def textures():
    N = 512
    yy, xx = np.mgrid[0:N, 0:N] / N
    # ebonized timber: vertical grain (v = height), wire-brushed open pores, deep blue-green
    warp = fbm(N, 3, 4, 5, 2) * 2.2
    rings = 0.5 + 0.5 * np.sin(2 * np.pi * (xx * 22 + warp + 0.15 * np.sin(yy * 6.3)))
    pores = (fbm(N, 96, 2, 9, 6) > 0.62).astype(float) * fbm(N, 40, 2, 13, 4)
    streak = fbm(N, 24, 3, 17, 2)
    tone = np.clip(0.35 * rings + 0.45 * streak + 0.2 * fbm(N, 4, 3, 21), 0, 1)
    dark = np.array([0.025, 0.07, 0.068]); mid = np.array([0.075, 0.175, 0.16]); lift = np.array([0.17, 0.27, 0.23])
    col = dark + (mid - dark) * tone[..., None]
    col += (lift - mid) * (np.clip(rings - 0.82, 0, 1) * 3.5 * streak)[..., None]   # worn grain highlights
    col *= (1 - 0.45 * pores)[..., None]
    wood_c = save("T_Door_Ebonized", col)
    h = rings * 0.35 + streak * 0.4 - pores * 0.9
    wood_n = save("T_Door_Ebonized_n", to_normal(h, 7.0), "Non-Color")
    # forged iron + copper share one hammered-dimple normal and ORM
    d = worley(N, 160, 77); dim = 1 - (d / d.max()) ** 0.55
    fine = fbm(N, 64, 2, 91)
    metal_n = save("T_Door_Hammered_n", to_normal(-dim * 0.7 + fine * 0.2, 5.0), "Non-Color")
    pat = np.clip((fbm(N, 6, 5, 55) - 0.58) * 5, 0, 1) * np.clip(dim * 1.5, 0, 1)
    copper = np.array([0.80, 0.42, 0.22]); deep = np.array([0.45, 0.20, 0.10])
    m = np.clip(fbm(N, 5, 4, 66) * 1.5 - 0.25 + 0.25 * (1 - dim), 0, 1)[..., None]
    cc = deep * (1 - m) + copper * m
    cc = cc * (1 - pat[..., None]) + np.array([0.22, 0.46, 0.40]) * pat[..., None]
    copper_c = save("T_Door_Copper", cc)
    iron = np.array([0.030, 0.032, 0.036]) + np.array([0.05, 0.05, 0.055]) * (fbm(N, 8, 4, 33) * (1 - dim))[..., None]
    iron_c = save("T_Door_Iron", iron)
    rough = np.clip(0.32 + 0.2 * fbm(N, 8, 4, 123) + 0.12 * dim + 0.3 * pat, 0.25, 0.8)
    orm = np.stack([1 - 0.3 * dim, rough, 1 - 0.85 * pat], -1)
    orm_i = save("T_Door_Metal_orm", orm, "Non-Color")
    return wood_c, wood_n, metal_n, copper_c, iron_c, orm_i

def material(name, base_img, normal_img, nstr, orm=None, rough=0.6, metal=0.0, rough_scale=None):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]; L = nt.links.new
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = base_img; L(t.outputs["Color"], b.inputs["Base Color"])
    if orm:
        o = nt.nodes.new("ShaderNodeTexImage"); o.image = orm
        sep = nt.nodes.new("ShaderNodeSeparateColor"); L(o.outputs["Color"], sep.inputs["Color"])
        L(sep.outputs["Green"], b.inputs["Roughness"]); L(sep.outputs["Blue"], b.inputs["Metallic"])
    else:
        b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    n = nt.nodes.new("ShaderNodeTexImage"); n.image = normal_img
    nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = nstr
    L(n.outputs["Color"], nm.inputs["Color"]); L(nm.outputs["Normal"], b.inputs["Normal"])
    return m

# ---------------------------------------------------------------- geometry kit (Blender coords)
KEYS = ["wood", "iron", "copper"]

class Leaf:
    def __init__(self): self.g = {k: {"v": [], "f": [], "s": [], "uvo": []} for k in KEYS}
    def add(self, mat, verts, faces, smooth, uvo=(0.0, 0.0)):
        g = self.g[mat]; o = len(g["v"]); g["v"] += verts
        g["f"] += [tuple(i + o for i in f) for f in faces]; g["s"] += smooth; g["uvo"] += [uvo] * len(faces)

def prism_xz(leaf, mat, poly, y0, y1, smooth=False, uvo=(0, 0)):
    """Extrude an XZ outline (front face at y0 < y1, y0 is toward the viewer)."""
    poly = list(poly)
    a = sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly)))
    if a < 0: poly.reverse()
    n = len(poly)
    v = [(x, y0, z) for x, z in poly] + [(x, y1, z) for x, z in poly]
    f = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    f += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    leaf.add(mat, v, f, [False, False] + [smooth] * n, uvo)

def box(leaf, mat, x0, x1, y0, y1, z0, z1, uvo=(0, 0)):
    prism_xz(leaf, mat, [(x0, z0), (x1, z0), (x1, z1), (x0, z1)], y0, y1, uvo=uvo)

def dome(leaf, mat, x, z, y_face, r, h, segs=8):
    """Rivet head: low domed cap sitting on the surface at y_face, bulging toward -Y."""
    v = [(x + r * math.cos(2 * math.pi * i / segs), y_face + 0.002, z + r * math.sin(2 * math.pi * i / segs)) for i in range(segs)]
    v += [(x + 0.65 * r * math.cos(2 * math.pi * i / segs), y_face - h * 0.75, z + 0.65 * r * math.sin(2 * math.pi * i / segs)) for i in range(segs)]
    v.append((x, y_face - h, z))
    f = [(i, (i + 1) % segs, segs + (i + 1) % segs, segs + i) for i in range(segs)]
    f += [(segs + i, segs + (i + 1) % segs, 2 * segs) for i in range(segs)]
    f = [tuple(reversed(q)) for q in f]
    leaf.add(mat, v, f, [True] * len(f))

def cyl_z(leaf, mat, x, y, z0, z1, r, segs=12):
    v = [(x + r * math.cos(2 * math.pi * i / segs), y + r * math.sin(2 * math.pi * i / segs), z) for z in (z0, z1) for i in range(segs)]
    f = [tuple(reversed(range(segs))), tuple(range(segs, 2 * segs))]
    f += [(i, (i + 1) % segs, segs + (i + 1) % segs, segs + i) for i in range(segs)]
    leaf.add(mat, v, f, [False, False] + [True] * segs)

def torus_xz(leaf, mat, cx, cy, cz, R, r, seg=20, mseg=6):
    v = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        for j in range(mseg):
            b = 2 * math.pi * j / mseg; rr = R + r * math.cos(b)
            v.append((cx + rr * math.cos(a), cy + r * math.sin(b), cz + rr * math.sin(a)))
    f = []
    for i in range(seg):
        for j in range(mseg):
            a, b2 = i * mseg + j, ((i + 1) % seg) * mseg + j
            f.append((a, b2, ((i + 1) % seg) * mseg + (j + 1) % mseg, i * mseg + (j + 1) % mseg))
    leaf.add(mat, v, f, [True] * len(f))

def bez(p0, p1, p2, p3, n):
    out = []
    for i in range(n + 1):
        t = i / n; u = 1 - t
        out.append(tuple(u**3 * p0[k] + 3 * u * u * t * p1[k] + 3 * u * t * t * p2[k] + t**3 * p3[k] for k in range(2)))
    return out

def ribbon(leaf, mat, pts, w0, w1, y0, y1, smooth=True):
    n = len(pts); Lf, Rt = [], []
    for i, (x, z) in enumerate(pts):
        a = pts[max(i - 1, 0)]; b = pts[min(i + 1, n - 1)]
        dx, dz = b[0] - a[0], b[1] - a[1]; l = math.hypot(dx, dz) or 1
        nx, nz = -dz / l, dx / l; w = (w0 + (w1 - w0) * (i / (n - 1)) ** 0.8) * 0.5
        Lf.append((x + nx * w, z + nz * w)); Rt.append((x - nx * w, z - nz * w))
    prism_xz(leaf, mat, Lf + Rt[::-1], y0, y1, smooth)

def leaf_blade(leaf, mat, base, ang, length, width, y0, y1):
    """Pointed botanical leaf (lens outline) with a scored midrib-free silhouette."""
    ca, sa = math.cos(ang), math.sin(ang); pts = []
    for i in range(9):
        t = i / 8; w = width * math.sin(math.pi * t) ** 0.8 * (1 - 0.35 * t)
        pts.append((t * length, w))
    for i in range(7, 0, -1):
        t = i / 8; w = width * math.sin(math.pi * t) ** 0.8 * (1 - 0.35 * t)
        pts.append((t * length, -w * 0.75))
    prism_xz(leaf, mat, [(base[0] + u * ca - v * sa, base[1] + u * sa + v * ca) for u, v in pts], y0, y1, True)

def spiral(cx, cz, r0, r1, a0, turns, n, sgn):
    return [(cx + (r0 + (r1 - r0) * i / n) * math.cos(a0 + sgn * 2 * math.pi * turns * i / n),
             cz + (r0 + (r1 - r0) * i / n) * math.sin(a0 + sgn * 2 * math.pi * turns * i / n)) for i in range(n + 1)]

# ---------------------------------------------------------------- the leaf design
def build_leaf(s):
    L = Leaf(); cx = s * 0.73
    xin, xout = s * 0.01, s * 1.45          # meeting edge / hinge edge
    lo, hi = min(xin, xout), max(xin, xout)
    FY = -T / 2                              # board face plane (-0.06)
    # core slab (back face and edges) + vertical V-jointed boards on the front
    # Extend only the recessed backing to the actual masonry and lintel.
    # Offset the two boards in depth so the 6 mm centre overlap cannot z-fight.
    # The level removes both leaves when the Foundry unlocks.
    reveal = s * 0.003
    box(L, "wood", -1.516 if s < 0 else -0.003, 0.003 if s < 0 else 1.516,
        -0.045 + reveal, T / 2 + reveal, 0.0, 3.11, uvo=(0.37 * s, 0.0))
    rng = np.random.default_rng(31 if s > 0 else 32)
    nb = 5; bw = LEAF_W / nb
    for k in range(nb):
        x0 = lo + k * bw + 0.004; x1 = lo + (k + 1) * bw - 0.004
        proud = rng.uniform(0.0, 0.0035)
        box(L, "wood", x0, x1, FY - proud, -0.04, 0.012, H - 0.012, uvo=(rng.random(), rng.random()))
    # black iron frame: slim stiles + rails, chamfered by the bevel, riveted
    FW, FWi, IY = 0.085, 0.05, FY - 0.016
    box(L, "iron", lo + (0 if s < 0 else 0), lo + (FW if s < 0 else FWi), IY, FY + 0.002, 0.0, H)
    box(L, "iron", hi - (FWi if s < 0 else FW), hi, IY, FY + 0.002, 0.0, H)
    box(L, "iron", lo, hi, IY, FY + 0.002, H - 0.09, H)
    box(L, "iron", lo, hi, IY, FY + 0.002, 0.0, 0.13)
    # gentle lancet inner frame line at the head of the leaf (vertical emphasis, no stripes)
    arc_pts = bez((xout - s * FW, 2.18), (xout - s * FW, 2.52), (xin + s * 0.30, 2.66), (xin + s * FWi, 2.68), 14)
    ribbon(L, "iron", arc_pts, 0.032, 0.026, IY + 0.002, FY + 0.002)
    for z in np.arange(0.065, H - 0.04, 0.205):
        dome(L, "iron", xout - s * FW * 0.5, z, IY, 0.0125, 0.009)
        dome(L, "iron", xin + s * FWi * 0.5, z, IY, 0.010, 0.007)
    for x in np.linspace(lo + 0.16, hi - 0.16, 7):
        dome(L, "iron", x, 0.065, IY, 0.0125, 0.009); dome(L, "iron", x, H - 0.045, IY, 0.0125, 0.009)
    # botanical copper strap hinges at the outer edge: knuckle, tapering strap, vine scroll and leaves
    CY0, CY1 = IY - 0.014, IY + 0.002
    for hz, up in ((0.50, 1), (2.26, -1)):
        cyl_z(L, "copper", xout, FY + 0.02, hz - 0.17, hz + 0.17, 0.034, 14)
        cyl_z(L, "iron", xout, FY + 0.02, hz - 0.20, hz - 0.17, 0.024, 10)
        cyl_z(L, "iron", xout, FY + 0.02, hz + 0.17, hz + 0.20, 0.024, 10)
        box(L, "copper", min(xout, xout - s * 0.05), max(xout, xout - s * 0.05), CY0, FY + 0.02, hz - 0.075, hz + 0.075)
        stem = bez((xout, hz), (xout - s * 0.25, hz + up * 0.01), (xout - s * 0.45, hz - up * 0.03), (xout - s * 0.62, hz + up * 0.05), 14)
        ribbon(L, "copper", stem, 0.15, 0.045, CY0, CY1)
        ex, ez = stem[-1]
        for sg, (r1, turns) in ((1, (0.10, 1.05)), (-1, (0.075, 0.95))):
            sp = spiral(ex - s * 0.02, ez + sg * 0.11, r1, 0.015, -sg * math.pi / 2, turns, 22, -s * sg)
            ribbon(L, "copper", [(ex, ez)] + sp, 0.04, 0.014, CY0 + 0.002, CY1)
        # leaves sprouting along the stem and the tip (alternating, sculpted lens shapes)
        for t_i, side, ln in ((4, 1, 0.13), (7, -1, 0.12), (10, 1, 0.10), (13, -1, 0.09)):
            px, pz = stem[t_i]; dxs = -s
            ang = math.atan2(side * 0.9, dxs * 0.6)
            leaf_blade(L, "copper", (px, pz), ang, ln, 0.035, CY0 + 0.003, CY1)
        leaf_blade(L, "copper", (ex, ez), math.atan2(0, -s), 0.12, 0.04, CY0 + 0.003, CY1)
        for x in (xout - s * 0.12, xout - s * 0.32, xout - s * 0.50):
            dome(L, "iron", x, hz + 0.004 * up, CY0, 0.011, 0.007)
    # meeting-edge hardware below head height: copper rose boss + quiet iron drop ring
    rx, rz = s * 0.17, 1.02
    rose = [(rx + (0.065 + 0.012 * math.cos(6 * a)) * math.cos(a), rz + (0.065 + 0.012 * math.cos(6 * a)) * math.sin(a))
            for a in np.linspace(0, 2 * math.pi, 37)[:-1]]
    prism_xz(L, "copper", rose, CY0, IY + 0.004, True)
    for k in range(6):
        a = k * math.pi / 3 + math.pi / 6
        leaf_blade(L, "copper", (rx + 0.018 * math.cos(a), rz + 0.018 * math.sin(a)), a, 0.042, 0.016, CY0 - 0.004, CY0 + 0.001)
    dome(L, "iron", rx, rz, CY0 - 0.004, 0.016, 0.012)
    box(L, "iron", rx - 0.012, rx + 0.012, CY0 - 0.03, CY0 + 0.001, rz - 0.075, rz - 0.05)
    torus_xz(L, "iron", rx, CY0 - 0.026, rz - 0.135, 0.07, 0.0095, 24, 6)
    return L

# ---------------------------------------------------------------- assemble
def leaf_object(L, name, origin, mats):
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new("UVMap")
    for mi, key in enumerate(KEYS):
        g = L.g[key]; vs = [bm.verts.new((x - origin[0], y - origin[1], z - origin[2])) for x, y, z in g["v"]]
        for f, sm, uvo in zip(g["f"], g["s"], g["uvo"]):
            face = bm.faces.new([vs[i] for i in f]); face.material_index = mi; face.smooth = sm
            face.normal_update(); n = face.normal; ax = max(range(3), key=lambda i: abs(n[i]))
            sc = 1.1 if key == "wood" else 0.35
            for l in face.loops:
                c = l.vert.co
                wx, wy, wz = c.x + origin[0], c.y + origin[1], c.z + origin[2]
                u, v = (wx, wz) if ax == 1 else ((wy, wz) if ax == 0 else (wx, wy))
                l[uvl].uv = (u / sc + uvo[0], v / (sc * 1.5 if key == "wood" else sc) + uvo[1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for k in KEYS: me.materials.append(mats[k])
    ob = bpy.data.objects.new(name, me); ob.location = origin
    bpy.context.scene.collection.objects.link(ob)
    md = ob.modifiers.new("Bevel", "BEVEL"); md.width = 0.0035; md.segments = 2
    md.limit_method = "ANGLE"; md.angle_limit = math.radians(35); md.use_clamp_overlap = True
    return ob

def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    wc, wn, mn, cc, ic, orm = textures()
    mats = {"wood": material("M_Door_EbonizedTimber", wc, wn, 1.0, rough=0.72),
            "iron": material("M_Door_BlackIron", ic, mn, 0.55, orm=orm),
            "copper": material("M_Door_BotanicalCopper", cc, mn, 0.4, orm=orm)}
    for s, side in ((-1, "L"), (1, "R")):
        leaf_object(build_leaf(s), f"door_leaf_{side}", (s * 0.73, 0.0, H / 2), mats)
    path = OUT / "foundry_door.glb"
    kw = dict(filepath=str(path), export_format="GLB", export_yup=True, export_apply=True,
              export_image_format="JPEG", export_lights=False, export_cameras=False)
    try: bpy.ops.export_scene.gltf(**kw, export_jpeg_quality=82)
    except TypeError: bpy.ops.export_scene.gltf(**kw)
    # verify the exported file
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=str(path))
    dg = bpy.context.evaluated_depsgraph_get(); info = {}
    for ob in sorted((o for o in bpy.context.scene.objects if o.type == "MESH"), key=lambda o: o.name):
        me = ob.evaluated_get(dg).to_mesh(); me.calc_loop_triangles()
        co = np.array([tuple(ob.matrix_world @ v.co) for v in me.vertices])
        info[ob.name] = dict(origin=[round(c, 4) for c in ob.matrix_world.translation], rot=[round(c, 4) for c in ob.matrix_world.to_euler()],
                             tris=len(me.loop_triangles), min=co.min(0).round(3).tolist(), max=co.max(0).round(3).tolist(),
                             materials=[m.name for m in ob.data.materials])
        ob.evaluated_get(dg).to_mesh_clear()
    names = sorted(info); allmin = np.min([info[n]["min"] for n in names], 0); allmax = np.max([info[n]["max"] for n in names], 0)
    ok = (names == ["door_leaf_L", "door_leaf_R"] and abs(info["door_leaf_L"]["origin"][0] + 0.73) < 1e-4
          and abs(info["door_leaf_R"]["origin"][0] - 0.73) < 1e-4 and abs(info["door_leaf_R"]["origin"][2] - 1.4) < 1e-4
          and allmax[0] < 1.519 and allmin[0] > -1.519 and allmin[2] >= -1e-4 and allmax[2] <= 3.11 + 1e-4)
    stats = dict(nodes=info, bbox_min=allmin.tolist(), bbox_max=allmax.tolist(), glb_bytes=os.path.getsize(path), pass_=bool(ok))
    (OUT / "door_stats.json").write_text(json.dumps(stats, indent=1))
    print("DOOR_STATS", json.dumps({k: v for k, v in stats.items() if k != "nodes"}), {n: info[n]["tris"] for n in names})
    assert ok, stats

main()
