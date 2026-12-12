"""garden_craft.py - adds fitted artisan detail meshes to heritage garden GLBs.
Imports original/*.glb untouched, appends a few batched joined meshes per asset
(parented to the asset root, world-fitted), exports to finished/.
Blender coords: Z up, -Y = toward spawn (Godot +Z)."""
import bpy, bmesh, os, math, random
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'original')
DST = os.path.join(HERE, 'finished')
os.makedirs(DST, exist_ok=True)

MATDEF = {
    'Craft_CopperWorn':    ((0.62, 0.33, 0.20), 0.85, 0.42),
    'Craft_BronzeAged':    ((0.42, 0.33, 0.17), 0.80, 0.50),
    'Craft_SandstoneOchre': ((0.70, 0.50, 0.27), 0.0, 0.88),
    'Craft_ClothTeal':     ((0.025, 0.092, 0.089), 0.0, 0.92),
    'Craft_ClothIndigo':   ((0.09, 0.10, 0.25), 0.0, 0.90),
    'Craft_IvyLeaf':       ((0.10, 0.24, 0.07), 0.0, 0.60),
    'Craft_AmberBloom':    ((0.93, 0.55, 0.12), 0.0, 0.55),
}

def mat(name):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    col, met, rough = MATDEF[name]
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*col, 1)
    p.inputs['Metallic'].default_value = met
    p.inputs['Roughness'].default_value = rough
    return m

class Batch:
    def __init__(s): s.v = []; s.f = []
    def add(s, verts, faces):
        o = len(s.v); s.v += [Vector(x) for x in verts]
        s.f += [tuple(i + o for i in f) for f in faces]

def frame(t):
    t = t.normalized()
    up = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
    n = t.cross(up).normalized(); b = t.cross(n).normalized()
    return n, b

def tube(B, pts, r, sides=4, taper=None):
    pts = [Vector(p) for p in pts]; n = len(pts); verts = []; faces = []
    for i, p in enumerate(pts):
        t = (pts[min(i+1, n-1)] - pts[max(i-1, 0)])
        nn, bb = frame(t)
        rr = r * (taper[i] if taper else 1.0)
        for k in range(sides):
            a = 2*math.pi*k/sides + math.pi/sides
            verts.append(p + (nn*math.cos(a) + bb*math.sin(a))*rr)
    for i in range(n-1):
        for k in range(sides):
            a, b2 = i*sides+k, i*sides+(k+1) % sides
            faces.append((a, b2, b2+sides, a+sides))
    faces.append(tuple(range(sides))[::-1]); faces.append(tuple(range((n-1)*sides, n*sides)))
    B.add(verts, faces)

def box(B, c, s, rz=0.0):
    cx, cy, cz = c; hx, hy, hz = s[0]/2, s[1]/2, s[2]/2
    cr, sr = math.cos(rz), math.sin(rz); vs = []
    for z in (-hz, hz):
        for x, y in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)):
            vs.append((cx + x*cr - y*sr, cy + x*sr + y*cr, cz + z))
    B.add(vs, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])

def cyl(B, c, r, h, sides=12, axis='Z'):
    c = Vector(c); d = {'X': Vector((1, 0, 0)), 'Y': Vector((0, 1, 0)), 'Z': Vector((0, 0, 1))}[axis]
    tube(B, [c - d*h/2, c + d*h/2], r, sides)

def leaf(B, p, d, nrm, L, W, T=None):
    p = Vector(p); d = d.normalized(); s = d.cross(nrm).normalized(); n = s.cross(d).normalized()
    T = T or L*0.12; m = p + d*L*0.45
    vs = [p, m + s*W/2, p + d*L, m - s*W/2, m + n*T, m - n*T*0.4]
    B.add(vs, [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (1, 0, 5), (2, 1, 5), (3, 2, 5), (0, 3, 5)])

def bloom(B, p, nrm, r, petals=5):
    p = Vector(p); nrm = nrm.normalized(); a1, a2 = frame(nrm); vs = [p + nrm*r*0.55, p - nrm*r*0.3]
    for k in range(petals*2):
        a = math.pi*k/petals; rr = r if k % 2 == 0 else r*0.45
        vs.append(p + (a1*math.cos(a) + a2*math.sin(a))*rr + nrm*(r*0.15 if k % 2 == 0 else 0))
    m = petals*2; f = []
    for k in range(m):
        i, j = 2+k, 2+(k+1) % m
        f.append((0, i, j)); f.append((1, j, i))
    B.add(vs, f)

def star_point(B, ang, r0, r1, hw, z0, z1, ztop):
    """Beveled raised compass point: ridge along centre, chamfered tip."""
    c, s = math.cos(ang), math.sin(ang)
    def P(r, w, z): return (c*r - s*w, s*r + c*w, z)
    rt = r1 - (r1-r0)*0.06
    vs = [P(r0, -hw, z0), P(r1, 0, z0), P(r0, hw, z0), P(r0, 0, z0),
          P(r0, -hw*0.85, z1), P(rt, 0, z1+(ztop-z1)*0.3), P(r0, hw*0.85, z1), P(r0+(r1-r0)*0.08, 0, ztop)]
    B.add(vs, [(0, 3, 2, 1), (0, 1, 5, 4), (1, 2, 6, 5), (4, 5, 7), (5, 6, 7), (2, 3, 6), (3, 0, 4), (3, 4, 7, 6)])

def finish(batches, name, root, recalc=True):
    made = []
    for mname, B in batches.items():
        if not B.f: continue
        me = bpy.data.meshes.new(f'{name}_{mname[6:]}')
        me.from_pydata([tuple(v) for v in B.v], [], B.f)
        if recalc:
            bm = bmesh.new(); bm.from_mesh(me)
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
        me.validate(); me.update(); me.materials.append(mat(mname))
        ob = bpy.data.objects.new(me.name, me); bpy.context.scene.collection.objects.link(ob)
        if root:
            ob.parent = root; ob.matrix_parent_inverse = root.matrix_world.inverted()
        made.append(ob)
    return made

def batches(*names): return {n: Batch() for n in names}

def ray(o, d):
    dg = bpy.context.evaluated_depsgraph_get()
    hit, loc, nrm, _, ob, _ = bpy.context.scene.ray_cast(dg, Vector(o), Vector(d).normalized())
    return (loc, nrm) if hit else (None, None)

def arc(c, r, a0, a1, n, plane='YZ', x=0.0):
    out = []
    for i in range(n+1):
        a = a0 + (a1-a0)*i/n; u, v = c[0] + r*math.cos(a), c[1] + r*math.sin(a)
        out.append((x, u, v) if plane == 'YZ' else (u, v, x))
    return out

def spiral(c, r0, r1, a0, turns, n, x=0.0, sgn=1):
    out = []
    for i in range(n+1):
        t = i/n; a = a0 + sgn*2*math.pi*turns*t; r = r0 + (r1-r0)*t
        out.append((x, c[0] + r*math.cos(a), c[1] + r*math.sin(a)))
    return out

# ---------------------------------------------------------------- assets
def do_garden_wall(root):
    rnd = random.Random(12)
    Bs = batches('Craft_IvyLeaf', 'Craft_AmberBloom', 'Craft_BronzeAged')
    L, A, F = Bs['Craft_IvyLeaf'], Bs['Craft_AmberBloom'], Bs['Craft_BronzeAged']
    # scrolled fretwork crest on the copper cap, between piers (piers top 1.10)
    yA, yB, z0, z1 = -1.262, 1.262, 1.05, 1.215
    box(F, (0, 0, z0+0.008), (0.028, yB-yA+0.02, 0.018))
    box(F, (0, 0, z1-0.008), (0.024, yB-yA+0.02, 0.016))
    np_ = 6; w = (yB-yA)/np_
    for i in range(np_+1):
        box(F, (0, yA + i*w, (z0+z1)/2), (0.02, 0.016, z1-z0-0.01))
    for i in range(np_):
        yc = yA + (i+0.5)*w
        for sg in (-1, 1):
            cy, cz = yc + sg*0.088, 1.128
            sp = spiral((cy, cz), 0.07, 0.016, math.pi*(1.25 if sg > 0 else -0.25), 1.15, 12, sgn=-sg)
            tube(F, [(0, yc, z0+0.012)] + sp, 0.0065, 4)
        tube(F, [(0, yc, z1-0.01), (0, yc, 1.17)], 0.008, 4)
        cyl(F, (0, yc, 1.165), 0.012, 0.014, 6, 'X')
    # hanging ivy clusters over coping (coping |x|<=0.29, z 0.89-0.99)
    for s in (-1, 1):
        for y in [-1.08, -0.55, 0.0, 0.52, 1.02]:
            y += rnd.uniform(-0.07, 0.07)
            if rnd.random() < 0.12: continue
            for k in range(rnd.randint(2, 3)):
                yy = y + rnd.uniform(-0.09, 0.09); ln = rnd.uniform(0.14, 0.55)
                pts = [(s*0.19, yy, 0.993), (s*0.27, yy, 0.996), (s*0.298, yy, 0.975), (s*0.300, yy, 0.93)]
                z = 0.93; sway = rnd.uniform(-0.03, 0.03)
                while z > 0.93 - ln + 0.05:
                    z -= 0.085; pts.append((s*(0.292 + rnd.uniform(0, 0.006)), yy + sway*(0.93-z)*3, z))
                tube(L, pts, 0.0045, 3, taper=[1.0]*(len(pts)-1) + [0.5])
                for j, p in enumerate(pts[1:], 1):
                    p = Vector(p)
                    for side in (-1, 1):
                        if rnd.random() < 0.5: continue
                        out = Vector((s, 0, 0)); d = Vector((s*0.5, side*rnd.uniform(0.6, 1.0), -rnd.uniform(0.2, 0.9)))
                        sz = rnd.uniform(0.026, 0.042)
                        if j <= 1: d = Vector((s*0.2, side, 0.15)); out = Vector((0, 0, 1))
                        leaf(L, p, d, out, sz, sz*0.8)
                    if j > 3 and rnd.random() < 0.22:
                        bloom(A, p + Vector((s*0.012, 0, 0)), Vector((s, 0, -0.3)), rnd.uniform(0.012, 0.017))
            for k in range(2):  # leaves creeping on coping top, clear of copper cap
                p = (s*rnd.uniform(0.18, 0.26), y + rnd.uniform(-0.08, 0.08), 0.991)
                leaf(L, p, Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), 0.05)), Vector((0, 0, 1)), 0.035, 0.028)
                if rnd.random() < 0.5: bloom(A, (p[0], p[1], 0.998), Vector((0, 0, 1)), 0.014)
    return finish(Bs, 'Wall_Craft', root)

def do_medallion(root):
    Bs = batches('Craft_CopperWorn', 'Craft_BronzeAged', 'Craft_SandstoneOchre')
    C, Br, S = Bs['Craft_CopperWorn'], Bs['Craft_BronzeAged'], Bs['Craft_SandstoneOchre']
    for k in range(8):  # bold cardinal/ordinal points inside the iron ring
        a = k*math.pi/4; big = k % 2 == 0
        star_point(C, a, 0.235, 0.66 if big else 0.52, 0.085 if big else 0.06, 0.014, 0.032, 0.046 if big else 0.040)
    for k in range(8):  # long slim interstitial points reaching the rim
        star_point(C, k*math.pi/4 + math.pi/8, 0.30, 0.88, 0.04, 0.014, 0.031, 0.039)
    for k in range(16):
        star_point(C, k*math.pi/8 + math.pi/16, 0.58, 0.72, 0.022, 0.014, 0.030, 0.035)
    # bronze compass collar around the anvil + ochre sandstone bezel band
    ring_pts = [(math.cos(a)*0.25, math.sin(a)*0.25, 0.034) for a in [i*2*math.pi/48 for i in range(49)]]
    tube(Br, ring_pts, 0.014, 6)
    rp = [(math.cos(a)*0.405, math.sin(a)*0.405, 0.024) for a in [i*2*math.pi/64 for i in range(65)]]
    tube(S, rp, 0.022, 6)
    for k in range(16):
        a = k*math.pi/8; r = 0.79 if k % 2 == 0 else 0.0
        if r: cyl(Br, (math.cos(a)*r, math.sin(a)*r, 0.031), 0.018, 0.022, 8)
    return finish(Bs, 'Medallion_Compass', root)

def do_signpost(root):
    Bs = batches('Craft_BronzeAged', 'Craft_SandstoneOchre', 'Craft_ClothTeal', 'Craft_ClothIndigo')
    Br, S, T, I = (Bs[n] for n in Bs)
    # sandstone chamfered collar where post meets base (post +-0.07, base top 0.16)
    vs = []; h0, h1 = 0.15, 0.26
    for z, r in ((h0, 0.135), (h0+0.05, 0.135), (h1, 0.085)):
        for x, y in ((-r, -r), (r, -r), (r, r), (-r, r)): vs.append((x, y, z))
    f = [(0, 3, 2, 1)]
    for l in range(2):
        for k in range(4): a = l*4+k; b = l*4+(k+1) % 4; f.append((a, b, b+4, a+4))
    f.append((8, 9, 10, 11)); S.add(vs, f)
    # bronze ferrules + corner straps
    for z in (0.27, 1.80):
        box(Br, (0, 0, z), (0.152, 0.152, 0.03))
    for k in range(4):
        a = k*math.pi/2 + math.pi/4; c, s = math.cos(a)*0.1, math.sin(a)*0.1
        box(Br, (c, s, 0.205), (0.02, 0.02, 0.09), a)
    # teal cloth wrap + indigo cord spiral at grip height (clear of board x>=0.07, z1.14+)
    box(T, (0, 0, 0.82), (0.156, 0.156, 0.16))
    pts = [(math.cos(t)*0.085, math.sin(t)*0.085, 0.74 + 0.16*t/(6*math.pi)) for t in [i*6*math.pi/60 for i in range(61)]]
    tube(I, pts, 0.0065, 4)
    for z, a in ((0.745, 0.0), (0.895, 0.0)):
        box(I, (0, 0, z), (0.162, 0.162, 0.012))
    # copper-leaf? no: bronze acorn top ring under finial (finial z 1.89)
    cyl(Br, (0, 0, 1.885), 0.085, 0.02, 12)
    return finish(Bs, 'Sign_Craft', root)

def do_yard(root):
    Bs = batches('Craft_BronzeAged', 'Craft_CopperWorn', 'Craft_SandstoneOchre', 'Craft_ClothTeal', 'Craft_ClothIndigo')
    Br, C, S, T, I = (Bs[n] for n in Bs)
    # barrel (centre -0.62,0, r~0.3): bronze spigot on the -Y face toward spawn? keep +x side away from path: use -x
    bx = -0.62
    tube(Br, [(bx-0.28, 0, 0.2), (bx-0.36, 0, 0.2), (bx-0.38, 0, 0.18), (bx-0.38, 0, 0.15)], 0.016, 8)
    cyl(Br, (bx-0.30, 0, 0.2), 0.03, 0.03, 10, 'X')
    tube(C, [(bx-0.345, 0, 0.215), (bx-0.345, 0, 0.25)], 0.006, 6)
    box(C, (bx-0.345, 0, 0.255), (0.012, 0.05, 0.01))
    # copper rivets on hoops
    for zh in (0.12, 0.64):
        for k in range(14):
            a = 2*math.pi*k/14 + 0.22
            cyl(C, (bx + math.cos(a)*0.302, math.sin(a)*0.302, zh), 0.009, 0.01, 6, 'Z')
    # lid handle: bronze bar on lid (lid top 0.75)
    for yy in (-0.07, 0.07): box(Br, (bx, yy, 0.765), (0.03, 0.02, 0.035))
    tube(Br, [(bx, -0.07, 0.785), (bx, 0, 0.792), (bx, 0.07, 0.785)], 0.009, 6)
    # teal cloth rag draped over bench end (bench top x<=0.9, z0.43-0.5, y 0.01-0.35)
    vs = []; f = []; ys = [0.06 + i*0.05 for i in range(5)]
    prof = [(0.80, 0.505), (0.86, 0.507), (0.905, 0.495), (0.912, 0.45), (0.912, 0.40), (0.905, 0.34)]
    for j, y in enumerate(ys):
        for i, (x, z) in enumerate(prof):
            wob = 0.004*math.sin(j*2.1 + i)
            vs.append((x + (wob if i > 2 else 0), y, z + (wob if i <= 2 else 0) - (0.02*(j % 2) if i == len(prof)-1 else 0)))
    np_ = len(prof)
    for j in range(len(ys)-1):
        for i in range(np_-1):
            a = j*np_+i; f.append((a, a+1, a+np_+1, a+np_))
    n0 = len(vs)  # give thickness
    for v in list(vs): vs.append((v[0]-0.006 if v[0] > 0.9 else v[0], v[1], v[2]-0.006 if v[0] <= 0.9 else v[2]))
    for j in range(len(ys)-1):
        for i in range(np_-1):
            a = n0 + j*np_+i; f.append((a, a+np_, a+np_+1, a+1))
    T.add(vs, f)
    # indigo cord wound on the bench end strap
    pts = [(0.79 + 0.02*math.cos(t), 0.04 + 0.27*t/(8*math.pi), 0.465 + 0.03*math.sin(t)) for t in [i*8*math.pi/64 for i in range(65)]]
    # (kept off: overlaps rag) -> wind cord around target stand instead
    pts = [(0.70 + 0.04*math.cos(t), -0.10 + 0.04*math.sin(t), 0.06 + 0.10*t/(6*math.pi)) for t in [i*6*math.pi/54 for i in range(55)]]
    tube(I, pts, 0.006, 4)
    # target stand bronze foot shoes
    box(Br, (0.70, -0.10, 0.025), (0.09, 0.32, 0.05))
    # ochre sandstone whetstones stacked beneath the bench (between legs, x0.1-0.6)
    box(S, (0.33, 0.18, 0.04), (0.26, 0.11, 0.08), 0.05)
    box(S, (0.36, 0.17, 0.11), (0.18, 0.08, 0.06), -0.12)
    cyl(S, (0.12, 0.2, 0.06), 0.06, 0.12, 14, 'Z')
    return finish(Bs, 'Yard_Craft', root)

def do_lamp(root):
    Bs = batches('Craft_CopperWorn', 'Craft_BronzeAged')
    C, Br = Bs['Craft_CopperWorn'], Bs['Craft_BronzeAged']
    # cutwork gallery crown under the cap (cap z -0.18..-0.12 r .09; cage top -0.2 r .1)
    R = 0.101; n = 12
    ring = [(math.cos(a)*R, math.sin(a)*R, -0.205) for a in [i*2*math.pi/48 for i in range(49)]]
    tube(C, ring, 0.006, 4)
    ring2 = [(math.cos(a)*R, math.sin(a)*R, -0.465) for a in [i*2*math.pi/48 for i in range(49)]]
    tube(C, ring2, 0.006, 4)
    for k in range(n):
        a = 2*math.pi*k/n; c, s = math.cos(a), math.sin(a)
        def P(rr, z, da=0.0): return (math.cos(a+da)*rr, math.sin(a+da)*rr, z)
        # pointed gothic arch tracery panel on cage face, from bottom ring to top ring
        da = math.pi/n*0.82
        lf = [P(R+0.003, -0.462, -da), P(R+0.003, -0.30, -da), P(R+0.004, -0.255, -da*0.45), P(R+0.004, -0.235, 0)]
        rt = [P(R+0.003, -0.462, da), P(R+0.003, -0.30, da), P(R+0.004, -0.255, da*0.45), P(R+0.004, -0.235, 0)]
        tube(C, lf, 0.0032, 4); tube(C, rt, 0.0032, 4)
        # quatrefoil scroll pair inside each arch
        q = [P(R+0.004, -0.33 + 0.022*math.sin(t), da*0.5*math.cos(t)) for t in [i*2*math.pi/12 for i in range(13)]]
        tube(C, q, 0.0025, 3)
        tube(C, [P(R+0.003, -0.462, 0), P(R+0.004, -0.352, 0)], 0.0025, 3)
        tube(C, [P(R+0.004, -0.308, 0), P(R+0.004, -0.235, 0)], 0.0025, 3)
        # crown fleur tabs rising around cap
        leaf(Br, P(0.094, -0.205), Vector((0, 0, 1)) + Vector((c, s, 0))*0.25, Vector((c, s, 0)), 0.045, 0.026)
        # pendant drops below bottom ring
        tube(Br, [P(R, -0.468), P(R*0.98, -0.49), P(R*0.95, -0.505)], 0.005, 5, taper=[1, 1.4, 0.3])
    return finish(Bs, 'Lamp_Cutwork', root)

def do_bench(root):
    Bs = batches('Craft_BronzeAged', 'Craft_CopperWorn', 'Craft_ClothIndigo')
    Br, C, I = Bs['Craft_BronzeAged'], Bs['Craft_CopperWorn'], Bs['Craft_ClothIndigo']
    top, _ = ray((0, -0.315, 2.0), (0, 0, -1)); seat = top.z if top else 0.45
    fr, _ = ray((0, -2.0, seat - 0.03), (0, 1, 0)); fy = fr.y if fr else -0.4
    # under-seat probes to find the apron space and legs
    xs = [-0.6 + 1.2*i/40 for i in range(41)]
    zt, zb = seat - 0.067, seat - 0.188
    y0 = fy + 0.035; t = 0.022
    # leg positions: front ray at mid apron height hits legs closer than y0
    legx = []
    for x in [i*0.01 for i in range(-76, 77)]:
        h, _ = ray((x, -2.0, (zt+zb)/2), (0, 1, 0))
        if h and h.y < y0 - 0.005: legx.append(x)
    inner = [x for x in legx if abs(x) > 0.2]
    xl = max([x for x in inner if x < 0] or [-0.62]) + 0.005
    xr = min([x for x in inner if x > 0] or [0.62]) - 0.005
    xs = [xl + (xr-xl)*i/48 for i in range(49)]
    vs = []; f = []
    for x in xs:
        u = (x - xl)/(xr - xl)
        sc = abs(math.sin(u*math.pi*5))  # five scallops with a dropped centre ogee
        bot = zb + 0.05*(1 - sc**0.6) - 0.03*math.exp(-((u-0.5)/0.06)**2)
        for y in (y0, y0+t): vs += [(x, y, bot), (x, y, zt)]
    m = len(xs)
    for i in range(m-1):
        a = i*4; b = a+4
        f += [(a, b, b+1, a+1), (a+2, a+3, b+3, b+2), (a+1, b+1, b+3, a+3), (a, a+2, b+2, b)]
    f += [(0, 1, 3, 2), ((m-1)*4, (m-1)*4+2, (m-1)*4+3, (m-1)*4+1)]
    Br_ap = Batch(); Br_ap.add(vs, f)
    # carved apron is oak-toned bronze? use bronze-aged fretted apron so original oak UVs untouched
    Br.add(Br_ap.v, Br_ap.f)
    # through-tenon pegs + dovetail keys at apron ends, copper rosette at centre
    for x in (xl + 0.03, xr - 0.03):
        for z in (zt - 0.025, zb + 0.06):
            cyl(C, (x, y0 - 0.006, z), 0.011, 0.016, 8, 'Y')
    for k in range(10):
        a = k*math.pi/5
        leaf(C, (0, y0 - 0.004, (zt+zb)/2 - 0.005), Vector((math.cos(a), 0, math.sin(a))), Vector((0, -1, 0)), 0.038, 0.02)
    cyl(Br, (0, y0 - 0.008, (zt+zb)/2 - 0.005), 0.013, 0.012, 10, 'Y')
    # indigo seat runner cushion strip (folded cloth) along the seat
    box(I, (0, (fy + 0.15), seat + 0.012), (0.9, 0.2, 0.024))
    for xx in (-0.45, 0.45): cyl(I, (xx, fy + 0.15, seat + 0.012), 0.016, 0.205, 8, 'Y')
    return finish(Bs, 'Bench_Joinery', root)

def do_cradle(root):
    Bs = batches('Craft_ClothTeal', 'Craft_ClothIndigo', 'Craft_BronzeAged', 'Craft_CopperWorn')
    T, I, Br, C = (Bs[n] for n in Bs)
    xs = [-0.365 + 0.73*i/36 for i in range(37)]; ys = [-0.13 + 0.26*j/6 for j in range(7)]
    H = [[None]*len(ys) for _ in xs]
    for i, x in enumerate(xs):
        for j, y in enumerate(ys):
            h, _ = ray((x, y, 2.0), (0, 0, -1))
            if h and h.z > 0.78: H[i][j] = h.z
    runs = []; cur = []
    for i in range(len(xs)):
        if all(v is not None for v in H[i]): cur.append(i)
        else:
            if len(cur) >= 3: runs.append(cur)
            cur = []
    if len(cur) >= 3: runs.append(cur)
    for run in runs:
        vs = []; f = []; nj = len(ys)
        for ii, i in enumerate(run):
            for j in range(nj):
                u = ii/(len(run)-1); v = j/(nj-1)
                puff = 0.009*math.sin(math.pi*u)**0.5*math.sin(math.pi*v)**0.7 + 0.005
                tuft = -0.003 if (ii % 4 == 2 and j in (2, 4)) else 0
                vs.append((xs[i], ys[j], H[i][j] + puff + tuft))
        for ii in range(len(run)-1):
            for j in range(nj-1):
                a = ii*nj+j; f.append((a, a+nj, a+nj+1, a+1))
        n0 = len(vs)  # skirt edges down into the wood (closed rim, hidden bottom)
        for ii, i in enumerate(run):
            for j in (0, nj-1): vs.append((xs[i], ys[j], H[i][j] - 0.01))
        for ii in range(len(run)-1):
            a0, a1 = ii*nj, (ii+1)*nj; b0, b1 = n0+ii*2, n0+(ii+1)*2
            f.append((a0, b0, b1, a1))
            f.append((a0+nj-1, a1+nj-1, b1+1, b0+1))
        T.add(vs, f)
        for ii, i in enumerate(run):  # bronze tuft buttons
            if ii % 4 == 2:
                for j in (2, 4):
                    p = vs[ii*nj+j]; cyl(Br, (p[0], p[1], p[2] + 0.002), 0.008, 0.008, 8)
        for j in (0, nj-1):  # indigo piping along both long edges
            tube(I, [(xs[i], ys[j], H[i][j] + 0.006) for i in run], 0.007, 5)
    # copper corner caps on the cradle top corners (body x+-0.79, y -0.38..0.36)
    for x in (-0.765, 0.765):
        for y in (-0.355, 0.335):
            h, _ = ray((x, y, 2.0), (0, 0, -1))
            if h: box(C, (x, y, h.z + 0.006), (0.05, 0.05, 0.016))
    return finish(Bs, 'Cradle_Upholstery', root, recalc=False)

def do_dummy(root):
    Bs = batches('Craft_ClothTeal', 'Craft_ClothIndigo', 'Craft_BronzeAged', 'Craft_SandstoneOchre')
    T, I, Br, S = (Bs[n] for n in Bs)
    for sx in (-1, 1):  # quilted shoulder pauldron draped from shoulder top
        # The highest ray at x=.12 hits the dummy's head. Fit the padding
        # to the straw shoulder bundle and the narrower crosspiece instead.
        cx, cz, R = sx*0.208, 1.47, 0.168
        vs = []; f = []; na, nb = 10, 6
        for i in range(na+1):
            a = -math.pi/2 + math.pi*i/na  # around Y (front-back)
            for j in range(nb+1):
                b = (math.pi*0.08) + (math.pi*0.42)*j/nb
                rr = R + (0.012 if j % 2 == 0 else 0.0)
                vs.append((cx + sx*math.cos(b)*rr*0.95, math.sin(a)*rr*0.75, cz + math.sin(b)*rr*math.cos(a)))
        for i in range(na):
            for j in range(nb):
                a = i*(nb+1)+j; f.append((a, a+nb+1, a+nb+2, a+1) if sx > 0 else (a, a+1, a+nb+2, a+nb+1))
        T.add(vs, f)
        vs2 = [(v[0] - sx*0.01, v[1]*0.97, v[2] - 0.008) for v in vs]  # inner skin for thickness
        T.add(vs2, [tuple(reversed(ff)) for ff in [(a, a+nb+1, a+nb+2, a+1) if sx > 0 else (a, a+1, a+nb+2, a+nb+1) for a in [i*(nb+1)+j for i in range(na) for j in range(nb)]]])
        # bronze rivets along the pauldron edge
        for i in range(1, na, 2):
            v = Vector(vs[i*(nb+1)+nb]); cyl(Br, v, 0.009, 0.012, 6, 'X')
        # indigo strap trim
        tube(I, [vs[i*(nb+1)] for i in range(na+1)], 0.008, 5)
    # stitched cloth patches on back (+Y) and canvas sides of torso
    for (px, pz, col, w, hgt) in ((0.08, 1.30, I, 0.16, 0.13), (-0.1, 1.0, T, 0.13, 0.11), (0.06, 0.82, S, 0.1, 0.1)):
        grid = []
        for i in range(4):
            row = []
            for j in range(4):
                x = px - w/2 + w*i/3; z = pz - hgt/2 + hgt*j/3
                h, nrm = ray((x, 2.0, z), (0, -1, 0))
                row.append((h + nrm*0.006) if h else None)
            grid.append(row)
        if any(p is None for r in grid for p in r): continue
        vs = [tuple(p) for r in grid for p in r]; f = []
        for i in range(3):
            for j in range(3):
                a = i*4+j; f.append((a, a+1, a+5, a+4))
        n0 = len(vs); vs += [(v[0], v[1] - 0.008, v[2]) for v in vs[:n0]]
        for i in range(3):
            for j in range(3):
                a = n0+i*4+j; f.append((a, a+4, a+5, a+1))
        col.add(vs, f)
        for i in range(4):  # cross stitches in bronze thread
            p = Vector(grid[i][0]); q = Vector(grid[i][3])
            tube(Br, [p + Vector((0, 0.002, -0.004)), p + Vector((0, 0.002, 0.012))], 0.0025, 3)
            tube(Br, [q + Vector((0, 0.002, 0.004)), q + Vector((0, 0.002, -0.012))], 0.0025, 3)
    return finish(Bs, 'Dummy_Patches', root, recalc=False)

JOBS = [('garden_wall', do_garden_wall), ('medallion', do_medallion), ('signpost', do_signpost),
        ('yard_dressing', do_yard), ('armory_lamp', do_lamp), ('bench', do_bench),
        ('cradle', do_cradle), ('dummy', do_dummy)]

def tris(objs):
    return sum(len(p.vertices) - 2 for o in objs for p in o.data.polygons)

for name, fn in JOBS:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(SRC, name + '.glb'))
    roots = [o for o in bpy.data.objects if o.parent is None and o.type == 'EMPTY']
    root = roots[0] if roots else None
    bpy.context.view_layer.update()
    made = fn(root)
    print(f'CRAFT {name}: +{len(made)} meshes, +{tris(made)} tris, mats={[o.data.materials[0].name for o in made]}')
    bpy.ops.export_scene.gltf(filepath=os.path.join(DST, name + '.glb'), export_format='GLB')
print('CRAFT DONE')
