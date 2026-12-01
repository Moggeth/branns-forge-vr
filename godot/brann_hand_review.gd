extends "res://forge_yard_art_review.gd"
## Inspect the hands under the workshop lighting. Reuses the offline Forge Yard fixture.

const POSES := [
	["inspect", &"Inspect", 0.45, "HammerSocket"],
	["carry", &"Idle", 0.2, "HammerSocket"],
	["lift", &"Forge", 0.4, "HammerSocket"],
	["strike", &"Forge", 0.72, "HammerSocket"],
	["greet", &"Greet", 0.40, "FingersL"],
	["offer", &"Present", 0.50, "FingersL"],
]

func _select(brann: Node3D, name: StringName, fraction: float) -> void:
	brann._clear_look()
	brann.player.stop(true)
	brann._change_pose(name,0.0)
	var clip: Animation = brann.player.get_animation(brann.clips[name])
	brann.player.seek(clip.length * fraction,true,true)
	brann.skeleton.force_update_all_bone_transforms()

func _aim_at_hand(game: Node3D, camera: Camera3D, landmark: String, bearing: Vector3) -> void:
	var rig: Skeleton3D = game.scene.brann.skeleton
	var centre := rig.to_global(rig.get_bone_global_pose(rig.find_bone(landmark)).origin)
	camera.global_position = centre + bearing
	camera.look_at(centre)
	game.camera.global_transform = camera.global_transform

func _snapshot(view: SubViewport, path: String) -> bool:
	await process_frame
	await RenderingServer.frame_post_draw
	return view.get_texture().get_image().save_jpg(path,0.96) == OK

func _review_brann(game: Node3D, view: SubViewport, camera: Camera3D, output: String, motion: bool) -> bool:
	if DirAccess.make_dir_recursive_absolute(output) != OK: return false
	game.set_process(false)
	game.workshop_delivery.set_process(false)
	var brann = game.scene.brann
	var forge = game.workshop_delivery
	view.size = Vector2i(960,640)
	camera.near = 0.015
	for shot in POSES:
		_select(brann,shot[1],shot[2])
		forge.billet.visible = shot[1] == &"Forge"
		var offsets := [Vector3(0.22,0.13,0.36),Vector3(-0.27,0.15,0.24),Vector3(-0.09,0.29,-0.08)]
		if shot[3] == "FingersL":
			offsets = [Vector3(0.16,0.10,0.34),Vector3(0.33,0.13,-0.10),Vector3(-0.11,0.24,0.12)]
		camera.fov = 35
		for side in offsets.size():
			_aim_at_hand(game,camera,shot[3],offsets[side])
			for k in 2: await process_frame
			if not await _snapshot(view,output.path_join("%s-%d.jpg" % [shot[0],side])): return false
	if motion:
		var contacts: Array[int] = []
		var previous_phase := -0.01
		for frame in 180:
			if frame < 54:
				# A fixed inspection pose and a short camera arc expose the thumb web and nail.
				_select(brann,&"Inspect",0.45)
				var t := smoothstep(0,1,frame / 53.0)
				var angle := lerpf(0.64,-0.55,t)
				camera.fov = 35
				_aim_at_hand(game,camera,"HammerSocket",Vector3(sin(angle)*0.38,0.13,cos(angle)*0.38))
			elif frame < 96:
				var t := (frame - 54) / 41.0
				_select(brann,&"Present",lerpf(0.29,0.68,t))
				camera.fov = 35
				var bearing := Vector3(0.33,0.13,-0.10).lerp(Vector3(0.23,0.23,0.14),smoothstep(0,1,t))
				_aim_at_hand(game,camera,"FingersL",bearing)
			else:
				forge.billet.show()
				var phase: float = (frame-96) / (24.0 * forge.STRIKE_PERIOD)
				if forge.sample_strike(previous_phase,phase): contacts.append(frame)
				previous_phase = phase
				game.impact_feedback.tick(1.0/24.0)
				var target: Vector3 = brann.global_position + Vector3(-0.20,1.48,0.45)
				camera.global_position = target + Vector3(-1.25,0.15,1.48)
				camera.look_at(target)
				camera.fov = 51
				game.camera.global_transform = camera.global_transform
			if not await _snapshot(view,output.path_join("%04d.jpg" % frame)): return false
		print("HAND_MOTION ",JSON.stringify({"frames":180,"contacts":contacts}))
		if contacts.size() < 3: return false
	print("BRANN_HAND_REVIEW ",POSES.size()*3)
	return true
