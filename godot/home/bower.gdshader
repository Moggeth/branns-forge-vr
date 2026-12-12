// Brann's Forge garden wind shader (Godot 4.7, Forward+/Mobile, VR-safe: vertex-only motion, no screen reads).
// Albedo = COLOR.rgb (vertex colour, AO already baked in). Wind weight = COLOR.a (0 = rigid, 1 = free tip).
// Assign to the *_Foliage, *_Bloom and TR_Leaf surfaces (see HANDOFF.md). Leave stone/bronze/glow/bark on imported materials.
shader_type spatial;
render_mode cull_disabled, depth_draw_opaque, diffuse_burley, specular_schlick_ggx;

uniform vec4 tint : source_color = vec4(1.0);
uniform float roughness_value : hint_range(0.0, 1.0) = 0.78;
uniform float specular_value : hint_range(0.0, 1.0) = 0.25;
uniform float sway_amplitude = 0.035;        // metres at COLOR.a == 1 (bed/verge ~0.035, tree ~0.09)
uniform float sway_speed = 1.1;
uniform float flutter_amplitude = 0.012;     // small fast leaf/petal flutter
uniform float flutter_speed = 5.0;
uniform vec2 wind_direction = vec2(0.7, 0.35);
uniform float gust_scale = 0.18;             // spatial frequency of gusts (1/m)
uniform float backlight_strength : hint_range(0.0, 1.0) = 0.35; // warm translucency for leaves/petals

varying float v_weight;

void vertex() {
	float w = COLOR.a;
	v_weight = w;
	vec3 wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	vec2 wd = normalize(wind_direction);
	float phase = dot(wp.xz, wd) * gust_scale * 6.2831;
	float gust = 0.6 + 0.4 * sin(TIME * sway_speed * 0.37 + phase * 0.5);
	float main_sway = sin(TIME * sway_speed + phase) * gust + 0.35 * gust;
	float flutter = sin(TIME * flutter_speed + wp.x * 7.3 + wp.z * 5.1 + wp.y * 3.7);
	vec3 offset_ws = vec3(wd.x, 0.0, wd.y) * main_sway * sway_amplitude * w * w;
	offset_ws += vec3(0.4, 1.0, -0.3) * flutter * flutter_amplitude * w;
	offset_ws.y -= abs(main_sway) * sway_amplitude * 0.25 * w * w; // tips dip as they bend
	// world->local offset (handles rotated/scaled instances)
	VERTEX += (inverse(mat3(MODEL_MATRIX)) * offset_ws);
}

void fragment() {
	ALBEDO = COLOR.rgb * tint.rgb;
	ROUGHNESS = roughness_value;
	SPECULAR = specular_value;
	METALLIC = 0.0;
	BACKLIGHT = ALBEDO * vec3(1.0, 0.8, 0.55) * backlight_strength * (0.4 + 0.6 * v_weight);
}
