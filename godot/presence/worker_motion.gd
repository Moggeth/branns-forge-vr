extends RefCounted
## Manual clip sampling keeps work, gaze, carrying and ground contact in one pose.
const Stride = preload("res://presence/stride.gd")
const Acting = preload("res://presence/worker_acting.gd")
var legs = preload("res://guardian_foot_placement.gd").new()
var acting := Acting.new()
var stride
var model: Node3D
var worker: Node3D
var skeleton: Skeleton3D
var animator: AnimationPlayer
var chains := {}
var socket := -1
var socket_node: Node3D
var resting: Vector3
var lowering := 0.0
var phase := 0.0
var previous_mode := ""

static func bind(root: Node3D, art: Node3D, index: int):
	var pose = new()
	pose.worker = root
	pose.model = art
	pose.animator = root.get_meta("animator")
	var rigs := art.find_children("*","Skeleton3D",true,false)
	if rigs.is_empty(): return
	pose.skeleton = rigs.front()
	pose.resting = pose.skeleton.position
	for side in ["L","R"]:
		var ankle: int = pose.skeleton.find_bone("foot."+side)
		if ankle < 0:
			push_error("Reimport worker.glb to load the independent boot joints.")
			return
		pose.chains[side] = [pose.skeleton.find_bone("thigh."+side),pose.skeleton.find_bone("shin."+side),ankle]
	pose.socket = pose.skeleton.find_bone("socket_carry_shoulder")
	pose.socket_node = art.find_child("socket_carry_shoulder",true,false)
	pose.stride = Stride.new(root)
	pose.acting.fit(art,pose.skeleton,index)
	pose.animator.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	for clip in pose.animator.get_animation_list():
		pose.animator.get_animation(clip).loop_mode = Animation.LOOP_LINEAR
	root.set_meta("worker_pose",pose)
	root.set_meta("craftsman",pose.acting.identity_name())

static func update(root: Node3D,game,delta: float,planet = null):
	if not root.has_meta("worker_pose"): return
	var pose = root.get_meta("worker_pose")
	pose.tick(game,delta,planet)

func tick(game,delta: float,planet):
	var clip := str(worker.get_meta("clip",""))
	var log_node := worker.get_node_or_null("CarryLog") as Node3D
	var carrying := is_instance_valid(log_node) and not log_node.is_queued_for_deletion()
	var mode := "carry" if carrying else ("walk" if clip.ends_with("Walk") else ("chop" if clip.ends_with("Chop") else "idle"))
	var up := worker.global_basis.y.normalized()
	var forward := model.global_basis.z.slide(up).normalized()
	var radial = planet if planet != null and planet.has_method("direction_at") else null
	stride.solve(delta,worker.global_position,forward,up,0.11,1.0,radial,false,0.97)
	var changed := previous_mode != mode
	var old := phase
	var seconds := maxf(animator.current_animation_length,0.001)
	if mode=="chop":
		# The cadence follows the authoritative job timer. Contact at .42.
		var progress := float(worker.get_meta("work_progress",0.0))
		phase = fposmod(progress+0.42,1.0)
	elif clip.ends_with("Walk"):
		phase = fposmod(stride.phase,1.0)
	else:
		phase = fposmod((float(worker.get_index())*0.17 if changed else phase)+delta/seconds,1.0)
	skeleton.position = resting
	skeleton.reset_bone_poses()
	animator.seek(phase*seconds,true)
	_plant(delta,forward,up)
	var camera = game.get("camera")
	var gaze := model.to_local(camera.global_position) if is_instance_valid(camera) else Vector3(0,1.5,30)
	acting.act(delta,mode,stride.speed,phase,gaze)
	if carrying:
		var anchor: Transform3D = skeleton.global_transform
		if socket>=0: anchor = anchor*skeleton.get_bone_global_pose(socket)
		elif is_instance_valid(socket_node): anchor = socket_node.global_transform
		else: anchor = anchor*skeleton.get_bone_global_pose(skeleton.find_bone("spine"))*Transform3D(Basis.IDENTITY,Vector3(0,0.32,-0.05))
		log_node.global_transform = anchor*acting.carry_log_transform()
	if game.get("trail") != null and worker.is_visible_in_tree():
		game.trail.steps(stride,0.5)
		if mode=="chop" and not changed and old<0.42 and phase>=0.42:
			var point: Vector3 = worker.get_meta("work_point",worker.global_position+forward+up*0.85)
			game.trail.contact("work","wood",point,up,0.72)
	previous_mode = mode

func _plant(dt: float,forward: Vector3,up: Vector3):
	var drop := 0.0
	for side in stride.feet:
		var foot: Dictionary = stride.feet[side]
		var hip: Vector3 = legs._bone_world(skeleton,chains[side][0])
		foot.target = foot.pose*Vector3(0,0.10,0)
		drop = maxf(drop,stride.planner.drop(hip,foot.target,0.734))
	lowering = clampf(maxf(drop,lowering-dt*0.85),0.0,0.32)
	skeleton.global_position -= up*lowering
	for side in stride.feet:
		var chain: Array = chains[side]
		var foot: Dictionary = stride.feet[side]
		legs._solve_leg(skeleton,chain[0],chain[1],chain[2],foot.target,forward)
		var parent := (skeleton.global_basis*skeleton.get_bone_global_pose(chain[1]).basis).orthonormalized()
		var local: Basis = parent.inverse()*foot.pose.basis
		skeleton.set_bone_pose_rotation(chain[2],local.get_rotation_quaternion())
