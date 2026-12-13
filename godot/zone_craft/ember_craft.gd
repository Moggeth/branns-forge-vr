extends RefCounted
## Ember Creek + Gallery production art for native Adventure.
## Procedural, vertex-coloured ArrayMesh assemblies. Y up, front +Z, meters.
## No gameplay, collisions, labels or audio live here.

# ---------------------------------------------------------------- builder

class Buf:
	var v: PackedVector3Array = PackedVector3Array()
	var n: PackedVector3Array = PackedVector3Array()
	var c: PackedColorArray = PackedColorArray()

class MB:
	static var _mats: Dictionary = {}
	var bufs: Dictionary = {}

	func buf(k: String) -> Buf:
		if not bufs.has(k):
			bufs[k] = Buf.new()
		return bufs[k]

	# Winding is resolved against the supplied normals so every triangle is
	# Godot-clockwise when seen from the side its normals face.
	func tri(k: String, a: Vector3, b: Vector3, c: Vector3, na: Vector3, nb: Vector3, nc: Vector3, ca: Color, cb: Color, cc: Color) -> void:
		var bf: Buf = buf(k)
		var g: Vector3 = (c - a).cross(b - a)
		if g.dot(na + nb + nc) < 0.0:
			bf.v.append(a); bf.v.append(c); bf.v.append(b)
			bf.n.append(na); bf.n.append(nc); bf.n.append(nb)
			bf.c.append(ca); bf.c.append(cc); bf.c.append(cb)
		else:
			bf.v.append(a); bf.v.append(b); bf.v.append(c)
			bf.n.append(na); bf.n.append(nb); bf.n.append(nc)
			bf.c.append(ca); bf.c.append(cb); bf.c.append(cc)

	func flat(k: String, a: Vector3, b: Vector3, c: Vector3, col: Color, hint: Vector3) -> void:
		var g: Vector3 = (c - a).cross(b - a)
		if g.length_squared() < 1e-16:
			return
		var nn: Vector3 = g.normalized()
		if nn.dot(hint) < 0.0:
			nn = -nn
		tri(k, a, b, c, nn, nn, nn, col, col, col)

	func quad(k: String, a: Vector3, b: Vector3, c: Vector3, d: Vector3, col: Color, hint: Vector3) -> void:
		flat(k, a, b, c, col, hint)
		flat(k, a, c, d, col, hint)

	# Surface of revolution about local Y. prof = (radius, y); creases auto-detected.
	func lathe(k: String, xf: Transform3D, prof: PackedVector2Array, cols: PackedColorArray, segs: int, wob: float = 0.0, seed: float = 0.0) -> void:
		var nb: Basis = xf.basis.inverse().transposed()
		var cnt: int = prof.size()
		var sn: PackedVector2Array = PackedVector2Array()
		for i in range(cnt - 1):
			var t: Vector2 = prof[i + 1] - prof[i]
			sn.append(Vector2(t.y, -t.x).normalized())
		var wv: PackedFloat32Array = PackedFloat32Array()
		for j in range(segs):
			wv.append(1.0 + wob * (sin(float(j) * 2.399 + seed) * 0.6 + sin(float(j) * 5.1 + seed * 3.0) * 0.4))
		for i in range(cnt - 1):
			var n0: Vector2 = sn[i]
			var n1: Vector2 = sn[i]
			if i > 0 and sn[i - 1].dot(sn[i]) > 0.55:
				n0 = (sn[i - 1] + sn[i]).normalized()
			if i < cnt - 2 and sn[i + 1].dot(sn[i]) > 0.55:
				n1 = (sn[i + 1] + sn[i]).normalized()
			var r0: float = prof[i].x
			var r1: float = prof[i + 1].x
			var y0: float = prof[i].y
			var y1: float = prof[i + 1].y
			for j in range(segs):
				var a0: float = TAU * float(j) / float(segs)
				var a1: float = TAU * float(j + 1) / float(segs)
				var w0: float = wv[j]
				var w1: float = wv[(j + 1) % segs]
				var p00: Vector3 = xf * Vector3(cos(a0) * r0 * w0, y0, sin(a0) * r0 * w0)
				var p01: Vector3 = xf * Vector3(cos(a1) * r0 * w1, y0, sin(a1) * r0 * w1)
				var p10: Vector3 = xf * Vector3(cos(a0) * r1 * w0, y1, sin(a0) * r1 * w0)
				var p11: Vector3 = xf * Vector3(cos(a1) * r1 * w1, y1, sin(a1) * r1 * w1)
				var q00: Vector3 = (nb * Vector3(cos(a0) * n0.x, n0.y, sin(a0) * n0.x)).normalized()
				var q01: Vector3 = (nb * Vector3(cos(a1) * n0.x, n0.y, sin(a1) * n0.x)).normalized()
				var q10: Vector3 = (nb * Vector3(cos(a0) * n1.x, n1.y, sin(a0) * n1.x)).normalized()
				var q11: Vector3 = (nb * Vector3(cos(a1) * n1.x, n1.y, sin(a1) * n1.x)).normalized()
				if r0 > 0.00001:
					tri(k, p00, p10, p11, q00, q10, q11, cols[i], cols[i + 1], cols[i + 1])
				if r1 > 0.00001:
					tri(k, p00, p11, p01, q00, q11, q01, cols[i], cols[i + 1], cols[i])
				elif r0 > 0.00001:
					pass

	# Swept tube along points with optional taper and end caps.
	func tube(k: String, pts: PackedVector3Array, rad: PackedFloat32Array, sides: int, c0: Color, c1: Color, caps: bool = true) -> void:
		var cnt: int = pts.size()
		if cnt < 2:
			return
		var tans: PackedVector3Array = PackedVector3Array()
		for i in range(cnt):
			var a: Vector3 = pts[maxi(i - 1, 0)]
			var b: Vector3 = pts[mini(i + 1, cnt - 1)]
			tans.append((b - a).normalized())
		var ref: Vector3 = Vector3.UP
		if absf(tans[0].dot(ref)) > 0.9:
			ref = Vector3.RIGHT
		var nrm: Vector3 = (ref - tans[0] * ref.dot(tans[0])).normalized()
		var rings: Array = []
		var norms: Array = []
		for i in range(cnt):
			var t: Vector3 = tans[i]
			nrm = (nrm - t * nrm.dot(t)).normalized()
			var bi: Vector3 = t.cross(nrm)
			var r: float = rad[mini(i, rad.size() - 1)]
			var ring: PackedVector3Array = PackedVector3Array()
			var rn: PackedVector3Array = PackedVector3Array()
			for s in range(sides):
				var ang: float = TAU * float(s) / float(sides)
				var d: Vector3 = nrm * cos(ang) + bi * sin(ang)
				ring.append(pts[i] + d * r)
				rn.append(d)
			rings.append(ring)
			norms.append(rn)
		for i in range(cnt - 1):
			var ra: PackedVector3Array = rings[i]
			var rb: PackedVector3Array = rings[i + 1]
			var na: PackedVector3Array = norms[i]
			var nb2: PackedVector3Array = norms[i + 1]
			var ca: Color = c0.lerp(c1, float(i) / float(cnt - 1))
			var cb: Color = c0.lerp(c1, float(i + 1) / float(cnt - 1))
			for s in range(sides):
				var s2: int = (s + 1) % sides
				tri(k, ra[s], rb[s], rb[s2], na[s], nb2[s], nb2[s2], ca, cb, cb)
				tri(k, ra[s], rb[s2], ra[s2], na[s], nb2[s2], na[s2], ca, cb, ca)
		if caps:
			var first: PackedVector3Array = rings[0]
			var last: PackedVector3Array = rings[cnt - 1]
			for s in range(sides):
				var s2: int = (s + 1) % sides
				flat(k, pts[0], first[s], first[s2], c0, -tans[0])
				flat(k, pts[cnt - 1], last[s], last[s2], c1, tans[cnt - 1])

	# Extrude a closed 2D outline (x,z) through a profile of Vector3(scale, y, inset).
	# Flat-shaded: crisp chamfers, pleats and hewn stone.
	func extrude(k: String, xf: Transform3D, poly: PackedVector2Array, prof: PackedVector3Array, cols: PackedColorArray, cap_top: bool = true, cap_bot: bool = true, jit: float = 0.0, seed: float = 0.0) -> void:
		var nb: Basis = xf.basis.inverse().transposed()
		var pc: int = poly.size()
		var bis: PackedVector2Array = PackedVector2Array()
		for i in range(pc):
			var p0: Vector2 = poly[(i - 1 + pc) % pc]
			var p1: Vector2 = poly[i]
			var p2: Vector2 = poly[(i + 1) % pc]
			var e0: Vector2 = (p1 - p0).normalized()
			var e1: Vector2 = (p2 - p1).normalized()
			var m: Vector2 = Vector2(e0.y, -e0.x) + Vector2(e1.y, -e1.x)
			var ctr_dir: Vector2 = p1
			if m.length() < 0.001:
				m = ctr_dir
			m = m.normalized()
			if m.dot(ctr_dir) < 0.0 and ctr_dir.length() > 0.0001:
				m = -m
			bis.append(m)
		var rings: Array = []
		for r in range(prof.size()):
			var pr: Vector3 = prof[r]
			var ring: PackedVector3Array = PackedVector3Array()
			for i in range(pc):
				var q: Vector2 = poly[i] * pr.x - bis[i] * pr.z
				var jy: float = 0.0
				if jit > 0.0:
					q += Vector2(sin(float(i) * 3.7 + seed + float(r)), cos(float(i) * 2.3 + seed * 1.7)) * jit
					jy = sin(float(i) * 1.9 + seed * 2.1 + float(r) * 0.7) * jit * 0.6
				ring.append(Vector3(q.x, pr.y + jy, q.y))
			rings.append(ring)
		for r in range(prof.size() - 1):
			var ra: PackedVector3Array = rings[r]
			var rb: PackedVector3Array = rings[r + 1]
			for i in range(pc):
				var i2: int = (i + 1) % pc
				var mid: Vector3 = (ra[i] + ra[i2] + rb[i] + rb[i2]) * 0.25
				var hint: Vector3 = nb * Vector3(mid.x, 0.0, mid.z)
				var cc: Color = cols[r].lerp(cols[r + 1], 0.5)
				quad(k, xf * ra[i], xf * rb[i], xf * rb[i2], xf * ra[i2], cc, hint)
		if cap_top:
			var top: PackedVector3Array = rings[prof.size() - 1]
			var ct: Vector3 = Vector3.ZERO
			for p in top:
				ct += p
			ct /= float(pc)
			for i in range(pc):
				flat(k, xf * ct, xf * top[i], xf * top[(i + 1) % pc], cols[prof.size() - 1], nb * Vector3.UP)
		if cap_bot:
			var bot: PackedVector3Array = rings[0]
			var cb: Vector3 = Vector3.ZERO
			for p in bot:
				cb += p
			cb /= float(pc)
			for i in range(pc):
				flat(k, xf * cb, xf * bot[i], xf * bot[(i + 1) % pc], cols[0], nb * Vector3.DOWN)

	# Organic lump (unit sphere scaled by xf) with smooth deterministic noise.
	func blob(k: String, xf: Transform3D, rings: int, segs: int, ctop: Color, cbot: Color, noise: float, seed: float, floor_y: float = -2.0) -> void:
		var nb: Basis = xf.basis.inverse().transposed()
		var grid: Array = []
		var ng: Array = []
		for i in range(rings + 1):
			var phi: float = PI * float(i) / float(rings)
			var row: PackedVector3Array = PackedVector3Array()
			var nrow: PackedVector3Array = PackedVector3Array()
			for j in range(segs):
				var th: float = TAU * float(j) / float(segs)
				var d: Vector3 = Vector3(sin(phi) * cos(th), cos(phi), sin(phi) * sin(th))
				var dn: float = 1.0 + noise * (sin(d.x * 4.1 + seed) * sin(d.y * 3.3 + seed * 1.7) * sin(d.z * 5.2 + seed * 0.6) + 0.35 * sin(d.x * 9.0 + d.z * 7.0 + seed))
				var p: Vector3 = d * dn
				p.y = maxf(p.y, floor_y)
				row.append(p)
				nrow.append((nb * d).normalized())
			grid.append(row)
			ng.append(nrow)
		for i in range(rings):
			var ra: PackedVector3Array = grid[i]
			var rb: PackedVector3Array = grid[i + 1]
			var na: PackedVector3Array = ng[i]
			var nb2: PackedVector3Array = ng[i + 1]
			var ca: Color = cbot.lerp(ctop, 1.0 - float(i) / float(rings))
			var cb: Color = cbot.lerp(ctop, 1.0 - float(i + 1) / float(rings))
			for j in range(segs):
				var j2: int = (j + 1) % segs
				if i > 0:
					tri(k, xf * ra[j], xf * rb[j], xf * ra[j2], na[j], nb2[j], na[j2], ca, cb, ca)
				if i < rings - 1:
					tri(k, xf * ra[j2], xf * rb[j], xf * rb[j2], na[j2], nb2[j], nb2[j2], ca, cb, cb)

	# Double-sided drooping leaf/frond along local +Z.
	func leaf(k: String, xf: Transform3D, length: float, width: float, c0: Color, c1: Color, droop: float = 0.35) -> void:
		var nb: Basis = xf.basis.inverse().transposed()
		var steps: int = 5
		var prev_l: Vector3 = Vector3.ZERO
		var prev_r: Vector3 = Vector3.ZERO
		var prev_c: Vector3 = Vector3.ZERO
		for s in range(steps + 1):
			var t: float = float(s) / float(steps)
			var w: float = width * 0.5 * sin(PI * pow(t, 0.8))
			var y: float = -droop * length * t * t
			var cc: Vector3 = Vector3(0.0, y + w * 0.25, t * length)
			var l: Vector3 = Vector3(-w, y, t * length)
			var r: Vector3 = Vector3(w, y, t * length)
			if s > 0:
				var col: Color = c0.lerp(c1, t)
				var up: Vector3 = nb * Vector3.UP
				flat(k, xf * prev_c, xf * prev_l, xf * l, col, up)
				flat(k, xf * prev_c, xf * l, xf * cc, col, up)
				flat(k, xf * prev_c, xf * cc, xf * r, col, up)
				flat(k, xf * prev_c, xf * r, xf * prev_r, col, up)
				var dk: Color = col.darkened(0.25)
				flat(k, xf * prev_c, xf * prev_l, xf * l, dk, -up)
				flat(k, xf * prev_c, xf * l, xf * cc, dk, -up)
				flat(k, xf * prev_c, xf * cc, xf * r, dk, -up)
				flat(k, xf * prev_c, xf * r, xf * prev_r, dk, -up)
			prev_l = l; prev_r = r; prev_c = cc

	# Tiny glowing octahedron; alpha carries the firefly phase for the shader.
	func spark(k: String, p: Vector3, s: float, col: Color) -> void:
		var ax: Array = [Vector3(s, 0, 0), Vector3(0, 0, s), Vector3(-s, 0, 0), Vector3(0, 0, -s)]
		var top: Vector3 = p + Vector3(0, s * 1.3, 0)
		var bot: Vector3 = p - Vector3(0, s * 1.3, 0)
		for i in range(4):
			var a: Vector3 = p + (ax[i] as Vector3)
			var b: Vector3 = p + (ax[(i + 1) % 4] as Vector3)
			var o: Vector3 = ((a + b) * 0.5 - p).normalized()
			flat(k, top, a, b, col, o + Vector3.UP * 0.3)
			flat(k, bot, a, b, col, o - Vector3.UP * 0.3)

	static func mat(k: String) -> Material:
		if _mats.has(k):
			return _mats[k]
		var m: Material
		if k == "fly":
			var sh: Shader = Shader.new()
			sh.code = "shader_type spatial;\nrender_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled;\nuniform float amp = 0.2;\nvarying float glow;\nvoid vertex(){\n\tfloat ph = COLOR.a * 97.0;\n\tfloat t = TIME;\n\tVERTEX += vec3(sin(t*0.53+ph), sin(t*0.81+ph*1.7)*0.6, cos(t*0.47+ph*2.3)) * amp;\n\tglow = 0.25 + 0.75*pow(0.5+0.5*sin(t*1.7+ph*3.1), 3.0);\n}\nvoid fragment(){\n\tALBEDO = COLOR.rgb * glow * 1.6;\n}\n"
			var sm: ShaderMaterial = ShaderMaterial.new()
			sm.shader = sh
			m = sm
		elif k == "water":
			var sh2: Shader = Shader.new()
			sh2.code = "shader_type spatial;\nrender_mode blend_mix, depth_draw_never, cull_back;\nvarying vec3 lp;\nvoid vertex(){ lp = VERTEX; }\nvoid fragment(){\n\tfloat r = sin(length(lp.xz)*34.0 - TIME*2.2)*0.5+0.5;\n\tfloat s = sin(lp.x*19.0+TIME*1.3)*sin(lp.z*15.0-TIME*1.1);\n\tvec3 lit = COLOR.rgb;\n\tALBEDO = mix(vec3(0.015,0.04,0.055), lit, 0.2+0.25*r);\n\tROUGHNESS = 0.05;\n\tSPECULAR = 0.8;\n\tNORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(0.07*s, 0.0, 0.07*(r-0.5), 0.0)).xyz);\n\tEMISSION = lit * 0.18 * r;\n\tALPHA = 0.84;\n}\n"
			var sm2: ShaderMaterial = ShaderMaterial.new()
			sm2.shader = sh2
			m = sm2
		else:
			var s: StandardMaterial3D = StandardMaterial3D.new()
			s.vertex_color_use_as_albedo = true
			s.vertex_color_is_srgb = true
			if k == "wood":
				s.roughness = 0.82
			elif k == "stone":
				s.roughness = 0.94
			elif k == "metal":
				s.metallic = 0.72
				s.roughness = 0.34
			elif k == "brass":
				s.metallic = 0.85
				s.roughness = 0.24
			elif k == "cloth":
				s.roughness = 0.97
			elif k == "leaf":
				s.roughness = 0.68
			elif k == "glow":
				s.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
				s.disable_receive_shadows = true
			m = s
		_mats[k] = m
		return m

	func commit(parent: Node3D, nm: String, shadows: bool = true) -> MeshInstance3D:
		var mi: MeshInstance3D = MeshInstance3D.new()
		mi.name = nm
		var mesh: ArrayMesh = ArrayMesh.new()
		for k in ["wood", "stone", "metal", "brass", "cloth", "leaf"]:
			if bufs.has(k):
				_surface(mesh, k)
		mi.mesh = mesh
		if not shadows:
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		parent.add_child(mi)
		for k in ["glow", "fly", "water"]:
			if bufs.has(k):
				var gm: ArrayMesh = ArrayMesh.new()
				_surface(gm, k)
				var gi: MeshInstance3D = MeshInstance3D.new()
				gi.name = nm + "_" + str(k)
				gi.mesh = gm
				gi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
				mi.add_child(gi)
		return mi

	func _surface(mesh: ArrayMesh, k: String) -> void:
		var bf: Buf = bufs[k]
		if bf.v.size() == 0:
			return
		var arr: Array = []
		arr.resize(Mesh.ARRAY_MAX)
		arr[Mesh.ARRAY_VERTEX] = bf.v
		arr[Mesh.ARRAY_NORMAL] = bf.n
		arr[Mesh.ARRAY_COLOR] = bf.c
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
		mesh.surface_set_material(mesh.get_surface_count() - 1, mat(k))

# ---------------------------------------------------------------- helpers

static func T(pos: Vector3, rot: Vector3 = Vector3.ZERO, s: Vector3 = Vector3.ONE) -> Transform3D:
	return Transform3D(Basis.from_euler(rot) * Basis.from_scale(s), pos)

static func C(hex: String) -> Color:
	return Color(hex)

static func v2(arr: Array) -> PackedVector2Array:
	var out: PackedVector2Array = PackedVector2Array()
	var i: int = 0
	while i + 1 < arr.size():
		out.append(Vector2(float(arr[i]), float(arr[i + 1])))
		i += 2
	return out

static func ramp(cnt: int, a: Color, b: Color, hi: Color = Color(0, 0, 0, 0), hi_at: float = -1.0) -> PackedColorArray:
	var out: PackedColorArray = PackedColorArray()
	for i in range(cnt):
		var t: float = float(i) / float(maxi(cnt - 1, 1))
		var c: Color = a.lerp(b, t)
		if hi_at >= 0.0:
			c = c.lerp(hi, clampf(1.0 - absf(t - hi_at) * 4.0, 0.0, 1.0) * 0.6)
		out.append(c)
	return out

static func octagon(hw: float, hd: float, ch: float) -> PackedVector2Array:
	var c: float = minf(ch, minf(hw, hd) * 0.9)
	return PackedVector2Array([Vector2(-hw + c, -hd), Vector2(hw - c, -hd), Vector2(hw, -hd + c), Vector2(hw, hd - c), Vector2(hw - c, hd), Vector2(-hw + c, hd), Vector2(-hw, hd - c), Vector2(-hw, -hd + c)])

static func ngon(cnt: int, rx: float, rz: float, wob: float, seed: float) -> PackedVector2Array:
	var out: PackedVector2Array = PackedVector2Array()
	for i in range(cnt):
		var a: float = TAU * float(i) / float(cnt)
		var w: float = 1.0 + wob * sin(float(i) * 2.7 + seed) * cos(float(i) * 1.3 + seed * 0.7)
		out.append(Vector2(cos(a) * rx * w, sin(a) * rz * w))
	return out

## Chamfered slab: y from 0 to h, bevel b.
static func slab(mb: MB, k: String, xf: Transform3D, w: float, h: float, d: float, b: float, c_lo: Color, c_hi: Color, jit: float = 0.0, seed: float = 0.0, bottom: bool = true) -> void:
	var poly: PackedVector2Array = octagon(w * 0.5, d * 0.5, b * 1.2)
	var prof: PackedVector3Array = PackedVector3Array([Vector3(1, 0, b * 0.6), Vector3(1, b * 0.7, 0), Vector3(1, h - b, 0), Vector3(1, h, b)])
	mb.extrude(k, xf, poly, prof, PackedColorArray([c_lo.darkened(0.15), c_lo, c_hi, c_hi.lightened(0.08)]), true, bottom, jit, seed)

static func stone(mb: MB, xf: Transform3D, r: float, h: float, seed: float, c_lo: Color, c_hi: Color) -> void:
	var poly: PackedVector2Array = ngon(7, r, r * 0.78, 0.22, seed)
	var prof: PackedVector3Array = PackedVector3Array([Vector3(0.82, -0.02, 0), Vector3(1.0, h * 0.35, 0), Vector3(0.9, h * 0.8, 0), Vector3(0.5, h, 0)])
	mb.extrude("stone", xf, poly, prof, PackedColorArray([c_lo.darkened(0.2), c_lo, c_hi, c_hi.lightened(0.1)]), true, false, r * 0.06, seed)

static func rivets(mb: MB, k: String, pts: Array, r: float, col: Color) -> void:
	for p in pts:
		mb.blob(k, T(p as Vector3, Vector3.ZERO, Vector3(r, r * 0.7, r)), 3, 6, col.lightened(0.25), col.darkened(0.2), 0.0, 0.0)

static func arc_pts(center: Vector3, rx: float, ry: float, a0: float, a1: float, cnt: int, z: float = 0.0) -> PackedVector3Array:
	var out: PackedVector3Array = PackedVector3Array()
	for i in range(cnt + 1):
		var a: float = lerpf(a0, a1, float(i) / float(cnt))
		out.append(center + Vector3(cos(a) * rx, sin(a) * ry, z))
	return out

static func fr(cnt: int, a: float, b: float) -> PackedFloat32Array:
	var out: PackedFloat32Array = PackedFloat32Array()
	for i in range(cnt):
		out.append(lerpf(a, b, float(i) / float(maxi(cnt - 1, 1))))
	return out

## Firefly emblem: segmented glowing body plus four veined wings, facing +Z.
static func firefly(mb: MB, xf: Transform3D, wing_col: Color, body_col: Color, glow_col: Color, wing_k: String = "brass") -> void:
	mb.lathe("metal", xf * T(Vector3(0, 0.02, 0), Vector3(PI, 0, 0)), v2([0.0, 0.0, 0.035, 0.02, 0.045, 0.07, 0.03, 0.12, 0.0, 0.135]), ramp(5, body_col.lightened(0.2), body_col.darkened(0.3)), 8)
	mb.blob("metal", xf * T(Vector3(0, 0.05, 0.0), Vector3.ZERO, Vector3(0.04, 0.04, 0.04)), 4, 8, body_col.lightened(0.2), body_col, 0.0, 0.0)
	mb.lathe("glow", xf * T(Vector3(0, -0.02, 0), Vector3(PI, 0, 0)), v2([0.0, 0.0, 0.036, 0.03, 0.04, 0.09, 0.022, 0.15, 0.0, 0.175]), ramp(5, glow_col, glow_col.lightened(0.4)), 8)
	for i in range(4):
		var sx: float = 1.0
		if i % 2 == 0:
			sx = -1.0
		var phi: float = -sx * 0.85
		var wl: float = 0.21
		var ww: float = 0.12
		if i >= 2:
			phi = -sx * 2.15
			wl = 0.15
			ww = 0.09
		var wxf: Transform3D = xf * T(Vector3(sx * 0.02, 0.05, 0.015)) * Transform3D(Basis(Vector3.BACK, phi), Vector3.ZERO) * T(Vector3.ZERO, Vector3(-PI * 0.5, 0, 0))
		mb.leaf(wing_k, wxf, wl, ww, wing_col, wing_col.lightened(0.3), 0.0)

# ---------------------------------------------------------------- vessels
## Body radius <= .12 through the label band (y .10-.24, front +Z).
## Side grips at x ~ +/-.15; spout tip centre exactly (0,.28,-.33); top <= .40.
static func vessel(n: Node3D, kind: String) -> void:
	var mb: MB = MB.new()
	var body_lo: Color = C("6e3a1f")
	var body_hi: Color = C("c9774a")
	var trim: Color = C("d9b46a")
	var dark: Color = C("3a2418")
	var accent: Color = C("ffb347")
	var body_k: String = "metal"
	if kind == "water":
		body_lo = C("1f4a4f"); body_hi = C("5f9a92"); trim = C("b9c2b8"); dark = C("27323a"); accent = C("8fe3ff")
	elif kind == "glimmer":
		body_lo = C("1d2350"); body_hi = C("9fb4d8"); trim = C("e6ecf5"); dark = C("2a2f55"); accent = C("a6dcff")
	var prof: PackedVector2Array
	if kind == "water":
		prof = v2([0.0, 0.0, 0.112, 0.0, 0.118, 0.012, 0.114, 0.03, 0.118, 0.05, 0.12, 0.12, 0.12, 0.22, 0.118, 0.27, 0.11, 0.3, 0.09, 0.322, 0.062, 0.335])
	elif kind == "glimmer":
		prof = v2([0.0, 0.0, 0.1, 0.0, 0.108, 0.014, 0.098, 0.034, 0.108, 0.06, 0.119, 0.11, 0.12, 0.2, 0.112, 0.25, 0.088, 0.29, 0.058, 0.318, 0.046, 0.34])
	else:
		prof = v2([0.0, 0.0, 0.118, 0.0, 0.124, 0.012, 0.118, 0.03, 0.12, 0.06, 0.12, 0.2, 0.118, 0.245, 0.106, 0.28, 0.084, 0.305, 0.058, 0.322])
	var pc: int = prof.size()
	var cols: PackedColorArray = PackedColorArray()
	for i in range(pc):
		var t: float = float(i) / float(pc - 1)
		var c: Color = body_lo.lerp(body_hi, smoothstep(0.0, 0.85, t))
		if t > 0.82:
			c = c.lightened(0.12)
		cols.append(c)
	mb.lathe(body_k, T(Vector3.ZERO), prof, cols, 28, 0.004, 3.0)
	var neck_y: float = prof[pc - 1].y
	# foot ring and shoulder bands (bands stay outside the label window)
	mb.lathe("brass", T(Vector3(0, 0.0, 0)), v2([0.112, -0.002, 0.128, 0.004, 0.13, 0.022, 0.12, 0.03]), ramp(4, trim.darkened(0.35), trim), 28)
	var band_y: PackedFloat32Array = PackedFloat32Array([0.07, 0.258])
	if kind == "glimmer":
		band_y = PackedFloat32Array([0.255])
	for by in band_y:
		mb.lathe("brass", T(Vector3(0, by, 0)), v2([0.119, -0.008, 0.126, -0.005, 0.127, 0.005, 0.119, 0.008]), ramp(4, trim.darkened(0.2), trim.lightened(0.1)), 28)
	# collar + lid
	mb.lathe("brass", T(Vector3(0, neck_y - 0.004, 0)), v2([0.046, 0.0, 0.066, 0.004, 0.068, 0.022, 0.058, 0.03, 0.05, 0.032]), ramp(5, trim.darkened(0.3), trim), 20)
	var lid_y: float = neck_y + 0.028
	if kind == "oil":
		mb.lathe("metal", T(Vector3(0, lid_y, 0)), v2([0.0, 0.0, 0.056, 0.0, 0.054, 0.012, 0.04, 0.03, 0.018, 0.04, 0.0, 0.042]), ramp(6, body_lo, body_hi.lightened(0.2)), 20)
		mb.blob("glow", T(Vector3(0, lid_y + 0.05, 0), Vector3.ZERO, Vector3(0.017, 0.022, 0.017)), 5, 10, C("ffd27a"), C("ff7a2a"), 0.0, 0.0)
		mb.lathe("brass", T(Vector3(0, lid_y + 0.033, 0)), v2([0.012, 0.0, 0.022, 0.006, 0.02, 0.02, 0.012, 0.024]), ramp(4, trim.darkened(0.2), trim), 10)
		# rivet seam on the back-left
		var rv: Array = []
		for i in range(6):
			var a: float = PI * 1.1
			rv.append(Vector3(cos(a) * 0.121, 0.05 + float(i) * 0.04, sin(a) * 0.121))
		rivets(mb, "brass", rv, 0.006, trim)
	elif kind == "water":
		mb.lathe("metal", T(Vector3(0, lid_y, 0)), v2([0.0, 0.0, 0.06, 0.0, 0.06, 0.01, 0.05, 0.018, 0.0, 0.02]), ramp(5, trim.darkened(0.3), trim), 22)
		mb.lathe("brass", T(Vector3(0, lid_y + 0.018, 0)), v2([0.0, 0.0, 0.014, 0.0, 0.016, 0.03, 0.022, 0.04, 0.0, 0.05]), ramp(5, trim.darkened(0.2), trim.lightened(0.2)), 10)
		# thumb tab toward spout side
		slab(mb, "metal", T(Vector3(0, lid_y + 0.008, -0.068), Vector3(-0.35, 0, 0)), 0.03, 0.006, 0.03, 0.002, trim.darkened(0.2), trim)
		var rv2: Array = []
		for i in range(12):
			var a2: float = TAU * float(i) / 12.0 + 0.26
			rv2.append(Vector3(cos(a2) * 0.121, 0.14, sin(a2) * 0.121))
		var keep: Array = []
		for p in rv2:
			if (p as Vector3).z < 0.06:
				keep.append(p)
		rivets(mb, "brass", keep, 0.005, trim)
	else:
		mb.lathe("metal", T(Vector3(0, lid_y, 0)), v2([0.0, 0.0, 0.05, 0.0, 0.046, 0.014, 0.03, 0.026, 0.0, 0.03]), ramp(5, body_lo, trim), 20)
		# crescent finial
		var cpts: PackedVector3Array = arc_pts(Vector3(0, lid_y + 0.065, 0), 0.03, 0.03, -2.4, 2.4, 10)
		mb.tube("brass", cpts, fr(cpts.size(), 0.004, 0.009), 6, trim, trim.lightened(0.2), true)
		mb.blob("glow", T(Vector3(0.008, lid_y + 0.066, 0), Vector3.ZERO, Vector3(0.011, 0.011, 0.011)), 4, 8, C("eaf6ff"), accent, 0.0, 0.0)
		# luminous moon-glass belt below the label window, interrupted by silver ribs
		mb.lathe("glow", T(Vector3(0, 0.072, 0)), v2([0.118, -0.016, 0.121, -0.01, 0.121, 0.01, 0.118, 0.016]), ramp(4, accent.darkened(0.3), accent.lightened(0.3)), 28)
		for i in range(8):
			var a3: float = TAU * float(i) / 8.0 + 0.2
			slab(mb, "brass", T(Vector3(cos(a3) * 0.12, 0.054, sin(a3) * 0.12), Vector3(0, -a3, 0)), 0.008, 0.036, 0.012, 0.002, trim.darkened(0.2), trim)
		# star studs on the shoulder
		var st: Array = []
		for i in range(7):
			var a4: float = TAU * float(i) / 7.0 + 0.5
			st.append(Vector3(cos(a4) * 0.1, 0.272, sin(a4) * 0.1))
		for p in st:
			mb.spark("glow", (p as Vector3) + Vector3(0, 0.002, 0), 0.006, C("dff2ff"))
	# side grips: loop handles with leather wraps
	for sx in [-1.0, 1.0]:
		var hp: PackedVector3Array = PackedVector3Array([Vector3(sx * 0.112, 0.238, 0), Vector3(sx * 0.15, 0.232, 0), Vector3(sx * 0.168, 0.2, 0), Vector3(sx * 0.172, 0.15, 0), Vector3(sx * 0.166, 0.1, 0), Vector3(sx * 0.146, 0.072, 0), Vector3(sx * 0.112, 0.066, 0)])
		mb.tube("brass", hp, fr(7, 0.008, 0.008), 8, trim, trim.darkened(0.2), true)
		var wp: PackedVector3Array = PackedVector3Array([Vector3(sx * 0.169, 0.195, 0), Vector3(sx * 0.173, 0.15, 0), Vector3(sx * 0.167, 0.105, 0)])
		var wrap_col: Color = C("4a2c1b")
		if kind == "water":
			wrap_col = C("8a7a5a")
		elif kind == "glimmer":
			wrap_col = C("2b2f5c")
		mb.tube("cloth", wp, fr(3, 0.012, 0.012), 8, wrap_col, wrap_col.lightened(0.15), true)
		for yy in [0.12, 0.15, 0.18]:
			mb.lathe("cloth", Transform3D(Basis(Vector3.BACK, 0.0), Vector3(sx * 0.171, yy, 0)), v2([0.0125, -0.003, 0.0145, 0.0, 0.0125, 0.003]), ramp(3, wrap_col.darkened(0.2), wrap_col.darkened(0.2)), 8)
		# lug plates
		for ly in [0.238, 0.066]:
			mb.blob("brass", T(Vector3(sx * 0.116, ly, 0), Vector3.ZERO, Vector3(0.008, 0.016, 0.014)), 3, 6, trim, trim.darkened(0.2), 0.0, 0.0)
	# spout: tip centre exactly (0,.28,-.33)
	var sp: PackedVector3Array
	var sr: PackedFloat32Array
	if kind == "water":
		sp = PackedVector3Array([Vector3(0, 0.07, -0.1), Vector3(0, 0.1, -0.16), Vector3(0, 0.15, -0.22), Vector3(0, 0.205, -0.275), Vector3(0, 0.25, -0.31), Vector3(0, 0.273, -0.325)])
		sr = PackedFloat32Array([0.03, 0.026, 0.022, 0.019, 0.017, 0.016])
	elif kind == "glimmer":
		sp = PackedVector3Array([Vector3(0, 0.11, -0.105), Vector3(0, 0.15, -0.15), Vector3(0, 0.21, -0.18), Vector3(0, 0.26, -0.22), Vector3(0, 0.285, -0.27), Vector3(0, 0.285, -0.31), Vector3(0, 0.281, -0.325)])
		sr = PackedFloat32Array([0.022, 0.018, 0.015, 0.013, 0.011, 0.01, 0.0095])
	else:
		sp = PackedVector3Array([Vector3(0, 0.09, -0.105), Vector3(0, 0.12, -0.17), Vector3(0, 0.17, -0.235), Vector3(0, 0.225, -0.29), Vector3(0, 0.265, -0.318), Vector3(0, 0.277, -0.327)])
		sr = PackedFloat32Array([0.026, 0.021, 0.016, 0.013, 0.011, 0.01])
	mb.tube(body_k, sp, sr, 10, body_lo.lightened(0.1), body_hi, false)
	# spout root boss and tip lip
	mb.blob("brass", T(sp[0] + Vector3(0, 0, 0.012), Vector3(-0.6, 0, 0), Vector3(sr[0] * 1.35, sr[0] * 1.5, 0.018)), 4, 10, trim, trim.darkened(0.25), 0.0, 0.0)
	var tip_dir: Vector3 = (Vector3(0, 0.28, -0.33) - sp[sp.size() - 1]).normalized()
	var tb: Basis = Basis(Quaternion(Vector3.UP, tip_dir))
	var lip_r: float = sr[sr.size() - 1]
	var lip_prof: PackedVector2Array = v2([lip_r * 0.75, -0.012, lip_r, -0.012, lip_r * 1.25, 0.002, lip_r * 1.45, 0.006, lip_r * 1.1, 0.008, lip_r * 0.7, 0.0])
	if kind == "water":
		lip_prof = v2([lip_r * 0.8, -0.016, lip_r, -0.016, lip_r * 1.5, 0.0, lip_r * 1.9, 0.008, lip_r * 1.6, 0.01, lip_r * 0.8, 0.0])
	mb.lathe("brass", Transform3D(tb, Vector3(0, 0.28, -0.33) - tip_dir * 0.006), lip_prof, ramp(6, trim.darkened(0.3), trim), 12)
	# spout brace strap
	var br: PackedVector3Array = PackedVector3Array([Vector3(0, 0.235, -0.1), Vector3(0, 0.236, -0.15), sp[3] + Vector3(0, 0.012, 0)])
	if kind == "glimmer":
		br = PackedVector3Array([Vector3(0, 0.235, -0.09), Vector3(0, 0.25, -0.15), sp[2] + Vector3(0, 0.008, 0.01)])
	mb.tube("brass", br, fr(3, 0.0045, 0.0045), 6, trim.darkened(0.15), trim, true)
	if kind == "oil":
		# small ember-glass sight window on the back-right shoulder (clear of label)
		var wa: float = -PI * 0.25
		mb.blob("glow", T(Vector3(cos(wa) * 0.117, 0.2, sin(wa) * 0.117), Vector3(0, -wa, 0), Vector3(0.006, 0.026, 0.014)), 4, 8, C("ffcf70"), accent.darkened(0.2), 0.0, 0.0)
		mb.lathe("brass", T(Vector3(cos(wa) * 0.118, 0.2, sin(wa) * 0.118), Vector3(0, 0, -PI * 0.5) + Vector3(0, -wa, 0)), v2([0.018, -0.003, 0.022, 0.0, 0.018, 0.003]), ramp(3, trim, trim), 10)
	mb.commit(n, "VesselArt_" + kind)

# ---------------------------------------------------------------- creek
const COPPER_LO: String = "6a361c"
const COPPER_HI: String = "d4864f"
const VERD: String = "4f8c7c"
const BRASS: String = "d8b260"
const OAK_LO: String = "3b281b"
const OAK_HI: String = "7a5638"
const MOSS: String = "2f4a2c"
const MOSS_HI: String = "5b7a3c"
const EARTH: String = "2a2620"

static func _tree(mb: MB, lmb: MB, base: Vector3, h: float, seed: float) -> void:
	var lean: Vector3 = Vector3(sin(seed) * 0.08, seed * 0.7, cos(seed * 1.3) * 0.06)
	var xf: Transform3D = T(base, lean)
	var r: float = 0.26 + 0.06 * sin(seed * 2.0)
	mb.lathe("wood", xf, v2([r * 2.3, -0.05, r * 1.7, 0.18, r * 1.15, 0.5, r, 1.2, r * 0.9, h * 0.6, r * 0.7, h * 0.85, r * 0.45, h]), ramp(7, C("1c1612"), C("3a3029")), 12, 0.09, seed)
	for i in range(5):
		var a: float = float(i) * 1.3 + seed
		var rp: PackedVector3Array = PackedVector3Array([base + Vector3(cos(a) * r * 0.8, 0.45, sin(a) * r * 0.8), base + Vector3(cos(a) * r * 1.8, 0.12, sin(a) * r * 1.8), base + Vector3(cos(a + 0.2) * r * 3.0, 0.02, sin(a + 0.2) * r * 3.0)])
		mb.tube("wood", rp, PackedFloat32Array([r * 0.35, r * 0.22, r * 0.08]), 6, C("2a211a"), C("3d3127"), true)
	var top: Vector3 = xf * Vector3(0, h, 0)
	for i in range(3):
		var a2: float = float(i) * 2.1 + seed
		var bp: PackedVector3Array = PackedVector3Array([xf * Vector3(0, h * 0.72, 0), xf * Vector3(cos(a2) * 0.6, h * 0.86, sin(a2) * 0.6), xf * Vector3(cos(a2) * 1.2, h * 0.95, sin(a2) * 1.2)])
		mb.tube("wood", bp, PackedFloat32Array([r * 0.4, r * 0.25, r * 0.12]), 6, C("2a211a"), C("3a3027"), true)
	for i in range(6):
		var a3: float = float(i) * 1.05 + seed * 0.5
		var cp: Vector3 = top + Vector3(cos(a3) * (0.6 + 0.4 * sin(float(i) + seed)), -0.15 + 0.35 * sin(float(i) * 1.7 + seed), sin(a3) * (0.6 + 0.4 * cos(float(i) + seed)))
		var s: float = 0.7 + 0.25 * sin(float(i) * 2.3 + seed)
		lmb.blob("leaf", T(cp, Vector3(0, a3, 0), Vector3(s * 1.2, s * 0.75, s)), 5, 9, C("1f3a33"), C("0d1a1a"), 0.35, seed + float(i))
	# hanging moss strands
	for i in range(4):
		var a4: float = float(i) * 1.6 + seed
		var hp: Vector3 = top + Vector3(cos(a4) * 0.9, -0.4, sin(a4) * 0.9)
		var ln: float = 0.6 + 0.5 * absf(sin(float(i) + seed))
		lmb.tube("leaf", PackedVector3Array([hp, hp + Vector3(0.03, -ln * 0.5, 0.02), hp + Vector3(-0.02, -ln, 0.03)]), PackedFloat32Array([0.03, 0.02, 0.006]), 5, C("3c5a3a"), C("6d8a52"), true)

static func _fern(mb: MB, p: Vector3, s: float, seed: float) -> void:
	for i in range(7):
		var a: float = TAU * float(i) / 7.0 + seed
		mb.leaf("leaf", T(p, Vector3(-0.7 - 0.2 * sin(float(i) + seed), a, 0)), 0.55 * s, 0.16 * s, C("1f3d22"), C("6b8f45"), 0.9)

static func _lantern(mb: MB, base: Vector3, h: float, seed: float) -> Vector3:
	# crook-topped oak post with a hanging copper lantern; returns light point
	mb.extrude("wood", T(base, Vector3(0, seed, 0)), octagon(0.06, 0.06, 0.02), PackedVector3Array([Vector3(1.25, 0, 0), Vector3(1, 0.2, 0), Vector3(1, h, 0), Vector3(0.9, h + 0.05, 0)]), ramp(4, C(OAK_LO), C(OAK_HI)), true, false)
	var dir: Vector3 = Vector3(cos(seed), 0, sin(seed))
	var tip: Vector3 = base + Vector3(0, h + 0.05, 0) + dir * 0.4
	mb.tube("wood", PackedVector3Array([base + Vector3(0, h - 0.1, 0), base + Vector3(0, h + 0.08, 0) + dir * 0.15, tip + Vector3(0, 0.03, 0)]), PackedFloat32Array([0.045, 0.035, 0.028]), 7, C(OAK_LO), C(OAK_HI), true)
	mb.tube("metal", PackedVector3Array([tip, tip - Vector3(0, 0.12, 0)]), PackedFloat32Array([0.006, 0.006]), 5, C(BRASS), C(BRASS), false)
	var lc: Vector3 = tip - Vector3(0, 0.3, 0)
	mb.lathe("metal", T(lc), v2([0.0, 0.2, 0.03, 0.19, 0.11, 0.12, 0.125, 0.1, 0.08, 0.09]), ramp(5, C(COPPER_HI), C(VERD)), 8)
	mb.lathe("metal", T(lc), v2([0.085, -0.14, 0.11, -0.13, 0.1, -0.1, 0.0, -0.11]), ramp(4, C(COPPER_LO), C(COPPER_HI)), 8)
	for i in range(4):
		var a: float = TAU * float(i) / 4.0 + PI * 0.25
		mb.tube("metal", PackedVector3Array([lc + Vector3(cos(a) * 0.085, 0.09, sin(a) * 0.085), lc + Vector3(cos(a) * 0.095, -0.0, sin(a) * 0.095), lc + Vector3(cos(a) * 0.088, -0.1, sin(a) * 0.088)]), PackedFloat32Array([0.008, 0.008, 0.008]), 5, C(COPPER_LO), C(COPPER_HI), true)
	mb.lathe("glow", T(lc), v2([0.0, -0.1, 0.07, -0.08, 0.08, 0.0, 0.065, 0.08, 0.0, 0.09]), ramp(5, C("ff9a3c"), C("ffe1a0")), 8)
	return lc

static func _bank(mb: MB, lmb: MB, sx: float, rng: RandomNumberGenerator) -> void:
	var z: float = 8.6
	var i: int = 0
	while z > -3.4:
		var w: float = rng.randf_range(1.1, 1.6)
		var len: float = rng.randf_range(1.6, 2.4)
		var cx: float = sx * rng.randf_range(5.7, 6.1)
		mb.blob("stone", T(Vector3(cx, -0.05, z), Vector3(0, rng.randf_range(-0.3, 0.3), 0), Vector3(w, rng.randf_range(0.55, 0.85), len * 0.62)), 6, 12, C(MOSS_HI).darkened(0.35), C(EARTH), 0.28, float(i) * 3.1 + sx, -0.05)
		# set stones at the toe of the bank, the creekside edge
		for k in range(3):
			var sz: float = z + rng.randf_range(-0.8, 0.8)
			var r: float = rng.randf_range(0.16, 0.34)
			stone(mb, T(Vector3(cx - sx * w * rng.randf_range(0.75, 1.05), 0, sz), Vector3(0, rng.randf() * TAU, 0)), r, r * rng.randf_range(0.6, 1.1), float(i * 7 + k) + sx, C("394349"), C("6d7a78"))
		for k in range(2):
			_fern(lmb, Vector3(cx - sx * rng.randf_range(0.2, 0.7), rng.randf_range(0.25, 0.45), z + rng.randf_range(-0.6, 0.6)), rng.randf_range(0.8, 1.3), float(i) + sx * 5.0 + float(k))
		# glowcap mushrooms, small luminous accent
		if i % 2 == 0:
			for k in range(3):
				var mp: Vector3 = Vector3(cx - sx * w * 0.8 + rng.randf_range(-0.1, 0.1), 0.0, z + rng.randf_range(-0.5, 0.5))
				var mh: float = rng.randf_range(0.06, 0.14)
				mb.lathe("cloth", T(mp), v2([0.012, 0.0, 0.009, mh]), ramp(2, C("b8b19a"), C("d6cfb4")), 6)
				mb.lathe("glow", T(mp + Vector3(0, mh, 0)), v2([0.0, -0.005, mh * 0.45, 0.0, mh * 0.35, mh * 0.18, 0.0, mh * 0.28]), ramp(4, C("2d8f88"), C("9ff5d8")), 8)
		z -= len * 0.85
		i += 1

static func creek(court: Node3D) -> Node3D:
	var art: Node3D = Node3D.new()
	art.name = "EmberCreekArt"
	court.add_child(art)
	var rng: RandomNumberGenerator = RandomNumberGenerator.new()
	rng.seed = 41207
	var lights: Array = []
	# --- banks and forest
	for side in [-1.0, 1.0]:
		var sx: float = side
		var bmb: MB = MB.new()
		var lmb: MB = MB.new()
		_bank(bmb, lmb, sx, rng)
		var tz: Array = [7.6, 3.2, -1.6, -6.0, -8.8]
		for i in range(tz.size()):
			_tree(bmb, lmb, Vector3(sx * rng.randf_range(6.2, 6.5), 0, float(tz[i]) + rng.randf_range(-0.4, 0.4)), rng.randf_range(3.6, 4.4), float(i) * 1.9 + sx * 2.0)
		for lz in [6.2, 0.4, -3.1]:
			var lp: Vector3 = _lantern(bmb, Vector3(sx * 5.05, 0, float(lz) + sx * 0.3), 1.55, 0.0 - sx * 1.3 + PI * (0.5 - 0.5 * sx))
			lights.append(lp)
		bmb.commit(art, "Bank" + str(int(sx)))
		lmb.commit(art, "Foliage" + str(int(sx)))
	# --- forest floor: flagstone path, leaf litter, tray curb
	var fmb: MB = MB.new()
	var z: float = 7.9
	while z > -9.0:
		if z < 3.6 and z > -1.6:
			z -= 0.5
			continue
		if z < -3.75 and z > -4.3:
			z -= 0.3
			continue
		var w: float = rng.randf_range(0.5, 0.75)
		var x: float = rng.randf_range(-0.35, 0.35)
		slab(fmb, "stone", T(Vector3(x, -0.012, z), Vector3(0, rng.randf_range(-0.4, 0.4), 0)), w, 0.045, w * 0.8, 0.012, C("343c40"), C("6a7473"), 0.015, z, false)
		if rng.randf() < 0.6:
			var w2: float = w * 0.6
			slab(fmb, "stone", T(Vector3(x + rng.randf_range(0.45, 0.6) * signf(rng.randf() - 0.5), -0.012, z + 0.1), Vector3(0, rng.randf(), 0)), w2, 0.04, w2 * 0.8, 0.01, C("2f383b"), C("5d6866"), 0.012, z + 9.0, false)
		z -= w * 0.95
	# curb of hewn stones and moss around the oil tray (outside the timber rim)
	var perim: Array = []
	var t: float = -1.85
	while t <= 1.85:
		perim.append(Vector3(t, 0, -1.42)); perim.append(Vector3(t, 0, 3.42)); t += 0.42
	t = -1.0
	while t <= 3.0:
		perim.append(Vector3(-1.95, 0, t)); perim.append(Vector3(1.95, 0, t)); t += 0.45
	var pi_: int = 0
	for p in perim:
		var pp: Vector3 = p
		if pp.x < -1.5 and absf(pp.z - 1.0) < 0.4:
			continue # bellows nozzle passage
		slab(fmb, "stone", T(pp, Vector3(0, rng.randf_range(-0.2, 0.2), 0)), rng.randf_range(0.36, 0.44), rng.randf_range(0.08, 0.14), rng.randf_range(0.3, 0.38), 0.025, C("3a4245"), C("78837f"), 0.012, float(pi_), false)
		if pi_ % 3 == 0:
			fmb.blob("leaf", T(pp + Vector3(0, 0.1, 0), Vector3(0, float(pi_), 0), Vector3(0.18, 0.06, 0.14)), 3, 7, C(MOSS_HI), C(MOSS), 0.3, float(pi_))
		pi_ += 1
	# copper capping, riveted, on the timber rim; corner posts with ember finials
	for rx in [-1.6, 1.6]:
		slab(fmb, "metal", T(Vector3(float(rx), 0.26, 1.0)), 0.2, 0.025, 4.36, 0.006, C(COPPER_LO), C(COPPER_HI), 0.0, 0.0, true)
	for rz in [-1.1, 3.1]:
		slab(fmb, "metal", T(Vector3(0, 0.26, float(rz))), 3.12, 0.022, 0.2, 0.006, C(COPPER_LO), C(COPPER_HI), 0.0, 0.0, true)
	var rv: Array = []
	for i in range(11):
		var zz: float = -1.0 + float(i) * 0.4
		rv.append(Vector3(-1.6, 0.288, zz)); rv.append(Vector3(1.6, 0.288, zz))
	rivets(fmb, "brass", rv, 0.012, C(BRASS))
	for cx in [-1.6, 1.6]:
		for cz in [-1.1, 3.1]:
			var cp: Vector3 = Vector3(float(cx), 0.0, float(cz))
			fmb.lathe("metal", T(cp), v2([0.11, 0.0, 0.12, 0.05, 0.075, 0.09, 0.07, 0.36, 0.09, 0.38, 0.09, 0.41, 0.05, 0.43]), ramp(7, C(COPPER_LO), C(VERD)), 10)
			fmb.lathe("glow", T(cp + Vector3(0, 0.43, 0)), v2([0.0, 0.0, 0.035, 0.02, 0.028, 0.05, 0.0, 0.07]), ramp(4, C("ff8a30"), C("ffd890")), 8)
	# leaf litter
	for i in range(220):
		var lp2: Vector3 = Vector3(rng.randf_range(-6.4, 6.4), 0.006 + rng.randf() * 0.01, rng.randf_range(-9.6, 9.6))
		if absf(lp2.x) < 1.75 and lp2.z > -1.25 and lp2.z < 3.25:
			continue
		var lc: Color = C("5a3a1e").lerp(C("8a5a2a"), rng.randf())
		if rng.randf() < 0.4:
			lc = C("2a3a24").lerp(C("4a5a2a"), rng.randf())
		fmb.leaf("leaf", T(lp2, Vector3(0, rng.randf() * TAU, 0)), rng.randf_range(0.07, 0.13), rng.randf_range(0.04, 0.07), lc, lc.lightened(0.15), -0.15)
	fmb.commit(art, "CreekFloor")
	# --- wall dressing: timber ribs and ivy so the stone box reads as a glade wall
	var wmb: MB = MB.new()
	for wz in [-9.6, 9.6]:
		for i in range(7):
			var wx: float = -6.0 + float(i) * 2.0 + rng.randf_range(-0.3, 0.3)
			var wd: float = -signf(float(wz))
			wmb.extrude("wood", T(Vector3(wx, 0, float(wz) + wd * 0.05)), octagon(0.14, 0.1, 0.03), PackedVector3Array([Vector3(1.2, 0, 0), Vector3(1, 0.25, 0), Vector3(1, 3.7, 0), Vector3(0.8, 3.95, 0)]), ramp(4, C("221a14"), C("4a3626")), true, false, 0.01, float(i))
			for k in range(6):
				var ip: Vector3 = Vector3(wx + rng.randf_range(-0.6, 0.6), rng.randf_range(0.4, 3.6), float(wz) + wd * 0.12)
				wmb.leaf("leaf", T(ip, Vector3(rng.randf_range(-0.5, 0.5), 0, 0)) * Transform3D(Basis(Vector3.BACK, rng.randf() * TAU), Vector3.ZERO) * T(Vector3.ZERO, Vector3(-PI * 0.5, 0, 0)), 0.22, 0.14, C("1f3a26"), C("4f6d3a"), 0.1)
	wmb.commit(art, "WallDressing")
	# --- copper waterworks pump on the east bank, arm reaching to outlet (.5,2.4,1)
	var pmb: MB = MB.new()
	var pb: Vector3 = Vector3(2.75, 0, 1.0)
	slab(pmb, "stone", T(pb, Vector3(0, 0.12, 0)), 0.95, 0.38, 0.95, 0.06, C("333b3e"), C("6f7a78"), 0.02, 2.0, false)
	slab(pmb, "stone", T(pb + Vector3(0, 0.38, 0), Vector3(0, 0.12, 0)), 0.72, 0.12, 0.72, 0.03, C("495254"), C("8a9592"), 0.0, 0.0, true)
	var col_prof: PackedVector2Array = v2([0.2, 0.5, 0.2, 0.56, 0.13, 0.6, 0.12, 0.95, 0.15, 0.98, 0.15, 1.02, 0.12, 1.04, 0.2, 1.14, 0.25, 1.32, 0.24, 1.5, 0.18, 1.62, 0.12, 1.68, 0.11, 2.2, 0.15, 2.23, 0.15, 2.28, 0.11, 2.3, 0.14, 2.4, 0.13, 2.52, 0.07, 2.62, 0.0, 2.65])
	var ccols: PackedColorArray = PackedColorArray()
	for i in range(col_prof.size()):
		var tt: float = float(i) / float(col_prof.size() - 1)
		var cc: Color = C(COPPER_LO).lerp(C(COPPER_HI), 0.5 + 0.5 * sin(tt * 9.0))
		if i < 3:
			cc = cc.lerp(C(VERD), 0.55)
		ccols.append(cc)
	pmb.lathe("metal", T(pb), col_prof, ccols, 22)
	# riveted band on the air dome
	var drv: Array = []
	for i in range(14):
		var a: float = TAU * float(i) / 14.0
		drv.append(pb + Vector3(cos(a) * 0.252, 1.32, sin(a) * 0.252))
	rivets(pmb, "brass", drv, 0.014, C(BRASS))
	# outlet arm
	var arm: PackedVector3Array = PackedVector3Array([pb + Vector3(-0.08, 2.38, 0), pb + Vector3(-0.5, 2.5, 0), Vector3(1.5, 2.6, 1.0), Vector3(0.95, 2.62, 1.0), Vector3(0.66, 2.58, 1.0), Vector3(0.53, 2.5, 1.0), Vector3(0.5, 2.46, 1.0)])
	pmb.tube("metal", arm, PackedFloat32Array([0.07, 0.06, 0.055, 0.055, 0.052, 0.05, 0.05]), 12, C(COPPER_LO), C(COPPER_HI), false)
	for ap in [arm[1], arm[2], arm[3]]:
		var app: Vector3 = ap
		pmb.blob("brass", T(app, Vector3.ZERO, Vector3(0.075, 0.075, 0.075)), 4, 10, C(BRASS), C(BRASS).darkened(0.4), 0.0, 0.0)
	# bell outlet, mouth at exactly (.5,2.4,1)
	pmb.lathe("brass", T(Vector3(0.5, 2.4, 1.0)), v2([0.05, 0.075, 0.06, 0.05, 0.072, 0.02, 0.085, 0.004, 0.08, 0.0, 0.06, 0.012, 0.045, 0.03]), ramp(7, C(BRASS), C(BRASS).darkened(0.4)), 14)
	# firefly finial on the dome
	firefly(pmb, T(pb + Vector3(0, 2.72, 0)) * Transform3D(Basis.from_scale(Vector3(0.9, 0.9, 0.9)), Vector3.ZERO), C(BRASS), C(COPPER_LO), C("ffd36a"))
	# brace from column to arm
	pmb.tube("metal", PackedVector3Array([pb + Vector3(-0.1, 1.75, 0), pb + Vector3(-0.6, 2.05, 0), Vector3(1.6, 2.56, 1.0)]), PackedFloat32Array([0.025, 0.022, 0.02]), 8, C(COPPER_LO), C(VERD), true)
	# hand lever with oak grip
	pmb.tube("metal", PackedVector3Array([pb + Vector3(0, 2.05, 0.12), pb + Vector3(0, 2.1, 0.45), pb + Vector3(0, 1.95, 0.85)]), PackedFloat32Array([0.03, 0.025, 0.022]), 8, C(COPPER_HI), C(COPPER_LO), true)
	pmb.lathe("wood", T(pb + Vector3(0, 1.95, 0.85), Vector3(PI * 0.62, 0, 0)), v2([0.0, -0.02, 0.03, 0.0, 0.036, 0.12, 0.03, 0.26, 0.0, 0.28]), ramp(5, C(OAK_LO), C(OAK_HI)), 10)
	pmb.blob("brass", T(pb + Vector3(0, 2.05, 0.13), Vector3.ZERO, Vector3(0.05, 0.05, 0.05)), 4, 8, C(BRASS), C(BRASS).darkened(0.3), 0.0, 0.0)
	# pressure gauge facing the player
	var gc: Vector3 = pb + Vector3(0, 1.48, 0.27)
	pmb.lathe("brass", T(gc, Vector3(PI * 0.5, 0, 0)), v2([0.0, -0.03, 0.085, -0.03, 0.095, 0.0, 0.085, 0.022, 0.07, 0.02]), ramp(5, C(BRASS).darkened(0.3), C(BRASS)), 16)
	pmb.lathe("glow", T(gc + Vector3(0, 0, 0.012), Vector3(PI * 0.5, 0, 0)), v2([0.0, 0.0, 0.068, 0.0, 0.0, 0.006]), ramp(3, C("f4e3b8"), C("f4e3b8")), 16)
	pmb.tube("metal", PackedVector3Array([gc + Vector3(0, 0, 0.022), gc + Vector3(0.035, 0.035, 0.022)]), PackedFloat32Array([0.005, 0.003]), 4, C("2a1a14"), C("2a1a14"), true)
	# feed pipe along the floor to a copper cistern on the east bank
	var cis: Vector3 = Vector3(5.0, 0, -0.9)
	pmb.tube("metal", PackedVector3Array([pb + Vector3(0.2, 0.62, 0), pb + Vector3(0.6, 0.6, 0), pb + Vector3(0.75, 0.3, -0.2), Vector3(4.2, 0.28, -0.6), cis + Vector3(-0.35, 0.45, 0)]), PackedFloat32Array([0.05, 0.05, 0.05, 0.05, 0.05]), 10, C(COPPER_LO), C(VERD), true)
	for i in range(4):
		var cl: Vector3 = (pb + Vector3(0.9, 0.0, -0.25)).lerp(Vector3(4.0, 0, -0.58), float(i) / 3.0)
		slab(pmb, "wood", T(cl, Vector3(0, -0.2, 0)), 0.12, 0.26, 0.18, 0.02, C(OAK_LO), C(OAK_HI), 0.0, float(i), false)
	for i in range(4):
		var a5: float = TAU * float(i) / 4.0 + 0.4
		pmb.extrude("wood", T(cis + Vector3(cos(a5) * 0.42, 0, sin(a5) * 0.42), Vector3(0, a5, 0)), octagon(0.05, 0.05, 0.015), PackedVector3Array([Vector3(1.1, 0, 0), Vector3(1, 1.1, 0), Vector3(0.9, 1.15, 0)]), ramp(3, C(OAK_LO), C(OAK_HI)), true, false)
	pmb.lathe("metal", T(cis + Vector3(0, 1.1, 0)), v2([0.0, 0.0, 0.4, 0.0, 0.52, 0.06, 0.55, 0.3, 0.55, 0.9, 0.5, 1.1, 0.55, 1.14, 0.53, 1.18, 0.0, 1.17]), ramp(9, C(VERD), C(COPPER_HI), C(VERD), 0.6), 18, 0.01, 4.0)
	for hy in [1.25, 1.65, 2.05]:
		pmb.lathe("brass", T(cis + Vector3(0, float(hy), 0)), v2([0.55, -0.02, 0.565, -0.012, 0.565, 0.012, 0.55, 0.02]), ramp(4, C(BRASS).darkened(0.3), C(BRASS)), 18)
	pmb.lathe("water", T(cis + Vector3(0, 2.26, 0)), v2([0.0, 0.0, 0.5, 0.0]), ramp(2, C("4fa7c8"), C("4fa7c8")), 18)
	pmb.commit(art, "Waterworks")
	# flywheel, animated
	var fly_node: Node3D = Node3D.new()
	fly_node.name = "Flywheel"
	art.add_child(fly_node)
	fly_node.position = pb + Vector3(0.3, 1.0, 0)
	var whm: MB = MB.new()
	var rim: PackedVector3Array = PackedVector3Array()
	for i in range(33):
		var a6: float = TAU * float(i) / 32.0
		rim.append(Vector3(0.0, cos(a6) * 0.38, sin(a6) * 0.38))
	whm.tube("metal", rim, PackedFloat32Array([0.032]), 8, C(COPPER_HI), C(COPPER_HI), false)
	for i in range(6):
		var a7: float = TAU * float(i) / 6.0
		var sp1: Vector3 = Vector3(0, cos(a7) * 0.06, sin(a7) * 0.06)
		var sp2: Vector3 = Vector3(0.0, cos(a7 + 0.15) * 0.2, sin(a7 + 0.15) * 0.2)
		var sp3: Vector3 = Vector3(0.0, cos(a7) * 0.36, sin(a7) * 0.36)
		whm.tube("brass", PackedVector3Array([sp1, sp2, sp3]), PackedFloat32Array([0.016, 0.012, 0.014]), 6, C(BRASS), C(BRASS).darkened(0.2), false)
	whm.lathe("brass", T(Vector3.ZERO, Vector3(0, 0, PI * 0.5)), v2([0.0, -0.06, 0.06, -0.05, 0.075, 0.0, 0.06, 0.05, 0.0, 0.06]), ramp(5, C(BRASS), C(BRASS).darkened(0.3)), 12)
	whm.commit(fly_node, "FlywheelMesh")
	# --- bellows: static stand, bottom board and nozzle
	var bmb2: MB = MB.new()
	var bb: Vector3 = Vector3(-2.35, 0, 1.0)
	for bx in [-0.25, 0.22]:
		slab(bmb2, "wood", T(bb + Vector3(float(bx), 0, 0), Vector3(0, 0.05, 0)), 0.14, 0.27, 0.62, 0.025, C(OAK_LO), C(OAK_HI), 0.008, float(bx), false)
	var pear: PackedVector2Array = PackedVector2Array()
	for i in range(18):
		var a8: float = TAU * float(i) / 18.0
		pear.append(Vector2(cos(a8) * 0.42 - 0.04, sin(a8) * 0.3 * (0.6 - 0.4 * cos(a8))))
	bmb2.extrude("wood", T(bb + Vector3(0, 0.27, 0)), pear, PackedVector3Array([Vector3(0.97, 0, 0), Vector3(1, 0.012, 0), Vector3(1, 0.035, 0), Vector3(0.97, 0.045, 0)]), ramp(4, C(OAK_LO), C(OAK_HI)), true, true)
	var nz: PackedVector3Array = PackedVector3Array([bb + Vector3(0.3, 0.37, 0), bb + Vector3(0.5, 0.39, 0), bb + Vector3(0.7, 0.41, 0), Vector3(-1.56, 0.42, 1.0)])
	bmb2.tube("metal", nz, PackedFloat32Array([0.05, 0.036, 0.026, 0.02]), 10, C(COPPER_LO), C(COPPER_HI), true)
	bmb2.blob("brass", T(bb + Vector3(0.33, 0.37, 0), Vector3(0, 0, PI * 0.5), Vector3(0.07, 0.05, 0.07)), 4, 10, C(BRASS), C(BRASS).darkened(0.3), 0.0, 0.0)
	bmb2.lathe("brass", T(Vector3(-1.56, 0.42, 1.0), Vector3(0, 0, -PI * 0.5 + 0.05)), v2([0.018, -0.02, 0.026, -0.012, 0.026, 0.0, 0.02, 0.004]), ramp(4, C(BRASS), C(BRASS)), 10)
	bmb2.commit(art, "BellowsBase")
	var body: Node3D = Node3D.new()
	body.name = "BellowsBody"
	art.add_child(body)
	body.position = bb + Vector3(0, 0.315, 0)
	var bod: MB = MB.new()
	var pleat: PackedVector3Array = PackedVector3Array()
	var pcols: PackedColorArray = PackedColorArray()
	for i in range(9):
		var sc: float = 0.97
		if i % 2 == 1:
			sc = 0.86
		pleat.append(Vector3(sc, float(i) * 0.028, 0.0))
		var lc2: Color = C("4a2a18")
		if i % 2 == 0:
			lc2 = C("7a4a2a")
		pcols.append(lc2)
	bod.extrude("cloth", T(Vector3.ZERO), pear, pleat, pcols, false, false)
	bod.extrude("wood", T(Vector3(0, 0.224, 0)), pear, PackedVector3Array([Vector3(0.97, 0, 0), Vector3(1, 0.01, 0), Vector3(1, 0.035, 0), Vector3(0.96, 0.045, 0)]), ramp(4, C(OAK_LO), C(OAK_HI).lightened(0.05)), true, true)
	# handle on the wide end, brass firefly inlay and tacks
	bod.tube("wood", PackedVector3Array([Vector3(-0.42, 0.25, 0), Vector3(-0.62, 0.3, 0), Vector3(-0.78, 0.32, 0)]), PackedFloat32Array([0.04, 0.032, 0.03]), 8, C(OAK_LO), C(OAK_HI), true)
	bod.lathe("brass", T(Vector3(-0.79, 0.32, 0), Vector3(0, 0, PI * 0.5)), v2([0.0, -0.03, 0.04, -0.02, 0.036, 0.02, 0.0, 0.03]), ramp(4, C(BRASS), C(BRASS).darkened(0.3)), 10)
	firefly(bod, T(Vector3(-0.08, 0.272, 0), Vector3(-PI * 0.5, 0, PI * 0.5)) * Transform3D(Basis.from_scale(Vector3(0.8, 0.8, 0.8)), Vector3.ZERO), C(BRASS), C(COPPER_LO), C("ffc060"))
	var tacks: Array = []
	for i in range(18):
		var pp2: Vector2 = pear[i] * 0.97
		tacks.append(Vector3(pp2.x, 0.226, pp2.y)); tacks.append(Vector3(pp2.x, 0.002, pp2.y))
	rivets(bod, "brass", tacks, 0.008, C(BRASS))
	bod.commit(body, "BellowsBodyMesh")
	# --- fireflies: shader-animated, shadowless
	var ffm: MB = MB.new()
	for i in range(90):
		var fp: Vector3 = Vector3(rng.randf_range(-6.0, 6.0), rng.randf_range(0.5, 3.2), rng.randf_range(-9.0, 8.5))
		if i < 30:
			fp.x = signf(fp.x) * rng.randf_range(4.2, 6.2)
		var ph: float = rng.randf()
		var fc: Color = C("d8ff7a").lerp(C("ffd060"), rng.randf())
		fc.a = ph
		ffm.spark("fly", fp, 0.018, fc)
		var halo: Color = fc.darkened(0.7)
		halo.a = ph
		ffm.spark("fly", fp, 0.05, halo)
	ffm.commit(art, "Fireflies", false)
	# --- soft shadowless light: lanterns + pump lamp
	var anim: Animation = Animation.new()
	anim.length = 4.0
	anim.loop_mode = Animation.LOOP_LINEAR
	var li: int = 0
	for lp3 in lights:
		var ol: OmniLight3D = OmniLight3D.new()
		ol.name = "LanternLight" + str(li)
		ol.position = lp3
		ol.light_color = C("ffb46a")
		ol.light_energy = 0.55
		ol.omni_range = 3.6
		ol.omni_attenuation = 1.4
		ol.shadow_enabled = false
		art.add_child(ol)
		var tr: int = anim.add_track(Animation.TYPE_VALUE)
		anim.track_set_path(tr, NodePath(str(ol.name) + ":light_energy"))
		for k in range(9):
			anim.track_insert_key(tr, float(k) * 0.5, 0.48 + 0.12 * sin(float(k) * 2.3 + float(li) * 1.7))
		anim.track_insert_key(tr, 4.0, 0.48 + 0.12 * sin(float(li) * 1.7))
		li += 1
	var pl: OmniLight3D = OmniLight3D.new()
	pl.name = "PumpGlow"
	pl.position = pb + Vector3(-0.6, 2.9, 0.4)
	pl.light_color = C("ffc98a")
	pl.light_energy = 0.45
	pl.omni_range = 4.5
	pl.shadow_enabled = false
	art.add_child(pl)
	var cool: OmniLight3D = OmniLight3D.new()
	cool.name = "CisternGlow"
	cool.position = cis + Vector3(0, 2.6, 0.3)
	cool.light_color = C("7fc7e8")
	cool.light_energy = 0.3
	cool.omni_range = 3.0
	cool.shadow_enabled = false
	art.add_child(cool)
	var wt: int = anim.add_track(Animation.TYPE_VALUE)
	anim.track_set_path(wt, NodePath("Flywheel:rotation"))
	anim.track_insert_key(wt, 0.0, Vector3(0, 0, 0))
	anim.track_insert_key(wt, 4.0, Vector3(-TAU, 0, 0))
	var ap: AnimationPlayer = AnimationPlayer.new()
	ap.name = "CreekAmbience"
	var lib: AnimationLibrary = AnimationLibrary.new()
	lib.add_animation("idle", anim)
	ap.add_animation_library("", lib)
	ap.autoplay = "idle"
	art.add_child(ap)
	return body

# ---------------------------------------------------------------- gate
## Fits 3.5 x 3.2 x .22 centred on origin; label band y .42-.78 kept flat at z <= .11.
static func gate(n: Node3D) -> void:
	var mb: MB = MB.new()
	var xs: Array = [-1.36, -0.7, 0.0, 0.68, 1.37]
	var ws: Array = [0.64, 0.66, 0.7, 0.64, 0.62]
	for i in range(5):
		var pw: float = float(ws[i])
		var tone: Color = C(OAK_HI).darkened(0.08 * float(i % 3))
		mb.extrude("wood", T(Vector3(float(xs[i]), -1.5, 0)), octagon(pw * 0.5 - 0.005, 0.085, 0.018), PackedVector3Array([Vector3(1, 0, 0.01), Vector3(1, 0.02, 0), Vector3(1, 2.95, 0), Vector3(1, 3.0, 0.01)]), ramp(4, C(OAK_LO), tone), true, true, 0.0, float(i))
	# frame stiles and beams
	for sx in [-1.0, 1.0]:
		slab(mb, "wood", T(Vector3(float(sx) * 1.67, -1.6, 0)), 0.16, 3.2, 0.22, 0.03, C("2c1e14"), C("5a3f2a"))
	slab(mb, "wood", T(Vector3(0, 1.42, 0)), 3.3, 0.18, 0.22, 0.03, C("2c1e14"), C("5a3f2a"))
	slab(mb, "wood", T(Vector3(0, -1.6, 0)), 3.3, 0.16, 0.22, 0.03, C("2c1e14"), C("5a3f2a"))
	# copper straps front and back, avoiding the label band
	for sy in [0.08, -1.08]:
		for fz in [1.0, -1.0]:
			slab(mb, "metal", T(Vector3(0, float(sy), float(fz) * 0.09) , Vector3(PI * 0.5 * float(fz) - PI * 0.5 * float(fz), 0, 0)), 3.2, 0.14, 0.035, 0.008, C(COPPER_LO), C(COPPER_HI))
			var rv: Array = []
			for i in range(9):
				rv.append(Vector3(-1.45 + float(i) * 0.3625, float(sy) + 0.07, float(fz) * 0.108))
			rivets(mb, "brass", rv, 0.016, C(BRASS))
	# leaf-scroll hinge straps on the front, flowing creek wave below
	var wave: PackedVector3Array = PackedVector3Array()
	for i in range(41):
		var tt: float = float(i) / 40.0
		wave.append(Vector3(-1.5 + tt * 3.0, -1.32 + sin(tt * TAU * 3.0) * 0.07, 0.1))
	mb.tube("metal", wave, PackedFloat32Array([0.02]), 6, C(VERD), C(COPPER_HI), true)
	var wave2: PackedVector3Array = PackedVector3Array()
	for i in range(41):
		var t2: float = float(i) / 40.0
		wave2.append(Vector3(-1.5 + t2 * 3.0, -1.47 + sin(t2 * TAU * 3.0 + 1.2) * 0.05, 0.1))
	mb.tube("metal", wave2, PackedFloat32Array([0.016]), 6, C(COPPER_HI), C(VERD), true)
	# carved roundel above the label: copper ring, firefly relief, flame rays
	var rc: Vector3 = Vector3(0, 1.0, 0.09)
	mb.lathe("wood", T(rc, Vector3(PI * 0.5, 0, 0)), v2([0.0, 0.035, 0.3, 0.035, 0.34, 0.0]), ramp(3, C("6a4a30"), C(OAK_HI)), 28)
	var ring: PackedVector3Array = arc_pts(rc + Vector3(0, 0, 0.03), 0.34, 0.34, 0.0, TAU, 40)
	mb.tube("metal", ring, PackedFloat32Array([0.028]), 8, C(COPPER_LO), C(COPPER_HI), false)
	for i in range(12):
		var a: float = TAU * float(i) / 12.0
		var r0: float = 0.2
		var r1: float = 0.28
		if i % 2 == 1:
			r1 = 0.25
		mb.tube("brass", PackedVector3Array([rc + Vector3(cos(a) * r0, sin(a) * r0, 0.04), rc + Vector3(cos(a + 0.06) * r1, sin(a + 0.06) * r1, 0.045)]), PackedFloat32Array([0.009, 0.003]), 5, C(BRASS), C(BRASS), true)
	firefly(mb, T(rc + Vector3(0, -0.03, 0.045)) * Transform3D(Basis.from_scale(Vector3(0.95, 0.95, 0.95)), Vector3.ZERO), C(BRASS), C(COPPER_LO), C("ffcf6a"))
	# small fireflies on the beam, back face planking already covered by full-thickness boards
	for i in range(3):
		var fx: float = -1.0 + float(i)
		mb.spark("glow", Vector3(fx * 1.1, 1.51, 0.115), 0.012, C("e8ff9a"))
	# iron shoe
	slab(mb, "metal", T(Vector3(0, -1.6, 0)), 3.5, 0.03, 0.2, 0.005, C("2a2a2c"), C("4a4a4c"))
	mb.commit(n, "CreekGateArt")

# ---------------------------------------------------------------- carving
## Origin = plaque centre (expected court (0,1.9,-7.3)); ground at local y -1.9.
## Reveal text sits at local (0,-.5,.3); all geometry in that region stays z < .26.
static func carving(n: Node3D) -> void:
	var mb: MB = MB.new()
	var g: float = -1.9
	# stone dais
	slab(mb, "stone", T(Vector3(0, g - 0.01, 0.2)), 4.4, 0.16, 1.5, 0.04, C("2e3538"), C("5d6866"), 0.01, 3.0, false)
	slab(mb, "stone", T(Vector3(0, g + 0.15, 0.05)), 3.9, 0.12, 1.0, 0.03, C("394144"), C("6c7775"), 0.0, 0.0, false)
	# columns: hewn stone with copper bands and a twining vine
	for sx in [-1.0, 1.0]:
		var cx: float = float(sx) * 1.7
		var cb: Vector3 = Vector3(cx, g + 0.27, 0)
		slab(mb, "stone", T(cb), 0.5, 0.22, 0.5, 0.04, C("394144"), C("6c7775"))
		mb.lathe("stone", T(cb + Vector3(0, 0.22, 0)), v2([0.2, 0.0, 0.17, 0.08, 0.15, 0.2, 0.14, 1.8, 0.16, 2.2, 0.15, 2.4, 0.2, 2.46, 0.21, 2.55, 0.0, 2.56]), ramp(9, C("40484a"), C("7a8582"), C("8c9894"), 0.85), 12, 0.04, cx)
		for by in [0.55, 1.6]:
			mb.lathe("metal", T(cb + Vector3(0, 0.22 + float(by), 0)), v2([0.15, -0.035, 0.165, -0.025, 0.165, 0.025, 0.15, 0.035]), ramp(4, C(COPPER_LO), C(VERD)), 14)
		var vine: PackedVector3Array = PackedVector3Array()
		for i in range(25):
			var tv: float = float(i) / 24.0
			var a: float = tv * TAU * 2.2 + cx
			vine.append(cb + Vector3(cos(a) * 0.17, 0.25 + tv * 2.1, sin(a) * 0.17))
		mb.tube("wood", vine, fr(25, 0.022, 0.008), 5, C("2c3a22"), C("4e6234"), true)
		for i in range(8):
			var lp: Vector3 = vine[i * 3 + 1]
			mb.leaf("leaf", T(lp, Vector3(-0.4, float(i) * 1.9 + cx, 0)), 0.13, 0.08, C("26402a"), C("5f7e3e"), 0.4)
		# small hanging lantern niche glow on the capital
		mb.lathe("glow", T(cb + Vector3(0, 2.79, 0)), v2([0.0, 0.0, 0.05, 0.03, 0.035, 0.08, 0.0, 0.1]), ramp(4, C("ff9a40"), C("ffe0a0")), 8)
	# lintel arch spanning the columns
	var arch: PackedVector3Array = arc_pts(Vector3(0, 0.55, -0.02), 1.72, 0.65, 0.0, PI, 24)
	mb.tube("stone", arch, PackedFloat32Array([0.12]), 8, C("5a6462"), C("7c8885"), true)
	var arch2: PackedVector3Array = arc_pts(Vector3(0, 0.55, 0.08), 1.62, 0.58, 0.05, PI - 0.05, 24)
	mb.tube("metal", arch2, PackedFloat32Array([0.025]), 6, C(COPPER_LO), C(COPPER_HI), true)
	# plaque: stone disc, copper rim, back stays closed
	mb.lathe("stone", T(Vector3(0, 0, 0), Vector3(PI * 0.5, 0, 0)), v2([0.0, -0.09, 0.82, -0.09, 0.85, -0.06, 0.85, 0.06, 0.8, 0.09, 0.0, 0.09]), ramp(6, C("3c4446"), C("7d8986"), C("9aa6a0"), 0.9), 40)
	var rim: PackedVector3Array = arc_pts(Vector3(0, 0, 0.08), 0.82, 0.82, 0.0, TAU, 56)
	mb.tube("metal", rim, PackedFloat32Array([0.04]), 8, C(COPPER_LO), C(COPPER_HI), false)
	var rim2: PackedVector3Array = arc_pts(Vector3(0, 0, 0.09), 0.7, 0.7, 0.0, TAU, 48)
	mb.tube("brass", rim2, PackedFloat32Array([0.012]), 6, C(BRASS), C(BRASS), false)
	# carved river: three flowing relief lines across the lower plaque (flush, under the reveal)
	for k in range(3):
		var rl: PackedVector3Array = PackedVector3Array()
		var yb: float = -0.38 - float(k) * 0.12
		var half: float = sqrt(maxf(0.68 * 0.68 - yb * yb, 0.01))
		for i in range(25):
			var tt: float = float(i) / 24.0
			rl.append(Vector3(-half + tt * half * 2.0, yb + sin(tt * TAU * 2.0 + float(k)) * 0.03, 0.1))
		mb.tube("metal", rl, PackedFloat32Array([0.014]), 5, C(VERD), C(VERD).lightened(0.2), true)
	# firefly relief, upper plaque, gently luminous
	firefly(mb, T(Vector3(0, 0.12, 0.1)) * Transform3D(Basis.from_scale(Vector3(2.4, 2.4, 1.2)), Vector3.ZERO), C("c8d6c4"), C(COPPER_LO), C("ffcf70"), "stone")
	# light trail from firefly toward the river
	for i in range(6):
		var ta: float = float(i) / 5.0
		mb.spark("glow", Vector3(0.12 + ta * 0.32, -0.08 - ta * 0.24, 0.12), 0.012 + 0.006 * (1.0 - ta), C("ffe7a0"))
	mb.commit(n, "FireflyShrineArt")
	# a few shrine fireflies drifting near the plaque
	var ff: MB = MB.new()
	var rng: RandomNumberGenerator = RandomNumberGenerator.new()
	rng.seed = 9917
	for i in range(14):
		var p: Vector3 = Vector3(rng.randf_range(-1.8, 1.8), rng.randf_range(-1.2, 1.2), rng.randf_range(0.35, 1.2))
		var c: Color = C("e2ff8a")
		c.a = rng.randf()
		ff.spark("fly", p, 0.016, c)
		var h: Color = c.darkened(0.7)
		h.a = c.a
		ff.spark("fly", p, 0.045, h)
	ff.commit(n, "ShrineFireflies", false)
