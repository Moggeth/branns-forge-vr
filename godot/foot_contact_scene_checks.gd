extends SceneTree

## Check before the first AI step, including any patrol waiting on a hillside.
func _initialize():
	if not OS.get_cmdline_user_args().has("--world-builder-preview"):
		push_error("Use --world-builder-preview --experimental-fuel-combat")
		quit(2)
		return
	run.call_deferred()

func run():
	var game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await physics_frame
	if not game.diagnostic_offline:
		quit(2)
		return
	game.set_process(false)
	game.adventure.test_mode = true
	var sites := {}
	for a in game.scene.enemies + game.scene.rats:
		var kind: String = a.get_meta("enemy_type","rat")
		if kind not in ["rat","boss","golem","skeleton"]: continue
		var zone: String = a.get_meta("zone","enchanted_kitchen")
		if not sites.has(zone): sites[zone] = []
		sites[zone].append(a)
	var failures := []
	var inspected := 0
	for zone in sites:
		await game.adventure.travel(zone)
		await physics_frame
		await physics_frame
		for i in 25:
			game.elapsed += 1.0/60
			game.animation.tick(1.0/60)
			game.guardian_authored.tick(1.0/60)
		for a in sites[zone]:
			var kind: String = a.get_meta("enemy_type","rat")
			var r: Dictionary = game.guardian_authored.entries.get(a.get_instance_id(),game.animation.actors.get(a.get_instance_id(),{}))
			if not r.has("contacts"):
				failures.append([zone,kind,"missing solver"])
				continue
			inspected += 1
			var state: Dictionary = r.contacts.state
			var locks := 0
			for k in state.keys():
				if state[k] is Dictionary and state[k].has("anchor"):
					locks += 1
			if locks != (4 if kind=="rat" else 2):
				failures.append([zone,kind,a.global_position])
	if inspected == 0: failures.append("No actors")
	print("FOOT_CONTACT_SCENE_RESULT actors=",inspected," zones=",sites.size()," failures=",failures)
	quit(0 if failures.is_empty() else 1)
