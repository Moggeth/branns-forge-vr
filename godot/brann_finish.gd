extends RefCounted
## Runtime finish for the Brann GLB. Call once after add_child(model):
##     preload("res://brann_finish.gd").dress(model)
## Replaces imported BaseMaterial3D surfaces (matched by glTF material name) with
## shared ShaderMaterials, copying the embedded albedo/normal/roughness maps.
## Leaves Hammer meshes, the PresenceIndicator/PresenceGem and anything
## transparent or unknown untouched. Single pass, no extra lights or passes.

const ORGANIC := preload("res://brann_finish.gdshader")
const METAL := preload("res://brann_finish_metal.gdshader")

const SKIP_NODES := ["Hammer", "PresenceIndicator", "PresenceGem", "Rune"]
const SKIP_MATERIALS := ["PresenceGem", "blued_steel", "brass_rivet", "billet_hot"]

# Organic modes: 0 skin, 1 hair, 2 cloth, 3 leather, 4 eye, 5 wet
const SKIN := {"mode": 0, "saturation": 0.91, "value_scale": 0.93, "grade_tint": Color(1.0, 0.99, 0.94),
	"wrap": 0.22, "scatter_color": Color(1.0, 0.36, 0.22), "scatter_strength": 0.20, "shadow_softness": 0.10,
	"rim_color": Color(1.0, 0.55, 0.32), "rim_strength": 0.32, "rim_power": 3.2,
	"spec_strength": 0.83, "f0": 0.034, "roughness_scale": 0.84, "roughness_bias": 0.0, "cavity_darken": 0.45}
const HAIR := {"mode": 1, "saturation": 0.96, "value_scale": 0.92, "grade_tint": Color(1.05, 1.33, 0.86),
	"wrap": 0.16, "scatter_color": Color(0.9, 0.3, 0.1), "scatter_strength": 0.55, "shadow_softness": 0.0,
	"rim_color": Color(1.0, 0.5, 0.22), "rim_strength": 0.45, "rim_power": 2.5,
	"spec_strength": 0.21, "hair_secondary_tint": Color(1.0, 0.45, 0.22), "cavity_darken": 0.6}
const CLOTH := {"mode": 2, "saturation": 1.18, "value_scale": 0.86, "wrap": 0.45,
	"scatter_color": Color(0.55, 0.6, 0.55), "scatter_strength": 0.25, "shadow_softness": 0.0,
	"rim_color": Color(1.0, 0.68, 0.45), "rim_strength": 0.42, "rim_power": 2.2,
	"spec_strength": 0.06, "f0": 0.03, "roughness_scale": 1.0, "roughness_bias": 0.1, "cavity_darken": 0.55}
const LEATHER := {"mode": 3, "saturation": 1.05, "value_scale": 0.92, "grade_tint": Color(1.04, 1.02, 0.92),
	"wrap": 0.22, "scatter_color": Color(0.7, 0.3, 0.12), "scatter_strength": 0.3, "shadow_softness": 0.0,
	"rim_color": Color(1.0, 0.6, 0.35), "rim_strength": 0.2, "rim_power": 3.5,
	"spec_strength": 0.4, "f0": 0.04, "roughness_scale": 0.87, "roughness_bias": 0.0, "cavity_darken": 0.6}
const EYE := {"mode": 4, "saturation": 1.1, "value_scale": 0.92, "wrap": 0.4,
	"scatter_color": Color(0.9, 0.55, 0.45), "scatter_strength": 0.3, "shadow_softness": 0.0,
	"rim_strength": 0.0, "spec_strength": 0.9, "f0": 0.04, "eye_roughness": 0.06, "cavity_darken": 0.0}
const WET := {"mode": 5, "saturation": 1.15, "value_scale": 0.85, "wrap": 0.45,
	"scatter_color": Color(1.0, 0.3, 0.2), "scatter_strength": 0.6, "shadow_softness": 0.5,
	"rim_strength": 0.12, "spec_strength": 0.6, "f0": 0.03, "roughness_scale": 0.65, "cavity_darken": 0.2}

const COPPER := {"mode": 0, "saturation": 0.73, "value_scale": 0.93, "roughness_value": 0.38, "metal_amount": 1.0, "polish": 0.7}
const BRASS := {"mode": 0, "saturation": 0.91, "value_scale": 1.0, "grade_tint": Color(1.0, 0.82, 0.62),
	"roughness_value": 0.36, "metal_amount": 1.0, "polish": 0.7}
const PATINA := {"mode": 0, "roughness_value": 0.6, "metal_amount": 0.55, "polish": 0.5}
const GLASS := {"mode": 1, "albedo_color": Color(0.02, 0.2, 0.11), "depth_color": Color(0.032, 0.115, 0.08),
	"depth_strength": 0.45, "env_strength": 1.3, "window_energy": 5.2}

# glTF material name -> [shader, preset, overrides]
static func _preset(n: String) -> Array:
	match n:
		"Skin", "SmithHandSkin": return [ORGANIC, SKIN, {}]
		"FaceSkin": return [ORGANIC, SKIN, {"portrait_uv": true}]
		"Lips": return [ORGANIC, WET, {"value_scale": 0.4, "scatter_strength": 0.10}]
		"MouthInterior", "Tongue": return [ORGANIC, WET, {"rim_strength": 0.0, "value_scale": 0.75}]
		"Teeth": return [ORGANIC, WET, {"value_scale": 0.56, "saturation": 0.95, "spec_strength": 0.18, "scatter_color": Color(1, 0.75, 0.6)}]
		"DarkCopperHair": return [ORGANIC, HAIR, {}]
		"CopperBrow": return [ORGANIC, HAIR, {"hair_exp_primary": 48.0, "spec_strength": 0.055, "value_scale": 0.55}]
		"ShirtTealWeave", "ShirtHerringboneTwill": return [ORGANIC, CLOTH, {"grade_tint": Color(0.86, 1.0, 0.98), "saturation": 0.85, "value_scale": 1.08}]
		"CuffLinenCream", "RagCream": return [ORGANIC, CLOTH, {"value_scale": 0.82, "grade_tint": Color(1.0, 0.93, 0.82)}]
		"RagTeal", "RagRust", "TrousersDark": return [ORGANIC, CLOTH, {}]
		"BootLeather", "ApronOiledLeather", "ApronPocketLeather", "GoggleBandLeather", \
		"BeltLeatherWorn", "HarnessPadTooled": return [ORGANIC, LEATHER, {}]
		"HornButton": return [ORGANIC, LEATHER, {"spec_strength": 0.6, "roughness_scale": 0.7}]
		"PunchHole": return [ORGANIC, LEATHER, {"spec_strength": 0.0, "rim_strength": 0.0}]
		"Sclera", "ScleraLidShadow": return [ORGANIC, EYE, {"value_scale": 0.85, "scatter_strength": 0.45}]
		"IrisTealBlue", "IrisInnerTeal", "IrisLimbus", "IrisStreak": return [ORGANIC, EYE, {"saturation": 1.08, "value_scale": 0.9}]
		"Pupil": return [ORGANIC, EYE, {}]
		"DarkCopper", "HammeredCopper", "CopperSheet": return [METAL, COPPER, {}]
		"AgedBrass": return [METAL, BRASS, {}]
		"CopperPatinaDark": return [METAL, PATINA, {}]
		"LensGlass": return [METAL, GLASS, {}]
	# Fallback by keyword for renamed / suffixed exports.
	if "Hair" in n or "Brow" in n or "Beard" in n or "Braid" in n: return [ORGANIC, HAIR, {}]
	if "Skin" in n: return [ORGANIC, SKIN, {}]
	if "Leather" in n: return [ORGANIC, LEATHER, {}]
	if "Copper" in n: return [METAL, COPPER, {}]
	if "Brass" in n: return [METAL, BRASS, {}]
	if "Shirt" in n or "Linen" in n or "Rag" in n or "Trouser" in n: return [ORGANIC, CLOTH, {}]
	return []


static func _base_name(n: String) -> String:
	# Strip Blender/Godot duplicate suffixes: "Skin.001", "Skin_001", "Skin 2".
	var re := RegEx.create_from_string("[._ ]\\d+$")
	return re.sub(n, "", true)


static func _skip_node(node: Node, model: Node3D) -> bool:
	var cur := node
	while cur != null and cur != model.get_parent():
		for key in SKIP_NODES:
			if key in String(cur.name): return true
		cur = cur.get_parent()
	return false


static func _build(src: BaseMaterial3D, spec: Array) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = spec[0]
	m.resource_name = src.resource_name + "_BrannFinish"
	m.set_shader_parameter("albedo_color", src.albedo_color)
	if src.albedo_texture != null:
		m.set_shader_parameter("albedo_tex", src.albedo_texture)
		m.set_shader_parameter("has_albedo_tex", true)
	if src.normal_enabled and src.normal_texture != null:
		m.set_shader_parameter("normal_tex", src.normal_texture)
		m.set_shader_parameter("has_normal_tex", true)
		m.set_shader_parameter("normal_strength", src.normal_scale * (0.28 if spec[0] == METAL else 0.55))
	m.set_shader_parameter("roughness_value", src.roughness)
	if spec[0] == ORGANIC and src.roughness_texture != null:
		m.set_shader_parameter("roughness_tex", src.roughness_texture)
		m.set_shader_parameter("has_roughness_tex", true)
		var ch := [Vector4(1, 0, 0, 0), Vector4(0, 1, 0, 0), Vector4(0, 0, 1, 0), Vector4(0, 0, 0, 1), Vector4(0.3333, 0.3333, 0.3333, 0)]
		m.set_shader_parameter("roughness_channel", ch[clampi(src.roughness_texture_channel, 0, 4)])
		m.set_shader_parameter("roughness_scale", src.roughness)  # glTF factor multiplies map
	for preset: Dictionary in [spec[1], spec[2]]:
		for k: String in preset:
			var v: Variant = preset[k]
			if v is Color and k != "albedo_color":
				v = Vector3(v.r, v.g, v.b)  # vec3 source_color uniforms
			m.set_shader_parameter(k, v)
	if spec[0] == ORGANIC and spec[1].has("roughness_scale") and src.roughness_texture != null:
		m.set_shader_parameter("roughness_scale", src.roughness * float(spec[1]["roughness_scale"]))
	return m


static func dress(model: Node3D) -> void:
	if model == null: return
	var cache := {}
	var dressed := 0
	var skipped := PackedStringArray()
	for mi: MeshInstance3D in model.find_children("*", "MeshInstance3D", true, false):
		if mi.mesh == null or _skip_node(mi, model): continue
		for i in mi.mesh.get_surface_count():
			var src := mi.get_active_material(i)
			if not (src is BaseMaterial3D): continue
			var base := src as BaseMaterial3D
			var n := _base_name(base.resource_name)
			if n in SKIP_MATERIALS: continue
			if n == "CornealReflection":
				# keep the painted catchlight but stop it reading as a glowing dot
				if not cache.has(src):
					var g := base.duplicate() as BaseMaterial3D
					g.emission_energy_multiplier *= 0.55
					cache[src] = g
				mi.set_surface_override_material(i, cache[src])
				continue
			if base.transparency != BaseMaterial3D.TRANSPARENCY_DISABLED:
				skipped.append(n)  # alpha surfaces keep their imported material
				continue
			var spec := _preset(n)
			if spec.is_empty():
				skipped.append(n)
				continue
			if not cache.has(src): cache[src] = _build(base, spec)
			mi.set_surface_override_material(i, cache[src])
			dressed += 1
	model.set_meta("brann_finish", {"surfaces": dressed, "materials": cache.size(), "untouched": skipped})
	print("BRANN_FINISH ", dressed, " surfaces, ", cache.size(), " materials; untouched: ", skipped)
