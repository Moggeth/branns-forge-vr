# Brann's Forge - alpine sanctuary valley (major rebuild of input/build_valley.py).
# Run: blender.exe -b -t 3 --factory-startup --python-exit-code 1 -P src/build_forge_valley.py [-- --no-render]
# Authoring in Godot coords (X right, Y up, +Z toward gate garden); Blender = (X,-Z,Y); exported +Y up.
import bpy, math, random, os, sys
from mathutils import Vector, noise

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "output"); os.makedirs(OUT, exist_ok=True)
random.seed(1212)
RX0, RX1, RZ0, RZ1 = -15.0, 35.0, -15.0, 15.0     # playable yard (kept clear above y=0)
MX0, MX1, MZ0, MZ1 = -12.0, 0.0, 17.0, 26.0       # watermill pad: land <= 0, no tall plants / rocks
CX, CZ = 10.0, 0.0
R_OUT = 330.0

def clamp(t, a=0.0, b=1.0): return a if t < a else b if t > b else t
def ss(a, b, t):
    t = clamp((t - a) / (b - a)); return t * t * (3 - 2 * t)
def rect_d(x, z, x0=RX0, x1=RX1, z0=RZ0, z1=RZ1):
    return math.hypot(max(x0 - x, 0.0, x - x1), max(z0 - z, 0.0, z - z1))
def mill_d(x, z): return rect_d(x, z, MX0, MX1, MZ0, MZ1)
def n2(x, z, s, o=0.0): return noise.noise(Vector((x / s + o, z / s - o, 0.37 + o)))
def fbm(x, z, s, octs=4, o=0.0):
    v, a, f, tot = 0.0, 1.0, 1.0, 0.0
    for _ in range(octs):
        v += a * n2(x * f, z * f, s, o); tot += a; a *= 0.5; f *= 2.03
    return v / tot
def ridged(x, z, s, octs=5, o=3.1):
    v, a, f, tot = 0.0, 1.0, 1.0, 0.0
    for i in range(octs):
        r = 1.0 - abs(n2(x * f, z * f, s, o + i)); v += a * r * r; tot += a; a *= 0.5; f *= 2.1
    return v / tot
def ang_noise(a, seed, freq=1.3):
    return noise.noise(Vector((math.cos(a) * freq + seed, math.sin(a) * freq - seed, seed * 0.7)))
def gauss_ang(a, c, w):
    d = math.atan2(math.sin(a - c), math.cos(a - c)); return math.exp(-(d / w) ** 2)
def mix(a, b, t): return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))
def mul(a, k): return tuple(c * k for c in a)

HAZE = (0.58, 0.70, 0.83); HAZE_WARM = (0.80, 0.74, 0.62)
SUN = Vector((0.45, 0.70, 0.55)).normalized()      # late-morning sun from behind the viewer when facing +Z
def haze_col(c, d, a0=60, a1=280, k=0.62):
    c = mix(c, HAZE_WARM, ss(40, 140, d) * 0.10)
    return mix(c, HAZE, ss(a0, a1, d) * k)

# ---- stream: descends from the +Z saddle, winds behind the mill pad, runs down the west side ----
STREAM = [(30, 175), (22, 140), (30, 112), (14, 86), (20, 64), (6, 48), (-2, 38), (-9, 31.5), (-19, 30),
          (-26, 21), (-25, 6), (-29, -10), (-42, -28), (-70, -52), (-112, -86), (-170, -130)]
def _seg_dist(x, z, pts):
    best, bt = 1e9, 0.0
    for i, ((ax, az), (bx, bz)) in enumerate(zip(pts, pts[1:])):
        vx, vz = bx - ax, bz - az; t = clamp(((x - ax) * vx + (z - az) * vz) / (vx * vx + vz * vz))
        dd = math.hypot(x - ax - vx * t, z - az - vz * t)
        if dd < best: best, bt = dd, i + t
    return best, bt
def stream_dist(x, z): return _seg_dist(x, z, STREAM)[0]

def mtn_raw(x, z, d, a):
    """Big stratified granite massif ring with saddle at +Z and hanging-valley shelves."""
    m0 = 125 + 18 * ang_noise(a, 9.1) + 55 * gauss_ang(a, math.pi / 2, 0.38)   # pushed back behind the vista
    amp = 120 + 70 * ang_noise(a, 6.6, 1.6)
    amp *= 1 - 0.55 * gauss_ang(a, math.pi / 2, 0.16)                       # saddle for the hamlet
    amp *= 1 + 0.35 * gauss_ang(a, math.pi / 2 + 0.36, 0.12) + 0.3 * gauss_ang(a, math.pi / 2 - 0.34, 0.12)
    prof = ss(m0 - 10, m0 + 85, d) ** 1.25
    h = amp * prof * (0.45 + 0.75 * ridged(x, z, 95))
    h += (40 + 20 * ang_noise(a, 3.3, 3.1)) * prof * ridged(x, z, 38, 4, 17.0) ** 4
    # hanging valleys: high shelves cut into the massif at a few bearings
    for ac, lvl in ((0.95, 62), (2.35, 70), (-0.55, 58), (-2.2, 66)):
        g = gauss_ang(a, ac, 0.13) * ss(m0 + 5, m0 + 30, d)
        if g > 0.01:
            shelf = lvl + 8 * fbm(x, z, 30, 2, 4.4)
            if h > shelf: h = h + (shelf - h) * g * 0.9
    # stratification: dipping bedding planes -> cliff bands with flat ledges
    step = 11.0; hh = h + 0.06 * x - 0.04 * z
    k = math.floor(hh / step); f = hh / step - k
    terr = (k + ss(0.55, 1.0, f)) * step - 0.06 * x + 0.04 * z
    return h + (terr - h) * 0.7 * ss(15, 40, h)

def height(x, z):
    d = rect_d(x, z); a = math.atan2(z - CZ, x - CX)
    sd, st = _seg_dist(x, z, STREAM)
    valley = 1 - 0.75 * ss(30, 6, sd) * ss(10, 40, d)                     # stream valley floor
    h = -0.32 + 2.6 * ss(2.5, 40, d) ** 1.5 + 1.0 * fbm(x, z, 22) * ss(5, 26, d)
    # mid hills / wooded shoulders 40-100 m, open in the +Z vista
    hillA = (16 + 12 * ang_noise(a, 1.7)) * (1 - 0.82 * gauss_ang(a, math.pi / 2, 0.46))
    s = 48 + 14 * ang_noise(a, 4.2, 1.9)
    prof = ss(s - 12, s + 22, d) * (1 - 0.45 * ss(s + 30, s + 60, d))
    h += hillA * prof * (0.55 + 0.6 * fbm(x, z, 48, 4, 2.0)) * valley
    s2 = 88 + 10 * ang_noise(a, 7.3)
    h += (14 + 9 * ang_noise(a, 2.9, 2.2)) * ss(s2 - 15, s2 + 15, d) * (0.6 + 0.5 * fbm(x, z, 60, 3, 5.0)) * valley
    h += mtn_raw(x, z, d, a) * (1 - 0.6 * ss(40, 8, sd))
    # stream channel
    h -= 1.1 * ss(5.5, 0.8, sd) * ss(3, 10, d)
    # mill pad: land never above -0.3 (with 3 m blend so triangles never poke up)
    m = ss(3.5, 0.0, mill_d(x, z))
    if h > -0.3: h = h + (-0.3 - h) * m
    if d < 1.5: h = -0.32
    return h

def B(x, y, z): return (x, -z, y)

def make_obj(name, verts, faces, cols, mat, smooth=False):
    me = bpy.data.meshes.new(name); me.from_pydata([B(*v) for v in verts], [], faces); me.update()
    ca = me.color_attributes.new("Col", 'FLOAT_COLOR', 'POINT')
    flat = []
    for c in cols: flat += [clamp(c[0]) ** 2.2, clamp(c[1]) ** 2.2, clamp(c[2]) ** 2.2, 1.0]
    ca.data.foreach_set("color", flat)
    me.color_attributes.active_color = ca
    try: me.color_attributes.render_color_index = 0
    except Exception: pass
    me.polygons.foreach_set("use_smooth", [smooth] * len(me.polygons))
    me.validate(clean_customdata=False); me.update(); me.materials.append(mat)
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    return ob

def make_mat(name, rough, double=False):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; bsdf = nt.nodes["Principled BSDF"]
    vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "Col"
    nt.links.new(vc.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = rough; bsdf.inputs["Metallic"].default_value = 0.0
    try: bsdf.inputs["Specular IOR Level"].default_value = 0.25
    except Exception: pass
    m.use_backface_culling = not double
    return m

class Batch:
    def __init__(self): self.v, self.f, self.c = [], [], []
    def add(self, verts, faces, col):
        o = len(self.v); self.v += verts; self.f += [tuple(i + o for i in f) for f in faces]
        if isinstance(col, list): self.c += col
        else: self.c += [col(v) if callable(col) else col for v in verts]
    def tris(self): return sum(len(f) - 2 for f in self.f)

# ================= terrain =================
def build_terrain(mat):
    rings = [0.0, 6.0, 11.0]; r = 13.0
    while r < 70: rings.append(r); r += 2.0
    while r < R_OUT: rings.append(r); r *= 1.06
    rings.append(R_OUT)
    SEG = 360
    verts, cols, faces = [(CX, height(CX, CZ), CZ)], [], []
    for r in rings[1:]:
        for i in range(SEG):
            a = 2 * math.pi * i / SEG; x, z = CX + r * math.cos(a), CZ + r * math.sin(a)
            verts.append((x, height(x, z), z))
    for i in range(SEG): faces.append((0, 1 + (i + 1) % SEG, 1 + i))
    for k in range(len(rings) - 2):
        b0, b1 = 1 + k * SEG, 1 + (k + 1) * SEG
        for i in range(SEG):
            j = (i + 1) % SEG; faces.append((b0 + i, b0 + j, b1 + j, b1 + i))
    for (x, y, z) in verts:
        d = rect_d(x, z); e = 1.2 + d * 0.01
        hx0, hx1, hz0, hz1 = height(x - e, z), height(x + e, z), height(x, z - e), height(x, z + e)
        gx = (hx1 - hx0) / (2 * e); gz = (hz1 - hz0) / (2 * e)
        slope = clamp(math.hypot(gx, gz) / 1.3)
        nrm = Vector((-gx, 1.0, -gz)).normalized()
        lit = clamp(0.5 + 0.8 * (nrm.dot(SUN) - 0.6))
        cav = clamp((hx0 + hx1 + hz0 + hz1 - 4 * y) / (e * 1.0), -1, 1)
        # meadow: saturated verdant greens, golden dry swathes, cool moss hollows
        lush = (0.26, 0.50, 0.12); gold = (0.70, 0.60, 0.18); moss = (0.12, 0.33, 0.16)
        c = mix(lush, gold, clamp(0.30 + 1.1 * fbm(x, z, 26, 3, 8.0)) * 0.7)
        c = mix(c, (0.38, 0.58, 0.14), clamp(0.5 + fbm(x, z, 7, 2, 2.2)) * 0.35)
        c = mix(c, moss, clamp(cav) * 0.45)
        c = mix(c, (0.74, 0.64, 0.24), clamp(-cav) * 0.30 * (1 - ss(60, 110, d)))
        c = mix(c, (0.14, 0.32, 0.22), ss(45, 110, d) * 0.55 * (1 - ss(150, 200, d)))   # wooded shoulders
        # stratified granite: warm ochre / blue-slate bedding with dark crevices
        band = 0.5 + 0.5 * math.sin((y + 0.06 * x) * 0.62 + 2.5 * fbm(x, z, 20, 2, 4.0))
        rock = mix((0.42, 0.45, 0.52), (0.66, 0.58, 0.47), band)
        rock = mix(rock, (0.76, 0.70, 0.60), clamp(-cav) * 0.4)
        rock = mix(rock, (0.22, 0.24, 0.30), clamp(cav) * 0.65)
        rockiness = ss(0.38, 0.72, slope + 0.25 * fbm(x, z, 14, 2, 6.0)) + ss(150, 210, d) * 0.4
        c = mix(c, rock, clamp(rockiness))
        # snow sits on ledges/gentle faces above the line, blue in shade
        sn = y + 16 * fbm(x, z, 14, 3, 3.0) + 8 * clamp(cav)
        snow = ss(78, 96, sn) * (1 - ss(0.5, 0.85, slope)) + ss(125, 150, sn) * 0.6
        snowc = mix((0.66, 0.74, 0.88), (0.93, 0.93, 0.91), lit)
        c = mix(c, snowc, clamp(snow))
        sd = stream_dist(x, z)
        c = mix(c, (0.44, 0.40, 0.32), ss(4.0, 1.0, sd) * ss(3, 10, d) * 0.8)           # pebble bed
        c = mix(c, (0.20, 0.46, 0.14), ss(8.0, 3.5, sd) * ss(3.0, 4.5, sd) * 0.6)       # grassy banks
        if mill_d(x, z) < 3: c = mix(c, (0.34, 0.42, 0.18), 0.3)
        c = mul(c, 0.70 + 0.45 * lit)
        c = haze_col(c, d, 70, 290, 0.66)
        if d < 2.0: c = mix(c, (0.30, 0.30, 0.18), 0.35)
        cols.append(c)
    return make_obj("Valley_Terrain", verts, faces, cols, mat, smooth=True)

# ================= granite spires =================
def spire(bt, x, z, base_r, H, rnd, haze):
    y0 = height(x, z) - 12
    n = 16; tiers = rnd.randint(6, 9); rot = rnd.random() * 6.28
    seed = rnd.random() * 50
    lean = Vector((rnd.uniform(-1, 1), 0, rnd.uniform(-1, 1))) * 0.06
    offs = [(0.0, 0.0)]
    for k in range(tiers): offs.append((offs[-1][0] + rnd.uniform(-0.12, 0.12) * base_r, offs[-1][1] + rnd.uniform(-0.12, 0.12) * base_r))
    def ring(y, r, k, kk):
        pts = []; ox, oz = offs[kk]
        for i in range(n):
            a = rot + 2 * math.pi * i / n
            j = 1 + 0.38 * noise.noise(Vector((math.cos(a) * (1.2 + 0.2 * kk) + seed, math.sin(a) * 1.5 + kk * 0.5, k * 0.61 + seed)))
            t = (y - y0) / H
            pts.append((x + ox + math.cos(a) * r * j + lean.x * t * H, y, z + oz + math.sin(a) * r * j + lean.z * t * H))
        return pts
    bands = []
    ys = sorted([y0] + [y0 + H * (k / tiers) ** 0.85 + rnd.uniform(-3, 3) for k in range(1, tiers)] + [y0 + H])
    rb = [base_r * (1 - 0.82 * k / tiers) ** 1.1 for k in range(tiers)]
    bots = [ring(ys[k] + (0.0 if k == 0 else 0.0), rb[k], k, k) for k in range(tiers)]
    for k in range(tiers):
        top = ring(ys[k + 1] - rnd.uniform(0.8, 2.5), rb[k] * rnd.uniform(0.9, 0.97), k + 0.5, k)
        bands.append(("wall", bots[k], top, k, ys[k], ys[k + 1]))
        if k < tiers - 1:
            bots[k + 1] = [(p[0], ys[k + 1], p[2]) for p in bots[k + 1]]
            bands.append(("ledge", top, bots[k + 1], k, ys[k + 1], ys[k + 1]))
    # cap
    tipy = y0 + H + rnd.uniform(4, 10)
    tip = (x + lean.x * H, tipy, z + lean.z * H)
    strata = [(0.64, 0.57, 0.47), (0.46, 0.49, 0.56), (0.58, 0.54, 0.50), (0.40, 0.42, 0.50)]
    for kind, A, Bv, k, ya, yb in bands:
        base = strata[(k + int(seed)) % 4]
        for i in range(n):
            j = (i + 1) % n
            p = [A[i], A[j], Bv[j], Bv[i]]
            mx_ = (A[i][0] + A[j][0]) * 0.5 - x; mz_ = (A[i][2] + A[j][2]) * 0.5 - z
            l = math.hypot(mx_, mz_) or 1
            lit = clamp(0.5 + 0.7 * (mx_ / l * SUN.x + mz_ / l * SUN.z))
            if kind == "wall":
                hi = mul(base, 0.62 + 0.55 * lit); lo = mul(hi, 0.55)              # crevice AO at foot of each band
                crack = 0.8 + 0.2 * (i % 3 == 0)
                cs = [mul(lo, crack), mul(lo, crack), mul(hi, crack), mul(hi, crack)]
                if ya > 70 + 20 * noise.noise(Vector((x * 0.01, z * 0.01, k))):       # frosted upper walls
                    cs[2] = mix(cs[2], (0.80, 0.84, 0.92), 0.35); cs[3] = mix(cs[3], (0.80, 0.84, 0.92), 0.35)
            else:
                sn = ss(30, 60, ya) * 0.9 + 0.1
                snowc = mix((0.64, 0.72, 0.86), (0.92, 0.92, 0.90), lit)
                cs = [mix(mul(base, 0.8), snowc, sn)] * 2 + [mix(mul(base, 0.6), snowc, sn)] * 2
            cs = [haze_col(c, rect_d(x, z), 70, 300, haze) for c in cs]
            bt.add(p, [(0, 1, 2, 3)], cs)
    A = bands[-1][2]
    for i in range(n):
        j = (i + 1) % n
        bt.add([A[i], A[j], tip], [(0, 1, 2)], haze_col((0.88, 0.89, 0.90), rect_d(x, z), 70, 300, haze))

def build_spires(mat):
    bt = Batch(); rnd = random.Random(77)
    groups = []
    # flanking gate-keepers of the +Z vista
    groups += [(math.pi / 2 + 0.40, 185, 30, 175), (math.pi / 2 + 0.30, 205, 22, 150), (math.pi / 2 + 0.50, 170, 18, 120),
               (math.pi / 2 - 0.38, 180, 28, 165), (math.pi / 2 - 0.28, 210, 20, 140), (math.pi / 2 - 0.48, 165, 16, 110)]
    for _ in range(26):
        a = rnd.uniform(-math.pi, math.pi)
        if gauss_ang(a, math.pi / 2, 0.22) > 0.4: continue
        groups.append((a, rnd.uniform(160, 240), rnd.uniform(14, 30), rnd.uniform(90, 170)))
    for a, r, br, H in groups:
        x, z = CX + r * math.cos(a), CZ + r * math.sin(a)
        spire(bt, x, z, br, H, rnd, 0.5)
        for _ in range(rnd.randint(1, 2)):                         # subsidiary pinnacles
            ox, oz = rnd.uniform(-1, 1) * br * 1.6, rnd.uniform(-1, 1) * br * 1.6
            spire(bt, x + ox, z + oz, br * rnd.uniform(0.35, 0.55), H * rnd.uniform(0.45, 0.7), rnd, 0.5)
    print("spires tris", bt.tris())
    return make_obj("Valley_Spires", bt.v, bt.f, bt.c, mat)

# ================= trees =================
_ICO = {}
def _sphere(sub):
    if sub in _ICO: return _ICO[sub]
    base = [(1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)]
    tri = [(0,2,4),(4,2,1),(1,2,5),(5,2,0),(0,4,3),(4,1,3),(1,5,3),(5,0,3)]
    vs = [Vector(p) for p in base]; fs = tri
    for _ in range(sub):
        cache = {}; nf = []
        def mid(a, b):
            k = (min(a, b), max(a, b))
            if k not in cache: vs.append(((vs[a] + vs[b]) / 2).normalized()); cache[k] = len(vs) - 1
            return cache[k]
        for a, b, c in fs:
            ab, bc, ca = mid(a, b), mid(b, c), mid(c, a); nf += [(a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca)]
        fs = nf
    _ICO[sub] = (vs, fs); return _ICO[sub]

def blob(bt, x, y, z, rx, ry, rz, col_fn, seed, crag=0.0, sub=1, flat=0.0, lumpy=0.3):
    vs, fs = _sphere(sub); out = []; sv = Vector((seed, seed * 0.3, 0))
    for p in vs:
        j = 1 + lumpy * noise.noise(p * 1.9 + sv)
        if crag: j += crag * (abs(noise.noise(p * 3.1 + sv * 1.3)) - 0.3)
        py = p.y
        if flat and py < -0.2: py = -0.2 + (py + 0.2) * 0.3
        out.append((x + p.x * rx * j, y + py * ry * j, z + p.z * rz * j))
    bt.add(out, [(f[0], f[2], f[1]) for f in fs], col_fn)

def trunk(bt, x, y, z, r, h, sides, segs, colfn, rnd, bend=0.0):
    a0 = rnd.random() * 6.28; bx, bz = math.cos(a0) * bend, math.sin(a0) * bend
    vs, cs, fs = [], [], []
    for s in range(segs + 1):
        t = s / segs; rr = r * (1 - 0.65 * t); cx, cz = x + bx * t * t, z + bz * t * t
        for i in range(sides):
            a = a0 + 2 * math.pi * i / sides
            v = (cx + rr * math.cos(a), y + h * t, cz + rr * math.sin(a)); vs.append(v); cs.append(colfn(t, a, i, s))
    for s in range(segs):
        for i in range(sides):
            j = (i + 1) % sides; fs.append((s * sides + i, s * sides + j, (s + 1) * sides + j, (s + 1) * sides + i))
    bt.add(vs, fs, cs)
    return (x + bx, y + h, z + bz)

def pine(bn, bb, x, y, z, H, R, haze, far, rnd, warm):
    rot = rnd.random() * 6.28
    lx, lz = rnd.uniform(-0.04, 0.04) * H, rnd.uniform(-0.04, 0.04) * H
    bark = mix((0.30, 0.19, 0.12), HAZE, haze)
    trunk(bb, x, y - 0.3, z, H * 0.04, H * 0.5, 5, 1, lambda t, a, i, s: mul(bark, 0.6 + 0.5 * t), rnd)
    tiers = 4 if far else rnd.randint(6, 8)
    deep = mix((0.03, 0.12, 0.10), HAZE, haze * 0.9)
    mid_ = mix((0.07, 0.25, 0.16), HAZE, haze * 0.85)
    tipc = mix(mix((0.22, 0.46, 0.16), (0.50, 0.56, 0.18), warm), HAZE, haze * 0.75)
    for k in range(tiers):
        t = k / (tiers - 1)
        fy = 0.14 + 0.68 * t + rnd.uniform(-0.025, 0.025)
        rad = R * (1.0 - 0.82 * t ** 0.85) * rnd.uniform(0.85, 1.05)
        hgt = H * (0.26 - 0.06 * t)
        cx, cy, cz = x + lx * t, y + H * fy, z + lz * t
        n = (5 if far else max(5, int(9 - 4 * t))); rot += 0.6 + rnd.random()
        verts = [(cx, cy + hgt, cz), (cx, cy + hgt * 0.1, cz)]
        cols = [mix(mid_, tipc, 0.25), mul(deep, 0.7)]
        for i in range(2 * n):
            a = rot + math.pi * i / n + rnd.uniform(-0.15, 0.15)
            sunw = math.cos(a) * SUN.x + math.sin(a) * SUN.z
            if i % 2 == 0:
                rr = rad * rnd.uniform(0.78, 1.0) * (1 + 0.1 * sunw); yy = cy - rad * rnd.uniform(0.2, 0.42)
            else:
                rr = rad * rnd.uniform(0.45, 0.6); yy = cy + hgt * 0.14
            verts.append((cx + rr * math.cos(a), yy, cz + rr * math.sin(a)))
            lit = clamp(0.5 + 0.6 * sunw)
            c = mix(deep, tipc, (0.85 if i % 2 == 0 else 0.25) * (0.45 + 0.7 * lit) * (0.8 + 0.3 * t))
            cols.append(c)
        m = 2 * n
        faces = [(0, 2 + (i + 1) % m, 2 + i) for i in range(m)] + [(1, 2 + i, 2 + (i + 1) % m) for i in range(m)]
        bn.add(verts, faces, cols)
    top = y + H * 0.82 + H * 0.2
    bn.add([(x + lx, top, z + lz)] + [(x + lx + R * 0.1 * math.cos(rot + i * 1.57), top - H * 0.18, z + lz + R * 0.1 * math.sin(rot + i * 1.57)) for i in range(4)],
           [(0, 2, 1), (0, 3, 2), (0, 4, 3), (0, 1, 4)], [tipc] + [mid_] * 4)

PALETTES = {
    "gold":   ((0.98, 0.74, 0.16), (0.70, 0.40, 0.06)),
    "orange": ((0.98, 0.50, 0.12), (0.62, 0.20, 0.05)),
    "red":    ((0.86, 0.20, 0.12), (0.45, 0.07, 0.07)),
    "green":  ((0.46, 0.68, 0.16), (0.12, 0.30, 0.10)),
    "lime":   ((0.72, 0.76, 0.20), (0.30, 0.40, 0.10)),
}
def broadleaf(bl, bb, x, y, z, H, R, haze, far, rnd, birch=False):
    pal = rnd.choice(["gold", "gold", "orange", "red", "green", "lime"] if not birch else ["gold", "gold", "lime"])
    pal2 = rnd.choice(["gold", "orange", "red", "green"])
    def barkcol(t, a, i, s):
        if birch:
            c = (0.86, 0.84, 0.78) if (s + i) % 3 else (0.22, 0.20, 0.18)
        else:
            c = mix((0.24, 0.16, 0.11), (0.40, 0.30, 0.22), 0.5 + 0.5 * math.cos(a - 0.8))
        return mix(mul(c, 0.7 + 0.3 * t), HAZE, haze)
    trunkH = H * (0.62 if birch else 0.5)
    top = trunk(bb, x, y - 0.3, z, H * (0.028 if birch else 0.05), trunkH, 5 if far else 6, 2 if far else 4, barkcol, rnd, bend=H * 0.05)
    lobes = 3 if far else (5 if birch else 7)
    centres = []
    for k in range(lobes):
        a = rnd.random() * 6.28; rr = R * (0.25 + 0.4 * rnd.random()) * (0 if k == 0 else 1)
        cy = y + H * (0.68 + 0.18 * rnd.random()) - (0.12 * H if k > 3 else 0)
        centres.append((top[0] + math.cos(a) * rr, cy, top[2] + math.sin(a) * rr, (0.62 if k == 0 else rnd.uniform(0.38, 0.52)) * R))
    if not far:   # branches reaching to outer lobes
        for (lx, ly, lz, lr) in centres[1:4]:
            bx0, by0, bz0 = top[0], top[1] - H * 0.12, top[2]
            vs = [(bx0 - 0.06, by0, bz0), (bx0 + 0.06, by0, bz0), (bx0, by0, bz0 + 0.06), (lx, ly, lz)]
            bb.add(vs, [(0, 1, 3), (1, 2, 3), (2, 0, 3)], barkcol(0.6, 0, 1, 1))
    for k, (lx, ly, lz, lr) in enumerate(centres):
        base, shade = PALETTES[pal if k % 3 else pal2] if rnd.random() < 0.35 else PALETTES[pal]
        def col(v, lx=lx, ly=ly, lz=lz, lr=lr, base=base, shade=shade):
            up = clamp(0.5 + (v[1] - ly) / (2 * lr))
            sidev = ((v[0] - x) * SUN.x + (v[2] - z) * SUN.z) / max(R, 0.1)
            core = clamp(math.hypot(v[0] - x, v[2] - z) / max(R, 0.1))           # inner = AO
            c = mix(mul(shade, 0.75), base, clamp(up * 0.55 + clamp(0.5 + 0.5 * sidev) * 0.35 + core * 0.25))
            c = mix(c, (1.0, 0.86, 0.40), clamp(up - 0.8) * 0.5 * (pal != "green"))
            return mix(c, HAZE, haze)
        blob(bl, lx, ly, lz, lr * 1.1, lr * 0.85, lr * 1.1, col, rnd.random() * 30, sub=1, lumpy=0.38)

def build_trees(m_pine, m_leaf, m_bark):
    bn, bl, bb = Batch(), Batch(), Batch(); placed = []; rnd = random.Random(23)
    def can(x, z, R):
        if rect_d(x, z) < R + 2.0: return False
        if mill_d(x, z) < R + 2.5: return False
        if stream_dist(x, z) < R * 0.6 + 2.5: return False
        if x > -14 and x < 28 and 14 < z < 60 and rect_d(x, z) < 40 and not (z > 34 and abs(x - 12) > 14): return False  # +Z vista lane
        return not any(math.hypot(x - px, z - pz) < (R + pr) * 0.62 for px, pz, pr in placed)
    def plant(x, z, H, kind, warm=0.0):
        R = H * (0.26 if kind == "pine" else 0.38 if kind == "maple" else 0.3)
        if not can(x, z, R): return
        y = height(x, z)
        e = 1.5; slope = math.hypot(height(x + e, z) - height(x - e, z), height(x, z + e) - height(x, z - e)) / (2 * e)
        if slope > 0.9 or y > 95: return
        placed.append((x, z, R)); d = rect_d(x, z); haze = ss(50, 200, d) * 0.6; far = d > 75
        if kind == "pine": pine(bn, bb, x, y, z, H, R, haze, far, rnd, warm)
        else: broadleaf(bl, bb, x, y, z, H, R, haze, far, rnd, birch=(kind == "birch"))
    # 1) hub-framing tree line, 2-14 m beyond the yard edge (dense on W, S(-Z), E; corners only at +Z)
    for _ in range(900):
        side = random.random()
        if side < 0.32:   x, z = random.uniform(-30, -17), random.uniform(-30, 16)
        elif side < 0.6:  x, z = random.uniform(-25, 45), random.uniform(-31, -17)
        elif side < 0.85: x, z = random.uniform(37, 52), random.uniform(-30, 30)
        else:             x, z = random.choice((random.uniform(-32, -14), random.uniform(28, 50))), random.uniform(16, 40)
        d = rect_d(x, z); H = random.uniform(6, 12) * (0.8 + 0.03 * d)
        r = random.random()
        plant(x, z, H, "pine" if r < 0.5 else "maple" if r < 0.8 else "birch", warm=0.3)
    # 2) groves on the mid slopes and along the stream (painterly mixed autumn / evergreen)
    for _ in range(46):
        a = random.uniform(-math.pi, math.pi); rr = random.uniform(35, 120)
        cx, cz = CX + rr * math.cos(a), CZ + rr * math.sin(a)
        autumn = random.random() < (0.55 if rr < 80 else 0.25)
        for _ in range(random.randint(4, 12)):
            x, z = cx + random.gauss(0, 7), cz + random.gauss(0, 7)
            H = random.uniform(7, 15) * (1 + rect_d(x, z) / 200)
            plant(x, z, H, ("maple" if random.random() < 0.7 else "birch") if autumn and random.random() < 0.7 else "pine")
    for i in range(70):   # stream-side birches / maples
        sx, sz = random.choice(STREAM[1:12]); x, z = sx + random.uniform(-12, 12), sz + random.uniform(-12, 12)
        plant(x, z, random.uniform(6, 11), random.choice(["birch", "maple", "pine"]))
    # 3) dark pine skirts climbing the massif toward the snowline
    for _ in range(40):
        a = random.uniform(-math.pi, math.pi); rr = random.uniform(115, 175)
        cx, cz = CX + rr * math.cos(a), CZ + rr * math.sin(a)
        for _ in range(random.randint(3, 8)):
            plant(cx + random.gauss(0, 9), cz + random.gauss(0, 9), random.uniform(10, 16), "pine")
    print("trees", len(placed), "pine", bn.tris(), "leaf", bl.tris(), "bark", bb.tris())
    return (make_obj("Valley_Pines", bn.v, bn.f, bn.c, m_pine), make_obj("Valley_Canopies", bl.v, bl.f, bl.c, m_leaf, smooth=True),
            make_obj("Valley_Bark", bb.v, bb.f, bb.c, m_bark), placed)

# ================= rocks / outcrops =================
def build_rocks(mat, trees):
    bt = Batch(); n = 0
    def add_rock(x, z, s, slabs=1):
        nonlocal n
        if -14 < x < 30 and 14 < z < 55: return              # keep the +Z gate vista clean
        if rect_d(x, z) < s * 1.8 + 2.0 or mill_d(x, z) < s * 1.8 + 1.5 or stream_dist(x, z) < 1.8 + s * 0.6: return
        if any(math.hypot(x - px, z - pz) < pr * 0.6 + s for px, pz, pr in trees): return
        d = rect_d(x, z); haze = ss(60, 220, d) * 0.55
        y = height(x, z) - s * 0.3
        base = mix((0.47, 0.49, 0.54), (0.64, 0.58, 0.49), random.random())
        rot = random.random() * 3.14
        for k in range(slabs):                 # stacked weathered strata slabs, each smaller & offset
            sk = s * (1 - 0.22 * k); yk = y + s * 0.55 * k
            ox, oz = random.uniform(-0.25, 0.25) * s, random.uniform(-0.25, 0.25) * s
            def col(v, base=base, y0=yk, sk=sk, x0=x + ox, z0=z + oz, k=k):
                up = clamp((v[1] - y0) / (sk * 0.9))
                side = clamp(0.5 + 0.5 * ((v[0] - x0) * SUN.x + (v[2] - z0) * SUN.z) / sk)
                bnd = 0.5 + 0.5 * math.sin(v[1] * 5.0 + k)
                c = mix(mul(base, 0.42), mul(base, 1.05 - 0.12 * bnd), up * 0.6 + side * 0.4)
                moss = ss(0.55, 0.95, up) * clamp(0.4 + 0.8 * n2(v[0], v[2], 2.0, 3.0))
                c = mix(c, (0.26, 0.44, 0.12), clamp(moss) * 0.8)
                lich = ss(0.25, 0.45, n2(v[0] * 3, v[2] * 3, 1.0, 5.0)) * 0.4
                c = mix(c, (0.84, 0.62, 0.20), lich * (1 - ss(40, 90, d)))
                return mix(c, HAZE, haze)
            blob(bt, x + ox, yk, z + oz, sk * random.uniform(1.1, 1.6), sk * random.uniform(0.45, 0.7), sk * random.uniform(0.9, 1.3),
                 col, random.random() * 20, crag=0.3, sub=2 if s > 1.2 and d < 80 else 1, flat=1.0, lumpy=0.22)
        n += 1
    for _ in range(30):                        # outcrops on slopes and meadow
        a = random.uniform(-math.pi, math.pi); r = random.uniform(30, 130)
        cx, cz = CX + r * math.cos(a), CZ + r * math.sin(a)
        add_rock(cx, cz, random.uniform(1.6, 3.6) * (1 + r / 150), slabs=random.randint(2, 3))
        for _ in range(random.randint(2, 6)):
            add_rock(cx + random.gauss(0, 5), cz + random.gauss(0, 5), random.uniform(0.5, 1.6) * (1 + r / 150))
    for _ in range(45):                        # stream banks: mossy boulders
        sx, sz = random.choice(STREAM[1:13]); t = random.random()
        add_rock(sx + random.uniform(-6, 6), sz + random.uniform(-6, 6), random.uniform(0.4, 1.1))
    for _ in range(30):                        # boulders near the hub edge (grounding)
        x, z = random.uniform(-26, 48), random.choice((random.uniform(-26, -18), random.uniform(18, 30)))
        add_rock(x, z, random.uniform(0.4, 1.2), slabs=random.randint(1, 2))
    print("rocks", n, "tris", bt.tris())
    return make_obj("Valley_Rocks", bt.v, bt.f, bt.c, mat)

# ================= flora =================
FLOWER_COLS = [(0.97, 0.94, 0.84), (1.0, 0.78, 0.20), (0.60, 0.46, 0.90), (0.95, 0.36, 0.18), (0.98, 0.60, 0.72),
               (0.34, 0.50, 0.98), (0.86, 0.18, 0.26)]
STEM = (0.20, 0.40, 0.12); STEM_HI = (0.42, 0.60, 0.16); AMBER = (0.86, 0.62, 0.20)
def flower(bt, x, y, z, h, col, rnd):
    a = rnd.random() * 6.28; dx, dz = math.cos(a), math.sin(a); px, pz = -dz, dx; w = 0.014
    vs = [(x - px * w, y, z - pz * w), (x + px * w, y, z + pz * w), (x + dx * h * 0.2, y + h, z + dz * h * 0.2)]
    cs = [mul(STEM, 0.7), mul(STEM, 0.7), STEM_HI]; fs = [(0, 1, 2)]
    hx, hy, hz = vs[2]; pr = rnd.uniform(0.05, 0.08); rot = rnd.random() * 6.28
    o = len(vs); vs.append((hx, hy + 0.01, hz)); cs.append(mix(col, (0.55, 0.30, 0.10), 0.45))
    for i in range(6):
        pa = rot + i * 1.047; r = pr * (1.0 if i % 2 == 0 else 0.6)
        vs.append((hx + math.cos(pa) * r, hy + 0.02 + 0.02 * (i % 2), hz + math.sin(pa) * r)); cs.append(col)
    fs += [(o, o + 1 + (i + 1) % 6, o + 1 + i) for i in range(6)]
    bt.add(vs, fs, cs)
def tuft(bt, x, y, z, h, tipcol, rnd, blades=5, spread=0.14):
    rot = rnd.random() * 6.28
    for k in range(blades):
        a = rot + k * 2.39996 + rnd.uniform(-0.3, 0.3); ex, ez = math.cos(a), math.sin(a); px, pz = -ez, ex
        hh = h * rnd.uniform(0.7, 1.25); arc = spread * rnd.uniform(1.0, 2.2); w = 0.02 + 0.01 * rnd.random()
        p1 = (x + ex * arc * 0.35, y + hh * 0.6, z + ez * arc * 0.35); p2 = (x + ex * arc, y + hh * 0.9, z + ez * arc)
        vs = [(x - px * w, y, z - pz * w), (x + px * w, y, z + pz * w),
              (p1[0] - px * w * 0.6, p1[1], p1[2] - pz * w * 0.6), (p1[0] + px * w * 0.6, p1[1], p1[2] + pz * w * 0.6), p2]
        tc = tipcol if k == 0 else mix(STEM_HI, AMBER, rnd.uniform(0.2, 0.7))
        bt.add(vs, [(0, 1, 3, 2), (2, 3, 4)], [mul(STEM, 0.55), mul(STEM, 0.55), STEM_HI, STEM_HI, tc])
def build_flora(mat):
    bt = Batch(); rnd = random.Random(31)
    def ok(x, z): return rect_d(x, z) > 1.0 and mill_d(x, z) > 1.0 and stream_dist(x, z) > 1.8
    for _ in range(140):
        a = random.uniform(-math.pi, math.pi); r = random.uniform(16, 55)
        cx, cz = CX + r * math.cos(a), CZ + r * math.sin(a)
        col = random.choice(FLOWER_COLS); kind = random.random()
        for _ in range(random.randint(10, 22)):
            x, z = cx + random.gauss(0, 3.5), cz + random.gauss(0, 3.5)
            if not ok(x, z): continue
            y = height(x, z) - 0.04
            if kind < 0.55: flower(bt, x, y, z, random.uniform(0.25, 0.45), col, rnd)
            else: tuft(bt, x, y, z, random.uniform(0.3, 0.55), col, rnd, 5)
    for i in range(560):   # lush grassy banks along the stream
        sx, sz = STREAM[1 + i % 11]; tx, tz = STREAM[2 + i % 11]; t = random.random()
        x, z = sx + (tx - sx) * t, sz + (tz - sz) * t
        a = random.random() * 6.28; rr = random.uniform(2.2, 5.0); x += math.cos(a) * rr; z += math.sin(a) * rr
        if not ok(x, z) or rect_d(x, z) > 120: continue
        tuft(bt, x, height(x, z) - 0.04, z, random.uniform(0.35, 0.7), mix(STEM_HI, AMBER, 0.5), rnd, 4)
    print("flora tris", bt.tris())
    return make_obj("Valley_Wildflowers", bt.v, bt.f, bt.c, mat)

# ================= stream =================
def build_water(mat):
    pts = []
    for (ax, az), (bx, bz) in zip(STREAM, STREAM[1:]):
        n = max(4, int(math.hypot(bx - ax, bz - az) / 3))
        for k in range(n):
            t = k / n; pts.append((ax + (bx - ax) * t, az + (bz - az) * t))
    pts.append(STREAM[-1])
    sm = [pts[0]] + [((pts[i - 1][0] + 2 * pts[i][0] + pts[i + 1][0]) / 4, (pts[i - 1][1] + 2 * pts[i][1] + pts[i + 1][1]) / 4) for i in range(1, len(pts) - 1)] + [pts[-1]]
    verts, faces, cols = [], [], []; prev = 1e9
    for i, (x, z) in enumerate(sm):
        j = min(i + 1, len(sm) - 1); k = max(i - 1, 0)
        tx, tz = sm[j][0] - sm[k][0], sm[j][1] - sm[k][1]; l = math.hypot(tx, tz) or 1
        nx, nz = -tz / l, tx / l; w = 1.7 + 0.6 * n2(x, z, 9)
        y = max(height(x + nx * w, z + nz * w), height(x - nx * w, z - nz * w)) - 0.18
        if mill_d(x, z) < 6: y = min(y, -0.15)
        y = min(y, prev + 0.02) if i and sm[i][1] < sm[i - 1][1] else y
        prev = y
        d = rect_d(x, z); sp = 0.5 + 0.5 * n2(x, z, 4)
        mid = mix((0.16, 0.42, 0.46), (0.30, 0.58, 0.60), sp); edge = mix((0.44, 0.62, 0.56), (0.70, 0.82, 0.80), sp * 0.6)
        verts += [(x + nx * w, y, z + nz * w), (x, y, z), (x - nx * w, y, z - nz * w)]
        cols += [haze_col(edge, d, 80, 220, 0.5), haze_col(mid, d, 80, 220, 0.5), haze_col(edge, d, 80, 220, 0.5)]
        if i:
            o = 3 * i; faces += [(o - 3, o - 2, o + 1, o), (o - 2, o - 1, o + 2, o + 1)]
    return make_obj("Valley_Stream", verts, faces, cols, mat, smooth=True)

# ================= hamlet in the +Z saddle =================
def build_hamlet(mat):
    bt = Batch(); rnd = random.Random(5)
    a0 = math.pi / 2; r0 = 205
    sx, sz = CX + r0 * math.cos(a0), CZ + r0 * math.sin(a0)
    roofs = [(0.62, 0.16, 0.14), (0.30, 0.40, 0.50), (0.58, 0.22, 0.16), (0.24, 0.42, 0.44)]
    def house(x, z, w, dpt, h, rot, roofc, tower=False):
        ys = [height(x + ox, z + oz) for ox in (-w, w) for oz in (-w, w)]; y = min(ys) - 0.5
        ca, sa = math.cos(rot), math.sin(rot)
        def P(u, v, yy): return (x + u * ca - v * sa, yy, z + u * sa + v * ca)
        d = rect_d(x, z); hz = 0.45
        wall = haze_col((0.92, 0.86, 0.72), d, 60, 300, hz); wallsh = haze_col((0.62, 0.56, 0.50), d, 60, 300, hz)
        top = y + h + (max(ys) - min(ys))
        vs = [P(-w, -dpt, y), P(w, -dpt, y), P(w, dpt, y), P(-w, dpt, y), P(-w, -dpt, top), P(w, -dpt, top), P(w, dpt, top), P(-w, dpt, top)]
        bt.add(vs, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], [wallsh, wallsh, wallsh, wallsh, wall, wall, wall, wall])
        rh = w * (1.6 if tower else 0.9); o = 0.6
        rc = haze_col(roofc, d, 60, 300, hz); rcs = haze_col(mul(roofc, 0.55), d, 60, 300, hz)
        if tower:
            bt.add([P(-w - o, -dpt - o, top), P(w + o, -dpt - o, top), P(w + o, dpt + o, top), P(-w - o, dpt + o, top), P(0, 0, top + rh * 2.2)],
                   [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], [rcs, rcs, rcs, rcs, rc])
        else:
            vs = [P(-w - o, -dpt - o, top), P(w + o, -dpt - o, top), P(w + o, dpt + o, top), P(-w - o, dpt + o, top), P(0, -dpt - o, top + rh), P(0, dpt + o, top + rh)]
            bt.add(vs, [(0, 4, 5, 3), (1, 2, 5, 4), (0, 1, 4), (2, 3, 5)], [rcs, rcs, rc, rc, rc, rc])
            if rnd.random() < 0.7:
                cx_ = w * 0.5; bt.add([P(cx_ - 0.5, -0.5, top), P(cx_ + 0.5, -0.5, top), P(cx_ + 0.5, 0.5, top), P(cx_ - 0.5, 0.5, top),
                                       P(cx_ - 0.5, -0.5, top + rh + 1.5), P(cx_ + 0.5, -0.5, top + rh + 1.5), P(cx_ + 0.5, 0.5, top + rh + 1.5), P(cx_ - 0.5, 0.5, top + rh + 1.5)],
                                      [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)], wallsh)
    for i in range(13):
        x = sx + rnd.uniform(-26, 26); z = sz + rnd.uniform(-12, 14)
        house(x, z, rnd.uniform(3, 4.5), rnd.uniform(4, 6), rnd.uniform(4, 6), rnd.uniform(-0.4, 0.4) + (0 if i % 2 else 1.57), rnd.choice(roofs))
    house(sx + 4, sz + 2, 2.2, 2.2, 15, 0.2, (0.24, 0.42, 0.44), tower=True)     # chapel spire
    print("hamlet tris", bt.tris(), "at", round(sx, 1), round(height(sx, sz), 1), round(sz, 1))
    return make_obj("Valley_Hamlet", bt.v, bt.f, bt.c, mat)

# ======================================================
bpy.ops.wm.read_factory_settings(use_empty=True)
mats = dict(T=make_mat("M_Terrain", 0.93), S=make_mat("M_Granite", 0.88), R=make_mat("M_Rock", 0.86),
            P=make_mat("M_PineNeedles", 0.82), L=make_mat("M_AutumnCanopy", 0.75), K=make_mat("M_Bark", 0.9),
            F=make_mat("M_Wildflower", 0.78, double=True), W=make_mat("M_Stream", 0.15, double=True), H=make_mat("M_Hamlet", 0.85))
terrain = build_terrain(mats["T"])
spires = build_spires(mats["S"])
pines, canopies, bark, placed = build_trees(mats["P"], mats["L"], mats["K"])
rocks = build_rocks(mats["R"], placed)
flora = build_flora(mats["F"])
water = build_water(mats["W"])
hamlet = build_hamlet(mats["H"])
valley = [terrain, spires, pines, canopies, bark, rocks, flora, water, hamlet]

# ---- validation ----
tot = 0; report = []
for o in valley:
    t = sum(len(p.vertices) - 2 for p in o.data.polygons); tot += t; report.append((o.name, t, o.active_material.name)); print(o.name, t)
print("TOTAL TRIS", tot)
def gv(o):
    for v in o.data.vertices: yield v.co.x, v.co.z, -v.co.y
mx = max(y for x, y, z in gv(terrain) if RX0 - 1 <= x <= RX1 + 1 and RZ0 - 1 <= z <= RZ1 + 1)
mm = max([y for x, y, z in gv(terrain) if MX0 <= x <= MX1 and MZ0 <= z <= MZ1] + [-99])
bad_rect = sum(1 for o in valley[1:] for x, y, z in gv(o) if y > 0 and RX0 <= x <= RX1 and RZ0 <= z <= RZ1)
bad_mill = sum(1 for o in valley[1:] if o is not water for x, y, z in gv(o) if y > 0 and MX0 <= x <= MX1 and MZ0 <= z <= MZ1)
print("terrain max y in rect+1:", round(mx, 3), " in mill pad:", round(mm, 3), " non-terrain verts >0 in rect:", bad_rect, " in mill pad:", bad_mill)
with open(os.path.join(OUT, "metrics.txt"), "w") as f:
    for r in report: f.write("%s\t%d tris\t%s\n" % r)
    f.write("TOTAL %d tris, %d materials\nterrain max y rect+1m %.3f; mill pad %.3f; props verts>0 in rect %d; in mill pad %d\n" % (tot, len(mats), mx, mm, bad_rect, bad_mill))

bpy.ops.object.select_all(action='DESELECT')
for o in valley: o.select_set(True)
glb = os.path.join(OUT, "forge_valley.glb")
base_kw = dict(filepath=glb, export_format='GLB', use_selection=True, export_yup=True, export_apply=True, export_materials='EXPORT')
done = False
for extra in (dict(export_vertex_color='NAME', export_vertex_color_name='Col'), dict(export_vertex_color='ACTIVE'), dict(export_colors=True), {}):
    try:
        bpy.ops.export_scene.gltf(**base_kw, **extra); print("EXPORT OK with", extra); done = True; break
    except TypeError as e: print("export opt rejected", extra, e)
    except Exception as e: print("export failed", extra, e)
if not done: raise SystemExit("export failed")

if "--no-render" in sys.argv: sys.exit(0)
# ---------------- preview renders (stand-in proxies are NOT exported) ----------------
sc = bpy.context.scene
for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
    try: sc.render.engine = eng; break
    except Exception: pass
sc.render.resolution_x, sc.render.resolution_y = 1280, 720
try: sc.eevee.taa_render_samples = 12
except Exception: pass
sc.view_settings.view_transform = 'AgX'
w = bpy.data.worlds.new("Sky"); sc.world = w; w.use_nodes = True
bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value = (0.36, 0.56, 0.86, 1); bg.inputs[1].default_value = 0.8
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", 'SUN')); sc.collection.objects.link(sun)
sun.data.energy = 3.5; sun.data.color = (1.0, 0.92, 0.78)
sun.rotation_euler = Vector(B(-SUN.x, -SUN.y, -SUN.z)).to_track_quat('-Z', 'Y').to_euler()
proxy = make_mat("M_Proxy", 0.9)
def box(x0, x1, y0, y1, z0, z1, c):
    vs = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    return make_obj("proxy", vs, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], [c] * 8, proxy)
box(-15, 35, -0.05, 0, -15, 15, (0.62, 0.60, 0.55))
box(-4, 4, 0, 4.5, -8, -1, (0.35, 0.22, 0.15))
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.clip_end = 1500
def shoot(pos, tgt, lens, name):
    p, t = Vector(B(*pos)), Vector(B(*tgt)); cam.location = p
    cam.rotation_euler = (t - p).to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = lens
    sc.render.filepath = os.path.join(OUT, name); bpy.ops.render.render(write_still=True); print("rendered", name)
shoot((10, 1.7, 8), (10, 14, 100), 18, "preview_ground_+Z.png")
shoot((10, 1.7, 0), (-60, 10, -20), 18, "preview_ground_west.png")
shoot((-60, 45, -70), (15, 5, 15), 22, "preview_oblique.png")
