extends RefCounted
## Runtime adapters for the metre-scale authored smithy kit. Mechanics own collision.
const KIT := "res://assets/smithy/"
const Layout = preload("res://smithy_layout.gd")
const ZoneArt = preload("res://authored_zone_kit.gd")

static func place(parent: Node3D, asset: String, at := Vector3.ZERO, size := Vector3.ONE) -> Node3D:
	var scene := load(KIT + asset + ".glb") as PackedScene
	var model := scene.instantiate() as Node3D
	preload("res://timber_finish.gd").dress_model(model)
	model.position = at
	model.scale = size
	parent.add_child(model)
	return model

## glTF COLOR_0 drives these landscape materials. Godot imports the array but can
## leave the StandardMaterial vertex-colour flag disabled for untextured surfaces.
static func use_authored_colors(model: Node3D) -> void:
	var materials := {}
	for part: MeshInstance3D in model.find_children("*","MeshInstance3D",true,false):
		for index in part.mesh.get_surface_count():
			if not part.mesh.surface_get_format(index) & Mesh.ARRAY_FORMAT_COLOR: continue
			var base := part.get_active_material(index) as StandardMaterial3D
			if base == null: continue
			if not materials.has(base):
				var finish := base.duplicate() as StandardMaterial3D
				finish.vertex_color_use_as_albedo = true
				materials[base] = finish
			part.set_surface_override_material(index,materials[base])

## Draw repeated static artwork in batches while keeping each original material and local pose.
static func repeat_model(parent: Node3D, asset: String, poses: Array[Transform3D]) -> void:
	if poses.is_empty(): return
	var scene := load(KIT + asset + ".glb") as PackedScene
	var model := scene.instantiate() as Node3D
	preload("res://timber_finish.gd").dress_model(model)
	var parts: Array = []
	ZoneArt.collect_mesh_parts(model, Transform3D.IDENTITY, parts)
	if model is MeshInstance3D: parts.append({"mesh":model.mesh, "pose":model.transform, "material":model.material_override})
	model.free()
	for part in parts:
		var batch := MultiMesh.new()
		batch.transform_format = MultiMesh.TRANSFORM_3D
		batch.mesh = part.mesh
		if asset == "landscape/meadow_edge":
			var colored := (part.mesh as ArrayMesh).duplicate() as ArrayMesh
			for index in colored.get_surface_count():
				var finish := ShaderMaterial.new()
				finish.shader = preload("res://smithy_breeze.gdshader")
				colored.surface_set_material(index,finish)
			batch.mesh = colored
		batch.instance_count = poses.size()
		for i in poses.size(): batch.set_instance_transform(i, poses[i] * part.pose)
		var holder := MultiMeshInstance3D.new()
		holder.name = asset.get_file().to_pascal_case()
		holder.material_override = part.material
		holder.multimesh = batch
		parent.add_child(holder)

static func paved_court(parent: Node3D) -> void:
	var center := Vector3(0,0,4)
	var lanes := [[Layout.SPAWN, center], [center, Vector3(16,0,4)], [Vector3(-8,0,1), Vector3(8,0,1)]]
	for i in Layout.DESTINATIONS.size(): lanes.append([center, Layout.gate_position(i)])
	var squares := {}
	for lane in lanes:
		var start: Vector3 = lane[0]
		var finish: Vector3 = lane[1]
		var steps := ceili(start.distance_to(finish) / 0.5)
		for step in steps + 1:
			var point := start.lerp(finish, float(step) / maxi(1,steps))
			squares[Vector2i(roundi(point.x / 2.0),roundi(point.z / 2.0))] = true
	var poses: Array[Transform3D] = []
	# The cross-aisle ends where the armory's own slabs begin. The previous
	# last slab overlapped them by 1.6 m and flickered when approaching.
	var seam := Layout.ARMORY_ENTRY.x
	var joint := (seam - 13.0) / 2.0
	for cell: Vector2i in squares:
		var quarter := posmod(cell.x * 7 + cell.y, 4)
		var position := Vector3(cell.x * 2, 0.006, cell.y * 2)
		var orientation := Basis(Vector3.UP, quarter * PI/2)
		if cell.x >= 7 and cell.y == 2:
			orientation = orientation.scaled(Vector3(joint * 0.5,1,1))
			position.x = seam - (8.5 - cell.x) * joint
		poses.append(Transform3D(orientation,position))
	# The covered workshop floor ends at z=.10. Cut a half course to close
	# the strip of exposed grass between it and the broad entry paving.
	for col in range(-4,5):
		var apron := Basis(Vector3.UP, PI * posmod(col,2)).scaled(Vector3(1,1,0.45))
		poses.append(Transform3D(apron,Vector3(col*2,0.004,0.55)))
	repeat_model(parent, "smithy/court_tile", poses)
	plant_borders(parent)

## Keep new plants outside every walking route. Heights follow the two raised
## masonry bed profiles and all stems are batched together for the whole yard.
static func plant_borders(parent: Node3D) -> void:
	var drifts: Array[Transform3D] = []
	var rng := RandomNumberGenerator.new()
	rng.seed = 7651
	for x in [-13.43,33.83]:
		for k in 29:
			var z := -12.2 + k * 0.71
			if absf(z-3.2) < 2.5 or absf(z+10.6) < 1.4: continue
			var size := rng.randf_range(0.65,1.13)
			var angle := PI*0.5 + rng.randf_range(-0.27,0.27)
			drifts.append(Transform3D(Basis(Vector3.UP,angle).scaled(Vector3.ONE*size),Vector3(x,0,z)))
	for bed in [Vector3(-12.75,0.34,3.2),Vector3(33.74,0.34,3.2),Vector3(-9.1,0.34,-13.0),Vector3(9.1,0.34,-13.0)]:
		# The strip between the ninth bay and the garden wall is narrower
		# than a full bed. Compress only the across-bed axis of its flowers.
		var width := 0.36 if bed.x > 30.0 else 1.0
		for j in 4:
			var offset := Vector3(width*(0.17 if j % 2 else -0.18),0,j*0.84-1.26)
			var axis := Basis(Vector3.UP,PI*0.5+rng.randf_range(-0.19,0.19))
			drifts.append(Transform3D(axis.scaled(Vector3(width,1,1)),bed+offset))
	for tree in [Vector3(-12.3,0.33,-10.6),Vector3(12.3,0.33,-10.6),Vector3(-13.5,0.33,13.3),Vector3(32.7,0.33,13.3),Vector3(18.4,0.33,-10.8)]:
		for j in 4:
			var ring := Basis(Vector3.UP,j*PI*0.5)
			drifts.append(Transform3D(ring.scaled(Vector3.ONE*0.83),tree+ring*Vector3(0,0,0.58)))
	# Plant the isolated squares between the long portal paths and flank the
	# gallery entrance. Keep the full two-metre approach to each gate open.
	for bed in [Vector3(-8,0,8),Vector3(8,0,8),Vector3(-2,0,12),Vector3(2,0,12),Vector3(14.2,0,2),Vector3(14.2,0,6),Vector3(-5,0,4),Vector3(-7,0,4)]:
		for j in 3:
			var angle := rng.randf_range(-0.33,0.33) + (j%2)*PI
			drifts.append(Transform3D(Basis(Vector3.UP,angle),bed+Vector3(0,0,(j-1)*0.46)))
	repeat_model(parent, "landscape/meadow_edge", drifts)

## Pocket doors work with the existing trigger or click action. The ray target leaves feet free.
static func doorway(parent: Node3D, asset: String, at: Vector3, action: String) -> Node3D:
	var gate := Node3D.new()
	parent.add_child(gate)
	gate.position = at
	gate.set_meta("kind", "button")
	gate.set_meta("action", action)
	var archive := action.begins_with("museum:")
	var portal = preload("res://portal_kit/portal_kit.gd").create("starfall_ridge" if archive else "sky_garden")
	portal.name = "PortalVisuals"
	portal.pocket_frame = KIT + asset + ".glb"
	portal.view_id = ("museum" if archive else "bellworks") if action.ends_with("enter") else "forge_yard"
	portal.glow_color = Color("7abfbd" if archive else "ebb666")
	gate.add_child(portal)
	var area := Area3D.new()
	area.name = "DoorwayInteraction"
	area.collision_mask = 0
	area.position.y = 1.2
	gate.add_child(area)
	var box := BoxShape3D.new()
	box.size = Vector3(1.30,2.35,0.14)
	var collider := CollisionShape3D.new()
	collider.shape = box
	area.add_child(collider)
	return gate
