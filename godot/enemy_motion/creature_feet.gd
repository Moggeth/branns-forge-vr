extends RefCounted
## Runtime contact pass after the seekable local pose. Keep the animation lab,
## detached pieces and far crowd instances independent of physics queries.
const Contacts = preload("res://enemy_motion/foot_contacts.gd")
const Rat = preload("res://enemy_motion/dormouse.gd")
const Warden = preload("res://enemy_motion/warden.gd")
const Quarry = preload("res://enemy_motion/quarry_motion.gd")

# Lowest vertex relative to the rounded authored pivot, in mesh metres.
const PAW_BOTTOM := -0.000667
const SLAB_BOTTOM := Quarry.SOLE_Y - 0.002059

static func apply(rig: Dictionary, dt: float, moving: bool, gait: float, stride: float, planet):
	if rig.type not in ["rat","boss","golem"]: return
	if not rig.has("contacts"):
		rig.contacts = Contacts.new(rig.actor,rig.type)
	var feet: Contacts = rig.contacts
	feet.begin(dt,moving,stride,planet)
	if rig.type == "rat":
		_paws(feet,rig.joints,gait)
		return
	feet.turns("_l","_r")
	if rig.type == "boss":
		_warden(feet,rig.joints,gait)
	else:
		_quarry(feet,rig.joints,gait)

static func _place(joint: Node3D, world: Transform3D):
	# Orchard Planet is 6 km from the world origin. Subtract before rotating
	# into parent space to avoid cancelling two large, rounded translations.
	var parent: Transform3D = joint.get_parent_node_3d().global_transform
	var inverse := parent.basis.inverse()
	joint.transform = Transform3D(inverse * world.basis,inverse * (world.origin - parent.origin))

static func _paws(feet: Contacts, j: Dictionary, gait: float):
	# Front and opposite rear move as a pair, with the hind paw trailing.
	feet.turns("paw_fl","paw_fr")
	var front := feet.turn_side
	var scale := feet.actor.global_basis.x.length()
	for i in 4:
		if i == 2:
			feet.turn_side = {"paw_fl":"paw_rr","paw_fr":"paw_rl"}.get(front,"")
		var phase := fposmod(gait + Rat.PHASE[i],1.0)
		var foot := feet.step(Rat.PAWS[i],Rat.FEET[i],phase,0.58,0.051*scale)
		if foot.is_empty(): continue
		var paw: Node3D = j[Rat.PAWS[i]]
		_place(paw,foot.pose.scaled_local(Vector3.ONE * scale).translated_local(Vector3.DOWN * PAW_BOTTOM))
		var ankle := paw.transform * (Vector3.UP * Rat.ANKLE)
		var leg: Node3D = j[Rat.LEGS[i]]
		leg.basis = Rat._aim(ankle - leg.position)

static func _quarry(feet: Contacts, j: Dictionary, gait: float):
	# The imported lower leg is a single rigid piece. Rotate about the bottom
	# of its long sole, not the hip, so neither end sweeps during stance.
	var scale := feet.actor.global_basis.x.length()
	var pad := Vector3(0,SLAB_BOTTOM,(Quarry.HEEL_Z + Quarry.TOE_Z) * 0.5)
	for sd in ["_l","_r"]:
		var rest := Quarry.LEG_L_REST if sd == "_l" else Quarry.LEG_R_REST
		var phase := fposmod(gait + (0.0 if sd == "_l" else 0.5),1.0)
		var foot := feet.step(sd,rest + pad,phase,0.62,0.148*scale)
		if foot.is_empty(): continue
		_place(j["leg"+sd],foot.pose.scaled_local(Vector3.ONE*scale).translated_local(-pad))

static func _warden(feet: Contacts, j: Dictionary, gait: float):
	var scale := feet.actor.global_basis.x.length()
	var body: Node3D = j.body
	var drop := 0.0
	for sd in ["_l","_r"]:
		var x := 0.47 if sd == "_l" else -0.47
		var phase := fposmod(gait + (0.0 if sd == "_l" else 0.5),1.0)
		var foot := feet.step(sd,Vector3(x,0,0),phase,Warden.STANCE,0.22*scale)
		if foot.is_empty(): continue
		foot.target = foot.pose * (Vector3.UP * Warden.SOLE * scale)
		var hip: Node3D = j["hip"+sd]
		drop = maxf(drop,feet.drop(hip.global_position,foot.target,(Warden.L1+Warden.L2-0.004)*scale))
	drop = clampf(maxf(drop,float(feet.state.get("drop",0.0))-feet.dt*1.25),0.0,0.40*scale)
	feet.state.drop = drop
	body.global_position -= feet.up * drop
	for sd in ["_l","_r"]:
		var foot: Dictionary = feet.state.get(sd,{})
		if foot.is_empty(): continue
		var hip: Node3D = j["hip"+sd]
		Warden.solve_leg(j,sd,body.to_local(foot.target)-hip.position,body.global_basis.orthonormalized().inverse()*foot.pose.basis)
