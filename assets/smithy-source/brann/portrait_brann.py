# Brann portrait: authored face-only materials (head skin, brows, eyes). Imported by build_brann.py.
# Body/forearm/hand materials stay in textures_brann.py; this module owns only the face read.
import numpy as np
import textures_brann as TX

def face_skin(n=512):
    """Weathered warm skin: low-frequency warm/cool zones, sparse soft freckles, sweat sheen in roughness."""
    warm = TX.pnoise(n, 2.2, 211); cool = TX.pnoise(n, 1.9, 212); mot = TX.pnoise(n, 1.4, 213)
    pore = TX.pnoise(n, 0.55, 214, lo=40); sweat = np.clip((TX.pnoise(n, 1.6, 215) - 0.5)*2.4, 0, 1)
    rng = np.random.default_rng(216); fr = np.zeros((n, n)); yy, xx = np.mgrid[-3:4, -3:4]
    for _ in range(420):                                   # fewer, softer freckles than the body map
        x, y = rng.integers(0, n, 2); r = rng.uniform(1.0, 2.2)
        fr[np.ix_((y+np.arange(-3, 4)) % n, (x+np.arange(-3, 4)) % n)] += np.exp(-(xx*xx+yy*yy)/(r*r))*rng.uniform(0.2, 0.7)
    fr = np.clip(fr, 0, 1)*0.14
    col = np.array((0.70, 0.44, 0.32))[None, None, :]*(0.94 + 0.10*mot[..., None])
    col = col + np.clip(warm-0.45, 0, 1)[..., None]*np.array((0.12, -0.01, -0.03))      # ruddy forge flush
    col = col + np.clip(cool-0.55, 0, 1)[..., None]*np.array((-0.05, -0.01, 0.025))     # cool olive/blue under-tones
    col = col*(1-fr[..., None]) + np.array((0.50, 0.27, 0.16))*fr[..., None]
    # The bridge, malar cheeks and eye sockets retain their local colour at conversation distance.
    xx,zz=np.meshgrid((np.arange(n)/n-0.5)*0.31,1.535+np.arange(n)/n*0.30)
    def area(x,z,width,height):
        return np.exp(-((abs(xx)-x)/width)**2-((zz-z)/height)**2)
    cheek=area(0.060,1.648,0.027,0.020)
    nose=area(0.0,1.642,0.023,0.018)
    orbital=area(0.042,1.678,0.029,0.009)
    col += (cheek*0.72+nose*0.60)[...,None]*np.array((0.075,-0.053,-0.060))
    col *= 1-orbital[...,None]*np.array((0.075,0.11,0.13))
    rough = 0.60 + 0.08*pore - 0.16*sweat                                               # sweat sheen, not glossy plastic
    return np.clip(col, 0, 1), np.clip(rough, 0.35, 0.9), TX.normal_from(pore*0.55 + mot*0.45, 2.4)
