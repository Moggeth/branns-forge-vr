extends SceneTree
## Visit every actual arrival with the same visual rig, belt, and surface sampler.
var failures := []

func _initialize():
	for flag in ["--world-builder-preview","--experimental-fuel-combat","--orchard-planet-preview"]:
		if not OS.get_cmdline_user_args().has(flag):
			push_error("Offline checks need "+flag)
			quit(2)
			return
	run.call_deferred()

func run():
	var game=load("res://main.tscn").instantiate()
	root.add_child(game)
	await physics_frame
	await physics_frame
	if not game.diagnostic_offline:
		quit(2)
		return
	game.set_process(false)
	game.smoke=true
	game.adventure.test_mode=true
	var actor=game.player_avatar
	actor.set_process(false)
	var shop=game.workshop
	var tested:=0
	var stance_count:=0
	var worst:=0.0
	var materials:={}
	var original: Dictionary=game.state.duplicate(true)
	shop.desktop_folio(KEY_P)
	if not shop.pouch_open or shop.pouch.get_parent()!=game.camera: failures.append("desktop open")
	shop.desktop_folio(KEY_COMMA)
	if shop.pouch_index!=9 or shop.pouch_preview.get_meta("resource")!="ember_core": failures.append("page wrap")
	for i in 30: shop.tick(0.016)
	shop.desktop_folio(KEY_PERIOD)
	shop.desktop_folio(KEY_P)
	if shop.pouch_open or shop.pouch.get_parent()!=game.grips.belt or original!=game.state: failures.append("desktop close")
	for zone in game.scene.zones:
		await game.adventure.travel(zone)
		await physics_frame
		await physics_frame
		if game.adventure.zone!=zone:
			failures.append([zone,"arrival"])
			continue
		if zone=="orchard_planet":
			var movement=game.orchard_planet_motion
			var axis: Vector3=movement.surface_up(game.rig.global_position)
			var gap: float=game.rig.global_position.distance_to(game.orchard_planet.center)-movement._ground_radius(axis)
			print("RADIAL_ENTRY offset=",gap)
			if absf(gap)>0.4: failures.append("entry projection")
			for step in 90:
				movement.tick(1.0/60.0)
				actor._process(1.0/60.0)
				if movement.grounded: break
			print("RADIAL_FLOOR grounded=",movement.grounded," feet=",actor.stride.feet.size()," offset=",actor.global_position.distance_to(game.orchard_planet.center)-movement._ground_radius(axis))
		actor._process(0.016)
		game.grips._place_belt(1.0)
		var up: Vector3=game.local_up_at(game.camera.global_position)
		if game.grips.belt.global_basis.y.dot(up)<0.999: failures.append([zone,"belt"])
		if actor.stride.feet.size()!=2: failures.append([zone,"support",actor.stride.feet.size()])
		var last:={}
		for i in 36:
			if zone=="orchard_planet":
				game.orchard_planet_motion.move(-game.rig.global_basis.z*0.012)
				game.orchard_planet_motion.tick(1.0/60.0)
			else: game.rig.global_position-=game.rig.global_basis.z*0.012
			actor._process(1.0/60)
			for side in ["L","R"]:
				var foot: Dictionary=actor.stride.feet.get(side,{})
				if not foot.has("anchor"):
					last.erase(side)
					continue
				var sole: Vector3=actor.legs[side].boot.to_global(Vector3.DOWN*0.1)
				if last.has(side):
					stance_count+=1
					worst=maxf(worst,last[side].distance_to(sole))
				elif i==0: materials[zone]=game.trail.ground(foot,actor.stride.planner.planet)
				last[side]=sole
		tested+=1
	if worst>0.002 or stance_count<500 or tested<18: failures.append("insufficient support or slip")
	print("PRESENCE_SCENE_SURFACES ",materials)
	print("PRESENCE_SCENE_RESULT ",[tested,stance_count,worst,failures])
	quit(0 if failures.is_empty() else 1)
