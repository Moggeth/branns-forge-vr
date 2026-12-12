"""Heritage hall finish pass: imports original/ GLBs untouched, adds batched fitted detail meshes,
exports to finished/. Blender coords: -Y = front (Godot +Z), +Z up."""
import bpy, bmesh, os, math
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "original")
DST = os.path.join(HERE, "finished")
os.makedirs(DST, exist_ok=True)
UP = Vector((0, 0, 1))

MATS = {
    "HH_Tile_GlazedTeal": ((0.03, 0.20, 0.24, 1), 0.1, 0.22),
    "HH_Copper_Verdigris": ((0.22, 0.50, 0.42, 1), 0.55, 0.5),
    "HH_Copper_Bright": ((0.70, 0.36, 0.18, 1), 1.0, 0.32),
    "HH_Oak_Carved": ((0.28, 0.15, 0.07, 1), 0.0, 0.68),
    "HH_Gilt_Crest": ((0.86, 0.62, 0.24, 1), 1.0, 0.28),
    "HH_Indigo_Lacquer": ((0.05, 0.07, 0.24, 1), 0.0, 0.35),
}


def mat(name):
    m = bpy.data.materials.get(name)
    if m:
        return m
    col, met, rough = MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = col
    b.inputs["Metallic"].default_value = met
    b.inputs["Roughness"].default_value = rough
    m.diffuse_color = col
    return m


class MB:
    """Batched direct mesh builder; one object, several material slots."""
    def __init__(self):
        self.v, self.f, self.mi, self.sm, self.names = [], [], [], [], []

    def slot(self, name):
        if name not in self.names:
            self.names.append(name)
        return self.names.index(name)

    def face(self, idx, m, smooth=False):
        self.f.append(idx); self.mi.append(self.slot(m)); self.sm.append(smooth)

    def loft(self, rings, m, closed_ring=True, cap=True, smooth=False):
        """rings: list of lists of Vectors (same length). Builds closed tube/strip."""
        n = len(rings[0]); base = len(self.v)
        for r in rings:
            self.v.extend(r)
        segs = n if closed_ring else n - 1
        for i in range(len(rings) - 1):
            for j in range(segs):
                a = base + i * n + j; b = base + i * n + (j + 1) % n
                self.face([a, b, b + n, a + n], m, smooth)
        if cap:
            self.face([base + j for j in range(n)][::-1], m)
            last = base + (len(rings) - 1) * n
            self.face([last + j for j in range(n)], m)

    def lathe(self, center, profile, m, seg=12, smooth=True):
        rings = []
        for r, z in profile:
            rings.append([center + Vector((max(r, 0.004) * math.cos(2 * math.pi * k / seg),
                                           max(r, 0.004) * math.sin(2 * math.pi * k / seg), z)) for k in range(seg)])
        self.loft(rings, m, smooth=smooth)

    def build(self, name, parent):
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(p) for p in self.v], [], self.f)
        for n in self.names:
            me.materials.append(mat(n))
        for p, mi, s in zip(me.polygons, self.mi, self.sm):
            p.material_index = mi; p.use_smooth = s
        bm = bmesh.new(); bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        uv = bm.loops.layers.uv.new("UVMap")
        for fc in bm.faces:
            nz = fc.normal
            for lp in fc.loops:
                c = lp.vert.co
                lp[uv].uv = (c.x + c.y, c.z) if abs(nz.z) < 0.7 else (c.x, c.y)
        bm.to_mesh(me); bm.free()
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        ob.parent = parent
        ob.matrix_parent_inverse = parent.matrix_world.inverted()
        return ob


def scene_ray(origin, direction=Vector((0, 0, -1))):
    dg = bpy.context.evaluated_depsgraph_get()
    hit, loc, nor, idx, ob, _ = bpy.context.scene.ray_cast(dg, origin, direction)
    if not hit:
        return None
    src = bpy.data.objects.get(ob.name)
    mname = ""
    if src and src.type == 'MESH' and idx < len(src.data.polygons):
        mi = src.data.polygons[idx].material_index
        if mi < len(src.material_slots) and src.material_slots[mi].material:
            mname = src.material_slots[mi].material.name
    return loc, nor.normalized(), ob.name, mname


def roof_hit(x, y, accept):
    r = scene_ray(Vector((x, y, 30)))
    if r and accept(r):
        return r
    return None


def fit_line(pts):
    n = len(pts); sx = sum(p[0] for p in pts); sz = sum(p[1] for p in pts)
    sxx = sum(p[0] ** 2 for p in pts); sxz = sum(p[0] * p[1] for p in pts)
    b = (n * sxz - sx * sz) / max(n * sxx - sx * sx, 1e-9)
    return (sz - b * sx) / n, b


# ---------------------------------------------------------------- roof tile rolls
def tile_rolls(mb, axis, perp_vals, along_rng, step, accept, slope_sign=None, seam_every=6,
               r=0.055, lift=0.045, caps=True):
    """Glazed half-round roll tiles laid down the slope, fitted by raycast onto the existing roof.
    axis 'y': rolls run along y at fixed x; 'x': along x at fixed y."""
    count = 0
    for ci, pv in enumerate(perp_vals):
        mname = "HH_Copper_Verdigris" if seam_every and ci % seam_every == 0 else "HH_Tile_GlazedTeal"
        run = []
        a = along_rng[0]
        samples = []
        while a <= along_rng[1] + 1e-6:
            x, y = (pv, a) if axis == 'y' else (a, pv)
            h = roof_hit(x, y, accept)
            ok = h is not None and h[1].z > 0.25
            if ok and slope_sign is not None:
                comp = h[1].y if axis == 'y' else h[1].x
                ok = comp * slope_sign > 0.15
            samples.append((h[0] + h[1] * lift, h[1]) if ok else None)
            a += step
        samples.append(None)
        for s in samples:
            if s is None:
                if len(run) >= 3:
                    emit_roll(mb, run, r, mname, caps)
                    count += 1
                run = []
            else:
                run.append(s)
    return count


def emit_roll(mb, run, r, mname, caps):
    rings = []
    for i, (p, n) in enumerate(run):
        t = (run[min(i + 1, len(run) - 1)][0] - run[max(i - 1, 0)][0]).normalized()
        side = t.cross(n).normalized()
        nn = side.cross(t).normalized()
        if nn.dot(n) < 0:
            nn = -nn
        ring = [p - nn * r * 0.55 + side * r * math.cos(math.pi * k / 4) + nn * r * math.sin(math.pi * k / 4)
                for k in range(5)]
        rings.append(ring)
    mb.loft(rings, mname, closed_ring=True, smooth=True)
    if caps:  # round glazed end-tile medallion at the eave end (lowest end)
        lo = 0 if run[0][0].z < run[-1][0].z else -1
        p, n = run[lo]
        t = (run[lo][0] - run[lo + (1 if lo == 0 else -1)][0]).normalized()
        side = t.cross(n).normalized(); nn = side.cross(t).normalized()
        c = p + t * 0.012
        ring0 = [c + side * r * 1.35 * math.cos(2 * math.pi * k / 10) + nn * r * 1.35 * math.sin(2 * math.pi * k / 10) for k in range(10)]
        ring1 = [q + t * 0.03 for q in ring0]
        mb.loft([ring0, ring1], "HH_Copper_Bright")
        bump0 = [c + t * 0.03 + side * r * 0.55 * math.cos(2 * math.pi * k / 8) + nn * r * 0.55 * math.sin(2 * math.pi * k / 8) for k in range(8)]
        bump1 = [c + t * 0.055 + (q - c - t * 0.03) * 0.5 for q in bump0]
        mb.loft([bump0, bump1], "HH_Gilt_Crest")


# ---------------------------------------------------------------- carved wave bargeboard
def wave_h(s, L, base, amp, period=0.55):
    u = (s / period) % 1.0
    curl = (0.5 - 0.5 * math.cos(2 * math.pi * u)) ** 0.55
    tail = 0.0
    d = L - s
    if d < 0.45:
        tail = 0.38 * (1 - d / 0.45) ** 2
    return base + amp * curl + tail


def bargeboard(mb, p0, p1, outward, front, back, base=0.26, amp=0.11, step=0.045, pegs=True):
    """Board from p0 (apex end) to p1 (eave foot) along the rake top line, in a vertical plane
    offset outward from the gable face between `back` and `front` distances."""
    L = (p1 - p0).length
    n = max(int(L / step), 4)
    rings, band = [], []
    for i in range(n + 1):
        s = L * i / n
        top = p0.lerp(p1, i / n) + UP * 0.07
        h = wave_h(s, L, base, amp)
        bot = top - UP * h
        rings.append([top + outward * back, top + outward * front, bot + outward * front, bot + outward * back])
        # indigo lacquered wave band carved proud on the board face
        bt = top - UP * 0.07
        bb = top - UP * (0.07 + 0.6 * (h - 0.07) - 0.02)
        f2 = front + 0.022
        band.append([bt + outward * (front - 0.002), bt + outward * f2, bb + outward * f2, bb + outward * (front - 0.002)])
    mb.loft(rings, "HH_Oak_Carved", closed_ring=True)
    mb.loft(band, "HH_Indigo_Lacquer", closed_ring=True)
    # copper cap flashing along top edge
    cap = []
    for i in range(n + 1):
        top = p0.lerp(p1, i / n) + UP * 0.07
        cap.append([top + outward * (back - 0.015), top + outward * (front + 0.03),
                    top + outward * (front + 0.03) + UP * 0.04, top + outward * (back - 0.015) + UP * 0.04])
    mb.loft(cap, "HH_Copper_Verdigris", closed_ring=True)
    if pegs:  # pegged joinery: gilt-capped oak pegs paired through the board
        k = 0.3
        while k < L - 0.2:
            top = p0.lerp(p1, k / L) + UP * 0.07
            for dz in (0.05, 0.16):
                c = top - UP * (0.07 + dz) + outward * (front + 0.022)
                if dz == 0.05:
                    c = top - UP * 0.035 + outward * front
                peg_axis(mb, c, outward, 0.024, 0.035)
            k += 0.55
    return L


def peg_axis(mb, c, ax, r, ln, m="HH_Gilt_Crest", seg=6):
    a = ax.normalized()
    u = a.cross(UP if abs(a.z) < 0.9 else Vector((1, 0, 0))).normalized(); w = a.cross(u)
    r0 = [c + u * r * math.cos(2 * math.pi * k / seg) + w * r * math.sin(2 * math.pi * k / seg) for k in range(seg)]
    r1 = [q + a * ln for q in r0]
    r2 = [c + a * (ln + 0.012) + (q - c) * 0.6 for q in r0]
    mb.loft([r0, r1, r2], m, smooth=True)


def crest_pendant(mb, c, outward, radius):
    """Hanging carved crest medallion at a gable apex: indigo field, gilt rim, copper wave crest."""
    a = outward.normalized(); u = UP.cross(a).normalized(); w = UP
    seg = 20
    disc0 = [c + u * radius * math.cos(2 * math.pi * k / seg) + w * radius * math.sin(2 * math.pi * k / seg) for k in range(seg)]
    disc1 = [q + a * 0.06 for q in disc0]
    mb.loft([disc0, disc1], "HH_Indigo_Lacquer")
    ro = [c + a * 0.06 + u * radius * 1.12 * math.cos(2 * math.pi * k / seg) + w * radius * 1.12 * math.sin(2 * math.pi * k / seg) for k in range(seg)]
    ri = [c + a * 0.06 + u * radius * 0.9 * math.cos(2 * math.pi * k / seg) + w * radius * 0.9 * math.sin(2 * math.pi * k / seg) for k in range(seg)]
    base = len(mb.v)
    ro_f = [q + a * 0.035 for q in ro]; ri_f = [q + a * 0.035 for q in ri]
    for ring in (ro, ri, ri_f, ro_f):
        mb.v.extend(ring)
    for j in range(seg):
        j2 = (j + 1) % seg
        R = lambda q, jj: base + q * seg + jj
        mb.face([R(0, j), R(0, j2), R(3, j2), R(3, j)], "HH_Gilt_Crest")
        mb.face([R(1, j2), R(1, j), R(2, j), R(2, j2)], "HH_Gilt_Crest")
        mb.face([R(3, j), R(3, j2), R(2, j2), R(2, j)], "HH_Gilt_Crest")
        mb.face([R(0, j2), R(0, j), R(1, j), R(1, j2)], "HH_Gilt_Crest")
    # three stacked copper wave crests inside the disc
    for row in range(3):
        zc = -radius * 0.45 + row * radius * 0.36
        pts = []
        for i in range(17):
            t = -0.75 + 1.5 * i / 16
            x = t * radius
            if x * x + zc * zc > (radius * 0.86) ** 2:
                continue
            pts.append((x, zc + 0.06 * math.sin(t * 7.0 + row)))
        if len(pts) < 3:
            continue
        rings = []
        for x, z in pts:
            p = c + a * 0.06 + u * x + w * z
            rings.append([p, p + a * 0.025, p + a * 0.025 + w * 0.045, p + w * 0.045])
        mb.loft(rings, "HH_Copper_Bright")


def finial(mb, base_pt, scale=1.0):
    """Sculpted ridge crest: copper vase, verdigris onion, gilt flame spire."""
    s = scale
    prof_cu = [(0.16 * s, 0.0), (0.19 * s, 0.05 * s), (0.11 * s, 0.16 * s), (0.08 * s, 0.30 * s), (0.13 * s, 0.38 * s)]
    mb.lathe(base_pt, prof_cu, "HH_Copper_Bright", seg=12)
    prof_on = [(0.12 * s, 0.38 * s), (0.20 * s, 0.50 * s), (0.17 * s, 0.62 * s), (0.07 * s, 0.72 * s), (0.04 * s, 0.76 * s)]
    mb.lathe(base_pt, prof_on, "HH_Copper_Verdigris", seg=12)
    prof_fl = [(0.045 * s, 0.76 * s), (0.07 * s, 0.86 * s), (0.04 * s, 1.02 * s), (0.015 * s, 1.18 * s), (0.002, 1.26 * s)]
    mb.lathe(base_pt, prof_fl, "HH_Gilt_Crest", seg=8)
    # gilt crescent ring flanking the spire (front-facing plane x/z)
    rings = []
    for i in range(13):
        ang = math.radians(200 + 140 * i / 12)
        r = 0.22 * s
        c = base_pt + Vector((r * math.cos(ang) * -1, 0, 0.92 * s + r * math.sin(ang) + 0.18 * s))
        th = 0.025 * s * (1 - abs(i - 6) / 8)
        rings.append([c + Vector((0, -th, -th)), c + Vector((0, th, -th)), c + Vector((0, th, th)), c + Vector((0, -th, th))])
    mb.loft(rings, "HH_Gilt_Crest")


def straight_strip(mb, a, b, prof, m, n=1):
    """Extrude a 2D profile (list of (side, up) offsets, side = horizontal normal) between a and b."""
    t = (b - a).normalized(); side = t.cross(UP).normalized()
    rings = []
    for i in range(n + 1):
        p = a.lerp(b, i / n)
        rings.append([p + side * sx + UP * uz for sx, uz in prof])
    mb.loft(rings, m)


# ================================================================ MAIN HALL
def clear_foundry():
    # The 16.9 m rear sill crossed the door leaves at hand height. Split the
    # actual member, retaining its two ends behind the carved jambs.
    frame = bpy.data.objects["Shell_RearWall_Frame"].data
    bm = bmesh.new()
    bm.from_mesh(frame)
    rail = [f for f in bm.faces if frame.materials[f.material_index].name == "Timber_Oak"
            and all(1.119 < v.co.z < 1.281 for v in f.verts)]
    assert rail and any(min(v.co.x for v in f.verts) < 0 < max(v.co.x for v in f.verts) for f in rail)
    copy = bmesh.ops.duplicate(bm, geom=rail)["geom"]
    for v in {v for face in rail for v in face.verts}:
        if v.co.x > 0:
            v.co.x -= 10.18
    for v in copy:
        if isinstance(v, bmesh.types.BMVert) and v.co.x < 0:
            v.co.x += 10.18
    assert not any(min(v.co.x for v in f.verts) < 1.52 and max(v.co.x for v in f.verts) > -1.52 for f in bm.faces if all(1.119 < v.co.z < 1.281 for v in f.verts))
    bm.to_mesh(frame)
    bm.free()
    # Twin the central roof tie and its sloping brace over the springers.
    # The original single longitudinal tie cut through the crest's flame.
    for name in ("Shell_Plates_Ties", "Shell_Trusses", "Shell_Ironwork"):
        mesh = bpy.data.objects[name].data
        bm = bmesh.new()
        bm.from_mesh(mesh)
        mid = [f for f in bm.faces if all(abs(v.co.x) < .22 and v.co.z > 3.9 for v in f.verts)]
        if not mid and name == "Shell_Ironwork":
            bm.free()
            continue
        assert mid
        copy = bmesh.ops.duplicate(bm, geom=mid)["geom"]
        for v in {v for f in mid for v in f.verts}:
            v.co.x += 1.68
        for v in copy:
            if isinstance(v, bmesh.types.BMVert):
                v.co.x -= 1.68
        bm.to_mesh(mesh)
        bm.free()


def do_main_hall():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(SRC, "main_hall.glb"))
    root = bpy.data.objects["MainHall"]
    tri0 = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in bpy.data.objects if o.type == 'MESH')

    acc_main = lambda r: r[2] == "Shell_Roof_Tiles"
    acc_fg = lambda r: r[2] == "Shell_FrontGable" and r[3] == "Roof_Terracotta"

    # --- study the existing roof planes by raycast -----------------------------
    fg_pts_l, fg_pts_r = [], []
    for i in range(60):
        x = -3.2 + 6.4 * i / 59
        h = roof_hit(x, -0.25, lambda r: r[2] == "Shell_FrontGable")
        if h and abs(x) > 0.25:
            (fg_pts_l if x < 0 else fg_pts_r).append((abs(x), h[0].z))
    a_l, b_l = fit_line(fg_pts_l); a_r, b_r = fit_line(fg_pts_r)
    fg_apex_z = (a_l + a_r) / 2; fg_slope = -(b_l + b_r) / 2  # positive drop per metre outward
    fg_half = 3.31
    # front edge y of the front gable roof
    fg_front_y = -0.35
    for i in range(80):
        y = -0.6 + i * 0.01
        if roof_hit(1.5, y, lambda r: r[2] == "Shell_FrontGable"):
            fg_front_y = y; break

    ge_f, ge_b = [], []
    for i in range(80):
        y = -0.2 + 8.2 * i / 79
        h = roof_hit(7.9, y, acc_main)
        if h:
            (ge_f if y < 3.85 else ge_b).append((y, h[0].z))
    af, bf = fit_line([p for p in ge_f if 0.3 < p[0] < 3.4])
    ab, bb = fit_line([p for p in ge_b if 4.4 < p[0] < 7.5])
    ridge_y = (ab - af) / (bf - bb); ridge_z = af + bf * ridge_y
    eave_f_y = min(p[0] for p in ge_f); eave_b_y = max(p[0] for p in ge_b)
    print("STUDY fg apex %.2f slope %.2f front %.2f | ridge y %.2f z %.2f eaves %.2f %.2f"
          % (fg_apex_z, fg_slope, fg_front_y, ridge_y, ridge_z, eave_f_y, eave_b_y))

    # --- 1. glazed roll-tile rhythm (main roof both slopes + front gable) --------
    tiles = MB()
    xs = [-8.55 + 0.3 * i for i in range(58)]
    tile_rolls(tiles, 'y', xs, (eave_f_y - 0.05, ridge_y - 0.12), 0.2, acc_main, slope_sign=-1)
    tile_rolls(tiles, 'y', xs, (ridge_y + 0.12, eave_b_y + 0.05), 0.2, acc_main, slope_sign=1)
    ys = [fg_front_y + 0.12 + 0.28 * i for i in range(14)]
    for sgn in (-1, 1):
        rng = (0.14, fg_half + 0.1) if sgn > 0 else (-fg_half - 0.1, -0.14)
        tile_rolls(tiles, 'x', ys, rng, 0.18, acc_fg, slope_sign=sgn, seam_every=0)
    # copper ridge cap along the front gable ridge
    ridge_pts = []
    y = fg_front_y + 0.02
    while y < 3.3:
        h = roof_hit(0.0, y, lambda r: r[2] == "Shell_FrontGable")
        if not h:
            break
        ridge_pts.append(Vector((0, y, h[0].z + 0.035)))
        y += 0.15
    if len(ridge_pts) > 2:
        rings = [[p + Vector((0.13 * math.cos(math.pi * k / 6), 0, 0.13 * math.sin(math.pi * k / 6) * 0.8)) for k in range(7)] for p in ridge_pts]
        tiles.loft(rings, "HH_Copper_Verdigris", smooth=True)
        for p in ridge_pts[2::4]:  # seam bands
            band = [[p + Vector((0.15 * math.cos(math.pi * k / 6), dy, 0.15 * math.sin(math.pi * k / 6) * 0.82)) for k in range(7)] for dy in (-0.03, 0.03)]
            tiles.loft(band, "HH_Copper_Bright", smooth=True)
    tiles.build("HH_Roof_GlazedRolls", root)

    # --- 2. carved wave bargeboards, apex crests, finials ----------------------
    trim = MB()
    out_f = Vector((0, -1, 0))
    fy = fg_front_y
    apex = Vector((0, fy, fg_apex_z))
    for sx in (-1, 1):
        p1 = Vector((sx * (fg_half + 0.06), fy, fg_apex_z - fg_slope * (fg_half + 0.06)))
        p0 = Vector((sx * 0.06, fy, fg_apex_z - fg_slope * 0.06))
        bargeboard(trim, p0, p1, out_f, front=0.13, back=0.005, base=0.30, amp=0.13)
    crest_pendant(trim, apex + Vector((0, -0.165, -0.36)), out_f, 0.34)
    finial(trim, Vector((0, fy + 0.18, fg_apex_z + 0.10)), 1.0)
    # main gable ends (x = +-8.81 faces)
    for sx in (-1, 1):
        o = Vector((sx, 0, 0)); xf = sx * 8.82
        apx = Vector((xf, ridge_y, ridge_z))
        for yy, (a_, b_) in ((eave_f_y - 0.2, (af, bf)), (eave_b_y + 0.2, (ab, bb))):
            dir_y = 1 if yy > ridge_y else -1
            p0 = Vector((xf, ridge_y + dir_y * 0.08, a_ + b_ * (ridge_y + dir_y * 0.08)))
            p1 = Vector((xf, yy, a_ + b_ * yy))
            bargeboard(trim, p0, p1, o, front=0.12, back=0.005, base=0.27, amp=0.11)
        crest_pendant(trim, apx + o * 0.15 + Vector((0, 0, -0.40)), o, 0.30)
    # copper eave fascia + drip bead along main roof front/back eaves (clear of the front gable)
    for (ey, sgn, a_, b_) in ((eave_f_y, -1, af, bf), (eave_b_y, 1, ab, bb)):
        ez = a_ + b_ * ey
        prof = [(0.0, 0.0), (0.0, -0.17), (0.035, -0.17), (0.05, -0.12), (0.035, 0.0)]
        prof = [(-sgn * 0 + s_ * 1, z_) for s_, z_ in prof]
        for (x0, x1) in (((-8.7, -3.55), (3.55, 8.7)) if sgn < 0 else ((-8.7, 8.7),)):
            a = Vector((x0, ey + sgn * 0.02, ez)); b = Vector((x1, ey + sgn * 0.02, ez))
            if sgn > 0:
                a, b = b, a
            straight_strip(trim, a, b, prof, "HH_Copper_Verdigris")
            # bright copper seam clips every 0.9 m
            x = min(x0, x1) + 0.3
            while x < max(x0, x1) - 0.1:
                c0 = Vector((x - 0.025, ey + sgn * 0.02, ez)); c1 = Vector((x + 0.025, ey + sgn * 0.02, ez))
                if sgn > 0:
                    c0, c1 = c1, c0
                straight_strip(trim, c0, c1, [(-0.004, 0.01), (-0.004, -0.18), (0.06, -0.18), (0.06, 0.01)], "HH_Copper_Bright")
                x += 0.9
    # front gable side eaves: copper drip fascia along y at x=+-fg_half
    for sx in (-1, 1):
        ez = fg_apex_z - fg_slope * (fg_half + 0.02)
        a = Vector((sx * (fg_half + 0.02), fy + 0.14, ez)); b = Vector((sx * (fg_half + 0.02), 2.6, ez))
        if sx < 0:
            a, b = b, a
        straight_strip(trim, a, b, [(0.0, 0.0), (0.0, -0.15), (0.035, -0.15), (0.05, -0.1), (0.035, 0.0)], "HH_Copper_Verdigris")
    trim.build("HH_Carved_Bargeboards_Crests", root)

    tri1 = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in bpy.data.objects if o.type == 'MESH')
    print("MAIN_HALL added tris:", tri1 - tri0)
    clear_foundry()
    bpy.ops.export_scene.gltf(filepath=os.path.join(DST, "main_hall.glb"), export_format='GLB')
    return tri1 - tri0


# ================================================================ HALL BAY
def do_hall_bay():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(SRC, "hall_bay.glb"))
    root = bpy.data.objects["HallBay"]
    tri0 = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in bpy.data.objects if o.type == 'MESH')
    acc = lambda r: r[2] == "HallBay_Body" and "Slate_Roof" in r[3]
    mb = MB()
    sides = []
    for ax, sg in (('x', 1), ('x', -1), ('y', 1), ('y', -1)):
        edge = None
        for i in range(70):
            d = 3.2 - i * 0.02
            x, y = (sg * d, 0.0) if ax == 'x' else (0.0, sg * d)
            h = roof_hit(x, y, acc)
            if h:
                comp = h[1].x if ax == 'x' else h[1].y
                if comp * sg > 0.15:
                    edge = (d, h[0].z); break
        sides.append((ax, sg, edge))
    print("BAY eaves:", sides)
    perp = [-2.8 + 0.35 * i for i in range(17)]
    for ax, sg, edge in sides:
        if not edge:
            continue
        rng = (0.15, edge[0] + 0.05) if sg > 0 else (-edge[0] - 0.05, -0.15)
        tile_rolls(mb, 'y' if ax == 'y' else 'x', perp, rng, 0.2, acc, slope_sign=sg, seam_every=4, r=0.05, lift=0.04)
    # eave wave fascia boards + corner copper curls
    for ax, sg, edge in sides:
        if not edge:
            continue
        d, z = edge
        L = d - 0.16
        o = Vector((sg, 0, 0)) if ax == 'x' else Vector((0, sg, 0))
        along = Vector((0, 1, 0)) if ax == 'x' else Vector((1, 0, 0))
        n = 40
        rings, band = [], []
        for i in range(n + 1):
            t = -L + 2 * L * i / n
            top = o * d + along * t + UP * (z - 0.02)
            u = abs(t) / L
            h = 0.2 + 0.08 * (0.5 - 0.5 * math.cos(2 * math.pi * ((t / 0.5) % 1))) ** 0.55 + 0.12 * u ** 3
            bot = top - UP * h
            rings.append([top + o * 0.005, top + o * 0.08, bot + o * 0.08, bot + o * 0.005])
            band.append([top - UP * 0.05 + o * 0.078, top - UP * 0.05 + o * 0.098,
                         top - UP * (0.05 + 0.55 * h) + o * 0.098, top - UP * (0.05 + 0.55 * h) + o * 0.078])
        mb.loft(rings, "HH_Oak_Carved")
        mb.loft(band, "HH_Indigo_Lacquer")
        cap = [[o * d + along * t + UP * (z - 0.02) + o * c_ + UP * u_ for c_, u_ in ((-0.01, 0), (0.11, 0), (0.11, 0.035), (-0.01, 0.035))]
               for t in (-L, L)]
        mb.loft(cap, "HH_Copper_Verdigris")
        for t in [-L + 0.25 + 0.6 * k for k in range(int((2 * L - 0.4) / 0.6) + 1)]:
            peg_axis(mb, o * (d + 0.098) + along * t + UP * (z - 0.1), o, 0.02, 0.03)
    # corner hip curls (upturned copper flourish at each eave corner)
    es = [e for _, _, e in sides if e]
    if len(es) == 4:
        dmin = min(e[0] for e in es); zc = sum(e[1] for e in es) / 4
        for cx in (-1, 1):
            for cy in (-1, 1):
                c = Vector((cx * (dmin - 0.06), cy * (dmin - 0.06), zc - 0.24))
                diag = Vector((cx, cy, 0)).normalized()
                mb.lathe(c, [(0.075, 0.0), (0.09, 0.08), (0.07, 0.24), (0.05, 0.27)], "HH_Copper_Verdigris", seg=8)
                rings = []
                for i in range(10):
                    a = math.radians(-90 + 210 * i / 9)
                    p = c + UP * 0.33 + diag * (0.12 * math.cos(a)) + UP * (0.12 * math.sin(a) + 0.12)
                    r = 0.035 * (1 - i / 12)
                    side = diag.cross(UP).normalized()
                    rings.append([p + side * r, p + UP * r, p - side * r, p - UP * r])
                mb.loft(rings, "HH_Gilt_Crest")
    top = roof_hit(0.0, 0.0, lambda r: r[2] == "HallBay_Body")
    if top:
        finial(mb, top[0] - UP * 0.02, 0.75)
    # Aisles meet in 6 m bays. Place the carved trim between the rafter
    # faces so two adjacent gables never produce coplanar finials.
    out = Vector((-1, 0, 0))
    for side in (-1, 1):
        bargeboard(mb, Vector((-2.953, side*.025, 5.40)),
                   Vector((-2.953, side*2.80, 3.59)), out,
                   front=.038, back=-.03, base=.24, amp=.115, step=.12, pegs=False)
    crest_pendant(mb, Vector((-2.936, 0, 4.56)), out, .315)
    mb.build("HH_Bay_GlazedTrim", root)
    tri1 = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in bpy.data.objects if o.type == 'MESH')
    print("HALL_BAY added tris:", tri1 - tri0)
    bpy.ops.export_scene.gltf(filepath=os.path.join(DST, "hall_bay.glb"), export_format='GLB')
    return tri1 - tri0


if __name__ == "__main__":
    a = do_main_hall()
    b = do_hall_bay()
    print("DONE main_hall +%d tris, hall_bay +%d tris" % (a, b))
