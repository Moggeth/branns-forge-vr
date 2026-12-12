# Forge Reredos: art-nouveau-industrial arch around Brann's rear doorway.
# Blender 4.5, deterministic, standalone:
#   blender --background --factory-startup --python build_forge_reredos.py
# Writes the GLB, textures, preview and stats under logs/forge-reredos.
# Authoring is in Godot coords (x right, y up, +z toward viewer); g2b converts.
import bpy, bmesh, math, os, json
from pathlib import Path
import numpy as np

OUT = Path(__file__).resolve().parents[3] / "logs/forge-reredos"
TEX = os.path.join(OUT, "textures")
os.makedirs(TEX, exist_ok=True)
NO_PREVIEW = os.environ.get("REREDOS_NO_PREVIEW") == "1"

CLEAR_X, CLEAR_Y = 1.52, 2.84
MAX_W, MAX_TOP, ZMIN, ZMAX = 5.8, 4.85, -0.10, 0.25

def g2b(x, y, z):
    return (x, -z, y)

# ---------------------------------------------------------------- textures
def vnoise(n, cells, seed):
    r = np.random.default_rng(seed)
    g = r.random((cells, cells))
    x = np.arange(n) / n * cells
    i0 = np.floor(x).astype(int) % cells
    i1 = (i0 + 1) % cells
    f = x - np.floor(x)
    f = f * f * (3 - 2 * f)
    R = g[i0, :] * (1 - f)[:, None] + g[i1, :] * f[:, None]
    return R[:, i0] * (1 - f)[None, :] + R[:, i1] * f[None, :]

def fbm(n, base, octs, seed):
    acc = np.zeros((n, n)); amp = 1.0; tot = 0.0
    for o in range(octs):
        acc += vnoise(n, base * 2 ** o, seed + o) * amp
        tot += amp; amp *= 0.5
    return acc / tot

def worley(n, npts, seed):
    r = np.random.default_rng(seed)
    p = r.random((npts, 2))
    yy, xx = np.mgrid[0:n, 0:n] / n
    d1 = np.full((n, n), 9.0); d2 = np.full((n, n), 9.0)
    for px, py in p:
        dx = np.abs(xx - px); dx = np.minimum(dx, 1 - dx)
        dy = np.abs(yy - py); dy = np.minimum(dy, 1 - dy)
        d = np.sqrt(dx * dx + dy * dy)
        d2 = np.where(d < d1, d1, np.minimum(d2, d))
        d1 = np.minimum(d1, d)
    return d1, d2

def height_to_normal(h, strength):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * strength
    nz = np.ones_like(h)
    l = np.sqrt(dx * dx + dy * dy + 1)
    return np.stack([(-dx / l) * 0.5 + 0.5, (-dy / l) * 0.5 + 0.5, (nz / l) * 0.5 + 0.5], -1)

def save_img(name, rgb, colorspace="sRGB"):
    n = rgb.shape[0]
    rgba = np.concatenate([np.clip(rgb, 0, 1), np.ones((n, n, 1))], -1).astype(np.float32)
    img = bpy.data.images.new(name, n, n, alpha=False)
    img.colorspace_settings.name = colorspace
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = os.path.join(TEX, name + ".png")
    img.file_format = "PNG"
    img.save()
    return img

def make_textures():
    N = 512
    # stone: blackened forge sandstone, chisel grain + pitting
    g = fbm(N, 4, 6, 11); s = fbm(N, 32, 3, 31)
    d1, _ = worley(N, 60, 41)
    pits = np.clip(1 - d1 * 18, 0, 1) ** 2
    h = g * 0.7 + s * 0.3 - pits * 0.35
    base = np.array([0.46, 0.42, 0.38]); dark = np.array([0.17, 0.15, 0.14])
    t = np.clip((g - 0.30) * 1.9, 0, 1)[..., None]
    col = dark * (1 - t) + base * t
    col = col * (0.85 + 0.3 * s[..., None]) - pits[..., None] * 0.08
    stone_c = save_img("T_Reredos_Stone", col)
    stone_n = save_img("T_Reredos_Stone_n", height_to_normal(h, 6.0), "Non-Color")
    # hammered metal: dimples
    d1, d2 = worley(N, 140, 77)
    dim = (d1 / d1.max()); dim = 1 - dim ** 0.6
    fine = fbm(N, 64, 2, 91)
    hm = -dim * 0.6 + fine * 0.15
    metal_n = save_img("T_Reredos_Hammered_n", height_to_normal(hm, 5.0), "Non-Color")
    pat = fbm(N, 6, 5, 55)
    copper = np.array([0.78, 0.47, 0.27]); bronze = np.array([0.62, 0.45, 0.24])
    mixc = np.clip(fbm(N, 3, 3, 66) * 1.6 - 0.3, 0, 1)[..., None]
    col = copper * mixc + bronze * (1 - mixc)
    col = col * (0.88 + 0.14 * (1 - dim[..., None]))
    patina = np.clip((pat - 0.60) * 5, 0, 1)[..., None] * np.clip(dim * 1.4, 0, 1)[..., None]
    col = col * (1 - patina) + np.array([0.30, 0.50, 0.42]) * patina
    bronze_c = save_img("T_Reredos_Bronze", col)
    # ORM (R=AO, G=roughness, B=metallic): modest 0.30..0.58
    rough = 0.30 + 0.18 * fbm(N, 8, 4, 123) + 0.12 * dim + 0.25 * patina[..., 0]
    orm = np.stack([np.ones((N, N)) - 0.25 * dim, np.clip(rough, 0.25, 0.7), 1 - 0.8 * patina[..., 0]], -1)
    orm_i = save_img("T_Reredos_Metal_orm", orm, "Non-Color")
    # embers: glowing cracks
    E = 128
    e1, e2 = worley(E, 50, 202)
    crack = np.clip(1 - (e2 - e1) * 40, 0, 1) ** 1.5
    heat = fbm(E, 4, 4, 303)
    v = np.clip(crack * (0.6 + heat) + heat * 0.25, 0, 1)[..., None]
    ember = np.array([0.08, 0.02, 0.01]) * (1 - v) + np.array([1.0, 0.42, 0.10]) * v
    ember_i = save_img("T_Reredos_Embers", ember)
    return dict(stone_c=stone_c, stone_n=stone_n, metal_n=metal_n, bronze_c=bronze_c,
                orm=orm_i, ember=ember_i)

# ---------------------------------------------------------------- materials
def tex_node(nt, img, x, y):
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = img; t.location = (x, y)
    return t

def make_mat(name, base=(0.5, 0.5, 0.5), base_tex=None, normal_tex=None, nstr=1.0,
             orm=None, metallic=0.0, rough=0.5, emis_tex=None, emis=0.0, emis_col=None):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]; L = nt.links.new
    if base_tex:
        L(tex_node(nt, base_tex, -600, 300).outputs["Color"], b.inputs["Base Color"])
    else:
        b.inputs["Base Color"].default_value = (*base, 1)
    if orm:
        t = tex_node(nt, orm, -600, 0)
        sep = nt.nodes.new("ShaderNodeSeparateColor"); sep.location = (-350, 0)
        L(t.outputs["Color"], sep.inputs["Color"])
        L(sep.outputs["Green"], b.inputs["Roughness"])
        L(sep.outputs["Blue"], b.inputs["Metallic"])
    else:
        b.inputs["Metallic"].default_value = metallic
        b.inputs["Roughness"].default_value = rough
    if normal_tex:
        t = tex_node(nt, normal_tex, -600, -300)
        nm = nt.nodes.new("ShaderNodeNormalMap"); nm.location = (-300, -300)
        nm.inputs["Strength"].default_value = nstr
        L(t.outputs["Color"], nm.inputs["Color"]); L(nm.outputs["Normal"], b.inputs["Normal"])
    if emis_col:
        b.inputs["Emission Color"].default_value = (*emis_col, 1); b.inputs["Emission Strength"].default_value = emis
    if emis_tex:
        L(tex_node(nt, emis_tex, -600, -600).outputs["Color"], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = emis
        b.inputs["Base Color"].default_value = (0.05, 0.02, 0.01, 1)
    return m

# ---------------------------------------------------------------- geometry kit
MATS = ["stone", "soot", "bronze", "iron", "enamel", "ember", "amber"]
GEO = {k: {"v": [], "f": [], "s": []} for k in MATS}

def add(mat, verts, faces, smooth):
    g = GEO[mat]; o = len(g["v"])
    g["v"].extend(verts)
    g["f"].extend([tuple(i + o for i in f) for f in faces])
    g["s"].extend(smooth)

def area(poly):
    return 0.5 * sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
                     for i in range(len(poly)))

def prism(mat, poly, z0, z1, smooth_sides=False):
    poly = list(poly)
    if area(poly) < 0: poly.reverse()
    n = len(poly)
    v = [(x, y, z0) for x, y in poly] + [(x, y, z1) for x, y in poly]
    f = [tuple(range(n, 2 * n)), tuple(reversed(range(n)))]
    f += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    add(mat, v, f, [False, False] + [smooth_sides] * n)

def box(mat, x0, x1, y0, y1, z0, z1):
    prism(mat, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1)

def arcpts(cx, cy, r, a0, a1, n):
    return [(cx + r * math.cos(a0 + (a1 - a0) * i / n), cy + r * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]

def arc_block(mat, cx, cy, r0, r1, a0, a1, n, z0, z1):
    prism(mat, arcpts(cx, cy, r1, a0, a1, n) + arcpts(cx, cy, r0, a1, a0, n), z0, z1)

def ring(mat, cx, cy, r0, r1, z0, z1, segs):
    v = []
    for i in range(segs):
        a = 2 * math.pi * i / segs; c, s = math.cos(a), math.sin(a)
        v += [(cx + r1 * c, cy + r1 * s, z1), (cx + r0 * c, cy + r0 * s, z1),
              (cx + r0 * c, cy + r0 * s, z0), (cx + r1 * c, cy + r1 * s, z0)]
    f = []; sm = []
    for i in range(segs):
        a, b = 4 * i, 4 * ((i + 1) % segs)
        f += [(a, b, b + 1, a + 1), (a + 1, b + 1, b + 2, a + 2), (a + 2, b + 2, b + 3, a + 3), (a + 3, b + 3, b, a)]
        sm += [False, True, False, True]
    add(mat, v, f, sm)

def disc(mat, cx, cy, r, z0, z1, segs):
    prism(mat, arcpts(cx, cy, r, 0, 2 * math.pi, segs)[:-1], z0, z1, smooth_sides=True)

def cyl_y(mat, x, z, y0, y1, r0, r1, segs):
    v = []
    for y, r in ((y0, r0), (y1, r1)):
        for i in range(segs):
            a = 2 * math.pi * i / segs
            v.append((x + r * math.cos(a), y, z + r * math.sin(a)))
    f = [tuple(range(segs)), tuple(range(segs, 2 * segs))]
    f += [(i, (i + 1) % segs, segs + (i + 1) % segs, segs + i) for i in range(segs)]
    add(mat, v, f, [False, False] + [True] * segs)

def bez(p0, p1, p2, p3, n):
    out = []
    for i in range(n + 1):
        t = i / n; u = 1 - t
        out.append((u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]))
    return out

def ribbon(mat, pts, w0, w1, z0, z1):
    n = len(pts); L, R = [], []
    for i, (x, y) in enumerate(pts):
        a = pts[max(i - 1, 0)]; b = pts[min(i + 1, n - 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]; l = math.hypot(dx, dy) or 1
        nx, ny = -dy / l, dx / l
        w = (w0 + (w1 - w0) * i / (n - 1)) * 0.5
        L.append((x + nx * w, y + ny * w)); R.append((x - nx * w, y - ny * w))
    prism(mat, L + R[::-1], z0, z1, smooth_sides=True)

def mirror(fn):
    for s in (1, -1):
        fn(s)

# ---------------------------------------------------------------- the design
AC = (0.0, 1.75)          # arch centre
RI, RO = 2.096, 2.456     # intrados / extrados radii
MED = (0.0, 4.22)         # crown medallion centre

def build():
    # ---- anchor plinths and stepped feet (stone), with bronze anchor claws
    def plinth(s):
        box("stone", s * 1.58, s * 2.80, 0.0, 0.30, -0.10, 0.24)
        box("stone", s * 1.60, s * 2.64, 0.31, 0.50, -0.10, 0.20)
        # rusticated pilaster courses, alternating quoin widths
        y = 0.51
        for k in range(6):
            x1 = 2.28 if k % 2 == 0 else 2.16
            box("stone", s * 1.60, s * x1, y, y + 0.392, -0.10, 0.16)
            y += 0.40
        # bronze door bead with rivets (stays outside |x|<1.52)
        box("bronze", s * 1.545, s * 1.60, 0.31, 2.92, 0.08, 0.19)
        for k in range(7):
            disc("iron", s * 1.572, 0.55 + k * 0.38, 0.018, 0.19, 0.205, 6)
        # impost + corbel band
        box("bronze", s * 1.57, s * 2.36, 2.86, 2.925, -0.08, 0.20)
        box("stone", s * 1.56, s * 2.42, 2.93, 3.10, -0.10, 0.22)
    mirror(plinth)

    # ---- wrought flues (copper) with iron bands, cap, anchor feet
    def flue(s):
        x, z = s * 2.58, 0.08
        cyl_y("bronze", x, z, 0.50, 0.78, 0.165, 0.115, 12)       # flared foot
        cyl_y("bronze", x, z, 0.78, 4.08, 0.115, 0.115, 12)     # pipe
        for yb in (1.25, 2.05, 3.45):
            cyl_y("iron", x, z, yb - 0.035, yb + 0.035, 0.135, 0.135, 12)
            box("iron", s * 2.27, s * 2.46, yb - 0.03, yb + 0.03, 0.01, 0.10)   # strap to stone
        cyl_y("iron", x, z, 4.02, 4.14, 0.155, 0.155, 12)        # collar
        for k in range(4):                                       # cap standoffs
            a = math.pi / 4 + k * math.pi / 2
            box("iron", x + 0.09 * math.cos(a) - 0.015, x + 0.09 * math.cos(a) + 0.015,
                4.14, 4.24, z + 0.09 * math.sin(a) - 0.015, z + 0.09 * math.sin(a) + 0.015)
        cyl_y("iron", x, z, 4.24, 4.32, 0.17, 0.16, 12)          # rain hat
        cyl_y("iron", x, z, 4.32, 4.56, 0.16, 0.02, 12)
        # outer anchor fluke: whiplash leg from pipe down to the foot step
        ribbon("bronze", bez((s * 2.68, 1.70), (s * 2.80, 1.15), (s * 2.82, 0.62), (s * 2.70, 0.31), 9),
               0.05, 0.11, -0.02, 0.12)
        box("bronze", s * 2.56, s * 2.80, 0.30, 0.34, -0.06, 0.16)
        # layered forged gussets: base and impost
        for (y0, y1, outer, down) in ((0.50, 1.05, 2.86, False), (2.30, 2.925, 2.78, True)):
            def gus(xi, yb, yt, xo, zz0, zz1, mat):
                if down:   # hangs under impost: right angle at (xi, yt)
                    pts = [(s * xi, yb), (s * xi, yt), (s * xo, yt)]
                    curve = bez((s * xo, yt), (s * (xi + (xo - xi) * 0.35), yt - 0.06),
                                (s * (xi + 0.04), yb + (yt - yb) * 0.45), (s * xi, yb), 8)
                else:      # stands on plinth: right angle at (xi, yb)
                    pts = [(s * xi, yt), (s * xi, yb), (s * xo, yb)]
                    curve = bez((s * xo, yb), (s * (xi + (xo - xi) * 0.35), yb + 0.06),
                                (s * (xi + 0.04), yb + (yt - yb) * 0.55), (s * xi, yt), 8)
                prism(mat, pts + curve[1:-1], zz0, zz1)
            gus(2.28, y0, y1, outer, 0.18, 0.205, "bronze")
            gus(2.30, y0 + 0.08 if not down else y0 + 0.16, y1 - (0.0 if down else 0.16),
                outer - 0.14, 0.205, 0.228, "iron")
            cy = (y0 + y1) / 2 + (0.08 if down else -0.10)
            cx = s * 2.40
            prism("enamel", [(cx, cy - 0.07), (cx + 0.04, cy), (cx, cy + 0.07), (cx - 0.04, cy)], 0.228, 0.238)
    mirror(flue)

    # ---- shielded ember windows on pilaster faces + soot plumes
    def embers(s):
        x0, x1, y0, y1 = 1.74, 2.12, 1.70, 2.14
        box("ember", s * (x0 + 0.03), s * (x1 - 0.03), y0 + 0.03, y1 - 0.03, 0.15, 0.172)
        box("iron", s * x0, s * x1, y0, y0 + 0.04, 0.16, 0.215)
        box("iron", s * x0, s * x1, y1 - 0.04, y1, 0.16, 0.215)
        box("iron", s * x0, s * (x0 + 0.04), y0, y1, 0.16, 0.215)
        box("iron", s * (x1 - 0.04), s * x1, y0, y1, 0.16, 0.215)
        for k in range(4):   # angled louvres: each a slanted bar shielding the glow from above
            yy = y0 + 0.09 + k * 0.085
            prism("iron", [(s * (x0 + 0.03), yy), (s * (x1 - 0.03), yy), (s * (x1 - 0.03), yy + 0.03),
                           (s * (x0 + 0.03), yy + 0.03)], 0.175, 0.225)
        # drip hood
        prism("bronze", [(s * (x0 - 0.05), y1), (s * (x1 + 0.05), y1), (s * (x1 + 0.01), y1 + 0.07),
                         (s * (x0 - 0.01), y1 + 0.07)], 0.15, 0.24)
        # soot plume above the hood, irregular
        r = np.random.default_rng(7 if s > 0 else 8)
        pts = []
        for i in range(13):
            t = i / 12
            yy = y1 + 0.08 + t * 0.62
            w = 0.13 * (1 - t) ** 0.8 + 0.015
            pts.append((s * (1.93 + w + r.uniform(-0.02, 0.02) + 0.05 * math.sin(t * 5)), yy))
        for i in range(12, -1, -1):
            t = i / 12
            yy = y1 + 0.08 + t * 0.62
            w = 0.13 * (1 - t) ** 0.8 + 0.015
            pts.append((s * (1.93 - w + r.uniform(-0.02, 0.02) + 0.05 * math.sin(t * 5)), yy))
        prism("soot", pts, 0.158, 0.1635)
        # soot on springer near flue
    mirror(embers)

    # ---- segmental arch: springers + voussoirs + keystone
    a_in = math.asin((3.10 - AC[1]) / RI)          # intrados meets impost top
    a_q = math.asin((3.62 - AC[1]) / (RO + 0.01))
    def springer(s):
        P_in = (RI * math.cos(a_in), 3.10)
        ext = arcpts(AC[0], AC[1], RO + 0.012, a_q, a_in, 4)
        pts = [(P_in[0] + 0.01, 3.10), (2.42, 3.10), (2.42, 3.62)] + ext[:-1]
        # close along radial line from extrados to intrados
        prism("stone", [(s * x, y) for x, y in pts] + [(s * (RO + 0.012) * math.cos(a_in), AC[1] + (RO + 0.012) * math.sin(a_in))],
              -0.10, 0.20)
    mirror(springer)
    nv = 11; gap = math.radians(0.7)
    a0, a1 = a_in, math.pi - a_in
    step = (a1 - a0) / nv
    for i in range(nv):
        b0 = a0 + i * step + gap / 2; b1 = a0 + (i + 1) * step - gap / 2
        if i == nv // 2:   # keystone: taller, prouder
            arc_block("stone", AC[0], AC[1], RI - 0.04, RO + 0.16, b0 - 0.01, b1 + 0.01, 3, -0.10, 0.20)
        else:
            ro = RO + (0.05 if i % 2 else 0.0)   # alternating voussoir extrados for silhouette
            arc_block("stone", AC[0], AC[1], RI, ro, b0, b1, 3, -0.10, 0.16)
    # copper extrados molding (segmented, skips keystone)
    for i in range(nv):
        if i == nv // 2: continue
        b0 = a0 + i * step + gap; b1 = a0 + (i + 1) * step - gap
        arc_block("bronze", AC[0], AC[1], RI + 0.03, RI + 0.075, b0, b1, 3, 0.16, 0.19)

    # ---- tympanum: open sunburst / segmented halo above Brann's head
    H = (0.0, 3.0)
    box("iron", -1.62, 1.62, 2.90, 3.00, -0.04, 0.10)          # forged tie bar (y>=2.90)
    for sx in (-1.0, 1.0):
        disc("bronze", sx * 1.30, 2.95, 0.06, 0.10, 0.13, 10)
        prism("enamel", arcpts(sx * 1.30, 2.95, 0.03, 0, 2 * math.pi, 8)[:-1], 0.13, 0.14)
    prism("bronze", arcpts(H[0], H[1], 0.24, 0, math.pi, 12), -0.02, 0.12)     # rising-sun hub
    prism("ember", arcpts(H[0], H[1], 0.14, 0, math.pi, 10), 0.12, 0.13)        # warm core, small
    wx, wy = H[0] - AC[0], H[1] - AC[1]
    angs = [math.radians(a) for a in range(15, 166, 15)]
    for k, phi in enumerate(angs):
        dx, dy = math.cos(phi), math.sin(phi)
        wd = wx * dx + wy * dy
        t_end = -wd + math.sqrt(wd * wd - (wx * wx + wy * wy) + RI * RI) + 0.02
        r0 = 0.28
        pts = [(H[0] + dx * r0, H[1] + dy * r0), (H[0] + dx * t_end, H[1] + dy * t_end)]
        ribbon("iron" if k % 2 else "bronze", pts, 0.05, 0.028 if k % 2 else 0.04, 0.0, 0.07)
    # segmented halo bands between rays
    for rr, w in ((0.60, 0.07), (0.86, 0.04)):
        prev = math.radians(3)
        for phi in angs + [math.radians(177)]:
            arc_block("bronze", H[0], H[1], rr, rr + w, prev + math.radians(2.2), phi - math.radians(2.2), 3,
                      0.01, 0.065)
            prev = phi

    # ---- amber seam glints: thin warm strips recessed deep in every voussoir joint
    for i in range(1, nv):
        a = a0 + i * step; ca, sa = math.cos(a), math.sin(a); w = 0.0045
        q = [(AC[0] + r * ca - sg * w * sa, AC[1] + r * sa + sg * w * ca)
             for r, sg in ((RI + 0.05, -1), (RO - 0.04, -1), (RO - 0.04, 1), (RI + 0.05, 1))]
        prism("amber", q, -0.02, 0.135)

    # ---- crown: the Copperpot heirloom smith mark, one readable copper relief.
    # Forged iron heater shield, deep enamel field, raised copper pot with a sledge standing in it,
    # leaf crest above and acanthus scrolls rolling out over the extrados.
    mx, my = MED
    def shield(sc, dy=0.0):
        loc = [(-0.40 + 0.80 * i / 12, 0.30 + 0.035 * math.sin(math.pi * i / 6) ** 2) for i in range(13)]
        loc += bez((0.40, 0.30), (0.42, -0.10), (0.22, -0.36), (0.0, -0.50), 10)[1:]
        loc += bez((0.0, -0.50), (-0.22, -0.36), (-0.42, -0.10), (-0.40, 0.30), 10)[1:-1]
        return [(mx + x * sc, my + dy + y * sc) for x, y in loc]
    prism("iron", shield(1.0), 0.12, 0.215)                   # forged rim
    prism("enamel", shield(0.90, 0.012), 0.215, 0.222)        # deep blue-green field
    for x, y in shield(0.95, 0.006)[::3]:
        disc("iron", x, y, 0.014, 0.215, 0.23, 6)
    py = my - 0.07                                            # pot: bowl, rolled rim, ears, feet
    bowl = [(mx + 0.20 * math.cos(a), py + 0.17 * math.sin(a)) for a in np.linspace(math.pi * 1.03, math.pi * 1.97, 14)]
    prism("bronze", bowl + [(mx + 0.19, py + 0.02), (mx - 0.19, py + 0.02)], 0.222, 0.243)
    prism("bronze", [(mx - 0.235, py + 0.02), (mx + 0.235, py + 0.02), (mx + 0.215, py + 0.065), (mx - 0.215, py + 0.065)], 0.222, 0.247)
    for sx_ in (-1, 1):
        ring("bronze", mx + sx_ * 0.235, py - 0.02, 0.028, 0.045, 0.222, 0.24, 12)
        box("bronze", mx + sx_ * 0.08 - 0.022, mx + sx_ * 0.08 + 0.022, py - 0.205, py - 0.15, 0.222, 0.24)
    box("bronze", mx - 0.022, mx + 0.022, py - 0.205, py - 0.15, 0.222, 0.24)
    def rot(pts, a):
        c, s_ = math.cos(a), math.sin(a)
        return [(mx + (x - mx) * c - (y - py) * s_, py + (x - mx) * s_ + (y - py) * c) for x, y in pts]
    cant = math.radians(-14)                                  # the sledge, canted like a signature
    prism("iron", rot([(mx - 0.018, py + 0.06), (mx + 0.018, py + 0.06), (mx + 0.018, py + 0.30), (mx - 0.018, py + 0.30)], cant), 0.222, 0.24)
    prism("iron", rot([(mx - 0.12, py + 0.29), (mx + 0.12, py + 0.29), (mx + 0.14, py + 0.31), (mx + 0.14, py + 0.37),
                       (mx + 0.12, py + 0.39), (mx - 0.12, py + 0.39), (mx - 0.14, py + 0.37), (mx - 0.14, py + 0.31)], cant), 0.222, 0.246)
    prism("bronze", rot([(mx - 0.06, py + 0.31), (mx + 0.06, py + 0.31), (mx + 0.06, py + 0.37), (mx - 0.06, py + 0.37)], cant), 0.246, 0.25)
    for cx_, cy_ in ((mx - 0.24, py + 0.30), (mx - 0.27, py + 0.20), (mx + 0.25, py + 0.33)):   # inlaid amber sparks
        prism("amber", [(cx_, cy_ - 0.028), (cx_ + 0.009, cy_), (cx_, cy_ + 0.028), (cx_ - 0.009, cy_)], 0.218, 0.224)
    for k, ang in enumerate((62, 90, 118)):                   # forged leaf crest
        a = math.radians(ang); ln = 0.22 if k == 1 else 0.16; bx, by = mx, my + 0.30
        tip = (bx + ln * math.cos(a), by + ln * math.sin(a))
        ribbon("bronze", bez((bx, by), (bx + 0.4 * ln * math.cos(a) - 0.03 * math.sin(a), by + 0.4 * ln * math.sin(a)),
                             (bx + 0.8 * ln * math.cos(a) + 0.03 * math.sin(a), by + 0.8 * ln * math.sin(a)), tip, 8),
               0.075, 0.004, 0.14, 0.205)
    def scroll(s):
        path = bez((s * 0.30, 3.98), (s * 0.62, 3.90), (s * 0.84, 4.28), (s * 0.68, 4.42), 20)
        ribbon("bronze", path, 0.09, 0.045, 0.13, 0.19)
        cxs, cys = s * 0.61, 4.355
        pts = [(cxs + s * (0.075 - 0.055 * i / 16) * math.cos(math.pi * 0.25 + 2 * math.pi * 0.95 * i / 16),
                cys + (0.075 - 0.055 * i / 16) * math.sin(math.pi * 0.25 + 2 * math.pi * 0.95 * i / 16)) for i in range(17)]
        ribbon("bronze", pts, 0.045, 0.016, 0.14, 0.195)
        disc("iron", cxs, cys, 0.02, 0.18, 0.2, 8)
        ribbon("iron", bez((s * 0.42, 3.97), (s * 0.80, 3.86), (s * 1.10, 3.90), (s * 1.20, 4.05), 10), 0.04, 0.018, 0.15, 0.185)
        for t, sd in ((7, 1), (12, -1), (16, 1)):             # acanthus leaflets along the scroll
            p = path[t]; a = sd * 0.9
            prism("bronze", [(p[0] + s * u * math.cos(a) - s * v * math.sin(a) * 0, p[1] + u * math.sin(a) + v)
                             for u, v in ((0, 0), (0.04, 0.018), (0.09, 0.012), (0.12, 0), (0.09, -0.01), (0.04, -0.012))],
                  0.15, 0.205)
    mirror(scroll)


    # ---- whiplash tendrils: flue head sweeping to the medallion (art-nouveau silhouette)
    def tendril(s):
        ribbon("bronze", bez((s * 2.47, 3.60), (s * 2.30, 4.30), (s * 1.20, 4.02), (s * 0.43, 4.34), 12),
               0.075, 0.04, 0.05, 0.13)
        # Weld the foot of the iron scroll into its copper carrier.
        ribbon("iron", bez((s * 2.05, 4.00), (s * 1.90, 4.42), (s * 1.62, 4.38), (s * 1.58, 4.24), 8),
               0.035, 0.02, 0.06, 0.12)
    mirror(tendril)

# ---------------------------------------------------------------- assemble + export
def uv_box(bm, scale):
    uvl = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal; ax = max(range(3), key=lambda i: abs(n[i]))
        for l in f.loops:
            co = l.vert.co
            if ax == 1:   uv = (co.x, co.z)
            elif ax == 0: uv = (co.y, co.z)
            else:         uv = (co.x, co.y)
            l[uvl].uv = (uv[0] / scale, uv[1] / scale)

def mesh_obj(name, mats, matobjs, scales):
    bm = bmesh.new()
    for mi, key in enumerate(mats):
        g = GEO[key]; base = []
        for v in g["v"]:
            base.append(bm.verts.new(g2b(*v)))
        for f, sm in zip(g["f"], g["s"]):
            face = bm.faces.new([base[i] for i in f])
            face.material_index = mi; face.smooth = sm
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_box(bm, 1.0)
    uvl = bm.loops.layers.uv.active
    for f in bm.faces:   # per-material texel scale
        sc = scales[f.material_index]
        for l in f.loops:
            l[uvl].uv = (l[uvl].uv[0] / sc, l[uvl].uv[1] / sc)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in matobjs: me.materials.append(m)
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    return ob

def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    T = make_textures()
    M = {
        "stone": make_mat("M_Reredos_Stone", base_tex=T["stone_c"], normal_tex=T["stone_n"], nstr=0.8, rough=0.86),
        "soot": make_mat("M_Reredos_Soot", base=(0.055, 0.048, 0.042), normal_tex=T["stone_n"], nstr=0.5, rough=0.95),
        "bronze": make_mat("M_Reredos_WroughtBronze", base_tex=T["bronze_c"], normal_tex=T["metal_n"], nstr=0.45, orm=T["orm"]),
        "iron": make_mat("M_Reredos_ForgedIron", base=(0.075, 0.08, 0.09), normal_tex=T["metal_n"], nstr=0.6, orm=T["orm"]),
        "enamel": make_mat("M_Reredos_Enamel", base=(0.04, 0.22, 0.21), normal_tex=T["metal_n"], nstr=0.15, rough=0.28),
        "ember": make_mat("M_Reredos_Embers", emis_tex=T["ember"], emis=2.2, rough=0.9),
        "amber": make_mat("M_Reredos_AmberSeam", base=(0.9, 0.5, 0.16), rough=0.35, emis_col=(1.0, 0.55, 0.16), emis=3.0),
    }
    build()
    root = bpy.data.objects.new("ForgeReredos", None); bpy.context.scene.collection.objects.link(root)
    parts = [("Reredos_Stone", ["stone", "soot"], [1.2, 1.2], 0.014),
             ("Reredos_Metal", ["bronze", "iron", "enamel"], [0.6, 0.6, 0.6], 0.0),
             ("Reredos_Embers", ["ember", "amber"], [0.4, 0.4], 0.0)]
    for name, keys, sc, bev in parts:
        ob = mesh_obj(name, keys, [M[k] for k in keys], sc)
        ob.parent = root
        if bev > 0:
            md = ob.modifiers.new("Bevel", "BEVEL")
            md.width = bev; md.segments = 1; md.limit_method = "ANGLE"
            md.angle_limit = math.radians(40); md.use_clamp_overlap = True
            md.harden_normals = False
    path = os.path.join(OUT, "forge_reredos.glb")
    kw = dict(filepath=path, export_format="GLB", export_yup=True, export_apply=True,
              export_image_format="JPEG", export_lights=False, export_cameras=False)
    try:
        bpy.ops.export_scene.gltf(**kw, export_jpeg_quality=66)
    except TypeError:
        bpy.ops.export_scene.gltf(**kw)
    verify_and_preview(path)

# ---------------------------------------------------------------- verify the real GLB + render it
def verify_and_preview(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    dg = bpy.context.evaluated_depsgraph_get()
    tris = 0; mats = set(); viol = []
    lo = np.array([1e9] * 3); hi = -lo
    for ob in [o for o in bpy.context.scene.objects if o.type == "MESH"]:
        me = ob.evaluated_get(dg).to_mesh(); me.calc_loop_triangles()
        mw = ob.matrix_world
        co = np.array([tuple(mw @ v.co) for v in me.vertices])
        g = np.stack([co[:, 0], co[:, 2], -co[:, 1]], -1)       # Blender -> Godot
        lo = np.minimum(lo, g.min(0)); hi = np.maximum(hi, g.max(0))
        for t in me.loop_triangles:
            p = g[list(t.vertices)]
            mats.add(ob.material_slots[t.material_index].name if ob.material_slots else "none")
            if p[:, 1].min() < CLEAR_Y - 1e-4 and p[:, 0].min() < CLEAR_X and p[:, 0].max() > -CLEAR_X:
                viol.append(p.round(3).tolist())
        tris += len(me.loop_triangles)
        ob.evaluated_get(dg).to_mesh_clear()
    stats = dict(triangles=tris, surfaces=sorted(mats), bbox_min=lo.round(3).tolist(), bbox_max=hi.round(3).tolist(),
                 width=round(float(hi[0] - lo[0]), 3), glb_bytes=os.path.getsize(path),
                 clearance_violations=len(viol), clearance_box=f"|x|<{CLEAR_X}, y<{CLEAR_Y}")
    ok = (not viol and hi[0] - lo[0] <= MAX_W and hi[1] <= MAX_TOP and lo[2] >= ZMIN - 1e-3
          and hi[2] <= ZMAX + 1e-3 and lo[1] >= -1e-3)
    stats["pass"] = bool(ok)
    with open(os.path.join(OUT, "stats.json"), "w") as fh:
        json.dump(stats, fh, indent=2)
    print("REREDOS_STATS", json.dumps(stats))
    if viol: print("VIOLATION sample", viol[:3])
    if not NO_PREVIEW:
        render_preview()

def plane(name, verts, col):
    me = bpy.data.meshes.new(name)
    me.from_pydata([g2b(*v) for v in verts], [], [(0, 1, 2, 3)])
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Roughness"].default_value = 0.9
    me.materials.append(m)
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)

def render_preview():
    sc = bpy.context.scene
    # context only (not part of the asset): rear wall 0.26 behind, floor, dark door void
    plane("ctx_wall", [(-6, 0, -0.26), (6, 0, -0.26), (6, 6, -0.26), (-6, 6, -0.26)], (0.33, 0.27, 0.21))
    plane("ctx_door", [(-1.50, 0, -0.25), (1.50, 0, -0.25), (1.50, 2.84, -0.25), (-1.50, 2.84, -0.25)], (0.035, 0.03, 0.03))
    plane("ctx_floor", [(-8, 0, -0.3), (8, 0, -0.3), (8, 0, 14), (-8, 0, 14)], (0.32, 0.31, 0.29))
    door = os.path.join(OUT, "foundry_door.glb")      # composite the sibling door, set into the reveal
    if os.path.exists(door):
        before = set(bpy.context.scene.objects)
        bpy.ops.import_scene.gltf(filepath=door)
        for o in set(bpy.context.scene.objects) - before:
            if o.parent is None: o.location.y += 0.12
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 3
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = 640, 640
    sc.view_settings.view_transform = "AgX"
    w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.32, 0.42, 0.6, 1)
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.55
    sun = bpy.data.lights.new("Sun", "SUN"); sun.energy = 3.2; sun.color = (1.0, 0.82, 0.62); sun.angle = 0.05
    so = bpy.data.objects.new("Sun", sun); sc.collection.objects.link(so)
    so.rotation_euler = (math.radians(50), math.radians(18), math.radians(-28))
    cam_d = bpy.data.cameras.new("Cam"); cam = bpy.data.objects.new("Cam", cam_d); sc.collection.objects.link(cam)
    sc.camera = cam
    shots = [("front", (0, 1.7, 9.5), 38), ("oblique", (5.8, 1.9, 7.6), 38)]
    files = []
    for tag, pos, lens in shots:
        cam_d.lens = lens
        cam.location = g2b(*pos)
        tgt = np.array(g2b(0, 2.45, 0)); d = tgt - np.array(cam.location)
        from mathutils import Vector
        cam.rotation_euler = Vector(d).to_track_quat("-Z", "Y").to_euler()
        f = os.path.join(OUT, f"preview_{tag}.png"); sc.render.filepath = f
        bpy.ops.render.render(write_still=True); files.append(f)
    imgs = []
    for f in files:
        im = bpy.data.images.load(f); a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
        im.pixels.foreach_get(a); imgs.append(a.reshape(im.size[1], im.size[0], 4))
    combo = np.concatenate(imgs, 1)
    out = bpy.data.images.new("preview", combo.shape[1], combo.shape[0], alpha=True)
    out.pixels.foreach_set(combo.ravel()); out.filepath_raw = os.path.join(OUT, "preview.png")
    out.file_format = "PNG"; out.save()

main()
