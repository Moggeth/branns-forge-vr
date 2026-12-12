extends RefCounted
## Art placements in yard metres. The working stations and slots remain owned by gameplay.
const Art := preload("res://smithy_art.gd")

static func dress(yard: Node3D) -> void:
	_garden(yard)
	_textiles(yard)
	var mill := preload("res://home/highmill.gd").new()
	mill.name = "HighMill"
	yard.add_child(mill)
	var model := Art.place(mill, "home/highmill", Vector3(-6.0,0,22.0))
	mill.bind(model)
	for part in model.find_children("*","MeshInstance3D",true,false):
		part.add_to_group("distant_horizon")
	var life := preload("res://home/yard_life.gd").new()
	life.name = "YardLife"
	yard.add_child(life)
	preload("res://home/home_light.gd").dress(yard)

## Shared sign for the four shorter trips. Actions stay with the destinations.
static func trail_button(yard: Node3D, row: int, action: String, caption: String) -> void:
	var stand := yard.get_node_or_null("GardenTrails") as Node3D
	if stand == null:
		stand = Node3D.new()
		stand.name = "GardenTrails"
		stand.position = Vector3(-7.42,0,4.18)
		stand.rotation.y = PI / 2
		yard.add_child(stand)
		Art.place(stand,"home/easel",Vector3.ZERO,Vector3(1.07,1.15,1.0))
		Art.place(stand,"fixtures/furniture_plaque",Vector3(0,1.40,0.06),Vector3(1.9,1.72,0.9))
		WorldZones.body(stand,Vector3(0,1.12,-0.04),Vector3(1.91,2.20,0.16),"solid","wood")
		var note := WorldZones.label(stand,"Little Wing   ·   J to cycle   ·   H to perch   ·   R to pulse",Vector3(0,2.12,0.084),15)
		note.pixel_size = 0.0025
		note.visibility_range_end = 3.8
	var button := Node3D.new()
	stand.add_child(button)
	button.name = "Trail%d" % row
	button.position = Vector3(0,1.84-0.36*row,0.14)
	button.set_meta("kind","button")
	button.set_meta("action",action)
	WorkshopScene.button_face(button,Vector3(1.71,0.26,0.075))
	WorldZones.body(button,Vector3.ZERO,Vector3(1.71,0.29,0.10))
	var label := WorldZones.label(button,caption,Vector3(0,0,0.064),23)
	label.pixel_size = 0.0033
	label.visibility_range_end = 6.2

## Keep the pins on the beams. UV2 from Blender contains each free edge's
## wind weight and the pennants' phase. Share one material per textile.
static func _textiles(yard: Node3D) -> void:
	var cloth := {}
	for side in [-1.0,1.0]:
		_hang(yard, cloth, "guild_banner", Vector3(side*5.34,3.98,0.11))
		_hang(yard, cloth, "guild_banner", Vector3(side*7.57,3.98,0.11))
		_hang(yard, cloth, "garland", Vector3(side*2.30,3.85,0.07))

static func _hang(yard: Node3D, cloth: Dictionary, asset: String, anchor: Vector3) -> void:
	var model := Art.place(yard,"home/"+asset,anchor)
	for piece: MeshInstance3D in model.find_children("*","MeshInstance3D",true,false):
		for surface in piece.mesh.get_surface_count():
			var fabric := piece.get_active_material(surface) as StandardMaterial3D
			if fabric == null or not fabric.resource_name.ends_with("_Cloth"): continue
			if not cloth.has(asset):
				var breeze := ShaderMaterial.new()
				breeze.shader = preload("res://home/festival.gdshader")
				breeze.set_shader_parameter("albedo_texture",fabric.albedo_texture)
				breeze.set_shader_parameter("normal_texture",fabric.normal_texture)
				breeze.set_shader_parameter("garland_mode",asset == "garland")
				breeze.set_shader_parameter("amplitude_m",0.05 if asset == "garland" else 0.07)
				cloth[asset] = breeze
			piece.set_surface_override_material(surface,cloth[asset])

## Place low lantern beds in the six gaps between the swept gate paths.
static func _garden(yard: Node3D) -> void:
	var beds: Array[Transform3D] = []
	var flowers: Array[Transform3D] = []
	var trees: Array[Transform3D] = []
	for side in [-1.0,1.0]:
		for pocket in [Vector3(2.02,1.0,12.31), Vector3(5.65,0.93,10.9), Vector3(8.23,0.7,8.29)]:
			var point := Vector3(side * pocket.x,0,pocket.z)
			var facing := atan2(point.x,point.z - 4.0)
			var axis := Basis(Vector3.UP,facing).scaled(Vector3.ONE * pocket.y)
			beds.append(Transform3D(axis,point))
			var bloc := WorldZones.body(yard,point + Vector3.UP*0.18,Vector3(0.79,0.36,1.98)*pocket.y,"solid","stone")
			bloc.rotation.y = facing
			var light := OmniLight3D.new()
			light.light_color = Color("ffb260")
			light.position = point + axis * Vector3(0,0.93,-0.8)
			light.light_energy = 0.65
			light.omni_range = 2.2
			light.distance_fade_enabled = true
			light.distance_fade_begin = 10.0
			yard.add_child(light)
		for pocket in [Vector3(2.5,1,14.3),Vector3(1.39,0.75,9.94),Vector3(6.95,1,12.7),Vector3(4.33,0.61,9.23),Vector3(9.60,0.78,9.08)]:
			var point := Vector3(side*pocket.x,0,pocket.z)
			flowers.append(Transform3D(Basis(Vector3.UP,atan2(point.x,point.z - 4.0)).scaled(Vector3.ONE*pocket.y),point))
	for at in [Vector3(-11,0,-9),Vector3(11,0,-9),Vector3(12,0,13.6),Vector3(-10.7,0,13.5),Vector3(-14.4,0,3.95),Vector3(30,0,-10.8),Vector3(25,0,-11.6)]:
		trees.append(Transform3D(Basis(Vector3.UP,at.x).scaled(Vector3.ONE*(1.07+0.11*sin(at.x))),at))
		WorldZones.body(yard,at+Vector3.UP*1.1,Vector3(0.54,2.2,0.54),"solid","wood")
	for side in [-1.0,1.0]:
		for i in 5:
			var point := Vector3(5.1+i*1.92,0,4.0+side*1.88)
			if side < 0 and point.x > 8.5: continue
			flowers.append(Transform3D(Basis(Vector3.UP,side*PI/2),point))
	for i in 10:
		flowers.append(Transform3D(Basis(Vector3.UP,-PI/2),Vector3(14.8+i*1.94,0,13.81)))
	# Ground the mill in a continuous fringe of sedges outside the walkable yard.
	for i in 15:
		var point := Vector3(-13.4+1.37*i,0.03,16.52+0.19*sin(i*2.4))
		flowers.append(Transform3D(Basis(Vector3.UP,PI/2+0.31*sin(i)).scaled(Vector3.ONE*1.17),point))
	for at in [Vector3(-13,0,18),Vector3(1.8,0,21.3),Vector3(4.7,0,19.6),Vector3(8.4,0,17.9)]:
		trees.append(Transform3D(Basis(Vector3.UP,at.x).scaled(Vector3.ONE*1.18),at))
	Art.repeat_model(yard,"home/bower",beds)
	Art.repeat_model(yard,"home/verge",flowers)
	Art.repeat_model(yard,"home/orchard_tree",trees)
