"""Extract the authored hand topology, UVs and poses on the original Blender rig.

Open the upstream hand_r.blend, then pass the path to animations_hand_r.blend
after --. The character builder uses the packed data and needs no external files.
"""
import gzip
import json
from pathlib import Path
import sys

import bpy


def rounded(values):
    return [round(v, 7) for v in values]


def evaluated(action, arm, skin):
    arm.animation_data.action = action
    arm.animation_data.action_slot = action.slots[0]
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    obj = skin.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = obj.to_mesh()
    try:
        return {
            "vertices": [rounded(obj.matrix_world @ v.co) for v in mesh.vertices],
            "joints": {b.name: rounded(arm.matrix_world @ b.head) for b in arm.pose.bones},
        }
    finally:
        obj.to_mesh_clear()


def main():
    animation_file = sys.argv[sys.argv.index("--") + 1]
    arm = bpy.data.objects["Armature"]
    skin = bpy.data.objects["mesh_Hand_Nails_R"]
    for track in arm.animation_data_create().nla_tracks:
        track.mute = True
    with bpy.data.libraries.load(animation_file) as (_, selected):
        selected.actions = ["Grip", "Default pose"]
    mesh = skin.data
    uv = mesh.uv_layers.active.data
    data = {
        "grip": evaluated(bpy.data.actions["Grip"], arm, skin),
        "open": evaluated(bpy.data.actions["Default pose"], arm, skin),
        "faces": [list(poly.vertices) for poly in mesh.polygons],
        "uv": [[rounded(uv[i].uv) for i in poly.loop_indices] for poly in mesh.polygons],
        "weights": [{skin.vertex_groups[g.group].name: round(g.weight, 5)
                     for g in v.groups if g.weight > 0.001} for v in mesh.vertices],
    }
    target = Path(__file__).with_name("hand-source.json.gz")
    target.write_bytes(gzip.compress(json.dumps(data, separators=(",", ":")).encode(), mtime=0))
    print("HAND_SOURCE", len(mesh.vertices), len(mesh.polygons), target)


main()
