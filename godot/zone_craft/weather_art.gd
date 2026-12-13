extends RefCounted
## Brann's Forge — Orchard Planet weather and "answer" activation art.
## Self-contained procedural meshes + embedded shaders. No gameplay, no colliders.
##
##   rain()  -> Mesh   ribbon raindrop template for GPUParticles3D (particle_flag_align_y:
##                     local +Y = travel direction, droplet head leads at +Y).
##   snow()  -> Mesh   stellar dendrite snowflake template; tumbles in its own local frame.
##   answer(n, kind)   builds a hidden ripple effect under n ("mushroom" | "chime" | "wind").
##   play(n)           retriggers it at n's local origin (~0.72 s), then hides n.
##
## Everything is authored in local space; nothing assumes world-up, so particle
## transforms on the spherical planet are respected as-is.

const DURATION := 0.72
const FX_NAME := "WeatherAnswerFx"

static var _rain_shader: Shader = null
static var _snow_shader: Shader = null
static var _answer_shader: Shader = null


# ---------------------------------------------------------------- mesh buffer
class Buf:
	var verts := PackedVector3Array()
	var norms := PackedVector3Array()
	var cols := PackedColorArray()
	var uvs := PackedVector2Array()
	var uv2s := PackedVector2Array()
	var idx := PackedInt32Array()

	func vert(p: Vector3, n: Vector3, col: Color, uv: Vector2, uv2: Vector2) -> int:
		verts.append(p)
		norms.append(n)
		cols.append(col)
		uvs.append(uv)
		uv2s.append(uv2)
		return verts.size() - 1

	func tri(a: int, b: int, c: int) -> void:
		idx.append(a)
		idx.append(b)
		idx.append(c)

	## a,b,c,d are counter-clockwise when seen from the front (normal side);
	## emitted clockwise, Godot's front-face convention.
	func quad(a: int, b: int, c: int, d: int) -> void:
		tri(a, c, b)
		tri(a, d, c)

	func commit(mesh: ArrayMesh, mat: Material) -> void:
		if verts.is_empty():
			return
		var arr: Array = []
		arr.resize(Mesh.ARRAY_MAX)
		arr[Mesh.ARRAY_VERTEX] = verts
		arr[Mesh.ARRAY_NORMAL] = norms
		arr[Mesh.ARRAY_COLOR] = cols
		arr[Mesh.ARRAY_TEX_UV] = uvs
		arr[Mesh.ARRAY_TEX_UV2] = uv2s
		arr[Mesh.ARRAY_INDEX] = idx
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
		mesh.surface_set_material(mesh.get_surface_count() - 1, mat)


# ====================================================================== RAIN
## Three crossed tapered ribbons (60° apart). The shader weights each ribbon by
## cos^4 of its facing, which sums to a constant for three planes at 60°, so the
## drop reads as one clean, camera-facing streak from any side without billboarding
## (stereo-consistent). Head (+Y) is a refractive droplet with a rim and glint.
static func rain() -> Mesh:
	var b := Buf.new()
	# (y, half-width) from tail to head; total ~0.24 m like the old streak.
	var prof: Array[Vector2] = [
		Vector2(-0.205, 0.0), Vector2(-0.165, 0.0006), Vector2(-0.115, 0.0013),
		Vector2(-0.068, 0.0020), Vector2(-0.030, 0.0028), Vector2(-0.006, 0.0040),
		Vector2(0.007, 0.0055), Vector2(0.016, 0.0063), Vector2(0.024, 0.0057),
		Vector2(0.030, 0.0040), Vector2(0.034, 0.0016), Vector2(0.0355, 0.0)]
	var tail_scale: Array[float] = [1.0, 0.86, 0.93]
	var y_head: float = 0.0355
	for k in range(3):
		var th: float = PI * float(k) / 3.0
		var s := Vector3(cos(th), 0.0, sin(th))
		var nrm: Vector3 = s.cross(Vector3.UP).normalized()
		var base: int = b.verts.size()
		var y_tail: float = lerpf(-0.01, prof[0].x, tail_scale[k])
		for i in range(prof.size()):
			var y: float = prof[i].x
			if y < -0.01:
				y = lerpf(-0.01, prof[i].x, tail_scale[k])
			var w: float = prof[i].y
			var along: float = clampf((y - y_tail) / (y_head - y_tail), 0.0, 1.0)
			var tone: float = lerpf(0.82, 1.0, along)
			var col := Color(tone * 0.96, tone * 0.98, 1.0, 1.0)
			b.vert(Vector3(0.0, y, 0.0) - s * w, nrm, col, Vector2(along, 0.0), Vector2(float(k), 0.0))
			b.vert(Vector3(0.0, y, 0.0) + s * w, nrm, col, Vector2(along, 1.0), Vector2(float(k), 0.0))
		for i in range(prof.size() - 1):
			var i0: int = base + i * 2
			b.quad(i0, i0 + 1, i0 + 3, i0 + 2)
	var mat := ShaderMaterial.new()
	mat.shader = _get_rain_shader()
	var mesh := ArrayMesh.new()
	b.commit(mesh, mat)
	return mesh


static func _get_rain_shader() -> Shader:
	if _rain_shader == null:
		_rain_shader = Shader.new()
		_rain_shader.code = """
shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, cull_disabled, shadows_disabled;

uniform vec3 water_tint : source_color = vec3(0.80, 0.88, 1.0);
uniform float opacity = 1.15;

void fragment() {
	vec3 n = normalize(NORMAL);
	float d = abs(dot(n, normalize(VIEW)));
	float w = d * d;
	w = w * w / 1.125;
	float across = abs(UV.y * 2.0 - 1.0);
	float along = UV.x;
	float edge = 1.0 - smoothstep(0.30, 1.0, across);
	float core = 1.0 - smoothstep(0.0, 0.75, across);
	float head = smoothstep(0.80, 0.90, along);
	float body = pow(along, 1.7);
	vec3 col = COLOR.rgb * water_tint;
	col = mix(col, vec3(0.97, 0.99, 1.0), head * core * 0.75);
	col *= 1.0 - 0.22 * head * smoothstep(0.50, 0.95, across);
	float gx = abs(UV.y - 0.33) * 2.0;
	float glint = smoothstep(0.90, 0.94, along) * (1.0 - smoothstep(0.95, 0.985, along)) * (1.0 - smoothstep(0.0, 0.35, gx));
	col += vec3(0.25, 0.27, 0.3) * glint;
	float near = smoothstep(0.30, 0.75, length(VERTEX));
	ALBEDO = col;
	ALPHA = clamp(edge * (body * 0.5 + head * 0.55 + glint * 0.2) * w * COLOR.a * opacity * near, 0.0, 1.0);
}
"""
	return _rain_shader


# ====================================================================== SNOW
## Six-armed stellar dendrite (~5 cm across before particle scale): hex centre
## plate with engraved hexagon, tapered arms, three branch pairs, dendrite twigs,
## tip plates and a faint halo that keeps distant flakes soft instead of shimmering.
## Each branch carries its own tilted facet normal so glints travel across the
## flake as it tumbles (vertex shader, local frame only).
static func snow() -> Mesh:
	var b := Buf.new()
	var rng := RandomNumberGenerator.new()
	rng.seed = 90211
	var halo_col := Color(0.78, 0.86, 1.0, 1.0)
	var plate_col := Color(0.80, 0.88, 0.98, 1.0)
	var core_col := Color(0.86, 0.92, 1.0, 1.0)
	var tip_col := Color(0.97, 0.99, 1.0, 1.0)
	var line_col := Color(1.0, 1.0, 1.0, 1.0)
	var fwd: Vector3 = Vector3.BACK
	_flat_fan(b, Vector2.ZERO, 0.027, 12, 0.0, fwd, halo_col, 0.0, 0.14, 0.0)
	_flat_fan(b, Vector2.ZERO, 0.0062, 6, PI * 0.5, fwd, plate_col, 0.5, 0.9, 0.32)
	for i in range(6):
		var a0: float = PI * 0.5 + TAU * float(i) / 6.0
		var a1: float = PI * 0.5 + TAU * float(i + 1) / 6.0
		var c0 := Vector2(cos(a0), sin(a0)) * 0.0043
		var c1 := Vector2(cos(a1), sin(a1)) * 0.0043
		_flat_strip(b, c0, c1, 0.00035, 0.00035, 1, fwd, line_col, line_col, 0.25 + float(i) * 0.1, 0.55)
	var tpos: Array[float] = [0.36, 0.57, 0.77]
	var blens: Array[float] = [0.0098, 0.0076, 0.0049]
	for k in range(6):
		var ang: float = PI * 0.5 + TAU * float(k) / 6.0 + rng.randf_range(-0.035, 0.035)
		var d := Vector2(cos(ang), sin(ang))
		var arm_len: float = 0.0235 * rng.randf_range(0.94, 1.05)
		var tilt: float = -1.0
		if k % 2 == 0:
			tilt = 1.0
		var arm_n: Vector3 = Vector3(d.x * 0.28 * tilt, d.y * 0.28 * tilt, 1.0).normalized()
		var fk: float = float(k) / 6.0
		_flat_strip(b, d * 0.0035, d * arm_len, 0.0021, 0.0009, 3, arm_n, core_col, tip_col, fk, 0.95)
		_flat_strip(b, d * 0.004, d * (arm_len - 0.002), 0.0005, 0.0002, 2, arm_n, line_col, line_col, fk + 0.03, 0.45)
		for j in range(3):
			var blen: float = blens[j] * rng.randf_range(0.88, 1.1)
			var root: Vector2 = d * arm_len * tpos[j]
			for sd in range(2):
				var side: float = -1.0
				if sd == 1:
					side = 1.0
				var ba: float = ang + side * PI / 3.0
				var bd := Vector2(cos(ba), sin(ba))
				var bn: Vector3 = Vector3(bd.x * 0.45, bd.y * 0.45, 1.0).normalized()
				var fb: float = fk + side * 0.07 + float(j) * 0.11
				_flat_strip(b, root, root + bd * blen, 0.0013, 0.0003, 2, bn, core_col, tip_col, fb, 0.9)
				if j == 0:
					var twig: Vector2 = root + bd * blen * 0.55
					_flat_strip(b, twig, twig + d * blen * 0.38, 0.0008, 0.0002, 1, bn, core_col, tip_col, fb + 0.2, 0.85)
		_flat_fan(b, d * arm_len, 0.0018, 6, ang, arm_n, tip_col, fk + 0.4, 0.9, 0.3)
	var mat := ShaderMaterial.new()
	mat.shader = _get_snow_shader()
	var mesh := ArrayMesh.new()
	b.commit(mesh, mat)
	return mesh


## Flat tapered strip in the XY plane. UV.x along, UV.y across (feather),
## UV2 = (facet id, opacity).
static func _flat_strip(b: Buf, p0: Vector2, p1: Vector2, w0: float, w1: float, segs: int, nrm: Vector3, col0: Color, col1: Color, facet: float, opacity: float) -> void:
	var d: Vector2 = (p1 - p0).normalized()
	var right := Vector2(d.y, -d.x)
	var base: int = b.verts.size()
	for i in range(segs + 1):
		var t: float = float(i) / float(segs)
		var p: Vector2 = p0.lerp(p1, t)
		var w: float = lerpf(w0, w1, t)
		var col: Color = col0.lerp(col1, t)
		b.vert(Vector3(p.x - right.x * w, p.y - right.y * w, 0.0), nrm, col, Vector2(t, 0.0), Vector2(facet, opacity))
		b.vert(Vector3(p.x + right.x * w, p.y + right.y * w, 0.0), nrm, col, Vector2(t, 1.0), Vector2(facet, opacity))
	for i in range(segs):
		var i0: int = base + i * 2
		b.quad(i0, i0 + 1, i0 + 3, i0 + 2)


## Flat polygon fan in the XY plane; centre fully opaque, rim feathered by rim_uv.
static func _flat_fan(b: Buf, c: Vector2, radius: float, segs: int, rot: float, nrm: Vector3, col: Color, facet: float, opacity: float, rim_uv: float) -> void:
	var ci: int = b.vert(Vector3(c.x, c.y, 0.0), nrm, col, Vector2(0.0, 0.5), Vector2(facet, opacity))
	var first: int = b.verts.size()
	for i in range(segs):
		var a: float = rot + TAU * float(i) / float(segs)
		b.vert(Vector3(c.x + cos(a) * radius, c.y + sin(a) * radius, 0.0), nrm, col, Vector2(1.0, rim_uv), Vector2(facet, opacity))
	for i in range(segs):
		var r0: int = first + i
		var r1: int = first + (i + 1) % segs
		b.tri(ci, r1, r0)


static func _get_snow_shader() -> Shader:
	if _snow_shader == null:
		_snow_shader = Shader.new()
		_snow_shader.code = """
shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, cull_disabled, shadows_disabled;

uniform float tumble = 1.0;
uniform float sparkle = 0.9;
varying float v_seed;

float hash1(float x) { return fract(sin(x * 12.9898 + 1.618) * 43758.5453); }
mat3 rot_x(float a) { float c = cos(a); float s = sin(a); return mat3(vec3(1.0, 0.0, 0.0), vec3(0.0, c, s), vec3(0.0, -s, c)); }
mat3 rot_y(float a) { float c = cos(a); float s = sin(a); return mat3(vec3(c, 0.0, -s), vec3(0.0, 1.0, 0.0), vec3(s, 0.0, c)); }
mat3 rot_z(float a) { float c = cos(a); float s = sin(a); return mat3(vec3(c, s, 0.0), vec3(-s, c, 0.0), vec3(0.0, 0.0, 1.0)); }

void vertex() {
	float id = float(INSTANCE_ID);
	float h = hash1(id + 0.37);
	float h2 = hash1(id * 1.71 + 4.1);
	float t = TIME * (0.45 + h * 0.55) + h2 * 6.2831;
	float dir = sign(h - 0.5) + 0.001;
	float spin = t * (0.6 + h2 * 0.8) * dir;
	float rock = (sin(t * 1.3) * 0.85 + sin(t * 0.47 + h * 3.0) * 0.35) * tumble;
	float yaw = (t * 0.35 + h * 6.2831) * tumble;
	mat3 r = rot_y(yaw) * rot_x(rock + h2 * 1.2) * rot_z(spin);
	VERTEX = r * VERTEX;
	NORMAL = r * NORMAL;
	v_seed = h;
}

void fragment() {
	float f = 1.0 - abs(UV.y * 2.0 - 1.0);
	float feather = smoothstep(0.0, 0.6, f);
	vec3 n = normalize(NORMAL);
	vec3 v = normalize(VIEW);
	vec3 r = reflect(-v, n);
	vec3 l = normalize(vec3(0.35, 0.75, 0.55));
	float spec = pow(clamp(dot(r, l), 0.0, 1.0), 48.0);
	float twinkle = 0.55 + 0.45 * sin(TIME * 6.5 + UV2.x * 40.0 + v_seed * 30.0);
	float facing = abs(dot(n, v));
	vec3 base = COLOR.rgb * (0.80 + 0.20 * facing);
	float g = spec * twinkle * sparkle;
	ALBEDO = min(base + vec3(0.85, 0.92, 1.0) * g, vec3(1.35));
	float near = smoothstep(0.25, 0.7, length(VERTEX));
	ALPHA = clamp((feather * UV2.y * (0.55 + 0.45 * facing) + g * 0.35 * feather) * COLOR.a * near, 0.0, 1.0);
}
"""
	return _snow_shader


# ==================================================================== ANSWER
## Builds a hidden activation effect under n. Safe to call again (replaces it).
static func answer(n: Node3D, kind: String) -> void:
	if n == null or not is_instance_valid(n):
		return
	_kill_tween(n)
	for child in n.get_children():
		if str(child.name) == FX_NAME:
			n.remove_child(child)
			child.queue_free()
	var rng := RandomNumberGenerator.new()
	var b := Buf.new()
	var mat := ShaderMaterial.new()
	mat.shader = _get_answer_shader()
	if kind == "mushroom":
		rng.seed = 51013
		_build_mushroom(b, rng)
		_params(mat, 0.60, 0.25, 0.22, 0.0, 0.0, 0.85)
	elif kind == "wind":
		rng.seed = 77129
		_build_wind(b, rng)
		_params(mat, 0.60, 0.45, 0.10, 2.4, 0.0, 0.85)
	else:
		rng.seed = 33377
		_build_chime(b, rng)
		_params(mat, 0.55, 0.30, 0.08, 0.4, 0.85, 0.9)
	var mesh := ArrayMesh.new()
	b.commit(mesh, mat)
	var mi := MeshInstance3D.new()
	mi.name = FX_NAME
	mi.mesh = mesh
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.extra_cull_margin = 0.5
	n.add_child(mi)
	n.set_meta("wa_mat", mat)
	n.visible = false


## Retriggers the effect from the start at n's local origin; fades, then hides n.
static func play(n: Node3D) -> void:
	if n == null or not is_instance_valid(n):
		return
	if not n.has_meta("wa_mat"):
		answer(n, "chime")
	var mat: ShaderMaterial = n.get_meta("wa_mat") as ShaderMaterial
	if mat == null:
		return
	_kill_tween(n)
	mat.set_shader_parameter("progress", 0.0)
	if not n.is_inside_tree():
		n.visible = false
		return
	n.visible = true
	var tw: Tween = n.create_tween()
	tw.tween_property(mat, "shader_parameter/progress", 1.0, DURATION).from(0.0)
	tw.tween_callback(n.hide)
	n.set_meta("wa_tween", tw)


static func _kill_tween(n: Node3D) -> void:
	if n.has_meta("wa_tween"):
		var old: Tween = n.get_meta("wa_tween") as Tween
		if old != null and old.is_valid():
			old.kill()
		n.remove_meta("wa_tween")


static func _params(mat: ShaderMaterial, span: float, start_scale: float, rise: float, swirl: float, prism: float, intensity: float) -> void:
	mat.set_shader_parameter("progress", 0.0)
	mat.set_shader_parameter("span", span)
	mat.set_shader_parameter("start_scale", start_scale)
	mat.set_shader_parameter("rise", rise)
	mat.set_shader_parameter("swirl", swirl)
	mat.set_shader_parameter("prism", prism)
	mat.set_shader_parameter("intensity", intensity)


# --- mushroom drum: gill arcs fanning like a cap underside, drum ripples, rising spores
static func _build_mushroom(b: Buf, rng: RandomNumberGenerator) -> void:
	var count: int = 22
	for i in range(count):
		var phi: float = TAU * float(i) / float(count) + rng.randf_range(-0.06, 0.06)
		var r0: float = 0.05 + rng.randf_range(0.0, 0.015)
		var r1: float = rng.randf_range(0.24, 0.31)
		if i % 2 == 1:
			r1 *= 0.74
		var pts := PackedVector3Array()
		var sides := PackedVector3Array()
		var ws := PackedFloat32Array()
		var steps: int = 9
		for s in range(steps + 1):
			var t: float = float(s) / float(steps)
			var a: float = phi + 0.35 * t * t
			var r: float = lerpf(r0, r1, t)
			var radial := Vector3(cos(a), 0.0, sin(a))
			var tangential := Vector3(-sin(a), 0.0, cos(a))
			pts.append(radial * r + Vector3.UP * (0.03 - 0.075 * t * t))
			sides.append((Vector3.UP * 0.8 + tangential * 0.6 - radial * 0.2 * t).normalized())
			ws.append(0.016 * pow(sin(PI * t), 0.8) * (0.6 + 0.4 * (1.0 - t)))
		var tone: float = rng.randf_range(0.85, 1.1)
		var col := Color(0.62 * tone, 0.50 * tone, 0.66 * tone, 0.0)
		_ribbon(b, pts, sides, ws, col, 0.02 + 0.03 * float(i % 3), 0.0)
	var ring_r: Array[float] = [0.17, 0.27, 0.37]
	var ring_d: Array[float] = [0.0, 0.10, 0.20]
	for k in range(3):
		var pts := PackedVector3Array()
		var sides := PackedVector3Array()
		var ws := PackedFloat32Array()
		var segs: int = 48
		for s in range(segs + 1):
			var a: float = TAU * float(s) / float(segs)
			var radial := Vector3(cos(a), 0.0, sin(a))
			pts.append(radial * ring_r[k] + Vector3.UP * (0.006 * sin(a * 5.0 + float(k) * 1.7)))
			sides.append(radial)
			ws.append(0.010 - float(k) * 0.002)
		var fade: float = 1.0 - float(k) * 0.22
		_ribbon(b, pts, sides, ws, Color(0.42 * fade, 0.50 * fade, 0.22 * fade, 0.0), ring_d[k], 0.0)
	for i in range(30):
		var a: float = rng.randf_range(0.0, TAU)
		var el: float = rng.randf_range(0.15, 1.2)
		var r: float = rng.randf_range(0.06, 0.24)
		var p := Vector3(cos(a) * cos(el) * r, sin(el) * r * 0.8 + 0.02, sin(a) * cos(el) * r)
		var lift: float = rng.randf_range(0.5, 1.0)
		var col := Color(0.78, 0.58, 0.24, lift)
		if rng.randf() < 0.3:
			col = Color(0.50, 0.66, 0.30, lift)
		_spark(b, p, rng.randf_range(0.007, 0.013), rng.randf() * TAU, col, rng.randf_range(0.04, 0.30), 0.0, false)


# --- crystal chime: gyroscopic faceted resonance rings, bipyramid shards, four-point stars
static func _build_chime(b: Buf, rng: RandomNumberGenerator) -> void:
	var tilts: Array[Vector3] = [Vector3(0.0, 0.0, 0.0), Vector3(1.05, 0.6, 0.0), Vector3(-1.05, -0.9, 0.0)]
	var radii: Array[float] = [0.16, 0.24, 0.32]
	for k in range(3):
		var basis := Basis.from_euler(tilts[k])
		var col := Color(0.55, 0.65, 0.80, 0.0)
		_ring(b, basis.x, basis.z, radii[k], 0.006, 12, col, float(k) * 0.07, 1.0 / 12.0)
		_ring(b, basis.x, basis.z, radii[k] * 0.93, 0.0025, 12, col * 0.7, float(k) * 0.07 + 0.03, 1.0 / 12.0)
	for i in range(11):
		var a: float = rng.randf_range(0.0, TAU)
		var el: float = rng.randf_range(-0.7, 1.1)
		var dir := Vector3(cos(a) * cos(el), sin(el), sin(a) * cos(el))
		var r: float = rng.randf_range(0.12, 0.26)
		var tone: float = rng.randf_range(0.85, 1.1)
		var col := Color(0.62 * tone, 0.76 * tone, 0.92 * tone, 0.5)
		_shard(b, dir * r, dir, rng.randf_range(0.05, 0.08), 0.011, 5, rng.randf() * TAU, col, rng.randf_range(0.03, 0.25), float(i) * 0.09)
	for i in range(12):
		var a: float = rng.randf_range(0.0, TAU)
		var el: float = rng.randf_range(-0.4, 1.2)
		var r: float = rng.randf_range(0.1, 0.3)
		var p := Vector3(cos(a) * cos(el) * r, sin(el) * r, sin(a) * cos(el) * r)
		_spark(b, p, rng.randf_range(0.012, 0.02), rng.randf() * TAU, Color(0.6, 0.66, 0.78, 0.4), rng.randf_range(0.10, 0.35), float(i) * 0.13, true)
	_spark(b, Vector3.ZERO, 0.03, 0.0, Color(0.30, 0.34, 0.42, 0.0), 0.0, 0.0, false)


# --- wind handwheel: twisting storybook eddy curls with companion lines, tumbling leaves
static func _build_wind(b: Buf, rng: RandomNumberGenerator) -> void:
	for k in range(6):
		var basis := Basis.from_euler(Vector3(rng.randf_range(-0.45, 0.45), TAU * float(k) / 6.0 + rng.randf_range(-0.2, 0.2), rng.randf_range(-0.35, 0.35)))
		var u: Vector3 = basis.x
		var v: Vector3 = basis.z
		var nrm: Vector3 = basis.y
		var ca: float = TAU * float(k) / 6.0 + 0.4
		var c := Vector3(cos(ca), 0.0, sin(ca)) * 0.13 + Vector3.UP * rng.randf_range(-0.04, 0.12)
		var turns: float = rng.randf_range(4.2, 5.4)
		var phase: float = rng.randf() * TAU
		for layer in range(2):
			var pts := PackedVector3Array()
			var sides := PackedVector3Array()
			var ws := PackedFloat32Array()
			var steps: int = 26
			var off: float = 0.025 * float(layer)
			var wmul: float = 1.0 - 0.6 * float(layer)
			for s in range(steps + 1):
				var t: float = float(s) / float(steps)
				var th: float = phase + turns * t
				var r: float = 0.16 * (1.0 - 0.85 * pow(t, 1.15)) + 0.012 + off * (1.0 - t)
				var rd: Vector3 = u * cos(th) + v * sin(th)
				pts.append(c + rd * r + nrm * (0.02 * sin(t * PI) + off * 0.5))
				var tw: float = t * 1.6
				sides.append((nrm * cos(tw) + rd * sin(tw)).normalized())
				ws.append(0.020 * wmul * pow(sin(PI * t), 0.6) * (1.0 - 0.5 * t))
			var tone: float = 1.0 - 0.25 * float(layer)
			_ribbon(b, pts, sides, ws, Color(0.42 * tone, 0.60 * tone, 0.56 * tone, 0.0), float(k) * 0.045 + 0.05 * float(layer), 0.0)
	for i in range(9):
		var a: float = rng.randf_range(0.0, TAU)
		var r: float = rng.randf_range(0.1, 0.28)
		var p := Vector3(cos(a) * r, rng.randf_range(-0.03, 0.16), sin(a) * r)
		var basis := Basis.from_euler(Vector3(rng.randf_range(-1.2, 1.2), rng.randf() * TAU, rng.randf_range(-1.2, 1.2)))
		var col := Color(0.55, 0.66, 0.28, rng.randf_range(0.5, 1.0))
		if rng.randf() < 0.35:
			col = Color(0.70, 0.56, 0.24, col.a)
		_leaf(b, p, basis, rng.randf_range(0.016, 0.024), col, rng.randf_range(0.10, 0.30))


## Ribbon along a 3D path. UV = (delay, across), UV2 = (0.5, hue).
## COLOR.a is rise weight for the answer shader.
static func _ribbon(b: Buf, pts: PackedVector3Array, sides: PackedVector3Array, widths: PackedFloat32Array, col: Color, delay: float, hue: float) -> void:
	var count: int = pts.size()
	if count < 2:
		return
	var base: int = b.verts.size()
	for i in range(count):
		var ia: int = maxi(i - 1, 0)
		var ib: int = mini(i + 1, count - 1)
		var tg: Vector3 = (pts[ib] - pts[ia]).normalized()
		var side: Vector3 = sides[i]
		var nrm: Vector3 = side.cross(tg).normalized()
		var w: float = widths[i]
		b.vert(pts[i] - side * w, nrm, col, Vector2(delay, 0.0), Vector2(0.5, hue))
		b.vert(pts[i] + side * w, nrm, col, Vector2(delay, 1.0), Vector2(0.5, hue))
	for i in range(count - 1):
		var i0: int = base + i * 2
		b.quad(i0, i0 + 1, i0 + 3, i0 + 2)


static func _ring(b: Buf, u: Vector3, v: Vector3, radius: float, width: float, segs: int, col: Color, delay: float, hue_step: float) -> void:
	var pts := PackedVector3Array()
	var sides := PackedVector3Array()
	var ws := PackedFloat32Array()
	for i in range(segs + 1):
		var a: float = TAU * float(i) / float(segs)
		var dir: Vector3 = u * cos(a) + v * sin(a)
		pts.append(dir * radius)
		sides.append(dir)
		ws.append(width)
	var base: int = b.verts.size()
	_ribbon(b, pts, sides, ws, col, delay, 0.0)
	for i in range(segs + 1):
		var hue: float = float(i) * hue_step
		b.uv2s[base + i * 2] = Vector2(0.5, hue)
		b.uv2s[base + i * 2 + 1] = Vector2(0.5, hue)


## Soft feathered bar: UV.y across, UV2.x along (both feathered in the shader).
static func _bar(b: Buf, c: Vector3, along: Vector3, across: Vector3, half_len: float, half_w: float, col: Color, delay: float, hue: float) -> void:
	var nrm: Vector3 = across.cross(along).normalized()
	var i0: int = b.vert(c - along * half_len - across * half_w, nrm, col, Vector2(delay, 0.0), Vector2(0.0, hue))
	var i1: int = b.vert(c - along * half_len + across * half_w, nrm, col, Vector2(delay, 1.0), Vector2(0.0, hue))
	var i2: int = b.vert(c + along * half_len + across * half_w, nrm, col, Vector2(delay, 1.0), Vector2(1.0, hue))
	var i3: int = b.vert(c + along * half_len - across * half_w, nrm, col, Vector2(delay, 0.0), Vector2(1.0, hue))
	b.quad(i0, i1, i2, i3)


## Soft glow mote on three orthogonal planes (round dot), or a four-point star.
static func _spark(b: Buf, c: Vector3, size: float, yaw: float, col: Color, delay: float, hue: float, star: bool) -> void:
	var ax := Vector3(cos(yaw), 0.0, sin(yaw))
	var az := Vector3(-sin(yaw), 0.0, cos(yaw))
	var planes: Array[Vector3] = [ax, Vector3.UP, az, Vector3.UP, ax, az]
	for k in range(3):
		var p: Vector3 = planes[k * 2]
		var q: Vector3 = planes[k * 2 + 1]
		if star:
			_bar(b, c, q, p, size, size * 0.16, col, delay, hue)
			_bar(b, c, p, q, size * 0.62, size * 0.13, col, delay, hue)
		else:
			_bar(b, c, q, p, size, size, col, delay, hue)


static func _face(b: Buf, p0: Vector3, p1: Vector3, p2: Vector3, inside: Vector3, col: Color, uv: Vector2, uv2: Vector2) -> void:
	var q1: Vector3 = p1
	var q2: Vector3 = p2
	var n: Vector3 = (p2 - p0).cross(p1 - p0)
	if n.dot((p0 + p1 + p2) / 3.0 - inside) < 0.0:
		q1 = p2
		q2 = p1
		n = -n
	n = n.normalized()
	var i0: int = b.vert(p0, n, col, uv, uv2)
	var i1: int = b.vert(q1, n, col, uv, uv2)
	var i2: int = b.vert(q2, n, col, uv, uv2)
	b.tri(i0, i1, i2)


## Faceted, slightly irregular bipyramid crystal with lighter crown facets.
static func _shard(b: Buf, c: Vector3, axis: Vector3, length: float, radius: float, sides: int, twist: float, col: Color, delay: float, hue: float) -> void:
	var ax: Vector3 = axis.normalized()
	var ref: Vector3 = Vector3.UP
	if absf(ax.dot(ref)) > 0.9:
		ref = Vector3.RIGHT
	var u: Vector3 = ax.cross(ref).normalized()
	var v: Vector3 = ax.cross(u).normalized()
	var top: Vector3 = c + ax * length * 0.62
	var bot: Vector3 = c - ax * length * 0.38
	var ring: Array[Vector3] = []
	for i in range(sides):
		var a: float = TAU * float(i) / float(sides) + twist
		var rr: float = radius * (0.85 + 0.3 * absf(sin(a * 1.7 + twist)))
		ring.append(c + ax * length * 0.06 + (u * cos(a) + v * sin(a)) * rr)
	var light := Color(minf(col.r * 1.25, 1.0), minf(col.g * 1.2, 1.0), minf(col.b * 1.1, 1.0), col.a)
	var dark := Color(col.r * 0.7, col.g * 0.75, col.b * 0.85, col.a)
	for i in range(sides):
		var p0: Vector3 = ring[i]
		var p1: Vector3 = ring[(i + 1) % sides]
		var fh: float = hue + float(i) * 0.07
		_face(b, top, p0, p1, c, light, Vector2(delay, 0.5), Vector2(0.5, fh))
		_face(b, bot, p1, p0, c, dark, Vector2(delay, 0.5), Vector2(0.5, fh + 0.2))


## Small pointed leaf (double-sided via shader) with a brighter midrib tone.
static func _leaf(b: Buf, c: Vector3, basis: Basis, size: float, col: Color, delay: float) -> void:
	var along: Vector3 = basis.z
	var across: Vector3 = basis.x
	var nrm: Vector3 = across.cross(along).normalized()
	var rib := Color(minf(col.r * 1.3, 1.0), minf(col.g * 1.3, 1.0), minf(col.b * 1.2, 1.0), col.a)
	var tip: int = b.vert(c + along * size, nrm, rib, Vector2(delay, 0.5), Vector2(0.88, 0.0))
	var lft: int = b.vert(c - across * size * 0.42 + along * size * 0.05, nrm, col, Vector2(delay, 0.0), Vector2(0.5, 0.0))
	var mid: int = b.vert(c + along * size * 0.1, nrm, rib, Vector2(delay, 0.5), Vector2(0.5, 0.0))
	var rgt: int = b.vert(c + across * size * 0.38 - along * size * 0.02, nrm, col, Vector2(delay, 1.0), Vector2(0.5, 0.0))
	var stem: int = b.vert(c - along * size * 0.75, nrm, rib, Vector2(delay, 0.5), Vector2(0.15, 0.0))
	# Four clockwise-front triangles around the midrib vertex (asymmetric blade).
	b.tri(stem, mid, rgt)
	b.tri(mid, tip, rgt)
	b.tri(stem, lft, mid)
	b.tri(mid, lft, tip)


static func _get_answer_shader() -> Shader:
	if _answer_shader == null:
		_answer_shader = Shader.new()
		_answer_shader.code = """
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled;

uniform float progress = 0.0;
uniform float span = 0.6;
uniform float start_scale = 0.35;
uniform float rise = 0.15;
uniform float swirl = 0.0;
uniform float prism = 0.0;
uniform float intensity = 0.85;
varying float v_env;
varying float v_t;

void vertex() {
	float t = clamp((progress - UV.x) / span, 0.0, 1.0);
	float e = 1.0 - pow(1.0 - t, 3.0);
	float s = mix(start_scale, 1.0, e);
	float ang = swirl * (1.0 - e);
	float cs = cos(ang);
	float sn = sin(ang);
	vec3 p = VERTEX * s;
	p = vec3(p.x * cs - p.z * sn, p.y, p.x * sn + p.z * cs);
	p.y += rise * COLOR.a * e;
	VERTEX = p;
	vec3 n = NORMAL;
	NORMAL = vec3(n.x * cs - n.z * sn, n.y, n.x * sn + n.z * cs);
	v_t = t;
	float live = step(0.0001, progress) * (1.0 - step(0.9999, progress));
	v_env = smoothstep(0.0, 0.12, t) * (1.0 - smoothstep(0.45, 1.0, t)) * live;
}

void fragment() {
	float a = smoothstep(0.0, 0.5, 1.0 - abs(UV.y * 2.0 - 1.0));
	a *= smoothstep(0.0, 0.5, 1.0 - abs(UV2.x * 2.0 - 1.0));
	vec3 col = COLOR.rgb;
	float fres = 1.0 - abs(dot(normalize(NORMAL), normalize(VIEW)));
	vec3 rainbow = 0.6 + 0.4 * cos(6.2831 * (vec3(0.0, 0.33, 0.67) + fres * 0.8 + v_t * 0.6 + UV2.y));
	col = mix(col, col * rainbow * 1.25 + vec3(0.06) * fres, prism);
	ALBEDO = col * intensity;
	ALPHA = clamp(a * v_env, 0.0, 1.0);
}
"""
	return _answer_shader
