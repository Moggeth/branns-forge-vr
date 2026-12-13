extends RefCounted

const SOLID_SHADER: String = """
shader_type spatial;
render_mode cull_back, diffuse_burley;
uniform float glow = 1.1;
void fragment() {
	vec3 lin = pow(COLOR.rgb, vec3(2.2));
	ALBEDO = lin;
	ROUGHNESS = mix(0.62, 0.3, UV.x);
	EMISSION = lin * UV.x * glow;
	RIM = 0.15;
	RIM_TINT = 0.6;
}
"""

const VEIL_SHADER: String = """
shader_type spatial;
render_mode blend_mix, cull_disabled, depth_draw_never, diffuse_burley;
uniform float glow = 1.0;
void fragment() {
	float edge = 1.0 - abs(dot(NORMAL, VIEW));
	vec3 lin = pow(COLOR.rgb, vec3(2.2));
	ALBEDO = lin;
	ROUGHNESS = 0.4;
	EMISSION = lin * UV.x * glow;
	ALPHA = clamp(COLOR.a + edge * 0.18, 0.0, 1.0);
}
"""

const PETAL_ANG: Array = [1.05, 2.05, 3.08, 4.2, 5.24]
const PETAL_SCL: Array = [1.0, 0.92, 1.08, 0.95, 1.03]
const ROOT_POS: Array = [Vector3(-0.07, -0.16, -0.01), Vector3(0.07, -0.16, -0.02), Vector3(0.0, -0.17, -0.07)]
const ROOT_SPLAY: Array = [-0.24, 0.28, 0.0]

static var _meshes: Dictionary = {}
static var _mats: Dictionary = {}

static func build(root: Node3D) -> Dictionary:
	var j: Dictionary = {}
	var op: ShaderMaterial = _mat(false)
	var vl: ShaderMaterial = _mat(true)
	var body: Node3D = _piv(root, "body", Vector3(0.0, 1.1, 0.0), j)
	var soul: Node3D = _piv(body, "soul", Vector3.ZERO, j)
	_leaf(soul, _mesh("core"), op)
	var head: Node3D = _piv(body, "head", Vector3.ZERO, j)
	_leaf(head, _mesh("crest"), op)
	for side in [-1, 1]:
		var sx: float = float(side)
		var tag: String = "l" if side < 0 else "r"
		var eye: Node3D = _piv(head, "eye_" + tag, Vector3(0.078 * sx, 0.05, 0.172), j)
		eye.rotation.y = 0.22 * sx
		_leaf(eye, _mesh("eye"), op)
		var lid: Node3D = _piv(eye, "lid_" + tag, Vector3.ZERO, j)
		_leaf(lid, _mesh("lid"), op)
		var feeler: Node3D = _piv(head, "feeler_" + tag, Vector3(0.03 * sx, 0.29, -0.04), j)
		_leaf(feeler, _mesh("feeler_" + tag), op)
		var fin: Node3D = _piv(body, "fin_" + tag, Vector3(0.17 * sx, 0.0, -0.02), j)
		_leaf(fin, _mesh("fin_" + tag), vl)
	for i in PETAL_ANG.size():
		var a: float = PETAL_ANG[i]
		var p: Node3D = _piv(body, "petal_" + str(i), Vector3(sin(a) * 0.11, -0.13, cos(a) * 0.11), j)
		p.rotation = Vector3(0.14, a, 0.0)
		var sc: float = PETAL_SCL[i]
		p.scale = Vector3(sc, sc, sc)
		_leaf(p, _mesh("petal"), op)
	for i in ROOT_POS.size():
		var r: Node3D = _piv(body, "root_" + str(i), ROOT_POS[i], j)
		_leaf(r, _mesh("root"), op)
		var tp: Node3D = _piv(r, "tip_" + str(i), Vector3(0.0, -0.28, 0.0), j)
		_leaf(tp, _mesh("tip"), op)
	return j

static func pose(j: Dictionary, t: float, gait: float, move: float, action: float, hit: float, accent: float) -> void:
	var fen: float = clampf(accent, 0.0, 1.0)
	var tt: float = t * lerpf(1.0, 0.76, fen)
	var mv: float = clampf(move, 0.0, 1.0)
	var h: float = clampf(hit, 0.0, 1.0)
	var lz: float = 0.0
	var ly: float = 0.0
	var pitch: float = 0.0
	var bud: float = 0.0
	var flare: float = 0.0
	var fold: float = 0.0
	var whip: float = 0.0
	var squint: float = 0.0
	var shake: float = 0.0
	var rel: float = -1.0
	var busy: float = 0.0
	if action >= 0.0:
		busy = 1.0
		var a: float = clampf(action, 0.0, 1.0)
		if a < 0.65:
			var g: float = _ss(a / 0.65)
			lz = -0.11 * g
			ly = 0.05 * g
			pitch = -0.28 * g
			bud = g
			fold = g
			whip = -0.45 * g
			squint = 0.35 * g
			shake = g * g
		elif a < 0.8:
			var s: float = (a - 0.65) / 0.15
			if s < 0.5:
				var k: float = s / 0.5
				var e: float = k * k
				lz = lerpf(-0.11, 0.38, e)
				ly = lerpf(0.05, -0.05, e)
				pitch = lerpf(-0.28, 0.55, e)
				flare = clampf((k - 0.82) / 0.18, 0.0, 1.0)
				bud = 1.0 - flare
				fold = lerpf(1.0, -0.3, flare)
				whip = lerpf(-0.45, 1.0, e)
				squint = lerpf(0.35, -0.25, e)
				shake = 1.0 - k
			else:
				var k2: float = (s - 0.5) / 0.5
				lz = 0.38 + 0.05 * sin(k2 * PI) - 0.04 * k2
				ly = -0.05
				pitch = 0.55 - 0.2 * k2 + 0.06 * sin(k2 * TAU)
				flare = 1.0
				fold = -0.3
				whip = 1.0 - 0.3 * k2
				squint = -0.25
		else:
			var r: float = (a - 0.8) / 0.2
			var inv: float = 1.0 - r
			rel = r
			lz = 0.34 * _ss(inv) + 0.035 * sin(r * TAU * 1.5) * inv
			ly = -0.05 * inv
			pitch = 0.35 * inv * inv - 0.12 * sin(r * TAU) * inv
			flare = inv
			fold = -0.3 * inv
			whip = 0.7 * inv
			squint = -0.25 * inv
	var idle: float = 1.0 - 0.6 * busy
	var bob: float = 0.035 * sin(tt * 2.1) * idle + 0.02 * sin(gait * TAU * 2.0) * mv
	var ox: float = (0.045 * sin(tt * 0.83) + 0.02 * sin(tt * 1.9 + 1.0)) * idle
	var oz: float = 0.03 * sin(tt * 1.13 + 0.5) * idle
	var tremble: float = shake * 0.006 * sin(t * 47.0)
	var body: Node3D = j["body"]
	body.position = Vector3(ox + tremble, maxf(1.1 + bob + ly - 0.02 * h, 0.9), oz + lz - 0.13 * h)
	var hs: float = h * h * sin(t * 31.0) * 0.12
	var bpitch: float = pitch + mv * 0.2 + 0.05 * sin(tt * 1.4) * idle - 0.38 * h
	var roll: float = 0.09 * cos(tt * 0.83) * idle + hs + tremble * 4.0
	body.rotation = Vector3(bpitch, 0.12 * sin(tt * 0.5) * idle, roll)
	var soul: Node3D = j["soul"]
	var pulse: float = 1.0 + 0.025 * sin(tt * 3.4) + 0.04 * shake * sin(t * 21.0)
	var st: float = flare * (1.0 if rel < 0.0 else 0.5)
	soul.scale = Vector3(pulse - 0.05 * st, pulse - 0.05 * st, pulse + 0.1 * st)
	var head: Node3D = j["head"]
	var hy: float = (0.22 * sin(tt * 0.61) + 0.08 * sin(tt * 1.7)) * (1.0 - busy)
	var hr: float = 0.14 * sin(tt * 0.43 + 2.0) * idle - hs * 0.5
	head.rotation = Vector3(-bpitch * 0.35 + 0.05 * sin(tt * 1.2), hy, hr)
	var bt: float = fposmod(t + 0.9 * fen, 3.3 + 0.9 * fen)
	var blink: float = 0.0
	if bt < 0.18:
		blink = sin(bt / 0.18 * PI)
	elif bt > 0.32 and bt < 0.46 and fen < 0.5:
		blink = 0.7 * sin((bt - 0.32) / 0.14 * PI)
	var look: float = 0.16 * sin(floor(tt * 0.7) * 7.31) * (1.0 - busy)
	for side in [-1, 1]:
		var sx: float = float(side)
		var tag: String = "l" if side < 0 else "r"
		var eye: Node3D = j["eye_" + tag]
		eye.rotation = Vector3(0.06 * sin(floor(tt * 0.7) * 3.7) * (1.0 - busy), 0.22 * sx + look, 0.0)
		var wink: float = 0.0
		if side > 0:
			wink = 0.14 * (0.5 + 0.5 * sin(tt * 0.37)) * (1.0 - busy)
		var lid: Node3D = j["lid_" + tag]
		var close: float = maxf(blink, h * 0.9)
		lid.rotation = Vector3(clampf(-0.1 + 1.5 * close + squint * 0.8 + wink, -0.35, 1.5), 0.0, 0.0)
		var fin: Node3D = j["fin_" + tag]
		var ph: float = tt * 3.1 + sx * 0.6
		var fan: float = 0.8 + 0.2 * sin(tt * 2.3 + sx * 1.1 - 0.8)
		var spread: float = clampf(fan * (1.0 - 0.62 * maxf(fold, 0.0)) + 0.5 * maxf(-fold, 0.0), 0.3, 1.3)
		var flap: float = 0.1 + 0.2 * sin(ph) * idle + 0.6 * h * sin(t * 25.0 + sx)
		fin.rotation = Vector3(0.08 * sin(ph - 0.7), sx * (1.0 * fold + 0.15 * mv), sx * flap)
		fin.scale = Vector3(1.0, spread, 1.0)
		var fl: Node3D = j["feeler_" + tag]
		var fx: float = 0.16 * sin(tt * 2.4 + sx) - 0.3 * bpitch + 0.4 * h * sin(t * 19.0)
		fl.rotation = Vector3(fx, 0.0, -sx * (0.12 + 0.1 * sin(tt * 1.7 + sx) + 0.3 * flare - 0.2 * bud))
	for i in PETAL_ANG.size():
		var fi: float = float(i)
		var bi: float = clampf(bud * 1.25 - 0.06 * fi, 0.0, 1.0)
		var fla: float = clampf(flare * 1.3 - 0.07 * fi, 0.0, 1.0)
		if rel >= 0.0:
			fla = exp(-3.0 * rel) * (1.0 - rel) * cos(maxf(rel * 11.0 - fi * 0.45, 0.0))
		var rx: float = 0.14 + (0.08 * sin(tt * 1.6 + fi * 1.3) + 0.06 * cos(tt * 2.1 - 0.6 - fi * 0.2)) * (1.0 - bi)
		rx += -0.78 * bi + 0.62 * fla + 0.1 * mv - 0.45 * h
		var p: Node3D = j["petal_" + str(i)]
		var a: float = PETAL_ANG[i]
		p.rotation = Vector3(rx, a, 0.2 * bi + 0.04 * sin(tt * 1.3 + fi))
	var wf: float = lerpf(2.2, 1.7, fen)
	var trail: float = 0.12 + mv * 0.55 + whip * 0.7 + h * 0.5 + fen * 0.08
	for i in ROOT_POS.size():
		var fi: float = float(i)
		var ph2: float = tt * wf - fi * 1.7
		var amp: float = lerpf(1.0, 1.3, fen)
		var rt: Node3D = j["root_" + str(i)]
		var sp: float = ROOT_SPLAY[i]
		rt.rotation = Vector3(trail * 0.6 + 0.2 * amp * sin(ph2), 0.0, sp + 0.12 * sin(ph2 * 0.7 + fi))
		var tp: Node3D = j["tip_" + str(i)]
		var lag: float = trail * 0.5 + 0.32 * amp * sin(ph2 - 1.0) + h * 0.5 * sin(t * 14.0 - fi)
		tp.rotation = Vector3(lag, 0.0, 0.18 * sin(ph2 * 0.7 + fi - 0.9))

static func _ss(x: float) -> float:
	var c: float = clampf(x, 0.0, 1.0)
	return c * c * (3.0 - 2.0 * c)

static func _piv(parent: Node3D, id: String, pos: Vector3, j: Dictionary) -> Node3D:
	var n: Node3D = Node3D.new()
	n.name = id
	n.position = pos
	parent.add_child(n)
	j[id] = n
	return n

static func _leaf(parent: Node3D, mesh: ArrayMesh, mat: Material) -> MeshInstance3D:
	var mi: MeshInstance3D = MeshInstance3D.new()
	mi.name = String(parent.name) + "_mesh"
	mi.mesh = mesh
	mi.material_override = mat
	parent.add_child(mi)
	return mi

static func _mat(veil: bool) -> ShaderMaterial:
	var key: String = "veil" if veil else "solid"
	if _mats.has(key):
		return _mats[key]
	var sh: Shader = Shader.new()
	sh.code = VEIL_SHADER if veil else SOLID_SHADER
	var m: ShaderMaterial = ShaderMaterial.new()
	m.shader = sh
	_mats[key] = m
	return m

static func _mesh(key: String) -> ArrayMesh:
	if _meshes.has(key):
		return _meshes[key]
	var m: Dictionary = {"v": [], "n": [], "c": [], "e": []}
	match key:
		"core":
			_make_core(m)
		"crest":
			_make_crest(m)
		"eye":
			_make_eye(m)
		"lid":
			_make_lid(m)
		"feeler_l":
			_make_feeler(m, -1.0)
		"feeler_r":
			_make_feeler(m, 1.0)
		"fin_l":
			_make_fin(m, -1.0)
		"fin_r":
			_make_fin(m, 1.0)
		"petal":
			_make_petal(m)
		"root":
			_make_root(m)
		"tip":
			_make_tip(m)
	var arr: Array = []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = PackedVector3Array(m["v"])
	arr[Mesh.ARRAY_NORMAL] = PackedVector3Array(m["n"])
	arr[Mesh.ARRAY_COLOR] = PackedColorArray(m["c"])
	arr[Mesh.ARRAY_TEX_UV] = PackedVector2Array(m["e"])
	var am: ArrayMesh = ArrayMesh.new()
	am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	_meshes[key] = am
	return am

static func _push(m: Dictionary, p: Vector3, n: Vector3, col: Color, e: float) -> void:
	var vv: Array = m["v"]
	var nn: Array = m["n"]
	var cc: Array = m["c"]
	var ee: Array = m["e"]
	vv.append(p)
	nn.append(n)
	cc.append(col)
	ee.append(Vector2(e, 0.0))

static func _tri(m: Dictionary, a: Vector3, b: Vector3, c: Vector3, ca: Color, cb: Color, cc: Color, ea: float, eb: float, ec: float, out_dir: Vector3) -> void:
	var n: Vector3 = (b - a).cross(c - a)
	if n.length_squared() < 1e-14:
		return
	n = n.normalized()
	if n.dot(out_dir) < 0.0:
		n = -n
		_push(m, a, n, ca, ea)
		_push(m, b, n, cb, eb)
		_push(m, c, n, cc, ec)
	else:
		_push(m, a, n, ca, ea)
		_push(m, c, n, cc, ec)
		_push(m, b, n, cb, eb)

static func _rg(c: Vector3, u: Vector3, v: Vector3, col: Color, e: float) -> Dictionary:
	return {"c": c, "u": u, "v": v, "col": col, "e": e}

static func _loft(m: Dictionary, rings: Array, seg: int, a0: float, a1: float, closed: bool) -> void:
	var cnt: int = seg if closed else seg + 1
	var grid: Array = []
	for r in rings:
		var rd: Dictionary = r
		var c: Vector3 = rd["c"]
		var u: Vector3 = rd["u"]
		var v: Vector3 = rd["v"]
		var row: Array = []
		for k in cnt:
			var ang: float = a0 + (a1 - a0) * float(k) / float(seg)
			row.append(c + u * cos(ang) + v * sin(ang))
		grid.append(row)
	for i in rings.size() - 1:
		var r0: Dictionary = rings[i]
		var r1: Dictionary = rings[i + 1]
		var c0: Vector3 = r0["c"]
		var c1: Vector3 = r1["c"]
		var mid: Vector3 = (c0 + c1) * 0.5
		var row0: Array = grid[i]
		var row1: Array = grid[i + 1]
		var col0: Color = r0["col"]
		var col1: Color = r1["col"]
		var e0: float = r0["e"]
		var e1: float = r1["e"]
		for k in seg:
			var k2: int = (k + 1) % cnt
			var p00: Vector3 = row0[k]
			var p01: Vector3 = row0[k2]
			var p10: Vector3 = row1[k]
			var p11: Vector3 = row1[k2]
			_tri(m, p00, p10, p11, col0, col1, col1, e0, e1, e1, (p00 + p10 + p11) / 3.0 - mid)
			_tri(m, p00, p11, p01, col0, col1, col0, e0, e1, e0, (p00 + p11 + p01) / 3.0 - mid)

static func _tube(m: Dictionary, pts: Array, ru: Array, rv: Array, cols: Array, es: Array, seg: int, ref: Vector3) -> void:
	var rings: Array = []
	var n: int = pts.size()
	for i in n:
		var a: Vector3 = pts[maxi(i - 1, 0)]
		var b: Vector3 = pts[mini(i + 1, n - 1)]
		var tan: Vector3 = (b - a).normalized()
		var u: Vector3 = (ref - tan * ref.dot(tan)).normalized()
		var v: Vector3 = tan.cross(u)
		var ra: float = ru[i]
		var rb: float = rv[i]
		rings.append(_rg(pts[i], u * ra, v * rb, cols[i], es[i]))
	_loft(m, rings, seg, 0.0, TAU, true)

static func _make_core(m: Dictionary) -> void:
	var pts: Array = []
	var ru: Array = []
	var rv: Array = []
	var cols: Array = []
	var es: Array = []
	var n: int = 12
	for i in n + 1:
		var s: float = float(i) / float(n)
		var r: float = 0.205 * pow(sin(PI * s), 0.75) * (1.0 + 0.06 * (0.5 - s))
		pts.append(Vector3(0.0, -0.21 + 0.42 * s, 0.0))
		ru.append(r)
		rv.append(r * 1.05)
		var mid: float = 1.0 - absf(s - 0.55) * 1.8
		var core_col: Color = Color(0.10, 0.36, 0.46).lerp(Color(0.26, 0.86, 0.76), clampf(mid, 0.0, 1.0))
		if i == 3 or i == 9:
			core_col = Color(0.30, 0.12, 0.46)
		cols.append(core_col)
		es.append(0.2 + 0.45 * clampf(mid, 0.0, 1.0))
	_tube(m, pts, ru, rv, cols, es, 16, Vector3.RIGHT)

static func _make_crest(m: Dictionary) -> void:
	var pts: Array = []
	var ru: Array = []
	var rv: Array = []
	var cols: Array = []
	var es: Array = []
	for i in 9:
		var s: float = float(i) / 8.0
		pts.append(Vector3(0.0, 0.17 + 0.17 * s, -0.01 - 0.11 * s * s))
		var tip: float = 0.0 if i == 8 else 1.0
		ru.append((0.02 * (1.0 - s) + 0.003) * tip)
		rv.append(0.07 * pow(1.0 - s, 0.6) * tip)
		cols.append(Color(0.24, 0.08, 0.38).lerp(Color(0.24, 0.82, 0.72), s * s))
		es.append(0.05 + 0.4 * s * s * s)
	_tube(m, pts, ru, rv, cols, es, 8, Vector3.RIGHT)

static func _make_eye(m: Dictionary) -> void:
	var zs: Array = [-0.03, -0.02, 0.0, 0.018, 0.03, 0.04, 0.05]
	var rs: Array = [0.0, 0.04, 0.054, 0.052, 0.045, 0.034, 0.0]
	var dark: Color = Color(0.05, 0.03, 0.1)
	var cols: Array = [dark, dark, dark, Color(0.96, 0.66, 0.26), Color(0.10, 0.05, 0.16), Color(0.03, 0.02, 0.06), Color(0.02, 0.01, 0.03)]
	var es: Array = [0.0, 0.0, 0.0, 0.5, 0.05, 0.0, 0.0]
	var pts: Array = []
	for z in zs:
		pts.append(Vector3(0.0, 0.0, z))
	_tube(m, pts, rs, rs, cols, es, 14, Vector3.RIGHT)
	var w: Color = Color(1.0, 0.98, 0.92)
	var g: Array = [Vector3(0.016, 0.018, 0.041), Vector3(0.016, 0.018, 0.046), Vector3(0.016, 0.018, 0.05)]
	_tube(m, g, [0.0, 0.008, 0.0], [0.0, 0.006, 0.0], [w, w, w], [1.0, 1.0, 1.0], 5, Vector3.RIGHT)

static func _make_lid(m: Dictionary) -> void:
	var rings: Array = []
	var rad: float = 0.064
	for i in 9:
		var s: float = float(i) / 8.0
		var x: float = lerpf(-rad, rad, s)
		var r: float = rad * sqrt(maxf(1.0 - (x / rad) * (x / rad), 0.0)) + 0.002
		var edge: float = absf(s - 0.5) * 2.0
		rings.append(_rg(Vector3(x, 0.0, 0.0), Vector3(0.0, r, 0.0), Vector3(0.0, 0.0, r), Color(0.42, 0.2, 0.54).lerp(Color(0.26, 0.11, 0.34), edge), 0.0))
	_loft(m, rings, 10, -1.2, 0.55, false)

static func _make_feeler(m: Dictionary, sx: float) -> void:
	var pts: Array = []
	var rs: Array = []
	var cols: Array = []
	var es: Array = []
	var p: Vector3 = Vector3.ZERO
	var dir: Vector3 = Vector3.UP
	var n: int = 14
	for i in n + 1:
		var s: float = float(i) / float(n)
		var phi: float = 0.15 + 3.3 * s * s
		dir = Vector3(sx * sin(phi), cos(phi), -0.15)
		pts.append(p)
		rs.append(0.011 * (1.0 - 0.55 * s))
		cols.append(Color(0.4, 0.18, 0.55).lerp(Color(0.6, 0.45, 0.82), s))
		es.append(0.05)
		p += dir.normalized() * (0.28 / float(n))
	var d: Vector3 = dir.normalized()
	var offs: Array = [0.008, 0.02, 0.032, 0.04]
	var br: Array = [0.016, 0.022, 0.016, 0.0]
	for k in 4:
		var o: float = offs[k]
		pts.append(p + d * o)
		rs.append(br[k])
		cols.append(Color(0.30, 0.90, 0.78))
		es.append(0.6)
	_tube(m, pts, rs, rs, cols, es, 6, Vector3.BACK)

static func _make_fin(m: Dictionary, sx: float) -> void:
	var na: int = 12
	var nr: int = 6
	var grid: Array = []
	var gc: Array = []
	var ge: Array = []
	for jj in na + 1:
		var f: float = float(jj) / float(na)
		var ang: float = lerpf(-0.4, 1.1, f)
		var rib: bool = jj % 2 == 0
		var ln: float = 0.42 * (1.0 - 0.36 * absf(f - 0.45)) * (1.0 if rib else 0.84)
		var row: Array = []
		var crow: Array = []
		var erow: Array = []
		for ii in nr + 1:
			var rr: float = float(ii) / float(nr)
			var r: float = 0.02 + ln * rr
			var z: float = -0.05 * rr * rr + (0.006 if rib else 0.0) + 0.012 * sin(f * 9.0) * rr
			row.append(Vector3(sx * cos(ang) * r, sin(ang) * r, z))
			if rib:
				crow.append(Color(0.22, 0.80, 0.72, lerpf(0.95, 0.75, rr)))
				erow.append(0.25 + 0.3 * rr)
			else:
				crow.append(Color(0.20, 0.07, 0.36, 0.9).lerp(Color(0.42, 0.18, 0.62, 0.45), rr))
				erow.append(0.05 + 0.15 * rr * rr)
		grid.append(row)
		gc.append(crow)
		ge.append(erow)
	for jj in na:
		for ii in nr:
			var a: Vector3 = grid[jj][ii]
			var b: Vector3 = grid[jj + 1][ii]
			var c: Vector3 = grid[jj + 1][ii + 1]
			var d: Vector3 = grid[jj][ii + 1]
			var ca: Color = gc[jj][ii]
			var cb: Color = gc[jj + 1][ii]
			var cc: Color = gc[jj + 1][ii + 1]
			var cd: Color = gc[jj][ii + 1]
			var ea: float = ge[jj][ii]
			var eb: float = ge[jj + 1][ii]
			var ec: float = ge[jj + 1][ii + 1]
			var ed: float = ge[jj][ii + 1]
			_tri(m, a, b, c, ca, cb, cc, ea, eb, ec, Vector3.BACK)
			_tri(m, a, c, d, ca, cc, cd, ea, ec, ed, Vector3.BACK)

static func _make_petal(m: Dictionary) -> void:
	var pts: Array = []
	var ru: Array = []
	var rv: Array = []
	var cols: Array = []
	var es: Array = []
	var n: int = 11
	for i in n + 1:
		var s: float = float(i) / float(n)
		var sn: float = sin(PI * s)
		pts.append(Vector3(0.012 * sn, -0.02 + 0.42 * s, 0.15 * sin(s * PI * 0.85) - 0.04 * s))
		var cap: float = 0.0 if (i == 0 or i == n) else 1.0
		ru.append(0.15 * pow(sn, 0.75) * (1.0 - 0.25 * s) * cap)
		rv.append((0.02 * sqrt(sn) + 0.004) * cap)
		var col: Color = Color(0.14, 0.04, 0.24).lerp(Color(0.36, 0.13, 0.54), clampf(s * 1.6, 0.0, 1.0))
		col = col.lerp(Color(0.22, 0.74, 0.70), clampf((s - 0.72) * 3.5, 0.0, 1.0))
		cols.append(col)
		es.append(0.35 * clampf((s - 0.72) * 3.5, 0.0, 1.0))
	_tube(m, pts, ru, rv, cols, es, 10, Vector3.RIGHT)

static func _make_root(m: Dictionary) -> void:
	var pts: Array = []
	var rs: Array = []
	var cols: Array = []
	var es: Array = []
	var n: int = 12
	for i in n + 1:
		var s: float = float(i) / float(n)
		pts.append(Vector3(0.0, 0.03 - 0.31 * s, 0.015 * sin(PI * s)))
		var r: float = 0.034 * (1.0 - 0.45 * s) * (0.82 + 0.18 * absf(cos(s * PI * 3.5)))
		rs.append(0.0 if i == 0 else r)
		cols.append(Color(0.24, 0.1, 0.32).lerp(Color(0.46, 0.24, 0.6), s))
		es.append(0.0)
	pts.append(Vector3(0.0, -0.292, 0.0))
	rs.append(0.0)
	cols.append(Color(0.46, 0.24, 0.6))
	es.append(0.0)
	_tube(m, pts, rs, rs, cols, es, 8, Vector3.RIGHT)

static func _make_tip(m: Dictionary) -> void:
	var pts: Array = [Vector3(0.0, 0.012, 0.0)]
	var rs: Array = [0.0]
	var cols: Array = [Color(0.46, 0.24, 0.6)]
	var es: Array = [0.0]
	var n: int = 12
	for i in n + 1:
		var s: float = float(i) / float(n)
		pts.append(Vector3(0.0, -0.25 * s, 0.05 * s * s))
		rs.append(0.021 * pow(1.0 - s, 0.8) * (0.85 + 0.15 * absf(cos(s * PI * 3.0))))
		var gl: float = clampf((s - 0.6) * 2.5, 0.0, 1.0)
		cols.append(Color(0.36, 0.14, 0.52).lerp(Color(0.24, 0.84, 0.74), gl))
		es.append(0.5 * gl)
	_tube(m, pts, rs, rs, cols, es, 8, Vector3.RIGHT)
