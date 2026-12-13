extends RefCounted

const MINT: Color = Color(0.40, 0.82, 0.70)
const DEEP: Color = Color(0.12, 0.33, 0.50)
const PALE: Color = Color(0.62, 0.92, 0.80)
const INNER: Color = Color(0.03, 0.22, 0.25)
const VOID: Color = Color(0.01, 0.06, 0.08)
const STITCH: Color = Color(0.93, 0.66, 0.24)
const EYE: Color = Color(1.0, 0.74, 0.34)
const BRASS: Color = Color(0.62, 0.42, 0.16)
const AMBER: Color = Color(1.0, 0.56, 0.12)
const HEM: Color = Color(0.20, 0.52, 0.56)

const SHADER_CODE: String = """
shader_type spatial;
render_mode cull_back, diffuse_lambert_wrap;
void fragment() {
	vec3 lin = pow(COLOR.rgb, vec3(2.2));
	ALBEDO = lin;
	float rim = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.0);
	EMISSION = lin * COLOR.a * 1.3 + vec3(0.10, 0.42, 0.36) * rim * 0.22 * (1.0 - UV.y);
	ROUGHNESS = mix(0.72, 0.35, UV.y);
	METALLIC = UV.x;
}
"""

static var _mat: ShaderMaterial = null
static var _cache: Dictionary = {}
static var _v: PackedVector3Array = PackedVector3Array()
static var _n: PackedVector3Array = PackedVector3Array()
static var _c: PackedColorArray = PackedColorArray()
static var _u: PackedVector2Array = PackedVector2Array()
static var _seed: float = 0.0
static var _metal: float = 0.0


static func build(root: Node3D) -> Dictionary:
	var j: Dictionary = {}
	if _mat == null:
		var sh: Shader = Shader.new()
		sh.code = SHADER_CODE
		_mat = ShaderMaterial.new()
		_mat.shader = sh
	var body: Node3D = _pivot(j, root, "body", Vector3(0.0, 0.60, 0.0))
	_leaf(body, "shroud", _mesh("torso"))
	var head: Node3D = _pivot(j, body, "head", Vector3(0.0, 0.38, 0.0))
	_leaf(head, "hood", _mesh("hood"))
	_leaf(head, "face", _mesh("face"))
	var el: Node3D = _pivot(j, head, "eye_l", Vector3(0.052, 0.02, 0.125))
	_leaf(el, "eye", _mesh("eye"))
	var er: Node3D = _pivot(j, head, "eye_r", Vector3(-0.05, 0.015, 0.125))
	_leaf(er, "eye", _mesh("eye"))
	var bell: Node3D = _pivot(j, body, "bell", Vector3(0.06, 0.27, 0.175))
	_leaf(bell, "bell", _mesh("bell"))
	var s0: Node3D = _pivot(j, body, "skirt_0", Vector3(0.0, -0.10, 0.0))
	_leaf(s0, "tails", _mesh("skirt_0"))
	var s1: Node3D = _pivot(j, s0, "skirt_1", Vector3(0.0, -0.14, 0.0))
	_leaf(s1, "tails", _mesh("skirt_1"))
	var s2: Node3D = _pivot(j, s1, "skirt_2", Vector3(0.0, -0.12, 0.0))
	_leaf(s2, "tails", _mesh("skirt_2"))
	for side in ["l", "r"]:
		var s: float = 1.0 if side == "l" else -1.0
		var sh_p: Node3D = _pivot(j, body, "shoulder_" + side, Vector3(0.20 * s, 0.25, 0.0))
		_leaf(sh_p, "sleeve", _mesh("upper"))
		var fo: Node3D = _pivot(j, sh_p, "fore_" + side, Vector3(0.0, -0.17, 0.0))
		_leaf(fo, "cuff", _mesh("fore"))
		var mi: Node3D = _pivot(j, fo, "mitt_" + side, Vector3(0.0, -0.15, 0.0))
		_leaf(mi, "mitt", _mesh("mitt_" + side))
		var th: Node3D = _pivot(j, mi, "thumb_" + side, Vector3(0.045 * s, -0.035, 0.02))
		_leaf(th, "thumb", _mesh("thumb_" + side))
	return j


static func _pivot(j: Dictionary, parent: Node3D, id: String, pos: Vector3) -> Node3D:
	var n: Node3D = Node3D.new()
	n.name = id
	n.position = pos
	n.set_meta("rest", pos)
	parent.add_child(n)
	j[id] = n
	return n


static func _leaf(parent: Node3D, id: String, m: ArrayMesh) -> void:
	var mi: MeshInstance3D = MeshInstance3D.new()
	mi.name = id
	mi.mesh = m
	mi.material_override = _mat
	parent.add_child(mi)


static func _rg(y: float, rx: float, rz: float, zo: float, col: Color, em: float = 0.0, jag: float = 0.0, st: bool = false, xo: float = 0.0) -> Array:
	return [y, rx, rz, zo, col, em, jag, st, xo]


static func _mesh(key: String) -> ArrayMesh:
	if _cache.has(key):
		return _cache[key]
	_v = PackedVector3Array()
	_n = PackedVector3Array()
	_c = PackedColorArray()
	_u = PackedVector2Array()
	_seed = 0.0
	_metal = 0.0
	match key:
		"torso":
			_lathe([_rg(-0.16, 0.20, 0.18, 0.0, DEEP), _rg(0.04, 0.19, 0.17, 0.0, MINT), _rg(0.20, 0.215, 0.17, -0.01, MINT), _rg(0.29, 0.17, 0.14, -0.01, MINT, 0.0, 0.0, true), _rg(0.34, 0.12, 0.11, -0.01, PALE), _rg(0.43, 0.06, 0.06, 0.0, PALE)], 18, 0.0, TAU, 0.0, false)
		"hood":
			_seed = 2.1
			_lathe([_rg(-0.15, 0.175, 0.165, 0.0, DEEP, 0.0, 0.02), _rg(-0.12, 0.18, 0.17, 0.0, DEEP, 0.0, 0.0, true), _rg(-0.02, 0.195, 0.18, -0.01, MINT), _rg(0.12, 0.175, 0.165, -0.03, MINT), _rg(0.18, 0.15, 0.14, -0.05, PALE, 0.0, 0.0, true), _rg(0.23, 0.12, 0.115, -0.07, MINT), _rg(0.31, 0.06, 0.06, -0.13, DEEP.lerp(MINT, 0.4)), _rg(0.35, 0.012, 0.012, -0.21, DEEP)], 16, 0.78, TAU - 0.78, 0.0, true)
		"face":
			_blob(Vector3(0.0, 0.0, 0.03), Vector3(0.13, 0.145, 0.09), 14, 8, VOID, 0.0, 1.0)
		"eye":
			_blob(Vector3.ZERO, Vector3(0.036, 0.024, 0.012), 10, 6, EYE, 1.0, 1.0)
		"bell":
			_metal = 0.8
			_lathe([_rg(0.016, 0.0, 0.0, 0.0, BRASS, 0.0), _rg(0.012, 0.010, 0.010, 0.0, BRASS, 0.0), _rg(0.004, 0.015, 0.015, 0.0, STITCH, 0.05), _rg(-0.002, 0.014, 0.014, 0.0, BRASS, 0.0)], 10, 0.0, TAU, 1.0, false)
			_metal = 0.15
			_lathe([_rg(-0.002, 0.0, 0.0, 0.0, AMBER, 0.55), _rg(-0.004, 0.013, 0.013, 0.0, AMBER, 0.55), _rg(-0.016, 0.019, 0.019, 0.0, AMBER, 0.65), _rg(-0.032, 0.026, 0.026, 0.0, AMBER.lightened(0.15), 0.8), _rg(-0.042, 0.034, 0.034, 0.0, STITCH, 0.5), _rg(-0.046, 0.02, 0.02, 0.0, Color(0.30, 0.10, 0.02), 0.2)], 10, 0.0, TAU, 1.0, false)
			_metal = 0.0
			_blob(Vector3(0.0, -0.05, 0.0), Vector3(0.009, 0.009, 0.009), 6, 4, VOID, 0.0, 1.0)
		"skirt_0":
			_seed = 0.7
			_lathe([_rg(0.05, 0.20, 0.18, 0.0, MINT), _rg(-0.08, 0.235, 0.21, 0.0, MINT), _rg(-0.165, 0.26, 0.235, -0.01, DEEP, 0.0, 0.0, true), _rg(-0.20, 0.272, 0.245, -0.01, HEM, 0.06, 0.035)], 20, 0.0, TAU, 0.0, true)
		"skirt_1":
			_seed = 1.9
			_lathe([_rg(0.04, 0.19, 0.17, 0.0, MINT), _rg(-0.08, 0.235, 0.21, -0.01, MINT), _rg(-0.15, 0.265, 0.235, -0.02, DEEP, 0.0, 0.0, true), _rg(-0.18, 0.28, 0.25, -0.02, HEM, 0.06, 0.045)], 20, 0.0, TAU, 0.0, true)
		"skirt_2":
			_seed = 3.4
			_lathe([_rg(0.04, 0.17, 0.15, 0.0, DEEP), _rg(-0.05, 0.21, 0.185, -0.02, DEEP, 0.0, 0.0, true), _rg(-0.08, 0.225, 0.20, -0.03, HEM, 0.18, 0.04)], 20, 0.0, TAU, 0.0, true)
		"upper":
			_seed = 1.1
			_lathe([_rg(0.03, 0.055, 0.055, 0.0, MINT), _rg(-0.085, 0.06, 0.058, 0.0, MINT), _rg(-0.15, 0.07, 0.065, 0.0, MINT, 0.0, 0.0, true), _rg(-0.19, 0.085, 0.08, 0.0, DEEP, 0.0, 0.02)], 12, 0.0, TAU, 0.0, true)
		"fore":
			_seed = 2.6
			_lathe([_rg(0.03, 0.05, 0.05, 0.0, MINT), _rg(-0.07, 0.056, 0.054, 0.005, MINT), _rg(-0.13, 0.068, 0.064, 0.01, PALE, 0.0, 0.0, true), _rg(-0.165, 0.082, 0.078, 0.01, DEEP, 0.0, 0.025)], 12, 0.0, TAU, 0.0, true)
		"mitt_l", "mitt_r":
			var s: float = 1.0 if key == "mitt_l" else -1.0
			_blob(Vector3(-0.004 * s, -0.06, 0.012), Vector3(0.05, 0.07, 0.038), 10, 8, PALE, 0.0, 0.0)
			_blob(Vector3(-0.01 * s, -0.115, 0.016), Vector3(0.036, 0.022, 0.03), 8, 4, MINT, 0.0, 0.0)
		"thumb_l", "thumb_r":
			var s2: float = 1.0 if key == "thumb_l" else -1.0
			_blob(Vector3(0.012 * s2, -0.025, 0.004), Vector3(0.019, 0.036, 0.021), 8, 6, PALE, 0.0, 0.0)
	var arr: Array = []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = _v
	arr[Mesh.ARRAY_NORMAL] = _n
	arr[Mesh.ARRAY_COLOR] = _c
	arr[Mesh.ARRAY_TEX_UV] = _u
	var m: ArrayMesh = ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	_cache[key] = m
	return m


static func _blob(c: Vector3, r: Vector3, segs: int, rings: int, col: Color, em: float, rim: float) -> void:
	var rows: Array = []
	for i in rings + 1:
		var ph: float = PI * float(i) / float(rings)
		var rad: float = sin(ph)
		rows.append(_rg(c.y + r.y * cos(ph), r.x * rad, r.z * rad, c.z, col.darkened(0.12 * float(i) / float(rings)), em, 0.0, false, c.x))
	_lathe(rows, segs, 0.0, TAU, rim, false)


static func _lathe(rings: Array, segs: int, a0: float, a1: float, rim: float, dbl: bool) -> void:
	var pts: Array = []
	var cols: Array = []
	for i in rings.size():
		var rg: Array = rings[i]
		var row: PackedVector3Array = PackedVector3Array()
		var crow: PackedColorArray = PackedColorArray()
		var jag: float = rg[6]
		for k in segs + 1:
			var a: float = lerpf(a0, a1, float(k) / float(segs))
			var tat: float = 0.0
			var sc: float = 1.0
			if jag > 0.0:
				tat = pow(absf(sin(a * 4.5 + _seed)), 0.7) * 0.7 + 0.3 * absf(sin(a * 11.0 + _seed * 2.0))
				sc = 1.0 + 0.06 * sin(a * 9.0 + _seed)
			var y: float = float(rg[0]) - jag * tat
			row.append(Vector3(sin(a) * float(rg[1]) * sc + float(rg[8]), y, cos(a) * float(rg[2]) * sc + float(rg[3])))
			var cl: Color = rg[4]
			var em: float = rg[5]
			if bool(rg[7]) and k % 2 == 0:
				cl = STITCH
				em = 0.35
			crow.append(Color(cl.r, cl.g, cl.b, em))
		pts.append(row)
		cols.append(crow)
	for i in rings.size() - 1:
		var r0: PackedVector3Array = pts[i]
		var r1: PackedVector3Array = pts[i + 1]
		var c0: PackedColorArray = cols[i]
		var c1: PackedColorArray = cols[i + 1]
		var g0: Array = rings[i]
		var g1: Array = rings[i + 1]
		var xo: float = (float(g0[8]) + float(g1[8])) * 0.5
		var zo: float = (float(g0[3]) + float(g1[3])) * 0.5
		for k in segs:
			var pa: Vector3 = r0[k]
			var pb: Vector3 = r0[k + 1]
			var pc: Vector3 = r1[k + 1]
			var pd: Vector3 = r1[k]
			var mid: Vector3 = (pa + pb + pc + pd) * 0.25
			var hint: Vector3 = mid - Vector3(xo, mid.y, zo)
			_tri(pa, pb, pc, c0[k], c0[k + 1], c1[k + 1], rim, hint)
			_tri(pa, pc, pd, c0[k], c1[k + 1], c1[k], rim, hint)
			if dbl:
				var ic: Color = Color(INNER.r, INNER.g, INNER.b, 0.0)
				_tri(pa, pb, pc, ic, ic, ic, 1.0, -hint)
				_tri(pa, pc, pd, ic, ic, ic, 1.0, -hint)


static func _tri(a: Vector3, b: Vector3, c: Vector3, ca: Color, cb: Color, cc: Color, rim: float, hint: Vector3) -> void:
	var n: Vector3 = (c - a).cross(b - a)
	if n.length_squared() < 1e-14:
		return
	n = n.normalized()
	var uv: Vector2 = Vector2(_metal, rim)
	if n.dot(hint) < 0.0:
		n = -n
		_v.append(a)
		_v.append(c)
		_v.append(b)
		_c.append(ca)
		_c.append(cc)
		_c.append(cb)
	else:
		_v.append(a)
		_v.append(b)
		_v.append(c)
		_c.append(ca)
		_c.append(cb)
		_c.append(cc)
	for q in 3:
		_n.append(n)
		_u.append(uv)


static func _sm(x: float) -> float:
	var c: float = clampf(x, 0.0, 1.0)
	return c * c * (3.0 - 2.0 * c)


static func _pv(j: Dictionary, id: String) -> Node3D:
	var n: Variant = j.get(id)
	if n is Node3D:
		return n
	return null


static func _put(j: Dictionary, id: String, dp: Vector3, rot: Vector3, sc: Vector3) -> void:
	var n: Node3D = _pv(j, id)
	if n == null:
		return
	var rest: Vector3 = n.get_meta("rest", Vector3.ZERO)
	n.position = rest + dp
	n.rotation = rot
	n.scale = sc


static func _act(a: float, lag: float) -> Vector2:
	if a < 0.0:
		return Vector2.ZERO
	var x: float = a
	if a >= 0.65:
		x = maxf(0.65, a - lag)
	if x < 0.65:
		var g: float = x / 0.65
		return Vector2(g * g * (3.0 - 2.0 * g), 0.0)
	if x < 0.8:
		var u: float = (x - 0.65) / 0.15
		var kv: float = 1.18 - 0.18 * _sm((u - 0.5) * 2.0)
		if u < 0.5:
			kv = sin(u * PI) * 1.18
		return Vector2(1.0 - _sm(u * 3.0), kv)
	var r: float = clampf((x - 0.8) / 0.2, 0.0, 1.0)
	return Vector2(0.0, (1.0 - _sm(r)) + sin(r * TAU) * 0.08 * (1.0 - r))


static func pose(j: Dictionary, t: float, gait: float, move: float, action: float, hit: float, accent: float) -> void:
	var h: float = clampf(hit, 0.0, 1.0)
	var ac: float = clampf(accent, 0.0, 1.0)
	var mv: float = clampf(move, 0.0, 1.0)
	var gp: float = gait * TAU
	var hd: Vector2 = _act(action, 0.0)
	var am: Vector2 = _act(action, 0.02)
	var cl: Vector2 = _act(action, 0.06)
	var shake: float = sin(t * 37.0) * h * h
	var lean: float = mv * 0.22 + hd.y * 0.28 - hd.x * 0.18 - h * 0.38 - ac * 0.16
	_put(j, "body", Vector3(sin(t * 0.7) * 0.01 + shake * 0.015, sin(t * 1.7) * 0.012 - hd.x * 0.02, hd.y * 0.08 - hd.x * 0.05 - h * 0.07 - ac * 0.04), Vector3(lean, sin(t * 0.5) * 0.12 + sin(gp) * 0.04 * mv + shake * 0.06, sin(t * 0.8) * 0.04 + sin(gp) * 0.05 * mv), Vector3.ONE)
	var hx: float = -0.08 + hd.y * 0.32 - hd.x * 0.26 - h * 0.42 + ac * 0.48 - mv * 0.1
	_put(j, "head", Vector3(0.0, -ac * 0.06 + hd.x * 0.015, hd.y * 0.12 - hd.x * 0.05 - h * 0.06 - ac * 0.05), Vector3(hx, sin(t * 0.6 + 1.0) * 0.2 * (1.0 - ac) + ac * 0.35 - shake * 0.1, sin(t * 0.45) * 0.1 + 0.1 - ac * 0.15), Vector3.ONE)
	var bt: float = fmod(absf(t), 3.7)
	var blink: float = 1.0
	if bt < 0.16:
		blink = 0.12 + 0.88 * absf(bt - 0.08) / 0.08
	var fear: float = ac * (1.0 - ac) * 2.0 - ac * ac * 0.55
	var ey: float = maxf(0.08, (1.0 + 0.25 * hd.x + 0.35 * hd.y - 0.65 * h + fear) * blink)
	var ex: float = 1.0 + 0.22 * hd.y + 0.12 * h - 0.1 * hd.x
	for side in ["l", "r"]:
		var s: float = 1.0 if side == "l" else -1.0
		var asym: float = 1.08 if side == "l" else 1.0
		_put(j, "eye_" + side, Vector3(0.0, hd.x * 0.006 * s, hd.y * 0.01), Vector3(0.0, 0.0, s * (0.35 * hd.x - 0.42 * ac + 0.1 * hd.y) - 0.04), Vector3(ex * asym, ey * asym, 1.0))
		var ph: float = t * 1.1 + s * 0.9
		var sx: float = -0.55 + sin(ph) * 0.08 + mv * 0.35 + am.x * 0.9 - am.y * 0.95 + h * 0.5
		var sz: float = s * (0.35 + sin(t * 0.9 + s * 0.5) * 0.06 + am.x * 0.75 + am.y * 0.85 + h * 0.6)
		var fx: float = -0.5 + sin(ph - 0.6) * 0.1 - am.x * 0.9 + am.y * 0.42 - h * 0.4 + mv * 0.15
		var mx: float = -0.2 + sin(ph - 1.2) * 0.15 - am.x * 0.5 + am.y * 0.55 + shake * 0.4
		var tz: float = s * (0.3 + 0.2 * sin(t * 1.3 + s) - am.x * 0.35 + am.y * 0.65 + h * 0.4)
		var fw: float = ac * (1.0 - 0.6 * clampf(am.y, 0.0, 1.0))
		sx = lerpf(sx, -1.95 + sin(t * 9.0 + s) * 0.04 * ac, fw)
		sz = lerpf(sz, s * 0.12, fw)
		fx = lerpf(fx, -1.35, fw)
		mx = lerpf(mx, -0.45 + sin(t * 11.0 + s * 2.0) * 0.08, fw)
		tz = lerpf(tz, s * 0.05, fw)
		_put(j, "shoulder_" + side, Vector3(0.0, am.x * 0.02 - ac * 0.01, 0.0), Vector3(sx, -s * 0.45 * fw + s * 0.1 * am.y, sz), Vector3.ONE)
		_put(j, "fore_" + side, Vector3.ZERO, Vector3(fx, 0.0, s * 0.08 * sin(ph - 0.4) - s * 0.3 * fw), Vector3.ONE)
		_put(j, "mitt_" + side, Vector3.ZERO, Vector3(mx, s * 0.25 * am.y, s * (0.1 + 0.25 * am.y)), Vector3(1.0, 1.0 + 0.08 * am.y - 0.06 * am.x, 1.0))
		_put(j, "thumb_" + side, Vector3.ZERO, Vector3(-0.2 - am.x * 0.5, 0.0, tz), Vector3.ONE)
	for i in 3:
		var fi: float = float(i)
		var flare: float = 1.0 + 0.05 * sin(t * 2.1 - fi * 0.9) + ac * 0.12 * (fi + 1.0) + h * 0.14 + cl.y * 0.09
		var rx: float = mv * (0.12 + 0.08 * fi) - cl.y * 0.12 * (fi + 1.0) + cl.x * 0.06 * (fi + 1.0) + h * (0.1 + 0.08 * fi) + sin(t * 1.4 - fi * 0.8) * 0.05 * (1.0 + fi * 0.5)
		var rz: float = sin(t * 1.1 - fi * 0.9) * 0.05 * (1.0 + fi * 0.4) + sin(gp - fi) * 0.07 * mv + shake * 0.05
		_put(j, "skirt_" + str(i), Vector3.ZERO, Vector3(clampf(rx, -0.3, 0.3), sin(t * 0.7 - fi * 0.6) * 0.15, clampf(rz, -0.2, 0.2)), Vector3(flare, 1.0 - ac * 0.06, flare))
	_put(j, "bell", Vector3.ZERO, Vector3(-lean * 1.2 + sin(t * 2.3) * 0.2 + h * 0.7 * sin(t * 25.0), 0.0, sin(t * 1.9 + 0.5) * 0.15 + am.y * 0.2), Vector3.ONE)


static func _mul(j: Dictionary, id: String, rot: Vector3, f: float, dp: Vector3) -> void:
	var n: Node3D = _pv(j, id)
	if n == null:
		return
	n.rotation += rot
	n.position += dp
	n.scale = n.scale * maxf(0.001, f)


static func vanish(j: Dictionary, progress: float) -> void:
	var p: float = clampf(progress, 0.0, 1.0)
	var flare: float = sin(minf(p / 0.4, 1.0) * PI)
	for i in 3:
		var st: float = (2.0 - float(i)) * 0.12
		var u: float = _sm((p - st) / 0.5)
		_mul(j, "skirt_" + str(i), Vector3(-0.25 * u, u * (4.0 + float(i)), 0.0), 1.0 - 0.85 * u + flare * 0.2, Vector3.ZERO)
	for side in ["l", "r"]:
		var s: float = 1.0 if side == "l" else -1.0
		var u2: float = _sm((p - 0.05) / 0.45)
		_mul(j, "shoulder_" + side, Vector3(-1.8 * u2, 0.0, s * 0.6 * u2), 1.0 - 0.9 * _sm((p - 0.2) / 0.5), Vector3.ZERO)
		_mul(j, "fore_" + side, Vector3(0.6 * u2, 0.0, 0.0), 1.0, Vector3.ZERO)
		_mul(j, "thumb_" + side, Vector3(0.0, 0.0, s * 0.8 * u2), 1.0, Vector3.ZERO)
		_mul(j, "eye_" + side, Vector3(0.0, 0.0, -s * 0.5 * u2), (1.0 + 0.7 * flare) * (1.0 - _sm((p - 0.5) / 0.35)), Vector3.ZERO)
	_mul(j, "head", Vector3(-0.5 * _sm(p / 0.4), 0.0, 0.3 * p), 1.0 - 0.6 * _sm((p - 0.4) / 0.5), Vector3(0.0, 0.0, -0.05 * p))
	_mul(j, "bell", Vector3(1.2 * flare, 0.0, 0.0), 1.0, Vector3.ZERO)
	_mul(j, "body", Vector3(0.0, 5.0 * p * p, 0.0), 1.0 - 0.999 * _sm((p - 0.35) / 0.65), Vector3(0.0, 0.05 * p, 0.0))
