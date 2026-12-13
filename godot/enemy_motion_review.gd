extends SceneTree
## Offline contact sheets and timed motion samples of the actual Adventure actors.
const CAST := {
	"boss": 4.6, "wisp": 1.75, "ghost": 1.9, "rat": 1.22,
	"golem": 2.6, "mossward": 2.2, "prismwatch": 2.2, "cinderkeep": 2.2
}
const ANGLES := {"three": Vector3(0.60, 0.24, 1), "front": Vector3.BACK,
	"side": Vector3.RIGHT, "back": Vector3.FORWARD, "top": Vector3(0, 1, 0.001)}
var game
var view := SubViewport.new()
var camera := Camera3D.new()
var output := "res://../outputs/enemy/"
var cast := {}

func _initialize():
	if not OS.get_cmdline_user_args().has("--world-builder-preview"):
		push_error("Use --world-builder-preview --experimental-fuel-combat")
		quit(1)
		return
	run.call_deferred()

func _studio():
	view.own_world_3d = true
	view.size = Vector2i(560, 456)
	view.msaa_3d = Viewport.MSAA_4X
	view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(view)
	camera.environment = Environment.new()
	camera.environment.background_mode = Environment.BG_COLOR
	camera.environment.background_color = Color("28374a")
	camera.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	camera.environment.ambient_light_color = Color("c2d8ff")
	camera.environment.ambient_light_energy = 0.54
	camera.fov = 32.0
	view.add_child(camera)
	camera.current = true
	for key in [true, false]:
		var light := DirectionalLight3D.new()
		view.add_child(light)
		light.light_color = Color("ffe0bb") if key else Color("97d4ff")
		light.light_energy = 1.55 if key else 2.0
		light.shadow_enabled = key
		light.directional_shadow_max_distance = 25.0
		light.rotation_degrees = Vector3(-45, 38, 0) if key else Vector3(-26, -145, 0)
	var ground := MeshInstance3D.new()
	ground.mesh = PlaneMesh.new()
	ground.mesh.size = Vector2(80, 80)
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color("40536a")
	ground.material_override = mat
	view.add_child(ground)
	# The live guardian foot solver needs a real floor. Hidden actors must
	# not contribute elevated targets to its downward ray casts.
	var floor_body := StaticBody3D.new()
	var floor_shape := CollisionShape3D.new()
	floor_shape.shape = WorldBoundaryShape3D.new()
	floor_body.add_child(floor_shape)
	view.add_child(floor_body)

func _capture(path: String):
	await process_frame
	await RenderingServer.frame_post_draw
	if view.get_texture().get_image().save_png(output + path + ".png") != OK:
		push_error(path)
		quit(2)

func _look(id: String, angle: Vector3):
	var h: float = CAST[id]
	if id == "golem": h = 3.3
	if id == "boss": h = 5.15
	var focus := Vector3.UP * (0.26 if id == "rat" else 1.05 if id == "wisp" else h * 0.435)
	if id == "golem": focus = Vector3(0.0, 1.25, 0.28)
	if id == "boss": focus.z = 0.26
	camera.position = focus + h * angle.normalized() * 2.06
	camera.look_at(focus)

func _sample(actor: Node3D, id: String, t: float, progress := -1.0, speed := 0.0):
	var dt := 1.0 / 24.0
	game.elapsed = 8.0 + t
	var phase := "idle" if progress < 0 else "windup" if progress < 0.65 else "strike" if progress < 0.8 else "recovery"
	actor.set_meta("combat_phase", phase)
	actor.set_meta("combat_progress", maxf(progress, 0.0))
	if id == "ghost":
		actor.get_meta("art").position.y = 0.18
		if game.firecraft.has_method("_pose_ghost"):
			game.firecraft._pose_ghost(actor, dt, speed, progress >= 0.8, clampf(progress / 0.65, 0.0, 1.0))
		return
	var rig: Dictionary = game.animation.actors[actor.get_instance_id()]
	rig.last = actor.global_position - Vector3.BACK * speed * dt
	if game.guardian_authored.entries.has(actor.get_instance_id()):
		game.guardian_authored.entries[actor.get_instance_id()].last = rig.last
	game.animation.tick(dt)
	game.guardian_authored.tick(dt)

func _habitats():
	view.world_3d = game.get_world_3d()
	view.size = Vector2i(880, 570)
	view.msaa_3d = Viewport.MSAA_2X
	view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(view)
	view.add_child(camera)
	camera.current = true
	camera.fov = 44.0
	var seen := {}
	for actor in game.scene.enemies + game.scene.rats:
		var id: String = actor.get_meta("guardian_variant", actor.get_meta("enemy_type", "rat"))
		if id not in CAST: continue
		var zone: String = actor.get_meta("zone", "enchanted_kitchen")
		var key := id + "-" + zone
		if seen.has(key): continue
		seen[key] = true
		await game.adventure.travel(zone)
		if game.adventure.zone != zone or not actor.is_visible_in_tree():
			push_error("Encounter unavailable " + key)
			continue
		var h: float = CAST[id]
		var focus := Vector3.UP * (0.25 if id == "rat" else 1.05 if id == "wisp" else h * 0.44)
		actor.rotation.y = 0.0
		for i in 8:
			_sample(actor, id, i / 24.0)
			await process_frame
		for side in [-1, 1]:
			camera.global_position = actor.global_position + focus + Vector3(0.52 * side, 0.18, 1.46) * h
			camera.look_at(actor.global_position + focus)
			for i in 3: await process_frame
			await _capture(key + ("-left" if side == -1 else "-right"))
	print("ENEMY_HABITAT_REVIEW ", seen.keys())

func run():
	seed(245)
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await process_frame
	if not game.diagnostic_offline:
		quit(3)
		return
	game.adventure.test_mode = true
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(output))
	game.set_process(false)
	if OS.get_cmdline_user_args().has("--enemy-habitats"):
		await _habitats()
		quit()
		return
	game.process_mode = Node.PROCESS_MODE_DISABLED
	_studio()
	for actor in game.scene.enemies + game.scene.rats:
		var id: String = actor.get_meta("guardian_variant", actor.get_meta("enemy_type", "rat"))
		if id not in CAST or id in cast: continue
		cast[id] = actor
		for collider in actor.find_children("*", "CollisionObject3D", true, false):
			collider.collision_layer = 0
			collider.collision_mask = 0
		actor.reparent(view, false)
		actor.transform = Transform3D.IDENTITY
		actor.hide()
		for label in actor.find_children("*", "Label3D", true, false): label.hide()
	for id in CAST:
		if not cast.has(id):
			push_error("Missing " + id)
			quit(4)
			return
		var actor: Node3D = cast[id]
		actor.show()
		await physics_frame
		_sample(actor, id, 0.0)
		for i in 4: await process_frame
		for key in ANGLES:
			_look(id, ANGLES[key])
			await _capture(id + "-" + key)
		_look(id, ANGLES.three)
		var poses := {"gather": 0.62, "impact": 0.725, "release": 0.86}
		for key in poses:
			var p: float = poses[key]
			if id == "rat": p = {"gather": 0.0, "impact": 0.075, "release": 0.4}[key]
			if id == "ghost": actor.set_meta("chill_at", 9.0 if p > 0.65 else -100.0)
			_sample(actor, id, p * 1.4, p)
			await _capture(id + "-" + key)
			if key == "impact" and id in ["boss","golem"]:
				_look(id, ANGLES.side)
				await _capture(id + "-side-impact")
				_look(id, ANGLES.three)
		if game.guardian_authored.entries.has(actor.get_instance_id()):
			var entry: Dictionary = game.guardian_authored.entries[actor.get_instance_id()]
			for beat in ["listen", "call"]:
				var p := -1.0 if beat == "listen" else 0.744
				for i in 6: _sample(actor, id, 2.5, p)
				var sk: Skeleton3D = entry.skeleton
				var focus: Vector3 = sk.global_transform * sk.get_bone_global_pose(entry.bones.Head).origin
				focus += Vector3(0, 0.06, 0.06)
				camera.position = focus + Vector3(-0.49, 0.05, 1.0)
				camera.look_at(focus)
				await _capture(id + "-" + beat)
			_look(id, ANGLES.three)
		if OS.get_cmdline_user_args().has("--enemy-reel"):
			for i in 120:
				var t := i / 24.0
				var speed := (0.8 if id != "rat" else 0.48) if 0.5 <= t and t < 2.0 else 0.0
				var p := -1.0
				if t >= 2.0 and t < 4.8:
					p = remap(t, 2.0, 3.2, 0.0, 0.65) if t < 3.2 else remap(t, 3.2, 3.38, 0.65, 0.8) if t < 3.38 else remap(t, 3.38, 4.8, 0.8, 1.0)
				if id == "rat": p = (t - 3.25) / 0.65 if t >= 3.25 and t < 3.9 else -1.0
				if id == "ghost": actor.set_meta("chill_at", 11.28 if t > 3.28 else -100.0)
				if id == "boss": actor.set_meta("wave_at", 18.3)
				if i == 105 and id == "ghost":
					actor.set_meta("scorched_at", 8.0 + t)
				if i == 105 and id != "ghost":
					game.elapsed = 8.0 + t
					game.animation.hit(actor, Vector3.RIGHT)
					game.guardian_authored.react_to_hit(actor, Vector3.RIGHT, 0.85)
				_sample(actor, id, t, p, speed)
				if id == "ghost" and i >= 106 and game.firecraft.has_method("_dissipate"):
					game.firecraft._dissipate((i - 106) / 13.0, actor)
				await _capture("%s-%03d" % [id, i])
		actor.hide()
	print("ENEMY_MOTION_REVIEW cast=", cast.keys())
	quit()
