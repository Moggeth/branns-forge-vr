"""Cut a convex perioral border through the anatomical lips and remove the enclosed throat."""
import math
import bmesh
from mathutils import Vector


def cut_mouth(mesh, width, height, centre_z):
    sides = 40
    planes = []
    for i in range(sides):
        angle = math.tau*(i+0.5)/sides
        normal = Vector((math.cos(angle)/width,0,math.sin(angle)/height))
        point = Vector((width*math.cos(angle),0,centre_z+height*math.sin(angle)))
        planes.append((normal.normalized(),point))
    def front_region(face):
        p = face.calc_center_median()
        return abs(p.x)<width+0.022 and abs(p.z-centre_z)<height+0.022 and p.y < -0.062
    for i,(normal,point) in enumerate(planes):
        crossed = []
        for face in mesh.faces:
            if not front_region(face):continue
            dots=[(v.co-point).dot(normal) for v in face.verts]
            if min(dots)<-1e-7 and max(dots)>1e-7 and all(
                (face.calc_center_median()-p).dot(n)<0.015 for n,p in planes[:i]):
                crossed.append(face)
        edges = {e for face in crossed for e in face.edges}
        verts = {v for e in edges for v in e.verts}
        if crossed:
            bmesh.ops.bisect_plane(mesh,geom=[*verts,*edges,*crossed],dist=1e-7,plane_co=point,plane_no=normal)
    inside = [face for face in mesh.faces if front_region(face)
              and all((face.calc_center_median()-p).dot(n)<1e-7 for n,p in planes)]
    bmesh.ops.delete(mesh,geom=inside,context='FACES')
    # The original closed mouth also enclosed an inner sheet behind the lips.
    # Once its opening is cut, that detached surface no longer belongs to Brann's skin.
    start=min(mesh.verts,key=lambda v:v.co.z)
    seen={start};stack=[start]
    while stack:
        v=stack.pop()
        for e in v.link_edges:
            other=e.other_vert(v)
            if other not in seen:seen.add(other);stack.append(other)
    scrap=[v for v in mesh.verts if v not in seen and abs(v.co.x)<0.09 and 1.54<v.co.z<1.67]
    if scrap:bmesh.ops.delete(mesh,geom=scrap,context='VERTS')
    # Follow the actual outer skin boundary so its vertices retain their exact
    # positions and normals when the deforming skin patch is built.
    adjacent={}
    for edge in mesh.edges:
        if not edge.is_boundary:continue
        a,b=edge.verts
        if any(v.co.y>-.084 or abs(v.co.z-centre_z)>height+.001 or abs(v.co.x)>width+.001 for v in (a,b)):continue
        adjacent.setdefault(a,[]).append(b);adjacent.setdefault(b,[]).append(a)
    if not adjacent or any(len(v)!=2 for v in adjacent.values()):
        raise ValueError('The cut did not produce a closed outer lip boundary')
    first=max(adjacent,key=lambda v:v.co.x)
    loop=[first];prev=None
    while True:
        nxt=next(v for v in adjacent[loop[-1]] if v!=prev)
        if nxt==first:break
        prev=loop[-1];loop.append(nxt)
    if len(loop)!=len(adjacent):raise ValueError('Unexpected additional opening in perioral skin')
    return [v.co.copy() for v in loop]
