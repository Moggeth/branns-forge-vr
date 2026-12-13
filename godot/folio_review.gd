extends "res://folio_checks.gd"
var view := SubViewport.new()
var lens := Camera3D.new()
var output := "res://../outputs/presence/"

func snapshot(name: String):
	for i in 6: await process_frame
	await RenderingServer.frame_post_draw
	view.get_texture().get_image().save_png(output+name+".png")

func run():
	prepare()
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(output))
	view.size=Vector2i(1200,800)
	view.msaa_3d=Viewport.MSAA_4X
	view.render_target_update_mode=SubViewport.UPDATE_ALWAYS
	root.add_child(view)
	lens.environment=Environment.new()
	lens.environment.background_mode=Environment.BG_COLOR
	lens.environment.background_color=Color("1d2c38")
	lens.environment.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR
	lens.environment.ambient_light_color=Color("ccdfff")
	lens.environment.ambient_light_energy=0.48
	lens.fov=39
	view.add_child(lens)
	lens.current=true
	for key in [true,false]:
		var light:=DirectionalLight3D.new()
		view.add_child(light)
		light.light_color=Color("ffe0bb") if key else Color("97d4ff")
		light.light_energy=0.85 if key else 0.55
		light.rotation_degrees=Vector3(-48,-42,0) if key else Vector3(-32,135,0)
	lens.position=Vector3(0.08,0.40,0.70)
	lens.look_at(Vector3(0,0.15,0))
	state.tier=1
	folio.sync(state,"crystal",5,6,10,true)
	for i in 60: folio.tick(1.0/60.0)
	await snapshot("folio")
	shelf.hide()
	var ids:=preload("res://workshop_art.gd").MATERIALS.duplicate()
	ids.append_array(["star_gem","star_iron","magical_seed"])
	for i in ids.size():
		var piece:=Art.make(ids[i])
		root.add_child(piece)
		piece.position=Vector3((i%5-2)*0.216+(0.216 if i>=10 else 0.0),0.0,(floori(i/5.0)-1)*0.29)
	lens.position=Vector3(0,1.01,0.81)
	lens.look_at(Vector3(0,0.038,0))
	await snapshot("goods")
	print("FOLIO_REVIEW_SAVED")
	quit()
