extends SceneTree
## Run with --world-builder-preview, GPU on, XR off. No external bridge.
var game
var folder:String
var failures:=[]
func _initialize(): _run.call_deferred()

func capture(id:String):
	game._update_text()
	for frame in 7: await process_frame
	await RenderingServer.frame_post_draw
	if root.get_texture().get_image().save_png(folder+"/"+id+".png")!=OK: failures.append(id)
	print("SAVED ",id)

func _run():
	if not OS.get_cmdline_user_args().has("--world-builder-preview"):
		quit(2)
		return
	folder=ProjectSettings.globalize_path("res://../outputs/adventure-interface")
	DirAccess.make_dir_recursive_absolute(folder)
	root.content_scale_size=Vector2i.ZERO
	game=load("res://main.tscn").instantiate()
	game.set_process(false)
	root.add_child(game)
	await physics_frame
	await physics_frame
	if not game.diagnostic_offline or game.adventure==null or game.travel_navigation==null:
		quit(2)
		return
	game.smoke=true
	game.adventure.test_mode=true
	while game.adventure.travelling: await process_frame
	await game.adventure.travel("forge_yard")
	game.camera.global_position=Vector3(1.4,2.3,7.2)
	game.camera.look_at(Vector3(-.2,2.04,-3.3))
	if "--siegebird-review" in OS.get_cmdline_user_args():
		var bird=preload("res://siegebird_checks.gd").load_sample(game)
		if bird==null:
			push_error("Could not render Siegebird artwork")
			quit(1)
			return
		bird.set_meta("display_name","Siegebird")
		game.grips._attach(game.desktop_hand,bird)
		game._desktop_weapon_motion(.016)
		if bird.find_child("Kingfisher",true,false)==null: failures.append("Missing Hero plumage")
		for frame in 12: await process_frame
		await capture("siegebird")
		game.queue_free()
		for frame in 3: await process_frame
		quit(0 if failures.is_empty() else 1)
		return
	var nav=game.travel_navigation
	nav.select_destination("crystal_hollow")
	nav.next_refresh=0
	nav.tick()
	await capture("hero")
	game.desktop_menu.open_menu()
	await capture("pause")
	if not Rect2(Vector2.ZERO,Vector2(root.size)).encloses(game.desktop_menu.panel.get_global_rect()): failures.append("Menu clipped")
	game.desktop_menu.close(false)
	game.field_ui.toggle_help()
	await capture("controls")
	for label in [game.field_ui.vitals,game.field_ui.xp,game.field_ui.help_title,game.field_ui.help_keys]:
		if label.size.x<100: failures.append("Invisible HUD text")
	game.field_ui.toggle_help()
	nav.show_for(game,"map")
	var panel=nav.views[game.get_instance_id()].panel
	await capture("atlas")
	panel.toggle_index()
	await capture("places")
	panel.set_page("supplies")
	await capture("supplies")
	nav.close_all()
	game.discoveries.show_menu()
	game.discoveries.select_place(game.discoveries.ids.find("moonwater_causeway"))
	await capture("journal")
	if not Rect2(Vector2.ZERO,Vector2(root.size)).encloses(game.discoveries.sheet.get_global_rect()): failures.append("Journal bounds")
	game.discoveries.close_menu()
	var copperpot=game.adventure._tool_model("apprentice_hammer")
	game.add_child(copperpot)
	game.grips._attach(game.desktop_hand,copperpot)
	game._desktop_weapon_motion(.016)
	await capture("copperpot")
	game.qol.toggle()
	for page in ["quick","travel","supplies","tuning","journal"]:
		game.qol.page=page
		game.qol._build()
		game.qol.tick(.016)
		await capture("belt-"+page)
	game.qol.page="quick"
	game.qol._build()
	await physics_frame
	await physics_frame
	var event:=InputEventMouseButton.new()
	event.button_index=MOUSE_BUTTON_LEFT
	event.pressed=true
	for button in game.qol.buttons:
		if str(button.get_meta("action",""))=="qol:page:comfort":
			event.position=game.camera.unproject_position(button.global_position)
			game.qol.keyboard(event)
			break
	if game.qol.page!="comfort": failures.append("Off-centre mouse click missed Comfort")
	game.qol.toggle()
	print("ADVENTURE_INTERFACE_RESULT ",JSON.stringify({"failures":failures,"zones":game.scene.zones.size()}))
	game.queue_free()
	await process_frame
	quit(0 if failures.is_empty() else 1)
