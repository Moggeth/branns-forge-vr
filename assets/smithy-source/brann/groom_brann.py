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
def _scalp_lock(bm, path, layer, w0, w1, lift=0.0, n=14, ridges=3, on_vert=None, flick=0.0, fat=1.0):
    """Scalp lock: rides `lift` above the skull (swept crown volume) and, with `flick`, curls its tip
    outward away from the head so the silhouette breaks into big tousled curved locks."""
    pts, nrm = [], []
    for i in range(n):
        t = i/(n-1); az, el = path(t); p, nn = scalp(az, el)
        off = 0.0022 + layer*0.0042 + lift*math.sin(math.pi*min(1.0, t*1.15)) + flick*max(0.0, (t - 0.55)/0.45)**2
        pts.append(p + nn*off); nrm.append(nn)
    thk = [fat*(0.0026 + 0.0052*(1-t)*min(1, t*6 + 0.35)) for t in (i/(n-1) for i in range(n))]
    return lock(bm, pts, nrm, taper(n, w0, w1, p=1.4), thk, ridges=ridges, ridge=0.42, on_vert=on_vert, M=10, v0=layer*0.37 + w0*40)

def hair_bm(rng):
    bm = bmesh.new()
    # crown: four overlapping layers swept up and back from the hairline into a full, tousled pompadour;
    # outer layers ride higher and flick their tips out so the head silhouette reads as big curved locks.
    for layer in range(4):
        cnt = 12 - layer*2
        for i in range(cnt):
            s = -1 + 2*(i + 0.5*(layer % 2))/cnt; az0 = s*64 + rng.uniform(-5, 5)
            el0 = 44 + 10*abs(s)**1.5 - layer*2.0 + rng.uniform(-2, 2)
            span = 135 - 30*abs(s) + rng.uniform(-12, 10)
            ph = rng.uniform(0, 6.28); sway = rng.uniform(6, 14)
            def path(t, az0=az0, el0=el0, span=span, ph=ph, sway=sway):
                ang = el0 + span*t; az = az0*(1 + 0.75*t) + sway*math.sin(ph + 3.2*t)*t   # tousled S-sway
                return (180 - az, 180 - ang) if ang > 90 else (az, ang)
            lift = (0.010 + 0.016*(1 - abs(s)*0.45))*(0.55 + 0.15*layer)
            _scalp_lock(bm, path, layer, 0.019 - layer*0.0018, 0.004, lift=lift,
                        flick=0.010 + 0.012*abs(s) + rng.uniform(0, 0.006), fat=1.0 + 0.15*layer, n=16)
    # front quiff: a few large locks rising off the forehead and rolling back (concept: swept, lifted fringe)
    for i in range(5):
        s = -1 + 2*i/4; az0 = s*34 + rng.uniform(-4, 4)
        path = lambda t, az0=az0: (az0*(1 + 0.9*t), 46 + 70*t)
        _scalp_lock(bm, path, 3, 0.017, 0.005, lift=0.030 - 0.006*abs(s), flick=0.012, fat=1.5, n=14)
    for k in (1, -1):
        # temples: big locks swept back over the ears, tips flicking out and up
        for j in range(6):
            el0 = 40 - j*6; az0 = 62 + j*4
            path = lambda t, el0=el0, az0=az0: (k*(az0 + 80*t), el0 - 12*t*t - 6*t + 10*max(0, t-0.7))
            _scalp_lock(bm, path, j % 3, 0.016, 0.005, lift=0.007, n=14, flick=0.022 + 0.006*(j % 2), fat=1.3)
        # back/nape: heavy locks falling down the occiput, curling out at the ends
        for j in range(6):
            az0 = 105 + j*13
            path = lambda t, az0=az0: (k*(az0 + 8*t), 72 - 95*t)
            _scalp_lock(bm, path, j % 3, 0.019, 0.006, lift=0.008, n=14, flick=0.018, fat=1.3)
        # sideburns: three soft overlapping locks from the temple down the cheek into the beard
        for j in range(3):
            path = lambda t, j=j: (k*(78 - 7*t - 5*j), 30 - 50*t - 2*j)
            _scalp_lock(bm, path, j, 0.016 - 0.002*j, 0.011, lift=0.003, n=12, fat=1.2)
    return bm

# ------------------------------------------------------------------ beard + plaits
def plait_axis(k):
    B = G['B']; s = 'L' if k > 0 else 'R'
    surface,normal=beard_surface(0.56*k,0.94)
    a=surface-normal*0.005; b = V(B['Braid'+s+'2'][1]) + V((0.0, -0.016, 0.0))
    b = b + V((0.003*k, -0.055, 0.0))            # plaits hang forward and apart, clear of the bib
    a = a + V((0.000*k, -0.015, 0.0))
    full = (b - a).length; L = full - (0.010 if k > 0 else 0.007)
    return a, (b - a).normalized(), L

def _ring(bm, c, ax, r, l, seg=24, mat=1):
    """Broad polished bronze binding: barrel-shaped sleeve with a raised decorative bead at its waist."""
    ax = ax.normalized(); s = ax.orthogonal().normalized(); u = ax.cross(s); rows = []
    prof = [(0.0, 0.92), (0.12, 1.0), (0.38, 1.04), (0.45, 1.13), (0.55, 1.13), (0.62, 1.04), (0.88, 1.0), (1.0, 0.92)]
    for f, rr in prof:
        rows.append([bm.verts.new(c + ax*(l*(f - 0.5)) + (s*math.cos(2*math.pi*i/seg) + u*math.sin(2*math.pi*i/seg))*r*rr) for i in range(seg)])
    fs = []
    for A, Bv in zip(rows, rows[1:]):
        fs += [bm.faces.new((A[i], A[(i+1) % seg], Bv[(i+1) % seg], Bv[i])) for i in range(seg)]
    uvl = bm.loops.layers.uv.verify()
    for f in fs:
        f.material_index = mat; f.smooth = True
        for lp in f.loops: lp[uvl].uv = (0.5, 0.5)
    return fs

def beard_bm(bm, rng, bands):
    for k in (1,-1):
        a, ax, L = plait_axis(k)
        # Chunky rolling locks over the full jaw surface: fewer, fatter forms that read from 2 m,
        # each S-swaying and gathering toward its plait; lips stay free (surface starts below the mouth).
        for i in range(15):
            u = k*(0.03+0.94*i/14)
            lo = rng.uniform(0.0,0.08)
            hi = rng.uniform(0.80,1.0)
            phase = rng.uniform(0,math.tau)
            pts, normals, widths, depths = [], [], [], []
            for step in range(14):
                f=step/13
                t=lo+(hi-lo)*f
                drift=u*(1-0.35*t*t)+0.055*math.sin(math.pi*t)*math.sin(phase+3.5*t)
                p,n=beard_surface(drift,t)
                fullness=math.sin(math.pi*f)**0.55
                pts.append(p+n*(0.0012+0.0030*fullness))
                normals.append(n)
                widths.append(0.0012+0.0085*fullness)
                depths.append(0.0010+0.0052*fullness)
            lock(bm,pts,normals,widths,depths,M=10,ridges=3,ridge=0.40,v0=phase)
        # broad cheek curls: rolling C-curl locks on the cheek mass, sweeping down and curling forward
        for c in range(4):
            u0 = k*(0.62 + 0.09*c); t0 = 0.10 + 0.16*c; rad = 0.20 + 0.03*c
            pts, normals, widths, depths = [], [], [], []
            for step in range(16):
                f = step/15; th = math.pi*0.15 + f*math.pi*1.45
                uu = u0 - k*rad*0.55*(1 - math.cos(th))*0.6; tt = min(0.98, t0 + rad*0.9*f + 0.05*math.sin(th))
                p, n = beard_surface(uu, tt)
                roll = math.sin(math.pi*f)
                pts.append(p + n*(0.004 + 0.007*roll)); normals.append(n)
                widths.append(0.002 + 0.008*roll**0.6); depths.append(0.0015 + 0.0055*roll**0.6)
            lock(bm, pts, normals, widths, depths, M=10, ridges=3, ridge=0.38, v0=c*0.3)
        # thick 3-strand woven plait in FRONT of the beard, bound by two broad bronze rings
        r0 = .024; ns = 34; side = V((1, 0, 0)); fwd = ax.cross(side).normalized()
        if fwd.y > 0: fwd = -fwd
        for st in range(3):
            pts, nrm = [], []
            for j in range(ns):
                t = j/(ns-1)*0.80; ph = 2*math.pi*(t*L/0.087) + st*2*math.pi/3; r = r0*(1 - 0.30*t)
                cc = a + ax*(t*L); off = side*math.sin(ph)*r*0.58 + fwd*math.sin(2*ph)*r*0.30
                pts.append(cc + off + fwd*0.003); nrm.append((off + fwd*0.004).normalized() if off.length > 1e-6 else fwd)
            lock(bm, pts, nrm, [r0*.61*(1 - 0.25*j/ns) for j in range(ns)], [r0*.54*(1 - 0.25*j/ns) for j in range(ns)], ridges=3, ridge=0.32, M=12, v0=st*0.33)
        # bindings: broad decorated bronze sleeves (mid + end); builder adds a rolled rim at each lip
        for tb, ln in ((.59,.024),(.80,.014)):
            cb = a + ax*(tb*L) + fwd*0.003; rb = r0*(1 - 0.30*tb)*1.32
            _ring(bm, cb, ax, rb, ln)
            bands.append((cb - ax*ln*0.5, ax, rb*0.95)); bands.append((cb + ax*ln*0.5, ax, rb*0.95))
        # tapered flared tuft below the end ring
        cb = a + ax*(0.80*L + 0.010) + fwd*0.003; rb = r0*0.76*0.8
        for tf in range(7):
            ang = tf*2*math.pi/7 + rng.uniform(-0.2, 0.2); d = side*math.cos(ang) + fwd*math.sin(ang)
            q0 = cb - ax*0.004 + d*rb*0.45; q2 = a + ax*(L + 0.012) + d*0.004
            pts = [bez(q0, cb + ax*0.012 + d*rb*0.95, q2, j/9) for j in range(10)]
            lock(bm, pts, [d]*10, taper(10, 0.0058, 0.0010, root=1.0), [0.0030*(1 - 0.7*j/9) for j in range(10)], ridges=2, v0=tf*0.2)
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
    root_z=1.595+0.065*a**1.65
    root,_=facept(root_x,root_z)
    # A rounded fork gathers towards the two ties while the sides sweep
    # back to the jaw. This also gives the beard volume from a profile view.
    tip=V((0.061*u,-0.133+0.067*a**2,1.481+.056*a**2.2+.034*math.exp(-(a/0.20)**2)))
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
        # Huge sculpted sweep: full body over the upper lip (bottom edge kept >= MZ+0.008 across the central
        # 34 mm so the open, smiling mouth stays bright), dipping past the corners then rolling UP into curls.
        for layer in range(4):
            pts=[]; norms=[]; widths=[]; thickness=[]
            for j in range(24):
                t=j/23
                x=k*(.001+.068*t+.0035*layer*t*t)
                curl=max(0.0,(t-0.62)/0.38)
                z=G['MZ']+.015+.003*math.sin(math.pi*t)-.008*min(1,t/.59)**1.9+.025*curl**1.65-.0011*layer
                if t > 0.86: x -= k*0.020*((t-0.86)/0.14)**2           # tip rolls inward: upswept curl
                y=G['SK'](max(-0.06,min(0.06,x)),min(z,G['MZ']+0.03))
                n=V((0.55*k*t,-1,0.12)).normalized()
                fullness=(math.sin(math.pi*min(1,t*1.05))**0.5)
                pts.append(V((x,y,z))+n*(.004+.010*fullness+.0017*layer+.034*t*t))
                norms.append(n)
                widths.append(0.0012+(.0104-.0012*layer)*fullness)
                thickness.append(0.0010+0.0050*fullness)
            lock(fb,pts,norms,widths,thickness,ridges=3,ridge=0.35,M=10,on_vert=rec,mat=mat)
    for v in made: ROLE[v] = ('mu', v.co.copy())
    return made

# ------------------------------------------------------------------ eyebrows (into the face bmesh, BrowLift data)
def brows(fb, brow, mat, rng):
    for k in (1, -1):
        asym = 1.0 if k > 0 else 0.8
        # Low on the brow ridge, gently angled (not an arch), heavy at the inner head and tapering out
        # to a curled, flicked tail. asym keeps the concept's slightly cocked expression.
        def zline(t): return 1.7040 + 0.0090*asym*math.sin(math.pi*min(1, t*1.05)) - 0.006*t + 0.002*max(0, t-0.85)/0.15 - (0 if k > 0 else 0.0010)
        specs=[(0.0,1.0,0.0,0.0,0,.009,.0040)]
        for i in range(9):
            specs.append((0.01+i*0.09,0.22+i*0.10,0.0016*math.sin(i*1.7),0.0035,0,0.0034 - 0.0002*i,0.0020))
        for t0, t1, dz, rise, _, w0, th in specs:
            n = 10; pts, nrm, ts = [], [], []
            for j in range(n):
                u = j/(n-1); t = t0 + (min(t1, 1.0) - t0)*u
                x = 0.016 + 0.058*t; z = zline(t) + dz + rise*u*u*(0.4 + t)
                p, nn = facept(k*x, z); pts.append(p + nn*(0.0018 + 0.0012*(1 - t))); nrm.append(nn); ts.append(t)
            lock(fb, pts, nrm, taper(n, w0, 0.0006, p=1.3, root=0.45), [th*(1.0 - 0.6*j/(n-1)) for j in range(n)],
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
        sp, sn = facept(0.038*k, 1.754)
        ax = (sn + V((-.16*k, -.55, .08))).normalized()           # pushed up on the forehead/hair, lenses look forward-up
        hh = outer(sp, sn)                                       # sit on top of the swept fringe, not in it
        base = (hh[0] if hh[0] is not None else sp) + sn*0.002; cups.append((base, ax))
        R = 0.0275                                               # big, round, characterful cups
        fs, _, _ = _tube(gear, base, ax, R*0.90, R, 0.022); tag(fs, 'copper')            # bronze cup wall
        tag(torus(gear, base + ax*0.022, ax, R - 0.0002, 0.0048, seg=32, rs=10), 'copper') # fat rolled front rim
        tag(torus(gear, base + ax*0.0085, ax, R + 0.0008, 0.0022, seg=32, rs=6), 'copper') # mid bead
        for i in range(12):                                                                 # knurled rivets around rim
            a0 = 2*math.pi*i/12; s0 = ax.orthogonal().normalized(); u0 = ax.cross(s0)
            q = base + ax*0.015 + (s0*math.cos(a0) + u0*math.sin(a0))*(R + 0.0012)
            tag(cyl(gear, q, (q - base - ax*0.015).normalized(), 0.0019, 0.0016, 8), 'copper')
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
        t = j/8; p0 = b1.lerp(b2,.33+.34*t); x = p0.x; sp, sn = facept(x, p0.z - 0.004 + 0.003*math.sin(math.pi*t))
        ps.append(p0 + a1.lerp(a2,t)*.016 + V((0,0,.005*math.sin(math.pi*t))))
    for j in range(8):
        tag(box(gear, (ps[j] + ps[j+1])/2, ((ps[j+1]-ps[j]).length + 0.001, 0.0075, .0075)), 'copper')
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
    grey = grey*0.0                                                           # concept: no grey, pure ginger
    # warm saturated amber/copper; deep russet in the clump valleys, bright amber highlights on ridges,
    # plus broad painterly light/dark bands so locks read individually from a distance
    base = np.array((.30,.088,.033))                                      # deep saturated ginger (sRGB-washed otherwise)
    broad = 0.5 + 0.5*np.sin(2*np.pi*3*u + rng.uniform(0, 6.28))[None, :]
    col = base[None, None, :]*(.65 + .50*h[..., None])*(0.78 + 0.35*broad[..., None])
    col = col + copper[None, :, None]*np.array((.145,.082,.019))*(0.4 + 0.6*h[..., None])
    col = col + (h[..., None]**3)*np.array((0.16, 0.08, 0.015))                # amber sheen on ridges
    col = col*(0.85 + 0.3*tone[None, :, None])
    rough = 0.70 + 0.12*(1 - h) + 0.06*grey[None, :]
    TX = G['TX']
    return np.clip(col, 0, 1), np.clip(rough, 0.45, 0.85), TX.normal_from(h, 3.0)
