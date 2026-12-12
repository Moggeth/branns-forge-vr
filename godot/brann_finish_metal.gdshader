// Brann Copperpot - copper/brass rims and emerald lens glass.
// The environment here is a flat colour ambient plus a blue procedural sky, which
// makes metals look like sky-blue/yellow plastic. This shader disables the global
// ambient/radiance and replaces it with a cheap painted "smithy" reflection
// (dark warm room, glowing forge, cool arched window), scaled by Fresnel/F0 and
// vertex AO. Direct game lights still give true GGX firelight highlights.
shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, ambient_light_disabled;

// 0 metal, 1 lens glass
uniform int mode = 0;
uniform sampler2D albedo_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform bool has_albedo_tex = false;
uniform vec4 albedo_color : source_color = vec4(0.5, 0.235, 0.08, 1.0);
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform bool has_normal_tex = false;
uniform float normal_strength = 1.0;
uniform float normal_y_sign = -1.0;
uniform float roughness_value = 0.45;
uniform float metal_amount = 1.0;      // <1 = dirt/patina diffuse share
uniform float saturation = 1.1;
uniform float value_scale = 1.0;
uniform vec3 grade_tint : source_color = vec3(1.0);
uniform float polish = 0.6;            // edge polish vs aged cavities
uniform float ao_strength = 1.0;

// painted environment (world space directions)
uniform vec3 forge_dir = vec3(-0.92, 0.05, -0.38);
uniform vec3 forge_color : source_color = vec3(1.0, 0.42, 0.12);
uniform float forge_energy = 1.6;
uniform vec3 window_dir = vec3(0.28, 0.89, 0.35);
uniform vec3 window_color : source_color = vec3(0.85, 0.93, 1.0);
uniform float window_energy = 1.45;
uniform vec3 room_top : source_color = vec3(0.18, 0.15, 0.13);
uniform vec3 room_floor : source_color = vec3(0.30, 0.16, 0.08);
uniform float env_strength = 1.12;

// glass
uniform vec3 depth_color : source_color = vec3(0.02, 0.32, 0.17);
uniform float depth_strength = 0.6;
uniform float glass_f0 = 0.05;

varying float v_ao;
varying float v_metal;
varying vec3 v_f0;

float lum(vec3 c) { return dot(c, vec3(0.2126, 0.7152, 0.0722)); }

vec3 smithy_env(vec3 r, float rough) {
	float spread = mix(18.0, 2.0, rough);
	vec3 e = mix(room_floor, room_top, smoothstep(-0.4, 0.5, r.y));
	float f = max(dot(r, normalize(forge_dir)), 0.0);
	e += forge_color * forge_energy * pow(f, spread * 1.6) ;
	float wv = max(dot(r, normalize(window_dir)), 0.0);
	float win = pow(wv, spread * 3.0);
	// arched mullion hint: two soft bars across the window lobe (sharp lenses only)
	vec3 wx = normalize(cross(normalize(window_dir), vec3(0.0, 1.0, 0.0)) + 1e-4);
	float bar = 1.0 - 0.6 * (1.0 - rough) * (1.0 - smoothstep(0.0, 0.035, abs(dot(r, wx))));
	e += window_color * window_energy * win * bar;
	return e;
}

void fragment() {
	vec4 a = has_albedo_tex ? texture(albedo_tex, UV) : vec4(1.0);
	vec3 c = a.rgb * albedo_color.rgb;
	c = max(mix(vec3(lum(c)), c, saturation), vec3(0.0)) * value_scale * grade_tint;
	float ao = mix(1.0, clamp(COLOR.r, 0.0, 1.0), ao_strength);
	v_ao = ao;

	vec3 N = normalize(NORMAL);
	vec3 dp1 = dFdx(VERTEX);
	vec3 dp2 = dFdy(VERTEX);
	vec2 du1 = dFdx(UV);
	vec2 du2 = dFdy(UV);
	vec3 T = cross(dp2, N) * du1.x + cross(N, dp1) * du2.x;
	vec3 B = cross(dp2, N) * du1.y + cross(N, dp1) * du2.y;
	float im = inversesqrt(max(max(dot(T, T), dot(B, B)), 1e-24));
	if (has_normal_tex) {
		// RGTC keeps two channels. Rebuild the forward component before
		// scaling relief, including when a lossless RGB texture is supplied.
		vec2 xy = texture(normal_tex, UV).rg * 2.0 - 1.0;
		vec3 nm = vec3(xy, sqrt(max(1.0 - dot(xy, xy), 0.01)));
		nm.xy *= normal_strength;
		vec3 n2 = T * im * nm.x + B * im * (nm.y * normal_y_sign) + N * max(nm.z, 0.05);
		N = dot(n2, n2) > 1e-6 ? normalize(n2) : N;
	}
	// geometric curvature: convex edges polished/bright, cavities aged/rough/dark
	float curv = clamp(length(fwidth(NORMAL)) * 2.0, 0.0, 1.0);
	float edge = mix(0.5, curv, polish);
	float aged = (1.0 - ao) * 0.8 + (1.0 - edge) * 0.35;

	float rough = roughness_value;
	float metal = metal_amount;
	vec3 f0c;
	if (mode == 1) {
		rough = 0.04;
		metal = 0.0;
		f0c = vec3(glass_f0);
	} else {
		rough = clamp(rough + aged * 0.14 - edge * 0.075, 0.28, 0.9);
		metal = clamp(metal - aged * 0.35, 0.0, 1.0);
		f0c = mix(vec3(0.04), c * mix(0.75, 1.15, edge), metal);
		c *= mix(1.0, 0.55, aged);
	}
	v_metal = metal;
	v_f0 = f0c;
	NORMAL = N;
	ROUGHNESS = rough;

	// painted image-based reflection (replaces disabled sky/ambient)
	vec3 V = normalize(-VERTEX);
	float ndv = clamp(dot(N, V), 0.0, 1.0);
	vec3 Rw = normalize((INV_VIEW_MATRIX * vec4(reflect(-V, N), 0.0)).xyz);
	vec3 Fe = f0c + (max(vec3(1.0 - rough), f0c) - f0c) * pow(1.0 - ndv, 5.0);
	vec3 refl = smithy_env(Rw, rough) * Fe * env_strength * ao;
	// ambient diffuse replacement for the non-metal share (patina, dirt, glass body)
	vec3 Nw = normalize((INV_VIEW_MATRIX * vec4(N, 0.0)).xyz);
	vec3 amb = mix(room_floor * 1.4, vec3(0.16, 0.18, 0.2), Nw.y * 0.5 + 0.5) * ao;
	vec3 body = c * amb * (1.0 - metal);
	if (mode == 1) {
		// inviting deep green depth: brighter toward the centre of the dome
		float inner = pow(ndv, 1.5);
		body = depth_color * depth_strength * (0.08 + 0.92 * inner) * ao * (vec3(1.0) - Fe);
		c = depth_color;
	}
	ALBEDO = clamp(c, vec3(0.0), vec3(1.0));
	EMISSION = refl + body;   // reflection/ambient replacement, not self-illumination
}

void light() {
	vec3 N = NORMAL;
	float ndl = dot(N, LIGHT);
	float nl = clamp(ndl, 0.0, 1.0);
	float ndv = clamp(dot(N, VIEW), 0.0, 1.0);
	float occ = mix(1.0, v_ao, 0.4);
	vec3 Li = LIGHT_COLOR * ATTENUATION * occ;

	// diffuse share for aged/dirty metal and glass body
	float w = clamp((ndl + 0.25) / 1.5625, 0.0, 1.0);
	if (mode == 1) {
		// light transmitted into the lens and scattered back up through the green
		float trans = clamp(-ndl * 0.5 + 0.5, 0.0, 1.0) * 0.35 + w * 0.65;
		DIFFUSE_LIGHT += Li / PI * trans * 0.13;
	} else {
		DIFFUSE_LIGHT += Li / PI * w * (1.0 - v_metal);
	}

	vec3 H = normalize(LIGHT + VIEW);
	float ndh = clamp(dot(N, H), 0.0, 1.0);
	float vh = clamp(dot(VIEW, H), 0.0, 1.0);
	float rr = max(ROUGHNESS * ROUGHNESS, 0.002);
	float a2 = rr * rr;
	float d = ndh * ndh * (a2 - 1.0) + 1.0;
	float D = a2 / (PI * d * d);
	float vis = 0.25 / max(mix(nl, 1.0, rr) * mix(ndv, 1.0, rr), 0.05);
	vec3 F = v_f0 + (1.0 - v_f0) * pow(1.0 - vh, 5.0);
	SPECULAR_LIGHT += Li * 0.48 * min(D * vis, 4.8) * F * nl * SPECULAR_AMOUNT;
}
