extends RefCounted
# Brann's Forge - Quarry / Crystal Hollow mineral art.
# Procedural ArrayMesh construction. Local space: Y up, front +Z, meters.
# Public: ore(n, kind, color, variant), bridge(n), path(n, start, end, color).
# Visual only: no colliders, gameplay, labels or audio.

static var _cache: Dictionary = {}
static var _mats: Dictionary = {}

const GLINT_CODE: String = """
shader_type spatial;
render_mode blend_mix, cull_back, diffuse_burley, specular_schlick_ggx;
uniform vec4 accent : source_color = vec4(1.0);
uniform float metal = 0.5;
uniform float rough = 0.3;
uniform float glow = 0.2;
varying vec3 wp;
void vertex() {
	wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}
void fragment() {
	ALBEDO = pow(COLOR.rgb, vec3(2.2));
	METALLIC = metal;
	ROUGHNESS = rough;
	vec3 p = wp * 6.0;
	float s = sin(p.x * 1.7 + TIME * 0.8) * sin(p.y * 2.3 - TIME * 0.6) * sin(p.z * 1.9 + TIME * 0.45);
	float g = pow(max(s, 0.0), 14.0);
	float fr = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.0);
	EMISSION = accent.rgb * (glow * COLOR.a + g * 0.45 * COLOR.a + fr * 0.08);
}
"""

const GLOW_CODE: String = """
shader_type spatial;
render_mode blend_mix, cull_back;
varying vec3 wp;
void vertex() {
	wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}
void fragment() {
	vec3 c = pow(COLOR.rgb, vec3(2.2));
	float f = 0.93 + 0.05 * sin(TIME * 2.1 + wp.x * 3.0) + 0.02 * sin(TIME * 5.3 + wp.z);
	ALBEDO = c * 0.35;
	ROUGHNESS = 0.35;
	EMISSION = c * 2.4 * f * COLOR.a;
}
"""


# ---------------------------------------------------------------- buffer
class Buf:
	var v: PackedVector3Array = PackedVector3Array()
	var nr: PackedVector3Array = PackedVector3Array()
	var c: PackedColorArray = PackedColorArray()

	func tri(a: Vector3, p: Vector3, q: Vector3, ca: Color, cp: Color, cq: Color, out: Vector3) -> void:
		var nn: Vector3 = (p - a).cross(q - a)
		if nn.length_squared() < 1e-14:
			return
		nn = nn.normalized()
		if nn.dot(out) < 0.0:
			nn = -nn
			v.append(a); v.append(p); v.append(q)
			c.append(ca); c.append(cp); c.append(cq)
		else:
			v.append(a); v.append(q); v.append(p)
			c.append(ca); c.append(cq); c.append(cp)
		nr.append(nn); nr.append(nn); nr.append(nn)

	func quad(a: Vector3, b: Vector3, d: Vector3, e: Vector3, ca: Color, cb: Color, cd: Color, ce: Color, out: Vector3) -> void:
		tri(a, b, d, ca, cb, cd, out)
		tri(a, d, e, ca, cd, ce, out)

	func commit(mesh: ArrayMesh, mat: Material) -> void:
		if v.size() == 0:
			return
		var arr: Array = []
		arr.resize(Mesh.ARRAY_MAX)
		arr[Mesh.ARRAY_VERTEX] = v
		arr[Mesh.ARRAY_NORMAL] = nr
		arr[Mesh.ARRAY_COLOR] = c
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
		mesh.surface_set_material(mesh.get_surface_count() - 1, mat)


# ---------------------------------------------------------------- helpers
static func _col(hex: String, fallback: Color) -> Color:
	if Color.html_is_valid(hex):
		return Color.html(hex)
	return fallback


static func _sh(col: Color, f: float) -> Color:
	return Color(clampf(col.r * f, 0.0, 1.0), clampf(col.g * f, 0.0, 1.0), clampf(col.b * f, 0.0, 1.0), col.a)


static func _a(col: Color, alpha: float) -> Color:
	return Color(col.r, col.g, col.b, alpha)


static func _basis_y(up: Vector3) -> Basis:
	var y: Vector3 = up.normalized()
	var ref: Vector3 = Vector3(0.0, 0.0, 1.0)
	if absf(y.dot(ref)) > 0.92:
		ref = Vector3(1.0, 0.0, 0.0)
	var x: Vector3 = y.cross(ref).normalized()
	var z: Vector3 = x.cross(y)
	return Basis(x, y, z)


static func _prof_r(prof: PackedVector2Array, y: float) -> float:
	for i in range(prof.size() - 1):
		if y <= prof[i + 1].y:
			var t: float = clampf((y - prof[i].y) / maxf(prof[i + 1].y - prof[i].y, 0.0001), 0.0, 1.0)
			return lerpf(prof[i].x, prof[i + 1].x, t)
	return prof[prof.size() - 1].x


static func _matte() -> StandardMaterial3D:
	if _mats.has("matte"):
		return _mats["matte"] as StandardMaterial3D
	var m: StandardMaterial3D = StandardMaterial3D.new()
	m.vertex_color_use_as_albedo = true
	m.vertex_color_is_srgb = true
	m.roughness = 0.9
	m.metallic_specular = 0.35
	_mats["matte"] = m
	return m


static func _shader(key: String, code: String) -> Shader:
	if _mats.has(key):
		return _mats[key] as Shader
	var sh: Shader = Shader.new()
	sh.code = code
	_mats[key] = sh
	return sh


static func _glint(acc: Color, metal: float, rough: float, glow: float) -> ShaderMaterial:
	var key: String = "glint_%s_%.2f_%.2f_%.2f" % [acc.to_html(false), metal, rough, glow]
	if _mats.has(key):
		return _mats[key] as ShaderMaterial
	var m: ShaderMaterial = ShaderMaterial.new()
	m.shader = _shader("glint_shader", GLINT_CODE)
	m.set_shader_parameter("accent", acc)
	m.set_shader_parameter("metal", metal)
	m.set_shader_parameter("rough", rough)
	m.set_shader_parameter("glow", glow)
	_mats[key] = m
	return m


static func _glow() -> ShaderMaterial:
	if _mats.has("glow"):
		return _mats["glow"] as ShaderMaterial
	var m: ShaderMaterial = ShaderMaterial.new()
	m.shader = _shader("glow_shader", GLOW_CODE)
	_mats["glow"] = m
	return m


# ---------------------------------------------------------------- primitives
# Faceted lathe: prof = (radius, height) rings bottom->top; cols one per ring.
static func _lathe(b: Buf, xf: Transform3D, prof: PackedVector2Array, sides: int, rng: RandomNumberGenerator, jit: float, aj: float, cols: PackedColorArray, stain: Color, stain_p: float, cap_bottom: bool) -> void:
	var rings: int = prof.size()
	var phase: float = rng.randf() * TAU
	var grid: Array[PackedVector3Array] = []
	for i in range(rings):
		var ring: PackedVector3Array = PackedVector3Array()
		var r: float = prof[i].x
		for s in range(sides):
			var ang: float = phase + TAU * (float(s) + rng.randf_range(-aj, aj)) / float(sides)
			var rr: float = r * (1.0 + rng.randf_range(-jit, jit))
			var yy: float = prof[i].y + rng.randf_range(-jit, jit) * 0.3 * r
			ring.append(xf * Vector3(cos(ang) * rr, yy, sin(ang) * rr))
		grid.append(ring)
	for i in range(rings - 1):
		var d2: Vector2 = prof[i + 1] - prof[i]
		var on: Vector2 = Vector2(d2.y, -d2.x)
		var lo: PackedVector3Array = grid[i]
		var hi: PackedVector3Array = grid[i + 1]
		for s in range(sides):
			var s2: int = (s + 1) % sides
			var ang2: float = phase + TAU * (float(s) + 0.5) / float(sides)
			var out: Vector3 = xf.basis * Vector3(cos(ang2) * on.x, on.y, sin(ang2) * on.x)
			var f: float = rng.randf_range(0.86, 1.1)
			var c0: Color = _sh(cols[i], f)
			var c1: Color = _sh(cols[i + 1], f)
			if rng.randf() < stain_p:
				var k: float = rng.randf_range(0.35, 0.75)
				c0 = c0.lerp(_a(stain, c0.a), k * 0.7)
				c1 = c1.lerp(_a(stain, c1.a), k)
			b.quad(lo[s], lo[s2], hi[s2], hi[s], c0, c0, c1, c1, out)
	var last: int = rings - 1
	if prof[last].x > 0.001:
		var top: Vector3 = xf * Vector3(0.0, prof[last].y + prof[last].x * 0.15, 0.0)
		var up: Vector3 = xf.basis * Vector3.UP
		var tc: Color = _sh(cols[last], 1.05)
		var tr: PackedVector3Array = grid[last]
		for s in range(sides):
			b.tri(tr[s], tr[(s + 1) % sides], top, tc, tc, tc, up)
	if cap_bottom:
		var bot: Vector3 = xf * Vector3(0.0, prof[0].y - 0.01, 0.0)
		var dn: Vector3 = xf.basis * Vector3.DOWN
		var bc: Color = _sh(cols[0], 0.6)
		var br: PackedVector3Array = grid[0]
		for s in range(sides):
			b.tri(br[s], br[(s + 1) % sides], bot, bc, bc, bc, dn)


# Hexagonal-ish crystal prism with skewed termination; alpha drives glow.
static func _prism(b: Buf, base: Vector3, dir: Vector3, rad: float, length: float, sides: int, cb: Color, ct: Color, rng: RandomNumberGenerator) -> void:
	var bs: Basis = _basis_y(dir) * Basis(Vector3.UP, rng.randf() * TAU)
	var ring0: PackedVector3Array = PackedVector3Array()
	var ring1: PackedVector3Array = PackedVector3Array()
	var h1: float = length * rng.randf_range(0.66, 0.78)
	for s in range(sides):
		var ang: float = TAU * float(s) / float(sides)
		var rr: float = rad * rng.randf_range(0.9, 1.08)
		ring0.append(base + bs * Vector3(cos(ang) * rr * 0.82, -length * 0.15, sin(ang) * rr * 0.82))
		ring1.append(base + bs * Vector3(cos(ang) * rr, h1, sin(ang) * rr))
	var apex: Vector3 = base + bs * Vector3(rad * rng.randf_range(-0.3, 0.3), length, rad * rng.randf_range(-0.3, 0.3))
	var cm: Color = _a(cb.lerp(ct, 0.55), 0.45)
	var c0: Color = _a(cb, 0.12)
	var c2: Color = _a(ct, 1.0)
	var axis: Vector3 = bs.y.normalized()
	for s in range(sides):
		var s2: int = (s + 1) % sides
		var f: float = 1.0
		if s % 2 == 0:
			f = 1.12
		var mid: Vector3 = (ring1[s] + ring1[s2]) * 0.5
		var radial: Vector3 = mid - (base + axis * axis.dot(mid - base))
		b.quad(ring0[s], ring0[s2], ring1[s2], ring1[s], _sh(c0, f), _sh(c0, f), _sh(cm, f), _sh(cm, f), radial)
		b.tri(ring1[s], ring1[s2], apex, _sh(cm, f * 1.05), _sh(cm, f * 1.05), c2, radial + axis * 0.6)
	var bc: Vector3 = base - axis * length * 0.16
	for s in range(sides):
		b.tri(ring0[s], ring0[(s + 1) % sides], bc, c0, c0, c0, -axis)


# Worn box: corners jittered by wear; per-face tonal shaping.
static func _box(b: Buf, xf: Transform3D, sz: Vector3, col: Color, rng: RandomNumberGenerator, wear: float, top_tint: float) -> void:
	var h: Vector3 = sz * 0.5
	var p: PackedVector3Array = PackedVector3Array()
	var pc: PackedColorArray = PackedColorArray()
	for i in range(8):
		var sx: float = float((i & 1) * 2 - 1)
		var sy: float = float(((i >> 1) & 1) * 2 - 1)
		var sz2: float = float(((i >> 2) & 1) * 2 - 1)
		var j: Vector3 = Vector3(rng.randf_range(-wear, wear), rng.randf_range(-wear, wear) * 0.5, rng.randf_range(-wear, wear))
		p.append(xf * (Vector3(sx * h.x, sy * h.y, sz2 * h.z) + j))
		pc.append(_sh(col, rng.randf_range(0.88, 1.05)))
	var faces: Array[PackedInt32Array] = [
		PackedInt32Array([0, 2, 6, 4]), PackedInt32Array([1, 3, 7, 5]),
		PackedInt32Array([0, 1, 5, 4]), PackedInt32Array([2, 3, 7, 6]),
		PackedInt32Array([0, 1, 3, 2]), PackedInt32Array([4, 5, 7, 6])]
	var outs: PackedVector3Array = PackedVector3Array([Vector3.LEFT, Vector3.RIGHT, Vector3.DOWN, Vector3.UP, Vector3.FORWARD, Vector3.BACK])
	var tints: PackedFloat32Array = PackedFloat32Array([0.86, 0.9, 0.6, top_tint, 0.84, 0.93])
	for f in range(6):
		var q: PackedInt32Array = faces[f]
		var t: float = tints[f]
		b.quad(p[q[0]], p[q[1]], p[q[2]], p[q[3]], _sh(pc[q[0]], t), _sh(pc[q[1]], t), _sh(pc[q[2]], t), _sh(pc[q[3]], t), xf.basis * outs[f])


static func _beam(b: Buf, p0: Vector3, p1: Vector3, th: float, col: Color, rng: RandomNumberGenerator) -> void:
	var d: Vector3 = p1 - p0
	_box(b, Transform3D(_basis_y(d), (p0 + p1) * 0.5), Vector3(th, d.length(), th), col, rng, th * 0.08, 1.08)


# Twisted rope tube along points.
static func _tube(b: Buf, pts: PackedVector3Array, rad: float, sides: int, ca: Color, cb: Color, twist: float) -> void:
	var rings: Array[PackedVector3Array] = []
	for i in range(pts.size()):
		var t: Vector3
		if i == 0:
			t = pts[1] - pts[0]
		elif i == pts.size() - 1:
			t = pts[i] - pts[i - 1]
		else:
			t = pts[i + 1] - pts[i - 1]
		t = t.normalized()
		var ref: Vector3 = Vector3.UP
		if absf(t.dot(ref)) > 0.85:
			ref = Vector3.RIGHT
		var s1: Vector3 = t.cross(ref).normalized()
		var s2: Vector3 = t.cross(s1)
		var ring: PackedVector3Array = PackedVector3Array()
		for k in range(sides):
			var ang: float = TAU * float(k) / float(sides) + twist * float(i)
			ring.append(pts[i] + (s1 * cos(ang) + s2 * sin(ang)) * rad)
		rings.append(ring)
	for i in range(pts.size() - 1):
		var r0: PackedVector3Array = rings[i]
		var r1: PackedVector3Array = rings[i + 1]
		var axis_mid: Vector3 = (pts[i] + pts[i + 1]) * 0.5
		for k in range(sides):
			var k2: int = (k + 1) % sides
			var col: Color = ca
			if (k + i) % 2 == 0:
				col = cb
			var out: Vector3 = (r0[k] + r0[k2] + r1[k] + r1[k2]) * 0.25 - axis_mid
			b.quad(r0[k], r0[k2], r1[k2], r1[k], col, col, _sh(col, 0.92), _sh(col, 0.92), out)


static func _sag(p0: Vector3, p1: Vector3, sag: float, segs: int) -> PackedVector3Array:
	var pts: PackedVector3Array = PackedVector3Array()
	for i in range(segs + 1):
		var t: float = float(i) / float(segs)
		pts.append(p0.lerp(p1, t) + Vector3(0.0, -sag * 4.0 * t * (1.0 - t), 0.0))
	return pts


static func _loop(center: Vector3, r: float, segs: int) -> PackedVector3Array:
	var pts: PackedVector3Array = PackedVector3Array()
	for i in range(segs + 1):
		var a: float = TAU * float(i) / float(segs)
		pts.append(center + Vector3(cos(a) * r, sin(a * 2.0) * 0.006, sin(a) * r))
	return pts


static func _mi(n: Node3D, mesh: ArrayMesh, nm: String, shadows: bool) -> MeshInstance3D:
	var mi: MeshInstance3D = MeshInstance3D.new()
	mi.name = nm
	mi.mesh = mesh
	if shadows:
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	else:
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	n.add_child(mi)
	return mi


# ================================================================ ORE
# Fits 1.6 W x 1.4 H x 1.4 D, base at y=0 (slightly embedded for curved ground).
static func ore(n: Node3D, kind: String, color: String, variant: int) -> void:
	var k: String = kind.to_lower()
	var vv: int = posmod(variant, 3)
	var acc: Color = _col(color, Color(0.85, 0.65, 0.3))
	var key: String = "%s|%s|%d" % [k, acc.to_html(false), vv]
	var mesh: ArrayMesh
	if _cache.has(key):
		mesh = _cache[key] as ArrayMesh
	else:
		var rng: RandomNumberGenerator = RandomNumberGenerator.new()
		rng.seed = hash(k) + vv * 7919 + 131
		var rock: Buf = Buf.new()
		var gem: Buf = Buf.new()
		mesh = ArrayMesh.new()
		if k == "stone":
			_slate(rock, gem, acc, vv, rng)
			rock.commit(mesh, _matte())
			gem.commit(mesh, _glint(acc, 0.2, 0.45, 0.12))
		elif k == "crystal":
			_geode(rock, gem, acc, vv, rng)
			rock.commit(mesh, _matte())
			gem.commit(mesh, _glint(acc, 0.1, 0.12, 0.35))
		else:
			_iron(rock, gem, acc, vv, rng)
			rock.commit(mesh, _matte())
			gem.commit(mesh, _glint(acc.lerp(Color("f2c25a"), 0.4), 0.85, 0.3, 0.08))
		_cache[key] = mesh
	_mi(n, mesh, "OreArt", true)


static func _iron(r: Buf, g: Buf, acc: Color, v: int, rng: RandomNumberGenerator) -> void:
	var dark: Color = Color("3a2e2a")
	var mid: Color = Color("64483a")
	var top: Color = Color("86664a")
	var oxide: Color = Color("c58a3c")
	var gold: Color = acc.lerp(Color("e8b64c"), 0.45)
	var gdark: Color = _sh(gold, 0.55)
	var hy: float = PackedFloat32Array([1.0, 0.84, 0.95])[v]
	var lean: float = PackedFloat32Array([0.09, -0.06, 0.13])[v]
	var yaw: float = PackedFloat32Array([0.3, 2.1, 4.0])[v]
	var prof: PackedVector2Array = PackedVector2Array([Vector2(0.58, -0.1), Vector2(0.66, 0.2 * hy), Vector2(0.63, 0.6 * hy), Vector2(0.5, 0.95 * hy), Vector2(0.3, 1.22 * hy), Vector2(0.07, 1.36 * hy)])
	var cols: PackedColorArray = PackedColorArray([_sh(dark, 0.7), dark, mid, top, top, top.lightened(0.12)])
	var bas: Basis = Basis.from_scale(Vector3(1.1, 1.0, 0.98)) * Basis.from_euler(Vector3(lean, yaw, lean * 0.6))
	var xf: Transform3D = Transform3D(bas, Vector3(PackedFloat32Array([0.05, 0.12, -0.03])[v], 0.0, PackedFloat32Array([0.0, 0.06, -0.04])[v]))
	_lathe(r, xf, prof, 10, rng, 0.08, 0.2, cols, oxide, 0.28, true)
	# flanking boulders give the crag a stepped, asymmetric silhouette
	var bpos: PackedVector3Array = PackedVector3Array([Vector3(-0.45, 0.0, 0.32), Vector3(0.42, 0.0, -0.38), Vector3(-0.38, 0.0, -0.4)])
	var bsz: PackedFloat32Array = PackedFloat32Array([0.3, 0.27, 0.22])
	for i in range(3):
		if v == 2 and i == 2:
			continue
		var s: float = bsz[i]
		var bp: PackedVector2Array = PackedVector2Array([Vector2(s, -0.06), Vector2(s * 1.1, s * 0.6), Vector2(s * 0.8, s * 1.4), Vector2(s * 0.2, s * 1.85)])
		var bc: PackedColorArray = PackedColorArray([_sh(dark, 0.7), dark, mid, top])
		var bx: Transform3D = Transform3D(Basis.from_euler(Vector3(rng.randf_range(-0.2, 0.2), rng.randf() * TAU, rng.randf_range(-0.2, 0.2))), bpos[i])
		_lathe(r, bx, bp, 7, rng, 0.12, 0.25, bc, oxide, 0.35, true)
	if v == 1:
		# second, taller split spire
		var sp: PackedVector2Array = PackedVector2Array([Vector2(0.3, -0.08), Vector2(0.32, 0.4), Vector2(0.26, 0.9), Vector2(0.14, 1.2), Vector2(0.03, 1.38)])
		var sc: PackedColorArray = PackedColorArray([_sh(dark, 0.7), dark, mid, top, top.lightened(0.15)])
		_lathe(r, Transform3D(Basis.from_euler(Vector3(-0.08, 0.7, 0.12)), Vector3(-0.32, 0.0, -0.18)), sp, 7, rng, 0.1, 0.2, sc, oxide, 0.3, true)
	# exposed metallic veins: raised strap + knobbly nuggets spiralling the mass
	var bands: int = 3
	for bi in range(bands):
		var a0: float = float(bi) * TAU / float(bands) + rng.randf_range(-0.4, 0.4)
		# Give each band its own sector. Reversing the middle one
		# doubled up the first vein and left a bare face towards the path.
		var strap: PackedVector3Array = PackedVector3Array()
		var steps: int = 9
		for j in range(steps):
			var t: float = float(j) / float(steps - 1)
			var y: float = lerpf(0.12, 1.12 * hy, t)
			var a: float = a0 + t * 1.65 + sin(t * 7.0 + a0) * 0.12
			var rr: float = _prof_r(prof, y)
			var lp: Vector3 = Vector3(cos(a) * rr, y, sin(a) * rr)
			strap.append(xf * lp)
			if j % 2 == 0 or rng.randf() < 0.4:
				var nrm: Vector3 = (xf.basis * Vector3(cos(a), 0.35, sin(a))).normalized()
				var sz: float = rng.randf_range(0.7, 1.35)
				var np: PackedVector2Array = PackedVector2Array([Vector2(0.06 * sz, -0.06), Vector2(0.1 * sz, 0.0), Vector2(0.075 * sz, 0.045 * sz), Vector2(0.02 * sz, 0.075 * sz)])
				var nc: PackedColorArray = PackedColorArray([_a(gdark, 0.2), _a(gold, 0.55), _a(gold.lightened(0.15), 0.85), _a(gold.lightened(0.35), 1.0)])
				var nb: Basis = _basis_y(nrm) * Basis.from_scale(Vector3(1.0, 0.8, 1.35))
				_lathe(g, Transform3D(nb, strap[strap.size() - 1]), np, 6, rng, 0.2, 0.2, nc, gdark, 0.0, false)
		_tube(g, strap, 0.032, 5, _a(gold, 0.5), _a(gdark, 0.35), 0.6)
	# crown chunks in the summit cleft
	for i in range(2 + v % 2):
		var a: float = rng.randf() * TAU
		var y2: float = 1.0 * hy + rng.randf_range(0.0, 0.15)
		var rr2: float = _prof_r(prof, y2) * 0.8
		var p2: Vector3 = xf * Vector3(cos(a) * rr2, y2, sin(a) * rr2)
		var cp: PackedVector2Array = PackedVector2Array([Vector2(0.09, -0.05), Vector2(0.14, 0.05), Vector2(0.1, 0.14), Vector2(0.02, 0.2)])
		var cc: PackedColorArray = PackedColorArray([_a(gdark, 0.2), _a(gold, 0.6), _a(gold.lightened(0.2), 0.9), _a(gold.lightened(0.4), 1.0)])
		_lathe(g, Transform3D(_basis_y(Vector3(cos(a) * 0.5, 1.0, sin(a) * 0.5)), p2), cp, 5, rng, 0.25, 0.25, cc, gdark, 0.0, false)
	# fallen ore pebbles at the foot
	for i in range(5):
		var a3: float = rng.randf() * TAU
		var pr: Vector3 = Vector3(cos(a3) * 0.68, 0.0, sin(a3) * 0.6)
		var s3: float = rng.randf_range(0.05, 0.09)
		var pp: PackedVector2Array = PackedVector2Array([Vector2(s3, -0.03), Vector2(s3 * 1.1, s3 * 0.5), Vector2(s3 * 0.3, s3 * 1.1)])
		if i % 2 == 0:
			_lathe(g, Transform3D(Basis(Vector3.UP, a3), pr), pp, 5, rng, 0.25, 0.2, PackedColorArray([_a(gdark, 0.2), _a(gold, 0.6), _a(gold.lightened(0.3), 0.9)]), gdark, 0.0, false)
		else:
			_lathe(r, Transform3D(Basis(Vector3.UP, a3), pr), pp, 5, rng, 0.25, 0.2, PackedColorArray([dark, mid, top]), oxide, 0.5, false)


static func _slate(r: Buf, g: Buf, acc: Color, v: int, rng: RandomNumberGenerator) -> void:
	var pale: Color = Color("d3cfc4")
	var cool: Color = Color("b4b8b9")
	var warm: Color = Color("c4b8a4")
	var seam: Color = acc.lerp(Color("e9e2cf"), 0.3)
	var yaw: float = PackedFloat32Array([0.2, 1.9, 3.6])[v]
	var dip: Basis = Basis.from_euler(Vector3(rng.randf_range(-0.2, -0.1), yaw, rng.randf_range(0.08, 0.17)))
	var count: int = 6 + v
	var y: float = -0.07
	for i in range(count):
		var t: float = float(i) / float(count - 1)
		var th: float = 1.0 / float(count) * rng.randf_range(0.8, 1.15)
		var w: float = lerpf(1.32, 0.52, t * t) * rng.randf_range(0.86, 1.04)
		var d: float = lerpf(1.12, 0.46, t) * rng.randf_range(0.86, 1.04)
		var off: Vector3 = Vector3(rng.randf_range(-0.1, 0.1) * (1.0 + t), 0.0, rng.randf_range(-0.08, 0.08) * (1.0 + t))
		var bs: Basis = dip * Basis(Vector3.UP, rng.randf_range(-0.18, 0.18)) * Basis(Vector3.RIGHT, rng.randf_range(-0.05, 0.05))
		var col: Color = pale.lerp(cool, rng.randf()).lerp(warm, rng.randf_range(0.0, 0.35))
		var sxf: Transform3D = Transform3D(bs, Vector3(off.x, y + th * 0.5, off.z))
		# fractured slabs: some split into two offset pieces
		if rng.randf() < 0.4 and w > 0.7:
			var cut: float = rng.randf_range(0.35, 0.6)
			var w1: float = w * cut - 0.02
			var w2: float = w * (1.0 - cut) - 0.02
			_box(r, sxf * Transform3D(Basis(Vector3.UP, 0.04), Vector3(-w * 0.5 + w1 * 0.5, 0.0, 0.0)), Vector3(w1, th, d), col, rng, 0.03, 1.14)
			_box(r, sxf * Transform3D(Basis(Vector3.FORWARD, rng.randf_range(-0.06, 0.06)), Vector3(w * 0.5 - w2 * 0.5, rng.randf_range(-0.02, 0.03), 0.02)), Vector3(w2, th * 0.95, d * 0.94), _sh(col, 0.96), rng, 0.03, 1.14)
		else:
			_box(r, sxf, Vector3(w, th, d), col, rng, 0.03, 1.14)
		if i < count - 1 and rng.randf() < 0.8:
			_box(g, sxf * Transform3D(Basis(), Vector3(0.0, th * 0.5 + 0.013, 0.0)), Vector3(w * 0.82, 0.022, d * 0.8), _a(seam, 0.7), rng, 0.0, 1.0)
		y += th + 0.02
	# upright shards break the stack's outline
	var shards: int = 1 + (v % 2) + 1
	for i in range(shards):
		var a: float = yaw + float(i) * 2.3 + rng.randf_range(-0.3, 0.3)
		var pos: Vector3 = Vector3(cos(a) * 0.48, 0.0, sin(a) * 0.4)
		var hgt: float = rng.randf_range(0.8, 1.25)
		if i == 0:
			hgt = 1.32
		var lean: Basis = Basis(Vector3.UP, a + PI * 0.5) * Basis(Vector3.RIGHT, rng.randf_range(0.12, 0.22)) * Basis(Vector3.FORWARD, rng.randf_range(-0.1, 0.1))
		var sc: Color = pale.lerp(cool, rng.randf_range(0.3, 0.8))
		var base: Vector3 = pos + Vector3(0.0, hgt * 0.5 - 0.1, 0.0)
		_box(r, Transform3D(lean, base), Vector3(rng.randf_range(0.34, 0.5), hgt, 0.11), sc, rng, 0.04, 1.15)
		_box(g, Transform3D(lean, base + lean * Vector3(0.0, 0.0, 0.065)), Vector3(0.2, hgt * 0.7, 0.012), _a(seam, 0.6), rng, 0.0, 1.0)
	# rubble chips
	for i in range(6):
		var a2: float = rng.randf() * TAU
		var p2: Vector3 = Vector3(cos(a2) * rng.randf_range(0.55, 0.72), 0.02, sin(a2) * rng.randf_range(0.45, 0.62))
		var cb: Basis = Basis.from_euler(Vector3(rng.randf_range(-0.4, 0.4), rng.randf() * TAU, rng.randf_range(-0.4, 0.4)))
		_box(r, Transform3D(cb, p2), Vector3(rng.randf_range(0.1, 0.2), rng.randf_range(0.04, 0.07), rng.randf_range(0.08, 0.15)), pale.lerp(cool, rng.randf()), rng, 0.015, 1.1)


static func _geode(r: Buf, g: Buf, acc: Color, v: int, rng: RandomNumberGenerator) -> void:
	var shell: Color = Color("3d3946")
	var shell2: Color = Color("5a5462")
	var band: Color = Color("dcd4c8")
	var lip: Color = band.lerp(acc, 0.45)
	var deep: Color = _sh(acc, 0.35)
	var yaw: float = PackedFloat32Array([0.0, 2.2, 4.1])[v]
	var tilt: float = PackedFloat32Array([0.22, 0.3, 0.16])[v]
	var prof: PackedVector2Array = PackedVector2Array([Vector2(0.62, -0.09), Vector2(0.69, 0.2), Vector2(0.66, 0.44), Vector2(0.56, 0.6), Vector2(0.47, 0.66), Vector2(0.4, 0.6), Vector2(0.3, 0.5), Vector2(0.13, 0.42), Vector2(0.0, 0.4)])
	var cols: PackedColorArray = PackedColorArray([_sh(shell, 0.7), shell, shell2, shell2, band, lip, deep.lerp(acc, 0.3), deep, deep])
	var bas: Basis = Basis.from_scale(Vector3(1.08, 1.0, 0.95)) * Basis.from_euler(Vector3(tilt, yaw, 0.05))
	var xf: Transform3D = Transform3D(bas, Vector3(0.0, 0.02, 0.0))
	_lathe(r, xf, prof, 11, rng, 0.07, 0.18, cols, shell2, 0.2, true)
	var up: Vector3 = (bas * Vector3.UP).normalized()
	# hero spire + companions
	var hues: PackedFloat32Array = PackedFloat32Array([0.0, 0.04, -0.05, 0.08, -0.08])
	var main_len: float = PackedFloat32Array([0.82, 0.74, 0.9])[v]
	var md: Vector3 = (up + bas * Vector3(rng.randf_range(-0.2, 0.2), 0.0, rng.randf_range(-0.25, 0.1))).normalized()
	_prism(g, xf * Vector3(0.0, 0.42, 0.0), md, 0.12, main_len, 6, _hue(acc, 0.0, 0.5), _hue(acc, 0.03, 1.0).lerp(Color.WHITE, 0.4), rng)
	for i in range(3):
		var a: float = float(i) * TAU / 3.0 + rng.randf()
		var lp: Vector3 = Vector3(cos(a) * 0.12, 0.42, sin(a) * 0.12)
		var dd: Vector3 = (up + bas * Vector3(cos(a), 0.0, sin(a)) * 0.5).normalized()
		_prism(g, xf * lp, dd, rng.randf_range(0.07, 0.09), main_len * rng.randf_range(0.5, 0.68), 6, _hue(acc, hues[i + 1], 0.45), _hue(acc, hues[i + 1], 1.0).lerp(Color.WHITE, 0.35), rng)
	# lip crown
	var ring_n: int = 8 + v
	for i in range(ring_n):
		var a: float = float(i) * TAU / float(ring_n) + rng.randf_range(-0.2, 0.2)
		var rr: float = rng.randf_range(0.22, 0.32)
		var lp2: Vector3 = Vector3(cos(a) * rr, 0.5, sin(a) * rr)
		var dd2: Vector3 = (up + bas * Vector3(cos(a), 0.0, sin(a)) * rng.randf_range(0.5, 0.9)).normalized()
		var hh: float = hues[i % 5]
		_prism(g, xf * lp2, dd2, rng.randf_range(0.045, 0.075), rng.randf_range(0.22, 0.42), 6, _hue(acc, hh, 0.4), _hue(acc, hh, 1.0).lerp(Color.WHITE, 0.3), rng)
	# druzy sparkle on the cavity floor
	for i in range(12):
		var a2: float = rng.randf() * TAU
		var rr2: float = rng.randf_range(0.08, 0.3)
		var yy: float = lerpf(0.42, 0.52, rr2 / 0.3)
		_prism(g, xf * Vector3(cos(a2) * rr2, yy, sin(a2) * rr2), (up + Vector3(rng.randf_range(-0.4, 0.4), 0.0, rng.randf_range(-0.4, 0.4))).normalized(), 0.022, rng.randf_range(0.06, 0.12), 5, _hue(acc, 0.0, 0.4), Color.WHITE.lerp(acc, 0.5), rng)
	# satellite clusters bursting through the shell flanks
	for ci in range(2):
		var a3: float = yaw + PI + float(ci) * 1.9 + rng.randf_range(-0.3, 0.3)
		var y3: float = rng.randf_range(0.16, 0.32)
		var rr3: float = _prof_r(prof, y3) * 0.86
		var cp: Vector3 = xf * Vector3(cos(a3) * rr3, y3, sin(a3) * rr3)
		var radial: Vector3 = (bas * Vector3(cos(a3), 0.0, sin(a3))).normalized()
		for j in range(3):
			var dj: Vector3 = (Vector3.UP + radial * rng.randf_range(0.25, 0.45) + Vector3(rng.randf_range(-0.2, 0.2), 0.0, rng.randf_range(-0.2, 0.2))).normalized()
			var hj: float = hues[(j + ci) % 5]
			_prism(g, cp + Vector3(rng.randf_range(-0.05, 0.05), 0.0, rng.randf_range(-0.05, 0.05)), dj, rng.randf_range(0.05, 0.08), rng.randf_range(0.22, 0.42), 6, _hue(acc, hj, 0.4), _hue(acc, hj, 1.0).lerp(Color.WHITE, 0.3), rng)
	# shell shards at the foot
	for i in range(4):
		var a4: float = rng.randf() * TAU
		var pp: PackedVector2Array = PackedVector2Array([Vector2(0.09, -0.03), Vector2(0.1, 0.05), Vector2(0.03, 0.1)])
		_lathe(r, Transform3D(Basis(Vector3.UP, a4), Vector3(cos(a4) * 0.7, 0.0, sin(a4) * 0.6)), pp, 5, rng, 0.25, 0.2, PackedColorArray([shell, shell2, band]), lip, 0.3, false)


static func _hue(acc: Color, dh: float, val: float) -> Color:
	var h: float = fposmod(acc.h + dh, 1.0)
	return Color.from_hsv(h, clampf(acc.s * 0.95, 0.0, 1.0), clampf(acc.v * val, 0.0, 1.0))


# ================================================================ BRIDGE
# Deck: 9 planks z=-1.3..-5.86 (2.2 wide, top y~0.11). Posts x=+-1.13 at z=-1,-3.5,-6.
# Ropes stay on the post line (|x|>=1.13), outside the usable deck.
static func bridge(n: Node3D) -> void:
	var rng: RandomNumberGenerator = RandomNumberGenerator.new()
	rng.seed = 51721
	var w: Buf = Buf.new()
	var glow: Buf = Buf.new()
	var plank: Color = Color("a18266")
	var grey: Color = Color("8f887b")
	var beam: Color = Color("6c5440")
	var rope: Color = Color("bfaa83")
	var rope2: Color = Color("9c8a68")
	var iron: Color = Color("37332f")
	var stone: Color = Color("9a948a")
	# planks with split boards, ragged ends and nails over the stringers
	for i in range(9):
		var z: float = -1.3 - float(i) * 0.57
		var pc: Color = plank.lerp(grey, rng.randf_range(0.1, 0.5))
		var yaw: float = rng.randf_range(-0.025, 0.025)
		var ln: float = 2.2 * rng.randf_range(0.95, 1.0)
		var xo: float = rng.randf_range(-0.04, 0.04)
		if i % 4 == 2:
			for hb in range(2):
				var zz: float = z - 0.132 + 0.264 * float(hb)
				_box(w, Transform3D(Basis(Vector3.UP, yaw + rng.randf_range(-0.012, 0.012)), Vector3(xo + rng.randf_range(-0.05, 0.05), 0.045, zz)), Vector3(ln * rng.randf_range(0.93, 1.0), 0.13, 0.25), _sh(pc, rng.randf_range(0.9, 1.05)), rng, 0.012, 1.1)
		elif i == 6:
			# repaired plank: short patch board at one end
			_box(w, Transform3D(Basis(Vector3.UP, yaw), Vector3(xo - 0.32, 0.045, z)), Vector3(ln - 0.66, 0.13, 0.52), pc, rng, 0.014, 1.1)
			_box(w, Transform3D(Basis(Vector3.UP, -0.03), Vector3(0.78, 0.04, z)), Vector3(0.6, 0.12, 0.5), plank.lerp(Color("b8946c"), 0.5), rng, 0.01, 1.12)
		else:
			_box(w, Transform3D(Basis(Vector3.UP, yaw), Vector3(xo, 0.045, z)), Vector3(ln, 0.13, 0.52), pc, rng, 0.014, 1.1)
		for k in range(2):
			var sx: float = float(k * 2 - 1)
			for m in range(2):
				var nz: float = z - 0.15 + 0.3 * float(m)
				_box(w, Transform3D(Basis(Vector3.UP, rng.randf() * 0.5), Vector3(sx * 0.85 + rng.randf_range(-0.02, 0.02), 0.11, nz)), Vector3(0.028, 0.03, 0.028), iron, rng, 0.0, 1.3)
	# stringers, bearers, outrigger knees
	for k in range(2):
		var sx: float = float(k * 2 - 1)
		_box(w, Transform3D(Basis(), Vector3(sx * 0.85, -0.09, -3.58)), Vector3(0.16, 0.16, 5.6), beam, rng, 0.01, 1.0)
	var zs: PackedFloat32Array = PackedFloat32Array([-1.0, -3.5, -6.0])
	for zi in range(3):
		var z: float = zs[zi]
		_box(w, Transform3D(Basis(Vector3.FORWARD, rng.randf_range(-0.01, 0.01)), Vector3(0.0, -0.245, z)), Vector3(3.15, 0.14, 0.15), _sh(beam, 0.9), rng, 0.012, 1.0)
		# under-deck cross bracing, one face each side of the legs
		_beam(w, Vector3(-1.13, -0.36, z + 0.1), Vector3(1.13, -1.0, z + 0.1), 0.07, _sh(beam, 0.85), rng)
		_beam(w, Vector3(1.13, -0.36, z - 0.1), Vector3(-1.13, -1.0, z - 0.1), 0.07, _sh(beam, 0.85), rng)
		for k in range(2):
			var sx: float = float(k * 2 - 1)
			var x: float = sx * 1.13
			var topy: float = 1.2
			if zi == 0 and k == 1:
				topy = 1.8
			_box(w, Transform3D(Basis(Vector3.UP, rng.randf_range(-0.05, 0.05)), Vector3(x, (topy - 1.1) * 0.5, z)), Vector3(0.13, topy + 1.1, 0.13), beam.lerp(grey, 0.25), rng, 0.008, 1.1)
			_beam(w, Vector3(sx * 1.5, -0.2, z), Vector3(sx * 1.18, 0.48, z), 0.075, _sh(beam, 0.95), rng)
			for by in [0.18, 0.9]:
				var byf: float = by
				_box(w, Transform3D(Basis(), Vector3(x, byf, z)), Vector3(0.155, 0.035, 0.155), iron, rng, 0.0, 1.2)
			# post cap (crystal sconce replaces the far-left cap)
			if not (zi == 2 and k == 0):
				var cap: PackedVector2Array = PackedVector2Array([Vector2(0.1, 0.0), Vector2(0.105, 0.035), Vector2(0.0, 0.13)])
				_lathe(w, Transform3D(Basis(), Vector3(x, topy, z)), cap, 8, rng, 0.0, 0.0, PackedColorArray([_sh(beam, 0.8), beam, beam.lerp(grey, 0.4)]), beam, 0.0, true)
			# rope lashings around the posts
			_tube(w, _loop(Vector3(x, 1.02, z), 0.088, 10), 0.02, 5, rope, rope2, 0.9)
			_tube(w, _loop(Vector3(x, 0.98, z), 0.088, 10), 0.02, 5, rope2, rope, 0.9)
			_tube(w, _loop(Vector3(x, 0.55, z), 0.088, 10), 0.02, 5, rope, rope2, 0.9)
	# lower longitudinal ties
	for k in range(2):
		var sx: float = float(k * 2 - 1)
		_box(w, Transform3D(Basis(), Vector3(sx * 1.23, -0.82, -3.5)), Vector3(0.07, 0.1, 5.3), _sh(beam, 0.85), rng, 0.01, 1.0)
	# hand ropes with sag, drop ties and ground anchors
	for k in range(2):
		var x: float = float(k * 2 - 1) * 1.13
		for si in range(2):
			var z0: float = zs[si]
			var z1: float = zs[si + 1]
			var top_pts: PackedVector3Array = _sag(Vector3(x, 1.02, z0), Vector3(x, 1.02, z1), 0.15, 12)
			var low_pts: PackedVector3Array = _sag(Vector3(x, 0.55, z0), Vector3(x, 0.55, z1), 0.07, 12)
			_tube(w, top_pts, 0.024, 6, rope, rope2, 0.7)
			_tube(w, low_pts, 0.019, 5, rope2, rope, 0.7)
			for ti in range(1, 6):
				var idx: int = ti * 2
				_tube(w, PackedVector3Array([top_pts[idx], low_pts[idx]]), 0.011, 4, rope2, rope, 0.0)
		for e in range(2):
			var zp: float = -1.0
			var za: float = -0.12
			if e == 1:
				zp = -6.0
				za = -6.88
			var anchor: Vector3 = Vector3(x * 1.2, 0.12, za)
			_tube(w, _sag(Vector3(x, 1.02, zp), anchor, 0.06, 8), 0.022, 6, rope, rope2, 0.7)
			_box(w, Transform3D(Basis(Vector3.RIGHT, 0.25 * (1.0 - 2.0 * float(e))), anchor + Vector3(0.0, -0.02, 0.0)), Vector3(0.08, 0.36, 0.08), beam, rng, 0.01, 1.1)
			_lathe(w, Transform3D(Basis(), Vector3(x * 1.1, 0.0, -0.62 - 5.78 * float(e))), PackedVector2Array([Vector2(0.3, -0.05), Vector2(0.33, 0.12), Vector2(0.22, 0.3), Vector2(0.05, 0.36)]), 7, rng, 0.12, 0.2, PackedColorArray([_sh(stone, 0.6), stone, stone, stone.lightened(0.1)]), Color("7d8a6a"), 0.25, true)
	# stone landing sills at both ends
	_box(w, Transform3D(Basis(Vector3.UP, 0.02), Vector3(0.0, -0.04, -0.78)), Vector3(2.4, 0.2, 0.42), stone, rng, 0.02, 1.08)
	_box(w, Transform3D(Basis(Vector3.UP, -0.03), Vector3(0.0, -0.04, -6.36)), Vector3(2.4, 0.2, 0.42), _sh(stone, 0.95), rng, 0.02, 1.08)
	# wayside lantern on a crook arm, hung outboard of the near-right post
	var lx: float = 1.52
	var lz: float = -1.0
	_box(w, Transform3D(Basis(), Vector3(1.36, 1.72, lz)), Vector3(0.52, 0.07, 0.07), _sh(beam, 0.9), rng, 0.006, 1.1)
	_beam(w, Vector3(1.16, 1.42, lz), Vector3(1.47, 1.71, lz), 0.05, _sh(beam, 0.9), rng)
	_tube(w, PackedVector3Array([Vector3(lx, 1.7, lz), Vector3(lx, 1.62, lz)]), 0.012, 4, iron, iron, 0.0)
	var lt: Transform3D = Transform3D(Basis(), Vector3(lx, 0.0, lz))
	var ic: PackedColorArray = PackedColorArray([_sh(iron, 0.8), iron, iron, _sh(iron, 1.3)])
	_lathe(w, lt, PackedVector2Array([Vector2(0.12, 1.52), Vector2(0.13, 1.54), Vector2(0.05, 1.6), Vector2(0.015, 1.63)]), 6, rng, 0.0, 0.0, ic, iron, 0.0, true)
	_lathe(w, lt, PackedVector2Array([Vector2(0.01, 1.22), Vector2(0.08, 1.27), Vector2(0.105, 1.3), Vector2(0.1, 1.31)]), 6, rng, 0.0, 0.0, ic, iron, 0.0, true)
	for i in range(4):
		var a: float = float(i) * TAU / 4.0 + PI * 0.25
		_box(w, Transform3D(Basis(Vector3.UP, a), Vector3(lx + cos(a) * 0.1, 1.415, lz + sin(a) * 0.1)), Vector3(0.016, 0.22, 0.016), iron, rng, 0.0, 1.0)
	var warm: Color = Color("ffbf6a")
	_lathe(glow, lt, PackedVector2Array([Vector2(0.07, 1.305), Vector2(0.09, 1.38), Vector2(0.085, 1.48), Vector2(0.06, 1.52)]), 6, rng, 0.0, 0.0, PackedColorArray([_a(warm, 0.8), _a(warm, 1.0), _a(warm.lightened(0.2), 1.0), _a(warm, 0.8)]), warm, 0.0, true)
	# crystal sconce atop the far-left post
	var cx: Vector3 = Vector3(-1.13, 1.2, -6.0)
	_lathe(w, Transform3D(Basis(), cx), PackedVector2Array([Vector2(0.075, 0.0), Vector2(0.1, 0.05), Vector2(0.08, 0.07)]), 7, rng, 0.0, 0.0, PackedColorArray([iron, iron, _sh(iron, 1.3)]), iron, 0.0, true)
	var cy: Color = Color("7adfe6")
	for i in range(3):
		var a2: float = float(i) * TAU / 3.0 + 0.4
		var dd: Vector3 = (Vector3.UP + Vector3(cos(a2), 0.0, sin(a2)) * 0.35 * float(mini(i, 1))).normalized()
		var crad: float = 0.03
		if i == 0:
			crad = 0.038
		_prism(glow, cx + Vector3(cos(a2) * 0.03, 0.07, sin(a2) * 0.03), dd, crad, 0.26 - 0.06 * float(i), 6, _sh(cy, 0.5), cy.lerp(Color.WHITE, 0.4), rng)
	var mesh: ArrayMesh = ArrayMesh.new()
	w.commit(mesh, _matte())
	glow.commit(mesh, _glow())
	_mi(n, mesh, "CrystalHollowBridgeArt", true)
	var lamp: OmniLight3D = OmniLight3D.new()
	lamp.name = "WaysideLantern"
	lamp.position = Vector3(lx, 1.41, lz)
	lamp.light_color = Color(1.0, 0.74, 0.46)
	lamp.light_energy = 1.1
	lamp.omni_range = 4.5
	lamp.shadow_enabled = false
	n.add_child(lamp)


# ================================================================ PATH
# Worn, fragmented sandstone flags on y=0 between start and end (parent-local).
static func path(n: Node3D, start: Vector3, end: Vector3, color: String) -> void:
	var a: Vector3 = Vector3(start.x, 0.0, start.z)
	var e: Vector3 = Vector3(end.x, 0.0, end.z)
	var dist: float = a.distance_to(e)
	if dist < 0.3:
		return
	var dir: Vector3 = (e - a) / dist
	var side: Vector3 = Vector3(dir.z, 0.0, -dir.x)
	var base: Color = _col(color, Color("c5b999")).lerp(Color("d6b285"), 0.22)
	var rng: RandomNumberGenerator = RandomNumberGenerator.new()
	rng.seed = hash(Vector3i(roundi(a.x * 10.0), roundi(a.z * 10.0), roundi(e.x * 10.0 + e.z * 7.0)))
	var b: Buf = Buf.new()
	var s: float = 0.15
	var row: int = 0
	while s < dist - 0.25:
		var rl: float = rng.randf_range(0.42, 0.62)
		var wt: float = 1.75 * rng.randf_range(0.92, 1.04)
		var cnt: int = 2 + (row % 2)
		var meander: float = sin(s * 0.33) * 0.22
		var x: float = -wt * 0.5
		for k in range(cnt):
			var sw: float = wt / float(cnt)
			if k < cnt - 1:
				sw *= rng.randf_range(0.85, 1.15)
			sw = minf(sw, wt * 0.5 - x)
			if k == cnt - 1:
				sw = wt * 0.5 - x
			var edge: bool = k == 0 or k == cnt - 1
			var miss: float = 0.1
			if edge:
				miss = 0.22
			if rng.randf() > miss:
				var cpos: Vector3 = a + dir * (s + rl * 0.5 + rng.randf_range(-0.03, 0.03)) + side * (x + sw * 0.5 + meander)
				var col: Color = base.lerp(Color("c99d72"), rng.randf_range(0.0, 0.4)).lerp(Color("e3d6b8"), rng.randf_range(0.0, 0.3))
				var yaw: float = rng.randf_range(-0.07, 0.07)
				if rng.randf() < 0.2:
					# cracked flag: two halves drifted apart
					var l1: float = (rl - 0.06) * rng.randf_range(0.4, 0.6)
					var l2: float = rl - 0.06 - l1 - 0.035
					_flag(b, cpos - dir * (rl - 0.06 - l1) * 0.5, dir, side, yaw, sw - 0.06, l1, col, rng)
					_flag(b, cpos + dir * (rl - 0.06 - l2) * 0.5, dir, side, yaw + rng.randf_range(-0.06, 0.06), sw - 0.07, l2, _sh(col, 0.96), rng)
				else:
					_flag(b, cpos, dir, side, yaw, sw - 0.06, rl - 0.06, col, rng)
			elif rng.randf() < 0.7:
				# lost flag: a scatter of chips remains
				for c in range(3):
					var pp: Vector3 = a + dir * (s + rng.randf_range(0.0, rl)) + side * (x + rng.randf_range(0.0, sw) + meander)
					var ps: float = rng.randf_range(0.04, 0.08)
					_lathe(b, Transform3D(Basis(Vector3.UP, rng.randf() * TAU), pp), PackedVector2Array([Vector2(ps, -0.02), Vector2(ps * 1.1, ps * 0.35), Vector2(ps * 0.4, ps * 0.6)]), 5, rng, 0.25, 0.2, PackedColorArray([_sh(base, 0.7), base, base.lightened(0.08)]), base, 0.0, false)
			x += sw
		s += rl + 0.045
		row += 1
	var mesh: ArrayMesh = ArrayMesh.new()
	b.commit(mesh, _matte())
	_mi(n, mesh, "QuarryWayArt", false)


# One flagstone: chamfered outline, bevelled top, chisel-tooled striations.
static func _flag(b: Buf, c: Vector3, dir: Vector3, side: Vector3, yaw: float, w: float, l: float, col: Color, rng: RandomNumberGenerator) -> void:
	if w < 0.12 or l < 0.12:
		return
	var rot: Basis = Basis(Vector3.UP, yaw)
	var u: Vector3 = rot * side
	var vv: Vector3 = rot * dir
	var h: float = rng.randf_range(0.03, 0.055)
	var bot: float = -0.03
	var ch: float = minf(w, l) * rng.randf_range(0.1, 0.24)
	var kb: int = 6
	var tool_dir: float = 1.0
	if rng.randf() < 0.5:
		tool_dir = -1.0
	var low: Vector3 = c + Vector3(0.0, -0.4, 0.0)
	var tf: PackedVector3Array = PackedVector3Array()
	var tb: PackedVector3Array = PackedVector3Array()
	var of: PackedVector3Array = PackedVector3Array()
	var ob: PackedVector3Array = PackedVector3Array()
	var bf: PackedVector3Array = PackedVector3Array()
	var bb: PackedVector3Array = PackedVector3Array()
	var tilt: float = rng.randf_range(-0.012, 0.012)
	for i in range(kb + 1):
		var t: float = float(i) / float(kb)
		var uu: float = lerpf(-w * 0.5, w * 0.5, t)
		var hl: float = l * 0.5 - maxf(0.0, absf(uu) - (w * 0.5 - ch))
		var hf: float = hl * rng.randf_range(0.9, 1.0)
		var hb2: float = hl * rng.randf_range(0.9, 1.0)
		var ridge: float = 0.0
		if i % 2 == 1:
			ridge = -0.004
		var ht: float = h + ridge + tilt * uu * 2.0 * tool_dir
		tf.append(c + u * (uu * 0.93) + vv * (hf - 0.022) + Vector3(0.0, ht, 0.0))
		tb.append(c + u * (uu * 0.93) - vv * (hb2 - 0.022) + Vector3(0.0, ht, 0.0))
		of.append(c + u * uu + vv * hf + Vector3(0.0, h - 0.02, 0.0))
		ob.append(c + u * uu - vv * hb2 + Vector3(0.0, h - 0.02, 0.0))
		bf.append(c + u * uu * 1.02 + vv * hf * 1.02 + Vector3(0.0, bot, 0.0))
		bb.append(c + u * uu * 1.02 - vv * hb2 * 1.02 + Vector3(0.0, bot, 0.0))
	var wear: float = rng.randf_range(0.92, 1.06)
	for i in range(kb):
		var j: int = i + 1
		var tone: float = wear
		if i % 2 == 1:
			tone = wear * 0.92
		var ct: Color = _sh(col, tone)
		var ct2: Color = _sh(col, tone * 1.04)
		b.quad(tb[i], tb[j], tf[j], tf[i], ct, ct2, ct2, ct, Vector3.UP)
		var cbv: Color = _sh(col, wear * 0.86)
		var csd: Color = _sh(col, wear * 0.66)
		b.quad(tf[i], tf[j], of[j], of[i], cbv, cbv, cbv, cbv, (tf[i] + of[j]) * 0.5 - low)
		b.quad(tb[i], tb[j], ob[j], ob[i], cbv, cbv, cbv, cbv, (tb[i] + ob[j]) * 0.5 - low)
		b.quad(of[i], of[j], bf[j], bf[i], csd, csd, _sh(csd, 0.7), _sh(csd, 0.7), (of[i] + bf[j]) * 0.5 - low)
		b.quad(ob[i], ob[j], bb[j], bb[i], csd, csd, _sh(csd, 0.7), _sh(csd, 0.7), (ob[i] + bb[j]) * 0.5 - low)
	for end_i in [0, kb]:
		var ei: int = end_i
		var cbv2: Color = _sh(col, wear * 0.84)
		var csd2: Color = _sh(col, wear * 0.64)
		b.quad(tf[ei], tb[ei], ob[ei], of[ei], cbv2, cbv2, cbv2, cbv2, (tf[ei] + ob[ei]) * 0.5 - low)
		b.quad(of[ei], ob[ei], bb[ei], bf[ei], csd2, csd2, _sh(csd2, 0.7), _sh(csd2, 0.7), (of[ei] + bb[ei]) * 0.5 - low)
