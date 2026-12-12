extends RefCounted
# Brann's Forge - hero discovery props. Procedural ArrayMesh, vertex coloured,
# two surfaces max per rigid assembly (matte + luminous). Y up, front +Z, metres.

class M:
	var st: SurfaceTool
	var gl: SurfaceTool
	var ns: int = 0
	var ng: int = 0
	var glow: bool = false

	func _init() -> void:
		st = SurfaceTool.new()
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		gl = SurfaceTool.new()
		gl.begin(Mesh.PRIMITIVE_TRIANGLES)

	func tri(a: Vector3, b: Vector3, c: Vector3, na: Vector3, nb: Vector3, nc: Vector3, ca: Color, cb: Color, cc: Color) -> void:
		var t: SurfaceTool = st
		if glow:
			t = gl
			ng += 3
		else:
			ns += 3
		# Godot front faces are clockwise: outward normal = (c-a) x (b-a).
		if (c - a).cross(b - a).dot(na + nb + nc) < 0.0:
			var tv: Vector3 = b
			b = c
			c = tv
			var tn: Vector3 = nb
			nb = nc
			nc = tn
			var tc: Color = cb
			cb = cc
			cc = tc
		t.set_color(ca); t.set_normal(na); t.add_vertex(a)
		t.set_color(cb); t.set_normal(nb); t.add_vertex(b)
		t.set_color(cc); t.set_normal(nc); t.add_vertex(c)

	func box(xf: Transform3D, size: Vector3, col: Color) -> void:
		var h: Vector3 = size * 0.5
		for ax in range(3):
			for s in [-1.0, 1.0]:
				var sf: float = s
				var nloc: Vector3 = Vector3.ZERO
				nloc[ax] = sf
				var u: Vector3 = Vector3.ZERO
				var v: Vector3 = Vector3.ZERO
				u[(ax + 1) % 3] = 1.0
				v[(ax + 2) % 3] = 1.0
				var c0: Vector3 = nloc * h
				var p: Array[Vector3] = []
				for k in [Vector2(-1, -1), Vector2(1, -1), Vector2(1, 1), Vector2(-1, 1)]:
					var kv: Vector2 = k
					p.append(xf * (c0 + u * h * kv.x + v * h * kv.y))
				var nw: Vector3 = (xf.basis * nloc).normalized()
				var cf: Color = col.darkened(0.12 * (1.0 - nloc.y) * 0.5)
				tri(p[0], p[1], p[2], nw, nw, nw, cf, cf, cf)
				tri(p[0], p[2], p[3], nw, nw, nw, cf, cf, cf)

	func lathe(xf: Transform3D, prof: PackedVector2Array, seg: int, cols: PackedColorArray, flat: bool = false, jit: float = 0.0, seed: int = 0) -> void:
		var n: int = prof.size()
		for i in range(n - 1):
			var p0: Vector2 = prof[i]
			var p1: Vector2 = prof[i + 1]
			var t2: Vector2 = p1 - p0
			var n2: Vector2 = Vector2(t2.y, -t2.x).normalized()
			var c0: Color = cols[mini(i, cols.size() - 1)]
			var c1: Color = cols[mini(i + 1, cols.size() - 1)]
			for j in range(seg):
				var a0: float = TAU * float(j) / float(seg)
				var a1: float = TAU * float(j + 1) / float(seg)
				var v00: Vector3 = _lp(xf, p0, a0, jit, seed, i, j, seg)
				var v01: Vector3 = _lp(xf, p0, a1, jit, seed, i, j + 1, seg)
				var v10: Vector3 = _lp(xf, p1, a0, jit, seed, i + 1, j, seg)
				var v11: Vector3 = _lp(xf, p1, a1, jit, seed, i + 1, j + 1, seg)
				var m0: Vector3 = (xf.basis * Vector3(cos(a0) * n2.x, n2.y, sin(a0) * n2.x)).normalized()
				var m1: Vector3 = (xf.basis * Vector3(cos(a1) * n2.x, n2.y, sin(a1) * n2.x)).normalized()
				if flat:
					var f: Vector3 = (m0 + m1).normalized()
					m0 = f
					m1 = f
				tri(v00, v10, v11, m0, m0, m1, c0, c1, c1)
				tri(v00, v11, v01, m0, m1, m1, c0, c1, c0)

	func _lp(xf: Transform3D, p: Vector2, ang: float, jit: float, seed: int, i: int, j: int, seg: int) -> Vector3:
		var s: float = 1.0 + jit * (H.h(seed + i * 31 + (j % seg) * 7) - 0.5) * 2.0
		return xf * Vector3(cos(ang) * p.x * s, p.y, sin(ang) * p.x * s)

	func cyl(a: Vector3, b: Vector3, r0: float, r1: float, seg: int, col: Color, flat: bool = false) -> void:
		var hgt: float = a.distance_to(b)
		lathe(H.frame(a, b), PackedVector2Array([Vector2(0, 0), Vector2(r0, 0), Vector2(r1, hgt), Vector2(0, hgt)]), seg, PackedColorArray([col.darkened(0.15), col.darkened(0.15), col, col]), flat)

	func gem(xf: Transform3D, r: float, h: float, sides: int, col: Color, seed: int) -> void:
		var tip: Color = col.lightened(0.45)
		lathe(xf, PackedVector2Array([Vector2(0, -h * 0.5), Vector2(r * 0.8, -h * 0.34), Vector2(r, h * 0.18), Vector2(r * 0.55, h * 0.38), Vector2(0, h * 0.5)]), sides, PackedColorArray([col.darkened(0.35), col.darkened(0.1), col, tip, tip]), true, 0.18, seed)

	func rock(c: Vector3, r: float, col: Color, seed: int) -> void:
		var xf: Transform3D = Transform3D(Basis(Vector3.UP, H.h(seed) * TAU), c)
		lathe(xf, PackedVector2Array([Vector2(0, -r * 0.7), Vector2(r * 0.8, -r * 0.45), Vector2(r, r * 0.1), Vector2(r * 0.6, r * 0.6), Vector2(0, r * 0.75)]), 5, PackedColorArray([col.darkened(0.4), col.darkened(0.2), col, col.lightened(0.15), col.lightened(0.25)]), true, 0.3, seed)

	func commit(parent: Node3D, pos: Vector3, nm: String) -> MeshInstance3D:
		var mesh: ArrayMesh = ArrayMesh.new()
		if ns > 0:
			st.commit(mesh)
			var m: StandardMaterial3D = StandardMaterial3D.new()
			m.vertex_color_use_as_albedo = true
			m.roughness = 0.72
			m.metallic_specular = 0.35
			mesh.surface_set_material(mesh.get_surface_count() - 1, m)
		if ng > 0:
			gl.commit(mesh)
			var sh: Shader = Shader.new()
			sh.code = "shader_type spatial;\nvoid fragment(){ ALBEDO = COLOR.rgb; EMISSION = pow(COLOR.rgb, vec3(2.2)) * 0.48; ROUGHNESS = 0.16; SPECULAR = 0.8; float f = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.0); EMISSION += COLOR.rgb * f * 0.8; }\n"
			var g: ShaderMaterial = ShaderMaterial.new()
			g.shader = sh
			mesh.surface_set_material(mesh.get_surface_count() - 1, g)
		var mi: MeshInstance3D = MeshInstance3D.new()
		mi.name = nm
		mi.mesh = mesh
		parent.add_child(mi)
		mi.position = pos
		return mi


class H:
	static func h(i: int) -> float:
		var x: float = sin(float(i) * 12.9898 + 78.233) * 43758.5453
		return x - floorf(x)

	static func frame(a: Vector3, b: Vector3) -> Transform3D:
		var y: Vector3 = (b - a).normalized()
		var ref: Vector3 = Vector3.RIGHT
		if absf(y.x) > 0.9:
			ref = Vector3.BACK
		var z: Vector3 = ref.cross(y).normalized()
		var x: Vector3 = y.cross(z).normalized()
		return Transform3D(Basis(x, y, z), a)

	static func at(p: Vector3, yaw: float = 0.0, pitch: float = 0.0, roll: float = 0.0) -> Transform3D:
		return Transform3D(Basis.from_euler(Vector3(pitch, yaw, roll)), p)


const OAK := Color("8a6440")
const OAK_D := Color("5c4129")
const IRON := Color("3d4148")
const BRASS := Color("c99a4a")
const STONE := Color("8d8a80")


# ---------------------------------------------------------------- ore wagon
# Wheel radius 0.23 m. Positive rotate_x(dz / 0.23) rolls forward toward +Z.
static func cart(n: Node3D, track_root: Node3D, origin: Vector3, crystal: bool) -> Array:
	var t: M = M.new()
	for k in range(10):
		var z: float = -1.5 + float(k) * 0.52
		var sc: Color = OAK_D.lerp(Color("4a3a2c"), H.h(k + 3))
		t.box(H.at(Vector3((H.h(k) - 0.5) * 0.06, 0.035, z), (H.h(k + 9) - 0.5) * 0.08), Vector3(1.32, 0.07, 0.17), sc)
		for sx in [-1.0, 1.0]:
			var sxf: float = sx
			t.box(H.at(Vector3(sxf * 0.48, 0.078, z)), Vector3(0.16, 0.016, 0.12), IRON.darkened(0.2))
			t.box(H.at(Vector3(sxf * 0.56, 0.09, z + 0.03)), Vector3(0.025, 0.03, 0.025), IRON)
	for sx in [-1.0, 1.0]:
		var sxf2: float = sx
		t.box(H.at(Vector3(sxf2 * 0.48, 0.095, 0.8)), Vector3(0.09, 0.018, 4.8), IRON.darkened(0.25))
		t.box(H.at(Vector3(sxf2 * 0.48, 0.112, 0.8)), Vector3(0.022, 0.024, 4.8), IRON)
		t.box(H.at(Vector3(sxf2 * 0.48, 0.131, 0.8)), Vector3(0.05, 0.018, 4.8), Color("8c9198"))
	# end stop buffer at far end
	t.box(H.at(Vector3(0, 0.2, 3.25)), Vector3(1.2, 0.16, 0.16), OAK)
	for sx in [-0.5, 0.5]:
		var sxf3: float = sx
		t.cyl(Vector3(sxf3, 0.0, 3.3), Vector3(sxf3, 0.3, 3.3), 0.06, 0.05, 6, OAK_D, true)
	t.commit(track_root, origin, "OreTrack")

	var b: M = M.new()
	var ore: Color = Color("e6bc58")
	if crystal:
		ore = Color("79deec")
	# chassis and floor
	for sx in [-0.36, 0.36]:
		var cx: float = sx
		b.box(H.at(Vector3(cx, 0.56, 0)), Vector3(0.1, 0.1, 1.42), OAK_D)
	for z in [-0.48, 0.48]:
		var az: float = z
		b.cyl(Vector3(-0.44, 0.37, az), Vector3(0.44, 0.37, az), 0.035, 0.035, 8, IRON)
		for sx in [-0.36, 0.36]:
			var bx: float = sx
			b.box(H.at(Vector3(bx, 0.45, az)), Vector3(0.12, 0.16, 0.14), IRON.lightened(0.1))
	b.box(H.at(Vector3(0, 0.65, 0)), Vector3(1.12, 0.07, 1.34), OAK.darkened(0.1))
	# flared plank walls: sides
	for sx in [-1.0, 1.0]:
		var s: float = sx
		for k in range(4):
			var y: float = 0.73 + float(k) * 0.115
			var pc: Color = OAK.lerp(Color("a07a52"), H.h(k * 5 + int(s * 3.0) + 20)).darkened(0.05 * float(3 - k))
			b.box(H.at(Vector3(s * (0.57 + float(k) * 0.018), y, 0), 0.0, 0.0, s * -0.16), Vector3(0.055, 0.105, 1.38 + float(k) * 0.03), pc)
	for sz in [-1.0, 1.0]:
		var e: float = sz
		for k in range(4):
			var y2: float = 0.73 + float(k) * 0.115
			var pc2: Color = OAK.lerp(Color("9a734b"), H.h(k * 7 + int(e * 4.0) + 50))
			b.box(H.at(Vector3(0, y2, e * (0.69 + float(k) * 0.016)), 0.0, e * 0.16, 0.0), Vector3(1.16 + float(k) * 0.04, 0.105, 0.055), pc2)
	# iron corner straps, bands and rivets
	for sx in [-1.0, 1.0]:
		for sz in [-1.0, 1.0]:
			var cxs: float = sx
			var czs: float = sz
			b.cyl(Vector3(cxs * 0.59, 0.66, czs * 0.71), Vector3(cxs * 0.65, 1.14, czs * 0.77), 0.035, 0.035, 4, IRON, true)
		for zz in [-0.3, 0.3]:
			var bz: float = zz
			b.box(H.at(Vector3(sx * 0.62, 0.9, bz), 0.0, 0.0, -float(sx) * 0.16), Vector3(0.02, 0.5, 0.06), IRON.lightened(0.05))
			for k in range(3):
				b.box(H.at(Vector3(sx * (0.6 + float(k) * 0.02 + 0.03), 0.76 + float(k) * 0.16, bz)), Vector3(0.025, 0.025, 0.025), Color("767a80"))
	b.box(H.at(Vector3(0, 1.15, 0.77)), Vector3(1.3, 0.05, 0.05), IRON)
	b.box(H.at(Vector3(0, 1.15, -0.77)), Vector3(1.3, 0.05, 0.05), IRON)
	# push handle at back, coupling hook at front
	for sx in [-0.42, 0.42]:
		var hx: float = sx
		b.cyl(Vector3(hx, 0.95, -0.76), Vector3(hx * 1.05, 1.18, -0.98), 0.022, 0.022, 6, IRON)
	b.cyl(Vector3(-0.46, 1.18, -0.98), Vector3(0.46, 1.18, -0.98), 0.03, 0.03, 8, OAK_D)
	b.cyl(Vector3(0, 0.56, 0.7), Vector3(0, 0.56, 0.9), 0.025, 0.025, 6, IRON)
	b.box(H.at(Vector3(0, 0.6, 0.71)), Vector3(0.14, 0.12, 0.03), IRON)
	# cargo heap
	for k in range(14):
		var a: float = float(k) * 2.39996
		var rr: float = sqrt(float(k) / 14.0) * 0.46
		var p: Vector3 = Vector3(cos(a) * rr, 1.0 + (0.46 - rr) * 0.45 + H.h(k + 70) * 0.05, sin(a) * rr * 1.25)
		if crystal:
			b.rock(p - Vector3(0, 0.08, 0), 0.13, Color("5a5866"), k)
			b.glow = true
			b.gem(Transform3D(Basis.from_euler(Vector3((H.h(k) - 0.5) * 0.9, a, (H.h(k + 5) - 0.5) * 0.9)), p + Vector3(0, 0.08, 0)), 0.05 + H.h(k + 2) * 0.03, 0.22 + H.h(k + 1) * 0.16, 6, ore.lerp(Color("b9a6f5"), H.h(k + 11) * 0.5), k)
			b.glow = false
		else:
			b.rock(p, 0.11 + H.h(k + 4) * 0.05, Color("6b5f55").lerp(Color("8a7a66"), H.h(k)), k + 40)
			if k % 3 == 0:
				b.glow = true
				b.rock(p + Vector3(0.04, 0.09, 0.02), 0.035, ore, k + 90)
				b.glow = false
	b.commit(n, Vector3.ZERO, "OreWagon")

	var wheels: Array = []
	for sx in [-0.48, 0.48]:
		for z in [-0.48, 0.48]:
			var wx: float = sx
			var wz: float = z
			var piv: Node3D = Node3D.new()
			piv.name = "WheelPivot"
			n.add_child(piv)
			piv.position = Vector3(wx, 0.37, wz)
			var w: M = M.new()
			var o: float = signf(wx)
			w.cyl(Vector3(-0.035, 0, 0), Vector3(0.035, 0, 0), 0.23, 0.23, 18, IRON.lightened(0.15))
			w.cyl(Vector3(-o * 0.035, 0, 0), Vector3(-o * 0.06, 0, 0), 0.26, 0.255, 18, IRON.darkened(0.15))
			w.cyl(Vector3(-0.04, 0, 0), Vector3(0.04, 0, 0), 0.07, 0.07, 10, IRON)
			w.cyl(Vector3(0.0, 0, 0), Vector3(o * 0.07, 0, 0), 0.04, 0.03, 8, BRASS)
			for k in range(6):
				var ang: float = TAU * float(k) / 6.0
				var dir: Vector3 = Vector3(0, cos(ang), sin(ang))
				w.box(Transform3D(H.frame(dir * 0.06, dir * 0.2).basis, dir * 0.135), Vector3(0.03, 0.15, 0.045), OAK_D.lightened(0.1))
			w.commit(piv, Vector3.ZERO, "Wheel")
			wheels.append(piv)
	return wheels


# ---------------------------------------------------------------- teacup
const TEA_SHADER := "shader_type spatial;\nrender_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;\nvoid vertex(){ float y = VERTEX.y; float t = TIME * 0.9 + COLOR.a * 7.0; VERTEX.x += sin(t * 2.1 + y * 26.0) * y * 0.16; VERTEX.z += cos(t * 1.7 + y * 21.0) * y * 0.12; COLOR.rgb *= 0.65 + 0.35 * sin(t * 3.0 - y * 30.0); }\nvoid fragment(){ ALBEDO = COLOR.rgb * 0.5; }\n"

static func cup(n: Node3D, index: int) -> Node3D:
	var tints: Array[Color] = [Color("7fa6d9"), Color("8fc796"), Color("e59ab0")]
	var tint: Color = tints[index % 3]
	var pc: Color = Color("efe4ea")
	var gold: Color = Color("d9b25a")
	var m: M = M.new()
	var prof: PackedVector2Array = PackedVector2Array([Vector2(0, 0.004), Vector2(0.05, 0.0), Vector2(0.057, 0.011), Vector2(0.044, 0.022), Vector2(0.06, 0.03), Vector2(0.084, 0.05), Vector2(0.101, 0.082), Vector2(0.113, 0.113), Vector2(0.119, 0.123), Vector2(0.113, 0.127), Vector2(0.104, 0.119), Vector2(0.094, 0.085), Vector2(0.07, 0.046), Vector2(0.0, 0.036)])
	var cols: PackedColorArray = PackedColorArray([pc, gold, gold, pc, pc, tint.lerp(pc, 0.35), tint.lerp(pc, 0.6), pc, gold, gold, pc, pc, pc.darkened(0.05), pc.darkened(0.08)])
	m.lathe(Transform3D.IDENTITY, prof, 28, cols)
	# scalloped handle
	var prev: Vector3 = Vector3.ZERO
	for k in range(10):
		var ang: float = lerpf(-1.75, 1.6, float(k) / 9.0)
		var p: Vector3 = Vector3(0.112 + cos(ang) * 0.045, 0.072 + sin(ang) * 0.042, 0)
		if k > 0:
			m.cyl(prev, p, 0.0095, 0.0095, 8, pc)
		prev = p
	m.cyl(Vector3(0.105, 0.112, 0), Vector3(0.14, 0.122, 0), 0.007, 0.012, 8, gold)
	# painted forget-me-not sprigs around the belly
	for k in range(5):
		var a: float = TAU * float(k) / 5.0 + 0.6
		var r: float = 0.097
		var bp: Vector3 = Vector3(cos(a) * r, 0.08, sin(a) * r)
		for pe in range(5):
			var pa: float = TAU * float(pe) / 5.0
			var off: Vector3 = Vector3(-sin(a) * cos(pa), sin(pa), cos(a) * cos(pa)) * 0.007
			m.box(Transform3D(Basis(Vector3.UP, -a), bp + off + Vector3(cos(a), 0, sin(a)) * 0.002), Vector3(0.003, 0.006, 0.006), tint.darkened(0.2))
	# faint enchantment halo beneath the floating cup
	m.glow = true
	for k in range(16):
		var a2: float = TAU * float(k) / 16.0
		var a3: float = TAU * float(k + 1) / 16.0
		if k % 4 != 3:
			m.cyl(Vector3(cos(a2) * 0.085, -0.03, sin(a2) * 0.085), Vector3(cos(a3) * 0.085, -0.03, sin(a3) * 0.085), 0.003, 0.003, 4, Color("ffe6a8"))
	m.glow = false
	m.commit(n, Vector3.ZERO, "TeacupPorcelain")

	var tea: Node3D = Node3D.new()
	tea.name = "TeaAndSteam"
	n.add_child(tea)
	var lq: M = M.new()
	lq.lathe(Transform3D.IDENTITY, PackedVector2Array([Vector2(0.097, 0.104), Vector2(0.06, 0.107), Vector2(0.0, 0.108)]), 24, PackedColorArray([Color("7a3f18"), Color("a2602a"), Color("b8763a")]))
	lq.glow = true
	for k in range(3):
		var la: float = float(k) * 2.1 + float(index)
		lq.cyl(Vector3(cos(la) * 0.04, 0.1085, sin(la) * 0.04), Vector3(cos(la) * 0.04, 0.1095, sin(la) * 0.04), 0.012, 0.01, 6, Color("ffd38a"))
	lq.glow = false
	lq.commit(tea, Vector3.ZERO, "Tea")
	# steam ribbons (additive, animated in shader)
	var sm: ArrayMesh = ArrayMesh.new()
	var s: SurfaceTool = SurfaceTool.new()
	s.begin(Mesh.PRIMITIVE_TRIANGLES)
	for w in range(3):
		var wa: float = float(w) * 2.2 + float(index) * 0.7
		var base: Vector3 = Vector3(cos(wa) * 0.035, 0.11, sin(wa) * 0.035)
		var side: Vector3 = Vector3(-sin(wa), 0, cos(wa))
		for k in range(8):
			var y0: float = float(k) * 0.03
			var y1: float = y0 + 0.03
			var w0: float = 0.012 * sin(PI * (float(k) + 0.5) / 8.0) + 0.004
			var w1: float = 0.012 * sin(PI * (float(k) + 1.5) / 8.0) + 0.004
			var c0: Color = Color(0.85, 0.82, 0.78, float(w) / 3.0) * (1.0 - float(k) / 8.0)
			var c1: Color = Color(0.85, 0.82, 0.78, float(w) / 3.0) * (1.0 - float(k + 1) / 8.0)
			c0.a = float(w) / 3.0
			c1.a = float(w) / 3.0
			var q: Array[Vector3] = [base + Vector3(0, y0, 0) - side * w0, base + Vector3(0, y0, 0) + side * w0, base + Vector3(0, y1, 0) + side * w1, base + Vector3(0, y1, 0) - side * w1]
			var cs: Array[Color] = [c0, c0, c1, c1]
			for id in [0, 2, 1, 0, 3, 2]:
				var ii: int = id
				s.set_color(cs[ii]); s.set_normal(Vector3(cos(wa), 0, sin(wa))); s.add_vertex(q[ii])
	s.commit(sm)
	var sh: Shader = Shader.new()
	sh.code = TEA_SHADER
	var smat: ShaderMaterial = ShaderMaterial.new()
	smat.shader = sh
	var steam: MeshInstance3D = MeshInstance3D.new()
	steam.name = "Steam"
	steam.mesh = sm
	steam.material_override = smat
	steam.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	tea.add_child(steam)
	return tea


# ---------------------------------------------------------------- drum toadstool
static func drum(n: Node3D) -> Node3D:
	var m: M = M.new()
	var stem: Color = Color("e3d6b8")
	m.lathe(Transform3D.IDENTITY, PackedVector2Array([Vector2(0, 0), Vector2(0.25, 0.0), Vector2(0.21, 0.05), Vector2(0.155, 0.18), Vector2(0.13, 0.42), Vector2(0.14, 0.62), Vector2(0.17, 0.7), Vector2(0, 0.71)]), 16, PackedColorArray([stem.darkened(0.4), stem.darkened(0.35), stem.darkened(0.2), stem.darkened(0.05), stem, stem.lightened(0.05), stem, stem]), false, 0.06, 3)
	# lacy skirt ring
	m.lathe(Transform3D.IDENTITY, PackedVector2Array([Vector2(0.13, 0.55), Vector2(0.2, 0.49), Vector2(0.23, 0.44), Vector2(0.215, 0.44), Vector2(0.135, 0.52)]), 18, PackedColorArray([stem, stem, stem.darkened(0.15), stem.darkened(0.25), stem]), false, 0.12, 9)
	# roots, moss and a ring of tiny glowing kin
	for k in range(6):
		var a: float = TAU * float(k) / 6.0 + 0.3
		m.cyl(Vector3(cos(a) * 0.15, 0.08, sin(a) * 0.15), Vector3(cos(a) * 0.36, 0.0, sin(a) * 0.36), 0.05, 0.015, 6, stem.darkened(0.3), true)
	for k in range(10):
		var a2: float = float(k) * 2.4
		m.rock(Vector3(cos(a2) * (0.28 + H.h(k) * 0.12), 0.01, sin(a2) * (0.28 + H.h(k) * 0.12)), 0.06 + H.h(k + 3) * 0.04, Color("5f8a46"), k + 7)
	for k in range(5):
		var a3: float = float(k) * 1.37 + 0.8
		var bp: Vector3 = Vector3(cos(a3) * 0.5, 0, sin(a3) * 0.45)
		var hh: float = 0.08 + H.h(k + 20) * 0.08
		m.cyl(bp, bp + Vector3(0, hh, 0), 0.016, 0.012, 6, stem)
		m.glow = true
		m.lathe(Transform3D(Basis.IDENTITY, bp + Vector3(0, hh, 0)), PackedVector2Array([Vector2(0, -0.005), Vector2(0.045, 0.0), Vector2(0.03, 0.025), Vector2(0, 0.035)]), 8, PackedColorArray([Color("f2e6c0"), Color("c99ae0"), Color("d9b3ff"), Color("eed8ff")]))
		m.glow = false
	m.commit(n, Vector3.ZERO, "ToadstoolStem")

	var pivot: Node3D = Node3D.new()
	pivot.name = "CapPivot"
	n.add_child(pivot)
	pivot.position = Vector3(0, 0.68, 0)
	var c: M = M.new()
	var top: Color = Color("a578bd")
	var under: Color = Color("efe2c6")
	var cp: PackedVector2Array = PackedVector2Array([Vector2(0, 0.06), Vector2(0.17, 0.05), Vector2(0.5, 0.025), Vector2(0.565, 0.06), Vector2(0.56, 0.12), Vector2(0.49, 0.2), Vector2(0.35, 0.27), Vector2(0.17, 0.31), Vector2(0, 0.325)])
	c.lathe(Transform3D.IDENTITY, cp, 32, PackedColorArray([under, under, under.darkened(0.1), top.darkened(0.45), top.darkened(0.2), top, top.lightened(0.08), top.lightened(0.15), top.lightened(0.2)]), false, 0.025, 17)
	# gills: fine radial lamellae under the cap
	for k in range(40):
		var ga: float = TAU * float(k) / 40.0
		var r0: float = 0.18
		if k % 2 == 1:
			r0 = 0.3
		var mid: float = (r0 + 0.5) * 0.5
		c.box(Transform3D(Basis(Vector3.UP, -ga), Vector3(cos(ga) * mid, 0.025, sin(ga) * mid)), Vector3(0.5 - r0, 0.035, 0.006), under.darkened(0.18 + 0.1 * H.h(k)))
	# brass tension studs around the drum rim
	for k in range(10):
		var sa: float = TAU * float(k) / 10.0
		c.cyl(Vector3(cos(sa) * 0.545, 0.075, sin(sa) * 0.545), Vector3(cos(sa) * 0.575, 0.085, sin(sa) * 0.575), 0.018, 0.012, 6, BRASS)
	# luminous spots
	c.glow = true
	for k in range(13):
		var a4: float = float(k) * 2.39996
		var rr: float = 0.08 + sqrt(float(k) / 13.0) * 0.38
		# Follow the actual revolved cap profile to keep the inlays on the surface.
		var y: float = cp[-1].y
		for j in range(cp.size()-1, 4, -1):
			if rr <= cp[j-1].x:
				y = remap(rr, cp[j].x, cp[j-1].x, cp[j].y, cp[j-1].y)
				break
		var nrm: Vector3 = Vector3(cos(a4) * rr * 1.3, 0.5, sin(a4) * rr * 1.3).normalized()
		var bs: Basis = H.frame(Vector3.ZERO, nrm).basis
		var sz: float = 0.035 + H.h(k + 30) * 0.03
		c.lathe(Transform3D(bs, Vector3(cos(a4) * rr, y + 0.003, sin(a4) * rr)), PackedVector2Array([Vector2(0, -0.002), Vector2(sz, 0.0), Vector2(sz * 0.6, 0.012), Vector2(0, 0.016)]), 7, PackedColorArray([Color("f6ecd4"), Color("f6ecd4"), Color("fff6e0"), Color("ffffff")]), false, 0.15, k)
	c.glow = false
	c.commit(pivot, Vector3.ZERO, "ToadstoolCap")
	return pivot


# ---------------------------------------------------------------- wind control
static func wind(n: Node3D) -> Node3D:
	var m: M = M.new()
	m.lathe(Transform3D.IDENTITY, PackedVector2Array([Vector2(0, 0), Vector2(0.3, 0), Vector2(0.28, 0.1), Vector2(0.2, 0.14), Vector2(0, 0.14)]), 8, PackedColorArray([STONE.darkened(0.3), STONE.darkened(0.2), STONE, STONE.lightened(0.1), STONE]), true, 0.06, 4)
	m.cyl(Vector3(0, 0.12, 0), Vector3(0, 1.0, 0), 0.11, 0.085, 8, OAK, true)
	for k in range(4):
		var a: float = TAU * float(k) / 4.0 + PI / 4.0
		m.cyl(Vector3(cos(a) * 0.24, 0.14, sin(a) * 0.24), Vector3(cos(a) * 0.08, 0.5, sin(a) * 0.08), 0.03, 0.025, 4, OAK_D, true)
	for y in [0.3, 0.75]:
		var by: float = y
		m.lathe(Transform3D(Basis.IDENTITY, Vector3(0, by, 0)), PackedVector2Array([Vector2(0.1, 0), Vector2(0.112, 0.01), Vector2(0.112, 0.04), Vector2(0.1, 0.05)]), 8, PackedColorArray([IRON]), true)
	# gearbox housing with little shingled roof
	m.box(H.at(Vector3(0, 1.1, 0.0)), Vector3(0.26, 0.24, 0.26), OAK.lightened(0.05))
	for sx in [-1.0, 1.0]:
		var rs: float = sx
		for k in range(3):
			m.box(H.at(Vector3(rs * 0.09, 1.25 + float(k) * 0.015 - float(k) * 0.0, -0.1 + float(k) * 0.1), 0.0, 0.0, -rs * 0.55), Vector3(0.2, 0.02, 0.11), Color("6d4b5e").lerp(Color("845a6e"), H.h(k + int(rs) * 5 + 9)))
	m.box(H.at(Vector3(0, 1.31, 0)), Vector3(0.03, 0.03, 0.34), BRASS)
	m.cyl(Vector3(0, 0.98, 0.14), Vector3(0, 0.98, 0.0), 0.06, 0.06, 12, BRASS)
	m.cyl(Vector3(0, 1.1, 0.08), Vector3(0, 1.1, 0.2), 0.03, 0.03, 8, IRON)
	# side lever
	m.cyl(Vector3(0.13, 1.05, 0), Vector3(0.17, 1.05, 0), 0.03, 0.03, 8, IRON)
	m.cyl(Vector3(0.17, 1.05, 0), Vector3(0.2, 1.3, -0.05), 0.014, 0.012, 6, IRON)
	m.glow = true
	m.rock(Vector3(0.2, 1.32, -0.05), 0.025, Color("8ec6ff"), 2)
	m.glow = false
	# pennant mast
	m.cyl(Vector3(0, 1.31, -0.06), Vector3(0, 1.62, -0.06), 0.008, 0.006, 6, BRASS)
	m.box(H.at(Vector3(0, 1.57, -0.15), 0.0, 0.0, 0.0), Vector3(0.005, 0.07, 0.17), Color("426a91"))
	m.commit(n, Vector3.ZERO, "MillControl")

	var piv: Node3D = Node3D.new()
	piv.name = "WheelPivot"
	n.add_child(piv)
	piv.position = Vector3(0, 1.1, 0.2)
	var w: M = M.new()
	w.cyl(Vector3(0, 0, -0.02), Vector3(0, 0, 0.06), 0.055, 0.045, 10, BRASS)
	for k in range(6):
		var a2: float = TAU * float(k) / 6.0
		var d: Vector3 = Vector3(cos(a2), sin(a2), 0)
		var tg: Vector3 = Vector3(-sin(a2), cos(a2), 0)
		w.cyl(d * 0.04, d * 0.34, 0.014, 0.01, 6, OAK_D, true)
		var sail: Color = Color("efe3c8")
		if k % 2 == 1:
			sail = Color("9fbcd8")
		w.box(Transform3D(Basis(tg, d, Vector3.BACK).rotated(d, 0.25), d * 0.2 + tg * 0.045 + Vector3(0, 0, 0.01)), Vector3(0.08, 0.24, 0.006), sail)
		var a3: float = TAU * float(k + 1) / 6.0
		w.cyl(d * 0.32, Vector3(cos(a3), sin(a3), 0) * 0.32, 0.01, 0.01, 4, BRASS)
	w.commit(piv, Vector3.ZERO, "MillWheel")
	return piv


# ---------------------------------------------------------------- chime crystal
static func chime(n: Node3D, index: int) -> Node3D:
	var hues: Array[Color] = [Color("65d3eb"), Color("ab9af0"), Color("ea99d4")]
	var col: Color = hues[index % 3]
	var bronze: Color = Color("a87a3e")
	var m: M = M.new()
	m.lathe(Transform3D(Basis(Vector3.UP, float(index) * 0.4), Vector3.ZERO), PackedVector2Array([Vector2(0, 0), Vector2(0.21, 0), Vector2(0.2, 0.07), Vector2(0.15, 0.1), Vector2(0.11, 0.16), Vector2(0, 0.16)]), 8, PackedColorArray([STONE.darkened(0.35), STONE.darkened(0.2), STONE, STONE.lightened(0.08), STONE.darkened(0.05), STONE]), true, 0.04, index)
	# two arched bronze uprights forming a lyre-like ringing frame
	for sx in [-1.0, 1.0]:
		var s: float = sx
		var prev: Vector3 = Vector3(s * 0.08, 0.15, 0)
		for k in range(1, 9):
			var t: float = float(k) / 8.0
			var p: Vector3 = Vector3(s * (0.08 + sin(t * PI) * 0.1), 0.15 + t * 1.55, 0)
			m.cyl(prev, p, 0.02 - t * 0.006, 0.02 - t * 0.006, 6, bronze.lerp(BRASS, t))
			prev = p
		m.rock(Vector3(s * 0.08, 1.72, 0), 0.03, BRASS, index + int(s))
	m.cyl(Vector3(-0.1, 1.71, 0), Vector3(0.1, 1.71, 0), 0.016, 0.016, 8, BRASS)
	# striker tassel hanging beside
	m.cyl(Vector3(0.17, 1.2, 0.0), Vector3(0.17, 0.95, 0.03), 0.004, 0.004, 4, Color("6b2f3a"))
	m.cyl(Vector3(0.17, 0.95, 0.03), Vector3(0.17, 0.88, 0.03), 0.018, 0.008, 6, Color("8a3446"))
	m.glow = true
	m.gem(Transform3D(Basis.IDENTITY, Vector3(0, 1.82, 0)), 0.03, 0.12, 5, col, index + 50)
	m.glow = false
	m.commit(n, Vector3.ZERO, "ChimeFrame")

	var piv: Node3D = Node3D.new()
	piv.name = "ResonatorPivot"
	n.add_child(piv)
	piv.position = Vector3(0, 1.69, 0)
	var r: M = M.new()
	r.cyl(Vector3(0, 0.0, 0), Vector3(0, -0.12, 0), 0.006, 0.006, 4, BRASS)
	r.lathe(Transform3D(Basis.IDENTITY, Vector3(0, -0.18, 0)), PackedVector2Array([Vector2(0, 0.06), Vector2(0.03, 0.06), Vector2(0.075, 0.0), Vector2(0.07, -0.025), Vector2(0, -0.025)]), 8, PackedColorArray([BRASS, BRASS, bronze, bronze.darkened(0.2), bronze]), true)
	r.glow = true
	r.gem(Transform3D(Basis(Vector3.UP, float(index) * 0.5), Vector3(0, -0.8, 0)), 0.13, 1.25, 6, col, index * 13)
	r.gem(Transform3D(Basis.from_euler(Vector3(0.0, 0.0, 0.45)), Vector3(0.09, -0.9, 0.02)), 0.05, 0.42, 5, col.lerp(Color.WHITE, 0.2), index * 13 + 5)
	r.gem(Transform3D(Basis.from_euler(Vector3(0.3, 0.0, -0.4)), Vector3(-0.08, -1.05, -0.03)), 0.04, 0.32, 5, col.darkened(0.1), index * 13 + 9)
	r.glow = false
	r.commit(piv, Vector3.ZERO, "Resonator")
	return piv
