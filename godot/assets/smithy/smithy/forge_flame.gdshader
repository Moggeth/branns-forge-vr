// Brann's Forge – furnace flame (Mobile / VR safe). Applied by forge_fire.gd to M_Fire_Luminous surfaces.
// Object space: Furnace_Fire origin sits on the coal bed, +Y up, back heat sheet at z ~ -0.175.
shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;

uniform float flame_height = 0.42;
uniform float sway = 0.035;          // metres of lateral heat wobble at the tips
uniform float intensity = 1.0;       // driven by script flicker (0.7..1.2)
uniform vec3 core_col : source_color = vec3(1.0, 0.78, 0.38);
uniform vec3 mid_col  : source_color = vec3(1.0, 0.42, 0.08);
uniform vec3 tip_col  : source_color = vec3(0.55, 0.08, 0.01);

varying float v_h;
varying float v_sheet;
varying vec3 v_obj;

float wob(vec3 p, float t) {
	return sin(p.x * 17.0 + t * 5.3) * 0.5 + sin(p.z * 23.0 - t * 7.1 + p.y * 9.0) * 0.3 + sin(p.y * 31.0 - t * 11.0) * 0.2;
}

void vertex() {
	vec3 p = VERTEX;
	float t = TIME;
	v_sheet = step(p.z, -0.14);
	float h = clamp(p.y / flame_height, 0.0, 1.0);
	// heat rises: wobble grows with height, phase scrolls upward
	float k = h * h * sway * (1.0 - v_sheet * 0.85);
	p.x += wob(p, t) * k;
	p.z += wob(p.zyx + 3.1, t * 0.8) * k * 0.6;
	// breathing licks: tips stretch / pull back unevenly per column
	p.y *= 1.0 + (1.0 - v_sheet) * h * 0.18 * sin(t * 4.3 + p.x * 29.0 + sin(t * 1.7 + p.z * 13.0));
	VERTEX = p;
	v_obj = p;
	v_h = clamp(p.y / (flame_height * 1.15), 0.0, 1.0);
}

void fragment() {
	float t = TIME;
	float h = v_h;
	// graded molten colour: hot core -> orange -> ember red
	vec3 col = mix(core_col, mid_col, smoothstep(0.0, 0.45, h));
	col = mix(col, tip_col, smoothstep(0.4, 1.0, h));
	// rising flicker bands break the faceted cones up
	float band = 0.75 + 0.25 * sin(v_obj.y * 38.0 - t * 9.0 + sin(v_obj.x * 21.0 + t * 2.3) * 2.0);
	// soft silhouettes: fade by view angle and towards tips
	float facing = abs(dot(normalize(NORMAL), normalize(VIEW)));
	float a = smoothstep(0.05, 0.6, facing) * (1.0 - smoothstep(0.55, 1.0, h));
	// back sheet: slow molten crawl, dimmer
	float molten = 0.55 + 0.45 * sin(v_obj.x * 14.0 + t * 0.9 + sin(v_obj.y * 11.0 - t * 1.3) * 1.5);
	float sheet = mix(1.0, 0.35 * molten, v_sheet);
	a = mix(a * band, (1.0 - h * 0.7) * 0.9, v_sheet) * sheet;
	ALBEDO = col * a * intensity * 0.9; // additive, stays below clip
}
