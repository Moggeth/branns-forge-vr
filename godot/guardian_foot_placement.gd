extends RefCounted
## Apply after clip sampling and upper-body motion, before pose handoff.
const Contacts = preload("res://enemy_motion/foot_contacts.gd")

func reset(entry: Dictionary) -> void:
	if entry.has("skeleton_home") and is_instance_valid(entry.skeleton):
		entry.skeleton.position = entry.skeleton_home
	entry.erase("foot_placement")
	entry.erase("contacts")
	entry.erase("legs")

func _chains(entry: Dictionary) -> Array:
	var skeleton: Skeleton3D = entry.skeleton
	var result := []
	for side in ["Left", "Right"]:
		var hip := int(entry.bones.get(side + "Leg", -1))
		var knee := int(entry.bones.get(side + "Knee", -1))
		if knee < 0: knee = int(entry.bones.get(side + "Shin",-1))
		var ankle := int(entry.bones.get(side + "Foot", -1))
		if hip < 0 or knee < 0 or ankle < 0: continue
		if skeleton.get_bone_parent(knee) != hip or skeleton.get_bone_parent(ankle) != knee: continue
		var rest: Transform3D = entry.actor.global_transform.affine_inverse() * skeleton.global_transform * skeleton.get_bone_global_rest(ankle)
		rest.origin.y = 0.0
		result.append({"name":side, "hip":hip, "knee":knee, "ankle":ankle, "rest":rest,
			"height":float(entry.foot_rest.get(side,0.1))})
	return result

func apply(entry: Dictionary, delta: float, walking: bool, gait: float) -> void:
	var actor: Node3D = entry.get("actor")
	var skeleton: Skeleton3D = entry.get("skeleton")
	if not is_instance_valid(actor) or not is_instance_valid(skeleton): return
	if not entry.has("contacts"):
		entry.contacts = Contacts.new(actor,"skeleton")
		entry.skeleton_home = skeleton.position
		entry.legs = _chains(entry)
	var feet: Contacts = entry.contacts
	skeleton.position = entry.skeleton_home
	feet.begin(delta,walking,entry.get("stride",0.6),entry.get("planet"))
	var state := feet.state
	entry.foot_placement = state
	var left := bool(actor.get_meta("skeleton_missing_leg_l",false))
	var right := bool(actor.get_meta("skeleton_missing_leg_r",false))
	var hop := left != right
	if not (left or right):
		feet.turns("Left","Right",entry.get("balance_step",actor.get_meta("skeleton_balance_step",false)))
	var drop := 0.0
	for leg in entry.legs:
		var side: String = leg.name
		if (left if side == "Left" else right) or (hop and walking and gait >= 0.25 and gait < 0.72):
			state.erase(side)
			if hop and not (left if side == "Left" else right): state[side] = {}
			continue
		var phase := fposmod(gait + (0.5 if side == "Right" else 0.0),1.0)
		var foot := feet.step(side,leg.rest.origin,phase,0.60,0.115,hop)
		if foot.is_empty(): continue
		var target: Vector3 = foot.pose * (Vector3.UP * leg.height)
		foot.target = target
		var hip := _bone_world(skeleton,leg.hip)
		var knee := _bone_world(skeleton,leg.knee)
		var length := hip.distance_to(knee) + knee.distance_to(_bone_world(skeleton,leg.ankle))
		drop = maxf(drop,feet.drop(hip,target,length-0.005))
	# Bending one knee cannot make the opposite straight leg longer. Lower the
	# common visual pelvis first, releasing the compression gently after push-off.
	drop = clampf(maxf(drop,float(state.get("drop",0.0)) - feet.dt * 0.85),0.0,0.23)
	state.drop = drop
	skeleton.global_position -= feet.up * drop
	for leg in entry.legs:
		var foot: Dictionary = state.get(leg.name,{})
		if not foot.has("target"): continue
		_solve_leg(skeleton,leg.hip,leg.knee,leg.ankle,foot.target,feet.forward)
		# Cancel shin rotation completely. Adding tilt to the animated ankle
		# lets the toe skate through a circle even when the ankle is stationary.
		var parent := (skeleton.global_basis * skeleton.get_bone_global_pose(leg.knee).basis).orthonormalized()
		var basis: Basis = parent.inverse() * foot.pose.basis * leg.rest.basis.orthonormalized()
		skeleton.set_bone_pose_rotation(leg.ankle,basis.get_rotation_quaternion())

func _bone_world(skeleton: Skeleton3D, bone: int) -> Vector3:
	return skeleton.global_transform * skeleton.get_bone_global_pose(bone).origin

func _solve_leg(skeleton: Skeleton3D, hip: int, knee: int, ankle: int, target_world: Vector3, forward_world: Vector3) -> void:
	var h := _bone_world(skeleton, hip)
	var k := _bone_world(skeleton, knee)
	var a := _bone_world(skeleton, ankle)
	var upper := h.distance_to(k)
	var lower := k.distance_to(a)
	if upper < 0.025 or lower < 0.025: return
	var reach := target_world - h
	var distance := clampf(reach.length(), absf(upper - lower) + 0.005, upper + lower - 0.005)
	var direction := reach.normalized() if reach.length() > 0.001 else (a - h).normalized()
	var pole := forward_world - direction * forward_world.dot(direction)
	if pole.length_squared() < 0.0001: pole = (k - h) - direction * (k - h).dot(direction)
	if pole.length_squared() < 0.0001: pole = Vector3.RIGHT.cross(direction)
	if pole.length_squared() < 0.0001: return
	pole = pole.normalized()
	var along := (upper * upper + distance * distance - lower * lower) / (2.0 * distance)
	var outward := sqrt(maxf(0.0, upper * upper - along * along))
	var desired_knee := h + direction * along + pole * outward
	_rotate_bone_toward(skeleton, hip, k - h, desired_knee - h)
	k = _bone_world(skeleton, knee)
	a = _bone_world(skeleton, ankle)
	var desired_ankle := h + direction * distance
	_rotate_bone_toward(skeleton, knee, a - k, desired_ankle - k)

func _rotate_bone_toward(skeleton: Skeleton3D, bone: int, from: Vector3, to: Vector3) -> void:
	if from.length_squared() < 0.000001 or to.length_squared() < 0.000001: return
	var delta := Quaternion(from.normalized(), to.normalized())
	var world_rotation := skeleton.global_transform.basis.get_rotation_quaternion()
	var bone_rotation := skeleton.get_bone_global_pose(bone).basis.get_rotation_quaternion()
	var in_skeleton := world_rotation.inverse() * delta * world_rotation
	var local_delta := bone_rotation.inverse() * in_skeleton * bone_rotation
	skeleton.set_bone_pose_rotation(bone, (skeleton.get_bone_pose_rotation(bone) * local_delta).normalized())
