extends RefCounted
## Brann's Forge home (forge_yard) lighting & art direction.
## apply(): call EVERY FRAME while zone == "forge_yard", after weather_lab.tick() has written its
##   generic values (it overwrites them all; nothing here accumulates, so it is idempotent).
## release(): call ONCE when leaving forge_yard; restores the Environment/Sun/Sky fields this
##   script owns that the generic tick does NOT rewrite (ambient source, grade, fog height ...).
## dress(root): call ONCE when the yard is built (after workshop_scene.build). Adds shadowless
##   accent omnis under the roof + the far-plane cloud dome. Both are children of root, so they are
##   freed with the zone. No shadow casters are added.
## Mobile forward, VR-safe: no glow/SSAO/SSR/SSIL/volumetric fog, no screen reads, no exposure animation.

const CLOUD_SHADER := preload("res://home/sky_clouds.gdshader")

static var _air: Node3D
static var _cloud_mat: ShaderMaterial
static var _accents: Array = []          # [OmniLight3D, day_energy, night_energy]
static var _baseline: Dictionary = {}

# --- palette ------------------------------------------------------------------------------
const SKY_TOP_DAY := Color("2f7fd0")      # luminous alpine blue
const SKY_HOR_DAY := Color("a9d3ec")
const SKY_TOP_NIGHT := Color("162855")
const SKY_HOR_NIGHT := Color("526b94")    # dusky, readable silhouettes
const SKY_HOR_GOLD := Color("f2b67a")
const SKY_TOP_GOLD := Color("4a78b4")
const SUN_DAY := Color("fff1d6")
const SUN_GOLD := Color("ffbf6e")         # amber honey
const MOON := Color("9fb6e6")
const AMB_DAY := Color("cad7e1")          # healthy blue bounce in shadow
const AMB_NIGHT := Color("94afe5")

static func apply(env: Environment, sun: DirectionalLight3D, sky: ProceduralSkyMaterial, hour: float, weather: String, quality: int = 1) -> void:
	if env == null or sun == null or sky == null: return
	if _baseline.is_empty(): _baseline = _capture(env, sun, sky)
	hour = fposmod(hour, 24.0)
	var day := clampf(sin((hour - 6.0) / 24.0 * TAU) * 2.0, 0.0, 1.0)
	# Golden hours centred on 7.0 and 17.6; the game default (16.0) already leans warm.
	var gold := maxf(clampf(1.0 - absf(hour - 17.6) / 3.2, 0.0, 1.0), clampf(1.0 - absf(hour - 6.8) / 2.0, 0.0, 1.0) * 0.7)
	gold *= clampf(day * 2.5, 0.0, 1.0)
	var night := 1.0 - day
	var cloud := 0.78 if weather == "rain" else (0.5 if weather == "snow" else 0.0)
	var clear := 1.0 - cloud
	# --- sky (ProceduralSkyMaterial contract kept) -----------------------------------------
	var top := SKY_TOP_NIGHT.lerp(SKY_TOP_DAY, day).lerp(SKY_TOP_GOLD, gold * 0.45)
	var hor := SKY_HOR_NIGHT.lerp(SKY_HOR_DAY, day).lerp(SKY_HOR_GOLD, gold * 0.85 * clear)
	var grey := Color("8f9aa6") if weather == "rain" else Color("c4ccd6")
	top = top.lerp(grey * lerpf(0.25, 0.85, day), cloud * 0.6)
	hor = hor.lerp(grey * lerpf(0.3, 1.0, day), cloud * 0.55)
	sky.sky_top_color = top
	sky.sky_horizon_color = hor
	sky.sky_curve = 0.12
	sky.ground_horizon_color = hor
	sky.ground_bottom_color = Color("2c3524").lerp(Color("6d7d55"), day)
	sky.sun_angle_max = lerpf(30.0, 12.0, clear)
	sky.sky_energy_multiplier = lerpf(0.76, 1.0, day)
	# --- sun / moon ----------------------------------------------------------------------
	var elev := lerpf(34.0, 55.0, day) - gold * 23.0           # long raking honey shafts at sunset
	elev = maxf(elev, 8.0)
	var az := -42.0 + (hour - 12.0) * 5.0   # continuous; only wraps at midnight under dim moonlight
	sun.rotation_degrees = Vector3(-elev, az, 0.0)
	sun.light_color = MOON.lerp(SUN_DAY, day).lerp(SUN_GOLD, gold).lerp(Color("cfd8e2"), cloud * 0.6)
	sun.light_energy = (lerpf(0.43, 1.32, day) + gold * 0.12) * (1.0 - cloud * 0.5)
	sun.shadow_enabled = true
	sun.shadow_opacity = lerpf(0.7, 0.9, day * clear)
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL if quality <= 0 else DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	sun.directional_shadow_max_distance = [30.0, 44.0, 56.0][clampi(quality, 0, 2)]
	sun.directional_shadow_fade_start = 0.75
	sun.directional_shadow_blend_splits = quality > 0
	sun.light_angular_distance = lerpf(0.5, 2.0, cloud)
	sun.shadow_normal_bias = 1.1
	# --- ambient: sky-derived with blue floor (faces under the roof keep detail) ------------
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_color = AMB_NIGHT.lerp(AMB_DAY, day).lerp(Color("b8c2cc"), cloud * 0.4)
	env.ambient_light_sky_contribution = lerpf(0.35, 0.55, day)
	env.ambient_light_energy = lerpf(0.63, 0.82, day) + cloud * 0.1   # night floor = dusky visibility
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	# --- fog: layered near/far aerial perspective ----------------------------------------
	env.fog_enabled = true
	env.fog_mode = Environment.FOG_MODE_EXPONENTIAL
	env.fog_light_color = hor.lerp(Color("c9d8e6"), day * clear * 0.35)
	env.fog_light_energy = lerpf(0.6, 1.0, day)
	env.fog_density = (0.0026 + cloud * 0.006 + night * 0.0012)
	env.fog_height = lerpf(-2.0, -6.0, day * clear)             # keep yard crisp, valley misty
	env.fog_height_density = 0.012 + cloud * 0.03
	env.fog_aerial_perspective = lerpf(0.35, 0.62, day)
	env.fog_sky_affect = 0.25
	env.fog_sun_scatter = (0.18 + gold * 0.32) * clear
	# --- cheap grade (tonemap-pass only) --------------------------------------------------
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.tonemap_exposure = lerpf(1.42, 1.13, day)
	env.tonemap_white = lerpf(4.0, 5.5, day)                    # no white washout on ivory/stone
	env.glow_enabled = false
	env.adjustment_enabled = true
	env.adjustment_brightness = lerpf(1.08, 1.04, day * clear)
	env.adjustment_contrast = lerpf(1.01, 1.045, day) - cloud * 0.04
	env.adjustment_saturation = lerpf(0.93, 1.06, day) - cloud * 0.14 + gold * 0.04
	if is_instance_valid(_air):
		_air.dusk = night
		_air.shaft_material.set_shader_parameter("density", day * clear * 0.32)
		_air.wind_strength = 0.85 + cloud
	# --- dressing ------------------------------------------------------------------------
	for entry in _accents:
		var l: OmniLight3D = entry[0]
		if is_instance_valid(l):
			l.light_energy = lerpf(entry[2], entry[1], day) * (1.0 + cloud * 0.2)
	if _cloud_mat != null:
		var sdir := sun.global_transform.basis.z if sun.is_inside_tree() else Basis.from_euler(sun.rotation).z
		_cloud_mat.set_shader_parameter("sun_dir", sdir.normalized())
		_cloud_mat.set_shader_parameter("lit_color", Color("8c9bbd").lerp(Color("fff7ea"), day).lerp(Color("ffd9a6"), gold * 0.8).lerp(Color("c9cfd6"), cloud * 0.6))
		_cloud_mat.set_shader_parameter("shade_color", Color("2a3654").lerp(Color("a7bcd8"), day).lerp(Color("b58aa0"), gold * 0.5).lerp(Color("7d8794"), cloud * 0.6))
		_cloud_mat.set_shader_parameter("rim_color", SUN_GOLD)
		_cloud_mat.set_shader_parameter("glow", gold * clear)
		_cloud_mat.set_shader_parameter("cover", lerpf(0.3, 0.95, cloud))
		_cloud_mat.set_shader_parameter("opacity", lerpf(0.12, 0.9, day))
		_cloud_mat.set_shader_parameter("wind_speed", 0.006 + cloud * 0.006)
		_cloud_mat.set_shader_parameter("octaves", 3 if quality <= 0 else 4)

## Restore the zone-owned fields on exit (call once when leaving forge_yard).
static func release(env: Environment, sun: DirectionalLight3D, sky: ProceduralSkyMaterial) -> void:
	if _baseline.is_empty(): return
	var b := _baseline
	if env != null:
		for k in b.env: env.set(k, b.env[k])
	if sun != null:
		for k in b.sun: sun.set(k, b.sun[k])
	if sky != null:
		for k in b.sky: sky.set(k, b.sky[k])
	_baseline = {}

static func _capture(env: Environment, sun: DirectionalLight3D, sky: ProceduralSkyMaterial) -> Dictionary:
	var out := {"env": {}, "sun": {}, "sky": {}}
	for k in ["tonemap_mode", "ambient_light_source", "ambient_light_sky_contribution", "reflected_light_source", "fog_mode", "fog_light_energy", "fog_height", "fog_height_density", "fog_aerial_perspective", "fog_sky_affect", "fog_sun_scatter", "tonemap_exposure", "tonemap_white", "glow_enabled", "adjustment_enabled", "adjustment_brightness", "adjustment_contrast", "adjustment_saturation"]:
		out.env[k] = env.get(k)
	for k in ["rotation", "shadow_enabled", "shadow_opacity", "directional_shadow_mode", "directional_shadow_max_distance", "directional_shadow_fade_start", "directional_shadow_blend_splits", "light_angular_distance", "shadow_normal_bias"]:
		out.sun[k] = sun.get(k)
	for k in ["sky_curve", "ground_bottom_color", "sun_angle_max", "sky_energy_multiplier"]:
		out.sky[k] = sky.get(k)
	return out

## Accent pools + cloud dome. Positions in yard metres (Brann at 0,0,-4; furnace -3.1,0,-4.7).
static func dress(root: Node3D) -> void:
	if root == null: return
	_accents.clear()
	_air = root.get_node("YardLife")
	var holder := Node3D.new()
	holder.name = "HomeLightDressing"
	root.add_child(holder)
	# name, position, colour, day energy, night energy, range
	var pools := [
		["SunburstPool", Vector3(0,3.25,4.0), Color("ffbb79"), 0.0, 1.37, 5.8],
		["CrownPool", Vector3(0,4.45,0.90), Color("ffb653"), 0.13, 1.52, 5.65],
		["BenchLanternPool", Vector3(2.0, 2.45, -2.55), Color("ffc878"), 0.35, 1.05, 3.2],   # starter bench
		["UpgradeWallPool", Vector3(-6.3, 2.55, -3.5), Color("ffbf70"), 0.3, 0.95, 3.6],     # board + upgrade station
		["DoorwayHoneyPool", Vector3(1.9, 2.6, -5.6), Color("ffb35c"), 0.25, 0.8, 2.8],      # back doors / timber wall
		["EaveSkyBounce", Vector3(-0.8, 3.3, -0.6), Color("a9c8f0"), 0.32, 0.18, 5.0],       # cool fill on faces under the eave
	]
	for p in pools:
		var l := OmniLight3D.new()
		l.name = p[0]
		l.position = p[1]
		l.light_color = p[2]
		l.light_energy = p[3]
		l.omni_range = p[5]
		l.omni_attenuation = 1.4
		l.light_specular = 0.25          # no false white highlights
		l.shadow_enabled = false
		l.distance_fade_enabled = true
		l.distance_fade_begin = 22.0
		l.distance_fade_length = 6.0
		holder.add_child(l)
		_accents.append([l, p[3], p[4]])
	# Cloud dome: a unit sphere whose shader projects it to the far plane.
	var sphere := SphereMesh.new()
	sphere.radius = 1.0; sphere.height = 2.0; sphere.radial_segments = 48; sphere.rings = 24
	_cloud_mat = ShaderMaterial.new()
	_cloud_mat.shader = CLOUD_SHADER
	_cloud_mat.render_priority = -100
	var dome := MeshInstance3D.new()
	dome.name = "HomeSkyClouds"
	dome.mesh = sphere
	dome.material_override = _cloud_mat
	dome.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	dome.custom_aabb = AABB(Vector3(-1e5, -1e5, -1e5), Vector3(2e5, 2e5, 2e5))   # never frustum-culled
	dome.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	holder.add_child(dome)
