"""Weights along the shoulder surface and attachment weights on the fitted shirt."""
import heapq
from mathutils import Vector
from mathutils.geometry import barycentric_transform


def sleeve_membership(mesh):
    """Blend along the connected shoulder. Adjacent arm and torso skin stay independent."""
    points = [v.co.copy() for v in mesh.vertices]
    neighbours = [[] for _ in points]
    for edge in mesh.edges:
        a,b = edge.vertices
        distance = (points[a]-points[b]).length
        neighbours[a].append((b,distance))
        neighbours[b].append((a,distance))
    lower = {i for i,p in enumerate(points) if p.z < 1.265}
    arms, torso = set(),set()
    while lower:
        group = [lower.pop()]
        for i in group:
            for j,_ in neighbours[i]:
                if j in lower:
                    lower.remove(j)
                    group.append(j)
        if min(abs(points[i].x) for i in group) > 0.19:
            arms.update(group)
        else:
            torso.update(group)
    if not arms or not torso: raise ValueError("Bind-pose underarm surfaces are fused")
    for i,p in enumerate(points):
        if p.z < 1.265: continue
        if abs(p.x)<0.10 or p.z>1.515: torso.add(i)
        elif abs(p.x)>0.28: arms.add(i)
    def distances(seeds):
        costs=[float("inf")]*len(points)
        queue=[(0,i) for i in seeds]
        heapq.heapify(queue)
        for i in seeds: costs[i]=0
        while queue:
            cost,i=heapq.heappop(queue)
            if cost!=costs[i]:continue
            for j,length in neighbours[i]:
                new=cost+length
                if new<costs[j]:
                    costs[j]=new
                    heapq.heappush(queue,(new,j))
        return costs
    da,dt=distances(arms),distances(torso)
    result={}
    for p,a,t in zip(points,da,dt):
        u=t/(a+t) if a+t<float('inf') and a+t>0 else 0
        result[tuple(p)]=u*u*(3-2*u)
    return result


def attachment_weights(body, tree, point):
    hit,_,index,_=tree.find_nearest(point)
    if hit is None: raise ValueError("Unattached garment vertex")
    ids=body.data.polygons[index].vertices
    # All source n-gons are planar here. Use the nearest fan triangle,
    # clamping at the edge when projection lands on a seam.
    best=None
    for j in range(1,len(ids)-1):
        verts=[body.data.vertices[i] for i in (ids[0],ids[j],ids[j+1])]
        a,b,c=[v.co for v in verts]
        if (b-a).cross(c-a).length_squared<1e-17:continue
        factors=barycentric_transform(hit,a,b,c,Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1)))
        rank=min(factors)
        if best is None or rank>best[0]: best=(rank,verts,factors)
        if rank>=0: break
    if best is None:
        verts,factors=[body.data.vertices[ids[0]]],[1.]
    else: _,verts,factors=best
    totals={}
    for v,f in zip(verts,factors):
        for g in v.groups:
            name=body.vertex_groups[g.group].name
            totals[name]=totals.get(name,0.0)+max(f,0.)*g.weight
    values=sorted(((w,n) for n,w in totals.items() if w>0),reverse=True)[:4]
    total=sum(w for w,_ in values)
    return [(w/total,n) for w,n in values]
