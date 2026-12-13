extends RefCounted
## The planning frame uses +Z toes, independent of the imported rig's axes.
## Positions are measured from the floor. Only the visual limbs consume them.
const Planner = preload("res://enemy_motion/foot_contacts.gd")
var planner
var frame: Node3D
var feet := {}
var phase := 0.0
var support := 0.0
var speed := 0.0
var travel := Vector3.ZERO
var walking := false
var landings: Array[String] = []
var last: Vector3
var ready := false
var airborne := false
var support_id := 0
var relative := Vector3.ZERO
var local_heading := Vector3.ZERO
var cadence_distance := 1.0

func _init(parent: Node3D):
	frame = Node3D.new()
	frame.name = "SoleFrame"
	parent.add_child(frame)
	frame.top_level = true
	planner = Planner.new(frame, "adventurer")

func solve(dt: float, floor_point: Vector3, forward: Vector3, up: Vector3, half_width: float,
		size: float, planet, flying: bool, stride_length := 1.15):
	landings.clear()
	var step := (floor_point - last).slide(up)
	# Resolve travel in the frame of a shared deck. Carried translation
	# and rotation of the whole platform must not start a new walk cycle.
	var support_node: Node3D
	if support_id!=0 and is_instance_id_valid(support_id):
		support_node=instance_from_id(support_id) as Node3D
		if support_node!=null and support_node.global_position.is_finite():
			var carried := support_node.to_global(relative)
			if carried.distance_to(last)>0.0001:
				step=(floor_point-carried).slide(up)
				planner.state.last=carried
			planner.state.forward=(support_node.global_basis*local_heading).normalized()
	var snap := not ready or dt > 0.35 or last.distance_to(floor_point) > 0.5 or frame.global_basis.z.dot(forward) < -0.5
	support_id=0
	last = floor_point
	frame.global_transform = Transform3D(Basis.looking_at(-forward,up),floor_point)
	if snap or flying or airborne:
		feet.clear()
		planner.state.clear()
		phase = 0.0
		speed = 0.0
		travel = Vector3.ZERO
		walking = false
		step = Vector3.ZERO
		support = 0.0
	var landed := airborne and not flying and not snap
	airborne = flying
	ready = true
	if flying: return
	var velocity := step / maxf(dt,0.001)
	travel = travel.lerp(velocity,1.0-exp(-dt*17.0))
	speed = travel.length()
	var was_walking := walking
	walking = speed > (0.09 if walking else 0.22) * size and velocity.length() > 0.035
	var target_length := stride_length*size*lerpf(0.38,1.0,smoothstep(0.15,1.35,speed/size))
	if not was_walking: cadence_distance=target_length
	cadence_distance=lerpf(cadence_distance,target_length,1.0-exp(-dt*9.0))
	var stride := cadence_distance
	if walking:
		# Start on double support. Advance by actual ground travel only, including
		# strafing and reverse. Never move a planted foot to catch up with a clip.
		if not was_walking and not _swinging():
			phase = 0.5 if _trailing_left() else 0.0
		phase += step.length()/stride
	planner.begin(dt,walking,stride,planet)
	planner.turns("L","R")
	for side in ["L","R"]:
		var previous: Dictionary = feet.get(side,{})
		var was_swinging := previous.has("from")
		var rest := Vector3(half_width if side == "L" else -half_width,0,0)
		var contact: Dictionary = planner.step(side,rest,fposmod(phase+(0.5 if side == "R" else 0.0),1.0),
			0.56,lerpf(0.054,0.126,clampf(speed/2.6,0,1))*size)
		if contact.is_empty():
			feet.erase(side)
			continue
		feet[side] = contact
		if contact.has("anchor") and (was_swinging or landed): landings.append(side)
	if planet==null:
		for contact in feet.values():
			if not contact.has("support") or not is_instance_id_valid(contact.support): continue
			if support_id!=0 and support_id!=contact.support:
				support_id=0
				break
			support_id=contact.support
		if support_id!=0:
			support_node=instance_from_id(support_id)
			relative=support_node.to_local(floor_point)
			local_heading=support_node.global_basis.inverse()*forward
	var weight := 0.0
	for side in feet:
		if feet[side].has("from"):
			weight += (1.0 if side == "L" else -1.0)*sin(PI*float(feet[side].get("u",0.0)))
	support = lerpf(support,weight,1.0-exp(-dt*18.0))

func _swinging() -> bool:
	for contact in feet.values():
		if contact.has("from"): return true
	return false

func _trailing_left() -> bool:
	if not feet.has("L") or not feet.has("R"): return true
	return travel.dot(feet.L.pose.origin-feet.R.pose.origin) <= 0

## Two rigid links meeting on the circle formed by the two reach spheres.
static func hinge(start: Vector3, end: Vector3, pole: Vector3, a: float, b: float) -> Vector3:
	var direction := end-start
	var distance := clampf(direction.length(),absf(a-b)+0.0001,a+b-0.0001)
	var axis := direction.normalized() if direction.length_squared()>0.000001 else Vector3.DOWN
	var bend := pole.slide(axis)
	if bend.length_squared() < 0.0001:
		bend = (Vector3.RIGHT if absf(axis.x)<0.8 else Vector3.FORWARD).slide(axis)
	var along := (a*a-b*b+distance*distance)/(2.0*distance)
	return start + axis*along + bend.normalized()*sqrt(maxf(0.0,a*a-along*along))

static func orient(rest: Basis, link: Vector3, direction: Vector3) -> Basis:
	if direction.length_squared()<0.000001: return rest
	return Basis(Quaternion((rest*link).normalized(),direction.normalized()))*rest
