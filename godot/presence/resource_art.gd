extends RefCounted
## Brann's Forge: collectible resource miniatures.
## make(id) -> Node3D root (floor y=0, centred XZ, front +Z, <=0.176 m) with one
## MeshInstance3D child. Meshes and materials are generated once and cached.

const MATERIALS: Array[String] = ["rat_tail","lumber","stone","iron","apple","spore","crystal","haunted_bone","sky_bloom","ember_core"]
const EXTRAS: Array[String] = ["star_gem","star_iron","magical_seed"]
const MAX_DIM: float = 0.176
const SURFACES: Array[String] = ["matte","metal","gloss","glow"]

static var _meshes: Dictionary = {}
static var _mats: Dictionary = {}

static func normalize(id: String) -> String:
	var k: String = id.strip_edges().to_lower().replace(" ", "_").replace("-", "_")
	if k == "wood" or k == "woods" or k == "lumbers" or k == "planks":
		return "lumber"
	if k == "star_gems":
		return "star_gem"
	if MATERIALS.has(k) or EXTRAS.has(k):
		return k
	return "unknown"

static func make(id: String) -> Node3D:
	var key: String = normalize(id)
	var root: Node3D = Node3D.new()
	root.name = "Resource_" + key
	root.set_meta("kind", "resource_miniature")
	root.set_meta("resource", key)
	root.set_meta("requested_id", id)
	var mi: MeshInstance3D = MeshInstance3D.new()
	mi.name = "Mesh"
	mi.mesh = mesh_for(key)
	root.add_child(mi)
	return root

static func mesh_for(key: String) -> ArrayMesh:
	if _meshes.has(key):
		return _meshes[key]
	var s: Dictionary = {"surf": {}, "tv": 0.08}
	match key:
		"rat_tail": _rat_tail(s)
		"lumber": _lumber(s)
		"stone": _stone(s)
		"iron": _iron(s)
		"apple": _apple(s)
		"spore": _spore(s)
		"crystal": _crystal(s)
		"haunted_bone": _bone(s)
		"sky_bloom": _sky_bloom(s)
		"ember_core": _ember(s)
		"star_gem": _star_gem(s)
		"star_iron": _star_iron(s)
		"magical_seed": _seed(s)
		_: _sample(s)
	var m: ArrayMesh = _commit(s)
	_meshes[key] = m
	return m

# ---------------------------------------------------------------- builders

static func _rat_tail(s: Dictionary) -> void:
	var pts: Array = []
	var radii: Array = []
	var n: int = 44
	for i in n + 1:
		var t: float = float(i) / float(n)
		var ang: float = t * TAU * 1.55 + 0.4
		var rad: float = 0.060 - t * 0.032
		var y: float = 0.011 + t * 0.006
		if t > 0.82:
			var u: float = (t - 0.82) / 0.18
			y += u * u * 0.05
			rad += u * 0.012
		pts.append(Vector3(cos(ang) * rad, y, sin(ang) * rad))
		radii.append(0.0115 * (1.0 - t * 0.82) + 0.0012)
	_tube(s, "matte", pts, radii, 7, [Color("c98f86"), Color("b57b72"), Color("c4897f")])
	var p0: Vector3 = pts[0]
	var p1: Vector3 = pts[1]
	var back: Vector3 = (p0 - p1).normalized()
	# brass collar and fur tuft at the thick end
	_lathe(s, "metal", [Vector2(0.0128, -0.002), Vector2(0.0138, 0.0), Vector2(0.0138, 0.005), Vector2(0.0126, 0.007)], 9, _xb(p0, back), [Color("c9a168"), Color("e0bd7c"), Color("b08a50")])
	_lathe(s, "matte", [Vector2(0.0, 0.004), Vector2(0.0125, 0.006), Vector2(0.0165, 0.013), Vector2(0.012, 0.022), Vector2(0.0, 0.030)], 7, _xb(p0, back), [Color("6e5c50"), Color("8a7563"), Color("9e8a76"), Color("b3a08a")], 0.0022)
	# brass maker's tag in the coil heart, tied by twine
	_lathe(s, "metal", [Vector2(0.0, 0.0), Vector2(0.0165, 0.0), Vector2(0.0175, 0.002), Vector2(0.0165, 0.0045), Vector2(0.0, 0.0045)], 10, _xf(Vector3(0.002, 0.0, 0.0)), [Color("a88450"), Color("c9a168"), Color("d9b678"), Color("e6c88a")])
	_star(s, "metal", Vector3(0.002, 0.0045, 0.0), Vector3.UP, 0.009, 0.004, 4, 0.0016, Color("8a6a3a"))
	_tube(s, "matte", [p0 + Vector3(0.0, 0.004, 0.0), p0.lerp(Vector3(0.0, 0.012, 0.0), 0.5) + Vector3(0.0, 0.012, 0.0), Vector3(0.012, 0.006, 0.0)], [0.0018, 0.0018, 0.0016], 5, [Color("dcc596"), Color("c9ae7e")])

static func _lumber(s: Dictionary) -> void:
	var boards: Array = [
		[Vector3(-0.037, 0.009, 0.0), 0.150, Color("b07f4c"), 0.03],
		[Vector3(0.0, 0.009, 0.004), 0.158, Color("bc8a55"), -0.02],
		[Vector3(0.037, 0.009, -0.003), 0.146, Color("a87444"), 0.01],
		[Vector3(-0.0185, 0.0275, 0.002), 0.152, Color("c39461"), -0.04],
		[Vector3(0.0185, 0.0275, -0.002), 0.141, Color("b5834f"), 0.05],
	]
	for b in boards:
		var pos: Vector3 = b[0]
		var length: float = b[1]
		var c: Color = b[2]
		var yaw: float = b[3]
		var end_c: Color = Color("e6c592")
		var prof: Array = [Vector2(0.0, 0.0), Vector2(1.24, 0.0), Vector2(1.4142, 0.004)]
		var cols: Array = [end_c, c.lightened(0.18)]
		for k in 5:
			prof.append(Vector2(1.4142, 0.004 + (length - 0.008) * float(k + 1) / 5.0))
			cols.append(c if k % 2 == 0 else c.darkened(0.09))
		prof.append(Vector2(1.24, length))
		prof.append(Vector2(0.0, length))
		cols.append(c.lightened(0.18))
		cols.append(end_c)
		var basis: Basis = Basis.from_euler(Vector3(PI * 0.5, yaw, 0.0)) * Basis.from_scale(Vector3(0.0172, 1.0, 0.0090))
		var origin: Vector3 = pos - (basis * Vector3(0.0, length * 0.5, 0.0))
		_lathe(s, "matte", prof, 4, Transform3D(basis, origin), cols, 0.0, PI * 0.25)
	for z in [-0.046, 0.05]:
		var loop: Array = []
		var radii: Array = []
		for i in 21:
			var a: float = TAU * float(i) / 20.0
			var px: float = clampf(cos(a) * 0.075, -0.058, 0.058)
			var py: float = 0.0185 + clampf(sin(a) * 0.04, -0.0215, 0.0215)
			loop.append(Vector3(px, py, float(z) + sin(a * 3.0) * 0.0008))
			radii.append(0.0034)
		_tube(s, "matte", loop, radii, 5, [Color("dcc390"), Color("bfa16a")], false)
	# brass maker plate on the top boards
	_box(s, "metal", Vector3(0.0, 0.0365, 0.060), Vector3(0.016, 0.0018, 0.008), Vector3.ZERO, [Color("a88450"), Color("c9a168"), Color("e1c182")], 0.0006)
	for x in [-0.011, 0.011]:
		_lathe(s, "metal", [Vector2(0.0, 0.0), Vector2(0.0024, 0.0), Vector2(0.002, 0.0015), Vector2(0.0, 0.002)], 6, _xf(Vector3(float(x), 0.0383, 0.060)), [Color("8f6d3c")])

static func _stone(s: Dictionary) -> void:
	s["tv"] = 0.16
	_lathe(s, "matte", [Vector2(0.0, 0.0), Vector2(0.050, 0.0), Vector2(0.057, 0.012), Vector2(0.056, 0.040), Vector2(0.050, 0.056), Vector2(0.040, 0.064), Vector2(0.0, 0.066)], 6, _xf(Vector3(-0.006, 0.0, 0.0), Vector3(0.0, 0.35, 0.0), Vector3(1.18, 1.0, 0.86)), [Color("6f7a7d"), Color("8c9799"), Color("9aa4a3"), Color("a8b0ab"), Color("b6bdb5"), Color("c1c6bc")], 0.0055)
	# split chips at the foot
	_lathe(s, "matte", [Vector2(0.0, 0.0), Vector2(0.018, 0.0), Vector2(0.014, 0.014), Vector2(0.0, 0.020)], 4, _xf(Vector3(0.058, 0.0, 0.03), Vector3(0.0, 0.6, 0.15)), [Color("7c8689"), Color("9ea7a5"), Color("b1b8b0")], 0.003)
	_lathe(s, "matte", [Vector2(0.0, 0.0), Vector2(0.011, 0.0), Vector2(0.008, 0.008), Vector2(0.0, 0.011)], 3, _xf(Vector3(0.04, 0.0, 0.052), Vector3(0.0, 1.2, 0.0)), [Color("85908f"), Color("a7afab")], 0.002)
	# lichen patches
	for p in [Vector3(-0.03, 0.062, -0.012), Vector3(0.022, 0.06, 0.018), Vector3(-0.058, 0.03, 0.02)]:
		var up: Vector3 = Vector3.UP if p.y > 0.05 else Vector3(-0.8, 0.3, 0.4).normalized()
		_lathe(s, "matte", [Vector2(0.0, -0.002), Vector2(0.011, -0.001), Vector2(0.009, 0.0025), Vector2(0.0, 0.0035)], 7, _xb(p, up), [Color("7f9a4c"), Color("9db45e"), Color("b9c97a")], 0.0025)
	# carved mason's mark: raised hammer-and-star on the dressed top
	_star(s, "matte", Vector3(0.006, 0.0655, 0.004), Vector3.UP, 0.012, 0.005, 5, 0.002, Color("7a8483"))

static func _ingot(s: Dictionary, pos: Vector3, yaw: float, tilt: float) -> void:
	var prof: Array = [Vector2(0.0, 0.0), Vector2(1.4142, 0.0), Vector2(1.4142, 0.004), Vector2(1.30, 0.010), Vector2(1.14, 0.022), Vector2(1.04, 0.028), Vector2(0.0, 0.029)]
	var cols: Array = [Color("5f6a72"), Color("7e8a93"), Color("8e9aa3"), Color("a39a80"), Color("b8c1c6"), Color("aab4ba")]
	var basis: Basis = Basis.from_euler(Vector3(tilt, yaw, 0.0)) * Basis.from_scale(Vector3(0.050, 1.0, 0.021))
	_lathe(s, "metal", prof, 4, Transform3D(basis, pos), cols, 0.0006, PI * 0.25)

static func _iron(s: Dictionary) -> void:
	_ingot(s, Vector3(0.0, 0.0, -0.012), 0.0, 0.0)
	_ingot(s, Vector3(0.006, 0.029, 0.010), 0.62, 0.0)
	_ingot(s, Vector3(-0.006, 0.0, 0.034), -0.12, 0.0)
	var top: Vector3 = Vector3(0.006, 0.058, 0.010)
	_lathe(s, "metal", [Vector2(0.0, 0.0), Vector2(1.0, 0.0), Vector2(1.0, 0.0014), Vector2(0.82, 0.0024), Vector2(0.0, 0.0024)], 8, Transform3D(Basis.from_euler(Vector3(0.0, 0.62, 0.0)) * Basis.from_scale(Vector3(0.020, 1.0, 0.0105)), top), [Color("9c7a46"), Color("c9a168"), Color("e2c283"), Color("d4b072")])
	_star(s, "metal", top + Vector3(0.0, 0.0024, 0.0), Vector3.UP, 0.0062, 0.0026, 4, 0.0012, Color("8a6a3a"))

static func _apple(s: Dictionary) -> void:
	s["tv"] = 0.05
	_lathe(s, "gloss", [Vector2(0.0, 0.007), Vector2(0.012, 0.002), Vector2(0.026, 0.0), Vector2(0.042, 0.009), Vector2(0.053, 0.026), Vector2(0.056, 0.045), Vector2(0.051, 0.064), Vector2(0.039, 0.079), Vector2(0.022, 0.084), Vector2(0.010, 0.078), Vector2(0.0, 0.071)], 11, _xf(Vector3.ZERO, Vector3(0.0, 0.0, 0.05), Vector3(1.0, 1.0, 0.96)), [Color("8a6a2c"), Color("d2bf58"), Color("cfa043"), Color("d4723b"), Color("cc4a30"), Color("c23b2b"), Color("b8342a"), Color("c8492f"), Color("a83b2b"), Color("6f3522")], 0.0022)
	var stem: Array = [Vector3(0.0, 0.070, 0.0), Vector3(0.002, 0.088, 0.0), Vector3(0.007, 0.100, 0.001), Vector3(0.013, 0.105, 0.002)]
	_tube(s, "matte", stem, [0.0036, 0.0031, 0.0026, 0.0022], 6, [Color("6b4a32"), Color("7d5a3c")])
	var leaf_xf: Transform3D = Transform3D(_basis_y(Vector3(0.9, 0.35, 0.3)) * Basis.from_scale(Vector3(1.0, 1.0, 0.2)), Vector3(0.004, 0.092, 0.0))
	_lathe(s, "matte", [Vector2(0.0, 0.0), Vector2(0.010, 0.008), Vector2(0.013, 0.018), Vector2(0.009, 0.029), Vector2(0.0, 0.037)], 4, leaf_xf, [Color("5d8a36"), Color("74a344"), Color("86b552"), Color("98c260")])

static func _puff(s: Dictionary, c: Vector3, k: float, yaw: float) -> void:
	var xf: Transform3D = _xf(c, Vector3(0.0, yaw, 0.0), Vector3.ONE * k)
	_lathe(s, "matte", [Vector2(0.0, 0.0), Vector2(0.024, 0.0), Vector2(0.020, 0.014), Vector2(0.0, 0.016)], 8, xf, [Color("cdbd9f"), Color("e0d2b4")])
	_lathe(s, "matte", [Vector2(0.0, 0.010), Vector2(0.030, 0.008), Vector2(0.045, 0.024), Vector2(0.050, 0.045), Vector2(0.045, 0.067), Vector2(0.029, 0.082), Vector2(0.0, 0.087)], 9, xf, [Color("4f3f62"), Color("70558a"), Color("8f6bad"), Color("aa82c8"), Color("c09ddb"), Color("d4b8ea")], 0.0018)
	var spots: Array = [Vector2(0.3, 0.6), Vector2(1.6, 0.9), Vector2(2.6, 0.5), Vector2(3.7, 1.1), Vector2(4.6, 0.7), Vector2(5.5, 1.25), Vector2(1.0, 1.35), Vector2(3.2, 1.5)]
	for sp in spots:
		var th: float = sp.x + yaw
		var ph: float = sp.y
		var nrm: Vector3 = Vector3(sin(ph) * cos(th), cos(ph) * 1.2, sin(ph) * sin(th)).normalized()
		var p: Vector3 = c + Vector3(sin(ph) * cos(th) * 0.047, 0.048 + cos(ph) * 0.037, sin(ph) * sin(th) * 0.047) * k
		_lathe(s, "glow", [Vector2(0.0, -0.002), Vector2(0.0062, -0.001), Vector2(0.0045, 0.003), Vector2(0.0, 0.0045)], 5, Transform3D(_basis_y(nrm) * Basis.from_scale(Vector3.ONE * k), p), [Color("8fe6b8"), Color("b9f7d4"), Color("e4fff0")])

static func _spore(s: Dictionary) -> void:
	_lathe(s, "matte", [Vector2(0.0, 0.0), Vector2(0.064, 0.0), Vector2(0.068, 0.006), Vector2(0.052, 0.013), Vector2(0.0, 0.015)], 9, _xf(Vector3(0.004, 0.0, 0.0), Vector3.ZERO, Vector3(1.0, 1.0, 0.86)), [Color("4e6236"), Color("6f8a48"), Color("86a356"), Color("9bb866")], 0.004)
	_puff(s, Vector3(-0.008, 0.008, -0.004), 1.0, 0.0)
	_puff(s, Vector3(0.042, 0.009, 0.020), 0.46, 1.3)
	_puff(s, Vector3(0.028, 0.009, -0.038), 0.34, 2.4)

static func _shard(s: Dictionary, base: Vector3, dir: Vector3, r: float, h: float, spin: float) -> void:
	var xf: Transform3D = Transform3D(_basis_y(dir) * Basis(Vector3.UP, spin), base)
	_lathe(s, "gloss", [Vector2(0.0, -0.01), Vector2(r, -0.01), Vector2(r * 1.04, h * 0.4), Vector2(r, h)], 6, xf, [Color("7b62b8"), Color("9a80d8"), Color("b49cec")])
	_lathe(s, "glow", [Vector2(r, h), Vector2(r * 0.55, h + r * 0.9), Vector2(0.0, h + r * 1.7)], 6, xf, [Color("cdb8ff"), Color("f1e8ff")])

static func _crystal(s: Dictionary) -> void:
	s["tv"] = 0.12
	_lathe(s, "matte", [Vector2(0.0, 0.0), Vector2(0.050, 0.0), Vector2(0.056, 0.010), Vector2(0.046, 0.022), Vector2(0.020, 0.030), Vector2(0.0, 0.031)], 7, _xf(Vector3.ZERO, Vector3.ZERO, Vector3(1.0, 1.0, 0.85)), [Color("5c5866"), Color("706b7c"), Color("837e8e"), Color("948fa0"), Color("a39eaf")], 0.005)
	_shard(s, Vector3(-0.004, 0.018, -0.004), Vector3(-0.08, 1.0, -0.05), 0.0165, 0.078, 0.2)
	_shard(s, Vector3(0.016, 0.016, 0.004), Vector3(0.65, 0.9, 0.15), 0.0115, 0.046, 0.7)
	_shard(s, Vector3(-0.020, 0.016, 0.006), Vector3(-0.7, 0.85, 0.3), 0.012, 0.050, 1.1)
	_shard(s, Vector3(0.004, 0.016, -0.020), Vector3(0.2, 0.8, -0.65), 0.0095, 0.036, 0.4)
	_shard(s, Vector3(0.006, 0.014, 0.022), Vector3(0.15, 0.7, 0.8), 0.0075, 0.025, 0.9)

static func _bone(s: Dictionary) -> void:
	s["tv"] = 0.07
	var axis: Basis = Basis(Vector3(0.0, 0.0, 1.0), -PI * 0.5) * Basis.from_euler(Vector3(0.0, 0.25, 0.0))
	var c: Vector3 = Vector3(0.0, 0.017, 0.0)
	var yaw: Basis = Basis(Vector3.UP, 0.35)
	var b: Basis = yaw * axis
	_lathe(s, "matte", [Vector2(0.0, -0.064), Vector2(0.009, -0.062), Vector2(0.0125, -0.054), Vector2(0.010, -0.044), Vector2(0.0072, -0.032), Vector2(0.0062, -0.012), Vector2(0.006, 0.006), Vector2(0.0065, 0.026), Vector2(0.0078, 0.040), Vector2(0.0115, 0.052), Vector2(0.0125, 0.060), Vector2(0.0, 0.066)], 8, Transform3D(b, c), [Color("cbb68e"), Color("dccba4"), Color("e6dbbd"), Color("eae0c4"), Color("ded1b0"), Color("e9dfc3"), Color("e4d8b8"), Color("e8dec0"), Color("d8c79f"), Color("ccb88f"), Color("c2ad84")], 0.0012)
	var ax: Vector3 = b * Vector3.UP
	var side: Vector3 = b * Vector3(0.0, 0.0, 1.0)
	for e in [-0.057, 0.058]:
		for sg in [-1.0, 1.0]:
			var lobe: Vector3 = c + ax * float(e) + side * (0.0085 * float(sg))
			_lathe(s, "matte", _sph(0.0105, -0.0105, 5), 7, _xf(lobe, Vector3(0.3, float(e) * 9.0, 0.0)), [Color("d8c8a0"), Color("e8dec0"), Color("eee6cc"), Color("e0d3b1"), Color("cdb98f")], 0.001)
	for e in [-0.024, 0.022]:
		_lathe(s, "glow", [Vector2(0.0064, -0.0015), Vector2(0.0074, -0.0008), Vector2(0.0074, 0.0008), Vector2(0.0064, 0.0015)], 8, Transform3D(b, c + ax * float(e)), [Color("7ff0dc"), Color("c8fff4"), Color("7ff0dc")])
	# spirit wisp spiralling round the shaft, curling up into a ghost flame
	var pts: Array = []
	var radii: Array = []
	var n: int = 34
	for i in n + 1:
		var t: float = float(i) / float(n)
		var along: float = -0.044 + t * 0.086
		var a: float = t * TAU * 2.2
		var rr: float = 0.0135 + t * 0.004
		var p: Vector3 = c + ax * along + side * (cos(a) * rr) + Vector3.UP * (sin(a) * rr)
		if t > 0.8:
			var u: float = (t - 0.8) / 0.2
			p += Vector3.UP * (u * u * 0.035)
		pts.append(p)
		radii.append(0.0012 + 0.0018 * sin(t * PI))
	_tube(s, "glow", pts, radii, 5, [Color("8ff0e0"), Color("b5fbef")])
	var tip: Vector3 = pts[n]
	_lathe(s, "glow", [Vector2(0.0, -0.002), Vector2(0.0055, 0.003), Vector2(0.006, 0.008), Vector2(0.0035, 0.014), Vector2(0.0, 0.022)], 6, _xf(tip, Vector3(0.0, 0.0, -0.25)), [Color("7fe8d8"), Color("aaf7ec"), Color("d7fff8"), Color("f2fffc")])

static func _sky_bloom(s: Dictionary) -> void:
	s["tv"] = 0.05
	var clouds: Array = [[Vector3(0.0, 0.0, 0.0), 0.034], [Vector3(0.034, 0.0, 0.010), 0.024], [Vector3(-0.032, 0.0, 0.008), 0.026], [Vector3(0.006, 0.0, -0.030), 0.024], [Vector3(-0.010, 0.0, 0.032), 0.020]]
	for cl in clouds:
		var p: Vector3 = cl[0]
		var r: float = cl[1]
		_lathe(s, "matte", _sph(r, -r * 0.55, 5), 8, _xf(p, Vector3(0.0, r * 40.0, 0.0), Vector3(1.0, 0.62, 1.0)), [Color("b9cbe2"), Color("d5e2f2"), Color("eaf1fa"), Color("f6f9fd"), Color("ffffff")], 0.002)
	var ctr: Vector3 = Vector3(0.0, 0.026, 0.0)
	for i in 6:
		var a: float = TAU * float(i) / 6.0 + 0.2
		var out: Vector3 = Vector3(cos(a), 0.0, sin(a))
		var dir: Vector3 = (out * 0.78 + Vector3.UP * 0.62).normalized()
		var bas: Basis = _basis_facing(dir, out) * Basis.from_scale(Vector3(1.0, 1.0, 0.22))
		_lathe(s, "matte", [Vector2(0.0, 0.0), Vector2(0.012, 0.010), Vector2(0.016, 0.026), Vector2(0.011, 0.040), Vector2(0.0, 0.047)], 4, Transform3D(bas, ctr + out * 0.006), [Color("f4f8ff"), Color("cfe2ff"), Color("9fc6f3"), Color("78aaea")])
	for i in 5:
		var a: float = TAU * float(i) / 5.0 + 0.8
		var out: Vector3 = Vector3(cos(a), 0.0, sin(a))
		var dir: Vector3 = (out * 0.38 + Vector3.UP).normalized()
		var bas: Basis = _basis_facing(dir, out) * Basis.from_scale(Vector3(1.0, 1.0, 0.25))
		_lathe(s, "matte", [Vector2(0.0, 0.0), Vector2(0.009, 0.009), Vector2(0.010, 0.020), Vector2(0.0, 0.032)], 4, Transform3D(bas, ctr + out * 0.004), [Color("ffffff"), Color("e3efff"), Color("b8d6fa")])
	_lathe(s, "metal", _sph(0.0095, ctr.y - 0.002, 4), 9, _xf(Vector3.ZERO, Vector3.ZERO, Vector3(1.0, 0.8, 1.0)), [Color("c99a3c"), Color("e6bb55"), Color("f4d27a"), Color("fbe39c")])
	for i in 7:
		var a: float = TAU * float(i) / 7.0
		var tip: Vector3 = ctr + Vector3(cos(a) * 0.0072, 0.016 + float(i % 2) * 0.003, sin(a) * 0.0072)
		_tube(s, "matte", [ctr + Vector3(cos(a) * 0.003, 0.010, sin(a) * 0.003), tip], [0.0009, 0.0007], 4, [Color("f0e3b0")], false)
		_lathe(s, "glow", _sph(0.0019, -0.0019, 3), 5, _xf(tip), [Color("fff1b0"), Color("fffbe4")])

static func _ember(s: Dictionary) -> void:
	_lathe(s, "metal", [Vector2(0.0, 0.0), Vector2(0.031, 0.0), Vector2(0.034, 0.004), Vector2(0.033, 0.008), Vector2(0.024, 0.013), Vector2(0.0, 0.014)], 10, _xf(Vector3.ZERO), [Color("6b4a2a"), Color("a77d44"), Color("c9a168"), Color("b08a50"), Color("8f6b3c")])
	var c: Vector3 = Vector3(0.0, 0.050, 0.0)
	_lathe(s, "glow", _sph(0.0335, c.y - 0.0335, 7), 9, _xf(Vector3.ZERO), [Color("ff5a1a"), Color("ff7c2a"), Color("ffa040"), Color("ffc860"), Color("ffe08a"), Color("ffb347"), Color("ff8a30")])
	s["tv"] = 0.25
	_lathe(s, "matte", _sph(0.0355, c.y - 0.0355, 6), 7, _xf(Vector3.ZERO, Vector3(0.0, 0.4, 0.0)), [Color("2b201e"), Color("3c2b26"), Color("4a352d"), Color("3a2a25"), Color("54392d"), Color("33241f")], 0.0075)
	s["tv"] = 0.08
	for i in 3:
		var a: float = TAU * float(i) / 3.0 + 0.5
		var o: Vector3 = Vector3(cos(a), 0.0, sin(a))
		var pts: Array = [o * 0.026 + Vector3(0.0, 0.010, 0.0), o * 0.036 + Vector3(0.0, 0.026, 0.0), o * 0.037 + Vector3(0.0, 0.048, 0.0), o * 0.030 + Vector3(0.0, 0.068, 0.0), o * 0.021 + Vector3(0.0, 0.074, 0.0)]
		_tube(s, "metal", pts, [0.0045, 0.0042, 0.0036, 0.003, 0.0018], 6, [Color("c9a168"), Color("e0bd7c")])

static func _star_gem(s: Dictionary) -> void:
	var cush: Transform3D = Transform3D(Basis.from_scale(Vector3(0.046, 1.0, 0.046)), Vector3.ZERO)
	_lathe(s, "matte", [Vector2(0.0, 0.0), Vector2(1.20, 0.0), Vector2(1.40, 0.008), Vector2(1.36, 0.017), Vector2(1.05, 0.024), Vector2(0.0, 0.020)], 4, cush, [Color("6e2232"), Color("8e2f3e"), Color("a23a4a"), Color("b44c5a"), Color("9a3445")], 0.0, PI * 0.25)
	for i in 4:
		var a: float = TAU * float(i) / 4.0 + PI * 0.25
		var corner: Vector3 = Vector3(cos(a) * 0.063, 0.008, sin(a) * 0.063)
		_lathe(s, "metal", [Vector2(0.0, -0.008), Vector2(0.0045, -0.006), Vector2(0.0025, 0.0), Vector2(0.0035, 0.003), Vector2(0.0, 0.005)], 6, _xb(corner, Vector3(cos(a), 0.4, sin(a))), [Color("c99a3c"), Color("e6bb55"), Color("f4d27a"), Color("b8862f")])
	var gy: float = 0.012
	s["tv"] = 0.14
	_lathe(s, "gloss", [Vector2(0.0, gy), Vector2(0.030, gy + 0.026), Vector2(0.031, gy + 0.030), Vector2(0.021, gy + 0.040), Vector2(0.0, gy + 0.041)], 8, _xf(Vector3.ZERO, Vector3(0.0, 0.2, 0.0)), [Color("2a4fb8"), Color("6f9cff"), Color("4f80ee"), Color("a9c6ff")])
	s["tv"] = 0.06
	for i in 4:
		var a: float = TAU * float(i) / 4.0 + 0.2 + PI / 8.0
		var o: Vector3 = Vector3(cos(a), 0.0, sin(a))
		_tube(s, "metal", [o * 0.026 + Vector3(0.0, gy + 0.020, 0.0), o * 0.0325 + Vector3(0.0, gy + 0.028, 0.0), o * 0.027 + Vector3(0.0, gy + 0.036, 0.0)], [0.0022, 0.0024, 0.0016], 5, [Color("e6bb55"), Color("f4d27a")])
	_star(s, "glow", Vector3(0.0, gy + 0.041, 0.0), Vector3.UP, 0.0145, 0.006, 5, 0.0015, Color("fff3c4"))

static func _star_iron(s: Dictionary) -> void:
	s["tv"] = 0.18
	_lathe(s, "metal", [Vector2(0.0, 0.0), Vector2(0.036, 0.002), Vector2(0.054, 0.018), Vector2(0.052, 0.040), Vector2(0.034, 0.058), Vector2(0.0, 0.063)], 7, _xf(Vector3.ZERO, Vector3(0.0, 0.5, 0.06), Vector3(1.12, 1.0, 0.9)), [Color("3e4552"), Color("4f5868"), Color("5f6a7c"), Color("707c90"), Color("8592a6")], 0.0085)
	s["tv"] = 0.04
	var stars: Array = [[Vector3(0.0, 0.062, 0.0), Vector3(0.1, 1.0, 0.1), 0.014], [Vector3(0.050, 0.030, 0.012), Vector3(1.0, 0.25, 0.25), 0.010], [Vector3(-0.030, 0.040, 0.034), Vector3(-0.5, 0.5, 0.8), 0.009], [Vector3(-0.044, 0.026, -0.022), Vector3(-0.9, 0.2, -0.5), 0.008], [Vector3(0.012, 0.022, 0.044), Vector3(0.2, 0.15, 1.0), 0.007]]
	for st in stars:
		var p: Vector3 = st[0]
		var d: Vector3 = st[1]
		var r: float = st[2]
		_star(s, "glow", p, d.normalized(), r, r * 0.38, 4, r * 0.3, Color("d6ecff"))
	for p in [Vector3(0.024, 0.052, -0.02), Vector3(-0.02, 0.055, 0.016), Vector3(0.036, 0.044, 0.024)]:
		_lathe(s, "glow", _sph(0.002, -0.001, 3), 5, _xf(p), [Color("a9d4ff"), Color("eef7ff")])

static func _seed(s: Dictionary) -> void:
	for i in 2:
		var a: float = 0.5 + PI * float(i) + float(i) * 0.4
		var out: Vector3 = Vector3(cos(a), 0.0, sin(a))
		var bas: Basis = _basis_facing((out + Vector3.UP * 0.12).normalized(), Vector3.UP) * Basis.from_scale(Vector3(1.0, 1.0, 0.16))
		_lathe(s, "matte", [Vector2(0.0, 0.0), Vector2(0.018, 0.016), Vector2(0.022, 0.034), Vector2(0.014, 0.054), Vector2(0.0, 0.066)], 4, Transform3D(bas, out * 0.004 + Vector3(0.0, 0.002, 0.0)), [Color("4f7a34"), Color("679a42"), Color("7cb050"), Color("94c464")])
	var y0: float = 0.004
	_lathe(s, "matte", [Vector2(0.0, y0), Vector2(0.018, y0 - 0.001), Vector2(0.028, y0 + 0.006), Vector2(0.033, y0 + 0.016), Vector2(0.031, y0 + 0.024), Vector2(0.0, y0 + 0.02)], 12, _xf(Vector3.ZERO), [Color("5c4a2e"), Color("6b5a3a"), Color("7d6a46"), Color("8f7a52"), Color("5c4a2e")], 0.0016, 0.0, 0.0, 0.25)
	_lathe(s, "gloss", [Vector2(0.0, y0 + 0.012), Vector2(0.026, y0 + 0.014), Vector2(0.034, y0 + 0.030), Vector2(0.032, y0 + 0.050), Vector2(0.022, y0 + 0.068), Vector2(0.009, y0 + 0.080), Vector2(0.0, y0 + 0.084)], 12, _xf(Vector3.ZERO), [Color("b9783a"), Color("cf9248"), Color("dba357"), Color("d79a4c"), Color("c98a42"), Color("b97a3a")], 0.0, 0.0, 0.34, 0.22)
	var tip: Vector3 = Vector3(0.0, y0 + 0.083, 0.0)
	_lathe(s, "glow", [Vector2(0.0, -0.003), Vector2(0.006, 0.0), Vector2(0.004, 0.004), Vector2(0.0, 0.006)], 7, _xf(tip), [Color("a6f27a"), Color("d8ffb0"), Color("f4ffe4")])
	var sp: Array = [tip + Vector3(0.0, 0.004, 0.0), tip + Vector3(0.003, 0.014, 0.002), tip + Vector3(0.010, 0.022, 0.004), tip + Vector3(0.018, 0.024, 0.005)]
	_tube(s, "matte", sp, [0.0022, 0.002, 0.0017, 0.0013], 5, [Color("8ccc5a"), Color("a2dc6e")])
	for k in 2:
		var dir: Vector3 = Vector3(-0.8, 0.6, 0.3) if k == 0 else Vector3(0.7, 0.7, -0.4)
		var at: Vector3 = sp[1] if k == 0 else sp[2]
		_lathe(s, "matte", [Vector2(0.0, 0.0), Vector2(0.006, 0.006), Vector2(0.006, 0.012), Vector2(0.0, 0.017)], 4, Transform3D(_basis_y(dir.normalized()) * Basis.from_scale(Vector3(1.0, 1.0, 0.2)), at), [Color("7cc04e"), Color("9ad668"), Color("b8ea86")])

static func _sample(s: Dictionary) -> void:
	var w: Color = Color("a87a48")
	_box(s, "matte", Vector3(0.0, 0.0, 0.0), Vector3(0.042, 0.050, 0.034), Vector3.ZERO, [Color("7a5530"), w.lightened(0.1), w, w.lightened(0.12), Color("c79a62")], 0.003)
	_box(s, "matte", Vector3(0.0, 0.050, 0.0), Vector3(0.045, 0.012, 0.037), Vector3.ZERO, [Color("8a6038"), Color("b98a52"), Color("9f7040"), Color("c99c64"), Color("d4aa70")], 0.0025)
	for x in [-1.0, 1.0]:
		for z in [-1.0, 1.0]:
			_box(s, "metal", Vector3(0.0425 * float(x) - 0.0045 * float(x), 0.056, 0.035 * float(z) - 0.0045 * float(z)), Vector3(0.0075, 0.0085, 0.0075), Vector3.ZERO, [Color("a88450"), Color("c9a168"), Color("d9b678"), Color("e6c88a"), Color("e6c88a")], 0.001)
	var band: Array = []
	var bandr: Array = []
	for i in 21:
		var a: float = TAU * float(i) / 20.0
		band.append(Vector3(clampf(cos(a) * 0.07, -0.046, 0.046), 0.031 + clampf(sin(a) * 0.05, -0.033, 0.033), 0.0))
		bandr.append(0.0028)
	_tube(s, "matte", band, bandr, 5, [Color("dcc390"), Color("bfa16a")], false)
	var bandz: Array = []
	for i in 21:
		var a: float = TAU * float(i) / 20.0
		bandz.append(Vector3(0.0, 0.031 + clampf(sin(a) * 0.05, -0.0335, 0.0335), clampf(cos(a) * 0.06, -0.0385, 0.0385)))
	_tube(s, "matte", bandz, bandr, 5, [Color("d4b985"), Color("b8995f")], false)
	# wax seal on the front face (+Z) where the twine crosses
	var seal: Transform3D = Transform3D(_basis_y(Vector3(0.0, 0.0, 1.0)) * Basis(Vector3.UP, 0.3), Vector3(0.0, 0.031, 0.0385))
	_lathe(s, "gloss", [Vector2(0.0, 0.0), Vector2(0.013, 0.0), Vector2(0.0145, 0.002), Vector2(0.0125, 0.0045), Vector2(0.009, 0.005), Vector2(0.0, 0.0045)], 11, seal, [Color("7e1a20"), Color("b0282e"), Color("c4363a"), Color("a52429"), Color("8a1c22")], 0.0012)
	_star(s, "gloss", Vector3(0.0, 0.031, 0.0425), Vector3(0.0, 0.0, 1.0), 0.0065, 0.0027, 5, 0.0012, Color("d04a48"))

# ---------------------------------------------------------------- mesh kit

static func _h(p: Vector3) -> float:
	return fposmod(sin(p.dot(Vector3(127.1, 311.7, 74.7)) * 100.0) * 43758.5453, 1.0)

static func _xf(pos: Vector3, rot: Vector3 = Vector3.ZERO, scl: Vector3 = Vector3.ONE) -> Transform3D:
	return Transform3D(Basis.from_euler(rot) * Basis.from_scale(scl), pos)

static func _basis_y(dir: Vector3) -> Basis:
	var y: Vector3 = dir.normalized()
	var ref: Vector3 = Vector3.UP if absf(y.y) < 0.92 else Vector3(1.0, 0.0, 0.0)
	var x: Vector3 = ref.cross(y).normalized()
	var z: Vector3 = x.cross(y)
	return Basis(x, y, z)

## Y along dir, local Z (flat-axis of a squashed lathe) roughly facing `face`.
static func _basis_facing(dir: Vector3, face: Vector3) -> Basis:
	var y: Vector3 = dir.normalized()
	var z: Vector3 = (face - y * face.dot(y))
	if z.length_squared() < 1e-8:
		return _basis_y(y)
	z = z.normalized()
	var x: Vector3 = y.cross(z)
	return Basis(x, y, z)

static func _xb(pos: Vector3, dir: Vector3) -> Transform3D:
	return Transform3D(_basis_y(dir), pos)

static func _sph(r: float, y0: float, steps: int) -> Array:
	var out: Array = []
	for i in steps + 1:
		var t: float = PI * float(i) / float(steps)
		out.append(Vector2(sin(t) * r, y0 + r - cos(t) * r))
	return out

static func _surf(s: Dictionary, surf: String) -> Dictionary:
	var all: Dictionary = s["surf"]
	if not all.has(surf):
		all[surf] = {"v": [], "n": [], "c": []}
	return all[surf]

## Appends one flat triangle; a,b,c must be clockwise seen from outside.
static func _tri(s: Dictionary, surf: String, a: Vector3, b: Vector3, c: Vector3, col: Color) -> void:
	var n: Vector3 = (c - a).cross(b - a)
	if n.length_squared() < 1e-20:
		return
	n = n.normalized()
	var tv: float = s["tv"]
	var f: float = 1.0 + (_h((a + b + c) * 33.3) - 0.5) * tv
	var cc: Color = Color(clampf(col.r * f, 0.0, 1.0), clampf(col.g * f, 0.0, 1.0), clampf(col.b * f, 0.0, 1.0), 1.0)
	var d: Dictionary = _surf(s, surf)
	var v: Array = d["v"]
	var nn: Array = d["n"]
	var cl: Array = d["c"]
	v.append(a); v.append(b); v.append(c)
	nn.append(n); nn.append(n); nn.append(n)
	cl.append(cc); cl.append(cc); cl.append(cc)

## Triangle oriented so its normal faces `out`.
static func _tri_o(s: Dictionary, surf: String, a: Vector3, b: Vector3, c: Vector3, col: Color, out: Vector3) -> void:
	if (c - a).cross(b - a).dot(out) < 0.0:
		_tri(s, surf, a, c, b, col)
	else:
		_tri(s, surf, a, b, c, col)

## Surface of revolution. Profile Vector2(radius, y) authored bottom -> top.
static func _lathe(s: Dictionary, surf: String, prof: Array, sides: int, xf: Transform3D, cols: Array, jit: float = 0.0, phase: float = 0.0, twist: float = 0.0, alt: float = 0.0) -> void:
	var rings: Array = []
	for i in prof.size():
		var pr: Vector2 = prof[i]
		var ring: Array = []
		for j in sides:
			var a: float = phase + TAU * float(j) / float(sides) + twist * float(i)
			var lp: Vector3 = Vector3(cos(a) * pr.x, pr.y, sin(a) * pr.x)
			if jit > 0.0 and pr.x > 0.00001:
				lp += Vector3(_h(lp) - 0.5, (_h(lp + Vector3(0.31, 0.17, 0.03)) - 0.5) * 0.6, _h(lp + Vector3(0.07, 0.53, 0.29)) - 0.5) * (jit * 2.0)
			ring.append(xf * lp)
		rings.append(ring)
	for i in prof.size() - 1:
		var col: Color = cols[mini(i, cols.size() - 1)]
		var r0: Array = rings[i]
		var r1: Array = rings[i + 1]
		for j in sides:
			var k: int = (j + 1) % sides
			var cc: Color = col
			if alt > 0.0 and j % 2 == 1:
				cc = col.darkened(alt)
			_tri(s, surf, r0[j], r0[k], r1[j], cc)
			_tri(s, surf, r0[k], r1[k], r1[j], cc)

## Swept tube along a polyline (parallel-transport frames). cols cycle per segment.
static func _tube(s: Dictionary, surf: String, pts: Array, radii: Array, sides: int, cols: Array, caps: bool = true) -> void:
	var n: int = pts.size()
	if n < 2:
		return
	var rings: Array = []
	var x: Vector3 = Vector3.ZERO
	var dirs: Array = []
	for i in n:
		var p: Vector3 = pts[i]
		var pa: Vector3 = pts[maxi(i - 1, 0)]
		var pb: Vector3 = pts[mini(i + 1, n - 1)]
		var d: Vector3 = (pb - pa).normalized()
		if i == 0:
			var ref: Vector3 = Vector3.UP if absf(d.y) < 0.9 else Vector3(1.0, 0.0, 0.0)
			x = ref.cross(d).normalized()
		else:
			x = (x - d * x.dot(d)).normalized()
		var z: Vector3 = x.cross(d)
		var r: float = radii[mini(i, radii.size() - 1)]
		var ring: Array = []
		for j in sides:
			var a: float = TAU * float(j) / float(sides)
			ring.append(p + (x * cos(a) + z * sin(a)) * r)
		rings.append(ring)
		dirs.append(d)
	for i in n - 1:
		var col: Color = cols[i % cols.size()]
		var r0: Array = rings[i]
		var r1: Array = rings[i + 1]
		for j in sides:
			var k: int = (j + 1) % sides
			_tri(s, surf, r0[j], r0[k], r1[j], col)
			_tri(s, surf, r0[k], r1[k], r1[j], col)
	if caps:
		var c0: Color = cols[0]
		var c1: Color = cols[(n - 2) % cols.size()]
		var ra: Array = rings[0]
		var rb: Array = rings[n - 1]
		var da: Vector3 = dirs[0]
		var db: Vector3 = dirs[n - 1]
		var pa0: Vector3 = pts[0]
		var pb0: Vector3 = pts[n - 1]
		for j in sides:
			var k: int = (j + 1) % sides
			_tri_o(s, surf, pa0, ra[j], ra[k], c0, -da)
			_tri_o(s, surf, pb0, rb[j], rb[k], c1, db)

## Bevelled box from a 4-sided lathe; pos = bottom centre, half = (hx, height, hz).
static func _box(s: Dictionary, surf: String, pos: Vector3, half: Vector3, rot: Vector3, cols: Array, bev: float) -> void:
	var h: float = half.y
	var prof: Array = [Vector2(0.0, 0.0), Vector2(1.25, 0.0), Vector2(1.4142, bev), Vector2(1.4142, h - bev), Vector2(1.25, h), Vector2(0.0, h)]
	var basis: Basis = Basis.from_euler(rot) * Basis.from_scale(Vector3(half.x, 1.0, half.z))
	_lathe(s, surf, prof, 4, Transform3D(basis, pos), cols, 0.0, PI * 0.25)

## Faceted pyramid star badge; centre on the surface, facing `nrm`.
static func _star(s: Dictionary, surf: String, c: Vector3, nrm: Vector3, r_out: float, r_in: float, points: int, t: float, col: Color) -> void:
	var b: Basis = _basis_y(nrm)
	var up: Vector3 = b * Vector3.UP
	var top: Array = []
	var bot: Array = []
	var cnt: int = points * 2
	for k in cnt:
		var a: float = PI * float(k) / float(points) + PI * 0.5
		var r: float = r_out if k % 2 == 0 else r_in
		var lp: Vector3 = Vector3(cos(a) * r, 0.0, sin(a) * r)
		top.append(c + b * (lp + Vector3(0.0, t * 0.5, 0.0)))
		bot.append(c + b * (lp - Vector3(0.0, t * 0.5, 0.0)))
	var apex: Vector3 = c + up * (t * 1.6)
	var base: Vector3 = c - up * (t * 0.5)
	var hi: Color = col.lightened(0.18)
	for k in cnt:
		var m: int = (k + 1) % cnt
		var ta: Vector3 = top[k]
		var tb: Vector3 = top[m]
		var ba: Vector3 = bot[k]
		var bb: Vector3 = bot[m]
		var mid: Vector3 = (ta + tb) * 0.5 - c
		var side_out: Vector3 = mid - up * mid.dot(up)
		_tri_o(s, surf, apex, ta, tb, hi if k % 2 == 0 else col, up)
		_tri_o(s, surf, base, ba, bb, col.darkened(0.2), -up)
		_tri_o(s, surf, ta, ba, tb, col.darkened(0.08), side_out)
		_tri_o(s, surf, tb, ba, bb, col.darkened(0.08), side_out)

static func _mat(kind: String) -> StandardMaterial3D:
	if _mats.has(kind):
		return _mats[kind]
	var m: StandardMaterial3D = StandardMaterial3D.new()
	m.resource_name = "resource_art_" + kind
	m.vertex_color_use_as_albedo = true
	m.vertex_color_is_srgb = true
	match kind:
		"metal":
			m.metallic = 0.85
			m.roughness = 0.34
		"gloss":
			m.metallic = 0.0
			m.roughness = 0.16
			m.metallic_specular = 0.75
		"glow":
			m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		_:
			m.metallic = 0.0
			m.roughness = 0.86
	_mats[kind] = m
	return m

static func _commit(s: Dictionary) -> ArrayMesh:
	var all: Dictionary = s["surf"]
	var lo: Vector3 = Vector3(INF, INF, INF)
	var hi: Vector3 = Vector3(-INF, -INF, -INF)
	for key in SURFACES:
		if not all.has(key):
			continue
		var d: Dictionary = all[key]
		for pv in d["v"]:
			var p: Vector3 = pv
			lo = lo.min(p)
			hi = hi.max(p)
	var mesh: ArrayMesh = ArrayMesh.new()
	if lo.x == INF:
		return mesh
	var size: Vector3 = hi - lo
	var biggest: float = maxf(size.x, maxf(size.y, size.z))
	var k: float = minf(1.0, MAX_DIM / maxf(biggest, 0.0001))
	var off: Vector3 = Vector3((lo.x + hi.x) * 0.5, lo.y, (lo.z + hi.z) * 0.5)
	for key in SURFACES:
		if not all.has(key):
			continue
		var d: Dictionary = all[key]
		var src: Array = d["v"]
		var verts: PackedVector3Array = PackedVector3Array()
		verts.resize(src.size())
		for i in src.size():
			var p: Vector3 = src[i]
			verts[i] = (p - off) * k
		var arrays: Array = []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = verts
		arrays[Mesh.ARRAY_NORMAL] = PackedVector3Array(d["n"])
		arrays[Mesh.ARRAY_COLOR] = PackedColorArray(d["c"])
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		mesh.surface_set_material(mesh.get_surface_count() - 1, _mat(key))
	return mesh
