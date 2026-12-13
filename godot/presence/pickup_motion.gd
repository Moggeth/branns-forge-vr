extends RefCounted
## Brann's Forge: authored motion for reward objects and Brann's friendly glances.
## Pure, stateless and allocation-light. Local Y-up metres. No dependencies.

# Profile: [bounces, restitution, bounce height m, rock amp rad, rock cycles,
#           contact half-width m, glide m, yaw rad, bounce-phase fraction of u]
const PROFILES: Dictionary = {
	"ore": [2, 0.28, 0.035, 0.10, 2.0, 0.045, 0.012, 0.10, 0.42],
	"ingot": [3, 0.38, 0.030, 0.06, 3.5, 0.060, 0.020, 0.05, 0.50],
	"gem": [4, 0.50, 0.050, 0.08, 4.0, 0.020, 0.015, 0.45, 0.58],
	"wood": [2, 0.30, 0.025, 0.07, 2.5, 0.070, 0.030, 0.08, 0.40],
	"cloth": [1, 0.15, 0.012, 0.03, 1.5, 0.080, 0.040, 0.04, 0.35],
	"default": [3, 0.35, 0.030, 0.07, 3.0, 0.040, 0.015, 0.12, 0.48],
}
const ALIASES: Dictionary = {
	"stone": "ore", "rock": "ore", "coal": "ore", "nugget": "ore",
	"iron": "ingot", "steel": "ingot", "bronze": "ingot", "copper": "ingot",
	"metal": "ingot", "bar": "ingot", "coin": "ingot", "nail": "ingot",
	"crystal": "gem", "jewel": "gem", "shard": "gem", "glass": "gem",
	"plank": "wood", "log": "wood", "timber": "wood", "bark": "wood", "handle": "wood",
	"lumber":"wood","spore":"cloth","bloom":"cloth","tail":"cloth","bone":"ore","core":"gem","seed":"gem",
	"leather": "cloth", "hide": "cloth", "wool": "cloth", "fabric": "cloth", "rope": "cloth",
}
const FLIGHT_END_SCALE: float = 0.3
const GLANCE_DELAY: float = 0.3
const GLANCE_RISE: float = 0.28
const GLANCE_HOLD: float = 1.1
const GLANCE_FALL: float = 0.55
const RETURN_AT: float = 2.9
const RETURN_LEN: float = 0.9
const RETURN_PEAK: float = 0.4


static func _profile(id: String) -> Array:
	var key: String = id.to_lower().replace("-", "_").replace(" ", "_").replace("/", "_").replace(".", "_")
	for token: String in key.split("_", false):
		var t: String = token
		if not PROFILES.has(t) and not ALIASES.has(t) and t.ends_with("s"):
			t = t.substr(0, t.length() - 1)
		if PROFILES.has(t):
			return PROFILES[t]
		if ALIASES.has(t):
			return PROFILES[ALIASES[t]]
	return PROFILES["default"]


## Rest settle after first floor contact. u=0 contact, u=1 exactly IDENTITY (rest pose).
## Floor-pivoted rocking keeps the footprint above y=0; glide and yaw stop with the bounces.
static func settle(id: String, u: float) -> Transform3D:
	if u >= 1.0:
		return Transform3D.IDENTITY
	var w: float = maxf(u, 0.0)
	var p: Array = _profile(id)
	var n: int = p[0]
	var r: float = p[1]
	var h: float = p[2]
	var phase: float = p[8]
	var s: float = w / phase
	var y: float = 0.0
	if s < 1.0:
		var total: float = 0.0
		for k in n:
			total += pow(r, k)
		var acc: float = 0.0
		for k in n:
			var d: float = pow(r, k) / total
			if s < acc + d:
				var ls: float = (s - acc) / d
				y = h * pow(r, 2 * k) * 4.0 * ls * (1.0 - ls)
				break
			acc += d
	var gs: float = minf(s, 1.0)
	var ease_out: float = (1.0 - gs) * (1.0 - gs)
	var glide_x: float = -float(p[6]) * ease_out
	var yaw_a: float = float(p[7]) * ease_out
	# Rock about a slowly turning horizontal axis, pivoting on the low edge.
	var env: float = pow(1.0 - w, 3.0)
	var a: float = float(p[3]) * env * sin(TAU * float(p[4]) * w)
	var heading: float = 0.6 + 0.9 * w
	var axis: Vector3 = Vector3(cos(heading), 0.0, sin(heading))
	var lift_dir: Vector3 = Vector3.UP.cross(axis)
	var pivot: Vector3 = lift_dir * (-signf(a) * float(p[5]))
	var rock: Basis = Basis(axis, a)
	var yaw: Basis = Basis(Vector3.UP, yaw_a)
	var origin: Vector3 = yaw * (pivot - rock * pivot) + Vector3(glide_x, y, 0.0)
	return Transform3D(yaw * rock, origin)


## Collection flight offset relative to the engineering-lerped origin->hand point.
## Origin offset is zero at u=0 and u=1; peak |offset| <= ~0.11 m, upward lift <= ~0.09 m.
## Basis spins whole turns, tilts mid-flight and scales to FLIGHT_END_SCALE at u=1.
static func flight(id: String, u: float) -> Transform3D:
	if u <= 0.0:
		return Transform3D.IDENTITY
	var w: float = minf(u, 1.0)
	var p: Array = _profile(id)
	var arc: float = sin(PI * w)
	var lift: float = minf(0.06 + 0.5 * float(p[2]), 0.09) * arc * (1.0 - 0.35 * w)
	var swirl: float = 0.035 * sin(TAU * w) * arc
	var depth: float = 0.02 * sin(TAU * 1.5 * w) * arc
	var turns: float = 1.0 + roundf(float(p[7]) * 2.0)
	var spin: float = TAU * turns * smoothstep(0.0, 1.0, w)
	var tilt: float = 0.35 * arc * arc
	var pop: float = 1.0 + 0.12 * sin(PI * minf(w / 0.2, 1.0))
	var sc: float = lerpf(1.0, FLIGHT_END_SCALE, smoothstep(0.55, 1.0, w)) * pop
	if w >= 1.0:
		spin = 0.0
		sc = FLIGHT_END_SCALE
	var b: Basis = (Basis(Vector3.UP, spin) * Basis(Vector3.RIGHT, tilt)).scaled(Vector3(sc, sc, sc))
	return Transform3D(b, Vector3(swirl, lift, depth))


## Optional 0..1 sparkle/emission intensity to pair with flight(): trail mid-arc, glint at catch.
static func sparkle(u: float) -> float:
	var w: float = clampf(u, 0.0, 1.0)
	var catch_glint: float = smoothstep(0.82, 0.96, w) * (1.0 - smoothstep(0.96, 1.0, w))
	return clampf(0.55 * sin(PI * w) + catch_glint, 0.0, 1.0)


## Brann's attention weight 0..1 toward a player-held sample, t seconds since shown.
## Reaction delay, quick look, softened hold, return to the speaker, one brief re-check.
## Zero for t <= 0.3 and t >= 3.8.
static func glance(t: float) -> float:
	if t <= GLANCE_DELAY:
		return 0.0
	var x: float = t - GLANCE_DELAY
	var w: float = 0.0
	if x < GLANCE_RISE:
		w = smoothstep(0.0, GLANCE_RISE, x)
	elif x < GLANCE_RISE + GLANCE_HOLD:
		w = 1.0 - 0.06 * sin(PI * (x - GLANCE_RISE) / GLANCE_HOLD)
	elif x < GLANCE_RISE + GLANCE_HOLD + GLANCE_FALL:
		w = 1.0 - smoothstep(0.0, GLANCE_FALL, x - GLANCE_RISE - GLANCE_HOLD)
	var rt: float = t - RETURN_AT
	if rt > 0.0 and rt < RETURN_LEN:
		var bump: float = sin(PI * rt / RETURN_LEN)
		w = maxf(w, RETURN_PEAK * bump * bump)
	return w
