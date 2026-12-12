extends RefCounted

const LEGS: Array = ["leg_fl", "leg_fr", "leg_rl", "leg_rr"]
const PAWS: Array = ["paw_fl", "paw_fr", "paw_rl", "paw_rr"]
const TAILS: Array = ["tail0", "tail1", "tail2", "tail3", "tail4", "tail5"]
const HIPS: Array = [Vector3(0.115, -0.02, 0.165), Vector3(-0.115, -0.02, 0.165), Vector3(0.12, -0.015, -0.155), Vector3(-0.12, -0.015, -0.155)]
const FEET: Array = [Vector3(0.145, 0.0, 0.18), Vector3(-0.145, 0.0, 0.18), Vector3(0.145, 0.0, -0.18), Vector3(-0.145, 0.0, -0.18)]
const PHASE: Array = [0.0, 0.5, 0.56, 0.06]
const TAIL_REST: Array = [-0.3, -0.12, 0.12, 0.15, 0.1, 0.06]
const TAIL_LIFT: Array = [0.14, 0.06, 0.0, -0.04, -0.04, -0.02]
const BODY0: Vector3 = Vector3(0.0, 0.19, -0.035)
const HEAD_A: Vector3 = Vector3(0.0, 0.215, 0.19)
const HEAD0: Vector3 = Vector3(0.0, 0.025, 0.225)
const NOSE0: Vector3 = Vector3(0.0, -0.028, 0.28)
const LEG_LEN: float = 0.14
const ANKLE: float = 0.035
const LINK: float = 0.108

static var _mesh_cache: Dictionary = {}
static var _mat_cache: Dictionary = {}


static func build(root: Node3D, variant: int = 0) -> Dictionary:
	var v: int = clampi(variant, 0, 2)
	var j: Dictionary = {}
	var body: Node3D = _pivot(root, "body", BODY0, j)
	var head: Node3D = _pivot(body, "head", HEAD0, j)
	_pivot(head, "nose", NOSE0, j)
	_pivot(head, "eye_l", Vector3(0.062, 0.028, 0.165), j)
	_pivot(head, "eye_r", Vector3(-0.062, 0.028, 0.165), j)
	_pivot(head, "ear_l", Vector3(0.062, 0.07, 0.065), j)
	_pivot(head, "ear_r", Vector3(-0.062, 0.07, 0.065), j)
	for i in range(4):
		_pivot(body, LEGS[i], HIPS[i], j)
		var f: Vector3 = FEET[i]
		_pivot(body, PAWS[i], f - BODY0, j)
	var prev: Node3D = _pivot(body, "tail0", Vector3(0.0, -0.035, -0.265), j)
	for i in range(1, 6):
		prev = _pivot(prev, TAILS[i], Vector3(0.0, 0.0, -LINK), j)
	for id in j.keys():
		var key: String = id
		var kind: int = 0
		if key == "nose" or key.begins_with("eye"):
			kind = 1
		var mi: MeshInstance3D = MeshInstance3D.new()
		mi.name = "mesh"
		mi.mesh = _get_mesh(key, v)
		mi.material_override = _mat(kind)
		var pv: Node3D = j[key]
		pv.add_child(mi)
	pose(j, 0.0, 0.0, 0.0, -1.0, 0.0, 0.0)
	return j


static func pose(j: Dictionary, t: float, gait: float, move: float, action: float, hit: float, accent: float) -> void:
	var body: Node3D = j["body"]
	var head: Node3D = j["head"]
	var m: float = clampf(move, 0.0, 1.0)
	var c: float = clampf(accent, -1.0, 1.0)
	var hr: float = clampf(hit, 0.0, 1.0)
	var sd: float = float(body.get_instance_id() % 1000) * 0.0137
	var ph: float = gait * TAU
	var lunge: float = 0.0
	var back: float = 0.0
	var shake: float = _shake(action)
	if action >= 0.0:
		lunge = smoothstep(0.0, 0.05, action) * (1.0 - smoothstep(0.1, 0.3, action))
		back = sin(clampf((action - 0.12) / 0.42, 0.0, 1.0) * PI)
	var bob: float = 0.011 * m * cos(ph * 2.0) + 0.003 * sin(t * 2.4 + sd)
	var by: float = BODY0.y + bob - 0.012 * hr - 0.008 * lunge
	var bz: float = BODY0.z + 0.035 * lunge - 0.03 * back - 0.05 * hr
	var pitch: float = -0.04 * m * sin(ph * 2.0) + 0.09 * lunge - 0.05 * back - 0.12 * hr
	var yaw: float = c * 0.12 * m + 0.05 * sin(t * 0.5 + sd) * (1.0 - m) + 0.08 * shake
	var roll: float = 0.07 * m * sin(ph) - c * 0.2 * (0.4 + 0.6 * m) + 0.04 * hr * sin(hr * 9.0)
	var bb: Basis = Basis.from_euler(Vector3(pitch, yaw, roll))
	var bpos: Vector3 = Vector3(0.0, by, bz)
	body.position = bpos
	body.basis = bb
	var bi: Basis = bb.transposed()
	var duty: float = 0.58
	var hs: float = 0.28 * duty * 0.5 * m
	for i in range(4):
		var u: float = fposmod(gait + float(PHASE[i]), 1.0)
		var dz: float = 0.0
		var lift: float = 0.0
		var curl: float = 0.0
		if u < duty:
			dz = lerpf(hs, -hs, u / duty)
			curl = -0.25 * m * smoothstep(0.75, 1.0, u / duty)
		else:
			var s: float = (u - duty) / (1.0 - duty)
			dz = lerpf(-hs, hs, s - sin(s * TAU) / TAU)
			lift = sin(s * PI) * 0.045 * m
			curl = sin(s * PI) * 0.6 * m
		var f0: Vector3 = FEET[i]
		var target: Vector3 = Vector3(f0.x, lift, f0.z + dz)
		var paw: Node3D = j[PAWS[i]]
		paw.position = bi * (target - bpos)
		paw.basis = bi * Basis.from_euler(Vector3(curl, yaw * 0.6, 0.0))
		var ankle: Vector3 = paw.position + paw.basis * Vector3(0.0, ANKLE, 0.0)
		var hip: Vector3 = HIPS[i]
		var leg: Node3D = j[LEGS[i]]
		leg.position = hip
		leg.basis = _aim(ankle - hip)
	var burst: float = clampf(sin(t * 1.1 + sd) * 2.0, 0.0, 1.0) * (1.0 - 0.5 * m)
	var sn: float = sin(t * 24.0) * burst
	var look: float = 0.28 * sin(t * 0.7 + sd) * sin(t * 0.31 + sd * 2.0) * (1.0 - m)
	var hyaw: float = c * 0.3 + look + shake * 0.45
	var hpitch: float = 0.05 * sin(t * 9.0) * burst * (1.0 - m) + 0.04 * m * sin(ph * 2.0) + 0.15 * lunge - 0.12 * back - 0.25 * hr
	var hroll: float = shake * 0.16 + c * 0.1 + 0.06 * look
	head.position = HEAD0 + Vector3(0.0, -0.01 * lunge + 0.01 * back, 0.06 * lunge - 0.035 * back - 0.02 * hr)
	head.basis = Basis.from_euler(Vector3(hpitch, hyaw, hroll))
	var nose: Node3D = j["nose"]
	nose.position = NOSE0 + Vector3(0.0, 0.0015 * sn, 0.003 * sn + 0.006 * lunge)
	nose.basis = Basis.from_euler(Vector3(-0.08 * sn, 0.0, 0.0))
	var bp: float = fposmod(t * 0.27 + sd * 3.0, 1.0)
	var blink: float = 0.0
	if bp < 0.04:
		blink = sin(bp / 0.04 * PI)
	var lid: float = maxf(blink, maxf(hr * 0.8, back * 0.35))
	var ey: Vector3 = Vector3(1.0, 1.0 - 0.85 * lid, 1.0)
	var el: Node3D = j["eye_l"]
	var er: Node3D = j["eye_r"]
	el.scale = ey
	er.scale = ey
	for k in range(2):
		var side: float = 1.0 - 2.0 * float(k)
		var fp: float = fposmod(t * (0.21 + 0.05 * float(k)) + sd + 0.37 * float(k), 1.0)
		var flick: float = 0.0
		if fp < 0.1:
			flick = sin(fp / 0.1 * PI * 3.0) * (1.0 - fp / 0.1)
		var ex: float = -0.35 * m - 0.7 * hr + 0.25 * lunge - 0.2 * back + 0.04 * sn
		var ear: Node3D = j["ear_l"] if k == 0 else j["ear_r"]
		ear.basis = Basis.from_euler(Vector3(ex + flick * 0.15, side * (flick * 0.3 - 0.1 * m), side * (flick * 0.35 + 0.15 * hr)))
	for i in range(6):
		var fi: float = float(i)
		var lag: float = _shake(action - 0.04 * fi)
		var ty: float = (0.10 + 0.05 * fi) * sin(t * 1.7 - fi * 0.6 + sd) * (1.0 - m) * 0.6
		ty += m * (0.06 + 0.04 * fi) * sin(ph - fi * 0.75)
		ty -= c * 0.08 * (1.0 + fi * 0.3) * (0.3 + 0.7 * m)
		ty += lag * 0.22 * (1.0 + fi * 0.25) + hr * sin(hr * TAU + fi) * 0.3
		var tp: float = float(TAIL_REST[i]) + m * float(TAIL_LIFT[i]) + 0.04 * m * sin(ph * 2.0 - fi * 0.7)
		if i == 0:
			tp += -pitch * 0.9 + hr * 0.12
		var tl: Node3D = j[TAILS[i]]
		tl.basis = Basis.from_euler(Vector3(tp, ty, 0.0))


static func _shake(a: float) -> float:
	if a < 0.28:
		return 0.0
	var e: float = smoothstep(0.28, 0.36, a) * (1.0 - smoothstep(0.3, 1.0, a))
	return sin(clampf((a - 0.3) / 0.7, 0.0, 1.0) * PI * 7.0) * e


static func _aim(d: Vector3) -> Basis:
	var dl: float = maxf(d.length(), 0.001)
	var y: Vector3 = -d / dl
	var x: Vector3 = (Vector3.RIGHT - y * y.x).normalized()
	var z: Vector3 = x.cross(y)
	return Basis(x, y * clampf(dl / LEG_LEN, 0.75, 1.25), z)


static func _pivot(parent: Node3D, id: String, pos: Vector3, j: Dictionary) -> Node3D:
	var p: Node3D = Node3D.new()
	p.name = id
	p.position = pos
	parent.add_child(p)
	j[id] = p
	return p


static func _mat(kind: int) -> Material:
	if _mat_cache.has(kind):
		return _mat_cache[kind]
	var m: StandardMaterial3D = StandardMaterial3D.new()
	m.vertex_color_use_as_albedo = true
	if kind == 0:
		m.roughness = 0.92
		m.metallic_specular = 0.25
		m.rim_enabled = true
		m.rim = 0.12
		m.rim_tint = 0.85
	else:
		m.roughness = 0.14
		m.metallic_specular = 0.85
		m.clearcoat_enabled = true
		m.clearcoat = 0.6
	_mat_cache[kind] = m
	return m


static func _pal(v: int) -> Array:
	if v == 1:
		return [Color(0.48, 0.40, 0.36), Color(0.84, 0.78, 0.68)]
	if v == 2:
		return [Color(0.74, 0.42, 0.18), Color(0.90, 0.78, 0.58)]
	return [Color(0.60, 0.32, 0.15), Color(0.88, 0.74, 0.55)]


static func _ell(n: int, half: float, rx: float, ry: float) -> Array:
	var out: Array = []
	for i in range(n + 1):
		var u: float = -1.0 + 2.0 * float(i) / float(n)
		var f: float = sqrt(maxf(1.0 - u * u, 0.0016))
		out.append(Vector4(u * half, 0.0, rx * f, ry * f))
	return out


static func _frame(zdir: Vector3, hint: Vector3) -> Basis:
	var z: Vector3 = zdir.normalized()
	var x: Vector3 = hint.cross(z).normalized()
	var y: Vector3 = z.cross(x)
	return Basis(x, y, z)


static func _at(p: Vector3) -> Transform3D:
	return Transform3D(Basis(), p)


static func _get_mesh(id: String, v: int) -> ArrayMesh:
	var key: String = id + ":" + str(v)
	if _mesh_cache.has(key):
		return _mesh_cache[key]
	var pal: Array = _pal(v)
	var coat: Color = pal[0]
	var belly: Color = pal[1]
	var pink: Color = Color(0.93, 0.58, 0.58)
	var acc: Array = [[], [], [], []]
	var side: float = -1.0 if id.ends_with("_r") else 1.0
	if id == "body":
		var o: Vector3 = -BODY0
		var r: Array = [Vector4(-0.335, 0.19, 0.01, 0.01), Vector4(-0.31, 0.188, 0.1, 0.09), Vector4(-0.23, 0.193, 0.165, 0.13), Vector4(-0.11, 0.2, 0.176, 0.137), Vector4(0.02, 0.196, 0.16, 0.126), Vector4(0.14, 0.2, 0.128, 0.11), Vector4(0.23, 0.21, 0.094, 0.09), Vector4(0.275, 0.215, 0.03, 0.03)]
		_blob(acc, _at(o), r, 14, coat, belly, coat, 9.0, 0, 0.0)
		for sx in [1.0, -1.0]:
			_blob(acc, _at(o + Vector3(sx * 0.105, 0.17, -0.19)), _ell(6, 0.09, 0.07, 0.08), 10, coat, belly, coat, 9.0, 0, 0.0)
			_blob(acc, _at(o + Vector3(sx * 0.095, 0.18, 0.12)), _ell(6, 0.06, 0.05, 0.06), 10, coat, belly, coat, 9.0, 0, 0.0)
		_blob(acc, _at(o + Vector3(0.0, 0.212, 0.18)), _ell(6, 0.06, 0.088, 0.078), 12, coat, belly, coat, 9.0, 0, 0.0)
	elif id == "head":
		var o: Vector3 = -HEAD_A
		var r: Array = [Vector4(0.15, 0.215, 0.01, 0.01), Vector4(0.18, 0.22, 0.08, 0.075), Vector4(0.25, 0.225, 0.105, 0.09), Vector4(0.31, 0.215, 0.095, 0.08), Vector4(0.37, 0.2, 0.07, 0.06), Vector4(0.43, 0.19, 0.045, 0.04), Vector4(0.475, 0.186, 0.026, 0.023), Vector4(0.5, 0.186, 0.006, 0.006)]
		_blob(acc, _at(o), r, 14, coat, belly, coat.lerp(belly, 0.45), 0.44, 0, 0.0)
		for sx in [1.0, -1.0]:
			_blob(acc, _at(o + Vector3(sx * 0.055, 0.19, 0.33)), _ell(6, 0.045, 0.04, 0.035), 10, coat.lerp(belly, 0.4), belly, belly, 9.0, 0, 0.0)
			var bx: Transform3D = Transform3D(Basis.from_euler(Vector3(0.0, sx * 0.5, sx * -0.35)), o + Vector3(sx * 0.052, 0.266, 0.35))
			_blob(acc, bx, _ell(5, 0.03, 0.022, 0.011), 8, coat * Color(0.75, 0.72, 0.7), coat, coat, 9.0, 0, 0.0)
		_blob(acc, _at(o + Vector3(0.0, 0.17, 0.415)), _ell(5, 0.04, 0.028, 0.019), 10, belly, belly, belly, 9.0, 0, 0.0)
		_blob(acc, _at(o + Vector3(0.0, 0.166, 0.474)), _ell(4, 0.006, 0.009, 0.011), 6, Color(0.97, 0.93, 0.8), Color(0.9, 0.84, 0.68), belly, 9.0, 0, 0.0)
	elif id == "nose":
		var np: Color = Color(0.86, 0.42, 0.45)
		_blob(acc, _at(Vector3(0.0, 0.003, 0.03)), _ell(6, 0.02, 0.02, 0.016), 10, np, np * Color(0.85, 0.8, 0.8), Color(0.45, 0.18, 0.22), 0.013, 0, 0.0)
		var wc: Color = Color(0.96, 0.93, 0.86)
		for sx in [1.0, -1.0]:
			for k in range(3):
				var fk: float = float(k)
				var a: Vector3 = Vector3(sx * 0.02, -0.006 + fk * 0.006, 0.018)
				var b: Vector3 = Vector3(sx * (0.15 - fk * 0.012), -0.035 + fk * 0.022, -0.02 + fk * 0.018)
				_strip(acc, a, b, 0.0022, wc)
	elif id.begins_with("eye"):
		var dir: Vector3 = Vector3(side * 0.62, 0.18, 0.76).normalized()
		var ex: Transform3D = Transform3D(_frame(dir, Vector3.UP), Vector3.ZERO)
		_blob(acc, ex, _ell(8, 0.02, 0.023, 0.021), 12, coat, coat, coat, 0.0, 2, 0.0)
	elif id.begins_with("ear"):
		var eb: Basis = _frame(Vector3(side * 0.42, 1.0, -0.12), Vector3(side * 0.15, 0.2, 1.0))
		var r: Array = [Vector4(-0.01, 0.0, 0.02, 0.016), Vector4(0.0, 0.0, 0.036, 0.019), Vector4(0.045, 0.0, 0.06, 0.02), Vector4(0.1, 0.003, 0.066, 0.019), Vector4(0.145, 0.002, 0.054, 0.016), Vector4(0.175, 0.0, 0.033, 0.012), Vector4(0.192, 0.0, 0.008, 0.006)]
		var rose: Color = Color(0.78, 0.38, 0.42)
		_blob(acc, Transform3D(eb, Vector3.ZERO), r, 16, coat, coat.lerp(belly, 0.25), rose, 0.25, 1, 0.16)
	elif id.begins_with("leg"):
		var lb: Basis = _frame(Vector3.DOWN, Vector3(0.0, 0.0, 1.0))
		var r: Array = []
		if id.begins_with("leg_f"):
			r = [Vector4(-0.03, 0.0, 0.04, 0.045), Vector4(0.0, 0.0, 0.052, 0.055), Vector4(0.05, 0.004, 0.042, 0.045), Vector4(0.09, 0.006, 0.026, 0.026), Vector4(0.125, 0.004, 0.019, 0.019), Vector4(0.15, 0.0, 0.017, 0.017), Vector4(0.162, 0.0, 0.004, 0.004)]
		else:
			r = [Vector4(-0.03, 0.0, 0.05, 0.06), Vector4(0.0, -0.01, 0.066, 0.07), Vector4(0.05, -0.016, 0.05, 0.055), Vector4(0.09, -0.01, 0.03, 0.03), Vector4(0.125, 0.0, 0.02, 0.02), Vector4(0.15, 0.0, 0.017, 0.017), Vector4(0.162, 0.0, 0.004, 0.004)]
		_blob(acc, Transform3D(lb, Vector3.ZERO), r, 10, coat, coat.lerp(belly, 0.5), coat, 9.0, 0, 0.0)
	elif id.begins_with("paw"):
		var rear: bool = id.begins_with("paw_r")
		var fl: float = 0.05 if rear else 0.032
		var fz: float = 0.0 if rear else 0.016
		var light: Color = coat.lerp(belly, 0.6)
		_blob(acc, _at(Vector3(0.0, 0.04, 0.0)), _ell(5, 0.022, 0.023, 0.022), 10, coat, light, coat, 9.0, 0, 0.0)
		_blob(acc, _at(Vector3(0.0, 0.014, fz)), _ell(6, fl, 0.021, 0.014), 10, light, pink, light, 9.0, 0, 0.0)
		for k in range(4):
			var tx: float = -0.0165 + 0.011 * float(k)
			var tz: float = fz + fl - 0.003 - absf(tx) * 0.35
			_blob(acc, _at(Vector3(tx, 0.007, tz)), _ell(4, 0.009, 0.0065, 0.0066), 7, light.lerp(pink, 0.4), pink, pink, 0.0, 0, 0.0)
	elif id.begins_with("tail"):
		var i: int = int(id.substr(4))
		var r0: float = 0.03 * (1.0 - float(i) / 6.5)
		var r1: float = 0.03 * (1.0 - float(i + 1) / 6.5)
		var tb: Basis = _frame(Vector3(0.0, 0.0, -1.0), Vector3.UP)
		var tc: Color = coat.lerp(Color(0.84, 0.62, 0.56), 0.25 + 0.12 * float(i))
		var r: Array = [Vector4(-0.012, 0.0, r0 * 0.92, r0 * 0.92), Vector4(0.0, 0.0, r0, r0), Vector4(0.055, 0.0, (r0 + r1) * 0.51, (r0 + r1) * 0.51), Vector4(0.106, 0.0, r1, r1), Vector4(0.118, 0.0, r1 * 0.55, r1 * 0.55)]
		if i == 5:
			r = [Vector4(-0.012, 0.0, r0 * 0.92, r0 * 0.92), Vector4(0.0, 0.0, r0, r0), Vector4(0.06, 0.0, r0 * 0.6, r0 * 0.6), Vector4(0.11, 0.0, 0.0015, 0.0015)]
		_blob(acc, Transform3D(tb, Vector3.ZERO), r, 9, tc, tc.lerp(belly, 0.35), tc, 9.0, 0, 0.0)
	var mesh: ArrayMesh = ArrayMesh.new()
	var arr: Array = []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = PackedVector3Array(acc[0])
	arr[Mesh.ARRAY_NORMAL] = PackedVector3Array(acc[1])
	arr[Mesh.ARRAY_COLOR] = PackedColorArray(acc[2])
	arr[Mesh.ARRAY_INDEX] = PackedInt32Array(acc[3])
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	_mesh_cache[key] = mesh
	return mesh


static func _blob(acc: Array, xf: Transform3D, rings: Array, segs: int, top: Color, under: Color, tip: Color, tipz: float, mode: int, cup: float) -> void:
	var nr: int = rings.size()
	var pts: Array = []
	var lz: Array = []
	var nrm: Array = []
	for r in range(nr):
		var q: Vector4 = rings[r]
		for s in range(segs):
			var ang: float = TAU * float(s) / float(segs)
			var wob: float = 1.0 + 0.03 * sin(ang * 3.0 + float(r) * 1.9)
			if mode == 0 and segs >= 10:
				wob += 0.028 * maxf(sin(ang * 7.0 + float(r) * 2.3), 0.0) * maxf(sin(float(r) * 1.7 + ang * 2.0), 0.0)
			var lx: float = cos(ang) * q.z * wob
			var ly: float = sin(ang) * q.w * wob + q.y
			if q.z > 0.0001:
				ly += cup * lx * lx / q.z
			pts.append(xf * Vector3(lx, ly, q.x))
			lz.append(q.x)
			nrm.append(Vector3.ZERO)
	var c0: int = pts.size()
	var q0: Vector4 = rings[0]
	var q1: Vector4 = rings[nr - 1]
	pts.append(xf * Vector3(0.0, q0.y + cup * q0.z * 0.4, q0.x - q0.z * 0.25))
	lz.append(q0.x)
	nrm.append(Vector3.ZERO)
	pts.append(xf * Vector3(0.0, q1.y + cup * q1.z * 0.4, q1.x + q1.z * 0.25))
	lz.append(q1.x)
	nrm.append(Vector3.ZERO)
	var tri: Array = []
	for r in range(nr - 1):
		for s in range(segs):
			var i0: int = r * segs + s
			var i1: int = r * segs + (s + 1) % segs
			var i2: int = (r + 1) * segs + (s + 1) % segs
			var i3: int = (r + 1) * segs + s
			_wind(tri, pts, nrm, i0, i2, i1)
			_wind(tri, pts, nrm, i0, i3, i2)
	var last: int = (nr - 1) * segs
	for s in range(segs):
		var sn: int = (s + 1) % segs
		_wind(tri, pts, nrm, c0, s, sn)
		_wind(tri, pts, nrm, c0 + 1, last + sn, last + s)
	var base: int = acc[0].size()
	var ax: Vector3 = xf.basis.y.normalized()
	if mode == 2:
		ax = xf.basis.z.normalized()
	for k in range(pts.size()):
		var nv: Vector3 = nrm[k]
		var n: Vector3 = Vector3.UP
		if nv.length_squared() > 0.0:
			n = nv.normalized()
		acc[0].append(pts[k])
		acc[1].append(n)
		acc[2].append(_shade(n, pts[k], lz[k], top, under, tip, tipz, mode, ax))
	for idx in tri:
		acc[3].append(base + int(idx))


static func _wind(tri: Array, pts: Array, nrm: Array, a: int, b: int, c: int) -> void:
	var pa: Vector3 = pts[a]
	var pb: Vector3 = pts[b]
	var pc: Vector3 = pts[c]
	var n: Vector3 = (pc - pa).cross(pb - pa)
	tri.append(a)
	tri.append(b)
	tri.append(c)
	nrm[a] = nrm[a] + n
	nrm[b] = nrm[b] + n
	nrm[c] = nrm[c] + n


static func _shade(n: Vector3, p: Vector3, z: float, top: Color, under: Color, tip: Color, tipz: float, mode: int, ax: Vector3) -> Color:
	if mode == 2:
		var hl: Vector3 = (ax + Vector3(0.0, 0.75, 0.25)).normalized()
		var hl2: Vector3 = (ax + Vector3(0.0, -0.45, 0.0)).normalized()
		var d: float = n.dot(ax)
		if n.dot(hl) > 0.94:
			return Color(1.0, 0.98, 0.94)
		if n.dot(hl2) > 0.985:
			return Color(0.8, 0.7, 0.55)
		if d > 0.83:
			return Color(0.04, 0.025, 0.02)
		if d > 0.55:
			return Color(0.8, 0.47, 0.1).lerp(Color(0.36, 0.17, 0.05), clampf((0.83 - d) * 3.6, 0.0, 1.0))
		return Color(0.1, 0.06, 0.04)
	var w: float = clampf((-n.y - 0.05) / 0.55, 0.0, 1.0)
	var col: Color = top.lerp(under, w)
	var dorsal: float = clampf((n.y - 0.5) * 2.0, 0.0, 1.0) * 0.35
	col = col.lerp(Color(top.r * 0.7, top.g * 0.66, top.b * 0.62), dorsal)
	if mode == 0:
		col = col.lerp(tip, clampf((z - tipz) / 0.02, 0.0, 1.0))
	elif mode == 1:
		col = col.lerp(tip, clampf((n.dot(ax) - tipz) * 3.0, 0.0, 1.0))
	var k: float = 0.92 + 0.05 * sin(p.x * 83.0 + p.z * 57.0 + p.y * 41.0) + 0.04 * sin(p.z * 31.0 + p.x * 19.0)
	var warm: float = 0.03 * sin(p.y * 47.0 + p.z * 23.0)
	return Color(minf(col.r * k + warm, 0.92), minf(col.g * k, 0.88), minf(col.b * k - warm * 0.5, 0.82), 1.0)


static func _strip(acc: Array, a: Vector3, b: Vector3, w: float, col: Color) -> void:
	var d: Vector3 = (b - a).normalized()
	var up: Vector3 = Vector3.UP - d * d.y
	up = up.normalized()
	var sx: Vector3 = d.cross(up).normalized()
	var mid: Vector3 = (a + b) * 0.5 + Vector3(0.0, 0.006, 0.0)
	for wv in [up, sx]:
		var e: Vector3 = wv
		var nn: Vector3 = d.cross(e).normalized()
		var p0: Vector3 = a - e * w
		var p1: Vector3 = a + e * w
		var p2: Vector3 = mid + e * w * 0.6
		var p3: Vector3 = mid - e * w * 0.6
		for sg in [1.0, -1.0]:
			var fn: Vector3 = nn * float(sg)
			_face(acc, p0, p1, p2, fn, col)
			_face(acc, p0, p2, p3, fn, col)
			_face(acc, p3, p2, b, fn, col)


static func _face(acc: Array, a: Vector3, b: Vector3, c: Vector3, fn: Vector3, col: Color) -> void:
	var base: int = acc[0].size()
	var pts: Array = [a, b, c]
	if (b - a).cross(c - a).dot(fn) > 0.0:
		pts = [a, c, b]
	for p in pts:
		acc[0].append(p)
		acc[1].append(fn)
		acc[2].append(col)
	acc[3].append(base)
	acc[3].append(base + 1)
	acc[3].append(base + 2)
