extends SceneTree
## Offline assembled actors. Measure the sole transform after all IK and body
## motion, not the planner's requested position.

const Zones = preload("res://world_zones.gd")
const Feet = preload("res://enemy_motion/creature_feet.gd")
const Guardian = preload("res://guardian_authored_animation.gd")
var game := preload("res://golem_checks.gd").Fixture.new()
var crew := preload("res://guardian_authored_animation_checks.gd").Fixture.new()
var adapter := Guardian.new()
var floor_body: StaticBody3D

func _initialize():
	run.call_deferred()

func setup():
	root.add_child(game)
	root.add_child(crew)
	crew.add_child(adapter)
	adapter.setup(crew)
	game.animation = preload("res://actor_animation.gd").new()
	game.add_child(game.animation)
	game.animation.setup(game)
	floor_body = Zones.body(game, Vector3(0,-0.1,0), Vector3(100,0.2,100),"floor")

func spawn(kind: String) -> Dictionary:
	var actor: Node3D
	if kind in ["boss", "rat", "golem", "basic_skeleton"]:
		if kind == "rat":
			actor = preload("res://workshop_scene.gd").make_rat(0)
			game.add_child(actor)
		else:
			actor = Zones.enemy(game, game.scene, "test", Vector3.ZERO, "skeleton" if kind == "basic_skeleton" else kind)
		game.animation.register(actor)
		return game.animation.actors[actor.get_instance_id()]
	actor = Node3D.new()
	crew.add_child(actor)
	var part := Node3D.new()
	actor.add_child(part)
	var shield := MeshInstance3D.new()
	actor.add_child(shield)
	crew.animation.actors[actor.get_instance_id()] = {"pieces":[part]}
	crew.guardians.guardians[actor.get_instance_id()] = {"state":"carried", "shield":shield, "variant":kind}
	if not adapter.attach(actor, kind):
		push_error("Missing imported guardian " + kind)
		quit(2)
	return adapter.entries[actor.get_instance_id()]

func tick(dt: float):
	game.elapsed += dt
	crew.elapsed += dt
	game.animation.tick(dt)
	adapter.tick(dt)

func release(r: Dictionary):
	adapter.entries.erase(r.actor.get_instance_id())
	game.animation.golem_runtime.entries.erase(r.actor.get_instance_id())
	game.animation.actors.erase(r.actor.get_instance_id())
	r.actor.free()

func sole(r: Dictionary, i: int) -> Transform3D:
	var sd := "_l" if i==0 else "_r"
	match r.get("type", "skeleton"):
		"boss": return r.joints["foot"+sd].global_transform.translated_local(Vector3.DOWN*0.12)
		"golem": return r.joints["leg"+sd].global_transform.translated_local(Vector3(0,Feet.SLAB_BOTTOM,0.20))
		"rat": return r.joints[["paw_fl","paw_fr","paw_rl","paw_rr"][i]].global_transform.translated_local(Vector3.UP * Feet.PAW_BOTTOM)
	if not r.has("skeleton"):
		var parts := preload("res://enemy_motion/basic_skeleton_feet.gd")._pieces(r,"l" if i==0 else "r")
		return parts[0].piece.global_transform.translated_local(Vector3.DOWN*0.08)
	var key := "Left" if i==0 else "Right"
	var bone: Transform3D = r.skeleton.global_transform * r.skeleton.get_bone_global_pose(r.bones[key+"Foot"])
	return bone.translated_local(Vector3.DOWN * r.foot_rest[key])
const CAST := ["mossward","prismwatch","cinderkeep","boss","golem","rat","basic_skeleton"]
var failures: Array[String] = []
func check(ok: bool, what: String):
	if not ok and what not in failures: failures.append(what)

func keys(kind: String) -> Array:
	if kind == "rat": return ["paw_fl","paw_fr","paw_rl","paw_rr"]
	if kind == "basic_skeleton": return ["leg_l","leg_r"]
	return ["_l","_r"] if kind in ["boss","golem"] else ["Left","Right"]

func traverse(kind: String, hz: int, slope: float, actor_scale: float = 1.0):
	var r := spawn(kind)
	var actor: Node3D = r.actor
	actor.scale = Vector3.ONE * actor_scale
	var stride: float = {"boss":1.8,"golem":1.1,"rat":0.28,"basic_skeleton":0.8}.get(kind,0.6)
	var dt := 1.0 / hz
	var normal := floor_body.global_basis.y
	var stance := {}
	var count := 0
	var drift := 0.0
	var depth := 0.0
	var swing := 0.0
	var rotation := 0.0
	var start := Time.get_ticks_usec()
	var feet := keys(kind)
	var event := ""
	var origin := Vector3.ZERO
	for frame in hz*4:
		var t := frame * dt
		var moving := t > 0 and (t < 1.26 or (t > 2.25 and t < 3.42))
		if moving:
			var aim := Vector3(0.6,0,0.8) if t < 1.26 else Vector3(-0.6,0,0.8)
			origin += aim * stride * 1.5 * dt
		actor.position = floor_body.basis * origin
		actor.rotation.y = smoothstep(1.54,2.05,t)*-0.53
		var root_before := actor.transform
		tick(dt)
		check(actor.transform.is_equal_approx(root_before),kind+" root moved")
		var state: Dictionary = r.contacts.state
		for i in feet.size():
			var foot: Dictionary = state.get(feet[i],{})
			var pad := sole(r,i)
			check(pad.is_finite(),kind+" non-finite foot")
			var height := pad.origin.dot(normal)
			if not foot.has("anchor"):
				swing = maxf(swing,height)
				stance.erase(i)
				continue
			if not stance.has(i):
				stance[i] = pad
				count += 1
			var slip := pad.origin.distance_to(stance[i].origin)
			if slip > drift:
				drift = slip
				event = str([frame,i,foot.anchor,pad.origin,state.get("drop",0.0)])
			rotation = maxf(rotation, pad.basis.y.angle_to(normal))
			depth = maxf(depth,absf(height))
	var cost := (Time.get_ticks_usec() - start) / (hz * 4.0)
	print("TRACE ",kind," ",hz," ",slope," locks=",count," slip_mm=",snappedf(1000*drift,0.01)," off_mm=",snappedf(1000*depth,0.01)," tilt=",snappedf(rotation,0.001)," lift=",snappedf(swing,0.001)," us=",snappedf(cost,0.1)," ",event if drift>0.001 else "")
	check(count>=8 and stance.size()==feet.size(),kind+" incomplete plant/stop")
	check(drift < 0.001 and depth < 0.001,kind+" stance lost")
	check(rotation < 0.001,kind+" wrong support normal")
	check(swing > 0.014,kind+" did not step")
	release(r)

func ent_walk():
	var tree := Node3D.new()
	game.add_child(tree)
	var trunk := MeshInstance3D.new()
	trunk.name = "Trunk"
	trunk.mesh = CylinderMesh.new()
	trunk.position.y = 1.0
	tree.add_child(trunk)
	var art := preload("res://world_builder_ent_presentation.gd").new()
	tree.add_child(art)
	art.setup(tree,"apple",1.0,"healthy")
	art.react({"phase":"restore"})
	var slip := 0.0
	var count := 0
	var stance := {}
	for frame in 225:
		tree.position.z += 0.014
		art.update_motion(0.84,1.0/60)
		for i in 2:
			var foot: Dictionary = art._contacts.state.get("Left" if i==0 else "Right",{})
			if not foot.has("anchor"):
				stance.erase(i)
				continue
			var toe: Vector3 = art._toes[i].global_transform * Vector3(0.72,-0.10,0)
			if not stance.has(i):
				stance[i] = toe
				count += 1
			slip = maxf(slip,toe.distance_to(stance[i]))
	print("ENT locks=",count," slip_mm=",slip*1000)
	check(count>=5 and slip < 0.001,"Ent toe grip")
	tree.free()

func curb():
	var stair := Zones.body(game,Vector3(0,0.045,1),Vector3(4,0.09,2),"floor")
	await physics_frame
	var r := spawn("mossward")
	r.actor.position.z = -0.8
	tick(1.0/60)
	var edges := 0
	var clearance := INF
	for frame in 135:
		r.actor.position.z += 0.01
		r.actor.position.y = 0.09 if r.actor.position.z >= 0 else 0.0
		tick(1.0/60)
		for i in 2:
			var foot: Dictionary = r.contacts.state[["Left","Right"][i]]
			var pad := sole(r,i)
			if foot.has("anchor") and foot.get("sensor",0.0) > 0:
				edges += 1
				check(absf(pad.origin.y - 0.09) < 0.001,"toe lost stair lip")
			var toe := pad * Vector3(0,0,0.14)
			if toe.z >= 0.0: clearance = minf(clearance,toe.y - 0.09)
	print("CURB upper toe supports=",edges," low_mm=",clearance*1000)
	check(edges >= 10 and clearance > -0.001,"foot clips step")
	release(r)
	stair.free()

func platform():
	var r := spawn("prismwatch")
	tick(1.0/60)
	var initial := floor_body.global_transform.affine_inverse() * sole(r,0)
	for frame in 10:
		floor_body.position.z += 0.006
		floor_body.rotation.y += 0.01
		await physics_frame
		tick(1.0/60)
		var pad := floor_body.global_transform.affine_inverse() * sole(r,0)
		check(pad.origin.distance_to(initial.origin) < 0.001,"support moved under ankle")
		check(pad.basis.z.angle_to(initial.basis.z) < 0.001,"support twisted under heel")
	floor_body.position.y = -5.0
	await physics_frame
	tick(1.0/60)
	check(not r.contacts.state.Left.has("anchor"),"missing platform retained anchor")
	release(r)
	floor_body.transform = Transform3D(Basis.IDENTITY, Vector3(0,-0.1,0))
	await physics_frame

func globe():
	# Real procedural fields, no world loading or save files. Walk near the
	# equator where a global downward ray cannot find the ground.
	var planet := preload("res://orchard_planet_runtime.gd").new()
	planet.fields = preload("res://orchard_planet_fields.gd").new()
	planet.fields.setup(planet.seed,planet.radius)
	planet.built = true
	var r := spawn("golem")
	var origin := Vector3.ZERO
	var drift := 0.0
	for i in 24:
		var axis := Vector3(1.0,0,0.00015*i).normalized()
		var normal: Vector3 = planet.normal_at(axis)
		r.actor.global_transform = Transform3D(Basis.looking_at(Vector3.FORWARD,normal),planet.surface_point(axis))
		Feet.apply(r,1.0/60,i>0,i*0.012,1.1,planet)
		var pad := sole(r,0)
		if i==0: origin = pad.origin
		drift = maxf(drift,pad.origin.distance_to(origin))
		check(pad.basis.y.dot(planet.normal_at(planet.direction_at(pad.origin))) > 0.999,"radial foot tilt")
	var edit: Dictionary = planet.fields.apply_operation({"type":"raised_earth","center":planet.direction_at(origin),"strength":0.08})
	# Advance within the same stance. Stopping here would request a balance
	# step back under the hip before the newly raised floor is sampled.
	Feet.apply(r,1.0/60,true,0.288,1.1,planet)
	var rise := sole(r,0).origin.distance_to(origin)
	print("GLOBE slip_mm=",drift*1000," edit_mm=",rise*1000)
	check(drift < 0.001 and edit.ok and rise > 0.05,"planet anchor failed to follow edit")
	release(r)
	planet.free()

func sole_mesh(kind: String,r: Dictionary,baker) -> PackedVector3Array:
	if kind == "basic_skeleton":
		var parts := preload("res://enemy_motion/basic_skeleton_feet.gd")._pieces(r,"l")
		var mesh: MeshInstance3D = parts[0].piece.get_child(0)
		return mesh.global_transform * (mesh.mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX] as PackedVector3Array)
	if r.has("skeleton"):
		var baked: ArrayMesh = baker._bake(r.part_meshes.leg_l,r.skeleton,Transform3D.IDENTITY)
		return baked.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]
	var foot: MeshInstance3D
	if kind == "rat":
		foot = r.joints.paw_fl.get_node("mesh")
	else:
		foot = r.actor.find_child("LegLMesh" if kind == "golem" else "foot_l_mesh",true,false)
	return foot.global_transform * (foot.mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX] as PackedVector3Array)

func skin_check(kind: String):
	var r := spawn(kind)
	var baker := preload("res://skeleton_pose_handoff.gd").new()
	var stance := {}
	var count := 0
	var drift := 0.0
	var gap := 0.0
	var normal := floor_body.basis.y
	var left: String = keys(kind)[0]
	var stride: float = {"boss":1.8,"golem":1.1,"rat":0.28,"basic_skeleton":0.8}.get(kind,0.6)
	for frame in 121:
		if frame > 0: r.actor.position += floor_body.basis * Vector3(0.6,0,0.8)*stride/60.0
		tick(1.0/90)
		if not r.contacts.state[left].has("anchor"):
			stance.clear()
			continue
		if frame % 3 != 0: continue
		var vertices := sole_mesh(kind,r,baker)
		var low := INF
		for i in vertices.size():
			var level := vertices[i].dot(normal)
			low = minf(low,level)
			if stance.has(i):
				drift = maxf(drift,vertices[i].distance_to(stance[i]))
		gap = maxf(gap,absf(low))
		if stance.is_empty():
			count += 1
			for i in vertices.size():
				if vertices[i].dot(normal) < low+0.008: stance[i] = vertices[i]
	print("SKIN ",kind," locks=",count," drift_mm=",drift*1000," vertical_mm=",gap*1000)
	check(count>=2 and drift<0.001 and gap<0.001,kind+" mesh sole moved")
	baker.free()
	release(r)

func run():
	setup()
	await physics_frame
	ent_walk()
	await platform()
	await curb()
	globe()
	for tilt: float in [0.0,0.17]:
		floor_body.rotation.x = tilt
		floor_body.position = -floor_body.basis.y*0.1
		await physics_frame
		for kind in CAST:
			skin_check(kind)
			for hz in [30,90,120]:
				traverse(kind,hz,tilt)
		traverse("basic_skeleton",90,tilt,1.2)
	print("FOOT_CONTACT_RESULT ",failures)
	quit(0 if failures.is_empty() else 1)
