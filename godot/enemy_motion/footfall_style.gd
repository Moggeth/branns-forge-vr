extends RefCounted
## Character-specific visible footwork for Adventure enemies.
## swing() returns Vector4(forward fraction, arc height m, outward local X m, pitch rad).
## Positive pitch rotates +Z toes downward around local X. Pure, allocation-free, no RNG.

static func swing(kind: String, u: float, side: float, span: float, lift: float) -> Vector4:
	if u <= 0.0:
		return Vector4.ZERO
	if u >= 1.0:
		return Vector4(1.0, 0.0, 0.0, 0.0)
	# e shifts travel early (+) or late (-), a snaps the start (+) or eases it (-).
	# g lift scale, c height lead, pw arc exponent, o0/o1 outward base and per metre,
	# peel toe-down at lift-off, toe toe-up before strike, sole toe length, asym limp bias.
	var e: float = 0.0
	var a: float = 0.0
	var g: float = 1.0
	var c: float = 0.2
	var pw: float = 1.4
	var o0: float = 0.02
	var o1: float = 0.03
	var peel: float = 0.12
	var toe: float = 0.12
	var sole: float = 0.2
	var asym: float = 0.0
	match kind:
		"boss":
			# Warden plants with authority, a held beat then a committed heavy reach.
			e = -0.25; a = 0.1; g = 1.0; c = 0.15; pw = 1.4
			o0 = 0.03; o1 = 0.04; peel = 0.1; toe = 0.14; sole = 0.63; asym = 0.12
		"golem":
			# Stone slab foot lifts flat and early, swings wide from the hip, lands flat.
			e = -0.35; a = 0.0; g = 0.8; c = 0.3; pw = 1.2
			o0 = 0.06; o1 = 0.05; peel = 0.04; toe = 0.06; sole = 0.41; asym = 0.08
		"rat":
			# Quick darting paw, travel leads, crisp peel and a tidy tuck.
			e = 0.3; a = 0.2; g = 0.9; c = 0.25; pw = 1.6
			o0 = 0.0; o1 = 0.01; peel = 0.25; toe = 0.18; sole = 0.06; asym = 0.05
		"skeleton":
			# Brittle high-step prance with a snap off the ground and a hitch on one leg.
			e = 0.1; a = 0.35; g = 1.15; c = 0.35; pw = 1.3
			o0 = -0.01; o1 = -0.02; peel = 0.3; toe = 0.22; sole = 0.14; asym = 0.18
		"ent":
			# Rooted foot tears free slowly, arcs outward like a root and settles softly.
			e = -0.2; a = -0.2; g = 0.7; c = -0.1; pw = 1.3
			o0 = 0.05; o1 = 0.03; peel = 0.12; toe = 0.1; sole = 0.3; asym = 0.1
		_:
			pass
	var sgn: float = signf(side) if side != 0.0 else 1.0
	var k: float = 1.0 + asym * sgn
	var stride: float = maxf(span, 0.0)
	var w: float = u * (1.0 - u)
	# Monotonic time warp, derivative stays positive for the authored ranges.
	var t: float = clampf(u + e * w + a * w * (1.0 - 2.0 * u), 0.0, 1.0)
	# Quintic smootherstep gives zero velocity and acceleration at both ends.
	var fwd: float = t * t * t * (t * (t * 6.0 - 15.0) + 10.0)
	# Height leads travel so the sole clears before it moves, cushioned at both ends.
	var th: float = clampf(u + c * w, 0.0, 1.0)
	var s: float = maxf(sin(PI * th), 0.0)
	var amp: float = maxf(lift, 0.0) * g * k * clampf(0.6 + stride * 0.8, 0.6, 1.2)
	var h: float = amp * pow(s, pw)
	var su: float = sin(PI * u)
	var out: float = sgn * (o0 + o1 * minf(stride, 1.0)) * su * su * (1.0 + 0.5 * asym * sgn)
	# Peel early, toe up late. Clamp so neither toe nor heel can dip below 60 percent of arc.
	var pm: float = clampf(stride / 0.35, 0.3, 1.0)
	var p: float = su * (peel * (1.0 - u) * (1.0 - u) * 4.0 - toe * u * u * 4.0) * pm
	var lim: float = asin(clampf(0.6 * h / sole, 0.0, 1.0))
	p = clampf(p, -lim, lim)
	return Vector4(fwd, h, out, p)
