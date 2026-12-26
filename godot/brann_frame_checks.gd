extends SceneTree
## Isolate the imported character and finish materials without starting the service.
func _initialize():
	run.call_deferred()

func run():
	var view := SubViewport.new()
	view.size = Vector2i(384,384)
	view.transparent_bg = true
	view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(view)
	var camera := Camera3D.new()
	camera.position = Vector3(0,1.53,1.2)
	camera.fov = 42
	view.add_child(camera)
	var light := DirectionalLight3D.new()
	light.rotation_degrees = Vector3(-30,25,0)
	light.light_energy = 1.6
	view.add_child(light)
	var actor := preload("res://brann_character.gd").new()
	view.add_child(actor)
	if actor.player == null:
		quit(1)
		return
	actor._change_pose(&"Idle",0)
	actor.player.advance(0.12)
	var reference := PackedByteArray()
	var worst := 0
	var minimum := 1.0
	for frame in range(-6,12):
		await process_frame
		await RenderingServer.frame_post_draw
		if frame < 0: continue
		var image := view.get_texture().get_image()
		image.convert(Image.FORMAT_RGBA8)
		var pixels := image.get_data()
		if frame == 0:
			reference = pixels
			image.save_png("user://brann-frame.png")
		var visible := 0
		var lit := 0
		var changed := 0
		for i in range(0,pixels.size(),4):
			if pixels[i+3] > 200:
				visible += 1
				if pixels[i]+pixels[i+1]+pixels[i+2] > 60: lit += 1
			if absi(pixels[i]-reference[i])+absi(pixels[i+1]-reference[i+1])+absi(pixels[i+2]-reference[i+2]) > 30:
				changed += 1
		if visible < 10000:
			push_error("Character absent")
			quit(1)
			return
		minimum = minf(minimum,float(lit)/visible)
		worst = maxi(worst,changed)
	print("Brann fixed portrait: minimum lit fraction ",minimum,", worst changed pixels ",worst)
	quit(1 if minimum < 0.4 or worst > 1500 else 0)
