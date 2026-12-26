extends RefCounted
## Basic director/duelist skeletons use detachable rigid pieces, not a skin.
## Solve the two bone segments independently with the same contact planner as
## authored guardians. All three pieces remain under the original leg joint.
const Contacts = preload("res://enemy_motion/foot_contacts.gd")
const LENGTH := 0.32703

static func _pieces(rig: Dictionary, side: String) -> Array:
	var pieces := []
	for home in rig.homes:
		if home.parent == rig.joints["leg_" + side] and is_instance_valid(home.piece):
			pieces.append(home)
	pieces.sort_custom(func(a,b): return a.transform.origin.y < b.transform.origin.y)
	return pieces

static func apply(rig: Dictionary, dt: float, walking: bool, gait: float, stride: float, planet):
	if not rig.has("contacts"):
		rig.contacts = Contacts.new(rig.actor,"skeleton")
	var feet: Contacts = rig.contacts
	feet.begin(dt,walking,stride,planet)
	var scale: float = rig.actor.global_basis.x.length()
	var length: float = LENGTH * scale
	var missing_left: bool = rig.actor.get_meta("skeleton_missing_leg_l",false)
	var missing_right: bool = rig.actor.get_meta("skeleton_missing_leg_r",false)
	var hop := missing_left != missing_right
	if not (missing_left or missing_right): feet.turns("leg_l","leg_r")
	var targets := {}
	var drop := 0.0
	for side in ["l","r"]:
		var key: String = "leg_" + side
		if rig.actor.get_meta("skeleton_missing_"+key,false):
			feet.state.erase(key)
			continue
		var parts := _pieces(rig,side)
		if parts.size() != 3: continue
		# Recover the clip pose before a new contact solve, including unsupported
		# swing frames and detached-foot transitions. No accumulated transforms.
		for part in parts: part.piece.transform = part.transform
		if hop and walking and gait >= 0.25 and gait < 0.72:
			feet.state.erase(key)
			continue
		var sign_x := -1.0 if side == "l" else 1.0
		var phase := fposmod(gait + (0.5 if side == "r" else 0.0),1.0)
		var contact := feet.step(key,Vector3(sign_x*0.15,0,0.06),phase,0.6,0.13*scale,hop)
		if contact.is_empty(): continue
		var hip: Vector3 = rig.joints[key].global_position
		var target: Vector3 = contact.pose * (Vector3(0.01*sign_x,0.11,-0.06)*scale)
		targets[side] = {"contact": contact, "parts": parts, "ankle": target}
		drop = maxf(drop,feet.drop(hip,target,length*2-0.003))
	drop = clampf(maxf(drop,float(feet.state.get("drop",0.0))-feet.dt*1.2),0.0,0.26*scale)
	feet.state.drop = drop
	rig.visual.global_position -= feet.up * drop
	for side in targets:
		var data: Dictionary = targets[side]
		var parts: Array = data.parts
		var hip: Vector3 = rig.joints["leg_"+side].global_position
		var ankle: Vector3 = data.ankle
		var reach := ankle - hip
		var dir := reach.normalized() if reach.length() > 0.001 else -feet.up
		var d := clampf(reach.length(),0.01,length*2-0.001)
		var pole := feet.forward.slide(dir).normalized()
		if pole.length_squared() < 0.001: pole = feet.up.cross(dir).normalized()
		var knee := hip + dir*d*0.5 + pole*sqrt(maxf(0.0,length*length-d*d*0.25))
		ankle = hip + dir*d
		_segment(parts[2].piece,hip,knee,feet.forward,scale)
		_segment(parts[1].piece,knee,ankle,feet.forward,scale)
		var foot: Node3D = parts[0].piece
		foot.global_transform = data.contact.pose.scaled_local(Vector3.ONE*scale).translated_local(Vector3(0,0.08,0))

static func _segment(piece: Node3D, top: Vector3, bottom: Vector3, forward: Vector3, scale: float):
	# Existing shaft mesh has its long axis in its own local +Y.
	var axis := (top-bottom).normalized()
	var x := axis.cross(-forward).normalized()
	if x.length_squared() < 0.001: x = Vector3.RIGHT.slide(axis).normalized()
	var mesh: Node3D = piece.get_child(0)
	var basis := Basis(x,axis,x.cross(axis)) * mesh.basis.orthonormalized().inverse()
	piece.global_transform = Transform3D(basis.scaled(Vector3.ONE*scale),(top+bottom)*0.5)
