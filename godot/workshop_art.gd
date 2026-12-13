extends RefCounted
const TITLES=["Basic Tools","Stocked Workshop","Enchanted Anvil","Everburning Forge"]
const MATERIALS=["rat_tail","lumber","stone","iron","apple","spore","crystal","haunted_bone","sky_bloom","ember_core"]
const COLORS={"quickwind":"dcb76b","truesight":"ffaf5c","verdant":"95d3a0","hearth":"ff9153"}

static func text(p,value,pos,size=18):
	var label=WorkshopScene.label(p,value,pos,size)
	label.pixel_size=0.003; label.width=650; label.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	return label

static func material_piece(id:String)->Node3D:
	var n := preload("res://presence/resource_art.gd").make(id)
	n.set_meta("kind","workshop_material")
	n.set_meta("resource",id)
	return n

static func module_piece(kind:String)->Node3D:
	var n=Node3D.new()
	var color=Color(COLORS.get(kind,"a8c9d5"))
	WorkshopScene.cylinder(n,Vector3(0,0.025,0),0.085,0.05,WorkshopScene.material("bd9860",0.6))
	if kind=="quickwind":
		for i in range(10):
			var a=i*TAU/10
			var tooth=WorkshopScene.box(n,Vector3(cos(a)*0.075,0.06,sin(a)*0.075),Vector3(0.023,0.02,0.035),WorkshopScene.material("caae76",0.7)); tooth.rotation.y=-a
		WorkshopScene.cylinder(n,Vector3(0,0.05,0),0.06,0.04,WorkshopScene.material("798b90",0.7))
	else: preload("res://crystal_art.gd").shard(n,Vector3(0,0.105,0),Vector3(0.10,0.15,0.10),color)
	bake(n)
	return n

static func mini(tier: int) -> Node3D:
	return (load("res://assets/smithy/fixtures/mini_%d.glb" % tier) as PackedScene).instantiate() as Node3D

static func bucket(parent,pos)->Node3D:
	var n=Node3D.new(); parent.add_child(n); n.position=pos
	preload("res://smithy_art.gd").place(n, "fixtures/bucket")
	# An open collision shell, not a solid box across the mouth.
	var solid=StaticBody3D.new(); n.add_child(solid); solid.set_meta("surface_material","wood")
	for i in range(12):
		var angle=i*TAU/12; var wall_shape=CollisionShape3D.new(); wall_shape.shape=BoxShape3D.new(); wall_shape.shape.size=Vector3(0.035,0.30,0.14)
		wall_shape.position=Vector3(cos(angle)*0.27,0.15,sin(angle)*0.27); wall_shape.rotation.y=-angle; solid.add_child(wall_shape)
	var bottom=CollisionShape3D.new(); bottom.shape=CylinderShape3D.new(); bottom.shape.radius=0.23; bottom.shape.height=0.035; bottom.position.y=0.02; solid.add_child(bottom)
	return n

static func stages(game)->Array:
	var groups=[]
	for tier in range(2,5):
		var p=Node3D.new(); p.name="WorkshopStage"+str(tier); game.adventure.zone_groups.forge_yard.add_child(p)
		var v=Vector3(11,0,-4) if tier==2 else (Vector3(-11,0,-4) if tier==3 else Vector3(0,0,-11))
		var width=7.0 if tier<4 else 14.0
		WorldZones.floor_patch(p,v,Vector2(width,7),"ad9575" if tier==2 else "89908b")
		var craft_art = preload("res://smithy_art.gd")
		craft_art.place(p, "smithy/hall_bay", v, Vector3(width/6.0,0.84,1.14))
		for side in [-1,1]:
			for end in [-1,1]:
				WorldZones.body(p,v+Vector3(side*(width/2-0.18),1.6,end*3.25),Vector3(0.29,3.2,0.29),"solid","wood")
		craft_art.place(p, "fixtures/furniture_plaque", v+Vector3(0,3.90,3.27), Vector3(4.15,0.4,0.9))
		text(p,["","","THE TINKER'S WING","THE ENCHANTING ALCOVE","THE EVERBURNING FOUNDRY"][tier],v+Vector3(0,3.9,3.35),26)
		if tier==2:
			for x in [-2,0,2]:
				WorldZones.crate(p,v+Vector3(x,0,-2.4),0.8)
				for y in [1.4,2.4]:
					WorldZones.box(p,v+Vector3(x,y,-2.9),Vector3(1.7,0.08,0.55),"785b40")
					for j in range(3): WorldZones.cyl(p,v+Vector3(x+(j-1)*0.4,y+0.20,-2.9),0.13,0.3,"bca479")
		elif tier==3:
			for x in [-2.2,2.2]:
				WorldZones.crystal_cluster(p,v+Vector3(x,0,-2),1.0,"9d9bea")
				WorldZones.glow_light(p,v+Vector3(x,1.8,-2),"a6bded",0.45,5)
			craft_art.place(p, "smithy/anvil", v+Vector3(0,0,-1))
		else:
			var furnace = craft_art.place(p,"smithy/furnace",v+Vector3(0,0,-1.8))
			furnace.add_child(preload("res://assets/smithy/smithy/forge_fire.gd").new())
			for x in [-4,4]: WorldZones.box(p,v+Vector3(x,0.13,0),Vector3(0.12,0.05,5.5),"ffbc77",0.8)
			WorldZones.glow_light(p,v+Vector3(0,2,-0.8),"ffd193",0.8,9)
		if tier==2:
			WorldZones.lantern(p,v+Vector3(2.6,3.1,2.8))
		elif tier==3:
			for side in [-1,1]:
				var flag=WorldZones.box(p,v+Vector3(side*2.2,2.6,-3.17),Vector3(0.7,1.4,0.025),"586a8b")
				text(p,"◇",flag.position+Vector3(0,0,0.03),65)
		else:
			for side in [-1,1]:
				WorldZones.cyl(p,v+Vector3(side*2,0.8,-2),0.35,1.6,"657377")
				WorldZones.cyl(p,v+Vector3(side*2,1.7,-2),0.40,0.18,"b7a276")
				WorldZones.cyl(p,v+Vector3(side*2,1.96,-2),0.18,0.43,"ffb961","cone",0.8)
		WorldZones.batch_decorations(p)
		groups.append(p)
	return groups

static func apply_gates(game,tier:int):
	for gate in game.get_tree().get_nodes_in_group("foundry_gate"):
		gate.visible=tier<4
		game._set_collisions(gate,tier<4)

# Consolidate static opaque parts while preserving the independently movable root.
# This matters for handfuls of ingredients and modules, not only scenery.
static func bake(root:Node3D):
	var groups={}
	_collect_meshes(root,Transform3D.IDENTITY,groups)
	for group in groups.values():
		if group.size()<2: continue
		var surface=SurfaceTool.new(); surface.begin(Mesh.PRIMITIVE_TRIANGLES)
		for entry in group: surface.append_from(entry.node.mesh,0,entry.transform)
		var combined=MeshInstance3D.new(); root.add_child(combined); combined.mesh=surface.commit(); combined.material_override=group[0].node.material_override
		for entry in group: entry.node.free()

static func _collect_meshes(node:Node3D,transform:Transform3D,groups:Dictionary):
	for child in node.get_children():
		if not child is Node3D: continue
		var local=transform*child.transform
		if child is MeshInstance3D and child.mesh.get_surface_count()==1 and child.material_override is StandardMaterial3D:
			var mat=child.material_override
			if mat.transparency==BaseMaterial3D.TRANSPARENCY_DISABLED:
				var key=str([mat.albedo_color,mat.metallic,mat.roughness,mat.emission_enabled,mat.emission,mat.emission_energy_multiplier,mat.cull_mode,mat.shading_mode])
				if not groups.has(key): groups[key]=[]
				groups[key].append({"node":child,"transform":local})
		_collect_meshes(child,local,groups)
