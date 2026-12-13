extends RefCounted
## Brann's Forge adventurer motion design.
## Body-local space: -Z forward, +X right, +Y up, metres, unscaled 1.61 m eye avatar.
## pose() is called once per frame and returns absolute local targets. Engineering
## owns IK, gaze tracking, leg contact and XR finger precedence; this file owns
## the character of the motion: weight, timing, overlap and grip shapes.
## All state is a fixed set of floats/vectors; phases are wrapped, springs are
## implicit (unconditionally stable) and every output is clamped.

const REST_HIPS: Vector3 = Vector3(0.0, 0.93, 0.0)
const REST_EYE: float = 1.61
const HIP_TO_EYE: float = 0.68
const MAX_HIP_RISE: float = 0.005
const MAX_BEND: float = 1.45
const GLOVE: float = 0.011

# Gloved phalanx lengths (m): index, middle, ring, pinky, thumb (metacarpal, proximal, distal).
const SEGMENTS: Array = [
	[0.046, 0.027, 0.022],
	[0.050, 0.031, 0.024],
	[0.047, 0.029, 0.023],
	[0.038, 0.022, 0.020],
	[0.040, 0.033, 0.028],
]
# Resting hand: a soft cascade, pinky most curled, index nearly straight.
const RELAXED: Array = [
	[0.10, 0.16, 0.08],
	[0.16, 0.22, 0.11],
	[0.22, 0.28, 0.14],
	[0.28, 0.34, 0.18],
	[0.16, 0.12, 0.10],
]
# Empty fist. Thumb folds over the middle phalanges rather than into the palm.
const FIST: Array = [
	[1.22, 1.38, 0.82],
	[1.30, 1.42, 0.86],
	[1.34, 1.42, 0.90],
	[1.38, 1.40, 0.92],
	[0.62, 0.70, 0.55],
]
const WRAP_CASCADE: Array = [0.96, 1.0, 1.05, 1.10]
const ROUND_SPREAD: Array = [0.97, 1.0, 0.93, 0.84]

# --- bounded animation state -------------------------------------------------
var _speed: float = 0.0
var _vel: Vector3 = Vector3.ZERO
var _accel: float = 0.0
var _lean: float = 0.0
var _lean_v: float = 0.0
var _roll: float = 0.0
var _roll_v: float = 0.0
var _dip: float = 0.0
var _dip_v: float = 0.0
var _crouch: float = 0.0
var _support: float = 0.0
var _breath: float = 0.0
var _idle: float = 0.0
var _exertion: float = 0.0
var _torso_yaw: float = 0.0
var _reach: Vector3 = Vector3(0.0, -0.55, -0.12)


func pose(dt: float, velocity: Vector3, eye_height: float, look_yaw: float, look_pitch: float, phase: float, support: float, reach: Vector3) -> Dictionary:
	var step: float = clampf(dt, 0.0, 0.1) if is_finite(dt) else 0.0
	var v: Vector3 = velocity if velocity.is_finite() else Vector3.ZERO
	var eye: float = eye_height if is_finite(eye_height) else REST_EYE
	var yaw_in: float = clampf(look_yaw, -PI, PI) if is_finite(look_yaw) else 0.0
	var pitch_in: float = clampf(look_pitch, -1.5, 1.5) if is_finite(look_pitch) else 0.0
	var ph: float = fmod(phase, TAU) if is_finite(phase) else 0.0
	var sup_in: float = clampf(support, -1.0, 1.0) if is_finite(support) else 0.0
	var reach_in: Vector3 = reach.limit_length(1.2) if reach.is_finite() else _reach

	# --- locomotion filters -------------------------------------------------
	var planar: Vector3 = Vector3(v.x, 0.0, v.z).limit_length(9.0)
	var prev_speed: float = _speed
	_speed = lerpf(_speed, planar.length(), _k(10.0, step))
	if step > 0.0:
		_accel = lerpf(_accel, clampf((_speed - prev_speed) / step, -6.0, 6.0), _k(8.0, step))
	_vel = _vel.lerp(planar, _k(8.0, step))
	_support = lerpf(_support, sup_in, _k(9.0, step))
	var gait: float = smoothstep(0.08, 0.6, _speed)
	var run: float = smoothstep(2.0, 4.5, _speed)
	var idle_w: float = 1.0 - gait
	var forward_speed: float = -_vel.z
	var lateral_speed: float = _vel.x

	# Exertion rises quickly, cools slowly; it drives breathing rate and depth.
	var exert_target: float = clampf(gait * 0.35 + run * 0.65, 0.0, 1.0)
	_exertion = lerpf(_exertion, exert_target, _k(0.5 if exert_target > _exertion else 0.12, step))
	_breath = fmod(_breath + TAU * lerpf(0.22, 0.48, _exertion) * step, TAU)
	_idle = fmod(_idle + TAU * step / 7.3, TAU)
	# Inhale is a touch quicker than exhale.
	var breath: float = 0.5 + 0.5 * sin(_breath + 0.35 * sin(_breath))
	var breath_depth: float = lerpf(1.0, 1.8, _exertion)

	# --- anticipation and follow-through springs ----------------------------
	# Lean leads into acceleration and overshoots back on a stop, then settles.
	var lean_target: float = clampf(0.022 * clampf(forward_speed, -1.5, 5.0) + 0.05 * run + 0.035 * clampf(_accel, -3.0, 3.0), -0.12, 0.22)
	var s: Vector2 = _spring(_lean, _lean_v, lean_target, 2.2, 0.55, step)
	_lean = clampf(s.x, -0.2, 0.3)
	_lean_v = clampf(s.y, -4.0, 4.0)
	var roll_target: float = clampf(0.03 * lateral_speed, -0.08, 0.08)
	s = _spring(_roll, _roll_v, roll_target, 2.0, 0.6, step)
	_roll = clampf(s.x, -0.12, 0.12)
	_roll_v = clampf(s.y, -3.0, 3.0)
	# A small sink on starts and stops: the knees take the load before the body moves.
	var dip_target: float = clampf(absf(_accel) * 0.006, 0.0, 0.018)
	s = _spring(_dip, _dip_v, dip_target, 3.0, 0.6, step)
	_dip = clampf(s.x, -0.01, 0.03)
	_dip_v = clampf(s.y, -1.0, 1.0)

	# --- crouch: hips sink and set back, spine folds in two stages ------------
	var crouch_target: float = clampf((REST_EYE - eye) / 0.80, 0.0, 1.0)
	_crouch = lerpf(_crouch, crouch_target, _k(14.0, step))
	var c: float = _crouch
	var crouch_lumbar: float = 0.40 * c + 0.12 * c * c
	var crouch_chest: float = 0.16 * c

	# --- reach: shoulders do the work first, then the spine helps ------------
	_reach = _reach.lerp(reach_in, _k(12.0, step))
	var reach_fwd: float = clampf((-_reach.z - 0.32) / 0.30, 0.0, 1.0)
	var reach_down: float = clampf((-_reach.y - 0.50) / 0.35, 0.0, 1.0)
	var reach_up: float = clampf((_reach.y - 0.15) / 0.40, 0.0, 1.0)
	var reach_side: float = clampf(_reach.x / 0.5, -1.0, 1.0)
	var reach_lean: float = 0.08 * reach_fwd + 0.30 * reach_down * reach_down - 0.05 * reach_up

	# Looking down borrows a little thoracic flexion; looking up a little extension.
	var look_lean: float = clampf(-pitch_in, 0.0, 1.2) * 0.20 - clampf(pitch_in, 0.0, 1.0) * 0.07

	var lumbar_pitch: float = crouch_lumbar + 0.55 * (_lean + reach_lean) + 0.3 * look_lean
	var chest_pitch: float = crouch_chest + 0.45 * (_lean + reach_lean) + 0.7 * look_lean - 0.014 * breath * breath_depth
	var spine_pitch: float = lumbar_pitch + chest_pitch

	# Torso yaw: the chest follows gaze with lag (head leads turns), counters the
	# stride, and turns toward a lateral reach.
	var yaw_follow: float = clampf(yaw_in, -1.2, 1.2) * 0.28 - 0.16 * reach_side * smoothstep(0.1, 0.5, absf(_reach.x))
	_torso_yaw = lerpf(_torso_yaw, yaw_follow, _k(5.0, step))
	var arm_phase: float = ph - 0.25
	var stride_yaw: float = cos(ph) * gait * lerpf(0.05, 0.09, run)
	var spine_yaw: float = _torso_yaw + stride_yaw
	# Roll: positive tips the chest toward +X.
	var spine_roll: float = _roll + _support * gait * 0.022 + _support * idle_w * 0.012 + 0.05 * reach_side * reach_down

	var lumbar: Basis = Basis.from_euler(Vector3(-lumbar_pitch, spine_yaw * 0.4, -spine_roll * 0.5))
	var chest: Basis = Basis.from_euler(Vector3(-chest_pitch, spine_yaw * 0.6, -spine_roll * 0.5))
	var torso: Basis = (lumbar * chest).orthonormalized()

	# Head: completes the look and stabilises against stride sway.
	var head_pitch: float = clampf(pitch_in + spine_pitch, -1.0, 1.25)
	var head_yaw: float = clampf(yaw_in - spine_yaw, -1.3, 1.3)
	var head_roll: float = -spine_roll * 0.8
	var head: Basis = Basis.from_euler(Vector3(head_pitch, head_yaw, -head_roll))

	# --- hips -----------------------------------------------------------------
	var tilt_drop: float = HIP_TO_EYE * (1.0 - cos(lumbar_pitch + chest_pitch * 0.6))
	var hip_drop: float = maxf(0.0, (REST_EYE - eye) - tilt_drop)
	var setback: float = minf(0.20, 0.55 * HIP_TO_EYE * sin(clampf(lumbar_pitch, 0.0, 1.2)) + 0.03 * c)
	# Vertical bob: lowest just after each contact, highest (but straight legs, <=5 mm) at mid stance.
	var c2: float = cos(2.0 * (ph - 0.35))
	var bob: float = gait * (-(0.010 + 0.022 * run) * (0.5 + 0.5 * c2) + 0.004 * (0.5 - 0.5 * c2))
	var idle_bob: float = idle_w * 0.002 * (breath - 0.5)
	var weight: float = _support * lerpf(0.02, lerpf(0.024, 0.012, run), gait) + idle_w * 0.008 * sin(_idle)
	var hips: Vector3 = REST_HIPS + Vector3(weight, bob + idle_bob - _dip - hip_drop, setback + 0.03 * reach_down)
	hips.y = clampf(hips.y, 0.25, REST_HIPS.y + MAX_HIP_RISE)

	# --- shoulders: protraction, elevation and asymmetric reach -------------
	var w_l: float = clampf(1.0 - 0.7 * reach_side, 0.3, 1.4)
	var w_r: float = clampf(1.0 + 0.7 * reach_side, 0.3, 1.4)
	var shrug: float = 0.028 * reach_up + 0.003 * breath * breath_depth + 0.003 * gait * sin(2.0 * arm_phase)
	var protract: float = 0.036 * reach_fwd + 0.014 * reach_down + 0.016 * c
	var spread: float = 0.010 * reach_up + 0.006 * reach_fwd
	var shoulder_l: Vector3 = Vector3(-spread * w_l, shrug * w_l, -protract * w_l)
	var shoulder_r: Vector3 = Vector3(spread * w_r, shrug * w_r, -protract * w_r)

	# --- elbow poles: out, down and back; open outward when reaching up ------
	var pole: Vector3 = Vector3(0.45, -0.80, 0.40)
	pole = pole.lerp(Vector3(0.85, -0.18, 0.25), reach_up)
	pole = pole.lerp(Vector3(0.60, -0.75, 0.10), reach_fwd * 0.6)
	pole.x += 0.15 * c
	pole = pole.normalized()
	var elbow_r: Vector3 = pole
	var elbow_l: Vector3 = Vector3(-pole.x, pole.y, pole.z)

	# --- desktop arm swing (walking / idling, no controllers) ----------------
	var amp: float = lerpf(0.035, 0.32, gait) + 0.25 * run
	var sway: float = 0.02 * idle_w * sin(_idle + 0.6)
	var carry: float = 0.06 * run + 0.04 * _lean
	var swing_lv: float = -cos(arm_phase) * amp + sway + carry
	var swing_rv: float = cos(arm_phase) * amp - sway * 0.7 + carry
	var abduct: float = 0.08 + 0.06 * run + 0.012 * breath + 0.06 * c
	var fore_l: float = clampf(0.22 + 0.32 * gait + 0.55 * run + maxf(0.0, -cos(arm_phase - 0.4)) * amp * 0.8, 0.05, 1.9)
	var fore_r: float = clampf(0.25 + 0.32 * gait + 0.55 * run + maxf(0.0, cos(arm_phase - 0.4)) * amp * 0.8, 0.05, 1.9)
	var swing_l: Basis = Basis(Vector3.BACK, -abduct) * Basis(Vector3.UP, -0.16) * Basis(Vector3.RIGHT, swing_lv)
	var swing_r: Basis = Basis(Vector3.BACK, abduct * 0.92) * Basis(Vector3.UP, 0.14) * Basis(Vector3.RIGHT, swing_rv)
	var lower_l: Basis = Basis(Vector3.UP, -0.10) * Basis(Vector3.RIGHT, fore_l)
	var lower_r: Basis = Basis(Vector3.UP, 0.10) * Basis(Vector3.RIGHT, fore_r)

	return {
		"hips": hips,
		"torso": torso,
		"head": head,
		"lumbar": lumbar,
		"chest": chest,
		"shoulder_l": shoulder_l,
		"shoulder_r": shoulder_r,
		"elbow_l": elbow_l,
		"elbow_r": elbow_r,
		"swing_l": swing_l,
		"swing_r": swing_r,
		"lower_l": lower_l,
		"lower_r": lower_r,
		"crouch": c,
		"gait": gait,
		"breath": breath,
	}


# --- grip -------------------------------------------------------------------
## finger: 0 index, 1 middle, 2 ring, 3 pinky, 4 thumb (hand_animation CHAINS order).
## segment: 0 proximal (thumb: metacarpal), 1 middle (thumb: proximal), 2 distal.
## Returns positive flexion radians; apply as rotation.x = -angle (existing convention).
static func curl(finger: int, segment: int, grip: float, trigger: float, shape: String, radius: float) -> float:
	if finger < 0 or finger > 4 or segment < 0 or segment > 2:
		return 0.0
	var g: float = clampf(grip, 0.0, 1.0) if is_finite(grip) else 0.0
	var t: float = clampf(trigger, 0.0, 1.0) if is_finite(trigger) else 0.0
	var r: float = radius if is_finite(radius) and radius > 0.0 else _default_radius(shape)
	r = clampf(r, 0.002, 0.25)
	var relaxed: float = _tab(RELAXED, finger, segment)
	if shape == "free" or not (shape in ["wrap", "round", "pinch", "carry", "broad"]):
		return _free(finger, segment, g, t, relaxed)
	var contact: float = 0.0
	match shape:
		"wrap":
			contact = _wrap(finger, segment, r)
		"round":
			contact = _round(finger, segment, r)
		"pinch":
			contact = _pinch(finger, segment, r)
		"carry":
			contact = _carry(finger, segment, r)
		"broad":
			contact = _broad(finger, segment, r)
	var e: float = g
	if finger == 0:
		e = g if shape == "carry" else maxf(g * 0.85, t)
		if shape == "pinch":
			e = maxf(g, t)
	elif finger == 4:
		e = maxf(g, t * 0.6)
		if shape == "pinch":
			e = maxf(g, t)
	elif shape == "pinch":
		e = maxf(g, t * 0.7)
	# Proximal joints lead, and the pinky side closes a beat before the index.
	var delay: float = 0.08 * float(segment) + (0.03 * float(3 - finger) if finger < 4 else 0.04)
	var es: float = clampf((e - delay) / (1.0 - delay), 0.0, 1.0)
	es = es * es * (3.0 - 2.0 * es)
	var pre: float = lerpf(relaxed, contact, 0.35) * 0.92
	var angle: float = lerpf(pre, contact, es)
	# Tactile squeeze once fully closed: middle and distal joints press in.
	if segment > 0 and e > 0.85:
		angle += (e - 0.85) / 0.15 * (0.035 if finger < 4 else 0.02)
	return clampf(angle, 0.0, MAX_BEND)


static func _free(finger: int, segment: int, g: float, t: float, relaxed: float) -> float:
	var e: float = g
	if finger == 0:
		e = clampf(t + g * 0.25, 0.0, 1.0)
	elif finger == 4:
		e = clampf(maxf(g * 0.9, t * 0.35), 0.0, 1.0)
	# Proximal joints answer first; fingertips follow through.
	var exponent: float = 0.8 + 0.3 * float(segment)
	var es: float = pow(e, exponent)
	es = es * es * (3.0 - 2.0 * es)
	return clampf(lerpf(relaxed, _tab(FIST, finger, segment), es), 0.0, MAX_BEND)


## Power cylinder grip. Each joint bend is the mean of the arc angles of the
## phalanges either side of it, wrapped on a circle of (radius + glove).
static func _wrap(finger: int, segment: int, r: float) -> float:
	var big_r: float = r + GLOVE
	var a0: float = _chord(_len(finger, 0), big_r)
	var a1: float = _chord(_len(finger, 1), big_r)
	var a2: float = _chord(_len(finger, 2), big_r)
	if finger == 4:
		match segment:
			0: return clampf(0.62 - r * 3.0, 0.25, 0.62)
			1: return clampf(0.5 * a1 + 0.10, 0.0, MAX_BEND)
			_: return clampf(0.5 * (a1 + a2) * 0.75, 0.0, 1.1)
	var cascade: float = float(WRAP_CASCADE[finger])
	var bend: float = 0.0
	match segment:
		0: bend = 0.5 * a0 + 0.12 + 0.03 * float(finger - 1)
		1: bend = 0.5 * (a0 + a1)
		_: bend = 0.5 * (a1 + a2) * 0.9
	return clampf(bend * cascade, 0.0, MAX_BEND)


## Spherical grip: fingers splay, outer fingers meet a smaller latitude circle
## and curl more, MCPs flex less because the palm cups.
static func _round(finger: int, segment: int, r: float) -> float:
	if finger == 4:
		var tr: float = r + GLOVE
		var t1: float = _chord(_len(4, 1), tr)
		var t2: float = _chord(_len(4, 2), tr)
		match segment:
			0: return clampf(0.72 - r * 1.5, 0.35, 0.72)
			1: return clampf(0.5 * t1, 0.0, 1.2)
			_: return clampf(0.35 * (t1 + t2), 0.0, 1.0)
	var big_r: float = (r + GLOVE) * float(ROUND_SPREAD[finger])
	var a0: float = _chord(_len(finger, 0), big_r)
	var a1: float = _chord(_len(finger, 1), big_r)
	var a2: float = _chord(_len(finger, 2), big_r)
	var bend: float = 0.0
	match segment:
		0: bend = 0.5 * a0 - 0.04 + 0.03 * float(finger)
		1: bend = 0.5 * (a0 + a1) * 0.95
		_: bend = 0.5 * (a1 + a2) * 0.85
	return clampf(bend, 0.0, MAX_BEND)


## Pad-to-pad precision pinch. radius = half the pinched thickness.
## Middle tucks in support, ring and pinky curl away with a lifted pinky.
static func _pinch(finger: int, segment: int, r: float) -> float:
	var o: float = clampf(r / 0.03, 0.0, 1.0)
	match finger:
		0: return lerpf(float([0.62, 0.80, 0.28][segment]), float([0.38, 0.48, 0.12][segment]), o)
		1: return lerpf(float([0.66, 0.92, 0.44][segment]), float([0.50, 0.70, 0.30][segment]), o)
		2: return float([0.78, 1.02, 0.52][segment])
		3: return float([0.70, 0.90, 0.44][segment])
		_: return lerpf(float([0.55, 0.30, 0.18][segment]), float([0.42, 0.18, 0.06][segment]), o)


## Hook grip for bails, straps and handles: flat MCPs, deep PIPs, thumb idle.
static func _carry(finger: int, segment: int, r: float) -> float:
	var o: float = clampf((r - 0.004) / 0.02, 0.0, 1.0)
	if finger == 4:
		return float([0.22, 0.20, 0.14][segment])
	match segment:
		0: return clampf(lerpf(0.42, 0.30, o) + float([-0.06, 0.0, 0.03, 0.07][finger]), 0.0, MAX_BEND)
		1: return clampf(lerpf(1.38, 1.12, o) * float([0.92, 1.0, 1.0, 0.97][finger]), 0.0, MAX_BEND)
		_: return clampf(lerpf(0.95, 0.70, o) * (0.9 if finger == 0 else 1.0), 0.0, MAX_BEND)


## Flat or boxy objects (planks, crates, books, trays). radius = half slab
## thickness: thin slabs lie on flat finger pads, thick ones hook the far edge.
static func _broad(finger: int, segment: int, r: float) -> float:
	var o: float = clampf(r / 0.06, 0.0, 1.0)
	if finger == 4:
		return float([0.30, lerpf(0.12, 0.28, o), 0.08][segment])
	var index_soft: float = 0.9 if finger == 0 else 1.0
	match segment:
		0: return lerpf(0.50, 0.22, o) + 0.02 * float(finger)
		1: return lerpf(0.38, 0.80, o) * index_soft
		_: return lerpf(0.18, 0.42, o) * index_soft


static func _default_radius(shape: String) -> float:
	match shape:
		"wrap": return 0.018
		"round": return 0.04
		"pinch": return 0.006
		"carry": return 0.012
		"broad": return 0.03
	return 0.02


static func _chord(length: float, big_r: float) -> float:
	return 2.0 * asin(clampf(length / (2.0 * maxf(big_r, 0.001)), 0.0, 1.0))


static func _len(finger: int, segment: int) -> float:
	var row: Array = SEGMENTS[finger]
	return float(row[segment])


static func _tab(table: Array, finger: int, segment: int) -> float:
	var row: Array = table[finger]
	return float(row[segment])


static func _k(rate: float, step: float) -> float:
	return 1.0 - exp(-rate * step)


## Implicit-Euler damped spring; stable for any step.
static func _spring(x: float, v: float, target: float, freq: float, damping: float, step: float) -> Vector2:
	if step <= 0.0:
		return Vector2(x, v)
	var w: float = TAU * freq
	var nv: float = (v + step * w * w * (target - x)) / (1.0 + 2.0 * damping * w * step + w * w * step * step)
	return Vector2(x + step * nv, nv)
