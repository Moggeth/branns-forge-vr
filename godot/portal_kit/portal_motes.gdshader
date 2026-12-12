shader_type particles;
// Destination motes: each theme has its own closed-form path, rhythm, spin and stretch (see ART.md).
// Deterministic per particle; no collision, no trails, no sub-emitters. Local coords: +X right, +Y up, +Z toward player.
// Use with GPUParticles3D: amount 12-24, lifetime = travel_time, explosiveness 0, local_coords true,
// draw_pass_1 = QuadMesh with portal_mote_draw.gdshader (set the same `theme` there). Node sits on FX_MoteEmitter.
// CUSTOM layout matches ParticleProcessMaterial: x = spin (rad), y = age 0..1, z/w = per-mote randoms.

uniform float travel_time = 2.4;
uniform vec2 half_size = vec2(0.7, 1.1);   // aperture half width / half height
uniform float start_reach = 1.5;           // how far out (m) motes appear
uniform float energy : hint_range(0.0, 2.0) = 1.0;
uniform vec4 tint : source_color = vec4(1.0, 0.9, 0.6, 1.0);
uniform int theme : hint_range(0, 13) = 7;


float hash(uint x) {
	x = ((x >> 16u) ^ x) * 73244475u;
	x = ((x >> 16u) ^ x) * 73244475u;
	x = (x >> 16u) ^ x;
	return float(x) / 4294967295.0;
}

vec3 mote_pos(int th, float t, vec3 h, vec2 hs, float reach) {
	float e = t * t * (3.0 - 2.0 * t);
	vec3 pos;
	if (th == 0) {          // pinewood: sap glints rising lazily through the lower front, gentle sway
		pos = vec3((h.x - 0.5) * hs.x * 1.5 + sin(t * 4.4 + h.y * 6.0) * 0.08, -hs.y * 0.85 + t * hs.y * 1.3, reach * 0.45 * h.z * (1.0 - e * 0.6));
	} else if (th == 1) {   // quarry: chips flicked off the rim, ballistic arcs
		float ang = mix(0.5, 2.64, h.x);
		vec3 rim = vec3(cos(ang) * hs.x, sin(ang) * hs.y, 0.03);
		vec3 v = vec3(cos(ang) * 0.5 + (h.y - 0.5) * 0.6, 0.9 + h.y * 0.6, 0.5 + h.z * 0.7);
		float tt = t * 1.3;
		pos = rim + v * tt + vec3(0.0, -1.9, 0.0) * tt * tt;
	} else if (th == 2) {   // kitchen: steam bubbles wobbling upward in loose columns
		pos = vec3((h.x - 0.5) * hs.x * 1.2 + sin(t * 9.0 + h.y * 6.0) * 0.05, -hs.y * 0.6 + t * hs.y * 1.5, 0.08 + 0.3 * h.z);
	} else if (th == 3) {   // mushroom: spores exhaled outward from a ring, then sinking slowly
		float ang = h.x * TAU + t * 0.6;
		float rr = mix(0.35, 0.8, h.y);
		pos = vec3(cos(ang) * hs.x * rr, sin(ang) * hs.y * rr - t * t * 0.35, sin(t * 3.1416) * reach * 0.35 * (0.5 + h.z));
	} else if (th == 4) {   // crystal: facet hops around the aperture (snaps between 6 stations)
		float k = t * 6.0;
		float ang = h.x * TAU + (floor(k) + smoothstep(0.55, 1.0, fract(k))) * TAU / 6.0;
		pos = vec3(cos(ang) * hs.x * 0.98, sin(ang) * hs.y * 0.98, 0.1 + 0.2 * h.z);
	} else if (th == 5) {   // sky garden: wind streamers peeling off the upper rim, blown sideways toward the player
		float ang = mix(0.35, 2.8, h.x);
		vec3 rim = vec3(cos(ang) * hs.x, sin(ang) * hs.y, 0.02);
		vec3 nrm = vec3(cos(ang), sin(ang), 0.0);
		pos = rim + nrm * t * 0.22 + vec3(t * (0.7 + 0.5 * h.y), 0.1 * sin(t * 5.0 + h.z * 6.0) * t, t * reach * 0.4 * (0.4 + h.z));
	} else if (th == 6) {   // ember foundry: sparks spiralling up a helix from the kiln mouth
		float ang = h.x * TAU + t * 9.0 * (0.8 + 0.4 * h.y);
		float rad = (0.12 + 0.3 * h.y) * (1.0 - 0.4 * t);
		pos = vec3(cos(ang) * rad + (h.z - 0.5) * hs.x * 0.8, -hs.y * 0.9 + t * hs.y * 2.1 * (0.7 + 0.3 * h.z), 0.12 + sin(ang) * rad * 0.6 + 0.15 * h.z);
	} else if (th == 8) {   // orchard: petals fluttering down and sideways
		float ph = t * 7.0 + h.y * 6.0;
		pos = vec3((h.x - 0.5) * hs.x * 1.8 + sin(ph) * 0.14 + t * 0.35 * (h.z - 0.3), hs.y * 1.0 - t * hs.y * 1.9, 0.12 + 0.35 * h.z + cos(ph) * 0.05);
	} else if (th == 9) {   // gloamfen: fireflies wandering low on lissajous loops
		pos = vec3(sin(t * TAU * (0.5 + 0.3 * h.x) + h.y * 6.0) * hs.x * 0.85, -hs.y * 0.45 + sin(t * TAU * (0.8 + 0.4 * h.z) + h.x * 5.0) * 0.25, 0.2 + 0.5 * h.z + 0.08 * sin(t * 9.0));
	} else if (th == 10) {  // starfall: shooting stars crossing diagonally, fast
		float tt = smoothstep(0.0, 1.0, t);
		pos = vec3(mix(-1.3, 1.1, tt) * hs.x + (h.x - 0.5) * 0.6, mix(1.15, -0.3, tt) * hs.y + (h.y - 0.5) * 0.7, 0.1 + 0.6 * h.z);
	} else if (th == 11) {  // cloudbreak: horizontal gusts with a lift
		pos = vec3(mix(-1.3, 1.3, t) * hs.x, (h.y - 0.5) * hs.y * 1.6 + sin(t * TAU + h.x * 6.0) * 0.1 + t * 0.3, 0.1 + 0.4 * h.z);
	} else if (th == 12) {  // archive: brass points on the 8 compass stations, ticking round
		float k = t * 8.0;
		float ang = floor(h.x * 8.0) * TAU / 8.0 - (floor(k) + smoothstep(0.7, 1.0, fract(k))) * TAU / 32.0;
		float pulse = 1.0 - 0.06 * sin(t * TAU * 2.0);
		pos = vec3(cos(ang) * hs.x * 1.02 * pulse, sin(ang) * hs.y * 1.02 * pulse, 0.06 + 0.12 * h.z);
	} else if (th == 13) {  // bellworks: pendulum swings from the crown
		vec3 piv = vec3((h.z - 0.5) * hs.x * 0.6, hs.y * 1.05, 0.1 + 0.25 * h.z);
		float L = hs.y * (0.55 + 0.5 * h.y);
		float sw = sin(t * TAU * 1.5 + h.x * TAU) * 0.55;
		pos = piv + vec3(sin(sw) * L, -cos(sw) * L, 0.0);
	} else {                // 7 forge yard (home): the classic inward hearth swirl
		float ang = h.x * TAU + t * 2.4;
		float rr = mix(0.55, 1.0, h.y);
		vec3 s0 = vec3(cos(ang) * hs.x * 1.15 * rr, sin(ang) * hs.y * 0.9 * rr, reach * mix(0.35, 1.0, h.z));
		vec3 s1 = vec3(cos(ang + 1.5) * 0.06, sin(ang + 1.5) * 0.06, 0.0);
		pos = mix(s0, s1, e);
	}
	return pos;
}

void start() {
	// salt by INDEX + theme so neighbouring gates / restarts never share an identical layout
	uint s = RANDOM_SEED ^ (INDEX * 2654435769u) ^ (uint(theme) * 2246822519u);
	CUSTOM = vec4(0.0, 0.0, hash(s), hash(s + 1u));
	ACTIVE = true;
	COLOR = vec4(tint.rgb, 0.0);
}

void process() {
	CUSTOM.y += DELTA / max(LIFETIME, 0.001);
	float t = clamp(CUSTOM.y, 0.0, 1.0);
	vec3 h = vec3(CUSTOM.z, CUSTOM.w, fract(CUSTOM.z * 7.31 + CUSTOM.w * 3.17));
	int th = clamp(theme, 0, 13);
	vec3 pos = mote_pos(th, t, h, half_size, start_reach);
	vec3 vel = mote_pos(th, min(t + 0.02, 1.0), h, half_size, start_reach) - pos;

	float sx = 1.0;
	float sy = 1.0;
	vec3 pal = tint.rgb;
	float fade = smoothstep(0.0, 0.15, t) * (1.0 - smoothstep(0.75, 1.0, t));
	float base = 0.6 + 0.6 * h.z;
	if (th == 5 || th == 6 || th == 10 || th == 11) {           // streaks align to travel
		CUSTOM.x = atan(vel.y, vel.x) - 1.5708;
		if (th == 5)  { sx = 0.8; sy = 3.2; pal = vec3(0.9, 0.97, 1.0); }
		if (th == 6)  { sx = 0.45; sy = 2.4; pal = mix(vec3(1.0, 0.85, 0.5), vec3(1.0, 0.38, 0.08), t); }
		if (th == 10) { sx = 0.6; sy = 3.6; pal = vec3(0.85, 0.9, 1.0); fade *= 0.6 + 0.4 * sin(t * 30.0 + h.x * 9.0); }
		if (th == 11) { sx = 0.9; sy = 2.8; pal = mix(vec3(1.0, 0.86, 0.55), vec3(0.78, 0.65, 1.0), h.x); }
	} else if (th == 1) { CUSTOM.x = t * 9.0 * (h.x - 0.5); pal = vec3(1.0, 0.84, 0.6); base *= 0.8; }
	else if (th == 8)  { CUSTOM.x = t * 6.0 + h.y * TAU; sx = 0.4 + 0.6 * abs(sin(t * 7.0 + h.x * 9.0)); pal = mix(vec3(1.0, 0.72, 0.82), vec3(0.65, 0.95, 0.5), step(0.7, h.x)); base *= 1.3; }
	else if (th == 13) { CUSTOM.x = floor(t * 12.0) * 0.3927; pal = mix(vec3(1.0, 0.8, 0.4), vec3(1.0, 0.6, 0.22), h.y); base *= 1.2; }
	else if (th == 12) { CUSTOM.x = 0.0; pal = mix(vec3(0.95, 0.76, 0.42), vec3(0.45, 1.0, 0.72), step(0.5, h.y)); }
	else if (th == 9)  { fade *= smoothstep(0.15, 0.85, 0.5 + 0.5 * sin(t * 14.0 + h.x * 20.0)); pal = vec3(0.6, 1.0, 0.72); base *= 1.3; }
	else if (th == 3)  { pal = mix(vec3(0.5, 1.0, 0.88), vec3(0.85, 0.6, 1.0), h.y); }
	else if (th == 4)  { fade *= 0.55 + 0.45 * sin(t * 40.0 + h.y * 9.0); pal = 0.6 + 0.4 * cos(TAU * (h.x + vec3(0.0, 0.33, 0.67))); }
	else if (th == 2)  { base *= mix(0.6, 1.4, t); pal = vec3(1.0, 0.95, 0.85); fade *= 0.8; }
	else if (th == 0)  { pal = vec3(1.0, 0.85, 0.5); }
	else               { base *= mix(1.0, 0.35, t * t * (3.0 - 2.0 * t)); }   // forge: shrink as absorbed

	TRANSFORM = mat4(vec4(base * sx, 0, 0, 0), vec4(0, base * sy, 0, 0), vec4(0, 0, base, 0), vec4(pos, 1));
	COLOR = vec4(mix(tint.rgb, pal, 0.6) * energy, fade * energy);
	if (t >= 1.0) { ACTIVE = false; }
}
