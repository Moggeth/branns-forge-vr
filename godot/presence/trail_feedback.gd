extends RefCounted
## Trail feedback: soft tactile surface reactions for walking, landing, worker labour,
## loot touchdown and gathering. Companion to the hard-impact MaterialImpactFeedback.
##
## Everything is built once in setup(): 8 meshes, 4 materials, 4 shaders, 8 fixed-capacity
## MultiMesh pools (one draw call each, only while active). Particle state lives in
## preallocated packed arrays; burst() and tick() allocate no resources.
##
## Frame convention: frame.origin = global contact point, frame.basis.y = contact normal
## (curved world safe, gravity for debris is -normal), -frame.basis.z = movement tangent.
## Winding: Godot front faces are clockwise; MB.tri() orients every triangle to its hint.

const AMBER := Color("ffd38a")
const MINT := Color("97eed3")

enum { K_PRINT, K_RING, K_CHIP, K_PUFF, K_SPARK, K_GLINT }

const AMP := {"step": 1.0, "land": 1.85, "work": 1.45, "gather": 1.0, "touch": 0.75}
const SURFACES := ["grass", "earth", "sand", "snow", "water", "wood", "stone", "metal", "crystal", "ember"]

var rng := RandomNumberGenerator.new()
var _root: Node3D = null
var _pools: Dictionary = {}
var _order: Array[Pool] = []
var _side: float = 1.0
var dropped: int = 0
var stats: Dictionary = {"active": 0, "draw_calls": 0}

# ---------------------------------------------------------------- pool

class Pool:
	extends RefCounted
	var kind: int = 0
	var cap: int = 0
	var count: int = 0
	var cursor: int = 0
	var multi: MultiMesh = null
	var node: MultiMeshInstance3D = null
	var pos := PackedVector3Array()
	var vel := PackedVector3Array()
	var origin := PackedVector3Array()
	var nrm := PackedVector3Array()
	var ax := PackedVector3Array()
	var ay := PackedVector3Array()
	var spin_axis := PackedVector3Array()
	var spin := PackedFloat32Array()
	var age := PackedFloat32Array()
	var life := PackedFloat32Array()
	var size0 := PackedFloat32Array()
	var size1 := PackedFloat32Array()
	var grav := PackedFloat32Array()
	var drag := PackedFloat32Array()
	var flat := PackedFloat32Array()
	var style := PackedFloat32Array()
	var col := PackedColorArray()

	func _init(p_kind: int, p_cap: int) -> void:
		kind = p_kind
		cap = p_cap
		pos.resize(cap); vel.resize(cap); origin.resize(cap); nrm.resize(cap)
		ax.resize(cap); ay.resize(cap); spin_axis.resize(cap)
		spin.resize(cap); age.resize(cap); life.resize(cap); size0.resize(cap)
		size1.resize(cap); grav.resize(cap); drag.resize(cap); flat.resize(cap)
		style.resize(cap); col.resize(cap)

	## Returns a slot; when full the oldest-ish slot is recycled (bounded, never grows).
	func alloc() -> int:
		if count < cap:
			count += 1
			return count - 1
		cursor = (cursor + 1) % cap
		return cursor

	func kill(i: int) -> void:
		var last: int = count - 1
		if i != last:
			pos[i] = pos[last]; vel[i] = vel[last]; origin[i] = origin[last]; nrm[i] = nrm[last]
			ax[i] = ax[last]; ay[i] = ay[last]; spin_axis[i] = spin_axis[last]; spin[i] = spin[last]
			age[i] = age[last]; life[i] = life[last]; size0[i] = size0[last]; size1[i] = size1[last]
			grav[i] = grav[last]; drag[i] = drag[last]; flat[i] = flat[last]; style[i] = style[last]
			col[i] = col[last]
		count = last

# ---------------------------------------------------------------- mesh builder

class MB:
	extends RefCounted
	var v := PackedVector3Array()
	var n := PackedVector3Array()
	var c := PackedColorArray()

	func tri(a: Vector3, b: Vector3, d: Vector3, ca: Color, cb: Color, cd: Color, hint: Vector3) -> void:
		var fn: Vector3 = (d - a).cross(b - a)
		if fn.length_squared() < 1e-14:
			return
		fn = fn.normalized()
		if fn.dot(hint) < 0.0:
			var tv: Vector3 = b; b = d; d = tv
			var tc: Color = cb; cb = cd; cd = tc
			fn = -fn
		v.push_back(a); v.push_back(b); v.push_back(d)
		c.push_back(ca); c.push_back(cb); c.push_back(cd)
		n.push_back(fn); n.push_back(fn); n.push_back(fn)

	func build(normalize_span: bool) -> ArrayMesh:
		if normalize_span:
			var box := AABB(v[0], Vector3.ZERO)
			for p in v:
				box = box.expand(p)
			var span: float = maxf(box.size.x, maxf(box.size.y, box.size.z))
			var mid: Vector3 = box.get_center()
			for i in v.size():
				v[i] = (v[i] - mid) / span
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = v
		arrays[Mesh.ARRAY_NORMAL] = n
		arrays[Mesh.ARRAY_COLOR] = c
		var uvs := PackedVector2Array()
		uvs.resize(v.size())
		for i in v.size():
			uvs[i] = Vector2(v[i].x + 0.5, v[i].z + 0.5)
		arrays[Mesh.ARRAY_TEX_UV] = uvs
		var mesh := ArrayMesh.new()
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		return mesh

# ---------------------------------------------------------------- public API

func setup(parent: Node3D) -> void:
	if parent == null or _root != null:
		return
	rng.seed = 731177
	_root = Node3D.new()
	_root.name = "TrailFeedback"
	_root.top_level = true
	parent.add_child(_root)
	_root.global_transform = Transform3D.IDENTITY
	var plane := PlaneMesh.new()
	plane.size = Vector2.ONE
	var quad := QuadMesh.new()
	quad.size = Vector2.ONE
	var chip_mat := StandardMaterial3D.new()
	chip_mat.vertex_color_use_as_albedo = true
	chip_mat.roughness = 0.86
	chip_mat.cull_mode = BaseMaterial3D.CULL_BACK
	var gem_mat := StandardMaterial3D.new()
	gem_mat.vertex_color_use_as_albedo = true
	gem_mat.roughness = 0.12
	gem_mat.metallic_specular = 0.8
	gem_mat.rim_enabled = true
	gem_mat.rim = 0.5
	gem_mat.rim_tint = 0.6
	gem_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	gem_mat.cull_mode = BaseMaterial3D.CULL_BACK
	var print_mat := StandardMaterial3D.new()
	print_mat.vertex_color_use_as_albedo = true
	print_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	print_mat.roughness = 0.95
	print_mat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	print_mat.cull_mode = BaseMaterial3D.CULL_BACK
	print_mat.render_priority = 1
	_add_pool("print", K_PRINT, 40, _mesh_print(), print_mat)
	_add_pool("ring", K_RING, 24, plane, _shader_mat(RING_SHADER, 1))
	_add_pool("blade", K_CHIP, 48, _mesh_blade(), chip_mat)
	_add_pool("grit", K_CHIP, 64, _mesh_grit(5207, 0.3), chip_mat)
	_add_pool("gem", K_CHIP, 32, _mesh_grit(5311, 0.12), gem_mat)
	_add_pool("puff", K_PUFF, 40, quad, _shader_mat(PUFF_SHADER, 2))
	_add_pool("spark", K_SPARK, 48, _mesh_streak(), _shader_mat(SPARK_SHADER, 3))
	_add_pool("glint", K_GLINT, 32, quad, _shader_mat(GLINT_SHADER, 3))

func burst(event: String, surface: String, frame: Transform3D, strength: float, tint: Color) -> void:
	if _root == null or not frame.origin.is_finite():
		return
	var n: Vector3 = frame.basis.y
	if not n.is_finite() or n.length_squared() < 0.0001:
		n = Vector3.UP
	n = n.normalized()
	var fwd: Vector3 = (-frame.basis.z).slide(n)
	if not fwd.is_finite() or fwd.length_squared() < 0.0001:
		fwd = n.cross(Vector3.RIGHT if absf(n.x) < 0.9 else Vector3.FORWARD)
	fwd = fwd.normalized()
	var right: Vector3 = fwd.cross(n).normalized()
	var o: Vector3 = frame.origin
	var s: float = clampf(strength, 0.0, 1.0)
	var k: float = float(AMP.get(event, 1.0)) * (0.35 + 0.65 * s)
	if surface not in SURFACES:
		surface = "earth"
	var has_tint: bool = tint.a > 0.01
	var ground: Color = _ground(surface)
	if has_tint and event != "gather" and event != "touch":
		ground = ground.lerp(Color(tint.r, tint.g, tint.b, 1.0), clampf(tint.a, 0.0, 1.0) * 0.6)
	match event:
		"step", "land":
			_side = -_side
			_surface_contact(surface, o, n, fwd, right, k, ground, event == "land")
		"work":
			_labour(surface, o, n, fwd, right, k, ground)
		"touch":
			_surface_contact(surface, o, n, fwd, right, k * 0.55, _ground(surface), false, false)
			_signature(o, n, right, k, tint if has_tint else AMBER, false)
		"gather":
			_surface_flecks(surface, o, n, fwd, right, k * 0.6, _ground(surface))
			_signature(o, n, right, k, tint if has_tint else MINT, true)

func tick(dt: float) -> void:
	if _root == null:
		return
	dt = clampf(dt, 0.0, 0.1)
	var active: int = 0
	var calls: int = 0
	for pool in _order:
		_update_pool(pool, dt)
		active += pool.count
		if pool.count > 0:
			calls += 1
	stats["active"] = active
	stats["draw_calls"] = calls

## Free nodes; safe to call more than once. Breaks no cycles because none are held.
func clear() -> void:
	if _root != null and is_instance_valid(_root):
		_root.queue_free()
	_root = null
	_pools.clear()
	_order.clear()

# ---------------------------------------------------------------- authored responses

func _ground(surface: String) -> Color:
	match surface:
		"grass": return Color(0.42, 0.66, 0.27)
		"earth": return Color(0.52, 0.36, 0.23)
		"sand": return Color(0.9, 0.77, 0.52)
		"snow": return Color(0.93, 0.96, 1.0)
		"water": return Color(0.78, 0.92, 1.0)
		"wood": return Color(0.78, 0.58, 0.37)
		"stone": return Color(0.62, 0.6, 0.57)
		"metal": return Color(0.8, 0.82, 0.86)
		"crystal": return Color(0.62, 0.9, 1.0)
		"ember": return Color(0.3, 0.24, 0.22)
	return Color(0.52, 0.36, 0.23)

func _surface_contact(surface: String, o: Vector3, n: Vector3, fwd: Vector3, right: Vector3,
		k: float, ground: Color, land: bool, allow_print: bool = true) -> void:
	var foot: Vector3 = o
	if allow_print:
		var depth: float = 0.0
		var life_t: float = 0.0
		match surface:
			"snow": depth = 0.62; life_t = 11.0
			"sand": depth = 0.5; life_t = 6.0
			"earth": depth = 0.42; life_t = 6.5
			"grass": depth = 0.22; life_t = 1.8
		if depth > 0.0:
			var pc: Color = _print_tone(surface, ground)
			pc.a = clampf(depth * (0.6 + 0.4 * k), 0.0, 0.85)
			var size: float = 0.27 * (1.12 if land else 1.0)
			_print(foot, n, fwd, size, pc, life_t, _side * rng.randf_range(0.04, 0.1))
	match surface:
		"grass":
			_chips("blade", o, n, fwd, right, _cnt(2.0 * k, 1, 8), 0.75 + 0.6 * k, 0.85, 0.5, 0.034, ground, 0.9, 4.0, 2.5, 0.0, 0.9)
			if land:
				_puffs(o, n, 2, 0.08, 0.26, Color(0.95, 0.93, 0.7, 0.5), 0.9, 0.18)
		"earth":
			_chips("grit", o, n, fwd, right, _cnt(1.5 * k, 1, 6), 0.6 + 0.5 * k, 0.7, 0.7, 0.018, ground.darkened(0.15), 0.8, 6.5, 1.5, 0.0, 0.7)
			_puffs(o, n, _cnt(1.0 * k, 1, 3), 0.07, 0.24 * k, Color(ground.lightened(0.25), 0.35), 0.8, 0.12)
		"sand":
			_chips("grit", o, n, fwd, right, _cnt(2.5 * k, 1, 9), 0.5 + 0.6 * k, 0.55, 0.9, 0.011, ground.lightened(0.05), 0.6, 7.0, 0.8, 0.0, 0.8)
			_puffs(o + fwd * 0.05, n, _cnt(1.5 * k, 1, 4), 0.08, 0.3 * k, Color(ground.lightened(0.2), 0.32), 0.9, 0.05)
		"snow":
			_chips("grit", o, n, fwd, right, _cnt(2.0 * k, 1, 7), 0.55 + 0.5 * k, 0.75, 0.6, 0.02, Color(0.97, 0.98, 1.0), 0.7, 5.5, 2.0, 0.0, 0.85)
			_puffs(o, n, _cnt(1.6 * k, 1, 4), 0.09, 0.32 * k, Color(1.0, 1.0, 1.0, 0.55), 1.1, 0.1)
		"water":
			_ring(o, n, fwd, 0.08, 0.45 + 0.35 * k, Color(0.9, 0.97, 1.0, 0.7), 1.1 + 0.3 * k, 0.0)
			if land or k > 1.0:
				_ring(o, n, right, 0.04, 0.28 + 0.2 * k, Color(0.9, 0.97, 1.0, 0.55), 0.8, 0.0)
			_chips("gem", o, n, fwd, right, _cnt(2.5 * k, 2, 9), 0.9 + 0.9 * k, 1.0, 0.4, 0.016, Color(0.86, 0.95, 1.0, 0.8), 0.55, 9.0, 0.3, 0.0, 1.0)
		"wood":
			_puffs(o, n, 1, 0.05, 0.14 * k, Color(0.86, 0.72, 0.52, 0.22), 0.6, 0.1)
			if land:
				_chips("grit", o, n, fwd, right, 2, 0.6, 0.8, 0.6, 0.016, ground, 0.6, 7.0, 0.5, 0.0, 0.35)
		"stone":
			_chips("grit", o, n, fwd, right, _cnt(1.2 * k, 1, 5), 0.55 + 0.5 * k, 0.6, 0.8, 0.012, ground, 0.6, 8.0, 0.8, 0.0, 0.9)
			if land:
				_puffs(o, n, 2, 0.06, 0.22, Color(0.78, 0.76, 0.72, 0.3), 0.8, 0.1)
		"metal":
			if land or k > 1.2:
				_sparks(o, n, fwd, right, _cnt(2.0 * k, 1, 6), 1.8 + 1.2 * k, 0.07, Color(1.0, 0.82, 0.5), 0.22, 7.0)
			_glints(o + n * 0.01, n, right, 1, 0.0, 0.0, Color(0.95, 0.97, 1.0, 0.7), 0.18, 0.05, 0.0)
		"crystal":
			_chips("gem", o, n, fwd, right, _cnt(1.4 * k, 1, 5), 0.7 + 0.5 * k, 0.8, 0.6, 0.014, Color(0.7, 0.95, 1.0, 0.85), 0.7, 7.0, 0.6, 0.0, 0.5)
			_glints(o, n, right, _cnt(1.5 * k, 1, 4), 0.06, 0.12, Color(0.75, 0.95, 1.0, 0.9), 0.35, 0.045, 0.0)
			if land:
				_ring(o, n, fwd, 0.06, 0.4, Color(0.7, 0.95, 1.0, 0.45), 0.7, 1.0)
		"ember":
			_puffs(o, n, _cnt(1.4 * k, 1, 4), 0.07, 0.26 * k, Color(0.24, 0.21, 0.2, 0.42), 1.1, 0.25)
			_sparks(o, n, fwd, right, _cnt(1.8 * k, 1, 6), 0.9 + 0.6 * k, 0.05, Color(1.0, 0.6, 0.25), 0.7, -1.2)

func _surface_flecks(surface: String, o: Vector3, n: Vector3, fwd: Vector3, right: Vector3, k: float, ground: Color) -> void:
	match surface:
		"grass": _chips("blade", o, n, fwd, right, _cnt(2.0 * k, 1, 4), 0.7, 0.9, 0.6, 0.03, ground, 0.9, 4.0, 2.5, 0.0, 0.9)
		"water": _ring(o, n, fwd, 0.05, 0.32, Color(0.9, 0.97, 1.0, 0.55), 0.9, 0.0)
		"snow": _puffs(o, n, 1, 0.06, 0.2, Color(1, 1, 1, 0.4), 0.8, 0.1)
		"sand", "earth": _puffs(o, n, 1, 0.06, 0.18, Color(ground.lightened(0.25), 0.28), 0.7, 0.08)
		"ember": _sparks(o, n, fwd, right, 2, 0.8, 0.05, Color(1.0, 0.6, 0.25), 0.6, -1.2)

func _labour(surface: String, o: Vector3, n: Vector3, fwd: Vector3, right: Vector3, k: float, ground: Color) -> void:
	match surface:
		"wood":
			_chips("grit", o, n, fwd, right, _cnt(3.0 * k, 2, 8), 1.1 + 0.8 * k, 0.75, 0.9, 0.022, ground.lightened(0.1), 0.9, 7.5, 1.0, 0.35, 1.0)
			_puffs(o, n, _cnt(1.0 * k, 1, 3), 0.06, 0.2, Color(0.88, 0.72, 0.5, 0.3), 0.8, 0.12)
		"stone", "crystal":
			var c: Color = Color(0.72, 0.9, 1.0, 0.85) if surface == "crystal" else ground
			_chips("gem" if surface == "crystal" else "grit", o, n, fwd, right, _cnt(3.0 * k, 2, 8), 1.0 + 0.8 * k, 0.7, 0.9, 0.016, c, 0.75, 8.0, 0.8, 0.0, 1.0)
			_puffs(o, n, _cnt(1.4 * k, 1, 4), 0.07, 0.26, Color(0.82, 0.8, 0.76, 0.32), 1.0, 0.1)
			if surface == "crystal":
				_glints(o, n, right, 2, 0.05, 0.1, Color(0.75, 0.95, 1.0, 0.9), 0.35, 0.04, 0.0)
		"metal", "ember":
			var hot: bool = surface == "ember"
			_sparks(o, n, fwd, right, _cnt(4.0 * k, 2, 10), 2.4 + 1.2 * k, 0.08, Color(1.0, 0.86, 0.55) if not hot else Color(1.0, 0.62, 0.28), 0.3, 7.0)
			_puffs(o, n, 1, 0.05, 0.14, Color(0.5, 0.48, 0.46, 0.2), 0.6, 0.15)
		"water":
			_ring(o, n, fwd, 0.06, 0.55, Color(0.9, 0.97, 1.0, 0.65), 1.2, 0.0)
			_chips("gem", o, n, fwd, right, _cnt(3.0 * k, 2, 8), 1.2, 1.0, 0.5, 0.016, Color(0.86, 0.95, 1.0, 0.8), 0.6, 9.0, 0.3, 0.0, 1.0)
		"snow":
			_chips("grit", o, n, fwd, right, _cnt(3.0 * k, 2, 8), 0.9, 0.8, 0.8, 0.026, Color(0.97, 0.98, 1.0), 0.8, 6.0, 2.0, 0.0, 0.8)
			_puffs(o, n, 2, 0.08, 0.3, Color(1, 1, 1, 0.5), 1.1, 0.1)
		"grass":
			_chips("blade", o, n, fwd, right, _cnt(3.5 * k, 2, 9), 1.0, 0.85, 0.8, 0.036, ground, 1.0, 4.0, 2.5, 0.0, 0.9)
			_chips("grit", o, n, fwd, right, _cnt(1.5 * k, 1, 4), 0.8, 0.7, 0.8, 0.02, Color(0.45, 0.32, 0.2), 0.8, 7.0, 1.0, 0.0, 0.7)
		_:
			_chips("grit", o, n, fwd, right, _cnt(3.0 * k, 2, 8), 0.9, 0.75, 0.8, 0.022, ground.darkened(0.1), 0.85, 7.0, 1.2, 0.0, 0.7)
			_puffs(o, n, _cnt(1.5 * k, 1, 4), 0.07, 0.28, Color(ground.lightened(0.25), 0.34), 0.9, 0.1)

## Magical signature: one rune ring that blooms outward plus a few star glints.
## gather = glints spiral upward around the normal (collected); touch = a small settle pop.
func _signature(o: Vector3, n: Vector3, right: Vector3, k: float, tint: Color, gather: bool) -> void:
	var c: Color = Color(tint.r, tint.g, tint.b, 1.0)
	var warm: Color = c.lerp(Color(1.0, 0.97, 0.88), 0.35)
	if gather:
		_ring(o, n, right, 0.12, 0.42 + 0.12 * k, Color(warm, 0.75), 0.9, 1.0)
		_glints(o + n * 0.05, n, right, _cnt(4.0 * k, 3, 7), 0.14, 0.75, Color(warm, 1.0), 0.75, 0.05, 3.6)
		_glints(o + n * 0.1, n, right, 1, 0.0, 0.35, Color(1.0, 1.0, 0.96, 0.9), 0.4, 0.11, 0.0)
	else:
		_ring(o, n, right, 0.05, 0.26 + 0.06 * k, Color(warm, 0.6), 0.6, 1.0)
		_glints(o + n * 0.06, n, right, _cnt(2.0 * k, 1, 3), 0.07, 0.2, Color(warm, 0.95), 0.45, 0.04, 1.2)

func _print_tone(surface: String, ground: Color) -> Color:
	match surface:
		"snow": return Color(0.66, 0.78, 0.95)
		"sand": return ground.darkened(0.28)
		"grass": return ground.darkened(0.35)
	return ground.darkened(0.4)

func _cnt(v: float, lo: int, hi: int) -> int:
	return clampi(roundi(v + rng.randf_range(-0.35, 0.35)), lo, hi)

# ---------------------------------------------------------------- emitters

func _print(o: Vector3, n: Vector3, fwd: Vector3, size: float, c: Color, life_t: float, yaw: float) -> void:
	var p: Pool = _pools["print"]
	var i: int = p.alloc()
	var f: Vector3 = fwd.rotated(n, yaw)
	p.pos[i] = o + n * 0.006
	p.origin[i] = o
	p.nrm[i] = n
	p.ay[i] = n
	p.ax[i] = n.cross(-f).normalized()
	p.age[i] = 0.0
	p.life[i] = life_t
	p.size0[i] = size
	p.size1[i] = size
	p.flat[i] = 1.0
	p.col[i] = c

func _ring(o: Vector3, n: Vector3, x: Vector3, s0: float, s1: float, c: Color, life_t: float, style: float) -> void:
	var p: Pool = _pools["ring"]
	var i: int = p.alloc()
	p.pos[i] = o + n * 0.01
	p.nrm[i] = n
	p.ay[i] = n
	p.ax[i] = x.slide(n).normalized()
	p.age[i] = 0.0
	p.life[i] = life_t
	p.size0[i] = s0
	p.size1[i] = s1
	p.flat[i] = 1.0
	p.style[i] = style
	p.col[i] = c

func _chips(pool_key: String, o: Vector3, n: Vector3, fwd: Vector3, right: Vector3, count: int, speed: float,
		up_bias: float, spread: float, size: float, c: Color, life_t: float, gravity: float, spin_rate: float,
		flatness: float, forward_bias: float) -> void:
	var p: Pool = _pools[pool_key]
	for j in count:
		var i: int = p.alloc()
		var dir: Vector3 = (n * up_bias * rng.randf_range(0.7, 1.2) + fwd * forward_bias * rng.randf_range(0.1, 0.5)
			+ right * rng.randf_range(-spread, spread) + fwd * rng.randf_range(-spread, spread) * 0.5).normalized()
		p.pos[i] = o + n * 0.01 + right * rng.randf_range(-0.03, 0.03)
		p.origin[i] = o
		p.nrm[i] = n
		p.vel[i] = dir * speed * rng.randf_range(0.6, 1.1)
		var a: Vector3 = Vector3(rng.randf_range(-1, 1), rng.randf_range(-1, 1), rng.randf_range(-1, 1))
		if a.length_squared() < 0.01:
			a = Vector3.RIGHT
		a = a.normalized()
		var up: Vector3 = a.cross(n)
		if up.length_squared() < 0.01:
			up = a.cross(right)
		p.ax[i] = a
		p.ay[i] = up.normalized()
		var sa: Vector3 = Vector3(rng.randf_range(-1, 1), rng.randf_range(-1, 1), rng.randf_range(-1, 1))
		p.spin_axis[i] = sa.normalized() if sa.length_squared() > 0.01 else Vector3.UP
		p.spin[i] = spin_rate * rng.randf_range(4.0, 9.0)
		p.age[i] = 0.0
		p.life[i] = life_t * rng.randf_range(0.8, 1.2)
		p.size0[i] = size * rng.randf_range(0.7, 1.25)
		p.grav[i] = gravity
		p.drag[i] = 1.2
		p.flat[i] = flatness if flatness > 0.0 else rng.randf_range(0.55, 1.0)
		var shade: float = rng.randf_range(-0.12, 0.1)
		var cc: Color = c.lightened(shade) if shade > 0.0 else c.darkened(-shade)
		cc.a = c.a
		p.col[i] = cc

func _puffs(o: Vector3, n: Vector3, count: int, s0: float, s1: float, c: Color, life_t: float, rise: float) -> void:
	var p: Pool = _pools["puff"]
	var t: Vector3 = n.cross(Vector3.FORWARD if absf(n.z) < 0.85 else Vector3.RIGHT).normalized()
	var b: Vector3 = n.cross(t)
	for j in count:
		var i: int = p.alloc()
		var ang: float = rng.randf() * TAU
		var lateral: Vector3 = t * cos(ang) + b * sin(ang)
		p.pos[i] = o + n * (0.03 + s0 * 0.3) + lateral * rng.randf_range(0.0, 0.05)
		p.vel[i] = lateral * rng.randf_range(0.15, 0.45) + n * rise
		p.nrm[i] = n
		var a: Vector3 = Vector3(rng.randf_range(-1, 1), rng.randf_range(-1, 1), rng.randf_range(-1, 1))
		p.ax[i] = a.normalized() if a.length_squared() > 0.01 else Vector3.RIGHT
		p.ay[i] = n
		p.age[i] = 0.0
		p.life[i] = life_t * rng.randf_range(0.8, 1.2)
		p.size0[i] = s0
		p.size1[i] = maxf(s1, s0) * rng.randf_range(0.85, 1.15)
		p.drag[i] = 3.5
		p.col[i] = c

func _sparks(o: Vector3, n: Vector3, fwd: Vector3, right: Vector3, count: int, speed: float, length: float,
		c: Color, life_t: float, gravity: float) -> void:
	var p: Pool = _pools["spark"]
	for j in count:
		var i: int = p.alloc()
		var dir: Vector3 = (n * rng.randf_range(0.5, 1.1) + right * rng.randf_range(-0.9, 0.9) + fwd * rng.randf_range(-0.6, 0.9)).normalized()
		p.pos[i] = o + n * 0.01
		p.vel[i] = dir * speed * rng.randf_range(0.6, 1.1)
		p.nrm[i] = n
		p.age[i] = 0.0
		p.life[i] = life_t * rng.randf_range(0.7, 1.2)
		p.size0[i] = length * rng.randf_range(0.7, 1.2)
		p.grav[i] = gravity
		p.drag[i] = 1.5
		p.col[i] = c

func _glints(o: Vector3, n: Vector3, right: Vector3, count: int, radius: float, rise: float, c: Color,
		life_t: float, size: float, swirl: float) -> void:
	var p: Pool = _pools["glint"]
	var b: Vector3 = n.cross(right).normalized()
	for j in count:
		var i: int = p.alloc()
		var ang: float = (float(j) + rng.randf_range(-0.2, 0.2)) / maxf(float(count), 1.0) * TAU
		var off: Vector3 = (right * cos(ang) + b * sin(ang)) * radius * rng.randf_range(0.7, 1.1)
		p.origin[i] = o
		p.pos[i] = o + off + n * rng.randf_range(0.0, 0.04)
		p.vel[i] = n * rise * rng.randf_range(0.7, 1.2)
		p.nrm[i] = n
		p.ax[i] = right.rotated(n, rng.randf() * TAU)
		p.ay[i] = n
		p.spin[i] = swirl * (1.0 if j % 2 == 0 else 0.85)
		p.age[i] = 0.0
		p.life[i] = life_t * rng.randf_range(0.75, 1.15)
		p.size0[i] = size * rng.randf_range(0.7, 1.2)
		p.style[i] = rng.randf() * TAU
		p.drag[i] = 1.8
		p.col[i] = c

# ---------------------------------------------------------------- simulation

func _update_pool(p: Pool, dt: float) -> void:
	var lower: Vector3 = Vector3.INF
	var upper: Vector3 = -Vector3.INF
	var i: int = 0
	while i < p.count:
		var a: float = p.age[i] + dt
		var l: float = p.life[i]
		if a >= l:
			p.kill(i)
			continue
		p.age[i] = a
		var t: float = a / l
		var pos: Vector3 = p.pos[i]
		var n: Vector3 = p.nrm[i]
		var c: Color = p.col[i]
		var xf: Transform3D
		var reach: float = 0.0
		match p.kind:
			K_PRINT:
				var s: float = p.size0[i]
				var x: Vector3 = p.ax[i]
				# Fresh print settles in 0.15 s, then holds and fades over the last 35%.
				var settle: float = minf(a / 0.15, 1.0)
				c.a *= settle * clampf((1.0 - t) / 0.35, 0.0, 1.0)
				xf = Transform3D(Basis(x * s, n * s, x.cross(n) * s), pos)
				reach = s
			K_RING:
				var e: float = 1.0 - pow(1.0 - t, 2.4)
				var s: float = lerpf(p.size0[i], p.size1[i], e)
				var x: Vector3 = p.ax[i]
				c.a *= (1.0 - t) * minf(a / 0.06, 1.0)
				xf = Transform3D(Basis(x * s, n * s, x.cross(n) * s), pos)
				p.multi.set_instance_custom_data(i, Color(t, p.style[i], 0.0, 0.0))
				reach = s
			K_CHIP:
				var v: Vector3 = p.vel[i]
				var o: Vector3 = p.origin[i]
				var height: float = (pos - o).dot(n)
				var resting: bool = height <= 0.0 and v.dot(n) <= 0.0
				if resting:
					v = Vector3.ZERO
					pos = pos - n * height
				else:
					v += -n * p.grav[i] * dt
					v *= exp(-p.drag[i] * dt)
					pos += v * dt
					var sp: float = p.spin[i]
					var sa: Vector3 = p.spin_axis[i]
					p.ax[i] = Vector3(p.ax[i]).rotated(sa, sp * dt)
					p.ay[i] = Vector3(p.ay[i]).rotated(sa, sp * dt)
				p.vel[i] = v
				p.pos[i] = pos
				var s: float = p.size0[i] * clampf((1.0 - t) / 0.3, 0.0, 1.0)
				var x: Vector3 = p.ax[i]
				var y: Vector3 = p.ay[i]
				xf = Transform3D(Basis(x * s, y * s * p.flat[i], x.cross(y) * s), pos)
				reach = s
			K_PUFF:
				var v: Vector3 = p.vel[i] * exp(-p.drag[i] * dt)
				pos += v * dt
				p.vel[i] = v
				p.pos[i] = pos
				var s: float = lerpf(p.size0[i], p.size1[i], 1.0 - pow(1.0 - t, 2.0))
				c.a *= minf(a / 0.08, 1.0) * (1.0 - t) * (1.0 - t)
				var x: Vector3 = p.ax[i]
				xf = Transform3D(Basis(x * s, n * s, x.cross(n).normalized() * s), pos)
				reach = s
			K_SPARK:
				var v: Vector3 = p.vel[i]
				v += -n * p.grav[i] * dt
				v *= exp(-p.drag[i] * dt)
				pos += v * dt
				p.vel[i] = v
				p.pos[i] = pos
				var dir: Vector3 = v.normalized() if v.length_squared() > 1e-6 else n
				var side: Vector3 = dir.cross(n if absf(dir.dot(n)) < 0.95 else Vector3.RIGHT).normalized()
				var slen: float = p.size0[i] * (0.4 + 0.6 * clampf(v.length() / 2.0, 0.0, 1.0)) * (1.0 - t * 0.5)
				c = c.lerp(Color(0.9, 0.32, 0.12, c.a), t)
				c.a *= 1.0 - t * t
				xf = Transform3D(Basis(dir * slen, dir.cross(side) * slen, side * slen), pos)
				reach = slen
			K_GLINT:
				var o: Vector3 = p.origin[i]
				var v: Vector3 = p.vel[i] * exp(-p.drag[i] * dt)
				var sp: float = p.spin[i]
				o += v * dt
				pos += v * dt
				if sp != 0.0:
					pos = o + (pos - o).rotated(n, sp * dt)
				p.origin[i] = o
				p.vel[i] = v
				p.pos[i] = pos
				# Bounded twinkle: pop in, one gentle shimmer, shrink out.
				var pop: float = minf(a / 0.07, 1.0)
				var shimmer: float = 0.82 + 0.18 * sin(a * 21.0 + p.style[i])
				var s: float = p.size0[i] * pop * shimmer * (1.0 - t * t)
				c.a *= 1.0 - t * t * t
				var x: Vector3 = p.ax[i]
				xf = Transform3D(Basis(x * s, n * s, x.cross(n) * s), pos)
				reach = s
		p.multi.set_instance_transform(i, xf)
		p.multi.set_instance_color(i, c)
		var r: Vector3 = Vector3(reach, reach, reach)
		lower = lower.min(pos - r)
		upper = upper.max(pos + r)
		i += 1
	p.multi.visible_instance_count = p.count
	if p.count > 0:
		p.multi.custom_aabb = AABB(lower, upper - lower).grow(0.05)

# ---------------------------------------------------------------- construction

func _add_pool(key: String, kind: int, cap: int, mesh: Mesh, material: Material) -> void:
	var p := Pool.new(kind, cap)
	var multi := MultiMesh.new()
	multi.transform_format = MultiMesh.TRANSFORM_3D
	multi.use_colors = true
	multi.use_custom_data = kind == K_RING
	multi.mesh = mesh
	multi.instance_count = cap
	multi.visible_instance_count = 0
	var node := MultiMeshInstance3D.new()
	node.name = "Trail_" + key
	node.multimesh = multi
	node.material_override = material
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_root.add_child(node)
	p.multi = multi
	p.node = node
	_pools[key] = p
	_order.append(p)

func _shader_mat(code: String, priority: int) -> ShaderMaterial:
	var sh := Shader.new()
	sh.code = code
	var m := ShaderMaterial.new()
	m.shader = sh
	m.render_priority = priority
	return m

## Boot sole impression in XZ, toe toward -Z, front face +Y, ~1 m long before scale.
## Depressed dark core, crisp inner wall, pale raised rim that feathers to alpha 0.
func _mesh_print() -> ArrayMesh:
	var mb := MB.new()
	var up := Vector3.UP
	var core := Color(0.62, 0.62, 0.62, 1.0)
	var wall := Color(0.82, 0.82, 0.82, 0.9)
	var rim := Color(1.22, 1.2, 1.16, 0.0)
	# Two pads (ball, heel) with a slight inward (asymmetric) arch.
	var pads: Array[Vector4] = [Vector4(0.02, -0.17, 0.2, 0.29), Vector4(-0.015, 0.28, 0.15, 0.19)]
	var sides: Array[int] = [9, 7]
	for pi in 2:
		var pad: Vector4 = pads[pi]
		var m: int = sides[pi]
		var centre := Vector3(pad.x, 0.0, pad.y)
		for j in m:
			var a0: float = float(j) / m * TAU
			var a1: float = float(j + 1) / m * TAU
			var w0: float = 1.0 + 0.07 * sin(a0 * 3.0 + pi)
			var w1: float = 1.0 + 0.07 * sin(a1 * 3.0 + pi)
			var i0 := centre + Vector3(cos(a0) * pad.z * w0, 0.0, sin(a0) * pad.w * w0)
			var i1 := centre + Vector3(cos(a1) * pad.z * w1, 0.0, sin(a1) * pad.w * w1)
			var o0 := centre + (i0 - centre) * 1.32
			var o1 := centre + (i1 - centre) * 1.32
			mb.tri(centre, i0, i1, core, wall, wall, up)
			mb.tri(i0, o0, o1, wall, rim, rim, up)
			mb.tri(i0, o1, i1, wall, rim, wall, up)
	# Arch bridge (narrow, offset to the outer edge for a handed feel).
	var a := Vector3(0.11, 0.0, 0.04)
	var b := Vector3(0.0, 0.0, 0.04)
	var c := Vector3(0.1, 0.0, 0.16)
	var d := Vector3(-0.01, 0.0, 0.16)
	mb.tri(a, b, c, wall, wall, wall, up)
	mb.tri(b, d, c, wall, wall, wall, up)
	# Two tread bars pressed deeper into the ball.
	for z in [-0.26, -0.1]:
		var zz: float = z
		var deep := Color(0.48, 0.48, 0.5, 1.0)
		var p0 := Vector3(-0.13, 0.0, zz - 0.022)
		var p1 := Vector3(0.15, 0.0, zz - 0.034)
		var p2 := Vector3(0.15, 0.0, zz + 0.012)
		var p3 := Vector3(-0.13, 0.0, zz + 0.024)
		mb.tri(p0, p1, p2, deep, deep, deep, up)
		mb.tri(p0, p2, p3, deep, deep, deep, up)
	return mb.build(false)

## Curved grass blade, two-sided, root dark to sunlit tip. Normalised to 1 m span.
func _mesh_blade() -> ArrayMesh:
	var mb := MB.new()
	var root := Color(0.62, 0.72, 0.5)
	var mid := Color(0.92, 0.98, 0.78)
	var tip := Color(1.12, 1.1, 0.86)
	var pts: Array[Vector3] = [Vector3(-0.09, 0.0, 0.0), Vector3(0.09, 0.0, 0.0), Vector3(-0.06, 0.5, 0.07),
		Vector3(0.07, 0.5, 0.07), Vector3(0.05, 1.0, 0.22)]
	var fwd := Vector3(0, 0, -1)
	for face in [fwd, -fwd]:
		var h: Vector3 = face
		mb.tri(pts[0], pts[1], pts[3], root, root, mid, h)
		mb.tri(pts[0], pts[3], pts[2], root, mid, mid, h)
		mb.tri(pts[2], pts[3], pts[4], mid, mid, tip, h)
	return mb.build(true)

## Irregular faceted pebble (grit, clods, chips, droplets, crystal slivers).
func _mesh_grit(seed_value: int, jitter: float) -> ArrayMesh:
	var r := RandomNumberGenerator.new()
	r.seed = seed_value
	var mb := MB.new()
	var ring: Array[Vector3] = []
	var sides: int = 5
	for j in sides:
		var a: float = (float(j) + r.randf_range(-0.25, 0.25)) / sides * TAU
		var rad: float = 0.5 * r.randf_range(1.0 - jitter, 1.0 + jitter)
		ring.append(Vector3(cos(a) * rad, r.randf_range(-jitter, jitter) * 0.2, sin(a) * rad * 0.8))
	var top := Vector3(r.randf_range(-0.08, 0.08), 0.42, r.randf_range(-0.08, 0.08))
	var bot := Vector3(r.randf_range(-0.08, 0.08), -0.3, r.randf_range(-0.08, 0.08))
	for j in sides:
		var a0: Vector3 = ring[j]
		var a1: Vector3 = ring[(j + 1) % sides]
		var lit := Color(1.0, 1.0, 1.0)
		var shade := Color(0.72, 0.72, 0.74)
		var tone: float = r.randf_range(0.9, 1.05)
		var lt := Color(lit.r * tone, lit.g * tone, lit.b * tone)
		var cen_t: Vector3 = (a0 + a1 + top) / 3.0
		var cen_b: Vector3 = (a0 + a1 + bot) / 3.0
		mb.tri(a0, a1, top, lt, lt, lt, cen_t.normalized())
		mb.tri(a0, a1, bot, shade, shade, shade, cen_b.normalized())
	return mb.build(true)

## Flat tapered streak in XZ along +X (head) to -X (tail). Shader billboards it.
func _mesh_streak() -> ArrayMesh:
	var mb := MB.new()
	var head := Color(1.0, 1.0, 1.0, 1.0)
	var body := Color(1.0, 0.9, 0.75, 0.75)
	var tail := Color(1.0, 0.7, 0.5, 0.0)
	var h := Vector3(0.5, 0.0, 0.0)
	var l := Vector3(0.28, 0.0, 0.055)
	var rr := Vector3(0.28, 0.0, -0.055)
	var t := Vector3(-0.5, 0.0, 0.0)
	mb.tri(h, l, rr, head, body, body, Vector3.UP)
	mb.tri(l, t, rr, body, tail, body, Vector3.UP)
	return mb.build(false)

# ---------------------------------------------------------------- shaders

const RING_SHADER := """
shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, cull_back, fog_disabled;
// Surface ring. style 0 = water ripple (soft crest + faint trailing echo),
// style 1 = rune ring (fine outer band + dashed inner glyph band, slow turn).
varying vec2 info;
void vertex() {
	info = INSTANCE_CUSTOM.xy;
}
void fragment() {
	vec2 q = UV * 2.0 - 1.0;
	float r = length(q);
	float t = info.x;
	float w = mix(0.16, 0.05, t);
	float a = 0.0;
	vec3 col = COLOR.rgb;
	if (info.y < 0.5) {
		float crest = 1.0 - smoothstep(0.0, w, abs(r - 0.82));
		float echo = (1.0 - smoothstep(0.0, w * 0.8, abs(r - 0.58))) * 0.45 * smoothstep(0.1, 0.35, t);
		float lit = 1.0 - smoothstep(0.0, w * 0.35, abs(r - 0.84));
		a = max(crest * 0.7, echo);
		col = mix(col * 0.85, vec3(1.0), lit * 0.6);
	} else {
		float outer = 1.0 - smoothstep(0.0, 0.035, abs(r - 0.86));
		float ang = atan(q.y, q.x) + t * 0.9;
		float dash = step(0.42, fract(ang * 1.909859));
		float inner = (1.0 - smoothstep(0.0, 0.03, abs(r - 0.7))) * dash;
		float glow = (1.0 - smoothstep(0.0, 0.2, abs(r - 0.78))) * 0.18;
		a = max(max(outer, inner * 0.85), glow);
		col = mix(col, vec3(1.0), outer * 0.35);
	}
	a *= 1.0 - smoothstep(0.92, 0.99, r);
	ALBEDO = col;
	ALPHA = clamp(a * COLOR.a, 0.0, 1.0);
}
"""

const PUFF_SHADER := """
shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, cull_disabled, fog_disabled;
// Camera-facing soft puff with two smooth angular lobes; alpha is 0 before the quad edge.
varying vec2 vseed;
float hash21(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}
void vertex() {
	float s = length(MODEL_MATRIX[0].xyz);
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(INV_VIEW_MATRIX[0], INV_VIEW_MATRIX[1], INV_VIEW_MATRIX[2], MODEL_MATRIX[3]);
	VERTEX *= s;
	vec3 axis = normalize(MODEL_MATRIX[0].xyz);
	vseed = vec2(hash21(axis.xy * 17.3 + axis.z * 5.1), hash21(axis.yz * 11.7 + axis.x * 3.9));
}
void fragment() {
	vec2 q = UV * 2.0 - 1.0;
	float r = length(q);
	float ang = atan(q.y, q.x);
	float lobes = sin(ang * 2.0 + vseed.x * 6.2832) * 0.5 + sin(ang * 3.0 + vseed.y * 6.2832) * 0.5;
	float rr = r * (1.0 + lobes * 0.12);
	float body = 1.0 - smoothstep(0.35, 0.94, rr);
	float core = 1.0 - smoothstep(0.0, 0.9, rr);
	vec3 col = COLOR.rgb * (1.0 - 0.22 * smoothstep(0.2, 1.0, rr) - 0.1 * (0.5 - q.y * 0.5));
	float dither = (hash21(FRAGCOORD.xy) - 0.5) * (1.5 / 255.0);
	ALBEDO = col;
	ALPHA = clamp(body * body * (0.6 + 0.4 * core) * COLOR.a + dither * step(0.002, body), 0.0, 1.0);
}
"""

const SPARK_SHADER := """
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, fog_disabled;
// Tapered streak ribbon along instance X, facing the camera. Capped additive energy.
void vertex() {
	mat4 mv = VIEW_MATRIX * MODEL_MATRIX;
	vec3 centre = (mv * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
	vec3 axis = (mv * vec4(1.0, 0.0, 0.0, 0.0)).xyz;
	float full = max(length(axis), 0.0001);
	vec2 dir = axis.xy;
	float flat_len = length(dir);
	dir = flat_len > 0.00001 ? dir / flat_len : vec2(1.0, 0.0);
	float shown = max(flat_len, full * 0.3);
	vec2 perp = vec2(-dir.y, dir.x);
	vec3 pos = centre + vec3(dir * VERTEX.x * shown + perp * VERTEX.z * full, 0.0);
	POSITION = PROJECTION_MATRIX * vec4(pos, 1.0);
}
void fragment() {
	ALBEDO = COLOR.rgb * 1.4;
	ALPHA = clamp(COLOR.a, 0.0, 1.0);
}
"""

const GLINT_SHADER := """
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, fog_disabled;
// Four-point storybook star: tapered arms + soft core, per-instance in-plane rotation.
varying float vrot;
void vertex() {
	float s = length(MODEL_MATRIX[0].xyz);
	vec3 axis = normalize(MODEL_MATRIX[0].xyz);
	vrot = atan(axis.z, axis.x) * 0.5;
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(INV_VIEW_MATRIX[0], INV_VIEW_MATRIX[1], INV_VIEW_MATRIX[2], MODEL_MATRIX[3]);
	VERTEX *= s;
}
void fragment() {
	vec2 q = UV * 2.0 - 1.0;
	float c = cos(vrot);
	float sn = sin(vrot);
	q = vec2(c * q.x - sn * q.y, sn * q.x + c * q.y);
	float ax = abs(q.x);
	float ay = abs(q.y);
	float arm_h = (1.0 - smoothstep(0.0, 0.1 * (1.0 - ax) + 0.01, ay)) * (1.0 - smoothstep(0.2, 0.95, ax));
	float arm_v = (1.0 - smoothstep(0.0, 0.1 * (1.0 - ay) + 0.01, ax)) * (1.0 - smoothstep(0.2, 0.95, ay));
	float r = length(q);
	float core = 1.0 - smoothstep(0.0, 0.32, r);
	float halo = (1.0 - smoothstep(0.1, 0.7, r)) * 0.18;
	float s = max(max(arm_h, arm_v) * 0.85, max(core, halo));
	ALBEDO = mix(COLOR.rgb, vec3(1.0), core * 0.55) * 1.3;
	ALPHA = clamp(s * COLOR.a, 0.0, 1.0);
}
"""
