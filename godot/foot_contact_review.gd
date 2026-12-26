extends "res://foot_contact_checks.gd"
## Side-on, fixed-rate review of the actual rig against a world-locked grid.
var view := SubViewport.new()
var camera := Camera3D.new()
var output := "res://../outputs/footwork/"

func stage():
	view.size = Vector2i(576,388)
	view.msaa_3d = Viewport.MSAA_4X
	view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(view)
	camera.environment = Environment.new()
	camera.environment.background_mode = Environment.BG_COLOR
	camera.environment.background_color = Color("192535")
	camera.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	camera.environment.ambient_light_color = Color("c2d8ff")
	camera.environment.ambient_light_energy = 0.49
	camera.fov = 34.0
	view.add_child(camera)
	camera.current = true
	for key in [true,false]:
		var light := DirectionalLight3D.new()
		view.add_child(light)
		light.light_color = Color("ffe0bb") if key else Color("97d4ff")
		light.light_energy = 1.75 if key else 1.2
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
	grid.rotation.x = -0.13
	floor_body.basis = grid.basis
	floor_body.position = -grid.basis.y * 0.1

func run():
	setup()
	stage()
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(output))
	await physics_frame
	for kind: String in ["mossward","boss","golem","rat","basic_skeleton"]:
		if "--basic-only" in OS.get_cmdline_user_args() and kind != "basic_skeleton": continue
		var r := spawn(kind)
		var h: float = {"mossward":1.35,"boss":2.58,"golem":1.86,"basic_skeleton":1.45,"rat":0.69}[kind]
		var speed: float = {"mossward":0.89,"boss":1.52,"golem":1.12,"basic_skeleton":1.1,"rat":0.92}[kind]
		var at := Vector3.ZERO
		var min_knee := PI
		var max_knee := 0.0
		var wobble := 0.0
		var actor: Node3D = r.actor
		for label in actor.find_children("*","Label3D",true,false): label.hide()
		tick(1.0/96)
		for frame in range(-6,120):
			for sample in 4:
				var t := (frame * 4 + sample) / 96.0
				var yaw := 0.61 * smoothstep(2.16,2.82,t)
				actor.rotation.y = yaw
				if t>0.14 and (t<1.98 or (t>3.06 and t<4.52)):
					at += actor.basis.z * speed/96
				actor.position = floor_body.basis * at
				tick(1.0/96)
			if kind == "basic_skeleton" and frame in range(6,45):
				var parts := preload("res://enemy_motion/basic_skeleton_feet.gd")._pieces(r,"l")
				var bend: float = parts[2].piece.global_basis.y.angle_to(parts[1].piece.global_basis.y)
				min_knee = minf(min_knee,bend)
				max_knee = maxf(max_knee,bend)
				wobble = maxf(wobble,absf(r.joints.body.rotation.y))
			var focus := actor.position + Vector3.UP*h*(0.57 if kind == "basic_skeleton" else 0.30) + actor.basis.z*h*0.07
			camera.position = focus + Vector3(1.72,0.43,0.65)*h*(1.23 if kind == "basic_skeleton" else 1.0)
			camera.look_at(focus)
			await process_frame
			await RenderingServer.frame_post_draw
			if frame < 0: continue
			if view.get_texture().get_image().save_png(output + "%s-%03d.png"%[kind,frame]) != OK:
				push_error("Capture failed")
				quit(2)
				return
		if kind == "basic_skeleton":
			print("Knee range ",max_knee-min_knee,", peak body yaw ",wobble)
			if max_knee-min_knee < 0.1 or wobble < 0.03:
				push_error("Skeleton knee or upper body motion lost")
				quit(1)
				return
		print("CAPTURED ",kind)
		release(r)
	quit()
