extends SceneTree
## Inspect the final glove, boot, controller and camera transforms, not just IK inputs.
const Hands = preload("res://hand_animation.gd")
class MockHand extends Node3D:
	var tracker := "left_hand"
	var tracked := true
	func get_is_active(): return tracked

class Stage extends Node3D:
	var rig:=Node3D.new()
	var camera:=Camera3D.new()
	var vr:=false
	var hands: Array = []
	var desktop_locomotion=preload("res://desktop_locomotion.gd").new()
	var orchard_planet_motion
	var trail
	var adventure := {"zone":"pinewood_ruins"}
	func local_up_at(_point): return rig.global_basis.y
	func hand_socket(node): return node

var game:=Stage.new()
var actor=preload("res://player_avatar.gd").new()
var floor_body:=StaticBody3D.new()
var failures: Array[String]=[]

func _initialize(): run.call_deferred()

func setup():
	root.add_child(game)
	game.add_child(game.rig)
	game.rig.add_child(game.camera)
	game.camera.position.y=1.61
	game.add_child(actor)
	actor.setup(game)
	actor.set_process(false)
	var shape:=CollisionShape3D.new()
	var block:=BoxShape3D.new()
	block.size=Vector3(48,0.2,48)
	shape.shape=block
	floor_body.add_child(shape)
	game.add_child(floor_body)
	floor_body.position.y=-0.1

func run():
	setup()
	await physics_frame
	await physics_frame
	for side in ["L","R"]:
		var cuff: Node3D=actor.body.find_child("Cuff_"+side,true,false)
		if cuff==null or cuff.get_parent()!=actor.legs[side].lower: failures.append("boot cuff linkage")
	var drift:=0.0
	var misses:=0
	var count:=0
	var last:={}
	var scale_check:=1.0
	var start:=Time.get_ticks_usec()
	for i in 540:
		if i<180: game.rig.position.z-=0.026
		elif i<300: game.rig.position.x+=0.017
		elif i<375: game.camera.rotation.y+=0.021
		else: game.camera.position.y=1.61-0.50*sin((i-375)*PI/165.0)
		var view:=game.camera.global_transform
		actor._process(1.0/60.0)
		if actor.global_basis.get_scale().distance_to(Vector3.ONE*scale_check)>0.001: failures.append("crouch changed body size")
		if not view.is_equal_approx(game.camera.global_transform): failures.append("camera moved")
		if i==460 and actor.hips.position.y>0.65: failures.append("no crouch")
		for side in ["L","R"]:
			var foot: Dictionary=actor.stride.feet.get(side,{})
			if not foot.has("anchor"):
				last.erase(side)
				continue
			var sole: Vector3=actor.legs[side].boot.to_global(Vector3.DOWN*0.10)
			if sole.distance_to(foot.pose.origin)>0.0004: misses+=1
			if last.has(side):
				drift=maxf(drift,last[side].distance_to(sole))
				count+=1
			last[side]=sole
	var usec: float=(Time.get_ticks_usec()-start)/540.0
	if drift>0.0004 or misses>0 or count<500: failures.append("sliding")
	floor_body.rotation.x=0.14
	floor_body.position=-floor_body.basis.y*0.1
	game.rig.position=Vector3.ZERO
	await physics_frame
	await physics_frame
	actor._process(0.016)
	for leg in actor.legs.values():
		if leg.boot.global_basis.y.dot(floor_body.basis.y)<0.9999: failures.append("incline normal")
	game.desktop_locomotion.jump_locked=true
	actor._process(0.016)
	if not actor.stride.feet.is_empty(): failures.append("jump")
	game.desktop_locomotion.jump_locked=false
	game.vr=true
	var hand:=MockHand.new()
	game.rig.add_child(hand)
	game.hands.append(hand)
	for i in 90:
		hand.position=Vector3(-0.22,1.13,-0.24-0.011*i)
		var original:=hand.global_transform
		actor._process(1.0/90.0)
		var arm: Dictionary=actor.arms.L
		if arm.glove.visible or not original.is_equal_approx(hand.global_transform): failures.append("tracked hand")
		if not arm.lower.global_basis.is_finite() or arm.lower.global_basis.y.length()>1.121: failures.append("reach limit")
	hand.tracked=false
	actor._process(0.016)
	if not actor.arms.L.glove.visible: failures.append("lost tracking")
	var glove: Node3D=actor.arms.R.glove
	var stamps:={}
	for id in ["pouch","rat_tail","iron","apple","haunted_bone"]:
		var prop:=Node3D.new()
		prop.set_meta("resource",id)
		Hands.tick(glove,true,1,prop,id)
		var angles: Array=[]
		for joint in glove.get_meta("finger_joints")+glove.get_meta("thumb_joints"):
			angles.append(roundi(joint.rotation.x*100.0))
		stamps[str(angles)]=true
		prop.free()
	if stamps.size()!=5: failures.append("missing grip differentiation")
	print("PRESENCE_RESULT ",{"stance_samples":count,"drift_m":drift,"misses":misses,"fixture_usec":usec,
		"grip_forms":stamps.size(),"failures":failures.slice(0,4)})
	quit(0 if failures.is_empty() else 1)
