# Brann groom: hair, beard, plaits, moustache, brows and goggles as designed lock-cluster geometry.
# Imported by build_brann.py. Every root is placed by ray-casting the real (MakeHuman) head skin, so
# nothing depends on hard-coded depth. A lock is a flattened, tapered tube with longitudinal ridges on
# its outer face and UVs that run along its length (u across, v along), so the strand texture follows it.
import math, bmesh, numpy as np
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree

G = {}            # builder globals (bvh_body, B, SK, MZ, TX ...)
HC = V((0, 0.012, 1.700))   # skull centre used for radial scalp casts
def init(g): G.update(g)

# ------------------------------------------------------------------ surface sampling
def cast(o, d):
    h = G['bvh_body'].ray_cast(o, d, 1.0)
    return (h[0], h[1]) if h[0] else (None, None)
def scalp(az, el, c=HC):
    """Skin point + normal in direction (az from front -Y toward +X, el up), cast inward from outside."""
    a, e = math.radians(az), math.radians(el)
    d = V((math.sin(a)*math.cos(e), -math.cos(a)*math.cos(e), math.sin(e)))
    p, n = cast(c + d*0.35, -d)
    return (p, n) if p else (c + d*0.1, d)
def facept(x, z):
    """Front skin point + normal (ray along +Y), the same surface the builder's front(x,z) samples."""
    p, n = cast(V((x, -1.0, z)), V((0, 1, 0)))
    return (p, n) if p else (V((x, -0.1, z)), V((0, -1, 0)))
def push_out(p, n, clear):
    """Keep p at least `clear` outside the skin (nearest-point test), moving along n."""
    q = G['bvh_body'].find_nearest(p)
    if q[0] is None: return p
    d = (p - q[0]).dot(q[1])
    return p + n*(clear - d) if d < clear else p

# ------------------------------------------------------------------ the lock primitive
def lock(bm, pts, nrm, wid, thk, ridges=3, ridge=0.35, M=10, on_vert=None, mat=0, uvs=None, v0=0.0, cap_root=True):
    """Flattened tapered tube along pts. nrm = outward normals, wid/thk half extents per point.
    The outer face (+n) carries `ridges` longitudinal ridges; the inner face is flat against the skin."""
    rings = []; L = 0.0; vv = [v0]
    for i in range(1, len(pts)): L += (pts[i]-pts[i-1]).length; vv.append(v0 + L*12)
    for i, p in enumerate(pts):
        tg = (pts[min(i+1, len(pts)-1)] - pts[max(i-1, 0)]).normalized()
        n = (nrm[i] - tg*nrm[i].dot(tg)).normalized(); s = n.cross(tg).normalized(); ring = []
        for j in range(M):
            a = 2*math.pi*j/M; u = math.cos(a); up = math.sin(a)
            h = thk[i]*up
            if up > 0: h *= 1 + ridge*math.cos(u*math.pi*ridges)          # ridged outer face
            else: h *= 0.45                                                # flattened under-side
            v = bm.verts.new(p + s*(u*wid[i]) + n*h)
            if on_vert: on_vert(v, i/(len(pts)-1))
            ring.append((v, (j/M, vv[i])))
        rings.append(ring)
    fs = []
    for i in range(len(rings)-1):
        for j in range(M):
            a, b = rings[i][j], rings[i][(j+1) % M]; c, d = rings[i+1][(j+1) % M], rings[i+1][j]
            f = bm.faces.new((a[0], b[0], c[0], d[0])); fs.append((f, (a[1], (a[1][0] + 1.0/M, a[1][1]), (c[1][0] if (j+1) % M else 1.0, c[1][1]), d[1])))
    tip = bm.verts.new(pts[-1] + (pts[-1]-pts[-2]).normalized()*wid[-1]*1.5)
    if on_vert: on_vert(tip, 1.0)
    for j in range(M):
        a, b = rings[-1][j], rings[-1][(j+1) % M]
        fs.append((bm.faces.new((a[0], b[0], tip)), (a[1], (a[1][0]+1.0/M, a[1][1]), (a[1][0], vv[-1]+0.2))))
    if cap_root: fs.append((bm.faces.new([r[0] for r in rings[0]][::-1]), tuple(r[1] for r in rings[0][::-1])))
    uvl = bm.loops.layers.uv.verify()
    for f, uv in fs:
        f.material_index = mat
        for l, t in zip(f.loops, uv): l[uvl].uv = t
    return [f for f, _ in fs]

def taper(n, w0, w1, p=1.0, root=0.6):
    """Width profile: swells from the root (rooted, not a cut tube) then tapers to the tip."""
    out = []
    for i in range(n):
        t = i/(n-1); out.append((w0 + (w1-w0)*t**p)*min(1.0, root + (1-root)*t*6))
    return out

def bez(a, b, c, t): return a*(1-t)**2 + b*2*t*(1-t) + c*t*t

# ------------------------------------------------------------------ scalp hair
def _scalp_lock(bm, path, layer, w0, w1, lift=0.0, n=14, ridges=3, on_vert=None):
    pts, nrm = [], []
    for i in range(n):
        t = i/(n-1); az, el = path(t); p, nn = scalp(az, el)
        off = 0.0016 + layer*0.0026 + lift*math.sin(math.pi*min(1.0, t*1.3))   # swept volume over the crown
        pts.append(p + nn*off); nrm.append(nn)
    thk = [0.0016 + 0.0024*(1-t)*min(1, t*8 + 0.3) for t in (i/(n-1) for i in range(n))]
    return lock(bm, pts, nrm, taper(n, w0, w1), thk, ridges=ridges, on_vert=on_vert, M=8, v0=layer*0.37 + w0*40)

def hair_bm(rng):
    bm = bmesh.new()
    # crown: three overlapping layers combed back from a shaped hairline, fanning slightly at the back
    for layer in range(3):
        cnt = 13 - layer*2
        for i in range(cnt):
            s = -1 + 2*(i + 0.5*(layer % 2))/cnt; az0 = s*62
            el0 = 47 + 9*abs(s)**1.5 - layer*1.5 + rng.uniform(-1.5, 1.5)            # widow's-peak hairline, receded temples
            span = 150 - 25*abs(s) + rng.uniform(-8, 8)
            def path(t, az0=az0, el0=el0, span=span, s=s):
                # great-circle-ish sweep over the top: elevation climbs past the pole then descends behind
                ang = el0 + span*t; az = az0*(1 + 0.6*t)
                return (180 - az, 180 - ang) if ang > 90 else (az, ang)   # past the pole: same x side, behind
            _scalp_lock(bm, path, layer, 0.0125 - layer*0.0012, 0.0035, lift=0.006*(2-layer)*(1-abs(s)*0.5))
    # temples: locks swept back and down over the ears from the temple point
    for k in (1, -1):
        for j in range(5):
            el0 = 38 - j*6; az0 = 66 + j*3
            path = lambda t, el0=el0, az0=az0: (k*(az0 + 85*t), el0 - 14*t*t - 4*t)
            _scalp_lock(bm, path, j % 2, 0.011, 0.004, lift=0.002, n=12)
        # back/nape: locks fall down the occiput
        for j in range(5):
            az0 = 110 + j*15
            path = lambda t, az0=az0: (k*(az0 + 6*t), 70 - 92*t)
            _scalp_lock(bm, path, j % 2, 0.014, 0.005, n=12)
        # sideburn: rooted at the temple, flowing down the cheek into the beard line
        path = lambda t: (k*(80 - 8*t), 28 - 48*t)
        _scalp_lock(bm, path, 0, 0.011, 0.008, n=10)
    return bm

# ------------------------------------------------------------------ beard + plaits
def plait_axis(k):
    B = G['B']; s = 'L' if k > 0 else 'R'
    surface,normal=beard_surface(0.56*k,0.94)
    a=surface-normal*0.005; b = V(B['Braid'+s+'2'][1]) + V((0.0, -0.016, 0.0))
    full = (b - a).length; L = full - (0.045 if k > 0 else 0.035)
    return a, (b - a).normalized(), L

def beard_bm(bm, rng, bands):
    for k in (1,-1):
        a, ax, L = plait_axis(k)
        # Fine swept locks follow the same full jaw surface as the undercoat.
        # Shorter overlapping groups turn into the plaits, leaving the lips free.
        for i in range(22):
            u = k*(0.02+0.96*i/21)
            lo = rng.uniform(0.0,0.09)
            hi = rng.uniform(0.73,1.0)
            phase = rng.uniform(0,math.tau)
            pts, normals, widths, depths = [], [], [], []
            for step in range(12):
                f=step/11
                t=lo+(hi-lo)*f
                drift=u+0.040*math.sin(math.pi*t)*math.sin(phase+3*t)
                p,n=beard_surface(drift,t)
                fullness=math.sin(math.pi*f)**0.65
                pts.append(p+n*(0.0004+0.0008*fullness))
                normals.append(n)
                widths.append(0.0005+0.0043*fullness)
                depths.append(0.0004+0.0018*fullness)
            lock(bm,pts,normals,widths,depths,M=8,ridges=2,ridge=0.18,v0=phase)
        # 3-strand plait, shortened, with a bound tapered end
        r0 = 0.0145; ns = 26; side = V((1, 0, 0)); fwd = ax.cross(side).normalized()
        for st in range(3):
            pts, nrm = [], []
            for j in range(ns):
                t = j/ns*0.80; ph = 2*math.pi*(t*L/0.024) + st*2*math.pi/3; r = r0*(1 - 0.35*t)
                c = a + ax*(t*L); off = side*math.sin(ph)*r*0.55 + fwd*math.sin(2*ph)*r*0.22
                pts.append(c + off); nrm.append((off + fwd*0.002).normalized() if off.length > 1e-6 else fwd)
            lock(bm, pts, nrm, [r*0.52*(1 - 0.3*j/ns) for j in range(ns)], [r*0.42*(1 - 0.3*j/ns) for j in range(ns)], ridges=2, ridge=0.25, M=10)
        # binding + tuft: copper band at 80 %, tapering tufts below it
        cb = a + ax*(0.80*L); rb = r0*(1 - 0.35*0.8)*0.78
        bands.append((cb, ax, rb)); bands.append((a + ax*(0.42*L), ax, r0*(1 - 0.35*0.42)*0.82))
        for tf in range(5):
            ang = tf*2*math.pi/5; d = side*math.cos(ang) + fwd*math.sin(ang)
            q0 = cb - ax*0.004 + d*rb*0.35; q2 = a + ax*L + d*0.0035
            pts = [bez(q0, cb + ax*0.008 + d*rb*0.55, q2, j/7) for j in range(8)]
            lock(bm, pts, [d]*8, taper(8, 0.0042, 0.0012, root=1.0), [0.0018*(1 - 0.6*j/7) for j in range(8)], ridges=2, v0=tf*0.2)
    # centre lock mass between the plaits (tapered, shorter than the plaits)
    for i, x in enumerate((-0.012, 0.0, 0.012)):
        p0, n0 = facept(x, 1.575); tgt = V((x*0.6, -0.128, 1.468 + 0.006*abs(i-1)))
        mid = V((x, p0.y - 0.03, 1.53)); n = 12; pts, nrm = [], []
        for j in range(n):
            t = j/(n-1); q = bez(p0, mid, tgt, t); nn = V((x*4, -1, -0.2*t)).normalized()
            pts.append(push_out(q + nn*0.002, nn, 0.004 + 0.012*math.sin(math.pi*t))); nrm.append(nn)
        lock(bm, pts, nrm, taper(n, 0.014, 0.004), [0.0045*(1 - 0.6*j/(n-1)) for j in range(n)], ridges=3)

def beard_surface(u,t):
    """Exterior of the paired, full chin fans before the braids are tied."""
    a=min(1,abs(u)); k=1 if u>=0 else -1
    root_x=0.085*u
    root_z=1.591+0.065*a**1.65
    root,_=facept(root_x,root_z)
    # A rounded fork gathers towards the two ties while the sides sweep
    # back to the jaw. This also gives the beard volume from a profile view.
    tip=V((0.061*u,-0.133+0.067*a**2,1.454+0.083*a**2.2+0.029*math.exp(-(a/0.20)**2)))
    mid=V((0.113*u,-0.178+0.111*a**2,(root_z+tip.z)/2+0.003))
    pos=bez(root,mid,tip,t)
    n=V((u*0.92,-(1-0.64*a*a),-0.14*t)).normalized()
    relief=0.0011*math.sin(math.pi*t)*(1+math.cos(48*u+1.6*t))
    return pos+n*(0.0012+relief),n

def undercoat(bm):
    """Continuous hair mass beneath the combed locks, close to the skin at the hairline."""
    uv = bm.loops.layers.uv.verify()
    def surface(rows, closed):
        count=len(rows[0])
        for j in range(len(rows)-1):
            for i in range(count if closed else count-1):
                ni=(i+1)%count
                f=bm.faces.new((rows[j][i],rows[j][ni],rows[j+1][ni],rows[j+1][i]))
                f.smooth=True
                for loop,co in zip(f.loops,((i/count,j/len(rows)),((i+1)/count,j/len(rows)),
                    ((i+1)/count,(j+1)/len(rows)),(i/count,(j+1)/len(rows)))):
                    loop[uv].uv=co
    rows=[]
    for j in range(16):
        t=j/15;row=[]
        for i in range(72):
            az=-180+i*5
            line=np.interp(abs(az),[0,27,52,66,78,96,115,145,180],[37,40,44,27,3,10,-15,-26,-28])
            e=line+(89.6-line)*t
            p,n=scalp(az,e)
            wave=0.6+0.4*math.cos(math.radians(az)*24+t*1.4)
            h=0.0007+0.004*min(1,t*12)+0.0025*wave*math.sin(math.pi*t)
            row.append(bm.verts.new(p+n*h))
        rows.append(row)
    surface(rows,True)
    bm.faces.new(rows[-1])
    # The beard grows out of the cheek and chin as one mass. Individual locks
    # and woven plaits layer over it. The trimmed top leaves the mouth corners free.
    rows=[]
    underside=[]
    for j in range(17):
        t=j/16
        outer=[]; inner=[]
        for i in range(61):
            u=-1+2*i/60
            p,n=beard_surface(u,t)
            outer.append(bm.verts.new(p))
            depth=0.002+0.026*(1-u*u)*math.sin(t*math.pi/2)
            inner.append(bm.verts.new(p-n*depth))
        rows.append(outer)
        underside.append(inner)
    surface(rows[::-1],False)
    surface(underside,False)
    for outer,inner in ((rows[-1],underside[-1]),(underside[0],rows[0]),
                        ([r[0] for r in rows],[r[0] for r in underside]),
                        ([r[-1] for r in underside],[r[-1] for r in rows])):
        surface([outer,inner],False)



def build_hair(seed=7):
    """Scalp hair, beard and plaits as one bmesh; returns (bm, bands) with bands = [(centre, axis, radius)]."""
    rng = np.random.default_rng(seed); bm = hair_bm(rng); bands = []
    beard_bm(bm, rng, bands)
    undercoat(bm)
    bm.normal_update(); return bm, bands

def hair_bvh(bm): return BVHTree.FromBMesh(bm)

# ------------------------------------------------------------------ moustache (into the face bmesh, role 'mu')
def moustache(fb, ROLE, mat):
    made = []
    def rec(v, t): ROLE[v] = ('mu', None); made.append(v)
    for k in (1, -1):
        for layer in range(3):
            pts=[]; norms=[]; widths=[]; thickness=[]
            for j in range(18):
                t=j/17
                x=k*(0.0012+0.051*t)
                z=G['MZ']+0.0125+0.0029*math.sin(math.pi*t)-0.021*t*t+0.0017*layer*(1-t)
                y=G['SK'](x,z)
                n=V((0.4*k*t,-1,0.08)).normalized()
                fullness=(math.sin(math.pi*t)**0.65)
                pts.append(V((x,y,z))+n*(0.0018+0.0027*fullness+0.0003*layer))
                norms.append(n)
                widths.append(0.0007+(0.0055-0.001*layer)*fullness)
                thickness.append(0.0006+0.0024*fullness)
            lock(fb,pts,norms,widths,thickness,ridges=2,ridge=0.18,M=8,on_vert=rec,mat=mat)
    for v in made: ROLE[v] = ('mu', v.co.copy())
    return made

# ------------------------------------------------------------------ eyebrows (into the face bmesh, BrowLift data)
def brows(fb, brow, mat, rng):
    for k in (1, -1):
        asym = 1.0 if k > 0 else 0.8
        def zline(t): return 1.7075 + 0.0105*asym*math.sin(math.pi*min(1, t*1.2)) - 0.006*t - (0 if k > 0 else 0.0012)
        # A single structured brow with an arched body and a feathered tip.
        # Its few relief locks share the same expressive shape key as the skin.
        specs=[(0.0,1.0,0.0,0.001,0,0.0044)]
        for i in range(7):
            specs.append((0.02+i*0.11,0.20+i*0.12,-0.0008,0.002,0,0.0012))
        for t0, t1, dz, rise, _, w0 in specs:
            n = 8; pts, nrm, ts = [], [], []
            for j in range(n):
                u = j/(n-1); t = t0 + (min(t1, 1.0) - t0)*u
                x = 0.019 + 0.053*t; z = zline(t) + dz + rise*u*(1 - t)
                p, nn = facept(k*x, z); pts.append(p + nn*0.0011); nrm.append(nn); ts.append(t)
            lock(fb, pts, nrm, taper(n, w0, 0.00035, root=0.18), [0.0007 + 0.0005*(1 - j/(n-1)) for j in range(n)],
                 ridges=2, ridge=0.5, M=8, on_vert=lambda v, u, ts=ts, n=n: brow.__setitem__(v, (k, ts[min(n-1, int(u*(n-1)+0.5))]*4)), mat=mat)

# ------------------------------------------------------------------ goggles (into the gear bmesh)
def _tube(bm, c, ax, r0, r1, l, seg=28):
    ax = ax.normalized(); s = ax.orthogonal().normalized(); u = ax.cross(s)
    ra = [bm.verts.new(c + (s*math.cos(2*math.pi*i/seg) + u*math.sin(2*math.pi*i/seg))*r0) for i in range(seg)]
    rb = [bm.verts.new(c + ax*l + (s*math.cos(2*math.pi*i/seg) + u*math.sin(2*math.pi*i/seg))*r1) for i in range(seg)]
    return [bm.faces.new((ra[i], ra[(i+1) % seg], rb[(i+1) % seg], rb[i])) for i in range(seg)], ra, rb

def goggles(gear, tag, torus, box, cyl, hbvh):
    def outer(p, n):          # first hit from outside on hair or skin
        best = None
        for bv in (G['bvh_body'], hbvh):
            h = bv.ray_cast(p + n*0.2, -n, 0.4)
            if h[0] and (best is None or (h[0] - (p + n*0.2)).length < (best[0] - (p + n*0.2)).length): best = h
        return best if best else (p, n)
    cups = []; lugs = []
    for k in (1, -1):
        sp, sn = facept(0.041*k, 1.748)
        ax = (sn + V((0.12*k, 0, 0.42))).normalized()           # pushed up on the forehead, lenses look forward-up
        base = sp + sn*0.0015; cups.append((base, ax))
        R = 0.0225
        fs, _, _ = _tube(gear, base, ax, R*0.92, R, 0.019); tag(fs, 'copper')            # brass cup wall
        tag(torus(gear, base + ax*0.019, ax, R - 0.0005, 0.0034, seg=28, rs=8), 'copper')  # rolled front rim
        fs, _, _ = _tube(gear, base + ax*0.019, -ax, R - 0.003, R - 0.004, 0.0065); tag(fs, 'copper')   # recess wall
        tag(torus(gear, base + ax*0.0128, ax, R - 0.0045, 0.0013, seg=28, rs=6), 'copper')  # lens retaining ring
        tag(cyl(gear, base + ax*0.0118, ax, R - 0.004, 0.0016, 28), 'glass')              # recessed lens
        tag(torus(gear, base + ax*0.0015, ax, R*0.95, 0.0032, seg=28, rs=6), 'band')       # leather eyecup seal on skin
        side = (V((k, 0, 0)) - ax*ax.x*k).normalized()
        lug = base + ax*0.008 + side*(R + 0.004)
        lugs.append(lug)
        tag(box(gear, lug, (0.008, 0.010, 0.012)), 'copper')                               # temple lug
        tag(cyl(gear, lug + side*0.0045, side, 0.0028, 0.0018, 10), 'copper')              # rivet
    # bridge: arched brass bar between the two rims, resting on the glabella skin
    (b1, a1), (b2, a2) = cups; ps = []
    for j in range(9):
        t = j/8; p0 = b1.lerp(b2, t); x = p0.x; sp, sn = facept(x, p0.z - 0.004 + 0.003*math.sin(math.pi*t))
        ps.append(sp + sn*0.003)
    for j in range(8):
        tag(box(gear, (ps[j] + ps[j+1])/2, ((ps[j+1]-ps[j]).length + 0.001, 0.0035, 0.0045)), 'copper')
    # head strap: leather ribbon lying on the hair from lug to lug around the back, with stitch rows
    pts, nrm = [], []
    for j in range(41):
        az = 78 + 204*j/40; el = 34 - 14*math.sin(math.pi*j/40)
        a, e = math.radians(az), math.radians(el); d = V((math.sin(a)*math.cos(e), -math.cos(a)*math.cos(e), math.sin(e)))
        h = outer(HC + d*0.08, d); pts.append(h[0] + d*0.0018); nrm.append(d)
    # Continue the band along each temple to its metal lug.
    for first,lug in ((True,lugs[0]),(False,lugs[1])):
        endpoint=pts[0] if first else pts[-1]
        segment=[]; normals=[]
        for i in range(7):
            t=i/7
            p=lug.lerp(endpoint,t)
            normal=(p-HC).normalized()
            hit=outer(p,normal)
            fitted=hit[0]+normal*0.002
            segment.append(p.lerp(fitted,math.sin(math.pi*t)**0.7))
            normals.append(normal)
        if first: pts=segment+pts; nrm=normals+nrm
        else: pts+=segment[::-1]; nrm+=normals[::-1]
    sv = []
    for p, n, i in zip(pts, nrm, range(len(pts))):
        tg = (pts[min(i+1, len(pts)-1)] - pts[max(i-1, 0)]).normalized(); w = n.cross(tg).normalized()
        sv.append([gear.verts.new(p + w*s*0.0085 + n*h) for s, h in ((-1, 0), (1, 0), (1, 0.0028), (-1, 0.0028))])
        if i % 2 == 0:
            for s in (-1, 1): tag(box(gear, p + w*s*0.0062 + n*0.0031, (0.0028, 0.0028, 0.0007)), 'copper')
    fs = [gear.faces.new((a[e], a[(e+1) % 4], b[(e+1) % 4], b[e])) for a, b in zip(sv, sv[1:]) for e in range(4)]
    tag(fs, 'band')
    return pts

# ------------------------------------------------------------------ hair material: auburn/copper strand map
def hair_maps(n=512, seed=81):
    rng = np.random.default_rng(seed)
    u = np.linspace(0, 1, n, endpoint=False)
    cols = np.zeros((n, n)); h = np.zeros((n, n))
    for f, a in ((7, 0.5), (19, 0.3), (53, 0.2), (131, 0.12)):          # strand bundles across u, slow drift along v
        ph = rng.uniform(0, 6.28, 3)
        h += a*np.sin(2*np.pi*f*(u[None, :] + 0.004*np.sin(2*np.pi*(np.arange(n)[:, None]/n)*3 + ph[0])) + ph[1])
    h = (h - h.min())/(np.ptp(h) + 1e-9)
    strand = rng.random(n); grey = (strand > 0.94).astype(float)            # sparse grey strands
    copper = np.clip((rng.random(n) - 0.55)*2.5, 0, 1)
    tone = rng.random(n)
    base = np.array((0.355, 0.151, 0.064))
    col = base[None, None, :]*(0.62 + 0.75*h[..., None])
    col = col + copper[None, :, None]*np.array((0.13, 0.045, 0.012))*(0.5 + 0.5*h[..., None])
    col = col*(0.85 + 0.3*tone[None, :, None])
    col = col*(1 - 0.55*grey[None, :, None]) + grey[None, :, None]*np.array((0.30, 0.27, 0.24))*0.55*(0.7 + 0.3*h[..., None])
    rough = 0.70 + 0.12*(1 - h) + 0.06*grey[None, :]
    TX = G['TX']
    return np.clip(col, 0, 1), np.clip(rough, 0.45, 0.85), TX.normal_from(h, 3.0)
