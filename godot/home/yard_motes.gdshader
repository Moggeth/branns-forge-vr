shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled;

// Camera-facing glowing flecks: forge dust (firefly = 0) or portal-garden fireflies (firefly = 1).
// Instance transforms must be translation-only. INSTANCE_CUSTOM: r = seed, g = brightness, b = size.
uniform float yard_time = 0.0;
uniform vec3 tint : source_color = vec3(1.0, 0.72, 0.36);
uniform float strength = 1.0;
uniform float firefly = 0.0;
uniform vec3 wind = vec3(0.94, 0.0, 0.34);
uniform float size = 0.016;
varying float glow;

void vertex() {
	float s = INSTANCE_CUSTOM.r;
	float t = yard_time;
	vec3 d;
	float b;
	if (firefly > 0.5) {
		d = vec3(sin(t * 0.37 + s * 31.0) * 0.7 + sin(t * 0.93 + s * 7.0) * 0.22,
			sin(t * 0.52 + s * 13.0) * 0.35 + sin(t * 1.7 + s * 3.0) * 0.08,
			cos(t * 0.31 + s * 19.0) * 0.7 + cos(t * 1.1 + s * 5.0) * 0.2);
		d += wind * sin(t * 0.4 + s * 9.0) * 0.25;
		float blink = pow(max(0.0, sin(t * (0.7 + s * 0.6) + s * 40.0)), 5.0);
		b = 0.12 + 0.88 * blink;
	} else {
		d = vec3(sin(t * 0.13 + s * 40.0) * 0.10 + sin(t * 0.41 + s * 9.0) * 0.03,
			sin(t * 0.09 + s * 17.0) * 0.14,
			cos(t * 0.11 + s * 23.0) * 0.10);
		d += wind * sin(t * 0.21 + s * 5.0) * 0.06;
		b = 0.55 + 0.45 * sin(t * (1.3 + s * 2.0) + s * 60.0);
	}
	glow = b * INSTANCE_CUSTOM.g * strength;
	vec3 right = INV_VIEW_MATRIX[0].xyz;
	vec3 up = INV_VIEW_MATRIX[1].xyz;
	float sz = size * INSTANCE_CUSTOM.b * mix(0.7, 1.0, b);
	vec3 world_off = d + (right * VERTEX.x + up * VERTEX.y) * sz;
	VERTEX = transpose(mat3(MODEL_MATRIX)) * world_off;
}

void fragment() {
	vec2 q = UV * 2.0 - 1.0;
	float r2 = dot(q, q);
	float core = exp(-r2 * 10.0);
	float halo = exp(-r2 * 3.0) * mix(0.12, 0.42, firefly);
	ALBEDO = mix(tint, tint * vec3(1.0, 0.82, 0.6), clamp(r2, 0.0, 1.0));
	ALPHA = clamp((core + halo) * glow, 0.0, 1.0);
}
