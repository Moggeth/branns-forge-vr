## Furnace FX companion (Godot 4.7, Mobile renderer, VR safe).
## Direct child Node3D of the imported furnace.glb instance. GLB stays unmodified: all changes are
## surface override materials created once in _ready(). _process() only writes floats (no allocations).
## - Flame: vertex heat distortion + graded additive colour (forge_flame.gdshader)
## - Coals / runes: warm emission tamed below white clip, independent organic flicker
## - One OmniLight (light budget 1), rising soft round cinders
extends Node3D

const FLAME_SHADER := preload("res://assets/smithy/smithy/forge_flame.gdshader")

@export var base_energy := 1.8
@export var light_range := 4.5
@export var spark_amount := 20
@export var rune_energy := 1.4    # imported was 7.0 -> clipped white
@export var ember_energy := 2.2   # imported was 9.0
@export var coal_energy := 1.2    # imported was 4.0

var _light: OmniLight3D
var _flame_mat: ShaderMaterial
var _rune_mat: StandardMaterial3D
var _ember_mat: StandardMaterial3D
var _coal_mat: StandardMaterial3D
var _t := 0.0
var _noise := FastNoiseLite.new()

func _ready() -> void:
	position = Vector3(0, 1.15, 0.45)  # fire mouth centre, furnace local space
	_light = OmniLight3D.new()
	_light.light_color = Color(1.0, 0.52, 0.2)
	_light.omni_range = light_range
	_light.omni_attenuation = 1.6
	_light.shadow_enabled = false
	_light.position = Vector3(0, 0.05, 0.35)
	add_child(_light)
	_noise.frequency = 1.0
	_noise.seed = 7
	_flame_mat = ShaderMaterial.new()
	_flame_mat.shader = FLAME_SHADER
	_retarget(get_parent())
	_make_sparks()

func _retarget(n: Node) -> void:
	var mi := n as MeshInstance3D
	if mi and mi.mesh:
		for s in mi.mesh.get_surface_count():
			var m := mi.mesh.surface_get_material(s)
			if m == null: continue
			var nm := m.resource_name
			if nm.begins_with("M_Fire_Luminous"):
				mi.set_surface_override_material(s, _flame_mat)
				mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			elif nm.begins_with("M_Rune_Glow"):
				if _rune_mat == null: _rune_mat = _warm(m, Color(1.0, 0.45, 0.12))
				mi.set_surface_override_material(s, _rune_mat)
			elif nm.begins_with("M_Ember_Core"):
				if _ember_mat == null: _ember_mat = _warm(m, Color(1.0, 0.4, 0.07))
				mi.set_surface_override_material(s, _ember_mat)
			elif nm.begins_with("M_Coal_Embers"):
				if _coal_mat == null: _coal_mat = _warm(m, Color(1.0, 0.32, 0.06))
				mi.set_surface_override_material(s, _coal_mat)
	for c in n.get_children():
		if c != self: _retarget(c)

func _warm(src: Material, tint: Color) -> StandardMaterial3D:
	var d := src.duplicate() as StandardMaterial3D
	if d == null: return null
	d.emission_enabled = true
	d.emission = tint
	d.albedo_color = d.albedo_color * Color(0.8, 0.55, 0.4)  # keep the base from adding white
	return d

func _process(dt: float) -> void:
	if not is_visible_in_tree(): return
	_t += dt
	var n1 := _noise.get_noise_1d(_t * 3.0)
	var n2 := _noise.get_noise_1d(_t * 0.7 + 50.0)
	var f := 0.85 + 0.07 * sin(_t * 7.3) + 0.04 * sin(_t * 13.1 + 1.7) + 0.16 * n1
	_light.light_energy = base_energy * f
	_flame_mat.set_shader_parameter(&"intensity", 0.8 + 0.3 * f)
	if _coal_mat: _coal_mat.emission_energy_multiplier = coal_energy * (0.8 + 0.25 * n2 + 0.1 * f)
	if _ember_mat: _ember_mat.emission_energy_multiplier = ember_energy * (0.75 + 0.3 * f)
	if _rune_mat: _rune_mat.emission_energy_multiplier = rune_energy * (0.8 + 0.2 * sin(_t * 1.9) + 0.15 * n2)

func _make_sparks() -> void:
	var p := GPUParticles3D.new()
	p.amount = spark_amount
	p.lifetime = 2.2
	p.position = Vector3(0, -0.1, 0.0)
	var m := ParticleProcessMaterial.new()
	m.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	m.emission_box_extents = Vector3(0.25, 0.03, 0.1)
	m.direction = Vector3(0, 1, 0.3)
	m.spread = 20.0
	m.initial_velocity_min = 0.3
	m.initial_velocity_max = 0.8
	m.gravity = Vector3(0, 0.3, 0)  # buoyant
	m.damping_min = 0.2
	m.damping_max = 0.5
	m.turbulence_enabled = true
	m.turbulence_noise_strength = 0.6
	m.turbulence_noise_scale = 3.0
	m.scale_min = 0.5
	m.scale_max = 1.0
	var sc := Curve.new()
	sc.add_point(Vector2(0, 1)); sc.add_point(Vector2(1, 0.2))
	var sct := CurveTexture.new(); sct.curve = sc
	m.scale_curve = sct
	var g := Gradient.new()
	g.set_color(0, Color(1.0, 0.7, 0.3, 1))
	g.set_color(1, Color(0.7, 0.12, 0.02, 0))
	g.add_point(0.4, Color(1.0, 0.42, 0.08, 0.85))
	var gt := GradientTexture1D.new(); gt.gradient = g
	m.color_ramp = gt
	p.process_material = m
	# soft round dot instead of a hard square
	var dot := Gradient.new()
	dot.set_color(0, Color(1, 1, 1, 1))
	dot.set_color(1, Color(1, 1, 1, 0))
	var dt2 := GradientTexture2D.new()
	dt2.gradient = dot; dt2.fill = GradientTexture2D.FILL_RADIAL
	dt2.fill_from = Vector2(0.5, 0.5); dt2.fill_to = Vector2(0.5, 0.0)
	dt2.width = 32; dt2.height = 32
	var q := QuadMesh.new(); q.size = Vector2(0.02, 0.02)
	var sm := StandardMaterial3D.new()
	sm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	sm.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	sm.vertex_color_use_as_albedo = true
	sm.albedo_texture = dt2
	sm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	sm.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	sm.disable_receive_shadows = true
	q.material = sm
	p.draw_pass_1 = q
	p.visibility_aabb = AABB(Vector3(-1, -0.3, -0.6), Vector3(2, 2.5, 2))
	add_child(p)
