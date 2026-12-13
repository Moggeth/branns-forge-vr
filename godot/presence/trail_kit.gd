extends RefCounted
## Brann's Forge trail kit: stitched leather and aged brass wardrobe bound to the player rig.
## fit(body) builds batched vertex-colour meshes under Torso/Hips/UpperArm_*/Forearm_*.
## tick() only drives the damped belt charm (bounded spring, no allocation).

const LEATHER := Color(0.36, 0.2, 0.11); const DARK_LEATHER := Color(0.25, 0.14, 0.08)
const TAN := Color(0.6, 0.38, 0.2); const STITCH := Color(0.94, 0.84, 0.62)
const BRASS := Color(0.86, 0.66, 0.32); const OLD_BRASS := Color(0.5, 0.36, 0.16)

var _nodes: Array[Node] = []
var _mats: Array[StandardMaterial3D] = []
var _bv: Array = [[], []]; var _bn: Array = [[], []]; var _bc: Array = [[], []]
var _charm: Node3D = null
var _ang := Vector2.ZERO; var _vel := Vector2.ZERO
var _last_speed := 0.0; var _phase := 0.0

func fit(body: Node3D) -> void:
	for n in _nodes:
		if is_instance_valid(n): n.queue_free()
	_nodes.clear(); _charm = null; _ang = Vector2.ZERO; _vel = Vector2.ZERO; _begin()
	if body == null: return
	var torso := body.find_child("Torso", true, false) as Node3D
	var hips := body.find_child("Hips", true, false) as Node3D
	if torso: _build_harness(torso)
	if hips: _build_belt(hips)
	for side in ["L", "R"]:
		var sx: float = -1.0 if side == "L" else 1.0
		var ua := body.find_child("UpperArm_" + side, true, false) as Node3D
		var fa := body.find_child("Forearm_" + side, true, false) as Node3D
		if ua: _build_guard(ua, sx)
		if fa: _build_bracer(fa, sx)

func tick(delta: float, speed_mps: float, turn_radians_per_sec: float, crouch_0_to_1: float) -> void:
	var dt := clampf(delta, 0.0, 0.05)
	if _charm == null or not is_instance_valid(_charm) or dt <= 0.0: return
	if is_nan(speed_mps) or is_nan(turn_radians_per_sec) or is_nan(crouch_0_to_1): return
	var spd := clampf(speed_mps, -8.0, 8.0)
	var accel := clampf((spd - _last_speed) / dt, -30.0, 30.0); _last_speed = spd
	var stride := minf(absf(spd), 4.0)
	_phase = fmod(_phase + dt * (1.4 + stride * 1.8) * TAU, TAU)
	var tx := -accel * 0.02 - stride * 0.05 + clampf(crouch_0_to_1, 0.0, 1.0) * 0.45 + sin(_phase) * stride * 0.035
	var tz := -clampf(turn_radians_per_sec, -6.0, 6.0) * 0.12 + cos(_phase) * stride * 0.02
	var target := Vector2(clampf(tx, -0.9, 0.9), clampf(tz, -0.7, 0.7))
	_vel = (_vel + (55.0 * (target - _ang) - 4.75 * _vel) * dt).limit_length(12.0) # k 55, zeta ~0.32
	_ang = (_ang + _vel * dt).clamp(Vector2(-1.1, -0.9), Vector2(1.1, 0.9))
	_charm.rotation = Vector3(_ang.x, 0.0, _ang.y)

func _build_harness(t: Node3D) -> void:
	var c := Vector3(0.02, 0.2, 0.02)
	for sx in [1.0, -1.0]:
		var x: float = sx
		var pts: Array = [Vector3(0.07 * x + 0.02, -0.04, -0.18), Vector3(0.1 * x + 0.02, 0.2, -0.174),
			Vector3(0.115 * x + 0.02, 0.37, -0.152), Vector3(0.12 * x + 0.02, 0.488, 0.0),
			Vector3(0.115 * x + 0.02, 0.37, 0.212), Vector3(0.09 * x + 0.02, 0.06, 0.228)]
		_strap(pts, 0.042, 0.009, c, LEATHER, true)
		var a: Vector3 = pts[1]; var b: Vector3 = pts[2]
		_buckle(_frame(a, b, (a + b) * 0.5 - c, (a + b) * 0.5 + Vector3(0, 0, -0.012)), 0.05, 0.036)
	_strap([Vector3(-0.085, 0.2, -0.179), Vector3(0.125, 0.2, -0.179)], 0.034, 0.008, c, DARK_LEATHER, true)
	_strap([Vector3(-0.075, 0.26, 0.231), Vector3(0.115, 0.26, 0.231)], 0.034, 0.008, c, DARK_LEATHER, true)
	var face := Basis(Vector3(1, 0, 0), Vector3(0, 0, -1), Vector3(0, 1, 0))
	_band(1, Transform3D(face, Vector3(0.02, 0.2, -0.183)), Vector2(0.03, 0.03), Vector2(0.03, 0.03), 0.0, 0.009, 0.01, 0.0, TAU, 10, BRASS)
	_band(1, Transform3D(face, Vector3(0.02, 0.2, -0.183)), Vector2(0.016, 0.016), Vector2(0.006, 0.006), 0.0, 0.01, 0.01, 0.0, TAU, 8, OLD_BRASS)
	_box(1, Transform3D(Basis(Vector3(0, 0, 1), PI * 0.25), Vector3(0.02, 0.26, 0.238)), Vector3(0.04, 0.04, 0.008), OLD_BRASS)
	_commit(t, "TrailHarness", true)

func _build_belt(h: Node3D) -> void:
	var xf := Transform3D(Basis(), Vector3(0.02, 0.0, 0.02)); var r := Vector2(0.215, 0.198)
	_band(0, xf, r, r, -0.028, 0.028, 0.014, 0.0, TAU, 20, LEATHER)
	for i in 28:
		var a0 := TAU * float(i) / 28.0
		for y in [-0.02, 0.016]:
			_band(0, xf, r + Vector2(0.002, 0.002), r + Vector2(0.002, 0.002), y, y + 0.004, 0.003, a0, a0 + 0.11, 1, STITCH)
	var slung := Transform3D(Basis(Vector3(0, 0, 1), 0.12), Vector3(0.02, -0.06, 0.02))
	_band(0, slung, Vector2(0.229, 0.212), Vector2(0.229, 0.212), -0.015, 0.015, 0.01, 0.0, TAU, 20, TAN.darkened(0.15))
	var front := Basis(Vector3(1, 0, 0), Vector3(0, 0, -1), Vector3(0, 1, 0))
	_box(1, Transform3D(front, Vector3(0.02, 0.0, -0.183)), Vector3(0.058, 0.004, 0.066), OLD_BRASS)
	_buckle(Transform3D(front, Vector3(0.02, 0.0, -0.189)), 0.058, 0.066)
	_box(0, Transform3D(front, Vector3(0.085, -0.004, -0.184)), Vector3(0.07, 0.006, 0.036), TAN)
	_buckle(Transform3D(Basis(Vector3(0, 0, 1), 0.12) * front, Vector3(-0.07, -0.072, -0.198)), 0.04, 0.034)
	var a := PI * 0.76; var out := Vector3(cos(a), 0.0, sin(a)) # pouch rides back-right, clear of the hand
	var pb := Basis(Vector3.UP.cross(out), Vector3.UP, out)
	var base := Vector3(0.02 + cos(a) * 0.215, -0.045, 0.02 + sin(a) * 0.198)
	_box(0, Transform3D(pb, base + out * 0.02), Vector3(0.075, 0.08, 0.036), LEATHER)
	_box(0, Transform3D(pb, base + out * 0.04 + Vector3(0, 0.02, 0)), Vector3(0.08, 0.045, 0.006), TAN)
	_box(1, Transform3D(pb, base + out * 0.045 + Vector3(0, 0.006, 0)), Vector3(0.012, 0.012, 0.006), BRASS)
	_commit(h, "TrailBelt", true)
	var ca := -PI * 0.32
	_charm = Node3D.new(); _charm.name = "TrailCharm"
	_charm.position = Vector3(0.02 + cos(ca) * 0.225, -0.026, 0.02 + sin(ca) * 0.21)
	h.add_child(_charm); _nodes.append(_charm)
	_box(1, Transform3D(Basis(), Vector3(0, -0.004, 0)), Vector3(0.012, 0.012, 0.012), OLD_BRASS)
	_box(0, Transform3D(Basis(), Vector3(0, -0.032, 0)), Vector3(0.004, 0.05, 0.004), DARK_LEATHER)
	var disc := Basis(Vector3(1, 0, 0), Vector3(0, 0, -1), Vector3(0, 1, 0))
	_band(1, Transform3D(disc, Vector3(0, -0.074, 0.003)), Vector2(0.021, 0.021), Vector2(0.021, 0.021), 0.0, 0.006, 0.021, 0.0, TAU, 8, BRASS)
	_box(1, Transform3D(Basis(Vector3(0, 0, 1), PI * 0.25), Vector3(0, -0.074, -0.004)), Vector3(0.013, 0.013, 0.004), OLD_BRASS)
	_box(0, Transform3D(Basis(Vector3(0, 0, 1), 0.1), Vector3(0.002, -0.11, 0.0)), Vector3(0.01, 0.032, 0.006), TAN)
	_commit(_charm, "TrailCharmMesh", false)

func _build_guard(ua: Node3D, sx: float) -> void:
	var mid := 0.0 if sx > 0.0 else PI
	var xf := Transform3D(Basis(), Vector3(sx * 0.012, 0.0, 0.0))
	_band(0, xf, Vector2(0.104, 0.1), Vector2(0.04, 0.04), 0.03, 0.1, 0.01, mid - 1.45, mid + 1.45, 9, LEATHER)
	_band(1, xf, Vector2(0.109, 0.105), Vector2(0.106, 0.102), 0.026, 0.036, 0.008, mid - 1.45, mid + 1.45, 9, BRASS)
	for i in 3:
		var top := 0.045 - float(i) * 0.042; var r0 := 0.092 + float(i) * 0.006
		_band(0, xf, Vector2(r0 + 0.018, r0 + 0.014), Vector2(r0, r0 - 0.004), top - 0.055, top, 0.008, mid - 1.4 + 0.1 * i, mid + 1.4 - 0.1 * i, 8, TAN if i == 1 else LEATHER)
		for a in [mid - 0.9, mid, mid + 0.9]: # rivets
			_box(1, xf * Transform3D(Basis(Vector3.UP, -a), Vector3(cos(a) * (r0 + 0.014), top - 0.02, sin(a) * (r0 + 0.01))), Vector3(0.008, 0.01, 0.01), BRASS)
	_band(1, xf, Vector2(0.126, 0.122), Vector2(0.126, 0.122), -0.094, -0.086, 0.007, mid - 1.2, mid + 1.2, 8, OLD_BRASS)
	_commit(ua, "TrailPauldron", true)

func _build_bracer(fa: Node3D, sx: float) -> void:
	var y := Vector3(sx * 0.025, -0.245, -0.035).normalized()
	var x := Vector3(0, 0, 1).cross(y).normalized()
	var xf := Transform3D(Basis(x, y, x.cross(y)), Vector3.ZERO)
	var mid := 0.0 if sx > 0.0 else PI
	_band(0, xf, Vector2(0.09, 0.082), Vector2(0.07, 0.066), 0.055, 0.205, 0.012, 0.0, TAU, 12, LEATHER)
	_band(1, xf, Vector2(0.094, 0.086), Vector2(0.092, 0.084), 0.052, 0.062, 0.008, 0.0, TAU, 12, BRASS)
	_band(1, xf, Vector2(0.073, 0.069), Vector2(0.072, 0.068), 0.198, 0.208, 0.008, 0.0, TAU, 12, BRASS)
	_band(1, xf, Vector2(0.091, 0.083), Vector2(0.077, 0.072), 0.085, 0.175, 0.006, mid - 0.55, mid + 0.55, 5, BRASS)
	for i in 3:
		var yy := 0.1 + float(i) * 0.026; var rr := 0.092 - float(i) * 0.0045
		_band(1, xf, Vector2(rr, rr - 0.008), Vector2(rr, rr - 0.008), yy, yy + 0.004, 0.004, mid - 0.4 + 0.08 * i, mid + 0.4 - 0.08 * i, 4, OLD_BRASS)
	for i in 4:
		var yy := 0.08 + float(i) * 0.03; var rr := 0.089 - float(i) * 0.004
		var lace := mid + PI + (0.12 if i % 2 == 0 else -0.12) # criss-cross lacing on the inner forearm
		_band(0, xf, Vector2(rr, rr - 0.008), Vector2(rr, rr - 0.008), yy, yy + 0.005, 0.004, lace - 0.18, lace + 0.18, 2, STITCH)
	_commit(fa, "TrailBracer", true)

func _frame(a: Vector3, b: Vector3, out: Vector3, origin: Vector3) -> Transform3D:
	var z := (b - a).normalized()
	var x := out.cross(z).normalized()
	return Transform3D(Basis(x, z.cross(x), z), origin)

func _strap(pts: Array, w: float, t: float, center: Vector3, col: Color, stitched: bool) -> void:
	for i in pts.size() - 1:
		var a: Vector3 = pts[i]; var b: Vector3 = pts[i + 1]
		var sl := a.distance_to(b)
		var f := _frame(a, b, (a + b) * 0.5 - center, (a + b) * 0.5)
		f.origin += f.basis.y * t * 0.5
		_box(0, f, Vector3(w, t, sl + w * 0.3), col)
		if stitched:
			var n := maxi(1, int(sl / 0.034))
			for j in n:
				var zz := -sl * 0.5 + (float(j) + 0.5) * sl / float(n)
				for e in [-1.0, 1.0]:
					_box(0, f * Transform3D(Basis(), Vector3(e * (w * 0.5 - 0.006), t * 0.5, zz)), Vector3(0.003, 0.002, 0.014), STITCH)

func _buckle(xf: Transform3D, w: float, l: float) -> void:
	for e in [-0.5, 0.5]: # frame bars, then tongue
		_box(1, xf * Transform3D(Basis(), Vector3(0, 0, l * e)), Vector3(w, 0.007, 0.007), BRASS)
		_box(1, xf * Transform3D(Basis(), Vector3(w * e, 0, 0)), Vector3(0.007, 0.007, l), OLD_BRASS)
	_box(1, xf * Transform3D(Basis(), Vector3(0, 0.003, 0)), Vector3(0.004, 0.004, l), BRASS)

func _box(s: int, xf: Transform3D, size: Vector3, col: Color) -> void:
	var h := size * 0.5
	for ax in 3:
		for sg in [-1.0, 1.0]:
			var n := Vector3.ZERO; n[ax] = sg
			var u := Vector3.ZERO; u[(ax + 1) % 3] = h[(ax + 1) % 3]
			var w := Vector3.ZERO; w[(ax + 2) % 3] = h[(ax + 2) % 3]
			var c := n * h[ax]
			var shade := col.darkened(0.2) if n.y < -0.5 else col
			_quad(s, xf * (c - u - w), xf * (c + u - w), xf * (c + u + w), xf * (c - u + w), xf.basis * n, shade)

func _band(s: int, xf: Transform3D, r0: Vector2, r1: Vector2, y0: float, y1: float, th: float, a0: float, a1: float, seg: int, col: Color) -> void:
	var full := absf(a1 - a0) >= TAU - 0.001
	var slope := ((r0.x + r0.y) - (r1.x + r1.y)) * 0.5 / maxf(y1 - y0, 0.001)
	for i in seg:
		var ta := lerpf(a0, a1, float(i) / seg); var tb := lerpf(a0, a1, float(i + 1) / seg)
		var o: Array[Vector3] = [xf * _rp(r0, ta, y0, 0.0), xf * _rp(r0, tb, y0, 0.0), xf * _rp(r1, tb, y1, 0.0), xf * _rp(r1, ta, y1, 0.0)]
		var n: Array[Vector3] = [xf * _rp(r0, ta, y0, th), xf * _rp(r0, tb, y0, th), xf * _rp(r1, tb, y1, th), xf * _rp(r1, ta, y1, th)]
		var radial := xf.basis * Vector3(cos((ta + tb) * 0.5), slope, sin((ta + tb) * 0.5))
		_quad(s, o[0], o[1], o[2], o[3], radial, col)
		_quad(s, n[0], n[1], n[2], n[3], -radial, col.darkened(0.3))
		_quad(s, o[3], o[2], n[2], n[3], xf.basis * Vector3.UP, col.lightened(0.06))
		_quad(s, o[0], o[1], n[1], n[0], xf.basis * Vector3.DOWN, col.darkened(0.2))
		if not full and i == 0: _quad(s, o[0], o[3], n[3], n[0], xf.basis * Vector3(sin(ta), 0, -cos(ta)), col.darkened(0.1))
		if not full and i == seg - 1: _quad(s, o[1], o[2], n[2], n[1], xf.basis * Vector3(-sin(tb), 0, cos(tb)), col.darkened(0.1))

func _rp(r: Vector2, a: float, y: float, inset: float) -> Vector3:
	return Vector3(cos(a) * (r.x - inset), y, sin(a) * (r.y - inset))

func _quad(s: int, a: Vector3, b: Vector3, c: Vector3, d: Vector3, n: Vector3, col: Color) -> void:
	_tri(s, a, b, c, n, col); _tri(s, a, c, d, n, col)

func _tri(s: int, a: Vector3, b: Vector3, c: Vector3, n: Vector3, col: Color) -> void:
	var nn := n.normalized()
	var p1 := b; var p2 := c
	if (b - a).cross(c - a).dot(nn) > 0.0: # Godot front faces are clockwise seen from outside
		p1 = c; p2 = b
	var v: Array = _bv[s]; v.append_array([a, p1, p2])
	var nr: Array = _bn[s]; nr.append_array([nn, nn, nn])
	var cr: Array = _bc[s]; cr.append_array([col, col, col])

func _begin() -> void:
	_bv = [[], []]; _bn = [[], []]; _bc = [[], []]

func _material(i: int) -> StandardMaterial3D:
	if _mats.is_empty(): # two shared materials for the life of the kit: leather, aged brass
		for k in 2:
			var m := StandardMaterial3D.new(); m.vertex_color_use_as_albedo = true
			m.vertex_color_is_srgb = true
			m.roughness = 0.82 if k == 0 else 0.36; m.metallic = 0.0 if k == 0 else 0.7
			_mats.append(m)
	return _mats[i]

func _commit(parent: Node3D, node_name: String, track: bool) -> void:
	var mesh := ArrayMesh.new()
	for s in 2:
		var v: Array = _bv[s]
		if v.is_empty(): continue
		var arr := []; arr.resize(Mesh.ARRAY_MAX)
		arr[Mesh.ARRAY_VERTEX] = PackedVector3Array(v)
		arr[Mesh.ARRAY_NORMAL] = PackedVector3Array(_bn[s]); arr[Mesh.ARRAY_COLOR] = PackedColorArray(_bc[s])
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
		mesh.surface_set_material(mesh.get_surface_count() - 1, _material(s))
	_begin()
	var mi := MeshInstance3D.new(); mi.name = node_name; mi.mesh = mesh
	parent.add_child(mi)
	if track: _nodes.append(mi)
