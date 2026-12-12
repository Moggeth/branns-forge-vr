"""Finish the Forge Yard planters using the existing kit. Input: original/."""
import bpy
import bmesh
from pathlib import Path

work = Path(__file__).resolve().parent
out = work / "finished"
out.mkdir(exist_ok=True)
for name in ["garden_bed_a", "garden_planter_b", "cordwood_ore_rack", "path_edge_stones"]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(work / "original" / (name+".glb")))
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH":
            continue
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        # Preserve the established tree crown but replace the synthetic tripod
        # flowers below it with the new meadow drifts at the correct soil level.
        discard = [f for f in bm.faces if obj.data.materials[f.material_index].name == "mat_leaf"
                   and (name != "garden_planter_b" or max(v.co.z for v in f.verts) < 1.35)]
        if discard:
            bmesh.ops.delete(bm, geom=discard, context="FACES")
        bm.to_mesh(obj.data)
        bm.free()
        for mat in obj.data.materials:
            if mat.name == "mat_stone":
                # Physical courses already model all the mortar joints.
                nodes = mat.node_tree.nodes
                inp = nodes.get("Principled BSDF").inputs["Base Color"]
                for link in list(inp.links):
                    mat.node_tree.links.remove(link)
                tex = nodes.new("ShaderNodeTexImage")
                tex.image = bpy.data.images.load(str(work / "original" / "stone_albedo.png"))
                tex.image.scale(256, 256)
                mat.node_tree.links.new(tex.outputs["Color"], inp)
            if mat.name == "mat_soil":
                inp = mat.node_tree.nodes.get("Principled BSDF").inputs["Base Color"]
                for link in list(inp.links):
                    mat.node_tree.links.remove(link)
                inp.default_value = (0.115, 0.068, 0.032, 1.0)
    bpy.ops.export_scene.gltf(filepath=str(out / (name+".glb")), export_format='GLB', export_vertex_color="ACTIVE")
