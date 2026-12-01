"""Deterministic, tileable quartersawn/rift oak for hand-hewn smithy timber.

Run: python build_oak.py (NumPy and Pillow). Outputs and preview go under logs/.
All noise is built from FFT-filtered white noise on a periodic domain, so every
layer tiles exactly in U and V. Grain (fibre length) runs along V (image rows).
"""
import os
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

N = 1024                 # 1 tile = 1.0 m  -> ~10 px / cm
SEED = 1201
OUT = Path(__file__).resolve().parents[3] / "logs" / "smithy-oak"
OUT.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(SEED)

fx = np.fft.fftfreq(N)[None, :]
fy = np.fft.fftfreq(N)[:, None]


def fnoise(sx, sy, r=rng):
    """Periodic gaussian-filtered noise, feature size sx (U) / sy (V) in px, std 1."""
    w = r.standard_normal((N, N))
    f = np.exp(-2 * np.pi ** 2 * ((sx * fx) ** 2 + (sy * fy) ** 2))
    o = np.real(np.fft.ifft2(np.fft.fft2(w) * f))
    return (o - o.mean()) / (o.std() + 1e-9)


def blur(a, s):
    f = np.exp(-2 * np.pi ** 2 * s * s * (fx ** 2 + fy ** 2))
    return np.real(np.fft.ifft2(np.fft.fft2(a) * f))


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def s2l(c):
    c = np.asarray(c, float) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def l2s(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


Y, X = np.mgrid[0:N, 0:N].astype(float)

# ---------------------------------------------------------------- 1. macro: colour drift + hewn relief
drift = fnoise(220, 600)                        # slow tone wander along the timber
drift2 = fnoise(400, 900)
hew = fnoise(90, 28)                            # adze/axe scallops, short across grain
hew_crease = -np.abs(fnoise(140, 45))           # soft facet creases between strikes
hew_h = 0.7 * hew + 0.5 * hew_crease

# ---------------------------------------------------------------- 2. growth rings (quartersawn: near-parallel lines along V)
RINGS = 46                                      # integer -> phase wraps exactly in U
dens = 1 + 0.45 * fnoise(30, 1)[0] + 0.25 * fnoise(6, 1)[0]
dens = np.clip(dens, 0.35, None)
phase_x = RINGS * np.cumsum(dens) / dens.sum()
phase = np.broadcast_to(phase_x, (N, N)).copy()
phase += (RINGS / N) * (9 * fnoise(60, 380) + 2.5 * fnoise(12, 120))   # slow wander (rift feel)

# ---------------------------------------------------------------- 3. selected slender healed knots with contour deflection
def wrapd(a, c):
    d = a - c
    return (d + N / 2) % N - N / 2

knot_mask = np.zeros((N, N))
knot_ring = np.zeros((N, N))
for (kx, ky, sx, sy, amp) in [(300, 260, 5.5, 16, 2.6), (770, 690, 4.0, 12, 2.0), (560, 980, 3.0, 9, 1.4)]:
    dx, dy = wrapd(X, kx), wrapd(Y, ky)
    r2 = (dx / (sx * 4.5)) ** 2 + (dy / (sy * 4.5)) ** 2
    phase += amp * np.exp(-r2)                  # rings bend into ovals around the knot
    core = np.exp(-((dx / sx) ** 2 + (dy / sy) ** 2))
    knot_mask = np.maximum(knot_mask, core)
    knot_ring = np.maximum(knot_ring, np.exp(-((dx / (sx * 1.8)) ** 2 + (dy / (sy * 1.8)) ** 2)) - core)

t = (phase + 0.5) % 1.0
early = (1 - sstep(0.06, 0.34, t)) * sstep(0.0, 0.035, t) + sstep(0.975, 1.0, t)
ring_vis = 0.55 + 0.45 * sstep(-1.2, 1.0, fnoise(80, 260))     # rings fade in/out: no zebra

# ---------------------------------------------------------------- 4. micro: fibres, pores, ray flecks, tool chatter
fib = fnoise(0.7, 18)                           # long fibres
fib_l = fnoise(2.0, 70)
pore_n = fnoise(0.6, 6)
pores = early * sstep(0.4, 1.6, pore_n)         # open earlywood vessels
pores += 0.25 * sstep(1.6, 2.4, pore_n)         # scattered latewood pores

fl = fnoise(3.5, 11) + 0.55 * fnoise(1.2, 3)
fleck_zone = sstep(-0.3, 1.2, fnoise(70, 200))  # flecks cluster where cut is truest quarter
fleck = sstep(2.15, 2.75, fl) * fleck_zone

chat_zone = sstep(1.3, 2.0, fnoise(50, 70))     # sparse patches only
wob = 1.5 * fnoise(25, 25)
chatter = chat_zone * np.sin(2 * np.pi * (Y + wob) / 5.3) * (0.6 + 0.4 * fnoise(8, 3))

# ---------------------------------------------------------------- 5. height hierarchy (units ~ 0.1 mm)
h = (1.6 * hew_h                                 # macro hewn surface
     + 0.20 * (1 - early) * ring_vis             # latewood stands slightly proud
     - 0.55 * pores                              # pores sink
     + 0.10 * fib + 0.12 * fib_l                 # fibre bundles
     + 0.15 * fleck                              # ray flecks are hard & proud
     + 0.10 * chatter
     + 0.35 * knot_mask - 0.10 * knot_ring)
ridge = h - blur(h, 7)                           # local relief: + ridge, - hollow
burnish = sstep(0.05, 0.55, ridge + 0.25 * (hew_h - blur(hew_h, 40)))
cavity = sstep(0.05, 0.6, -ridge)

# ---------------------------------------------------------------- 6. colour (linear blend of authored sRGB swatches)
C_LATE = s2l([128, 100, 74])
C_EARLY = s2l([106, 82, 61])
C_PORE = s2l([84, 64, 48])
C_FLECK = s2l([146, 120, 90])
C_HONEY = s2l([170, 133, 88])
C_KNOT = s2l([82, 60, 43])
C_COOL = s2l([116, 98, 80])                      # greyer drift partner, keeps it from going orange

def mix(a, b, m):
    return a * (1 - m[..., None]) + b * m[..., None]

col = mix(np.broadcast_to(C_LATE, (N, N, 3)), C_EARLY, np.clip(0.75 * early * ring_vis, 0, 1))
col = mix(col, C_COOL, np.clip(0.30 + 0.22 * drift2, 0, 0.6))
col = mix(col, C_PORE, np.clip(0.55 * pores, 0, 1))
col *= (1 + 0.035 * fib + 0.03 * fib_l)[..., None]
col = mix(col, C_FLECK, 0.55 * fleck)
col = mix(col, C_KNOT, np.clip(0.9 * knot_mask, 0, 1))
col = mix(col, C_EARLY * 0.92, 0.5 * knot_ring)
col *= (1 + 0.07 * drift)[..., None]
col = mix(col, C_HONEY, 0.38 * burnish)          # handled/worn ridges go honey
col *= (1 - 0.10 * cavity)[..., None]            # soft grime in hollows, no black cracks
color = (l2s(col) * 255 + 0.5).astype(np.uint8)

# ---------------------------------------------------------------- 7. roughness (data) correlated to micro relief
rough = (0.72 + 0.08 * pores + 0.03 * early + 0.025 * fib
         - 0.20 * burnish - 0.12 * fleck - 0.06 * knot_mask
         + 0.07 * cavity + 0.025 * drift)
rough = np.clip(rough, 0.42, 0.92)
rough_u8 = (rough * 255 + 0.5).astype(np.uint8)

# ---------------------------------------------------------------- 8. normal (tangent, OpenGL +Y = V up = image row up)
STRENGTH = 0.24
dhdu = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5
dhdv = (np.roll(h, 1, 0) - np.roll(h, -1, 0)) * 0.5
n = np.stack([-dhdu * STRENGTH, -dhdv * STRENGTH, np.ones_like(h)], -1)
n /= np.linalg.norm(n, axis=-1, keepdims=True)
normal_u8 = ((n * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8)

Image.fromarray(color, "RGB").save(os.path.join(OUT, "oak_color.png"))
Image.fromarray(normal_u8, "RGB").save(os.path.join(OUT, "oak_normal.png"))
Image.fromarray(rough_u8, "L").save(os.path.join(OUT, "oak_roughness.png"))

# ---------------------------------------------------------------- 9. seam validation
def seam(img):
    a = img.astype(float)
    if a.ndim == 2:
        a = a[..., None]
    inner_x = np.abs(np.diff(a, axis=1)).mean()
    inner_y = np.abs(np.diff(a, axis=0)).mean()
    wrap_x = np.abs(a[:, 0] - a[:, -1]).mean()
    wrap_y = np.abs(a[0] - a[-1]).mean()
    return wrap_x / inner_x, wrap_y / inner_y

report = {k: seam(v) for k, v in [("color", color), ("normal", normal_u8), ("roughness", rough_u8)]}
lum = color.astype(float) @ [0.2126, 0.7152, 0.0722]
stats = dict(rough_min=rough.min(), rough_p5=np.percentile(rough, 5), rough_mean=rough.mean(),
             rough_p95=np.percentile(rough, 95), rough_max=rough.max(),
             mean_srgb=color.reshape(-1, 3).mean(0).round(1).tolist(), lum_std=lum.std(),
             normal_z_min=n[..., 2].min(), normal_tilt_p99_deg=np.degrees(np.arccos(np.percentile(n[..., 2], 1))))
with open(os.path.join(OUT, "validation.txt"), "w") as f:
    for k, (sx, sy) in report.items():
        f.write(f"{k}: wrapU/interior={sx:.3f} wrapV/interior={sy:.3f} (1.0 = seam indistinguishable)\n")
    for k, v in stats.items():
        f.write(f"{k}: {v}\n")
print(open(os.path.join(OUT, "validation.txt")).read())

# ---------------------------------------------------------------- 10. preview: tiles + raytraced hewn beam under grazing sun
def sample(tex, u, v):
    iu = (np.floor(u * N).astype(int)) % N
    iv = (np.floor((1 - v) * N).astype(int)) % N
    return tex[iv, iu]

W, H = 1536, 600
cam = np.array([0.55, 0.30, 0.95])
tgt = np.array([-0.45, -0.02, 0.0])
fwd = tgt - cam; fwd /= np.linalg.norm(fwd)
right = np.cross(fwd, [0, 1, 0]); right /= np.linalg.norm(right)
up = np.cross(right, fwd)
py, px = np.mgrid[0:H, 0:W].astype(float)
sxn = (px + 0.5 - W / 2) / (H / 2) * 0.42
syn = -(py + 0.5 - H / 2) / (H / 2) * 0.42
D = fwd[None, None] + sxn[..., None] * right + syn[..., None] * up
D /= np.linalg.norm(D, axis=-1, keepdims=True)
bmin, bmax = np.array([-3.0, -0.14, -0.14]), np.array([3.0, 0.14, 0.14])   # 280 mm square beam
with np.errstate(divide="ignore", invalid="ignore"):
    t1 = (bmin - cam) / D
    t2 = (bmax - cam) / D
tn, tf = np.minimum(t1, t2), np.maximum(t1, t2)
tnear, tfar = tn.max(-1), tf.min(-1)
hit = (tnear < tfar) & (tfar > 0)
axis = tn.argmax(-1)
P = cam + D * tnear[..., None]
sun = np.array([-0.93, 0.30, 0.22]); sun /= np.linalg.norm(sun)    # grazing, raking along the beam
colL = s2l(color)
img = np.zeros((H, W, 3))
bg = mix(np.broadcast_to(s2l([150, 170, 190]), (H, W, 3)), s2l([70, 66, 60]), np.clip(py / H, 0, 1))
img[:] = bg
for ax, sgn in [(1, 1), (2, 1), (1, -1), (2, -1)]:
    m = hit & (axis == ax) & (np.sign(P[..., ax]) == sgn)
    if not m.any():
        continue
    p = P[m]
    v = p[:, 0] + 3.0                            # grain along beam length = V, 1 tile / m
    other = 2 if ax == 1 else 1
    u = p[:, other] + 0.5 + (0.37 if ax == 1 else 0.0)
    Ng = np.zeros(3); Ng[ax] = sgn
    T = np.zeros(3); T[other] = 1.0
    if np.dot(np.cross(T, [1, 0, 0]), Ng) < 0:
        T = -T
    B = np.array([1.0, 0, 0])
    nt = sample(normal_u8, u, v).astype(float) / 127.5 - 1
    nw = nt[:, :1] * T + nt[:, 1:2] * B + nt[:, 2:3] * Ng
    nw /= np.linalg.norm(nw, axis=-1, keepdims=True)
    alb = sample(colL, u, v)
    r = sample(rough_u8, u, v).astype(float)[:, None] / 255
    V = -D[m]
    Hh = sun + V; Hh /= np.linalg.norm(Hh, axis=-1, keepdims=True)
    ndl = np.clip(nw @ sun, 0, 1)[:, None]
    ndh = np.clip(np.sum(nw * Hh, -1), 0, 1)[:, None]
    a2 = (r * r) ** 2
    dggx = a2 / (np.pi * (ndh ** 2 * (a2 - 1) + 1) ** 2)
    spec = 0.04 * dggx * ndl * 0.25
    sky = 0.22 + 0.10 * nw[:, 1:2]
    img[m] = alb * (3.2 * ndl + sky) + spec * 3.2
img = l2s(img / (1 + img * 0.15))
beam = Image.fromarray((img * 255).astype(np.uint8))

def thumb(a, mode):
    im = Image.fromarray(a, mode).convert("RGB")
    return im

tile2 = np.tile(color, (2, 2, 1))
canvas = Image.new("RGB", (W, 512 + H), (24, 26, 26))
canvas.paste(Image.fromarray(tile2).resize((512, 512), Image.LANCZOS), (0, 0))
canvas.paste(thumb(color, "RGB").crop((200, 150, 456, 406)).resize((512, 512), Image.LANCZOS), (512, 0))
canvas.paste(thumb(rough_u8, "L").resize((256, 256), Image.LANCZOS), (1024, 0))
canvas.paste(thumb(normal_u8, "RGB").resize((256, 256), Image.LANCZOS), (1280, 0))
canvas.paste(thumb(normal_u8, "RGB").crop((200, 150, 456, 406)), (1280, 256))
canvas.paste(thumb(rough_u8, "L").crop((200, 150, 456, 406)), (1024, 256))
canvas.paste(beam, (0, 512))
d = ImageDraw.Draw(canvas)
for x, y, s in [(6, 4, "colour 2x2 tile (2 m)"), (518, 4, "colour detail 1:2 (25 cm, knot)"),
                (1030, 4, "roughness"), (1286, 4, "normal GL+Y"),
                (6, 518, "280 mm hewn beam, 1 tile/m, grazing sun along grain")]:
    d.text((x + 1, y + 1), s, fill=(0, 0, 0)); d.text((x, y), s, fill=(240, 235, 220))
canvas.save(os.path.join(OUT, "preview.jpg"), quality=86, optimize=True)
print("done")
