extends RefCounted
## Zone air: one bespoke animated light + atmosphere gesture per Adventure zone.
## All motion is GPU-side (shader TIME). No _process, no global state, no colliders.
## Usage: preload("res://zone_craft/zone_air.gd").install(zone_local_node, zone_id)
##        preload("res://zone_craft/zone_air.gd").palette(zone_id) -> Dictionary

# ---------------------------------------------------------------------------
# Shaders (embedded so the module is self-contained). BLENDMODE is replaced.
# ---------------------------------------------------------------------------
const MOTE_CODE := """
shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled, skip_vertex_transform, BLENDMODE;
uniform vec3 dir = vec3(0.0, 1.0, 0.0);
uniform float travel = 0.0;
uniform float period = 6.0;
uniform float duty = 1.0;
uniform float accel = 0.0;
uniform float swirl_r = 0.0;
uniform float swirl_grow = 0.0;
uniform float swirl_w = 0.0;
uniform float swirl_turns = 3.0;
uniform float wobble = 0.0;
uniform float wobble_rate = 1.0;
uniform vec3 roam = vec3(0.0);
uniform float roam_rate = 0.3;
uniform float size = 0.05;
uniform float size_grow = 0.0;
uniform float stretch = 1.0;
uniform float aspect = 1.0;
uniform float spin = 0.0;
uniform float flutter = 0.0;
uniform float fade_in = 0.15;
uniform float fade_out = 0.3;
uniform float pulse = 0.0;
uniform float pulse_rate = 0.4;
uniform float pulse_sharp = 3.0;
uniform float falloff = 2.0;
uniform float core = 0.0;
uniform float intensity = 1.0;
uniform float near_fade = 0.45;
varying float v_fade;
varying vec2 v_c;

void vertex() {
	float ph = UV2.x;
	float cyc = fract(TIME / period + ph);
	float life = cyc / max(duty, 0.001);
	float alive = 1.0 - step(1.0, life);
	float t = clamp(life, 0.0, 1.0);
	float tt = mix(t, t * t, accel);
	vec3 d = normalize(dir);
	vec3 helper = mix(vec3(0.0, 1.0, 0.0), vec3(1.0, 0.0, 0.0), step(0.9, abs(d.y)));
	vec3 a = normalize(cross(d, helper));
	vec3 b = cross(d, a);
	vec3 p = VERTEX + d * travel * tt;
	float ang = TIME * swirl_w + ph * 6.2831853 * swirl_turns;
	float r = max(swirl_r + swirl_grow * t, 0.0);
	p += (a * cos(ang) + b * sin(ang)) * r;
	float w1 = TIME * wobble_rate + ph * 41.0;
	p += (a * sin(w1) + b * cos(w1 * 0.77 + 1.3)) * wobble;
	float rr = TIME * roam_rate;
	p += vec3(sin(rr + ph * 31.0) + 0.5 * sin(rr * 2.3 + ph * 11.0),
			sin(rr * 0.8 + ph * 17.0),
			cos(rr * 1.1 + ph * 7.0) + 0.5 * cos(rr * 1.9 + ph * 5.0)) * roam * 0.67;
	vec4 vp = MODELVIEW_MATRIX * vec4(p, 1.0);
	vec2 ax = (MODELVIEW_MATRIX * vec4(d, 0.0)).xy;
	float al = length(ax);
	ax = mix(vec2(0.0, 1.0), ax / max(al, 0.0001), smoothstep(0.02, 0.2, al));
	vec2 sd = vec2(ax.y, -ax.x);
	float fl = mix(1.0, 0.2 + 0.8 * abs(cos(TIME * 2.7 + ph * 29.0)), flutter);
	vec2 cc = vec2(UV.x * fl, UV.y);
	float sa = TIME * spin * (0.6 + fract(ph * 13.7)) + ph * 20.0 * step(0.0001, spin);
	cc = vec2(cc.x * cos(sa) - cc.y * sin(sa), cc.x * sin(sa) + cc.y * cos(sa));
	float s = size * UV2.y * max(1.0 + size_grow * t, 0.05);
	vp.xy += sd * cc.x * s + ax * cc.y * s * stretch;
	VERTEX = vp.xyz;
	NORMAL = vec3(0.0, 0.0, 1.0);
	float blink = pow(0.5 + 0.5 * sin(TIME * pulse_rate * 6.2831853 + ph * 53.0), pulse_sharp);
	float fi = smoothstep(0.0, max(fade_in, 0.001), t);
	float fo = 1.0 - smoothstep(1.0 - max(fade_out, 0.001), 1.0, t);
	v_fade = alive * fi * fo * mix(1.0, blink, pulse) * smoothstep(near_fade, near_fade * 2.5, -vp.z);
	v_c = UV;
}

void fragment() {
	float r = length(vec2(v_c.x * aspect, v_c.y));
	float a = pow(clamp(1.0 - r, 0.0, 1.0), falloff);
	ALBEDO = COLOR.rgb * intensity * (1.0 + core * exp(-r * r * 12.0));
	ALPHA = clamp(a * COLOR.a * v_fade, 0.0, 1.0);
}
"""

const RIBBON_CODE := """
shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled, BLENDMODE;
uniform vec2 freq = vec2(6.0, 2.0);
uniform vec2 scroll = vec2(0.0, -1.0);
uniform float contrast = 1.4;
uniform float base = 0.35;
uniform float intensity = 1.0;
uniform float edge = 0.3;
uniform float sway = 0.0;
uniform float sway_rate = 1.0;
uniform float near_fade = 0.6;
uniform vec3 highlight = vec3(1.0);
uniform float highlight_amt = 0.0;
varying float v_near;

float hash(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}
float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x),
			mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}
void vertex() {
	VERTEX += NORMAL * sin(TIME * sway_rate + VERTEX.x * 0.6 + VERTEX.z * 0.45 + UV.y * 2.5) * sway;
	vec4 vp = MODELVIEW_MATRIX * vec4(VERTEX, 1.0);
	v_near = smoothstep(near_fade, near_fade * 2.5, -vp.z);
}
void fragment() {
	float tm = mod(TIME, 900.0);
	vec2 q = UV * freq;
	float n = vnoise(q + scroll * tm) * 0.62 + vnoise(q * 2.13 + scroll * tm * 1.6 + vec2(3.7, 1.9)) * 0.38;
	n = clamp((n - 0.5) * contrast + 0.5, 0.0, 1.0);
	float e = smoothstep(0.0, edge, UV.x) * smoothstep(0.0, edge, 1.0 - UV.x);
	float m = mix(base, 1.0, n);
	ALBEDO = COLOR.rgb * intensity * (0.8 + 0.4 * n) + highlight * highlight_amt * smoothstep(0.7, 1.0, n);
	ALPHA = clamp(COLOR.a * e * m * v_near, 0.0, 1.0);
}
"""

# Mushroom glade waterfall lip: the backdrop pour point (zone-local). Tune here.
const FALL_X := 3.0
const FALL_Z := -11.85
const FALL_TOP := 3.4

# ---------------------------------------------------------------------------
# Batched geometry helpers (local only).
# ---------------------------------------------------------------------------
class Motes:
	var v := PackedVector3Array()
	var uv := PackedVector2Array()
	var uv2 := PackedVector2Array()
	var col := PackedColorArray()
	var nrm := PackedVector3Array()
	var idx := PackedInt32Array()
	var lo := Vector3(INF, INF, INF)
	var hi := Vector3(-INF, -INF, -INF)

	func add(pos: Vector3, phase: float, scale: float, c: Color) -> void:
		var base: int = v.size()
		var lc: Color = c.srgb_to_linear()
		lc.a = c.a
		var corners: Array[Vector2] = [Vector2(-1, -1), Vector2(1, -1), Vector2(1, 1), Vector2(-1, 1)]
		for k in range(4):
			v.append(pos)
			uv.append(corners[k])
			uv2.append(Vector2(phase, scale))
			col.append(lc)
			nrm.append(Vector3(0, 0, 1))
		idx.append_array(PackedInt32Array([base, base + 2, base + 1, base, base + 3, base + 2]))
		lo = Vector3(minf(lo.x, pos.x), minf(lo.y, pos.y), minf(lo.z, pos.z))
		hi = Vector3(maxf(hi.x, pos.x), maxf(hi.y, pos.y), maxf(hi.z, pos.z))

	func mesh(travel: Vector3, margin: float) -> ArrayMesh:
		var arr: Array = []
		arr.resize(Mesh.ARRAY_MAX)
		arr[Mesh.ARRAY_VERTEX] = v
		arr[Mesh.ARRAY_NORMAL] = nrm
		arr[Mesh.ARRAY_COLOR] = col
		arr[Mesh.ARRAY_TEX_UV] = uv
		arr[Mesh.ARRAY_TEX_UV2] = uv2
		arr[Mesh.ARRAY_INDEX] = idx
		var m := ArrayMesh.new()
		m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
		var box := AABB(lo, hi - lo)
		box = box.merge(AABB(lo + travel, hi - lo))
		m.custom_aabb = box.grow(margin)
		return m


class Ribbons:
	var v := PackedVector3Array()
	var uv := PackedVector2Array()
	var col := PackedColorArray()
	var nrm := PackedVector3Array()
	var idx := PackedInt32Array()
	var lo := Vector3(INF, INF, INF)
	var hi := Vector3(-INF, -INF, -INF)

	func strip(points: PackedVector3Array, halfw: PackedVector3Array, cols: PackedColorArray, vscale: float) -> void:
		var n: int = points.size()
		var base: int = v.size()
		for i in range(n):
			var tang: Vector3
			if i < n - 1:
				tang = points[i + 1] - points[i]
			else:
				tang = points[i] - points[i - 1]
			var nn: Vector3 = halfw[i].cross(tang).normalized()
			var t: float = float(i) / float(n - 1) * vscale
			var lc: Color = cols[i].srgb_to_linear()
			lc.a = cols[i].a
			for side in range(2):
				var sgn: float = -1.0 + 2.0 * float(side)
				var p: Vector3 = points[i] + halfw[i] * sgn
				v.append(p)
				uv.append(Vector2(float(side), t))
				col.append(lc)
				nrm.append(nn)
				lo = Vector3(minf(lo.x, p.x), minf(lo.y, p.y), minf(lo.z, p.z))
				hi = Vector3(maxf(hi.x, p.x), maxf(hi.y, p.y), maxf(hi.z, p.z))
			if i > 0:
				var a: int = base + (i - 1) * 2
				idx.append_array(PackedInt32Array([a, a + 1, a + 3, a, a + 3, a + 2]))

	# A straight soft band from a to b with a sine alpha envelope and optional waviness.
	func band(a: Vector3, b: Vector3, hw: Vector3, segs: int, c: Color, peak: float, wave: Vector3, waves: float, vscale: float) -> void:
		var pts := PackedVector3Array()
		var hws := PackedVector3Array()
		var cs := PackedColorArray()
		for i in range(segs + 1):
			var t: float = float(i) / float(segs)
			pts.append(a.lerp(b, t) + wave * sin(t * PI * waves))
			hws.append(hw * (0.75 + 0.25 * sin(t * PI)))
			cs.append(Color(c.r, c.g, c.b, c.a * peak * pow(sin(t * PI), 0.7)))
		strip(pts, hws, cs, vscale)

	func mesh(margin: float) -> ArrayMesh:
		var arr: Array = []
		arr.resize(Mesh.ARRAY_MAX)
		arr[Mesh.ARRAY_VERTEX] = v
		arr[Mesh.ARRAY_NORMAL] = nrm
		arr[Mesh.ARRAY_COLOR] = col
		arr[Mesh.ARRAY_TEX_UV] = uv
		arr[Mesh.ARRAY_INDEX] = idx
		var m := ArrayMesh.new()
		m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
		m.custom_aabb = AABB(lo, hi - lo).grow(margin)
		return m


# Only two programs and two blend modes are used across all zones.
static var _programs := {}

static func _shader(code: String, blend: String) -> Shader:
	var key := ("motes/" if code == MOTE_CODE else "ribbon/") + blend
	if _programs.has(key): return _programs[key]
	var s := Shader.new()
	s.code = code.replace("BLENDMODE", blend)
	_programs[key] = s
	return s


static func _mat(sh: Shader, params: Dictionary) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = sh
	for k in params.keys():
		m.set_shader_parameter(StringName(str(k)), params[k])
	return m


static func _layer(root: Node3D, layer_name: String, mesh: Mesh, mat: Material) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.name = layer_name
	mi.set_meta("weather_ignore", true)
	mi.mesh = mesh
	mi.material_override = mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	root.add_child(mi)
	return mi


static func _light(root: Node3D, pos: Vector3, hex: String, energy: float, light_range: float) -> void:
	var l := OmniLight3D.new()
	l.name = "AirLight"
	l.position = pos
	l.light_color = Color(hex)
	l.light_energy = energy
	l.light_specular = 0.25
	l.omni_range = light_range
	l.omni_attenuation = 1.4
	l.shadow_enabled = false
	root.add_child(l)


static func _c(hex: String, a: float) -> Color:
	var c := Color(hex)
	c.a = a
	return c


static func _rng(id: String) -> RandomNumberGenerator:
	var r := RandomNumberGenerator.new()
	r.seed = hash("zone_air_" + id)
	return r


static func _box(rng: RandomNumberGenerator, lo: Vector3, hi: Vector3) -> Vector3:
	return Vector3(rng.randf_range(lo.x, hi.x), rng.randf_range(lo.y, hi.y), rng.randf_range(lo.z, hi.z))


static func _disc(rng: RandomNumberGenerator, center: Vector3, radius: float) -> Vector3:
	var a: float = rng.randf() * TAU
	var r: float = sqrt(rng.randf()) * radius
	return center + Vector3(cos(a) * r, 0.0, sin(a) * r)


static func _pick(rng: RandomNumberGenerator, cols: Array[Color]) -> Color:
	return cols[rng.randi_range(0, cols.size() - 1)]


# ---------------------------------------------------------------------------
# Public interface
# ---------------------------------------------------------------------------
static func install(p: Node3D, id: String) -> void:
	var root := Node3D.new()
	root.name = "ZoneAir"
	p.add_child(root)
	match id:
		"forge_yard": _forge_yard(root)
		"sandstone_quarry": _quarry(root)
		"enchanted_kitchen": _kitchen(root)
		"pinewood_ruins": _pinewood(root)
		"mushroom_glade": _mushroom(root)
		"crystal_hollow": _crystal(root)
		"sky_garden": _sky(root)
		"ember_foundry": _foundry(root)
		"orchard_highlands": _orchard(root)
		"gloamfen": _gloamfen(root)
		"starfall_ridge": _starfall(root)
		"cloudbreak_keep": _keep(root)


static func palette(id: String) -> Dictionary:
	match id:
		"sandstone_quarry":
			# Sun-baked noon: warm dust haze, ochre bounce light.
			return {"ambient_color":"e6cfae","ambient_energy":0.42,"sun_color":"ffd9a0","sun_energy":1.2,
				"sky_top":"4f86c9","sky_horizon":"efc996","fog_color":"e1c39b","fog_density":0.0035}
		"pinewood_ruins":
			# Cool resinous forest: green-grey haze under a pale cathedral sky.
			return {"ambient_color":"b0c4aa","ambient_energy":0.34,"sun_color":"ffe2a8","sun_energy":0.9,
				"sky_top":"4c7aa8","sky_horizon":"a8c3b2","fog_color":"9cb39f","fog_density":0.004}
		"mushroom_glade":
			# Enchanted dusk: violet-rose horizon, teal shade for the luminous fungi.
			return {"ambient_color":"8da4b6","ambient_energy":0.3,"sun_color":"f2d2b0","sun_energy":0.7,
				"sky_top":"334a7a","sky_horizon":"c49bb5","fog_color":"7e8da2","fog_density":0.006}
		"sky_garden":
			# High clear air: bright, cool and open, almost no haze.
			return {"ambient_color":"d2e2ea","ambient_energy":0.45,"sun_color":"fff2d6","sun_energy":1.15,
				"sky_top":"3d86d8","sky_horizon":"cfe6f3","fog_color":"c6dcea","fog_density":0.0015}
	return {}


# ---------------------------------------------------------------------------
# Forge Yard: "Oath spirals" - two slow rising helices of rose-gold motes
# flanking the guild hall door, and rune-glints breathing on the front step.
# ---------------------------------------------------------------------------
static func _forge_yard(root: Node3D) -> void:
	var rng := _rng("forge_yard")
	var sh := _shader(MOTE_CODE, "blend_add")
	var spiral := Motes.new()
	var warm: Array[Color] = [_c("ffd38a", 0.9), _c("ffb27a", 0.85), _c("ffe7b8", 0.8)]
	for k in range(2):
		var side: float = -1.0 + 2.0 * float(k)
		for i in range(26):
			var ph: float = float(i) / 26.0 + float(k) * 0.019
			var pos := Vector3(side * 2.3 + rng.randf_range(-0.05, 0.05), 0.28, 0.25 + rng.randf_range(-0.05, 0.05))
			spiral.add(pos, ph, rng.randf_range(0.7, 1.25), _pick(rng, warm))
	_layer(root, "OathSpirals", spiral.mesh(Vector3(0, 3.0, 0), 0.8), _mat(sh, {
		"dir": Vector3.UP, "travel": 3.0, "period": 11.0, "swirl_r": 0.32, "swirl_grow": -0.2,
		"swirl_w": 0.55, "swirl_turns": 2.5, "size": 0.034, "core": 1.6, "intensity": 1.25,
		"fade_in": 0.12, "fade_out": 0.45, "pulse": 0.35, "pulse_rate": 0.8, "pulse_sharp": 2.0}))
	var sill := Motes.new()
	var rune: Array[Color] = [_c("ffe6a8", 0.85), _c("ffd08a", 0.8), _c("bfe3ff", 0.7)]
	for i in range(44):
		var x: float = rng.randf_range(-3.7, 3.7)
		var z: float = 0.05 + rng.randf_range(0.0, 1.7) * (1.0 - 0.35 * absf(x) / 3.7)
		sill.add(Vector3(x, rng.randf_range(0.12, 0.6), z), rng.randf(), rng.randf_range(0.6, 1.3), _pick(rng, rune))
	_layer(root, "ThresholdGlints", sill.mesh(Vector3.ZERO, 0.6), _mat(sh, {
		"roam": Vector3(0.25, 0.12, 0.25), "roam_rate": 0.25, "size": 0.026, "core": 2.0,
		"fade_in": 0.001, "fade_out": 0.001, "pulse": 0.85, "pulse_rate": 0.22, "pulse_sharp": 5.0,
		"intensity": 1.2, "period": 30.0}))


# ---------------------------------------------------------------------------
# Sandstone Quarry: two turning dust devils, wind-combed sand haze at ankle
# height and mica glints streaming across on the dry wind.
# ---------------------------------------------------------------------------
static func _quarry(root: Node3D) -> void:
	var rng := _rng("sandstone_quarry")
	var sh_mix := _shader(MOTE_CODE, "blend_mix")
	var sh_add := _shader(MOTE_CODE, "blend_add")
	var devils := Motes.new()
	var dust: Array[Color] = [_c("d9b184", 0.3), _c("c8955f", 0.26), _c("e8c9a0", 0.24)]
	var bases: Array[Vector3] = [Vector3(9.5, 0.05, -6.5), Vector3(-11.0, 0.05, -3.0)]
	var scales: Array[float] = [1.0, 0.75]
	for b in range(2):
		for i in range(84):
			devils.add(_disc(rng, bases[b], 0.12), float(i) / 84.0 + rng.randf() * 0.004,
				scales[b] * rng.randf_range(0.7, 1.3), _pick(rng, dust))
	_layer(root, "DustDevils", devils.mesh(Vector3(0, 4.8, 0), 3.5), _mat(sh_mix, {
		"dir": Vector3.UP, "travel": 4.8, "period": 4.5, "swirl_r": 0.15, "swirl_grow": 1.3,
		"swirl_w": 2.4, "swirl_turns": 9.0, "wobble": 0.12, "wobble_rate": 1.7, "size": 0.09,
		"size_grow": 1.2, "falloff": 1.5, "fade_in": 0.1, "fade_out": 0.5, "near_fade": 0.8}))
	var glint := Motes.new()
	for i in range(110):
		glint.add(_box(rng, Vector3(-19, 0.4, -11), Vector3(-5, 4.0, 10)), rng.randf(),
			rng.randf_range(0.7, 1.3), _c("fff0c8", 0.9))
	var wind := Vector3(1.0, 0.06, -0.12).normalized()
	_layer(root, "MicaWind", glint.mesh(wind * 24.0, 1.0), _mat(sh_add, {
		"dir": wind, "travel": 24.0, "period": 18.0, "wobble": 0.25, "wobble_rate": 0.8,
		"size": 0.014, "stretch": 1.6, "core": 1.5, "pulse": 0.75, "pulse_rate": 0.9, "pulse_sharp": 6.0,
		"fade_in": 0.15, "fade_out": 0.2, "intensity": 1.3}))
	var haze := Ribbons.new()
	var rows: Array[float] = [-8.0, -2.5, 3.5]
	for r in range(3):
		var z: float = rows[r]
		haze.band(Vector3(-15, 0.18 + 0.05 * float(r), z), Vector3(15, 0.22, z - 2.0), Vector3(0, 0, 1.4),
			14, _c("e3c39a", 0.22), 1.0, Vector3(0, 0.08, 0.7), 2.0, 4.0)
	_layer(root, "SandHaze", haze.mesh(0.5), _mat(_shader(RIBBON_CODE, "blend_mix"), {
		"freq": Vector2(2.0, 5.0), "scroll": Vector2(0.05, -0.35), "contrast": 1.6, "base": 0.1,
		"edge": 0.45, "sway": 0.05, "sway_rate": 0.6}))


# ---------------------------------------------------------------------------
# Enchanted Kitchen: hearth steam curling to the beams, a rising one-turn
# stirring spell of sugar-star glints over the table, warm flour motes.
# ---------------------------------------------------------------------------
static func _kitchen(root: Node3D) -> void:
	var rng := _rng("enchanted_kitchen")
	var sh_mix := _shader(MOTE_CODE, "blend_mix")
	var sh_add := _shader(MOTE_CODE, "blend_add")
	var steam := Motes.new()
	for i in range(28):
		steam.add(_disc(rng, Vector3(0, 1.35, -8.2), 0.35), rng.randf(), rng.randf_range(0.7, 1.3), _c("f7efe2", 0.2))
	_layer(root, "HearthSteam", steam.mesh(Vector3(0, 3.0, 0), 1.6), _mat(sh_mix, {
		"dir": Vector3(0.05, 1.0, 0.12), "travel": 3.0, "period": 6.0, "swirl_r": 0.1, "swirl_grow": 0.5,
		"swirl_w": 0.5, "wobble": 0.15, "wobble_rate": 0.7, "size": 0.16, "size_grow": 2.4,
		"falloff": 1.7, "fade_in": 0.18, "fade_out": 0.6}))
	var spell := Motes.new()
	var sugar: Array[Color] = [_c("ffd98a", 0.95), _c("ffb7d0", 0.85), _c("fff4cf", 0.9)]
	for i in range(48):
		spell.add(Vector3(rng.randf_range(-0.04, 0.04), 2.25, -2.0), float(i) / 48.0, rng.randf_range(0.7, 1.3), _pick(rng, sugar))
	_layer(root, "StirringSpell", spell.mesh(Vector3(0, 0.8, 0), 1.6), _mat(sh_add, {
		"dir": Vector3.UP, "travel": 0.7, "period": 8.0, "swirl_r": 1.25, "swirl_grow": 0.15,
		"swirl_w": 0.4, "swirl_turns": 1.0, "size": 0.028, "core": 2.0, "pulse": 0.5,
		"pulse_rate": 0.6, "pulse_sharp": 3.0, "fade_in": 0.2, "fade_out": 0.35, "intensity": 1.2}))
	var flour := Motes.new()
	for i in range(80):
		flour.add(_box(rng, Vector3(-9, 0.8, -10), Vector3(9, 4.0, 4)), rng.randf(), rng.randf_range(0.6, 1.4), _c("ffe9c4", 0.5))
	_layer(root, "FlourMotes", flour.mesh(Vector3.ZERO, 0.8), _mat(sh_add, {
		"roam": Vector3(0.5, 0.3, 0.5), "roam_rate": 0.18, "size": 0.012, "intensity": 0.6,
		"fade_in": 0.001, "fade_out": 0.001, "pulse": 0.4, "pulse_rate": 0.3, "period": 40.0}))


# ---------------------------------------------------------------------------
# Pinewood Ruins: slanting resin-gold sunbeams (crossed soft planes) with
# pollen sparkling inside them, and cool mist breathing between the stones.
# ---------------------------------------------------------------------------
static func _pinewood(root: Node3D) -> void:
	var rng := _rng("pinewood_ruins")
	var mist := Ribbons.new()
	var rows: Array[float] = [-10.0, -5.0, 0.5, 5.5, 11.0]
	for r in range(5):
		var z: float = rows[r]
		mist.band(Vector3(-16, 0.28, z + 1.0), Vector3(16, 0.34, z - 1.0), Vector3(0, 0, 1.8),
			16, _c("c9d6c6", 0.3), 1.0, Vector3(0, 0.1, 0.9), 3.0, 5.0)
	_layer(root, "GroundMist", mist.mesh(0.5), _mat(_shader(RIBBON_CODE, "blend_mix"), {
		"freq": Vector2(1.6, 6.0), "scroll": Vector2(0.06, 0.05), "contrast": 1.5, "base": 0.1,
		"edge": 0.45, "sway": 0.08, "sway_rate": 0.4, "near_fade": 0.8}))
	var beams := Ribbons.new()
	var sun := Vector3(0.38, -1.0, 0.16).normalized()
	var feet: Array[Vector3] = [Vector3(-8.5, 0, -6.5), Vector3(-3.5, 0, -10.0), Vector3(6.5, 0, -4.5), Vector3(10.5, 0, 2.5)]
	var across := sun.cross(Vector3.UP).normalized()
	var across2 := sun.cross(across).normalized()
	for f in range(4):
		var foot: Vector3 = feet[f]
		var top: Vector3 = foot - sun * 10.0
		var w: float = 0.55 + 0.2 * float(f % 2)
		beams.band(top, foot, across * w, 6, _c("ffe7b0", 0.16), 1.0, Vector3.ZERO, 1.0, 2.0)
		beams.band(top, foot, across2 * w, 6, _c("ffe7b0", 0.16), 1.0, Vector3.ZERO, 1.0, 2.0)
	_layer(root, "Sunbeams", beams.mesh(0.5), _mat(_shader(RIBBON_CODE, "blend_add"), {
		"freq": Vector2(1.5, 3.0), "scroll": Vector2(0.0, 0.05), "contrast": 1.2, "base": 0.5,
		"edge": 0.5, "intensity": 0.9, "near_fade": 1.0}))
	var pollen := Motes.new()
	for i in range(110):
		var pos: Vector3
		if i < 80:
			var t: float = rng.randf_range(0.15, 0.8)
			pos = feet[i % 4] - sun * (10.0 * t) + across * rng.randf_range(-0.5, 0.5) + across2 * rng.randf_range(-0.5, 0.5)
		else:
			pos = _box(rng, Vector3(-12, 0.6, -11), Vector3(12, 3.5, 9))
		pollen.add(pos, rng.randf(), rng.randf_range(0.6, 1.3), _c("fff0c0", 0.8))
	_layer(root, "BeamPollen", pollen.mesh(Vector3(0, -1.5, 0), 0.8), _mat(_shader(MOTE_CODE, "blend_add"), {
		"dir": Vector3.DOWN, "travel": 1.5, "period": 22.0, "roam": Vector3(0.35, 0.2, 0.35),
		"roam_rate": 0.2, "size": 0.016, "core": 1.5, "pulse": 0.45, "pulse_rate": 0.5,
		"fade_in": 0.2, "fade_out": 0.3, "intensity": 1.1}))


# ---------------------------------------------------------------------------
# Mushroom Glade: a graceful pour from the backdrop lip - layered streaming
# sheets, beaded drops, a soft spray bloom at the pool - plus drifting
# bioluminescent spores. One teal pool light.
# ---------------------------------------------------------------------------
static func _mushroom(root: Node3D) -> void:
	var rng := _rng("mushroom_glade")
	var sheet := Ribbons.new()
	for layer in range(2):
		var pts := PackedVector3Array()
		var hws := PackedVector3Array()
		var cs := PackedColorArray()
		var lf: float = float(layer)
		var n: int = 16
		for i in range(n + 1):
			var t: float = float(i) / float(n)
			var y: float = FALL_TOP * (1.0 - t) + 0.04 * t
			var z: float = FALL_Z - 0.2 + (0.38 + 0.08 * lf) * sqrt(t) * (1.0 - 0.25 * t) + 0.05 * lf
			var x: float = FALL_X + 0.07 * sin(t * 3.0 + lf) + 0.1 * lf
			pts.append(Vector3(x, y, z))
			hws.append(Vector3((0.5 - 0.17 * lf) + 0.24 * t, 0, 0))
			var a: float = (0.72 - 0.25 * lf) * smoothstep(0.0, 0.07, t) * (1.0 - 0.45 * smoothstep(0.75, 1.0, t))
			cs.append(_c("dff6f2", a).lerp(_c("eefbff", a), t))
		sheet.strip(pts, hws, cs, 3.0 + lf)
	_layer(root, "FallSheet", sheet.mesh(0.3), _mat(_shader(RIBBON_CODE, "blend_mix"), {
		"freq": Vector2(14.0, 3.0), "scroll": Vector2(0.0, -2.6), "contrast": 1.8, "base": 0.15,
		"edge": 0.22, "highlight": Vector3(1, 1, 1), "highlight_amt": 0.35, "intensity": 1.0,
		"near_fade": 0.4}))
	var drops := Motes.new()
	for i in range(54):
		drops.add(Vector3(FALL_X + rng.randf_range(-0.5, 0.55), FALL_TOP - 0.08, FALL_Z + 0.05 + rng.randf_range(0.0, 0.12)),
			rng.randf(), rng.randf_range(0.7, 1.3), _c("e8fffb", 0.75))
	var fall_dir := Vector3(0, -1.0, 0.11).normalized()
	_layer(root, "FallDrops", drops.mesh(fall_dir * FALL_TOP, 0.5), _mat(_shader(MOTE_CODE, "blend_add"), {
		"dir": fall_dir, "travel": FALL_TOP, "period": 1.4, "accel": 1.0, "stretch": 4.0,
		"size": 0.017, "core": 1.2, "intensity": 0.65, "fade_in": 0.05, "fade_out": 0.15, "wobble": 0.02}))
	var spray := Motes.new()
	for i in range(34):
		spray.add(Vector3(FALL_X + rng.randf_range(-0.7, 0.7), 0.1, FALL_Z + 0.4 + rng.randf_range(-0.1, 0.25)),
			rng.randf(), rng.randf_range(0.7, 1.3), _c("e6f6f2", 0.22))
	_layer(root, "PoolSpray", spray.mesh(Vector3(0, 1.4, 0), 1.6), _mat(_shader(MOTE_CODE, "blend_mix"), {
		"dir": Vector3(0, 1.0, 0.25), "travel": 1.3, "period": 4.5, "swirl_r": 0.1, "swirl_grow": 0.5,
		"swirl_w": 0.4, "size": 0.22, "size_grow": 2.2, "falloff": 1.6, "fade_in": 0.15, "fade_out": 0.65}))
	var spores := Motes.new()
	var glow: Array[Color] = [_c("8fd8ff", 0.9), _c("b9a3ff", 0.85), _c("9fffd6", 0.85)]
	for i in range(60):
		spores.add(_box(rng, Vector3(-10, 0.4, -9), Vector3(10, 2.8, 6)), rng.randf(), rng.randf_range(0.6, 1.4), _pick(rng, glow))
	_layer(root, "GladeSpores", spores.mesh(Vector3.ZERO, 1.2), _mat(_shader(MOTE_CODE, "blend_add"), {
		"roam": Vector3(0.8, 0.5, 0.8), "roam_rate": 0.12, "size": 0.03, "core": 2.0,
		"pulse": 0.7, "pulse_rate": 0.18, "pulse_sharp": 2.0, "fade_in": 0.001, "fade_out": 0.001,
		"period": 50.0, "intensity": 1.1}))
	_light(root, Vector3(FALL_X, 0.7, FALL_Z + 0.95), "8fe3e0", 0.55, 4.5)


# ---------------------------------------------------------------------------
# Crystal Hollow: resonance rising from the chasm - glints climbing out of the
# depths, two shimmering aurora veils in the gap, rare luminous ceiling drips.
# ---------------------------------------------------------------------------
static func _crystal(root: Node3D) -> void:
	var rng := _rng("crystal_hollow")
	var sh_add := _shader(MOTE_CODE, "blend_add")
	var glints := Motes.new()
	var prism: Array[Color] = [_c("86e6ff", 0.9), _c("d79bff", 0.85), _c("f2f6ff", 0.8)]
	for i in range(90):
		glints.add(_box(rng, Vector3(-1.7, -3.5, -5.9), Vector3(1.7, -2.5, -1.5)), rng.randf(), rng.randf_range(0.6, 1.4), _pick(rng, prism))
	_layer(root, "ChasmResonance", glints.mesh(Vector3(0, 6.5, 0), 1.0), _mat(sh_add, {
		"dir": Vector3.UP, "travel": 6.5, "period": 10.0, "swirl_r": 0.2, "swirl_grow": 0.3,
		"swirl_w": 0.35, "wobble": 0.1, "size": 0.03, "core": 2.2, "pulse": 0.6, "pulse_rate": 0.5,
		"pulse_sharp": 3.0, "fade_in": 0.15, "fade_out": 0.4, "intensity": 1.2}))
	var veils := Ribbons.new()
	for k in range(2):
		var side: float = -1.0 + 2.0 * float(k)
		var pts := PackedVector3Array()
		var hws := PackedVector3Array()
		var cs := PackedColorArray()
		for i in range(13):
			var t: float = float(i) / 12.0
			pts.append(Vector3(side * (2.5 + 0.25 * sin(t * 5.0 + side)), -1.2, -1.0 - 5.2 * t))
			hws.append(Vector3(0, 2.8, 0))
			var c: Color = _c("7fe0ff", 0.0).lerp(_c("c08cff", 0.0), t)
			c.a = 0.2 * pow(sin(t * PI), 0.6)
			cs.append(c)
		veils.strip(pts, hws, cs, 1.0)
	_layer(root, "AuroraVeils", veils.mesh(0.4), _mat(_shader(RIBBON_CODE, "blend_add"), {
		"freq": Vector2(2.0, 9.0), "scroll": Vector2(0.15, 0.25), "contrast": 1.7, "base": 0.05,
		"edge": 0.5, "sway": 0.12, "sway_rate": 0.5, "intensity": 0.9, "near_fade": 0.8}))
	var drips := Motes.new()
	for i in range(24):
		drips.add(_box(rng, Vector3(-12, 8.5, -12), Vector3(12, 9.5, 10)), rng.randf(), rng.randf_range(0.8, 1.2), _c("a8ecff", 0.9))
	_layer(root, "LightDrips", drips.mesh(Vector3(0, -9.0, 0), 0.5), _mat(sh_add, {
		"dir": Vector3.DOWN, "travel": 9.0, "period": 7.0, "duty": 0.4, "accel": 1.0, "stretch": 3.0,
		"size": 0.02, "core": 2.0, "fade_in": 0.1, "fade_out": 0.1, "intensity": 1.3}))


# ---------------------------------------------------------------------------
# Sky Garden: wind made visible - long gold-white streaks combing past the
# islands, thistledown lifting from the beds, cloud wisps drifting below.
# ---------------------------------------------------------------------------
static func _sky(root: Node3D) -> void:
	var rng := _rng("sky_garden")
	var streaks := Motes.new()
	for i in range(40):
		var c: Color = _c("ffffff", 0.5)
		if i % 3 == 0:
			c = _c("fff2c8", 0.45)
		streaks.add(_box(rng, Vector3(-24, 1.5, -16), Vector3(-14, 9.0, 14)), rng.randf(), rng.randf_range(0.7, 1.3), c)
	var wind := Vector3(1.0, 0.04, -0.15).normalized()
	_layer(root, "WindStreaks", streaks.mesh(wind * 30.0, 1.0), _mat(_shader(MOTE_CODE, "blend_add"), {
		"dir": wind, "travel": 30.0, "period": 9.0, "duty": 0.6, "stretch": 14.0, "size": 0.012,
		"wobble": 0.25, "wobble_rate": 0.7, "fade_in": 0.25, "fade_out": 0.35, "intensity": 0.9, "near_fade": 1.0}))
	var down := Motes.new()
	var beds: Array[Vector3] = [Vector3(-7, 0.3, 5), Vector3(7, 0.3, 5), Vector3(-10, 2.1, -11), Vector3(10, 3.5, -10)]
	for i in range(72):
		down.add(_disc(rng, beds[i % 4], 2.6), rng.randf(), rng.randf_range(0.7, 1.3), _c("fffdf4", 0.85))
	var lift := Vector3(0.25, 1.0, 0.0).normalized()
	_layer(root, "Thistledown", down.mesh(lift * 5.0, 1.0), _mat(_shader(MOTE_CODE, "blend_mix"), {
		"dir": lift, "travel": 5.0, "period": 14.0, "wobble": 0.4, "wobble_rate": 0.9, "size": 0.03,
		"core": 0.8, "falloff": 1.2, "fade_in": 0.15, "fade_out": 0.35}))
	var clouds := Motes.new()
	for i in range(30):
		var c: Color = _c("ffffff", 0.24).lerp(_c("cfe0f0", 0.24), rng.randf())
		clouds.add(_box(rng, Vector3(-34, -6.0, -24), Vector3(-6, -2.5, 20)), rng.randf(), rng.randf_range(0.7, 1.4), c)
	_layer(root, "CloudWisps", clouds.mesh(Vector3(28, 0, 0), 4.0), _mat(_shader(MOTE_CODE, "blend_mix"), {
		"dir": Vector3.RIGHT, "travel": 28.0, "period": 70.0, "size": 2.0, "size_grow": 0.4,
		"falloff": 1.5, "fade_in": 0.2, "fade_out": 0.25, "wobble": 0.3, "wobble_rate": 0.1, "near_fade": 3.0}))


# ---------------------------------------------------------------------------
# Ember Foundry: hot updrafts from the two lava flues - spiralling embers and
# rose heat-plumes - with ash drifting down through the hall. One flue light.
# ---------------------------------------------------------------------------
static func _foundry(root: Node3D) -> void:
	var rng := _rng("ember_foundry")
	var embers := Motes.new()
	var plumes := Motes.new()
	var hot: Array[Color] = [_c("ffd27a", 0.95), _c("ff9a3c", 0.95), _c("ff6a2a", 0.9)]
	for k in range(2):
		var flue := Vector3(-6.0 + 12.0 * float(k), 0.25, -1.0)
		for i in range(70):
			embers.add(_disc(rng, flue, 0.45), rng.randf(), rng.randf_range(0.6, 1.4), _pick(rng, hot))
		for i in range(22):
			var c: Color = _c("a8606a", 0.16)
			if i % 2 == 1:
				c = _c("d98a6a", 0.12)
			plumes.add(_disc(rng, flue, 0.35), rng.randf(), rng.randf_range(0.8, 1.2), c)
	_layer(root, "FlueHeat", plumes.mesh(Vector3(0, 4.5, 0), 2.0), _mat(_shader(MOTE_CODE, "blend_mix"), {
		"dir": Vector3.UP, "travel": 4.5, "period": 6.5, "swirl_r": 0.15, "swirl_grow": 0.6,
		"swirl_w": 0.6, "size": 0.35, "size_grow": 2.5, "falloff": 1.8, "fade_in": 0.2, "fade_out": 0.6}))
	_layer(root, "FlueEmbers", embers.mesh(Vector3(0, 6.5, 0), 1.5), _mat(_shader(MOTE_CODE, "blend_add"), {
		"dir": Vector3.UP, "travel": 6.5, "period": 4.2, "swirl_r": 0.12, "swirl_grow": 0.9,
		"swirl_w": 1.3, "swirl_turns": 5.0, "wobble": 0.15, "wobble_rate": 2.5, "size": 0.028,
		"size_grow": -0.5, "stretch": 2.2, "core": 2.0, "intensity": 1.6, "fade_in": 0.06, "fade_out": 0.4,
		"pulse": 0.3, "pulse_rate": 1.5}))
	var ash := Motes.new()
	for i in range(110):
		var c: Color = _c("8d8590", 0.55)
		if i % 3 == 0:
			c = _c("c9b8b0", 0.4)
		ash.add(_box(rng, Vector3(-13, 4.5, -12), Vector3(13, 8.0, 10)), rng.randf(), rng.randf_range(0.7, 1.3), c)
	var fall := Vector3(0.15, -1.0, 0.05).normalized()
	_layer(root, "AshFall", ash.mesh(fall * 6.0, 1.0), _mat(_shader(MOTE_CODE, "blend_mix"), {
		"dir": fall, "travel": 6.0, "period": 16.0, "wobble": 0.3, "wobble_rate": 0.6, "spin": 0.8,
		"flutter": 0.6, "aspect": 1.3, "size": 0.02, "falloff": 0.8, "fade_in": 0.15, "fade_out": 0.25}))
	_light(root, Vector3(0, 2.2, -1.2), "ff8a4a", 0.7, 9.0)


# ---------------------------------------------------------------------------
# Orchard Highlands: blossom fall along the long apple walk - petals tumbling
# from each walk tree on the breeze - and honey-gold pollen over the path.
# ---------------------------------------------------------------------------
static func _orchard(root: Node3D) -> void:
	var rng := _rng("orchard_highlands")
	var petals := Motes.new()
	var bloom: Array[Color] = [_c("fbe9ea", 0.92), _c("f6cfd6", 0.9), _c("fff6e6", 0.92)]
	for i in range(26):
		var side: float = -1.0
		if i % 2 == 1:
			side = 1.0
		var row: int = floori(float(i) / 2.0)
		var tree := Vector3(side * (6.0 + float(row % 3) * 2.5), 0.0, 17.0 - float(row) * 2.8)
		for j in range(10):
			var pos: Vector3 = _disc(rng, tree, 1.8)
			pos.y = rng.randf_range(3.0, 4.6)
			petals.add(pos, rng.randf(), rng.randf_range(0.75, 1.25), _pick(rng, bloom))
	var drift := Vector3(0.35, -1.0, 0.12).normalized()
	_layer(root, "BlossomFall", petals.mesh(drift * 4.0, 1.0), _mat(_shader(MOTE_CODE, "blend_mix"), {
		"dir": drift, "travel": 4.0, "period": 9.0, "wobble": 0.35, "wobble_rate": 1.6, "spin": 1.2,
		"flutter": 0.8, "aspect": 1.6, "falloff": 0.5, "size": 0.035, "fade_in": 0.1, "fade_out": 0.25}))
	var pollen := Motes.new()
	for i in range(70):
		pollen.add(_box(rng, Vector3(-4.5, 0.9, -14), Vector3(4.5, 2.6, 18)), rng.randf(), rng.randf_range(0.7, 1.3), _c("ffd88a", 0.85))
	_layer(root, "HoneyPollen", pollen.mesh(Vector3.ZERO, 1.0), _mat(_shader(MOTE_CODE, "blend_add"), {
		"roam": Vector3(0.6, 0.3, 0.6), "roam_rate": 0.3, "size": 0.022, "core": 1.5, "pulse": 0.5,
		"pulse_rate": 0.4, "fade_in": 0.001, "fade_out": 0.001, "period": 40.0, "intensity": 1.0}))


# ---------------------------------------------------------------------------
# Gloamfen: will-o'-wisps with soft halos wandering off the boardwalk,
# breathing low fen-mist and midge clouds glinting near the water.
# ---------------------------------------------------------------------------
static func _gloamfen(root: Node3D) -> void:
	var rng := _rng("gloamfen")
	var mist := Ribbons.new()
	var rows: Array[float] = [16.0, 9.5, 3.0, -3.5, -10.0, -16.5]
	for r in range(6):
		var z: float = rows[r]
		mist.band(Vector3(-24, 0.24, z - 1.2), Vector3(24, 0.3, z + 1.2), Vector3(0, 0, 2.0),
			18, _c("a9c9bd", 0.34), 1.0, Vector3(0, 0.12, 1.2), 3.0, 6.0)
	_layer(root, "FenMist", mist.mesh(0.6), _mat(_shader(RIBBON_CODE, "blend_mix"), {
		"freq": Vector2(1.5, 6.0), "scroll": Vector2(0.08, 0.05), "contrast": 1.5, "base": 0.12,
		"edge": 0.45, "sway": 0.1, "sway_rate": 0.35, "near_fade": 0.8}))
	var wisps := Motes.new()
	var spots: Array[Vector3] = [Vector3(-7, 1.1, 12), Vector3(9, 0.9, 7), Vector3(-11, 1.3, 1), Vector3(6, 1.2, -4),
		Vector3(-5, 0.8, -9), Vector3(12, 1.4, -13), Vector3(-14, 1.0, -17), Vector3(4.5, 1.6, 15)]
	for i in range(8):
		var ph: float = rng.randf()
		var c: Color = _c("c9ffd8", 1.0)
		if i % 2 == 1:
			c = _c("9fe8d0", 1.0)
		wisps.add(spots[i], ph, 1.0, c)
		wisps.add(spots[i], ph, 4.5, Color(c.r, c.g, c.b, 0.16))
	_layer(root, "Wisps", wisps.mesh(Vector3.ZERO, 2.0), _mat(_shader(MOTE_CODE, "blend_add"), {
		"roam": Vector3(1.2, 0.35, 1.2), "roam_rate": 0.15, "size": 0.11, "core": 2.6, "falloff": 2.5,
		"pulse": 0.5, "pulse_rate": 0.12, "pulse_sharp": 1.5, "fade_in": 0.001, "fade_out": 0.001,
		"period": 60.0, "intensity": 1.1}))
	var midges := Motes.new()
	for i in range(90):
		var center: Vector3 = spots[i % 8]
		midges.add(center + _box(rng, Vector3(-1.5, -0.6, -1.5), Vector3(1.5, 0.3, 1.5)), rng.randf(), rng.randf_range(0.7, 1.3), _c("e6ffb8", 0.7))
	_layer(root, "Midges", midges.mesh(Vector3.ZERO, 1.5), _mat(_shader(MOTE_CODE, "blend_add"), {
		"roam": Vector3(0.3, 0.2, 0.3), "roam_rate": 0.9, "size": 0.012, "pulse": 0.5, "pulse_rate": 1.0,
		"pulse_sharp": 4.0, "fade_in": 0.001, "fade_out": 0.001, "period": 30.0, "intensity": 0.9}))


# ---------------------------------------------------------------------------
# Starfall Ridge: occasional shooting stars across the ridge sky, star-dust
# settling in twinkles, and humming glints spiralling off the crystal ore.
# ---------------------------------------------------------------------------
static func _starfall(root: Node3D) -> void:
	var rng := _rng("starfall_ridge")
	var sh_add := _shader(MOTE_CODE, "blend_add")
	var stars := Motes.new()
	for i in range(9):
		stars.add(_box(rng, Vector3(-32, 26, -42), Vector3(6, 36, -12)), float(i) / 9.0 + rng.randf() * 0.05,
			rng.randf_range(0.8, 1.2), _c("f4f7ff", 1.0))
	var streak := Vector3(1.0, -0.42, 0.15).normalized()
	_layer(root, "ShootingStars", stars.mesh(streak * 24.0, 4.0), _mat(sh_add, {
		"dir": streak, "travel": 24.0, "period": 11.0, "duty": 0.11, "stretch": 16.0, "size": 0.18,
		"core": 2.0, "intensity": 2.0, "fade_in": 0.1, "fade_out": 0.6, "near_fade": 3.0}))
	var dust := Motes.new()
	var sky: Array[Color] = [_c("dfe9ff", 0.85), _c("b8d3ff", 0.85), _c("fff1d0", 0.8)]
	for i in range(120):
		dust.add(_box(rng, Vector3(-20, 7, -22), Vector3(20, 12, 14)), rng.randf(), rng.randf_range(0.6, 1.4), _pick(rng, sky))
	var settle := Vector3(0.1, -1.0, 0.0).normalized()
	_layer(root, "StarDust", dust.mesh(settle * 10.0, 1.0), _mat(sh_add, {
		"dir": settle, "travel": 10.0, "period": 26.0, "wobble": 0.5, "wobble_rate": 0.4, "size": 0.022,
		"core": 2.2, "pulse": 0.6, "pulse_rate": 0.7, "pulse_sharp": 4.0, "fade_in": 0.15, "fade_out": 0.3}))
	var hum := Motes.new()
	for i in range(4):
		var ore := Vector3(-12.0 + float(i) * 8.0, 0.2, 3.0 - float(i % 2) * 9.0)
		for j in range(18):
			hum.add(_disc(rng, ore, 0.3), float(j) / 18.0, rng.randf_range(0.7, 1.3), _c("9ec5e9", 0.9))
	_layer(root, "OreHum", hum.mesh(Vector3(0, 2.2, 0), 0.8), _mat(sh_add, {
		"dir": Vector3.UP, "travel": 2.2, "period": 5.0, "swirl_r": 0.25, "swirl_grow": -0.15,
		"swirl_w": 0.8, "swirl_turns": 2.0, "size": 0.025, "core": 1.8, "fade_in": 0.15, "fade_out": 0.45}))


# ---------------------------------------------------------------------------
# Cloudbreak Keep: a slow cloud sea rolling beneath the islands, far wisps
# behind the keep and swift swallow-wind streaks through the open air.
# ---------------------------------------------------------------------------
static func _keep(root: Node3D) -> void:
	var rng := _rng("cloudbreak_keep")
	var clouds := Motes.new()
	for i in range(46):
		var c: Color = _c("ffffff", 0.3).lerp(_c("c8dbe8", 0.3), rng.randf())
		var pos: Vector3
		if i < 34:
			pos = _box(rng, Vector3(-46, -7.0, -36), Vector3(-10, -2.8, 26))
		else:
			pos = _box(rng, Vector3(-46, 1.0, -44), Vector3(-10, 8.0, -34))
		clouds.add(pos, rng.randf(), rng.randf_range(0.8, 1.5), c)
	_layer(root, "CloudSea", clouds.mesh(Vector3(36, 0, 5.4), 6.0), _mat(_shader(MOTE_CODE, "blend_mix"), {
		"dir": Vector3(1.0, 0.0, 0.15).normalized(), "travel": 36.0, "period": 90.0, "size": 2.4,
		"size_grow": 0.5, "falloff": 1.5, "fade_in": 0.2, "fade_out": 0.25, "wobble": 0.4,
		"wobble_rate": 0.08, "near_fade": 3.5}))
	var streaks := Motes.new()
	for i in range(36):
		streaks.add(_box(rng, Vector3(-30, 2.0, -30), Vector3(-18, 11.0, 6)), rng.randf(), rng.randf_range(0.7, 1.3), _c("ffffff", 0.5))
	var wind := Vector3(1.0, 0.08, 0.1).normalized()
	_layer(root, "SwallowWind", streaks.mesh(wind * 34.0, 1.0), _mat(_shader(MOTE_CODE, "blend_add"), {
		"dir": wind, "travel": 34.0, "period": 7.0, "duty": 0.55, "stretch": 16.0, "size": 0.012,
		"wobble": 0.4, "wobble_rate": 0.9, "fade_in": 0.25, "fade_out": 0.35, "intensity": 0.85, "near_fade": 1.0}))
