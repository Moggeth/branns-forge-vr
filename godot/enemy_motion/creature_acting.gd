extends RefCounted

## Additive acting layers. Pure functions of their inputs; nothing is stored.


static func _bone_add(entry: Dictionary, bone: String, rot: Vector3) -> void:
	var index: int = int(entry.bones.get(bone, -1))
	if index < 0:
		return
	var skeleton: Skeleton3D = entry.skeleton
	if skeleton == null:
		return
	skeleton.set_bone_pose_rotation(index, skeleton.get_bone_pose_rotation(index) * Quaternion.from_euler(rot))


## Pose-hold-release envelope inside a repeating period: eased rise, held pose,
## release with a small overshoot past rest, settle. Returns roughly -0.15..1.
static func _beat(t: float, period: float, rise: float, hold: float, fall: float) -> float:
	var u: float = fposmod(t, period)
	if u < rise:
		var a: float = u / rise
		return a * a * (3.0 - 2.0 * a)
	u -= rise
	if u < hold:
		return 1.0 + 0.03 * sin(u * 5.0)
	u -= hold
	if u < fall:
		var b: float = u / fall
		return cos(b * PI * 0.5) * (1.0 - b) - 0.15 * sin(b * PI) * b
	u -= fall
	return -0.15 * exp(-u * 4.0) * cos(u * 6.0) * 0.4


## Alternates +1/-1 per cycle so held looks change side without randomness drift.
static func _side(t: float, period: float, salt: int) -> float:
	var n: int = int(floor(t / period)) + salt
	return 1.0 if ((n * 7 + 3) % 5) < 3 else -1.0


static func _combat(phase: String, progress: float) -> float:
	if phase == "windup":
		return smoothstep(0.0, 0.3, progress)
	if phase == "strike":
		return 1.0
	if phase == "recovery":
		return 1.0 - smoothstep(0.45, 1.0, progress)
	return 0.0


static func guardian(entry: Dictionary, t: float, gait: float, moving: bool, phase: String, progress: float) -> void:
	if entry.get("skeleton") == null:
		return
	var variant: String = str(entry.guardian.get("variant", "mossward")) if entry.has("guardian") else "mossward"
	var actor: Node3D = entry.get("actor")
	var offset: float = float((actor.get_instance_id() if actor != null else 0) % 997) * 0.53
	var tt: float = t + offset
	var cyc: float = gait * TAU
	var c: float = _combat(phase, progress)
	var calm: float = 1.0 - c
	# Fade the additive idle and walk layers with the sampled base clips.
	var walk: float = float(entry.get("walk_weight", float(moving))) * calm
	var idle: float = calm - walk
	var head: Vector3 = Vector3.ZERO
	var jaw: float = 0.0
	var torso: Vector3 = Vector3.ZERO
	if variant == "prismwatch":
		# Birdlike: snap to a held tilt, freeze, snap elsewhere. Head leads, torso barely follows.
		var snap: float = _beat(tt, 2.6, 0.09, 1.3, 0.14)
		var side: float = _side(tt, 2.6, 1)
		var cock: float = _beat(tt + 1.1, 5.2, 0.12, 1.8, 0.25)
		head += Vector3(-0.08 * cock, 0.32 * side * snap, 0.26 * side * cock) * idle
		var bob: float = pow(absf(sin(cyc)), 3.0)
		head += Vector3(0.1 * bob - 0.05, 0.05 * sin(cyc * 0.5), 0.0) * walk
		jaw += 0.06 * maxf(0.0, _beat(tt + 0.4, 3.9, 0.05, 0.12, 0.08)) * calm
		torso += Vector3(0.0, 0.05 * side * snap, 0.0) * idle
	elif variant == "cinderkeep":
		# Heavy sentry: long slow breath, a reluctant settling sag, grudging head turn and a held glare.
		var breath: float = _beat(tt, 4.8, 1.7, 0.6, 2.2)
		var scan: float = _beat(tt + 2.0, 9.0, 1.4, 2.6, 1.9)
		var side2: float = _side(tt + 2.0, 9.0, 4)
		head += Vector3(0.06 - 0.05 * breath, 0.36 * side2 * scan, -0.04 * side2 * scan) * idle
		torso += Vector3(-0.035 * breath, 0.07 * side2 * scan, 0.0) * idle
		jaw += (0.03 + 0.05 * breath) * idle
		var stomp: float = pow(maxf(0.0, cos(cyc * 2.0)), 6.0)
		head += Vector3(0.1 * stomp + 0.04, 0.0, 0.03 * sin(cyc)) * walk
		jaw += 0.07 * stomp * walk
	else:
		# Woodland scout: sniffs, listens with a long sideways hold, quick glance back over the shoulder.
		var listen: float = _beat(tt, 6.0, 0.45, 1.9, 0.7)
		var side3: float = _side(tt, 6.0, 2)
		var sniff: float = maxf(0.0, _beat(tt + 3.4, 6.0, 0.18, 0.25, 0.2))
		var glance: float = maxf(0.0, _beat(tt + 1.7, 11.0, 0.16, 0.5, 0.45))
		head += Vector3(-0.12 * sniff + 0.04 * listen, 0.22 * side3 * listen - 0.5 * side3 * glance, 0.2 * side3 * listen) * idle
		jaw += (0.05 * sniff + 0.02 * sin(tt * 9.0) * sniff) * idle
		torso += Vector3(0.0, -0.08 * side3 * glance, 0.025 * side3 * listen) * idle
		var peek: float = sin(cyc + 0.6)
		head += Vector3(-0.03, 0.12 * peek, -0.04 * peek) * walk
	# Combat face: drop and lock on in windup, bite open at the strike, overshoot then settle.
	if c > 0.0:
		var p: float = clampf(progress, 0.0, 1.0)
		var pitch: float = 0.0
		var bite: float = 0.0
		var heavy: float = 1.5 if variant == "cinderkeep" else (0.8 if variant == "prismwatch" else 1.0)
		if phase == "windup":
			var w: float = smoothstep(0.0, 0.8, p)
			pitch = 0.16 * w
			bite = -0.04 * w + 0.03 * sin(p * 30.0) * w * (1.0 if variant == "cinderkeep" else 0.3)
		elif phase == "strike":
			var s: float = sin(minf(p * 1.4, 1.0) * PI * 0.5)
			pitch = lerpf(0.16, -0.14, s)
			bite = 0.28 * s * heavy
		else:
			var r: float = p
			pitch = -0.14 * (1.0 - r) + 0.07 * sin(r * PI) * (1.0 - r)
			bite = 0.28 * heavy * pow(1.0 - r, 2.0) - 0.04 * sin(r * PI * 2.0) * (1.0 - r)
		var tilt: float = 0.12 if variant == "prismwatch" else 0.04
		head += Vector3(pitch, 0.0, tilt * sin(p * PI)) * c
		jaw += bite * c
		torso += Vector3(0.3 * pitch, 0.0, 0.0) * c * 0.35
	_bone_add(entry, "Torso", torso * 0.8)
	_bone_add(entry, "Head", head)
	_bone_add(entry, "Jaw", Vector3(jaw, 0.0, 0.0))


static func _act(action: float, a: float, b: float) -> float:
	return smoothstep(a, b, action)


static func ent(rig: Node3D, t: float, awake: float, hostile: float, calm: float, move: float, step_phase: float, action: float, arms: Array, forearms: Array, face: Node3D) -> void:
	if arms.size() < 2 or forearms.size() < 2:
		return
	var aw: float = clampf(awake, 0.0, 1.0)
	var still: float = (1.0 - clampf(move, 0.0, 1.0)) * aw
	# Slow search: face turns, holds a long look, drifts back; one hand reaches toward the look.
	var look: float = _beat(t, 7.5, 1.6, 2.4, 2.1)
	var side: float = _side(t, 7.5, 3)
	var face_y: float = 0.22 * side * look * still * (1.0 - 0.5 * hostile)
	# Impatient fingers: staggered twitching flicks, sharper when hostile.
	var tap: float = maxf(0.0, _beat(t + 0.7, 1.9 - 0.7 * hostile, 0.08, 0.1, 0.18))
	var tap2: float = maxf(0.0, _beat(t + 1.25, 2.3 - 0.8 * hostile, 0.07, 0.12, 0.2))
	var impatience: float = aw * (0.35 + 0.65 * hostile) * (1.0 - 0.6 * calm)
	var sw: float = 0.0
	var wind: float = 0.0
	var follow: float = 0.0
	if action >= 0.0:
		wind = _act(action, 0.0, 0.6) * (1.0 - _act(action, 0.65, 0.7))
		sw = _act(action, 0.65, 0.725)
		var settle: float = _act(action, 0.8, 1.0)
		follow = sin(clampf((action - 0.725) / 0.275, 0.0, 1.0) * PI) * (1.0 - settle * 0.5)
		sw *= 1.0 - settle
		var hang: float = sin(_act(action, 0.0, 0.65) * PI * 0.5)
		face_y = lerpf(face_y, -0.12 * hang + 0.18 * sw - 0.08 * follow, 0.85)
	var aim: float = 1.0 - clampf(absf(sw) + wind, 0.0, 1.0)
	for i in 2:
		var s: float = -1.0 if i == 0 else 1.0
		var reach: float = maxf(0.0, s * side) * look * still * 0.35
		var raise: float = 0.18 * reach + 0.08 * (tap if i == 1 else tap2) * impatience
		var fwd: float = 0.3 * reach
		var bend: float = -0.22 * reach + 0.22 * (tap2 if i == 1 else tap) * impatience
		if action >= 0.0:
			if i == 1:
				# Striking branch: coil back and high, hold, whip across the front, overshoot, droop back.
				raise += 0.55 * wind - 0.35 * sw - 0.12 * follow
				fwd += -0.75 * wind + 1.5 * sw + 0.25 * follow
				bend += 0.6 * wind - 0.75 * sw + 0.2 * follow
			else:
				# Off branch braces low and forward as the counterweight, lagging the strike.
				raise += -0.15 * wind + 0.12 * follow
				fwd += 0.3 * wind - 0.35 * sw
				bend += 0.25 * wind - 0.15 * follow
		fwd *= aim * 0.4 + 0.6
		var arm: Node3D = arms[i]
		var fa: Node3D = forearms[i]
		arm.basis = arm.basis * Basis.from_euler(Vector3(0.0, -s * fwd, raise))
		fa.basis = fa.basis * Basis.from_euler(Vector3(0.0, -s * 0.3 * reach, bend))
	if face != null:
		face.rotation.y += face_y
