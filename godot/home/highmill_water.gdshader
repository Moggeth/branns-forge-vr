// Brann's Forge high mill water: flowing sheets (mode 0), catch pool (mode 1), splash crowns (mode 2).
// UV.y runs along the flow on sheets; pool UV = local metres / 4 (Blender XY). No textures needed.
shader_type spatial;
render_mode blend_mix, cull_disabled, depth_draw_never, specular_schlick_ggx;

uniform int mode = 0;
uniform vec4 deep_color : source_color = vec4(0.09, 0.33, 0.40, 1.0);
uniform vec4 shallow_color : source_color = vec4(0.26, 0.62, 0.66, 1.0);
uniform vec4 foam_color : source_color = vec4(0.80, 0.88, 0.88, 1.0);
uniform float flow_speed = 1.6;
uniform float alpha = 0.82;
uniform float glint = 0.18;          // emissive lift so water stays lively in shade (kept low: no false white)
uniform float splash_pulse = 0.0;    // driven by highmill.gd
uniform vec2 ripple_a = vec2(1.175, 0.39);  // waterfall impact (pool UV)
uniform vec2 ripple_b = vec2(0.0, 0.45);    // wheel tail impact (pool UV)

varying float v_h;

float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float vnoise(vec2 p) {
	vec2 i = floor(p); vec2 f = fract(p); f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}

void vertex() {
	v_h = UV.y;
	if (mode == 2) {
		float w = sin(TIME * 9.0 + VERTEX.x * 4.0 + VERTEX.z * 3.0);
		VERTEX.y += (0.06 + 0.05 * splash_pulse) * w * UV.y;
		VERTEX.xz += NORMAL.xz * 0.04 * w;
	} else if (mode == 0) {
		VERTEX += NORMAL * 0.025 * sin(TIME * 6.0 + UV.y * 14.0 + UV.x * 5.0);
	}
}

void fragment() {
	float t = TIME * flow_speed;
	vec3 col; float a = alpha; float foam = 0.0;
	if (mode == 0) {
		float streak = vnoise(vec2(UV.x * 9.0, UV.y * 2.5 - t * 1.4));
		float fine = vnoise(vec2(UV.x * 23.0, UV.y * 7.0 - t * 2.3));
		foam = smoothstep(0.55, 0.85, streak * 0.6 + fine * 0.5);
		float edge = smoothstep(0.0, 0.12, UV.x) * smoothstep(1.0, 0.88, UV.x);
		col = mix(deep_color.rgb, shallow_color.rgb, streak);
		a = alpha * mix(0.55, 1.0, edge) * mix(0.85, 1.0, foam);
	} else if (mode == 1) {
		float da = distance(UV, ripple_a) * 4.0;
		float db = distance(UV, ripple_b) * 4.0;
		float ra = sin(da * 9.0 - TIME * 5.0) * exp(-da * 0.9);
		float rb = sin(db * 10.0 - TIME * 5.5) * exp(-db * 1.1);
		float n = vnoise(UV * 18.0 + vec2(TIME * 0.15, -TIME * 0.1));
		foam = smoothstep(0.35, 0.9, max(ra, rb) * 0.7 + n * 0.35) * 0.8;
		foam += smoothstep(0.8, 0.0, min(da, db)) * (0.5 + 0.3 * splash_pulse);
		col = mix(deep_color.rgb, shallow_color.rgb, n * 0.5 + 0.2);
		NORMAL = normalize(NORMAL + vec3(ra + rb, 0.0, ra - rb) * 0.06);
		a = alpha * 0.9;
	} else {
		float n = vnoise(vec2(UV.x * 7.0, UV.y * 4.0 - TIME * 3.0));
		foam = smoothstep(0.25, 0.75, n);
		col = shallow_color.rgb;
		a = alpha * (1.0 - smoothstep(0.55, 1.0, v_h)) * mix(0.45, 0.95, foam) * (0.8 + 0.2 * splash_pulse);
	}
	foam = clamp(foam, 0.0, 1.0);
	ALBEDO = mix(col, foam_color.rgb, foam);
	EMISSION = ALBEDO * glint;
	ROUGHNESS = mix(0.08, 0.5, foam);
	SPECULAR = 0.35;
	METALLIC = 0.0;
	ALPHA = clamp(a, 0.0, 1.0);
}
