"""Check exterior surfaces on the evaluated native GLB throughout its animations.

blender -b --python-exit-code 1 -P verify_clearance.py -- brann.glb report.json
Add --stride 5 for an authoring preview. The default checks every baked frame.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Quaternion, Vector
from mathutils.bvhtree import BVHTree


def positions(obj, graph):
    evaluated = obj.evaluated_get(graph)
    mesh = evaluated.data
    array = np.empty(len(mesh.vertices)*3, np.float32)
    mesh.vertices.foreach_get("co", array)
    matrix = np.array(evaluated.matrix_world)
    return array.reshape(-1, 3) @ matrix[:3, :3].T + matrix[:3, 3]


def model_groups(objects, graph):
    groups = {}
    for obj in objects:
        mesh = obj.data
        mesh.calc_loop_triangles()
        triangles = np.array([tuple(t.vertices) for t in mesh.loop_triangles])
        rest = positions(obj, graph)[triangles].mean(axis=1)
        def add(name, mask):
            faces = triangles[mask]
            if len(faces):
                unique, local = np.unique(faces,return_inverse=True)
                groups.setdefault(name,[]).append((obj,unique,local.reshape(-1,3).tolist()))
        all_faces = np.ones(len(triangles),dtype=bool)
        if obj.name.startswith("BrannBody"):
            add("body",all_faces)
            add("gesture hand",(rest[:,0] > 0.37) & (rest[:,2] < 0.89))
            add("head", (abs(rest[:,0]) < 0.14) & (rest[:,2] > 1.545))
            add("torso", (abs(rest[:,0]) < 0.245) & (rest[:,2] < 1.52))
            materials = np.array([mesh.materials[t.material_index].name for t in mesh.loop_triangles])
            add("cuff",np.char.startswith(materials,"CuffLinenCream"))
            # The turnback and exposed arm share a stitched edge. Exclude the
            # seam vertices themselves, which touch by construction.
            add("forearm",(abs(rest[:,0])>.31) & (rest[:,2]<1.16) &
                (rest[:,2]>.87) & np.char.startswith(materials,"Skin"))
        elif obj.name.startswith("BrannHair"):
            add("beard",rest[:,2] < 1.59)
        elif obj.name.startswith("BrannApron"):
            add("apron",all_faces)
        elif obj.name.startswith("BrannFace"):
            add("face",all_faces)
        elif obj.name.startswith("BrannGear"):
            add("goggles",rest[:,2] > 1.70)
            materials = np.array([mesh.materials[t.material_index].name for t in mesh.loop_triangles])
            # Test both exposed edges on the over-apron waist belt.
            add("waist belt",(rest[:,2] > 0.97) & (rest[:,2] < 1.03) & np.char.startswith(materials,"BeltLeatherWorn"))
            add("apron harness",np.char.startswith(materials,"ApronOiledLeather"))
            add("fittings",(rest[:,2]<1.50) & (rest[:,1]<-.12))
        elif "hammer" in obj.name.lower():
            add("hammer",all_faces)
    return groups


PAIRS = (
    ("cuff","forearm"),
    ("beard","fittings"), ("beard","torso"), ("waist belt","body"), ("apron harness","body"), ("apron","body"), ("apron","beard"), ("apron","hammer"),
    ("face","gesture hand"), ("head","gesture hand"), ("beard","gesture hand"),
    ("goggles","gesture hand"), ("hammer","face"), ("hammer","head"),
    ("hammer","beard"), ("hammer","torso"), ("hammer","gesture hand"),
)


def run(args):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = 25
    bpy.ops.import_scene.gltf(filepath=str(args.model.resolve()))
    arm = next(o for o in scene.objects if o.type=="ARMATURE")
    for track in arm.animation_data.nla_tracks:
        track.mute = True
    graph = bpy.context.evaluated_depsgraph_get()
    arm.data.pose_position = "REST"
    bpy.context.view_layer.update()
    groups = model_groups([o for o in scene.objects if o.type=="MESH"],graph)
    missing = {name for pair in PAIRS for name in pair} - groups.keys()
    if missing:
        raise ValueError(f"Missing surfaces: {missing}")
    arm.data.pose_position = "POSE"
    result = {"frames":0,"clips":{},"pairs":PAIRS,"intersections":{}}
    objects={o for parts in groups.values() for o,_,_ in parts}
    morphs=[o.data.shape_keys.key_blocks for o in objects if o.data.shape_keys and "MouthOpen" in o.data.shape_keys.key_blocks]
    result["tracking_samples"]=0
    snapshots = {}
    hands = next(o.data.shape_keys.key_blocks for o in objects if o.data.shape_keys and "HoldTongs" in o.data.shape_keys.key_blocks)
    def inspect(clip,sample):
        cache = {o:positions(o,graph) for o in objects}
        meshes = {}
        for name,parts in groups.items():
            vertices, faces = [], []
            for obj,indices,triangles in parts:
                coords=cache[obj][indices]
                offset=len(vertices)
                faces.extend(triangles if not offset else [[idx+offset for idx in tri] for tri in triangles])
                vertices.extend(coords.tolist())
            xyz=np.asarray(vertices)
            meshes[name]=(xyz.min(axis=0), xyz.max(axis=0), vertices, faces)
        trees={}
        for a,b in PAIRS:
            low,high,*_=meshes[a]
            other_low,other_high,*_=meshes[b]
            if np.any(high < other_low) or np.any(other_high < low):
                continue
            for name in (a,b):
                if name not in trees:
                    trees[name]=BVHTree.FromPolygons(*meshes[name][2:],all_triangles=True)
            overlaps=trees[a].overlap(trees[b])
            if (a,b)==("cuff","forearm") and overlaps:
                # The stitched ring splits into coincident vertices at the
                # material boundary in glTF. Only exempt adjacent triangles.
                def shared_corner(i,j):
                    return any(math.dist(meshes[a][2][u],meshes[b][2][v])<.00001
                               for u in meshes[a][3][i] for v in meshes[b][3][j])
                overlaps=[(i,j) for i,j in overlaps if not shared_corner(i,j)]
            if overlaps:
                key=a+" / "+b
                by_clip=result["intersections"].setdefault(key,{}).setdefault(clip,{"frames":[],"max_pairs":0})
                by_clip["frames"].append(sample)
                if len(overlaps)>by_clip["max_pairs"]:
                    tri=meshes[a][3][overlaps[0][0]]
                    xyz=np.array([meshes[a][2][i] for i in tri]).mean(axis=0)
                    by_clip.update(max_pairs=len(overlaps),at_frame=sample,example_m=xyz.round(4).tolist())
    for clip in ("Idle","Listen","Talk","Greet","Inspect","Present","Forge"):
        action = next(a for a in bpy.data.actions if a.name.split("_")[0]==clip or a.name.startswith(clip))
        arm.animation_data.action = action
        arm.animation_data.action_slot = action.slots[0]
        first,last = map(round,action.frame_range)
        # Even a coarse preview must cover the split-second elbow fold
        # before and after impact. The full strike is only 26 frames.
        stride = 1 if clip=="Forge" else args.stride
        frames = sorted(set(range(first,last+1,stride)) | {last})
        result["clips"][clip] = len(frames)
        for frame in frames:
            scene.frame_set(frame)
            hands["HoldTongs"].value = float(clip=="Forge")
            bpy.context.view_layer.update()
            if frame in {first,last,frames[len(frames)//2]} or (clip=="Forge" and frame==18):
                snapshots[clip,frame] = {p.name:p.matrix_basis.copy() for p in arm.pose.bones}
            inspect(clip,frame)
            result["frames"]+=1
            if clip in ("Listen","Talk","Present","Greet") and (frame-first)%12==0:
                # Turn the actuated head to the four runtime tracking limits.
                # In Blender the global lateral axis is X and vertical is Z.
                head = arm.pose.bones["Head"]
                neutral = head.rotation_quaternion.copy()
                axes = (arm.matrix_world @ head.bone.matrix_local).to_3x3().inverted()
                for ix,(yaw,pitch) in enumerate(((-1,-1),(-1,1),(1,-1),(1,1))):
                    for keys in morphs:
                        for name in ("MouthOpen","MouthWide","MouthRound","LipPress","BrowLift"):
                            keys[name].value = float(name==("MouthOpen","MouthWide","MouthRound","LipPress")[ix] or name=="BrowLift")
                    # The rig returns to upright at the shoulder. Probe the
                    # outer turn, both sides of the easing curve and the full
                    # greeting tilt. Each interval uses its worst-case roll.
                    for angle,tilt in ((.558,0),(.43,-.08),(.30,-.16),(.17,-.16)):
                        turn = neutral @ Quaternion(axes@Vector((0,0,1)),yaw*angle) @ Quaternion(axes@Vector((1,0,0)),pitch*.19)
                        head.rotation_quaternion = turn @ Quaternion(axes@Vector((0,-1,0)),tilt)
                        bpy.context.view_layer.update()
                        inspect(clip,f"{frame} gaze {yaw*angle}/{pitch} roll {tilt}")
                        result["tracking_samples"]+=1
                head.rotation_quaternion=neutral
                for keys in morphs:
                    for name in ("MouthOpen","MouthWide","MouthRound","LipPress","BrowLift"): keys[name].value=0
                bpy.context.view_layer.update()
    # Sample interpolated bone transforms at the gesture interruptions, work
    # entry and return to the player. Identical axes to the imported clips.
    arm.animation_data.action = None
    result["transitions"]=0
    def sample(clip,t):
        frames=sorted(frame for name,frame in snapshots if name==clip)
        return snapshots[clip,min(frames,key=lambda x:abs(x-t*frames[-1]))]
    for a,t,b,u in [("Idle",.5,"Greet",0),("Greet",.5,"Talk",0),("Talk",.5,"Listen",0),
                    ("Listen",.5,"Forge",0),("Forge",1,"Present",0),("Present",.5,"Idle",0)]:
        old,new=sample(a,t),sample(b,u)
        for step in range(1,8):
            mix=step/8
            for bone in arm.pose.bones:
                bone.matrix_basis = old[bone.name].lerp(new[bone.name],mix)
            hands["HoldTongs"].value = float(a=="Forge")*(1-mix)+float(b=="Forge")*mix
            bpy.context.view_layer.update()
            inspect(a+" to "+b,step)
            result["transitions"]+=1
    args.report.write_text(json.dumps(result,indent=2))
    print("CLEARANCE_REPORT",result["frames"],[(k,list(v)) for k,v in result["intersections"].items()],flush=True)
    if result["intersections"] and not args.diagnose:
        raise ValueError("Visible surfaces intersect; see "+str(args.report))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("model",type=Path)
    parser.add_argument("report",type=Path)
    parser.add_argument("--stride",type=int,default=1)
    parser.add_argument("--diagnose",action="store_true")
    run(parser.parse_args(sys.argv[sys.argv.index("--")+1:]))
