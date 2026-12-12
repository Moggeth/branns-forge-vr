shader_type spatial;
// Brann's Forge home sky: painterly wispy cloud layers drawn at the far plane.
// Lives behind ALL geometry (mountain ring, 70 m star shell, buildings) so it never
// cuts mountains or covers stars. Horizon fades to zero, so there is no visible boundary.
// Mobile-friendly: value-noise FBM, no textures, no screen reads.
render_mode unshaded, blend_mix, depth_draw_never, cull_disabled, fog_disabled, shadows_disabled, skip_vertex_transform;

uniform vec3 sun_dir = vec3(0.4, 0.35, 0.6);          // world dir TOWARD the sun
uniform vec4 lit_color : source_color = vec4(1.0, 0.95, 0.86, 1.0);
uniform vec4 shade_color : source_color = vec4(0.62, 0.72, 0.86, 1.0);
uniform vec4 rim_color : source_color = vec4(1.0, 0.72, 0.42, 1.0);
uniform float cover = 0.42;       // 0 clear .. 1 overcast
uniform float opacity = 0.85;     // global (lowered at night)
uniform float glow = 0.0;         // sunset rim strength
uniform float wind_speed = 0.006;
uniform int octaves = 4;

float hash(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float vnoise(vec2 p) {
	vec2 i = floor(p); vec2 f = fract(p); f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}
float fbm(vec2 p) {
	float v = 0.0; float a = 0.5;
	mat2 r = mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8));
	for (int i = 0; i < 6; i++) { if (i >= octaves) break; v += a * vnoise(p); p = r * p * 2.03 + 11.7; a *= 0.5; }
	return v;
}

varying vec3 dir;

void vertex() {
	dir = normalize(VERTEX);
	vec3 view_dir = (VIEW_MATRIX * vec4(dir, 0.0)).xyz;
	POSITION = PROJECTION_MATRIX * vec4(view_dir, 1.0);
	POSITION.z = POSITION.w * 0.000001; // reverse-Z far plane: behind every opaque/star
}

void fragment() {
	vec3 d = normalize(dir);
	float horizon = smoothstep(0.03, 0.32, d.y);            // soft, no hard boundary
	vec2 plane = d.xz / (d.y + 0.18);                         // curved cloud deck
	float t = TIME * wind_speed;
	vec2 wind = vec2(1.0, 0.35);
	// Mid layer: soft storybook cumulus clusters with painterly edges.
	vec2 pm = plane * 1.35 + wind * t * 6.0;
	float warp = fbm(pm * 0.7 + 3.1);
	float mid = fbm(pm + warp * 0.9);
	float mid_thr = mix(0.6, 0.34, cover);
	float mid_a = smoothstep(mid_thr, mid_thr + 0.16, mid);
	// High layer: long wispy cirrus brushed along the wind.
	vec2 ph = vec2(dot(plane, wind), dot(plane, vec2(-wind.y, wind.x)) * 4.2) * 0.9 + vec2(t * 9.0, 0.0);
	float hi = fbm(ph + fbm(ph * 0.5) * 1.4);
	float hi_a = smoothstep(0.52, 0.78, hi) * 0.55 * (1.0 - cover * 0.6);
	// Lighting: fake self-shadow by sampling density toward the sun.
	vec2 sun_plane = normalize(sun_dir.xz + vec2(1e-4));
	float dens2 = fbm(pm + warp * 0.9 + sun_plane * 0.18);
	float lit = clamp(0.55 + (mid - dens2) * 3.2, 0.0, 1.0);
	float sun_near = pow(max(dot(d, normalize(sun_dir)), 0.0), 6.0);
	vec3 col = mix(shade_color.rgb, lit_color.rgb, lit);
	float edge = 1.0 - smoothstep(0.0, 0.22, mid - mid_thr);
	col += rim_color.rgb * glow * (edge * 0.6 + sun_near * 0.5);
	col = mix(col, lit_color.rgb * 0.92 + rim_color.rgb * glow * 0.3, hi_a * (1.0 - mid_a));
	// Overcast underside darkening.
	col *= mix(1.0, 0.72, cover * mid_a);
	float a = max(mid_a * 0.92, hi_a);
	ALBEDO = col;
	ALPHA = clamp(a * horizon * opacity, 0.0, 1.0);
}
