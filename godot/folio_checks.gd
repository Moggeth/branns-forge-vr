extends SceneTree
const Art = preload("res://presence/resource_art.gd")
var failures := []
var shelf := Node3D.new()
var folio = preload("res://presence/field_folio.gd").new()
var state: Dictionary
var sample: Node3D

func _initialize(): run.call_deferred()

func prepare():
	root.add_child(shelf)
	state = JSON.parse_string(FileAccess.get_file_as_string("res://workshop_fixture.json"))
	var clasp := Node3D.new()
	shelf.add_child(clasp)
	clasp.position = Vector3(0,-0.15,-0.06)
	clasp.rotation.x = -PI/3
	var buttons := []
	for sign_x in [-1,1]:
		var b := Node3D.new()
		shelf.add_child(b)
		b.position = Vector3(sign_x*0.21,0.03,0)
		b.rotation.x = -PI/3
		buttons.append(b)
	folio.build(shelf,clasp,buttons[0],buttons[1])
	sample = Art.make("crystal")
	sample.position.y=0.035
	sample.scale=Vector3.ONE*0.7
	shelf.add_child(sample)

func run():
	prepare()
	var used := {}
	var ids := preload("res://workshop_art.gd").MATERIALS.duplicate()
	ids.append_array(["star_gem","star_iron","magical_seed"])
	for id in ids:
		var model: Node3D = Art.make(id)
		var mesh: Mesh = model.get_child(0).mesh
		var bounds := mesh.get_aabb()
		if mesh.get_surface_count()<1 or mesh.get_surface_count()>6 or absf(bounds.position.y)>0.001 or bounds.size.length()<0.09 or used.has(mesh): failures.append([id,bounds,mesh.get_surface_count()])
		if mesh!=Art.mesh_for(id): failures.append("uncached "+id)
		used[mesh] = true
		model.free()
	state.tier=1
	state.tails=1
	state.workshop.donations={"option":0,"tier":2,"counts":{"rat_tail":2}}
	folio.sync(state,"rat_tail",1,0,10,true)
	for i in 60: folio.tick(1.0/60.0)
	if folio._row_stamp_labels[0].text!="READY": failures.append("reserved")
	state.tails=0
	folio.sync(state,"rat_tail",0,0,10,true)
	if folio._row_stamp_labels[0].text!="NEED": failures.append("short")
	for i in 10:
		folio.sync(state,ids[i],i,i,10,true)
		for j in 42: folio.tick(1.0/60.0)
		if not folio._l_qty.text.contains(str(i)): failures.append(["quantity",i])
	state.tier=4
	folio.sync(state,"ember_core",1,9,10,true)
	if folio._row_stamp_labels[0].is_visible_in_tree(): failures.append("completed tier")
	print("FOLIO_RESULT ",[used.size(),failures])
	quit(0 if failures.is_empty() else 1)
