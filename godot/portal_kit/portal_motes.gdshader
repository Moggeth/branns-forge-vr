shader_type particles;
// Destination motes, "aperture radiance" uplift. Each theme has its own closed-form path, rhythm, spin and stretch.
// Deterministic per particle; no collision, trails or sub-emitters. Local coords: +X right, +Y up, +Z toward player.
// Tuned for ~40 motes per gate (works 12-48). Emitter sits at y 1.12; paths are centred on the aperture at y 1.38
// (CENTRE_LIFT) and stay within 0.55 m of the glass toward the player (never into the eyes).
// CUSTOM layout matches ParticleProcessMaterial: x = spin (rad), y = age 0..1, z/w = per-mote randoms
// (portal_mote_draw.gdshader reads w as the shape variant).

uniform float travel_time = 2.4;
uniform vec2 half_size = vec2(0.7, 1.1);   // aperture half width / half height (path scale)
uniform float start_reach = 1.5;           // how far out (m) motes may appear (clamped to 0.55 m)
uniform float energy : hint_range(0.0, 2.0) = 1.0;
uniform vec4 tint : source_color = vec4(1.0, 0.9, 0.6, 1.0);
uniform int theme : hint_range(0, 13) = 7;

const float CENTRE_LIFT = 0.26;            // 1.38 m aperture centre - 1.12 m emitter height

float hash(uint x) {
	x = ((x >> 16u) ^ x) * 73244475u;
	x = ((x >> 16u) ^ x) * 73244475u;
	x = (x >> 16u) ^ x;
	return float(x) / 4294967295.0;
}

// point on an inset arch outline, s = 0..1 from the left foot over the crown to the right foot (centre-relative)
vec2 arch_pt(float s, vec2 hs) {
	float legs = 0.3;                       // fraction of the outline spent on each straight leg
	if (s < legs) {
		return vec2(-hs.x, mix(-hs.y * 0.7, hs.y * 0.35, s / legs));
	}
	if (s > 1.0 - legs) {
		return vec2(hs.x, mix(hs.y * 0.35, -hs.y * 0.7, (s - 1.0 + legs) / legs));
	}
	float ang = PI * (1.0 - (s - legs) / (1.0 - 2.0 * legs));
	return vec2(cos(ang) * hs.x, hs.y * 0.35 + sin(ang) * hs.y * 0.62);
}

vec3 mote_pos(int th, float t, vec3 h, vec2 hs, float reach) {
	float e = t * t * (3.0 - 2.0 * t);
	vec3 pos;
	if (th == 0) {          // pinewood: leaves spiralling up the vines, then drifting out
		float s = mix(0.02, 0.45, h.x) + t * 0.18;
		s = h.y > 0.5 ? 1.0 - s : s;
		vec2 b = arch_pt(clamp(s, 0.0, 1.0), hs * 0.96);
		pos = vec3(b.x + sin(t * 5.0 + h.z * 6.0) * 0.05, b.y + sin(t * 3.0 + h.x * 5.0) * 0.04, 0.05 + reach * 0.35 * e * h.z);
	} else if (th == 1) {   // quarry: sand whirl orbiting the rim, rising and tightening
		float ang = h.x * TAU + t * 3.2;
		float rr = mix(0.95, 0.6, e) * mix(0.85, 1.0, h.y);
		pos = vec3(cos(ang) * hs.x * rr, sin(ang) * hs.y * 0.8 * rr + t * 0.25 - 0.1, 0.06 + 0.12 * h.z + 0.05 * sin(ang * 2.0));
	} else if (th == 2) {   // kitchen: tea bubbles wobbling up in loose columns, slowing as they swell
		float rise = 1.0 - (1.0 - t) * (1.0 - t);
		pos = vec3((h.x - 0.5) * hs.x * 1.5 + sin(t * 6.0 + h.y * 6.0) * 0.04, -hs.y * 0.7 + rise * hs.y * 1.55, 0.06 + 0.22 * h.z);
	} else if (th == 3) {   // mushroom: spores exhaled from rim stations, blooming outward then sinking
		vec2 b = arch_pt(h.x, hs * 0.95);
		vec2 out_dir = normalize(-b + vec2(0.0001));
		pos = vec3(b + out_dir * (-0.12 * e) + vec2(sin(t * 3.0 + h.y * 9.0) * 0.03, -t * t * 0.15), 0.05 + sin(t * PI) * reach * 0.3 * (0.4 + h.z));
	} else if (th == 4) {   // crystal: shards gliding between 12 kaleidoscope stations with eased hops
		float k = t * 3.0;
		float st = floor(k) + smoothstep(0.35, 1.0, fract(k));
		float ang = h.x * TAU + st * TAU / 12.0;
		float rr = 0.82 + 0.1 * sin(st * 2.0 + h.y * 6.0);
		pos = vec3(cos(ang) * hs.x * rr, sin(ang) * hs.y * 0.85 * rr, 0.08 + 0.18 * h.z);
	} else if (th == 5) {   // sky garden: feathers lifted off the crown, swept sideways in a gust, swaying down
		float s = mix(0.3, 0.7, h.x);
		vec2 b = arch_pt(s, hs * 0.95);
		float sway = sin(t * 4.0 + h.y * 6.0) * 0.12 * t;
		pos = vec3(b.x + t * (0.6 + 0.4 * h.y) * (h.z > 0.5 ? 1.0 : -1.0) + sway, b.y - t * t * 0.45 + 0.08 * sin(t * 3.0), 0.05 + t * reach * 0.3 * (0.4 + h.z));
	} else if (th == 6) {   // ember foundry: dragon-breath embers blown along the crown, then floating up
		float s = mix(0.15, 0.85, t * 0.8 + h.x * 0.2);
		vec2 b = arch_pt(s, hs * mix(0.92, 0.75, h.y));
		pos = vec3(b.x, b.y + e * 0.2 * h.z + sin(t * 4.0 + h.x * 7.0) * 0.03, 0.06 + 0.25 * h.z * e);
	} else if (th == 8) {   // orchard: petals fluttering down and sideways
		float ph = t * 5.0 + h.y * 6.0;
		pos = vec3((h.x - 0.5) * hs.x * 1.8 + sin(ph) * 0.12 + t * 0.3 * (h.z - 0.3), hs.y * 0.95 - t * hs.y * 1.7, 0.1 + 0.3 * h.z + cos(ph) * 0.04);
	} else if (th == 9) {   // gloamfen: ghost wisps on slow lissajous loops, low and lingering
		pos = vec3(sin(t * TAU * (0.35 + 0.2 * h.x) + h.y * 6.0) * hs.x * 0.85, -hs.y * 0.35 + sin(t * TAU * (0.5 + 0.3 * h.z) + h.x * 5.0) * 0.28, 0.15 + 0.3 * h.z);
	} else if (th == 10) {  // starfall: stardust spiralling inward; every 7th mote is a shooting star
		if (h.y > 0.86) {
			float tt = smoothstep(0.0, 1.0, t);
			pos = vec3(mix(-1.2, 1.1, tt) * hs.x + (h.x - 0.5) * 0.4, mix(0.95, 0.1, tt) * hs.y + (h.z - 0.5) * 0.3, 0.12 + 0.2 * h.z);
		} else {
			float ang = h.x * TAU + t * 1.6;
			float rr = mix(0.98, 0.55, e);
			pos = vec3(cos(ang) * hs.x * rr, sin(ang) * hs.y * 0.85 * rr, 0.06 + 0.2 * h.z);
		}
	} else if (th == 11) {  // cloudbreak: storm tracers racing round the arch outline
		float s = fract(h.x + t * (0.7 + 0.3 * h.y) * (h.z > 0.5 ? 1.0 : -1.0));
		vec2 b = arch_pt(s, hs * mix(0.9, 1.0, h.y));
		pos = vec3(b, 0.05 + 0.15 * h.z);
	} else if (th == 12) {  // archive: ammonites swirling slowly on a widening spiral
		float ang = h.x * TAU - t * 1.2;
		float rr = mix(0.55, 0.92, fract(h.y + t * 0.3));
		pos = vec3(cos(ang) * hs.x * rr, sin(ang) * hs.y * 0.85 * rr, 0.06 + 0.14 * h.z);
	} else if (th == 13) {  // bellworks: marquee bulbs parked on arch stations, gently bobbing
		vec2 b = arch_pt((floor(h.x * 20.0) + 0.5) / 20.0, hs * 1.02);
		pos = vec3(b.x, b.y + 0.015 * sin(t * TAU + h.x * 20.0), 0.05 + 0.04 * h.z);
	} else {                // 7 forge yard (home): sparks thrown up from the hearth, ballistic arcs
		vec3 v = vec3((h.x - 0.5) * 1.4, 1.6 + h.y * 0.9, 0.2 + h.z * 0.4);
		float tt = t * 1.1;
		pos = vec3(0.0, -hs.y * 0.75, 0.05) + v * tt + vec3(0.0, -2.2, 0.0) * tt * tt;
	}
	pos.y += CENTRE_LIFT;
	pos.z = clamp(pos.z, 0.02, 0.55);
	return pos;
}

void start() {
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
	vec2 hs = vec2(max(half_size.x, 0.78), max(half_size.y, 1.25));   // fit the 1.68 x 2.78 m arch
	float reach = min(start_reach, 1.5);
	vec3 pos = mote_pos(th, t, h, hs, reach);
	vec3 vel = mote_pos(th, min(t + 0.02, 1.0), h, hs, reach) - pos;
	float heading = atan(vel.y, vel.x) - 1.5708;

	float sx = 1.0;
	float sy = 1.0;
	vec3 pal = tint.rgb;
	float fade = smoothstep(0.0, 0.18, t) * (1.0 - smoothstep(0.72, 1.0, t));
	float base = 0.8 + 0.5 * h.z;
	if (th == 0)       { CUSTOM.x = heading + 0.6 * sin(t * 4.0 + h.x * 6.0); pal = mix(vec3(0.6, 1.0, 0.45), vec3(1.0, 0.86, 0.45), step(0.7, h.x)); base *= 1.1; }
	else if (th == 1)  { CUSTOM.x = heading; pal = vec3(1.0, 0.8, 0.45); base *= h.y > 0.8 ? 1.3 : 0.55; }
	else if (th == 2)  { CUSTOM.x = 0.0; base *= mix(0.55, 1.35, t) * (1.0 - smoothstep(0.85, 1.0, t) * 0.4); pal = vec3(1.0, 0.86, 0.7); }
	else if (th == 3)  { CUSTOM.x = t * 0.8; base *= mix(0.6, 1.3, smoothstep(0.0, 0.6, t)); pal = mix(vec3(0.5, 1.0, 0.88), vec3(0.85, 0.6, 1.0), step(0.5, h.y)); }
	else if (th == 4)  { CUSTOM.x = t * 2.5 * (h.y - 0.5) + h.x * TAU; pal = 0.6 + 0.4 * cos(TAU * (h.x + t * 0.2 + vec3(0.0, 0.33, 0.67))); base *= 1.15; }
	else if (th == 5)  { CUSTOM.x = heading + 0.5 * sin(t * 4.0 + h.y * 6.0); sx = 0.7; sy = 1.6; pal = vec3(0.9, 0.96, 1.0); base *= 1.1; }
	else if (th == 6)  { CUSTOM.x = heading; sx = 0.8; sy = 1.5; pal = mix(vec3(1.0, 0.82, 0.45), vec3(1.0, 0.32, 0.06), t); base *= mix(1.1, 0.6, t); }
	else if (th == 8)  { CUSTOM.x = t * 4.0 + h.y * TAU; sx = 0.45 + 0.55 * abs(sin(t * 5.0 + h.x * 9.0)); pal = mix(vec3(1.0, 0.72, 0.82), vec3(1.0, 0.95, 0.9), step(0.75, h.x)); base *= 1.2; }
	else if (th == 9)  { CUSTOM.x = heading; sy = 1.8; fade *= 0.55 + 0.45 * smoothstep(-0.6, 0.6, sin(t * 4.0 + h.x * 20.0)); pal = vec3(0.6, 1.0, 0.8); base *= 1.2; }
	else if (th == 10) { if (h.y > 0.86) { CUSTOM.x = heading; sx = 0.5; sy = 3.5; base *= 1.1; pal = vec3(1.0, 0.96, 0.88); } else { CUSTOM.x = t * 1.5; base *= 0.6; pal = vec3(0.8, 0.86, 1.0); } }
	else if (th == 11) { CUSTOM.x = heading; sx = 0.45; sy = 3.0; pal = mix(vec3(1.0, 0.88, 0.62), vec3(0.75, 0.62, 1.0), h.x); }
	else if (th == 12) { CUSTOM.x = -t * 2.0 + h.x * TAU; pal = mix(vec3(0.95, 0.76, 0.42), vec3(0.45, 1.0, 0.72), step(0.6, h.y)); base *= 1.25; }
	else if (th == 13) { CUSTOM.x = 0.0; float chase = 0.5 + 0.5 * cos(TAU * (floor(h.x * 20.0) / 5.0 - t * 1.2)); base *= 0.7 + 0.35 * chase; fade *= 0.35 + 0.65 * chase; pal = mix(vec3(1.0, 0.6, 0.2), vec3(1.0, 0.92, 0.65), chase); }
	else               { CUSTOM.x = heading; sx = 0.5; sy = 2.2; pal = mix(vec3(1.0, 0.92, 0.6), vec3(1.0, 0.45, 0.1), t); base *= mix(1.0, 0.5, t); }

	TRANSFORM = mat4(vec4(base * sx, 0, 0, 0), vec4(0, base * sy, 0, 0), vec4(0, 0, base, 0), vec4(pos, 1));
	COLOR = vec4(mix(tint.rgb, pal, 0.7) * energy, fade * min(energy, 1.2));
	if (t >= 1.0) { ACTIVE = false; }
}
