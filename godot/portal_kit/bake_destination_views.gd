extends SceneTree
## Bake each actual destination into a small texture. Gates never render a second world per eye.

func _initialize() -> void:
	if DisplayServer.get_name() == "headless" or not OS.get_cmdline_user_args().has("--world-builder-preview"):
		push_error("Portal baking requires a graphical, offline --world-builder-preview")
		quit(1)
		return
	call_deferred("_bake")

func _bake() -> void:
	var game: Node3D = load("res://main.tscn").instantiate()
	root.add_child(game)
	for i in 4: await physics_frame
	if not game.diagnostic_offline:
		quit(1)
		return
	game.rig.hide()
	game.player_avatar.hide()
	var view := SubViewport.new()
	view.size = Vector2i(768, 864)
	view.world_3d = game.get_world_3d()
	view.msaa_3d = Viewport.MSAA_4X
	view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(view)
	var camera := Camera3D.new()
	camera.fov = 62.0
	view.add_child(camera)
	camera.current = true
	for node in game.find_children("*","Label3D",true,false): node.hide()
	var output := ProjectSettings.globalize_path("res://portal_kit/views")
	DirAccess.make_dir_recursive_absolute(output)
	var failures: Array[String] = []
	var zones: Dictionary = preload("res://portal_kit/portal_kit.gd").ZONES
	# Eye, landmark and vertical field of view. Positions are relative to the
	# destination centre. Pocket rooms live inside the forge's coordinate space.
	var viewpoints := {
		"pinewood_ruins":[Vector3(0.9,1.84,5.9),Vector3(-0.3,2.12,-5.8),62.0],
		"sandstone_quarry":[Vector3(-1,2.45,4.5),Vector3(0,2.35,-6.5),61.0],
		"enchanted_kitchen":[Vector3(0.5,1.95,3.05),Vector3(-0.35,1.53,-3.95),62.0],
		"mushroom_glade":[Vector3(-4.7,2.9,3.95),Vector3(2.3,1.9,-3.15),62.0],
		"crystal_hollow":[Vector3(0.08,1.81,4.2),Vector3(0,2.43,-6),63.0],
		"sky_garden":[Vector3(4,4,-7),Vector3(-1,1.65,3),64.0],
		"ember_foundry":[Vector3(-0.3,2.3,4.4),Vector3(0,2.56,-6.7),58.0],
		"forge_yard":[Vector3(1.4,2.3,7.2),Vector3(-.2,2.04,-3.3),65.0],
		"orchard_highlands":[Vector3(4.5,1.50,8.40),Vector3(0.8,1.83,-5),59.0],
		"gloamfen":[Vector3(.06,1.8,5.4),Vector3(0,2.35,-7.4),57.0],
		"starfall_ridge":[Vector3(-0.4,2,3.85),Vector3(-0.18,2.88,-8),60.0],
		"cloudbreak_keep":[Vector3(-4,3.6,3.4),Vector3(3.5,2.55,-3.0),54.0],
		"museum":[Vector3(-121.6,1.70,11.65),Vector3(-120.2,3.47,20),57.0],
		"bellworks":[Vector3(120.22,1.75,69.98),Vector3(120,2.56,60.1),63.0]
	}
	var destinations := zones.keys() + ["museum","bellworks"]
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--views="): destinations = Array(argument.trim_prefix("--views=").split(","))
	for id in destinations:
		var pocket: bool = id in ["museum","bellworks"]
		await game.adventure.travel("forge_yard" if pocket else id)
		var zone: Dictionary = game.scene.zones[game.adventure.zone]
		var shot_setup: Array = viewpoints[id]
		camera.global_position = zone.center + shot_setup[0]
		camera.look_at(zone.center + shot_setup[1],Vector3.UP)
		camera.fov = shot_setup[2]
		game.camera.global_transform = camera.global_transform
		for i in 6: await process_frame
		await RenderingServer.frame_post_draw
		var shot := view.get_texture().get_image()
		shot.convert(Image.FORMAT_RGB8)
		if shot.save_webp(output.path_join(id + ".webp"), true, 0.94) != OK: failures.append(id)
	print("PORTAL_VIEWS_BAKED ", JSON.stringify({"destinations":destinations.size(),"failures":failures}))
	quit(0 if failures.is_empty() else 1)
