"""Atelier costume details for Brann Copperpot (concept-sheet pass).

Called once from build_brann.py, immediately before '# GROOM: hair/beard/plaits', with build globals():

    import atelier_clothes as AC; AC.add_details(globals())

Adds to the `gear` bmesh (no new objects, no bone changes):
  * worn dark waist belt riding OVER the apron (ray-fitted to apron + body), heavy raised brass buckle,
    prong, keeper, tongue with punched holes
  * tooled, gilded harness pads on both shoulder straps (brass edge rails + interlace braid)
  * brass D-rings + leather tabs where the straps meet the bib
  * weathered, hammered copper mug hanging from the belt on the left hip by ring + link
  * folded striped rag slung over the belt on the right front, copper sheets in the left pocket
Weights: gear_weight(p) is consulted by build_brann.gear_w so the over-apron belt front, rag and mug follow the
apron (same weights as the leather underneath) instead of snapping to the nearest body bone.
"""
import math

from mathutils import Vector as V, Quaternion
from mathutils.bvhtree import BVHTree

_W = {}           # rounded vertex co -> weight list (filled by add_details, read by gear_weight)
BELT_Z, BELT_H = 0.995, 0.026


def _key(p): return (round(p.x, 4), round(p.y, 4), round(p.z, 4))


def gear_weight(p):
    return _W.get(_key(p))


# ------------------------------------------------------------------ generic mesh helpers
def sweep_tube(bm, pts, r, seg=8, closed=False, sy=1.0):
    """Tube of radius r along pts (parallel-transport frames). sy flattens the section along the 2nd axis."""
    n = len(pts); rings = []; ref = None
    for i, p in enumerate(pts):
        a = pts[(i - 1) % n] if (closed or i > 0) else pts[i]
        b = pts[(i + 1) % n] if (closed or i < n - 1) else pts[i]
        t = (b - a).normalized()
        if ref is None:
            ref = t.cross(V((0, 0, 1))) if abs(t.z) < 0.9 else t.cross(V((1, 0, 0)))
        u = (ref - t*ref.dot(t)).normalized(); w = t.cross(u); ref = u
        rings.append([bm.verts.new(p + (u*math.cos(2*math.pi*j/seg) + w*math.sin(2*math.pi*j/seg)*sy)*r) for j in range(seg)])
    fs = []
    for i in range(n if closed else n - 1):
        a, b = rings[i], rings[(i + 1) % n]
        for j in range(seg):
            fs.append(bm.faces.new((a[j], b[j], b[(j + 1) % seg], a[(j + 1) % seg])))
    if not closed:
        fs.append(bm.faces.new(rings[0][::-1])); fs.append(bm.faces.new(rings[-1]))
    return fs


def slab(bm, top, bot):
    """Closed solid from two matching vertex grids (rows x cols): top sheet, bottom sheet, rim walls."""
    R, C = len(top), len(top[0]); fs = []
    for g, flip in ((top, False), (bot, True)):
        for i in range(R - 1):
            for j in range(C - 1):
                q = (g[i][j], g[i][j+1], g[i+1][j+1], g[i+1][j]); fs.append(bm.faces.new(q[::-1] if flip else q))
    rim = [(i, 0) for i in range(R)] + [(R-1, j) for j in range(1, C)] + [(i, C-1) for i in range(R-2, -1, -1)] + \
          [(0, j) for j in range(C-2, 0, -1)]
    for (i0, j0), (i1, j1) in zip(rim, rim[1:] + rim[:1]):
        fs.append(bm.faces.new((top[i0][j0], top[i1][j1], bot[i1][j1], bot[i0][j0])))
    return fs


def revolve(bm, c, axis, prof, seg=28, wob=None):
    """Lathe a (radius, height) profile around axis; wob(ang, h) -> radial scale for hammered dents."""
    q = V((0, 0, 1)).rotation_difference(V(axis).normalized()); rings = []
    for rad, h in prof:
        ring = []
        for i in range(seg):
            a = 2*math.pi*i/seg; s = wob(a, h) if wob else 1.0
            ring.append(bm.verts.new(V(c) + q @ V((rad*s*math.cos(a), rad*s*math.sin(a), h))))
        rings.append(ring)
    fs = []
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(seg):
            fs.append(bm.faces.new((r0[i], r0[(i+1) % seg], r1[(i+1) % seg], r1[i])))
    fs.append(bm.faces.new(rings[0][::-1])); fs.append(bm.faces.new(rings[-1]))
    return fs


# ------------------------------------------------------------------ materials
def _materials(g):
    M, GM, mat, tmat, TX = g['M'], g['GM'], g['mat'], g['tmat'], g['TX']
    new = {
        'brass':    lambda: mat('AgedBrass', (0.62, 0.42, 0.14), 0.34, 1.0),
        'belt':     lambda: tmat('BeltLeatherWorn', TX.leather(256, (.14,.069,.034), 83)),
        'pad':      lambda: tmat('HarnessPadTooled', TX.leather(256, (0.33, 0.17, 0.075), 87, seams=True)),
        'mug':      lambda: mat('HammeredCopper', (0.78, 0.36, 0.18), 0.36, 1.0),
        'patina':   lambda: mat('CopperPatinaDark', (0.20, 0.10, 0.06), 0.62, 0.8),
        'punch':    lambda: mat('PunchHole', (0.006, 0.004, 0.003), 0.95),
        'ragteal':  lambda: mat('RagTeal', (0.035, 0.12, 0.115), 0.92),
        'ragcream': lambda: mat('RagCream', (0.56, 0.47, 0.32), 0.9),
        'ragrust':  lambda: mat('RagRust', (0.32, 0.10, 0.04), 0.9),
        'sheet':    lambda: mat('CopperSheet', (0.86, 0.45, 0.24), 0.3, 1.0),
    }
    for k, fn in new.items():
        if k not in M: M[k] = fn()
        if k not in GM: GM[k] = len(GM)


# ------------------------------------------------------------------ main entry
def add_details(g):
    _materials(g)
    gear, tag, torus, box, cyl = g['gear'], g['tag'], g['torus'], g['box'], g['cyl']
    cloth, apron, apron_w, _surf = g['cloth_surface'], g['apron'], g['apron_w'], g['_surf']
    import bpy
    abvh = BVHTree.FromObject(apron, bpy.context.evaluated_depsgraph_get())
    v0 = len(gear.verts)
    gear.verts.ensure_lookup_table()

    def own(w_fn, since):
        gear.verts.ensure_lookup_table()
        for v in list(gear.verts)[since:]: _W[_key(v.co)] = w_fn(v.co)

    # ---- 1. WAIST BELT OVER THE APRON: per-angle radius = max(body, apron outer face), smoothed so it bridges
    NA = 160; C0 = lambda z: V((0, -0.014, z)); D = lambda a: V((math.sin(a), -math.cos(a), 0))
    raw = []
    for i in range(NA):
        a = 2*math.pi*i/NA; d = D(a); r = 0.0
        for z in (BELT_Z - BELT_H, BELT_Z, BELT_Z + BELT_H):
            hb = cloth.ray_cast(C0(z), d, 0.32)[0]
            if hb is not None: r = max(r, (hb - C0(z)).length)
            ha = abvh.ray_cast(C0(z) + d*0.45, -d, 0.45)[0]          # outermost apron face, cast from outside
            if ha is not None: r = max(r, (ha - C0(z)).length)
        raw.append(r if r > 0 else 0.17)
    rad = raw[:]
    for _ in range(10):
        rad = [max(raw[i], 0.25*rad[i-1] + 0.5*rad[i] + 0.25*rad[(i+1) % NA]) for i in range(NA)]

    def R(a):
        s = (a % (2*math.pi))/(2*math.pi)*NA; i = int(s) % NA; f = s - int(s)
        return rad[i]*(1-f) + rad[(i+1) % NA]*f

    def bp(a, z, off): return C0(z) + D(a)*(R(a) + off)

    sec = ((-BELT_H, 0.002), (-BELT_H, 0.009), (-BELT_H+0.003, 0.0115), (BELT_H-0.003, 0.0115), (BELT_H, 0.009), (BELT_H, 0.002))
    ring = []
    for i in range(NA):
        a = 2*math.pi*i/NA; sag = 0.004*math.cos(a)            # belt dips slightly at the front, rides up at the back
        ring.append([gear.verts.new(bp(a, BELT_Z + dz - sag + 0.0012*math.sin(7*a), off)) for dz, off in sec])
    fs = []
    for a_, b_ in zip(ring, ring[1:] + ring[:1]):
        fs += [gear.faces.new((a_[j], b_[j], b_[(j+1) % 6], a_[(j+1) % 6])) for j in range(6)]
    tag(fs, 'belt')
    for i in range(0, NA, 4):                                     # saddle-stitch dashes along both edges
        a = 2*math.pi*(i + 0.5)/NA; sag = 0.004*math.cos(a)
        for dz in (-BELT_H + 0.006, BELT_H - 0.006):
            p = bp(a, BELT_Z + dz - sag, 0.0118)
            tag(box(gear, p, (0.006, 0.0012, 0.0014), V((0, -1, 0)).rotation_difference(D(a))), 'ragcream')
    own(lambda p: apron_w(p) if p.y < -0.06 else None, v0)
    for k in [k for k, w in _W.items() if w is None]: del _W[k]

    # ---- 2. BUCKLE: heavy raised brass frame, centre bar, prong; tongue with punched holes and a keeper
    v1 = len(gear.verts); AB = 0.10; zc = BELT_Z - 0.004*math.cos(AB)
    n = D(AB); up = V((0, 0, 1)); side = up.cross(n).normalized(); q = V((0, -1, 0)).rotation_difference(n)
    c = bp(AB, zc, .0235)
    tag(box(gear, bp(AB, zc, .0198), (0.058, 0.003, 0.060), q), 'patina')            # dark tarnished plate behind frame
    rr = []
    for i in range(32):                                                              # rounded-rectangle frame path
        t = 2*math.pi*i/32; cx, cz = math.cos(t), math.sin(t)
        sx = math.copysign(abs(cx)**0.45, cx); sz = math.copysign(abs(cz)**0.45, cz)
        rr.append(c + side*(0.033*sx) + up*(0.036*sz) + n*0.002*(1 - abs(sx*sz)))
    tag(sweep_tube(gear, rr, 0.0062, seg=8, closed=True, sy=0.75), 'brass')
    tag(sweep_tube(gear, [c + side*0.010 + up*(0.036*s) for s in (-1.0, -0.5, 0.0, 0.5, 1.0)], 0.0042, seg=8), 'brass')
    tag(sweep_tube(gear, [c + side*0.010 + n*0.004, c + side*0.024 + n*0.007, c + side*0.036 + n*0.004], 0.0028, seg=6), 'brass')
    # tongue: runs out of the buckle toward the left hip, lying on the belt
    rows_t, rows_b = [], []
    for i in range(14):
        a = AB + 0.02 + 0.58*i/13; tip = 1.0 - (max(0.0, i - 10)/3.0)**1.5*0.7; sag = 0.004*math.cos(a)
        zs = [BELT_Z - sag + BELT_H*0.82*tip*s for s in (-1, -0.5, 0, 0.5, 1)]
        rows_t.append([bp(a, z, 0.0180) for z in zs]); rows_b.append([bp(a, z, 0.0122) for z in zs])
    T = [[gear.verts.new(p) for p in r] for r in rows_t]; Bv = [[gear.verts.new(p) for p in r] for r in rows_b]
    tag(slab(gear, T, Bv), 'belt')
    for hi, a in enumerate((AB + 0.20, AB + 0.27, AB + 0.34, AB + 0.41)):           # punched holes (+ a worn, stretched one)
        p = bp(a, BELT_Z - 0.004*math.cos(a), 0.0182)
        tag(cyl(gear, p, D(a), 0.0034 if hi else 0.0042, 0.0008, 12), 'punch')
    ak = AB + 0.13; nk = D(ak); qk = V((0, -1, 0)).rotation_difference(nk)              # keeper loop over the tongue
    tag(box(gear, bp(ak, BELT_Z, 0.0205), (0.011, 0.0035, 0.060), qk), 'belt')
    for s in (-1, 1):
        tag(box(gear, bp(ak, BELT_Z + s*0.0295, 0.0145), (0.011, 0.014, 0.004), qk), 'belt')
    own(lambda p: apron_w(p), v1)

    # ---- 3. HARNESS PADS (tooled, gilded) + BRASS D-RINGS on both straps
    v2 = len(gear.verts); APRON_TOP = g['APRON_TOP']
    for k in (1, -1):
        p0 = APRON_TOP[k]
        ctrl = [p0 + V((0, 0, 0.012)), V((0.143*k, -0.115, 1.42)), V((0.155*k, -0.025, 1.48)), V((0.146*k, 0.066, 1.468)),
                V((0.06*k, 0.12, 1.32)), V((-0.06*k, 0.15, 1.12)), V((-0.13*k, 0.12, 1.01))]

        def cr(t, ctrl=ctrl):
            m = len(ctrl) - 1; s = min(m - 1e-6, t*m); i = int(s); f = s - i
            a0, a1, a2, a3 = ctrl[max(0, i-1)], ctrl[i], ctrl[i+1], ctrl[min(m, i+2)]
            return 0.5*((2*a1) + (-a0+a2)*f + (2*a0-5*a1+4*a2-a3)*f*f + (-a0+3*a1-3*a2+a3)*f**3)
        NS = 16; T0, T1 = 0.045, 0.30; prof = []
        for si in range(NS + 1):
            cc = cr(T0 + (T1 - T0)*si/NS); h = cloth.find_nearest(cc)
            nn = h[1].normalized() if h[0] else V((0, -1, 0)); prof.append((h[0] if h[0] else cc, nn))
        top, bot, rails = [], [], {-1: [], 1: [], 'a': [], 'b': []}
        for si, (cc, nn) in enumerate(prof):
            tt = (prof[min(NS, si+1)][0] - prof[max(0, si-1)][0]).normalized(); w = tt.cross(nn).normalized()
            end = math.sin(math.pi*min(1.0, si/NS))**0.25                     # pads round off at both ends
            hw = 0.027*(0.55 + 0.45*end); rt, rb = [], []
            for j in range(5):
                s = -1 + j/2; at = cc + w*s*hw
                hit = cloth.ray_cast(at + nn*0.06, -nn, 0.135)[0]; base = hit if hit is not None else at
                dome = 0.0035*(1 - s*s)
                rb.append(gear.verts.new(base + nn*0.0175)); rt.append(gear.verts.new(base + nn*(0.0235 + dome)))
            top.append(rt); bot.append(rb)
            for s in (-1, 1):
                rails[s].append(cc + w*s*hw*0.80 + nn*(0.0245 + 0.0014))
            ph = 2*math.pi*si/NS*2.5                                           # two interlaced braid strands
            rails['a'].append(cc + w*hw*0.42*math.sin(ph) + nn*(0.0265 + 0.0012*math.cos(ph)))
            rails['b'].append(cc - w*hw*0.42*math.sin(ph) + nn*(0.0265 - 0.0012*math.cos(ph)))
        tag(slab(gear, top, bot), 'pad')
        for key in (-1, 1): tag(sweep_tube(gear, rails[key][1:-1], 0.0016, seg=5), 'brass')
        for key in ('a', 'b'): tag(sweep_tube(gear, rails[key][1:-1], 0.0019, seg=5), 'brass')
        for si in (2, NS - 2):                                                 # dome rivets holding the pad
            cc, nn = prof[si]; tag(cyl(gear, cc + nn*0.026, nn, 0.0042, 0.004, 10), 'brass')
        # D-ring between strap end and bib: straight bar on the bib side, rounded bow upward
        cD = p0 + V((0, -0.017, 0.030)); hwD, hD = 0.021, 0.030; pts = []
        for i in range(9): pts.append(cD + V((-hwD + 2*hwD*i/8, 0, -0.0)))
        for i in range(1, 16):
            th = math.pi*i/16; pts.append(cD + V((hwD*math.cos(th), -0.004*math.sin(th), hD*math.sin(th)*0.95)))
        pts = pts[:8] + [pts[8]] + pts[9:]
        tag(sweep_tube(gear, pts[::-1] + [], 0.0045, seg=8, closed=True), 'brass')
        tag(box(gear, cD + V((0, 0.006, -0.016)), (0.036, 0.007, 0.034)), 'pad')          # leather tab folded over the bar
        for s in (-1, 1): tag(cyl(gear, cD + V((0.011*s, 0.0015, -0.022)), (0, -1, 0), 0.0035, 0.005, 8), 'brass')
    own(lambda p: None, v2)
    for k in [k for k, w in _W.items() if w is None]: del _W[k]

    # ---- 4. COPPER MUG on the left hip: brass ring through the belt -> link -> handle; hammered, banded, hollow
    v3 = len(gear.verts); AM = 0.80; nm = D(AM); tm = V((0, 0, 1)).cross(nm).normalized()
    zb = BELT_Z - BELT_H - 0.004*math.cos(AM)
    tag(torus(gear, bp(AM, zb + 0.004, 0.012), tm, 0.013, 0.0032, seg=16, rs=6), 'brass')
    tag(torus(gear, bp(AM, zb - 0.020, 0.012), nm, 0.0095, 0.0028, seg=14, rs=6), 'brass')
    zm = zb - 0.030 - 0.017                                                            # handle centre
    tag(torus(gear, bp(AM, zm, 0.030), tm, 0.017, 0.0048, seg=18, rs=6, sx=1.0, sy=1.15), 'patina')
    mc = bp(AM, zm - 0.040, 0.030 + 0.017 + 0.040); mc.z = zm - 0.066
    wob = lambda a, h: 1 + 0.035*math.sin(5*a + 9*h)*math.sin(3*a - 13*h + 1.3) + 0.015*math.sin(11*a + 31*h)
    prof = [(r*1.3, h*1.3) for r, h in [(0.0, 0.0), (0.028, 0.0), (0.031, 0.004), (0.032, 0.030), (0.034, 0.068), (0.036, 0.074),
            (0.033, 0.077), (0.030, 0.072), (0.029, 0.034), (0.026, 0.008), (0.0, 0.008)]]
    tag(revolve(gear, mc, (0, 0, 1), prof, seg=30, wob=wob), 'mug')
    for hh, rr_ in ((0.016, 0.0423), (0.078, 0.0449)):                                 # dark riveted bands
        tag(torus(gear, mc + V((0, 0, hh)), (0, 0, 1), rr_, 0.0026, seg=30, rs=5), 'patina')
    own(lambda p, a=apron_w(bp(AM, zb, 0.0)): a, v3)

    # ---- 5. FOLDED STRIPED RAG slung over the belt (right front) + copper sheets in the left pocket
    v4 = len(gear.verts); NX, NZ = 13, 26; x0, x1 = -0.165, -0.075
    stripes = ['ragteal']*3 + ['ragcream', 'ragrust', 'ragcream'] + ['ragteal']*3 + ['ragcream', 'ragrust', 'ragcream', 'ragteal']

    def front_y(x, z):
        h = abvh.ray_cast(V((x, -0.6, z)), V((0, 1, 0)), 1.0)[0]
        return h.y if h is not None else -0.17
    def bfront(x):                                                                       # belt outer face at x
        a = math.atan2(x, 0.014 + 0.17); a = math.asin(max(-1, min(1, x/max(0.05, R(0) + 0.012))))
        return bp(a, BELT_Z, 0.0115).y
    top, bot = [], []
    for j in range(NZ + 1):
        v = j/NZ; rt, rb = [], []
        for i in range(NX + 1):
            u = i/NX; x = x0 + (x1 - x0)*u + 0.012*v*(u - 0.5) + 0.010*v*v
            if v < 0.12:                                                                 # roll over the top edge of the belt
                th = math.pi*v/0.12; z = BELT_Z + BELT_H + 0.004 + 0.004*math.sin(th) - 0.012*(1 - math.cos(th))*0.5
                y = bfront(x) + 0.010*(1 - th/math.pi) - 0.006*math.sin(th) - 0.002
            else:
                vv = (v - 0.12)/0.88; z = BELT_Z + BELT_H - 0.010 - 0.30*vv - 0.025*vv*(u - 0.5)
                base = min(bfront(x) - 0.004, front_y(x, z) - 0.016 - 0.012*math.sin(math.pi*min(1, vv*1.3)))
                y = base - 0.009*math.sin(u*math.pi*3.2 + 0.8 + 2*vv)*min(1.0, vv*3) - 0.004*math.sin(v*9)
            p = V((x, y, z)); rt.append(gear.verts.new(p)); rb.append(gear.verts.new(p + V((0, 0.0035, 0.0))))
        top.append(rt); bot.append(rb)
    fs = slab(gear, top, bot)
    for f in fs:                                                                         # lengthwise woven stripes
        cx = sum(vv.co.x for vv in f.verts)/len(f.verts); u = (cx - x0)/(x1 - x0)
        f.material_index = g['GM'][stripes[max(0, min(len(stripes)-1, int(u*len(stripes))))]]
    hem = [top[NZ][i].co + V((0, -0.0005, 0.004)) for i in range(NX + 1)]               # cream hem band
    tag(sweep_tube(gear, hem, 0.0022, seg=5), 'ragcream')
    own(lambda p: apron_w(V((p.x, p.y, max(p.z, 0.80)))), v4)
    v5 = len(gear.verts)
    for dx, dz, rot, sz in ((-0.012, 0.0, -0.10, (0.040, 0.0018, 0.07)), (0.010, 0.006, 0.14, (0.034, 0.0018, 0.06))):
        p = _surf(0.098 + dx, 0.86 + dz, 0.0055)
        tag(box(gear, p, sz, Quaternion((0, 1, 0), rot)), 'sheet')
    own(lambda p: apron_w(p), v5)
