extends SceneTree
## Offline camera walk in the live game. No test art, injected activation,
## post-production masks or changes to saves. Run with --fixed-fps 30.
const ROUTE := {
	"pinewood_ruins":"forge_yard", "sandstone_quarry":"forge_yard",
	"enchanted_kitchen":"forge_yard", "mushroom_glade":"forge_yard",
	"crystal_hollow":"forge_yard", "sky_garden":"forge_yard",
	"ember_foundry":"forge_yard", "museum":"forge_yard", "bellworks":"forge_yard",
	"orchard_highlands":"pinewood_ruins", "gloamfen":"mushroom_glade",
	"starfall_ridge":"crystal_hollow", "cloudbreak_keep":"sky_garden",
	"forge_yard":"sky_garden"
}
const ACTION := {"museum":"museum:enter","bellworks":"playful_encounter:enter"}
const LENGTH := 174
var game: Node3D
var view: SubViewport
var eye: Camera3D
var output := ""
var proof := false
var route := ROUTE.keys()
var frames := 0
var failures := []
var cuts := []

func _initialize() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--output="): output = arg.trim_prefix("--output=")
		if arg == "--proof": proof = true
		if arg.begins_with("--gates="): route = Array(arg.trim_prefix("--gates=").split(","))
	if output.is_empty() or DisplayServer.get_name() == "headless" or not OS.get_cmdline_user_args().has("--world-builder-preview"):
		push_error("Use a GPU, --world-builder-preview and an empty --output= directory.")
		quit(1)
		return
	if DirAccess.make_dir_recursive_absolute(output) != OK or not DirAccess.get_files_at(output).is_empty():
		push_error("Choose a fresh capture folder.")
		quit(1)
		return
	call_deferred("_run")

func _gate(id: String) -> Node3D:
	if ACTION.has(id):
		for gate in game.adventure.zone_groups.forge_yard.get_children():
			if gate.get_meta("action","") == ACTION[id]: return gate
	else:
		for portal in game.scene.portals:
			if portal.get_meta("zone") == ROUTE[id] and portal.get_meta("target_zone") == id:
				return portal
	return null

func _pose(gate: Node3D, id: String, f: int) -> void:
	var t := f / float(LENGTH - 1)
	var u := t * (1.22 - 0.22 * t)
	var speed := 1.0 - smoothstep(0.88,1.0,t)
	var stride := 0.5 * TAU * 10.0 * u
	var side := 1.0 if ROUTE.keys().find(id) % 2 == 0 else -1.0
	# Follow the open lanes around the practice dummies and trail directory.
	var offset: float = {"museum":0.6, "sky_garden":0.85, "orchard_highlands":0.4,
		"bellworks":1.72, "ember_foundry":-0.76}.get(id,side * 1.32)
	var x := offset * (1.0 - u - 0.12 * sin(u * TAU))
	if id == "pinewood_ruins": x = -3.6 * (1.0 - u)
	if id == "museum": x += 0.35 * sin(u * PI)
	x += 0.032 * sin(stride) * speed
	var z := 6.48 - 5.18 * u
	var y := 1.65 + 0.019 * sin(stride * 2.0) * speed
	var focus := 2.17 + 0.81 * smoothstep(0.21,0.62,t) - 1.34 * smoothstep(0.62,0.99,t)
	eye.global_position = gate.to_global(Vector3(x,y,z))
	eye.look_at(gate.to_global(Vector3(0,focus,0)),Vector3.UP)
	eye.fov = 54.0 + 10.0 * smoothstep(0.13,0.67,t)
	game.camera.global_transform = eye.global_transform

func _run() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	for i in 4: await physics_frame
	if not game.diagnostic_offline:
		quit(2)
		return
	game.rig.hide()
	game.player_avatar.hide()
	game.set_process(false)
	view = SubViewport.new()
	view.size = Vector2i(768,432) if proof else Vector2i(1600,900)
	view.world_3d = game.get_world_3d()
	view.msaa_3d = Viewport.MSAA_4X
	view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(view)
	eye = Camera3D.new()
	view.add_child(eye)
	eye.current = true
	for id in route:
		await game.adventure.travel(ROUTE[id])
		if ROUTE[id] == "forge_yard":
			var env: Environment = game.get_node("AdventureEnvironment").environment
			var hour: float = [10.2,12.3,15.5,17.25,19.2,8.6,17.8,15.0,18.6][ROUTE.keys().find(id)]
			preload("res://home/home_light.gd").apply(env,game.get_node("AdventureSun"),env.sky.sky_material,hour,"clear",2)
		var gate := _gate(id)
		if gate == null or game.adventure.zone != ROUTE[id]:
			failures.append("Missing route to " + id)
			continue
		var kit := gate.get_node("PortalVisuals") as PortalKit
		var cut := {"id":id, "start":frames, "wake":-1}
		_pose(gate,id,0)
		for i in 24: await process_frame
		if not kit.is_visible_in_tree(): failures.append(id + ": invisible")
		print("WALK ", id, " start=", frames, " at=", gate.global_position)
		if proof:
			for probe in LENGTH:
				_pose(gate,id,probe)
				var feet := Vector3(eye.global_position.x,gate.global_position.y+0.04,eye.global_position.z)
				if not game._player_capsule_clear(feet):
					var contacts := []
					for obstacle in game.respawn_recovery.overlaps(feet):
						contacts.append(str(obstacle.collider.get_path()))
					failures.append("%s blocked at frame %d by %s" % [id,probe,contacts])
					break
		for f in LENGTH:
			if proof and not f in [0,44,86,112,146,173]: continue
			_pose(gate,id,f)
			if proof:
				for i in 7: await process_frame
			await process_frame
			await RenderingServer.frame_post_draw
			if kit._swell >= 0.28 and cut.wake == -1: cut.wake = frames
			var shot := view.get_texture().get_image()
			shot.convert(Image.FORMAT_RGB8)
			if shot.save_jpg(output.path_join("%05d.jpg" % frames),0.97) != OK:
				push_error("Capture write failed at " + str(frames))
				quit(1)
				return
			frames += 1
		if kit._swell < 0.98: failures.append(id + ": incomplete approach")
		cuts.append(cut)
	view.queue_free()
	game.queue_free()
	for i in 3: await process_frame
	print("PORTAL_TOUR ", JSON.stringify({"frames":frames,"cuts":cuts,"failures":failures}))
	quit(0 if failures.is_empty() else 1)
