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
		if forge.billet.visible: forge._seat_tongs()
		if shot[0] in ["greeting","portrait"]:
			brann._welcome = 1.0
			brann._greeting_lift = 0.82
			brann._update_face(.06,true,0,[])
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
		var args := OS.get_cmdline_user_args()
		var seated := args.has("--brann-seated")
		var proof := args.has("--brann-proof")
		var speech_start := 65
		var forge_start := 165
		var contacts: Array[int] = []
		view.size = Vector2i(960,540) if proof else Vector2i(1600,900)
		view.msaa_3d = Viewport.MSAA_4X
		brann._clear_look()
		brann._change_pose(&"Idle",0.0)
		brann._was_engaged = false
		brann._welcome = 0.0
		brann._greeting_lift = 0.0
		brann._brow = 0.0
		brann.next_blink = 1.69
		forge.billet.hide()
		forge.progress_panel.hide()
		forge.progress_label.hide()
		forge.progress_fill.hide()
		var fps := 30.0
		var dt := 1.0/fps
		for frame in (360 if seated else 300):
			game.elapsed+=dt
			var t := frame/fps
			var approach := 1.0-pow(maxf(0.0,1.0-t/3.12),1.77)
			var pan := smoothstep(4.13,6.55,t)
			var settle := smoothstep(8.30,10.15,t)
			var away := smoothstep(10,12,t)
			var eye := Vector3(.65,1.67,4.45).lerp(Vector3(.29,1.65,.93),approach)
			eye += Vector3(-.23*smoothstep(2.4,5.5,t),.014*sin(9.5*t)*(1.0-approach),0)
			eye += Vector3(-1.37,-.035,1.07)*pan + Vector3(.84,.035,-.52)*settle + Vector3(1.35,0,5.15)*away
			if seated: eye.y -= .42
			var aim := Vector3(-.12,1.35,.3).lerp(Vector3(.006,1.621,.07),approach)
			aim += Vector3(-.19,-.19,.34)*pan + Vector3(.12,.05,-.13)*settle
			var fov := lerpf(50,31,approach)+18*pan-5*settle
			_camera_at(game,camera,eye,aim,fov)
			var row := roundi((frame-speech_start)*200.0/fps)
			var speaking := row>=0 and row<rows.size()
			var working := frame>=forge_start and frame<246
			var engaged := Vector2(eye.x,eye.z).length()<2.6
			if frame==forge_start: forge.begin_work()
			if frame==246: brann.stop_forging()
			brann.look_to_work(smoothstep(4.76,5.35,t) if frame<forge_start else 0.0)
			brann.tick(dt,camera.global_position,engaged,speaking,.7 if speaking else 0.0,frame>=246 and frame<300,rows[row] if speaking else [])
			forge.billet.visible = working
			game.impact_feedback.tick(dt)
			if working:
				forge.workpiece_mesh.set_blend_shape_value(forge.draw_shape,clampf((t-5.5)/2.7,0,1))
				if forge.advance_work(dt): contacts.append(frame)
			if not proof or frame%10==0 or contacts.has(frame) or contacts.has(frame-3):
				if not await _image(view,output.path_join("%04d.jpg" % frame)): return false
			else:
				await process_frame
		print("PORTRAIT_MOTION ",JSON.stringify({"frames":360 if seated else 300,"speech_start":speech_start,"contacts":contacts}))
		if contacts.size()!=3: return false
	print("PORTRAIT_REVIEW ",PORTRAITS.size())
	return true
