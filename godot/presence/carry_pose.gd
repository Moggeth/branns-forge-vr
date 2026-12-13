extends RefCounted
## Additive carry pass. Call apply() every carrying frame, AFTER WorkerActing.act().
## Seats CarryLog on the LEFT shoulder in live spine space, cradles it with a two-bone
## left-arm IK (validated hinge), and lets the right arm hang naturally with its tool.
## Writes only upperarm/forearm/hand L+R poses and the log transform.
## Never touches root, hips, spine, head or legs.

const LOG_LENGTH := 0.52            # absolute carried length (rig metres); bundle reads small
const LOG_MAX_DIAMETER := 0.21      # cap so the bundle never reaches the cheek
const LOG_NATIVE_LENGTH := 0.902    # log_y.glb long axis (Y) if no mesh AABB is readable
const LOG_NATIVE_DIAMETER := 0.385
# Log seat, spine-local: left shoulder top (+X), just behind the collar line.
const SEAT := Vector3(0.272, 0.43, -0.025)
const YAW := 0.13                   # front end swings outward (+X), away from the face
const PITCH := 0.12                 # front end dips slightly; hand presses it down
const ROLL := -0.10                 # tasteful asymmetry so the bundle sits, not floats
# Palm target on the log's outer front shoulder (fractions of log radius / length).
const GRIP_ALONG := 0.24
const GRIP_OUT := 0.62
const GRIP_UP := 0.52
const ELBOW_POLE := Vector3(0.55, -0.38, 0.74)  # elbow forward, out and low
const PALM_REACH := 0.05            # hand joint -> palm centre along hand +Y
const FLEX_MIN := 0.20              # elbow flexion limits (rad), anatomical hinge only
const FLEX_MAX := 2.45
const WRIST_CUP := 0.32             # wrist flexes over the log
const R_ELBOW_EASE := 0.24          # relaxed right elbow while the tool hangs

var _skel_id: int = 0
var _b: PackedInt32Array = PackedInt32Array()  # spine, ua_l, fa_l, h_l, ua_r, fa_r, h_r
var _l1: float = 0.232
var _l2: float = 0.231
var _log_id: int = 0
var _log_scale: float = 0.55
var _log_len: float = 0.49
var _log_r: float = 0.105

func apply(skeleton: Skeleton3D, log_node: Node3D) -> void:
	if not is_instance_valid(skeleton) or not is_instance_valid(log_node):
		return
	if skeleton.get_instance_id() != _skel_id and not _fit(skeleton):
		return
	if log_node.get_instance_id() != _log_id:
		_calibrate(log_node)
	var spine: Transform3D = skeleton.get_bone_global_pose(_b[0])
	# --- Log: rides the moving spine, so walk heave, breath and lean carry it.
	var lb := Basis(Vector3.UP, YAW) * Basis(Vector3.RIGHT, PITCH) * Basis(Vector3.BACK, ROLL)
	lb = lb * Basis(Vector3.RIGHT, PI * 0.5)  # log_y long axis (Y) -> body forward (Z)
	var seat := Transform3D(lb.scaled(Vector3.ONE * _log_scale), SEAT)
	log_node.global_transform = skeleton.global_transform * spine * seat
	# --- Left arm IK in skeleton space.
	var axis: Vector3 = lb.y.normalized()
	var r: float = _log_r
	var outward := Vector3(GRIP_OUT, GRIP_UP, 0.0).slide(axis).normalized()
	# Leave room for the cupped palm between the wrist and the bark.
	var grip_l: Vector3 = SEAT + axis * (_log_len * GRIP_ALONG) + outward * (r + 0.030)
	var target: Vector3 = spine * grip_l
	var pole: Vector3 = (spine.basis * ELBOW_POLE).normalized()
	var shoulder: Vector3 = skeleton.get_bone_global_pose(_b[1]).origin
	var to_t: Vector3 = target - shoulder
	var dmin: float = sqrt(_l1 * _l1 + _l2 * _l2 + 2.0 * _l1 * _l2 * cos(FLEX_MAX))
	var dmax: float = sqrt(_l1 * _l1 + _l2 * _l2 + 2.0 * _l1 * _l2 * cos(FLEX_MIN))
	var d: float = clampf(to_t.length(), dmin, dmax)
	var dir: Vector3 = to_t.normalized() if to_t.length() > 0.0001 else -spine.basis.y
	var side: Vector3 = pole - dir * pole.dot(dir)
	if side.length() < 0.0001:
		side = spine.basis.z
	side = side.normalized()
	var cos_a: float = clampf((_l1 * _l1 + d * d - _l2 * _l2) / (2.0 * _l1 * d), -1.0, 1.0)
	var elbow: Vector3 = shoulder + dir * (_l1 * cos_a) + side * (_l1 * sqrt(1.0 - cos_a * cos_a))
	var u: Vector3 = (elbow - shoulder).normalized()
	var f: Vector3 = (shoulder + dir * d - elbow).normalized()
	# Bone frame: +Y along the limb, +Z the flex side, +X the hinge (matches rest: Y down, Z fwd, X -X).
	var z_flex: Vector3 = f - u * f.dot(u)
	z_flex = z_flex.normalized() if z_flex.length() > 0.0001 else side
	var hinge: Vector3 = u.cross(z_flex).normalized()
	var bu := Basis(hinge, u, z_flex)
	var bf := Basis(hinge, f, hinge.cross(f).normalized())
	skeleton.set_bone_pose_rotation(_b[1], (spine.basis.orthonormalized().inverse() * bu).get_rotation_quaternion())
	skeleton.set_bone_pose_rotation(_b[2], (bu.inverse() * bf).get_rotation_quaternion())
	if _b[3] >= 0:
		var hr: Quaternion = skeleton.get_bone_rest(_b[3]).basis.get_rotation_quaternion()
		skeleton.set_bone_pose_rotation(_b[3], hr * Quaternion(Vector3.RIGHT, WRIST_CUP))
	# --- Right arm: explicitly restored, hanging naturally with its tool (no equipment change).
	if _b[4] >= 0:
		skeleton.set_bone_pose_rotation(_b[4], skeleton.get_bone_rest(_b[4]).basis.get_rotation_quaternion())
	if _b[5] >= 0:
		var fr: Quaternion = skeleton.get_bone_rest(_b[5]).basis.get_rotation_quaternion()
		skeleton.set_bone_pose_rotation(_b[5], fr * Quaternion(Vector3.RIGHT, R_ELBOW_EASE))
	if _b[6] >= 0:
		skeleton.set_bone_pose_rotation(_b[6], skeleton.get_bone_rest(_b[6]).basis.get_rotation_quaternion())

## Debug/test helper: anatomical flexion (rad) of the solved left elbow; 0 = straight.
func left_elbow_flex(skeleton: Skeleton3D) -> float:
	if _b.size() < 7 or not is_instance_valid(skeleton):
		return 0.0
	var a: Transform3D = skeleton.get_bone_global_pose(_b[1])
	var b: Transform3D = skeleton.get_bone_global_pose(_b[2])
	return a.basis.y.normalized().angle_to(b.basis.y.normalized())

func _fit(skeleton: Skeleton3D) -> bool:
	_b = PackedInt32Array()
	for n in ["spine", "upperarm.L", "forearm.L", "hand.L", "upperarm.R", "forearm.R", "hand.R"]:
		_b.append(skeleton.find_bone(n))
	if _b[0] < 0 or _b[1] < 0 or _b[2] < 0:
		_skel_id = 0
		return false
	_l1 = maxf(skeleton.get_bone_rest(_b[2]).origin.length(), 0.05)
	var hand_len: float = skeleton.get_bone_rest(_b[3]).origin.length() if _b[3] >= 0 else 0.181
	_l2 = maxf(hand_len + PALM_REACH, 0.05)
	_skel_id = skeleton.get_instance_id()
	return true

func _calibrate(log_node: Node3D) -> void:
	var length: float = LOG_NATIVE_LENGTH
	var dia: float = LOG_NATIVE_DIAMETER
	var mesh_node: MeshInstance3D = log_node as MeshInstance3D
	if mesh_node == null:
		mesh_node = log_node.find_child("*", true, false) as MeshInstance3D
	if mesh_node != null and mesh_node.mesh != null:
		var box: AABB = mesh_node.mesh.get_aabb()
		if box.size.y > 0.01:
			length = box.size.y
			dia = maxf(box.size.x, box.size.z)
	_log_scale = minf(LOG_LENGTH / length, LOG_MAX_DIAMETER / maxf(dia, 0.01))
	_log_len = length * _log_scale
	_log_r = 0.5 * dia * _log_scale
	_log_id = log_node.get_instance_id()
