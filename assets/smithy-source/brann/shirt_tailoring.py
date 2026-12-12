"""Tailored work shirt for Brann: cut neck seam with a seated collar, yoke/shoulder/armhole seams,
placket with horn buttons and a bound buttonhole, eased sleeves ending in irregular rolled cuffs,
and a small-scale herringbone twill. Everything is built in the body mesh itself, so the garment
shares the body's skin weights exactly (no floating pieces). Called from build_brann.py."""
import math

import bmesh
from mathutils import Vector as V
from mathutils.kdtree import KDTree
from mathutils.bvhtree import BVHTree

SKIN, SHIRT, DARK = 0, 1, 2   # body material slots: skin, shirt, trousers, boots, + button

def ss(t):
    t = max(0.0, min(1.0, t)); return t*t*(3-2*t)

# ------------------------------------------------------------------ fabric
def twill_maps(TX, n=1024, col=(.062,.185,.182)):   # concept: deep blue-green teal, not seafoam
    """Thick nubby herringbone (concept swatch): ~12 mm chevron columns of plied ribs (~5 mm) on the body
    cylinder UV (2 tiles round, 1.5/m tall). Each rib is a chain of yarn nubs; columns break with a sunk
    'reversal' line. Pale-teal yarn tips over deep teal valleys, rubbed lighter on the macro high points,
    grime in the low ones. Bold enough to survive to 64 px mips."""
    np = TX.np
    u, v = TX.grid(n); cols, ribs, nubs = 44, 120, 240
    ci = np.floor(u*cols); sgn = np.where((ci % 2) == 0, 1.0, -1.0)
    fu = u*cols - ci                                                   # position across the column 0..1
    slub = TX.pnoise(n, 1.3, 91); fine = TX.pnoise(n, 0.4, 92, lo=60); macro = TX.pnoise(n, 2.3, 93)
    ph = 2*np.pi*(u*ribs*0.5 + sgn*v*ribs) + slub*2.0
    rib = (0.5 + 0.5*np.sin(ph))**0.8                                  # fat diagonal ribs
    along = 2*np.pi*(sgn*u*nubs*0.5 - v*nubs*0.5)
    nub = 0.5 + 0.5*np.sin(along + fine*3)                             # ply twist nubs along each rib
    rev = TX.sstep(0.0, 0.07, np.minimum(fu, 1-fu))                    # chevron reversal groove
    h = rib*(0.65 + 0.35*nub)*rev*(0.8 + 0.4*slub)
    rng = np.random.default_rng(94); yr = rng.random(ribs*4)
    ry = yr[(np.floor((u*ribs*0.5 + sgn*v*ribs)).astype(int)) % len(yr)]   # per-yarn dye variation
    tip = np.array((0.16, 0.33, 0.31)); deep = np.array(col)*0.68
    c = deep[None, None, :]*(1-h[..., None]) + (np.array(col)*(0.9 + 0.25*ry[..., None]))*h[..., None]
    c = c + (tip - np.array(col))[None, None, :]*(h[..., None]**3)*0.55
    wear = TX.sstep(0.55, 0.85, macro)
    c = c*(1 + 0.25*wear[..., None]*h[..., None])*(1 - 0.25*(1 - macro[..., None])**2)*(0.95 + 0.1*fine[..., None])
    rough = 0.84 + 0.10*(1 - h) - 0.06*wear
    return c, rough, TX.normal_from(TX.blur(h*1.0 + fine*0.12 + macro*0.4, 1), 4.0)

_LINEN = {}
def shirt_material(tmat, TX):
    # cream ribbed/nubby lining on the rolled turnbacks (strong value break against the dark teal, concept cuffs)
    _LINEN['m'] = tmat('CuffLinenCream', TX.weave(512, (0.70, 0.60, 0.42), 92, 23), nstr=0.68)
    return tmat('ShirtHerringboneTwill', twill_maps(TX), nstr=0.74)

# ------------------------------------------------------------------ cutting helpers
def _cut(bm, faces, co, no):
    faces = [f for f in faces if f.is_valid]
    if not faces: return set()
    edges = {e for f in faces for e in f.edges}; verts = {v for e in edges for v in e.verts}
    r = bmesh.ops.bisect_plane(bm, geom=[*verts, *edges, *faces], plane_co=co, plane_no=no, dist=1e-6)
    return {g for g in r['geom_cut'] if isinstance(g, bmesh.types.BMVert)}

def _largest_loop(verts):
    verts = set(verts); best = []
    while verts:
        seed = verts.pop(); comp = [seed]; stack = [seed]
        while stack:
            v = stack.pop()
            for e in v.link_edges:
                w = e.other_vert(v)
                if w in verts: verts.discard(w); comp.append(w); stack.append(w)
        if len(comp) > len(best): best = comp
    return best

def _copy_w(dl, dst, src):
    d = dst[dl]
    for k, w in src[dl].items(): d[k] = w

def _face(bm, vs, mat, outward):
    f = bm.faces.new(vs); f.material_index = mat; f.smooth = True
    f.normal_update()
    if f.normal.dot(f.calc_center_median() - outward(f)) < 0: f.normal_flip()
    return f

# neck seam: a plane tilted with the collar line, lifted at the sides so it follows the neck base
NECK_N = V((0, -0.2425, 0.9701)).normalized(); NECK_P = V((0, 0.012, 1.462)); NECK_R = 0.125
def neck_lift(x): return 0.045*ss((abs(x) - 0.03)/0.07)
def neck_sd(p): return NECK_N.dot(V((p.x, p.y, p.z - neck_lift(p.x))) - NECK_P)
def neck_r(p): return math.hypot(p.x, p.y - 0.005)

def tailor(body, B, M, segdist):
    me = body.data; button_slot=len(me.materials); me.materials.append(M['button'])
    linen_slot = len(me.materials); M['linen'] = _LINEN['m']; me.materials.append(M['linen'])
    bm = bmesh.new(); bm.from_mesh(me); dl = bm.verts.layers.deform.verify()
    seams = {}

    # ---- 1. NECK SEAM: cut the body along the seam surface (warped so a plane cut follows the neck base)
    for v in bm.verts: v.co.z -= neck_lift(v.co.x)
    region = [f for f in bm.faces if 1.34 < f.calc_center_median().z < 1.60 and neck_r(f.calc_center_median()) < NECK_R + 0.02]
    cut = _cut(bm, region, NECK_P, NECK_N)
    for v in bm.verts: v.co.z += neck_lift(v.co.x)
    neck_ring = _largest_loop([v for v in cut if neck_r(v.co) < NECK_R])
    for f in bm.faces:   # skin above the seam only; everything else in the old collar zone is shirt (no bare strips)
        c = f.calc_center_median()
        if 1.34 < c.z < 1.60 and neck_r(c) < 0.16:
            if neck_r(c) < NECK_R + 0.02 and neck_sd(c) > 0: f.material_index = SKIN
            elif c.z < 1.53: f.material_index = SHIRT

    # ---- 2. SLEEVE ROLL SEAMS (end of sleeve) and ARMHOLE SEAMS (dropped work-shirt shoulder)
    arms = {}
    for s, k in (('L', 1), ('R', -1)):
        a, b = V(B['UpperArm'+s][0]), V(B['UpperArm'+s][1]); d = (b - a).normalized(); c = a + (b - a)*0.80
        near = lambda f: segdist(f.calc_center_median(), a, b)[0] < 0.12 and f.calc_center_median().x*k > 0.12
        cut = _cut(bm, [f for f in bm.faces if near(f) and abs((f.calc_center_median() - c).dot(d)) < 0.05], c, d)
        ring = _largest_loop([v for v in cut if segdist(v.co, a, b)[0] < 0.12 and v.co.x*k > 0.15])
        for f in bm.faces:
            fc = f.calc_center_median()
            if near(f) and abs((fc - c).dot(d)) < 0.05:
                f.material_index = SHIRT if (fc - c).dot(d) < 0 else SKIN
        ah_c = V((0.185*k, 0.012, 1.42)); ah_n = V((k, 0, -0.45)).normalized()
        seams['armhole'+s] = _cut(bm, [f for f in bm.faces if f.material_index == SHIRT and (f.calc_center_median() - ah_c).length < 0.13
                                       and abs((f.calc_center_median() - ah_c).dot(ah_n)) < 0.04], ah_c, ah_n)
        arms[s] = (k, a, b, d, c, ring)

    # ---- 3. YOKE (back), SHOULDER SEAMS (top) and PLACKET EDGES (front) as real cut lines
    shirt = lambda: [f for f in bm.faces if f.material_index == SHIRT]
    seams['yoke'] = _cut(bm, [f for f in shirt() if f.calc_center_median().y > 0.03 and abs(f.calc_center_median().x) < 0.22
                              and abs(f.calc_center_median().z - 1.37) < 0.04], V((0, 0, 1.37)), V((0, 0, 1)))
    seams['shoulder'] = _cut(bm, [f for f in shirt() if f.calc_center_median().z > 1.40 and 0.07 < abs(f.calc_center_median().x) < 0.24
                                  and abs(f.calc_center_median().y - 0.012) < 0.05], V((0, 0.012, 0)), V((0, 1, 0)))
    for px in (-0.018, 0.018):
        seams['placket%+.3f' % px] = _cut(bm, [f for f in shirt() if f.calc_center_median().y < -0.04 and abs(f.calc_center_median().x - px) < 0.03
                                               and f.calc_center_median().z > 1.12 and neck_sd(f.calc_center_median()) < 0.01], V((px, 0, 0)), V((1, 0, 0)))
    groove = {v for vs in seams.values() for v in vs if v.is_valid}

    # ---- 4. EASE: shirt surface stands off the skin; sleeves full at the shoulder, narrowing and gathered toward the roll
    bm.normal_update(); moves = []
    for v in bm.verts:
        if not v.link_faces or any(f.material_index != SHIRT for f in v.link_faces): continue
        p = v.co; e = 0.003
        for s, (k, a, b, d, c, ring) in arms.items():
            if p.x*k > 0.14:
                sa = (p - c).dot(d); w = ss((p.x*k - 0.14)/0.08)
                uu = V((0, 0, 1)).cross(d).normalized(); ang = math.atan2((p - c).dot(d.cross(uu)), (p - c).dot(uu))
                gather = 0.0035*(0.5 + 0.5*math.sin(9*ang + 2.5*math.sin(2*ang)))*(1 - ss(-sa/0.07))
                sleeve = 0.003 + 0.010*ss(-sa/0.16) + gather
                e = e*(1 - w) + sleeve*w
                e *= ss(-sa/0.012) if sa < 0.05 else 1.0
        e *= ss(abs(neck_sd(p))/0.02) if neck_r(p) < 0.17 else 1.0
        e *= ss((p.z - 1.0)/0.08)
        if p.y > 0.03 and p.z > 1.37 and abs(p.x) < 0.22: e += 0.0015                     # double-layer yoke
        if abs(p.x) < 0.018 and p.y < -0.04 and p.z > 1.12: e += 0.002                    # double-layer placket
        if abs(p.x) > 0.06 and 1.02 < p.z < 1.30 and p.x*p.x < 0.05:                       # BIAS FOLDS: diagonal drag
            side = 1 if p.x > 0 else -1                                                    # lines from belly up to armpit
            fold = max(0.0, math.sin(55*(abs(p.x)*0.75 - (p.z - 1.0)*0.66) + 0.6*side))**3
            e += 0.0042*fold*ss((abs(p.x) - 0.06)/0.06)*ss((1.30 - p.z)/0.08)*ss((p.z - 1.02)/0.06)
        if v in groove: e = max(-0.0004, e - 0.0018)                                     # stitched seam sinks in
        moves.append((v, v.normal.copy()*e))
    for v, m in moves: v.co += m

    kd = KDTree(len(bm.verts))
    for v in bm.verts: kd.insert(v.co, v.index)
    kd.balance(); bm.verts.ensure_lookup_table(); body_verts = list(bm.verts)
    def nearest(p): return body_verts[kd.find(p)[1]]

    # ---- 5. COLLAR seated on the neck seam: stand rising against the neck, folding over into a fall
    ax = lambda q: math.atan2(q.x, q.y - 0.005)          # 0 at the back, +-pi at the front
    ring = sorted([v for v in neck_ring if not (abs(v.co.x) < 0.018 and v.co.y < -0.02)], key=lambda v: ax(v.co))
    up = V((0, -0.12, 1)).normalized(); rows = [ring]
    prof = ((0.020, 0.004), (0.030, 0.011), (0.012, 0.020), (-0.006, 0.026))   # (along neck, outward)
    for ri, (hu, ho) in enumerate(prof):
        row = []
        for v in ring:
            a = ax(v.co); out = V((v.co.x, v.co.y - 0.005, 0)).normalized()
            front = ss((abs(a) - 2.3)/0.75)                                 # collar points at the front opening
            wob = 1 + 0.10*math.sin(3*a + 0.7) + 0.05*math.sin(7*a)
            h = hu*wob - (0.032*front if ri >= 2 else 0) * (1 if ri == 3 else 0.4)
            o = ho*wob + (0.012*front if ri == 3 else 0)
            nv = bm.verts.new(v.co + up*h + out*o + V((0, -0.010*front if ri == 3 else 0, 0))); _copy_w(dl, nv, v); row.append(nv)
        rows.append(row)
    neck_out = lambda f: V((0, 0.005, f.calc_center_median().z))
    for r0, r1 in zip(rows, rows[1:]):
        for i in range(len(ring) - 1):
            _face(bm, (r0[i], r0[i+1], r1[i+1], r1[i]), SHIRT, neck_out)

    # ---- 6. ROLLED SLEEVES seated on the roll seam: three irregular overlapping folds, not concentric tori
    for s, (k, a, b, d, c, rring) in arms.items():
        u = V((0, 0, 1)).cross(d).normalized(); w2 = d.cross(u).normalized()
        rring = sorted(rring, key=lambda v: math.atan2((v.co - c).dot(w2), (v.co - c).dot(u)))
        axis_out = lambda f, c=c, d=d: c + d*(f.calc_center_median() - c).dot(d)
        # substantial linen turnbacks: thicker, wider folds (concept: fat cream roll reading at gameplay distance)
        # Roll back towards the shoulder. Rolling onto the bare forearm
        # catches the flexor at the inside of the elbow during the lift.
        layers = ((0.0, 0.0, .033, .013, .3), (.018, .013, .036, .012, 2.1), (.009, .018, .027, .012, 4.0))
        for li, (s0, q0, wd, ht, ph) in enumerate(layers):
            grid = []
            for v in rring:
                rel = v.co - c; ang = math.atan2(rel.dot(w2), rel.dot(u))
                rad = (rel - d*rel.dot(d)).normalized()
                ds = 0.006*math.sin(ang + ph) + 0.003*math.sin(2*ang + 1.7*ph)      # tilted, uneven roll line
                hh = ht*(1 + 0.30*math.sin(3*ang + ph) + 0.12*math.sin(7*ang + 2*ph))
                ww = wd*(1 + 0.15*math.sin(2*ang + 0.5*ph))
                col = []
                for j in range(7):
                    if li == 0 and j == 0: col.append(v); continue                  # first fold grows out of the seam itself
                    th = math.pi*j/6; t = 0.5 - 0.5*math.cos(th)
                    sp = (0 if li == 0 else s0 + ds) + ww*t + (ds*t if li == 0 else 0)
                    q = q0 + hh*math.sin(th)**0.7*(1 - 0.25*t) + 0.0012*math.sin(11*ang + li)
                    q += .011*min(1,t*3)
                    nv = bm.verts.new(v.co - d*sp + rad*q)
                    _copy_w(dl, nv, v)
                    col.append(nv)
                grid.append(col)
            n = len(grid)
            for i in range(n):
                g0, g1 = grid[i], grid[(i+1) % n]
                for j in range(6):
                    _face(bm, (g0[j], g1[j], g1[j+1], g0[j+1]), linen_slot, axis_out)

    # ---- 7. HORN BUTTONS on the placket and an open bound buttonhole at the top (collar worn open)
    bvh = BVHTree.FromBMesh(bm)
    def surf(z):
        hit = bvh.ray_cast(V((0.0, -1.0, z)), V((0, 1, 0)))
        return (hit[0], hit[1]) if hit[0] else (V((0, -0.14, z)), V((0, -1, 0)))
    for bi, z in enumerate((1.23, 1.29, 1.35)):
        p, n = surf(z); src = nearest(p); t1 = n.cross(V((0, 0, 1))).normalized(); t2 = n.cross(t1)
        R = 0.0078; segs = 14; rings = []
        for rr, hh in ((1.0, -0.0005), (1.04, 0.0018), (0.92, 0.0030), (0.55, 0.0021)):
            ring = []
            for i in range(segs):
                ang = 2*math.pi*i/segs; jit = 1 + 0.05*math.sin(3*ang + bi*1.9) + 0.03*math.sin(5*ang + bi)
                nv = bm.verts.new(p + (t1*math.cos(ang) + t2*math.sin(ang))*R*rr*jit + n*hh*(1 + 0.15*math.sin(2*ang + bi)))
                _copy_w(dl, nv, src); ring.append(nv)
            rings.append(ring)
        ctr = bm.verts.new(p + n*0.0016); _copy_w(dl, ctr, src)
        bout = lambda f, p=p, n=n: p - n*0.01
        for r0, r1 in zip(rings, rings[1:]):
            for i in range(segs): _face(bm, (r0[i], r0[(i+1) % segs], r1[(i+1) % segs], r1[i]), button_slot, bout)
        for i in range(segs): _face(bm, (rings[-1][i], rings[-1][(i+1) % segs], ctr), button_slot, bout)
    p, n = surf(1.405); src = nearest(p); t1 = n.cross(V((0, 0, 1))).normalized(); t2 = n.cross(t1)
    lip, inner = [], []
    for i in range(12):
        ang = 2*math.pi*i/12; e = t1*math.cos(ang)*0.0028 + t2*math.sin(ang)*0.009
        a0 = bm.verts.new(p + e*1.35 - n*0.0004); a1 = bm.verts.new(p + e + n*0.0011)
        for nv in (a0, a1): _copy_w(dl, nv, src)
        lip.append((a0, a1)); inner.append(a1)
    slot = bm.verts.new(p - n*0.0010); _copy_w(dl, slot, src)
    bout = lambda f, p=p, n=n: p - n*0.01
    for i in range(12):
        j = (i+1) % 12
        _face(bm, (lip[i][0], lip[j][0], lip[j][1], lip[i][1]), SHIRT, bout)
        _face(bm, (inner[i], inner[j], slot), DARK, bout)

    bm.normal_update(); bm.to_mesh(me); bm.free()
    print('SHIRT_TAILORING neck_ring', len(neck_ring), 'collar_cols', len(rows[0]),
          'sleeve_rings', {s: len(v[5]) for s, v in arms.items()}, 'seam_verts', len(groove))
    return {'neck_ring': len(neck_ring), 'sleeve_rings': {s: len(v[5]) for s, v in arms.items()}}
