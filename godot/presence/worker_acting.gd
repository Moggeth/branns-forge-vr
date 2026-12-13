extends RefCounted
## Brann's Forge: Worker acting and identity layer.
## Applied every frame AFTER the engineer samples the clean clip pose and solves legs.
## Touches only spine, head and arm bones. Never root, hips, thighs or shins.
## GLB faces +Z in model space (boot toes and axe blade are at +Z). The game's -Z walk is a 180 degree parent yaw.

const FACE := Vector3(0.0, 0.0, 1.0)
const CHOP_ANTIC := 0.30   # wind-up peak (spine furthest back, t=0.458 s of 1.542 s)
const CHOP_CONTACT := 0.42  # blade contact (arm decelerates, t~0.65 s)
const CHOP_FOLLOW := 0.46   # spine forward peak (t=0.708 s)
const HEAD_YAW_MAX := 1.05
const HEAD_PITCH_MAX := 0.5

static var _mat: StandardMaterial3D

var _model: Node3D
var _skel: Skeleton3D
var _index: int = 0
var _ok: bool = false
var _b_spine: int = -1
var _b_head: int = -1
var _b_ua_l: int = -1
var _b_ua_r: int = -1
var _b_fa_l: int = -1
var _b_fa_r: int = -1
var _b_h_r: int = -1
var _acted: Array[int] = []
var _base: Array[Quaternion] = []
var _written: Array[Quaternion] = []

# Personality (fixed after fit).
var _bounce: float = 1.0
var _sway: float = 1.0
var _lean: float = 0.0
var _tilt: float = 0.0
var _gusto: float = 1.0
var _glance_rate: float = 0.2
var _gestures: Array[int] = []

# Bounded acting state.
var _time: float = 0.0
var _w_idle: float = 1.0
var _w_walk: float = 0.0
var _w_chop: float = 0.0
var _w_carry: float = 0.0
var _lift: float = 0.0
var _prev_mode: String = "idle"
var _yaw: float = 0.0
var _pitch: float = 0.0
var _glance_t: float = 0.0
var _glance_left: float = 0.0
var _glance_dir: Vector2 = Vector2.ZERO
var _gesture_t: float = 0.0
var _gesture_len: float = 0.0
var _gesture_id: int = 0
var _gesture_cursor: int = 0
var _gesture_wait: float = 3.0

# Secondary motion: dangling parts on springs.
var _dangles: Array[Node3D] = []
var _d_prev: PackedVector3Array = PackedVector3Array()
var _d_ang: PackedVector2Array = PackedVector2Array()
var _d_vel: PackedVector2Array = PackedVector2Array()
var _d_stiff: PackedFloat32Array = PackedFloat32Array()

func fit(model: Node3D, skel: Skeleton3D, index: int) -> void:
	_model = model
	_skel = skel
	_index = maxi(0, index)
	if _model == null or _skel == null:
		return
	_b_spine = _skel.find_bone("spine")
	_b_head = _skel.find_bone("head")
	_b_ua_l = _skel.find_bone("upperarm.L")
	_b_ua_r = _skel.find_bone("upperarm.R")
	_b_fa_l = _skel.find_bone("forearm.L")
	_b_fa_r = _skel.find_bone("forearm.R")
	_b_h_r = _skel.find_bone("hand.R")
	if _b_spine < 0 or _b_head < 0:
		return
	_acted = []
	for b in [_b_spine, _b_head, _b_ua_l, _b_ua_r, _b_fa_l, _b_fa_r, _b_h_r]:
		_acted.append(int(b))
	_base.resize(_acted.size())
	_written.resize(_acted.size())
	for i in _acted.size():
		_written[i] = Quaternion(0.0, 0.0, 0.0, 0.0)
		if _acted[i] >= 0:
			_base[i] = _skel.get_bone_pose_rotation(_acted[i])
	_setup_personality()
	_build_wardrobe()
	_ok = true

func act(dt: float, mode: String, speed: float, phase: float, gaze: Vector3) -> void:
	if not _ok or not is_instance_valid(_skel):
		return
	dt = clampf(dt, 0.0, 0.1)
	_time = fmod(_time + dt, 3600.0)
	phase = fposmod(phase, 1.0)
	_read_base()
	if mode == "carry" and _prev_mode != "carry":
		_lift = 1.0
	_prev_mode = mode
	_lift = maxf(0.0, _lift - dt * 1.4)
	var k: float = 1.0 - exp(-dt * 7.0)
	_w_idle = lerpf(_w_idle, 1.0 if mode == "idle" else 0.0, k)
	_w_walk = lerpf(_w_walk, 1.0 if mode == "walk" or mode == "carry" else 0.0, k)
	_w_chop = lerpf(_w_chop, 1.0 if mode == "chop" else 0.0, 1.0 - exp(-dt * 12.0))
	_w_carry = lerpf(_w_carry, 1.0 if mode == "carry" else 0.0, k)

	var spine := Vector3.ZERO  # x pitch(+fwd), y twist, z side lean
	var head := Vector3.ZERO
	var ua_l := Vector3.ZERO
	var ua_r := Vector3.ZERO
	var fa_l := Vector3.ZERO
	var fa_r := Vector3.ZERO
	var hand_r := Vector3.ZERO

	# Breath, always on, stronger under load.
	var breath: float = sin(_time * (1.7 + 0.6 * _w_carry) + float(_index))
	spine.x += breath * (0.012 + 0.02 * _w_carry)
	head.x -= breath * 0.008

	# Walk personality: bob, sway, lean, head counter.
	if _w_walk > 0.001:
		var g: float = phase * TAU * 2.0
		var sp: float = clampf(speed / 2.1, 0.0, 1.4)
		spine.x += _w_walk * (0.05 + _lean + 0.04 * sp) * (1.0 - 0.5 * _w_carry)
		spine.z += _w_walk * sin(phase * TAU) * 0.035 * _sway
		spine.y += _w_walk * sin(phase * TAU) * 0.06 * _sway * (1.0 - _w_carry)
		spine.x += _w_walk * sin(g) * 0.018 * _bounce
		head.z -= _w_walk * sin(phase * TAU) * 0.03 * _sway
		head.x -= _w_walk * (0.04 + _lean) * 0.6
		head.z += _w_walk * _tilt

	# Carry: right hand steadies the shoulder log, body counterbalances, strain heaves.
	if _w_carry > 0.001:
		var c: float = _w_carry
		var heave: float = absf(sin(phase * TAU * 2.0))
		spine.x += c * (0.1 + 0.03 * heave)
		spine.z += c * 0.09
		head.z += c * 0.12
		head.x += c * 0.06
		ua_r += c * Vector3(-0.35, 0.0, -2.35)
		fa_r += c * Vector3(-1.9, 0.0, 0.0)
		hand_r += c * Vector3(0.0, 0.0, 0.35)
		ua_l += c * Vector3(0.0, 0.0, 0.16 + 0.04 * sin(phase * TAU))
		# Lift: dip and heave as the log comes up.
		var l: float = _lift
		var hump: float = sin(clampf(1.0 - l, 0.0, 1.0) * PI)
		spine.x += l * l * 0.35 - hump * 0.08
		head.x -= hump * 0.1

	# Chop: anticipation, contact snap, recoil shudder, exhale.
	if _w_chop > 0.001:
		var w: float = _w_chop * _gusto
		var antic: float = _bell(phase, CHOP_ANTIC, 0.09)
		var snap: float = _bell(phase, CHOP_CONTACT + 0.02, 0.035)
		var rec_t: float = phase - CHOP_CONTACT
		var recoil: float = 0.0
		if rec_t > 0.0 and rec_t < 0.22:
			recoil = sin(rec_t * 95.0) * exp(-rec_t * 22.0)
		var exhale: float = _bell(phase, 0.72, 0.12)
		spine.x += w * (-0.08 * antic + 0.07 * snap + 0.03 * recoil - 0.025 * exhale)
		spine.y += w * (0.1 * antic - 0.05 * snap)
		head.x += w * (-0.12 * antic + 0.1 * snap + 0.05 * recoil + 0.04)
		ua_r += w * Vector3(0.06 * recoil, 0.0, 0.0)
		ua_l += w * Vector3(0.05 * recoil, 0.0, 0.0)

	# Idle gestures, distinct per worker.
	if _w_idle > 0.001:
		_update_gesture(dt)
		if _gesture_len > 0.0:
			var e: float = sin(clampf(_gesture_t / _gesture_len, 0.0, 1.0) * PI)
			e = e * e * (3.0 - 2.0 * e) * _w_idle
			var wig: float = sin(_time * 9.0)
			match _gesture_id:
				0: # stroke beard
					ua_r += e * Vector3(-0.9, 0.0, 0.25)
					fa_r += e * Vector3(-1.7 - 0.12 * wig, 0.0, 0.0)
					head.x += e * 0.12
				1: # back stretch
					spine.x -= e * 0.22
					head.x -= e * 0.25
					ua_l += e * Vector3(0.0, 0.0, 0.5)
					ua_r += e * Vector3(0.0, 0.0, -0.5)
				2: # shoulder roll
					spine.y += e * sin(_time * 4.0) * 0.1
					spine.z += e * cos(_time * 4.0) * 0.05
				3: # wipe brow
					ua_l += e * Vector3(-1.2, 0.0, -0.3)
					fa_l += e * Vector3(-1.9, 0.0, 0.0)
					head.x -= e * 0.08
					head.y += e * wig * 0.05
				4: # hands on hips, satisfied nod
					ua_l += e * Vector3(0.0, 0.0, 0.55)
					ua_r += e * Vector3(0.0, 0.0, -0.55)
					fa_l += e * Vector3(-1.1, 0.0, 0.0)
					fa_r += e * Vector3(-1.1, 0.0, 0.0)
					head.x += e * sin(_time * 5.0) * 0.08
		head.z += _w_idle * _tilt

	# Gaze: track camera, glance away, focus on the job when chopping.
	var want := _gaze_angles(gaze)
	_glance_t -= dt
	if _glance_t <= 0.0:
		_glance_t = 2.5 + fposmod(float(_index) * 1.37 + _time * 0.61, 4.0) / maxf(0.2, _glance_rate * 3.0)
		_glance_left = 0.6 + 0.4 * fposmod(_time * 0.37, 1.0)
		_glance_dir = Vector2(0.9 if fposmod(_time * 1.3, 2.0) > 1.0 else -0.9, -0.15)
	if _glance_left > 0.0:
		_glance_left -= dt
		want = _glance_dir
	var focus: float = clampf(_w_chop + 0.6 * _w_carry, 0.0, 1.0)
	want = want.lerp(Vector2(0.0, -0.35 if _w_chop > 0.5 else -0.05), focus)
	if _w_chop > 0.5 and phase > 0.62 and phase < 0.8:
		want = want.lerp(_gaze_angles(gaze), 0.55)  # brief look-up after the blow
	var hk: float = 1.0 - exp(-dt * 6.0)
	_yaw = lerpf(_yaw, clampf(want.x, -HEAD_YAW_MAX, HEAD_YAW_MAX), hk)
	_pitch = lerpf(_pitch, clampf(want.y, -HEAD_PITCH_MAX, HEAD_PITCH_MAX), hk)
	spine.y += _yaw * 0.25
	head.y += _yaw * 0.75
	head.x -= _pitch

	_apply(0, spine, 1.0)
	_apply(1, head, 1.0)
	_apply(2, ua_l, 1.0)
	_apply(3, ua_r, -1.0)
	_apply(4, fa_l, 1.0)
	_apply(5, fa_r, 1.0)
	_apply(6, hand_r, 1.0)
	_update_dangles(dt)

## Recommended CarryLog transform, local to socket_carry_shoulder (spine child, y 0.32, z -0.05).
func carry_log_transform() -> Transform3D:
	var b := Basis(Vector3.RIGHT, PI * 0.5)       # log_y long axis -> model forward/back
	b = Basis(Vector3.UP, -0.14) * Basis(Vector3.RIGHT, -0.2) * b  # front end down, toe out
	return Transform3D(b, Vector3(-0.16, 0.08, -0.06))

func identity_name() -> String:
	return ["Pip", "Bramble", "Hollis", "Marigold", "Tamsin", "Oswin"][_index % 6]

# ---------------------------------------------------------------- internals

func _read_base() -> void:
	for i in _acted.size():
		var b: int = _acted[i]
		if b < 0:
			continue
		var q: Quaternion = _skel.get_bone_pose_rotation(b)
		# If the clip was not re-applied this frame, keep the stored clean pose (no accumulation).
		if not q.is_equal_approx(_written[i]):
			_base[i] = q

func _apply(slot: int, e: Vector3, side: float) -> void:
	var b: int = _acted[slot]
	if b < 0:
		return
	var off := Quaternion(Vector3.UP, e.y * side) * Quaternion(Vector3.RIGHT, e.x) * Quaternion(Vector3.BACK, e.z)
	var q: Quaternion = (off * _base[slot]).normalized()
	_skel.set_bone_pose_rotation(b, q)
	_written[slot] = q

func _bell(x: float, c: float, w: float) -> float:
	var d: float = (x - c) / w
	return exp(-d * d)

func _gaze_angles(gaze: Vector3) -> Vector2:
	var t: Vector3 = gaze - Vector3(0.0, 1.4, 0.0)
	var flat: float = Vector2(t.x, t.z).length()
	if flat < 0.05 and absf(t.y) < 0.05:
		return Vector2.ZERO
	var yaw: float = atan2(t.x, t.z)
	if absf(yaw) > 2.2:
		return Vector2(0.0, 0.0)  # camera behind: relax forward instead of snapping
	return Vector2(yaw, atan2(t.y, maxf(flat, 0.05)))

func _update_gesture(dt: float) -> void:
	if _gesture_len > 0.0:
		_gesture_t += dt
		if _gesture_t >= _gesture_len:
			_gesture_len = 0.0
			_gesture_wait = 2.5 + fposmod(float(_index) * 0.71 + _time * 0.43, 3.5)
		return
	_gesture_wait -= dt
	if _gesture_wait <= 0.0:
		_gesture_id = _gestures[_gesture_cursor % _gestures.size()]
		_gesture_cursor = (_gesture_cursor + 1) % 64
		_gesture_t = 0.0
		_gesture_len = 1.6 + 0.3 * float(_gesture_id)

func _setup_personality() -> void:
	var v: int = _index % 6
	var r: float = fposmod(float(_index) * 0.618034, 1.0)
	_bounce = [1.3, 0.8, 1.0, 1.5, 0.9, 0.7][v] + r * 0.2
	_sway = [1.0, 1.4, 0.7, 1.2, 0.9, 1.1][v]
	_lean = [0.0, 0.03, -0.02, 0.01, 0.0, 0.05][v]
	_tilt = [0.04, -0.03, 0.0, 0.06, -0.05, 0.02][v]
	_gusto = [1.0, 1.2, 0.9, 1.1, 1.0, 1.3][v]
	_glance_rate = [0.3, 0.15, 0.25, 0.4, 0.2, 0.1][v]
	var sets: Array = [[0, 2, 4], [1, 0, 2], [3, 4, 1], [2, 3, 0], [4, 1, 3], [0, 1, 4]]
	_gestures = []
	for g in sets[v]:
		_gestures.append(int(g))
	_gesture_wait = 1.5 + r * 3.0

# ---------------------------------------------------------------- wardrobe

func _material() -> StandardMaterial3D:
	if _mat == null:
		_mat = StandardMaterial3D.new()
		_mat.vertex_color_use_as_albedo = true
		_mat.roughness = 0.82
		_mat.albedo_color = Color(1, 1, 1)
	return _mat

func _attach(bone: String, node_name: String) -> Node3D:
	var att := BoneAttachment3D.new()
	att.name = node_name
	att.bone_name = bone
	_skel.add_child(att)
	return att

func _mesh_node(parent: Node3D, mb: MeshBuf, node_name: String) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.name = node_name
	var arrays: Array = []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = mb.v
	arrays[Mesh.ARRAY_NORMAL] = mb.n
	arrays[Mesh.ARRAY_COLOR] = mb.c
	var mesh := ArrayMesh.new()
	if mb.v.size() > 0:
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		mesh.surface_set_material(0, _material())
	mi.mesh = mesh
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi)
	return mi

class MeshBuf extends RefCounted:
	var v: PackedVector3Array = PackedVector3Array()
	var n: PackedVector3Array = PackedVector3Array()
	var c: PackedColorArray = PackedColorArray()

func _mb() -> MeshBuf:
	return MeshBuf.new()

func _tri(mb: MeshBuf, a: Vector3, b: Vector3, c: Vector3, col: Color, center: Vector3) -> void:
	var n: Vector3 = (b - a).cross(c - a)
	if n.length_squared() < 1e-12:
		return
	n = n.normalized()
	# Godot front faces are clockwise from outside: (a, b, c) with outward normal (b-a)x(c-a) is CCW, so emit a, c, b.
	if n.dot((a + b + c) / 3.0 - center) < 0.0:
		n = -n
		var t: Vector3 = b
		b = c
		c = t
	mb.v.append(a); mb.v.append(c); mb.v.append(b)
	for i in 3:
		mb.n.append(n)
		mb.c.append(col)

func _prism(mb: MeshBuf, p0: Vector3, p1: Vector3, r0: float, r1: float, sides: int, col: Color, flat: float = 1.0) -> void:
	var axis: Vector3 = p1 - p0
	if axis.length_squared() < 1e-10:
		return
	var up: Vector3 = axis.normalized()
	var side: Vector3 = up.cross(Vector3.FORWARD if absf(up.z) < 0.9 else Vector3.RIGHT).normalized()
	var fwd: Vector3 = side.cross(up).normalized()
	var center: Vector3 = (p0 + p1) * 0.5
	var ring0: Array[Vector3] = []
	var ring1: Array[Vector3] = []
	for i in sides:
		var a: float = TAU * float(i) / float(sides)
		var d: Vector3 = side * cos(a) + fwd * sin(a) * flat
		ring0.append(p0 + d * r0)
		ring1.append(p1 + d * r1)
	var shade: Color = col.darkened(0.12)
	for i in sides:
		var j: int = (i + 1) % sides
		_tri(mb, ring0[i], ring0[j], ring1[j], col if i % 2 == 0 else shade, center)
		_tri(mb, ring0[i], ring1[j], ring1[i], col if i % 2 == 0 else shade, center)
		if r0 > 0.0005:
			_tri(mb, p0, ring0[i], ring0[j], shade, center)
		if r1 > 0.0005:
			_tri(mb, p1, ring1[j], ring1[i], col.lightened(0.06), center)

func _diamond(mb: MeshBuf, tip0: Vector3, tip1: Vector3, width: float, thick: float, side_hint: Vector3, col: Color) -> void:
	var axis: Vector3 = tip1 - tip0
	var w: Vector3 = side_hint.slide(axis.normalized()).normalized() * width
	var n: Vector3 = axis.normalized().cross(w).normalized() * thick
	var mid: Vector3 = tip0 + axis * 0.42
	var pts: Array[Vector3] = [mid + w, mid + n, mid - w, mid - n]
	var center: Vector3 = tip0 + axis * 0.45
	var dark: Color = col.darkened(0.15)
	for i in 4:
		var j: int = (i + 1) % 4
		_tri(mb, tip0, pts[i], pts[j], dark if i >= 2 else col, center)
		_tri(mb, tip1, pts[j], pts[i], dark if i >= 2 else col, center)

func _add_dangle(parent: Node3D, pos: Vector3, mb: MeshBuf, stiff: float, node_name: String) -> void:
	var pivot := Node3D.new()
	pivot.name = node_name
	pivot.position = pos
	parent.add_child(pivot)
	_mesh_node(pivot, mb, "Mesh")
	_dangles.append(pivot)
	_d_prev.append(Vector3.ZERO)
	_d_ang.append(Vector2.ZERO)
	_d_vel.append(Vector2.ZERO)
	_d_stiff.append(stiff)

func _update_dangles(dt: float) -> void:
	if dt <= 0.0:
		return
	for i in _dangles.size():
		var p: Node3D = _dangles[i]
		if not is_instance_valid(p) or not p.is_inside_tree():
			continue
		var gp: Vector3 = p.global_position
		var prev: Vector3 = _d_prev[i]
		_d_prev[i] = gp
		if prev == Vector3.ZERO:
			continue
		var vel_w: Vector3 = (gp - prev) / dt
		var local_v: Vector3 = p.get_parent_node_3d().global_basis.inverse() * vel_w
		var push := Vector2(local_v.z, -local_v.x).limit_length(3.0)
		var k: float = _d_stiff[i]
		var a: Vector2 = _d_ang[i]
		var v: Vector2 = _d_vel[i]
		var target: Vector2 = push * 0.12
		v += ((target - a) * k - v * 2.0 * sqrt(k) * 0.35) * dt
		a = (a + v * dt).limit_length(0.6)
		_d_ang[i] = a
		_d_vel[i] = v.limit_length(8.0)
		p.rotation = Vector3(a.x, 0.0, a.y)

func _build_wardrobe() -> void:
	var v: int = _index % 6
	var tint: int = int(float(_index) / 6.0) % 3
	var head_att := _attach("head", "ActingHeadWear")
	var chest_att := _attach("spine", "ActingChestWear")
	var head_mb := _mb()
	var chest_mb := _mb()
	var reds: Array[Color] = [Color(0.78, 0.2, 0.16), Color(0.86, 0.45, 0.12), Color(0.55, 0.22, 0.4)]
	var greens: Array[Color] = [Color(0.3, 0.55, 0.22), Color(0.2, 0.45, 0.4), Color(0.55, 0.6, 0.2)]
	var brass := Color(0.86, 0.66, 0.26)
	var leather := Color(0.42, 0.24, 0.12)
	# Cap band height, head-bone space (head bone at ~1.26 m, cap crown ~1.53 m).
	var band_y: float = 0.19
	match v:
		0: # Pip: red neckerchief knot + oak sprig in cap band
			_prism(chest_mb, Vector3(0, 0.27, 0.0), Vector3(0, 0.31, 0.0), 0.13, 0.12, 8, reds[tint], 0.95)
			_diamond(chest_mb, Vector3(0.0, 0.3, 0.12), Vector3(0.0, 0.18, 0.16), 0.05, 0.015, Vector3.RIGHT, reds[tint].darkened(0.08))
			var sprig := _mb()
			_prism(sprig, Vector3.ZERO, Vector3(0.0, 0.1, -0.02), 0.006, 0.004, 4, Color(0.4, 0.27, 0.12))
			_diamond(sprig, Vector3(0.0, 0.06, -0.01), Vector3(0.05, 0.13, -0.02), 0.022, 0.005, Vector3.BACK, greens[tint])
			_diamond(sprig, Vector3(0.0, 0.08, -0.015), Vector3(-0.03, 0.15, -0.03), 0.02, 0.005, Vector3.BACK, greens[tint].lightened(0.1))
			_prism(sprig, Vector3(0.012, 0.03, 0.0), Vector3(0.012, 0.055, 0.0), 0.014, 0.012, 6, Color(0.6, 0.38, 0.14))
			_add_dangle(head_att, Vector3(0.13, band_y, -0.05), sprig, 60.0, "Sprig")
		1: # Bramble: knit scarf with swinging tail + brass beard bead
			_prism(chest_mb, Vector3(0, 0.25, 0.0), Vector3(0, 0.33, 0.0), 0.14, 0.125, 8, greens[tint], 0.95)
			var tail := _mb()
			_prism(tail, Vector3.ZERO, Vector3(0.0, -0.2, 0.02), 0.035, 0.03, 4, greens[tint], 0.35)
			_prism(tail, Vector3(0.0, -0.2, 0.02), Vector3(0.0, -0.225, 0.022), 0.034, 0.034, 4, Color(0.95, 0.88, 0.7), 0.35)
			_add_dangle(chest_att, Vector3(0.07, 0.29, 0.12), tail, 30.0, "ScarfTail")
			var bead := _mb()
			_prism(bead, Vector3(0, 0.0, 0), Vector3(0, -0.035, 0.0), 0.018, 0.018, 6, brass)
			_add_dangle(head_att, Vector3(0.0, 0.0, 0.17), bead, 80.0, "BeardBead")
		2: # Hollis: tall blue feather + leather pouch on strap
			var feather := _mb()
			_prism(feather, Vector3.ZERO, Vector3(0.02, 0.24, -0.06), 0.005, 0.002, 4, Color(0.92, 0.9, 0.82))
			_diamond(feather, Vector3(0.0, 0.05, -0.01), Vector3(0.02, 0.26, -0.065), 0.03, 0.006, Vector3.BACK, Color(0.22, 0.42, 0.78))
			_diamond(feather, Vector3(0.012, 0.16, -0.04), Vector3(0.022, 0.24, -0.06), 0.022, 0.007, Vector3.BACK, Color(0.95, 0.95, 0.9))
			_add_dangle(head_att, Vector3(-0.13, band_y, -0.04), feather, 45.0, "Feather")
			_prism(chest_mb, Vector3(-0.15, 0.32, 0.03), Vector3(0.17, -0.05, 0.11), 0.016, 0.016, 4, leather, 0.4)
			_prism(chest_mb, Vector3(0.17, -0.02, 0.1), Vector3(0.17, -0.13, 0.12), 0.06, 0.055, 6, leather.lightened(0.1), 0.55)
			_prism(chest_mb, Vector3(0.17, -0.02, 0.15), Vector3(0.17, -0.04, 0.155), 0.012, 0.012, 6, brass)
		3: # Marigold: orange flower in cap + apple badge
			var flower := _mb()
			_prism(flower, Vector3.ZERO, Vector3(0.0, 0.06, 0.0), 0.005, 0.004, 4, greens[tint].darkened(0.2))
			for i in 5:
				var a: float = TAU * float(i) / 5.0
				_diamond(flower, Vector3(0.0, 0.065, 0.0), Vector3(cos(a) * 0.04, 0.07, sin(a) * 0.04), 0.015, 0.004, Vector3.UP.cross(Vector3(cos(a), 0, sin(a))), Color(0.98, 0.62, 0.12))
			_prism(flower, Vector3(0, 0.06, 0), Vector3(0, 0.075, 0), 0.012, 0.01, 6, Color(0.55, 0.3, 0.1))
			_add_dangle(head_att, Vector3(0.12, band_y, 0.07), flower, 70.0, "Flower")
			_prism(chest_mb, Vector3(-0.08, 0.2, 0.135), Vector3(-0.08, 0.2, 0.155), 0.035, 0.035, 8, reds[0])
			_diamond(chest_mb, Vector3(-0.08, 0.235, 0.15), Vector3(-0.055, 0.255, 0.15), 0.01, 0.004, Vector3.UP, greens[0])
		4: # Tamsin: woven straw cap band + carpenter's pencil behind the ear
			_prism(head_mb, Vector3(0, band_y - 0.015, 0), Vector3(0, band_y + 0.02, 0), 0.172, 0.168, 10, Color(0.9, 0.76, 0.42))
			_prism(head_mb, Vector3(0, band_y - 0.002, 0), Vector3(0, band_y + 0.006, 0), 0.175, 0.175, 10, reds[tint])
			_prism(head_mb, Vector3(-0.15, 0.1, -0.06), Vector3(-0.17, 0.2, 0.05), 0.009, 0.009, 6, Color(0.95, 0.75, 0.2))
			_prism(head_mb, Vector3(-0.17, 0.2, 0.05), Vector3(-0.172, 0.215, 0.065), 0.009, 0.002, 6, Color(0.25, 0.2, 0.18))
		_: # Oswin: pinecone charm on a cord + twin beard rings
			_prism(chest_mb, Vector3(0, 0.3, 0.0), Vector3(0, 0.312, 0.0), 0.13, 0.13, 8, leather, 0.95)
			var charm := _mb()
			_prism(charm, Vector3.ZERO, Vector3(0.0, -0.08, 0.01), 0.004, 0.004, 4, leather)
			_prism(charm, Vector3(0, -0.075, 0.01), Vector3(0, -0.13, 0.015), 0.022, 0.006, 6, Color(0.5, 0.3, 0.14))
			_prism(charm, Vector3(0, -0.085, 0.01), Vector3(0, -0.11, 0.013), 0.027, 0.02, 6, Color(0.6, 0.38, 0.18))
			_add_dangle(chest_att, Vector3(0.0, 0.3, 0.13), charm, 35.0, "PineCharm")
			_prism(head_mb, Vector3(0.045, -0.02, 0.165), Vector3(0.045, -0.045, 0.165), 0.016, 0.016, 6, brass)
			_prism(head_mb, Vector3(-0.045, -0.02, 0.165), Vector3(-0.045, -0.045, 0.165), 0.016, 0.016, 6, brass)
	_mesh_node(head_att, head_mb, "Static")
	_mesh_node(chest_att, chest_mb, "Static")
