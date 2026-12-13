extends SceneTree

const Stride = preload("res://presence/stride.gd")

func _initialize():
	check.call_deferred()

func check():
	var actor := Node3D.new()
	root.add_child(actor)
	var stride := Stride.new(actor)
	var floor_body := StaticBody3D.new()
	actor.add_child(floor_body)
	var box := CollisionShape3D.new()
	var shape := BoxShape3D.new()
	shape.size = Vector3(20.0,0.2,20.0)
	box.shape = shape
	floor_body.add_child(box)
	floor_body.position.y = -0.1
	await physics_frame
	await physics_frame
	var point := Vector3.ZERO
	var last := {}
	var drift := 0.0
	var count := 0
	var steps := 0
	var failed := []
	for i in 380:
		if i < 160: point.z -= 0.025
		elif i < 280: point.x += 0.018
		var forward := Vector3.FORWARD.rotated(Vector3.UP,clampf((i-280)*0.03,0.0,1.5))
		stride.solve(1.0/60.0,point,forward,Vector3.UP,0.1,1,null,false)
		steps += stride.landings.size()
		for side in ["L","R"]:
			var foot: Dictionary = stride.feet.get(side,{})
			if not foot.has("anchor"):
				last.erase(side)
				continue
			if last.has(side):
				drift = maxf(drift,last[side].distance_to(foot.pose.origin))
				count += 1
			last[side] = foot.pose.origin
	if steps < 10 or count < 300 or drift > 0.0003: failed.append("planted drift or missing steps")
	var l: Vector3 = last.L
	floor_body.position.x += 0.1
	await physics_frame
	stride.solve(0.016,point+Vector3.RIGHT*0.1,stride.frame.global_basis.z,Vector3.UP,0.1,1,null,false)
	if stride.feet.L.pose.origin.distance_to(l+Vector3.RIGHT*0.1)>0.001: failed.append("moving support")
	for i in 24:
		floor_body.position.x+=0.035
		await physics_frame
		stride.solve(0.016,point+Vector3.RIGHT*floor_body.position.x,stride.frame.global_basis.z,Vector3.UP,0.1,1,null,false)
		if stride.walking or not stride.landings.is_empty(): failed.append(["carried motion counted as walking",i,stride.speed,stride.walking,stride.landings.duplicate(),stride.planner.turn_side])
	stride.solve(0.016,point,Vector3.FORWARD,Vector3.UP,0.1,1,null,true)
	if not stride.feet.is_empty(): failed.append("jump anchors")
	stride.solve(0.016,Vector3.ZERO,Vector3.FORWARD,Vector3.UP,0.1,1,null,false)
	if stride.feet.L.pose.origin.length()>0.13: failed.append("teleport")
	var loose := StaticBody3D.new()
	actor.add_child(loose)
	loose.add_to_group("pickup")
	var collision := CollisionShape3D.new()
	loose.add_child(collision)
	var obstacle := BoxShape3D.new()
	obstacle.size=Vector3(0.45,0.12,0.42)
	collision.shape=obstacle
	loose.position.y=0.08
	await physics_frame
	await physics_frame
	stride.solve(0.016,Vector3.ZERO,Vector3.FORWARD,Vector3.UP,0.1,1,null,false)
	if absf(stride.feet.L.pose.origin.y)>0.001: failed.append("stepped on pickup")
	var knee := Stride.hinge(Vector3.ZERO,Vector3.DOWN*0.58,Vector3.FORWARD,0.42,0.41)
	if absf(knee.length()-0.42)>0.0001 or absf(knee.distance_to(Vector3.DOWN*0.58)-0.41)>0.0001 or knee.z>=0: failed.append("chain lengths")
	print("STRIDE_RESULT ",[steps,count,drift,failed])
	quit(0 if failed.is_empty() else 1)
