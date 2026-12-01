extends "res://forge_yard_art_review.gd"
## Portrait, garment turnarounds and real speech/forge motion in Adventure lighting.

const PORTRAITS := [
	["portrait", &"Idle", 0.12, Vector3(0.21,1.69,0.80), Vector3(0,1.64,0.09), 34.0],
	["profile", &"Listen", 0.30, Vector3(-0.55,1.68,0.53), Vector3(0,1.64,0.08), 35.0],
	["shirt", &"Present", 0.15, Vector3(0.59,1.46,1.03), Vector3(0,1.33,0.05), 42.0],
	["apron", &"Idle", 0.23, Vector3(0.83,1.38,1.15), Vector3(0,1.00,0.08), 51.0],
	["back", &"Listen", 0.40, Vector3(0.82,1.49,-1.45), Vector3(0,1.15,0.02), 50.0],
	["greeting", &"Greet", 0.40, Vector3(0.32,1.59,1.62), Vector3(0,1.40,0.10), 49.0],
	["inspection", &"Inspect", 0.48, Vector3(-0.79,1.67,1.14), Vector3(-0.06,1.43,0.08), 43.0],
	["impact", &"Forge", 0.72, Vector3(-1.18,1.62,1.72), Vector3(-0.22,1.23,0.32), 51.0],
]

func _camera_at(game: Node3D, camera: Camera3D, eye: Vector3, aim: Vector3, fov: float) -> void:
	_brann_camera(game,camera,["",eye,aim,fov])

func _image(view: SubViewport, path: String) -> bool:
	await process_frame
	await RenderingServer.frame_post_draw
	return view.get_texture().get_image().save_jpg(path,0.95) == OK

func _review_brann(game: Node3D, view: SubViewport, camera: Camera3D, output: String, motion: bool) -> bool:
	if DirAccess.make_dir_recursive_absolute(output) != OK: return false
	game.set_process(false)
	game.workshop_delivery.set_process(false)
	var brann = game.scene.brann
	var forge = game.workshop_delivery
	view.size = Vector2i(960,640)
	camera.near = 0.025
	for shot in PORTRAITS:
		brann._clear_look()
		brann.player.stop(true)
		brann._change_pose(shot[1],0)
		var clip: Animation = brann.player.get_animation(brann.clips[shot[1]])
		brann.player.seek(clip.length*shot[2],true,true)
		brann.skeleton.force_update_all_bone_transforms()
		for channel in brann.channels: brann._set_face(channel,0.0)
		forge.billet.visible = shot[1] == &"Forge"
		_camera_at(game,camera,shot[3],shot[4],shot[5])
		for delay in 2: await process_frame
		if not await _image(view,output.path_join(shot[0]+".jpg")): return false
	if motion:
		var track: Dictionary = {}
		for arg in OS.get_cmdline_user_args():
			if arg.begins_with("--brann-speech-review="):
				track = JSON.parse_string(FileAccess.get_file_as_string(arg.trim_prefix("--brann-speech-review=")))
		if track.get("rate") != 200 or track.get("frames",[]).is_empty(): return false
		var rows: Array = track.frames
		var voice_length := ceili(rows.size()*24.0/200.0)
		var speech_start := 46
		var outfit_start := speech_start + voice_length
		var forge_start := outfit_start + 62
		var total := forge_start + 72
		var contacts: Array[int] = []
		brann._change_pose(&"Idle",0.0)
		brann.next_blink = 1.3
		for frame in total:
			var dt := 1.0/24.0
			forge.billet.visible = frame >= forge_start
			if frame < speech_start:
				var t := smoothstep(0,1,float(frame)/(speech_start-1))
				_camera_at(game,camera,Vector3(-0.23,1.68,0.95).lerp(Vector3(0.22,1.69,0.82),t),Vector3(0,1.64,0.07),34.0)
				brann.tick(dt,camera.global_position,true,false,0,false)
			elif frame < outfit_start:
				_camera_at(game,camera,Vector3(0.22,1.69,0.82),Vector3(0,1.64,0.07),34.0)
				var row: Array = rows[mini(rows.size()-1, roundi((frame-speech_start)*200.0/24))]
				brann.tick(dt,camera.global_position,true,true,0.7,false,row)
			elif frame < forge_start:
				var t := smoothstep(0,1,(frame-outfit_start)/61.0)
				_camera_at(game,camera,Vector3(-0.78,1.45,1.65).lerp(Vector3(0.65,1.45,1.62),t),Vector3(0,1.13,0.07),51.0)
				brann.tick(dt,camera.global_position,true,false,0,true)
			else:
				_camera_at(game,camera,PORTRAITS[-1][3],PORTRAITS[-1][4],PORTRAITS[-1][5])
				brann.tick(dt,camera.global_position,false,false,0.0,false)
				var phase: float = (frame-forge_start) / (24.0 * forge.STRIKE_PERIOD)
				if forge.sample_strike(phase-dt/forge.STRIKE_PERIOD,phase): contacts.append(frame)
				game.impact_feedback.tick(dt)
			if not await _image(view,output.path_join("%04d.jpg" % frame)): return false
		print("PORTRAIT_MOTION ",JSON.stringify({"frames":total,"speech_start":speech_start,"contacts":contacts}))
		if contacts.size()<3: return false
	print("PORTRAIT_REVIEW ",PORTRAITS.size())
	return true
