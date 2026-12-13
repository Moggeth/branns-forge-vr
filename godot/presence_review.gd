extends "res://presence_checks.gd"
## Side-on, fixed-rate review of the actual rig against a world-locked grid.
var view := SubViewport.new()
var lens := Camera3D.new()
var output := "res://../outputs/presence/"

func stage():
	view.size = Vector2i(896,608)
	view.msaa_3d = Viewport.MSAA_4X
	view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(view)
	lens.environment = Environment.new()
	lens.environment.background_mode = Environment.BG_COLOR
	lens.environment.background_color = Color("192535")
	lens.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	lens.environment.ambient_light_color = Color("c2d8ff")
	lens.environment.ambient_light_energy = 0.49
	lens.fov = 34.0
	view.add_child(lens)
	lens.current = true
	for key in [true,false]:
		var light := DirectionalLight3D.new()
		view.add_child(light)
		light.light_color = Color("ffe0bb") if key else Color("97d4ff")
		light.light_energy = 1.35 if key else 0.9
		light.shadow_enabled = key
		light.directional_shadow_max_distance = 12.0
		light.shadow_bias = 0.012
		light.rotation_degrees = Vector3(-48,-46,0) if key else Vector3(-22,137,0)
	var grid := MeshInstance3D.new()
	grid.mesh = PlaneMesh.new()
	grid.mesh.size = Vector2(70,70)
	var mat := ShaderMaterial.new()
	mat.shader = Shader.new()
	mat.shader.code = """
shader_type spatial;
varying vec2 uv;
void vertex(){ uv = VERTEX.xz; }
void fragment(){
	vec2 line = abs(fract(uv * 4.0 + 0.5)-0.5) / max(fwidth(uv * 4.0), vec2(0.001));
	float small = 1.0-smoothstep(0.15,1.05,min(line.x,line.y));
	float metre = 1.0-smoothstep(0.55,1.65,abs(fract(uv.y+0.5)-0.5)/max(fwidth(uv.y),0.001));
	float fade = 1.0-smoothstep(0.0,9.0,abs(uv.x));
	ALBEDO = mix(vec3(0.035,0.057,0.085),vec3(0.11,0.187,0.234),small*fade);
	ALBEDO = mix(ALBEDO,vec3(0.50,0.30,0.10),metre*fade);
	ROUGHNESS = 0.92;
}"""
	grid.material_override = mat
	view.add_child(grid)
	grid.rotation.x = -0.07
	floor_body.basis = grid.basis
	floor_body.position = -grid.basis.y * 0.1

func run():
	setup()
	stage()
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(output))
	var worker := Node3D.new()
	root.add_child(worker)
	var model := preload("res://assets/worldbuilder/worker.glb").instantiate()
	worker.add_child(model)
	model.rotation.y=PI
	var player:=model.find_child("AnimationPlayer",true,false) as AnimationPlayer
	worker.set_meta("animator",player)
	var motion=preload("res://presence/worker_motion.gd")
	motion.bind(worker,model,1)
	game.trail=preload("res://presence/contact_runtime.gd").new()
	game.add_child(game.trail)
	game.trail.setup(game)
	game.trail.silent=true
	game.trail.set_process(false)
	var globe_step := 0.0
	var fx=game.trail.fx
	await physics_frame
	await physics_frame
	var quick := "--stills" in OS.get_cmdline_user_args()
	var collected:=false
	for frame in range(-5,144):
		var mode: String = "Worker_Walk" if frame<68 or frame>=117 else "Worker_Chop"
		if str(player.current_animation)!=mode: player.play(mode)
		worker.set_meta("clip",mode)
		if frame==117:
			var log_node:=preload("res://assets/tree_cutting/log_y.glb").instantiate()
			worker.add_child(log_node)
			log_node.name="CarryLog"
		for j in 4:
			var t:=float(frame*4+j)/96.0
			if frame>=0 and mode=="Worker_Walk": globe_step-=1.24/96.0
			var path:=floor_body.basis*Vector3(0,0,globe_step)
			worker.position=path+Vector3(-0.55,0,-0.14)
			worker.set_meta("work_progress",t-68.0/24.0)
			game.rig.position=path+Vector3(0.46,0,0)
			game.camera.position.y=1.61-0.49*smoothstep(2.9,3.8,t)*(1.0-smoothstep(4.0,4.8,t))
			game.camera.rotation.y=-0.44*smoothstep(2.7,3.35,t)*(1.0-smoothstep(4.4,4.8,t))
			game.camera.rotation.x=-0.62*smoothstep(2.95,3.8,t)*(1.0-smoothstep(4.1,4.8,t))
			motion.update(worker,game,1.0/96.0)
			actor._process(1.0/96.0)
			if not collected and frame>=91:
				collected=true
				game.trail.contact("gather","crystal",game.rig.position+Vector3(-0.31,0.28,-0.21),Vector3.UP,0.8)
			fx.tick(1.0/96.0)
		var focus:=game.rig.position+Vector3(-0.48,0.84,0)
		lens.position=focus+Vector3(1.79,0.47,-3.04)
		lens.look_at(focus)
		if quick and frame>=0 and frame not in [1,38,77,95,132]: continue
		await process_frame
		await RenderingServer.frame_post_draw
		if frame<0: continue
		if view.get_texture().get_image().save_png(output+"motion-%03d.png"%frame)!=OK:
			quit(2)
			return
	print("PRESENCE_REVIEW_SAVED")
	quit()
