shader_type spatial;
// Molten under-floor for the Ember Foundry (31x31 box at y=-0.7).
// World-space, texture-free, ~7 value-noise taps per pixel; mobile/VR friendly.
render_mode cull_back, diffuse_lambert, specular_schlick_ggx;

uniform vec3 crust_color : source_color = vec3(0.075, 0.055, 0.05);
uniform vec3 crust_warm : source_color = vec3(0.32, 0.10, 0.035);
uniform vec3 hot_color : source_color = vec3(1.0, 0.36, 0.06);
uniform vec3 core_color : source_color = vec3(1.0, 0.82, 0.42);
uniform float glow = 3.0;
uniform float flow_speed = 0.03;
uniform float scale = 0.26;

varying vec3 wpos;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

float hash(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	float a = hash(i);
	float b = hash(i + vec2(1.0, 0.0));
	float c = hash(i + vec2(0.0, 1.0));
	float d = hash(i + vec2(1.0, 1.0));
	return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

void fragment() {
	vec2 p = wpos.xz * scale;
	float t = TIME * flow_speed;
	// Slow meandering advection field: detail drifts along the channels.
	vec2 w = vec2(vnoise(p * 0.55 + vec2(t * 0.7, -t * 0.4)),
			vnoise(p * 0.55 + vec2(5.2 - t * 0.5, 1.3 + t * 0.6)));
	vec2 q = p + (w - 0.5) * 1.7 + vec2(t, t * 0.45);
	float n1 = vnoise(q);
	float n2 = vnoise(q * 2.07 + vec2(3.1 - t * 1.6, 1.7));
	float n3 = vnoise(q * 4.3 + vec2(7.7, t * 2.3));
	float f = n1 * 0.6 + n2 * 0.28 + n3 * 0.12;
	float ridge = 1.0 - abs(f * 2.0 - 1.0);
	// Ragged channel edge: high-frequency term bites into the crust boundary.
	float edge = ridge + (n3 - 0.5) * 0.14;
	float channel = smoothstep(0.74, 0.92, edge);
	float core = smoothstep(0.9, 1.0, edge);
	// Cooling crust plates with thin glowing seams near the channels.
	float c2 = vnoise(wpos.xz * 1.25 + w * 2.0 - vec2(t * 0.6));
	float seam = 1.0 - smoothstep(0.025, 0.075, abs(c2 - 0.5));
	float margin = smoothstep(0.5, 0.74, edge) * (1.0 - channel);
	seam *= margin;
	float pulse = 0.86 + 0.14 * sin(TIME * 1.2 + f * 11.0 + wpos.x * 0.15);
	float heat = clamp(channel + seam * 0.6, 0.0, 1.0);
	vec3 molten = mix(hot_color, core_color, core * (0.5 + n2 * 0.5));
	vec3 crust = crust_color * (0.65 + 0.7 * n3) + crust_warm * margin * 0.35;
	ALBEDO = mix(crust, molten * 0.35, heat);
	ROUGHNESS = mix(0.93, 0.32, heat);
	METALLIC = 0.0;
	SPECULAR = 0.35;
	EMISSION = molten * heat * glow * pulse + crust_warm * margin * 0.5;
}
