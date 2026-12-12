extends RefCounted

const BODY_REST: Vector3 = Vector3(0.0, 1.05, 0.0)
const HEAD_REST: Vector3 = Vector3(0.0, 1.81, 0.07)
const ARM_L_REST: Vector3 = Vector3(0.70, 1.62, 0.0)
const ARM_R_REST: Vector3 = Vector3(-0.70, 1.62, 0.0)
const LEG_L_REST: Vector3 = Vector3(0.31, 0.95, -0.02)
const LEG_R_REST: Vector3 = Vector3(-0.31, 0.95, -0.02)
const HEEL_Z: float = -0.21
const TOE_Z: float = 0.61
const SOLE_Y: float = -0.95
# Offset between the solver target and the lowest rendered knuckle, in metres.
const GROUND_CAL: float = -0.027
const ELBOW_OFS: Vector3 = Vector3(0.10, -0.52, 0.10)
const FIST_TIP: Vector3 = Vector3(0.0, -0.833, 0.18)
const FIST_X: float = 0.8
const FIST_Z: float = 1.0


static func _deficit(body_pos: Vector3, body_b: Basis, rest: Vector3, lift: float, tgt: Vector3) -> float:
	var sh: Vector3 = body_pos + body_b * (rest - BODY_REST) + Vector3(0.0, lift, 0.0)
	var d: Vector3 = tgt - sh
	var reach: float = ELBOW_OFS.length() + FIST_TIP.length() - 0.03
	var over: float = d.length() - reach
	if over <= 0.0 or d.y > -0.1:
		return 0.0
	return over * d.length() / -d.y


static func _arm(j: Dictionary, key: String, ekey: String, pos: Vector3, fk_arm: Basis, fk_elb: Basis, tgt: Vector3, s: float, w: float) -> void:
	var arm_b: Basis = fk_arm
	var elb_b: Basis = fk_elb
	if w > 0.0005:
		var u: Vector3 = Vector3(s * ELBOW_OFS.x, ELBOW_OFS.y, ELBOW_OFS.z)
		var f: Vector3 = FIST_TIP
		var dw: Vector3 = tgt - pos
		var dist: float = clampf(dw.length(), 0.5, u.length() + f.length() - 0.01)
		var ca: float = u.y * f.y + u.z * f.z
		var cb: float = u.z * f.y - u.y * f.z
		var r: float = sqrt(ca * ca + cb * cb)
		var phi: float = atan2(cb, ca)
		var k: float = (dist * dist - u.length_squared() - f.length_squared()) / (2.0 * r)
		var th: float = phi - acos(clampf(k, -1.0, 1.0))
		var eb: Basis = Basis(Vector3(1.0, 0.0, 0.0), th)
		var v: Vector3 = u + eb * f
		var cur: Vector3 = (fk_arm * v).normalized()
		var q: Quaternion = Quaternion(cur, dw.normalized())
		var ik_arm: Basis = Basis(q) * fk_arm
		var cw: float = clampf(w, 0.0, 1.0)
		arm_b = fk_arm.slerp(ik_arm.orthonormalized(), cw)
		elb_b = fk_elb.slerp(eb, cw)
	_apply(j, key, pos, arm_b)
	if j.has(ekey):
		var n: Node3D = j[ekey] as Node3D
		if n != null:
			n.basis = elb_b


static func _ease(x: float) -> float:
	var c: float = clampf(x, 0.0, 1.0)
	return c * c * (3.0 - 2.0 * c)


static func _back(x: float, over: float) -> float:
	var c: float = clampf(x, 0.0, 1.0) - 1.0
	return 1.0 + (over + 1.0) * c * c * c + over * c * c


static func _apply(j: Dictionary, key: String, pos: Vector3, b: Basis) -> void:
	if j.has(key):
		var n: Node3D = j[key] as Node3D
		if n != null:
			n.transform = Transform3D(b, pos)


static func _leg_height(e: Vector3) -> float:
	var b: Basis = Basis.from_euler(e)
	var heel: Vector3 = b * Vector3(0.0, SOLE_Y, HEEL_Z)
	var toe: Vector3 = b * Vector3(0.0, SOLE_Y, TOE_Z)
	var heel_out: Vector3 = b * Vector3(0.14, SOLE_Y, 0.2)
	var toe_in: Vector3 = b * Vector3(-0.14, SOLE_Y, 0.2)
	var low: float = minf(minf(heel.y, toe.y), minf(heel_out.y, toe_in.y))
	return -low


static func pose(j: Dictionary, t: float, gait: float, move: float, action: float, hit: float, accent: float) -> void:
	var mv: float = clampf(move, 0.0, 1.0)
	var hv: float = clampf(hit, 0.0, 1.0)
	var ex: float = clampf(accent, 0.0, 1.0)
	var p: float = gait * TAU
	var breath: float = sin(t * 1.3)
	var simmer: float = sin(t * 17.0) * 0.004 + sin(t * 23.0 + 1.1) * 0.003
	var calm: float = 1.0 - mv
	var gather: float = 0.0
	var slam: float = 0.0
	var crunch: float = 0.0
	var rel: float = 1.0
	var ov: float = 0.0
	var plant: float = 0.0
	var wik_l: float = 0.0
	var wik_r: float = 0.0
	var lunge: float = 0.0
	if action >= 0.0:
		var a: float = clampf(action, 0.0, 1.0)
		lunge = _ease((a - 0.6) / 0.125)
		if a > 0.65:
			var e: float = clampf((a - 0.65) / 0.075, 0.0, 1.0)
			wik_l = e * e
			wik_r = e * e
			plant = e * e
		if a > 0.725:
			ov = sin(clampf((a - 0.725) / 0.05, 0.0, 1.0) * PI)
			wik_l = 1.0 - _ease((a - 0.8) / 0.14)
			wik_r = 1.0 - _ease((a - 0.83) / 0.15)
			plant = 1.0 - _ease((a - 0.79) / 0.05)
		gather = _ease(a / 0.65)
		if a > 0.65:
			var s: float = (a - 0.65) / 0.15
			slam = _back(clampf(s / 0.5, 0.0, 1.0), 0.6)
			slam = slam * slam if s < 0.5 else slam
		if a > 0.725:
			var since: float = (a - 0.725) * 1.3
			crunch = exp(-since * 9.0) * sin(since * 70.0)
		if a > 0.8:
			rel = 1.0 - _ease((a - 0.8) / 0.2)
	var act_w: float = rel if action >= 0.0 else 0.0
	var g: float = gather * act_w
	var sl: float = slam * act_w
	var rel_lag: float = rel
	if action > 0.8:
		rel_lag = 1.0 - _ease((action - 0.84) / 0.16)
	var arm_w: float = gather * (rel_lag if action >= 0.0 else 0.0)
	var arm_sl: float = slam * (rel_lag if action >= 0.0 else 0.0)
	var walk_w: float = mv * (1.0 - clampf(g * 2.0, 0.0, 1.0))
	var swing_l: float = -sin(p) * 0.36 * walk_w
	var swing_r: float = sin(p) * 0.36 * walk_w
	var lift_l: float = maxf(0.0, cos(p)) * 0.11 * walk_w
	var lift_r: float = maxf(0.0, -cos(p)) * 0.11 * walk_w
	var spread: float = 0.04 + g * 0.12 + sl * 0.04
	var lg: float = lunge * act_w
	var leg_l_e: Vector3 = Vector3(swing_l + lift_l * 0.6 - 0.3 * lg, 0.0, spread + lift_r * 0.08)
	var leg_r_e: Vector3 = Vector3(swing_r + lift_r * 0.6 + 0.24 * lg, 0.0, -spread - lift_l * 0.08)
	var leg_l_y: float = _leg_height(leg_l_e) + lift_l
	var leg_r_y: float = _leg_height(leg_r_e) + lift_r
	var weight: float = sin(p) * walk_w
	var hip_x: float = weight * 0.05
	var drop: float = (0.95 - minf(_leg_height(leg_l_e), _leg_height(leg_r_e)))
	var bob: float = -absf(sin(p)) * 0.035 * walk_w
	var heave: float = breath * 0.012 * (0.6 + calm * 0.4) + ex * sin(t * 4.2) * 0.01
	var crouch: float = -g * 0.09 + sl * 0.03 - absf(crunch) * 0.04 - hv * 0.03
	var body_pos: Vector3 = BODY_REST + Vector3(hip_x + simmer, bob + heave + crouch - drop - 0.05 * ov, -g * 0.08 + sl * 0.22 + 0.06 * ov - hv * 0.06)
	var pitch: float = mv * 0.1 - g * 0.32 + sl * 0.78 + sl * 0.45 + ov * 0.12 + crunch * 0.06 - hv * 0.34 + breath * 0.012
	var roll: float = -weight * 0.07 + sin(t * 0.7) * 0.012 * calm + hv * sin(t * 31.0) * 0.05
	var yaw: float = weight * 0.08 + sin(t * 0.29) * 0.06 * calm * (1.0 - g)
	var body_b: Basis = Basis.from_euler(Vector3(pitch, yaw, roll))
	var arm_lift: float = arm_w * 0.05 + breath * 0.008
	var tgt_l: Vector3 = Vector3(FIST_X, GROUND_CAL, FIST_Z)
	var tgt_r: Vector3 = Vector3(-FIST_X, GROUND_CAL, FIST_Z)
	if plant > 0.0:
		var sink: float = maxf(_deficit(body_pos, body_b, ARM_L_REST, arm_lift, tgt_l), _deficit(body_pos, body_b, ARM_R_REST, arm_lift, tgt_r))
		body_pos.y -= minf(sink, 0.18) * plant
	_apply(j, "body", body_pos, body_b)
	_apply(j, "leg_l", LEG_L_REST + Vector3(hip_x * 0.5, leg_l_y - 0.95, 0.0), Basis.from_euler(leg_l_e))
	_apply(j, "leg_r", LEG_R_REST + Vector3(hip_x * 0.5, leg_r_y - 0.95, 0.0), Basis.from_euler(leg_r_e))
	var look_free: float = (1.0 - g) * (1.0 - hv)
	var look_yaw: float = (sin(t * 0.37) * 0.45 + sin(t * 0.11 + 2.0) * 0.25) * look_free * (0.5 + calm * 0.5)
	var look_pitch: float = sin(t * 0.23 + 0.7) * 0.08 * look_free - g * 0.25 + sl * 0.2 - hv * 0.3
	var head_lag: float = 1.0 - _ease((action - 0.88) / 0.12) if action > 0.8 else 1.0
	look_pitch += crunch * 0.12 * head_lag
	var head_pos: Vector3 = body_pos + body_b * (HEAD_REST - BODY_REST)
	var head_b: Basis = body_b * Basis.from_euler(Vector3(look_pitch - pitch * 0.35, look_yaw - yaw * 0.6, -roll * 0.5 + hv * 0.15))
	_apply(j, "head", head_pos, head_b)
	var arm_swing: float = sin(p) * 0.26 * walk_w
	var raise: float = -2.55 * arm_w * (1.0 - arm_sl) + (-0.85) * arm_sl
	var arm_idle: float = breath * 0.03 + 0.08 * calm
	var flail: float = hv * 0.6
	var arm_l_e: Vector3 = Vector3(raise + arm_swing * (1.0 - arm_w) + arm_idle - flail, -arm_w * 0.25 + arm_sl * 0.2, 0.12 + arm_w * 0.22 - arm_sl * 0.12 + flail * 0.5 + absf(crunch) * 0.1)
	var arm_r_e: Vector3 = Vector3(raise - arm_swing * (1.0 - arm_w) + arm_idle * 0.8 - flail * 0.8, arm_w * 0.25 - arm_sl * 0.2, -0.12 - arm_w * 0.22 + arm_sl * 0.12 - flail * 0.4 - absf(crunch) * 0.1)
	var arm_l_pos: Vector3 = body_pos + body_b * (ARM_L_REST - BODY_REST) + Vector3(0.0, arm_lift, 0.0)
	var arm_r_pos: Vector3 = body_pos + body_b * (ARM_R_REST - BODY_REST) + Vector3(0.0, arm_lift, 0.0)
	var bend: float = -0.25 - 0.7 * arm_w * (1.0 - arm_sl) - 0.1 * arm_sl + absf(crunch) * 0.15 - absf(arm_swing) * 0.4 - hv * 0.5
	var el_l: Basis = Basis.from_euler(Vector3(bend + breath * 0.02, 0.0, -0.05))
	var el_r: Basis = Basis.from_euler(Vector3(bend - breath * 0.02, 0.0, 0.05))
	_arm(j, "arm_l", "elbow_l", arm_l_pos, body_b * Basis.from_euler(arm_l_e), el_l, tgt_l, 1.0, wik_l)
	_arm(j, "arm_r", "elbow_r", arm_r_pos, body_b * Basis.from_euler(arm_r_e), el_r, tgt_r, -1.0, wik_r)
