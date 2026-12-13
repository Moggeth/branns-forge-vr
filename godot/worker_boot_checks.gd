extends SceneTree
const Worker = preload("res://presence/worker_motion.gd")
var camera: Node3D
var trail

func _initialize():
	check.call_deferred()

func check():
	var floor_body := StaticBody3D.new()
	root.add_child(floor_body)
	var slab := BoxShape3D.new()
	slab.size = Vector3(40,0.2,40)
	var shape := CollisionShape3D.new()
	shape.shape = slab
	floor_body.add_child(shape)
	floor_body.position.y = -0.1
	var worker := Node3D.new()
	root.add_child(worker)
	var art := preload("res://assets/worldbuilder/worker.glb").instantiate()
	worker.add_child(art)
	var player := art.find_child("AnimationPlayer",true,false) as AnimationPlayer
	worker.set_meta("animator",player)
	Worker.bind(worker,art,2)
	var pose = worker.get_meta("worker_pose")
	await physics_frame
	await physics_frame
	var drift := 0.0
	var error := 0.0
	var samples := 0
	var last := {}
	var failures := []
	for i in 330:
		var mode := "Worker_Walk" if i<175 else ("Worker_Chop" if i<270 else "Worker_Idle")
		if str(player.current_animation)!=mode: player.play(mode)
		worker.set_meta("clip",mode)
		if i<175: worker.position.z+=0.035
		else: worker.set_meta("work_progress",float(i-175)/60.0)
		Worker.update(worker,self,1.0/60.0)
		for side in ["L","R"]:
			var foot: Dictionary = pose.stride.feet.get(side,{})
			if not foot.has("anchor"):
				last.erase(side)
				continue
			var bone: Transform3D = pose.skeleton.global_transform*pose.skeleton.get_bone_global_pose(pose.chains[side][2])
			var sole := bone*Vector3(0,-0.10,0)
			error = maxf(error,sole.distance_to(foot.pose.origin))
			if last.has(side):
				drift = maxf(drift,last[side].distance_to(sole))
				samples += 1
			last[side] = sole
	var load_node:=preload("res://assets/tree_cutting/log_y.glb").instantiate()
	load_node.name="CarryLog"
	worker.add_child(load_node)
	player.play("Worker_Walk")
	worker.set_meta("clip","Worker_Walk")
	var rig: Skeleton3D=pose.skeleton
	var hand:=rig.find_bone("hand.L")
	var spine:=rig.find_bone("spine")
	var greatest_gap:=0.0
	for i in 120:
		worker.position.z+=0.035
		Worker.update(worker,self,1.0/60.0)
		var palm: Vector3=rig.global_transform*rig.get_bone_global_pose(hand)*Vector3(0,0.05,0)
		var axis: Vector3=load_node.global_basis.y.normalized()
		var radius: float=pose.load_pose._log_r
		var separation: float=(palm-load_node.global_position).slide(axis).length()-radius
		if separation<0.0 and not failures.has("palm inside load"): failures.append("palm inside load")
		var gap:=absf(separation)
		greatest_gap=maxf(greatest_gap,gap)
		var local_seat: Vector3=(rig.global_transform*rig.get_bone_global_pose(spine)).affine_inverse()*load_node.global_position
		if local_seat.x-radius<0.15: failures.append("head clearance")
	if greatest_gap>0.032: failures.append("palm off load")
	if samples < 300 or drift>0.001 or error>0.001: failures.append("actual sole displacement")
	print("WORKER_BOOT_RESULT ",[samples,drift,error,greatest_gap,failures])
	quit(0 if failures.is_empty() else 1)
