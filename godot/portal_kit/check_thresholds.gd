extends SceneTree
## Save-free. Exercise all destination uniforms, near/far budgets and lock/re-entry behavior.
const Kit = preload("res://portal_kit/portal_kit.gd")
const POCKETS := {"museum":"museum_gate", "bellworks":"fair_gate"}
var failures: Array[String] = []

func _initialize() -> void:
	call_deferred("_run")

func _check(condition: bool, id: String, detail: String) -> void:
	if not condition:
		failures.append(id + ": " + detail)

func _run() -> void:
	var holder := Node3D.new()
	var eye := Camera3D.new()
	root.add_child(holder)
	root.add_child(eye)
	eye.current = true
	var themes := Kit.ZONES.keys() + POCKETS.keys()
	# Include the return side of the two pocket doors. They keep their local
	# motion signature but must show the yard through the glass.
	var cases := themes + POCKETS.keys()
	for i in cases.size():
		var id: String = cases[i]
		var pocket := POCKETS.has(id)
		var shape := "starfall_ridge" if id == "museum" else "sky_garden"
		var gate := Kit.create(shape if pocket else id)
		var destination := "forge_yard" if i >= themes.size() else id
		if pocket:
			gate.pocket_frame = "res://assets/smithy/grounds/%s.glb" % POCKETS[id]
			gate.view_id = destination
		holder.add_child(gate)
		gate.set_process(false)
		var veil := gate.find_child("Veil", true, false) as MeshInstance3D
		if veil == null:
			failures.append(id + ": missing veil")
			gate.free()
			continue
		var surface := veil.material_override as ShaderMaterial
		var motes := gate.get_node("Motes") as GPUParticles3D
		var burst := gate.get_node("ExitBurst") as GPUParticles3D
		var light := gate.get_node("PortalLight") as OmniLight3D
		var source := surface.get_shader_parameter("destination_view") as Texture2D
		_check(source != null and source.resource_path.ends_with("/%s.webp" % destination), id, "view")
		for material in [surface, motes.process_material, motes.draw_pass_1.material, burst.draw_pass_1.material]:
			_check(material.get_shader_parameter("theme") == themes.find(id), id, "motion theme")
		eye.position = Vector3(2.1, 1.65, 1.1)
		gate._process(0.8)
		_check(gate._swell == 0.0, id, "opened from beside the frame")
		eye.position = Vector3(0.0,1.65,1.0)
		gate._process(0.1)
		_check(gate._swell > 0.0 and gate._swell < 1.0, id, "approach ignored between culling ticks")
		_check(motes.emitting and light.visible, id, "missing near effects")
		gate._process(0.2)
		_check(gate._chime.playing and gate._chime.stream.resource_path.ends_with("/%s.wav" % id),id,"approach cue")
		gate.set_sound_muted(true)
		_check(not gate._chime.playing,id,"sound mute")
		gate.set_sound_muted(false)
		gate._process(0.1)
		_check(not gate._chime.playing,id,"repeated cue on unmute")
		gate.play_entrance()
		gate.play_exit()
		_check(surface.get_shader_parameter("release") > 0.0, id, "missing exit ripple")
		gate.set_dormant(true)
		gate.play_exit()
		gate._process(0.5)
		_check(not light.visible and not motes.visible and not burst.visible, id, "dormant effects")
		_check(gate._swell == 0.0 and surface.get_shader_parameter("release") == 0.0, id, "stale transition")
		gate.set_dormant(false)
		gate._process(0.8)
		_check(gate._swell == 1.0 and light.visible and motes.emitting, id, "failed reactivation")
		eye.position = Vector3(0.0,1.65,gate.near_distance + 1.0)
		gate._process(0.8)
		_check(gate.visible and not light.visible and not motes.emitting and gate._swell == 0.0, id, "distance budget")
		eye.position.z = gate.cull_distance + 1.0
		gate._process(0.25)
		_check(not gate.visible, id, "culling")
		gate.free()
	print("THRESHOLD_RESULT ", JSON.stringify({"themes":themes.size(), "cases":cases.size(), "failures":failures}))
	quit(0 if failures.is_empty() else 1)
