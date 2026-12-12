# Brann's Forge - guild banner + festival garland builder (deterministic).
# Run: blender -b -t 3 --factory-startup --python-exit-code 1 -P src/build_banners.py
# Builds in Godot coords (X right, Y up, +Z viewer); converted to Blender (x,-z,y); exported export_yup=True.
import bpy, math, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "output")
os.makedirs(OUT, exist_ok=True)
TAU = math.tau

# ---------------------------------------------------------------- helpers
def ss(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)

def vnoise(h, w, cells, seed, octaves=4):
    r = np.random.default_rng(seed)
    out = np.zeros((h, w), np.float32); amp = 1.0; tot = 0.0
    for o in range(octaves):
        c = cells * (2 ** o)
        g = r.random((c + 1, c + 1)).astype(np.float32)
        ys = np.linspace(0, c, h, endpoint=False); xs = np.linspace(0, c, w, endpoint=False)
        y0 = ys.astype(int); x0 = xs.astype(int)
        fy = ys - y0; fx = xs - x0
        fy = fy * fy * (3 - 2 * fy); fx = fx * fx * (3 - 2 * fx)
        a = g[y0][:, x0]; b = g[y0][:, x0 + 1]; cc = g[y0 + 1][:, x0]; d = g[y0 + 1][:, x0 + 1]
        v = (a * (1 - fx) + b * fx) * (1 - fy)[:, None] + (cc * (1 - fx) + d * fx) * fy[:, None]
        out += v * amp; tot += amp; amp *= 0.5
    return out / tot

def blur(a, r):
    for axis in (0, 1):
        pad = [(r + 1, r) if k == axis else (0, 0) for k in range(2)]
        c = np.cumsum(np.pad(a, pad, mode="edge"), axis=axis)
        a = (c[2 * r + 1:] - c[:-2 * r - 1]) if axis == 0 else (c[:, 2 * r + 1:] - c[:, :-2 * r - 1])
        a = a / (2 * r + 1)
    return a

def lerp(col, c, m):
    c = np.asarray(c, np.float32)
    return col + (c - col) * m[..., None]

def poly_sdf(X, Y, pts):
    inside = np.zeros(X.shape, bool); d = np.full(X.shape, 1e9, np.float32)
    n = len(pts)
    for k in range(n):
        x1, y1 = pts[k]; x2, y2 = pts[(k + 1) % n]
        if y1 != y2:
            inside ^= ((y1 > Y) != (y2 > Y)) & (X < (x2 - x1) * (Y - y1) / (y2 - y1) + x1)
        ex, ey = x2 - x1, y2 - y1
        t = np.clip(((X - x1) * ex + (Y - y1) * ey) / (ex * ex + ey * ey), 0, 1)
        d = np.minimum(d, np.hypot(X - x1 - t * ex, Y - y1 - t * ey))
    return np.where(inside, -d, d)

def star_sdf(dx, dy, s):
    return (np.sqrt(np.abs(dx)) + np.sqrt(np.abs(dy))) ** 2 - s

def height_to_normal(h, strength):
    hb = blur(h, 1)
    gy, gx = np.gradient(hb)
    n = np.dstack([-gx * strength, -gy * strength, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return n * 0.5 + 0.5

def cavity_shade(col, h):
    cav = h - blur(h, 2)
    col = col * np.clip(1 + 1.1 * cav, 0.62, 1.15)[..., None]
    occ = np.clip(blur(h, 6) - h, 0, 0.5)
    return col * (1 - 0.55 * occ)[..., None]

def make_image(name, arr, noncolor=False):
    h, w = arr.shape[:2]
    img = bpy.data.images.new(name, w, h, alpha=False)
    rgba = np.ones((h, w, 4), np.float32); rgba[..., :3] = np.clip(arr, 0, 1)
    img.pixels.foreach_set(rgba.ravel())
    if noncolor:
        img.colorspace_settings.name = "Non-Color"
    img.update(); img.pack()
    return img

# palette (sRGB)
OXB_D = (0.20, 0.03, 0.05); OXB = (0.36, 0.06, 0.08); OXB_L = (0.50, 0.11, 0.11)
GOLD = (0.84, 0.63, 0.27); GOLD_D = (0.50, 0.32, 0.11); GOLD_L = (0.95, 0.80, 0.47)
IVORY = (0.93, 0.86, 0.68); GARNET = (0.62, 0.09, 0.12)
TEAL = (0.05, 0.36, 0.40); TEAL_D = (0.02, 0.18, 0.22); TEAL_L = (0.20, 0.56, 0.56)
OCHRE = (0.86, 0.56, 0.18); COPPER = (0.74, 0.36, 0.14); CARMINE = (0.66, 0.08, 0.13)

# banner outline (Godot metres)
YT, YTIP, NOTCH, HW0, HW1 = -0.07, -1.42, 0.30, 0.43, 0.37
RING_X = [-0.33, -0.165, 0.0, 0.165, 0.33]
GROM_Y = -0.092

# ---------------------------------------------------------------- textures
def banner_textures():
    W, H, PW = 640, 1024, 576
    j = np.arange(W, dtype=np.float32)[None, :]; i = np.arange(H, dtype=np.float32)[:, None]
    X = ((j + 0.5) / PW - 0.5) * 0.86 + 0 * i
    Y = -1.54 + (i + 0.5) / H * 1.54 + 0 * j
    px = 0.86 / PW
    aa = lambda s: np.clip(0.5 - s / px, 0, 1)
    ax = np.abs(X)
    tt = np.clip((YT - Y) / (YT - YTIP), 0, 1)
    hw = HW0 - (HW0 - HW1) * tt
    d_side = hw - ax; d_top = YT - Y
    cb = HW1 / math.hypot(HW1, NOTCH)
    d_bot = (Y - (YTIP + NOTCH * (1 - np.minimum(ax / HW1, 1)))) * cb
    d = np.minimum(np.minimum(d_side, d_top), d_bot)

    n1 = vnoise(H, W, 5, 1, 5); n2 = vnoise(H, W, 3, 2, 3); brush = vnoise(H, W, 26, 3, 2)
    col = np.zeros((H, W, 3), np.float32) + np.asarray(OXB_D, np.float32)
    col = lerp(col, OXB_L, np.clip(0.30 + 0.55 * n1 + 0.25 * (brush - 0.5), 0, 1))
    col = lerp(col, (0.42, 0.06, 0.15), n2 * 0.45)
    weave = 0.5 + 0.25 * np.sin(TAU * j / 3.1) + 0.25 * np.sin(TAU * i / 3.1)
    col *= (0.92 + 0.08 * weave)[..., None]
    col *= (1.05 - 0.14 * tt)[..., None]
    h = 0.06 * weave + 0 * X

    def put(c, m, hv):
        nonlocal col, h
        col = lerp(col, c, m); h = h + (hv - h) * m

    # top hem + grommet shadow + stitch
    hem = aa(d_top - 0.115)
    col = lerp(col, col * 0.70, hem); h = h + 0.12 * hem
    dash = (np.sin(X * TAU / 0.012) > 0).astype(np.float32)
    put(IVORY, aa(np.abs(d_top - 0.104) - 0.0016) * dash * 0.9, 0.35)
    put(GOLD, aa(np.abs(d_top - 0.126) - 0.005), 0.55)
    for gx in RING_X:
        r = np.hypot(X - gx, Y - GROM_Y)
        col *= (1 - 0.45 * aa(r - 0.024) * ss(0.024, 0.012, r))[..., None]
    # outer edge darkening + border braid
    col *= (0.68 + 0.32 * ss(0.0, 0.014, d))[..., None]
    diag = np.sin((X + Y) * TAU / 0.007)
    braid_c = lerp(np.zeros_like(col) + np.asarray(GOLD_D, np.float32), GOLD, 0.55 + 0.45 * diag)
    mb = aa(np.abs(d - 0.030) - 0.013)
    col = lerp(col, braid_c, mb); h = h + (0.55 + 0.15 * diag - h) * mb
    put(IVORY, aa(np.abs(d - 0.051) - 0.0025), 0.4)
    along = np.where(d_side <= np.minimum(d_top, d_bot), Y, X)
    q = ((along / 0.07) % 1.0 - 0.5) * 0.07
    across = d - 0.030
    put(IVORY, aa(np.abs(q) + np.abs(across) - 0.011) * (d_top > 0.02), 0.75)
    put(GARNET, aa(np.abs(q) + np.abs(across) - 0.004) * (d_top > 0.02), 0.6)

    # sunrise medallion
    Cy = -0.74
    R = np.hypot(X, Y - Cy); A = np.arctan2(Y - Cy, X)
    above = aa(Cy - Y)
    N = 18
    a = A / TAU * N; f = (a % 1.0) - 0.5; idx = np.floor(a).astype(int)
    long_ = (idx % 2) == 0
    L = np.where(long_, 0.335, 0.27)
    width = (TAU / N * 0.16) * 0.62 * np.clip((L - R) / (L - 0.16), 0, 1)
    sdf_ray = np.abs(f * TAU / N) * R - width / 2
    rmask = aa(sdf_ray) * (R > 0.15) * above
    ray_c = np.where(long_[..., None], np.asarray(GOLD, np.float32), np.asarray(COPPER, np.float32))
    ray_c = ray_c * (0.85 + 0.15 * np.sin(f * 40))[..., None]
    col = lerp(col, ray_c, rmask); h = h + (0.5 + 0.1 * np.sin(R * TAU / 0.005) - h) * rmask
    sun_c = lerp(np.zeros_like(col) + np.asarray((0.97, 0.80, 0.46), np.float32), OCHRE, np.clip(R / 0.15, 0, 1) ** 1.5)
    sun_c *= (0.9 + 0.1 * np.sin(R * TAU / 0.006))[..., None]
    sm = aa(R - 0.15) * above
    col = lerp(col, sun_c, sm); h = h + (0.7 - h) * sm
    put(GOLD_D, aa(np.abs(R - 0.15) - 0.004) * above, 0.8)
    put(GOLD, aa(np.abs(R - 0.37) - 0.003) * aa(Cy + 0.01 - Y), 0.5)
    for k, ang in enumerate(range(30, 151, 20)):
        sx, sy = 0.43 * math.cos(math.radians(ang)), Cy + 0.43 * math.sin(math.radians(ang))
        s = 0.042 if ang == 90 else 0.030
        put(IVORY, aa(star_sdf(X - sx, Y - sy, s) * 0.25), 0.75)
        put(GOLD, aa(np.hypot(X - sx, Y - sy) - 0.004), 0.85)
    for ang in range(40, 141, 20):
        sx, sy = 0.43 * math.cos(math.radians(ang)), Cy + 0.43 * math.sin(math.radians(ang))
        put(GOLD, aa(np.abs(X - sx) + np.abs(Y - sy) - 0.008), 0.6)
    put(GOLD, aa(np.abs(Y - Cy) - 0.004) * (ax < 0.34), 0.55)
    # anvil
    sc, ox, oy = 0.95, 0.038, -0.7665
    pts = [(-0.25, 0.045), (-0.12, 0.07), (0.17, 0.07), (0.17, 0.02), (0.10, 0.0), (0.06, -0.06),
           (0.07, -0.10), (0.15, -0.12), (0.15, -0.15), (-0.13, -0.15), (-0.13, -0.12), (-0.05, -0.10),
           (-0.04, -0.06), (-0.08, 0.0), (-0.12, 0.01), (-0.19, 0.03)]
    pts = [(ox + sc * x, oy + sc * y) for x, y in pts]
    sa = poly_sdf(X, Y, pts)
    satin = np.sin((X * 0.6 + Y) * TAU / 0.0045)
    grad = np.clip((Y - (oy - 0.15)) / 0.22, 0, 1)
    anv_c = lerp(np.zeros_like(col) + np.asarray(TEAL_D, np.float32), TEAL_L, grad ** 1.4 * 0.9)
    anv_c *= (0.88 + 0.12 * satin)[..., None]
    am = aa(sa)
    col = lerp(col, anv_c, am); h = h + (1.0 + 0.08 * satin - h) * am
    put(TEAL_L, aa(np.abs(Y - (oy + 0.07 * sc - 0.012)) - 0.004) * aa(sa + 0.01), 1.05)
    put(GOLD, aa(np.abs(sa) - 0.0055), 0.9)
    put(IVORY, aa(star_sdf(X + 0.05, Y + 0.655, 0.022) * 0.25), 1.1)
    put(GOLD, aa(np.abs(Y + 0.925) - 0.006) * (ax < 0.21), 0.7)
    # lower diamond band
    inner = d > 0.06
    for yl in (-0.985, -1.045):
        put(GOLD, aa(np.abs(Y - yl) - 0.003) * inner, 0.5)
    q = ((X / 0.06) % 1.0 - 0.5) * 0.06
    dy = Y + 1.015
    put(IVORY, aa(np.abs(q) + np.abs(dy) - 0.017) * inner, 0.7)
    put(TEAL, aa(np.abs(q) + np.abs(dy) - 0.007) * inner, 0.6)
    # tail lozenges + corner diamonds
    for sx_ in (-0.195, 0.195):
        lz = (np.abs(X - sx_) / 0.05 + np.abs(Y + 1.20) / 0.075 - 1) * 0.05
        put(TEAL_D, aa(lz), 0.7)
        put(GOLD, aa(np.abs(lz) - 0.004), 0.85)
        put(IVORY, aa(star_sdf(X - sx_, Y + 1.20, 0.016) * 0.25), 0.9)
        put(GOLD, aa(np.abs(X - sx_ * 1.5) + np.abs(Y + 0.27) - 0.014), 0.6)
        put(GARNET, aa(np.abs(X - sx_ * 1.5) + np.abs(Y + 0.27) - 0.005), 0.5)

    # trim strip (u > 0.9): lower half braid, upper half tassel threads
    sxs = (j - PW) / (W - PW)
    tw = sxs * 2 + i / 10.0
    strand = 0.5 + 0.5 * np.cos(TAU * tw)
    sel = (np.floor(tw) % 2)[..., None]
    sc_col = np.where(sel > 0.5, np.asarray(IVORY, np.float32), np.asarray(GOLD, np.float32))
    braid = sc_col * (0.45 + 0.55 * strand)[..., None]
    th = 0.5 + 0.5 * np.cos(TAU * sxs * 14 + 3 * vnoise(H, W, 8, 9, 2))
    thread = lerp(np.zeros_like(col) + np.asarray(GOLD_D, np.float32), GOLD_L, th * (0.6 + 0.4 * n1))
    strip_c = np.where((i < 512)[..., None], braid, thread)
    strip_h = np.where(i < 512, strand, th)
    msk = (j >= PW) + 0 * i
    col = np.where(msk[..., None], strip_c, col); h = np.where(msk, strip_h, h)

    col = cavity_shade(col, h)
    return col, height_to_normal(h, 1.6)

def metal_textures(base, patina, gild, seed):
    S = 256
    j = np.arange(S, dtype=np.float32)[None, :]; i = np.arange(S, dtype=np.float32)[:, None]
    u = j / S + 0 * i; v = i / S + 0 * j
    n = vnoise(S, S, 6, seed, 5)
    # upper half: acorn-cap scales; lower half: smooth cast metal
    su = u * 24; sv = (v - 0.5) * 2 * 10
    off = (np.floor(sv) % 2) * 0.5
    fu = (su + off) % 1.0 - 0.5; fv = sv % 1.0 - 0.5
    scale_h = np.clip(1 - (fu * fu * 2.2 + (fv + 0.15) ** 2 * 2.6), 0, 1)
    top = v >= 0.5
    h = np.where(top, scale_h, 0.15 * n)
    groove = np.where(top, ss(0.35, 0.0, scale_h), ss(0.55, 0.8, n) * 0.6)
    col = np.zeros((S, S, 3), np.float32) + np.asarray(base, np.float32)
    col = lerp(col, gild, np.where(top, ss(0.5, 0.95, scale_h), ss(0.45, 0.2, n)) * 0.7)
    col = lerp(col, patina, np.clip(groove * (0.6 + 0.6 * n), 0, 1))
    col = cavity_shade(col, h)
    rough = 0.36 + 0.42 * groove + 0.08 * n
    metal = 1.0 - 0.85 * groove
    mr = np.dstack([np.ones_like(rough), rough, metal])
    return col, height_to_normal(h, 2.0), mr

def oak_texture():
    W, H = 128, 256
    j = np.arange(W, dtype=np.float32)[None, :]; i = np.arange(H, dtype=np.float32)[:, None]
    n = vnoise(H, W, 4, 21, 4)
    grain = 0.5 + 0.5 * np.sin(TAU * (j / W * 9 + 1.6 * n) + 0 * i)
    col = lerp(np.zeros((H, W, 3), np.float32) + np.asarray((0.30, 0.17, 0.08), np.float32), (0.58, 0.37, 0.17), grain ** 2 * 0.8 + 0.2 * n)
    return col

def garland_textures():
    W, H = 768, 512
    j = np.arange(W, dtype=np.float32)[None, :]; i = np.arange(H, dtype=np.float32)[:, None]
    col = np.zeros((H, W, 3), np.float32); h = np.zeros((H, W), np.float32)
    n1 = vnoise(H, W, 8, 31, 5)
    FW, FL = GF_W, GF_L
    pxm = FW / 248.0
    aa = lambda s: np.clip(0.5 - s / pxm, 0, 1)
    themes = [  # canvas, canvas light, motif, accent
        (TEAL_D, TEAL, GOLD, IVORY),
        ((0.40, 0.03, 0.07), CARMINE, IVORY, GOLD),
        ((0.62, 0.36, 0.08), OCHRE, (0.40, 0.05, 0.08), TEAL),
    ]
    for c, (cd, cl, mot, acc) in enumerate(themes):
        j0 = c * 256
        X = ((j - j0 - 4) / 248.0 - 0.5) * FW + 0 * i
        T = (1 - (i - 68) / 440.0) * FL + 0 * j     # metres down from rope
        sl = (slice(None), slice(j0, j0 + 256))
        cc = lerp(np.zeros((H, W, 3), np.float32) + np.asarray(cd, np.float32), cl, np.clip(0.35 + 0.6 * n1, 0, 1))
        weave = 0.5 + 0.25 * np.sin(TAU * j / 3.0) + 0.25 * np.sin(TAU * i / 3.0)
        cc *= (0.92 + 0.08 * weave)[..., None]
        hh = 0.06 * weave + 0 * X
        hwid = 0.5 * FW * (1 - np.clip(T / FL, 0, 1))
        cs = FL / math.hypot(FL, FW / 2)
        dd = np.minimum((hwid - np.abs(X)) * cs, T)
        def put(cv, m, hv):
            nonlocal cc, hh
            cc = lerp(cc, cv, m); hh = hh + (hv - hh) * m
        cc = lerp(cc, cc * 0.7, aa(T - 0.03))
        put(IVORY, aa(np.abs(T - 0.024) - 0.0013) * (np.sin(X * TAU / 0.01) > 0), 0.3)
        cc *= (0.7 + 0.3 * ss(0, 0.01, dd))[..., None]
        diag = np.sin((X + T) * TAU / 0.006)
        put(np.asarray(GOLD, np.float32) * (0.8 + 0.2 * diag)[..., None], aa(np.abs(dd - 0.017) - 0.0075) * (T > 0.034), 0.6)
        put(acc, aa(np.abs(dd - 0.031) - 0.0018) * (T > 0.045), 0.4)
        my = 0.115
        if c == 0:
            put(mot, aa(star_sdf(X, T - my, 0.05) * 0.3), 0.9)
            put(acc, aa(star_sdf(X, T - my, 0.012) * 0.3), 1.0)
        elif c == 1:
            R = np.hypot(X, T - my); A = np.arctan2(T - my, X)
            fr = ((A / TAU * 12) % 1.0) - 0.5
            put(mot, aa(np.abs(fr * TAU / 12) * R - 0.012 * np.clip((0.055 - R) / 0.03, 0, 1)) * (R > 0.02), 0.6)
            put(acc, aa(R - 0.024), 0.8)
            put(mot, aa(R - 0.012), 0.9)
        else:
            put(mot, aa((np.abs(X) / 0.04 + np.abs(T - my) / 0.055 - 1) * 0.04), 0.8)
            put(acc, aa(np.abs(X) + np.abs(T - my) - 0.014), 0.9)
            put(GOLD, aa(np.abs((np.abs(X) / 0.04 + np.abs(T - my) / 0.055 - 1) * 0.04) - 0.003), 0.9)
        for dy_ in (0.19, 0.235):
            put(mot, aa(np.abs(X) + np.abs(T - dy_) - 0.008), 0.6)
        col[sl] = cc[sl]; h[sl] = hh[sl]
    # rope strip rows 0..63: along = u, around = v
    tw = j / 9.0 + i / 64.0 * 3
    strand = 0.5 + 0.5 * np.cos(TAU * tw)
    sel = (np.floor(tw) % 3)[..., None]
    rc = np.where(sel < 0.5, np.asarray(GOLD, np.float32), np.where(sel < 1.5, np.asarray(IVORY, np.float32) * 0.9, np.asarray(CARMINE, np.float32)))
    rc = rc * (0.45 + 0.55 * strand)[..., None]
    rows = (i < 64) + 0 * j
    col = np.where(rows[..., None], rc, col); h = np.where(rows, strand, h)
    col = cavity_shade(col, h)
    return col, height_to_normal(h, 1.6)

def glow_texture():
    W, H = 64, 128
    j = np.arange(W, dtype=np.float32)[None, :]; i = np.arange(H, dtype=np.float32)[:, None]
    v = i / H; u = j / W
    core = np.exp(-((v - 0.45) / 0.28) ** 2) * (0.85 + 0.15 * np.cos(TAU * u * 6))
    col = lerp(np.zeros((H, W, 3), np.float32) + np.asarray((0.80, 0.36, 0.10), np.float32), (1.0, 0.78, 0.42), core)
    return col

# ---------------------------------------------------------------- mesh builder
class MB:
    def __init__(s):
        s.v = []; s.w = []; s.f = []
    def vert(s, p, w=(0.0, 0.0)):
        s.v.append(tuple(float(c) for c in p)); s.w.append(w); return len(s.v) - 1
    def face(s, idx, mat, uvs, smooth=True):
        s.f.append((idx, mat, uvs, smooth))

def V(*a): return np.array(a, dtype=np.float64)
def nrm(a): return a / max(np.linalg.norm(a), 1e-12)

def lathe(mb, prof, n, origin, axis, ref, mat, uvf, smooth=True, w=None):
    axis = nrm(V(*axis)); ref = nrm(V(*ref)); bi = np.cross(axis, ref); origin = V(*origin)
    rings = []
    for pi, (a, r) in enumerate(prof):
        ring = []
        for k in range(n + 1):
            th = TAU * k / n
            p = origin + axis * a + r * (math.cos(th) * ref + math.sin(th) * bi)
            ring.append(mb.vert(p, w(p) if w else (0.0, 0.0)))
        rings.append(ring)
    m = len(prof) - 1
    for pi in range(m):
        for k in range(n):
            a0, a1 = rings[pi][k], rings[pi][k + 1]; b0, b1 = rings[pi + 1][k], rings[pi + 1][k + 1]
            u0, u1 = k / n, (k + 1) / n; t0, t1 = pi / m, (pi + 1) / m
            if prof[pi + 1][1] == 0:
                mb.face([a0, a1, b0], mat, [uvf(u0, t0), uvf(u1, t0), uvf((u0 + u1) / 2, t1)], smooth)
            elif prof[pi][1] == 0:
                mb.face([a0, b1, b0], mat, [uvf((u0 + u1) / 2, t0), uvf(u1, t1), uvf(u0, t1)], smooth)
            else:
                mb.face([a0, a1, b1, b0], mat, [uvf(u0, t0), uvf(u1, t0), uvf(u1, t1), uvf(u0, t1)], smooth)

def tube(mb, pts, radius, n, mat, uvf, caps=True, smooth=True, w=None):
    pts = [V(*p) for p in pts]; m = len(pts)
    T = [nrm(pts[min(k + 1, m - 1)] - pts[max(k - 1, 0)]) for k in range(m)]
    up = V(0, 0, 1) if abs(T[0][2]) < 0.9 else V(1, 0, 0)
    N = nrm(up - T[0] * np.dot(up, T[0]))
    L = [0.0]
    for k in range(1, m): L.append(L[-1] + np.linalg.norm(pts[k] - pts[k - 1]))
    rings = []
    for k in range(m):
        N = nrm(N - T[k] * np.dot(N, T[k])); B = np.cross(T[k], N)
        ring = []
        for q in range(n + 1):
            th = TAU * q / n
            p = pts[k] + radius * (math.cos(th) * N + math.sin(th) * B)
            ring.append(mb.vert(p, w(p) if w else (0.0, 0.0)))
        rings.append(ring)
    for k in range(m - 1):
        for q in range(n):
            mb.face([rings[k][q], rings[k][q + 1], rings[k + 1][q + 1], rings[k + 1][q]], mat,
                    [uvf(q / n, L[k] / L[-1]), uvf((q + 1) / n, L[k] / L[-1]), uvf((q + 1) / n, L[k + 1] / L[-1]), uvf(q / n, L[k + 1] / L[-1])], smooth)
    if caps:
        for k, rev in ((0, True), (m - 1, False)):
            idx = rings[k][:n]
            uvs = [uvf(q / n, 0.5) for q in range(n)]
            if rev: idx = idx[::-1]; uvs = uvs[::-1]
            mb.face(idx, mat, uvs, False)

def torus(mb, center, axis, ref, R, r, nseg, nside, mat, uvf, w=None):
    axis = nrm(V(*axis)); ref = nrm(V(*ref)); bi = np.cross(axis, ref); c = V(*center)
    grid = []
    for a in range(nseg + 1):
        ph = TAU * a / nseg
        D = math.cos(ph) * ref + math.sin(ph) * bi
        row = []
        for b in range(nside + 1):
            th = TAU * b / nside
            p = c + R * D + r * (math.cos(th) * D + math.sin(th) * axis)
            row.append(mb.vert(p, w(p) if w else (0.0, 0.0)))
        grid.append(row)
    for a in range(nseg):
        for b in range(nside):
            mb.face([grid[a][b], grid[a + 1][b], grid[a + 1][b + 1], grid[a][b + 1]], mat,
                    [uvf(a / nseg, b / nside), uvf((a + 1) / nseg, b / nside), uvf((a + 1) / nseg, (b + 1) / nside), uvf(a / nseg, (b + 1) / nside)])

def build_object(name, mb, mats):
    me = bpy.data.meshes.new(name)
    verts = [(p[0], -p[2], p[1]) for p in mb.v]
    me.from_pydata(verts, [], [f[0] for f in mb.f])
    for m in mats: me.materials.append(m)
    uv1 = me.uv_layers.new(name="UVMap"); uv2 = me.uv_layers.new(name="UV2")
    for poly, (idx, mat, uvs, smooth) in zip(me.polygons, mb.f):
        poly.material_index = mat; poly.use_smooth = smooth
        for li, vi, uv in zip(poly.loop_indices, idx, uvs):
            uv1.data[li].uv = uv
            uv2.data[li].uv = mb.w[vi]
    me.validate(); me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob

def make_mat(name, base_img=None, base_col=None, normal_img=None, mr_img=None, rough=0.8, metal=0.0,
             emis_img=None, emis_strength=0.0, double=False, spec=0.4):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    def tex(img):
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = img; return t
    if base_img:
        t = tex(base_img); nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
        if emis_img is base_img:
            nt.links.new(t.outputs["Color"], b.inputs["Emission Color"])
    elif base_col:
        b.inputs["Base Color"].default_value = (*base_col, 1)
    if normal_img:
        t = tex(normal_img); nm = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(t.outputs["Color"], nm.inputs["Color"]); nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    if mr_img:
        t = tex(mr_img); sp = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(t.outputs["Color"], sp.inputs["Color"])
        nt.links.new(sp.outputs["Green"], b.inputs["Roughness"]); nt.links.new(sp.outputs["Blue"], b.inputs["Metallic"])
    else:
        b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    b.inputs["Specular IOR Level"].default_value = spec
    if emis_strength:
        b.inputs["Emission Strength"].default_value = emis_strength
    m.use_backface_culling = not double
    return m

def export(path, obs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs: o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    kw = dict(filepath=path, export_format="GLB", export_yup=True, use_selection=True, export_apply=True,
              export_texcoords=True, export_normals=True, export_tangents=False, export_materials="EXPORT",
              export_image_format="AUTO", export_animations=False, export_cameras=False, export_lights=False)
    try:
        bpy.ops.export_scene.gltf(**kw, export_vertex_color="NONE")
    except TypeError:
        bpy.ops.export_scene.gltf(**kw)

def tri_count(mb):
    return sum(len(f[0]) - 2 for f in mb.f)

# ---------------------------------------------------------------- banner
def banner_weight(p):
    return (float(np.clip((-p[1] - 0.11) / 1.35, 0, 1)), 0.0)

def build_banner():
    col, nor = banner_textures()
    cloth_mat = make_mat("GuildBanner_Cloth", make_image("guild_banner_albedo", col),
                         normal_img=make_image("guild_banner_normal", nor, True), rough=0.84, double=True, spec=0.3)
    bc, bn, bmr = metal_textures((0.56, 0.37, 0.18), (0.20, 0.45, 0.40), (0.78, 0.58, 0.28), 41)
    bronze = make_mat("GuildBanner_Bronze", make_image("guild_bronze_albedo", bc),
                      normal_img=make_image("guild_bronze_normal", bn, True), mr_img=make_image("guild_bronze_mr", bmr, True))
    oak = make_mat("GuildBanner_Oak", make_image("guild_oak_albedo", oak_texture()), rough=0.62)
    mb = MB(); CL, BR, OK = 0, 1, 2
    UW = 576 / 640
    C_, R_ = 24, 36

    def cloth_pos(s, t):
        hw = HW0 - (HW0 - HW1) * t
        x = s * hw
        yb = YTIP + NOTCH * (1 - abs(s))
        y = YT + t * (yb - YT)
        a = t ** 1.15
        z = a * (0.032 * math.sin(s * math.pi * 2.2 + 0.7) + 0.011 * math.sin(s * math.pi * 4.6 + t * 5.0)) + 0.02 * a * a
        x *= 1 - 0.012 * a
        return (x, y, z), (s * hw, y)

    grid = []; flat = []
    for r in range(R_ + 1):
        row = []; frow = []
        for c in range(C_ + 1):
            p, fp = cloth_pos(-1 + 2 * c / C_, r / R_)
            row.append(mb.vert(p, banner_weight(p))); frow.append(fp)
        grid.append(row); flat.append(frow)
    uvc = lambda fp: ((fp[0] / 0.86 + 0.5) * UW, (fp[1] + 1.54) / 1.54)
    for r in range(R_):
        for c in range(C_):
            ids = [grid[r][c], grid[r + 1][c], grid[r + 1][c + 1], grid[r][c + 1]]
            fps = [flat[r][c], flat[r + 1][c], flat[r + 1][c + 1], flat[r][c + 1]]
            mb.face(ids, CL, [uvc(f) for f in fps])
    P = lambda r, c: mb.v[grid[r][c]]
    braid_uv = lambda u, v: (UW + 0.004 + u * (1 - UW - 0.008), 0.004 + v * 0.49)
    thread_uv = lambda u, v: (UW + 0.004 + u * (1 - UW - 0.008), 0.51 + v * 0.48)
    half = C_ // 2
    edges = [[P(r, 0) for r in range(0, R_ + 1, 2)],
             [P(R_, c) for c in range(0, half + 1, 2)],
             [P(R_, c) for c in range(C_, half - 1, -2)],
             [P(r, C_) for r in range(0, R_ + 1, 2)]]
    for e in edges:
        tube(mb, e, 0.0075, 5, CL, braid_uv, caps=True, w=banner_weight)
    # tassels: big ones at tips, small fringe along V edges, bead at notch
    def tassel(top, length, rad, n):
        x, y, z = top
        head = [(0, rad * 0.35), (length * 0.06, rad * 0.75), (length * 0.16, rad * 0.85), (length * 0.24, rad * 0.5), (length * 0.28, rad * 0.55)]
        skirt = [(length * 0.28, rad * 0.55), (length * 0.6, rad * 0.85), (length * 0.92, rad), (length, 0.0)]
        lathe(mb, head, n, (x, y, z), (0, -1, 0), (1, 0, 0), CL, braid_uv, w=banner_weight)
        lathe(mb, skirt, n, (x, y, z), (0, -1, 0), (1, 0, 0), CL, thread_uv, w=banner_weight)
    for c in (0, C_):
        tp = P(R_, c); tassel((tp[0], tp[1] - 0.004, tp[2]), 0.116, 0.024, 8)
    for c in (3, 6, 9, C_ - 9, C_ - 6, C_ - 3):
        tp = P(R_, c); tassel((tp[0], tp[1] - 0.003, tp[2]), 0.06, 0.011, 6)
    tp = P(R_, half); tassel((tp[0], tp[1] - 0.003, tp[2]), 0.085, 0.016, 6)
    # rod + mounts
    lp = lambda u, v: (0.08 + u * 0.84, 0.04 + v * 0.40)       # smooth cast region
    cap = lambda u, v: (u, 0.52 + v * 0.46)                      # scale/acorn cap region
    tube(mb, [(-0.5, 0, 0), (0.5, 0, 0)], 0.016, 12, OK, lambda u, v: (u, v), caps=True)
    for sgn in (-1, 1):
        ax = (sgn, 0, 0)
        o = (sgn * 0.495, 0, 0)
        lathe(mb, [(-0.006, 0.0), (-0.004, 0.019), (0.004, 0.023), (0.012, 0.016), (0.016, 0.026), (0.03, 0.031), (0.040, 0.030), (0.046, 0.022)],
              12, o, ax, (0, 1, 0), BR, cap)
        lathe(mb, [(0.044, 0.023), (0.058, 0.025), (0.072, 0.021), (0.085, 0.012), (0.092, 0.004), (0.097, 0.0)], 12, o, ax, (0, 1, 0), BR, lp)
        cx = sgn * 0.43
        lathe(mb, [(-0.013, 0.0172), (-0.011, 0.023), (-0.004, 0.025), (0.004, 0.025), (0.011, 0.023), (0.013, 0.0172)], 10, (cx, 0, 0), (1, 0, 0), (0, 1, 0), BR, lp)
        tube(mb, [(cx, 0.02, 0), (cx, 0.09, 0), (cx - sgn * 0.004, 0.13, 0), (cx, 0.152, 0)], 0.0055, 6, BR, lp, caps=False)
        torus(mb, (cx, 0.174, 0), (0, 0, 1), (1, 0, 0), 0.021, 0.0055, 12, 5, BR, lp)
        lathe(mb, [(0, 0.0), (0.008, 0.012), (0.016, 0.0)], 8, (cx, 0.012, 0), (0, 1, 0), (1, 0, 0), BR, lp)
    for gx in RING_X:
        torus(mb, (gx, -0.035, 0), (1, 0, 0), (0, 1, 0), 0.060, 0.0048, 12, 4, BR, lp)
        torus(mb, (gx, GROM_Y, 0), (0, 0, 1), (1, 0, 0), 0.0165, 0.0042, 8, 4, BR, lp)
    ob = build_object("GuildBanner", mb, [cloth_mat, bronze, oak])
    export(os.path.join(OUT, "guild_banner.glb"), [ob])
    vs = np.array(mb.v)
    return tri_count(mb), vs.min(0), vs.max(0)

# ---------------------------------------------------------------- garland
GF_W, GF_L = 0.24, 0.34
SPAN, SAG = 2.3, 0.35

def catenary():
    lo, hi = 0.3, 200.0
    for _ in range(200):
        a = 0.5 * (lo + hi)
        if a * (math.cosh(SPAN / a) - 1) > SAG: lo = a
        else: hi = a
    a = 0.5 * (lo + hi)
    return lambda x: a * (math.cosh(x / a) - math.cosh(SPAN / a))

def build_garland():
    col, nor = garland_textures()
    flag_mat = make_mat("Garland_Cloth", make_image("garland_albedo", col), normal_img=make_image("garland_normal", nor, True),
                        rough=0.84, double=True, spec=0.3)
    bc, bn, bmr = metal_textures((0.70, 0.50, 0.22), (0.24, 0.46, 0.40), (0.88, 0.70, 0.36), 51)
    brass = make_mat("Garland_Brass", make_image("garland_brass_albedo", bc), normal_img=make_image("garland_brass_normal", bn, True),
                     mr_img=make_image("garland_brass_mr", bmr, True))
    gimg = make_image("garland_glow", glow_texture())
    glow = make_mat("Garland_LanternGlow", gimg, emis_img=gimg, emis_strength=1.4, rough=0.25, spec=0.5)
    mb = MB(); FL_, BR, GL = 0, 1, 2
    yr = catenary()
    rope_r = 0.0085
    rope_pts = [(x, yr(x), 0.0) for x in np.linspace(-SPAN, SPAN, 49)]
    tube(mb, rope_pts, rope_r, 6, FL_, lambda u, v: (0.002 + v * 0.996, 0.004 + u * (60 / 512)), caps=True)
    lp = lambda u, v: (0.08 + u * 0.84, 0.04 + v * 0.40)
    for sx in (-SPAN, SPAN):
        torus(mb, (sx, 0, 0), (0, 0, 1), (1, 0, 0), 0.02, 0.005, 12, 5, BR, lp)
    rng = np.random.default_rng(7)
    lanterns = [-1.15, 0.0, 1.15]
    xs = sorted([s * 0.2875 * k for k in range(1, 8) if k != 4 for s in (-1, 1)])
    cols_, rows_ = 6, 7
    for x0 in xs:
        k = int(round(abs(x0) / 0.2875))
        theme = (k - 1) % 3
        ph = float(rng.random()); tilt = float(rng.uniform(-0.14, 0.14))
        top_off = -rope_r * 0.3
        grid = []
        for r in range(rows_ + 1):
            t = r / rows_
            row = []
            ncol = cols_ if r < rows_ else 0
            for c in range(ncol + 1):
                fx = (c / cols_ - 0.5) if ncol else 0.0
                x = x0 + fx * GF_W * (1 - t)
                y = yr(x) + top_off - t * GF_L
                z = t * GF_L * math.sin(tilt) + t * 0.022 * math.sin(fx * 5.0 + ph * TAU) + 0.01 * t * t
                x += 0.012 * t * t * math.sin(ph * TAU + 1)
                uv = ((theme * 256 + 4 + (fx * (1 - t) + 0.5) * 248) / 768, (68 + (1 - t) * 440) / 512)
                row.append((mb.vert((x, y, z), (t, ph)), uv))
            grid.append(row)
        for r in range(rows_):
            for c in range(cols_):
                a, b = grid[r][c], grid[r][c + 1]
                if r + 1 < rows_:
                    cc, d = grid[r + 1][c + 1], grid[r + 1][c]
                    mb.face([a[0], d[0], cc[0], b[0]], FL_, [a[1], d[1], cc[1], b[1]])
                else:
                    tip = grid[rows_][0]
                    mb.face([a[0], tip[0], b[0]], FL_, [a[1], tip[1], b[1]])
    for lx in lanterns:
        y0 = yr(lx)
        torus(mb, (lx, y0, 0), (1, 0, 0), (0, 1, 0), 0.017, 0.0032, 10, 4, BR, lp)
        top = y0 - 0.018
        o = (lx, top, 0)
        lathe(mb, [(0.0, 0.0), (0.004, 0.007), (0.012, 0.010), (0.030, 0.046), (0.036, 0.052), (0.041, 0.047), (0.043, 0.040)], 6, o, (0, -1, 0), (1, 0, 0), BR, lp, smooth=False)
        lathe(mb, [(0.041, 0.0), (0.041, 0.037), (0.152, 0.037), (0.152, 0.0)], 6, o, (0, -1, 0), (1, 0, 0), GL, lambda u, v: (u, v), smooth=False)
        for q in range(6):
            th = TAU * (q + 0.5) / 6
            bx, bz = lx + 0.044 * math.cos(th), 0.044 * math.sin(th)
            tube(mb, [(bx, top - 0.038, bz), (bx, top - 0.155, bz)], 0.0035, 4, BR, lp, caps=False, smooth=False)
        lathe(mb, [(0.095, 0.0), (0.095, 0.046), (0.099, 0.046), (0.099, 0.0)], 6, o, (0, -1, 0), (1, 0, 0), BR, lp, smooth=False)
        lathe(mb, [(0.150, 0.0), (0.150, 0.046), (0.156, 0.050), (0.162, 0.040), (0.175, 0.016), (0.186, 0.006), (0.196, 0.0)], 6, o, (0, -1, 0), (1, 0, 0), BR, lp, smooth=False)
    ob = build_object("FestivalGarland", mb, [flag_mat, brass, glow])
    export(os.path.join(OUT, "garland.glb"), [ob])
    vs = np.array(mb.v)
    return tri_count(mb), vs.min(0), vs.max(0)

if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    tb, bmin, bmax = build_banner()
    print(f"BANNER tris={tb} aabb_min={np.round(bmin,3)} aabb_max={np.round(bmax,3)}")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    tg, gmin, gmax = build_garland()
    print(f"GARLAND tris={tg} aabb_min={np.round(gmin,3)} aabb_max={np.round(gmax,3)}")
