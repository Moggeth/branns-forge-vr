"""Check the installed GLBs in Blender 4.5, in metres after glTF axis conversion.

blender -b --factory-startup --python-exit-code 1 --python verify_station.py
"""
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


KIT = Path(__file__).resolve().parents[3] / "godot/assets/smithy"


def load_model(relative_path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(KIT / relative_path))
    return [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]


def world_geometry(objects):
    vertices = []
    triangles = []
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    for original in objects:
        obj = original.evaluated_get(graph)
        offset = len(vertices)
        vertices.extend(obj.matrix_world @ vertex.co for vertex in obj.data.vertices)
        obj.data.calc_loop_triangles()
        triangles.extend(tuple(offset + i for i in face.vertices) for face in obj.data.loop_triangles)
    assert triangles
    return vertices, triangles


def contact_plane(objects, samples, direction):
    vertices, triangles = world_geometry(objects)
    tree = BVHTree.FromPolygons(vertices, triangles, all_triangles=True)
    worst = 0.0
    for target in samples:
        # Cast toward the working face from free space. A coincident marker alone
        # cannot prove that the visible steel reaches the point of impact.
        start = target - direction * 0.3
        hit, _, _, _ = tree.ray_cast(start, direction, 0.6)
        assert hit is not None, f"No metal at {target}"
        worst = max(worst, (hit - target).length)
    assert worst < 0.002, f"Contact patch misses by {worst:.5f} m"
    return round(worst * 1000, 3)


def opening_is_clear():
    vertices, faces = world_geometry(load_model("smithy/forge_reredos.glb"))
    # The doorway is a convex horizontal/vertical rectangle extruded through the
    # full depth of the surround. Clip each triangle against it so inverted-U
    # arches and bolts spanning a boundary are checked as well as their vertices.
    for face in faces:
        polygon = [vertices[i] for i in face]
        for axis, sign, bound in [(0, 1, 1.519), (0, -1, 1.519), (2, 1, 2.839)]:
            clipped = []
            for start, end in zip(polygon, polygon[1:] + polygon[:1]):
                a = sign * start[axis] - bound
                b = sign * end[axis] - bound
                if a <= 0:
                    clipped.append(start)
                if (a < 0 < b) or (b < 0 < a):
                    clipped.append(start.lerp(end, a / (a - b)))
            polygon = clipped
            if not polygon:
                break
        assert not polygon, f"Arch enters playable opening near {polygon[0]}"
    return len(faces)


def closed_gate():
    """An exterior light leak puts a sky-coloured line through Brann's face."""
    vertices, faces = world_geometry(load_model("fixtures/foundry_door.glb"))
    tree = BVHTree.FromPolygons(vertices, faces, all_triangles=True)
    tested = 0
    # Include the meeting seam, both jambs and the gap under the lintel.
    for x in (-1.51, -1.46, -0.8, -0.009, 0.0, 0.009, 0.8, 1.46, 1.51):
        for z in (0.04, 0.79, 1.25, 1.63, 2.1, 2.78, 2.83, 2.9):
            hit, _, _, _ = tree.ray_cast(Vector((x, -0.4, z)), Vector((0, 1, 0)), 0.8)
            assert hit is not None, f"Gap in closed door at {x}, {z}"
            tested += 1
    return tested


def hall_opening():
    # The main hall used to leave a solid horizontal timber across Brann's
    # backdrop even after the moving gate disappeared. Cast through the actual
    # rear wall, accounting for Blender Y = -Godot Z.
    vertices, faces = world_geometry(load_model("grounds/main_hall.glb"))
    tree = BVHTree.FromPolygons(vertices, faces, all_triangles=True)
    for x in (-1.25, -0.7, 0.0, 0.7, 1.25):
        for i in range(1, 57):
            z = i * 0.05
            hit, _, _, _ = tree.ray_cast(Vector((x, 7.0, z)), Vector((0, 1, 0)), 1.3)
            assert hit is None, f"Hall blocks open gate at {hit}"
    # Check that the physical chimney meets the crown of the furnace.
    flue, _, _, _ = tree.ray_cast(Vector((-3.1, 4.73, 1.84)), Vector((0, 0, 1)), 2.0)
    assert flue is not None, "Missing masonry above the hearth"
    vertices, _ = world_geometry(load_model("smithy/furnace.glb"))
    overlap = max(v.z for v in vertices) - flue.z
    assert 0 <= overlap <= 0.02, f"Furnace collar misses the hall socket by {overlap} m"
    return round(1000 * overlap, 3)


def working_stack():
    # CONTACT.x is -0.43 m, anvil.x is -0.35 m. Check the actual supporting
    # steel rather than trusting its collision box or the model's bounding box.
    patch = [(x, y) for x in (-0.08, -0.04, 0.0, 0.07, 0.11) for y in (-0.009, 0.0, 0.009)]
    support = [Vector((x - 0.08, y, 1.22)) for x, y in patch]
    anvil_error = contact_plane(load_model("smithy/anvil.glb"), support, Vector((0, 0, -1)))
    bottom = [Vector((x, y, -0.035)) for x, y in patch]
    workpiece = load_model("fixtures/workpiece.glb")
    keys = next(obj.data.shape_keys.key_blocks for obj in workpiece if obj.data.shape_keys)
    seat_error = 0.0
    strike_error = 0.0
    top = [Vector((x, y, 0.035)) for x in (-0.008, 0, 0.008) for y in (-0.008, 0, 0.008)]
    for phase in (0.0, 0.25, 0.5, 0.75, 1.0):
        keys["Drawn"].value = phase
        for impact in (0.0, 1.0):
            keys["Struck"].value = impact
            seat_error = max(seat_error, contact_plane(workpiece, bottom, Vector((0, 0, 1))))
            strike_error = max(strike_error, contact_plane(workpiece, top, Vector((0, 0, -1))))
            vertices, _ = world_geometry(workpiece)
            assert min(v.z for v in vertices) >= -0.0351, f"Billet enters the anvil at {phase}"
    return {"anvil_support_error_mm": anvil_error, "billet_underside_error_mm": seat_error,
            "combined_morph_error_mm": strike_error}


def verify_face():
    names = ("MouthOpen", "MouthWide", "MouthRound", "MouthTeeth", "TongueTip", "LipPress")
    furthest = dict.fromkeys(names, 0.0)
    meshes = load_model("brann/brann.glb")
    for obj in meshes:
        keys = obj.data.shape_keys
        if keys is None:
            continue
        basis = keys.reference_key
        for name in names:
            key = keys.key_blocks.get(name)
            if key is None:
                continue
            travel = max((v.co - b.co).length for v, b in zip(key.data, basis.data))
            furthest[name] = max(travel, furthest[name])
    assert all(v > 0.001 for v in furthest.values()), f"Missing or inert speech control: {furthest}"
    # A previous facial rig had all nine working morphs but underlying head
    # polygons blocked the aperture. Probe the visible surface, not the names.
    arm = next(obj for obj in bpy.context.scene.objects if obj.type == "ARMATURE")
    arm.data.pose_position = "REST"
    graph = bpy.context.evaluated_depsgraph_get()
    for shape in ("MouthOpen", "MouthRound"):
        for mesh in meshes:
            if mesh.data.shape_keys:
                for key in mesh.data.shape_keys.key_blocks:
                    key.value = 1.0 if key.name == shape else 0.0
        bpy.context.view_layer.update()
        interior_hits = 0
        for col in range(23):
            for row in range(13):
                origin = Vector((-.008 + col * .016 / 22, -.60, 1.608 + row * .0055 / 12))
                hit, _, _, index, obj, _ = bpy.context.scene.ray_cast(graph, origin, Vector((0, 1, 0)))
                assert hit, f"Hole through Brann's head in {shape}"
                evaluated = obj.evaluated_get(graph).data
                material = evaluated.materials[evaluated.polygons[index].material_index].name.split(".")[0]
                assert material in {"Lips", "Teeth", "Tongue", "MouthInterior"}, (shape, origin, material)
                interior_hits += material != "Lips"
        assert interior_hits > 100, f"Blocked speech aperture in {shape}"
    return {name: round(travel * 1000, 2) for name, travel in furthest.items()}


if __name__ == "__main__":
    hammer = load_model("brann/hammer.glb")
    poll_points = [Vector((-.2285, y, .48 + z)) for y, z in [(0, 0), (.008, 0), (0, .008)]]
    poll_error = contact_plane(hammer, poll_points, Vector((1, 0, 0)))
    workpiece = load_model("fixtures/workpiece.glb")
    billet_points = [Vector((x, y, .035)) for x, y in [(0, 0), (.008, 0), (0, .008)]]
    billet_error = contact_plane(workpiece, billet_points, Vector((0, 0, -1)))
    workpiece_key = next(obj.data.shape_keys.key_blocks["Drawn"] for obj in workpiece if obj.data.shape_keys)
    before, _ = world_geometry(workpiece)
    workpiece_key.value = 1
    after, _ = world_geometry(workpiece)
    tip_advance = max(v.x for v in after) - max(v.x for v in before)
    assert tip_advance > 0.01, "Drawn should advance the worked tip"
    drawn_error = contact_plane(workpiece, billet_points, Vector((0, 0, -1)))
    report = {
        "poll_patch_error_mm": poll_error,
        "billet_patch_error_mm": billet_error,
        "drawn_patch_error_mm": drawn_error,
        "tip_advance_mm": round(1000 * tip_advance, 2),
        "arch_triangles_clearing_door": opening_is_clear(),
        "closed_door_probes": closed_gate(),
        "flue_seating_mm": hall_opening(),
        **working_stack(),
    }
    if "--station-only" not in sys.argv:
        report["mouth_deformation_mm"] = verify_face()
    print("SMITHY_ART_CHECK", json.dumps(report))
