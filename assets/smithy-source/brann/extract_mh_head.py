"""Reproducible extractor: MakeHuman HM08 base mesh (CC0, makehumancommunity/makehuman rev a8bc2d54ff0ac92e78ff71431b1023eda42bf482)
-> Brann head-only asset `mh-head.json.gz` (no body, no tools ship).
Usage: python extract_mh_head.py <dir with base.obj + targets> [out]
Steps: load `body` group, apply mature macro blend (old 0.45, young 0.10), keep faces above the upper neck,
convert Y-up/+Z-front decimetres to Brann space (+Z up, -Y front, metres), fit eyes to X+-0.039,Y-0.088,Z1.684 and
lip line to z 1.61, broaden for the smith (wider jaw/cheeks), flare the neck ring to seat in the body neck."""
import sys, os, json, gzip
from pathlib import Path
SRC = sys.argv[1]; OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mh-head.json.gz')
AGE = {'caucasian-male-old.target': 0.45, 'caucasian-male-young.target': 0.10,
       'eye-left-opened-up.target': 0.52, 'eye-right-opened-up.target': 0.52}
V = []; F = []; grp = None; eyes = {'joint-l-eye': [], 'joint-r-eye': []}
for ln in open(os.path.join(SRC, 'base.obj')):
    if ln.startswith('v '): V.append([float(t) for t in ln.split()[1:4]])
    elif ln.startswith('g '): grp = ln.split()[1]
    elif ln.startswith('f '):
        ix = [int(t.split('/')[0]) - 1 for t in ln.split()[1:]]
        if grp == 'body': F.append(ix)
        elif grp in eyes: eyes[grp] += ix
for fn, w in AGE.items():
    for ln in open(os.path.join(SRC, fn)):
        p = ln.split()
        if len(p) == 4 and not ln.startswith('#'):
            i = int(p[0]); V[i] = [V[i][0]+w*float(p[1]), V[i][1]+w*float(p[2]), V[i][2]+w*float(p[3])]
def cen(ix): s = set(ix); return [sum(V[i][a] for i in s)/len(s) for a in range(3)]
eL, eR = cen(eyes['joint-l-eye']), cen(eyes['joint-r-eye'])
ey = (eL[1]+eR[1])/2; ez = (eL[2]+eR[2])/2; ehalf = abs(eL[0]-eR[0])/2
# The upper and lower midline lip margins have opposing motion in the
# upstream mouth-open target. The most anterior midline point belongs to
# the nose and is not a stable reference for the mouth.
lip_y = (V[474][1]+V[493][1])*0.5
CUT = ey - 1.55                                  # upper neck
keep = [f for f in F if all(V[i][1] > CUT for i in f)]
used = sorted({i for f in keep for i in f}); remap = {o: n for n, o in enumerate(used)}
sx = 0.039/ehalf; sz = (1.684-1.615)/(ey-lip_y); sy = 0.112                           # flatter profile so the lip line lands on the moustache/lip contract
out = []
for o in used:
    x, y, z = V[o]
    X = x*sx; Z = 1.684 + (y-ey)*sz; Y = -0.088 - (z-ez)*sy      # MH +Z front -> Brann -Y front
    t = min(1, max(0, (1.66-Z)/0.07)); b = 1 + 0.10*t*t*(3-2*t)  # broad smith jaw/cheek, not the brow
    n = min(1, max(0, (1.56-Z)/0.06)); n = n*n*(3-2*n)           # neck flare seats the ring in the body neck
    X *= b*(1+0.18*n); Y = (Y-0.0)*(1+0.12*n) + 0.004*n
    out.append([round(X, 5), round(Y, 5), round(Z, 5)])
faces = [[remap[i] for i in f] for f in keep]
data = {'source': 'MakeHuman HM08 base.obj (CC0) makehumancommunity/makehuman a8bc2d54ff0ac92e78ff71431b1023eda42bf482',
           'macro': AGE, 'verts': out, 'faces': faces}
Path(OUT).write_bytes(gzip.compress(json.dumps(data, separators=(',', ':')).encode(), mtime=0))
print('MH_HEAD verts', len(out), 'faces', len(faces), 'scale', round(sx,4), round(sy,4), round(sz,4), '->', OUT)
