"""Hand-painted smith hand skin, graded into the forearm Skin so the wrist has no visible line.

The scanned CC0 hand albedo is far brighter and peachier than the procedural forearm Skin. This keeps only the scan's
high-frequency detail (pores, creases, nail edges), rebuilds its low-frequency colour on the forearm palette (exact
match at the wrist, gentle natural variation toward the fingers), then paints knuckle flush, freckles, pigment spots,
dorsal veins, sparse ginger hairs and a little forge soot in UV space from geometry masks rasterised off the mesh.
Output images are packed into the SmithHandSkin material (name unchanged); Godot reads albedo/roughness/normal.
"""
import os
import numpy as np
import bpy
import textures_brann as TX


def _pixels(image):
    n0, n1 = image.size
    a = np.empty(n0*n1*4, np.float32); image.pixels.foreach_get(a)
    return a.reshape(n1, n0, 4)[..., :3].astype(np.float64)


def _blur(x, sigma):
    n = x.shape[0]; f = np.fft.fftfreq(n)
    g = np.exp(-2*(np.pi*sigma)**2*(f[:, None]**2 + f[None, :]**2))
    if x.ndim == 2: return np.real(np.fft.ifft2(np.fft.fft2(x)*g))
    return np.dstack([_blur(x[..., c], sigma) for c in range(x.shape[2])])


def _raster(mesh, attrs, n):
    """Barycentric rasterisation of per-vertex attributes (V,k) into UV space. Returns (n,n,k), coverage (n,n)."""
    uv = mesh.uv_layers.active.data
    out = np.zeros((n, n, attrs.shape[1])); cov = np.zeros((n, n))
    mesh.calc_loop_triangles()
    for tri in mesh.loop_triangles:
        P = np.array([uv[l].uv[:] for l in tri.loops])*n - 0.5
        A = attrs[list(tri.vertices)]
        x0, y0 = np.floor(P.min(0)).astype(int); x1, y1 = np.ceil(P.max(0)).astype(int)
        x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, n-1), min(y1, n-1)
        if x1 < x0 or y1 < y0: continue
        yy, xx = np.mgrid[y0:y1+1, x0:x1+1]
        (ax, ay), (bx, by), (cx, cy) = P
        d = (by-cy)*(ax-cx) + (cx-bx)*(ay-cy)
        if abs(d) < 1e-12: continue
        l0 = ((by-cy)*(xx-cx) + (cx-bx)*(yy-cy))/d; l1 = ((cy-ay)*(xx-cx) + (ax-cx)*(yy-cy))/d; l2 = 1-l0-l1
        m = (l0 >= -0.02) & (l1 >= -0.02) & (l2 >= -0.02)
        if not m.any(): continue
        val = l0[..., None]*A[0] + l1[..., None]*A[1] + l2[..., None]*A[2]
        out[yy[m], xx[m]] = val[m]; cov[yy[m], xx[m]] = 1
    # pad gutters so mip/bilinear sampling never pulls black
    acc = out*cov[..., None]; w = cov.copy()
    for s in (2, 6, 18):
        bo = _blur(acc, s); bw = _blur(w, s)
        fill = (w < 0.5) & (bw > 1e-4)
        out[fill] = bo[fill]/bw[fill, None]; acc = out*np.maximum(cov, fill)[..., None]; w = np.maximum(w, fill*1.0)
    return out, cov


def _spots(n, count, seed, rmin, rmax, weight):
    rng = np.random.default_rng(seed); m = np.zeros((n, n)); yy, xx = np.mgrid[-6:7, -6:7]
    wflat = weight.ravel()/weight.sum()
    idx = rng.choice(n*n, count, p=wflat)
    for i in idx:
        y, x = divmod(int(i), n); r = rng.uniform(rmin, rmax)
        m[np.ix_((y+np.arange(-6, 7)) % n, (x+np.arange(-6, 7)) % n)] += np.exp(-(xx*xx+yy*yy)/(r*r))*rng.uniform(0.35, 1)
    return np.clip(m, 0, 1)


def paint(material, hand, W, d, palm_n, log_dir=None):
    nodes = material.node_tree.nodes
    imgs = {os.path.basename(nd.image.filepath): nd for nd in nodes if nd.type == 'TEX_IMAGE' and nd.image}
    alb_node, nrm_node, orm_node = (imgs['brann_hands_%s' % k] for k in ('albedo.jpg', 'normal.png', 'orm.png'))
    A = _pixels(alb_node.image); N = _pixels(nrm_node.image); O = _pixels(orm_node.image); n = A.shape[0]

    # forearm palette, measured from the procedural Skin the wrist ring and forearm actually use
    skin = _pixels(bpy.data.images['Skin_BaseColor']); skin_rough = _pixels(bpy.data.images['Skin_ORM'])[..., 1].mean()
    S = skin.reshape(-1, 3).mean(0)

    # ---- geometry masks rasterised into the hand UV atlas
    me = hand.data; mw = hand.matrix_world; nm3 = mw.to_3x3()
    P = np.array([mw @ v.co for v in me.vertices]); Nv = np.array([(nm3 @ v.normal).normalized() for v in me.vertices])
    Wv, dv, pn = np.array(W), np.array(d), np.array(palm_n)
    t = (P - Wv) @ dv; tn = np.clip(t/max(t.max(), 1e-3), -0.2, 1)
    dorsal = np.clip(-(Nv @ pn), 0, 1)
    conv = np.zeros(len(P)); cnt = np.zeros(len(P))
    for e in me.edges:
        a, b = e.vertices; dp = P[a]-P[b]; c = (Nv[a]-Nv[b]) @ dp/max(dp @ dp, 1e-10)
        conv[a] += c; conv[b] += c; cnt[a] += 1; cnt[b] += 1
    conv /= np.maximum(cnt, 1); conv = np.clip(conv/np.percentile(np.abs(conv), 95), -1, 1)
    G, cov = _raster(me, np.column_stack((t, tn, dorsal, conv)), n)
    t_, tn_, dor, cvx = G[..., 0], G[..., 1], G[..., 2], G[..., 3]
    wrist = 1 - TX.sstep(0.0, 0.05, t_ + 0.006)                 # 1 at the material border, 0 by mid back-of-hand
    palm = np.clip(1 - dor*1.6, 0, 1)

    # ---- recolour: scan detail on the forearm palette
    low = _blur(A, 20); hp = A/np.maximum(low, 1e-3)
    meanA = low[cov > 0].mean(0)
    keep = (0.15 + 0.55*(1-wrist))[..., None]
    col = S*(low/meanA)**keep * hp**(0.85 - 0.35*wrist)[..., None]
    lum_hp = hp.mean(2)
    # broad natural variation: warmer, ruddier fingers and a slightly paler palm
    mot = TX.pnoise(n, 1.9, 301); red = TX.pnoise(n, 1.6, 302)
    col *= (0.93 + 0.13*mot)[..., None]
    col += ((red-0.5)*0.10*(1-0.6*wrist))[..., None]*np.array((1.0, -0.15, -0.25))
    col += (TX.sstep(0.45, 0.95, tn_)*dor*0.05)[..., None]*np.array((1.0, -0.2, -0.35))
    col = col*(1 + 0.05*palm[..., None]*(1-wrist[..., None])) + (palm*0.02)[..., None]*np.array((0.6, 0.25, 0.15))
    # knuckle flush: convex dorsal joints from mid hand outward
    kn = TX.sstep(0.15, 0.7, cvx)*dor*TX.sstep(0.28, 0.42, tn_)*(1-wrist)
    kn = np.clip(_blur(kn, 3)*1.6, 0, 1)
    col = col*(1-0.30*kn[..., None]) + np.array((0.62, 0.25, 0.18))*0.30*kn[..., None]
    # freckles and a few larger sun/pigment spots, mostly on the back of hand and wrist
    fw = cov*(0.15 + 0.85*dor)*(0.3 + 0.7*TX.sstep(0.35, 0.7, TX.pnoise(n, 2.2, 303))) + 1e-6
    fr = _spots(n, 2200, 304, 0.7, 2.0, fw)*0.5 + _spots(n, 40, 305, 3.0, 5.5, fw)*0.3
    col = col*(1-fr[..., None]) + np.array((0.47, 0.24, 0.13))*fr[..., None]
    # dorsal veins: ridged noise, soft and desaturated, raised in the normal map
    ridge = 1 - np.abs(2*TX.pnoise(n, 2.3, 306) - 1)
    vein = TX.sstep(0.90, 0.985, ridge)*TX.sstep(0.45, 0.9, dor)*TX.sstep(0.02, 0.12, tn_)*(1-TX.sstep(0.30, 0.42, tn_))
    vein = _blur(vein, 1.2)
    col = col*(1-0.22*vein[..., None]) + np.array((0.40, 0.31, 0.33))*0.22*vein[..., None]
    # sparse short ginger hairs on the back of hand / wrist / first phalanges
    hairs = TX.lines(n, 1100, 307, (0.004, 0.011), angle=np.pi/2 + 0.2, width=1)
    hairs *= TX.sstep(0.5, 0.85, dor)*(1-TX.sstep(0.48, 0.6, tn_))*TX.sstep(0.35, 0.65, TX.pnoise(n, 1.8, 308))
    col = col*(1-0.45*hairs[..., None]) + np.array((0.30, 0.13, 0.06))*0.45*hairs[..., None]
    # forge soot: worked into creases, palm and fingertips, patchy
    crease = np.clip((1 - lum_hp)*3.5, 0, 1)
    soot = np.clip((TX.pnoise(n, 2.0, 309) - 0.5)*2.6, 0, 1)
    soot = soot*(0.25 + 0.55*palm + 0.6*TX.sstep(0.7, 0.98, tn_))*0.32 + crease*0.22*(1-0.7*wrist)
    soot = np.clip(soot, 0, 0.5)
    col = col*(1-soot[..., None]) + np.array((0.19, 0.15, 0.13))*soot[..., None]
    # last 2 cm: pull exactly onto the forearm palette so the border cannot read
    col = col*(1-0.45*wrist[..., None]) + (S*hp**0.5)*0.45*wrist[..., None]
    col = np.clip(col, 0, 1)

    # ---- roughness / normal
    rough = O[..., 1] - O[..., 1][cov > 0].mean() + skin_rough
    rough = rough*(1-wrist) + skin_rough*wrist + 0.12*soot - 0.05*kn
    orm = TX.orm(np.clip(rough, 0.3, 0.95), O[..., 2]*0)
    h = vein*0.9 + kn*0.25 + hairs*0.15
    gy, gx = np.gradient(_blur(h, 0.8))
    tn3 = N*2 - 1; tn3[..., 0] -= gx*3.0; tn3[..., 1] -= gy*3.0
    tn3 /= np.linalg.norm(tn3, axis=2, keepdims=True)
    nrm = tn3*0.5 + 0.5

    alb_node.image = TX.img('SmithHandSkin_BaseColor', col)
    orm_node.image = TX.img('SmithHandSkin_ORM', orm, True)
    nrm_node.image = TX.img('SmithHandSkin_Normal', nrm, True)
    material.node_tree.nodes['Normal Map'].inputs['Strength'].default_value = 0.45
    border = col[(wrist > 0.85) & (cov > 0)].mean(0)
    print('HAND_PAINT skin', np.round(S, 3), 'scan', np.round(meanA, 3), 'border', np.round(border, 3),
          'hand', np.round(col[cov > 0].mean(0), 3), 'rough', round(float(skin_rough), 3))
    if log_dir:
        os.makedirs(log_dir, exist_ok=True)
        for nm, arr in (('albedo', col), ('orm', orm), ('normal', nrm)):
            im = TX.img('preview_' + nm, arr, nm != 'albedo'); im.save(filepath=os.path.join(log_dir, 'hand_' + nm + '.png')); bpy.data.images.remove(im)
