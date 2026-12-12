# Procedural bitmap textures for Brann (numpy, deterministic seeds). Imported by build_brann.py.
# Every map is a real packed image (base color / ORM roughness+metal / tangent normal) so it embeds in the GLB.
# Painted-concept pass: every surface carries a LOW-frequency "read" layer (macro value/hue breakup, wear, grime)
# that survives down to the 32-64 px mips used at gameplay distance, plus mid (emboss / weave / hammer) and
# fine (pores, nubs, scratches) layers for close-up. Maps may return (col, rough, nrm) or (col, rough, nrm, metal).
import numpy as np, bpy

def pnoise(n, beta, seed, lo=1.0):
    rng = np.random.default_rng(seed); fx = np.fft.fftfreq(n)*n
    f = np.sqrt(fx[:,None]**2 + fx[None,:]**2); f[0,0] = 1
    sp = (rng.normal(size=(n,n)) + 1j*rng.normal(size=(n,n))) / f**beta; sp[f < lo] = 0
    h = np.real(np.fft.ifft2(sp)); return (h-h.min())/(h.max()-h.min())

def normal_from(h, s):
    gy, gx = np.gradient(h); n = np.dstack((-gx*s, -gy*s, np.ones_like(h))); n /= np.linalg.norm(n, axis=2, keepdims=True)
    return n*0.5+0.5

def img(name, rgb, noncolor=False):
    n = rgb.shape[0]; im = bpy.data.images.new(name, n, n, alpha=False, is_data=noncolor)
    if noncolor: im.colorspace_settings.name = 'Non-Color'   # must precede pixel write (regenerates buffer)
    im.file_format = 'PNG'
    a = np.ones((n,n,4), np.float32); a[...,:3] = np.clip(rgb, 0, 1); im.pixels.foreach_set(a.ravel())
    im.update(); im.pack(); return im

def orm(rough, metal=0.0):
    m = metal if np.ndim(metal) else np.full_like(rough, metal)
    return np.dstack((np.ones_like(rough), np.clip(rough, 0.04, 1.0), np.clip(m, 0, 1)))

def grid(n):
    v, u = np.mgrid[0:n, 0:n]/n; return u, v

def sstep(e0, e1, x):
    t = np.clip((x-e0)/(e1-e0), 0, 1); return t*t*(3-2*t)

def worley(n, g, seed):
    """Tileable cellular noise: returns F1, F2 distances in cell units (g cells per tile)."""
    rng = np.random.default_rng(seed); pts = rng.random((g, g, 2))
    v, u = np.mgrid[0:n, 0:n]*(g/n); iu = np.floor(u).astype(int); iv = np.floor(v).astype(int)
    f1 = np.full((n, n), 9.0); f2 = np.full((n, n), 9.0)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            cu = iu+dx; cv = iv+dy; p = pts[cv % g, cu % g]
            d = np.hypot(u-(cu+p[...,0]), v-(cv+p[...,1]))
            f2 = np.where(d < f1, f1, np.minimum(f2, d)); f1 = np.minimum(f1, d)
    return f1, f2

def blur(h, k=2):
    out = h.copy()
    for _ in range(k):
        out = (out + np.roll(out, 1, 0) + np.roll(out, -1, 0) + np.roll(out, 1, 1) + np.roll(out, -1, 1))/5
    return out

def lines(n, count, seed, length=(0.01, 0.06), angle=None, width=1):
    """Thin random scratch strokes (tileable). Returns 0..1 mask."""
    rng = np.random.default_rng(seed); m = np.zeros((n, n))
    for _ in range(count):
        x0, y0 = rng.random(2)*n; L = rng.uniform(*length)*n
        a = rng.uniform(0, np.pi) if angle is None else angle + rng.normal(0, 0.25)
        t = np.linspace(0, 1, max(4, int(L*1.5))); bend = rng.normal(0, 0.06)
        xs = (x0 + np.cos(a+bend*t)*L*t).astype(int) % n; ys = (y0 + np.sin(a+bend*t)*L*t).astype(int) % n
        s = rng.uniform(0.4, 1.0)*np.sin(np.pi*t)**0.5
        for w in range(width): m[(ys+w) % n, xs] = np.maximum(m[(ys+w) % n, xs], s)
    return m

# ---------------------------------------------------------------------------------------------- SKIN (arms/neck)
def skin(n=512):
    """Warm ruddy dwarf skin: sun-mottled base, clustered freckles, fine cross-hatched skin lines, follicle dots
    with short dark hairs (forearms), soot in the creases. Face uses portrait_brann.face_skin, hands their own set."""
    u, v = grid(n)
    mot = pnoise(n, 1.9, 11); red = pnoise(n, 1.5, 12); pore = pnoise(n, 0.5, 13, lo=60)
    clus = sstep(0.42, 0.75, pnoise(n, 2.2, 16))                       # freckle density varies across the surface
    soot = np.clip((pnoise(n, 2.0, 14) - 0.60)*3.0, 0, 1)*0.35
    rng = np.random.default_rng(15); fr = np.zeros((n,n)); yy, xx = np.mgrid[-4:5, -4:5]
    for _ in range(2600):
        x, y = rng.integers(0, n, 2); r = rng.uniform(0.7, 2.4)
        fr[np.ix_((y+np.arange(-4,5))%n, (x+np.arange(-4,5))%n)] += np.exp(-(xx*xx+yy*yy)/(r*r))*rng.uniform(0.25, 1)
    fr = np.clip(fr, 0, 1)*(0.25 + 0.75*clus)*0.55
    # skin lines: two crossing families of fine creases (the "rhombic" micro relief of forearm skin)
    w1 = pnoise(n, 1.2, 17)*6
    cr = np.exp(-((np.sin(2*np.pi*(u*70 + v*28) + w1))**2)/0.02) + np.exp(-((np.sin(2*np.pi*(u*-30 + v*64) + w1))**2)/0.02)
    cr = cr*0.5*(0.4 + 0.6*pnoise(n, 1.4, 18))
    # follicles + short hairs running mostly along v (forearm axis)
    hairs = lines(n, 1400, 19, (0.006, 0.016), angle=np.pi/2 + 0.35, width=1)*sstep(0.35, 0.7, pnoise(n, 1.8, 20))
    fol = (pnoise(n, 0.2, 21, lo=120) > 0.80).astype(float)*0.6
    base = np.array((.66, .37, .25))
    col = base[None,None,:]*(0.88 + 0.20*mot[...,None])
    col = col + (red[...,None]-0.5)*np.array((0.14, -0.015, -0.03))              # blotchy capillary flush
    col = col*(1-fr[...,None]) + np.array((0.50, 0.25, 0.13))*fr[...,None]        # freckles: warm brown
    col = col*(1 - 0.10*cr[...,None]) - 0.06*fol[...,None]*np.array((1, 1.1, 1.1))
    col = col*(1-0.55*hairs[...,None]) + np.array((0.30, 0.12, 0.06))*0.55*hairs[...,None]   # ginger-brown hair
    col = col*(1-soot[...,None]) + np.array((0.24, 0.18, 0.15))*soot[...,None]
    h = pore*0.35 - cr*0.45 - fol*0.3 + mot*0.25 + hairs*0.2
    rough = 0.55 + 0.10*pore + 0.12*soot + 0.08*cr + 0.06*(1-mot)
    return col, rough, normal_from(h, 3.2)

# ---------------------------------------------------------------------------------------------- FABRIC
def weave(n, col, threads, seed, twill=False):
    """Thick nubby plain/twill weave: per-yarn brightness, slubs, fuzz, worn-pale high points, grime in low."""
    u, v = grid(n); nz = pnoise(n, 1.1, seed); macro = pnoise(n, 2.2, seed+5); fuzz = pnoise(n, 0.3, seed+6, lo=n//6)
    rng = np.random.default_rng(seed+7); yu = rng.random(threads); yv = rng.random(threads)
    iu = (np.floor(u*threads).astype(int)) % threads; iv = (np.floor(v*threads).astype(int)) % threads
    slub_u = pnoise(n, 1.6, seed+8)
    if twill:
        h = 0.5+0.5*np.sin(2*np.pi*(u+v)*threads + slub_u*3)
        yarn = 0.85 + 0.3*yu[iu]
    else:
        a = np.abs(np.sin(np.pi*u*threads + slub_u*2)); b = np.abs(np.sin(np.pi*v*threads + slub_u*2))
        chk = ((np.floor(u*threads)+np.floor(v*threads)) % 2) > 0; h = np.where(chk, a**0.7, b**0.7)
        yarn = np.where(chk, 0.86 + 0.28*yu[iu], 0.86 + 0.28*yv[iv])
    h = h*(0.75 + 0.5*nz)
    wear = sstep(0.55, 0.85, macro)
    c = np.array(col)[None,None,:]*(0.62+0.50*h[...,None])*yarn[...,None]*(0.84+0.28*nz[...,None])*(0.96+0.08*fuzz[...,None])
    c = c*(1 + 0.18*wear[...,None]*h[...,None]) * (1 - 0.22*(1-macro[...,None])**2)
    rough = 0.80 + 0.12*(1-h) - 0.05*wear
    return c, rough, normal_from(h*0.9 + nz*0.25 + fuzz*0.1, 3.2)

# ---------------------------------------------------------------------------------------------- LEATHER
def leather(n, col, seed, seams=False):
    """Worn oiled walnut leather: pebbled emboss, flex-crack networks, honey-copper rubbed high spots,
    dark oily grime, scuffs/scratches, darkened burnished edges with saddle stitching (seams=True)."""
    u, v = grid(n)
    macro = pnoise(n, 2.4, seed); wear = pnoise(n, 1.7, seed+1); mid = pnoise(n, 1.2, seed+3)
    f1, f2 = worley(n, max(24, n//7), seed+4); pebble = sstep(0.0, 0.22, f2-f1)              # grain cells
    c1, c2 = worley(n, max(6, n//48), seed+5); cracks = np.exp(-((c2-c1)/0.035)**2)            # crack network
    cmask = sstep(0.45, 0.75, pnoise(n, 1.8, seed+2)); cracks = cracks*cmask
    fine = pnoise(n, 0.6, seed+6, lo=n//5)
    scr = lines(n, int(n*0.35), seed+9, (0.02, 0.10))
    rub = sstep(0.50, 0.80, wear)                                   # rubbed / oil-polished highlights
    grime = sstep(0.55, 0.85, 1-wear)*(0.6+0.4*mid)
    base = np.array(col)[None,None,:]
    c = base*(0.70 + 0.55*macro[...,None])*(0.88 + 0.16*pebble[...,None])*(0.94+0.1*fine[...,None])
    honey = np.array((0.58, 0.31, 0.13))[None,None,:]
    c = c*(1-0.45*rub[...,None]) + honey*(0.45*rub[...,None])*(0.7+0.3*pebble[...,None])
    c = c*(1 - 0.45*grime[...,None])
    c = c*(1 - 0.55*cracks[...,None]) + np.array((0.05, 0.03, 0.02))*0.55*cracks[...,None]
    c = c*(1 - 0.35*scr[...,None]) + honey*0.9*0.35*scr[...,None]                          # light scuffs cut the dye
    h = pebble*0.45 + macro*0.9 + mid*0.4 - cracks*0.9 - scr*0.35 + fine*0.15
    rough = 0.70 - 0.30*rub + 0.12*grime + 0.10*(1-pebble) + 0.12*cracks + 0.1*scr
    if seams:
        e = np.minimum(np.minimum(u, 1-u), np.minimum(v, 1-v))
        edge = np.clip(1 - e/0.05, 0, 1)
        c = c*(1 - 0.45*edge[...,None]**1.5) + honey*0.25*np.clip(1-e/0.012, 0, 1)[...,None]   # burnished edge
        rough = rough - 0.18*np.clip(1-e/0.012, 0, 1) + 0.08*edge
        step = max(6, n//64)
        stitch = (np.abs(e - 0.026) < 0.0045) & ((((u+v)*n/step).astype(int) % 2) == 0)
        hole = (np.abs(e - 0.026) < 0.0055) & ~stitch
        c[stitch] = np.array((0.66, 0.52, 0.32)); c[hole] = c[hole]*0.45; rough = np.where(stitch, 0.82, rough)
        groove = np.abs(e - 0.038) < 0.003
        h = h + stitch*0.9 - hole*0.4 - groove*0.6 - np.clip(1-e/0.012, 0, 1)*0.5
        c[groove] = c[groove]*0.7
    return c, np.clip(rough, 0.22, 0.95), normal_from(blur(h, 1), 3.4)

# ---------------------------------------------------------------------------------------------- METAL
def hammered_metal(n=512, seed=101):
    """Worn hammered copper with brass/bronze drift: dimpled facets, mottled dark patina in recesses (less
    metallic, rough), bright hand-polished high points and scratches. Returns (col, rough, nrm, metal).
    The tile MEAN is tuned to read as warm honey copper for surfaces that only get a constant UV."""
    f1, f2 = worley(n, max(10, n//28), seed)
    dimple = (f1/np.max(f1))**1.4                                   # 0 centre of hammer blow -> 1 at ridge
    ridge = sstep(0.0, 0.10, f2-f1)
    macro = pnoise(n, 2.3, seed+1); mott = pnoise(n, 1.5, seed+2); fine = pnoise(n, 0.5, seed+3, lo=n//6)
    hue = pnoise(n, 2.6, seed+4)
    patina = sstep(0.50, 0.78, mott*0.65 + (1-ridge)*0.15 + (1-macro)*0.35)
    scr = lines(n, int(n*0.7), seed+5, (0.015, 0.08))
    polish = sstep(0.55, 0.9, macro)*(1-patina)
    copper = np.array((0.80, 0.42, 0.20)); brass = np.array((0.76, 0.56, 0.25)); bronze = np.array((0.55, 0.33, 0.16))
    hmix = hue[...,None]
    metalc = copper*(1-np.clip(hmix*1.6-0.6, 0, 1)) + brass*np.clip(hmix*1.6-0.6, 0, 1)
    metalc = metalc*(1-0.35*(1-macro[...,None])) + bronze*0.35*(1-macro[...,None])
    metalc = metalc*(0.85 + 0.25*dimple[...,None])*(0.95+0.1*fine[...,None])
    pat = np.array((0.17, 0.10, 0.06))*(0.8+0.5*fine[...,None]) + np.array((-0.02, 0.03, 0.02))*np.clip(mott-0.7, 0, 1)[...,None]
    c = metalc*(1-patina[...,None]) + pat*patina[...,None]
    bright = np.array((0.98, 0.68, 0.42))
    c = c*(1-0.6*scr[...,None]) + bright*0.6*scr[...,None]
    c = c*(1-0.35*polish[...,None]) + bright*0.35*polish[...,None]
    metal = np.clip(1.0 - 0.75*patina + 0.4*scr, 0, 1)
    rough = 0.38 + 0.38*patina - 0.20*polish - 0.18*scr + 0.08*(1-dimple) + 0.05*fine
    h = -(1-dimple)*0.8 + ridge*0.3 + macro*0.5 - scr*0.25 + patina*0.08
    return c, np.clip(rough, 0.12, 0.92), normal_from(blur(h, 1), 4.0), metal

def hair(n, col, seed):
    u, v = grid(n); nz = pnoise(n, 1.4, seed); fine = pnoise(n, 0.6, seed+1, lo=30)
    h = 0.5+0.5*np.sin(2*np.pi*u*48 + nz*14); g = 0.5+0.5*np.sin(2*np.pi*u*160 + nz*20 + fine*6)   # fine strand grooves
    c = np.array(col)[None,None,:]*(0.66+0.36*h[...,None]+0.14*(g[...,None]-0.5))*(0.85+0.3*fine[...,None])
    return c, 0.46 + 0.12*(1-h) + 0.10*(1-g), normal_from(0.5*h + 0.35*g, 1.25)
