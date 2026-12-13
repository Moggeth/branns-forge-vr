extends Node3D
## The tracked adventurer body shared by the headset and Little Wing's window.
## Authored parts stay separate so the arms can follow real controllers.

const BODY_PATH = "res://assets/player/player.glb"
const BODY_BACK_OFFSET = 0.095
var game
var body: Node3D
var shoulder: Node3D
var head: Node3D
var player: AnimationPlayer
var arms: Dictionary = {}
const Stride = preload("res://presence/stride.gd")
var motion = preload("res://presence/adventurer_motion.gd").new()
var clothing = preload("res://presence/trail_kit.gd").new()
var stride
var hips: Node3D
var torso: Node3D
var legs := {}
var facing := Vector3.ZERO
var stature := 0.0
var last_eye := Vector3.ZERO
var last_yaw_speed := 0.0
var rest_width := 0.088
var lean := Vector3.ZERO
var last_rig := Vector3.ZERO

func setup(owner_game):
	game = owner_game
	var scene = load(BODY_PATH)
	if not scene is PackedScene:
		push_error("PLAYER_AVATAR missing authored player GLB")
		return
	body = scene.instantiate()
	body.name = "AdventurerBody"
	add_child(body)
	shoulder = body.find_child("ShoulderPerch", true, false)
	head = body.find_child("Head", true, false)
	player = body.find_child("AnimationPlayer", true, false)
	for side in ["L", "R"]:
		legs[side] = {"upper":body.find_child("Thigh_"+side,true,false),
			"lower":body.find_child("Shin_"+side,true,false),"boot":body.find_child("Boot_"+side,true,false)}
		var upper = body.find_child("UpperArm_" + side, true, false)
		var lower = body.find_child("Forearm_" + side, true, false)
		var wrist = body.find_child("Wrist_" + side, true, false)
		if upper != null and lower != null and wrist != null:
			arms[side] = {"upper": upper, "lower": lower, "wrist": wrist,
				"base":upper.position, "upper_rest": lower.position, "lower_rest": wrist.position}
			# The external camera needs both hands in desktop mode or when a
			# controller drops out. Reuse the same glove and finger pivots.
			var glove := Node3D.new()
			wrist.add_child(glove)
			glove.name = "UntrackedGlove"
			glove.basis = Basis(Vector3.RIGHT,-PI/2)*Basis(Vector3.FORWARD,PI/2 if side=="L" else -PI/2)
			glove.position = glove.basis*Vector3.FORWARD*0.083
			preload("res://hand_animation.gd").bind_glove(glove,glove,side)
			arms[side].glove = glove
	if head != null:
		# Only the first-person camera omits the player's own head. The fairy
		# shares this world and sees the complete model from her own camera.
		for mesh in head.find_children("*", "MeshInstance3D", true, false): mesh.layers = 1 << 1
		if head is MeshInstance3D: head.layers = 1 << 1
		game.camera.cull_mask &= ~(1 << 1)
	if player != null:
		player.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
		for name in player.get_animation_list():
			var animation = player.get_animation(name)
			if animation != null: animation.loop_mode = Animation.LOOP_LINEAR
	hips = body.find_child("Hips",true,false)
	torso = body.find_child("Torso",true,false)
	stride = Stride.new(self)
	clothing.fit(body)
	last_eye = game.camera.global_position
	last_rig = game.rig.global_position
	print("PLAYER_AVATAR ready shoulder=", shoulder != null, " tracked_arms=", arms.size(), " animations=", player.get_animation_list() if player != null else [])

func shoulder_position() -> Vector3:
	if shoulder != null: return shoulder.global_position
	var up:Vector3=game.local_up_at(game.camera.global_position) if game.has_method("local_up_at") else Vector3.UP
	var forward:Vector3=(-game.camera.global_basis.z).slide(up).normalized()
	if forward.length_squared()<0.01: forward=(-game.rig.global_basis.z).slide(up).normalized()
	return game.camera.global_position + Basis.looking_at(forward,up) * Vector3(0.24, -0.27, 0)


func _process(delta: float):
	if body == null or game == null or delta <= 0: return
	var eye: Vector3 = game.camera.global_position
	var up: Vector3 = game.local_up_at(eye)
	var base: Vector3 = game.rig.global_position
	var height := (eye-base).dot(up)
	# Establish adult proportions once. A squat lowers the pelvis, never the scale.
	if stature == 0.0 and height > 1.3:
		stature = clampf(height / 1.61,0.82,1.18)
	var size := stature if stature > 0 else 1.0
	var view: Vector3 = -game.camera.global_basis.z
	var heading := view.slide(up)
	if heading.length_squared() < 0.01: heading = facing.slide(up)
	if heading.length_squared() < 0.01: heading = (-game.rig.global_basis.z).slide(up)
	heading = heading.normalized()
	var discontinuity := eye.distance_to(last_eye)>0.5 or delta>0.35 or facing.slide(up).length_squared()<0.01
	if discontinuity:
		facing = heading
		lean = Vector3.ZERO
	facing = facing.slide(up).normalized()
	var yaw := facing.signed_angle_to(heading,up)
	var free_yaw := lerpf(0.60,0.10,clampf(stride.speed/1.35,0,1))
	var turn := (yaw-clampf(yaw,-free_yaw,free_yaw))*(1.0-exp(-delta*11.0))
	facing = facing.rotated(up,turn)
	last_yaw_speed = lerpf(last_yaw_speed,turn/delta,1.0-exp(-delta*12.0))
	# Small room-scale shifts belong to the spine before they become steps.
	if game.vr and not discontinuity:
		lean = (lean+(eye-last_eye)-(base-last_rig)).slide(up).limit_length(0.105*size)
		lean *= exp(-delta*2.8)
	last_eye = eye
	last_rig = base
	var feet := eye-up*height-facing*BODY_BACK_OFFSET-lean
	var frame := Basis.looking_at(facing,up)
	global_transform = Transform3D(frame.scaled(Vector3.ONE*size),feet)
	var globe: bool = game.orchard_planet_motion != null and game.orchard_planet_motion.active()
	var movement = game.orchard_planet_motion if globe else game.desktop_locomotion
	var airborne: bool = movement != null and not movement.grounded and (movement.jump_locked or absf(movement.vertical_speed)>0.2)
	stride.solve(delta,feet,facing,up,rest_width*size,size,game.orchard_planet if globe else null,airborne)
	var hands := {}
	var reach := Vector3.ZERO
	if game.vr:
		for hand in game.hands:
			if not hand.get_is_active(): continue
			var side := "L" if str(hand.tracker).begins_with("left") else "R"
			var socket: Node3D = game.hand_socket(hand)
			var point := socket.to_global(Vector3(0,0,0.083))
			if not point.is_finite() or eye.distance_to(point)>1.55*size: continue
			hands[side] = point
			reach += to_local(point)-Vector3(arms[side].base.x,height/size-0.25,0)
	if not hands.is_empty(): reach /= hands.size()
	var posture: Dictionary = motion.pose(delta,frame.inverse()*stride.travel/size,height/size,
		yaw-turn,asin(clampf(view.dot(up),-1,1)),stride.phase*TAU,stride.support,reach)
	hips.position = posture.hips
	torso.basis = posture.torso
	torso.rotate_object_local(Vector3.RIGHT,-lean.dot(facing)*1.65)
	torso.rotate_object_local(Vector3.BACK,-lean.dot(frame.x)*1.65)
	head.basis = posture.head
	_place_legs(frame,size)
	for side in arms:
		var arm: Dictionary = arms[side]
		var suffix: String = "_"+side.to_lower()
		arm.upper.position = arm.base+posture["shoulder"+suffix]
		arm.lower.position = arm.upper_rest
		arm.wrist.position = arm.lower_rest
		arm.upper.basis = posture["swing"+suffix]
		arm.lower.basis = posture["lower"+suffix]
		arm.glove.visible = not hands.has(side)
		if hands.has(side): _reach(arm,hands[side],frame,posture["elbow"+suffix],size)
		else: preload("res://hand_animation.gd").tick(arm.glove,false,delta)
	clothing.tick(delta,stride.speed,last_yaw_speed,clampf((1.61-height/size)/0.7,0,1))
	if game.get("trail") != null:
		game.trail.steps(stride,1.0)

func _place_legs(frame: Basis,size: float):
	var lower_by := 0.0
	for side in legs:
		var leg: Dictionary = legs[side]
		var contact: Dictionary = stride.feet.get(side,{})
		var fallback := Vector3(-rest_width if side=="L" else rest_width,0.10,0)
		if stride.airborne: fallback += Vector3(0,0.13,0.12 if side=="L" else -0.09)
		leg.target = Transform3D(frame,to_global(fallback))
		if contact.has("pose"):
			var sole: Transform3D = contact.pose
			leg.target = Transform3D(sole.basis*Basis(Vector3.UP,PI),sole.origin+sole.basis.y*0.10*size)
		lower_by = maxf(lower_by,stride.planner.drop(leg.upper.global_position,leg.target.origin,0.829*size))
	hips.position.y -= minf(lower_by/size,0.26)
	for leg in legs.values():
		var hip: Vector3 = leg.upper.global_position
		var ankle: Vector3 = leg.target.origin
		var knee := Stride.hinge(hip,ankle,facing,0.42*size,0.41*size)
		_align(leg.upper,frame,hip,Vector3.DOWN,knee,size)
		_align(leg.lower,frame,knee,Vector3.DOWN,ankle,size)
		leg.boot.global_transform = Transform3D(leg.target.basis.scaled(Vector3.ONE*size),ankle)

func _reach(arm: Dictionary,target: Vector3,frame: Basis,pole: Vector3,size: float):
	var start: Vector3 = arm.upper.global_position
	var a: float = arm.upper_rest.length()*size
	var b: float = arm.lower_rest.length()*size
	var offset := target-start
	if offset.length()<0.025: return
	# The clavicle travels first. Keep controllers authoritative even beyond
	# anatomical reach and cap the actual sleeve extension independently.
	start += offset.normalized()*clampf(offset.length()-a-b+0.025*size,0.0,0.088*size)
	var factor := clampf(start.distance_to(target)/(a+b-0.005),1.0,1.12)
	var end := start+(target-start).limit_length((a+b)*factor-0.0002)
	var elbow := Stride.hinge(start,end,frame*pole,a*factor,b*factor)
	_align(arm.upper,frame,start,arm.upper_rest,elbow,size,factor)
	_align(arm.lower,frame,elbow,arm.lower_rest,end,size,factor)
	arm.wrist.global_position = end

func _align(part: Node3D,frame: Basis,start: Vector3,axis: Vector3,end: Vector3,size: float,stretch := 1.0):
	var basis := Stride.orient(frame,axis,end-start)*Basis.from_scale(Vector3(size,size*stretch,size))
	part.global_transform = Transform3D(basis,start)
