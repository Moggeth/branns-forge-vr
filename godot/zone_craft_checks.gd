extends SceneTree
## Exercise the real scene, with no player saves, service or headset.
var failures: Array[String] = []
var count := 0

func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	for flag in ["--world-builder-preview", "--experimental-fuel-combat", "--orchard-planet-preview"]:
		if not args.has(flag):
			push_error("Use the offline zone art check flags. Missing " + flag)
			quit(2)
			return
	_run.call_deferred()

func check(ok: bool, message: String) -> void:
	count += 1
	if not ok: failures.append(message)

func _run() -> void:
	var game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await process_frame
	await physics_frame
	await physics_frame
	if not game.diagnostic_offline:
		push_error("Expected offline Adventure")
		quit(2)
		return
	game.set_process(false)
	game.smoke = true
	game.adventure.test_mode = true
	game.playful_feedback.reduced_motion = false
	var details = game.zone_details
	details.set_process(false)
	check(game.scene.zones.size() >= 18, "missing side destinations")
	for id in game.adventure.ZONES:
		if id == "orchard_planet": continue
		var air = game.scene.zones[id].root.get_node_or_null("ZoneAir")
		check(air != null and air.get_child_count() > 0, id + " missing atmosphere")
	await game.adventure.travel("sandstone_quarry")
	details.checks(failures)
	var carts := 0
	for cart in details.touchables:
		if cart.get_meta("discovery") != "cart": continue
		if not cart.is_visible_in_tree():
			cart.set_meta("destination", 2.0)
			details._process(0.5)
			check(cart.position == cart.get_meta("base"), "hidden cart moved")
			cart.set_meta("destination", 0.0)
			continue
		carts += 1
		var wheels = cart.get_meta("wheels")
		check(wheels.size() == 4, "four wheel pivots")
		var start: Basis = wheels[0].basis
		details.interact(cart)
		details._process(0.5)
		check(not wheels[0].basis.is_equal_approx(start), "wheels rotate")
		details._process(4.0)
		check(cart.position == cart.get_meta("base") + Vector3(0,0,2), "cart end stop")
		cart.remove_meta("ready")
		details.interact(cart)
		details._process(4.0)
		check(cart.position == cart.get_meta("base") and wheels[0].basis.is_equal_approx(start), "wheel phase after return")
	check(carts == 1, "one visible cart")
	await game.adventure.travel("enchanted_kitchen")
	for cup in details.cups:
		cup.node.set_meta("refill", game.elapsed + 30)
		details._process(0.01)
		check(not cup.tea.visible, "tea and steam after sip")
		cup.node.set_meta("refill", game.elapsed)
		details._process(0.01)
		check(cup.tea.visible, "tea and steam after refill")
	var responses := 0
	for zone in ["crystal_hollow", "mushroom_glade", "sky_garden"]:
		await game.adventure.travel(zone)
		var active := []
		for item in details.touchables:
			if not item.is_visible_in_tree() or not item.has_meta("response"): continue
			var response = item.get_meta("response")
			check(not response.visible, "response at rest")
			details.interact(item)
			check(response.is_visible_in_tree(), "missing answer in " + zone)
			active.append(item)
			responses += 1
		await create_timer(0.85).timeout
		for item in active:
			check(not item.get_meta("response").visible, "lingering effect in " + zone)
			var visual = item.get_meta("visual")
			if item.get_meta("discovery") == "chime":
				check(is_zero_approx(visual.rotation.z), "chime did not settle")
			if item.get_meta("discovery") == "mushroom":
				check(visual.scale.is_equal_approx(Vector3.ONE), "drum did not recover")
			item.remove_meta("ready")
			game.playful_feedback.reduced_motion = true
			details.interact(item)
			check(not item.get_meta("response").visible, "burst in reduced motion")
			game.playful_feedback.reduced_motion = false
	check(responses == 5, "three chimes, drum and windmill")
	await game.adventure.travel("orchard_planet")
	var weather = game.orchard_planet.weather
	for emitter in [weather.rain, weather.snow]:
		check(emitter.draw_pass_1 is ArrayMesh, emitter.name + " missing precipitation geometry")
	print("ZONE_CRAFT_RESULT ", JSON.stringify({"checks":count, "failures":failures}))
	quit(0 if failures.is_empty() else 1)
