extends RefCounted
## One planner per live rig. All contacts describe the bottom of the foot in
## world space. No transform from this solver is written to a gameplay root.
const Style = preload("res://enemy_motion/footfall_style.gd")
var actor: Node3D
var planet
var state := {}
var kind: String
var up: Vector3
var forward: Vector3
var travel: Vector3
var dt: float
var stride: float
var walking: bool
var turn_side := ""
var query := PhysicsRayQueryParameters3D.new()

func _init(owner: Node3D, profile: String):
	actor = owner
	kind = profile
	var skip: Array[RID] = []
	if actor is CollisionObject3D: skip.append(actor.get_rid())
	for body in actor.find_children("*", "PhysicsBody3D", true, false):
		skip.append(body.get_rid())
	query.exclude = skip
	query.collision_mask = 1

func begin(delta: float, moving: bool, cycle_length: float, surface = null):
	planet = surface
	stride = cycle_length
	dt = clampf(delta, 0.0, 0.08)
	up = actor.global_basis.y.normalized()
	forward = actor.global_basis.z.normalized()
	var displacement: Vector3 = actor.global_position - state.get("last",actor.global_position)
	var previous: Vector3 = state.get("forward",forward)
	if displacement.length() > 0.5 or delta > 0.35 or previous.dot(forward) < -0.5:
		state.clear()
		displacement = Vector3.ZERO
		previous = forward
	var motion := displacement.slide(up)
	state.starting = moving and not state.get("walking",false)
	state.walking = moving
	walking = moving
	travel = motion.normalized() if motion.length() > 0.0001 else state.get("travel", forward)
	state.translating = motion.length() > 0.0001
	state.travel = travel
	state.last = actor.global_position
	state.forward = forward
	state.rays_last_update = 0
	state.turn = float(state.get("turn",0.0)) + previous.signed_angle_to(forward, up)
	turn_side = ""

## Corrective steps are staggered. Accumulate signed yaw so that small opposing
## head/body oscillations do not repeatedly kick the same foot off the ground.
func turns(left: String, right: String, balance: bool = false):
	var edge := balance and not bool(state.get("balance", false))
	state.balance = balance
	for key in [left,right]:
		var contact: Dictionary = state.get(key,{})
		if contact.has("turn_elapsed") and not state.starting:
			turn_side = key
			return
		if contact.has("from") and not edge and (state.translating or absf(state.turn) < 0.20): return
	var next: String = state.get("next",left)
	if edge or (absf(state.turn) >= 0.20 and not state.translating):
		turn_side = next
	elif not walking:
		for key in [next, right if next == left else left]:
			var foot: Dictionary = state.get(key,{})
			if not foot.has("anchor"): continue
			var supported := _support(foot)
			var error: Vector3 = supported.origin - actor.to_global(foot.rest)
			if error.slide(up).length() > stride * 0.20 or absf(forward.signed_angle_to(supported.basis.z, up)) > 0.32:
				turn_side = key
				break
	if not turn_side.is_empty():
		state.turn = 0.0
		state.next = right if turn_side == left else left

func _ground(point: Vector3) -> Dictionary:
	# A radial height field is authoritative even before the planet's collision
	# tiles finish streaming. Flat worlds query along the local gravity axis.
	var reach := 0.16 if kind == "rat" else (0.58 if kind == "boss" else 0.40)
	var center := point + up * (actor.global_position - point).dot(up)
	if planet != null:
		var direction: Vector3 = planet.direction_at(point)
		# Human rigs share the locomotion collider while the planet morphs.
		# Keep radial anchors fixed even at distant world coordinates.
		if kind=="adventurer" and is_instance_valid(planet.get("terrain")):
			query.from=center+direction*reach
			query.to=center-direction*reach
			var ignored: Array[RID]=[]
			for attempt in 6:
				query.exclude=ignored
				state.rays_last_update+=1
				var terrain_hit:=actor.get_world_3d().direct_space_state.intersect_ray(query)
				if terrain_hit.is_empty(): break
				if planet.terrain.is_ancestor_of(terrain_hit.collider) and terrain_hit.normal.dot(up)>=0.55:
					return terrain_hit
				ignored.append(terrain_hit.rid)
		var normal: Vector3 = planet.normal_at(direction)
		var on_planet: Vector3 = planet.surface_point(direction)
		if absf((on_planet-center).dot(up)) > reach or normal.dot(up) < 0.55: return {}
		return {"position":on_planet,"normal":normal}
	query.from = center + up * reach
	query.to = center - up * reach
	state.rays_last_update += 1
	if kind=="adventurer": query.exclude=[]
	var hit := actor.get_world_3d().direct_space_state.intersect_ray(query)
	if kind=="adventurer" and not hit.is_empty():
		var ignored: Array[RID]=[]
		# A grabbable lying on the floor must not become a stair.
		while not hit.is_empty() and ignored.size()<6:
			var node: Node=hit.collider
			while node!=null and not node.has_meta("kind") and not node.is_in_group("pickup"):
				node=node.get_parent()
			if node==null or (not node.is_in_group("pickup") and node.get_meta("kind","") not in ["tail","resource","mining_pickup","workshop_token","weapon","enemy","button"]): break
			ignored.append(hit.rid)
			query.exclude=ignored
			state.rays_last_update+=1
			hit=actor.get_world_3d().direct_space_state.intersect_ray(query)
	if hit.is_empty() or hit.normal.dot(up) < 0.55: return {}
	return hit

func _flat(normal: Vector3, facing: Vector3) -> Basis:
	var x := normal.cross(facing).normalized()
	return Basis(x,normal,x.cross(normal))

func _support(foot: Dictionary) -> Transform3D:
	var pose: Transform3D = foot.pose
	if foot.has("support") and is_instance_id_valid(foot.support):
		var body := instance_from_id(foot.support) as Node3D
		if body != null:
			pose = body.global_transform * foot.local_pose
	return pose

# Find the part of a long sole that will bear weight across a stair edge.
# Do this while airborne, then track the chosen point with one stance ray.
func _edge(point: Vector3, facing: Vector3, hit: Dictionary) -> float:
	var extent := Vector2(0.14,-0.065)
	match kind:
		"boss": extent = Vector2(0.60,-0.42)
		"golem": extent = Vector2(0.40,-0.40)
		"rat": extent = Vector2(0.045,-0.028)
		"ent": return 0.0
		"adventurer": extent=Vector2(0.165,-0.08)
	var selected := 0.0
	var highest := 0.015
	for offset in [extent.x,extent.y]:
		var edge := _ground(point + facing * offset)
		if edge.is_empty(): continue
		var difference: float = (edge.position - hit.position).dot(hit.normal)
		if difference > highest:
			highest = difference
			selected = offset
	return selected

func _lock(foot: Dictionary, pose: Transform3D, hit: Dictionary):
	var sensor: float = foot.get("sensor",0.0)
	foot.clear()
	foot.sensor = sensor
	foot.anchor = pose.origin
	if planet != null: foot.revision = planet.fields.revision
	if hit.has("collider"):
		var body: Node3D = hit.collider
		foot.support = body.get_instance_id()
		foot.local_pose = body.global_transform.affine_inverse() * pose

## The last quarter of a swing commits to a fixed landing. Earlier, predict
## remaining travel plus half a stance so the hip passes over the footprint.
func step(key: String, rest: Vector3, phase: float, duty: float, lift: float, hop := false) -> Dictionary:
	var foot: Dictionary = state.get(key,{})
	var neutral := actor.to_global(rest)
	var planted := foot.has("anchor")
	var start := _support(foot) if planted else Transform3D(actor.global_basis.orthonormalized(),neutral)
	var swing := walking and phase >= duty and not hop and turn_side.is_empty()
	# On a pivot-to-walk transition, carry the raised foot into the new arc.
	# Completing a stationary step here could strand it behind the moving hip.
	if state.starting and foot.has("from"):
		start = foot.pose
		foot.clear()
		planted = true
	if not foot.has("from") and (swing or key == turn_side):
		foot.from = start
		foot.erase("anchor")
		foot.erase("support")
		foot.erase("sensor")
		if key == turn_side:
			foot.turn_elapsed = 0.0
		elif state.starting and phase > duty and kind != "skeleton":
			foot.release = minf(phase,0.85)
	var turning := foot.has("turn_elapsed")
	var u := 1.0
	var point := start.origin if planted else neutral
	var facing := start.basis.z if planted else forward
	if foot.has("from"):
		start = foot.from
		facing = forward
		point = neutral
		if turning:
			var seconds := 0.13 if kind == "rat" else 0.22
			u = minf(1.0, foot.turn_elapsed / seconds)
			foot.turn_elapsed += dt
		elif swing:
			u = inverse_lerp(foot.get("release",duty), 1.0, phase)
			if state.translating: point += travel * stride * (1.0 - phase + duty * 0.5)
		elif not walking:
			# If travel stops mid-step, finish lowering the raised foot in time.
			u = minf(1.0, float(foot.get("u",0.0)) + dt / (0.09 if kind == "rat" else 0.22))
		if not walking and not turning and not foot.has("braked") and foot.has("goal"):
			# Redirect an interrupted lift to a nearer foothold, unless the
			# heel is already descending onto the committed target.
			foot.goal = neutral.lerp(foot.goal,smoothstep(0.12,0.72,foot.u))
			foot.braked = true
		if foot.has("goal") and (u > 0.72 or (not walking and not turning)):
			point = foot.goal
			facing = foot.facing
		foot.goal = point
		foot.facing = facing
		foot.u = u
	# Keep planetary anchors exact in the distant world coordinate frame.
	# Terrain edits invalidate them even when the actor is standing still.
	if planted and not foot.has("from") and planet != null and kind!="adventurer" and foot.get("revision",-1) == planet.fields.revision:
		return foot
	var sensor := float(foot.get("sensor",0.0))
	var hit := _ground(point + facing * sensor)
	if planet == null and foot.has("from") and u >= 0.1 and not foot.has("sensor") and not hit.is_empty():
		sensor = _edge(point,facing,hit)
		foot.sensor = sensor
		if sensor != 0.0: hit = _ground(point + facing * sensor)
	if hit.is_empty():
		state[key] = {}
		return {}
	var pose := Transform3D(_flat(hit.normal,facing),hit.position - facing * sensor)
	if u >= 1.0:
		_lock(foot,pose,hit)
	else:
		var span := start.origin.distance_to(pose.origin)
		var arc := Style.swing(kind,u,rest.x,span,lift)
		var rise := (pose.origin-start.origin).dot(up)
		pose = start.interpolate_with(pose,arc.x)
		# Lift early going up and descend late going down so toes clear risers.
		var vertical := smoothstep(0.0,0.42,u) if rise > 0 else smoothstep(0.58,1.0,u)
		pose.origin += up * (arc.y + rise * (vertical - arc.x)) + actor.global_basis.x.normalized() * arc.z
		pose.basis = pose.basis * Basis(Vector3.RIGHT,arc.w)
	foot.rest = rest
	foot.pose = pose
	state[key] = foot
	return foot

## Lower the visual pelvis just enough to keep the shorter chain in reach.
func drop(hip: Vector3, ankle: Vector3, length: float) -> float:
	var span := hip - ankle
	return maxf(0.0, span.dot(up) - sqrt(maxf(0.0,length*length - span.slide(up).length_squared())))
