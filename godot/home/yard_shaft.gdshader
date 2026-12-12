shader_type spatial;
render_mode unshaded, blend_add, cull_front, depth_draw_never, shadows_disabled;

// Analytic light-shaft volume. Each instance is a unit box; local +Y points toward the sun.
// The back faces are drawn and the eye ray is clipped to the box, so the shaft has real
// thickness from every angle (works with the camera inside it). INSTANCE_CUSTOM: r = seed, g = strength.
uniform float yard_time = 0.0;
uniform vec3 tint : source_color = vec3(1.0, 0.68, 0.34);
uniform float density = 0.42;
varying vec3 obj_pos;
varying vec3 obj_cam;
varying vec2 inst;

void vertex() {
	obj_pos = VERTEX;
	obj_cam = (inverse(MODEL_MATRIX) * vec4(CAMERA_POSITION_WORLD, 1.0)).xyz;
	inst = INSTANCE_CUSTOM.rg;
}

float shaft_density(vec3 p, float seed) {
	float across = 1.0 - smoothstep(0.06, 0.5, abs(p.x));
	float deep = 1.0 - smoothstep(0.1, 0.5, abs(p.z));
	float top = 1.0 - smoothstep(0.34, 0.5, p.y);
	float bottom = smoothstep(-0.5, 0.08, p.y);
	// Striations from light sliced by roof boards, slowly stirred by drifting dust.
	float slats = 0.6 + 0.4 * sin(p.x * 21.0 + seed * 11.0 + sin(p.z * 7.0 + seed) * 1.3);
	float drift = 0.78 + 0.22 * sin(p.y * 9.0 + yard_time * 0.35 + seed * 5.0) * sin(p.x * 6.0 - yard_time * 0.21 + p.z * 4.0);
	return across * deep * top * bottom * slats * drift;
}

void fragment() {
	vec3 o = obj_cam;
	vec3 d = normalize(obj_pos - obj_cam);
	vec3 inv = 1.0 / d;
	vec3 t0 = (vec3(-0.5) - o) * inv;
	vec3 t1 = (vec3(0.5) - o) * inv;
	vec3 tmn = min(t0, t1);
	vec3 tmx = max(t0, t1);
	float tn = max(max(max(tmn.x, tmn.y), tmn.z), 0.0);
	float tf = min(min(tmx.x, tmx.y), tmx.z);
	float seg = max(tf - tn, 0.0);
	float acc = 0.0;
	for (int i = 0; i < 5; i++) {
		vec3 p = o + d * mix(tn, tf, (float(i) + 0.5) / 5.0);
		acc += shaft_density(p, inst.x);
	}
	acc *= 0.2;
	vec3 wd = mat3(MODEL_MATRIX) * d;
	float world_len = length(wd) * seg;
	vec3 axis = normalize(MODEL_MATRIX[1].xyz);
	float toward = max(dot(normalize(wd), axis), 0.0);
	float phase = 0.6 + 1.1 * toward * toward * toward;
	float a = 1.0 - exp(-acc * world_len * density * phase * inst.y);
	ALBEDO = tint;
	ALPHA = clamp(a, 0.0, 0.5);
}
