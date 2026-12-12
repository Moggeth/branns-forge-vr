# Deterministic builder for Brann's Forge yard fittings: furniture_plaque, sign, bench, cradle.
# Authored in Godot coords (X right, Y up, +Z front); converted to Blender (x,-z,y); exported export_yup=True.
import bpy, bmesh, math, os, random
import numpy as np
from mathutils import Vector, Matrix
HERE=os.path.dirname(os.path.abspath(__file__)); OUT=os.path.normpath(os.path.join(HERE,'..','output'))
os.makedirs(OUT,exist_ok=True)
TILE={'oak':0,'oakd':1,'teal':2,'gold':3,'copper':4,'inset':5,'garnet':6,'iron':7,'ivory':8}
# base colour (srgb), roughness, metal, grain type
SPEC={'oak':((0.62,0.40,0.20),0.62,0.0,'wood'),'oakd':((0.36,0.21,0.11),0.68,0.0,'wood'),
 'teal':((0.05,0.33,0.36),0.38,0.0,'glaze'),'gold':((0.86,0.62,0.28),0.34,1.0,'metal'),
 'copper':((0.74,0.40,0.22),0.40,1.0,'metal'),'inset':((0.07,0.13,0.15),0.72,0.0,'slate'),
 'garnet':((0.46,0.07,0.08),0.85,0.0,'cloth'),'iron':((0.16,0.18,0.22),0.52,0.8,'metal'),'ivory':((0.86,0.80,0.66),0.55,0.0,'glaze')}
def g2b(x,y,z): return Vector((x,-z,y))
def noise(rng,n,octs=(4,8,16,32)):
    a=np.zeros((n,n))
    for i,o in enumerate(octs):
        s=rng.random((o,o)); rp=-(-n//o); r=np.kron(s,np.ones((rp,rp)))[:n,:n]
        k=max(1,rp//2); r=(r+np.roll(r,k,0)+np.roll(r,k,1)+np.roll(np.roll(r,k,0),k,1))/4
        a+=r/(1.6**i)
    a-=a.min(); return a/max(a.max(),1e-6)
def make_atlas(name,n):
    # 3x3 grid of tiles, each tile mapped per-face (u along long axis); border = crevice shading
    rng=np.random.default_rng(7); g=3; t=n//g
    col=np.zeros((n,n,4)); orm=np.zeros((n,n,4)); col[...,3]=1; orm[...,3]=1
    yy,xx=np.mgrid[0:t,0:t]/(t-1)
    edge=np.minimum(np.minimum(xx,1-xx),np.minimum(yy,1-yy))
    for key,idx in TILE.items():
        c,r,m,kind=SPEC[key]; nz=noise(rng,t); fine=noise(rng,t,(16,32,64))
        lin=np.array(c)**2.2
        if kind=='wood':
            gr=np.sin((yy*38+nz*5.0)*math.pi)*0.5+0.5; gr=gr**3
            v=0.80+0.30*nz-0.22*gr+0.08*fine
        elif kind=='glaze':
            v=0.78+0.38*nz+0.10*fine; v=v-0.25*(fine>0.86)  # crackle/pooling
        elif kind=='metal':
            v=0.85+0.25*nz+0.10*(fine>0.7)  # hammered glints
        elif kind=='slate': v=0.85+0.25*nz+0.08*fine
        else:
            v=0.82+0.18*nz+0.10*(np.sin(xx*t*0.9)*np.sin(yy*t*0.9)>0)
        ao=np.clip(edge/0.11,0,1)**0.55; ao=0.55+0.45*ao
        wear=(edge<0.035)&(nz>0.55)  # painted edge wear on raised rims
        rgb=lin[None,None,:]*v[...,None]*ao[...,None]
        if kind in('glaze','slate'):  # patina reveals copper/oak at worn edges
            rgb=np.where(wear[...,None],np.array([0.35,0.17,0.07])[None,None,:],rgb)
        if kind=='metal':  # verdigris in crevices
            pat=(edge<0.06)&(nz<0.35); rgb=np.where(pat[...,None],rgb*0.4+np.array([0.03,0.16,0.13]),rgb)
        if kind=='wood':
            rgb=np.where(wear[...,None],rgb*1.25,rgb)
        rgb=np.clip(rgb,0,0.82)  # no false white highlights
        rough=np.clip(r+0.15*(nz-0.5)+0.25*(1-ao),0.15,0.95)
        ty,tx=divmod(idx,g); y0=n-(ty+1)*t; x0=tx*t
        col[y0:y0+t,x0:x0+t,:3]=rgb**(1/2.2)
        orm[y0:y0+t,x0:x0+t,0]=ao; orm[y0:y0+t,x0:x0+t,1]=rough; orm[y0:y0+t,x0:x0+t,2]=m*(0.6+0.4*ao)
    ims=[]
    for nm,arr,cs in((name+'_BaseColor',col,'sRGB'),(name+'_ORM',orm,'Non-Color')):
        im=bpy.data.images.new(nm,n,n,alpha=False); im.colorspace_settings.name=cs
        im.pixels.foreach_set(arr.astype(np.float32).ravel()); im.filepath_raw=os.path.join(OUT,'_tmp_'+nm+'.png'); im.file_format='PNG'; im.pack()
        ims.append(im)
    return ims,g
def material(name,ims):
    m=bpy.data.materials.new(name); m.use_nodes=True; nt=m.node_tree; b=nt.nodes['Principled BSDF']
    tc=nt.nodes.new('ShaderNodeTexImage'); tc.image=ims[0]; to=nt.nodes.new('ShaderNodeTexImage'); to.image=ims[1]
    sp=nt.nodes.new('ShaderNodeSeparateColor')
    nt.links.new(tc.outputs[0],b.inputs['Base Color']); nt.links.new(to.outputs[0],sp.inputs[0])
    nt.links.new(sp.outputs[1],b.inputs['Roughness']); nt.links.new(sp.outputs[2],b.inputs['Metallic'])
    return m
class Builder:
    def __init__(s): s.bm=bmesh.new(); s.tiles=[]
    def _tag(s,faces,mat):
        for f in faces: f.material_index=TILE[mat]
    def box(s,c,size,mat,bev=0.0,seg=1):
        r=bmesh.ops.create_cube(s.bm,size=1.0); vs=r['verts']
        for v in vs:
            p=Vector((v.co.x*size[0]+c[0],v.co.y*size[1]+c[1],v.co.z*size[2]+c[2])); v.co=g2b(*p)
        faces=list({f for v in vs for f in v.link_faces}); s._tag(faces,mat)
        if bev>0:
            es=list({e for v in vs for e in v.link_edges})
            res=bmesh.ops.bevel(s.bm,geom=es+vs,offset=bev,segments=seg,profile=0.5,affect='EDGES',clamp_overlap=True)
            s._tag(res['faces'],mat)
    def lathe(s,prof,cx,cz,mats,n=12,axis='y',base=0.0):
        # prof: list of (radius, height) along axis; mats per segment
        rings=[]
        for (r,h) in prof:
            ring=[]
            for i in range(n):
                a=2*math.pi*(i+0.5)/n; u,w=math.cos(a)*r,math.sin(a)*r
                if axis=='y': p=(cx+u,base+h,cz+w)
                elif axis=='z': p=(cx+u,cz+w,base+h)  # cx->x, cz->y
                else: p=(base+h,cx+u,cz+w)
                ring.append(s.bm.verts.new(g2b(*p)))
            rings.append(ring)
        for k in range(len(rings)-1):
            for i in range(n):
                a,b=rings[k][i],rings[k][(i+1)%n]; c,d=rings[k+1][(i+1)%n],rings[k+1][i]
                f=s.bm.faces.new((a,b,c,d)); f.material_index=TILE[mats[min(k,len(mats)-1)]]
        f=s.bm.faces.new(list(reversed(rings[0]))); f.material_index=TILE[mats[0]]
        f=s.bm.faces.new(rings[-1]); f.material_index=TILE[mats[-1]]
    def star(s,c,r_out,r_in,h,mat,pts=8,face='z',rot=0.0):
        # gilded sunburst boss: raised pyramid star facing +Z (or +Y)
        def P(u,v,w):
            return g2b(c[0]+u,c[1]+v,c[2]+w) if face=='z' else g2b(c[0]+u,c[1]+w,c[2]-v)
        rim=[]
        for i in range(pts*2):
            a=rot+math.pi*i/pts; r=r_out if i%2==0 else r_in
            rim.append(s.bm.verts.new(P(math.cos(a)*r,math.sin(a)*r,0)))
        top=s.bm.verts.new(P(0,0,h))
        for i in range(len(rim)):
            f=s.bm.faces.new((rim[i],rim[(i+1)%len(rim)],top)); f.material_index=TILE[mat]
        f=s.bm.faces.new(list(reversed(rim))); f.material_index=TILE[mat]
    def finish(s,name,mat,g,parent=None,smooth_angle=40):
        bm=s.bm; bm.normal_update()
        uv=bm.loops.layers.uv.new('UVMap'); t=1.0/g; pad=0.012*t
        for f in bm.faces:
            nrm=f.normal; ax=max(range(3),key=lambda i:abs(nrm[i]))
            o=[i for i in range(3) if i!=ax]
            pts=[(l.vert.co[o[0]],l.vert.co[o[1]]) for l in f.loops]
            us=[p[0] for p in pts]; vs=[p[1] for p in pts]
            du=max(us)-min(us) or 1e-6; dv=max(vs)-min(vs) or 1e-6
            swap=du>dv  # grain (tile v) runs along long axis
            idx=f.material_index; ty,tx=divmod(idx,g); u0=tx*t; v0=1-(ty+1)*t
            for l,(a,b) in zip(f.loops,pts):
                p=(a-min(us))/du; q=(b-min(vs))/dv
                if swap: p,q=q,p
                l[uv].uv=(u0+pad+p*(t-2*pad), v0+pad+q*(t-2*pad))
        for f in bm.faces: f.material_index=0; f.smooth=True
        bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=1e-5)
        me=bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
        me.set_sharp_from_angle(angle=math.radians(smooth_angle))
        me.materials.append(mat)
        ob=bpy.data.objects.new(name,me); bpy.context.scene.collection.objects.link(ob)
        if parent: ob.parent=parent
        return ob, sum(len(p.vertices)-2 for p in me.polygons)
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
def empty(name):
    e=bpy.data.objects.new(name,None); bpy.context.scene.collection.objects.link(e); return e
def export(fn):
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT,fn),export_format='GLB',export_yup=True,export_apply=True,
        export_image_format='AUTO',export_materials='EXPORT',export_vertex_color='NONE',export_animations=False,export_extras=False)
METRICS={}
def framed_board(B,hx,ylo,yhi,inner_x,inner_ylo,inner_yhi,zb,zf,zface,corner_h,frame_mat='gold',back='oakd'):
    # back slab (oak), raised gilded frame rails, copper inner lip, corner sunbursts
    B.box(((0),(ylo+yhi)/2,(zb+zface-0.005)/2),(2*hx-0.02,yhi-ylo-0.02,zface-zb-0.005),back,bev=0.008)
    w_side=hx-inner_x; zc=(zface-0.012+zf)/2; zh=zf-(zface-0.012)
    for sx in(-1,1):
        B.box((sx*(inner_x+w_side/2),(ylo+yhi)/2,zc),(w_side,yhi-ylo,zh),frame_mat,bev=min(0.012,w_side*0.3),seg=1)
    for y0,y1 in((inner_yhi,yhi),(ylo,inner_ylo)):
        B.box((0,(y0+y1)/2,zc),(2*inner_x,y1-y0,zh*0.82),frame_mat,bev=min(0.010,(y1-y0)*0.3),seg=1)
    # dark-teal inner bead (copper) around the clear centre
    lip=0.012
    for sx in(-1,1): B.box((sx*(inner_x-lip/2),(inner_ylo+inner_yhi)/2,zface+0.004),(lip,inner_yhi-inner_ylo,0.008),'copper')
    for sy,yy in((1,inner_yhi),(-1,inner_ylo)): B.box((0,yy-sy*lip/2,zface+0.004),(2*inner_x-2*lip,lip,0.008),'copper')
    # corner sunburst ornaments
    cw=min(w_side,(yhi-inner_yhi))
    for sx in(-1,1):
        for yy in(((inner_yhi+yhi)/2),((ylo+inner_ylo)/2)):
            B.star((sx*(inner_x+w_side/2),yy,zf),cw*0.46,cw*0.2,corner_h,'gold',pts=6,rot=math.pi/6)
# ---------------- furniture_plaque ----------------
def build_plaque():
    reset(); ims,g=make_atlas('Plaque',512); mat=material('M_Plaque_GildedTeal',ims)
    B=Builder()
    # writeable face: clear dark-teal inset, front plane z=0 (contract)
    B.box((0,0,-0.006),(1.0,1.0,0.012),'inset')
    framed_board(B,0.56,-0.56,0.56,0.5,-0.5,0.5,-0.06,0.015,0.0,0.009)
    ob,tris=B.finish('plaque_backing',mat,g,smooth_angle=30)
    export('furniture_plaque.glb'); METRICS['furniture_plaque.glb']=(tris,1,ob.dimensions.copy())
def build_sign():
    reset(); ims,g=make_atlas('Sign',512); mat=material('M_Sign_GildedOak',ims)
    root=empty('Sign')
    B=Builder()
    framed_board(B,0.5,-0.6,0.579,0.4,-0.4,0.4,-0.05,0.05,0.015,0.016,back='oak')
    # small gilded crest finial top + pendant bottom (stay inside old bounds)
    B.star((0,0.49,0.05),0.06,0.026,0.016,'gold',pts=6,rot=math.pi/2)
    B.star((0,-0.5,0.05),0.05,0.022,0.012,'gold',pts=6,rot=math.pi/2)
    body,t1=B.finish('Sign_Body',mat,g,parent=root,smooth_angle=30)
    ims2,_=ims,g; fm=bpy.data.materials.new('M_Slate_Field'); fm.use_nodes=True
    nt=fm.node_tree; b=nt.nodes['Principled BSDF']; tc=nt.nodes.new('ShaderNodeTexImage'); tc.image=ims[0]
    to=nt.nodes.new('ShaderNodeTexImage'); to.image=ims[1]; sp=nt.nodes.new('ShaderNodeSeparateColor')
    nt.links.new(tc.outputs[0],b.inputs['Base Color']); nt.links.new(to.outputs[0],sp.inputs[0])
    nt.links.new(sp.outputs[1],b.inputs['Roughness']); nt.links.new(sp.outputs[2],b.inputs['Metallic'])
    F=Builder(); F.box((0,0,0.025),(0.8,0.8,0.02),'inset')
    field,t2=F.finish('Sign_LetterField',fm,g,parent=root,smooth_angle=30)
    export('sign.glb'); METRICS['sign.glb']=(t1+t2,2,None)
# ---------------- bench ----------------
LEG=[(0.05,0.0),(0.062,0.012),(0.062,0.05),(0.048,0.06),(0.044,0.13),(0.052,0.16),(0.058,0.24),(0.052,0.34),(0.040,0.42),(0.046,0.48),(0.056,0.52),(0.050,0.56)]
def leg(B,x,z,top,mats_bottom='gold'):
    prof=[(r,h) for r,h in LEG]; s=(top-0.0)/0.56
    prof=[(r,h*s) for r,h in prof]
    B.lathe(prof,x,z,[mats_bottom,mats_bottom,'oak','gold','oak','oak','oak','oak','gold','oak','oak'],n=12)
def build_bench():
    reset(); ims,g=make_atlas('Bench',1024); mat=material('M_Bench_HoneyOakTeal',ims)
    root=empty('Bench'); B=Builder()
    TOP=0.959
    B.box((0,TOP-0.035,0.0075),(1.55,0.07,0.859),'oak',bev=0.014,seg=2)          # thick honey-oak top, x±0.775 z -0.422..0.437
    B.box((0,TOP-0.082,0.0075),(1.47,0.03,0.80),'oakd',bev=0.008)               # moulded under-lip
    for sz,zf in((1,0.405),(-1,-0.39)):
        B.box((0,0.78,zf-sz*0.02),(1.30,0.16,0.04),'teal',bev=0.006)            # glazed peacock apron panels
        for yy in(0.70,0.86): B.box((0,yy,zf),(1.32,0.022,0.02),'gold',bev=0.004)  # gilded mouldings
        B.star((0,0.78,zf),0.055,0.022,0.012,'gold',pts=12,face='z' if sz>0 else 'z')
    for sx in(-1,1): B.box((sx*0.66,0.78,0.0075),(0.04,0.16,0.70),'teal',bev=0.006)
    for sx in(-1,1):
        for sz in(-1,1):
            leg(B,sx*0.665,0.0075+sz*0.33,TOP-0.1)
            B.box((sx*0.665,0.78,0.0075+sz*0.33),(0.12,0.17,0.12),'oakd',bev=0.012,seg=2)  # carved leg block
            B.star((sx*0.665,0.78,0.0075+sz*0.33+sz*0.061),0.04,0.016,0.008,'gold',pts=8) if sz>0 else None
    for sz in(-1,1): B.box((0,0.16,0.0075+sz*0.33),(1.30,0.05,0.045),'oakd',bev=0.01)   # stretchers
    B.box((0,0.16,0.0075),(0.05,0.045,0.62),'oakd',bev=0.01)
    for sx in(-1,1):
        for sz in(-1,1): B.lathe([(0.012,0),(0.012,0.006),(0.007,0.009)],sx*0.72,0.0075+sz*0.38,['copper'],n=8,base=TOP)  # copper rivets
    # garnet runner with gold stripe (old cloth band)
    B.box((0,TOP+0.008,0.27),(0.93,0.016,0.205),'garnet',bev=0.004)
    for zz in(0.18,0.36): B.box((0,TOP+0.0165,zz),(0.93,0.002,0.012),'gold')
    for sx in(-1,1): B.box((sx*0.68,TOP-0.035,0.432),(0.12,0.05,0.008),'copper',bev=0.002)  # corner straps (front)
    ob,t=B.finish('Bench_Body',mat,g,parent=root)
    export('bench.glb'); METRICS['bench.glb']=(t,1,None)
# ---------------- cradle ----------------
def build_cradle():
    reset(); ims,g=make_atlas('Cradle',1024); mat=material('M_Cradle_HoneyOakTeal',ims)
    root=empty('Cradle'); B=Builder()
    zc=0.008
    for sx in(-1,1):
        for sz in(-1,1):
            leg(B,sx*0.70,zc+sz*0.29,0.86)
            B.box((sx*0.70,0.88,zc+sz*0.29),(0.13,0.06,0.13),'oakd',bev=0.012,seg=2)
    B.box((0,0.89,zc),(1.574,0.024,0.736),'oak',bev=0.008)                                # deck x±0.787
    # gallery rim to 0.952, copper capped
    for sz in(-1,1): B.box((0,0.92,zc+sz*0.345),(1.574,0.04,0.046),'oak',bev=0.01,seg=2)
    for sx in(-1,1): B.box((sx*0.764,0.92,zc),(0.046,0.04,0.644),'oak',bev=0.01,seg=2)
    for sz in(-1,1): B.box((0,0.946,zc+sz*0.345),(1.58,0.012,0.03),'copper',bev=0.004)
    for sx in(-1,1): B.box((sx*0.764,0.946,zc),(0.03,0.012,0.66),'copper',bev=0.004)
    # display bed: garnet cushion with teal border + bronze studs
    B.box((0,0.912,zc),(0.73,0.024,0.27),'teal',bev=0.008)
    B.box((0,0.916,zc),(0.66,0.02,0.21),'garnet',bev=0.008,seg=2)
    for sx in(-1,1):
        for sz in(-1,1): B.lathe([(0.012,0),(0.012,0.004),(0.006,0.008)],sx*0.34,zc+sz*0.11,['gold'],n=8,base=0.912)
    # front apron: text panel (dark inset, clear) y 0.70..0.86, face z~0.372, gold frame to 0.376
    B.box((0,0.77,0.33),(1.29,0.22,0.06),'oakd',bev=0.008)
    B.box((0,0.78,0.366),(1.26,0.16,0.012),'inset',bev=0.002)
    for yy in(0.695,0.865): B.box((0,yy,0.366),(1.30,0.014,0.02),'gold',bev=0.004)
    for sx in(-1,1):
        B.box((sx*0.643,0.78,0.366),(0.014,0.184,0.02),'gold',bev=0.004)
        B.star((sx*0.643,0.865,0.376),0.022,0.009,0.0,'gold',pts=8) if False else None
    # back & side aprons (teal glaze with gold beads)
    B.box((0,0.78,-0.33),(1.29,0.18,0.04),'teal',bev=0.006)
    for sx in(-1,1): B.box((sx*0.70,0.78,zc),(0.04,0.18,0.45),'teal',bev=0.006)
    for sx in(-1,1): B.star((sx*0.72,0.78,zc),0.045,0.018,0.01,'gold',pts=8,face='z') if False else None
    # lower shelf + carved drawer front below button zone (kept behind z 0.36)
    B.box((0,0.17,zc),(1.30,0.03,0.52),'oakd',bev=0.008)
    for sz in(-1,1): B.box((0,0.17,zc+sz*0.29),(1.30,0.05,0.04),'oak',bev=0.01)
    B.box((0,0.30,0.28),(1.10,0.05,0.025),'teal',bev=0.006)
    B.star((0,0.30,0.2925),0.035,0.014,0.01,'gold',pts=8)
    ob,t=B.finish('Cradle_Body',mat,g,parent=root)
    export('cradle.glb'); METRICS['cradle.glb']=(t,1,None)
def bounds_report(fn):
    reset(); bpy.ops.import_scene.gltf(filepath=os.path.join(OUT,fn))
    mn=[1e9]*3; mx=[-1e9]*3; mats=set(); tris=0
    for o in bpy.data.objects:
        if o.type!='MESH': continue
        for v in o.data.vertices:
            p=o.matrix_world@v.co
            for i in range(3): mn[i]=min(mn[i],p[i]); mx[i]=max(mx[i],p[i])
        mats|={m.name for m in o.data.materials}; tris+=sum(len(p.vertices)-2 for p in o.data.polygons)
    gmn=(mn[0],mn[2],-mx[1]); gmx=(mx[0],mx[2],-mn[1])
    line='%s tris=%d mats=%s godot_min=%s godot_max=%s'%(fn,tris,sorted(mats),tuple(round(x,3) for x in gmn),tuple(round(x,3) for x in gmx))
    print('REPORT',line); return line
import sys
only=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
steps=[('furniture_plaque.glb',build_plaque),('sign.glb',build_sign),('bench.glb',build_bench),('cradle.glb',build_cradle)]
lines=[]
for fn,fnc in steps:
    if only and fn not in only: continue
    fnc(); lines.append(bounds_report(fn))
with open(os.path.join(OUT,'_metrics.txt'),'a') as f: f.write('\n'.join(lines)+'\n')
for p in os.listdir(OUT):
    if p.startswith('_tmp_'): os.remove(os.path.join(OUT,p))
