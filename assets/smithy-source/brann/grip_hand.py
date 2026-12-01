"""Fit Brann's hands from the original artist's skinned, connected hand mesh."""
import gzip
import json
import math
from pathlib import Path

import bpy
from mathutils import Matrix, Vector


DATA = json.loads(gzip.decompress(Path(__file__).with_name("hand-source.json.gz").read_bytes()))
FINGERS = ("Little", "Ring", "Middle", "Index")
THETA = math.radians(65)
LANES = (-0.030, -0.010, 0.010, 0.030)


def measure_grip(verts, grip_z=0.15, slab=0.035):
    leather = [v for v in verts if abs(v.z - grip_z) < slab]
    centre = sum(leather, Vector()) / len(leather)
    return (max(abs(v.x-centre.x) for v in leather), max(abs(v.y-centre.y) for v in leather),
            min(v.z for v in verts), max(v.z for v in verts))


def grip_frame(wrist, distal, thumb_side, palm, radius):
    shaft = (distal*math.cos(THETA) + thumb_side*math.sin(THETA)).normalized()
    face = (distal - shaft*distal.dot(shaft)).normalized()
    return shaft, face, wrist + distal*0.056 + palm*(radius + 0.0225)


def finger_weight(weights, finger, sections):
    return sum(v for name,v in weights.items() if name.split("_")[0] == finger and name.split("_")[1] in sections)


def make_mesh(name, points, mirror=False):
    mesh = bpy.data.meshes.new(name)
    faces = [face[::-1] if mirror else face for face in DATA["faces"]]
    mesh.from_pydata(points, [], faces)
    mesh.update()
    uv = mesh.uv_layers.new(name="UVMap")
    for poly, corners in zip(mesh.polygons, DATA["uv"]):
        for idx, coord in zip(poly.loop_indices, reversed(corners) if mirror else corners):
            uv.data[idx].uv = coord
        poly.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def frame(tangent, transverse):
    """A phalanx frame keeps its fingernail on the back of the digit."""
    y = tangent.normalized()
    x = (transverse - y*transverse.dot(y)).normalized()
    return Matrix((x,y,x.cross(y))).transposed()


def bone_map(source_a, source_b, target_a, target_b, original_width, posed_width):
    rot = frame(target_b-target_a,posed_width) @ frame(source_b-source_a,original_width).transposed()
    return rot, target_a - rot @ source_a


def seated_hand(wrist, distal, thumb_side, palm, a, b, shaft, face, grip, pad_radii=(0.009,0.009,0.010,0.007)):
    source = DATA["grip"]
    joints = {k:Vector(v) for k,v in source["joints"].items()}
    stages = ("Proximal","Intermediate","Distal","Tip")
    centres = [sum((joints[f"{f}_{stage}_R"] for stage in stages), Vector())/4 for f in FINGERS]
    axis = (centres[-1]-centres[0]).normalized()
    centre = sum(centres,Vector())/4
    u = (Vector((0,1,0)) - axis*axis.y).normalized()
    v = axis.cross(u)
    def neutral(p):
        return wrist + distal*p.y + thumb_side*p.z - palm*p.x
    def carried(p):
        q = p-centre
        return grip + face*q.dot(u) + palm*q.dot(v) + shaft*q.dot(axis)
    transforms = {}
    neutral_rot = Matrix((-palm,distal,thumb_side)).transposed()
    for name in ("Wrist_R","Palm_R"):
        transforms[name]=(neutral_rot,wrist)
    for finger,lane,pad in zip(FINGERS,LANES,pad_radii):
        names = [f"{finger}_{part}_R" for part in ("Metacarpal",*stages)]
        src = [joints[name] for name in names]
        # Each straight phalanx rests tangent to the leather. Placing just
        # its two joint centres on an ellipse sends its middle through the handle.
        width, depth = a+pad, b+pad
        start = math.radians(-53)
        x,y = 1.37*width*math.cos(start), 1.37*depth*math.sin(start)
        target = [neutral(src[0]),grip + shaft*(lane-0.002) + face*x + palm*y]
        for j in range(2,len(src)):
            length = (src[j]-src[j-1]).length
            angle = math.atan2(y/depth,x/width)
            q = max(1.0,math.hypot(x/width,y/depth))
            tangent = angle + math.acos(1/q)
            tx,ty = width*math.cos(tangent)-x, depth*math.sin(tangent)-y
            magnitude = math.hypot(tx,ty)
            if magnitude < 1e-6:
                tx,ty = -width*math.sin(tangent), depth*math.cos(tangent)
                magnitude = math.hypot(tx,ty)
            x += length*tx/magnitude
            y += length*ty/magnitude
            target.append(grip + shaft*(lane+(j-2)*0.001) + face*x + palm*y)
        for i,name in enumerate(names[:-1]):
            transforms[name]=bone_map(src[i],src[i+1],target[i],target[i+1],axis,shaft)
        transforms[names[-1]]=transforms[names[-2]]
    thumb_names=[f"Thumb_{stage}_R" for stage in ("Metacarpal","Proximal","Distal","Tip")]
    thumb_src=[joints[name] for name in thumb_names]
    thumb_target=[neutral(thumb_src[0])]+[carried(p) for p in thumb_src[1:]]
    # The thumb crosses the outer index-side phalanges. Its own plane of
    # flexion gives the thumbnail a different roll from the four fingers.
    thumb_plane=(thumb_src[2]-thumb_src[1]).cross(thumb_src[3]-thumb_src[2]).normalized()
    target_plane=(thumb_target[2]-thumb_target[1]).cross(thumb_target[3]-thumb_target[2]).normalized()
    for i,name in enumerate(thumb_names[:-1]):
        transforms[name]=bone_map(thumb_src[i],thumb_src[i+1],thumb_target[i],thumb_target[i+1],thumb_plane,target_plane)
    transforms[thumb_names[-1]]=transforms[thumb_names[-2]]
    points=[]
    for p,w in zip(source["vertices"],DATA["weights"]):
        p=Vector(p)
        q=Vector()
        for name,amount in w.items():
            rotation,offset=transforms[name]
            q+=(rotation@p + offset)*amount
        q = q/sum(w.values()) if w else neutral(p)
        # Compress the soft pad where it meets the hard handle. Work on the
        # inner skin only, leaving the knuckles and nail beds on their bones.
        off = q-grip
        x,y = off.dot(face),off.dot(palm)
        radius = math.hypot(x,y)
        if radius > 1e-6:
            radial = (face*x+palm*y)/radius
            leather = radius / math.hypot(x/a,y/b)
            if radius < leather+0.0008:
                q += radial*(leather+0.0008-radius)
        points.append(q)
    return points


def build(wrist, distal, thumb_side, palm, a, b, shaft, face, grip):
    fitted=seated_hand(wrist,distal,thumb_side,palm,a,b,shaft,face,grip)

    hand = make_mesh("WorkingHand",fitted)
    def pad_vertex(indices):
        def distance(i):
            delta = fitted[i]-grip
            x,y = delta.dot(face),delta.dot(palm)
            r = math.hypot(x,y)
            return abs(r-1/math.hypot(x/(r*a),y/(r*b)))
        i = min(indices,key=distance)
        direction=fitted[i]-grip
        direction -= shaft*direction.dot(shaft)
        return fitted[i],direction.normalized()
    marks, info = {}, {}
    for finger in (*FINGERS,"Thumb"):
        name = ("Pinky" if finger=="Little" else finger)
        part = ("Distal",) if finger=="Thumb" else ("Intermediate",)
        ids = [i for i,w in enumerate(DATA["weights"]) if finger_weight(w,finger,part)>0.6]
        marks["GripR_"+name+"Pad"] = pad_vertex(ids)
        info["thumb" if finger=="Thumb" else name] = {"source_pose":"Grip"}
    for name,group in (("Palm","Middle"),("Web","Thumb")):
        ids = [i for i,w in enumerate(DATA["weights"]) if finger_weight(w,group,("Metacarpal",))>0.5]
        marks["GripR_"+name] = pad_vertex(ids)
    return [hand],marks,info


def build_left(wrist,distal,thumb_side,palm):
    # The off hand retains the authored thumb web and resting finger spacing.
    # FingersL adds the existing animated curl during greeting and presentation.
    points, curls = [], []
    for p,c,w in zip(DATA["open"]["vertices"],DATA["grip"]["vertices"],DATA["weights"]):
        p = Vector(p).lerp(Vector(c),0.13)
        points.append(wrist + distal*p.y - thumb_side*p.z - palm*p.x)
        bend = sum(finger_weight(w,f,("Intermediate","Distal","Tip")) +
                   0.50*finger_weight(w,f,("Proximal",)) for f in FINGERS)
        curls.append(min(1.0,bend + 0.20*finger_weight(w,"Thumb",("Distal","Tip"))))
    return make_mesh("GestureHand",points,mirror=True),curls
