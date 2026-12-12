extends "res://forge_yard_art_review.gd"
## Direct game-engine capture. --proof renders a sparse contact sheet source.
## Each shot specifies frame count, hour, eye and aim pairs and vertical FOV.
const SHOTS := [
	[99, 15.75, Vector3(4.8,4.6,10.44), Vector3(1.3,2.05,6.4), Vector3(0,2.0,-0.2),Vector3(0,2.1,-2),53,56],
	[78, 15.75, Vector3(1.65,1.43,1.21), Vector3(-0.18,1.54,-1.18), Vector3(-0.55,1.1,-3.8),Vector3(-0.55,1.3,-3.7),57,49],
	[81, 15.75, Vector3(-1.73,1.59,-1.98),Vector3(-0.98,1.51,-2.03),Vector3(-0.36,1.3,-3.48),Vector3(-0.17,1.43,-3.67),50,46],
	[93, 14.8, Vector3(-3.4,1.59,1.92),Vector3(2.12,1.85,5.15),Vector3(0.25,1.4,10.12),Vector3(-0.26,2.65,11.35),57,59],
	[78, 14.8, Vector3(0.31,4.55,13.44),Vector3(-3.74,3.46,14.45),Vector3(-6,3.12,20.83),Vector3(-6,3.94,21.14),57,59],
	[75, 16.25, Vector3(3.76,2.84,3.51),Vector3(9.14,2.16,4.18),Vector3(15.4,5.13,4.0),Vector3(15.4,3.44,4.0),59,62],
	[81, 16.25, Vector3(15.25,1.60,3.43),Vector3(18.50,1.48,4.1), Vector3(20.8,1.88,4.14),Vector3(21.4,1.93,3.81),61,67],
	[96, 18.24, Vector3(9.35,2.05,6.23),Vector3(6.05,3.01,8.35),Vector3(-1.4,1.75,10.3),Vector3(-3.65,2.21,11.12),60,54],
	[105, 18.35, Vector3(-5.16,3.22,8.74),Vector3(-2.37,7.3,12.07),Vector3(-0.23,2.04,-2.62),Vector3(0.42,1.5,1.64),52,48]
]

func _review_brann(game: Node3D, view: SubViewport, camera: Camera3D, output: String, _motion: bool) -> bool:
	if DirAccess.make_dir_recursive_absolute(output) != OK: return false
	var proof := OS.get_cmdline_user_args().has("--proof")
	game.set_process(false)
	game.workshop_delivery.set_process(false)
	var forge = game.workshop_delivery
	var brann = game.scene.brann
	var env: Environment = game.get_node("AdventureEnvironment").environment
	var sun: DirectionalLight3D = game.get_node("AdventureSun")
	view.size = Vector2i(800,450) if proof else Vector2i(1600,900)
	camera.near = 0.035
	var contacts: Array[int] = []
	var frame := 0
	var dt := 1.0 / 30.0
	for i in SHOTS.size():
		var shot: Array = SHOTS[i]
		preload("res://home/home_light.gd").apply(env,sun,env.sky.sky_material,shot[1],"clear")
		var working := i == 2
		if working: forge.begin_work()
		if i == 3: brann.stop_forging()
		forge.billet.visible = working
		for j in int(shot[0]):
			var t := float(j) / (int(shot[0])-1)
			t = lerpf(t,smoothstep(0.0,1.0,t),0.36)
			camera.global_position = (shot[2] as Vector3).lerp(shot[3],t)
			camera.look_at((shot[4] as Vector3).lerp(shot[5],t))
			camera.fov = lerpf(shot[6],shot[7],t)
			game.camera.global_transform = camera.global_transform
			if j == 0:
				for gate in game.scene.portals: gate.get_node("PortalVisuals")._process(0.25)
				for tick in 3: await process_frame
			game.elapsed += dt
			brann.tick(dt,camera.global_position,i == 1 and t > 0.4,false,0.0,false,[])
			game.impact_feedback.tick(dt)
			if working:
				forge.workpiece_mesh.set_blend_shape_value(forge.draw_shape,t)
				if forge.advance_work(dt): contacts.append(frame)
			await process_frame
			if not proof or j == 0 or j == int(shot[0])-1 or j == int(shot[0])/2:
				await RenderingServer.frame_post_draw
				if view.get_texture().get_image().save_jpg(output.path_join("%04d.jpg" % frame),0.975) != OK: return false
			frame += 1
	print("HOME_TOUR ",JSON.stringify({"frames":frame,"contacts":contacts}))
	return contacts.size() == 3
