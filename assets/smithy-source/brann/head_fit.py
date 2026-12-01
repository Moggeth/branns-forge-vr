"""Fit the anatomical head to the sculpted torso with a single weighted neck surface."""
import math
import bmesh
from mathutils import Vector
from wrist_seam import ordered_ring


def plane_ring(mesh, geom, height, keep_above):
    result = bmesh.ops.bisect_plane(mesh,geom=geom,dist=1e-6,
        plane_co=(0,0,height),plane_no=(0,0,1),
        clear_inner=keep_above,clear_outer=not keep_above)
    edges = [e for e in result["geom_cut"] if isinstance(e,bmesh.types.BMEdge)
             and e.is_valid and e.is_boundary]
    neighbours = {}
    for edge in edges:
        for vert in edge.verts:neighbours.setdefault(vert,[]).append(edge.other_vert(vert))
    if not neighbours or any(len(v)!=2 for v in neighbours.values()):
        raise ValueError("Neck cut is not closed")
    start = next(iter(neighbours))
    ring=[start]
    previous=None
    while True:
        nxt=next(v for v in neighbours[ring[-1]] if v!=previous)
        if nxt==start:break
        previous=ring[-1];ring.append(nxt)
    if len(ring)!=len(neighbours):raise ValueError("Multiple loops at the neck cut")
    return ordered_ring(ring,Vector((0,0,1)),Vector((1,0,0)),Vector((0,1,0)))


def attach_head(body, head):
    mesh=bmesh.new()
    mesh.from_mesh(body.data)
    torso,ta=plane_ring(mesh,[*mesh.verts,*mesh.edges,*mesh.faces],1.524,False)
    points=[mesh.verts.new(co) for co in head['verts']]
    faces=[mesh.faces.new([points[i] for i in f]) for f in head['faces']]
    # Keep the chin low at the front. Trim the original trapezius higher at
    # the sides and back, where it would otherwise bulge out above the collar.
    def rise(y):
        t=min(1,max(0,(y+0.040)/0.085))
        return 0.042*t*t*(3-2*t)
    for v in points: v.co.z-=rise(v.co.y)
    links={edge for face in faces for edge in face.edges}
    neck,na=plane_ring(mesh,[*points,*links,*faces],1.552,True)
    retained={v for v in points if v.is_valid}|set(neck)
    for v in retained:v.co.z+=rise(v.co.y)
    # Align the two independently tessellated borders by radial angle. Sample
    # their actual contours so the bridge leaves no steps at either end.
    def point_at(ring,angle):
        ray=Vector((math.cos(angle), math.sin(angle)))
        for va,vb in zip(ring,ring[1:]+ring[:1]):
            p,q=va.co.xy,vb.co.xy
            edge=q-p
            det=ray.cross(edge)
            if abs(det)<1e-9: continue
            along=p.cross(edge)/det
            fraction=p.cross(ray)/det
            if along>0 and -0.0001<=fraction<=1.0001:
                return va.co.lerp(vb.co,max(0,min(1,fraction)))
        raise ValueError("No neck outline at angle "+str(angle))
    def bridge(low,high):
        low,la=ordered_ring(low,Vector((0,0,1)),Vector((1,0,0)),Vector((0,1,0)))
        high,ha=ordered_ring(high,Vector((0,0,1)),Vector((1,0,0)),Vector((0,1,0)))
        i=j=0
        while i<len(low) or j<len(high):
            a,b=low[i%len(low)],high[j%len(high)]
            if j==len(high) or (i<len(low) and la[i+1]<=ha[j+1]):
                i+=1; verts=(a,low[i%len(low)],b)
            else:
                j+=1; verts=(a,high[j%len(high)],b)
            mesh.faces.new(verts)
    bottom,top=[],[]
    for i in range(80):
        a=math.tau*i/80
        bottom.append(point_at(torso,a))
        top.append(point_at(neck,a))
    previous=torso
    for step in range(1,7):
        u=step/7; row=[]
        for a,b in zip(bottom,top):
            co=a.lerp(b,u)
            # Slightly hollow the neck below the mastoid.
            slim=1-0.050*math.sin(math.pi*u)
            co.x*=slim; co.y*=slim
            row.append(mesh.verts.new(co))
        bridge(previous,row)
        previous=row
    bridge(previous,neck)
    bmesh.ops.recalc_face_normals(mesh,faces=mesh.faces[:])
    if any(not mesh.edges.get((a,b)).is_manifold for ring in (neck,torso) for a,b in zip(ring,ring[1:]+ring[:1])):
        raise ValueError("Incomplete neck seam")
    mesh.to_mesh(body.data)
    mesh.free()
    print("WELDED_NECK",len(torso),len(neck))
