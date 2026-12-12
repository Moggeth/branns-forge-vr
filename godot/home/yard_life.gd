extends Node3D
## Yard life: the air and motion around Brann's forge.
## Swallow flocks over the gate garden, tumbling autumn leaves, dust in slanted forge
## shafts, and dusk fireflies in the portal garden. Five MultiMesh draw calls in total.
## Everything moves from `clock`, advanced only in _process, so captures are repeatable.

const SHADER_DIR := "res://home/"
const WIND_DIR := Vector3(0.94, 0.0, 0.34)
## Direction sunlight travels into the forge: from high on the left, down and to the right.
const SUN_TRAVEL := Vector3(0.78, -1.0, 0.28)
const FLOCKS: Array[int] = [3, 4, 3]
const LEAVES := 72
const DUST_PER_SHAFT := 26
const FIREFLIES := 64
const FLOCK_OFFSETS: Array[Vector2] = [Vector2(0, 0), Vector2(-0.9, 0.4), Vector2(0.9, -0.3), Vector2(-1.7, 0.7)]
## Lower end (y ~2.4, above eye height) of each forge shaft, width, depth, strength.
const SHAFTS: Array[Array] = [
	[Vector3(-3.55, 2.45, -4.30), 0.62, 0.42, 1.00],
	[Vector3(-2.60, 2.60, -3.95), 0.44, 0.34, 0.80],
	[Vector3(-1.85, 2.40, -4.65), 0.70, 0.46, 0.90],
	[Vector3(-4.45, 2.65, -3.55), 0.40, 0.30, 0.65],
	[Vector3(-1.10, 2.75, -3.25), 0.50, 0.36, 0.70],
	[Vector3(-3.10, 2.55, -5.30), 0.56, 0.40, 0.85],
]
const SHAFT_LENGTH := 3.6

@export_range(0.0, 1.0) var dusk := 0.85
@export_range(0.0, 2.0) var wind_strength := 1.0

var clock := 0.0
var rng := RandomNumberGenerator.new()
var birds := MultiMesh.new()
var leaves := MultiMesh.new()
var dust := MultiMesh.new()
var flies := MultiMesh.new()
var shafts := MultiMesh.new()
var materials: Array[ShaderMaterial] = []
var shaft_material: ShaderMaterial
var fly_material: ShaderMaterial
var bird_phase := PackedFloat32Array()
var leaf_pos := PackedVector3Array()
var leaf_axis := PackedVector3Array()
var leaf_angle := PackedFloat32Array()
var leaf_spin := PackedFloat32Array()
var leaf_fall := PackedFloat32Array()
var leaf_seed := PackedFloat32Array()
var leaf_timer := PackedFloat32Array()
var leaf_rest := PackedByteArray()


func _ready() -> void:
	rng.seed = 1212
	_build_birds()
	_build_leaves()
	_build_shafts_and_dust()
	_build_fireflies()
	_process(0.0)


func _process(delta: float) -> void:
	if not is_visible_in_tree():
		return
	clock += delta
	for m in materials:
		m.set_shader_parameter("yard_time", clock)
	fly_material.set_shader_parameter("strength", lerpf(0.22, 1.0, dusk))
	_update_birds(delta)
	_update_leaves(delta)


# ---------------------------------------------------------------- shared helpers

func _material(file: String) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = load(SHADER_DIR + file)
	materials.append(m)
	return m


func _instance(mm: MultiMesh, mat: ShaderMaterial, bounds: AABB, node_name: String) -> MultiMeshInstance3D:
	var mmi := MultiMeshInstance3D.new()
	mmi.name = node_name
	mmi.multimesh = mm
	mmi.material_override = mat
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mmi.custom_aabb = bounds
	add_child(mmi)
	return mmi


func _setup(mm: MultiMesh, mesh: Mesh, count: int, colors: bool = false) -> void:
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = colors
	mm.use_custom_data = true
	mm.mesh = mesh
	mm.instance_count = count


func _gust(x: float) -> float:
	return wind_strength * (0.85 + 0.3 * sin(clock * 0.41 - x * 0.12) + 0.18 * sin(clock * 1.13 + x * 0.3) + 0.1 * sin(clock * 2.7))


# ---------------------------------------------------------------- swallows

func _swallow_mesh() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var navy := Color(0.07, 0.11, 0.27)
	var ink := Color(0.04, 0.05, 0.11)
	var cream := Color(0.90, 0.82, 0.67)
	var rufous := Color(0.62, 0.20, 0.10)
	# Body: lofted spindle with beak, round head, deep chest and tapered rump.
	var prof: Array[Vector2] = [Vector2(0.0, 0.001), Vector2(0.06, 0.006), Vector2(0.14, 0.015), Vector2(0.24, 0.014),
		Vector2(0.38, 0.019), Vector2(0.60, 0.016), Vector2(0.82, 0.009), Vector2(1.0, 0.004)]
	var sides := 8
	var base := 0
	for ring in prof.size():
		var t := prof[ring].x
		var r := prof[ring].y
		var z := -0.10 + t * 0.18
		for k in sides:
			var a := TAU * float(k) / sides
			var up := sin(a)
			var c := navy.lerp(cream, smoothstep(0.15, -0.35, up))
			if up < 0.1 and t > 0.06 and t < 0.3:
				c = c.lerp(rufous, 0.85)
			if t < 0.12 and up > 0.2:
				c = rufous.lerp(navy, 0.4)
			if t < 0.07:
				c = ink
			st.set_color(c)
			st.set_uv(Vector2.ZERO)
			st.add_vertex(Vector3(cos(a) * r, up * r * 0.9 + 0.002 * sin(t * PI), z))
	for ring in prof.size() - 1:
		for k in sides:
			var a0 := base + ring * sides + k
			var a1 := base + ring * sides + (k + 1) % sides
			var b0 := a0 + sides
			var b1 := a1 + sides
			for idx in [a0, b0, a1, a1, b0, b1]:
				st.add_index(idx)
	base = prof.size() * sides
	# Wings: long swept crescents with camber, gull droop and darker primaries.
	var ns := 7
	var nc := 4
	for side in [1.0, -1.0]:
		for i in ns:
			var s := float(i) / (ns - 1)
			var x_le := 0.018 + 0.172 * s
			var z_le := -0.03 + 0.03 * s + 0.078 * s * s
			var chord := 0.058 * pow(1.0 - s, 0.6) + 0.004
			for j in nc:
				var cc := float(j) / (nc - 1)
				var y := 0.004 * sin(PI * cc) * (1.0 - 0.6 * s) + 0.012 * s - 0.016 * s * s
				st.set_color(navy.lerp(ink, s * 0.7 + cc * 0.2))
				st.set_uv(Vector2(maxf(s, 0.001), 0.0))
				st.add_vertex(Vector3(side * x_le, y, z_le + cc * chord * (1.0 - 0.12 * s)))
		for i in ns - 1:
			for j in nc - 1:
				var v0 := base + i * nc + j
				var v1 := v0 + 1
				var v2 := v0 + nc
				var v3 := v2 + 1
				var quad: Array = [v0, v1, v2, v2, v1, v3] if side > 0.0 else [v0, v2, v1, v1, v2, v3]
				for idx in quad:
					st.add_index(idx)
		base += ns * nc
	# Tail: a shallow fan with two long forked streamers.
	var fan: Array[Vector3] = [Vector3(-0.012, 0.0, 0.055), Vector3(0.012, 0.0, 0.055), Vector3(0.0, 0.0, 0.105),
		Vector3(-0.022, -0.001, 0.11), Vector3(0.022, -0.001, 0.11)]
	for p in fan:
		st.set_color(navy)
		st.set_uv(Vector2(0.0, (p.z - 0.055) * 5.0))
		st.add_vertex(p)
	for idx in [0, 2, 1, 0, 3, 2, 1, 2, 4]:
		st.add_index(base + idx)
	base += fan.size()
	var segs := 5
	for side in [1.0, -1.0]:
		for i in segs + 1:
			var f := float(i) / segs
			var cx: float = side * lerpf(0.010, 0.042, f * f * 0.6 + f * 0.4)
			var z := lerpf(0.07, 0.195, f)
			var w := lerpf(0.009, 0.0008, f)
			for e in [-1.0, 1.0]:
				st.set_color(navy.lerp(ink, f))
				st.set_uv(Vector2(0.0, f))
				st.add_vertex(Vector3(cx + e * w * 0.5, -0.002 * f, z))
		for i in segs:
			var v0 := base + i * 2
			for idx in [v0, v0 + 2, v0 + 1, v0 + 1, v0 + 2, v0 + 3]:
				st.add_index(idx)
		base += (segs + 1) * 2
	st.generate_normals()
	return st.commit()


func _build_birds() -> void:
	var total := 0
	for n in FLOCKS:
		total += n
	_setup(birds, _swallow_mesh(), total)
	bird_phase.resize(total)
	for i in total:
		bird_phase[i] = rng.randf()
	_instance(birds, _material("yard_swallow.gdshader"), AABB(Vector3(-24, 0, -8), Vector3(48, 20, 34)), "Swallows")


func _flock_path(f: int, t: float) -> Vector3:
	var k := float(f)
	var w := 0.42 + 0.06 * k
	var x := 12.0 * sin(t * w * 0.5 + k * 2.1) + 3.0 * sin(t * w * 1.15 + k)
	var z := 10.0 + 6.0 * sin(t * w * 0.68 + k * 1.3 + 0.7) + 1.5 * cos(t * w * 1.55)
	var high := 8.5 + 3.2 * sin(t * w * 0.45 + k * 2.7) + 0.8 * sin(t * w * 1.45)
	var dive := pow(maxf(0.0, sin(t * 0.11 + k * 2.3)), 14.0)
	return Vector3(x, lerpf(high, 3.0, dive), z)


func _update_birds(delta: float) -> void:
	var idx := 0
	for f in FLOCKS.size():
		for m in FLOCKS[f]:
			var t := clock - float(m) * 0.32
			var p0 := _flock_path(f, t - 0.05)
			var p1 := _flock_path(f, t)
			var p2 := _flock_path(f, t + 0.05)
			var vel := (p2 - p0) / 0.1
			var acc := (p2 - 2.0 * p1 + p0) / 0.0025
			var fwd := vel.normalized()
			var right := fwd.cross(Vector3.UP).normalized()
			var off := FLOCK_OFFSETS[m]
			var wobble := sin(clock * 1.3 + idx * 2.1) * 0.25
			var pos := p1 + right * (off.x * 1.2 + wobble) + Vector3.UP * (off.y + 0.15 * sin(clock * 0.9 + idx))
			var bank := clampf(acc.dot(right) * 0.12, -1.15, 1.15)
			var frame := Basis(fwd, bank) * Basis.looking_at(fwd, Vector3.UP)
			var burst := smoothstep(0.1, 0.6, sin(clock * 0.8 + idx * 1.7)) * 0.75
			var amp := clampf(0.2 + fwd.y * 2.4 + burst, 0.0, 1.0)
			var tuck := clampf(-fwd.y * 3.0, 0.0, 1.0)
			bird_phase[idx] = fposmod(bird_phase[idx] + delta * (6.2 + 2.2 * amp), 1.0)
			birds.set_instance_transform(idx, Transform3D(frame.scaled(Vector3.ONE * 1.25), pos))
			birds.set_instance_custom_data(idx, Color(bird_phase[idx], amp, tuck, float(idx) / 11.0))
			idx += 1


# ---------------------------------------------------------------- leaves

func _leaf_mesh() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var length := 0.078
	var width := 0.046
	var na := 7
	var nu := 5
	for i in na:
		var t := float(i) / (na - 1)
		var half := width * 0.5 * pow(sin(PI * clampf(t * 0.94 + 0.03, 0.0, 1.0)), 0.75)
		for j in nu:
			var u := lerpf(-1.0, 1.0, float(j) / (nu - 1))
			var y := 0.006 * absf(u) + 0.016 * (t - 0.5) * (t - 0.5) * 4.0 + 0.0018 * sin(t * 14.0) * absf(u)
			st.set_uv(Vector2(absf(u), t))
			st.add_vertex(Vector3(u * half, y - 0.004, (t - 0.5) * length))
	for i in na - 1:
		for j in nu - 1:
			var v0 := i * nu + j
			for idx in [v0, v0 + nu, v0 + 1, v0 + 1, v0 + nu, v0 + nu + 1]:
				st.add_index(idx)
	var b := na * nu
	for p in [Vector3(-0.0012, 0.0, -length * 0.5), Vector3(0.0012, 0.0, -length * 0.5),
			Vector3(-0.0008, 0.004, -length * 0.5 - 0.014), Vector3(0.0008, 0.004, -length * 0.5 - 0.014)]:
		st.set_uv(Vector2(0.0, 0.0))
		st.add_vertex(p)
	for idx in [0, 2, 1, 1, 2, 3]:
		st.add_index(b + idx)
	st.generate_normals()
	return st.commit()


func _build_leaves() -> void:
	_setup(leaves, _leaf_mesh(), LEAVES)
	leaf_angle.resize(LEAVES)
	leaf_spin.resize(LEAVES)
	leaf_fall.resize(LEAVES)
	leaf_seed.resize(LEAVES)
	leaf_timer.resize(LEAVES)
	leaf_pos.resize(LEAVES)
	leaf_axis.resize(LEAVES)
	leaf_rest.resize(LEAVES)
	for i in LEAVES:
		leaf_seed[i] = rng.randf()
		_spawn_leaf(i)
		var start := Vector3(rng.randf_range(-16.0, 16.0), rng.randf_range(0.0, 8.0), leaf_pos[i].z)
		leaf_pos[i] = start
		if start.y < 1.2:
			_land_leaf(i)
			leaf_timer[i] = rng.randf_range(1.0, 10.0)
	_instance(leaves, _material("yard_leaf.gdshader"), AABB(Vector3(-24, -1, -2), Vector3(48, 14, 26)), "WindLeaves")


func _spawn_leaf(i: int) -> void:
	leaf_pos[i] = Vector3(rng.randf_range(-21.0, -7.0), rng.randf_range(3.5, 9.5), rng.randf_range(2.5, 16.0))
	leaf_axis[i] = Vector3(rng.randf_range(-1, 1), rng.randf_range(-0.4, 0.4), rng.randf_range(-1, 1)).normalized()
	leaf_angle[i] = rng.randf() * TAU
	leaf_spin[i] = rng.randf_range(2.0, 5.5) * (1.0 if rng.randf() > 0.5 else -1.0)
	leaf_fall[i] = rng.randf_range(0.45, 0.85)
	leaf_rest[i] = 0


func _land_leaf(i: int) -> void:
	leaf_rest[i] = 1
	var p := leaf_pos[i]
	p.y = 0.012
	leaf_pos[i] = p
	leaf_timer[i] = rng.randf_range(5.0, 11.0)


func _update_leaves(delta: float) -> void:
	for i in LEAVES:
		var sd := leaf_seed[i]
		var p := leaf_pos[i]
		var g := _gust(p.x)
		var frame: Basis
		var size := 1.0
		if leaf_rest[i] == 0:
			var flutter := sin(clock * (1.4 + sd) + sd * 6.0)
			var side := Vector3(-WIND_DIR.z, 0.0, WIND_DIR.x) * 0.35 * sin(clock * 0.9 + sd * 9.0)
			p += (WIND_DIR * 1.35 * g + side + Vector3(0.0, -leaf_fall[i] * (0.75 + 0.45 * flutter), 0.0)) * delta
			leaf_angle[i] += leaf_spin[i] * delta * (0.6 + g)
			frame = Basis(leaf_axis[i], leaf_angle[i]) * Basis(Vector3.UP, sd * 6.0)
			leaf_pos[i] = p
			if p.y <= 0.012:
				_land_leaf(i)
		else:
			leaf_timer[i] -= delta
			if g > 1.2:
				leaf_pos[i] += WIND_DIR * (g - 1.2) * 2.4 * delta
			frame = Basis(Vector3.UP, sd * 20.0) * Basis(Vector3.RIGHT, 0.08 * sin(sd * 40.0))
			size = clampf(leaf_timer[i], 0.0, 1.0)
			if leaf_timer[i] <= 0.0:
				_spawn_leaf(i)
		if leaf_pos[i].x > 22.0 or leaf_pos[i].z > 20.0:
			_spawn_leaf(i)
		leaves.set_instance_transform(i, Transform3D(frame.scaled(Vector3.ONE * size * (0.85 + 0.35 * sd)), leaf_pos[i]))
		leaves.set_instance_custom_data(i, Color(sd, fposmod(sd * 7.31, 1.0), 0.0, float(leaf_rest[i])))


# ---------------------------------------------------------------- forge shafts and dust

func _build_shafts_and_dust() -> void:
	var box := BoxMesh.new()
	box.size = Vector3.ONE
	_setup(shafts, box, SHAFTS.size())
	var quad := QuadMesh.new()
	quad.size = Vector2.ONE
	_setup(dust, quad, SHAFTS.size() * DUST_PER_SHAFT)
	var toward_sun := -SUN_TRAVEL.normalized()
	var across := Vector3.UP.cross(toward_sun).normalized()
	var deep := across.cross(toward_sun).normalized()
	var n := 0
	for s in SHAFTS.size():
		var spec: Array = SHAFTS[s]
		var bottom: Vector3 = spec[0]
		var twist := Basis(toward_sun, rng.randf_range(-0.25, 0.25))
		var frame := Basis(twist * across * float(spec[1]), toward_sun * SHAFT_LENGTH, twist * deep * float(spec[2]))
		var xform := Transform3D(frame, bottom + toward_sun * SHAFT_LENGTH * 0.5)
		shafts.set_instance_transform(s, xform)
		shafts.set_instance_custom_data(s, Color(rng.randf(), float(spec[3]), 0, 0))
		for d in DUST_PER_SHAFT:
			var local := Vector3(rng.randf_range(-0.38, 0.38), rng.randf_range(-0.42, 0.34), rng.randf_range(-0.38, 0.38))
			var bright := (1.0 - absf(local.x) * 1.6) * (1.0 - absf(local.z) * 1.2) * float(spec[3])
			dust.set_instance_transform(n, Transform3D(Basis.IDENTITY, xform * local))
			dust.set_instance_custom_data(n, Color(rng.randf(), bright, rng.randf_range(0.7, 1.3), 0))
			n += 1
	shaft_material = _material("yard_shaft.gdshader")
	_instance(shafts, shaft_material, AABB(Vector3(-7, 1.5, -8), Vector3(9, 6, 7)), "ForgeShafts")
	var dust_mat := _material("yard_motes.gdshader")
	dust_mat.set_shader_parameter("tint", Color(1.0, 0.76, 0.42))
	dust_mat.set_shader_parameter("size", 0.014)
	dust_mat.set_shader_parameter("strength", 0.9)
	_instance(dust, dust_mat, AABB(Vector3(-7, 1.5, -8), Vector3(9, 6, 7)), "ShaftDust")


# ---------------------------------------------------------------- portal-garden fireflies

func _build_fireflies() -> void:
	var quad := QuadMesh.new()
	quad.size = Vector2.ONE
	_setup(flies, quad, FIREFLIES)
	for i in FIREFLIES:
		var pos := Vector3(rng.randf_range(-11.0, 11.0), rng.randf_range(0.35, 2.4), rng.randf_range(6.0, 14.0))
		flies.set_instance_transform(i, Transform3D(Basis.IDENTITY, pos))
		flies.set_instance_custom_data(i, Color(rng.randf(), rng.randf_range(0.55, 1.0), rng.randf_range(0.8, 1.25), 0))
	fly_material = _material("yard_motes.gdshader")
	fly_material.set_shader_parameter("firefly", 1.0)
	fly_material.set_shader_parameter("tint", Color(1.0, 0.78, 0.34))
	fly_material.set_shader_parameter("size", 0.086)
	_instance(flies, fly_material, AABB(Vector3(-13, -0.5, 4), Vector3(26, 4.5, 12)), "PortalFireflies")
