"""Join the arm and hand surfaces while retaining their original UVs and skin weights."""
import math

import bmesh
from mathutils import Vector


def cut_ring(mesh, material, wrist, axis, offset, keep_distal):
    faces = [face for face in mesh.faces if face.material_index == material
             and (face.calc_center_median() - wrist).length < 0.15]
    edges = {edge for face in faces for edge in face.edges}
    vertices = {vert for edge in edges for vert in edge.verts}
    cut = bmesh.ops.bisect_plane(
        mesh, geom=[*vertices, *edges, *faces], plane_co=wrist + axis*offset,
        plane_no=axis, dist=1e-6, clear_inner=keep_distal, clear_outer=not keep_distal)
    border = [edge for edge in cut['geom_cut'] if isinstance(edge, bmesh.types.BMEdge)
              and edge.is_valid and edge.is_boundary]
    adjacent = {}
    for edge in border:
        for vert in edge.verts:
            adjacent.setdefault(vert, []).append(edge.other_vert(vert))
    if len(adjacent) < 8 or any(len(pair) != 2 for pair in adjacent.values()):
        raise ValueError(f'Expected one closed wrist border at {offset} m ({len(adjacent)} vertices)')
    ring = [next(iter(adjacent))]
    prev = None
    while len(ring) < len(adjacent):
        nxt = next(v for v in adjacent[ring[-1]] if v != prev)
        if nxt == ring[0]:
            raise ValueError('Multiple wrist borders in cut')
        prev = ring[-1]
        ring.append(nxt)
    return ring


def ordered_ring(ring, axis, u, v):
    centre = sum((point.co for point in ring), Vector()) / len(ring)
    def angle(point):
        delta = point.co - centre
        return math.atan2(delta.dot(v), delta.dot(u)) % math.tau
    if sum((a.co-centre).cross(b.co-centre).dot(axis)
           for a,b in zip(ring, ring[1:]+ring[:1])) < 0:
        ring.reverse()
    start = min(range(len(ring)), key=lambda i:angle(ring[i]))
    ring = ring[start:] + ring[:start]
    # Accumulate actual perimeter travel. The forearm's decimated triangles
    # can double back slightly in polar angle near a cut.
    lengths = [(b.co-a.co).length for a,b in zip(ring, ring[1:]+ring[:1])]
    stations = [0.]
    for length in lengths:
        stations.append(stations[-1] + length)
    return ring, [s/stations[-1] for s in stations]


def join_wrists(body, hands):
    mesh = bmesh.new()
    mesh.from_mesh(body.data)
    skin = body.data.materials.find('Skin')
    hand_skin = body.data.materials.find('SmithHandSkin')
    uv = mesh.loops.layers.uv.active
    for wrist, axis in hands:
        forearm = cut_ring(mesh, skin, wrist, axis, -0.043, False)
        hand = cut_ring(mesh, hand_skin, wrist, axis, -0.006, True)
        u = axis.orthogonal().normalized()
        v = axis.cross(u)
        proximal, pa = ordered_ring(forearm, axis, u, v)
        distal, da = ordered_ring(hand, axis, u, v)
        i = j = 0
        while i < len(proximal) or j < len(distal):
            a, b = proximal[i % len(proximal)], distal[j % len(distal)]
            if j == len(distal) or (i < len(proximal) and pa[i+1] <= da[j+1]):
                i += 1
                triangle = (a, proximal[i % len(proximal)], b)
            else:
                j += 1
                triangle = (a, distal[j % len(distal)], b)
            face = mesh.faces.new(triangle)
            face.material_index = skin
            face.smooth = True
            for corner in face.loops:
                p = corner.vert.co
                corner[uv].uv = (2*(math.atan2(p.x,-p.y)/math.tau+0.5), 1.5*p.z)
        for ring in (proximal, distal):
            for a,b in zip(ring, ring[1:]+ring[:1]):
                edge = mesh.edges.get((a,b))
                if not edge.is_manifold or not edge.is_contiguous:
                    raise ValueError('New wrist seam has an open or inverted edge')
        print('WRIST_JOIN', wrist.x, len(proximal), len(distal))
    mesh.normal_update()
    mesh.to_mesh(body.data)
    mesh.free()
    body.data.update()
