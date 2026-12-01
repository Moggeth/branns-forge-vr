"""Measure grip coverage on the evaluated skin and the actual exported handle."""
import math
import bpy
from mathutils.bvhtree import BVHTree


def world_surface(obj):
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    try:
        return BVHTree.FromPolygons(
            [evaluated.matrix_world @ vertex.co for vertex in mesh.vertices],
            [polygon.vertices[:] for polygon in mesh.polygons],
        )
    finally:
        evaluated.to_mesh_clear()


def grip_coverage(scene, arm):
    """Count sectors with skin within 5 mm of the shaft in each finger's lane."""
    body = world_surface(next(obj for obj in scene.objects if obj.name.startswith("BrannBody")))
    hammer = world_surface(next(obj for obj in scene.objects if "hammer" in obj.name.lower() and obj.type == "MESH"))
    grip = arm.matrix_world @ arm.pose.bones["HammerSocket"].matrix
    side, shaft, up = (v.normalized() for v in grip.to_3x3().col)
    counts = []
    for offset in (-0.030, -0.010, 0.010, 0.030):
        centre = grip.translation + shaft * offset
        seated = 0
        for sector in range(24):
            angle = math.tau * sector / 24
            direction = side * math.cos(angle) + up * math.sin(angle)
            surface, _, _, _ = hammer.ray_cast(centre, direction, 0.06)
            if surface is None:
                raise ValueError("The grip landmark must lie inside the exported handle")
            # Probe just outside the leather. Its signed distance is negative
            # where the hand surrounds the handle closely enough to touch it.
            probe = surface + direction * 0.005
            skin, normal, _, _ = body.find_nearest(probe, 0.08)
            if skin is not None and (probe - skin).dot(normal) <= 0.0:
                seated += 1
        counts.append(seated)
    return counts


def continuous_grip(arm):
    graph = bpy.context.evaluated_depsgraph_get()
    centre = arm.matrix_world @ arm.pose.bones["HammerSocket"].head
    vertices, faces, indices = [], [], {}
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH":
            continue
        evaluated = obj.evaluated_get(graph)
        mesh = evaluated.to_mesh()
        try:
            positions = [evaluated.matrix_world @ vertex.co for vertex in mesh.vertices]
            for poly in mesh.polygons:
                material = mesh.materials[poly.material_index] if mesh.materials else None
                if not material or "skin" not in material.name.lower():
                    continue
                if (positions[poly.vertices[0]] - centre).length > 0.16:
                    continue
                face = []
                for index in poly.vertices:
                    point = positions[index]
                    # glTF can split a surface at UV and normal seams.
                    key = tuple(round(c, 5) for c in point)
                    if key not in indices:
                        indices[key] = len(vertices)
                        vertices.append(point)
                    face.append(indices[key])
                faces.append(face)
        finally:
            evaluated.to_mesh_clear()
    if not faces:
        raise ValueError("No skinned hand geometry near HammerSocket")
    parents = list(range(len(vertices)))

    def root(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    for face in faces:
        a = root(face[0])
        for v in face[1:]:
            parents[root(v)] = a
    tree = BVHTree.FromPolygons(vertices, faces)
    pads = {}
    for name in ("Palm","ThumbPad","IndexPad","MiddlePad","RingPad","PinkyPad"):
        point = arm.matrix_world @ arm.pose.bones["GripR_" + name].head
        _, _, face, distance = tree.find_nearest(point)
        pads[name] = (root(faces[face][0]), round(distance * 1000, 2))
    return pads
