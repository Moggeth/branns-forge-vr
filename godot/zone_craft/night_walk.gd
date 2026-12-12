extends RefCounted
# Brann's Forge - Night Walk fairy rooms. Procedural storybook art, all static.
# Room interior (local): floor top y=0, inner walls x=+-7.75, z=+-11.75, ceiling underside y=4.75 (rooms 0,1).

const W: float = 7.75
const L: float = 11.75
const H: float = 4.75

static var _cache: Dictionary = {}

class B:
	var v: PackedVector3Array = PackedVector3Array()
	var n: PackedVector3Array = PackedVector3Array()
	var c: PackedColorArray = PackedColorArray()

	func tri(a: Vector3, b: Vector3, d: Vector3, col: Color) -> void:
		var nn: Vector3 = (b - a).cross(d - a)
		if nn.length_squared() < 1e-12:
			return
		nn = nn.normalized()
		# input counter-clockwise from outside; Godot front faces are clockwise
		v.append(a); v.append(d); v.append(b)
		for i in range(3):
			n.append(nn); c.append(col)

	func quad(a: Vector3, b: Vector3, d: Vector3, e: Vector3, out: Vector3, col: Color) -> void:
		if (b - a).cross(d - a).dot(out) < 0.0:
			var t: Vector3 = b; b = e; e = t
		tri(a, b, d, col); tri(a, d, e, col)

	func both(a: Vector3, b: Vector3, d: Vector3, col: Color) -> void:
		tri(a, b, d, col); tri(a, d, b, col.darkened(0.15))

	func box(ctr: Vector3, size: Vector3, col: Color, bs: Basis = Basis()) -> void:
		var h: Vector3 = size * 0.5
		var ax: Array[Vector3] = [bs.x * h.x, bs.y * h.y, bs.z * h.z]
		for f in range(3):
			var u: Vector3 = ax[(f + 1) % 3]
			var w: Vector3 = ax[(f + 2) % 3]
			for s in [-1.0, 1.0]:
				var o: Vector3 = ax[f] * s
				var shade: Color = col
				if f == 1 and s < 0.0:
					shade = col.darkened(0.25)
				elif f != 1:
					shade = col.darkened(0.08)
				quad(ctr + o - u - w, ctr + o + u - w, ctr + o + u + w, ctr + o - u + w, o, shade)

	func prism(base: Vector3, r0: float, r1: float, h: float, seg: int, col: Color, top: Color, bs: Basis = Basis()) -> void:
		var up: Vector3 = bs.y * h
		for i in range(seg):
			var a0: float = TAU * float(i) / float(seg)
			var a1: float = TAU * float(i + 1) / float(seg)
			var d0: Vector3 = bs.x * cos(a0) + bs.z * sin(a0)
			var d1: Vector3 = bs.x * cos(a1) + bs.z * sin(a1)
			quad(base + d0 * r0, base + d1 * r0, base + up + d1 * r1, base + up + d0 * r1, d0 + d1, col)
			if r1 > 0.001:
				var t: Vector3 = base + up
				var p: Vector3 = t + d0 * r1
				var q: Vector3 = t + d1 * r1
				if (q - t).cross(p - t).dot(bs.y) > 0.0:
					tri(t, q, p, top)
				else:
					tri(t, p, q, top)

	func dome(ctr: Vector3, r: float, hs: float, seg: int, rings: int, rim: Color, crown: Color) -> void:
		for j in range(rings):
			var t0: float = float(j) / float(rings) * PI * 0.5
			var t1: float = float(j + 1) / float(rings) * PI * 0.5
			var col: Color = rim.lerp(crown, float(j) / float(rings))
			for i in range(seg):
				var a0: float = TAU * float(i) / float(seg)
				var a1: float = TAU * float(i + 1) / float(seg)
				var wob0: float = 1.0 + 0.05 * sin(a0 * 5.0)
				var wob1: float = 1.0 + 0.05 * sin(a1 * 5.0)
				var p00: Vector3 = ctr + Vector3(cos(a0) * cos(t0) * r * wob0, sin(t0) * r * hs, sin(a0) * cos(t0) * r * wob0)
				var p10: Vector3 = ctr + Vector3(cos(a1) * cos(t0) * r * wob1, sin(t0) * r * hs, sin(a1) * cos(t0) * r * wob1)
				var p01: Vector3 = ctr + Vector3(cos(a0) * cos(t1) * r * wob0, sin(t1) * r * hs, sin(a0) * cos(t1) * r * wob0)
				var p11: Vector3 = ctr + Vector3(cos(a1) * cos(t1) * r * wob1, sin(t1) * r * hs, sin(a1) * cos(t1) * r * wob1)
				quad(p00, p10, p11, p01, (p00 + p11) * 0.5 - ctr + Vector3.UP * 0.01, col)

static func _shader(key: String, code: String) -> ShaderMaterial:
	if _cache.has(key):
		return _cache[key]
	var sh: Shader = Shader.new()
	sh.code = code
	var m: ShaderMaterial = ShaderMaterial.new()
	m.shader = sh
	_cache[key] = m
	return m

static func _solid_mat() -> StandardMaterial3D:
	if _cache.has("solid"):
		return _cache["solid"]
	var m: StandardMaterial3D = StandardMaterial3D.new()
	m.vertex_color_use_as_albedo = true
	m.roughness = 0.82
	_cache["solid"] = m
	return m

static func _glow_mat() -> ShaderMaterial:
	return _shader("glow", "shader_type spatial; render_mode unshaded, cull_disabled, shadows_disabled;\nvoid fragment(){ vec3 w=(INV_VIEW_MATRIX*vec4(VERTEX,1.0)).xyz; float p=0.72+0.28*sin(TIME*1.6+w.x*1.7+w.z*1.1+w.y*2.3); ALBEDO=COLOR.rgb*p*1.5; }")

static func _wing_mat() -> ShaderMaterial:
	return _shader("wing", "shader_type spatial; render_mode cull_disabled;\nvoid vertex(){ float a=sin(TIME*13.0+NODE_POSITION_WORLD.x*5.0+NODE_POSITION_WORLD.z*3.0)*0.85; float ax=abs(VERTEX.x); VERTEX.y+=ax*sin(a); VERTEX.x=sign(VERTEX.x)*ax*cos(a); }\nvoid fragment(){ ALBEDO=COLOR.rgb; EMISSION=COLOR.rgb*0.7; ROUGHNESS=0.6; }")

static func _water_mat() -> ShaderMaterial:
	return _shader("water", "shader_type spatial; render_mode cull_disabled;\nvoid fragment(){ vec3 w=(INV_VIEW_MATRIX*vec4(VERTEX,1.0)).xyz; float r=sin(w.x*3.1+sin(w.z*1.7+TIME*0.4)*1.6-TIME*0.6)*sin(w.z*2.6-TIME*0.45+sin(w.x*1.3)); float g=pow(max(0.0,r),18.0); float moon=exp(-pow(length(w.xz-NODE_POSITION_WORLD.xz-vec2(-2.0,-6.0))*0.35,2.0)); ALBEDO=mix(vec3(0.012,0.04,0.075),vec3(0.05,0.16,0.24),g*0.5+moon*0.25); EMISSION=vec3(0.06,0.18,0.24)*(g*0.5+moon*0.18); METALLIC=0.2; ROUGHNESS=0.08+g*0.2; SPECULAR=0.8; }")

static func _commit(parent: Node3D, s: B, g: B, pos: Vector3 = Vector3.ZERO) -> MeshInstance3D:
	var mesh: ArrayMesh = ArrayMesh.new()
	for pair in [[s, _solid_mat()], [g, _glow_mat()]]:
		var b: B = pair[0]
		if b == null or b.v.is_empty():
			continue
		var arr: Array = []
		arr.resize(Mesh.ARRAY_MAX)
		arr[Mesh.ARRAY_VERTEX] = b.v
		arr[Mesh.ARRAY_NORMAL] = b.n
		arr[Mesh.ARRAY_COLOR] = b.c
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
		mesh.surface_set_material(mesh.get_surface_count() - 1, pair[1])
	var mi: MeshInstance3D = MeshInstance3D.new()
	mi.mesh = mesh
	mi.position = pos
	parent.add_child(mi)
	return mi

static func _glow_std(col: Color, energy: float) -> StandardMaterial3D:
	var m: StandardMaterial3D = StandardMaterial3D.new()
	m.albedo_color = col.darkened(0.3)
	m.emission_enabled = true
	m.emission = col
	m.emission_energy_multiplier = energy
	m.roughness = 0.35
	return m

static func _light(root: Node3D, pos: Vector3, col: Color, energy: float, rng: float) -> void:
	var l: OmniLight3D = OmniLight3D.new()
	l.position = pos
	l.light_color = col
	l.light_energy = energy
	l.omni_range = rng
	l.shadow_enabled = false
	root.add_child(l)

# ---------- room shell skins ----------
static func _wall(b: B, r: RandomNumberGenerator, a: Vector3, dir: Vector3, length: float, inward: Vector3, height: float, c0: Color, c1: Color) -> void:
	var bs: Basis = Basis(dir, Vector3.UP, inward)
	var y: float = 0.0
	var row: int = 0
	while y < height - 0.01:
		var rh: float = minf(r.randf_range(0.32, 0.5) - float(row) * 0.004, height - y)
		var s: float = 0.0
		if row % 2 == 1:
			s = -r.randf_range(0.2, 0.45)
		while s < length - 0.01:
			var sl: float = r.randf_range(0.55, 1.25)
			var s0: float = maxf(s, 0.0)
			var s1: float = minf(s + sl, length)
			var dp: float = r.randf_range(0.05, 0.11)
			var col: Color = c0.lerp(c1, r.randf()).darkened(r.randf_range(0.0, 0.12) + float(row) * 0.012)
			if s1 - s0 > 0.08:
				b.box(a + dir * ((s0 + s1) * 0.5) + Vector3.UP * (y + rh * 0.5) + inward * (0.02 + dp * 0.5), Vector3(s1 - s0 - 0.035, rh - 0.035, dp), col, bs)
			s += sl
		y += rh
		row += 1
	b.box(a + dir * (length * 0.5) + Vector3.UP * 0.01 + inward * 0.01, Vector3(length, 0.02, 0.02), c0.darkened(0.6), bs)
	b.box(a + dir * (length * 0.5) + Vector3.UP * (height * 0.5) + inward * 0.012, Vector3(length, height, 0.01), c0.darkened(0.7), bs)

static func _shell(b: B, r: RandomNumberGenerator, h: float, c0: Color, c1: Color) -> void:
	_wall(b, r, Vector3(-W, 0, -L), Vector3.RIGHT, W * 2.0, Vector3.BACK, h, c0, c1)
	_wall(b, r, Vector3(W, 0, L), Vector3.LEFT, W * 2.0, Vector3.FORWARD, h, c0, c1)
	_wall(b, r, Vector3(-W, 0, L), Vector3.FORWARD, L * 2.0, Vector3.RIGHT, h, c0, c1)
	_wall(b, r, Vector3(W, 0, -L), Vector3.BACK, L * 2.0, Vector3.LEFT, h, c0, c1)

static func _flags(b: B, r: RandomNumberGenerator, hx: float, hz: float, c0: Color, c1: Color, skip_x: float, skip_z: float) -> void:
	b.box(Vector3(0, 0.004, 0), Vector3(hx * 2.0, 0.008, hz * 2.0), c0.darkened(0.65))
	var z: float = -hz
	while z < hz - 0.05:
		var d: float = minf(r.randf_range(0.7, 1.1), hz - z)
		var x: float = -hx - r.randf_range(0.0, 0.5)
		while x < hx - 0.05:
			var w: float = r.randf_range(0.6, 1.3)
			var x0: float = maxf(x, -hx)
			var x1: float = minf(x + w, hx)
			var cx: float = (x0 + x1) * 0.5
			var cz: float = z + d * 0.5
			if x1 - x0 > 0.06 and (absf(cx) > skip_x or absf(cz) > skip_z):
				var th: float = r.randf_range(0.02, 0.045)
				var col: Color = c0.lerp(c1, r.randf()).darkened(r.randf_range(0.0, 0.15))
				b.box(Vector3(cx, th * 0.5, cz), Vector3(x1 - x0 - 0.05, th, d - 0.05), col, Basis(Vector3.UP, r.randf_range(-0.03, 0.03)))
			x += w
		z += d

static func _ceiling(b: B, beam: Color, plank: Color) -> void:
	b.box(Vector3(0, H - 0.03, 0), Vector3(W * 2.0, 0.04, L * 2.0), plank)
	for i in range(9):
		var z: float = -L + 1.3 + float(i) * 2.65
		b.box(Vector3(0, H - 0.2, z), Vector3(W * 2.0 - 0.02, 0.3, 0.28), beam)
		for s in [-1.0, 1.0]:
			b.box(Vector3(s * (W - 0.35), H - 0.55, z), Vector3(0.5, 0.12, 0.22), beam.darkened(0.15), Basis(Vector3.BACK, s * 0.6))

# ---------- small props ----------
static func _lantern(s: B, g: B, top: Vector3, drop: float, col: Color) -> void:
	s.box(top - Vector3(0, drop * 0.5, 0), Vector3(0.015, drop, 0.015), Color("2a2a2c"))
	var c: Vector3 = top - Vector3(0, drop + 0.18, 0)
	s.prism(c + Vector3(0, 0.15, 0), 0.13, 0.03, 0.12, 6, Color("4a3a2a"), Color("4a3a2a"))
	s.prism(c - Vector3(0, 0.17, 0), 0.04, 0.12, 0.03, 6, Color("4a3a2a"), Color("4a3a2a"))
	for i in range(6):
		var a: float = TAU * float(i) / 6.0
		s.box(c + Vector3(cos(a) * 0.11, 0, sin(a) * 0.11), Vector3(0.018, 0.3, 0.018), Color("3a2c22"))
	g.prism(c - Vector3(0, 0.14, 0), 0.085, 0.085, 0.28, 6, col, col)

static func _fern(g: B, s: B, base: Vector3, r: RandomNumberGenerator, col: Color) -> void:
	for i in range(7):
		var a: float = float(i) * 2.4 + r.randf()
		var d: Vector3 = Vector3(cos(a), 0, sin(a))
		var side: Vector3 = d.cross(Vector3.UP) * 0.07
		var ln: float = r.randf_range(0.45, 0.8)
		var mid: Vector3 = base + d * ln * 0.55 + Vector3.UP * ln * 0.55
		var tip: Vector3 = base + d * ln + Vector3.UP * ln * 0.35
		s.both(base, mid + side, mid - side, col.darkened(0.2))
		s.both(mid - side, mid + side, tip, col)
	if g != null:
		g.prism(base, 0.012, 0.0, 0.35, 3, Color("b8ffd8"), Color("b8ffd8"))

static func _crystal(g: B, base: Vector3, h: float, r: float, col: Color, tilt: float) -> void:
	var bs: Basis = Basis(Vector3.BACK, tilt) * Basis(Vector3.UP, tilt * 3.0)
	g.prism(base, r, r * 0.8, h * 0.75, 6, col, col, bs)
	g.prism(base + bs.y * h * 0.75, r * 0.8, 0.0, h * 0.25, 6, col.lightened(0.3), col, bs)

# ---------- rooms ----------
static func dress(root: Node3D, index: int) -> void:
	var r: RandomNumberGenerator = RandomNumberGenerator.new()
	r.seed = 7019 + index * 131
	var s: B = B.new()
	var g: B = B.new()
	if index == 0:
		_flags(s, r, W, L, Color("3d4a44"), Color("56645a"), 0.0, 0.0)
		_shell(s, r, H, Color("3a4250"), Color("4f5a5a"))
		s.box(Vector3(0, H - 0.03, 0), Vector3(W * 2.0, 0.04, L * 2.0), Color("1c2430"))
		for i in range(8):
			var z: float = -L + 1.4 + float(i) * 3.0
			for sd in [-1.0, 1.0]:
				var prev: Vector3 = Vector3(sd * (W - 0.1), 0.0, z)
				for k in range(12):
					var t: float = float(k + 1) / 12.0
					var p: Vector3 = Vector3(sd * (W - 0.15 - sin(t * PI) * 0.6 - t * t * (W - 1.0)), sin(t * PI * 0.5) * (H - 0.15), z + sin(t * 4.0 + float(i)) * 0.2)
					var d: Vector3 = p - prev
					var bs: Basis = Basis(d.cross(Vector3.FORWARD).normalized(), d.normalized(), d.normalized().cross(d.cross(Vector3.FORWARD).normalized()))
					s.prism(prev, 0.16 - t * 0.1, 0.15 - t * 0.1, d.length() + 0.04, 6, Color("4a3a2e").darkened(t * 0.3), Color("3a2c22"), bs)
					prev = p
				if i % 2 == 0:
					_lantern(s, g, Vector3(sd * 3.2, H - 0.05, z), 1.0 + r.randf() * 0.9, Color("ffc87a"))
			for k in range(4):
				var fb: Vector3 = Vector3((W - 0.6) * (1.0 if k % 2 == 0 else -1.0) * r.randf_range(0.85, 1.0), 0.03, z + r.randf_range(-1.2, 1.2))
				_fern(g if k == 0 else null, s, fb, r, Color("3f6a52"))
		for i in range(26):
			var a: float = float(i) * 2.399
			var p: Vector3 = Vector3(cos(a) * r.randf_range(5.6, 7.3), 0.02, sin(a) * 10.5 * r.randf())
			_crystal(g, p, r.randf_range(0.12, 0.28), 0.03, Color("7fe0ff").lerp(Color("c8a0ff"), r.randf()), r.randf_range(-0.4, 0.4))
		_light(root, Vector3(0, 3.2, 0), Color("ffcf94"), 0.55, 13.0)
		_light(root, Vector3(0, 1.6, -6), Color("8fd0ff"), 0.4, 9.0)
	elif index == 1:
		_flags(s, r, W, L, Color("3b2c24"), Color("5a4232"), 1.1, 99.0)
		for i in range(23):
			s.box(Vector3(0, 0.015, -L + 0.5 + float(i)), Vector3(2.0, 0.03, 0.96), Color("4b2a3a").lerp(Color("5e3044"), float(i % 2)))
			g.box(Vector3(0.9, 0.032, -L + 0.5 + float(i)), Vector3(0.04, 0.004, 0.7), Color("e8c070"))
			g.box(Vector3(-0.9, 0.032, -L + 0.5 + float(i)), Vector3(0.04, 0.004, 0.7), Color("e8c070"))
		_shell(s, r, H, Color("3b3640"), Color("4e4850"))
		_ceiling(s, Color("3a2a20"), Color("221a18"))
		# shelving skins over collision solids (1.3 x 2.4 x 2.5)
		for sx in [-6.0, 6.0]:
			for sz in [-7.0, -3.0, 1.0]:
				var fx: float = -signf(sx)
				var wood: Color = Color("4a3020")
				s.box(Vector3(sx, 1.2, sz), Vector3(1.36, 2.46, 2.56), wood.darkened(0.3))
				s.box(Vector3(sx, 2.47, sz), Vector3(1.48, 0.1, 2.7), wood)
				for zz in [-1.25, 1.25]:
					s.box(Vector3(sx + fx * 0.69, 1.2, sz + zz), Vector3(0.08, 2.4, 0.1), wood.lightened(0.08))
				for k in range(4):
					var y: float = 0.12 + float(k) * 0.72
					s.box(Vector3(sx + fx * 0.69, y, sz), Vector3(0.1, 0.06, 2.5), wood.lightened(0.1))
					if k == 3:
						break
					var z: float = sz - 1.15
					while z < sz + 1.1:
						var bw: float = r.randf_range(0.05, 0.11)
						var bh: float = r.randf_range(0.42, 0.62)
						var lean: float = 0.0
						if r.randf() < 0.08:
							lean = 0.25
						var bc: Color = [Color("6a2a2a"), Color("2a4a6a"), Color("3a5a3a"), Color("7a5a2a"), Color("4a3060")][r.randi() % 5]
						s.box(Vector3(sx + fx * 0.55, y + 0.03 + bh * 0.5, z + bw * 0.5), Vector3(0.26, bh, bw - 0.008), bc.darkened(r.randf() * 0.3), Basis(Vector3.RIGHT, lean))
						if r.randf() < 0.3:
							g.box(Vector3(sx + fx * 0.685, y + 0.03 + bh * 0.7, z + bw * 0.5), Vector3(0.004, 0.02, bw * 0.7), Color("e0b860"))
						z += bw + 0.004
						if r.randf() < 0.05:
							_crystal(g, Vector3(sx + fx * 0.5, y + 0.03, z + 0.1), 0.22, 0.04, Color("8ad8ff"), 0.2)
							z += 0.25
		# gate side walls (solids x 2..8, centre y 1.7, z -7, depth .3)
		for sd in [-1.0, 1.0]:
			for face in [1.0, -1.0]:
				_wall(s, r, Vector3(sd * 2.0, 0.0, -7.0 + face * 0.15), Vector3(sd, 0, 0), 5.75, Vector3(0, 0, face), 3.4, Color("3e4a5a"), Color("566272"))
			s.box(Vector3(sd * 4.9, 3.52, -7.0), Vector3(5.8, 0.24, 0.5), Color("5a6478"))
			s.box(Vector3(sd * 2.25, 1.7, -7.0), Vector3(0.5, 3.6, 0.56), Color("5c6880"))
			s.prism(Vector3(sd * 2.25, 3.5, -7.0), 0.26, 0.0, 0.5, 4, Color("5c6880"), Color("5c6880"))
			g.dome(Vector3(sd * 2.25, 4.0, -7.0), 0.1, 1.0, 8, 3, Color("9fd8ff"), Color("ffffff"))
		# vault treasures
		s.box(Vector3(0, 0.3, -10.4), Vector3(1.4, 0.6, 0.8), Color("5a3820"))
		s.box(Vector3(0, 0.66, -10.62), Vector3(1.44, 0.14, 0.4), Color("6a4428"), Basis(Vector3.RIGHT, -0.9))
		for k in [-0.6, 0.0, 0.6]:
			s.box(Vector3(k, 0.31, -10.4), Vector3(0.06, 0.64, 0.84), Color("b08a40"))
		for i in range(60):
			var a: float = float(i) * 2.399
			var rr: float = sqrt(float(i) / 60.0) * 1.2
			var cp: Vector3 = Vector3(cos(a) * rr, 0.0, -10.0 + sin(a) * rr * 0.6)
			var hh: float = (1.2 - rr) * 0.3
			g.prism(cp + Vector3(0, hh, 0), 0.06, 0.06, 0.015, 7, Color("e8b850").darkened(r.randf() * 0.4), Color("ffd870"), Basis(Vector3.RIGHT, r.randf_range(-0.4, 0.4)))
		for i in range(7):
			var cp: Vector3 = Vector3(-2.6 + float(i) * 0.85, 0.0, -11.0 + absf(float(i) - 3.0) * 0.2)
			_crystal(g, cp, r.randf_range(0.4, 0.9), 0.08, Color("9ed9df").lerp(Color("b48cff"), float(i) / 6.0), r.randf_range(-0.25, 0.25))
		_light(root, Vector3(0, 3.6, 2.0), Color("ffd9a0"), 0.5, 12.0)
		_light(root, Vector3(0, 1.4, -9.8), Color("a8c8ff"), 0.6, 5.0)
	else:
		var ring: B = s
		_flags(ring, r, W, L, Color("4a5260"), Color("68707a"), 7.0, 9.5)
		_shell(s, r, 5.0, Color("444c5c"), Color("5c6474"))
		for sd in [-1.0, 1.0]:
			for i in range(7):
				var z: float = -L + 1.0 + float(i) * 3.6
				s.box(Vector3(sd * (W - 0.25), 2.5, z), Vector3(0.45, 5.0, 0.45), Color("6a7282"))
				s.box(Vector3(sd * (W - 0.25), 5.05, z), Vector3(0.6, 0.12, 0.6), Color("7a8292"))
				g.prism(Vector3(sd * (W - 0.52), 1.9, z), 0.0, 0.06, 0.12, 6, Color("9fe8ff"), Color("dffaff"))
		var water: MeshInstance3D = MeshInstance3D.new()
		var pm: PlaneMesh = PlaneMesh.new()
		pm.size = Vector2(14.0, 19.0)
		water.mesh = pm
		water.position = Vector3(0, 0.03, 0)
		water.material_override = _water_mat()
		root.add_child(water)
		for i in range(40):
			var a: float = float(i) * 2.399
			var p: Vector3 = Vector3(cos(a) * r.randf_range(3.6, 6.6), 0.045, sin(a) * r.randf_range(1.0, 9.0))
			var rad: float = r.randf_range(0.18, 0.4)
			s.prism(p, rad, rad, 0.012, 9, Color("2c5848"), Color("3e7258").darkened(r.randf() * 0.3))
			if i % 4 == 0:
				for k in range(6):
					var pa: float = TAU * float(k) / 6.0
					var tip: Vector3 = p + Vector3(cos(pa) * 0.14, 0.13, sin(pa) * 0.14)
					var sd2: Vector3 = Vector3(-sin(pa), 0, cos(pa)) * 0.05
					g.both(p + Vector3(0, 0.03, 0) - sd2, p + Vector3(0, 0.03, 0) + sd2, tip, Color("ffe0f4"))
				g.dome(p + Vector3(0, 0.03, 0), 0.05, 1.2, 6, 2, Color("ffd890"), Color("fff4c0"))
		for i in range(24):
			var a: float = float(i) * 2.399
			var base: Vector3 = Vector3(signf(cos(a)) * r.randf_range(6.6, 7.4), 0.0, r.randf_range(-10.5, 10.5))
			for k in range(5):
				var ht: float = r.randf_range(0.6, 1.3)
				var top: Vector3 = base + Vector3(r.randf_range(-0.12, 0.12), ht, r.randf_range(-0.12, 0.12))
				s.both(base + Vector3(-0.02, 0, 0), base + Vector3(0.02, 0, 0), top, Color("3a5a50"))
				if k == 0:
					g.prism(top, 0.02, 0.0, 0.06, 4, Color("aef0ff"), Color("aef0ff"))
		for i in range(70):
			var a: float = float(i) * 2.399
			var el: float = r.randf_range(0.25, 1.3)
			var p: Vector3 = Vector3(cos(a) * cos(el) * 22.0, 6.0 + sin(el) * 14.0, sin(a) * cos(el) * 22.0)
			var sz: float = r.randf_range(0.04, 0.12)
			g.box(p, Vector3(sz, sz, sz), Color("cfe4ff").lerp(Color("ffe2b0"), r.randf()), Basis(Vector3(0.3, 1, 0.2).normalized(), r.randf() * 3.0))
		g.dome(Vector3(-6.0, 12.0, -20.0), 1.6, 1.0, 16, 5, Color("d8e8ff"), Color("ffffff"))
		_light(root, Vector3(-3, 6, -6), Color("a8c8ff"), 0.6, 18.0)
		_light(root, Vector3(0, 1.0, 2.0), Color("80e0ff"), 0.25, 8.0)
	_commit(root, s, g)

# ---------- interactive pieces ----------
static func gate(n: Node3D) -> void:
	var s: B = B.new()
	var g: B = B.new()
	var wood: Color = Color("3c4a64")
	for face in [1.0, -1.0]:
		var z: float = 0.15 * face
		for k in range(6):
			var x: float = -1.67 + float(k) * 0.667
			s.box(Vector3(x, -0.1, z + face * 0.02), Vector3(0.64, 3.2, 0.04), wood.lightened(float(k % 2) * 0.05))
		for y in [-1.3, 1.1]:
			s.box(Vector3(0, y, z + face * 0.05), Vector3(3.9, 0.12, 0.04), Color("8a7448"))
		for k in range(12):
			var a: float = PI * float(k) / 11.0
			var p: Vector3 = Vector3(cos(a) * 1.85, 1.15 + sin(a) * 0.45, z + face * 0.05)
			s.box(p, Vector3(0.3, 0.12, 0.05), Color("8a7448"), Basis(Vector3.BACK, a + PI * 0.5))
		for k in range(9):
			var x: float = -1.6 + float(k) * 0.4
			g.box(Vector3(x, -0.85, z + face * 0.08), Vector3(0.08, 0.08, 0.01), Color("9fe0ff"), Basis(Vector3.BACK, PI * 0.25))
	for sd in [-1.0, 1.0]:
		s.box(Vector3(sd * 1.95, 0, 0), Vector3(0.12, 3.4, 0.4), Color("6a5a40"))
	_commit(n, s, g)

static func cap(root: Node3D, pos: Vector3) -> MeshInstance3D:
	var s: B = B.new()
	var r: RandomNumberGenerator = RandomNumberGenerator.new()
	r.seed = int(pos.x * 97.0 + pos.z * 31.0)
	var lean: float = r.randf_range(-0.12, 0.12)
	s.prism(pos, 0.16, 0.1, 0.12, 8, Color("4a5a4a"), Color("4a5a4a"))
	s.prism(pos + Vector3(0, 0.1, 0), 0.1, 0.07, 0.72, 8, Color("c8c8b0"), Color("c8c8b0"), Basis(Vector3.BACK, lean))
	s.prism(pos + Vector3(0, 0.5, 0), 0.11, 0.08, 0.05, 8, Color("e0dcc8"), Color("e0dcc8"))
	for k in range(3):
		var a: float = float(k) * 2.1 + r.randf()
		var bp: Vector3 = pos + Vector3(cos(a) * 0.3, 0, sin(a) * 0.3)
		s.prism(bp, 0.03, 0.025, 0.12, 6, Color("b8b4a0"), Color("b8b4a0"))
		s.dome(bp + Vector3(0, 0.12, 0), 0.07, 0.6, 8, 2, Color("6a5a8a"), Color("8a7ab0"))
	_commit(root, s, null)
	var c: B = B.new()
	c.dome(Vector3.ZERO, 0.5, 0.42, 14, 5, Color("d8e4ff"), Color("ffffff"))
	c.prism(Vector3(0, -0.02, 0), 0.47, 0.47, 0.02, 14, Color("9aa8c8"), Color("9aa8c8"))
	for d in range(6):
		var a: float = float(d) * 2.4
		c.dome(Vector3(cos(a) * 0.26, 0.17 - absf(sin(a)) * 0.02, sin(a) * 0.26), 0.05, 0.5, 6, 1, Color("ffffff"), Color("ffffff"))
	var mi: MeshInstance3D = _commit(root, c, null, pos + Vector3.UP * 0.86)
	mi.mesh.surface_set_material(0, null)
	var cm: StandardMaterial3D = _glow_std(Color("6fc0ff"), 0.6)
	cm.vertex_color_use_as_albedo = true
	mi.material_override = cm
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return mi

static func seal(n: Node3D, index: int) -> MeshInstance3D:
	var s: B = B.new()
	var g: B = B.new()
	var stone: Color = Color("4c5668")
	s.prism(Vector3(0, -1.5, 0), 0.55, 0.5, 0.15, 8, stone.darkened(0.2), stone)
	s.prism(Vector3(0, -1.35, 0), 0.3, 0.22, 0.8, 8, stone, stone)
	s.prism(Vector3(0, -0.55, 0), 0.22, 0.42, 0.18, 8, stone.lightened(0.1), stone.lightened(0.15))
	for k in range(3 + index):
		var a: float = TAU * float(k) / float(3 + index)
		g.box(Vector3(cos(a) * 0.48, -1.42, sin(a) * 0.48), Vector3(0.1, 0.012, 0.03), Color("8ad8ff"), Basis(Vector3.UP, -a))
		s.box(Vector3(cos(a) * 0.36, -0.15, sin(a) * 0.36), Vector3(0.04, 0.4, 0.04), Color("b09050"), Basis(Vector3(-sin(a), 0, cos(a)), 0.35))
	for k in range(24):
		var a0: float = TAU * float(k) / 24.0
		var p: Vector3 = Vector3(cos(a0) * 0.42, sin(a0) * 0.42, -0.1)
		g.box(p, Vector3(0.11, 0.022, 0.02), Color("6aa8d8"), Basis(Vector3.BACK, a0 + PI * 0.5))
	_commit(n, s, g)
	var j: B = B.new()
	var hue: Color = [Color("8ab0ff"), Color("c08aff"), Color("8affd8")][index % 3]
	j.prism(Vector3(0, -0.05, 0), 0.0, 0.16, 0.2, 6, hue, hue)
	j.prism(Vector3(0, 0.15, 0), 0.16, 0.0, 0.32, 6, hue.lightened(0.3), hue)
	var mi: MeshInstance3D = _commit(n, j, null)
	mi.mesh.surface_set_material(0, null)
	var m: StandardMaterial3D = _glow_std(hue, 0.4)
	m.vertex_color_use_as_albedo = true
	m.metallic = 0.3
	mi.material_override = m
	return mi

static func step(root: Node3D, pos: Vector3) -> MeshInstance3D:
	var s: B = B.new()
	var r: RandomNumberGenerator = RandomNumberGenerator.new()
	r.seed = int(pos.z * 113.0 + 7.0)
	s.box(pos + Vector3(0, -0.02, 0), Vector3(1.39, 0.2, 1.54), Color("3a4656"), Basis(Vector3.UP, r.randf_range(-0.02, 0.02)))
	s.box(pos + Vector3(0, 0.07, 0), Vector3(1.3, 0.03, 1.45), Color("56647a"))
	for k in range(8):
		var a: float = TAU * float(k) / 8.0 + r.randf()
		s.dome(pos + Vector3(cos(a) * 0.68, -0.06, sin(a) * 0.74), r.randf_range(0.08, 0.16), 0.7, 6, 2, Color("2a4a40"), Color("3a6050"))
	_commit(root, s, null)
	var rn: B = B.new()
	for k in range(20):
		var a: float = TAU * float(k) / 20.0
		rn.box(Vector3(cos(a) * 0.44, 0, sin(a) * 0.44), Vector3(0.14, 0.01, 0.03), Color("ffffff"), Basis(Vector3.UP, -a + PI * 0.5))
	for k in range(5):
		var a: float = TAU * float(k) / 5.0
		rn.box(Vector3(cos(a) * 0.18, 0, sin(a) * 0.18), Vector3(0.3, 0.01, 0.03), Color("ffffff"), Basis(Vector3.UP, -a))
	var mi: MeshInstance3D = _commit(root, rn, null, pos + Vector3.UP * 0.095)
	mi.mesh.surface_set_material(0, null)
	mi.material_override = _glow_std(Color("70c8e8"), 0.3)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return mi

static func moth(root: Node3D, pos: Vector3) -> Node3D:
	var n: Node3D = Node3D.new()
	n.position = pos
	root.add_child(n)
	var body: B = B.new()
	body.dome(Vector3(0, 0, 0.02), 0.022, 1.0, 6, 2, Color("d8c8a8"), Color("fff0d0"))
	body.prism(Vector3(0, 0, 0.02), 0.018, 0.006, 0.09, 6, Color("c8b898"), Color("c8b898"), Basis(Vector3.RIGHT, -PI * 0.5))
	for sd in [-1.0, 1.0]:
		body.box(Vector3(sd * 0.012, 0.02, 0.06), Vector3(0.004, 0.004, 0.05), Color("e8d8b8"), Basis(Vector3.UP, sd * 0.4))
	_commit(n, null, body)
	var w: B = B.new()
	for sd in [-1.0, 1.0]:
		var o: Vector3 = Vector3(sd * 0.01, 0, 0.0)
		w.both(o, o + Vector3(sd * 0.11, 0.0, 0.05), o + Vector3(sd * 0.09, 0.0, -0.03), Color("bfe8ff"))
		w.both(o, o + Vector3(sd * 0.09, 0.0, -0.03), o + Vector3(sd * 0.05, 0.0, -0.08), Color("e0c8ff"))
	var wm: MeshInstance3D = _commit(n, w, null)
	wm.mesh.surface_set_material(0, _wing_mat())
	return n
