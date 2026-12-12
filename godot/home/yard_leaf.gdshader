shader_type spatial;
render_mode cull_disabled;

// Wind-blown autumn leaves. UV.x = distance from midrib (0..1), UV.y = base->tip.
// INSTANCE_CUSTOM: r = colour seed, g = flutter seed, a = resting on ground (0/1).
uniform float yard_time = 0.0;
varying vec3 leaf_col;

vec3 palette(float k) {
	vec3 gold = vec3(0.93, 0.63, 0.13);
	vec3 amber = vec3(0.86, 0.38, 0.07);
	vec3 russet = vec3(0.60, 0.16, 0.06);
	vec3 sage = vec3(0.56, 0.60, 0.15);
	if (k < 0.45) return mix(gold, amber, k / 0.45);
	if (k < 0.78) return mix(amber, russet, (k - 0.45) / 0.33);
	return mix(gold, sage, (k - 0.78) / 0.22);
}

void vertex() {
	float rest = INSTANCE_CUSTOM.a;
	float fl = (1.0 - rest) * sin(yard_time * 9.0 + INSTANCE_CUSTOM.g * 40.0 + UV.y * 3.0);
	VERTEX.y += fl * (0.006 * UV.x + 0.004 * UV.y * UV.y);
	leaf_col = palette(INSTANCE_CUSTOM.r);
}

void fragment() {
	float midrib = 1.0 - smoothstep(0.0, 0.08, UV.x);
	float veins = smoothstep(0.82, 0.98, sin((UV.y * 8.0 - UV.x * 2.6) * 3.14159)) * (1.0 - UV.x);
	float edge = smoothstep(0.62, 1.0, UV.x);
	float speck = fract(sin(dot(floor(UV * vec2(13.0, 21.0)), vec2(12.9898, 78.233))) * 43758.5453);
	vec3 col = leaf_col * (0.86 + 0.18 * speck);
	col = mix(col, col * vec3(0.95, 0.62, 0.42), edge * 0.7);
	col = mix(col, col * 1.18 + vec3(0.04, 0.03, 0.0), midrib * 0.55);
	col *= 1.0 - veins * 0.22;
	if (!FRONT_FACING) col *= vec3(0.86, 0.82, 0.68);
	ALBEDO = col;
	ROUGHNESS = 0.7;
	SPECULAR = 0.22;
	BACKLIGHT = col * 0.45;
}
