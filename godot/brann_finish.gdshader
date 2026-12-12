// Brann Copperpot - organic finish (skin, hair, cloth, leather, eyes, mouth).
// Godot 4.x Mobile/Forward+ compatible, single pass, custom light().
// Normal mapping uses a screen-derivative cotangent frame, so skinned/morphed
// meshes exported WITHOUT tangents still shade correctly.
// COLOR.r = linear baked vertex AO (white = 1.0 = no change; absent COLOR reads white).
shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back;

// 0 skin, 1 hair/strands, 2 cloth, 3 leather, 4 eye, 5 wet (lips/teeth/mouth)
uniform int mode = 0;
uniform bool portrait_uv = false;

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform bool has_albedo_tex = false;
uniform vec4 albedo_color : source_color = vec4(1.0);
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform bool has_normal_tex = false;
uniform float normal_strength = 1.0;
uniform float normal_y_sign = -1.0; // OpenGL (Y+) maps vs Godot top-left UV origin
uniform sampler2D roughness_tex : filter_linear_mipmap, repeat_enable;
uniform bool has_roughness_tex = false;
uniform vec4 roughness_channel = vec4(0.0, 1.0, 0.0, 0.0);
uniform float roughness_value = 1.0;
uniform float roughness_scale = 1.0;
uniform float roughness_bias = 0.0;

// --- painterly colour grade (applied to albedo, so light colour stays honest)
uniform float saturation = 1.15;
uniform float value_scale = 0.92;
uniform vec3 grade_tint : source_color = vec3(1.0);
uniform float cavity_darken = 0.35;   // fine colour detail: darken albedo cavities
uniform float ao_strength = 1.0;
uniform float ao_direct = 0.58;       // how much vertex AO occludes direct light

// --- stylized diffuse
uniform float wrap = 0.45;                         // energy-normalized wrap
uniform vec3 scatter_color : source_color = vec3(1.0, 0.42, 0.28); // terminator / shadow-edge tint
uniform float scatter_strength = 0.6;
uniform float shadow_softness = 0.5;               // warm coloured shadow penumbra (skin)
uniform vec3 rim_color : source_color = vec3(1.0, 0.58, 0.34);
uniform float rim_strength = 0.35;
uniform float rim_power = 3.0;

// --- specular
uniform float spec_strength = 0.5;
uniform float f0 = 0.028;
uniform float eye_roughness = 0.06;

// --- hair (Kajiya-Kay, dual lobe)
uniform int strand_axis = 1;          // 0 = along U, 1 = along V
uniform float shift_primary = -0.08;
uniform float shift_secondary = 0.12;
uniform float hair_exp_primary = 96.0;
uniform float hair_exp_secondary = 18.0;
uniform vec3 hair_secondary_tint : source_color = vec3(1.0, 0.45, 0.22);

varying vec3 v_strand;
varying float v_ao;

float lum(vec3 c) { return dot(c, vec3(0.2126, 0.7152, 0.0722)); }

void fragment() {
	vec4 a = has_albedo_tex ? texture(albedo_tex, UV) : vec4(1.0);
	// The jaw/neck join lands at V=.765 to .806 in the exported
	// portrait, above the painted fade. Blend the sides into the
	// mean linear albedo sampled along the matching body UV edge.
	if (portrait_uv) {
		float neck = smoothstep(.665, .762, UV.y) * smoothstep(.09, .19, abs(UV.x - .5));
		a.rgb = mix(a.rgb, vec3(.239, .079, .039), neck);
	}
	vec3 c = a.rgb * albedo_color.rgb;
	float l = lum(c);
	// cavity: darker-than-local texels pushed down and warmed (pores, weave, grain)
	float cav = clamp(1.0 - l / max(lum(albedo_color.rgb) * 0.75 + 0.02, 0.02), 0.0, 1.0);
	c *= mix(1.0, 1.0 - 0.5 * cav, cavity_darken);
	c = max(mix(vec3(lum(c)), c, saturation), vec3(0.0)) * value_scale * grade_tint;

	float ao = mix(1.0, clamp(COLOR.r, 0.0, 1.0), ao_strength);
	v_ao = ao;
	// tint occluded crevices toward deep saturated shadow (painting look), no change when ao == 1
	c *= mix(vec3(1.0), vec3(0.78, 0.6, 0.55), (1.0 - ao) * 0.6);
	ALBEDO = clamp(c, vec3(0.0), vec3(1.0));
	AO = ao;
	AO_LIGHT_AFFECT = ao_direct;

	float r = has_roughness_tex ? dot(texture(roughness_tex, UV), roughness_channel) : roughness_value;
	r = r * roughness_scale + roughness_bias;
	if (mode == 4) r = eye_roughness;
	ROUGHNESS = clamp(r, 0.035, 1.0);

	// cotangent frame from derivatives (no TANGENT attribute required)
	vec3 N = normalize(NORMAL);
	vec3 dp1 = dFdx(VERTEX);
	vec3 dp2 = dFdy(VERTEX);
	vec2 du1 = dFdx(UV);
	vec2 du2 = dFdy(UV);
	vec3 dp2p = cross(dp2, N);
	vec3 dp1p = cross(N, dp1);
	vec3 T = dp2p * du1.x + dp1p * du2.x;
	vec3 B = dp2p * du1.y + dp1p * du2.y;
	float im = inversesqrt(max(max(dot(T, T), dot(B, B)), 1e-24));
	T *= im;
	B *= im;
	if (has_normal_tex) {
		// RGTC keeps two channels. Rebuild the forward component before
		// scaling relief, including when a lossless RGB texture is supplied.
		vec2 xy = texture(normal_tex, UV).rg * 2.0 - 1.0;
		vec3 nm = vec3(xy, sqrt(max(1.0 - dot(xy, xy), 0.01)));
		nm.xy *= normal_strength;
		vec3 n2 = T * nm.x + B * (nm.y * normal_y_sign) + N * max(nm.z, 0.05);
		float ok = step(1e-6, dot(n2, n2));
		N = normalize(mix(N, n2, ok));
	}
	NORMAL = N;
	vec3 s = (strand_axis == 0) ? T : B;
	s = s - N * dot(s, N);
	v_strand = dot(s, s) > 1e-8 ? normalize(s) : normalize(cross(N, vec3(1.0, 0.0, 0.0)) + 1e-4);
}

void light() {
	vec3 N = NORMAL;
	float ndl = dot(N, LIGHT);
	float ndv = clamp(dot(N, VIEW), 0.0, 1.0);
	float sh = ATTENUATION;
	float occ = mix(1.0, v_ao, ao_direct);
	vec3 Li = LIGHT_COLOR / PI;

	// energy-normalized wrap, slight painterly ramp
	float w = clamp((ndl + wrap) / ((1.0 + wrap) * (1.0 + wrap)), 0.0, 1.0);
	w = w * w * (3.0 - 2.0 * w) * 0.35 + w * 0.65;
	// coloured shadow: penumbra keeps red (skin) instead of grey
	vec3 shc = (mode == 0 || mode == 5) ? mix(vec3(sh), sqrt(vec3(sh)) * vec3(1.0, 0.72, 0.6) + vec3(sh) * vec3(0.0, 0.28, 0.4), shadow_softness) : vec3(sh);
	// terminator scatter band: only where wrap exceeds lambert
	float band = clamp(w - max(ndl, 0.0), 0.0, 1.0);
	vec3 diff = w * shc + scatter_color * band * scatter_strength * sqrt(max(sh, 0.0));
	// warm edge / fuzz (velvet-style, light-facing only, capped to avoid halos)
	float fres = pow(1.0 - ndv, rim_power);
	float rimMask = clamp(ndl * 0.5 + 0.6, 0.0, 1.0) * sh;
	vec3 rim = rim_color * fres * rimMask * rim_strength;
	// Grazing backlight is visible on the tips of the locks and raised fibres.
	// Use the actual warm/cool light direction so it moves with the silhouette.
	float edge = pow(1.0 - ndv, 2.7) * max(-dot(LIGHT, VIEW),0.0);
	float fuzz = mode == 1 ? 0.092 : (mode == 2 ? 0.082 : 0.009);
	SPECULAR_LIGHT += LIGHT_COLOR * sh * edge * fuzz * occ * smoothstep(-0.16,0.46,ndl);
	DIFFUSE_LIGHT += Li * (diff + rim) * occ;

	// specular
	vec3 H = normalize(LIGHT + VIEW);
	float ndh = clamp(dot(N, H), 0.0, 1.0);
	float nl = clamp(ndl, 0.0, 1.0);
	float vh = clamp(dot(VIEW, H), 0.0, 1.0);
	float F = f0 + (1.0 - f0) * pow(1.0 - vh, 5.0);
	vec3 spec = vec3(0.0);
	if (mode == 1) {
		vec3 t = v_strand;
		vec3 t1 = normalize(t + N * shift_primary);
		vec3 t2 = normalize(t + N * shift_secondary);
		float th1 = dot(t1, H);
		float th2 = dot(t2, H);
		float s1 = pow(sqrt(max(1.0 - th1 * th1, 0.0)), hair_exp_primary);
		float s2 = pow(sqrt(max(1.0 - th2 * th2, 0.0)), hair_exp_secondary);
		float soft = clamp(ndl * 0.6 + 0.4, 0.0, 1.0);
		spec = (mix(ALBEDO, hair_secondary_tint, 0.28) * s1 * 0.65 + ALBEDO * s2 * 0.48) * soft * spec_strength;
	} else {
		float rr = max(ROUGHNESS * ROUGHNESS, 0.002);
		float a2 = rr * rr;
		float d = ndh * ndh * (a2 - 1.0) + 1.0;
		float D = a2 / (PI * d * d);
		float vis = 0.25 / max(mix(nl, 1.0, rr) * mix(ndv, 1.0, rr), 0.05);
		spec = vec3(min(D * vis * F, 40.0)) * nl * spec_strength;
		if (mode == 3) spec *= mix(vec3(1.0), ALBEDO * 3.0, 0.35); // oiled leather: warm sheen
	}
	SPECULAR_LIGHT += Li * spec * shc * occ;
}
