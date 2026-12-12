extends "res://portal_visual_checks.gd"
## Evaluate a range of poses in the actual imported meshes, including swept
## clearance and name visibility. Motion is sampled without a render clock.
const Kit = preload("res://portal_kit/portal_kit.gd")
const POCKETS := {"museum":"museum_gate","bellworks":"fair_gate"}

func _run() -> void:
	var ids := Kit.ZONES.keys() + POCKETS.keys()
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--gates="): ids = Array(arg.trim_prefix("--gates=").split(","))
	var failures: Array[String] = []
	var stats := {}
	for id in ids:
		var pocket: bool = POCKETS.has(id)
		var gate := Kit.create("sky_garden" if pocket else id)
		if pocket:
			gate.pocket_frame = "res://assets/smithy/grounds/%s.glb" % POCKETS[id]
			gate.view_id = id
		root.add_child(gate)
		gate.set_process(false)
		failures.append_array(gate.rig.failures)
		var joints := gate.rig.joints
		var first := []
		for joint in joints: first.append(joint.pivot.transform)
		if joints.is_empty(): failures.append(id + ": no moving parts")
		var moved := {}
		var triggered := false
		for step in 7:
			var time := float(step) * 0.83
			var wake := minf(1.0, float(step) / 4.0)
			gate.rig.sample(time, time * wake * 0.5, wake)
			for i in joints.size():
				var xf: Transform3D = joints[i].pivot.transform
				if not xf.is_finite(): failures.append(id + ": invalid transform")
				if not xf.is_equal_approx(first[i]): moved[i] = true
			_check_kit(gate,id,failures)
		gate.rig.sample(0,0,1.0)
		for i in joints.size():
			if not joints[i].pivot.transform.is_equal_approx(first[i]): triggered = true
		gate.rig.sample(0,0,0)
		for i in joints.size():
			if not joints[i].pivot.transform.is_equal_approx(first[i]): failures.append(id + ": drift")
		if moved.size() != joints.size(): failures.append(id + ": stuck joint")
		if not triggered: failures.append(id + ": missing approach articulation")
		stats[id] = [joints.size(), gate.rig.lamps.size()]
		gate.free()
	print("GATE_MOTION ", JSON.stringify({"pivots_lamps":stats, "failures":failures}))
	quit(0 if failures.is_empty() else 1)
