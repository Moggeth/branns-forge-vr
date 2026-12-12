extends SceneTree
## Save-isolated graphical evidence for every playable zone. Run with --world-builder-preview.

const OUTPUT := "res://../outputs/environment-art-review"
const SIZE := Vector2i(1200, 750)
const ORDER := ["forge_yard", "sandstone_quarry", "enchanted_kitchen", "pinewood_ruins", "mushroom_glade", "crystal_hollow", "sky_garden", "ember_foundry", "orchard_highlands", "gloamfen", "starfall_ridge", "cloudbreak_keep"]

# Detail cameras use zone-local positions, including the separately registered night walks.
# Each row holds a filename, eye and focus. Run with --review-craft as well as the offline flag.
const DETAILS := {
	"forge_yard": [
		["matchbox", Vector3(4.61, 1.28, -0.99), Vector3(4.42, 1, -1.25)],
		["door", Vector3(-3, 1.45, 3.4), Vector3(-2, 1.5, 0)]],
	"sandstone_quarry": [
		["cart", Vector3(-3.6, 1.35, 8.1), Vector3(-5, 0.74, 6)],
		["cart-rear", Vector3(-6.9, 1.65, 4), Vector3(-5, 0.65, 6)],
		["ore", Vector3(-4.2, 1.55, 1.2), Vector3(-6, 0.65, -1)],
		["breach", Vector3(5.65, 1.65, -4.6), Vector3(5, 2.18, -10)]],
	"enchanted_kitchen": [["tea", Vector3(-1.79, 1.92, 4.43), Vector3(-2, 1.85, 4)]],
	"pinewood_ruins": [["wood", Vector3(-5.9, 1.5, -6.8), Vector3(-5, 1.2, -9)]],
	"mushroom_glade": [
		["drum", Vector3(5.36, 1.45, 5.2), Vector3(4, 0.68, 4)],
		["spores", Vector3(-0.28, 0.92, 5), Vector3(-1, 0.36, 4)],
		["cascade", Vector3(0, 1.6, -5), Vector3(2.6, 2.6, -12)]],
	"crystal_hollow": [
		["bells", Vector3(-4.2, 1.3, 6.45), Vector3(-4.5, 0.95, 4.2)],
		["vault", Vector3(1.9, 1.73, -6.9), Vector3(0, 1.25, -10.5)],
		["seal", Vector3(-1.3, 1.6, 4.5), Vector3(-2.3, 1.1, 2.8)],
		["bridge", Vector3(-2, 1.6, 1), Vector3(0, 0.5, -3)]],
	"sky_garden": [
		["wheel", Vector3(-1.3, 1.43, 4.46), Vector3(-2, 0.88, 3)],
		["flag", Vector3(3, 2, 4), Vector3(5, 2, 0)]],
	"ember_foundry": [["molten", Vector3(-4, 1.65, 1.2), Vector3(-6, -0.3, -1)]],
	"orchard_highlands": [["gate", Vector3(-3, 1.8, -12), Vector3(0, 1.7, -18)]],
	"gloamfen": [["spores", Vector3(5, 0.85, -9.6), Vector3(4.5, 0.35, -11)]],
	"starfall_ridge": [["anchor", Vector3(1.8, 4.2, -6.4), Vector3(0, 4.2, -8)]],
	"cloudbreak_keep": [["bloom", Vector3(-6.3, 7.1, -24.2), Vector3(-5, 6.68, -25)]],
	"glowroot_grotto": [["caps", Vector3(1.4, 1.35, 6), Vector3(0, 0.72, 5)]],
	"starlace_archive": [["seal", Vector3(1.2, 1.7, 0), Vector3(0, 1.3, -2)]],
	"moonwater_causeway": [["step", Vector3(0.7, 1.4, 7.1), Vector3(0, 0.18, 6)]],
	"ember_creek": [
		["pump", Vector3(1.1, 1.68, 4.7), Vector3(2, 1.45, 1)],
		["carving", Vector3(1, 1.65, -5), Vector3(0, 1.75, -7.3)]],
	"ember_gallery": [["cans", Vector3(-5.27, 1.61, 6.39), Vector3(-5.4, 1.2, 5)]],
}
var expected_captures := 0
var expected_zones := 0
var failures: Array[String] = []
var captures: Array[Dictionary] = []
var zones: Array[Dictionary] = []
var audit_notes: Array[String] = []
var started_ms := 0

func _initialize() -> void:
	if not OS.get_cmdline_user_args().has("--world-builder-preview"):
		push_error("ENVIRONMENT_ART_REVIEW requires --world-builder-preview for save isolation")
		quit(1)
		return
	if OS.get_cmdline_user_args().has("--review-craft") and not OS.get_cmdline_user_args().has("--experimental-fuel-combat"):
		push_error("Add --experimental-fuel-combat to enable the Ember Creek fluid field in offline review")
		quit(1)
		return
	if DisplayServer.get_name() == "headless":
		push_error("ENVIRONMENT_ART_REVIEW requires a graphical renderer")
		quit(1)
		return
	started_ms = Time.get_ticks_msec()
	call_deferred("_run")

func _run() -> void:
	var no_horizon := OS.get_cmdline_user_args().has("--review-hide-horizon")
	var correct_fog := OS.get_cmdline_user_args().has("--review-correct-fog")
	var suffix := ("-corrected-fog" if correct_fog else "") + ("-no-horizon" if no_horizon else "")
	var craft := OS.get_cmdline_user_args().has("--review-craft")
	if craft: suffix += "-craft"
	var output := ProjectSettings.globalize_path(OUTPUT + suffix)
	if DirAccess.make_dir_recursive_absolute(output) != OK:
		push_error("ENVIRONMENT_ART_REVIEW cannot create " + output)
		quit(1)
		return
	var game: Node3D = load("res://main.tscn").instantiate()
	root.add_child(game)
	await process_frame
	if not game.diagnostic_offline:
		failures.append("game did not enter save-isolated diagnostic mode")
		_finish(output)
		return
	var review_view := SubViewport.new()
	review_view.name = "EnvironmentArtReviewSharedWorld"
	review_view.size = SIZE
	review_view.world_3d = game.get_world_3d()
	review_view.msaa_3d = Viewport.MSAA_2X
	review_view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(review_view)
	var camera := Camera3D.new()
	camera.far = 550.0
	review_view.add_child(camera)
	camera.current = true
	var order := ORDER.duplicate()
	if craft:
		for extra in game.scene.zones:
			if not order.has(extra): order.append(extra)
		# Missing registration must not silently reduce the review set.
		if order.size() < 18: failures.append("Expected at least 18 destinations")
	expected_zones = order.size()
	expected_captures = 2 * expected_zones
	for id in order:
		if not game.scene.zones.has(id):
			failures.append("missing zone: " + id)
			continue
		var zone: Dictionary = game.scene.zones[id]
		var center: Vector3 = zone.center
		# Travel applies the live atmosphere. Only the review camera moves afterward.
		await game.adventure.travel(id)
		await process_frame
		if game.adventure.zone != id:
			failures.append("could not enter " + id)
			continue
		var counts := _scene_counts(zone.get("root", game.adventure.zone_groups[id]))
		var record := {"id": id, "name": zone.name, "center": _vector(center), "tier": zone.get("tier", 0),
			"scene_counts": counts, "views": []}
		zones.append(record)
		var env: Environment = game.get_node("AdventureEnvironment").environment
		var zone_density: float = float(zone.environment.get("fog_density", 0.0))
		# The home, Orchard and globe renderers own their final environment grade.
		var expected_density: float = env.fog_density if id in ["forge_yard", "orchard_highlands", "orchard_planet"] else zone_density
		record["fog_density_zone_setting"] = zone_density
		record["fog_density_expected"] = expected_density
		record["fog_density_actual_before_review_override"] = env.fog_density
		if not is_equal_approx(env.fog_density, expected_density):
			audit_notes.append(id + ": fog density " + str(env.fog_density) + " differs from zone setting " + str(expected_density))
		if correct_fog:
			# Review-only diagnostic: show intended authored art behind the fog
			# regression. This mutates only the disposable process Environment.
			env.fog_density = expected_density
		record["fog_density_captured"] = env.fog_density
		if no_horizon and zone.has("horizon"):
			zone.horizon.visible = false
		var eye: Vector3 = zone.get("capture_position", center + Vector3(0.8, 1.66, 6.65))
		var target: Vector3 = zone.get("capture_target", center + Vector3(0, 1.3, -3))
		if id == "orchard_planet":
			eye = game.camera.global_position
			var up := (eye - center).normalized()
			var forward: Vector3 = (-game.camera.global_basis.z).slide(up).normalized()
			eye += up * 0.6
			target = eye + forward * 8.0 - up * 1.5
		await _capture(id, "ground-eye", eye, target, 76.0, review_view, camera, output, record)
		var extent: float = float(zone.bounds.size.x) * 0.5 if zone.has("bounds") else 12.0
		var reach: float = minf(extent * 0.7, 40.0)
		var survey_eye := center + Vector3(reach * 0.8, maxf(22.0, reach * 1.25), reach)
		var survey_target := center + Vector3(0, 1.0, -minf(8.0, extent * 0.25))
		# Enclosed destinations need the survey camera below their roofs.
		if id == "orchard_planet":
			survey_eye = center + Vector3(70, 150, 104)
			survey_target = center
		elif not ORDER.has(id):
			survey_eye = center + Vector3(3.1, 4.1, 7.6)
			survey_target = center + Vector3(0, 0.5, -2.0)
		elif id == "enchanted_kitchen":
			survey_eye = center + Vector3(0, 4.0, 9.5)
			survey_target = center + Vector3(0, 0.5, -4.0)
		elif id == "crystal_hollow":
			survey_eye = center + Vector3(3.0, 5.5, 9.0)
			survey_target = center + Vector3(-1.0, 1.0, -6.0)
		await _capture(id, "elevated-rts", survey_eye, survey_target, 56.0, review_view, camera, output, record)
		if craft:
			for shot in DETAILS.get(id, []):
				expected_captures += 1
				await _capture(id, "detail-" + shot[0], center + shot[1], center + shot[2], 52.0, review_view, camera, output, record)
				var toy: String = {"drum":"mushroom", "bells":"chime", "wheel":"wind"}.get(shot[0], "")
				if toy.is_empty(): continue
				expected_captures += 1
				for item in game.zone_details.touchables:
					if item.is_visible_in_tree() and item.get_meta("discovery") == toy:
						game.zone_details.interact(item)
				await create_timer(0.11).timeout
				await _capture(id, "active-" + shot[0], center + shot[1], center + shot[2], 52.0, review_view, camera, output, record)
			if id == "orchard_planet":
				# Preview deliberately skips weather startup. Use its real offline
				# adapter for the globe once the comparison views are finished.
				if game.weather == null:
					game.weather = preload("res://weather_runtime.gd").new()
					game.add_child(game.weather)
					game.weather.setup(game)
				var previous: String = game.weather.engine.weather
				for mode in ["rain", "snow"]:
					expected_captures += 1
					game.weather.engine.set_weather(mode)
					await create_timer(4.0 if mode == "snow" else 1.4).timeout
					var fx = game.orchard_planet.weather
					if not (fx.snow.emitting if mode == "snow" else fx.rain.emitting):
						failures.append("inactive planet precipitation in " + mode)
					await _capture(id, "weather-" + mode, eye, target, 64.0, review_view, camera, output, record)
				game.weather.engine.set_weather(previous)
	_finish(output)

func _capture(id: String, view_name: String, position: Vector3, target: Vector3, fov: float,
		viewport: SubViewport, camera: Camera3D, output: String, record: Dictionary) -> void:
	camera.fov = fov
	camera.global_position = position
	var up := Vector3.UP
	if id == "orchard_planet" and view_name != "elevated-rts":
		up = (position - Vector3(record.center[0], record.center[1], record.center[2])).normalized()
	camera.look_at(target, up)
	for frame in 5:
		await process_frame
	await RenderingServer.frame_post_draw
	# Sample before PNG readback. Capture pacing makes FPS and process-time
	# counters meaningless here, but draw calls and object counts remain useful.
	var render_metrics := {
		"draw_calls": roundi(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)),
		"objects": roundi(Performance.get_monitor(Performance.RENDER_TOTAL_OBJECTS_IN_FRAME)),
	}
	var image := viewport.get_texture().get_image()
	var path := output.path_join(id + "-" + view_name + ".png")
	var result := image.save_png(path)
	if result != OK or image.is_empty():
		failures.append("capture failed: " + path + " error=" + str(result))
	var capture := {"zone": id, "view": view_name, "path": path,
		"camera_position": _vector(position), "camera_target": _vector(target),
		"width": image.get_width(), "height": image.get_height(), "save_error": result,
		"render_metrics": render_metrics,
		"image_metrics": _image_metrics(image)}
	captures.append(capture)
	record.views.append(capture)

func _scene_counts(zone_root: Node) -> Dictionary:
	var counts := {"mesh_instances": 0, "multimesh_instances": 0, "lights": 0,
		"visible_geometry_nodes": 0, "named_landmarks": 0}
	var pending: Array[Node] = [zone_root]
	while not pending.is_empty():
		var node: Node = pending.pop_back()
		if node is MeshInstance3D:
			counts.mesh_instances += 1
			if node.visible: counts.visible_geometry_nodes += 1
		elif node is MultiMeshInstance3D:
			counts.multimesh_instances += 1
			if node.visible: counts.visible_geometry_nodes += 1
		elif node is Light3D:
			counts.lights += 1
		if node.name.to_lower().contains("landmark"):
			counts.named_landmarks += 1
		for child in node.get_children(): pending.append(child)
	return counts

func _image_metrics(image: Image) -> Dictionary:
	if image.is_empty(): return {}
	var sum_luma := 0.0
	var dark := 0
	var bright := 0
	var colors := {}
	var samples := 0
	for y in range(18, image.get_height(), 36):
		for x in range(18, image.get_width(), 36):
			var color := image.get_pixel(x, y)
			var luma: float = 0.2126 * color.r + 0.7152 * color.g + 0.0722 * color.b
			sum_luma += luma
			if luma < 0.12: dark += 1
			if luma > 0.9: bright += 1
			var key := "%d-%d-%d" % [int(color.r * 8), int(color.g * 8), int(color.b * 8)]
			colors[key] = true
			samples += 1
	return {"sample_count": samples, "mean_luminance": snappedf(sum_luma / maxf(1.0, float(samples)), 0.001),
		"dark_fraction": snappedf(float(dark) / maxf(1.0, float(samples)), 0.001),
		"bright_fraction": snappedf(float(bright) / maxf(1.0, float(samples)), 0.001),
		"quantized_color_bins": colors.size()}

func _vector(point: Vector3) -> Array[float]:
	return [snappedf(point.x, 0.01), snappedf(point.y, 0.01), snappedf(point.z, 0.01)]

func _finish(output: String) -> void:
	var report := {"name": "ENVIRONMENT_ART_REVIEW", "save_isolated": true,
		"renderer": DisplayServer.get_name(), "zone_count": zones.size(), "captures": captures,
		"zones": zones, "audit_notes": audit_notes, "review_corrected_fog": OS.get_cmdline_user_args().has("--review-correct-fog"),
		"review_hidden_horizon": OS.get_cmdline_user_args().has("--review-hide-horizon"), "failures": failures,
		"elapsed_seconds": snappedf(float(Time.get_ticks_msec() - started_ms) / 1000.0, 0.01)}
	var path := output.path_join("result.json")
	var file := FileAccess.open(path, FileAccess.WRITE)
	if file == null:
		failures.append("cannot write manifest: " + path)
	else:
		file.store_string(JSON.stringify(report, "  "))
		file.close()
	print("ENVIRONMENT_ART_REVIEW ", JSON.stringify({"zone_count": zones.size(), "capture_count": captures.size(), "failures": failures, "elapsed_seconds": report.elapsed_seconds}))
	quit(0 if failures.is_empty() and zones.size() == expected_zones and captures.size() == expected_captures else 1)
