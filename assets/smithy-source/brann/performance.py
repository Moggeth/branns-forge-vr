"""Articulation in the face's rest coordinates, before final silhouette fitting."""
import math
import os
from mathutils import Vector, Matrix


def ease(a,b,x):
    v = min(1.0,max(0.0,(x-a)/(b-a)))
    return v*v*(3-2*v)


def aperture(mesh):
    # Lift the actual skin on the socket rim, keeping the lid/globe concentric.
    for v in mesh.vertices:
        x,y,z = v.co
        dz = z-1.684
        w = ease(.026,.013,abs(abs(x)-.039))*ease(.023,.008,abs(dz))*ease(-.065,-.095,y)
        v.co.z += w*(.64*dz+.00065)
    mesh.update()


def expression(g):
    roles, brows, lids, key = (g[n] for n in ('role_i','brow_i','lid_i','key'))
    # LIKENESS: the concept grin is wide, open and toothy, pulled up into the cheeks, and lopsided (Brann's left
    # corner climbs higher). Each side regenerates the whole mouth from its own parameter set and keeps its half,
    # so SmileL/SmileR at 0.7 already read as an open grin with the upper teeth showing.
    # SECOND PASS: a little more lower-lip drop + jaw so a dark band of mouth interior shows under the upper teeth.
    smiles = {'L': g['PRM'](W=.0385, gu=.0072, gl=.0088, tk=.78, smile=.0128, jaw=.0074,
                            mdz=.0044, msx=1.08, mdy=-.0022, bagx=1.42, fwd=-.0006),
              'R': g['PRM'](W=.0365, gu=.0064, gl=.0082, tk=.78, smile=.0108, jaw=.0072,
                            mdz=.0038, msx=1.07, mdy=-.0020, bagx=1.38, fwd=-.0006)}
    for side,sign in (('L',1),('R',-1)):
        smile = smiles[side]
        def corner(i,co,smile=smile,sign=sign):
            if i not in roles: return
            kind, data = roles[i]
            weight = ease(-.010,.010,sign*co.x)
            target = g['gen'](kind,data,smile)
            if kind == 'mu':
                target.z += .014*ease(.013,.063,abs(co.x))
            return co.lerp(target,weight)
        def question(i,co):
            if i in brows and co.x*sign>0:
                w = ease(.006,.054,abs(co.x))
                return co+Vector((sign*.001,-.0015,.004+.007*w))
        def intent(i,co):
            if i in brows and co.x*sign>0:
                return co+Vector((-sign*.002,-.001,-.007*ease(.070,.018,abs(co.x))))
            if i in lids and lids[i][0]==side:
                _,c,r,a,t = lids[i]
                e = g['lid_open'](side,a)-math.radians(16)
                return g['sph'](c,r,a,e+(g['LID_TOP']-e)*t)
        key('Smile'+side,corner)
        key('Question'+side,question)
        key('Focus'+side,intent)

    # The six phonetic shapes include the full lip/jaw travel when auditioned
    # alone. Subtract the hinge contribution from the lower arch and lips at
    # playback, keeping the outside seam welded to the skinned chin.
    pin = Vector(g['B']['Jaw'][0])
    inv = Matrix.Rotation(-.047,3,'X')
    def correct(i,co):
        if i not in roles: return
        kind,d = roles[i]
        w = g['jaw_w'](kind,d)
        if kind=='sk': w *= ease(0,1,d[1])
        return co.lerp(pin+inv@(co-pin),w)
    key('HingeCorrection',correct)


def fit(g):
    width = float(os.getenv('BRANN_PORTRAIT_WIDTH','1.14'))
    def transform(p):
        x,y,z = p
        a = abs(x)
        # A sturdy short neck, raised trapezius, heavier upper arms. Keep the
        # wrist sockets and all grip samples in the original armature frame.
        skull = ease(1.505,1.58,z)
        core = ease(.399,.245,a)*ease(.68,.99,z)*(1-skull)
        trap = ease(1.28,1.445,z)*ease(1.56,1.485,z)*ease(.34,.105,a)
        arm = ease(.93,1.145,z)*ease(1.445,1.27,z)*ease(.26,.34,a)
        stance = ease(.77,.29,z)*ease(.005,.085,a)*ease(.32,.265,a)
        return (x*(1+(width-1)*skull+.087*core)+math.copysign(.041*stance,x),
                y*(1+.08*core+.14*arm)-math.copysign(.035*stance,x),
                z+(.007+.035*ease(.07,.156,a))*trap)
    for name in ('body','face','eyes','hair','gearo','apron'):
        mesh = g[name].data
        if mesh.shape_keys:
            for shape in mesh.shape_keys.key_blocks:
                for v in shape.data: v.co = transform(v.co)
            for v,k in zip(mesh.vertices,mesh.shape_keys.key_blocks[0].data): v.co = k.co
        else:
            for v in mesh.vertices:
                v.co = transform(v.co)
                if name=='hair':
                    v.co.y -= .091*ease(1.588,1.473,v.co.z)*ease(-.004,-.061,v.co.y)
        mesh.update()
    for name,(h,t,parent,deform) in list(g['B'].items()):
        if name.startswith(('Eye','Foot','Shin','Thigh')):
            g['B'][name] = (transform(h),transform(t),parent,deform)
    # Cheeks move the lower lid and apple on the continuous head. Fall to
    # zero before reaching the lip seam, temples, nose and upper lid.
    body = g['body']
    body.shape_key_add(name='Basis',from_mix=False)
    for side,sign in (('L',1),('R',-1)):
        cheek = body.shape_key_add(name='Cheek'+side,from_mix=False)
        for v in body.data.vertices:
            x,y,z=v.co
            if y>-.054 or not 1.635<z<1.684: continue
            w = ease(.032,.012,abs(x/width-sign*.043))*ease(-.054,-.092,y)
            w *= ease(1.635,1.660,z)*ease(1.684,1.677,z)
            cheek.data[v.index].co += Vector((.0018*sign,-.0045,.0030))*w   # SECOND PASS: apple rounds, lid not squeezed
