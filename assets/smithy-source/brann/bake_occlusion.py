"""Short-range visibility for the assembled model, in its common rest space.

The handheld tools and the eyes move independently and must never project a
permanent shadow onto the skin. Use only nearby geometry, then carry a single
linear visibility field through skinning and morphs as glTF COLOR_0.
"""
from math import cos, sin, sqrt
from time import perf_counter

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def _tree(meshes):
    points, triangles = [], []
    for mesh in meshes:
        mesh.update()
        mesh.calc_loop_triangles()
        base = len(points)
        points.extend(v.co[:] for v in mesh.vertices)
        triangles.extend(tuple(i + base for i in t.vertices) for t in mesh.loop_triangles)
    return BVHTree.FromPolygons(points, triangles, all_triangles=True)


def _visibility(mesh, tree, samples=72):
    # Stable spherical Fibonacci lattice. Only the outward hemisphere
    # contributes. Smooth the remaining quadrature error along actual edges,
    # never from one overlapping lock to the lock below it.
    directions = []
    for i in range(samples):
        z = 1 - 2 * (i + .5) / samples
        r, a = sqrt(1 - z*z), 2.399963229728653 * i
        directions.append(Vector((r * cos(a), r * sin(a), z)))
    result = np.empty(len(mesh.vertices), np.float32)
    cast = tree.ray_cast
    radius = .060
    for v in mesh.vertices:
        normal = v.normal
        origin = v.co + normal * .00045
        weight = blocked = 0.0
        for direction in directions:
            cosine = direction.dot(normal)
            if cosine <= 0.02:
                continue
            weight += cosine
            gap = cast(origin, direction, radius)[3]
            if gap is not None:
                blocked += cosine * (1.0 - gap / radius)**2
        result[v.index] = blocked / max(.001, weight)
    edges = np.empty(len(mesh.edges) * 2, np.int32)
    mesh.edges.foreach_get("vertices", edges)
    other = edges.reshape(-1, 2)[:, ::-1].ravel()
    degree = np.bincount(edges, minlength=len(result))
    adjacent = np.bincount(edges, weights=result[other], minlength=len(result))
    return .65 * result + .35 * adjacent / np.maximum(1, degree)


def bake(objects):
    start = perf_counter()
    meshes = [obj.data for obj in objects]
    tree = _tree(meshes)
    for mesh in meshes:
        blocked = _visibility(mesh, tree)
        # Teeth, tongue and inner lips are hidden at rest and become visible
        # during speech. Do not bake a closed mouth into those surfaces.
        response = np.full(len(mesh.vertices), .87, dtype=np.float32)
        materials = {i for i, m in enumerate(mesh.materials)
                     if m.name in ('Teeth', 'Tongue', 'MouthInterior', 'Lips', 'LensGlass')}
        for p in mesh.polygons:
            if p.material_index in materials:
                response[list(p.vertices)] = .16
        colors = np.ones((len(response), 4), np.float32)
        colors[:, :3] = (1.0 - response * blocked)[:, None]
        attr = mesh.color_attributes.new(name="Visibility", type='FLOAT_COLOR', domain='POINT')
        attr.data.foreach_set('color', colors.ravel())
        mesh.color_attributes.active_color = attr
        print("VISIBILITY", mesh.name, len(colors), np.round(np.percentile(colors[:, 0], [5,50,95]), 3), flush=True)
    print("VISIBILITY_BAKE_SECONDS", round(perf_counter()-start, 3), flush=True)
