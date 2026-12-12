extends Node3D
## Brann's Forge high mill landmark controller.
## Instantiate this node, add highmill.glb as `model` (anywhere in tree), then call bind(model).
## Spins the overshot wheel, drives water shaders + splash pulse, flickers windows/lanterns.

const WATER_SHADER_PATH := "res://home/highmill_water.gdshader"

@export var wheel_speed := 0.55          ## rad/s; negative-Z spin = X+ (water-loaded) side descends
@export var enable_lights := true        ## two warm shadowless OmniLights at the door lanterns
@export var light_range := 4.5
@export var light_energy := 0.9

var _model: Node3D
var _wheel: Node3D
var _glow_mats: Array[StandardMaterial3D] = []
var _glow_base: Array[float] = []
var _water_mats: Array[ShaderMaterial] = []
var _lights: Array[OmniLight3D] = []
var _splashes: Array[Node3D] = []
var _t := 0.0

func bind(model: Node3D) -> void:
	_model = model
	_wheel = model.find_child("Wheel", true, false) as Node3D
	var shader: Shader = load(WATER_SHADER_PATH) if ResourceLoader.exists(WATER_SHADER_PATH) else null
	var modes := {"HM_WaterFlow": 0, "HM_Pool": 1, "HM_Splash": 2}
	for name in modes:
		var mi := model.find_child(name, true, false) as MeshInstance3D
		if mi == null:
			continue
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if shader:
			var m := ShaderMaterial.new()
			m.shader = shader
			m.set_shader_parameter("mode", modes[name])
			if modes[name] == 1:
				m.set_shader_parameter("alpha", 0.88)
			mi.material_override = m
			_water_mats.append(m)
		if modes[name] == 2:
			_splashes.append(mi)
	for mi in model.find_children("*", "MeshInstance3D", true, false):
		_prepare_surfaces(mi as MeshInstance3D)
	if enable_lights:
		var n := 0
		for p in model.find_children("HM_LampPoint_*", "Node3D", true, false):
			if n >= 2:
				break   # third (pier) lantern is emissive only, keeps VR light count low
			var l := OmniLight3D.new()
			l.light_color = Color(1.0, 0.68, 0.36)
			l.omni_range = light_range
			l.light_energy = light_energy
			l.shadow_enabled = false
			(p as Node3D).add_child(l)
			_lights.append(l)
			n += 1
	set_process(true)

func _prepare_surfaces(mi: MeshInstance3D) -> void:
	if mi.mesh == null or String(mi.name) in ["HM_WaterFlow", "HM_Pool", "HM_Splash"]:
		return
	for i in mi.mesh.get_surface_count():
		var mat := mi.mesh.surface_get_material(i) as StandardMaterial3D
		if mat == null:
			continue
		# GLB carries COLOR_0 (authored AO/crevice shading) - make sure it multiplies albedo.
		mat.vertex_color_use_as_albedo = true
		if mat.resource_name.contains("glow"):
			mat.emission_enabled = true
			_glow_mats.append(mat)
			_glow_base.append(maxf(mat.emission_energy_multiplier, 1.0))

func _process(delta: float) -> void:
	if not is_visible_in_tree(): return
	_t += delta
	if is_instance_valid(_wheel):
		_wheel.rotate_object_local(Vector3.FORWARD, wheel_speed * delta)  # = -angle about local +Z axle
	var pulse := 0.5 + 0.5 * sin(_t * 2.3) * sin(_t * 0.7 + 1.0)
	for m in _water_mats:
		m.set_shader_parameter("splash_pulse", pulse)
	for s in _splashes:
		s.scale = Vector3(1.0, 0.92 + 0.12 * pulse, 1.0)
	var flick := 0.9 + 0.06 * sin(_t * 7.3) + 0.04 * sin(_t * 13.1 + 0.5)
	for i in _glow_mats.size():
		_glow_mats[i].emission_energy_multiplier = _glow_base[i] * flick
	for l in _lights:
		l.light_energy = light_energy * flick
