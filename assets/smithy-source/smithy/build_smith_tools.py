"""Brann smithy: heirloom cross-peen hammer + hot partly-forged workpiece.

Reproducible builder. Requires only Blender 4.5 and its bundled numpy.
  blender -b --factory-startup -P build_smith_tools.py
Writes hammer.glb, workpiece.glb, evidence_sheet.png and validation.json under logs/smith-tools.

Authoring is in Blender Z-up metres; glTF export (+Y up) maps Blender (x,y,z) -> glTF (x,z,-y).
So Blender poll face centre (-0.2285, 0, 0.48) == glTF (-0.2285, 0.48, 0).
"""
import bpy, bmesh, math, os, json, struct
from pathlib import Path
import numpy as np
from mathutils import Vector, Matrix

OUT = Path(__file__).resolve().parents[3] / "logs/smith-tools"
FACE_X, HEAD_Z = -0.2285, 0.48
TOP, BOT = 0.035, -0.035


# ---------------------------------------------------------------- helpers
class MB:
    def __init__(s):
        s.v, s.f, s.uv, s.m = [], [], [], []

    def add(s, p):
        s.v.append(tuple(float(c) for c in p)); return len(s.v) - 1

    def face(s, idx, uvs, mat):
        s.f.append(list(idx)); s.uv.append(uvs); s.m.append(mat)


def loft(mb, rings, mat, uvmode='box', vparams=None, uscale=1.0, cap0=True, cap1=True, matfn=None):
    n = len(rings[0])
    ids = [[mb.add(p) for p in r] for r in rings]
    for i in range(len(rings) - 1):
        for j in range(n):
            j2 = (j + 1) % n
            q = [ids[i][j], ids[i][j2], ids[i + 1][j2], ids[i + 1][j]]
            uvs = None
            if uvmode == 'loft':
                v0, v1 = vparams[i], vparams[i + 1]
                u0, u1 = j / n * uscale, (j + 1) / n * uscale
                uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
            m = matfn(i, j) if matfn else mat
            mb.face(q, uvs, m)
    for ci, (do, ring) in enumerate(((cap0, 0), (cap1, len(rings) - 1))):
        if not do:
            continue
        c = np.mean(np.array(rings[ring]), axis=0)
        cid = mb.add(c)
        for j in range(n):
            j2 = (j + 1) % n
            uvs = None
            if uvmode == 'loft':
                vv = vparams[ring]
                uvs = [(j / n * uscale, vv), ((j + 1) / n * uscale, vv), (0.25 * uscale, vv)]
            mb.face([ids[ring][j], ids[ring][j2], cid], uvs, matfn(ring, j) if matfn else mat)
    return ids


def sq_ring(x, cy, cz, hy, hz, n=16, p=4.0, axis='x'):
    """Superellipse ring in the plane normal to axis."""
    pts = []
    for k in range(n):
        a = 2 * math.pi * k / n
        c, s = math.cos(a), math.sin(a)
        u = hy * math.copysign(abs(c) ** (2 / p), c)
        w = hz * math.copysign(abs(s) ** (2 / p), s)
        pts.append((x, cy + u, cz + w) if axis == 'x' else (cy + u, cz + w, x))
    return pts


def rr_profile(hy, ztop, zbot, rc, ts):
    """Rounded rectangle (y,z) sampled at arc fractions ts; start +Y mid-side, CCW (toward top)."""
    rc = min(rc, hy * 0.8, (ztop - zbot) * 0.4)
    zc = 0.5 * (ztop + zbot)
    poly = []
    corners = [(hy - rc, ztop - rc, 0), (-hy + rc, ztop - rc, 90), (-hy + rc, zbot + rc, 180), (hy - rc, zbot + rc, 270)]
    poly.append((hy, zc))
    for cy, cz, a0 in corners:
        for k in range(13):
            a = math.radians(a0 + 90 * k / 12)
            poly.append((cy + rc * math.cos(a), cz + rc * math.sin(a)))
    poly.append((hy, zc))
    P = np.array(poly)
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    cum = np.concatenate([[0], np.cumsum(seg)]) / seg.sum()
    y = np.interp(ts, cum, P[:, 0]); z = np.interp(ts, cum, P[:, 1])
    # outward normal from tangent
    dy = np.interp(ts + 1e-3, cum, P[:, 0]) - np.interp(ts - 1e-3, cum, P[:, 0])
    dz = np.interp(ts + 1e-3, cum, P[:, 1]) - np.interp(ts - 1e-3, cum, P[:, 1])
    ln = np.hypot(dy, dz) + 1e-12
    return y, z, dz / ln, -dy / ln


def tnoise(h, w, beta, seed, aniso=(1.0, 1.0)):
    """Tileable fractal noise via FFT filtering, normalised 0..1."""
    r = np.random.default_rng(seed)
    F = np.fft.fft2(r.standard_normal((h, w)))
    fy = np.fft.fftfreq(h)[:, None] * aniso[0]; fx = np.fft.fftfreq(w)[None, :] * aniso[1]
    f = np.sqrt(fx * fx + fy * fy); f[0, 0] = 1
    a = np.real(np.fft.ifft2(F / f ** beta))
    return (a - a.min()) / (a.max() - a.min())


def mk_img(name, rgb, noncolor=False):
    h, w, _ = rgb.shape
    img = bpy.data.images.new(name, w, h, alpha=False)
    rgba = np.concatenate([np.clip(rgb, 0, 1), np.ones((h, w, 1))], axis=2).astype(np.float32)
    if noncolor:
        img.colorspace_settings.name = 'Non-Color'
    img.pixels.foreach_set(rgba.ravel())
    img.pack()
    return img


def mk_mat(name, base, orm, emis=None, emis_strength=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; bs = nt.nodes['Principled BSDF']
    tb = nt.nodes.new('ShaderNodeTexImage'); tb.image = base
    nt.links.new(tb.outputs['Color'], bs.inputs['Base Color'])
    to = nt.nodes.new('ShaderNodeTexImage'); to.image = orm
    sp = nt.nodes.new('ShaderNodeSeparateColor')
    nt.links.new(to.outputs['Color'], sp.inputs['Color'])
    nt.links.new(sp.outputs['Green'], bs.inputs['Roughness'])
    nt.links.new(sp.outputs['Blue'], bs.inputs['Metallic'])
    if emis is not None:
        te = nt.nodes.new('ShaderNodeTexImage'); te.image = emis
        nt.links.new(te.outputs['Color'], bs.inputs['Emission Color'])
        bs.inputs['Emission Strength'].default_value = emis_strength
    return m


def orm(r, m):
    return np.stack([np.ones_like(r), r, m], axis=2)


def build_object(name, mb, mats, box_scale, box_offset_pos_y=(0, 0), sharp_deg=40):
    me = bpy.data.meshes.new(name)
    me.from_pydata(mb.v, [], mb.f)
    me.update()
    for mt in mats:
        me.materials.append(mt)
    bm = bmesh.new(); bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uvl = bm.loops.layers.uv.new('UVMap')
    for fi, f in enumerate(bm.faces):
        f.material_index = mb.m[fi]
        stored = mb.uv[fi]
        if stored is not None:
            lut = {vid: uv for vid, uv in zip(mb.f[fi], stored)}
            for l in f.loops:
                l[uvl].uv = lut[l.vert.index]
            continue
        nrm = f.normal; ax = max(range(3), key=lambda k: abs(nrm[k]))
        sc = box_scale[mb.m[fi]]
        off = box_offset_pos_y if (ax == 1 and nrm[1] > 0) else (0, 0)
        for l in f.loops:
            co = l.vert.co
            a, b = [(co.y, co.z), (co.x, co.z), (co.x, co.y)][ax]
            if ax == 0 and nrm[0] < 0:
                a = -a
            l[uvl].uv = (a * sc + off[0], b * sc + off[1])
    bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(sharp_deg))
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


# ---------------------------------------------------------------- textures
def hammer_textures():
    """Deterministic hammer textures (fixed seeds). Head uses a lofted UV: u = around section
    (0 = +Y cheek, .25 = top, .5 = -Y, .75 = bottom; corners/chamfers at .125+.25k), v = along X
    from the poll face (x=-0.2135, v=0) to the peen tip (x=0.125, v=1)."""
    T = {}
    # ---- forged steel head: 512 (around) x 1024 (along)
    H, W = 1024, 512
    vv, uu = np.mgrid[0:H, 0:W].astype(float)
    vv = (vv + 0.5) / H; uu = (uu + 0.5) / W
    x = HEAD_X0 + vv * HEAD_LEN
    n1 = tnoise(H, W, 1.1, 11); n2 = tnoise(H, W, 0.75, 12)
    grain = tnoise(H, W, 1.4, 13, aniso=(1.0, 0.22))          # forging flow along the head
    pitn = tnoise(H, W, 0.15, 14); pitc = tnoise(H, W, 1.2, 15)
    dc = np.abs(((uu - 0.125) % 0.25) - 0.125)                  # 0 on a chamfer, .125 mid-flat
    edge = np.exp(-(dc / 0.020) ** 2)
    endw = np.clip((0.035 - vv) / 0.035, 0, 1) ** 1.5            # poll-face rim rubbed bright
    peenw = np.clip((vv - 0.86) / 0.12, 0, 1) ** 1.3             # peen working edge polished
    polish = np.clip(edge * (0.45 + 0.75 * n1) + 0.8 * endw + 0.9 * peenw, 0, 1)
    scale = np.clip((n2 - 0.50) * 5.0 + 0.6 * (1 - edge) - 2.0 * polish, 0, 1)   # mill scale on flats
    pits = ((pitn > 0.80) & (pitc > 0.45)).astype(float) * (1 - 0.7 * polish)
    mid = np.stack([0.30, 0.30, 0.315], 0)[None, None] * (0.80 + 0.35 * grain)[..., None]
    mill = np.array([0.075, 0.080, 0.095])[None, None] + 0.05 * n1[..., None]
    bright = np.array([0.66, 0.655, 0.65])[None, None] * (0.92 + 0.12 * grain)[..., None]
    base = mid * (1 - scale[..., None]) + mill * scale[..., None]
    base = base * (1 - polish[..., None]) + bright * polish[..., None]
    # faint temper colours where the ends were hardened in the fire (straw -> bronze, very subtle)
    temper = np.exp(-((vv - 0.05) / 0.025) ** 2) + np.exp(-((vv - 0.83) / 0.03) ** 2)
    base *= 1 + temper[..., None] * np.array([0.10, 0.0, -0.16]) * (1 - polish[..., None])
    rust = np.array([0.22, 0.11, 0.06])
    base = base * (1 - 0.75 * pits[..., None]) + rust * 0.4 * pits[..., None]
    rough = 0.46 + 0.10 * grain + 0.24 * scale - 0.30 * polish + 0.35 * pits
    met = 1.0 - 0.28 * scale - 0.45 * pits
    # copper inlay: twin fine bands round the poll neck
    cu = np.array([0.82, 0.43, 0.25]) * (0.88 + 0.2 * n1[..., None])
    inl = (np.abs(x + 0.0600) < 0.0008) | (np.abs(x + 0.0565) < 0.00045)
    # maker's mark on +Y cheek at x=0: copper-inlaid ring, stamped anvil with three sparks
    du = ((uu + 0.5) % 1.0) - 0.5
    zz = du / 3.29; xx = x                                         # ~metres on the cheek flat
    r = np.hypot(xx, zz)
    inl |= np.abs(r - 0.0088) < 0.0010
    anvil = ((np.abs(zz - 0.0018) < 0.0011) & (xx > -0.0058) & (xx < 0.0050 - 0.6 * np.abs(zz - 0.0018)))
    anvil |= (np.abs(xx) < 0.0016) & (zz > -0.0032) & (zz < 0.0010)
    anvil |= (np.abs(zz + 0.0040) < 0.0009) & (np.abs(xx) < 0.0040)
    for px in (-0.0026, 0.0, 0.0026):
        anvil |= np.hypot(xx - px, zz - 0.0058) < 0.0007
    base = np.where(inl[..., None], cu, base); rough = np.where(inl, 0.26 + 0.1 * n1, rough); met = np.where(inl, 1.0, met)
    base = np.where(anvil[..., None], base * 0.32, base); rough = np.where(anvil, 0.80, rough); met = np.where(anvil, 0.7, met)
    T['iron'] = (mk_img('T_Iron_BC', base), mk_img('T_Iron_ORM', orm(np.clip(rough, 0.05, 1), np.clip(met, 0, 1)), True))
    # ---- polished crowned striking face: 256, box uv 1 uv = 0.125 m, face centre at uv (0, 0.84)
    R = 256
    fv, fu = (np.mgrid[0:R, 0:R].astype(float) + 0.5) / R
    a = ((fu + 0.5) % 1) - 0.5; b = ((fv - 0.84 + 0.5) % 1) - 0.5
    rr = np.hypot(a, b) / 8.0
    n3 = tnoise(R, R, 0.9, 21); n4 = tnoise(R, R, 0.15, 22)
    scr = tnoise(R, R, 1.6, 23, aniso=(1.0, 7.0))
    circ = 0.5 + 0.5 * np.sin(rr * 2600 + 5 * n3)                  # circular dressing marks
    pit = ((n4 > 0.87) & (rr > 0.008)).astype(float)
    lum = 0.74 + 0.04 * circ + 0.04 * scr - 0.34 * pit
    base = np.stack([lum, lum * 0.988, lum * 0.975], 2)
    tint = np.exp(-((rr - 0.0300) / 0.0022) ** 2)[..., None] * 0.30
    base = base * (1 - tint) + np.array([0.76, 0.55, 0.34]) * tint      # faint straw temper ring
    rough = 0.10 + 0.05 * n3 + 0.03 * circ + 0.45 * pit
    T['face'] = (mk_img('T_Face_BC', base), mk_img('T_Face_ORM', orm(rough, 1.0 - 0.3 * pit), True))
    # ---- oiled ash shaft: 128 x 512, u around, v = z*1.8
    g = tnoise(512, 128, 1.3, 31, aniso=(1.0, 0.04))
    fleck = tnoise(512, 128, 0.3, 32) > 0.9
    ding = tnoise(512, 128, 0.25, 33) > 0.93
    vv = (np.arange(512)[:, None] + 0.5) / 512
    grip = np.exp(-((vv - 0.15 * 1.8) / 0.10) ** 2)
    scorch = np.clip((vv - 0.78) / 0.12, 0, 1)
    stripe = 0.5 + 0.5 * np.sin(g * 46.0)
    ring = (stripe > 0.86).astype(float)
    base = np.stack([0.62 - 0.07 * stripe, 0.45 - 0.07 * stripe, 0.27 - 0.05 * stripe], 2)
    base = base * (1 - 0.18 * ring)[..., None]
    base = base * (1 - 0.32 * grip)[..., None] + np.array([0.06, 0.02, 0.0]) * grip[..., None]
    base = base * (1 - 0.45 * scorch)[..., None]
    base[fleck] *= 0.86; base[ding] *= 0.7
    rough = 0.64 - 0.26 * grip + 0.06 * stripe + 0.1 * ring
    T['ash'] = (mk_img('T_Ash_BC', base), mk_img('T_Ash_ORM', orm(rough, np.zeros_like(rough)), True))
    # ---- hammered copper collar: u = 2 wraps around, v = band param
    n5 = tnoise(256, 256, 1.0, 41); n6 = tnoise(256, 256, 0.5, 42); dim = tnoise(256, 256, 0.45, 43)
    vv, uu = np.mgrid[0:256, 0:256] / 256.0
    cuc = np.stack([0.74 + 0.1 * n5, 0.39 + 0.06 * n5, 0.21 + 0.04 * n5], 2) * (0.86 + 0.24 * dim)[..., None]
    edge = np.clip(1 - np.minimum(vv, 1 - vv) / 0.16, 0, 1)
    pat = np.clip((n6 - 0.68) * 4 + edge * 0.45, 0, 1)[..., None] * 0.55
    base = cuc * (1 - pat) + np.array([0.30, 0.18, 0.12]) * pat     # dark fire-oxide, little verdigris
    stitch = (np.abs(vv - 0.5) < 0.22) & (((uu * 18 + vv * 1.6) % 1.0) < 0.28)
    base[stitch] *= 0.5
    rough = 0.30 + 0.35 * pat[..., 0] - 0.08 * dim; rough[stitch] = 0.7
    met = 1.0 - 0.6 * pat[..., 0]
    T['cu'] = (mk_img('T_Copper_BC', base), mk_img('T_Copper_ORM', orm(rough, met), True))
    # ---- oxblood leather wrap: spiral strap, rubbed edges
    n7 = tnoise(256, 256, 0.9, 61); n8 = tnoise(256, 256, 0.3, 62)
    s = (vv * 5.0 + uu) % 1.0
    gap = s < 0.05; lip = np.clip(1 - np.abs(s - 0.12) / 0.08, 0, 1)
    base = np.stack([0.27 + 0.06 * n7, 0.13 + 0.03 * n7, 0.065 + 0.02 * n7], 2) * (0.85 + 0.2 * n8)[..., None]
    base = base * (1 + 0.45 * lip)[..., None]; base[gap] *= 0.35
    rough = 0.58 + 0.12 * n8 - 0.18 * lip; rough[gap] = 0.85
    T['lea'] = (mk_img('T_Leather_BC', base), mk_img('T_Leather_ORM', orm(rough, np.zeros_like(rough)), True))
    return T


# ---------------------------------------------------------------- hammer
HEAD_X0, HEAD_LEN = -0.2135, 0.3385   # poll face -> peen tip (head lofted UV v-span)


def build_hammer():
    T = hammer_textures()
    M = [mk_mat('M_Iron', *T['iron']), mk_mat('M_Face', *T['face']),
         mk_mat('M_Ash', *T['ash']), mk_mat('M_Copper', *T['cu']), mk_mat('M_Leather', *T['lea'])]
    IRON, FACE, ASH, CU, LEA = 0, 1, 2, 3, 4
    hv = lambda xs: [(x - HEAD_X0) / HEAD_LEN for x in xs]
    mb = MB(); zc = HEAD_Z
    # poll: heavier, longer side (-X), slight neck toward the eye
    poll = [(-0.2135, 0.0315, 0.0315), (-0.200, 0.0335, 0.0335), (-0.150, 0.0330, 0.0330),
            (-0.075, 0.0300, 0.0310), (-0.045, 0.0315, 0.0330), (-0.030, 0.0345, 0.0355)]
    loft(mb, [sq_ring(x, 0, zc, hy, hz, 16, 3.2) for x, hy, hz in poll], IRON, 'loft', hv([p[0] for p in poll]), cap0=False)
    # crowned striking face: exact planar centre disc at FACE_X, crown + softened chamfer edge
    rings = []
    for r, dx in ((0.0, 0.0), (0.009, 0.0), (0.016, 0.0006), (0.023, 0.0016), (0.0285, 0.0029), (0.0312, 0.0052), (0.0318, 0.0150)):
        rings.append([(FACE_X + dx, r * math.cos(2 * math.pi * k / 16), zc + r * math.sin(2 * math.pi * k / 16)) for k in range(16)])
    ids = [[mb.add(p) for p in r] for r in rings[1:]]
    cid = mb.add(rings[0][0])
    for j in range(16):
        mb.face([cid, ids[0][j], ids[0][(j + 1) % 16]], None, FACE)
    for i in range(len(ids) - 1):
        for j in range(16):
            j2 = (j + 1) % 16
            mb.face([ids[i][j], ids[i][j2], ids[i + 1][j2], ids[i + 1][j]], None, FACE)
    # eye block / cheeks
    cheek = [(-0.037, 0.0335, 0.0340), (-0.032, 0.0365, 0.0360), (0.032, 0.0365, 0.0360), (0.037, 0.0330, 0.0345)]
    loft(mb, [sq_ring(x, 0, zc, hy, hz, 16, 3.0) for x, hy, hz in cheek], IRON, 'loft', hv([c[0] for c in cheek]))
    # asymmetric cross-peen (+X): edge runs across Y, worn bright tip (polish lives in the head texture)
    peen = [(0.030, 0.0320, 0.0330), (0.060, 0.0300, 0.0240), (0.090, 0.0290, 0.0150),
            (0.112, 0.0285, 0.0075), (0.1215, 0.0270, 0.0040), (0.125, 0.0235, 0.0012)]
    loft(mb, [sq_ring(x, 0, zc, hy, hz, 16, 3.4) for x, hy, hz in peen], IRON, 'loft', hv([p[0] for p in peen]), cap0=False)
    # ash shaft along +Z: oval section, gentle grip swell at z~0.15, waist under head, through the eye (geometry unchanged)
    st = [(-0.004, 1.10), (0.006, 1.16), (0.030, 1.02), (0.090, 1.06), (0.150, 1.08), (0.230, 1.00),
          (0.330, 0.88), (0.400, 0.86), (0.440, 0.98), (0.5145, 0.98), (0.517, 0.92)]
    n = 14
    sh = [[(0.0165 * s * math.cos(2 * math.pi * k / n), 0.0125 * s * math.sin(2 * math.pi * k / n), z) for k in range(n)] for z, s in st]
    loft(mb, sh, ASH, 'loft', [z * 1.8 for z, _ in st], 1.0)
    # wedges visible in the eye top: ash slip wedge along X + round steel cross wedge
    wy, wz0, wz1 = 0.0022, 0.512, 0.5172
    for (x0, x1, y0, y1, mat) in ((-0.016, 0.016, -wy, wy, ASH), (-0.004, 0.004, -0.004, 0.004, IRON)):
        bx = [[(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)] for z in (wz0, wz1 - (0.0002 if mat == IRON else 0))]
        loft(mb, bx, mat)

    def shaft_s(z):
        zs, ss = zip(*st); return float(np.interp(z, zs, ss))
    # oxblood leather throat wrap above the hand (z 0.334-0.396, entirely above the 32 cm grip limit)
    lz = [(0.3340, 1.004), (0.3365, 1.045), (0.3400, 1.058), (0.3900, 1.058), (0.3935, 1.045), (0.3960, 1.004)]
    lea = [[(0.0165 * shaft_s(z) * f * math.cos(2 * math.pi * k / n), 0.0125 * shaft_s(z) * f * math.sin(2 * math.pi * k / n), z) for k in range(n)] for z, f in lz]
    loft(mb, lea, LEA, 'loft', [(z - 0.334) / 0.062 for z, _ in lz], 1.0, cap0=False, cap1=False)
    # hammered copper collar with raised stitched bead rings below the head
    cz = [(0.398, 0.95), (0.401, 1.06), (0.405, 1.06), (0.407, 1.02), (0.424, 1.02), (0.426, 1.06), (0.430, 1.06), (0.433, 1.00)]
    col = [[(0.0165 * shaft_s(z) * f * math.cos(2 * math.pi * k / n), 0.0125 * shaft_s(z) * f * math.sin(2 * math.pi * k / n), z) for k in range(n)] for z, f in cz]
    loft(mb, col, CU, 'loft', [(z - 0.398) / 0.035 for z, _ in cz], 2.0)
    # clamp safety: nothing may pass the strike plane
    mb.v = [(max(x, FACE_X), y, z) for x, y, z in mb.v]
    ob = build_object('HammerMesh', mb, M, {IRON: 2.0, FACE: 8.0, ASH: 2.0, CU: 2.0, LEA: 2.0}, (0.37, 0.21), 38)
    root = bpy.data.objects.new('Hammer', None)
    bpy.context.scene.collection.objects.link(root)
    ob.parent = root
    # bake explicit glTF-style anchor empties (export as nodes): grip and strike
    for nm, loc in (('Grip', (0, 0, 0.15)), ('StrikeFace', (FACE_X, 0, HEAD_Z))):
        e = bpy.data.objects.new(nm, None); e.location = loc; e.parent = root
        bpy.context.scene.collection.objects.link(e)
    return root, ob


# ---------------------------------------------------------------- workpiece
X0, X1 = -0.170, 0.170
WX = np.array([X0, -0.120, -0.075, -0.060, -0.045, -0.030, 0.0, 0.030, 0.060, 0.100, 0.140, X1])
WHY = np.array([0.054, 0.055, 0.054, 0.047, 0.044, 0.044, 0.044, 0.043, 0.039, 0.032, 0.024, 0.016])
WTOP = np.array([0.033, 0.0345, 0.0345, 0.0340, 0.035, 0.035, 0.035, 0.035, 0.030, 0.016, 0.000, -0.016])
rng = np.random.default_rng(1201)
TOP_SEEDS = []
while len(TOP_SEEDS) < 46:
    x, y = rng.uniform(-0.165, 0.175), rng.uniform(-0.055, 0.055)
    if abs(x) < 0.04 and abs(y) < 0.04:
        continue
    TOP_SEEDS.append((x, y, rng.uniform(0.0006, 0.0016) * (0.5 if x < -0.08 else 1.0)))
SIDE_SEEDS = [(rng.uniform(-0.165, 0.175), rng.uniform(-0.03, 0.03), rng.uniform(0.0004, 0.0011)) for _ in range(44)]
DISH_R = 0.11


def dish(a, b, seeds):
    a = np.asarray(a, float); b = np.asarray(b, float)
    best = np.zeros(np.broadcast(a, b).shape); sec = np.zeros_like(best)
    for sa, sb, d in seeds:
        v = d - ((a - sa) ** 2 + (b - sb) ** 2) / (2 * DISH_R)
        sec = np.maximum(sec, np.minimum(best, v)); best = np.maximum(best, v)
    return np.clip(best, 0, None), np.clip(best - sec, 0, None)


def wp_point(x, ts):
    hy = np.interp(x, WX, WHY); top = np.interp(x, WX, WTOP)
    y, z, ny, nz = rr_profile(hy, top, BOT, 0.011, ts)
    return y, z, ny, nz


def build_workpiece():
    NS, NP = 36, 40
    xs = np.unique(np.concatenate([np.linspace(X0, X1, NS), [-0.03, -0.015, 0, 0.015, 0.03, -0.075, -0.06, -0.045]]))
    ts = np.arange(NP) / NP
    rings = []
    for x in xs:
        y, z, ny, nz = wp_point(x, ts)
        wt = np.clip(nz, 0, 1) ** 3; side = np.sign(ny) * np.abs(ny) ** 3
        dt, _ = dish(x, y, TOP_SEEDS); ds, _ = dish(x, z, [(a, b, d) for a, b, d in SIDE_SEEDS])
        z = z - wt * dt; y = y - side * ds
        patch = (abs(x) <= 0.03) & (np.abs(y) <= 0.03) & (nz > 0.9)
        z = np.where(patch, TOP, z)
        z = np.where(nz < -0.9, BOT, z)  # dead-flat underside on the anvil
        z = np.clip(z, BOT, TOP)
        rings.append([(x, yy, zz) for yy, zz in zip(y, z)])
    vp = (xs - X0) / (X1 - X0)
    mb = MB()
    loft(mb, rings, 0, 'loft', list(vp), 1.0)
    hot = make_hot_material()
    ob = build_object('Workpiece', mb, [hot], {0: 1.0}, sharp_deg=50)
    # guarantee an exact vertex at the contact centre
    me = ob.data
    best = min(me.vertices, key=lambda v: (v.co - Vector((0, 0, TOP))).length)
    best.co = Vector((0.0, 0.0, TOP))
    # optional morph: Drawn (tip drawn out longer/thinner; root + contact patch unchanged)
    ob.shape_key_add(name='Basis')
    sk = ob.shape_key_add(name='Drawn')
    for v, kv in zip(me.vertices, sk.data):
        x, y, z = v.co
        if x > 0.03:
            k = (x - 0.03) / (X1 - 0.03)
            kv.co = Vector((0.03 + (x - 0.03) * 1.25, y * (1 - 0.12 * k), BOT + (z - BOT) * (1 - 0.22 * k)))
    # optional morph: Struck (subtle upset around the blow: shoulders spread, rim settles; patch + underside fixed)
    sk2 = ob.shape_key_add(name='Struck')
    for v, kv in zip(me.vertices, sk2.data):
        x, y, z = v.co
        if abs(x) <= 0.03 and abs(y) <= 0.03 and abs(z - TOP) < 1e-7:
            continue
        g = math.exp(-(x / 0.06) ** 2)
        lift = (z - BOT) / (TOP - BOT)
        kv.co = Vector((x, y * (1 + 0.05 * g * lift), z - 0.0012 * g * max(lift - 0.6, 0) / 0.4))
    return ob


def make_hot_material():
    """Painterly forge heat: white-gold heart -> orange -> cherry -> dull red, temper-oxide root,
    glowing fresh hammer facets with dark scale-ridged boundaries, dark flake oxide + normal map."""
    R = 512
    v, u = np.mgrid[0:R, 0:R] / R + 0.5 / R
    x = X0 + v * (X1 - X0)
    Y = np.zeros_like(u); Z = np.zeros_like(u); NY = np.zeros_like(u); NZ = np.zeros_like(u)
    for r in range(R):
        Y[r], Z[r], NY[r], NZ[r] = wp_point(x[r, 0], u[r])
    dtop, rtop = dish(x, Y, TOP_SEEDS)
    ds, rs = dish(x, Z, SIDE_SEEDS)
    top = np.clip(NZ, 0, 1); sidew = np.clip(np.abs(NY), 0, 1)
    ridge = np.clip(1 - rtop / 0.00035, 0, 1) * (dtop < 0.0009) * top
    ridge = np.maximum(ridge, np.clip(1 - rs / 0.00035, 0, 1) * (ds < 0.0007) * sidew * 0.8)
    facet = np.clip(dtop / 0.0012, 0, 1) * top + np.clip(ds / 0.0009, 0, 1) * sidew  # fresh blow marks
    corner = np.clip(1 - np.maximum(np.abs(NY), np.abs(NZ)) * 1.25 + 0.25, 0, 1) * 1.6
    nA = tnoise(R, R, 1.0, 51); nB = tnoise(R, R, 0.7, 52); nC = tnoise(R, R, 0.35, 54)
    flow = tnoise(R, R, 1.3, 55, aniso=(6.0, 1.0))  # drawn-grain streaks along the bar
    heat = 0.30 + 0.62 * np.exp(-(x / 0.095) ** 2) + 0.16 * np.clip((x - 0.05) / 0.11, 0, 1)
    heat += 0.08 * (nA - 0.5) + 0.05 * (flow - 0.5) - 0.30 * corner - 0.30 * ridge
    heat += 0.16 * facet * np.clip(heat, 0, 1)
    heat -= 0.20 * np.clip(-NZ, 0, 1) + 0.30 * np.clip((-x - 0.07) / 0.09, 0, 1)
    rr = np.hypot(x, Y)
    heat = np.maximum(heat, 0.97 * np.exp(-(rr / 0.036) ** 4) * (NZ > 0.5))
    patch = (rr < 0.028) & (NZ > 0.9)
    heat = np.clip(heat, 0, 1)
    # dark oxide: thin flake skin where cooler, on edges/ridges; knocked off on struck facets + patch
    sk = nB + 0.4 * corner + 0.4 * ridge + 0.35 * np.clip((-x - 0.05) / 0.1, 0, 1) - 0.65 * heat - 0.25 * facet
    scale = (sk > 0.36) & ~patch
    flake_edge = scale & ~((sk - 0.04) > 0.36)
    crack = (np.abs(tnoise(R, R, 1.25, 53) - 0.5) < 0.014) & scale
    e_heat = np.where(scale, heat * 0.30, heat)
    e_heat = np.where(crack | flake_edge, np.minimum(heat * 1.05 + 0.12, 1), e_heat)
    # vivid blackbody ramp, capped at warm gold so bloom never bleaches the bar
    ramp_t = [0.0, 0.28, 0.45, 0.62, 0.78, 0.90, 1.0]
    ramp_c = np.array([[0, 0, 0], [0.0, 0.0, 0.0], [0.24, 0.012, 0.0], [0.70, 0.07, 0.005],
                       [1.0, 0.25, 0.02], [1.0, 0.50, 0.08], [1.0, 0.72, 0.30]])
    emis = np.stack([np.interp(e_heat, ramp_t, ramp_c[:, k]) for k in range(3)], 2)
    emis *= (0.92 + 0.16 * nC)[..., None]
    # base: heat-tinted steel; cool root picks up straw / bronze / peacock temper oxide bands
    base_hot = np.stack([0.30 + 0.30 * heat, 0.12 + 0.08 * heat, 0.07 + 0.03 * heat], 2)
    root = np.clip((-x - 0.075) / 0.07, 0, 1)
    tb = np.clip(root + 0.15 * (nA - 0.5), 0, 1)
    temper = np.stack([np.interp(tb, [0, .3, .55, .8, 1], c) for c in
                       ([0.30, 0.55, 0.42, 0.22, 0.20], [0.12, 0.40, 0.22, 0.20, 0.24], [0.07, 0.16, 0.20, 0.38, 0.40])], 2)
    base_hot = base_hot * (1 - 0.8 * root[..., None]) + temper * 0.8 * root[..., None]
    base_scale = np.stack([0.075 + 0.05 * nA] * 3, 2) * np.array([0.95, 0.96, 1.10])
    base = np.where(scale[..., None], base_scale, base_hot)
    rough = np.where(scale, 0.62 + 0.25 * nB, 0.36 + 0.10 * nA + 0.08 * ridge - 0.08 * facet)
    met = np.where(scale, 0.55, 0.80)
    # normal map: scale flakes stand proud, facets dimple, grain streaks
    hgt = 0.6 * scale + 0.15 * flow - 0.25 * facet + 0.1 * nC
    gy, gx = np.gradient(hgt)
    nrm = np.stack([-gx * 6, -gy * 6, np.ones_like(hgt)], 2)
    nrm /= np.linalg.norm(nrm, axis=2, keepdims=True)
    m = mk_mat('HotSteel', mk_img('T_HotSteel_BC', base), mk_img('T_HotSteel_ORM', orm(rough, met), True),
               mk_img('T_HotSteel_E', emis), 2.6)
    nt = m.node_tree; tn = nt.nodes.new('ShaderNodeTexImage'); tn.image = mk_img('T_HotSteel_N', nrm * 0.5 + 0.5, True)
    nm = nt.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = 0.7
    nt.links.new(tn.outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs['Normal'], nt.nodes['Principled BSDF'].inputs['Normal'])
    return m


def make_hot_material_v1():
    R = 256
    v, u = np.mgrid[0:R, 0:R] / R + 0.5 / R
    x = X0 + v * (X1 - X0)
    Y = np.zeros_like(u); Z = np.zeros_like(u); NY = np.zeros_like(u); NZ = np.zeros_like(u)
    for r in range(R):
        Y[r], Z[r], NY[r], NZ[r] = wp_point(x[r, 0], u[r])
    dtop, rtop = dish(x, Y, TOP_SEEDS)
    ridge = np.clip(1 - rtop / 0.0004, 0, 1) * (dtop < 0.0009) * np.clip(NZ, 0, 1)  # convex dish boundaries
    corner = np.clip(1 - np.maximum(np.abs(NY), np.abs(NZ)) * 1.25 + 0.25, 0, 1) * 1.6
    nA = tnoise(R, R, 1.0, 51); nB = tnoise(R, R, 0.7, 52)
    heat = 0.38 + 0.50 * np.exp(-(x / 0.085) ** 2) + 0.12 * np.clip((x - 0.06) / 0.1, 0, 1)
    heat += 0.10 * (nA - 0.5) - 0.32 * corner - 0.35 * ridge - 0.22 * np.clip(-NZ, 0, 1) - 0.18 * np.clip((-x - 0.09) / 0.08, 0, 1)
    patch = (np.abs(x) < 0.03) & (np.abs(Y) < 0.03) & (NZ > 0.9)
    rr = np.hypot(x, Y)
    heat = np.maximum(heat, 0.98 * np.exp(-(rr / 0.034) ** 4) * (NZ > 0.5))
    patch = (rr < 0.028) & (NZ > 0.9)
    heat = np.clip(heat, 0, 1)
    # scale skin: dark metallic flakes on edges, root and cooler ridges; knocked off on the worked patch
    scale = (nB + 0.45 * corner + 0.35 * ridge + 0.3 * np.clip((-x - 0.05) / 0.1, 0, 1) - 0.6 * heat) > 0.42
    scale &= ~patch
    crack = (np.abs(tnoise(R, R, 1.25, 53) - 0.5) < 0.018) & scale
    e_heat = np.where(scale, heat * 0.35, heat)
    e_heat = np.where(crack, np.minimum(heat + 0.25, 1), e_heat)
    # blackbody-ish ramp (no white-out: tops at yellow-orange)
    ramp_t = [0.0, 0.30, 0.50, 0.70, 0.88, 1.0]
    ramp_c = np.array([[0, 0, 0], [0.0, 0.0, 0.0], [0.30, 0.02, 0.0], [0.80, 0.16, 0.01], [1.0, 0.42, 0.06], [1.0, 0.66, 0.24]])
    emis = np.stack([np.interp(e_heat, ramp_t, ramp_c[:, k]) for k in range(3)], 2)
    base_hot = np.stack([0.32 + 0.25 * heat, 0.14 + 0.06 * heat, 0.08 + 0.02 * heat], 2)
    base_scale = np.stack([0.10 + 0.05 * nA] * 3, 2) * np.array([0.95, 0.97, 1.08])
    base = np.where(scale[..., None], base_scale, base_hot)
    rough = np.where(scale, 0.55 + 0.25 * nB, 0.42 + 0.1 * nA); met = np.where(scale, 0.75, 0.55)
    return mk_mat('HotSteel', mk_img('T_HotSteel_BC', base), mk_img('T_HotSteel_ORM', orm(rough, met), True),
                  mk_img('T_HotSteel_E', emis), 2.0)


# ---------------------------------------------------------------- export / validate
def export(objs, path):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_yup=True,
                              export_apply=False, export_image_format='JPEG', export_jpeg_quality=88,
                              export_morph=True, export_morph_normal=True, export_animations=False,
                              export_extras=False, export_cameras=False, export_lights=False)


def glb_json(path):
    with open(path, 'rb') as fh:
        data = fh.read()
    ln = struct.unpack_from('<I', data, 12)[0]
    return json.loads(data[20:20 + ln]), len(data)


def validate(path, kind):
    j, size = glb_json(path)
    uris = [im.get('uri') for im in j.get('images', []) if 'uri' in im] + [b.get('uri') for b in j.get('buffers', []) if 'uri' in b]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    V = []; tris = 0
    for o in bpy.data.objects:
        if o.type == 'MESH':
            o.data.calc_loop_triangles(); tris += len(o.data.loop_triangles)
            V += [tuple(o.matrix_world @ v.co) for v in o.data.vertices]
    B = np.array(V); G = np.stack([B[:, 0], B[:, 2], -B[:, 1]], 1)  # to glTF axes
    res = {'file': os.path.basename(path), 'bytes': size, 'tris': tris, 'external_uris': uris,
           'gltf_min': G.min(0).round(5).tolist(), 'gltf_max': G.max(0).round(5).tolist(),
           'materials': [m['name'] for m in j.get('materials', [])],
           'morph_targets': [m.get('extras', {}).get('targetNames') for m in j.get('meshes', [])],
           'nodes': [nd.get('name') for nd in j.get('nodes', [])]}
    if kind == 'hammer':
        fv = G[np.abs(G[:, 0] - FACE_X) < 1e-5]
        res['strike_plane_x_min'] = float(G[:, 0].min())
        res['face_plane_verts'] = int(len(fv))
        res['face_plane_centroid'] = fv.mean(0).round(5).tolist()
        g = G[np.abs(G[:, 1] - 0.15) < 0.05]
        res['grip_halfwidth_xz'] = [float(np.abs(g[:, 0]).max()), float(np.abs(g[:, 2]).max())]
    else:
        res['contact_vertex_present'] = bool(np.any(np.linalg.norm(G - np.array([0, TOP, 0]), axis=1) < 1e-6))
        res['length_x'] = float(G[:, 0].ptp()); res['width_z'] = float(G[:, 2].ptp())
    return res


# ---------------------------------------------------------------- evidence render
def render_sheet():
    sc = bpy.context.scene
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    bpy.ops.import_scene.gltf(filepath=os.path.join(OUT, 'hammer.glb'))
    hroot = [o for o in sc.objects if o.name == 'Hammer'][0]
    bpy.ops.import_scene.gltf(filepath=os.path.join(OUT, 'workpiece.glb'))
    wp = [o for o in sc.objects if o.type == 'MESH' and o.name.startswith('Workpiece')][0]
    try:
        sc.render.engine = 'BLENDER_EEVEE_NEXT'
    except Exception:
        sc.render.engine = 'BLENDER_EEVEE'
    sc.render.resolution_x, sc.render.resolution_y = 640, 480
    sc.view_settings.view_transform = 'Standard'; sc.view_settings.exposure = -0.6
    w = bpy.data.worlds.new('W'); sc.world = w; w.use_nodes = True
    w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.10, 0.09, 0.08, 1)
    w.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.6
    def light(nm, loc, e, col=(1, 1, 1), size=0.6):
        L = bpy.data.lights.new(nm, 'AREA'); L.energy = e; L.color = col; L.size = size
        o = bpy.data.objects.new(nm, L); o.location = loc; sc.collection.objects.link(o)
        o.rotation_euler = (Vector((0, 0, 0.3)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    light('key', (0.8, -1.0, 1.4), 70, size=1.5); light('fill', (-1.2, -0.4, 0.6), 25, (0.7, 0.8, 1.0), 1.5)
    light('rim', (-0.3, 1.2, 1.0), 50, (1.0, 0.85, 0.7), 1.2); light('low', (-0.6, -0.6, 0.0), 10)
    anvil = bpy.data.meshes.new('anvil'); anvil.from_pydata([(-1, -1, BOT), (1, -1, BOT), (1, 1, BOT), (-1, 1, BOT)], [], [(0, 1, 2, 3)])
    am = bpy.data.materials.new('anvil'); am.use_nodes = True
    am.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.05, 0.05, 0.055, 1)
    am.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.45
    am.node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value = 0.8
    anvil.materials.append(am); ao = bpy.data.objects.new('anvil', anvil)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
    hroot.location = (0, 0.6, 0)  # parked out of frame for solo shots
    R = Matrix.Rotation(math.radians(-90), 4, 'Y')
    strike = Matrix.Translation(Vector((0, 0, TOP)) - (R @ Vector((FACE_X, 0, HEAD_Z)))) @ R
    shots = [
        ('hammer', (0.62, -0.85, 0.62), (-0.05, 0, 0.29), 50, Matrix.Translation((0, 0, 0)), False, 0),
        ('face', (-0.42, -0.20, 0.56), (-0.2285, 0, 0.48), 85, Matrix.Translation((0, 0, 0)), False, 0),
        ('eye_mark', (0.10, 0.30, 0.62), (-0.01, 0, 0.47), 70, Matrix.Translation((0, 0, 0)), False, 0),
        ('workpiece', (0.30, -0.42, 0.30), (0.0, 0, 0.0), 50, Matrix.Translation((0, 3, 0)), True, 0),
        ('drawn', (0.05, -0.30, 0.45), (0.02, 0, 0.0), 50, Matrix.Translation((0, 3, 0)), True, 1),
        ('contact', (0.10, -0.50, 0.12), (-0.03, 0, 0.06), 45, strike, True, 0),
    ]
    files = []
    for nm, loc, tgt, lens, hm, show_wp, drawn in shots:
        hroot.matrix_world = hm
        wp.hide_render = not show_wp
        if show_wp and ao.name not in sc.collection.objects:
            sc.collection.objects.link(ao)
        if not show_wp and ao.name in sc.collection.objects:
            sc.collection.objects.unlink(ao)
        if wp.data.shape_keys:
            for kb in wp.data.shape_keys.key_blocks[1:]:
                kb.value = drawn
        cam.location = loc; cam.data.lens = lens
        cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        fp = os.path.join(OUT, '_tmp', nm + '.png'); sc.render.filepath = fp
        bpy.ops.render.render(write_still=True); files.append(fp)
    tiles = []
    for fp in files:
        im = bpy.data.images.load(fp); a = np.array(im.pixels[:], np.float32).reshape(480, 640, 4); tiles.append(a)
    gap = 6; Wd = 3 * 640 + 4 * gap; Ht = 2 * 480 + 3 * gap
    sheet = np.ones((Ht, Wd, 4), np.float32) * np.array([0.09, 0.10, 0.10, 1], np.float32)
    for i, t in enumerate(tiles):
        r, c = 1 - i // 3, i % 3  # blender origin bottom-left -> first row on top
        y0 = gap + r * (480 + gap); x0 = gap + c * (640 + gap)
        sheet[y0:y0 + 480, x0:x0 + 640] = t
    out = bpy.data.images.new('sheet', Wd, Ht, alpha=True)
    out.pixels.foreach_set(sheet.ravel()); out.filepath_raw = os.path.join(OUT, 'evidence_sheet.png')
    out.file_format = 'PNG'; out.save()


def main():
    os.makedirs(os.path.join(OUT, '_tmp'), exist_ok=True)
    hp = os.path.join(OUT, 'hammer.glb')
    if os.environ.get('SMITH_SKIP_HAMMER') != '1' or not os.path.exists(hp):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        root, hm = build_hammer()
        export([root, hm] + list(root.children), hp)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    wp = build_workpiece()
    export([wp], os.path.join(OUT, 'workpiece.glb'))
    rep = [validate(hp, 'hammer'), validate(os.path.join(OUT, 'workpiece.glb'), 'wp')]
    with open(os.path.join(OUT, 'validation.json'), 'w') as fh:
        json.dump(rep, fh, indent=1)
    print('VALIDATION', json.dumps(rep, indent=1))
    if os.environ.get('SMITH_NO_RENDER') != '1':
        render_sheet()


main()
