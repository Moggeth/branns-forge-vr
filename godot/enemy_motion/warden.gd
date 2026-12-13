extends RefCounted

const BAS: Color = Color(0.17, 0.145, 0.15)
const BAS2: Color = Color(0.25, 0.2, 0.19)
const ASH: Color = Color(0.36, 0.31, 0.29)
const COP: Color = Color(0.78, 0.42, 0.22)
const COPD: Color = Color(0.55, 0.28, 0.15)
const EMB: Color = Color(1.0, 0.42, 0.08)
const HOT: Color = Color(1.0, 0.78, 0.36)
const PIT: Color = Color(0.06, 0.045, 0.045)
const STANCE: float = 0.62
const L1: float = 0.66
const L2: float = 0.6
const SOLE: float = 0.12
# Offset between the solver target and the lowest rendered knuckle, in metres.
const GROUND_CAL: float = 0.009
const FIST_LIFT: float = 0.40
const FIST_X: float = 1.02
const FIST_Z: float = 1.62
const UA: float = 0.74
const FA: float = 0.8

const SHADER_CODE: String = """
shader_type spatial;
render_mode cull_back, diffuse_burley, specular_schlick_ggx;
instance uniform float heat = 0.4;
varying float v_em;
varying float v_mt;
void vertex() {
	v_em = UV.x;
	v_mt = UV.y;
}
void fragment() {
	vec3 c = pow(COLOR.rgb, vec3(2.2));
	ALBEDO = c * (1.0 - v_em * 0.7);
	METALLIC = v_mt * 0.85;
	ROUGHNESS = mix(0.88, 0.36, v_mt);
	EMISSION = c * v_em * (0.7 + 3.4 * heat);
}
"""

static var _meshes: Dictionary = {}
static var _mat: ShaderMaterial = null


static func build(root: Node3D) -> Dictionary:
	var j: Dictionary = {}
	if _mat == null:
		var sh: Shader = Shader.new()
		sh.code = SHADER_CODE
		_mat = ShaderMaterial.new()
		_mat.shader = sh
	var body: Node3D = _piv(root, "body", Vector3(0, 1.44, 0), j)
	_leaf(body, "pelvis")
	var spine: Node3D = _piv(body, "spine", Vector3(0, 0.32, 0), j)
	_leaf(spine, "abdomen")
	var chest: Node3D = _piv(spine, "chest", Vector3(0, 0.5, 0), j)
	_leaf(chest, "chest")
	var core: Node3D = _piv(chest, "core", Vector3(0, 0.56, 0.7), j)
	_leaf(core, "core")
	var head: Node3D = _piv(chest, "head", Vector3(0, 1.0, 0.12), j)
	_leaf(head, "head")
	var jaw: Node3D = _piv(head, "jaw", Vector3(0, 0.06, 0.04), j)
	_leaf(jaw, "jaw")
	var crown: Node3D = _piv(head, "crown", Vector3(0, 0.44, -0.03), j)
	_leaf(crown, "crown")
	for sd in ["_l", "_r"]:
		var s: float = 1.0 if sd == "_l" else -1.0
		var shut: Node3D = _piv(chest, "shutter" + sd, Vector3(s * 0.4, 0.56, 0.78), j)
		_leaf(shut, "shutter" + sd)
		var sho: Node3D = _piv(chest, "shoulder" + sd, Vector3(s * 1.02, 0.78, 0), j)
		_leaf(sho, "upperarm" + sd)
		var pau: Node3D = _piv(sho, "pauldron" + sd, Vector3(0, 0.05, 0), j)
		_leaf(pau, "pauldron" + sd)
		var elb: Node3D = _piv(sho, "elbow" + sd, Vector3(0, -0.74, 0), j)
		_leaf(elb, "forearm" + sd)
		var hand: Node3D = _piv(elb, "hand" + sd, Vector3(0, -0.8, 0), j)
		_leaf(hand, "palm" + sd)
		var fing: Node3D = _piv(hand, "fingers" + sd, Vector3(0, -0.3, 0.02), j)
		_leaf(fing, "fingers" + sd)
		var thumb: Node3D = _piv(hand, "thumb" + sd, Vector3(-s * 0.22, -0.12, 0.1), j)
		_leaf(thumb, "thumb" + sd)
		var hip: Node3D = _piv(body, "hip" + sd, Vector3(s * 0.45, -0.12, 0), j)
		_leaf(hip, "thigh" + sd)
		var knee: Node3D = _piv(hip, "knee" + sd, Vector3(0, -L1, 0), j)
		_leaf(knee, "shin" + sd)
		var foot: Node3D = _piv(knee, "foot" + sd, Vector3(0, -L2, 0), j)
		_leaf(foot, "foot" + sd)
	pose(j, 0.0, 0.0, 0.0, -1.0, 0.0, 0.0)
	return j


static func _piv(parent: Node3D, nm: String, pos: Vector3, j: Dictionary) -> Node3D:
	var n: Node3D = Node3D.new()
	n.name = nm
	n.position = pos
	n.set_meta("rest", pos)
	parent.add_child(n)
	j[nm] = n
	return n


static func _leaf(pivot: Node3D, nm: String) -> void:
	if not _meshes.has(nm):
		var b: Dictionary = _make(nm)
		var arr: Array = []
		arr.resize(Mesh.ARRAY_MAX)
		arr[Mesh.ARRAY_VERTEX] = PackedVector3Array(b["v"])
		arr[Mesh.ARRAY_NORMAL] = PackedVector3Array(b["n"])
		arr[Mesh.ARRAY_COLOR] = PackedColorArray(b["c"])
		arr[Mesh.ARRAY_TEX_UV] = PackedVector2Array(b["u"])
		var am: ArrayMesh = ArrayMesh.new()
		am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
		_meshes[nm] = am
	var mi: MeshInstance3D = MeshInstance3D.new()
	mi.name = nm + "_mesh"
	mi.mesh = _meshes[nm] as ArrayMesh
	mi.material_override = _mat
	pivot.add_child(mi)


static func _h(i: int) -> float:
	return fposmod(sin(float(i) * 12.9898 + 4.1) * 43758.5453, 1.0)


static func _xf(pos: Vector3, rot: Vector3 = Vector3.ZERO) -> Transform3D:
	return Transform3D(Basis.from_euler(rot), pos)


static func _tri(b: Dictionary, p0: Vector3, p1: Vector3, p2: Vector3, ctr: Vector3, col: Color, uv: Vector2) -> void:
	var n: Vector3 = (p1 - p0).cross(p2 - p0)
	if n.length_squared() < 1e-14:
		return
	n = n.normalized()
	var fc: Vector3 = (p0 + p1 + p2) / 3.0
	var vs: Array = b["v"]
	if n.dot(fc - ctr) < 0.0:
		n = -n
		vs.append(p0)
		vs.append(p1)
		vs.append(p2)
	else:
		vs.append(p0)
		vs.append(p2)
		vs.append(p1)
	var ns: Array = b["n"]
	var cs: Array = b["c"]
	var us: Array = b["u"]
	for i in 3:
		ns.append(n)
		cs.append(col)
		us.append(uv)


static func _shade(b: Dictionary, col: Color, lift: float) -> Color:
	var k: int = b["k"]
	b["k"] = k + 1
	var s: float = 0.88 + 0.22 * _h(k) + lift
	return Color(minf(col.r * s, 1.0), minf(col.g * s, 1.0), minf(col.b * s, 1.0))


static func _oct(w: float, d: float, off: Vector3) -> Array:
	var hw: float = w * 0.5
	var hd: float = d * 0.5
	var bv: float = minf(hw, hd) * 0.42
	return [
		off + Vector3(hw - bv, 0, hd), off + Vector3(hw, 0, hd - bv),
		off + Vector3(hw, 0, -hd + bv), off + Vector3(hw - bv, 0, -hd),
		off + Vector3(-hw + bv, 0, -hd), off + Vector3(-hw, 0, -hd + bv),
		off + Vector3(-hw, 0, hd - bv), off + Vector3(-hw + bv, 0, hd)]


static func _slab(b: Dictionary, xf: Transform3D, h: float, w0: float, d0: float, w1: float, d1: float, col: Color, em: float = 0.0, mt: float = 0.0, bulge: float = 0.08, sh: Vector3 = Vector3.ZERO) -> void:
	var uv: Vector2 = Vector2(em, mt)
	var rings: Array = []
	for i in 3:
		var f: float = float(i) * 0.5
		var w: float = lerpf(w0, w1, f)
		var d: float = lerpf(d0, d1, f)
		if i == 1:
			w *= 1.0 + bulge
			d *= 1.0 + bulge
		var ring: Array = _oct(w, d, sh * f + Vector3(0, h * f, 0))
		for k in 8:
			ring[k] = xf * (ring[k] as Vector3)
		rings.append(ring)
	var ctr: Vector3 = xf * (Vector3(0, h * 0.5, 0) + sh * 0.5)
	for i in 2:
		var ra: Array = rings[i]
		var rb: Array = rings[i + 1]
		for k in 8:
			var k2: int = (k + 1) % 8
			var c: Color = _shade(b, col, 0.0)
			_tri(b, ra[k], ra[k2], rb[k2], ctr, c, uv)
			_tri(b, ra[k], rb[k2], rb[k], ctr, c, uv)
	var cb: Vector3 = xf * Vector3.ZERO
	var ct: Vector3 = xf * (sh + Vector3(0, h, 0))
	var r0: Array = rings[0]
	var r2: Array = rings[2]
	var cbot: Color = _shade(b, col, -0.12)
	var ctop: Color = _shade(b, col, 0.1)
	for k in 8:
		var k2: int = (k + 1) % 8
		_tri(b, cb, r0[k], r0[k2], ctr, cbot, uv)
		_tri(b, ct, r2[k], r2[k2], ctr, ctop, uv)


static func _make(nm: String) -> Dictionary:
	var b: Dictionary = {"v": [], "n": [], "c": [], "u": [], "k": nm.length() * 7}
	var s: float = -1.0 if nm.ends_with("_r") else 1.0
	var base: String = nm.trim_suffix("_l").trim_suffix("_r")
	match base:
		"pelvis":
			_slab(b, _xf(Vector3(0, -0.38, 0)), 0.5, 0.95, 0.8, 1.22, 0.96, BAS, 0, 0, 0.1)
			_slab(b, _xf(Vector3(0, 0.06, 0)), 0.13, 1.3, 1.02, 1.28, 1.0, COP, 0, 1, 0.02)
			_slab(b, _xf(Vector3(0, 0.02, 0.48)), 0.2, 0.22, 0.1, 0.18, 0.08, EMB, 1)
			for i in 3:
				var x: float = [-0.36, 0.03, 0.39][i]
				_slab(b, _xf(Vector3(x, -0.78, 0.5), Vector3(0.2, 0, 0.06 * float(i - 1))), 0.42, 0.3 - 0.03 * float(i), 0.08, 0.34, 0.09, BAS2 if i != 1 else ASH, 0, 0, 0.05)
			_slab(b, _xf(Vector3(0, -0.8, -0.48), Vector3(-0.2, 0, 0)), 0.44, 0.7, 0.08, 0.8, 0.1, BAS2, 0, 0, 0.04)
		"abdomen":
			for i in 3:
				var w: float = 0.92 + float(i) * 0.1
				_slab(b, _xf(Vector3(0, -0.14 + float(i) * 0.2, 0)), 0.17, w, w * 0.84, w + 0.06, (w + 0.06) * 0.84, BAS2 if i == 1 else BAS, 0, 0, 0.1)
			for i in 2:
				var w2: float = 0.98 + float(i) * 0.1
				_slab(b, _xf(Vector3(0, 0.03 + float(i) * 0.2, 0)), 0.03, w2, w2 * 0.84, w2, w2 * 0.84, EMB, 1, 0, 0)
		"chest":
			_slab(b, _xf(Vector3.ZERO), 1.05, 1.25, 1.02, 1.8, 1.36, BAS, 0, 0, 0.1)
			_slab(b, _xf(Vector3(0, 1.0, -0.05)), 0.16, 0.92, 0.8, 0.7, 0.62, BAS2)
			_slab(b, _xf(Vector3(0, 0.86, 0)), 0.1, 1.84, 1.42, 1.82, 1.4, COP, 0, 1, 0)
			_slab(b, _xf(Vector3(0, 0.05, 0)), 0.08, 1.33, 1.08, 1.36, 1.1, COPD, 0, 1, 0)
			_slab(b, _xf(Vector3(0, 0.2, 0.62)), 0.72, 0.66, 0.12, 0.7, 0.12, PIT)
			for i in 10:
				var a: float = float(i) / 10.0 * TAU
				var c: Color = COP if i == 0 else (ASH if i % 3 == 1 else BAS2)
				_slab(b, _xf(Vector3(sin(a) * 0.44, 0.56 + cos(a) * 0.44, 0.7), Vector3(0, 0, -a)), 0.16, 0.17, 0.16, 0.22, 0.17, c, 0, 1.0 if i == 0 else 0.0, 0.05)
			for sd in [-1.0, 1.0]:
				_slab(b, _xf(Vector3(sd * 0.72, 0.22, 0.42), Vector3(0, 0, sd * 0.12)), 0.5, 0.035, 0.05, 0.025, 0.04, EMB, 1, 0, 0)
			_slab(b, _xf(Vector3(-0.28, 0.66, -0.6), Vector3(-0.5, 0.2, 0.1)), 0.4, 0.55, 0.4, 0.3, 0.25, BAS2, 0, 0, 0.15)
			_slab(b, _xf(Vector3(0.32, 0.5, -0.62), Vector3(-0.6, -0.3, -0.1)), 0.34, 0.45, 0.36, 0.26, 0.2, ASH, 0, 0, 0.18)
			_slab(b, _xf(Vector3(0.38, 0.92, -0.5), Vector3(-0.25, 0, 0.1)), 0.36, 0.22, 0.22, 0.18, 0.18, BAS2, 0, 0, 0.05)
			_slab(b, _xf(Vector3(0.3, 1.27, -0.59), Vector3(-0.25, 0, 0.1)), 0.05, 0.2, 0.2, 0.16, 0.16, EMB, 1, 0, 0)
		"core":
			_slab(b, _xf(Vector3(0, -0.34, -0.03)), 0.68, 0.56, 0.04, 0.56, 0.04, EMB, 0.7, 0, 0)
			_slab(b, _xf(Vector3(0, -0.32, 0.03)), 0.64, 0.16, 0.1, 0.16, 0.1, HOT, 1, 0, 0.05)
			_slab(b, _xf(Vector3(-0.25, 0.06, 0.03), Vector3(0, 0, -PI * 0.5)), 0.5, 0.15, 0.1, 0.15, 0.1, HOT, 1, 0, 0.05)
		"shutter":
			_slab(b, _xf(Vector3(0, -0.32, 0)), 0.64, 0.07, 0.08, 0.07, 0.08, COP, 0, 1, 0)
			for k in 3:
				_slab(b, _xf(Vector3(0, -0.22 + 0.22 * float(k), 0), Vector3(0, 0, s * PI * 0.5)), 0.4, 0.11, 0.06, 0.09, 0.05, BAS2, 0, 0, 0.05)
		"head":
			_slab(b, _xf(Vector3(0, -0.05, -0.04)), 0.52, 0.5, 0.48, 0.58, 0.54, BAS, 0, 0, 0.12)
			_slab(b, _xf(Vector3(0, 0.33, 0.12), Vector3(0.3, 0, 0)), 0.12, 0.68, 0.34, 0.6, 0.26, BAS2, 0, 0, 0.05)
			_slab(b, _xf(Vector3(0, 0.06, 0.16)), 0.24, 0.46, 0.16, 0.52, 0.18, ASH)
			_slab(b, _xf(Vector3(0, 0.12, 0.25)), 0.2, 0.06, 0.05, 0.05, 0.04, COP, 0, 1)
			for sd in [-1.0, 1.0]:
				_slab(b, _xf(Vector3(sd * 0.13, 0.275, 0.25), Vector3(0, 0, sd * 0.3)), 0.05, 0.15, 0.05, 0.12, 0.05, HOT, 1, 0, 0)
				_slab(b, _xf(Vector3(sd * 0.3, 0.0, 0.06), Vector3(0, 0, sd * 0.12)), 0.3, 0.1, 0.32, 0.08, 0.26, BAS2)
		"jaw":
			_slab(b, _xf(Vector3(0, -0.16, 0.06)), 0.17, 0.44, 0.42, 0.5, 0.46, BAS2, 0, 0, 0.06)
			_slab(b, _xf(Vector3(0, 0.0, 0.22)), 0.03, 0.34, 0.06, 0.34, 0.06, EMB, 1, 0, 0)
			for sd in [-1.0, 1.0]:
				_slab(b, _xf(Vector3(sd * 0.17, -0.02, 0.26), Vector3(-0.2, 0, -sd * 0.25)), 0.16, 0.07, 0.07, 0.015, 0.02, ASH, 0, 0, 0)
		"crown":
			var hs: Array = [0.31, 0.24, 0.28, 0.2, 0.26, 0.23, 0.0, 0.29, 0.21]
			_slab(b, _xf(Vector3(0, 0.0, 0)), 0.06, 0.46, 0.46, 0.46, 0.46, HOT, 1, 0, 0)
			for i in 9:
				var a: float = float(i) / 9.0 * TAU + 0.08 * (_h(i) - 0.5)
				var bs: Basis = Basis(Vector3.UP, a)
				var hgt: float = hs[i]
				if hgt > 0.0:
					var lean: float = 0.16 + (0.25 if i == 5 else 0.0)
					_slab(b, Transform3D(bs * Basis.from_euler(Vector3(lean, 0, 0)), bs * Vector3(0, 0.02, 0.3)), hgt, 0.15, 0.14, 0.22, 0.12, BAS2 if i % 2 == 0 else BAS, 0, 0, 0.04)
				_slab(b, Transform3D(bs, bs * Vector3(0, 0.03, 0.33)), 0.07, 0.22, 0.06, 0.22, 0.06, COP, 0, 1, 0)
				var bm: Basis = Basis(Vector3.UP, a + TAU / 18.0)
				if i != 5 and i != 6:
					_slab(b, Transform3D(bm, bm * Vector3(0, 0.07, 0.29)), 0.14, 0.03, 0.08, 0.03, 0.08, EMB, 1, 0, 0)
			_slab(b, _xf(Vector3(0, 0.3, 0.34), Vector3(0.2, 0, 0)), 0.03, 0.28, 0.12, 0.3, 0.12, COP, 0, 1, 0)
		"pauldron":
			_slab(b, _xf(Vector3(s * 0.08, -0.3, 0), Vector3(0, 0, -s * 0.3)), 0.52, 0.7, 0.78, 0.42, 0.56, BAS, 0, 0, 0.22)
			_slab(b, _xf(Vector3(s * 0.12, -0.35, 0), Vector3(0, 0, -s * 0.3)), 0.06, 0.76, 0.84, 0.74, 0.82, COP, 0, 1, 0)
			_slab(b, _xf(Vector3(s * 0.26, -0.5, 0), Vector3(0, 0, -s * 0.55)), 0.16, 0.6, 0.74, 0.58, 0.72, BAS2, 0, 0, 0.04)
			var p: Vector3 = Vector3(s * 0.18, 0.12, 0.04)
			var ang: float = 0.15
			var lens: Array = [0.3, 0.26, 0.22]
			var ws: Array = [0.22, 0.17, 0.11, 0.03]
			for i in 3:
				var rot: Vector3 = Vector3(0.12, 0, -s * ang)
				var ln: float = lens[i]
				_slab(b, _xf(p, rot), ln, ws[i], ws[i], ws[i + 1], ws[i + 1], EMB if i == 2 else ASH, 0.8 if i == 2 else 0.0, 0, 0.04)
				p += Basis.from_euler(rot) * Vector3(0, ln * 0.92, 0)
				ang += 0.38
		"upperarm":
			_slab(b, _xf(Vector3(0, -0.74, 0)), 0.76, 0.36, 0.4, 0.46, 0.48, BAS, 0, 0, 0.14)
			_slab(b, _xf(Vector3(s * 0.05, -0.5, 0.08), Vector3(0.1, 0, s * 0.1)), 0.36, 0.3, 0.3, 0.28, 0.26, BAS2, 0, 0, 0.2)
			_slab(b, _xf(Vector3(0, -0.62, 0)), 0.08, 0.46, 0.5, 0.46, 0.5, COP, 0, 1, 0)
			_slab(b, _xf(Vector3(0, -0.84, -0.04)), 0.2, 0.3, 0.32, 0.34, 0.36, ASH, 0, 0, 0.2)
		"forearm":
			_slab(b, _xf(Vector3(0, -0.8, 0)), 0.74, 0.52, 0.52, 0.36, 0.4, BAS, 0, 0, 0.08)
			_slab(b, _xf(Vector3(0, -0.84, 0)), 0.16, 0.56, 0.56, 0.6, 0.58, BAS2, 0, 0, 0.04)
			_slab(b, _xf(Vector3(0, -0.56, 0)), 0.07, 0.52, 0.52, 0.5, 0.5, COP, 0, 1, 0)
			_slab(b, _xf(Vector3(0, -0.26, 0)), 0.07, 0.44, 0.46, 0.42, 0.44, COPD, 0, 1, 0)
			_slab(b, _xf(Vector3(s * 0.26, -0.62, 0.05), Vector3(0, 0, s * 0.1)), 0.42, 0.04, 0.06, 0.03, 0.05, EMB, 1, 0, 0)
			for i in 2:
				_slab(b, _xf(Vector3(s * 0.22, -0.44 + 0.2 * float(i), -0.12), Vector3(0, 0, -s * 0.9)), 0.16, 0.1, 0.12, 0.02, 0.03, ASH, 0, 0, 0)
		"palm":
			_slab(b, _xf(Vector3(0, -0.3, 0)), 0.32, 0.44, 0.32, 0.46, 0.36, BAS2, 0, 0, 0.08)
			_slab(b, _xf(Vector3(0, -0.32, 0)), 0.07, 0.48, 0.38, 0.48, 0.38, COP, 0, 1, 0)
		"fingers":
			for i in 3:
				var x: float = -0.14 + float(i) * 0.14
				var ln1: float = 0.17 + (0.03 if i == 1 else 0.0)
				_slab(b, _xf(Vector3(x, -ln1, 0)), ln1, 0.12, 0.14, 0.13, 0.15, BAS, 0, 0, 0.1)
				var fb: Basis = Basis.from_euler(Vector3(-0.45, 0, 0))
				_slab(b, Transform3D(fb, Vector3(x, -ln1, 0) + fb * Vector3(0, -0.15, 0)), 0.15, 0.1, 0.11, 0.12, 0.14, BAS2, 0, 0, 0.1)
		"thumb":
			_slab(b, _xf(Vector3(0, -0.22, 0)), 0.22, 0.11, 0.12, 0.13, 0.14, BAS, 0, 0, 0.12)
		"thigh":
			_slab(b, _xf(Vector3(0, -0.68, 0)), 0.7, 0.42, 0.46, 0.56, 0.6, BAS, 0, 0, 0.12)
			_slab(b, _xf(Vector3(0, -0.72, 0.16)), 0.18, 0.26, 0.16, 0.22, 0.12, COP, 0, 1, 0.1)
			_slab(b, _xf(Vector3(s * 0.2, -0.3, 0), Vector3(0, 0, s * 0.2)), 0.3, 0.12, 0.5, 0.14, 0.58, BAS2, 0, 0, 0.05)
		"shin":
			_slab(b, _xf(Vector3(0, -0.58, -0.02)), 0.6, 0.4, 0.42, 0.48, 0.52, BAS, 0, 0, 0.1)
			_slab(b, _xf(Vector3(0, -0.5, 0.18), Vector3(-0.08, 0, 0)), 0.46, 0.3, 0.12, 0.34, 0.14, BAS2)
			_slab(b, _xf(Vector3(s * 0.22, -0.48, 0.05)), 0.36, 0.03, 0.05, 0.03, 0.05, EMB, 1, 0, 0)
			_slab(b, _xf(Vector3(0, -0.56, -0.02)), 0.07, 0.46, 0.48, 0.46, 0.48, COPD, 0, 1, 0)
		"foot":
			_slab(b, _xf(Vector3(0, -SOLE, 0.06)), 0.15, 0.58, 0.82, 0.5, 0.66, BAS, 0, 0, 0.04)
			for i in 3:
				_slab(b, _xf(Vector3(-0.17 + float(i) * 0.17, -SOLE, 0.5 + (0.03 if i == 1 else 0.0))), 0.11, 0.15, 0.2, 0.12, 0.14, BAS2, 0, 0, 0.05)
			_slab(b, _xf(Vector3(0, -SOLE, -0.38)), 0.1, 0.2, 0.14, 0.12, 0.08, ASH)
			_slab(b, _xf(Vector3(0, -0.04, 0)), 0.08, 0.44, 0.46, 0.4, 0.42, COP, 0, 1, 0)
	return b


static func _set_joint(j: Dictionary, nm: String, off: Vector3, bs: Basis) -> void:
	var n: Node3D = j.get(nm) as Node3D
	if n == null:
		return
	var rest: Vector3 = n.get_meta("rest", Vector3.ZERO)
	n.position = rest + off
	n.basis = bs


static func _e(x: float, y: float, z: float) -> Basis:
	return Basis.from_euler(Vector3(x, y, z))


static func _chest_frame(bpos: Vector3, bbas: Basis, sb: Basis, spo: Vector3, cb: Basis, cho: Vector3) -> Transform3D:
	var sp: Vector3 = Vector3(0, 1.44, 0) + bpos + bbas * (Vector3(0, 0.32, 0) + spo)
	var sw: Basis = bbas * sb
	var cp: Vector3 = sp + sw * (Vector3(0, 0.5, 0) + cho)
	return Transform3D(sw * cb, cp)


static func _reach(cw: Basis, sh_w: Vector3, tgt: Vector3, pole_w: Vector3) -> Array:
	var inv: Basis = cw.inverse()
	var dl: Vector3 = inv * (tgt - sh_w)
	var dist: float = clampf(dl.length(), 0.35, UA + FA - 0.005)
	var u: Vector3 = dl.normalized()
	var pole: Vector3 = inv * pole_w
	var pp: Vector3 = pole - u * pole.dot(u)
	if pp.length_squared() < 1e-6:
		pp = Vector3(0, 0, -1)
	pp = pp.normalized()
	var al: float = acos(clampf((UA * UA + dist * dist - FA * FA) / (2.0 * UA * dist), -1.0, 1.0))
	var bend: float = PI - acos(clampf((UA * UA + FA * FA - dist * dist) / (2.0 * UA * FA), -1.0, 1.0))
	var up_dir: Vector3 = u * cos(al) + pp * sin(al)
	var ydir: Vector3 = -up_dir
	var zdir: Vector3 = u * sin(al) - pp * cos(al)
	var xdir: Vector3 = ydir.cross(zdir)
	var shb: Basis = Basis(xdir, ydir, zdir).orthonormalized()
	var elb: Basis = Basis(Vector3(1, 0, 0), -bend)
	return [shb, elb]


static func _track(p: float, mv: float) -> Vector3:
	var z: float = 0.0
	var lift: float = 0.0
	var pitch: float = 0.0
	if p < STANCE:
		var u: float = p / STANCE
		z = lerpf(0.56, -0.56, u)
		pitch = 0.3 * smoothstep(0.8, 1.0, u)
	else:
		var q: float = (p - STANCE) / (1.0 - STANCE)
		z = lerpf(-0.56, 0.56, smoothstep(0.0, 1.0, q))
		lift = sin(q * PI) * 0.27
		pitch = 0.3 * (1.0 - q) * (1.0 - q) - 0.22 * smoothstep(0.6, 0.9, q) * (1.0 - smoothstep(0.9, 1.0, q))
	pitch *= mv
	lift = lift * mv + 0.6 * sin(maxf(pitch, 0.0)) + 0.38 * sin(maxf(-pitch, 0.0))
	return Vector3(pitch, lift, z * mv)


static func pose(j: Dictionary, t: float, gait: float, move: float, action: float, hit: float, accent: float) -> void:
	var mv: float = clampf(move, 0.0, 1.0)
	var acc: float = clampf(accent, 0.0, 1.0)
	var hk: float = clampf(hit, 0.0, 1.0)
	var hj: float = sin(hk * 17.0) * hk
	var g: float = fposmod(gait, 1.0)
	var ph: float = g * TAU
	var cyc: float = fposmod(t / 4.6, 1.0)
	var pres: float = smoothstep(0.0, 0.74, cyc) if cyc < 0.74 else 1.0 - smoothstep(0.74, 1.0, cyc)
	var exh: float = sin((cyc - 0.74) / 0.26 * PI) if cyc >= 0.74 else 0.0
	var idle: float = 1.0 - mv * 0.7
	pres *= idle
	exh *= idle
	var ur: float = 0.0
	var ul: float = 0.0
	var wd: float = 0.0
	var wda: float = 0.0
	var dip: float = 0.0
	var comp: float = 0.0
	var reb: float = 0.0
	var flash: float = 0.0
	var ov: float = 0.0
	var plant: float = 0.0
	var wik_l: float = 0.0
	var wik_r: float = 0.0
	if action >= 0.0:
		var a: float = clampf(action, 0.0, 1.0)
		if a < 0.65:
			ur = smoothstep(0.0, 0.55, a)
			ul = smoothstep(0.1, 0.65, a)
			dip = sin(clampf(a / 0.28, 0.0, 1.0) * PI)
		elif a < 0.725:
			var e: float = (a - 0.65) / 0.075
			e = e * e
			ur = 1.0 - e
			ul = 1.0 - e
			wd = e
			wda = e
			wik_l = e
			wik_r = e
			plant = e
		else:
			var k: float = (a - 0.725) / 0.275
			wd = 1.0 - smoothstep(0.8, 0.97, a)
			wda = 1.0 - smoothstep(0.84, 1.0, a)
			comp = exp(-k * 9.0) * smoothstep(0.0, 0.04, k)
			reb = sin(clampf((k - 0.08) / 0.62, 0.0, 1.0) * PI) * (1.0 - k * 0.5)
			flash = exp(-k * 5.0) * smoothstep(0.0, 0.03, k)
			ov = sin(clampf((a - 0.725) / 0.05, 0.0, 1.0) * PI)
			wik_l = 1.0 - smoothstep(0.8, 0.95, a)
			wik_r = 1.0 - smoothstep(0.83, 0.98, a)
			plant = 1.0 - smoothstep(0.79, 0.84, a)
	var wu: float = (ur + ul) * 0.5
	var busy: float = clampf(maxf(wu, wd) * 1.4, 0.0, 1.0)
	var wk: float = mv * (1.0 - busy * 0.7)
	var bob: float = -0.07 * wk * (0.5 + 0.5 * cos(2.0 * TAU * (g - 0.05)))
	var sway: float = 0.11 * wk * sin(ph - 0.314)
	var by: float = 0.05 * wk * sin(ph + 0.6)
	var bpos: Vector3 = Vector3(sway, bob + 0.02 * pres + 0.06 * wu - 0.1 * dip - 0.42 * wd - 0.08 * ov - 0.05 * comp + 0.05 * reb - 0.04 * hk, 0.18 * wd + 0.05 * ov - 0.12 * hk)
	var bbas: Basis = _e(0.04 * wk + 0.15 * wd + 0.03 * ov - 0.05 * hk, by, -0.4 * sway + 0.03 * hj)
	var sa: float = 0.45 * wd + 0.05 * ov + 0.1 * comp
	var spo: Vector3 = Vector3(0, -0.42 * sin(sa), -0.42 + 0.42 * cos(sa))
	var sb: Basis = _e(0.05 * wk - 0.08 * wu + sa - 0.1 * hk - 0.02 * pres, -0.9 * by, 0.25 * sway)
	var cy: float = -1.1 * by * (1.0 - busy) - 0.22 * ur + 0.1 * ul + 0.05 * wd
	var ca: float = 0.75 * wd + 0.07 * ov + 0.12 * comp
	var cx: float = 0.06 * wk - 0.2 * wu + ca - 0.18 * hk - 0.03 * pres + 0.05 * exh + 0.04 * dip
	var cho: Vector3 = Vector3(0, 0.015 * pres - 0.5 * sin(ca), -0.5 + 0.5 * cos(ca))
	var cb: Basis = _e(cx, cy, 0.2 * sway + 0.04 * hj)
	var tgt_l: Vector3 = Vector3(FIST_X, FIST_LIFT + GROUND_CAL, FIST_Z)
	var tgt_r: Vector3 = Vector3(-FIST_X, FIST_LIFT + GROUND_CAL, FIST_Z)
	var cf: Transform3D = _chest_frame(bpos, bbas, sb, spo, cb, cho)
	if plant > 0.0:
		var sink: float = 0.0
		for sd in ["_l", "_r"]:
			var s: float = 1.0 if sd == "_l" else -1.0
			var up: float = ul if sd == "_l" else ur
			var sh_w: Vector3 = cf * Vector3(s * 1.02, 0.78 + 0.04 * pres + 0.05 * up, 0)
			var d: Vector3 = (tgt_l if sd == "_l" else tgt_r) - sh_w
			var over: float = d.length() - (UA + FA - 0.03)
			if over > 0.0 and d.y < -0.1:
				sink = maxf(sink, over * d.length() / -d.y)
		bpos.y -= minf(sink, 0.3) * plant
		cf = _chest_frame(bpos, bbas, sb, spo, cb, cho)
	_set_joint(j, "body", bpos, bbas)
	_set_joint(j, "spine", spo, sb)
	_set_joint(j, "chest", cho, cb)
	var hx: float = -0.04 * pres + 0.07 * exh + 0.14 * wu - 0.85 * wd * (1.0 - reb) + 0.3 * reb - 0.35 * hk + 0.06 * hj - 0.05 * wk
	_set_joint(j, "head", Vector3.ZERO, _e(hx, -0.5 * cy + sin(t * 0.37) * 0.12 * idle * (1.0 - busy), -0.3 * sway))
	_set_joint(j, "jaw", Vector3.ZERO, _e(0.05 + 0.12 * exh + 0.3 * acc + 0.28 * flash + 0.22 * wu + 0.15 * hk, 0, 0))
	_set_joint(j, "crown", Vector3(0, 0.01 * reb, 0), _e(-0.06 * reb + 0.04 * hk, 0, 0.02 * hj))
	var cs: float = 1.0 + 0.06 * pres + 0.22 * acc + 0.18 * flash
	_set_joint(j, "core", Vector3.ZERO, Basis.IDENTITY.scaled(Vector3(cs, cs, cs)))
	var opn: float = clampf(0.15 + 0.35 * exh + 0.2 * pres + 1.0 * acc + 0.6 * flash + 0.4 * wu, 0.0, 1.35)
	_set_joint(j, "shutter_l", Vector3.ZERO, _e(0, opn, 0))
	_set_joint(j, "shutter_r", Vector3.ZERO, _e(0, -opn, 0))
	for sd in ["_l", "_r"]:
		var s: float = 1.0 if sd == "_l" else -1.0
		var off: float = 0.0 if sd == "_l" else PI
		var up: float = ul if sd == "_l" else ur
		var swing: float = 0.32 * wk * cos(ph + off - 0.5)
		var sx: float = swing - 0.06 * pres - (2.55 if sd == "_l" else 2.75) * up - 1.65 * wda + 0.3 * hk + 0.12 * reb
		var sz: float = s * (0.16 + 0.04 * pres + 0.25 * up - 0.22 * wda + 0.08 * hk)
		var sh_off: Vector3 = Vector3(0, 0.04 * pres + 0.05 * up, 0)
		var base_e: float = -0.22 - 0.06 * pres - 0.15 * wk * (1.0 + cos(ph + off - 1.1))
		var free: float = 1.0 - clampf(maxf(up, wda), 0.0, 1.0)
		var sh_b: Basis = _e(sx, 0, sz)
		var el_b: Basis = _e(base_e * free - 1.15 * up - 0.08 * wda, 0, 0)
		var hd_b: Basis = _e(-0.1 * free - 0.35 * up + 0.25 * wda - 0.08 * wk * sin(ph + off - 1.6), 0, s * 0.05)
		var w: float = clampf(wik_l if sd == "_l" else wik_r, 0.0, 1.0)
		if w > 0.0005:
			var sh_w: Vector3 = cf * (Vector3(s * 1.02, 0.78, 0) + sh_off)
			var ik: Array = _reach(cf.basis, sh_w, tgt_l if sd == "_l" else tgt_r, Vector3(s * 0.7, 0.35, -1.0))
			var ik_sh: Basis = ik[0]
			var ik_el: Basis = ik[1]
			sh_b = sh_b.slerp(ik_sh, w)
			el_b = el_b.slerp(ik_el, w)
			var hw: Basis = cf.basis * sh_b * el_b
			var want: Basis = _e(0.12 - 0.1 * ov, by, 0)
			hd_b = hd_b.slerp((hw.inverse() * want).orthonormalized(), w)
		_set_joint(j, "shoulder" + sd, sh_off, sh_b)
		_set_joint(j, "pauldron" + sd, Vector3(0, 0.05 * reb + 0.03 * exh, 0), _e(-sx * 0.35 + 0.1 * reb, 0, s * (0.1 * reb + 0.05 * hk)))
		_set_joint(j, "elbow" + sd, Vector3.ZERO, el_b)
		_set_joint(j, "hand" + sd, Vector3.ZERO, hd_b)
		var curl: float = 0.45 + 0.1 * pres + 0.8 * up + 1.0 * wda - 0.3 * hk
		_set_joint(j, "fingers" + sd, Vector3.ZERO, _e(-curl, 0, 0))
		_set_joint(j, "thumb" + sd, Vector3.ZERO, _e(-0.3 - 0.6 * (up + wda), 0, -s * (0.3 + 0.4 * (up + wda))))
		var tr: Vector3 = _track(fposmod(g + (0.0 if sd == "_l" else 0.5), 1.0), wk)
		var fz: float = tr.z + wd * (0.15 if sd == "_l" else -0.2)
		var target: Vector3 = Vector3(s * 0.47, SOLE + tr.y, fz)
		var hip_rest: Vector3 = Vector3(s * 0.45, -0.12, 0)
		var hip_w: Vector3 = Vector3(0, 1.44, 0) + bpos + bbas * hip_rest
		var d: Vector3 = bbas.inverse() * (target - hip_w)
		solve_leg(j,sd,d,bbas.inverse() * Basis(Vector3.RIGHT,tr.x))
	var heat: float = clampf(0.3 + 0.25 * pres + 0.45 * exh + 0.9 * acc + 0.8 * flash + 0.3 * wu, 0.0, 2.0)
	for key in j:
		var n: Node3D = j[key] as Node3D
		if n == null:
			continue
		for c in n.get_children():
			var gi: GeometryInstance3D = c as GeometryInstance3D
			if gi != null:
				gi.set_instance_shader_parameter("heat", heat)


static func solve_leg(j: Dictionary, sd: String, d: Vector3, facing: Basis):
	var rz: float = atan2(d.x, -d.y)
	var dp: Vector3 = d.rotated(Vector3(0, 0, 1), -rz)
	var dist: float = clampf(dp.length(), 0.3, L1 + L2 - 0.004)
	var basea: float = atan2(dp.z, -dp.y)
	var alpha: float = acos(clampf((L1 * L1 + dist * dist - L2 * L2) / (2.0 * L1 * dist), -1.0, 1.0))
	var bend: float = PI - acos(clampf((L1 * L1 + L2 * L2 - dist * dist) / (2.0 * L1 * L2), -1.0, 1.0))
	var tb: Basis = Basis(Vector3(0, 0, 1), rz) * Basis(Vector3(1, 0, 0), -(basea + alpha))
	var kb: Basis = Basis(Vector3(1, 0, 0), bend)
	_set_joint(j, "hip" + sd, Vector3.ZERO, tb)
	_set_joint(j, "knee" + sd, Vector3.ZERO, kb)
	_set_joint(j, "foot" + sd, Vector3.ZERO, (tb * kb).inverse() * facing)
