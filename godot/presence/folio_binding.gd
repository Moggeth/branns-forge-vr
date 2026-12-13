extends RefCounted

# Brann's Forge — Field Folio binding.
# Additive physical case for field_folio.gd: a brass pouch collar and leather-wrapped stem,
# a hinged scallop-cornered dark leather deck under the tray and both selectors, selector
# cradles, a folding easel back support up to the book, a gilt ledge on the book and small
# ink flourishes on both pages. Built once; no per-frame work.
#
# Draw calls (max 5): deck leather, deck gold, book ledge gold, left page ink, right page ink.
# All geometry is vertex-coloured into shared materials. Triangles wound clockwise from outside.

const NODE_NAME: String = "FolioBinding"
const POUCH: Vector3 = Vector3(0.0, -0.14, 0.0)
const BOOK_POS: Vector3 = Vector3(0.0, 0.152, -0.08)
const BOOK_TILT: float = -0.34
const BOARD_W: float = 0.176
const BOARD_H: float = 0.214
const PAGE_Z: float = 0.0043          # decals sit above parchment (0.004) and under labels (0.0048)
const TRAY_BOTTOM: float = 0.017
const DECK_HW: float = 0.100

const C_LEATHER: Color = Color("3e1d12")
const C_LEATHER_MID: Color = Color("4d2216")
const C_LEATHER_EDGE: Color = Color("2c140c")
const C_EMBOSS: Color = Color("62301d")
const C_GOLD: Color = Color("d8a648")
const C_GOLD_DARK: Color = Color("a3772e")
const C_GOLD_BRIGHT: Color = Color("f0cb72")
const C_INK: Color = Color("6e4a2e")
const C_INK_RUST: Color = Color("9a3f1c")


static func attach(contents: Node3D, book: Node3D) -> void:
	if contents == null or contents.get_node_or_null(NODE_NAME) != null:
		return
	var root: Node3D = Node3D.new()
	root.name = NODE_NAME
	contents.add_child(root)

	var leather_mat: StandardMaterial3D = _vc_mat(0.86, 0.0)
	var gold_mat: StandardMaterial3D = _vc_mat(0.36, 0.72)

	var tilt: float = BOOK_TILT
	if book != null and absf(book.rotation.x) > 0.01:
		tilt = book.rotation.x
	var book_xf: Transform3D = Transform3D(Basis(Vector3.RIGHT, tilt), BOOK_POS)

	var sel: Array = _find_selectors(contents)
	var deck_top: float = TRAY_BOTTOM - 0.002
	for x in sel:
		var xf: Transform3D = x
		deck_top = minf(deck_top, _lowest_y(xf) - 0.004)

	var L: Dictionary = _batch()
	var G: Dictionary = _batch()
	_build_stem(L, G, deck_top, sel)
	_build_deck(L, G, deck_top)
	for x in sel:
		var xf2: Transform3D = x
		_build_wing_and_cradle(L, G, deck_top, xf2)
	_build_back_support(L, G, deck_top, book_xf)
	_commit(root, L, leather_mat, "BindingLeather")
	_commit(root, G, gold_mat, "BindingGold")

	if book == null:
		return
	var B: Dictionary = _batch()
	_build_book_ledge(B)
	_commit(book, B, gold_mat, "BindingLedge")

	var left_board: Node3D = null
	var right_board: Node3D = null
	for child in book.get_children():
		if child is MeshInstance3D or child is Label3D or not (child is Node3D):
			continue
		var n: Node3D = child
		if n.position.x < -0.001 and left_board == null:
			left_board = n
		elif n.position.x > 0.001 and right_board == null:
			right_board = n
	if left_board != null:
		var PL: Dictionary = _batch()
		_page_flourish(PL, -1)
		_commit(left_board, PL, leather_mat, "BindingInkLeft")
	if right_board != null:
		var PR: Dictionary = _batch()
		_page_flourish(PR, 1)
		_commit(right_board, PR, leather_mat, "BindingInkRight")

# ---------------------------------------------------------------- discovery

static func _find_selectors(contents: Node3D) -> Array:
	var out: Array = []
	var search: Node = contents
	var bases: Array[Node] = search.find_children("SelectorBase", "MeshInstance3D", true, false)
	for b in bases:
		var r: Node = b.get_parent()
		if r is Node3D:
			var xf: Variant = _rel_xform(r, contents)
			if xf is Transform3D:
				out.append(xf)
		if out.size() >= 2:
			break
	if out.is_empty():
		var tb: Basis = Basis(Vector3.RIGHT, -PI / 3.0)
		out.append(Transform3D(tb, Vector3(-0.19, 0.035, 0.0)))
		out.append(Transform3D(tb, Vector3(0.19, 0.035, 0.0)))
	return out


static func _rel_xform(node: Node3D, ancestor: Node3D) -> Variant:
	var t: Transform3D = Transform3D.IDENTITY
	var n: Node = node
	while n != null and n != ancestor:
		if n is Node3D:
			var n3: Node3D = n
			t = n3.transform * t
		n = n.get_parent()
	if n == ancestor:
		return t
	if node.is_inside_tree() and ancestor.is_inside_tree():
		return ancestor.global_transform.affine_inverse() * node.global_transform
	return null


static func _lowest_y(xf: Transform3D) -> float:
	var m: float = 1.0e9
	for sx in [-1.0, 1.0]:
		for sy in [-1.0, 1.0]:
			var p: Vector3 = xf * Vector3(0.05 * sx, 0.05 * sy, -0.012)
			m = minf(m, p.y)
	return m

# ---------------------------------------------------------------- parts

static func _flat(y: float, x: float, z: float) -> Transform3D:
	# Local XY outline lies in contents XZ, local +Z becomes +Y.
	return Transform3D(Basis(Vector3.RIGHT, -PI * 0.5), Vector3(x, y, z))


static func _build_stem(L: Dictionary, G: Dictionary, deck_top: float, sel: Array) -> void:
	var deck_bottom: float = deck_top - 0.008
	# Brass collar seated in the pouch opening.
	var co: PackedVector2Array = _ngon(0.046, 8, PI / 8.0)
	var ci: PackedVector2Array = _ngon(0.033, 8, PI / 8.0)
	_ring(G, co, ci, -0.004, 0.004, _flat(POUCH.y, 0.0, 0.0), C_GOLD, C_GOLD_DARK)
	# Four leather straps from collar to stem.
	for k in range(4):
		var a: float = PI * 0.25 + PI * 0.5 * float(k)
		var d: Vector3 = Vector3(cos(a), 0.0, sin(a))
		_beam(L, POUCH + d * 0.040 + Vector3(0, 0.004, 0), Vector3(0, POUCH.y + 0.05, 0) + d * 0.017, 0.010, 0.003, Vector3.UP, C_LEATHER_MID)
		_disc(G, POUCH + d * 0.040 + Vector3(0, 0.005, 0), Vector3.UP, 0.004, 0.003, C_GOLD_BRIGHT)
	# Leather-wrapped octagonal stem with gold bands.
	var stem: PackedVector2Array = _ngon(0.016, 8, PI / 8.0)
	var h0: float = POUCH.y + 0.002
	var h1: float = deck_bottom - 0.004
	_prism(L, stem, 0.0, h1 - h0, _flat(h0, 0.0, 0.0), C_LEATHER, C_LEATHER_MID)
	var band: PackedVector2Array = _ngon(0.0195, 8, PI / 8.0)
	for f in [0.12, 0.55, 0.9]:
		var y: float = lerpf(h0, h1, f)
		_prism(G, band, -0.0025, 0.0025, _flat(y, 0.0, 0.0), C_GOLD, C_GOLD_DARK)
	# Flared gold mount under the deck.
	_prism(G, _ngon(0.036, 8, PI / 8.0), 0.0, 0.004, _flat(h1, 0.0, 0.0), C_GOLD, C_GOLD_DARK)
	# Spider braces to deck corners and to each wing.
	var mid: Vector3 = Vector3(0, lerpf(h0, h1, 0.55), 0)
	for k in range(4):
		var a2: float = PI * 0.25 + PI * 0.5 * float(k)
		var tip: Vector3 = Vector3(cos(a2) * 0.098, deck_bottom, sin(a2) * 0.098)
		_beam(G, mid + Vector3(cos(a2), 0, sin(a2)) * 0.017, tip, 0.005, 0.003, Vector3.UP, C_GOLD_DARK)
	for x in sel:
		var xf: Transform3D = x
		if absf(xf.origin.x) < 0.14:
			continue
		var tip2: Vector3 = Vector3(xf.origin.x * 0.92, deck_bottom, xf.origin.z)
		var from: Vector3 = Vector3(signf(xf.origin.x) * 0.017, lerpf(h0, h1, 0.9) - 0.006, 0)
		_beam(G, from, tip2, 0.006, 0.003, Vector3.UP, C_GOLD_DARK)


static func _build_deck(L: Dictionary, G: Dictionary, deck_top: float) -> void:
	var xf: Transform3D = _flat(deck_top, 0.0, 0.0)
	var r: float = 0.017
	_prism(G, _scallop(DECK_HW, DECK_HW, r, -0.003, 4), -0.010, -0.007, xf, C_GOLD, C_GOLD_DARK)
	_prism(L, _scallop(DECK_HW, DECK_HW, r, 0.0, 4), -0.008, 0.0, xf, C_LEATHER, C_LEATHER_EDGE)
	# Raised gold inlay rule following the scallops.
	_ring(G, _scallop(DECK_HW, DECK_HW, r, 0.008, 4), _scallop(DECK_HW, DECK_HW, r, 0.0105, 4), 0.0, 0.0012, xf, C_GOLD_BRIGHT, C_GOLD_DARK)
	# Embossed leather band inside the rule.
	_ring(L, _scallop(DECK_HW, DECK_HW, r, 0.013, 4), _scallop(DECK_HW, DECK_HW, r, 0.017, 4), 0.0, 0.0008, xf, C_EMBOSS, C_LEATHER_MID)
	# Quatrefoil rosettes in each scalloped corner, outside the tray footprint.
	for sx in [-1.0, 1.0]:
		for sz in [-1.0, 1.0]:
			_rosette(G, Vector3(sx * 0.079, deck_top, sz * 0.079), 0.0032)
	# Little gilt studs on edge midpoints (front stud bolder for hierarchy).
	_disc(G, Vector3(0, deck_top + 0.0006, 0.093), Vector3.UP, 0.0042, 0.002, C_GOLD_BRIGHT)
	_disc(G, Vector3(0.093, deck_top + 0.0006, 0), Vector3.UP, 0.003, 0.002, C_GOLD)
	_disc(G, Vector3(-0.093, deck_top + 0.0006, 0), Vector3.UP, 0.003, 0.002, C_GOLD)


static func _build_wing_and_cradle(L: Dictionary, G: Dictionary, deck_top: float, sxf: Transform3D) -> void:
	var s: float = 1.0 if sxf.origin.x >= 0.0 else -1.0
	var ax: float = absf(sxf.origin.x)
	var x_in: float = DECK_HW + 0.004
	var x_out: float = ax + 0.054
	if x_out - x_in > 0.03:
		var hw: float = (x_out - x_in) * 0.5
		var cx: float = s * (x_in + hw)
		var hz: float = 0.054
		var wxf: Transform3D = _flat(deck_top - 0.0005, cx, sxf.origin.z)
		_prism(G, _scallop(hw, hz, 0.013, -0.003, 4), -0.0095, -0.0065, wxf, C_GOLD, C_GOLD_DARK)
		_prism(L, _scallop(hw, hz, 0.013, 0.0, 4), -0.0075, 0.0, wxf, C_LEATHER, C_LEATHER_EDGE)
		_ring(G, _scallop(hw, hz, 0.013, 0.006, 4), _scallop(hw, hz, 0.013, 0.0085, 4), 0.0, 0.0012, wxf, C_GOLD_BRIGHT, C_GOLD_DARK)
		# Embossed lozenge on the inboard half, a small asymmetric leaf on the outboard tip.
		var lz: Vector3 = Vector3(s * (x_in + 0.026), deck_top - 0.0005, sxf.origin.z)
		_prism(L, _diamond(0.012, 0.022), 0.0, 0.0010, _flat(lz.y, lz.x, lz.z), C_EMBOSS, C_LEATHER_MID)
		_disc(G, lz + Vector3(0, 0.0012, 0), Vector3.UP, 0.0026, 0.0015, C_GOLD_BRIGHT)
		# Hinge: three knuckles along Z at the deck/wing joint.
		var hx: float = s * (DECK_HW + 0.002)
		for k in range(3):
			var z0: float = sxf.origin.z - 0.036 + 0.024 * float(k)
			var c: Color = C_GOLD if k == 1 else C_GOLD_DARK
			_cyl(G, Vector3(hx, deck_top - 0.003, z0 + 0.0015), Vector3(hx, deck_top - 0.003, z0 + 0.0225), 0.0042, c)
		_disc(G, Vector3(hx, deck_top - 0.003, sxf.origin.z - 0.038), Vector3(0, 0, -1), 0.0028, 0.002, C_GOLD_BRIGHT)
	# Cradle behind the selector base (selector-local, base back face at z=-0.006).
	var back: Transform3D = sxf
	_prism(G, _scallop(0.053, 0.053, 0.010, 0.0, 4), -0.0125, -0.0105, back, C_GOLD, C_GOLD_DARK)
	_prism(L, _scallop(0.050, 0.050, 0.010, 0.0, 4), -0.0105, -0.0065, back, C_LEATHER, C_LEATHER_EDGE)
	# Legs and rear prop down to the wing.
	for lx in [-0.034, 0.034]:
		var top: Vector3 = sxf * Vector3(lx, -0.040, -0.0125)
		_leg(G, top, deck_top)
	var rear: Vector3 = sxf * Vector3(0.0, 0.034, -0.0125)
	_leg(G, rear, deck_top)
	_disc(G, sxf * Vector3(0.0, 0.034, -0.0130), sxf.basis * Vector3(0, 0, -1), 0.004, 0.002, C_GOLD_BRIGHT)


static func _leg(G: Dictionary, top: Vector3, deck_top: float) -> void:
	var foot: Vector3 = Vector3(top.x, deck_top, top.z)
	if top.y - foot.y < 0.004:
		return
	_beam(G, top, foot, 0.006, 0.003, Vector3.FORWARD, C_GOLD_DARK)
	_disc(G, foot + Vector3(0, 0.0008, 0), Vector3.UP, 0.0055, 0.0016, C_GOLD)


static func _build_back_support(L: Dictionary, G: Dictionary, deck_top: float, bxf: Transform3D) -> void:
	var hinge_z: float = -0.093
	var hy: float = deck_top + 0.003
	# Rear hinge block across the deck back.
	_cyl(G, Vector3(-0.068, hy, hinge_z), Vector3(0.068, hy, hinge_z), 0.0032, C_GOLD_DARK)
	# Two easel arms up to the gilt ledge under the book.
	var mids: Array = []
	for sx in [-1.0, 1.0]:
		var base: Vector3 = Vector3(sx * 0.056, hy, hinge_z)
		var top: Vector3 = bxf * Vector3(sx * 0.056, -0.0062, -0.0075)
		_beam(L, base, top, 0.012, 0.0045, Vector3.FORWARD, C_LEATHER_MID)
		_cyl(G, base + Vector3(-0.009, 0, 0), base + Vector3(0.009, 0, 0), 0.0045, C_GOLD)
		_disc(G, top.lerp(base, 0.06) + Vector3(0, 0, -0.0026), Vector3(0, 0, -1), 0.0028, 0.0015, C_GOLD_BRIGHT)
		mids.append(base.lerp(top, 0.5) + Vector3(0, 0, -0.0028))
	var ma: Vector3 = mids[0]
	var mb: Vector3 = mids[1]
	_beam(G, ma, mb, 0.005, 0.003, Vector3.FORWARD, C_GOLD)
	# Folding central prop with a knee, resting on a pad behind the spine.
	var pbase: Vector3 = Vector3(0.0, hy, hinge_z - 0.004)
	var ptop: Vector3 = bxf * Vector3(0.0, 0.07, -0.0118)
	var knee: Vector3 = pbase.lerp(ptop, 0.48) + Vector3(0, 0, -0.022)
	_beam(L, pbase, knee, 0.015, 0.005, Vector3.FORWARD, C_LEATHER)
	_beam(L, knee, ptop, 0.015, 0.005, Vector3.FORWARD, C_LEATHER)
	_cyl(G, knee + Vector3(-0.012, 0, 0), knee + Vector3(0.012, 0, 0), 0.0058, C_GOLD)
	_disc(G, knee + Vector3(0.0125, 0, 0), Vector3.RIGHT, 0.0035, 0.002, C_GOLD_BRIGHT)
	_disc(G, knee + Vector3(-0.0125, 0, 0), Vector3.LEFT, 0.0035, 0.002, C_GOLD_BRIGHT)
	_cyl(G, pbase + Vector3(-0.011, 0, 0), pbase + Vector3(0.011, 0, 0), 0.0050, C_GOLD)
	# Gilt strap tips on the prop.
	_disc(G, knee.lerp(ptop, 0.5) + (knee - pbase).normalized().cross(Vector3.RIGHT) * 0.0028, (ptop - knee).normalized().cross(Vector3.RIGHT), 0.0034, 0.0014, C_GOLD_BRIGHT)


static func _build_book_ledge(B: Dictionary) -> void:
	# Book-local; everything stays below y=0 so the moving left board and leaf never cross it.
	var lxf: Transform3D = Transform3D(Basis(Vector3.RIGHT, -PI * 0.5), Vector3(0.0, -0.0048, -0.002))
	_prism(B, _scallop(0.186, 0.0095, 0.004, 0.0, 3), 0.0, 0.0042, lxf, C_GOLD, C_GOLD_DARK)
	_ring(B, _scallop(0.186, 0.0095, 0.004, 0.0015, 3), _scallop(0.186, 0.0095, 0.004, 0.0032, 3), 0.0042, 0.0050, lxf, C_GOLD_BRIGHT, C_GOLD)
	# Hanging lozenge crest under the spine with an ember-coloured cabochon.
	_prism(B, _diamond(0.0105, 0.012), -0.0018, 0.0018, Transform3D(Basis.IDENTITY, Vector3(0, -0.017, 0.004)), C_GOLD, C_GOLD_DARK)
	_disc(B, Vector3(0, -0.017, 0.0062), Vector3.BACK, 0.0036, 0.0016, Color("e0782e"))
	# End finials.
	for sx in [-1.0, 1.0]:
		_disc(B, Vector3(sx * 0.1875, -0.0026, -0.002), Vector3(sx, 0, 0), 0.0058, 0.003, C_GOLD_DARK)
	# Pad behind the spine where the folding prop rests (clear of the board swing, z < -0.0085).
	_disc(B, Vector3(0.0, 0.07, -0.0098), Vector3.FORWARD, 0.010, 0.0022, C_GOLD)


static func _page_flourish(P: Dictionary, side: int) -> void:
	var cx: float = float(side) * BOARD_W * 0.5
	var cy: float = BOARD_H * 0.5
	var c: Vector2 = Vector2(cx, cy)
	# Diamond terminals on the copper header rule ends.
	for sx in [-1.0, 1.0]:
		_decal_poly(P, _diamond(0.0042, 0.0042), c + Vector2(sx * 0.0745, 0.072), C_INK_RUST)
	# Bottom corner curls with a tail running toward the centre (mirrored by curl direction).
	for sx in [-1.0, 1.0]:
		var o: Vector2 = c + Vector2(sx * 0.068, -0.0945)
		_spiral(P, o, 0.0045, 0.0009, 1.35, -sx, C_INK)
		var tail: PackedVector2Array = PackedVector2Array()
		for i in range(7):
			var t: float = float(i) / 6.0
			tail.append(o + Vector2(-sx * (0.0045 + 0.018 * t), -0.0045 + 0.0016 * sin(t * PI)))
		_ribbon(P, tail, 0.0009, 0.0003, C_INK)
		_decal_poly(P, _diamond(0.0016, 0.0028), o + Vector2(-sx * 0.0245, -0.0035), C_INK)
	# Centre sprig: three leaves and a dot.
	var s: Vector2 = c + Vector2(0.0, -0.0935)
	_decal_poly(P, _diamond(0.0016, 0.0034), s + Vector2(0, 0.0012), C_INK_RUST)
	_decal_poly(P, _leaf(0.0042, 0.0014, 0.5), s + Vector2(-0.0042, -0.0008), C_INK)
	_decal_poly(P, _leaf(0.0042, 0.0014, -0.5), s + Vector2(0.0042, -0.0008), C_INK)

# ---------------------------------------------------------------- outlines

static func _scallop(hw: float, hh: float, r: float, inset: float, seg: int) -> PackedVector2Array:
	# Rectangle with concave quarter-circle notches at each corner; consistent point count per inset.
	var w: float = hw - inset
	var h: float = hh - inset
	var rr: float = maxf(r + inset, 0.0005)
	var out: PackedVector2Array = PackedVector2Array()
	var corners: Array = [Vector2(hw, -hh), Vector2(hw, hh), Vector2(-hw, hh), Vector2(-hw, -hh)]
	var starts: Array = [PI, PI * 1.5, TAU, PI * 0.5]
	for k in range(4):
		var cc: Vector2 = corners[k]
		var a0: float = starts[k]
		for i in range(seg + 1):
			var a: float = a0 - (PI * 0.5) * float(i) / float(seg)
			var p: Vector2 = cc + Vector2(cos(a), sin(a)) * rr
			# Keep inset outlines inside their own rectangle.
			p.x = clampf(p.x, -w, w)
			p.y = clampf(p.y, -h, h)
			out.append(p)
	return out


static func _ngon(r: float, n: int, phase: float) -> PackedVector2Array:
	var out: PackedVector2Array = PackedVector2Array()
	for i in range(n):
		var a: float = phase + TAU * float(i) / float(n)
		out.append(Vector2(cos(a), sin(a)) * r)
	return out


static func _diamond(hw: float, hh: float) -> PackedVector2Array:
	return PackedVector2Array([Vector2(0, -hh), Vector2(hw, 0), Vector2(0, hh), Vector2(-hw, 0)])


static func _leaf(ln: float, wid: float, ang: float) -> PackedVector2Array:
	var out: PackedVector2Array = PackedVector2Array()
	var pts: Array = [Vector2(-ln, 0), Vector2(-ln * 0.3, -wid), Vector2(ln * 0.4, -wid * 0.7), Vector2(ln, 0), Vector2(ln * 0.3, wid), Vector2(-ln * 0.4, wid * 0.7)]
	for p in pts:
		var v: Vector2 = p
		out.append(v.rotated(ang))
	return out

# ---------------------------------------------------------------- batch geometry

static func _batch() -> Dictionary:
	# Plain Arrays are shared by reference, so appends never copy the whole buffer.
	return {"v": [], "n": [], "c": []}


static func _tri(b: Dictionary, p0: Vector3, p1: Vector3, p2: Vector3, n: Vector3, col: Color) -> void:
	# Godot front faces are clockwise as seen from the normal side.
	var v: Array = b.v
	var nn: Array = b.n
	var cc: Array = b.c
	if (p1 - p0).cross(p2 - p0).dot(n) > 0.0:
		v.append(p0); v.append(p2); v.append(p1)
	else:
		v.append(p0); v.append(p1); v.append(p2)
	for i in range(3):
		nn.append(n)
		cc.append(col)


static func _quad(b: Dictionary, p0: Vector3, p1: Vector3, p2: Vector3, p3: Vector3, n: Vector3, col: Color) -> void:
	_tri(b, p0, p1, p2, n, col)
	_tri(b, p0, p2, p3, n, col)


static func _orient(pts: PackedVector2Array) -> float:
	var a: float = 0.0
	for i in range(pts.size()):
		var p: Vector2 = pts[i]
		var q: Vector2 = pts[(i + 1) % pts.size()]
		a += p.x * q.y - q.x * p.y
	return 1.0 if a >= 0.0 else -1.0


static func _prism(b: Dictionary, pts: PackedVector2Array, z0: float, z1: float, xf: Transform3D, top: Color, side: Color) -> void:
	var idx: PackedInt32Array = Geometry2D.triangulate_polygon(pts)
	var up: Vector3 = (xf.basis * Vector3(0, 0, 1)).normalized()
	for i in range(0, idx.size(), 3):
		var a: Vector2 = pts[idx[i]]
		var bb: Vector2 = pts[idx[i + 1]]
		var c: Vector2 = pts[idx[i + 2]]
		_tri(b, xf * Vector3(a.x, a.y, z1), xf * Vector3(bb.x, bb.y, z1), xf * Vector3(c.x, c.y, z1), up, top)
		_tri(b, xf * Vector3(a.x, a.y, z0), xf * Vector3(bb.x, bb.y, z0), xf * Vector3(c.x, c.y, z0), -up, side.darkened(0.25))
	var o: float = _orient(pts)
	for i in range(pts.size()):
		var p: Vector2 = pts[i]
		var q: Vector2 = pts[(i + 1) % pts.size()]
		var e: Vector2 = q - p
		if e.length_squared() < 1.0e-12:
			continue
		e = e.normalized()
		var nrm: Vector3 = (xf.basis * Vector3(e.y * o, -e.x * o, 0.0)).normalized()
		_quad(b, xf * Vector3(p.x, p.y, z1), xf * Vector3(q.x, q.y, z1), xf * Vector3(q.x, q.y, z0), xf * Vector3(p.x, p.y, z0), nrm, side)


static func _ring(b: Dictionary, outer: PackedVector2Array, inner: PackedVector2Array, z0: float, z1: float, xf: Transform3D, top: Color, side: Color) -> void:
	var up: Vector3 = (xf.basis * Vector3(0, 0, 1)).normalized()
	var o: float = _orient(outer)
	var n: int = mini(outer.size(), inner.size())
	for i in range(n):
		var j: int = (i + 1) % n
		var p: Vector2 = outer[i]
		var q: Vector2 = outer[j]
		var pin: Vector2 = inner[i]
		var qi: Vector2 = inner[j]
		_quad(b, xf * Vector3(p.x, p.y, z1), xf * Vector3(q.x, q.y, z1), xf * Vector3(qi.x, qi.y, z1), xf * Vector3(pin.x, pin.y, z1), up, top)
		var e: Vector2 = q - p
		if e.length_squared() > 1.0e-12:
			e = e.normalized()
			var nrm: Vector3 = (xf.basis * Vector3(e.y * o, -e.x * o, 0.0)).normalized()
			_quad(b, xf * Vector3(p.x, p.y, z1), xf * Vector3(q.x, q.y, z1), xf * Vector3(q.x, q.y, z0), xf * Vector3(p.x, p.y, z0), nrm, side)
		var ei: Vector2 = qi - pin
		if ei.length_squared() > 1.0e-12:
			ei = ei.normalized()
			var nrm_i: Vector3 = (xf.basis * Vector3(-ei.y * o, ei.x * o, 0.0)).normalized()
			_quad(b, xf * Vector3(pin.x, pin.y, z1), xf * Vector3(qi.x, qi.y, z1), xf * Vector3(qi.x, qi.y, z0), xf * Vector3(pin.x, pin.y, z0), nrm_i, side)


static func _frame(axis: Vector3, hint: Vector3) -> Basis:
	# Basis whose Z is axis.
	var z: Vector3 = axis.normalized()
	var h: Vector3 = hint
	if absf(z.dot(h.normalized())) > 0.95:
		h = Vector3.RIGHT if absf(z.x) < 0.9 else Vector3.UP
	var x: Vector3 = h.cross(z).normalized()
	var y: Vector3 = z.cross(x).normalized()
	return Basis(x, y, z)


static func _beam(b: Dictionary, a: Vector3, c: Vector3, width: float, thick: float, face: Vector3, col: Color) -> void:
	var d: Vector3 = c - a
	if d.length() < 0.0005:
		return
	var bs: Basis = _frame(d, face)
	var xf: Transform3D = Transform3D(bs, a)
	var hw: float = width * 0.5
	var ht: float = thick * 0.5
	var outline: PackedVector2Array = PackedVector2Array([Vector2(hw, -ht), Vector2(hw, ht), Vector2(-hw, ht), Vector2(-hw, -ht)])
	_prism(b, outline, 0.0, d.length(), xf, col.lightened(0.06), col)


static func _cyl(b: Dictionary, a: Vector3, c: Vector3, r: float, col: Color) -> void:
	var d: Vector3 = c - a
	if d.length() < 0.0005:
		return
	_prism(b, _ngon(r, 8, PI / 8.0), 0.0, d.length(), Transform3D(_frame(d, Vector3.UP), a), col.lightened(0.08), col)


static func _disc(b: Dictionary, center: Vector3, normal: Vector3, r: float, thick: float, col: Color) -> void:
	_prism(b, _ngon(r, 8, PI / 8.0), -thick * 0.5, thick * 0.5, Transform3D(_frame(normal, Vector3.UP), center), col, col.darkened(0.2))


static func _rosette(G: Dictionary, at: Vector3, r: float) -> void:
	for k in range(4):
		var a: float = PI * 0.5 * float(k)
		_disc(G, at + Vector3(cos(a), 0, sin(a)) * r * 1.05 + Vector3(0, 0.0007, 0), Vector3.UP, r, 0.0014, C_GOLD)
	_disc(G, at + Vector3(0, 0.0013, 0), Vector3.UP, r * 0.75, 0.0016, C_GOLD_BRIGHT)


static func _decal_poly(b: Dictionary, pts: PackedVector2Array, at: Vector2, col: Color) -> void:
	var idx: PackedInt32Array = Geometry2D.triangulate_polygon(pts)
	for i in range(0, idx.size(), 3):
		var p0: Vector2 = pts[idx[i]] + at
		var p1: Vector2 = pts[idx[i + 1]] + at
		var p2: Vector2 = pts[idx[i + 2]] + at
		_tri(b, Vector3(p0.x, p0.y, PAGE_Z), Vector3(p1.x, p1.y, PAGE_Z), Vector3(p2.x, p2.y, PAGE_Z), Vector3.BACK, col)


static func _ribbon(b: Dictionary, pts: PackedVector2Array, w0: float, w1: float, col: Color) -> void:
	var n: int = pts.size()
	if n < 2:
		return
	for i in range(n - 1):
		var p: Vector2 = pts[i]
		var q: Vector2 = pts[i + 1]
		var e: Vector2 = (q - p).normalized()
		var nrm: Vector2 = Vector2(-e.y, e.x)
		var wa: float = lerpf(w0, w1, float(i) / float(n - 1)) * 0.5
		var wb: float = lerpf(w0, w1, float(i + 1) / float(n - 1)) * 0.5
		var a0: Vector2 = p + nrm * wa
		var a1: Vector2 = p - nrm * wa
		var b0: Vector2 = q + nrm * wb
		var b1: Vector2 = q - nrm * wb
		_quad(b, Vector3(a0.x, a0.y, PAGE_Z), Vector3(b0.x, b0.y, PAGE_Z), Vector3(b1.x, b1.y, PAGE_Z), Vector3(a1.x, a1.y, PAGE_Z), Vector3.BACK, col)


static func _spiral(b: Dictionary, center: Vector2, r0: float, w: float, turns: float, dir: float, col: Color) -> void:
	var pts: PackedVector2Array = PackedVector2Array()
	var steps: int = 14
	for i in range(steps + 1):
		var t: float = float(i) / float(steps)
		var a: float = PI * 0.5 + dir * TAU * turns * t
		var r: float = r0 * (1.0 - 0.78 * t)
		pts.append(center + Vector2(cos(a), sin(a)) * r)
	_ribbon(b, pts, w, w * 0.45, col)
	_decal_poly(b, _ngon(w * 0.9, 6, 0.0), pts[pts.size() - 1], col)


static func _vc_mat(rough: float, metal: float) -> StandardMaterial3D:
	var m: StandardMaterial3D = StandardMaterial3D.new()
	m.vertex_color_use_as_albedo = true
	m.albedo_color = Color.WHITE
	m.roughness = rough
	m.metallic = metal
	return m


static func _commit(parent: Node3D, b: Dictionary, mat: Material, nm: String) -> void:
	var src: Array = b.v
	if src.is_empty():
		return
	var arrays: Array = []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = PackedVector3Array(src)
	arrays[Mesh.ARRAY_NORMAL] = PackedVector3Array(b.n)
	arrays[Mesh.ARRAY_COLOR] = PackedColorArray(b.c)
	var mesh: ArrayMesh = ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	var mi: MeshInstance3D = MeshInstance3D.new()
	mi.name = nm
	mi.mesh = mesh
	mi.material_override = mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi)
