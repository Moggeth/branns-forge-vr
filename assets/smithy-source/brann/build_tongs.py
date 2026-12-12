"""Brann's forged billet tongs: blued steel, brass pivot rivet, long reins that close in the grip.

Reproducible builder. Needs only Blender 4.5 and its bundled numpy.
  blender -b --factory-startup -P build_tongs.py
Writes tongs.glb and validation.json next to this file.

Blender Z-up metres. Origin (0,0,0) = centre of the jaw gap, at the centre of the 35 mm billet.
Jaws sit above (+Z) and below (-Z) with inner faces at z=+-0.0175. Pivot is at y=0.10. Reins run
along +Y; the gripping hand centre is at y=0.80, and the rein ends are at y=0.885.
glTF export (+Y up) maps Blender (x,y,z) -> glTF (x,z,-y), so the reins run along glTF/Godot -Z.
Crossed (scissor) layout: the upper jaw arm becomes the LOWER rein, so squeezing the reins closes the jaws.
"""
import bpy, bmesh, math, os, json, struct
from pathlib import Path
import numpy as np

OUT = Path(__file__).resolve().parent
GLB = OUT / "tongs.glb"
HG = 0.0175                     # half jaw gap (35 mm billet)
Y_TIP, Y_PIV, Y_HAND, Y_END = -0.065, 0.10, 0.80, 0.885
REIN_GAP = 0.002                # reins almost touching at the hand
N = 16                          # ring resolution (light budget)
HZ_R = 0.0045                   # rein half height
ZC_HAND = HZ_R + REIN_GAP / 2


def ss(a, b, t):
    t = min(max((t - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- mesh builder
class MB:
    def __init__(s):
        s.v, s.f, s.uv, s.m = [], [], [], []

    def add(s, p):
        s.v.append(tuple(float(c) for c in p)); return len(s.v) - 1

    def face(s, idx, uvs, mat):
        s.f.append(list(idx)); s.uv.append(uvs); s.m.append(mat)


def loft(mb, rings, mat, vparams, uscale, cap0=None, cap1=None):
    """Quad loft between rings; cap0/cap1 are explicit cap points (or None for no cap)."""
    n = len(rings[0])
    ids = [[mb.add(p) for p in r] for r in rings]
    for i in range(len(rings) - 1):
        for j in range(n):
            j2 = (j + 1) % n
            u0, u1 = j / n * uscale, (j + 1) / n * uscale
            mb.face([ids[i][j], ids[i][j2], ids[i + 1][j2], ids[i + 1][j]],
                    [(u0, vparams[i]), (u1, vparams[i]), (u1, vparams[i + 1]), (u0, vparams[i + 1])], mat)
    for ring, cp in ((0, cap0), (len(rings) - 1, cap1)):
        if cp is None:
            continue
        cid = mb.add(cp); vv = vparams[ring]
        for j in range(n):
            j2 = (j + 1) % n
            mb.face([ids[ring][j], ids[ring][j2], cid],
                    [(j / n * uscale, vv), ((j + 1) / n * uscale, vv), ((j + 0.5) / n * uscale, vv + 0.01)], mat)
    return ids


def superellipse(n, p):
    out = []
    for k in range(n):
        a = 2 * math.pi * k / n
        c, s = math.cos(a), math.sin(a)
        out.append((math.copysign(abs(c) ** (2 / p), c), math.copysign(abs(s) ** (2 / p), s)))
    return out


def build_object(name, mb, mats, origin=(0, 0, 0), sharp_deg=50):
    ox, oy, oz = origin
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x - ox, y - oy, z - oz) for x, y, z in mb.v], [], mb.f)
    me.update()
    for mt in mats:
        me.materials.append(mt)
    bm = bmesh.new(); bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    uvl = bm.loops.layers.uv.new('UVMap')
    for fi, f in enumerate(bm.faces):
        f.material_index = mb.m[fi]
        lut = {vid: uv for vid, uv in zip(mb.f[fi], mb.uv[fi])}
        for l in f.loops:
            l[uvl].uv = lut[l.vert.index]
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(sharp_deg))
    ob = bpy.data.objects.new(name, me)
    ob.location = origin
    bpy.context.scene.collection.objects.link(ob)
    return ob


# ---------------------------------------------------------------- textures (procedural, packed)
def tnoise(S, beta, seed):
    r = np.random.default_rng(seed)
    F = np.fft.fft2(r.standard_normal((S, S)))
    f = np.sqrt(np.fft.fftfreq(S)[:, None] ** 2 + np.fft.fftfreq(S)[None, :] ** 2); f[0, 0] = 1
    a = np.real(np.fft.ifft2(F / f ** beta))
    return (a - a.min()) / (a.max() - a.min())


def hammer_height(S, count, seed):
    """Tileable hammer-facet height: Voronoi F1 distance -> shallow dish per blow."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:S, 0:S] / S
    dmin = np.full((S, S), 9.0)
    for px, py in rng.random((count, 2)):
        dx = np.abs(xx - px); dx = np.minimum(dx, 1 - dx)
        dy = np.abs(yy - py); dy = np.minimum(dy, 1 - dy)
        dmin = np.minimum(dmin, np.sqrt(dx * dx + dy * dy))
    h = (dmin / dmin.max()) ** 0.7
    return np.clip(0.8 * h + 0.2 * tnoise(S, 1.1, seed + 1), 0, 1)


def normal_from_height(h, strength):
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * strength
    n = np.stack([-gx, -gy, np.ones_like(h)], 2)
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return n * 0.5 + 0.5


def mk_img(name, rgb, noncolor=False):
    h, w, _ = rgb.shape
    img = bpy.data.images.new(name, w, h, alpha=False)
    if noncolor:
        img.colorspace_settings.name = 'Non-Color'
    rgba = np.concatenate([np.clip(rgb, 0, 1), np.ones((h, w, 1))], axis=2).astype(np.float32)
    img.pixels.foreach_set(rgba.ravel())
    img.pack()
    return img


def mk_mat(name, base, orm, nrm=None, nstr=1.0, emis=None, estr=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; bs = nt.nodes['Principled BSDF']
    tb = nt.nodes.new('ShaderNodeTexImage'); tb.image = base
    nt.links.new(tb.outputs['Color'], bs.inputs['Base Color'])
    to = nt.nodes.new('ShaderNodeTexImage'); to.image = orm
    sp = nt.nodes.new('ShaderNodeSeparateColor')
    nt.links.new(to.outputs['Color'], sp.inputs['Color'])
    nt.links.new(sp.outputs['Green'], bs.inputs['Roughness'])
    nt.links.new(sp.outputs['Blue'], bs.inputs['Metallic'])
    if nrm is not None:
        tn = nt.nodes.new('ShaderNodeTexImage'); tn.image = nrm
        nm = nt.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = nstr
        nt.links.new(tn.outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], bs.inputs['Normal'])
    if emis is not None:
        te = nt.nodes.new('ShaderNodeTexImage'); te.image = emis
        nt.links.new(te.outputs['Color'], bs.inputs['Emission Color'])
        bs.inputs['Emission Strength'].default_value = estr
    return m


def orm(r, m):
    return np.stack([np.ones_like(r), r, m], axis=2)


def materials(S=512):
    h = hammer_height(S, 170, 11)
    n1, n2, n3 = tnoise(S, 1.6, 21), tnoise(S, 1.9, 22), tnoise(S, 2.2, 23)
    lerp = lambda a, b, t: a + (b - a) * t[..., None]
    # deep blued steel with purple/straw temper drift, rust in the pits, worn bright on hammer ridges
    blue = np.array([0.035, 0.060, 0.115]); purple = np.array([0.085, 0.055, 0.120])
    straw = np.array([0.30, 0.22, 0.10]); rust = np.array([0.20, 0.09, 0.04]); bright = np.array([0.42, 0.44, 0.47])
    c = lerp(np.broadcast_to(blue, (S, S, 3)), purple, np.clip((n2 - 0.45) * 2.5, 0, 1))
    c = lerp(c, straw, np.clip((n2 - 0.82) * 4, 0, 0.45))
    c = c * (0.65 + 0.6 * n1)[..., None] * (0.75 + 0.35 * h)[..., None]
    rm = np.clip((n3 - 0.62) * 4, 0, 1) * np.clip(1.3 - h, 0, 1)
    wm = np.clip((h - 0.80) * 5, 0, 1) * 0.55
    c = lerp(lerp(c, rust, rm), bright, wm)
    s_base = mk_img('steel_base', c)
    s_orm = mk_img('steel_orm', orm(np.clip(0.34 + 0.22 * (1 - h) + 0.35 * rm - 0.12 * wm, 0.15, 1), 1 - 0.7 * rm), True)
    s_nrm = mk_img('steel_normal', normal_from_height(h, 9.0), True)
    steel = mk_mat('blued_steel', s_base, s_orm, s_nrm, 1.0)

    hb = hammer_height(256, 40, 31)
    t = np.clip((tnoise(256, 2.0, 32) - 0.55) * 3, 0, 1)
    bc = lerp(np.broadcast_to(np.array([0.74, 0.53, 0.23]), (256, 256, 3)), np.array([0.28, 0.22, 0.10]), t * 0.8)
    bc = bc * (0.8 + 0.3 * hb)[..., None]
    brass = mk_mat('brass_rivet', mk_img('brass_base', bc), mk_img('brass_orm', orm(0.25 + 0.35 * t + 0.1 * (1 - hb), 1 - 0.3 * t), True),
                   mk_img('brass_normal', normal_from_height(hb, 6.0), True), 0.8)

    sc = np.clip((tnoise(256, 1.4, 41) - 0.6) * 4, 0, 1)
    k = tnoise(256, 2.0, 42)
    em = lerp(np.broadcast_to(np.array([1.0, 0.30, 0.04]), (256, 256, 3)), np.array([1.0, 0.72, 0.28]), k)
    em = em * (1 - 0.8 * sc)[..., None]
    billet = mk_mat('billet_hot', mk_img('billet_base', np.broadcast_to(np.array([0.25, 0.07, 0.02]), (256, 256, 3)) * (1 - 0.5 * sc)[..., None]),
                    mk_img('billet_orm', orm(0.55 + 0.35 * sc, 0.4 * (1 - sc)), True),
                    mk_img('billet_normal', normal_from_height(sc, 3.0), True), 0.6, mk_img('billet_emis', em), 5.0)
    return steel, brass, billet


# ---------------------------------------------------------------- geometry
def arm_section(y, s):
    """Centre (x,z) and half sizes (hx,hz) of the arm whose jaw is on side s (+1 upper, -1 lower)."""
    # z centreline: jaw -> pivot -> crossing rein that bows out, then closes at the hand
    zj = s * (HG + 0.0062)
    if y <= Y_PIV:
        zc = zj * (1 - ss(0.03, Y_PIV, y))
    else:
        t = min((y - Y_PIV) / (Y_HAND - Y_PIV), 1.0)
        bow = ZC_HAND * t + 0.030 * math.sin(math.pi * t) * (1 - 0.3 * t)
        flare = 0.0035 * ss(0.845, Y_END, y)          # slight outward lift at the rein ends
        zc = -s * (bow + flare)
    # x: half-lap at the boss, centred elsewhere
    xc = s * 0.0061 * ss(0.02, 0.075, y) * (1 - ss(0.16, 0.30, y))
    hx = 0.011 + (0.0058 - 0.011) * ss(0.02, 0.085, y)
    hx += -0.0006 * ss(0.30, 0.80, y) + 0.0009 * math.exp(-((y - 0.872) / 0.008) ** 2)   # end knob
    hz = 0.0062 + (HZ_R - 0.0062) * ss(0.10, 0.22, y)
    hz += 0.0010 * math.exp(-((y - 0.872) / 0.008) ** 2)
    d = abs(y - Y_PIV); R = 0.0195
    if d < R:
        hz = max(hz, math.sqrt(R * R - d * d))
    return xc, zc, hx, hz


def build_arm(s, mat):
    rng = np.random.default_rng(5 if s > 0 else 6)
    shape = superellipse(N, 4.0)
    ys = np.unique(np.concatenate([np.linspace(Y_TIP + 0.006, 0.03, 12), np.linspace(0.03, 0.20, 40),
                                   np.linspace(0.20, 0.84, 46), np.linspace(0.84, Y_END - 0.005, 12)]))
    facet = np.interp(ys, np.linspace(Y_TIP, Y_END, 60), rng.normal(0, 1, 60))   # hand-forged irregularity
    rings, vps = [], []
    # dome rings at the jaw tip and rein end, body rings between
    plan =[(y, f, True) for y, f in reversed([(Y_TIP + 0.006 * (1 - math.cos(p)), math.sin(p)) for p in np.linspace(0.18, 1.35, 5)])]
    plan = sorted(plan, key=lambda q: q[0]) + [(y, 1.0, False) for y in ys] + \
        [(Y_END - 0.005 + 0.005 * math.sin(p), math.cos(p), True) for p in np.linspace(0.35, 1.40, 5)]
    for i, (y, f, dome) in enumerate(plan):
        xc, zc, hx, hz = arm_section(min(max(y, Y_TIP + 0.006), Y_END - 0.005), s)
        fy = float(np.interp(y, ys, facet))
        in_jaw = y < 0.03
        if not in_jaw:
            hx *= 1 + 0.035 * fy; hz *= 1 + 0.03 * fy
        ring = []
        for k, (cu, cw) in enumerate(shape):
            jit = 1 + 0.012 * rng.standard_normal()
            inner = in_jaw and cw * s < -0.5          # keep the gripping face dead flat at z=+-HG
            if inner:
                jit = 1.0
            px = xc + hx * f * cu * jit
            pz = zc + hz * f * cw * (1.0 if inner and not dome else jit)
            if inner and dome:
                pz = zc + hz * cw * (0.6 + 0.4 * f)
            ring.append((px, y, pz))
        rings.append(ring); vps.append(y * 6.0)
    c0 = np.mean(np.array(rings[0]), axis=0); c0[1] = Y_TIP
    c1 = np.mean(np.array(rings[-1]), axis=0); c1[1] = Y_END
    mb = MB()
    loft(mb, rings, 0, vps, 0.28, cap0=c0, cap1=c1)
    name = 'tongs_arm_upper_jaw' if s > 0 else 'tongs_arm_lower_jaw'
    return build_object(name, mb, [mat], origin=(0, Y_PIV, 0))


def build_rivet(mat):
    """Brass rivet revolved about the pivot X axis; peened domes proud of both arm faces."""
    prof = [(0.0168, 0.0012), (0.0164, 0.0045), (0.0152, 0.0078), (0.0136, 0.0098), (0.0124, 0.0106),
            (0.0119, 0.0102), (0.0119, 0.0076)]
    prof = [(-x, r) for x, r in prof] + [(x, r) for x, r in reversed(prof)]
    n = 20; rings = []
    for x, r in prof:
        rings.append([(x, Y_PIV + r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n)) for k in range(n)])
    mb = MB()
    loft(mb, rings, 0, [i * 0.08 for i in range(len(rings))], 0.4, cap0=(-0.0172, Y_PIV, 0), cap1=(0.0172, Y_PIV, 0))
    return build_object('tongs_pivot_rivet', mb, [mat], origin=(0, Y_PIV, 0))


def build_billet(mat):
    """35 mm square hot billet held crosswise, sticking out to the +X side of the jaws."""
    shape = superellipse(20, 8.0)
    xs = [-0.035, -0.033, -0.030] + list(np.linspace(-0.02, 0.15, 12)) + [0.157, 0.160]
    sc = [0.82, 0.95, 1.0] + [1.0] * 12 + [0.95, 0.82]
    rings = [[(x, HG * f * cu, HG * cw if abs(cw) > 0.999 and abs(x) < 0.03 else HG * f * cw) for cu, cw in shape]
             for x, f in zip(xs, sc)]
    mb = MB()
    loft(mb, rings, 0, [x * 6 for x in xs], 0.42, cap0=(-0.0352, 0, 0), cap1=(0.1602, 0, 0))
    return build_object('billet_hot', mb, [mat])


# ---------------------------------------------------------------- export + verification
def glb_json(path):
    data = open(path, 'rb').read()
    ln = struct.unpack_from('<I', data, 12)[0]
    return json.loads(data[20:20 + ln]), len(data)


def verify(path):
    j, size = glb_json(path)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path))
    objs = {}
    tris = 0
    for o in bpy.data.objects:
        if o.type == 'MESH':
            o.data.calc_loop_triangles(); tris += len(o.data.loop_triangles)
            objs[o.name] = np.array([tuple(o.matrix_world @ v.co) for v in o.data.vertices])
    A, B = objs['tongs_arm_upper_jaw'], objs['tongs_arm_lower_jaw']
    steel = np.vstack([A, B, objs['tongs_pivot_rivet']])
    jawA = A[(A[:, 1] > -0.05) & (A[:, 1] < 0.02)]; jawB = B[(B[:, 1] > -0.05) & (B[:, 1] < 0.02)]
    hA = A[np.abs(A[:, 1] - Y_HAND) < 0.01]; hB = B[np.abs(B[:, 1] - Y_HAND) < 0.01]
    bil = objs['billet_hot']
    r = lambda v: [round(float(c), 5) for c in v]
    res = {
        'file': path.name, 'bytes': size, 'triangles': tris,
        'external_uris': [x.get('uri') for x in j.get('images', []) + j.get('buffers', []) if 'uri' in x],
        'nodes': [nd.get('name') for nd in j.get('nodes', [])],
        'materials': [m['name'] for m in j.get('materials', [])],
        'images_embedded': len(j.get('images', [])),
        'blender_bounds_tongs_min': r(steel.min(0)), 'blender_bounds_tongs_max': r(steel.max(0)),
        'gltf_bounds_tongs_min': r([steel[:, 0].min(), steel[:, 2].min(), -steel[:, 1].max()]),
        'gltf_bounds_tongs_max': r([steel[:, 0].max(), steel[:, 2].max(), -steel[:, 1].min()]),
        'rein_end_y': round(float(steel[:, 1].max()), 6),
        'jaw_upper_inner_z': round(float(jawA[:, 2].min()), 6),
        'jaw_lower_inner_z': round(float(jawB[:, 2].max()), 6),
        'jaw_gap': round(float(jawA[:, 2].min() - jawB[:, 2].max()), 6),
        'jaw_gap_centre_xz': r([0.5 * (jawA[:, 0].mean() + jawB[:, 0].mean()), 0.5 * (jawA[:, 2].min() + jawB[:, 2].max())]),
        # crossed: upper-jaw arm is the lower rein at the hand
        'hand_y': Y_HAND,
        'hand_upper_jaw_arm_rein_z_range': r([hA[:, 2].min(), hA[:, 2].max()]),
        'hand_lower_jaw_arm_rein_z_range': r([hB[:, 2].min(), hB[:, 2].max()]),
        'hand_rein_gap': round(float(hB[:, 2].min() - hA[:, 2].max()), 6),
        'hand_centre_xz': r([0.5 * (hA[:, 0].mean() + hB[:, 0].mean()), 0.5 * (hA[:, 2].max() + hB[:, 2].min())]),
        'billet_height_z': round(float(bil[:, 2].max() - bil[:, 2].min()), 6),
        'billet_bounds_min': r(bil.min(0)), 'billet_bounds_max': r(bil.max(0)),
    }
    checks = {
        'gap_35mm': abs(res['jaw_gap'] - 0.035) < 1e-5,
        'gap_centred_on_origin': abs(res['jaw_gap_centre_xz'][1]) < 1e-5,
        'rein_end_0885': abs(res['rein_end_y'] - Y_END) < 1e-5,
        'reins_close_not_intersecting': 0 < res['hand_rein_gap'] < 0.004,
        'crossed_over': res['hand_upper_jaw_arm_rein_z_range'][1] < 0 < res['hand_lower_jaw_arm_rein_z_range'][0],
        'billet_35mm': abs(res['billet_height_z'] - 0.035) < 1e-5,
        'self_contained_glb': not res['external_uris'],
    }
    res['checks'] = checks; res['all_pass'] = all(checks.values())
    return res


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    steel, brass, hot = materials()
    root = bpy.data.objects.new('tongs_root', None)
    bpy.context.scene.collection.objects.link(root)
    parts = [build_arm(+1, steel), build_arm(-1, steel), build_rivet(brass), build_billet(hot)]
    for p in parts:
        p.parent = root
    scene = {o.name: {'type': o.type, 'location': [round(c, 4) for c in o.location],
                      'verts': len(o.data.vertices) if o.type == 'MESH' else 0} for o in bpy.data.objects}
    print('SCENE', json.dumps(scene))
    bpy.ops.object.select_all(action='DESELECT')
    for o in [root] + parts:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(GLB), export_format='GLB', use_selection=True, export_yup=True,
                              export_apply=False, export_image_format='JPEG', export_jpeg_quality=90,
                              export_animations=False, export_cameras=False, export_lights=False)
    res = verify(GLB); res['scene_before_export'] = scene
    (OUT / 'validation.json').write_text(json.dumps(res, indent=2))
    print('VALIDATION', json.dumps(res, indent=1))


main()
