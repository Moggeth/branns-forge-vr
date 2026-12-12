shader_type spatial;
render_mode cull_disabled;

// Barn-swallow flock. Mesh UV.x = wing span (0 body .. 1 tip), UV.y = tail streamer flex.
// INSTANCE_CUSTOM: r = flap phase (0..1), g = flap amplitude, b = glide tuck, a = per-bird seed.
uniform float yard_time = 0.0;
varying float wing;

void vertex() {
	float s = UV.x;
	wing = s;
	float ph = INSTANCE_CUSTOM.r * TAU;
	float amp = INSTANCE_CUSTOM.g;
	float tuck = INSTANCE_CUSTOM.b;
	if (s > 0.0) {
		float side = VERTEX.x < 0.0 ? -1.0 : 1.0;
		// Shoulder stroke plus a lagging hand stroke beyond the wrist: an articulated, curling beat.
		float th = amp * 0.92 * sin(ph) + 0.09 * (1.0 - amp)
			+ amp * 0.62 * sin(ph - 1.15) * smoothstep(0.32, 1.0, s);
		vec2 p = vec2(abs(VERTEX.x) - 0.018, VERTEX.y);
		float c = cos(th);
		float sn = sin(th);
		vec2 r = vec2(p.x * c - p.y * sn, p.x * sn + p.y * c);
		VERTEX.x = side * (r.x + 0.018);
		VERTEX.y = r.y;
		vec2 n = vec2(NORMAL.x * side, NORMAL.y);
		n = vec2(n.x * c - n.y * sn, n.x * sn + n.y * c);
		NORMAL.x = side * n.x;
		NORMAL.y = n.y;
		// Gliding swallows sweep the hands back into a crescent; the upstroke folds slightly.
		float fold = tuck * 0.45 + amp * 0.3 * max(0.0, -cos(ph));
		VERTEX.z += fold * 0.07 * s * s;
		VERTEX.x -= side * fold * 0.045 * s * s;
	} else {
		VERTEX.y -= amp * 0.004 * sin(ph);
	}
	float tail = UV.y;
	VERTEX.x += tail * tail * 0.007 * sin(yard_time * 4.3 + INSTANCE_CUSTOM.a * 31.0);
}

void fragment() {
	vec3 col = COLOR.rgb;
	if (wing > 0.0 && !FRONT_FACING) {
		col = mix(col, vec3(0.50, 0.45, 0.41), 0.55);
	}
	ALBEDO = col;
	ROUGHNESS = 0.42;
	SPECULAR = 0.32;
	RIM = 0.3;
	RIM_TINT = 0.65;
}
