extends RefCounted
# Brann's Forge Adventure: outer-zone field props (procedural, vertex coloured).
# Static API: barrier(n, timber), anchor(n), spores(n, fen), bloom(n), lantern(n).
# Local space: Y up, front +Z, meters. Meshes and materials are cached and shared.
# Vertex colour alpha = emission mask, UV.x = sway weight, UV.y = metalness.

static var _cache: Dictionary = {}
static var _shader: Shader = null

const SHADER_CODE: String = """
shader_type spatial;
render_mode cull_back, diffuse_burley, specular_schlick_ggx;
uniform float sway = 0.0;
uniform float glow = 1.0;
uniform float pulse = 0.0;
uniform float rim = 0.0;
uniform vec3 rim_col = vec3(0.6, 0.85, 1.0);
uniform float rough = 0.85;
varying float ph;
void vertex() {
	vec3 wp = MODEL_MATRIX[3].xyz;
	ph = wp.x * 0.73 + wp.z * 0.91 + wp.y * 0.37;
	float w = UV.x;
	VERTEX.x += sin(TIME * 1.3 + ph + VERTEX.y * 2.3) * sway * w;
	VERTEX.z += cos(TIME * 1.07 + ph * 1.3 + VERTEX.y * 1.9) * sway * 0.7 * w;
	VERTEX.y += sin(TIME * 1.9 + ph + VERTEX.x * 3.0) * sway * 0.25 * w;
}
void fragment() {
	vec3 c = pow(COLOR.rgb, vec3(2.2));
	ALBEDO = c;
	METALLIC = UV.y;
	ROUGHNESS = clamp(rough - UV.y * 0.45, 0.06, 1.0);
	float p = 1.0 + pulse * (0.16 * sin(TIME * 2.3 + ph) + 0.09 * sin(TIME * 6.1 + ph * 2.0) + 0.05 * sin(TIME * 13.7 + ph));
	float f = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.0);
	EMISSION = c * COLOR.a * glow * p + rim_col * f * rim;
}
"""

# ---------------------------------------------------------------- buffer
class Buf:
	var v: PackedVector3Array = PackedVector3Array()
	var n: PackedVector3Array = PackedVector3Array()
	var c: PackedColorArray = PackedColorArray()
	var u: PackedVector2Array = PackedVector2Array()

	func tri(p0: Vector3, p1: Vector3, p2: Vector3, n0: Vector3, n1: Vector3, n2: Vector3, c0: Color, c1: Color, c2: Color, u0: Vector2, u1: Vector2, u2: Vector2) -> void:
		var fn: Vector3 = (p1 - p0).cross(p2 - p0)
		if fn.length_squared() < 1e-16:
			return
		# Godot front faces are clockwise from the viewer: face cross must oppose the outward normal.
		if fn.dot(n0 + n1 + n2) > 0.0:
			v.append(p0); v.append(p2); v.append(p1)
			n.append(n0); n.append(n2); n.append(n1)
			c.append(c0); c.append(c2); c.append(c1)
			u.append(u0); u.append(u2); u.append(u1)
		else:
			v.append(p0); v.append(p1); v.append(p2)
			n.append(n0); n.append(n1); n.append(n2)
			c.append(c0); c.append(c1); c.append(c2)
			u.append(u0); u.append(u1); u.append(u2)

	func grid(P: Array, N: Array, C: Array, U: Array) -> void:
		for i in range(P.size() - 1):
			var p0: PackedVector3Array = P[i]
			var p1: PackedVector3Array = P[i + 1]
			var n0: PackedVector3Array = N[i]
			var n1: PackedVector3Array = N[i + 1]
			var c0: PackedColorArray = C[i]
			var c1: PackedColorArray = C[i + 1]
			var u0: PackedVector2Array = U[i]
			var u1: PackedVector2Array = U[i + 1]
			for j in range(p0.size() - 1):
				tri(p0[j], p1[j], p1[j + 1], n0[j], n1[j], n1[j + 1], c0[j], c1[j], c1[j + 1], u0[j], u1[j], u1[j + 1])
				tri(p0[j], p1[j + 1], p0[j + 1], n0[j], n1[j + 1], n0[j + 1], c0[j], c1[j + 1], c0[j + 1], u0[j], u1[j + 1], u0[j + 1])

	func commit(am: ArrayMesh, mat: Material) -> void:
		if v.size() == 0:
			return
		var arr: Array = []
		arr.resize(Mesh.ARRAY_MAX)
		arr[Mesh.ARRAY_VERTEX] = v
		arr[Mesh.ARRAY_NORMAL] = n
		arr[Mesh.ARRAY_COLOR] = c
		arr[Mesh.ARRAY_TEX_UV] = u
		am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
		am.surface_set_material(am.get_surface_count() - 1, mat)

# ---------------------------------------------------------------- utils
static func _h(x: float) -> float:
	var s: float = sin(x * 12.9898) * 43758.5453
	return s - floor(s)

static func _h3(p: Vector3) -> float:
	return _h(p.x * 1.731 + p.y * 9.137 + p.z * 4.517)

static func _spow(x: float, e: float) -> float:
	return signf(x) * pow(absf(x), e)

static func _col(hex: String, a: float = 0.0) -> Color:
	var c: Color = Color.html(hex)
	c.a = a
	return c

static func _mix(a: Color, b: Color, t: float) -> Color:
	return a.lerp(b, clampf(t, 0.0, 1.0))

static func _basis_y(up: Vector3, spin: float) -> Basis:
	var y: Vector3 = up.normalized()
	var r: Vector3 = Vector3.RIGHT
	if absf(y.dot(r)) > 0.9:
		r = Vector3.FORWARD
	var z: Vector3 = r.cross(y).normalized()
	var x: Vector3 = y.cross(z).normalized()
	return Basis(x, y, z).rotated(y, spin)

static func _mat(key: String, sway: float, glow: float, pulse: float, rim: float, rim_col: Color, rough: float) -> ShaderMaterial:
	var k: String = "mat_" + key
	if _cache.has(k):
		return _cache[k] as ShaderMaterial
	if _shader == null:
		_shader = Shader.new()
		_shader.code = SHADER_CODE
	var m: ShaderMaterial = ShaderMaterial.new()
	m.shader = _shader
	m.set_shader_parameter("sway", sway)
	m.set_shader_parameter("glow", glow)
	m.set_shader_parameter("pulse", pulse)
	m.set_shader_parameter("rim", rim)
	m.set_shader_parameter("rim_col", Vector3(rim_col.r, rim_col.g, rim_col.b))
	m.set_shader_parameter("rough", rough)
	_cache[k] = m
	return m

static func _place(n: Node3D, mesh: Mesh, shadows: bool) -> MeshInstance3D:
	var mi: MeshInstance3D = MeshInstance3D.new()
	mi.mesh = mesh
	if not shadows:
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	n.add_child(mi)
	return mi

# ---------------------------------------------------------------- primitives
# Lathe around local Y. Profile walks with the solid interior on its left (r right, y up).
static func _lathe(b: Buf, xf: Transform3D, prof: PackedVector2Array, cols: PackedColorArray, seg: int, sw: PackedFloat32Array, metal: float, wob: float, wk: float, seed: float) -> void:
	var P: Array = []
	var N: Array = []
	var C: Array = []
	var U: Array = []
	var m: int = prof.size()
	for i in range(m):
		var a: Vector2 = prof[maxi(i - 1, 0)]
		var z: Vector2 = prof[mini(i + 1, m - 1)]
		var t: Vector2 = z - a
		var pn: Vector2 = Vector2(t.y, -t.x).normalized()
		var rp: PackedVector3Array = PackedVector3Array()
		var rn: PackedVector3Array = PackedVector3Array()
		var rc: PackedColorArray = PackedColorArray()
		var ru: PackedVector2Array = PackedVector2Array()
		var pr: Vector2 = prof[i]
		var swv: float = 0.0
		if sw.size() > i:
			swv = sw[i]
		var cc: Color = cols[mini(i, cols.size() - 1)]
		for j in range(seg + 1):
			var ang: float = TAU * float(j) / float(seg)
			var rr: float = pr.x * (1.0 + wob * sin(ang * wk + seed))
			var lp: Vector3 = Vector3(cos(ang) * rr, pr.y, sin(ang) * rr)
			var ln: Vector3 = Vector3(cos(ang) * pn.x, pn.y, sin(ang) * pn.x)
			rp.append(xf * lp)
			rn.append((xf.basis * ln).normalized())
			var k: float = _h(float(j) * 3.1 + float(i) * 7.7 + seed)
			rc.append(cc.darkened(0.06 * k))
			ru.append(Vector2(swv, metal))
		P.append(rp); N.append(rn); C.append(rc); U.append(ru)
	b.grid(P, N, C, U)

# Torus in local XY plane (axis Z).
static func _torus(b: Buf, xf: Transform3D, R: float, r: float, su: int, sv: int, ca: Color, cb: Color, metal: float, swv: float) -> void:
	var P: Array = []
	var N: Array = []
	var C: Array = []
	var U: Array = []
	for i in range(su + 1):
		var uu: float = TAU * float(i) / float(su)
		var rp: PackedVector3Array = PackedVector3Array()
		var rn: PackedVector3Array = PackedVector3Array()
		var rc: PackedColorArray = PackedColorArray()
		var ru: PackedVector2Array = PackedVector2Array()
		for j in range(sv + 1):
			var vv: float = TAU * float(j) / float(sv)
			var ln: Vector3 = Vector3(cos(uu) * cos(vv), sin(uu) * cos(vv), sin(vv))
			var lp: Vector3 = Vector3(cos(uu) * (R + r * cos(vv)), sin(uu) * (R + r * cos(vv)), r * sin(vv))
			rp.append(xf * lp)
			var wn: Vector3 = (xf.basis * ln).normalized()
			rn.append(wn)
			rc.append(_mix(cb, ca, wn.y * 0.5 + 0.5 + 0.25 * absf(wn.z)))
			ru.append(Vector2(swv, metal))
		P.append(rp); N.append(rn); C.append(rc); U.append(ru)
	b.grid(P, N, C, U)

# Tube along a polyline with parallel-transport frames, optional end-grain caps.
static func _tube(b: Buf, pts: PackedVector3Array, rad: PackedFloat32Array, cols: PackedColorArray, seg: int, sw: PackedFloat32Array, metal: float, ridge: float, caps: bool, capc: Color, capr: Color) -> void:
	var m: int = pts.size()
	var P: Array = []
	var N: Array = []
	var C: Array = []
	var U: Array = []
	var t0: Vector3 = (pts[1] - pts[0]).normalized()
	var nrm: Vector3 = t0.cross(Vector3.UP)
	if nrm.length_squared() < 0.01:
		nrm = t0.cross(Vector3.RIGHT)
	nrm = nrm.normalized()
	var tans: PackedVector3Array = PackedVector3Array()
	for i in range(m):
		var t: Vector3 = (pts[mini(i + 1, m - 1)] - pts[maxi(i - 1, 0)]).normalized()
		tans.append(t)
		nrm = (nrm - t * nrm.dot(t)).normalized()
		var bin: Vector3 = t.cross(nrm)
		var rp: PackedVector3Array = PackedVector3Array()
		var rn: PackedVector3Array = PackedVector3Array()
		var rc: PackedColorArray = PackedColorArray()
		var ru: PackedVector2Array = PackedVector2Array()
		var swv: float = 0.0
		if sw.size() > i:
			swv = sw[i]
		var cc: Color = cols[mini(i, cols.size() - 1)]
		for j in range(seg + 1):
			var ang: float = TAU * float(j) / float(seg)
			var d: Vector3 = nrm * cos(ang) + bin * sin(ang)
			var rr: float = rad[i] * (1.0 + ridge * sin(ang * 7.0 + float(i) * 0.9))
			rp.append(pts[i] + d * rr)
			rn.append(d)
			var k: float = _h(float(j) * 5.3 + float(i) * 2.9 + pts[i].x)
			var shade: Color = cc.darkened(0.1 * k + ridge * 2.0 * maxf(0.0, -sin(ang * 7.0 + float(i) * 0.9)))
			rc.append(shade)
			ru.append(Vector2(swv, metal))
		P.append(rp); N.append(rn); C.append(rc); U.append(ru)
	b.grid(P, N, C, U)
	if caps:
		for e in range(2):
			var idx: int = 0
			var dn: Vector3 = -tans[0]
			if e == 1:
				idx = m - 1
				dn = tans[m - 1]
			if rad[idx] < 0.004:
				continue
			var ring: PackedVector3Array = P[idx]
			var ctr: Vector3 = pts[idx] + dn * rad[idx] * 0.05
			var uv: Vector2 = Vector2(0.0, metal)
			for j in range(seg):
				b.tri(ctr, ring[j], ring[j + 1], dn, dn, dn, capc, capr, capr, uv, uv, uv)

# Rounded superellipsoid block with chisel jitter, edge wear, moss and grime tint.
static func _block(b: Buf, xf: Transform3D, hs: Vector3, e: float, col: Color, moss: float, mosscol: Color, jit: float, seed: float, metal: float, swv: float, lat: int, lon: int) -> void:
	var P: Array = []
	var N: Array = []
	var C: Array = []
	var U: Array = []
	for i in range(lat + 1):
		var uu: float = -PI * 0.5 + PI * float(i) / float(lat)
		var cu: float = cos(uu)
		var su: float = sin(uu)
		var rp: PackedVector3Array = PackedVector3Array()
		var rn: PackedVector3Array = PackedVector3Array()
		var rc: PackedColorArray = PackedColorArray()
		var ru: PackedVector2Array = PackedVector2Array()
		for j in range(lon + 1):
			var ww: float = -PI + TAU * float(j) / float(lon)
			var cw: float = cos(ww)
			var sn: float = sin(ww)
			var lp: Vector3 = Vector3(hs.x * _spow(cu, e) * _spow(cw, e), hs.y * _spow(su, e), hs.z * _spow(cu, e) * _spow(sn, e))
			var ln: Vector3 = Vector3(_spow(cu, 2.0 - e) * _spow(cw, 2.0 - e) / hs.x, _spow(su, 2.0 - e) / hs.y, _spow(cu, 2.0 - e) * _spow(sn, 2.0 - e) / hs.z).normalized()
			var dj: float = (_h3(lp * 9.0 + Vector3(seed, seed, seed)) - 0.5) * jit + sin(lp.x * 7.0 + seed) * sin(lp.z * 6.0 + lp.y * 5.0 + seed * 1.3) * jit * 0.6
			lp += ln * dj
			var wp: Vector3 = xf * lp
			var wn: Vector3 = (xf.basis * ln).normalized()
			var edge: float = 1.0 - maxf(absf(ln.x), maxf(absf(ln.y), absf(ln.z)))
			var cc: Color = col.darkened(0.12 * _h3(lp * 23.0 + Vector3(seed, 0.0, 0.0)))
			cc = cc.lightened(clampf(edge * 0.55, 0.0, 0.18) + maxf(wn.y, 0.0) * 0.06)
			if moss > 0.0 and wn.y > 0.35:
				var mt: float = clampf((wn.y - 0.35) / 0.4, 0.0, 1.0) * moss * (0.55 + 0.45 * _h3(wp * 5.0))
				cc = cc.lerp(Color(mosscol.r, mosscol.g, mosscol.b, cc.a), mt)
			cc = cc.darkened(clampf(0.28 - wp.y * 0.3, 0.0, 0.28))
			cc.a = col.a
			rp.append(wp); rn.append(wn); rc.append(cc); ru.append(Vector2(swv, metal))
		P.append(rp); N.append(rn); C.append(rc); U.append(ru)
	b.grid(P, N, C, U)

# Thin double-sided sheet from a point grid; normals from finite differences.
static func _sheet(b: Buf, P: Array, C: Array, U: Array, thick: float) -> void:
	var rows: int = P.size()
	var N: Array = []
	for i in range(rows):
		var row: PackedVector3Array = P[i]
		var rprev: PackedVector3Array = P[maxi(i - 1, 0)]
		var rnext: PackedVector3Array = P[mini(i + 1, rows - 1)]
		var nr: PackedVector3Array = PackedVector3Array()
		var cols: int = row.size()
		for j in range(cols):
			var du: Vector3 = rnext[j] - rprev[j]
			var dv: Vector3 = row[mini(j + 1, cols - 1)] - row[maxi(j - 1, 0)]
			var nn: Vector3 = du.cross(dv)
			if nn.length_squared() < 1e-14:
				nn = Vector3.UP
			nr.append(nn.normalized())
		N.append(nr)
	for side in range(2):
		var s: float = 1.0
		if side == 1:
			s = -1.0
		var PP: Array = []
		var NN: Array = []
		for i in range(rows):
			var row2: PackedVector3Array = P[i]
			var nrow: PackedVector3Array = N[i]
			var op: PackedVector3Array = PackedVector3Array()
			var on: PackedVector3Array = PackedVector3Array()
			for j in range(row2.size()):
				op.append(row2[j] + nrow[j] * (thick * 0.5 * s))
				on.append(nrow[j] * s)
			PP.append(op); NN.append(on)
		b.grid(PP, NN, C, U)

# Curved, cupped petal / leaf / vane strip.
static func _petal(b: Buf, ctr: Vector3, ang: float, tiltdn: float, L: float, W: float, lift: float, droop: float, cup: float, c0: Color, c1: Color, c2: Color, sw0: float, sw1: float, seed: float) -> void:
	var outv: Vector3 = Vector3(cos(ang), -tiltdn, sin(ang)).normalized()
	var side: Vector3 = Vector3(-sin(ang), 0.0, cos(ang))
	var up: Vector3 = side.cross(outv).normalized()
	if up.y < 0.0:
		up = -up
	var NA: int = 9
	var NB: int = 6
	var P: Array = []
	var C: Array = []
	var U: Array = []
	for i in range(NA):
		var t: float = float(i) / float(NA - 1)
		var ctrp: Vector3 = ctr + outv * (L * t * (1.0 - 0.12 * t)) + up * (lift * L * t - droop * L * t * t)
		var w: float = W * pow(sin(PI * clampf(0.07 + t * 0.93, 0.0, 1.0)), 0.7) * (1.0 - 0.2 * t)
		var rp: PackedVector3Array = PackedVector3Array()
		var rc: PackedColorArray = PackedColorArray()
		var ru: PackedVector2Array = PackedVector2Array()
		var base: Color = _mix(c0, c1, t * 2.0)
		if t > 0.5:
			base = _mix(c1, c2, (t - 0.5) * 2.0)
		for j in range(NB):
			var s: float = -1.0 + 2.0 * float(j) / float(NB - 1)
			var p: Vector3 = ctrp + side * (s * w) + up * (cup * w * s * s + 0.008 * sin(t * 9.0 + s * 3.0 + seed))
			rp.append(p)
			var cc: Color = base.lightened(0.14 * absf(s))
			cc.a = base.a * (0.75 + 0.25 * absf(s))
			rc.append(cc)
			ru.append(Vector2(sw0 + (sw1 - sw0) * t, 0.0))
		P.append(rp); C.append(rc); U.append(ru)
	_sheet(b, P, C, U, 0.003)

static func _circle(ctr: Vector3, axis: Vector3, r: float, n: int) -> PackedVector3Array:
	var a: Vector3 = axis.normalized()
	var x: Vector3 = a.cross(Vector3.UP)
	if x.length_squared() < 0.01:
		x = a.cross(Vector3.RIGHT)
	x = x.normalized()
	var y: Vector3 = a.cross(x)
	var out: PackedVector3Array = PackedVector3Array()
	for i in range(n + 1):
		var t: float = TAU * float(i) / float(n)
		out.append(ctr + (x * cos(t) + y * sin(t)) * r)
	return out

static func _fill_f(n: int, v: float) -> PackedFloat32Array:
	var a: PackedFloat32Array = PackedFloat32Array()
	for i in range(n):
		a.append(v)
	return a

static func _fill_c(n: int, c: Color) -> PackedColorArray:
	var a: PackedColorArray = PackedColorArray()
	for i in range(n):
		a.append(c)
	return a

# ================================================================ BARRIER
static func barrier(n: Node3D, timber: bool) -> void:
	var key: String = "barrier_stone"
	if timber:
		key = "barrier_timber"
	if not _cache.has(key):
		var am: ArrayMesh = ArrayMesh.new()
		var b: Buf = Buf.new()
		if timber:
			_build_timber(b)
		else:
			_build_stone(b)
		b.commit(am, _mat(key, 0.0, 1.6, 0.6, 0.0, Color.WHITE, 0.9))
		_cache[key] = am
	_place(n, _cache[key] as Mesh, true)

static func _crack_x(y: float) -> float:
	return 0.28 - 0.2 * y + 0.09 * sin(y * 6.3) + 0.04 * sin(y * 17.0)

static func _build_stone(b: Buf) -> void:
	var rng: RandomNumberGenerator = RandomNumberGenerator.new()
	rng.seed = 74113
	var palette: Array = ["b9a48c", "a8937d", "c6b094", "9d8b79", "b49b7d", "a99c8a"]
	var moss: Color = _col("6f8a46")
	var heights: Array = [0.5, 0.43, 0.46, 0.4, 0.42, 0.37]
	# recessed lime-mortar core, visible only through joints
	_block(b, Transform3D(Basis.IDENTITY, Vector3(0.0, 1.27, 0.0)), Vector3(1.47, 1.25, 0.17), 0.2, _col("5b4c40"), 0.0, moss, 0.01, 3.0, 0.0, 0.0, 4, 8)
	var y: float = 0.0
	for row in range(heights.size()):
		var h: float = heights[row]
		var depth: float = 0.315 - float(row) * 0.012
		var x0: float = -1.5
		if row % 2 == 1:
			x0 = -1.5
		var first: bool = true
		while x0 < 1.48:
			var w: float = rng.randf_range(0.42, 0.78)
			if first and row % 2 == 1:
				w *= 0.6
			first = false
			var x1: float = minf(x0 + w, 1.5)
			if 1.5 - x1 < 0.25:
				x1 = 1.5
			var cy: float = y + h * 0.5
			var cx: float = _crack_x(cy)
			var top_row: bool = row == heights.size() - 1
			var hh: float = h
			if top_row:
				hh = h * rng.randf_range(0.7, 1.0)
			var mid: float = (x0 + x1) * 0.5
			if top_row and absf(mid - cx) < 0.42:
				x0 = x1
				continue
			var pieces: Array = []
			if cx > x0 + 0.1 and cx < x1 - 0.1:
				pieces.append(Vector3(x0, cx - 0.035, -1.0))
				pieces.append(Vector3(cx + 0.035, x1, 1.0))
			else:
				pieces.append(Vector3(x0, x1, 0.0))
			for pc in pieces:
				var piece: Vector3 = pc
				var a0: float = piece.x
				var a1: float = piece.y
				var sgn: float = piece.z
				var col: Color = _col(palette[rng.randi_range(0, palette.size() - 1)])
				col = col.darkened(0.05 * float(row % 2))
				var zj: float = rng.randf_range(-0.015, 0.015)
				var rot: Vector3 = Vector3(rng.randf_range(-0.02, 0.02), rng.randf_range(-0.03, 0.03), rng.randf_range(-0.015, 0.015))
				var drop: float = 0.0
				if sgn != 0.0:
					rot.z += sgn * rng.randf_range(0.03, 0.07)
					zj += sgn * 0.025
					drop = rng.randf_range(0.0, 0.03)
				var bh: float = hh * 0.5 - 0.014
				var ctr: Vector3 = Vector3((a0 + a1) * 0.5, y + hh * 0.5 - drop, zj)
				var hs: Vector3 = Vector3((a1 - a0) * 0.5 - 0.014, bh, depth - absf(zj))
				var lon: int = 14
				if hs.x < 0.2:
					lon = 10
				var mz: float = 0.25
				if top_row:
					mz = 1.0
				_block(b, Transform3D(Basis.from_euler(rot), ctr), hs, 0.32, col, mz, moss, 0.028, rng.randf() * 50.0, 0.0, 0.0, 7, lon)
			x0 = x1
		y += h
	# ember-lit fissure (both faces), slightly proud of the core in the split joints
	for face in range(2):
		var zf: float = 0.176
		if face == 1:
			zf = -0.176
		var P: Array = []
		var C: Array = []
		var U: Array = []
		var steps: int = 22
		for i in range(steps + 1):
			var yy: float = 0.06 + 2.2 * float(i) / float(steps)
			var cx2: float = _crack_x(yy)
			var w2: float = 0.03 + 0.015 * sin(yy * 11.0)
			var rp: PackedVector3Array = PackedVector3Array([Vector3(cx2 - w2, yy, zf), Vector3(cx2 + w2, yy, zf)])
			var hot: float = 0.55 + 0.45 * sin(yy * 4.0 + 1.0)
			var ce: Color = _mix(_col("ff8a3a", 0.8), _col("ffd27a", 1.0), hot)
			P.append(rp)
			C.append(PackedColorArray([ce, ce]))
			U.append(PackedVector2Array([Vector2.ZERO, Vector2.ZERO]))
		_sheet(b, P, C, U, 0.004)
	# iron cramps across the fissure: one holding, one sheared
	var iron: Color = _col("4b4239")
	for k in range(2):
		var yy2: float = 0.93 + float(k) * 0.89
		var cx3: float = _crack_x(yy2)
		for face2 in range(2):
			var zf2: float = 0.318
			if face2 == 1:
				zf2 = -0.318
			if k == 1:
				_block(b, Transform3D(Basis.from_euler(Vector3(0.0, 0.0, 0.25)), Vector3(cx3 - 0.13, yy2 + 0.02, zf2)), Vector3(0.1, 0.022, 0.012), 0.5, iron, 0.0, moss, 0.004, 9.0, 0.6, 0.0, 4, 8)
			else:
				_block(b, Transform3D(Basis.from_euler(Vector3(0.0, 0.0, -0.06)), Vector3(cx3, yy2, zf2)), Vector3(0.22, 0.022, 0.012), 0.5, iron, 0.0, moss, 0.004, 7.0, 0.6, 0.0, 4, 8)
	# fallen top stone and rubble on both sides
	_block(b, Transform3D(Basis.from_euler(Vector3(0.3, 0.6, 0.25)), Vector3(-0.15, 0.13, 0.42)), Vector3(0.24, 0.13, 0.16), 0.32, _col("b49b7d"), 0.6, moss, 0.03, 4.0, 0.0, 0.0, 6, 12)
	for i in range(12):
		var sz: float = rng.randf_range(0.04, 0.1)
		var zs: float = rng.randf_range(0.34, 0.44)
		if i % 2 == 1:
			zs = -zs
		var px: float = _crack_x(0.0) + rng.randf_range(-0.9, 0.9)
		_block(b, Transform3D(Basis.from_euler(Vector3(rng.randf() * 3.0, rng.randf() * 3.0, rng.randf() * 3.0)), Vector3(px, sz * 0.6, zs)), Vector3(sz, sz * 0.7, sz * 0.85), 0.45, _col(palette[i % palette.size()]), 0.3, moss, 0.02, float(i) * 3.3, 0.0, 0.0, 4, 7)

static func _log(b: Buf, a: Vector3, z: Vector3, r: float, seed: float, sharpen: bool, broken_end: bool) -> void:
	var bark: Color = _col("5a4431")
	var bark2: Color = _col("776552")
	var hewn: Color = _col("b88d5c")
	var pts: PackedVector3Array = PackedVector3Array()
	var rad: PackedFloat32Array = PackedFloat32Array()
	var cols: PackedColorArray = PackedColorArray()
	var dir: Vector3 = z - a
	var perp: Vector3 = dir.cross(Vector3.FORWARD)
	if perp.length_squared() < 0.0001:
		perp = dir.cross(Vector3.RIGHT)
	perp = perp.normalized()
	var cnt: int = 10
	for i in range(cnt):
		var t: float = float(i) / float(cnt - 1)
		pts.append(a + dir * t + perp * sin(t * PI) * 0.025 * sin(seed))
		var rr: float = r * (1.0 + 0.05 * sin(t * 11.0 + seed) - 0.06 * t)
		var cc: Color = _mix(bark, bark2, _h(seed + t * 7.0))
		if sharpen and t > 0.72:
			var k: float = (t - 0.72) / 0.28
			rr *= maxf(1.0 - k * 1.0, 0.0)
			cc = _mix(cc, hewn, k * 1.5)
		rad.append(rr)
		cols.append(cc)
	var capr: Color = _col("8a6342")
	var capc: Color = _col("dcb787")
	if broken_end:
		capc = _col("e6c695")
	_tube(b, pts, rad, cols, 11, PackedFloat32Array(), 0.0, 0.035, true, capc, capr)

static func _splinters(b: Buf, at: Vector3, toward: Vector3, r: float, seed: float) -> void:
	var raw: Color = _col("d7b07a")
	for i in range(6):
		var ang: float = TAU * float(i) / 6.0 + seed
		var off: Vector3 = Vector3(0.0, cos(ang), sin(ang)) * r * 0.55
		var tip: Vector3 = at + off * 1.1 + toward.normalized() * (0.05 + 0.07 * _h(seed + float(i)))
		var pts: PackedVector3Array = PackedVector3Array([at + off, (at + off).lerp(tip, 0.5), tip])
		var rad: PackedFloat32Array = PackedFloat32Array([r * 0.22, r * 0.12, 0.002])
		_tube(b, pts, rad, _fill_c(3, raw), 4, PackedFloat32Array(), 0.0, 0.0, false, raw, raw)

static func _lash(b: Buf, ctr: Vector3, axis: Vector3, r: float) -> void:
	var rope: Color = _col("a88d5e")
	for k in range(3):
		var c: Vector3 = ctr + axis.normalized() * (float(k) - 1.0) * 0.038
		var pts: PackedVector3Array = _circle(c, axis, r + 0.018, 16)
		_tube(b, pts, _fill_f(pts.size(), 0.02), _fill_c(pts.size(), rope.darkened(0.08 * float(k))), 6, PackedFloat32Array(), 0.0, 0.0, false, rope, rope)

static func _build_timber(b: Buf) -> void:
	var iron: Color = _col("3f3832")
	# leaning uprights with sharpened tops
	var postA0: Vector3 = Vector3(-1.22, -0.05, 0.02)
	var postA1: Vector3 = Vector3(-1.32, 2.55, -0.04)
	var postB0: Vector3 = Vector3(1.2, -0.05, -0.02)
	var postB1: Vector3 = Vector3(1.36, 2.45, 0.05)
	_log(b, postA0, postA1, 0.17, 1.0, true, false)
	_log(b, postB0, postB1, 0.16, 2.0, true, false)
	# stacked rails, alternating front/back
	var ys: Array = [0.2, 0.58, 1.0, 1.42, 1.84]
	for i in range(ys.size()):
		var yy: float = ys[i]
		var zz: float = 0.09
		if i % 2 == 1:
			zz = -0.09
		var r: float = 0.17 + 0.025 * _h(float(i) * 4.1)
		if i == 2:
			# snapped rail sagging at the break
			var a: Vector3 = Vector3(-1.46, yy + 0.04, zz)
			var m1: Vector3 = Vector3(0.1, yy - 0.12, zz + 0.03)
			var m2: Vector3 = Vector3(0.2, yy - 0.15, zz + 0.02)
			var z2: Vector3 = Vector3(1.46, yy - 0.02, zz)
			_log(b, a, m1, r, 11.0, false, true)
			_log(b, z2, m2, r * 0.97, 12.0, false, true)
			_splinters(b, m1, m2 - m1, r, 0.4)
			_splinters(b, m2, m1 - m2, r, 1.7)
		else:
			_log(b, Vector3(-1.47, yy + 0.03 * sin(float(i) * 2.0), zz), Vector3(1.47, yy - 0.03 * sin(float(i) * 2.0), zz), r, float(i) * 5.0 + 3.0, false, false)
	# cross braces readable from both faces
	_log(b, Vector3(-1.3, 0.25, 0.25), Vector3(1.22, 2.18, 0.24), 0.095, 21.0, false, false)
	_log(b, Vector3(1.28, 0.3, -0.25), Vector3(-1.18, 2.12, -0.24), 0.095, 22.0, false, false)
	# sharpened stakes along the crest
	_log(b, Vector3(-0.55, 1.75, 0.0), Vector3(-0.75, 2.58, 0.12), 0.08, 31.0, true, false)
	_log(b, Vector3(0.05, 1.8, -0.02), Vector3(0.22, 2.5, -0.14), 0.075, 32.0, true, false)
	_log(b, Vector3(0.6, 1.78, 0.03), Vector3(0.66, 2.56, 0.1), 0.08, 33.0, true, false)
	# rope lashings and iron bands
	var axA: Vector3 = postA1 - postA0
	var axB: Vector3 = postB1 - postB0
	_lash(b, postA0 + axA * (1.84 / 2.6), axA, 0.17)
	_lash(b, postB0 + axB * (0.6 / 2.5), axB, 0.16)
	for k in range(2):
		var hA: float = 0.32 + float(k) * 0.42
		var ca: PackedVector3Array = _circle(postA0 + axA * hA, axA, 0.178, 18)
		_tube(b, ca, _fill_f(ca.size(), 0.016), _fill_c(ca.size(), iron), 5, PackedFloat32Array(), 0.7, 0.0, false, iron, iron)
		var cb: PackedVector3Array = _circle(postB0 + axB * (0.5 + float(k) * 0.3), axB, 0.168, 18)
		_tube(b, cb, _fill_f(cb.size(), 0.016), _fill_c(cb.size(), iron), 5, PackedFloat32Array(), 0.7, 0.0, false, iron, iron)
	# nail heads where braces cross rails
	for k2 in range(6):
		var tz: float = 0.37
		if k2 % 2 == 1:
			tz = -0.37
		var tx: float = -0.9 + float(k2) * 0.36
		var yb: float = 0.25 + (tx + 1.3) / 2.52 * 1.93
		_block(b, Transform3D(Basis.IDENTITY, Vector3(tx, yb, tz * 0.95)), Vector3(0.022, 0.022, 0.012), 0.6, iron, 0.0, iron, 0.002, float(k2), 0.7, 0.0, 3, 6)
	# churned ground lip
	for i2 in range(7):
		var zs: float = 0.36
		if i2 % 2 == 0:
			zs = -0.36
		_block(b, Transform3D(Basis.from_euler(Vector3(0.2, float(i2), 0.1)), Vector3(-1.3 + float(i2) * 0.43, 0.02, zs)), Vector3(0.16, 0.06, 0.1), 0.7, _col("6b5a45"), 0.8, _col("6f8a46"), 0.02, float(i2) * 2.0, 0.0, 0.0, 4, 8)

# ================================================================ ANCHOR
static func anchor(n: Node3D) -> void:
	if not _cache.has("anchor_body"):
		var am: ArrayMesh = ArrayMesh.new()
		var b: Buf = Buf.new()
		_build_anchor_body(b)
		b.commit(am, _mat("anchor_body", 0.0, 2.2, 0.35, 0.0, Color.WHITE, 0.6))
		_cache["anchor_body"] = am
		var am2: ArrayMesh = ArrayMesh.new()
		var b2: Buf = Buf.new()
		_build_anchor_ribbons(b2)
		b2.commit(am2, _mat("anchor_ribbon", 0.055, 1.9, 0.35, 0.25, Color(1.0, 0.9, 0.6), 0.5))
		_cache["anchor_ribbon"] = am2
	_place(n, _cache["anchor_body"] as Mesh, true)
	_place(n, _cache["anchor_ribbon"] as Mesh, false)

static func _build_anchor_body(b: Buf) -> void:
	var brass: Color = _col("d8b468")
	var dark: Color = _col("7d5f30")
	var c: Vector3 = Vector3(0.0, -0.45, 0.0)
	var R: float = 0.28
	var rxf: Transform3D = Transform3D(Basis.IDENTITY, c)
	_torus(b, rxf, R, 0.05, 40, 12, brass, dark, 0.85, 0.0)
	# twisted filigree wire wound round the ring
	var fil: PackedVector3Array = PackedVector3Array()
	var steps: int = 160
	for i in range(steps + 1):
		var t: float = TAU * float(i) / float(steps)
		var tw: float = t * 9.0
		var rr: float = R + 0.056 * cos(tw)
		fil.append(c + Vector3(cos(t) * rr, sin(t) * rr, 0.056 * sin(tw)))
	_tube(b, fil, _fill_f(fil.size(), 0.0095), _fill_c(fil.size(), _col("a77b3a")), 5, PackedFloat32Array(), 0.85, 0.0, false, brass, brass)
	# knuckle collars at the cardinal points (not the mount)
	var collar: PackedVector2Array = PackedVector2Array([Vector2(0.0, -0.045), Vector2(0.06, -0.044), Vector2(0.071, -0.028), Vector2(0.064, -0.012), Vector2(0.077, 0.0), Vector2(0.064, 0.012), Vector2(0.071, 0.028), Vector2(0.06, 0.044), Vector2(0.0, 0.045)])
	var ccol: PackedColorArray = _fill_c(collar.size(), _col("e6c983"))
	for k in range(3):
		var ang: float = PI + float(k) * PI * 0.5
		var p: Vector3 = c + Vector3(cos(ang), sin(ang), 0.0) * R
		var tang: Vector3 = Vector3(-sin(ang), cos(ang), 0.0)
		_lathe(b, Transform3D(_basis_y(tang, 0.3), p), collar, ccol, 14, PackedFloat32Array(), 0.85, 0.0, 0.0, 0.0)
	# hanging luminous drop beneath the ring
	var gem: PackedVector2Array = PackedVector2Array([Vector2(0.0, -0.95), Vector2(0.02, -0.925), Vector2(0.04, -0.885), Vector2(0.042, -0.86), Vector2(0.03, -0.84), Vector2(0.018, -0.82), Vector2(0.0, -0.815)])
	var gcol: PackedColorArray = PackedColorArray([_col("eaffff", 1.0), _col("bff6ff", 1.0), _col("8fe8ff", 0.9), _col("8fe8ff", 0.85), _col("c7a050", 0.0), _col("c7a050", 0.0), _col("c7a050", 0.0)])
	_lathe(b, Transform3D.IDENTITY, gem, gcol, 12, PackedFloat32Array(), 0.1, 0.0, 0.0, 0.0)
	var hang: PackedVector3Array = PackedVector3Array([Vector3(0.0, -0.77, 0.0), Vector3(0.0, -0.8, 0.0), Vector3(0.0, -0.83, 0.0)])
	_tube(b, hang, PackedFloat32Array([0.012, 0.01, 0.014]), _fill_c(3, dark), 6, PackedFloat32Array(), 0.85, 0.0, false, dark, dark)
	# crown mount with scalloped flare and finial (origin = mount point)
	var crown: PackedVector2Array = PackedVector2Array([Vector2(0.0, -0.165), Vector2(0.05, -0.162), Vector2(0.072, -0.135), Vector2(0.066, -0.1), Vector2(0.055, -0.085), Vector2(0.085, -0.062), Vector2(0.135, -0.035), Vector2(0.152, -0.015), Vector2(0.13, 0.004), Vector2(0.075, 0.02), Vector2(0.042, 0.035), Vector2(0.036, 0.06), Vector2(0.052, 0.082), Vector2(0.04, 0.105), Vector2(0.018, 0.14), Vector2(0.006, 0.175), Vector2(0.0, 0.19)])
	var cc: PackedColorArray = PackedColorArray()
	for i in range(crown.size()):
		var t2: float = float(i) / float(crown.size() - 1)
		cc.append(_mix(dark, brass.lightened(0.1), 0.5 + 0.5 * sin(t2 * 9.0)))
	_lathe(b, Transform3D.IDENTITY, crown, cc, 32, PackedFloat32Array(), 0.85, 0.06, 8.0, 0.0)
	# small luminous inlay band on the flare
	var band: PackedVector2Array = PackedVector2Array([Vector2(0.142, -0.03), Vector2(0.149, -0.022), Vector2(0.15, -0.012)])
	_lathe(b, Transform3D(Basis.IDENTITY, Vector3(0.0, 0.0005, 0.0)), band, _fill_c(3, _col("aef3ff", 0.75)), 32, PackedFloat32Array(), 0.0, 0.06, 8.0, 0.0)
	# inner bell with clapper
	var bell_out: PackedVector2Array = PackedVector2Array([Vector2(0.088, -0.443), Vector2(0.097, -0.437), Vector2(0.09, -0.42), Vector2(0.072, -0.39), Vector2(0.062, -0.33), Vector2(0.058, -0.28), Vector2(0.05, -0.248), Vector2(0.026, -0.23), Vector2(0.0, -0.226)])
	var bell_in: PackedVector2Array = PackedVector2Array([Vector2(0.0, -0.245), Vector2(0.038, -0.256), Vector2(0.048, -0.3), Vector2(0.053, -0.36), Vector2(0.072, -0.42), Vector2(0.088, -0.443)])
	var bcol: PackedColorArray = PackedColorArray([_col("f0d48c"), _col("f0d48c"), _col("c99a4a"), _col("b48740"), _col("a8803e"), _col("b48740"), _col("c99a4a"), _col("d8b468"), _col("d8b468")])
	_lathe(b, Transform3D.IDENTITY, bell_out, bcol, 22, PackedFloat32Array(), 0.85, 0.0, 0.0, 0.0)
	_lathe(b, Transform3D.IDENTITY, bell_in, _fill_c(bell_in.size(), _col("4a3518")), 22, PackedFloat32Array(), 0.6, 0.0, 0.0, 0.0)
	var hook: PackedVector3Array = PackedVector3Array([Vector3(0.0, -0.17, 0.0), Vector3(0.0, -0.2, 0.0), Vector3(0.0, -0.23, 0.0)])
	_tube(b, hook, PackedFloat32Array([0.012, 0.01, 0.012]), _fill_c(3, dark), 6, PackedFloat32Array(), 0.85, 0.0, false, dark, dark)
	var clap: PackedVector3Array = PackedVector3Array([Vector3(0.0, -0.25, 0.0), Vector3(0.0, -0.33, 0.0), Vector3(0.0, -0.4, 0.0)])
	_tube(b, clap, PackedFloat32Array([0.004, 0.004, 0.004]), _fill_c(3, dark), 5, PackedFloat32Array(), 0.85, 0.0, false, dark, dark)
	_block(b, Transform3D(Basis.IDENTITY, Vector3(0.0, -0.41, 0.0)), Vector3(0.018, 0.02, 0.018), 1.0, _col("ffe7a6", 0.6), 0.0, dark, 0.0, 1.0, 0.5, 0.0, 6, 10)

static func _build_anchor_ribbons(b: Buf) -> void:
	var angs: Array = [PI * 1.22, PI * 1.5, PI * 1.8]
	var lens: Array = [0.5, 0.62, 0.46]
	for k in range(angs.size()):
		var a: float = angs[k]
		var L: float = lens[k]
		var radial: Vector3 = Vector3(cos(a), 0.0, sin(a))
		var tangent: Vector3 = Vector3(-sin(a), 0.0, cos(a))
		var P: Array = []
		var C: Array = []
		var U: Array = []
		var steps: int = 12
		for i in range(steps + 1):
			var t: float = float(i) / float(steps)
			var p: Vector3 = radial * (0.125 + 0.07 * t + 0.035 * sin(t * 3.4 + float(k))) + Vector3(0.0, -0.03 - L * t, 0.0) + Vector3(0.0, 0.0, -0.1 * t * t)
			var tw: float = t * 1.4 + float(k) * 0.5
			var sidev: Vector3 = tangent * cos(tw) + radial * sin(tw) * 0.6
			var w: float = 0.036 * (1.0 - 0.55 * t) + 0.004
			var tip: float = 0.0
			if i == steps:
				tip = 1.0
			var rp: PackedVector3Array = PackedVector3Array([p - sidev * w, p + sidev * w * (1.0 - tip * 0.9)])
			var cc: Color = _mix(_col("ffe2a0", 0.35), _col("9fe9ff", 0.95), t)
			P.append(rp)
			C.append(PackedColorArray([cc, cc.lightened(0.15)]))
			U.append(PackedVector2Array([Vector2(t, 0.0), Vector2(t, 0.0)]))
		_sheet(b, P, C, U, 0.003)
	# feathered wind vanes on the crown flanks
	for s in range(2):
		var ang2: float = 0.0
		if s == 1:
			ang2 = PI
		var ctr: Vector3 = Vector3(cos(ang2) * 0.13, -0.02, 0.0)
		_petal(b, ctr, ang2 - 0.35 * cos(ang2), -0.15, 0.24, 0.05, 0.6, 0.9, -0.25, _col("c99a4a", 0.0), _col("e8cf8c", 0.2), _col("b6f2ff", 0.9), 0.0, 0.35, float(s))
		_petal(b, ctr + Vector3(0.0, -0.035, -0.01), ang2 - 0.6 * cos(ang2), -0.05, 0.17, 0.035, 0.3, 0.8, -0.2, _col("c99a4a", 0.0), _col("e8cf8c", 0.2), _col("b6f2ff", 0.8), 0.0, 0.3, float(s) + 2.0)

# ================================================================ SPORES
static func spores(n: Node3D, fen: bool) -> void:
	var key: String = "spores_glade"
	if fen:
		key = "spores_fen"
	if not _cache.has(key):
		var am: ArrayMesh = ArrayMesh.new()
		var b: Buf = Buf.new()
		_build_spores(b, fen)
		var mat: ShaderMaterial = null
		if fen:
			mat = _mat(key, 0.014, 0.58, 0.45, 0.19, Color(0.55, 0.95, 1.0), 0.45)
		else:
			mat = _mat(key, 0.012, 0.9, 0.2, 0.0, Color.WHITE, 0.7)
		b.commit(am, mat)
		_cache[key] = am
	_place(n, _cache[key] as Mesh, true)

static func _build_spores(b: Buf, fen: bool) -> void:
	var rng: RandomNumberGenerator = RandomNumberGenerator.new()
	rng.seed = 5150
	if fen:
		rng.seed = 9091
	# mossy hummock, pebbles and a fallen twig
	var ground: Color = _col("5c7a3a")
	var lichen: Color = _col("8fae55")
	if fen:
		ground = _col("3d4d46")
		lichen = _col("9fb8a8")
	_block(b, Transform3D(Basis.from_euler(Vector3(0.0, 0.3, 0.0)), Vector3(-0.08, -0.035, 0.0)), Vector3(0.56, 0.08, 0.36), 0.85, ground, 0.9, lichen, 0.04, 2.0, 0.0, 0.0, 6, 14)
	_block(b, Transform3D(Basis.from_euler(Vector3(0.0, -0.5, 0.0)), Vector3(0.36, -0.03, -0.08)), Vector3(0.24, 0.06, 0.2), 0.85, ground.darkened(0.1), 0.9, lichen, 0.03, 5.0, 0.0, 0.0, 5, 12)
	for i in range(4):
		_block(b, Transform3D(Basis.from_euler(Vector3(0.3, float(i) * 1.3, 0.2)), Vector3(rng.randf_range(-0.5, 0.5), 0.01, rng.randf_range(-0.34, 0.34))), Vector3(0.04, 0.028, 0.034), 0.6, _col("8d8578"), 0.5, lichen, 0.01, float(i), 0.0, 0.0, 4, 7)
	var twig: PackedVector3Array = PackedVector3Array([Vector3(-0.55, 0.025, 0.28), Vector3(-0.3, 0.04, 0.3), Vector3(-0.08, 0.03, 0.34), Vector3(0.05, 0.02, 0.3)])
	_tube(b, twig, PackedFloat32Array([0.016, 0.014, 0.012, 0.006]), _fill_c(4, _col("5d4a38")), 5, PackedFloat32Array(), 0.0, 0.06, true, _col("a0825a"), _col("5d4a38"))
	# x, z, total height, cap radius, tilt x, tilt z, palette
	var specs: Array = [
		[-0.36, 0.04, 0.66, 0.17, 0.06, 0.1, 0],
		[-0.17, -0.13, 0.44, 0.12, -0.12, -0.08, 1],
		[-0.48, -0.16, 0.28, 0.085, -0.1, 0.22, 0],
		[0.12, 0.1, 0.52, 0.15, 0.1, -0.06, 2],
		[0.3, -0.12, 0.71, 0.18, -0.05, -0.12, 0],
		[0.45, 0.15, 0.3, 0.095, 0.15, -0.25, 1],
		[0.0, -0.22, 0.22, 0.07, -0.2, 0.05, 2],
		[-0.12, 0.22, 0.17, 0.055, 0.25, 0.1, 0],
		[0.23, 0.24, 0.13, 0.045, 0.2, -0.2, 1],
		[-0.27, 0.27, 0.1, 0.035, 0.3, 0.3, 2],
	]
	for i in range(specs.size()):
		var s: Array = specs[i]
		var h: float = s[2]
		var R: float = s[3]
		if fen:
			h = minf(h * 1.05, 0.73)
			R *= 0.88
		var gy: float = 0.02 - absf(float(s[0])) * 0.06
		_mushroom(b, Vector3(float(s[0]), gy, float(s[1])), h, R, Vector3(float(s[4]), rng.randf() * TAU, float(s[5])), fen, int(s[6]), float(i) * 7.3, rng)

static func _mushroom(b: Buf, base: Vector3, h: float, R: float, tilt: Vector3, fen: bool, pal: int, seed: float, rng: RandomNumberGenerator) -> void:
	var xf: Transform3D = Transform3D(Basis.from_euler(tilt), base)
	var ch: float = R * 0.55
	var rs: float = R * 0.22
	if fen:
		ch = R * 0.95
		rs = R * 0.15
	var stem_h: float = h - ch * 0.8
	# palettes
	var cap_top: Color = _col("6c2e7c")
	var cap_mid: Color = _col("a967c9")
	var cap_rim: Color = _col("ecd0f2")
	var gill: Color = _col("f4cadb", 0.3)
	var under: Color = _col("7a4f63")
	var stem_lo: Color = _col("8b7a5d")
	var stem_hi: Color = _col("f1e8d2")
	var spot: Color = _col("fbf4e4")
	if pal == 1:
		cap_top = _col("8c3a3a"); cap_mid = _col("c9704f"); cap_rim = _col("f2cfa6"); gill = _col("ffd9b8", 0.25)
	elif pal == 2:
		cap_top = _col("4e3b86"); cap_mid = _col("8e7ad6"); cap_rim = _col("dcd6f6"); gill = _col("d8ccff", 0.3)
	if fen:
		cap_top = _col("9fbfcc", 0.12); cap_mid = _col("cfe8ee", 0.18); cap_rim = _col("f2fdff", 0.35)
		gill = _col("86f4e6", 0.95); under = _col("4f7f8c", 0.4)
		stem_lo = _col("56686a", 0.0); stem_hi = _col("e2f4f4", 0.15); spot = _col("cffff6", 0.8)
		if pal == 1:
			cap_top = _col("b4a8d6", 0.12); gill = _col("c0a8ff", 0.95)
	var top_y: float = base.y + h
	# stem (with bulb), sway grows with height
	var sp: PackedVector2Array = PackedVector2Array([Vector2(0.0, -0.03), Vector2(rs * 1.45, -0.03), Vector2(rs * 1.55, 0.012), Vector2(rs * 1.2, stem_h * 0.16), Vector2(rs * 1.0, stem_h * 0.5), Vector2(rs * 0.88, stem_h * 0.84), Vector2(rs * 0.84, stem_h + 0.01), Vector2(0.0, stem_h + 0.012)])
	var scol: PackedColorArray = PackedColorArray()
	var ssw: PackedFloat32Array = PackedFloat32Array()
	for i in range(sp.size()):
		var t: float = clampf(sp[i].y / maxf(stem_h, 0.01), 0.0, 1.0)
		scol.append(_mix(stem_lo, stem_hi, pow(t, 0.5)))
		ssw.append(clampf((base.y + sp[i].y) / 0.75, 0.0, 1.0))
	_lathe(b, xf, sp, scol, 12, ssw, 0.0, 0.03, 3.0, seed)
	# skirt ring on the larger glade mushrooms, fine veil on the fen ones
	if R > 0.11:
		var ry: float = stem_h * 0.72
		var ring: PackedVector2Array = PackedVector2Array([Vector2(rs * 0.9, ry - 0.008), Vector2(rs * 1.9, ry - 0.035), Vector2(rs * 1.95, ry - 0.03), Vector2(rs * 0.9, ry + 0.01)])
		var rsw: float = clampf((base.y + ry) / 0.75, 0.0, 1.0)
		_lathe(b, xf, ring, _fill_c(4, stem_hi.darkened(0.05)), 14, _fill_f(4, rsw), 0.0, 0.08, 7.0, seed)
	# cap: closed profile, underside out to rim then dome to apex
	var y_in: float = stem_h - 0.004
	var drop: float = ch * 0.06
	if fen:
		drop = ch * 0.38
	var y_rim: float = stem_h - drop
	var cp: PackedVector2Array = PackedVector2Array()
	var ccol: PackedColorArray = PackedColorArray()
	var csw: PackedFloat32Array = PackedFloat32Array()
	cp.append(Vector2(rs * 0.8, y_in)); ccol.append(under)
	cp.append(Vector2(R * 0.55, lerpf(y_in, y_rim, 0.5) - 0.004)); ccol.append(under)
	cp.append(Vector2(R * 0.96, y_rim)); ccol.append(_mix(under, cap_rim, 0.6))
	cp.append(Vector2(R * 1.0, y_rim + 0.008)); ccol.append(cap_rim)
	var NS: int = 7
	for s in range(1, NS + 1):
		var a: float = float(s) / float(NS) * PI * 0.5
		var r: float = R * pow(cos(a), 0.6)
		var yy: float = y_rim + 0.01 + ch * sin(a)
		if fen:
			r = R * pow(cos(a), 1.25)
			yy = y_rim + 0.01 + (ch + drop) * pow(sin(a), 0.7)
		if s == NS:
			r = 0.0
		cp.append(Vector2(r, yy))
		var tt: float = float(s) / float(NS)
		var cc: Color = _mix(cap_rim, cap_mid, tt * 1.8)
		if tt > 0.55:
			cc = _mix(cap_mid, cap_top, (tt - 0.55) / 0.45)
		ccol.append(cc)
	for i in range(cp.size()):
		csw.append(clampf((base.y + cp[i].y) / 0.75, 0.0, 1.0))
	_lathe(b, xf, cp, ccol, 20, csw, 0.0, 0.035, 5.0, seed)
	# delicate gills
	var G: int = 22
	if fen:
		G = 16
	if R < 0.06:
		G = 12
	var r_in: float = rs * 1.0
	var r_out: float = R * 0.93
	for g in range(G):
		var ga: float = TAU * float(g) / float(G) + 0.07 * sin(float(g) * 2.3 + seed)
		var dir: Vector3 = Vector3(cos(ga), 0.0, sin(ga))
		var P: Array = []
		var C: Array = []
		var U: Array = []
		for k in range(2):
			var rp: PackedVector3Array = PackedVector3Array()
			var rc: PackedColorArray = PackedColorArray()
			var ru: PackedVector2Array = PackedVector2Array()
			for q in range(5):
				var t: float = float(q) / 4.0
				var rr: float = lerpf(r_in, r_out, t)
				var yu: float = 0.0
				if rr < R * 0.55:
					yu = lerpf(y_in, lerpf(y_in, y_rim, 0.5) - 0.004, (rr - rs * 0.8) / maxf(R * 0.55 - rs * 0.8, 0.001))
				else:
					yu = lerpf(lerpf(y_in, y_rim, 0.5) - 0.004, y_rim, (rr - R * 0.55) / (R * 0.41))
				yu -= 0.003
				if k == 1:
					yu -= R * 0.13 * sin(PI * clampf(t * 1.1, 0.0, 1.0)) + 0.002
				var lp: Vector3 = dir * rr + Vector3(0.0, yu, 0.0)
				rp.append(xf * lp)
				var gc: Color = gill.darkened(0.15 * float(k))
				rc.append(gc)
				ru.append(Vector2(clampf((base.y + yu) / 0.75, 0.0, 1.0), 0.0))
			P.append(rp); C.append(rc); U.append(ru)
		_sheet(b, P, C, U, 0.0015)
	# raised spots on the dome
	var spots: int = int(4.0 + R * 45.0)
	if fen:
		spots = int(2.0 + R * 20.0)
	var spot_basis: Vector3 = Vector3(0.0, y_rim - ch * 0.6, 0.0)
	for k2 in range(spots):
		var a2: float = rng.randf_range(0.15, 0.95) * PI * 0.5
		var th: float = rng.randf() * TAU
		var r2: float = R * pow(cos(a2), 0.6)
		var y2: float = y_rim + 0.01 + ch * sin(a2)
		if fen:
			r2 = R * pow(cos(a2), 1.25)
			y2 = y_rim + 0.01 + (ch + drop) * pow(sin(a2), 0.7)
		var lp2: Vector3 = Vector3(cos(th) * r2, y2, sin(th) * r2)
		var nn: Vector3 = (lp2 - spot_basis).normalized()
		var sz: float = R * rng.randf_range(0.07, 0.15)
		var sxf: Transform3D = xf * Transform3D(_basis_y(nn, rng.randf() * TAU), lp2 + nn * sz * 0.08)
		_block(b, sxf, Vector3(sz, sz * 0.32, sz * 0.82), 1.0, spot, 0.0, spot, 0.0, seed, 0.0, clampf(top_y / 0.75, 0.0, 1.0), 4, 7)

# ================================================================ BLOOM
static func bloom(n: Node3D) -> void:
	if not _cache.has("bloom"):
		var am: ArrayMesh = ArrayMesh.new()
		var b: Buf = Buf.new()
		_build_bloom(b)
		b.commit(am, _mat("bloom", 0.04, 0.48, 0.5, 0.09, Color(0.75, 1.0, 0.95), 0.55))
		_cache["bloom"] = am
	_place(n, _cache["bloom"] as Mesh, true)

static func _build_bloom(b: Buf) -> void:
	# root tuft
	_block(b, Transform3D(Basis.from_euler(Vector3(0.0, 0.4, 0.0)), Vector3(0.0, -0.02, 0.0)), Vector3(0.17, 0.055, 0.14), 0.85, _col("4f6b3a"), 1.0, _col("86a85a"), 0.03, 4.0, 0.0, 0.0, 5, 12)
	for k in range(4):
		var a: float = float(k) * TAU / 4.0 + 0.4
		var root: PackedVector3Array = PackedVector3Array([Vector3(0.0, 0.03, 0.0), Vector3(cos(a) * 0.1, 0.035, sin(a) * 0.1), Vector3(cos(a + 0.4) * 0.19, 0.0, sin(a + 0.4) * 0.19)])
		_tube(b, root, PackedFloat32Array([0.018, 0.012, 0.004]), _fill_c(3, _col("6a5a3c")), 5, PackedFloat32Array(), 0.0, 0.0, false, _col("6a5a3c"), _col("6a5a3c"))
	# arching stem
	var stem: PackedVector3Array = PackedVector3Array([Vector3(0.0, 0.0, 0.0), Vector3(0.025, 0.22, 0.01), Vector3(0.01, 0.46, -0.03), Vector3(-0.035, 0.68, -0.005), Vector3(-0.01, 0.82, 0.015), Vector3(0.0, 0.88, 0.01)])
	var srad: PackedFloat32Array = PackedFloat32Array([0.034, 0.03, 0.027, 0.025, 0.024, 0.026])
	var scol: PackedColorArray = PackedColorArray()
	var ssw: PackedFloat32Array = PackedFloat32Array()
	for i in range(stem.size()):
		scol.append(_mix(_col("3f6b48"), _col("7fb58a"), stem[i].y))
		ssw.append(stem[i].y * 0.5)
	_tube(b, stem, srad, scol, 8, ssw, 0.0, 0.0, false, scol[0], scol[0])
	# broad leaves
	var leaf_data: Array = [[0.22, 0.6, 0.32], [0.38, 3.0, 0.27], [0.55, 4.6, 0.2]]
	for ld in leaf_data:
		var arr: Array = ld
		var ly: float = arr[0]
		var la: float = arr[1]
		var ll: float = arr[2]
		var lc: Vector3 = Vector3(0.015, ly, 0.0)
		var lsw: float = ly * 0.5
		_petal(b, lc, la, -0.35, ll, 0.07, 0.25, 1.0, -0.35, _col("2f5b3e"), _col("5f9b62"), _col("b8dc8a", 0.15), lsw, lsw + 0.35, la)
	# calyx
	var calyx: PackedVector2Array = PackedVector2Array([Vector2(0.0, 0.84), Vector2(0.032, 0.85), Vector2(0.05, 0.875), Vector2(0.06, 0.9), Vector2(0.045, 0.915), Vector2(0.0, 0.92)])
	var cxf: Transform3D = Transform3D.IDENTITY
	_lathe(b, cxf, calyx, PackedColorArray([_col("3d6f55"), _col("4f8a68"), _col("6aa47c"), _col("93c99a"), _col("bfe6c8", 0.3), _col("e8fff0", 0.6)]), 14, _fill_f(6, 0.45), 0.0, 0.12, 5.0, 0.0)
	var ctr: Vector3 = Vector3(0.0, 0.905, 0.0)
	# outer recurved petals
	for k2 in range(7):
		var a2: float = float(k2) * TAU / 7.0 + 0.2
		var L: float = 0.33 + 0.04 * sin(float(k2) * 2.7)
		_petal(b, ctr + Vector3(cos(a2), 0.0, sin(a2)) * 0.03, a2, -0.25, L, 0.11, 0.85, 1.25, 0.28, _col("2a8a92", 0.1), _col("f2edd2", 0.25), _col("ffc773", 0.75), 0.46, 0.9, float(k2))
	# inner cupped petals
	for k3 in range(5):
		var a3: float = float(k3) * TAU / 5.0 + 0.55
		_petal(b, ctr + Vector3(cos(a3), 0.01, sin(a3)) * 0.02, a3, -1.4, 0.19, 0.075, 0.25, 0.6, 0.35, _col("6fd0c8", 0.3), _col("f8f6e6", 0.55), _col("c8fff4", 0.95), 0.46, 0.7, float(k3) + 9.0)
	# luminous stamens
	for k4 in range(9):
		var a4: float = float(k4) * TAU / 9.0
		var rr: float = 0.035 + 0.02 * _h(float(k4))
		var hh: float = 0.11 + 0.05 * _h(float(k4) * 3.1)
		var tip: Vector3 = ctr + Vector3(cos(a4) * rr * 1.8, hh, sin(a4) * rr * 1.8)
		var fil: PackedVector3Array = PackedVector3Array([ctr + Vector3(0.0, 0.01, 0.0), ctr + Vector3(cos(a4) * rr, hh * 0.6, sin(a4) * rr), tip])
		_tube(b, fil, PackedFloat32Array([0.005, 0.004, 0.003]), PackedColorArray([_col("e9f6d0", 0.3), _col("f6ffe8", 0.5), _col("ffffff", 0.7)]), 4, PackedFloat32Array([0.46, 0.62, 0.72]), 0.0, 0.0, false, _col("ffffff"), _col("ffffff"))
		_block(b, Transform3D(Basis.IDENTITY, tip), Vector3(0.013, 0.016, 0.013), 1.0, _col("a8fff0", 1.0), 0.0, _col("ffffff"), 0.0, float(k4), 0.0, 0.72, 4, 7)
	# glowing heart
	var heart: PackedVector2Array = PackedVector2Array([Vector2(0.0, 0.9), Vector2(0.03, 0.91), Vector2(0.034, 0.935), Vector2(0.02, 0.955), Vector2(0.0, 0.96)])
	_lathe(b, cxf, heart, PackedColorArray([_col("ffd77a", 0.8), _col("ffe9a8", 0.9), _col("fff4cf", 1.0), _col("ffffff", 1.0), _col("ffffff", 1.0)]), 12, _fill_f(5, 0.5), 0.0, 0.1, 6.0, 0.0)

# ================================================================ LANTERN
static func lantern(n: Node3D) -> void:
	if not _cache.has("lantern"):
		var am: ArrayMesh = ArrayMesh.new()
		var b: Buf = Buf.new()
		_build_lantern(b)
		b.commit(am, _mat("lantern", 0.0, 2.6, 1.0, 0.0, Color.WHITE, 0.55))
		_cache["lantern"] = am
	_place(n, _cache["lantern"] as Mesh, true)

static func _build_lantern(b: Buf) -> void:
	var iron: Color = _col("3d342c")
	var copper: Color = _col("b0703f")
	var verd: Color = _col("62a68a")
	# footed base
	var foot: PackedVector2Array = PackedVector2Array([Vector2(0.0, -0.245), Vector2(0.09, -0.245), Vector2(0.135, -0.238), Vector2(0.148, -0.22), Vector2(0.13, -0.205), Vector2(0.105, -0.192), Vector2(0.1, -0.172), Vector2(0.0, -0.172)])
	_lathe(b, Transform3D.IDENTITY, foot, PackedColorArray([iron, iron, iron.lightened(0.15), iron.lightened(0.25), iron, iron.darkened(0.2), iron, iron]), 24, PackedFloat32Array(), 0.6, 0.04, 6.0, 0.0)
	# glowing lens with a hot core belt
	var lens: PackedVector2Array = PackedVector2Array([Vector2(0.0, -0.172), Vector2(0.075, -0.168), Vector2(0.108, -0.125), Vector2(0.12, -0.06), Vector2(0.122, 0.0), Vector2(0.114, 0.065), Vector2(0.088, 0.122), Vector2(0.06, 0.146), Vector2(0.0, 0.152)])
	var lcol: PackedColorArray = PackedColorArray([_col("c46a2a", 0.4), _col("e08a3a", 0.6), _col("ffb35a", 0.85), _col("ffd590", 1.0), _col("ffe7b5", 1.0), _col("ffd590", 1.0), _col("ffb35a", 0.85), _col("e08a3a", 0.6), _col("c46a2a", 0.4)])
	_lathe(b, Transform3D.IDENTITY, lens, lcol, 24, PackedFloat32Array(), 0.0, 0.0, 0.0, 0.0)
	# twisted cage bars following the lens
	for k in range(6):
		var pts: PackedVector3Array = PackedVector3Array()
		var a0: float = float(k) * TAU / 6.0
		for i in range(lens.size()):
			var pr: Vector2 = lens[i]
			var t: float = float(i) / float(lens.size() - 1)
			var a: float = a0 + 0.35 * t
			var rr: float = maxf(pr.x, 0.07) + 0.013
			pts.append(Vector3(cos(a) * rr, clampf(pr.y, -0.168, 0.148), sin(a) * rr))
		_tube(b, pts, _fill_f(pts.size(), 0.0105), _fill_c(pts.size(), iron.lightened(0.05)), 5, PackedFloat32Array(), 0.6, 0.0, false, iron, iron)
	# hoops
	for hy in [-0.12, 0.085]:
		var yv: float = hy
		var rr2: float = 0.134
		if yv > 0.0:
			rr2 = 0.126
		_torus(b, Transform3D(Basis.from_euler(Vector3(PI * 0.5, 0.0, 0.0)), Vector3(0.0, yv, 0.0)), rr2, 0.009, 28, 6, iron.lightened(0.2), iron, 0.6, 0.0)
	# copper roof with verdigris creases and scalloped eave
	var roof: PackedVector2Array = PackedVector2Array([Vector2(0.0, 0.14), Vector2(0.1, 0.145), Vector2(0.152, 0.16), Vector2(0.156, 0.172), Vector2(0.115, 0.19), Vector2(0.075, 0.235), Vector2(0.05, 0.275), Vector2(0.036, 0.298), Vector2(0.047, 0.31), Vector2(0.03, 0.33), Vector2(0.0, 0.336)])
	var rcol: PackedColorArray = PackedColorArray([copper.darkened(0.4), copper.darkened(0.2), copper.lightened(0.15), copper, _mix(copper, verd, 0.6), copper, _mix(copper, verd, 0.7), verd, copper.lightened(0.2), copper, copper.darkened(0.1)])
	_lathe(b, Transform3D.IDENTITY, roof, rcol, 24, PackedFloat32Array(), 0.75, 0.05, 6.0, 0.0)
	# bail ring and hook
	_torus(b, Transform3D(Basis.from_euler(Vector3(0.0, PI * 0.5, 0.0)), Vector3(0.0, 0.365, 0.0)), 0.032, 0.008, 18, 6, iron.lightened(0.2), iron, 0.6, 0.0)
	var hook: PackedVector3Array = PackedVector3Array()
	for i2 in range(12):
		var t2: float = float(i2) / 11.0
		var ang: float = -PI * 0.5 + t2 * PI * 1.35
		hook.append(Vector3(0.0, 0.43, 0.0) + Vector3(0.0, sin(ang) * 0.035, cos(ang) * 0.035) + Vector3(0.0, 0.0, -0.0))
	var stemh: PackedVector3Array = PackedVector3Array([Vector3(0.0, 0.392, 0.0), Vector3(0.0, 0.395, 0.0)])
	stemh.append_array(hook)
	var hr: PackedFloat32Array = _fill_f(stemh.size(), 0.0075)
	hr[hr.size() - 1] = 0.004
	_tube(b, stemh, hr, _fill_c(stemh.size(), iron.lightened(0.1)), 6, PackedFloat32Array(), 0.6, 0.0, true, iron, iron)
