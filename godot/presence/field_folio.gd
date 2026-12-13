extends RefCounted

# Brann's Forge — Field Folio.
# A tooled-leather folio with foundry brass hardware that unfolds over the material pouch.
# Display only: it never mutates game state. Prices/availability come from the ledger state.

const PATH: Array = ["Basic tools · axe, pick, hammer, bomb glove", "Stocked workshop · grapple, lantern, inventions", "Enchanted anvil · Hollow's Song", "Everburning forge · The Last Hearth"]
const PLACES: Dictionary = {"rat_tail":"Enchanted Kitchen", "lumber":"Pinewood Ruins", "stone":"Sandstone Quarry", "iron":"Sandstone Quarry", "haunted_bone":"Pinewood Ruins", "ember_core":"Ember Foundry boss"}
const NUMERALS: Array = ["I", "II", "III", "IV"]

const PX: float = 0.0004            # metres per label pixel
const BOARD_W: float = 0.176
const BOARD_H: float = 0.214
const PAGE_W: float = 0.162
const PAGE_H: float = 0.200
const GAP: float = 0.006            # half spine width
const TEXT_Z: float = 0.0048        # label plane above the page face
const MAX_DOTS: int = 12
const MAX_ROWS: int = 3
const OPEN_TIME: float = 0.38
const FLIP_TIME: float = 0.30
const CLOSED_ANGLE: float = PI * 0.92

const INK := Color("3a2213")
const INK_SOFT := Color("6e4a2e")
const INK_RUST := Color("9a3f1c")
const INK_GREEN := Color("2f6b3a")
const INK_STAMP := Color("fff3dc")

var keyboard := false
var _m: Dictionary = {}
var _font: SystemFont
var _font_bold: SystemFont

var _folio: Node3D
var _left_board: Node3D
var _right_board: Node3D
var _leaf: Node3D
var _tongue: Node3D
var _clasp_label: Label3D
var _left_cap: Node3D
var _right_cap: Node3D

# Left page (resource)
var _l_count_of: Label3D
var _l_name: Label3D
var _l_qty: Label3D
var _l_avail: Label3D
var _l_where: Label3D
var _dots: Array[MeshInstance3D] = []

# Right page (journey)
var _medals: Array[MeshInstance3D] = []
var _gems: Array[MeshInstance3D] = []
var _rails: Array[MeshInstance3D] = []
var _r_title: Label3D
var _r_sub: Label3D
var _r_next: Label3D
var _r_hint: Label3D
var _row_labels: Array[Label3D] = []
var _row_stamps: Array[MeshInstance3D] = []
var _row_stamp_labels: Array[Label3D] = []
var _seal: Node3D

# Bounded animation state
var _built: bool = false
var _opened: bool = false
var _open_t: float = 0.0
var _clasp_t: float = 0.0
var _flip_t: float = -1.0
var _flip_dir: int = 1
var _press_l: float = 0.0
var _press_r: float = 0.0
var _glow: float = 0.0
var _last_index: int = -1
var _pending_left: Dictionary = {}

# ---------------------------------------------------------------- API

func build(contents: Node3D, clasp: Node3D, left: Node3D, right: Node3D) -> void:
	if _built or contents == null:
		return
	_built = true
	_make_materials()
	_build_tray(contents)
	_build_folio(contents)
	if clasp != null:
		_build_clasp(clasp)
	if left != null:
		_left_cap = _build_selector(left, -1)
	if right != null:
		_right_cap = _build_selector(right, 1)
	preload("res://presence/folio_binding.gd").attach(contents,_folio)
	_apply_open_pose(0.0)
	_apply_left({"count_of": "", "name": "Field Folio", "qty": "", "avail": "", "avail_ok": false, "where": "", "index": 0, "total": 0})
	_sync_journey({}, "", 0)


func sync(state: Dictionary, id: String, count: int, index: int, total: int, opened: bool) -> void:
	if not _built:
		return
	# Opening edge: start the unfold from the folded pose (contents was hidden while closed).
	if opened and not _opened:
		_open_t = 0.0
		_flip_t = -1.0
	_opened = opened
	if not opened:
		_leaf.visible = false
		_pending_left = {}
		_open_t = 0.0
		_flip_t = -1.0
	if _clasp_label != null:
		var clasp_text: String = "CLOSE" if opened else "OPEN"
		if _clasp_label.text != clasp_text:
			_clasp_label.text = clasp_text

	var left_data: Dictionary = _left_data(state, id, count, index, total)
	var changed: bool = _last_index >= 0 and index != _last_index and total > 1
	if changed:
		var dir: int = 1 if index == posmod(_last_index + 1, total) else -1
		if dir > 0:
			_press_r = 1.0
		else:
			_press_l = 1.0
		if opened and _open_t > 0.6:
			_flip_dir = dir
			_flip_t = 0.0
			_pending_left = left_data
		else:
			_apply_left(left_data)
	elif _flip_t >= 0.0:
		_pending_left = left_data
	else:
		_apply_left(left_data)
	_last_index = index
	_sync_journey(state, id, count)


func tick(dt: float) -> void:
	if not _built:
		return
	var step: float = clampf(dt, 0.0, 0.1)
	# Clasp tongue follows open state (clasp is outside contents and always visible).
	var clasp_goal: float = 1.0 if _opened else 0.0
	_clasp_t = move_toward(_clasp_t, clasp_goal, step / 0.18)
	if _tongue != null:
		_tongue.rotation.x = -1.05 * _ease(_clasp_t)
	# Folio unfold.
	if _opened and _open_t < 1.0:
		_open_t = minf(1.0, _open_t + step / OPEN_TIME)
		_apply_open_pose(_open_t)
	# Page leaf.
	if _flip_t >= 0.0:
		var before: float = _flip_t
		_flip_t += step / FLIP_TIME
		if before < 0.5 and _flip_t >= 0.5 and not _pending_left.is_empty():
			_apply_left(_pending_left)
			_pending_left = {}
		if _flip_t >= 1.0:
			_flip_t = -1.0
			if not _pending_left.is_empty():
				_apply_left(_pending_left)
				_pending_left = {}
			_leaf.visible = false
		else:
			_leaf.visible = true
			var e: float = _ease(_flip_t)
			_leaf.rotation.y = PI * e if _flip_dir > 0 else PI * (1.0 - e)
			_leaf.position.z = 0.0085 + 0.012 * sin(PI * _flip_t)
	# Selector press dips.
	_press_l = maxf(0.0, _press_l - step * 6.0)
	_press_r = maxf(0.0, _press_r - step * 6.0)
	if _left_cap != null:
		_left_cap.position.z = 0.005 - 0.004 * _press_l
	if _right_cap != null:
		_right_cap.position.z = 0.005 - 0.004 * _press_r
	# Ember glow on the current-tier gem (one shared material, one property).
	_glow = fmod(_glow + step * 2.4, TAU)
	var ember: StandardMaterial3D = _m.ember
	ember.emission_energy_multiplier = 1.6 + 0.7 * sin(_glow)

# ---------------------------------------------------------------- content

func _left_data(state: Dictionary, id: String, count: int, index: int, total: int) -> Dictionary:
	var d: Dictionary = {}
	d.index = index
	d.total = total
	d.count_of = "%d / %d" % [index + 1, total] if total > 0 else ""
	if id.is_empty():
		d.name = "Pouch is empty"
		d.qty = ""
		d.avail = "GATHER MATERIALS ON ADVENTURES"
		d.avail_ok = false
		d.where = ""
		return d
	d.name = _pretty(id)
	d.qty = "× %d" % maxi(count, 0)
	d.avail_ok = count > 0
	d.avail = ("E TAKE ONE · P CLOSE" if keyboard else "GRIP ONE FROM THE TRAY") if count > 0 else "NONE CARRIED"
	var place: String = str(PLACES.get(id, ""))
	d.where = ("Found at " + place) if not place.is_empty() else ""
	return d


func _apply_left(d: Dictionary) -> void:
	_set_text(_l_count_of, str(d.get("count_of", "")))
	_set_text(_l_name, str(d.get("name", "")))
	_set_text(_l_qty, str(d.get("qty", "")))
	_set_text(_l_avail, str(d.get("avail", "")))
	_l_avail.modulate = INK_GREEN if bool(d.get("avail_ok", false)) else INK_SOFT
	_set_text(_l_where, str(d.get("where", "")))
	var total: int = clampi(int(d.get("total", 0)), 0, MAX_DOTS)
	var index: int = int(d.get("index", 0))
	var spacing: float = 0.0115
	var start: float = -spacing * float(total - 1) * 0.5
	for i in range(MAX_DOTS):
		var dot: MeshInstance3D = _dots[i]
		dot.visible = i < total
		if i >= total:
			continue
		dot.position.x = start + spacing * float(i)
		var selected: bool = i == index
		var want: Material = _m.brass if selected else _m.iron
		if dot.material_override != want:
			dot.material_override = want
		dot.scale = Vector3.ONE * (1.55 if selected else 1.0)


func _sync_journey(state: Dictionary, id: String, count: int) -> void:
	var tier: int = int(state.get("tier", 0))
	if tier == 0 and state.get("donations", null) is Dictionary:
		tier = int(state.donations.get("tier", 0))
	tier = clampi(tier, 0, 4)
	var finished: bool = tier >= 4

	# Four-tier journey: reached = brass, current = brass + ember gem, ahead = iron.
	var next_ready: bool = false
	var next: Dictionary = {}
	var upgrades: Variant = state.get("upgrades", [])
	if upgrades is Array:
		for u in upgrades:
			if u is Dictionary and int(u.get("tier", 0)) == tier + 1:
				next = u
	var alts: Array = []
	if not next.is_empty():
		var costs: Variant = next.get("costs", [])
		if costs is Dictionary:
			alts.append(costs)
		elif costs is Array:
			for c in costs:
				if c is Dictionary:
					alts.append(c)

	var rows: Array = []
	var reserved: Dictionary = state.get("workshop",{}).get("donations",{})
	for alt in alts:
		if rows.size() >= MAX_ROWS:
			break
		var parts: PackedStringArray = []
		var ready: bool = true
		for res in alt:
			var rid: String = str(res)
			var need: int = int(alt[res])
			var owned: int = _owned(state, rid, id, count)
			if reserved.get("tier") == tier+1 and int(reserved.get("option",0)) == rows.size():
				owned += int(reserved.get("counts",{}).get(rid,0))
			if owned < need:
				ready = false
			parts.append("%s %d/%d" % [_pretty(rid), owned, need])
		if parts.is_empty():
			continue
		next_ready = next_ready or ready
		rows.append({"text": " + ".join(parts), "ready": ready})

	for i in range(4):
		var n: int = i + 1
		var medal_mat: Material = _m.brass if (tier > 0 and n <= tier) else _m.iron
		if n == tier + 1 and next_ready:
			medal_mat = _m.copper
		if _medals[i].material_override != medal_mat:
			_medals[i].material_override = medal_mat
		_gems[i].visible = n == tier
	for i in range(3):
		var rail_mat: Material = _m.brass if (i + 2) <= tier else _m.iron_dark
		if _rails[i].material_override != rail_mat:
			_rails[i].material_override = rail_mat

	if tier == 0:
		_set_text(_r_title, "Workshop ledger")
		_set_text(_r_sub, "")
	else:
		var path: String = str(PATH[tier - 1])
		var split: PackedStringArray = path.split(" · ")
		_set_text(_r_title, split[0])
		_set_text(_r_sub, split[1] if split.size() > 1 else "")

	_seal.visible = finished
	if finished:
		_set_text(_r_next, "The Last Hearth burns")
		_r_next.modulate = INK_RUST
		_set_text(_r_hint, "ALL FOUR TIERS FORGED")
	elif rows.is_empty():
		_set_text(_r_next, "Talk to Brann for the next step" if tier > 0 else "Ask Brann at the forge")
		_r_next.modulate = INK_SOFT
		_set_text(_r_hint, "")
	else:
		var nname: String = str(next.get("name", ""))
		if nname.is_empty():
			nname = str(PATH[tier]).split(" · ")[0]
		_set_text(_r_next, "NEXT · " + nname)
		_r_next.modulate = INK_RUST
		_set_text(_r_hint, "OFFER ANY ONE ROW" if rows.size() > 1 else "OFFER")

	for i in range(MAX_ROWS):
		var show: bool = (not finished) and i < rows.size()
		_row_labels[i].visible = show
		_row_stamps[i].visible = show
		_row_stamp_labels[i].visible = show
		if not show:
			continue
		var row: Dictionary = rows[i]
		var ready_row: bool = bool(row.ready)
		_set_text(_row_labels[i], ("or " if i > 0 else "") + str(row.text))
		_row_labels[i].modulate = INK if ready_row else INK_SOFT
		var stamp_mat: Material = _m.ready if ready_row else _m.locked
		if _row_stamps[i].material_override != stamp_mat:
			_row_stamps[i].material_override = stamp_mat
		_set_text(_row_stamp_labels[i], "READY" if ready_row else "NEED")


func _owned(state: Dictionary, rid: String, id: String, count: int) -> int:
	if rid == "rat_tail" and state.has("tails"):
		return int(state.get("tails", 0))
	var resources: Variant = state.get("resources", null)
	if resources is Dictionary and resources.has(rid):
		return int(resources[rid])
	if rid == id:
		return count
	return 0


func _pretty(rid: String) -> String:
	var s: String = rid.replace("_", " ").strip_edges()
	if s.is_empty():
		return s
	return s.substr(0, 1).to_upper() + s.substr(1)


func _set_text(label: Label3D, text: String) -> void:
	if label != null and label.text != text:
		label.text = text

# ---------------------------------------------------------------- animation pose

func _apply_open_pose(t: float) -> void:
	var e: float = _ease(t)
	_left_board.rotation.y = CLOSED_ANGLE * (1.0 - e)
	_folio.scale = Vector3.ONE * lerpf(0.82, 1.0, e)
	# Slight rise and settle as it unfolds.
	_folio.position.y = 0.152 - 0.03 * (1.0 - e)


func _ease(t: float) -> float:
	var x: float = clampf(t, 0.0, 1.0)
	return 1.0 - pow(1.0 - x, 3.0)

# ---------------------------------------------------------------- construction

func _make_materials() -> void:
	_m.leather = _mat(Color("7b3a24"), 0.82, 0.0)
	_m.leather_dark = _mat(Color("4d2216"), 0.88, 0.0)
	_m.parchment = _mat(Color("f3e3bf"), 0.95, 0.0)
	_m.parchment_edge = _mat(Color("e2cc9e"), 0.95, 0.0)
	_m.brass = _mat(Color("d8a648"), 0.38, 0.75)
	_m.copper = _mat(Color("cf7a3e"), 0.40, 0.70)
	_m.iron = _mat(Color("6a6870"), 0.55, 0.55)
	_m.iron_dark = _mat(Color("45434a"), 0.60, 0.50)
	_m.ready = _mat(Color("4f8f4c"), 0.70, 0.0)
	_m.locked = _mat(Color("b07a32"), 0.70, 0.0)
	var ember: StandardMaterial3D = _mat(Color("ff9a3c"), 0.4, 0.0)
	ember.emission_enabled = true
	ember.emission = Color("ff7a24")
	ember.emission_energy_multiplier = 1.8
	_m.ember = ember
	_font = SystemFont.new()
	_font.font_names = PackedStringArray(["Palatino Linotype", "Book Antiqua", "Georgia", "DejaVu Serif", "Noto Serif", "serif"])
	_font_bold = SystemFont.new()
	_font_bold.font_names = _font.font_names
	_font_bold.font_weight = 700


func _mat(c: Color, rough: float, metal: float) -> StandardMaterial3D:
	var m: StandardMaterial3D = StandardMaterial3D.new()
	m.albedo_color = c
	m.roughness = rough
	m.metallic = metal
	return m


func _build_tray(contents: Node3D) -> void:
	# Low leather stage under the preview: top face at y=0.030, preview floor at 0.035.
	var tray: Node3D = Node3D.new()
	tray.name = "FolioTray"
	contents.add_child(tray)
	tray.rotation.x = -PI * 0.5
	_slab(tray, Vector3(0.162, 0.162, 0.006), Vector3(0, 0, 0.020), 0.040, _m.brass)
	_slab(tray, Vector3(0.150, 0.150, 0.008), Vector3(0, 0, 0.026), 0.036, _m.leather_dark)
	for i in range(4):
		var a: float = PI * 0.25 + PI * 0.5 * float(i)
		_cyl(tray, 0.0045, 0.003, Vector3(cos(a) * 0.056, sin(a) * 0.056, 0.031), _m.brass, true)


func _build_folio(contents: Node3D) -> void:
	_folio = Node3D.new()
	_folio.name = "FieldFolio"
	contents.add_child(_folio)
	_folio.position = Vector3(0.0, 0.152, -0.080)
	_folio.rotation.x = -0.34

	# Spine: leather strap with three brass hinge knuckles (outer two fixed, middle turns with left board).
	_box(_folio, Vector3(GAP * 2.0 + 0.004, BOARD_H, 0.006), Vector3(0, BOARD_H * 0.5, -0.004), _m.leather_dark)
	_right_board = Node3D.new()
	_folio.add_child(_right_board)
	_right_board.position = Vector3(GAP, 0, 0)
	_left_board = Node3D.new()
	_folio.add_child(_left_board)
	_left_board.position = Vector3(-GAP, 0, 0)
	for k in range(3):
		var y: float = BOARD_H * (0.18 + 0.32 * float(k))
		var holder: Node3D = _left_board if k == 1 else _folio
		var x: float = GAP if k == 1 else 0.0
		var knuckle: MeshInstance3D = _cyl(holder, 0.0055, 0.048, Vector3(x, y, -0.002), _m.brass, false)
		knuckle.name = "Hinge%d" % k

	_build_board(_right_board, 1)
	_build_board(_left_board, -1)
	_build_left_page(_page_root(_left_board, -1))
	_build_right_page(_page_root(_right_board, 1))

	# Turning leaf, hidden until a browse.
	_leaf = Node3D.new()
	_folio.add_child(_leaf)
	_leaf.position = Vector3(0, 0, 0.0085)
	_slab(_leaf, Vector3(PAGE_W, PAGE_H - 0.004, 0.0015), Vector3(GAP + PAGE_W * 0.5, BOARD_H * 0.5, 0), 0.004, _m.parchment)
	_leaf.visible = false


func _build_board(board: Node3D, side: int) -> void:
	var cx: float = float(side) * BOARD_W * 0.5
	var cy: float = BOARD_H * 0.5
	# Cover (behind) and page block (front, face at z=0.004).
	_slab(board, Vector3(BOARD_W, BOARD_H, 0.008), Vector3(cx, cy, -0.004), 0.010, _m.leather)
	_slab(board, Vector3(PAGE_W + 0.004, PAGE_H + 0.004, 0.0025), Vector3(cx, cy, 0.00125), 0.006, _m.parchment_edge)
	_slab(board, Vector3(PAGE_W, PAGE_H, 0.0015), Vector3(cx + float(side) * 0.0005, cy, 0.00325), 0.005, _m.parchment)
	# Brass corner guards on the two outer corners (tasteful asymmetry: top guard larger).
	var ox: float = float(side) * (BOARD_W - 0.006)
	for top in [true, false]:
		var y: float = BOARD_H - 0.006 if top else 0.006
		var guard: float = 0.030 if top else 0.022
		var sy: float = -1.0 if top else 1.0
		_box(board, Vector3(guard, 0.006, 0.010), Vector3(ox - float(side) * (guard * 0.5 - 0.003), y, -0.004), _m.brass)
		_box(board, Vector3(0.006, guard, 0.010), Vector3(ox, y + sy * (guard * 0.5 - 0.003), -0.004), _m.brass)
		_cyl(board, 0.0022, 0.002, Vector3(ox - float(side) * 0.006, y + sy * 0.006, 0.0012), _m.iron_dark, true)
	# Copper inlay rule under the page header.
	_box(board, Vector3(PAGE_W - 0.018, 0.0016, 0.0008), Vector3(cx, cy + 0.072, 0.0044), _m.copper)


func _page_root(board: Node3D, side: int) -> Node3D:
	var p: Node3D = Node3D.new()
	board.add_child(p)
	p.position = Vector3(float(side) * BOARD_W * 0.5, BOARD_H * 0.5, TEXT_Z)
	return p


func _build_left_page(p: Node3D) -> void:
	_label(p, "FIELD FOLIO", Vector3(-0.072, 0.086, 0), 22, INK_RUST, 0.09, HORIZONTAL_ALIGNMENT_LEFT, _font_bold)
	_l_count_of = _label(p, "", Vector3(0.072, 0.086, 0), 22, INK_SOFT, 0.05, HORIZONTAL_ALIGNMENT_RIGHT, _font_bold)
	_l_name = _label(p, "", Vector3(0, 0.050, 0), 43, INK, 0.150, HORIZONTAL_ALIGNMENT_CENTER, _font_bold)
	_l_qty = _label(p, "", Vector3(0, 0.012, 0), 74, INK, 0.150, HORIZONTAL_ALIGNMENT_CENTER, _font_bold)
	_l_avail = _label(p, "", Vector3(0, -0.024, 0), 26, INK_GREEN, 0.150, HORIZONTAL_ALIGNMENT_CENTER, _font_bold)
	_l_where = _label(p, "", Vector3(0, -0.048, 0), 24, INK_SOFT, 0.150, HORIZONTAL_ALIGNMENT_CENTER, _font)
	# Browse beads on a copper thread.
	_box(p, Vector3(0.140, 0.0012, 0.0006), Vector3(0, -0.076, -0.0004), _m.copper)
	for i in range(MAX_DOTS):
		var dot: MeshInstance3D = _cyl(p, 0.0032, 0.0018, Vector3(0, -0.076, 0.0004), _m.iron, true)
		dot.visible = false
		_dots.append(dot)


func _build_right_page(p: Node3D) -> void:
	_label(p, "FORGE JOURNEY", Vector3(-0.072, 0.086, 0), 22, INK_RUST, 0.12, HORIZONTAL_ALIGNMENT_LEFT, _font_bold)
	# Four-tier medallion track.
	var xs: Array = [-0.054, -0.018, 0.018, 0.054]
	for i in range(3):
		var rail: MeshInstance3D = _box(p, Vector3(0.026, 0.0028, 0.0012), Vector3((float(xs[i]) + float(xs[i + 1])) * 0.5, 0.058, -0.0002), _m.iron_dark)
		_rails.append(rail)
	for i in range(4):
		var x: float = float(xs[i])
		var medal: MeshInstance3D = _cyl(p, 0.0105, 0.003, Vector3(x, 0.058, 0.0004), _m.iron, true)
		medal.rotation.x = 0.0
		medal.mesh = _octo_disc(0.0105, 0.003)
		_medals.append(medal)
		var gem: MeshInstance3D = _cyl(p, 0.0045, 0.003, Vector3(x, 0.058, 0.0026), _m.ember, true)
		gem.visible = false
		_gems.append(gem)
		_label(p, str(NUMERALS[i]), Vector3(x, 0.040, 0), 22, INK_SOFT, 0.03, HORIZONTAL_ALIGNMENT_CENTER, _font_bold)
	_r_title = _label(p, "", Vector3(0, 0.020, 0), 34, INK, 0.150, HORIZONTAL_ALIGNMENT_CENTER, _font_bold)
	_r_sub = _label(p, "", Vector3(0, 0.004, 0), 21, INK_SOFT, 0.150, HORIZONTAL_ALIGNMENT_CENTER, _font)
	_r_next = _label(p, "", Vector3(0, -0.017, 0), 26, INK_RUST, 0.150, HORIZONTAL_ALIGNMENT_CENTER, _font_bold)
	_r_hint = _label(p, "", Vector3(0, -0.031, 0), 18, INK_SOFT, 0.150, HORIZONTAL_ALIGNMENT_CENTER, _font_bold)
	for i in range(MAX_ROWS):
		var y: float = -0.048 - 0.019 * float(i)
		var row: Label3D = _label(p, "", Vector3(-0.074, y, 0), 22, INK, 0.113, HORIZONTAL_ALIGNMENT_LEFT, _font)
		row.visible = false
		_row_labels.append(row)
		var stamp: MeshInstance3D = _slab(p, Vector3(0.034, 0.0135, 0.0012), Vector3(0.059, y, -0.0002), 0.003, _m.locked)
		stamp.visible = false
		_row_stamps.append(stamp)
		var sl: Label3D = _label(p, "", Vector3(0.059, y, 0.0008), 18, INK_STAMP, 0.034, HORIZONTAL_ALIGNMENT_CENTER, _font_bold)
		sl.visible = false
		_row_stamp_labels.append(sl)
	# Finished seal: ember heart in a brass ring.
	_seal = Node3D.new()
	p.add_child(_seal)
	_seal.position = Vector3(0, -0.064, -0.0002)
	var ring: MeshInstance3D = MeshInstance3D.new()
	ring.mesh = _octo_disc(0.020, 0.002)
	ring.material_override = _m.brass
	_seal.add_child(ring)
	var heart: MeshInstance3D = _cyl(_seal, 0.012, 0.003, Vector3(0, 0, 0.0018), _m.ember, true)
	heart.rotation.x = 0.0
	heart.mesh = _octo_disc(0.012, 0.003)
	_seal.visible = false


func _build_selector(root: Node3D, side: int) -> Node3D:
	# Root is pre-rotated (-PI/3 about X) so its local +Z faces the reader.
	var base: MeshInstance3D = _slab(root, Vector3(0.088, 0.088, 0.008), Vector3(0, 0, -0.002), 0.026, _m.brass)
	base.name = "SelectorBase"
	var cap: Node3D = Node3D.new()
	root.add_child(cap)
	cap.position = Vector3(0, 0, 0.005)
	_slab(cap, Vector3(0.072, 0.072, 0.006), Vector3.ZERO, 0.021, _m.leather)
	var chev: Node3D = Node3D.new()
	cap.add_child(chev)
	chev.position = Vector3(0, 0, 0.0042)
	var bar_a: MeshInstance3D = _box(chev, Vector3(0.030, 0.008, 0.004), Vector3(0.001 * float(side), 0.0085, 0), _m.brass)
	bar_a.rotation.z = -0.80 * float(side)
	var bar_b: MeshInstance3D = _box(chev, Vector3(0.030, 0.008, 0.004), Vector3(0.001 * float(side), -0.0085, 0), _m.brass)
	bar_b.rotation.z = 0.80 * float(side)
	# Chevron points toward +X for side=1 and -X for side=-1 (no mirrored transforms).
	return cap


func _build_clasp(clasp: Node3D) -> void:
	# Foundry clasp plate with anvil inlay and a lifting tongue.
	_slab(clasp, Vector3(0.100, 0.080, 0.008), Vector3(0, 0, -0.004), 0.018, _m.brass)
	_slab(clasp, Vector3(0.082, 0.062, 0.004), Vector3(0, 0, 0.001), 0.013, _m.leather_dark)
	var anvil: Node3D = Node3D.new()
	clasp.add_child(anvil)
	anvil.position = Vector3(-0.018, 0.004, 0.004)
	_box(anvil, Vector3(0.030, 0.008, 0.003), Vector3(0.002, 0.008, 0), _m.copper)
	_prism_horn(anvil, Vector3(-0.017, 0.008, 0))
	_box(anvil, Vector3(0.012, 0.010, 0.003), Vector3(0.003, -0.001, 0), _m.copper)
	_box(anvil, Vector3(0.024, 0.006, 0.003), Vector3(0.003, -0.009, 0), _m.copper)
	for i in range(4):
		var cx: float = 0.040 if i % 2 == 0 else -0.040
		var cy: float = 0.030 if i < 2 else -0.030
		_cyl(clasp, 0.0035, 0.003, Vector3(cx, cy, 0.0005), _m.iron_dark, true)
	_tongue = Node3D.new()
	clasp.add_child(_tongue)
	_tongue.position = Vector3(0.020, 0.024, 0.006)
	_slab(_tongue, Vector3(0.034, 0.050, 0.005), Vector3(0, -0.025, 0), 0.008, _m.brass)
	var pin: MeshInstance3D = _cyl(_tongue, 0.004, 0.036, Vector3(0, 0, 0), _m.brass, false)
	pin.rotation.z = PI * 0.5
	_clasp_label = _label(_tongue, "OPEN", Vector3(0, -0.027, 0.0032), 26, Color("4a2a12"), 0.034, HORIZONTAL_ALIGNMENT_CENTER, _font_bold)

# ---------------------------------------------------------------- mesh helpers

func _label(parent: Node3D, text: String, pos: Vector3, size: int, color: Color, width_m: float, align: HorizontalAlignment, font: Font) -> Label3D:
	var l: Label3D = Label3D.new()
	parent.add_child(l)
	l.text = text
	l.position = pos
	l.pixel_size = PX
	l.font = font
	l.font_size = size if width_m >= 0.05 else mini(20,size)
	l.outline_size = 0
	l.modulate = color
	l.width = width_m / PX
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.horizontal_alignment = align
	l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	l.double_sided = false
	l.shaded = false
	l.render_priority = 2
	l.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	l.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return l


func _box(parent: Node3D, size: Vector3, pos: Vector3, mat: Material) -> MeshInstance3D:
	var mi: MeshInstance3D = MeshInstance3D.new()
	var bm: BoxMesh = BoxMesh.new()
	bm.size = size
	mi.mesh = bm
	mi.material_override = mat
	mi.position = pos
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi)
	return mi


func _cyl(parent: Node3D, radius: float, height: float, pos: Vector3, mat: Material, face_z: bool) -> MeshInstance3D:
	var mi: MeshInstance3D = MeshInstance3D.new()
	var cm: CylinderMesh = CylinderMesh.new()
	cm.top_radius = radius
	cm.bottom_radius = radius
	cm.height = height
	cm.radial_segments = 8
	cm.rings = 0
	mi.mesh = cm
	mi.material_override = mat
	mi.position = pos
	if face_z:
		mi.rotation.x = PI * 0.5
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi)
	return mi


func _prism_horn(parent: Node3D, pos: Vector3) -> void:
	var mi: MeshInstance3D = MeshInstance3D.new()
	var pm: PrismMesh = PrismMesh.new()
	pm.size = Vector3(0.008, 0.010, 0.003)
	pm.left_to_right = 1.0
	mi.mesh = pm
	mi.material_override = _m.copper
	mi.position = pos
	mi.rotation.z = PI * 0.5
	parent.add_child(mi)


func _slab(parent: Node3D, size: Vector3, pos: Vector3, chamfer: float, mat: Material) -> MeshInstance3D:
	var mi: MeshInstance3D = MeshInstance3D.new()
	mi.mesh = _chamfer_slab(size.x, size.y, size.z, chamfer)
	mi.material_override = mat
	mi.position = pos
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi)
	return mi


func _octo_disc(radius: float, thickness: float) -> ArrayMesh:
	var d: float = radius * 2.0
	return _chamfer_slab(d, d, thickness, radius * 0.586)


# Octagonal-chamfer slab in XY, extruded along Z. Triangles wound clockwise seen from outside.
func _chamfer_slab(w: float, h: float, d: float, c: float) -> ArrayMesh:
	var hw: float = w * 0.5
	var hh: float = h * 0.5
	var hd: float = d * 0.5
	var cc: float = minf(c, minf(hw, hh) * 0.95)
	# Outline counter-clockwise viewed from +Z.
	var pts: PackedVector2Array = PackedVector2Array([
		Vector2(hw, -hh + cc), Vector2(hw, hh - cc), Vector2(hw - cc, hh), Vector2(-hw + cc, hh),
		Vector2(-hw, hh - cc), Vector2(-hw, -hh + cc), Vector2(-hw + cc, -hh), Vector2(hw - cc, -hh)])
	var st: SurfaceTool = SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var n: int = pts.size()
	var front: Vector3 = Vector3(0, 0, hd)
	var back: Vector3 = Vector3(0, 0, -hd)
	for i in range(n):
		var a: Vector2 = pts[i]
		var b: Vector2 = pts[(i + 1) % n]
		# Front (+Z): centre, b, a is clockwise from +Z.
		st.set_normal(Vector3(0, 0, 1))
		st.set_uv(Vector2(0.5, 0.5)); st.add_vertex(front)
		st.set_uv(Vector2(b.x / w + 0.5, 0.5 - b.y / h)); st.add_vertex(Vector3(b.x, b.y, hd))
		st.set_uv(Vector2(a.x / w + 0.5, 0.5 - a.y / h)); st.add_vertex(Vector3(a.x, a.y, hd))
		# Back (-Z): centre, a, b is clockwise from -Z.
		st.set_normal(Vector3(0, 0, -1))
		st.set_uv(Vector2(0.5, 0.5)); st.add_vertex(back)
		st.set_uv(Vector2(a.x / w + 0.5, 0.5 - a.y / h)); st.add_vertex(Vector3(a.x, a.y, -hd))
		st.set_uv(Vector2(b.x / w + 0.5, 0.5 - b.y / h)); st.add_vertex(Vector3(b.x, b.y, -hd))
		# Side: outward normal is right of travel a->b; from outside a is left, b right, +Z up.
		var e: Vector2 = (b - a).normalized()
		var nrm: Vector3 = Vector3(e.y, -e.x, 0)
		var ta: Vector3 = Vector3(a.x, a.y, hd)
		var tb: Vector3 = Vector3(b.x, b.y, hd)
		var bb: Vector3 = Vector3(b.x, b.y, -hd)
		var ba: Vector3 = Vector3(a.x, a.y, -hd)
		st.set_normal(nrm)
		st.set_uv(Vector2(0, 0)); st.add_vertex(ta)
		st.set_uv(Vector2(1, 0)); st.add_vertex(tb)
		st.set_uv(Vector2(1, 1)); st.add_vertex(bb)
		st.set_uv(Vector2(0, 0)); st.add_vertex(ta)
		st.set_uv(Vector2(1, 1)); st.add_vertex(bb)
		st.set_uv(Vector2(0, 1)); st.add_vertex(ba)
	return st.commit()
