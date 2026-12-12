# Brann's Forge hub - sheltered mountain meadow landscape (stylized fantasy rework).
# Run: blender.exe -b --factory-startup --python build_valley.py -- --no-render
# All authoring is in Godot coords (X right, Y up, Z toward portal garden); converted to Blender (X,-Z,Y)
# and exported with +Y up so the GLB lands at identity world coordinates in Godot.
import bpy, math, random, os, sys
from mathutils import Vector, noise

OUT = os.path.dirname(os.path.abspath(__file__))
random.seed(7)
RX0, RX1, RZ0, RZ1 = -15.0, 35.0, -15.0, 15.0   # playable yard
CX, CZ = 10.0, 0.0                               # landscape centre

def clamp(t, a=0.0, b=1.0): return a if t < a else b if t > b else t
def ss(a, b, t):
    t = clamp((t - a) / (b - a)); return t * t * (3 - 2 * t)
def rect_d(x, z):
    dx = max(RX0 - x, 0.0, x - RX1); dz = max(RZ0 - z, 0.0, z - RZ1)
    return math.hypot(dx, dz)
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

# Stream polyline on the west side (Godot x,z)
STREAM = [(-150, -95), (-105, -70), (-72, -48), (-48, -36), (-34, -18), (-31, 2), (-36, 22), (-55, 44), (-85, 66), (-125, 92)]
def stream_dist(x, z):
    best = 1e9
    for (ax, az), (bx, bz) in zip(STREAM, STREAM[1:]):
        vx, vz = bx - ax, bz - az; t = clamp(((x - ax) * vx + (z - az) * vz) / (vx * vx + vz * vz))
        best = min(best, math.hypot(x - ax - vx * t, z - az - vz * t))
    return best

def height(x, z):
    d = rect_d(x, z)
    a = math.atan2(z - CZ, x - CX)
    h = -0.32 + 3.0 * ss(3.0, 42.0, d) ** 1.4 + 0.9 * fbm(x, z, 24) * ss(6, 26, d)
    # near/mid ridges 38-90m: bumps with saddles, lowered behind portals (+Z) and in two sightline gaps
    hillA = 17 + 13 * ang_noise(a, 1.7)
    hillA *= (1 - 0.72 * gauss_ang(a, math.pi / 2, 0.42)) * (1 - 0.6 * gauss_ang(a, -2.35, 0.25)) * (1 - 0.55 * gauss_ang(a, 0.25, 0.2))
    s = 44 + 14 * ang_noise(a, 4.2, 1.9)
    prof = ss(s - 10, s + 20, d) * (1 - 0.55 * ss(s + 28, s + 55, d))
    h += hillA * prof * (0.55 + 0.6 * fbm(x, z, 48, 4, 2.0))
    # second softer layer 70-100m with rocky knuckles
    s2 = 82 + 10 * ang_noise(a, 7.3)
    h += (10 + 9 * ang_noise(a, 2.9, 2.2)) * ss(s2 - 15, s2 + 15, d) * (0.6 + 0.5 * fbm(x, z, 60, 3, 5.0))
    h += 5.0 * ss(s2 - 5, s2 + 25, d) * ridged(x, z, 22, 3, 11.0) ** 3
    # distant rocky mountains 120-190m: broad massifs + sharpened crags and spires for a jagged skyline
    m0 = 118 + 12 * ang_noise(a, 9.1)
    mA = (52 + 40 * ang_noise(a, 6.6, 1.6)) * (1 - 0.35 * gauss_ang(a, math.pi / 2, 0.5))
    mprof = ss(m0 - 5, m0 + 62, d) ** 1.3
    h += mA * mprof * (0.4 + 0.8 * ridged(x, z, 85))
    crag = ridged(x, z, 34, 4, 17.0)
    h += (26 + 14 * ang_noise(a, 3.3, 3.1)) * mprof * crag ** 4          # knife ridges / peaks
    h += 7.0 * mprof * (abs(n2(x, z, 9, 21.0)) - 0.25)                     # broken rock faces
    # stream carve
    sd = stream_dist(x, z)
    h -= 0.9 * ss(6.0, 1.0, sd) * ss(3, 10, d)
    return h

def B(x, y, z): return (x, -z, y)   # Godot -> Blender

def make_obj(name, verts, faces, cols, mat, smooth=False):
    me = bpy.data.meshes.new(name); me.from_pydata([B(*v) for v in verts], [], faces); me.update()
    ca = me.color_attributes.new("Col", 'FLOAT_COLOR', 'POINT')
    flat = []
    for c in cols: flat += [clamp(c[0]) ** 2.2, clamp(c[1]) ** 2.2, clamp(c[2]) ** 2.2, 1.0]
    ca.data.foreach_set("color", flat)
    me.polygons.foreach_set("use_smooth", [smooth] * len(me.polygons))
    me.validate(clean_customdata=False); me.update()
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    return ob

def make_mat(name, rough, metal=0.0, spec=0.3, double=False, alpha=None):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; bsdf = nt.nodes["Principled BSDF"]
    vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "Col"
    nt.links.new(vc.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = rough; bsdf.inputs["Metallic"].default_value = metal
    m.use_backface_culling = not double
    return m

def mix(a, b, t): return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))
def mul(a, k): return tuple(c * k for c in a)
HAZE = (0.50, 0.66, 0.78)        # cool teal-blue aerial perspective
HAZE_NEAR = (0.58, 0.70, 0.66)   # soft green-teal for the mid ground
SUN = Vector((0.55, 0.62, -0.56)).normalized()   # baked key light direction (Godot coords)
def haze_col(c, d, a0=60, a1=200, k=0.72):
    c = mix(c, HAZE_NEAR, ss(30, 90, d) * 0.18)
    return mix(c, HAZE, ss(a0, a1, d) * k)

# ---------------- terrain ----------------
def build_terrain(mat):
    rings = [0.0, 6.0, 11.0]
    r = 13.0
    while r < 62: rings.append(r); r += 2.0
    while r < 206: rings.append(r); r *= 1.075
    rings.append(206.0)
    SEG = 256
    verts, cols, faces = [], [], []
    verts.append((CX, height(CX, CZ), CZ))
    for r in rings[1:]:
        for i in range(SEG):
            a = 2 * math.pi * i / SEG
            x, z = CX + r * math.cos(a), CZ + r * math.sin(a)
            verts.append((x, height(x, z), z))
    for i in range(SEG): faces.append((0, 1 + (i + 1) % SEG, 1 + i))
    for k in range(len(rings) - 2):
        b0, b1 = 1 + k * SEG, 1 + (k + 1) * SEG
        for i in range(SEG):
            j = (i + 1) % SEG
            faces.append((b0 + i, b0 + j, b1 + j, b1 + i))
    for (x, y, z) in verts:
        d = rect_d(x, z)
        e = 1.5 + d * 0.012
        hx0, hx1, hz0, hz1 = height(x - e, z), height(x + e, z), height(x, z - e), height(x, z + e)
        gx = (hx1 - hx0) / (2 * e); gz = (hz1 - hz0) / (2 * e)
        slope = clamp(math.hypot(gx, gz) / 1.4)
        nrm = Vector((-gx, 1.0, -gz)).normalized()
        lit = clamp(0.5 + 0.75 * (nrm.dot(SUN) - 0.55))           # baked sun/shade gradient
        cav = clamp((hx0 + hx1 + hz0 + hz1 - 4 * y) / (e * 1.2), -1, 1)   # + = hollow, - = crest
        # meadow: lush green, amber-gold dry patches, cool moss in hollows
        lush = (0.30, 0.47, 0.14); gold = (0.66, 0.56, 0.20); moss = (0.16, 0.32, 0.17)
        c = mix(lush, gold, clamp(0.38 + 1.0 * fbm(x, z, 30, 3, 8.0)) * 0.8)
        c = mix(c, moss, clamp(0.35 + fbm(x, z, 11, 2, 1.3)) * 0.45 + clamp(cav) * 0.35)
        c = mix(c, (0.62, 0.62, 0.22), clamp(-cav) * 0.3 * (1 - ss(60, 110, d)))   # sunlit crests glow
        c = mix(c, (0.20, 0.36, 0.26), ss(45, 100, d) * 0.55)                        # forested shoulders: blue-green
        # rock: warm/cool strata bands
        band = 0.5 + 0.5 * math.sin(y * 0.55 + 3.0 * fbm(x, z, 18, 2, 4.0))
        rock = mix((0.40, 0.40, 0.42), (0.60, 0.55, 0.48), band * 0.8 + 0.2 * clamp(0.5 + fbm(x, z, 6, 2, 9.0)))
        rock = mix(rock, (0.30, 0.32, 0.38), clamp(cav) * 0.5)                         # dark crevices
        rockiness = ss(0.42, 0.8, slope + 0.25 * fbm(x, z, 14, 2, 6.0)) + ss(108, 150, d) * 0.5
        c = mix(c, rock, clamp(rockiness))
        # atmospheric snow: altitude + wind-streaked, clings to gentler faces and hollows, blue in shade
        sn = y + 14 * fbm(x, z, 12, 3, 3.0) + 6 * clamp(cav)
        snow = ss(80, 98, sn) * (1 - ss(0.7, 0.98, slope - 0.15 * clamp(cav)))
        snowc = mix((0.70, 0.78, 0.92), (0.98, 0.97, 0.94), lit)
        c = mix(c, snowc, snow)
        sd = stream_dist(x, z)
        c = mix(c, (0.40, 0.37, 0.30), ss(4.0, 1.0, sd) * ss(3, 10, d) * 0.7)    # gravel bed
        c = mix(c, (0.24, 0.42, 0.20), ss(7.0, 3.5, sd) * ss(4.0, 5.0, sd) * ss(3, 10, d) * 0.5)  # lush bank
        shade = 0.72 + 0.42 * lit
        c = mul(c, shade)
        c = haze_col(c, d, 70, 200, 0.70)
        if d < 2.0: c = mix(c, (0.30, 0.28, 0.20), 0.4)                         # under-yard staging
        cols.append(c)
    return make_obj("Valley_Terrain", verts, faces, cols, mat, smooth=True)

# ---------------- props helpers ----------------
class Batch:
    def __init__(self): self.v, self.f, self.c = [], [], []
    def add(self, verts, faces, col):
        o = len(self.v); self.v += verts; self.f += [tuple(i + o for i in f) for f in faces]
        if isinstance(col, list): self.c += col
        else: self.c += [col(v) if callable(col) else col for v in verts]
    def tris(self): return sum(len(f) - 2 for f in self.f)

def cone(bt, x, y, z, rad, hgt, sides, col, rot):
    verts = [(x, y + hgt, z)] + [(x + rad * math.cos(rot + 2 * math.pi * i / sides), y, z + rad * math.sin(rot + 2 * math.pi * i / sides)) for i in range(sides)]
    faces = [(0, 1 + (i + 1) % sides, 1 + i) for i in range(sides)] + [tuple(1 + i for i in range(sides))]
    bt.add(verts, faces, col)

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
            ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
            nf += [(a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca)]
        fs = nf
    _ICO[sub] = (vs, fs); return _ICO[sub]

def blob(bt, x, y, z, rx, ry, rz, col_fn, subd_seed, crag=0.0, sub=1, flat=0.0):
    vs, fs = _sphere(sub)
    out = []
    sv = Vector((subd_seed, subd_seed * 0.3, 0))
    for p in vs:
        j = 1 + 0.28 * noise.noise(p * 1.7 + sv)
        if crag: j += crag * (abs(noise.noise(p * 3.1 + sv * 1.3)) - 0.3) + crag * 0.5 * max(0.0, p.dot(Vector((0.4, 0.8, 0.2)).normalized())) * noise.noise(p * 5 + sv)
        py = p.y
        if flat and py < -0.2: py = -0.2 + (py + 0.2) * 0.35        # flattened, embedded underside
        out.append((x + p.x * rx * j, y + py * ry * j, z + p.z * rz * j))
    bt.add(out, [(f[0], f[2], f[1]) for f in fs], col_fn)

KEEP = 3.0
def ok_spot(x, z, radius):
    return rect_d(x, z) > KEEP + radius + 0.3

# ---------------- trees ----------------
def fir(bt, x, y, z, H, R, haze, amber, snowy, rnd):
    """Irregular layered fir: tiers of drooping, star-cut bough skirts with lit tips and shaded cores."""
    rot = rnd.random() * 6.28
    lx, lz = rnd.uniform(-0.04, 0.04) * H, rnd.uniform(-0.04, 0.04) * H     # gentle lean
    trunk = mix((0.30, 0.20, 0.13), HAZE, haze)
    cone(bt, x, y, z, H * 0.045, H * 0.55, 5, trunk, rot)
    tiers = rnd.randint(5, 7)
    deep = mix((0.05, 0.14, 0.12), HAZE, haze * 0.9)
    mid_ = mix((0.10, 0.25, 0.15), HAZE, haze * 0.85)
    tipc = mix(mix((0.24, 0.42, 0.17), (0.55, 0.50, 0.20), amber), HAZE, haze * 0.75)
    snowc = mix((0.88, 0.92, 0.98), HAZE, haze * 0.5)
    for k in range(tiers):
        t = k / (tiers - 1)
        fy = 0.16 + 0.66 * t + rnd.uniform(-0.03, 0.03)
        rad = R * (1.0 - 0.80 * t ** 0.9) * rnd.uniform(0.86, 1.0)
        hgt = H * (0.30 - 0.08 * t)
        cx, cy, cz = x + lx * t, y + H * fy, z + lz * t
        n = max(5, int(9 - 3 * t)); rot += 0.7 + rnd.random()
        verts = [(cx, cy + hgt, cz), (cx, cy + hgt * 0.18, cz)]
        cols = [mix(mid_, snowc, snowy * 0.8), deep]
        for i in range(2 * n):
            a = rot + math.pi * i / n + rnd.uniform(-0.12, 0.12)
            if i % 2 == 0:   # bough tip, drooping
                rr = rad * rnd.uniform(0.82, 1.0); yy = cy - rad * rnd.uniform(0.18, 0.38)
            else:            # notch between boughs, tucked up and in
                rr = rad * rnd.uniform(0.5, 0.62); yy = cy + hgt * 0.12
            vx, vz = cx + rr * math.cos(a), cz + rr * math.sin(a)
            verts.append((vx, yy, vz))
            lit = clamp(0.5 + 0.6 * (math.cos(a) * SUN.x + math.sin(a) * SUN.z))
            c = mix(deep, tipc, (0.75 if i % 2 == 0 else 0.25) * (0.55 + 0.6 * lit))
            if i % 2 == 0: c = mix(c, snowc, snowy * 0.55)
            cols.append(c)
        m = 2 * n
        faces = [(0, 2 + (i + 1) % m, 2 + i) for i in range(m)] + [(1, 2 + i, 2 + (i + 1) % m) for i in range(m)]
        bt.add(verts, faces, cols)
    # leader spike
    top = y + H * (0.16 + 0.66) + H * 0.22
    cone(bt, x + lx, top - H * 0.12, z + lz, R * 0.12, H * 0.2, 4, mix(tipc, snowc, snowy * 0.5), rot)

def broadleaf(bt, x, y, z, H, R, haze, rnd):
    tint = rnd.uniform(-0.03, 0.03)
    cone(bt, x, y, z, H * 0.045, H * 0.6, 5, mix((0.42, 0.36, 0.28), HAZE, haze), rnd.random())
    for k in range(3):   # clustered rounded canopy lobes
        ox, oz = rnd.uniform(-0.35, 0.35) * R, rnd.uniform(-0.35, 0.35) * R
        sc = (1.0, 0.75, 0.6)[k]
        yy = y + H * (0.55 + 0.17 * k)
        def col(v, y0=yy, ry=H * 0.3 * sc, t=tint):
            up = clamp(0.5 + (v[1] - y0) / (2 * ry))
            side = clamp(0.5 + 0.5 * ((v[0] - x) * SUN.x + (v[2] - z) * SUN.z) / max(R, 0.1))
            c = mix((0.12 + t, 0.26 + t, 0.10), (0.48 + t, 0.62 + t, 0.20), up * 0.7 + side * 0.3)
            return mix(c, HAZE, haze)
        blob(bt, x + ox, yy, z + oz, R * 0.85 * sc, H * 0.3 * sc, R * 0.85 * sc, col, rnd.random() * 10)

def build_trees(mat):
    bt = Batch(); placed = []
    centres = []
    while len(centres) < 34:
        a = random.uniform(-math.pi, math.pi); r = random.uniform(32, 105)
        x, z = CX + r * math.cos(a), CZ + r * math.sin(a)
        d = rect_d(x, z)
        if d < 9 or stream_dist(x, z) < 6: continue
        if gauss_ang(a, math.pi / 2, 0.3) > 0.6 and d < 60: continue   # keep portal sightline open
        centres.append((x, z, random.randint(3, 11), random.uniform(4, 11)))
    # lone sentinel trees in the meadow
    for _ in range(14):
        a = random.uniform(-math.pi, math.pi); r = random.uniform(30, 55)
        centres.append((CX + r * math.cos(a), CZ + r * math.sin(a), 1, 1.0))
    # scattered stragglers climbing the far slopes toward the snowline
    for _ in range(22):
        a = random.uniform(-math.pi, math.pi); r = random.uniform(95, 135)
        centres.append((CX + r * math.cos(a), CZ + r * math.sin(a), random.randint(1, 3), 5.0))
    rnd = random.Random(23)
    for (cx, cz, n, spread) in centres:
        for _ in range(n):
            x, z = cx + random.gauss(0, spread), cz + random.gauss(0, spread)
            H = random.uniform(4.5, 11.0) * (1.0 if rect_d(x, z) > 25 else 0.75)
            R = H * random.uniform(0.24, 0.3)
            if not ok_spot(x, z, R) or stream_dist(x, z) < 4: continue
            if any(math.hypot(x - px, z - pz) < (R + pr) * 0.7 for px, pz, pr in placed): continue
            y = height(x, z) - 0.25
            e = 1.5; slope = math.hypot(height(x + e, z) - height(x - e, z), height(x, z + e) - height(x, z - e)) / (2 * e)
            if slope > 1.1: continue                                       # no trees on cliffs
            placed.append((x, z, R))
            d = rect_d(x, z); haze = ss(55, 150, d) * 0.55
            amber = (1 - ss(20, 50, d)) * 0.35
            snowy = ss(55, 85, y)
            if random.random() < 0.18 and d < 60: broadleaf(bt, x, y, z, H, R, haze, rnd)
            else: fir(bt, x, y, z, H, R, haze, amber, snowy, rnd)
    print("trees", len(placed), "tris", bt.tris())
    return make_obj("Valley_Trees", bt.v, bt.f, bt.c, mat), placed

# ---------------- rocks ----------------
def build_rocks(mat, trees):
    bt = Batch(); n = 0
    def add_rock(x, z, s):
        nonlocal n
        if not ok_spot(x, z, s * 1.6) or stream_dist(x, z) < 2.5 + s: return
        if any(math.hypot(x - px, z - pz) < pr + s for px, pz, pr in trees): return
        y = height(x, z) - s * 0.35; d = rect_d(x, z)
        base = mix((0.46, 0.46, 0.48), (0.62, 0.57, 0.50), random.random())
        haze = ss(70, 160, d) * 0.55
        def col(v, base=base, y0=y, s=s, x0=x, z0=z):
            up = clamp((v[1] - y0) / (s * 1.2))
            side = clamp(0.5 + 0.5 * ((v[0] - x0) * SUN.x + (v[2] - z0) * SUN.z) / s)
            c = mix(mul(base, 0.55), base, up * 0.6 + side * 0.4)                # dark base -> lit top
            moss = ss(0.35, 0.95, up) * 0.55 * (0.4 + 0.6 * n2(v[0], v[2], 2.5))
            c = mix(c, (0.30, 0.42, 0.16), clamp(moss))
            lich = ss(0.25, 0.45, n2(v[0] * 3, v[2] * 3, 1.0, 5.0)) * 0.35        # amber lichen flecks
            c = mix(c, (0.78, 0.60, 0.22), lich * (1 - ss(40, 90, d)))
            return mix(c, HAZE, haze)
        big = s > 1.3
        blob(bt, x, y, z, s * random.uniform(1.0, 1.6), s * random.uniform(0.6, 1.0), s * random.uniform(0.9, 1.4), col,
             random.random() * 20, crag=0.35, sub=2 if big else 1, flat=1.0)
        n += 1
    # scree fans at feet of slopes + meadow boulders
    for _ in range(26):
        a = random.uniform(-math.pi, math.pi); r = random.uniform(38, 120)
        cx, cz = CX + r * math.cos(a), CZ + r * math.sin(a)
        for _ in range(random.randint(3, 9)):
            add_rock(cx + random.gauss(0, 5), cz + random.gauss(0, 5), random.uniform(0.5, 2.4) * (1 + r / 120))
    for _ in range(40):
        a = random.uniform(-math.pi, math.pi); r = random.uniform(24, 60)
        add_rock(CX + r * math.cos(a), CZ + r * math.sin(a), random.uniform(0.4, 1.5))
    # stream-side stones
    for (ax, az), (bx, bz) in zip(STREAM[2:7], STREAM[3:8]):
        for _ in range(5):
            t = random.random(); x, z = ax + (bx - ax) * t, az + (bz - az) * t
            add_rock(x + random.choice((-1, 1)) * random.uniform(3.5, 5), z + random.uniform(-2, 2), random.uniform(0.35, 0.8))
    print("rocks", n, "tris", bt.tris())
    return make_obj("Valley_Rocks", bt.v, bt.f, bt.c, mat)

# ---------------- flora (wildflowers + grass tufts) ----------------
FLOWER_COLS = [(0.97, 0.95, 0.88), (1.0, 0.80, 0.24), (0.62, 0.50, 0.92), (0.95, 0.38, 0.22), (0.98, 0.62, 0.74),
               (0.36, 0.52, 0.98), (0.90, 0.24, 0.42)]
STEM = (0.22, 0.40, 0.13); STEM_HI = (0.40, 0.56, 0.18); AMBER = (0.86, 0.64, 0.22)

def flower(bt, x, y, z, h, col, rnd, scale=1.0):
    """Curving ribbon stem + leaf + cupped five/six-petal head with darker throat and raised centre."""
    a = rnd.random() * 6.28; bend = rnd.uniform(0.15, 0.35) * h
    dx, dz = math.cos(a), math.sin(a); px, pz = -dz, dx
    w = 0.012 * scale * (h / 0.4) ** 0.5
    pts = []
    for k in range(4):
        t = k / 3; b = bend * t * t
        pts.append((x + dx * b, y + h * t, z + dz * b))
    vs, cs, fs = [], [], []
    for k, p in enumerate(pts):
        ww = w * (1 - 0.4 * k / 3)
        vs += [(p[0] - px * ww, p[1], p[2] - pz * ww), (p[0] + px * ww, p[1], p[2] + pz * ww)]
        c = mix(mul(STEM, 0.7), STEM_HI, k / 3); cs += [c, c]
        if k: o = 2 * k; fs.append((o - 2, o - 1, o + 1, o))
    # leaf off the lower stem, arching outward
    lp = pts[1]; la = a + rnd.choice((-1.6, 1.6)); ll = h * 0.35
    lx, lz = math.cos(la), math.sin(la)
    o = len(vs)
    vs += [lp, (lp[0] + lx * ll * 0.5 - lz * ll * 0.12, lp[1] + ll * 0.25, lp[2] + lz * ll * 0.5 + lx * ll * 0.12),
           (lp[0] + lx * ll, lp[1] + ll * 0.1, lp[2] + lz * ll),
           (lp[0] + lx * ll * 0.5 + lz * ll * 0.12, lp[1] + ll * 0.25, lp[2] + lz * ll * 0.5 - lx * ll * 0.12)]
    cs += [mul(STEM, 0.8), STEM_HI, mix(STEM_HI, AMBER, 0.25), STEM]
    fs += [(o, o + 1, o + 2), (o, o + 2, o + 3)]
    # head
    hx, hy, hz = pts[-1]; pr = rnd.uniform(0.045, 0.075) * scale
    npet = rnd.choice((5, 5, 6)); rot = rnd.random() * 6.28
    tilt = 0.25
    throat = mix(mul(col, 0.55), (0.45, 0.18, 0.30), 0.25); tipc = mix(col, (1, 1, 1), 0.18)
    for i in range(npet):
        pa = rot + 2 * math.pi * i / npet
        ex, ez = math.cos(pa), math.sin(pa); qx, qz = -ez, ex
        lift = (ex * dx + ez * dz) * tilt * pr
        yb = hy + 0.004 * i * scale
        o = len(vs)
        vs += [(hx + ex * pr * 0.12, yb, hz + ez * pr * 0.12),
               (hx + ex * pr * 0.55 + qx * pr * 0.32, yb + pr * 0.18 + lift * 0.5, hz + ez * pr * 0.55 + qz * pr * 0.32),
               (hx + ex * pr, yb + pr * 0.42 + lift, hz + ez * pr),
               (hx + ex * pr * 0.55 - qx * pr * 0.32, yb + pr * 0.18 + lift * 0.5, hz + ez * pr * 0.55 - qz * pr * 0.32)]
        cs += [throat, col, tipc, col]
        fs += [(o, o + 1, o + 2), (o, o + 2, o + 3)]
    # raised pollen centre (small pyramid, above petal bases -> no coplanar overlap)
    cr = pr * 0.22; cy = hy + 0.03 * scale; o = len(vs)
    vs += [(hx, cy + cr * 0.6, hz)] + [(hx + cr * math.cos(rot + i * 2.094), cy - cr * 0.3, hz + cr * math.sin(rot + i * 2.094)) for i in range(3)]
    cs += [(1.0, 0.86, 0.30), (0.75, 0.48, 0.12), (0.75, 0.48, 0.12), (0.75, 0.48, 0.12)]
    fs += [(o, o + 2, o + 1), (o, o + 3, o + 2), (o, o + 1, o + 3)]
    bt.add(vs, fs, cs)

def tuft(bt, x, y, z, h, tipcol, rnd, blades=5, spread=0.12):
    """Arching grass blades: 2-segment ribbons tapering to amber/flower-coloured tips."""
    rot = rnd.random() * 6.28
    for k in range(blades):
        a = rot + k * 2.39996 + rnd.uniform(-0.3, 0.3)
        ex, ez = math.cos(a), math.sin(a); px, pz = -ez, ex
        hh = h * rnd.uniform(0.7, 1.25); arc = spread * rnd.uniform(1.0, 2.2); w = 0.016 + 0.01 * rnd.random()
        p1 = (x + ex * arc * 0.35, y + hh * 0.6, z + ez * arc * 0.35)
        p2 = (x + ex * arc, y + hh * rnd.uniform(0.85, 1.0), z + ez * arc)
        vs = [(x - px * w, y, z - pz * w), (x + px * w, y, z + pz * w),
              (p1[0] - px * w * 0.6, p1[1], p1[2] - pz * w * 0.6), (p1[0] + px * w * 0.6, p1[1], p1[2] + pz * w * 0.6), p2]
        tc = tipcol if k == 0 else mix(STEM_HI, AMBER, rnd.uniform(0.35, 0.8))
        cs = [mul(STEM, 0.6), mul(STEM, 0.6), STEM_HI, STEM_HI, tc]
        bt.add(vs, [(0, 1, 3, 2), (2, 3, 4)], cs)

def build_flora(mat):
    bt = Batch(); rnd = random.Random(31)
    for _ in range(110):
        a = random.uniform(-math.pi, math.pi); r = random.uniform(18, 60)
        cx, cz = CX + r * math.cos(a), CZ + r * math.sin(a)
        col = random.choice(FLOWER_COLS); col2 = random.choice(FLOWER_COLS); kind = random.random()
        for _ in range(random.randint(10, 26)):
            x, z = cx + random.gauss(0, 3.5), cz + random.gauss(0, 3.5)
            if rect_d(x, z) < KEEP + 0.5 or stream_dist(x, z) < 2: continue
            y = height(x, z) - 0.05; h = random.uniform(0.25, 0.5)
            if kind < 0.5:
                flower(bt, x, y, z, h, col if rnd.random() < 0.8 else col2, rnd)
                if rnd.random() < 0.4: tuft(bt, x + 0.08, y, z - 0.05, h * 0.6, mix(STEM_HI, AMBER, 0.6), rnd, 3)
            else:
                tuft(bt, x, y, z, h * 1.1, col, rnd, 5)
    print("flora tris", bt.tris())
    return make_obj("Valley_Wildflowers", bt.v, bt.f, bt.c, mat)

# ---------------- stream water ribbon ----------------
def build_water(mat):
    pts = []
    for (ax, az), (bx, bz) in zip(STREAM, STREAM[1:]):
        for k in range(8):
            t = k / 8; pts.append((ax + (bx - ax) * t, az + (bz - az) * t))
    pts.append(STREAM[-1])
    verts, faces, cols = [], [], []
    for i, (x, z) in enumerate(pts):
        j = min(i + 1, len(pts) - 1); k = max(i - 1, 0)
        tx, tz = pts[j][0] - pts[k][0], pts[j][1] - pts[k][1]; l = math.hypot(tx, tz) or 1
        nx, nz = -tz / l, tx / l; w = 1.6 + 0.5 * n2(x, z, 9)
        y = max(height(x + nx * w, z + nz * w), height(x - nx * w, z - nz * w), height(x, z)) + 0.12
        d = rect_d(x, z)
        sp = 0.5 + 0.5 * n2(x, z, 5)
        edge = mix((0.48, 0.70, 0.66), (0.86, 0.94, 0.95), sp * 0.6)          # shallow teal banks / glints
        c = haze_col(edge, d, 80, 170, 0.5)
        verts += [(x + nx * w, y, z + nz * w), (x - nx * w, y, z - nz * w)]; cols += [c, c]
        if i: o = 2 * i; faces.append((o - 2, o - 1, o + 1, o))
    return make_obj("Valley_Stream", verts, faces, cols, mat, smooth=True)

# ---------------- meadow_edge prop ----------------
def build_edge_prop(mat):
    bt = Batch(); rnd = random.Random(11)
    XL, ZL = 0.69, 0.37
    # dense arching grass, amber-tipped
    for _ in range(26):
        x, z = rnd.uniform(-0.6, 0.6), rnd.uniform(-0.28, 0.28)
        tuft(bt, x, 0.0, z, rnd.uniform(0.22, 0.5), mix(STEM_HI, AMBER, rnd.uniform(0.4, 0.9)), rnd, 4, 0.06)
    # broad low leaves for close-up foliage interest
    for _ in range(10):
        x, z = rnd.uniform(-0.55, 0.55), rnd.uniform(-0.24, 0.24); a = rnd.random() * 6.28; ll = rnd.uniform(0.1, 0.17)
        lx, lz = math.cos(a), math.sin(a)
        vs = [(x, 0.0, z), (x + lx * ll * 0.5 - lz * ll * 0.22, ll * 0.4, z + lz * ll * 0.5 + lx * ll * 0.22),
              (x + lx * ll, ll * 0.25, z + lz * ll), (x + lx * ll * 0.5 + lz * ll * 0.22, ll * 0.4, z + lz * ll * 0.5 - lx * ll * 0.22),
              (x + lx * ll * 0.5, ll * 0.48, z + lz * ll * 0.5)]
        bt.add(vs, [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], [mul(STEM, 0.7), STEM_HI, mix(STEM_HI, AMBER, 0.3), STEM_HI, (0.34, 0.52, 0.18)])
    # rich flowers on curving stems
    for i in range(16):
        x, z = rnd.uniform(-0.52, 0.52), rnd.uniform(-0.22, 0.22)
        flower(bt, x, 0.0, z, rnd.uniform(0.28, 0.55), FLOWER_COLS[i % len(FLOWER_COLS)], rnd, 1.25)
    bt.v = [(clamp(v[0], -XL, XL), v[1], clamp(v[2], -ZL, ZL)) for v in bt.v]
    print("meadow_edge tris", bt.tris())
    return make_obj("MeadowEdge", bt.v, bt.f, bt.c, mat)

# ======================================================
bpy.ops.wm.read_factory_settings(use_empty=True)
mT = make_mat("M_Terrain", 0.92); mR = make_mat("M_Rock", 0.85); mP = make_mat("M_Foliage", 0.8)
mW_ = None
mF = make_mat("M_Wildflower", 0.75, double=True); mW = make_mat("M_Stream", 0.12, double=True)
terrain = build_terrain(mT)
trees, placed = build_trees(mP)
rocks = build_rocks(mR, placed)
flora = build_flora(mF)
water = build_water(mW)
valley = [terrain, trees, rocks, flora, water]

# ---- validation ----
tot = 0
for o in valley:
    t = sum(len(p.vertices) - 2 for p in o.data.polygons); tot += t; print(o.name, t)
print("TOTAL TRIS", tot)
mx = -99
for v in terrain.data.vertices:
    x, y, z = v.co.x, v.co.z, -v.co.y
    if -16 <= x <= 36 and -16 <= z <= 16: mx = max(mx, y)
print("max terrain y in staging box", round(mx, 3))
for o in (trees, rocks):
    bad = 0
    for v in o.data.vertices:
        x, y, z = v.co.x, v.co.z, -v.co.y
        if y > 0 and RX0 - 3 < x < RX1 + 3 and RZ0 - 3 < z < RZ1 + 3: bad += 1
    print(o.name, "verts above 0 inside rect+3:", bad)

bpy.ops.object.select_all(action='DESELECT')
for o in valley: o.select_set(True)
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "forge_valley.glb"), export_format='GLB', use_selection=True, export_yup=True, export_apply=True)
print("EXPORTED forge_valley.glb")

edge = build_edge_prop(mF); edge.location = (0, 0, 0)
bpy.ops.object.select_all(action='DESELECT'); edge.select_set(True)
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "meadow_edge.glb"), export_format='GLB', use_selection=True, export_yup=True)
bpy.data.objects.remove(edge)
print("EXPORTED meadow_edge.glb")

if "--no-render" in sys.argv: sys.exit(0)
# ---------------- preview renders (context proxies are NOT exported) ----------------
sc = bpy.context.scene
for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
    try: sc.render.engine = eng; break
    except Exception: pass
sc.render.resolution_x, sc.render.resolution_y = 1280, 720
try: sc.eevee.taa_render_samples = 16
except Exception: pass
sc.view_settings.view_transform = 'AgX'
w = bpy.data.worlds.new("Sky"); sc.world = w; w.use_nodes = True
bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value = (0.42, 0.58, 0.82, 1); bg.inputs[1].default_value = 0.9
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", 'SUN')); sc.collection.objects.link(sun)
sun.data.energy = 4.0; sun.data.color = (1.0, 0.93, 0.80); sun.rotation_euler = (math.radians(50), 0, math.radians(35))
proxy = make_mat("M_Proxy", 0.9)
def box(x0, x1, y0, y1, z0, z1, c):
    vs = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    fs = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return make_obj("proxy", vs, fs, [c] * 8, proxy)
box(-15, 35, -0.05, 0, -15, 15, (0.52, 0.47, 0.36))                      # yard
box(-3, 3, 0, 3.5, -6, -2, (0.35, 0.22, 0.15))                            # smithy stand-in
for i in range(5):                                                         # portal fan stand-ins
    a = math.radians(-50 + 25 * i); px, pz = 10 * math.sin(a), 7 + 5 * math.cos(a) * 1.2
    box(px - 0.9, px + 0.9, 0, 3.0, pz - 0.15, pz + 0.15, (0.75, 0.55, 0.25))
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.clip_end = 1000
def shoot(pos, tgt, lens, name):
    p, t = Vector(B(*pos)), Vector(B(*tgt)); cam.location = p
    cam.rotation_euler = (t - p).to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = lens
    sc.render.filepath = os.path.join(OUT, name); bpy.ops.render.render(write_still=True); print("rendered", name)
shoot((-55, 38, -62), (12, 4, 10), 24, "preview_oblique.png")
shoot((0, 1.7, 2), (0, 2.6, 40), 18, "preview_gates_+Z.png")
shoot((10, 70, -150), (10, 0, 20), 30, "preview_high_south.png")
