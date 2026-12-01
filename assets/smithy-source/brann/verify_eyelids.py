"""Trace the same rays through resting and closed eyelids on the exported character."""
import math
import bpy
from mathutils import Vector


def check_eyelids(scene, arm):
    graph = bpy.context.evaluated_depsgraph_get()
    shapes = [obj.data.shape_keys.key_blocks for obj in scene.objects
              if obj.type == "MESH" and obj.data.shape_keys
              and "BlinkL" in obj.data.shape_keys.key_blocks]
    if not shapes:
        raise ValueError("No animated eyelids in export")
    original = [(key, key.value) for keys in shapes for key in keys]
    # The ray grid stays fixed relative to the head, even if this is called in a posed scene.
    rest = arm.data.bones["Head"].matrix_local
    basis = (arm.matrix_world @ arm.pose.bones["Head"].matrix @ rest.inverted()).to_3x3()
    result = {}
    try:
        for k, _ in original:
            k.value = 0.0
        for side in ("L","R"):
            eye = arm.matrix_world @ arm.pose.bones["Eye"+side].head
            for degrees in (-30, 0, 30):
                a = math.radians(degrees)
                forward = (basis @ Vector((math.sin(a),math.cos(a),0))).normalized()
                right = (basis @ Vector((math.cos(a),-math.sin(a),0))).normalized()
                up = (basis @ Vector((0,0,1))).normalized()
                rays = [eye - forward*0.35 + right*x*0.001 + up*y*0.001
                        for x in range(-21,22) for y in range(-13,14)]
                counts=[]
                for weight in (0.0,1.0):
                    for keys in shapes:
                        keys["Blink"+side].value=weight
                    bpy.context.view_layer.update()
                    visible=0
                    for origin in rays:
                        hit, _, _, _, obj, _ = scene.ray_cast(graph,origin,forward,distance=0.42)
                        if hit and obj.name.startswith("BrannEyes"): visible+=1
                    counts.append(visible)
                result[side+str(degrees)]=counts
                for keys in shapes:keys["Blink"+side].value=0.0
    finally:
        for key,value in original:key.value=value
        bpy.context.view_layer.update()
    return result
